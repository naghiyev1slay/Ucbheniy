# flake8: noqa
"""Часть server.py: Шаблоны, история и версии, замечания, импорт, проверка оформления, дедлайны, тренажёр.
Выполняется в пространстве имён server.py (см. SRV_PARTS там), поэтому импорты и общие функции берутся оттуда."""

# ---------- шаблоны ----------
@app.get("/api/template_kinds")
def template_kinds():
    return [{"id": k, "name": v} for k, v in prompts.TEMPLATE_KINDS.items()]


@app.post("/api/stream/template")
def stream_template(body: dict):
    kind = body.get("kind", "coursework")
    if kind not in prompts.TEMPLATE_KINDS:
        return JSONResponse({"error": "Неизвестный тип шаблона"}, status_code=400)
    load_settings()
    prompt = prompts.template_prompt(kind, body.get("extra", ""))
    system = prompts.get("system_role") + "\n\n" + prompts.style_block()
    if prompts.requirements_block():
        system += "\n\n" + prompts.requirements_block()
    search = bool(body.get("search"))

    def gen():
        if search:
            llm = make_llm("search_model", doc=("template", kind, prompts.TEMPLATE_KINDS[kind]))
            yield from llm.search_stream(prompts.SEARCH_SYSTEM + " Сначала найди образец или методичку вуза, потом составь шаблон.",
                                         prompt, 8000, max_uses=5)
        else:
            llm = make_llm(doc=("template", kind, prompts.TEMPLATE_KINDS[kind]), task="text")
            yield from llm.stream(system, prompt, 8000)
    return stream_response(gen)


@app.post("/api/template_docx")
def template_docx(body: dict):
    kind = body.get("kind", "coursework")
    name = prompts.TEMPLATE_KINDS.get(kind, "Шаблон")
    text = re.sub(r"\n*===\s*ИСТОЧНИКИ\s*===[\s\S]*$", "", body.get("text", ""))
    data = build_template_docx(kind, name, text, title_from_profile(), load_settings()["format"])
    f = unique_path(f"Шаблон. {name}")
    f.write_bytes(data)
    return {"path": str(f), "filename": f.name}


# ---------- история версий ----------
@app.post("/api/history/{kind}/{did}")
def history_add(kind: str, did: str, body: dict):
    ok = HIST.add(kind, did, body["field"], body.get("value"), body.get("label", ""))
    return {"ok": ok}


@app.get("/api/history/{kind}/{did}")
def history_get(kind: str, did: str, field: str = ""):
    if field:
        return {"items": HIST.list(kind, did, field)}
    return {"fields": HIST.list(kind, did)}


@app.post("/api/history/{kind}/{did}/label")
def history_label(kind: str, did: str, body: dict):
    HIST.relabel(kind, did, body["field"], int(body["i"]), str(body.get("label") or "")[:80])
    return {"ok": True}


# ---------- метки версий и умное сравнение ----------
def _snap(kind, did):
    if kind == "project":
        p = load_project(did)
        return {"sections": dict(p["sections"]), "plan": p["plan"], "files": p.get("files") or []}, p
    lab = load_lab(did)
    return {"sections": {"Отчёт": lab.get("report", ""), "Объяснение": lab.get("explain", "")},
            "files": lab.get("files") or []}, lab


def _order(kind, obj):
    return [i["heading"] for i in tu.parse_plan(obj["plan"])] if kind == "project" else ["Отчёт", "Объяснение"]


@app.get("/api/versions/{kind}/{did}")
def versions_list(kind: str, did: str):
    return {"items": HIST.checkpoints(kind, did)}


@app.post("/api/versions/{kind}/{did}")
def versions_add(kind: str, did: str, body: dict = Body(default={})):
    snap, _ = _snap(kind, did)
    vid = HIST.checkpoint(kind, did, str(body.get("label") or "")[:80], snap, auto=bool(body.get("auto")))
    return {"id": vid}


@app.patch("/api/versions/{kind}/{did}/{vid}")
def versions_edit(kind: str, did: str, vid: str, body: dict):
    HIST.checkpoint_edit(kind, did, vid, label=str(body.get("label") or "")[:80], delete=bool(body.get("delete")))
    return {"ok": True}


def _resolve_snap(kind, did, ref):
    if ref in ("", "current", None):
        return _snap(kind, did)[0], "сейчас"
    try:
        v = HIST.checkpoint_get(kind, did, ref)
    except KeyError:
        raise HTTPException(404, "Версия не найдена")
    return v["snap"], v["label"]


def _stamps(snap):
    """Штампов на 1000 слов во всей версии."""
    text = "\n".join((snap.get("sections") or {}).values())
    return tu.stamp_score(text)[1] if text.strip() else 0


@app.post("/api/versions/{kind}/{did}/compare")
def versions_compare(kind: str, did: str, body: dict):
    a, la = _resolve_snap(kind, did, body.get("a"))
    b, lb = _resolve_snap(kind, did, body.get("b"))
    _, obj = _snap(kind, did)
    r = quality.compare(a, b, _order(kind, obj))
    r.update(label_a=la, label_b=lb)
    if kind == "project":
        items = tu.parse_plan(obj["plan"])
        h = _src_heading(items)
        for name, sn in (("refs_before", a), ("refs_after", b)):
            texts = [(k, v) for k, v in (sn.get("sections") or {}).items() if k != h]
            r[name] = len(quality.check_refs(texts, (sn.get("sections") or {}).get(h, "") if h else "")["problems"])
        r["stamps_before"] = _stamps(a)
        r["stamps_after"] = _stamps(b)
    return r


@app.post("/api/versions/{kind}/{did}/{vid}/restore")
def versions_restore(kind: str, did: str, vid: str):
    snap, obj = _snap(kind, did)
    HIST.checkpoint(kind, did, "перед восстановлением", snap, auto=True)
    v = HIST.checkpoint_get(kind, did, vid)["snap"]
    if kind == "project":
        obj["sections"], obj["plan"] = dict(v.get("sections") or {}), v.get("plan", obj["plan"])
        if v.get("files"):
            obj["files"] = v["files"]
        save_project(obj)
    else:
        obj["report"] = (v.get("sections") or {}).get("Отчёт", obj.get("report", ""))
        obj["explain"] = (v.get("sections") or {}).get("Объяснение", obj.get("explain", ""))
        if v.get("files"):
            obj["files"] = v["files"]
        save_lab(obj)
    return {"ok": True}


@app.post("/api/stream/versions_smart")
def stream_versions_smart(body: dict):
    """Умное сравнение: модель смотрит на отличия и отвечает, что стало лучше, что хуже и не пропало ли важное."""
    import difflib
    kind, did = body["kind"], body["id"]
    a, la = _resolve_snap(kind, did, body.get("a"))
    b, lb = _resolve_snap(kind, did, body.get("b"))
    _, obj = _snap(kind, did)
    r = quality.compare(a, b, _order(kind, obj))
    diffs, budget = [], 60000
    for row in r["rows"]:
        if row["status"] == "same":
            continue
        x, y = (a.get("sections") or {}).get(row["heading"], ""), (b.get("sections") or {}).get(row["heading"], "")
        d = "\n".join(difflib.unified_diff(x.split("\n"), y.split("\n"), lineterm="", n=1))
        piece = f"### {row['heading']} ({row['before']} -> {row['after']} слов)\n{d[:8000]}"
        budget -= len(piece)
        if budget < 0:
            diffs.append("... остальные разделы не поместились")
            break
        diffs.append(piece)
    checklist = "\n".join(f"- {c['text']}" for c in (obj.get("checklist") or [])) if kind == "project" else ""
    prompt = prompts.fill(prompts.get("versions_smart"), a=la, b=lb, facts="\n".join(r["warnings"]) or "нет",
                          checklist=checklist or "нет чек-листа", diffs="\n\n".join(diffs) or "отличий нет")

    def gen():
        llm = make_llm(task="review", doc=pdoc(obj) if kind == "project" else ldoc(obj))
        yield from llm.stream("Ты строгий и внимательный научный руководитель. Сравниваешь две версии студенческой работы.", prompt, 3000)
    return stream_response(gen)


# ---------- сокращения и глоссарий ----------
@app.post("/api/projects/{pid}/add_defs")
def add_defs(pid: str, body: dict):
    p = load_project(pid)
    heading = "ТЕРМИНЫ И ОПРЕДЕЛЕНИЯ" if body.get("kind") == "terms" else "ОБОЗНАЧЕНИЯ И СОКРАЩЕНИЯ"
    lines = [l for l in p["plan"].splitlines()]
    if not any(l.strip().upper() == heading for l in lines):
        idx = next((i for i, l in enumerate(lines) if l.strip().upper() in ("ВВЕДЕНИЕ", "АННОТАЦИЯ")), 0)
        if body.get("kind") != "terms":
            # по ГОСТ «Термины» идут перед «Обозначениями»
            t = next((i for i, l in enumerate(lines) if l.strip().upper() == "ТЕРМИНЫ И ОПРЕДЕЛЕНИЯ"), None)
            if t is not None:
                idx = t + 1
        lines.insert(idx, heading)
        p["plan"] = "\n".join(lines)
        save_project(p)
    return {"heading": heading, "plan": p["plan"]}


# ---------- правки по замечаниям ----------
@app.post("/api/stream/remarks_plan")
def stream_remarks_plan(body: dict):
    p = load_project(body["project_id"])
    remarks = (body.get("remarks") or "").strip()
    if not remarks:
        return JSONResponse({"error": "Вставь замечания преподавателя"}, status_code=400)
    todo = tu.writable(tu.parse_plan(p["plan"]))
    heads = "\n".join(f"- {it['heading']}" + ("" if p["sections"].get(it["heading"], "").strip() else " (пустой)") for it in todo)
    prompt = prompts.fill(prompts.get("remarks_plan"), remarks=remarks, headings=heads)
    # замечания преподавателя сразу попадают в память этой работы: следующие разделы их учтут
    with storage.LOCK:
        pm = load_project(body["project_id"])
        have = {m["text"] for m in pm.get("project_memory") or []}
        new = [ln.strip(" -•\t") for ln in remarks.split("\n") if len(ln.strip(" -•\t")) > 8][:10]
        pm["project_memory"] = (pm.get("project_memory") or []) + [{"kind": "remark", "text": t[:300], "on": True, "added": time.strftime("%d.%m.%Y")}
                                                                    for t in new if t[:300] not in have]
        pm["remarks_text"] = remarks[:6000]
        save_project(pm)

    def gen():
        llm = make_llm(doc=pdoc(p), task="text")
        yield from llm.stream(prompts.build_system(dict(eco_p(p), files=[]), include_plan=True), prompt, 3000)
    return stream_response(gen)


@app.post("/api/parse_fixes")
def parse_fixes(body: dict):
    """Замечания по блокам. Название раздела сверяется нестрого («2.1. Реализация» = «2.1 Реализация»),
    а замечания про оформление, программу, титульник и новые главы не теряются."""
    import difflib
    raw = body.get("raw", "")
    known = body.get("headings") or []
    norm = {tu.norm_title(h): h for h in known}
    out, new, unmatched = [], [], []
    extra = {"format": [], "code": [], "title": []}
    for m in re.finditer(r"^[ \t]*===\s*(FIX|NEW|FORMAT|CODE|TITLE)\s*:?\s*(.*?)\s*===[ \t]*\n([\s\S]*?)(?=^[ \t]*===\s*(?:FIX|NEW|FORMAT|CODE|TITLE)\b|\Z)",
                         raw, re.M | re.I):
        tag, arg, text = m.group(1).upper(), m.group(2).strip(), " ".join(re.sub(r"^\s*Что (сделать|написать):\s*", "", m.group(3).strip(), flags=re.I).split())
        if not text and tag != "NEW":
            continue
        if tag == "FIX":
            h = arg if arg in known else norm.get(tu.norm_title(arg))
            if not h and norm:
                best = difflib.get_close_matches(tu.norm_title(arg), list(norm), n=1, cutoff=0.75)
                h = norm[best[0]] if best else None
            if h:
                out.append({"heading": h, "instruction": text})
            else:
                unmatched.append({"heading": arg, "instruction": text})
        elif tag == "NEW":
            name, _, after = arg.partition("|")
            new.append({"title": name.strip(), "after": norm.get(tu.norm_title(after.strip()), after.strip()), "instruction": text})
        else:
            extra[tag.lower()].append(text)
    return {"fixes": out, "new": new, "unmatched": unmatched, **extra}


@app.post("/api/stream/section_fix")
def stream_section_fix(body: dict):
    p = load_project(body["project_id"])
    h = body["heading"]
    text = p["sections"].get(h, "")
    prompt = prompts.fill(prompts.get("remarks_fix"), heading=h, instruction=body.get("instruction", ""), text=text or "(раздел пуст, напиши его с учётом замечания)")

    def gen():
        llm = make_llm(doc=pdoc(p), task="text")
        yield from llm.stream(prompts.build_system(eco_p(p)), prompt, min(16000, len(text) // 2 + 3000))
    return stream_response(gen)


@app.post("/api/stream/lab_report_fix")
def stream_lab_report_fix(body: dict):
    lab = load_lab(body["lab_id"])
    prompt = prompts.fill(prompts.get("lab_report_fix"), remarks=body.get("remarks", ""), text=lab["report"],
                          code=prompts.files_block(lab["files"]) or "(кода нет)")

    def gen():
        llm = make_llm(doc=ldoc(lab), task="report")
        yield from llm.stream(prompts.build_lab_system_parts(eco_l(lab)), prompt, 10000)
    return stream_response(gen)


# ---------- импорт готовой работы ----------
@app.post("/api/import_docx")
async def import_work(file: UploadFile = File(...)):
    data = await read_limited(file, "docx")
    try:
        r = docx_tools.import_docx(data, file.filename)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"Не удалось прочитать файл: {e}")
    if not r["plan"].strip():
        raise HTTPException(400, "Не нашёл заголовков разделов. Проверь, что в файле есть ВВЕДЕНИЕ и пронумерованные главы.")
    p = new_project()
    p.update({"topic": r["topic"], "name": r["topic"][:80], "work_type": r["work_type"], "plan": r["plan"],
              "sections": r["sections"]})
    words = sum(len(t.split()) for t in r["sections"].values())
    p["pages"] = max(5, round(words * 7 / 1800))
    save_project(p)
    return {"id": p["id"], "sections": len(r["sections"]), "words": words}


# ---------- проверка оформления ----------
@app.post("/api/check_docx")
async def check_word(file: UploadFile = File(...), fix: str = Form("0")):
    data = await read_limited(file, "docx")
    try:
        issues, stats, fixed = docx_tools.check_docx(data, load_settings()["format"], fix=fix == "1")
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"Не удалось прочитать файл: {e}")
    out = {"issues": issues, "stats": stats, "format": load_settings()["format"]}
    if fixed:
        stem = re.sub(r"\.docx$", "", file.filename or "работа", flags=re.I)
        f = unique_path(f"{stem} исправлено")
        f.write_bytes(fixed)
        out["fixed"] = {"path": str(f), "filename": f.name}
    return out


# ---------- дедлайны ----------
DEADLINES = DATA_DIR / "deadlines.json"


@app.get("/api/deadlines")
def get_deadlines():
    if DEADLINES.exists():
        return json.loads(DEADLINES.read_text(encoding="utf-8"))
    return []


@app.put("/api/deadlines")
def put_deadlines(body: list = Body(...)):
    storage.write_json(DEADLINES, body)
    return {"ok": True}


# ---------- тренажёр защиты ----------
STRICT = {"soft": "мягкая, доброжелательная, с подсказками", "normal": "обычная, как на реальной защите",
          "hard": "строгая, с уточняющими и каверзными вопросами"}


@app.post("/api/stream/trainer")
def stream_trainer(body: dict):
    kind, did = body.get("kind"), body.get("id")
    if kind == "project":
        p = load_project(did)
        todo = tu.writable(tu.parse_plan(p["plan"]))
        dig = f"План:\n{p['plan']}\n\n" + tu.digest(p["sections"], todo, limit=900)
        if p["files"]:
            dig += "\n\nКод программы:\n" + prompts.code_digest(p["files"], 40000)
        topic, wt, doc = p["topic"], p["work_type"], pdoc(p)
    else:
        lab = load_lab(did)
        dig = f"Задание:\n{lab['task']}\n\nКод:\n{prompts.code_digest(lab['files'], 40000)}\n\nОтчёт:\n{lab['report'][:6000]}"
        topic, wt, doc = lab_name(lab), "лабораторная работа", ldoc(lab)
    system = prompts.fill(prompts.get("trainer"), topic=topic, work_type=wt, digest=dig,
                          strictness=STRICT.get(body.get("strictness"), STRICT["normal"]), count=int(body.get("count") or 7))
    msgs = [m for m in body.get("messages", []) if m.get("content", "").strip()]
    if not msgs or msgs[0]["role"] != "user":
        msgs = [{"role": "user", "content": "Здравствуйте, я готов к защите."}] + msgs
    msgs = [{"role": m["role"], "content": m["content"]} for m in msgs]

    def gen():
        llm = make_llm(doc=doc, task="trainer")
        yield from llm.stream(system, msgs, 2500)
    return stream_response(gen)


# ---------- реальные источники ----------
def strip_found_sources(gen):
    for chunk in gen:
        if "=== ИСТОЧНИКИ ===" in chunk:
            chunk = chunk.split("=== ИСТОЧНИКИ ===")[0].rstrip()
            if chunk:
                yield chunk
            return
        yield chunk


# ---------- материалы из скиллов для редактуры и перевода ----------
@app.get("/api/skillmat")
def skillmat_status():
    return {"items": skillmat.status(), "on": load_settings().get("skills") or {}, "repo": skillmat.PAGE}


@app.post("/api/skillmat/{name}/download")
def skillmat_download(name: str):
    if name not in skillmat.SKILLS:
        raise HTTPException(404, "Нет такого набора материалов")
    try:
        r = skillmat.download(name, load_settings().get("proxy"))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"Не удалось скачать с GitHub: {e}")
    return {"ok": True, **r, "chunks": len(skillmat.chunks(name))}


@app.delete("/api/skillmat/{name}")
def skillmat_remove(name: str):
    if name not in skillmat.SKILLS:
        raise HTTPException(404, "Нет такого набора материалов")
    skillmat.remove(name)
    return {"ok": True}
