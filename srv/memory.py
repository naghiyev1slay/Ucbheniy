# flake8: noqa
"""Часть server.py: Мышечная память, мой стиль, чек-лист по методичке.
Выполняется в пространстве имён server.py (см. SRV_PARTS там), поэтому импорты и общие функции берутся оттуда."""

# ---------- мышечная память ----------
@app.post("/api/stream/memory_rules")
def stream_memory_rules(body: dict):
    remarks = (body.get("remarks") or "").strip()
    if not remarks:
        return JSONResponse({"error": "Нет замечаний"}, status_code=400)
    prompt = prompts.fill(prompts.get("memory_rules"), remarks=remarks[:12000], work=body.get("work") or "учебная работа")

    def gen():
        llm = make_llm(task="review", doc=("memory", "rules", "Мышечная память"))
        yield from llm.stream("Ты опытный преподаватель и коротко формулируешь правила для студента.", prompt, 2000)
    return stream_response(gen)


@app.post("/api/memory/parse")
def memory_parse(body: dict):
    tags = {"везде": "all", "работы": "works", "лабы": "labs", "код": "code"}
    out = []
    for line in (body.get("raw") or "").split("\n"):
        m = re.match(r"^\s*[-•*]\s*(?:\[([^\]]+)\]\s*)?(.+)$", line)
        if m and len(m.group(2).strip()) > 5:
            out.append({"text": m.group(2).strip(), "scope": tags.get((m.group(1) or "").strip().lower(), body.get("default", "all"))})
    return {"rules": out}


# ---------- мой стиль ----------
@app.post("/api/style/sample")
async def style_sample(file: UploadFile = File(...)):
    text = await read_upload(file)
    s = load_settings()
    # пропускаем титульник и содержание: берём текст с введения, если оно есть
    m = re.search(r"\n\s*ВВЕДЕНИЕ\s*\n", text, re.I)
    body = text[m.end():] if m else text
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    if len(body) < 500:
        raise HTTPException(400, "В файле слишком мало текста")
    s["style_profile"]["samples"].append({"name": file.filename, "text": body[:20000]})
    s["style_profile"]["samples"] = s["style_profile"]["samples"][-5:]
    write_settings(s)
    return {"samples": [{"name": x["name"], "chars": len(x["text"])} for x in s["style_profile"]["samples"]]}


@app.post("/api/style/remove")
def style_remove(body: dict):
    s = load_settings()
    s["style_profile"]["samples"] = [x for i, x in enumerate(s["style_profile"]["samples"]) if i != int(body["index"])]
    write_settings(s)
    return {"ok": True}


@app.post("/api/stream/style_profile")
def stream_style_profile():
    s = load_settings()
    samples = s["style_profile"]["samples"]
    if not samples:
        return JSONResponse({"error": "Сначала загрузи 1-5 своих старых работ"}, status_code=400)
    chunks = []
    for x in samples:
        t = x["text"]
        mid = len(t) // 2
        chunks.append(f"[{x['name']}]\n{t[:3500]}\n...\n{t[mid:mid + 2500]}")
    prompt = prompts.fill(prompts.get("style_profile"), samples="\n\n".join(chunks))
    # примеры для промптов: по одному характерному абзацу из каждой работы
    ex = []
    for x in samples:
        paras = [p.strip() for p in x["text"].split("\n") if 300 < len(p.strip()) < 1200]
        if paras:
            ex.append(paras[len(paras) // 3])
    s["style_profile"]["examples"] = "\n\n".join(ex[:4])
    write_settings(s)

    def gen():
        llm = make_llm(task="review", doc=("style", "profile", "Мой стиль"))
        yield from llm.stream("Ты лингвист и редактор, точно описываешь манеру письма.", prompt, 3000)
    return stream_response(gen)


# ---------- чек-лист по методичке ----------
@app.post("/api/stream/checklist_extract")
def stream_checklist_extract(body: dict):
    p = load_project(body["project_id"])
    if not p.get("manual") and not load_settings()["requirements"]:
        return JSONResponse({"error": "Нет методички и требований вуза. Загрузи методичку в параметрах работы."}, status_code=400)
    prompt = prompts.fill(prompts.get("checklist_extract"), work_type=p["work_type"], topic=p["topic"])

    def gen():
        llm = make_llm(task="review", doc=pdoc(p))
        yield from llm.stream(prompts.build_system(dict(eco_p(p), files=[]), include_plan=False), prompt, 3000)
    return stream_response(gen)


@app.post("/api/checklist_cited")
def checklist_cited(body: dict):
    """Чек-лист с дословными цитатами из методички (режим цитирования документов Claude).
    Требование без цитаты помечается: его могли додумать."""
    p = load_project(body["project_id"])
    s = load_settings()
    manual = p.get("manual") or ""
    if not manual and not s["requirements"]:
        raise HTTPException(400, "Нет методички и требований вуза. Загрузи методичку в параметрах работы.")
    doc = manual
    if s["requirements"]:
        doc = (doc + "\n\n=== Требования вуза к оформлению ===\n" + s["requirements"]).strip()
    mp = p.get("manual_pdf") or {}
    pdf = None
    if p.get("manual_pdf_on") and mp.get("fits") and (MANUAL_PDF_DIR / f"{p['id']}.pdf").exists():
        pdf = base64.b64encode((MANUAL_PDF_DIR / f"{p['id']}.pdf").read_bytes()).decode()
    prompt = prompts.fill(prompts.get("checklist_extract"), work_type=p["work_type"], topic=p["topic"]) + \
        "\nКаждое требование бери из документа и опирайся на его дословный текст."
    try:
        llm = make_llm(task="review", doc=pdoc(p))
        parts = llm.cite("Ты внимательно читаешь методические указания и выписываешь требования к студенческой работе.",
                         doc[:400000], p.get("manual_name") or "Методичка", prompt, 4000, pdf_b64=pdf)
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, friendly_error(e))
    # ответ приходит кусками, у каждого свои цитаты; собираем строки «- ...» и цитаты кусков, из которых они сложены
    text, spans = "", []
    for t, cites in parts:
        spans.append((len(text), len(text) + len(t), cites))
        text += t
    items, pos = [], 0
    for line in text.split("\n"):
        a, b = pos, pos + len(line)
        pos = b + 1
        m = re.match(r"^\s*[-•*]\s+(.+)$", line)
        if not m:
            continue
        quotes = []
        for sa, sb, cites in spans:
            if sa < b and sb > a:
                quotes += [q.strip() for q in cites if q.strip() and q.strip() not in quotes]
        items.append({"text": m.group(1).strip(), "status": "", "note": "", "quotes": quotes[:2]})
    if not items:
        raise HTTPException(400, "Не получилось выделить требования из ответа.")
    p = load_project(body["project_id"])
    p["checklist"] = items
    save_project(p)
    return {"checklist": items, "cited": sum(1 for i in items if i["quotes"]), "openai": s["api_format"] == "openai"}


def source_entries(src):
    """Записи списка литературы: каждая нумерованная строка одна запись (без строк-продолжений)."""
    entries, cur = [], None
    for line in (src or "").split("\n"):
        if re.match(r"^\s*\d+[.)]\s+\S", line):
            cur = line.strip()
            entries.append(cur)
        elif cur is not None and line.strip():
            entries[-1] += " " + line.strip()
    return entries


def pub_year(entry):
    """Год издания записи. Дата обращения к сайту («дата обращения: 05.12.2026») годом издания не считается."""
    e = re.sub(r"\(?\s*дата\s+обращения[^)]*\)?", " ", entry, flags=re.I)
    e = re.sub(r"\b\d{1,2}\.\d{1,2}\.(19|20)\d\d\b", " ", e)
    years = [int(y) for y in re.findall(r"\b(19[5-9]\d|20[0-4]\d)\b", e)]
    return max(years) if years else None


def work_facts(p):
    items = tu.parse_plan(p["plan"])
    todo = tu.writable(items)
    texts = {i["heading"]: p["sections"].get(i["heading"], "") for i in todo}
    words = sum(len(t.split()) for t in texts.values())
    src = next((texts[i["heading"]] for i in todo if i["kind"] == "sources"), "")
    entries = source_entries(src)
    years = [pub_year(e) for e in entries]
    now = int(time.strftime("%Y"))
    body = "\n".join(t for h, t in texts.items())
    figs = len(re.findall(r"^\s*\[(Рисунок|Рис\.)", body, re.M)) + len((p.get("figures") or {}))
    tables = len(re.findall(r"^\s*Таблица\s+\d+", body, re.M))
    if not tables:  # подписей нет: считаем блоки подряд идущих строк таблицы
        tables = len(re.findall(r"(?:^[^\n]*\|[^\n]*\|[^\n]*\n?)+", body, re.M))
    return {"страниц_примерно": round(words * 7 / CHARS_PER_PAGE), "слов": words, "источников": len(entries),
            "источников_за_5_лет": sum(1 for y in years if y and y >= now - 5),
            "источников_без_года": sum(1 for y in years if not y),
            "разделов": len(todo), "рисунков": figs, "таблиц": tables,
            "приложений": sum(1 for i in items if i["kind"] == "appendix"),
            "пустых_разделов": sum(1 for i in todo if not texts[i["heading"]].strip())}


@app.post("/api/stream/checklist_check")
def stream_checklist_check(body: dict):
    p = load_project(body["project_id"])
    items = [c["text"] for c in p.get("checklist") or []]
    if not items:
        return JSONResponse({"error": "Сначала составь чек-лист"}, status_code=400)
    todo = tu.writable(tu.parse_plan(p["plan"]))
    # главы видны целиком, пока влезает: галочку «в главе 2 описана реализация» ставим, прочитав главу
    per = max(1500, 60000 // max(1, len(todo)))
    digest = f"План:\n{p['plan']}\n\n" + "\n\n".join(
        f"[{i['heading']}]\n" + p["sections"].get(i["heading"], "")[:per] for i in todo)
    facts = json.dumps(work_facts(p), ensure_ascii=False)
    prompt = prompts.fill(prompts.get("checklist_check"), items="\n".join(f"{n + 1}. {t}" for n, t in enumerate(items)),
                          facts=facts, digest=digest)

    def gen():
        llm = make_llm(task="review", doc=pdoc(p))
        yield from llm.stream("Ты строгий нормоконтролёр и преподаватель. Проверяешь по фактам, не придумываешь.", prompt, 3000)
    return stream_response(gen)


@app.get("/api/projects/{pid}/facts")
def project_facts(pid: str):
    return work_facts(load_project(pid))
