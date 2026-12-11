# flake8: noqa
"""Часть server.py: Сборка Word, архивы, материалы к защите, поиск в интернете.
Выполняется в пространстве имён server.py (см. SRV_PARTS там), поэтому импорты и общие функции берутся оттуда."""

# ---------- проверка и экспорт ----------
@app.post("/api/stamps")
def stamps(body: dict):
    text = body.get("text", "")
    f = load_settings()["filter"]
    items = tu.find_stamps_custom(text, f)
    hits = sum(i["count"] for i in items)
    per1k = round(hits * 1000 / max(1, len(text.split())), 1)
    return {"hits": hits, "per1k": per1k, "words": len(text.split()), "items": items,
            "spans": tu.find_spans_custom(text, f), "fixed": tu.apply_filter(text, {**f, "fix_dashes": True})}


@app.post("/api/clean")
def clean(body: dict):
    """Применяет стоп-слова, замены, тире и кавычки из настроек. force=true работает даже при выключенной автоочистке."""
    f = load_settings()["filter"]
    raw = body.get("text", "")
    import llm as _llm
    text = _llm.tu_strip_service(raw)  # служебные фразы модели не попадают в работу при любых настройках (SRC-02)
    if not f.get("auto_apply", True) and not body.get("force"):
        return {"text": text, "changed": text != raw}
    out = tu.apply_filter(text, f, sources=bool(body.get("sources")))
    return {"text": out, "changed": out != raw}


OLD_DIR_NAME = "Старые версии"


def keep_old(f: Path):
    """Прошлый файл не удаляется: уезжает в «Старые версии» с датой. Правки, сделанные руками в Word, не пропадут."""
    if not f.exists():
        return f
    old = f.parent / OLD_DIR_NAME
    old.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y-%m-%d %H-%M", time.localtime(f.stat().st_mtime))
    target = old / f"{f.stem} {stamp}{f.suffix}"
    n = 2
    while target.exists():
        target = old / f"{f.stem} {stamp} ({n}){f.suffix}"
        n += 1
    try:
        os.replace(f, target)
        return f
    except OSError:  # файл открыт в Word: пишем рядом под новым именем
        n = 2
        alt = f.with_name(f"{f.stem} ({n}){f.suffix}")
        while alt.exists():
            n += 1
            alt = f.with_name(f"{f.stem} ({n}){f.suffix}")
        return alt


def unique_path(name, ext=".docx", folder=None):
    folder = folder or EXPORTS_DIR
    folder.mkdir(parents=True, exist_ok=True)
    return keep_old(folder / f"{tu.slugify(name)}{ext}")


def leftovers(obj, texts, shots=False):
    """Что осталось недоделанным в готовом файле: схемы без картинок, места под скриншоты, недописанные разделы."""
    figs = obj.get("figures") or {}
    from docx_export import is_result_placeholder
    miss, scr = [], 0
    for it in placeholders(texts):
        f = figs.get(it["key"]) or {}
        if f.get("file") and (FIG_DIR / f["file"]).exists():
            continue
        if f.get("skip"):  # модель сказала «нужен скриншот или фото»: это не готовый рисунок, напоминаем (FIG-01)
            scr += 0 if shots else 1
            continue
        if is_result_placeholder(it["line"]) or re.search(r"окн|скриншот|интерфейс|форм[аы]\b", it["line"], re.I):
            if not shots:
                scr += 1  # в лабе со снимком консоли такие места заполнит скриншот
            continue
        miss.append(it["line"])
    scr += sum(1 for _, t in texts for ln in (t or "").split("\n") if re.match(r"^\s*\[Скриншот", ln, re.I))
    out = []
    if miss:
        out.append(f"{len(miss)} {plural_ru(len(miss), 'схема не нарисована', 'схемы не нарисованы', 'схем не нарисовано')}: "
                   + "; ".join(m.strip("[]")[:60] for m in miss[:3]) + ("…" if len(miss) > 3 else ""))
    if scr:
        out.append(f"{scr} {plural_ru(scr, 'место', 'места', 'мест')} под скриншот: вставь снимки в Word вместо жёлтых строк")
    unf = [h for h, t in texts if "⟦раздел не дописан⟧" in (t or "")]
    if unf:
        out.append("не дописаны разделы: " + ", ".join(unf[:3]))
    return out


def plural_ru(n, one, few, many):
    n = abs(int(n)) % 100
    return many if 11 <= n <= 14 else one if n % 10 == 1 else few if 2 <= n % 10 <= 4 else many


@app.post("/api/projects/{pid}/export")
def export_project(pid: str):
    p = load_project(pid)
    items = tu.parse_plan(p["plan"])
    if not items:
        raise HTTPException(400, "Сначала составь план")
    data = render_work(p, items)
    f = unique_path(p["name"] or p["topic"])
    f.write_bytes(data)
    texts = [(it["heading"], p["sections"].get(it["heading"], "")) for it in items]
    empty = [it["heading"] for it in tu.writable(items) if not p["sections"].get(it["heading"], "").strip()]
    warn = leftovers(p, texts)
    if empty:
        warn.append(f"пустых разделов: {len(empty)} ({', '.join(empty[:3])}{'…' if len(empty) > 3 else ''})")
    return {"path": str(f), "filename": f.name, "warnings": warn}


@app.post("/api/export_text")
def export_text(body: dict):
    f = unique_path(body.get("name") or "Переписанный текст")
    f.write_bytes(build_plain_docx(body.get("text", ""), load_settings()["format"]))
    return {"path": str(f), "filename": f.name}


@app.get("/api/download")
def download(name: str):
    f = (EXPORTS_DIR / name).resolve()
    if EXPORTS_DIR.resolve() not in f.parents or not f.is_file():
        raise HTTPException(404)
    return FileResponse(f, filename=f.name)


@app.post("/api/open")
def open_path(body: dict):
    target = Path(body.get("path") or EXPORTS_DIR).resolve()
    allowed = [APP_DIR, BACKUPS.folder().resolve()]
    if not any(a == target or a in target.parents for a in allowed):
        raise HTTPException(400)
    try:
        if body.get("folder") and target.is_file() and sys.platform.startswith("win"):
            subprocess.Popen(["explorer", "/select,", str(target)])  # открыть папку и выделить файл
            return {"ok": True}
        if body.get("folder") and target.is_file():
            target = target.parent
        if sys.platform.startswith("win"):
            os.startfile(str(target))  # noqa: S606
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(target)])
        else:
            subprocess.Popen(["xdg-open", str(target)])
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "message": str(e)}
    return {"ok": True}


# ---------- промпты ----------
@app.get("/api/prompts")
def get_prompts():
    return prompts.all_prompts()


@app.put("/api/prompts")
def put_prompts(body: dict):
    prompts.save(body)
    return prompts.all_prompts()



# ---------- архивы ----------
def make_zip(filename, entries):
    """entries: [(путь внутри архива, bytes)]. Сохраняет в «Готовые работы»."""
    f = EXPORTS_DIR / filename
    if f.exists():
        try:
            f.unlink()
        except OSError:
            f = EXPORTS_DIR / f"{f.stem} {time.strftime('%H%M%S')}.zip"
    with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
        for arc, data in entries:
            z.writestr(arc.replace("\\", "/"), data)
    return {"path": str(f), "filename": f.name, "count": len(entries)}


def code_layout(files, title="", language=""):
    """Файлы кода в том виде, как они лягут в папку: для C# готовый проект Visual Studio (.sln и .csproj)."""
    if title and load_settings()["code"].get("vs_project", True) and codetools.lang_of(files, language) == "csharp":
        return [{"name": n, "content": c} for n, c in codetools.vs_files(files, title)]
    return files


def code_entries(files, notes, prefix="", title="", language=""):
    def enc(f):
        bom = Path(f["name"]).suffix.lower() in (".c", ".cpp", ".cc", ".h", ".hpp", ".cxx", ".cs") and not f["content"].startswith("\ufeff")
        return (("\ufeff" if bom else "") + f["content"]).encode("utf-8")
    import labkit
    files, defense = labkit.defense_notes(files)  # метки [сложно] уходят из кода в «Подготовку к защите»
    out = []
    for f in code_layout(files, title, language):
        real = office.materialize(f) if office.is_spec(f["name"]) else None
        out.append((f"{prefix}{safe_rel(real[0] if real else f['name']).as_posix()}", real[1] if real else enc(f)))
    paths = [n[len(prefix):] for n, _ in out]
    # инструкция по шаблону из того, что реально лежит в архиве; текст модели только если шаблон не подошёл
    instr = labkit.run_instructions(paths, files, title) or (notes or "").strip()
    if instr and not any(Path(f["name"]).name.lower().startswith("readme") for f in files):
        out.append((f"{prefix}Как запустить.txt", instr.encode("utf-8")))
    if defense:
        out.append((f"{prefix}Подготовка к защите.txt", defense.encode("utf-8")))
    return out


def slide_meta(t, topic, work_type="", discipline=""):
    """Данные титульного слайда: вуз целиком, кафедра, кто выполнил, руководитель, город и год (пустой год = текущий)."""
    t = t or {}
    uni = [x.strip() for x in (t.get("university") or "").strip().splitlines() if x.strip()]
    year = str(t.get("year") or "").strip() or time.strftime("%Y")
    return {"topic": topic, "student": t.get("student", ""), "group": t.get("group", ""),
            "supervisor": t.get("supervisor", ""), "supervisor_title": t.get("supervisor_title", ""),
            "university": " ".join(uni[-2:]) if uni else "", "department": t.get("department", ""),
            "gender": t.get("gender", ""), "work_type": work_type, "discipline": discipline,
            "city_year": tu.city_year(t.get("city"), year, bool(t.get("city_comma")))}


def slide_images(p):
    """Готовые картинки работы для слайдов: нарисованные схемы и скриншоты программы."""
    out = []
    for key, f in (p.get("figures") or {}).items():
        if f and f.get("file") and (FIG_DIR / f["file"]).exists():
            out.append((f.get("caption") or key.split("#")[0], FIG_DIR / f["file"]))
    for sh in p.get("shots") or []:
        name = sh.get("file") if isinstance(sh, dict) else sh
        if name and (SHOTS_DIR / name).exists():
            out.append(((sh.get("caption") if isinstance(sh, dict) else "") or "Скриншот программы", SHOTS_DIR / name))
    return out


def project_meta(p):
    m = slide_meta(title_merged(p["title"]), p["topic"], p.get("work_type", ""), p.get("discipline", ""))
    m["images"] = slide_images(p)
    return m


def render_work(p, items):
    p = dict(p, title=title_merged(p.get("title")))
    e, fmt = p["export"], load_settings()["format"]
    if p["work_type"] == prompts.ARTICLE:
        # требования журнала важнее оформления курсовых: поля, кегль, интервал и отступ берём из них
        req = tu.parse_format_req((p.get("article") or {}).get("journal_req", ""))
        fmt = {**fmt, **{k: v for k, v in sample_format("article").items() if k in fmt}}
        return build_article_docx(p, items, fmt=dict(fmt, **req), fix=e.get("fix", True), fig_dir=DATA_DIR / "figures")
    frame = project_frame(p)
    smp = sample_format("course")  # оформление из образца курсовой в «Моих данных», если он загружен
    if smp:
        fmt = {**fmt, **{k: v for k, v in smp.items() if k in fmt}}
    return build_docx(p, items, fix=e.get("fix", True), title=e.get("title", True), toc=e.get("toc", True), fmt=fmt,
                      fig_dir=DATA_DIR / "figures", frame=frame, title_tpl=None if frame else sample_title_tpl("course"))


def project_frame(p):
    """Данные рамки и штампа по ГОСТ 2.104 или None, если рамка в экспорте выключена."""
    e = p["export"]
    frame = None
    if e.get("frame"):
        t = p.get("title") or {}
        frame = {"designation": e.get("designation") or "КП.000.000 ПЗ", "title": p["topic"], "doc_name": "Пояснительная записка",
                 "student": t.get("student", ""), "supervisor": t.get("supervisor", ""), "norm": e.get("norm", ""), "head": e.get("head", ""),
                 "org": e.get("org") or " ".join(x for x in ("КубГТУ" if "кубан" in (t.get("university") or "").lower() else "",
                                                               f"гр. {t['group']}" if t.get("group") else "") if x), "lit": "У"}
    return frame


def project_doc_entries(p, with_main=True, with_extras=True, with_slides=True):
    fmt = load_settings()["format"]
    out = []
    items = tu.parse_plan(p["plan"])
    if with_main and items:
        out.append((f"{p['work_type']}. {tu.slugify(p['name'] or p['topic'])[:70]}.docx", render_work(p, items)))
    if with_slides and p.get("slides"):
        out.append((f"Презентация. {tu.slugify(p['name'] or p['topic'])[:70]}.pptx",
                    build_pptx(p["slides"], p.get("slides_theme", "academic"), slides_extra_meta(p, project_meta(p)), p.get("slides_custom"))))
    if with_extras:
        for k, t in p["extras"].items():
            if t.strip():
                out.append((f"Материалы к защите/{EXTRA_TITLES[k]}.docx",
                            build_plain_docx(tu.fix_dashes(t), fmt, heading=EXTRA_TITLES[k].upper())))
    return out


def pack(name, docs, code, mode, docs_label="Документы", code_label="Программа"):
    if not docs and not code:
        raise HTTPException(400, "Нечего упаковывать: нет ни документов, ни кода")
    if mode == "separate":
        out = []
        if docs:
            out.append(make_zip(f"{name} {docs_label}.zip", docs))
        if code:
            out.append(make_zip(f"{name} {code_label}.zip", code))
        return out
    entries = [(f"{docs_label}/{a}", b) for a, b in docs] + [(f"{code_label}/{a}", b) for a, b in code]
    return [make_zip(f"{name}.zip", entries)]


@app.post("/api/projects/{pid}/export_zip")
def project_zip(pid: str, body: dict):
    p = load_project(pid)
    docs = project_doc_entries(p, body.get("doc", True), body.get("extras", True), body.get("slides", True))
    code = code_entries(p["files"], p["notes"], title=p.get("name") or p["topic"], language="") if body.get("code", True) else []
    return {"archives": pack(tu.slugify(p["name"] or p["topic"])[:80], docs, code, body.get("mode", "all"))}


# ---------- материалы к защите ----------
@app.post("/api/stream/extra")
def stream_extra(body: dict):
    p = load_project(body["project_id"])
    kind = body["kind"]
    if kind not in p["extras"]:
        return JSONResponse({"error": "Неизвестный тип"}, status_code=400)
    todo = tu.writable(tu.parse_plan(p["plan"]))
    dig = tu.digest(p["sections"], todo, limit=900) or "(текст работы ещё не написан, опирайся на план)\n" + p["plan"]
    prompt = prompts.extra_prompt(kind, p, dig)
    minutes = int(body.get("minutes") or 0)
    slides = p.get("slides") or []
    if kind == "defense_speech":
        if minutes:
            prompt = prompt.replace("на 5-7 минут", f"на {minutes} мин")
            prompt += f"\n\nДлина: около {minutes * 120} слов ({minutes} мин устной речи), не больше."
        if slides:  # речь идёт строго по готовым слайдам, тогда «на следующем слайде» указывает куда нужно
            prompt += "\n\nПрезентация уже готова. Веди речь строго по её слайдам и по порядку, перед каждым куском пиши «[Слайд N]»:\n" + \
                "\n".join(f"{i + 1}. {sl.get('title', '')}" for i, sl in enumerate(slides))
    if kind == "slides_plan" and slides:
        prompt += "\n\nПрезентация уже сделана, план должен совпадать с ней слайд в слайд:\n" + \
            "\n".join(f"{i + 1}. {sl.get('title', '')}: {'; '.join(sl.get('bullets', [])[:4])}" for i, sl in enumerate(slides))

    def gen():
        llm = make_llm(doc=pdoc(p), task="text")
        yield from llm.stream(prompts.build_system(dict(eco_p(p), files=[]), include_plan=True), prompt, 6000)
    return stream_response(gen)


EXTRA_TITLES = {"defense_speech": "Текст выступления на защите", "defense_questions": "Вопросы и ответы к защите",
                "slides_plan": "План презентации"}


@app.post("/api/projects/{pid}/export_extra")
def export_extra(pid: str, body: dict):
    p = load_project(pid)
    kind = body["kind"]
    text = p["extras"].get(kind, "")
    if not text.strip():
        raise HTTPException(400, "Сначала сгенерируй текст")
    f = unique_path(f"{EXTRA_TITLES[kind]}. {p['name'] or p['topic']}"[:90])
    f.write_bytes(build_plain_docx(tu.fix_dashes(text), load_settings()["format"], heading=EXTRA_TITLES[kind].upper()))
    return {"path": str(f), "filename": f.name}


# ---------- поиск в интернете ----------
@app.post("/api/stream/search")
def stream_search(body: dict):
    kind = body.get("kind")
    obj = None
    if kind == "search_manual":
        obj = load_project(body["id"])
    elif kind == "search_lab":
        obj = load_lab(body["id"])
    elif kind != "search_requirements":
        return JSONResponse({"error": "Неизвестный поиск"}, status_code=400)
    load_settings()
    prompt = prompts.search_prompt(kind, obj)
    url = str(body.get("url") or "").strip()
    if re.match(r"^https?://\S+$", url):
        # ссылка в сообщении пользователя: только такие адреса web_fetch имеет право открыть
        prompt += (f"\n\nСначала прочитай целиком эту страницу или PDF (инструмент web_fetch) и опирайся на неё в первую очередь: {url}\n"
                   "Если страница не открылась, так и напиши и продолжай поиском.")
    sdoc = pdoc(obj) if kind == "search_manual" else ldoc(obj) if kind == "search_lab" else None

    def gen():
        llm = make_llm("search_model", doc=sdoc)
        yield from llm.search_stream(prompts.SEARCH_SYSTEM, prompt, 6000, max_uses=int(body.get("max_uses") or 6))
    return stream_response(gen)
