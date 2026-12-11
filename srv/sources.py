# flake8: noqa
"""Часть server.py: Научные базы, проверка ссылок, проверка качества для очереди.
Выполняется в пространстве имён server.py (см. SRV_PARTS там), поэтому импорты и общие функции берутся оттуда."""

# ---------- научные базы и проверка ссылок ----------
def _src_heading(items):
    return next((i["heading"] for i in items if i["kind"] == "sources"), None)


@app.post("/api/projects/{pid}/sources_db")
def project_sources_db(pid: str, body: dict = Body(default={})):
    """Кандидаты в список литературы из OpenAlex и КиберЛенинки: бесплатно, без модели, у каждого ссылка или DOI."""
    p = load_project(pid)
    qs = [q for q in (body.get("queries") or []) if str(q).strip()]
    if not qs:
        items = tu.parse_plan(p["plan"])
        heads = [re.sub(r"^\d+(\.\d+)*\s*", "", i["heading"]) for i in items if i["kind"] in ("chapter", "sub")][:3]
        qs = [p["topic"]] + heads
    since = body.get("since") or (int(time.strftime("%Y")) - 7)
    rows, errors = sources_db.search(qs, int(body.get("count") or 30), since, load_settings()["proxy"])
    return {"items": rows, "errors": errors, "queries": qs}


@app.post("/api/projects/{pid}/sources_apply")
def project_sources_apply(pid: str, body: dict):
    """Выбранные записи становятся списком литературы (старый уходит в историю версий)."""
    p = load_project(pid)
    h = _src_heading(tu.parse_plan(p["plan"]))
    if not h:
        raise HTTPException(400, "В плане нет списка литературы")
    entries = [str(e).strip() for e in body.get("entries") or [] if str(e).strip()]
    if not entries:
        raise HTTPException(400, "Ничего не выбрано")
    if body.get("append") and p["sections"].get(h, "").strip():
        old = quality.source_lines(p["sections"][h])
        start = max(old) if old else 0
        text = p["sections"][h].rstrip() + "\n" + "\n".join(f"{start + i + 1}. {e}" for i, e in enumerate(entries))
    else:
        text = "\n".join(f"{i + 1}. {e}" for i, e in enumerate(entries))
    HIST.add("project", p["id"], f"sections:{h}", p["sections"].get(h, ""), "до вставки из научных баз")
    p["sections"][h] = text
    save_project(p)
    return {"heading": h, "text": text}


@app.post("/api/projects/{pid}/sources_verify")
def project_sources_verify(pid: str, body: dict = Body(default={})):
    """SRC-01: каждую запись списка сверяем с каталогами (Crossref, Google Книги, Open Library, OpenAlex).
    mark=true: неподтверждённым записям в тексте дописывается пометка, подтверждённым она снимается."""
    p = load_project(pid)
    h = _src_heading(tu.parse_plan(p["plan"]))
    if not h or not p["sections"].get(h, "").strip():
        raise HTTPException(400, "Список литературы пуст")
    lines = quality.source_lines(p["sections"][h])
    cache = p.get("src_check") or {}
    res = srcverify.verify_all([f"{n}. {t}" for n, t in sorted(lines.items())], load_settings()["proxy"], cache)
    keep = {r["key"] for r in res}
    p["src_check"] = {k: v for k, v in cache.items() if k in keep}
    if body.get("mark"):
        bad = {r["key"] for r in res if r["status"] in ("missing",)}
        out = []
        for line in p["sections"][h].split("\n"):
            m = re.match(r"^\s*(\d+)[.)]\s+(\S.*)$", line)
            if m:
                k = srcverify.key(f"{m.group(1)}. {m.group(2)}")
                clean = line.replace(" " + srcverify.MARK, "").replace(srcverify.MARK, "").rstrip()
                line = clean + (" " + srcverify.MARK if k in bad else "")
            out.append(line)
        new = "\n".join(out)
        if new != p["sections"][h]:
            HIST.add("project", p["id"], f"sections:{h}", p["sections"][h], "до пометки неподтверждённых источников")
            p["sections"][h] = new
    save_project(p)
    counts = {s: sum(1 for r in res if r["status"] == s) for s in ("ok", "partial", "url", "missing", "offline")}
    return {"items": [{k: r.get(k) for k in ("entry", "status", "source", "link", "note", "found", "tried")} for r in res],
            "counts": counts, "heading": h, "text": p["sections"][h]}


def src_check_summary(p):
    """Для Центра качества: итог последней сверки по текущему списку литературы."""
    h = _src_heading(tu.parse_plan(p["plan"]))
    lines = quality.source_lines(p["sections"].get(h, "") if h else "")
    if not lines:
        return None
    cache = p.get("src_check") or {}
    got = [cache.get(srcverify.key(f"{n}. {t}")) for n, t in sorted(lines.items())]
    return {"total": len(lines), "checked": sum(1 for g in got if g and g.get("status") != "offline"),
            "missing": [n for (n, _), g in zip(sorted(lines.items()), got) if g and g["status"] == "missing"],
            "partial": [(n, g.get("note", "")) for (n, _), g in zip(sorted(lines.items()), got) if g and g["status"] == "partial" and not g.get("conflicts")],
            "conflicts": [(n, g["conflicts"]) for (n, _), g in zip(sorted(lines.items()), got) if g and g.get("conflicts")],
            "unavailable": sum(1 for g in got if g and g.get("status") == "offline"),
            "std": {n: srcverify.std_status(g) for (n, _), g in zip(sorted(lines.items()), got) if g},
            "marked": sum(1 for t in lines.values() if srcverify.MARK in t)}


@app.get("/api/projects/{pid}/source_report")
def project_source_report(pid: str):
    """2.3.4 Source Verification Report: сколько источников, сверено, неполных, недоступных, возможно не по теме, что проверить руками."""
    import srcreport
    p = load_project(pid)
    items = tu.parse_plan(p["plan"])
    h = _src_heading(items)
    lines = quality.source_lines(p["sections"].get(h, "") if h else "")
    texts = [(i["heading"], p["sections"].get(i["heading"], "")) for i in tu.writable(items) if i["heading"] != h]
    refs = quality.check_refs(texts, p["sections"].get(h, "") if h else "") if lines else {}
    r = srcreport.build(p, lines, p.get("src_check") or {}, refs, p.get("link_check") or {})
    r["has_list"] = bool(h)
    return r


@app.post("/api/projects/{pid}/source_links")
def project_source_links(pid: str):
    """Проверка, открываются ли ссылки из списка литературы. По кнопке: в сеть уходят только сами адреса."""
    import srcreport
    p = load_project(pid)
    h = _src_heading(tu.parse_plan(p["plan"]))
    urls = srcreport.URL_RE.findall(p["sections"].get(h, "") if h else "")
    if not urls:
        raise HTTPException(400, "В списке литературы нет ссылок")
    res = srcreport.check_links(urls, load_settings()["proxy"], cache=p.get("link_check") or {})
    with storage.LOCK:
        cur = load_project(pid)
        cur["link_check"] = {u: v for u, v in res.items() if u in set(urls)}
        storage.write_json(ppath(pid), cur)  # без смены «updated»: текст работы не менялся
    bad = [u for u in urls if not res[u]["ok"]]
    return {"checked": len(set(urls)), "broken": len(set(bad))}


@app.get("/api/projects/{pid}/refs_check")
def project_refs_check(pid: str):
    p = load_project(pid)
    items = tu.parse_plan(p["plan"])
    h = _src_heading(items)
    texts = [(i["heading"], p["sections"].get(i["heading"], "")) for i in tu.writable(items) if i["heading"] != h]
    r = quality.check_refs(texts, p["sections"].get(h, "") if h else "")
    r["numbering"] = quality.check_numbering(texts)
    return r


@app.post("/api/projects/{pid}/refs_renumber")
def project_refs_renumber(pid: str):
    p = load_project(pid)
    items = tu.parse_plan(p["plan"])
    h = _src_heading(items)
    if not h:
        raise HTTPException(400, "В плане нет списка литературы")
    texts = [(i["heading"], p["sections"].get(i["heading"], "")) for i in tu.writable(items) if i["heading"] != h]
    new_texts, new_src = quality.renumber(texts, p["sections"].get(h, ""))
    changed = 0
    for (head, t), (_, old) in zip(new_texts, texts):
        if t != old:
            HIST.add("project", p["id"], f"sections:{head}", old, "до перенумерации ссылок")
            p["sections"][head] = t
            changed += 1
    HIST.add("project", p["id"], f"sections:{h}", p["sections"].get(h, ""), "до перенумерации ссылок")
    p["sections"][h] = new_src
    save_project(p)
    return {"changed": changed}


@app.post("/api/stream/sources_search")
def stream_sources_search(body: dict):
    p = load_project(body["project_id"])
    load_settings()
    prompt = prompts.fill(prompts.get("sources_search"), topic=p["topic"], work_type=p["work_type"],
                          count=body.get("count") or (12 if p["work_type"] == prompts.ARTICLE else 18),
                          today=time.strftime("%d.%m.%Y"), plan=p["plan"])

    count = int(body.get("count") or (12 if p["work_type"] == prompts.ARTICLE else 18))
    prompt += ("\n\nВключай в список только то, что нашёл поиском и можешь подтвердить. По памяти ничего не добавляй: "
               "лучше меньше источников, чем выдуманные выходные данные.")

    def gen():
        llm = make_llm("search_model", doc=pdoc(p))
        acc, found, seen_mark = [], {}, False
        for chunk in llm.search_stream(prompts.SEARCH_SYSTEM + " Ты подбираешь только реально существующие источники.",
                                       prompt, 7000, max_uses=min(15, max(8, count // 2 + 4))):
            acc.append(chunk)
            if not seen_mark:
                if "=== ИСТОЧНИКИ ===" in chunk:
                    seen_mark = True
                    head = chunk.split("=== ИСТОЧНИКИ ===")[0].rstrip()
                    if head:
                        yield head
                else:
                    yield chunk  # список виден по мере написания
        text = "".join(acc)
        body_text, _, tail = text.partition("=== ИСТОЧНИКИ ===")
        for line in tail.splitlines():  # настоящие адреса из поиска сверяем со списком, а не выбрасываем
            if " | " in line:
                t, u = line.rsplit(" | ", 1)
                found[u.strip()] = t.strip()
        entries = source_entries(body_text)
        if entries and found:
            def ok(e):
                if any(u.split("//")[-1].split("/")[0] in e for u in found):
                    return True
                words = set(re.findall(r"[а-яёa-z]{5,}", e.lower()))
                return any(len(words & set(re.findall(r"[а-яёa-z]{5,}", t.lower()))) >= 3 for t in found.values())
            bad = [i + 1 for i, e in enumerate(entries) if not ok(e)]
            with storage.LOCK:
                pp = load_project(p["id"])
                pp["found_sources"] = [{"title": t, "url": u} for u, t in found.items()]
                save_project(pp)
            msg = f"Сверено с результатами поиска: подтверждено {len(entries) - len(bad)} из {len(entries)}."
            if bad:
                msg += f" Проверь вручную пункты: {', '.join(map(str, bad[:15]))}."
            yield f"\n\n[[ИНФО: {msg}]]"
    return stream_response(gen)


# ---------- проверка качества (для очереди) ----------
@app.post("/api/stream/review")
def stream_review(body: dict):
    kind = body.get("kind")
    if kind == "section":
        p = load_project(body["project_id"])
        h = body["heading"]
        todo = tu.writable(tu.parse_plan(p["plan"]))
        alloc = tu.allocate_words(todo, safe_pages(p["pages"]) * CHARS_PER_PAGE)
        prompt = prompts.fill(prompts.get("quality_review"), heading=h, words=alloc.get(h, 400), text=p["sections"].get(h, ""))
        system, doc = (lambda: prompts.build_system(eco_p(p))), pdoc(p)
    elif kind == "report":
        lab = load_lab(body["lab_id"])
        prompt = prompts.fill(prompts.get("quality_review"), heading="Отчёт по лабораторной", words=len(lab["report"].split()),
                              text=lab["report"])
        system, doc = (lambda: prompts.build_lab_system_parts(eco_l(lab))), ldoc(lab)
    elif kind == "code" and body.get("project_id"):
        p = load_project(body["project_id"])  # программа курсового тоже проверяется «как преподаватель»
        task = f"{p['work_type']} «{p['topic']}». Пожелания: {p.get('wishes') or 'нет'}"
        prompt = prompts.fill(prompts.get("code_review"), task=task, code=prompts.code_digest(p["files"], 60000))
        system, doc = (lambda: prompts.build_system(dict(eco_p(p), files=[]), include_plan=True)), pdoc(p)
    else:
        lab = load_lab(body["lab_id"])
        prompt = prompts.fill(prompts.get("code_review"), task=lab["task"] or lab["title"], code=prompts.files_block(lab["files"]))
        system, doc = (lambda: prompts.build_lab_system_parts(eco_l(lab))), ldoc(lab)

    def gen():
        sys_text = system()
        llm = make_llm("style_model", doc=doc, task="review")
        yield from llm.stream(sys_text, prompt, 1500)
    return stream_response(gen)
