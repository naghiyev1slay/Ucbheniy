# flake8: noqa
"""Часть server.py: Объяснение лабы и презентации.
Выполняется в пространстве имён server.py (см. SRV_PARTS там), поэтому импорты и общие функции берутся оттуда."""

# ---------- объяснение лабы для Obsidian ----------
@app.post("/api/stream/lab_explain")
def stream_lab_explain(body: dict):
    lab = load_lab(body["lab_id"])
    prompt = prompts.lab_explain_prompt(lab)
    if body.get("wishes"):
        prompt += f"\n\nДополнительно: {body['wishes']}"

    def gen():
        llm = make_llm(doc=ldoc(lab), task="explain")
        yield from llm.stream(prompts.lab_explain_system(eco_l(lab)), prompt, 9000)
    return stream_response(gen)


# ---------- презентации ----------
@app.get("/api/themes")
def themes():
    import pptx_export
    return [{"id": k, **v, "layout": pptx_export.LAYOUTS.get(k, "bar"),
             "layout_name": pptx_export.LAYOUT_NAMES[pptx_export.LAYOUTS.get(k, "bar")]} for k, v in THEMES.items()]


@app.get("/api/slide_layouts")
def slide_layouts():
    import pptx_export
    return pptx_export.LAYOUT_NAMES


@app.get("/api/slide_fonts")
def slide_fonts():
    import pptx_export
    return pptx_export.FONTS


SLIDES_CUSTOM = {"on": False, "accent": "", "bg": "", "title": "", "text": "", "dark_bg": "", "font": "", "font_title": "",
                 "layout": "", "logo": "", "logo_all": False}
PHOTO_DIR = DATA_DIR / "slide_photos"
PHOTO_DIR.mkdir(parents=True, exist_ok=True)


@app.post("/api/slide_photo")
async def slide_photo(file: UploadFile = File(...)):
    """Своё фото или логотип для слайдов. Любой формат, который открывает Pillow (HEIC тоже), хранится как PNG или JPEG."""
    from PIL import Image
    data = await read_limited(file, "image")
    try:
        try:
            import pillow_heif
            pillow_heif.register_heif_opener()
        except Exception:  # noqa: BLE001
            pass
        im = Image.open(io.BytesIO(data))
        im.load()
    except Exception:  # noqa: BLE001
        raise HTTPException(400, "Это не картинка или формат не поддерживается")
    import hashlib
    h = hashlib.sha1(data, usedforsecurity=False).hexdigest()[:16]
    if max(im.size) > 2400:
        im.thumbnail((2400, 2400))
    jpg = im.mode in ("RGB", "L") and (file.filename or "").lower().endswith((".jpg", ".jpeg", ".heic", ".heif", ".webp"))
    name = f"{h}.{'jpg' if jpg else 'png'}"
    out = PHOTO_DIR / name
    if not out.exists():
        if jpg:
            im.convert("RGB").save(out, quality=90)
        else:
            im.save(out)
    return {"file": name, "name": Path(file.filename or "фото").stem[:80]}


@app.get("/api/slide_photo/{name}")
def slide_photo_get(name: str):
    if not re.fullmatch(r"[0-9a-f]{16}\.(png|jpg)", name) or not (PHOTO_DIR / name).exists():
        raise HTTPException(404, "нет файла")
    return FileResponse(PHOTO_DIR / name)


def slides_extra_meta(o, meta):
    """Своё оформление, фото и титульный слайд для сборки PowerPoint."""
    files = {x.get("file") for x in o.get("slides_photos") or []} | {s.get("pic") for s in o.get("slides") or []}
    c = o.get("slides_custom") or {}
    if c.get("logo"):
        files.add(c["logo"])
    photos = {f: PHOTO_DIR / f for f in files if f and (PHOTO_DIR / f).exists()}
    meta["photos"] = photos
    meta["figs"] = {s["fig"]: FIG_DIR / s["fig"] for s in o.get("slides") or [] if s.get("fig") and (FIG_DIR / s["fig"]).exists()}
    own = [(x.get("name") or "Фото", photos[x["file"]]) for x in o.get("slides_photos") or [] if x.get("file") in photos]
    meta["images"] = own + list(meta.get("images") or [])
    meta["no_title"] = o.get("slides_title") is False
    if o.get("kind") != "deck" and o.get("slides_sources", True) and o.get("plan") is not None:
        src, bad = project_sources(o)
        meta["sources"] = {n: t for n, t in src.items() if n not in bad}
    if c.get("on") and c.get("logo") in photos:
        meta["logo"] = photos[c["logo"]]
    return meta


def new_deck():
    return {"id": uuid.uuid4().hex[:10], "kind": "deck", "created": time.time(), "updated": time.time(),
            "name": "", "topic": "", "purpose": "Доклад на семинаре", "count": 10, "wishes": "", "materials": [],
            "slides": [], "slides_theme": "modern", "slides_wishes": "", "slides_count": 10,
            "slides_title": True, "slides_custom": dict(SLIDES_CUSTOM), "slides_photos": [],
            "title_page": title_from_profile()}


def dpath(did):
    if not did.isalnum():
        raise HTTPException(400, "bad id")
    return DECKS_DIR / f"{did}.json"


def load_deck(did):
    f = dpath(did)
    if not f.exists():
        raise HTTPException(404, "Презентация не найдена")
    d = new_deck()
    try:
        saved = storage.read_json(f)  # с откатом на .bak, как у работ и лаб
    except ValueError:
        raise HTTPException(500, "Файл презентации повреждён. Восстанови его из резервной копии в «Настройках».")
    for k in ("title_page", "slides_custom"):
        v = saved.pop(k, {})
        if isinstance(v, dict):
            d[k].update(v)
    if not isinstance(saved.get("slides", []), list):
        saved.pop("slides")
    d.update(saved)
    return d


def save_deck(d):
    d["updated"] = time.time()
    storage.write_json(dpath(d["id"]), d)


@app.get("/api/decks")
def list_decks():
    out = []
    for f in DECKS_DIR.glob("*.json"):
        try:
            d = new_deck() | json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        out.append({"id": d["id"], "name": d["name"] or d["topic"] or "Без названия", "topic": d["topic"],
                    "purpose": d["purpose"], "slides": len(d["slides"]), "theme": d["slides_theme"], "updated": d["updated"],
                    "status": d.get("status", ""), "grade": d.get("grade", "")})
    out.sort(key=lambda x: -x["updated"])
    return out


@app.post("/api/decks")
def create_deck(body: dict | None = None):
    d = new_deck()
    if body:
        d.update({k: v for k, v in body.items() if k in d and k not in ("id", "kind")})
    save_deck(d)
    return d


@app.get("/api/decks/{did}")
def get_deck(did: str):
    return load_deck(did)


@app.put("/api/decks/{did}")
def put_deck(did: str, body: dict):
    d = load_deck(did)
    HIST.auto_diff("deck", did, d, body, ["slides"])
    d.update({k: v for k, v in body.items() if k in d and k not in ("id", "created", "kind")})
    save_deck(d)
    return {"ok": True}


@app.delete("/api/decks/{did}")
def delete_deck(did: str):
    to_trash("deck", dpath(did))
    return {"ok": True}


@app.post("/api/decks/{did}/material")
async def deck_material(did: str, file: UploadFile = File(...), ocr: int = 0):
    text = await read_upload(file, ocr)
    d = load_deck(did)
    d["materials"].append({"name": file.filename, "text": text[:MANUAL_LIMIT]})
    save_deck(d)
    return {"materials": d["materials"], "empty": len(text.strip()) < 200}


@app.post("/api/stream/slides")
def stream_slides(body: dict):
    count = max(4, min(30, int(body.get("count") or 10)))
    wishes = (body.get("wishes") or "").strip()
    if body.get("project_id"):
        p = load_project(body["project_id"])
        deck_doc = pdoc(p)
        todo = tu.writable(tu.parse_plan(p["plan"]))
        dig = tu.digest(p["sections"], todo, limit=900)
        source = f"План работы:\n{p['plan']}\n\nСодержание работы:\n{dig or '(текст ещё не написан, опирайся на план и тему)'}"
        if p["files"]:
            source += "\n\nФайлы программы: " + ", ".join(f["name"] for f in p["files"])
        purpose = (f"Это презентация к защите работы «{p['work_type']}». Раскрой актуальность, цель и задачи, "
                   "что сделано по главам, результаты и выводы.")
        topic = p["topic"]
        system = lambda: prompts.build_system(dict(eco_p(p), files=[]), include_plan=False)  # noqa: E731
    else:
        d = load_deck(body["deck_id"])
        deck_doc = ("deck", d["id"], d.get("name") or d.get("topic") or "Презентация")
        mats = "\n\n".join(f"Материал «{m['name']}»:\n{m['text'][:30000]}" for m in d["materials"])
        source = mats or "(материалов нет, опирайся на свои знания по теме, только проверенные факты)"
        purpose = f"Назначение: {d['purpose']}." if d["purpose"] else ""
        topic = d["topic"]
        load_settings()
        base = prompts.get("system_role") + "\n\n" + prompts.style_block()
        if prompts.student_info():
            base += "\n\nО студенте:\n" + prompts.student_info()
        system = lambda: base  # noqa: E731
    if not topic.strip():
        return JSONResponse({"error": "Укажи тему презентации"}, status_code=400)
    extra = f"Пожелания к презентации (обязательно учти): {wishes}" if wishes else ""
    o = p if body.get("project_id") else d
    if o.get("slides_title") is False:
        extra += "\nТитульный слайд не нужен: первый слайд сразу по содержанию, тип title не используй."
    own = [x.get("name") for x in o.get("slides_photos") or [] if x.get("name")]
    if own:
        extra += ("\nСтудент загрузил свои фото и картинки. Для каждой сделай слайд image и впиши в «Картинка:» её точное "
                  "название, тогда она встанет на слайд сама:\n" + "\n".join(f"- {c}" for c in own[:20]))
    if body.get("project_id"):
        caps = [c for c, _ in slide_images(p)]
        if caps:
            extra += ("\nГотовые рисунки этой работы (для слайдов image пиши в «Картинка:» точное название одного из них, "
                      "тогда он встанет на слайд сам):\n" + "\n".join(f"- {c}" for c in caps[:15]))
    extra += ("\nОбязательные слайды: титульный; второй «Вопрос доклада» (что исследуем и зачем, одна-две строки); предпоследний "
              "«Выводы» с двумя-тремя тезисами из заметок; источники, если они нужны; финальный. Заголовок слайда не длиннее шести слов. "
              "У каждого содержательного слайда отдельная строка «Вывод: ...» одной фразой: главное, что слушатель должен запомнить.")
    extra += ("\nДля слайдов image без готовой картинки опиши в «Картинка:» схему, которую можно собрать из блоков и стрелок "
              "(например: «схема: пользователь → форма ввода → база данных»). Фото людей и мест не проси, их нет.")
    if body.get("project_id"):
        if o.get("slides_sources", True):
            extra += ("\nКогда опираешься на источник из списка литературы работы, ставь его номер в квадратных скобках, как в тексте "
                      "работы: [3]. Слайд «Источники» добавится сам, отдельно его не делай. Номеров, которых нет в списке, не придумывай.")
    else:
        extra += ("\nЕсли в материале есть список литературы, перед последним слайдом поставь bullets «Источники» с 3-6 главными "
                  "записями из этого списка слово в слово. Если списка нет, такой слайд не делай и источники не выдумывай.")
    sb = prompts.skills_block({"id": deck_doc[1] if isinstance(deck_doc, (tuple, list)) and len(deck_doc) > 1 else ""}, "write", "deck")
    if sb:
        extra += "\n\n" + sb
    prompt = prompts.slides_prompt(topic, count, purpose, source, extra)

    def gen():
        sys_text = system()
        llm = make_llm(doc=deck_doc, task="slides")
        yield from llm.stream(sys_text, prompt, 9000)
    return stream_response(gen)


SLIDE_TEXT_KEYS = ("title", "subtitle", "left_title", "right_title", "image", "notes")


def _o(props, req=()):
    return {"type": "object", "properties": props, "required": list(req), "additionalProperties": False}


_STR, _ARR = {"type": "string"}, {"type": "array", "items": {"type": "string"}}
SLIDES_SCHEMA = _o({"slides": {"type": "array", "items": _o({
    "type": {"type": "string", "enum": ["title", "bullets", "two_columns", "steps", "table", "code", "image", "end"]},
    "title": _STR, "subtitle": _STR, "bullets": _ARR, "left_title": _STR, "left": _ARR, "right_title": _STR, "right": _ARR,
    "table": {"type": "array", "items": _ARR}, "code": _STR, "lang": _STR, "image": _STR, "notes": _STR}, ["type", "title"])}}, ["slides"])
FILES_SCHEMA = _o({"files": {"type": "array", "items": _o({"name": _STR, "content": _STR}, ["name", "content"])},
                   "notes": _STR, "delete": _ARR}, ["files"])


def _repair(kind, raw, doc=None):
    """Ответ модели не разобрался: та же модель раскладывает его по JSON-схеме (structured outputs), ничего не придумывая."""
    llm = make_llm(task="plan", doc=doc or ("repair", kind, "Починка разбора"))
    if kind == "slides":
        task = ("Ниже презентация в свободной форме. Разложи её по слайдам строго по схеме, текст бери как есть, ничего не добавляй. "
                "Первый слайд type=title, последний type=end, таблицы в table (первая строка заголовки), код в code.")
        return llm.complete_json("Ты аккуратно переносишь текст в структуру.", task + "\n\n" + raw[:60000], SLIDES_SCHEMA, 16000).get("slides") or []
    task = ("Ниже ответ с кодом программы. Разложи его по файлам строго по схеме: имя файла с расширением и полный код файла слово в слово, "
            "без изменений и сокращений. Пояснения и инструкцию по запуску положи в notes.")
    r = llm.complete_json("Ты аккуратно переносишь код по файлам, ничего не меняя.", task + "\n\n" + raw[:120000], FILES_SCHEMA, 32000)
    return r


@app.post("/api/repair/files")
def repair_files(body: dict):
    try:
        r = _repair("files", body.get("raw", ""))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, friendly_error(e))
    files = [{"name": f["name"].strip().strip("`*"), "lang": "", "content": f["content"]} for f in r.get("files") or [] if f.get("name") and f.get("content")]
    return {"files": files, "notes": r.get("notes", ""), "delete": r.get("delete") or []}


@app.post("/api/parse_slides")
def api_parse_slides(body: dict):
    slides = parse_slides(body.get("raw", ""))
    want = int(body.get("expected") or 0)
    if body.get("repair") and body.get("raw", "").strip() and (not slides or (want and len(slides) < want * 0.6)):
        try:  # разбор по меткам дал мало слайдов: раскладываем по JSON-схеме
            fixed = _repair("slides", body["raw"])
            base = {k: "" for k in ("title", "subtitle", "left_title", "right_title", "code", "lang", "image", "notes")} | {"bullets": [], "left": [], "right": [], "table": []}
            fixed = [base | {k: v for k, v in sl.items() if v is not None} for sl in fixed]
            if len(fixed) > len(slides):
                slides = fixed
        except Exception:  # noqa: BLE001
            pass
    f = load_settings()["filter"]
    if f.get("auto_apply", True):
        for s in slides:
            for k in SLIDE_TEXT_KEYS:
                s[k] = tu.apply_filter(s[k], f) if s[k] else s[k]
            for k in ("bullets", "left", "right"):
                s[k] = [tu.apply_filter(x, f) for x in s[k]]
    return {"slides": slides}


def save_pptx(name, data):
    f = EXPORTS_DIR / f"{tu.slugify(name)[:90]}.pptx"
    try:
        f.write_bytes(data)
    except OSError:
        f = EXPORTS_DIR / f"{tu.slugify(name)[:80]} {time.strftime('%H%M%S')}.pptx"
        f.write_bytes(data)
    import pptx_export as _px
    warn = [f"{x['where']}: {x['title']}" for x in _px.LAST_LAYOUT]  # автопроверка готового файла
    return {"path": str(f), "filename": f.name, "layout": _px.LAST_LAYOUT[:], "warnings": warn}


def _store_layout(o, saver, res):
    o = dict(o)
    o.setdefault("quality_run", {})
    o["quality_run"] = dict(o["quality_run"] or {}, layout=res.get("layout") or [])
    saver(o)
    return res


@app.post("/api/projects/{pid}/pptx")
def project_pptx(pid: str):
    p = load_project(pid)
    if not p["slides"]:
        raise HTTPException(400, "Сначала создай слайды")
    res = save_pptx(f"Презентация {p['name'] or p['topic']}",
                    build_pptx(p["slides"], p["slides_theme"], slides_extra_meta(p, project_meta(p)), p.get("slides_custom")))
    return _store_layout(load_project(pid), save_project, res)


@app.post("/api/decks/{did}/pptx")
def deck_pptx(did: str):
    d = load_deck(did)
    if not d["slides"]:
        raise HTTPException(400, "Сначала создай слайды")
    meta = slides_extra_meta(d, slide_meta(d["title_page"], d["topic"]))
    res = save_pptx(f"Презентация {d['name'] or d['topic']}", build_pptx(d["slides"], d["slides_theme"], meta, d.get("slides_custom")))
    return _store_layout(load_deck(did), save_deck, res)


# ---------- PPT-03, AI-02: схемы для слайдов с картинкой по описанию ----------
def _slides_owner(kind, did):
    if kind == "project":
        p = load_project(did)
        return p, slides_extra_meta(p, project_meta(p)), save_project, pdoc(p)
    d = load_deck(did)
    return d, slides_extra_meta(d, slide_meta(d["title_page"], d["topic"])), save_deck, ("deck", d["id"], d.get("name") or d.get("topic") or "Презентация")


def project_sources(p):
    """Список литературы проекта {номер: запись} и номера неподтверждённых записей (пометка или сверка «не найдено»)."""
    h = _src_heading(tu.parse_plan(p["plan"]))
    lines = quality.source_lines(p["sections"].get(h, "") if h else "")
    cache = p.get("src_check") or {}
    bad = {n for n, t in lines.items() if srcverify.MARK in t or (cache.get(srcverify.key(f"{n}. {t}")) or {}).get("status") == "missing"}
    return {n: t.replace(srcverify.MARK, "").strip() for n, t in lines.items()}, bad


@app.get("/api/slides/unfilled")
def slides_unfilled(kind: str, id: str):
    """Проверка перед сборкой: пустые слайды с картинкой (PPT-03) и ссылки [n] на слайдах (PPT-02)."""
    import pptx_export
    o, meta = _slides_owner(kind, id)[:2]
    out = {"slides": [i + 1 for i in pptx_export.unfilled_images(o.get("slides") or [], meta)], "warnings": []}
    if kind == "project":
        src, bad = project_sources(o)
        r = pptx_export.check_links(o.get("slides") or [], src, bad)
        if not src:
            out["warnings"].append("В работе нет списка литературы, слайд «Источники» не добавлен.")
        if r["missing"]:
            out["warnings"].append("На слайдах есть ссылки на номера, которых нет в списке литературы: " + ", ".join(f"[{n}]" for n in r["missing"]) + ".")
        if r["unconfirmed"]:
            out["warnings"].append("Слайды ссылаются на неподтверждённые источники: " + ", ".join(f"[{n}]" for n in r["unconfirmed"]) + ". В слайд «Источники» они не попадут.")
    return out


@app.post("/api/slides/fill_images")
def slides_fill_images(body: dict):
    """Для слайдов с картинкой без фото и без подходящего рисунка рисуется схема по описанию.
    Лимит схем за раз и число повторов ограничены (AI-02), причина каждой неудачи записывается."""
    import pptx_export
    kind, did = body.get("kind", "deck"), body["id"]
    o, meta, saver, doc = _slides_owner(kind, did)
    lim = (load_settings().get("figures") or {})
    max_n, retries = int(body.get("max") or lim.get("slides_max", 6)), max(0, min(3, int(lim.get("retries", 2))))
    todo = pptx_export.unfilled_images(o.get("slides") or [], meta)
    report, start_spend = [], SPEND.month()
    llm = make_llm(task="figure", doc=doc)
    for idx in todo[:max_n]:
        s = o["slides"][idx]
        desc = s.get("image") or s.get("title") or "схема"
        ctx = f"Слайд «{s.get('title', '')}». Тезисы: {'; '.join(s.get('bullets') or [])}. Заметки докладчика: {s.get('notes', '')[:1500]}"
        rec = {"slide": idx + 1, "title": s.get("title", ""), "attempts": 0, "log": [], "status": ""}
        for attempt in range(retries + 1):
            rec["attempts"] = attempt + 1
            try:
                spec = llm.complete_json("Ты рисуешь схемы для слайдов учебной презентации и отвечаешь строго JSON. "
                                         "Если это фото или скриншот, который нельзя собрать из блоков, верни {\"type\":\"skip\"}.",
                                         prompts.fill(prompts.get("figure_spec"), caption=desc, topic=o.get("topic") or "", context=ctx),
                                         diagrams.figure_schema(), 9000)
                if not isinstance(spec, dict) or spec.get("type") in (None, "skip"):
                    rec["status"] = "skip"
                    rec["log"].append("нужно фото или скриншот: загрузи картинку в слайд")
                    break
                png = diagrams.render(spec)
                name = f"slide_{did}_{idx}_{int(time.time() * 1000)}.png"
                (FIG_DIR / name).write_bytes(png)
                o = _slides_owner(kind, did)[0]
                old = o["slides"][idx].get("fig")
                if old:
                    (FIG_DIR / old).unlink(missing_ok=True)
                o["slides"][idx]["fig"] = name
                saver(o)
                rec["status"], rec["file"] = "ok", name
                break
            except Exception as e:  # noqa: BLE001
                msg = friendly_error(e) if not isinstance(e, (ValueError, KeyError)) else f"схема не собралась: {e}"
                rec["log"].append(f"попытка {attempt + 1}: {msg}")
                if attempt == retries:
                    rec["status"], rec["error"] = "error", msg
        report.append(rec)
    left = len(todo) - min(len(todo), max_n)
    spent = round(SPEND.month() - start_spend, 4)
    return {"items": report, "ok": sum(r["status"] == "ok" for r in report), "left": left, "spent": spent,
            "message": f"Схем нарисовано: {sum(r['status'] == 'ok' for r in report)} из {len(report)}" + (f"; ещё {left} по лимиту за раз" if left else "") + (f"; потрачено около ${spent:.3f}" if spent else "")}
