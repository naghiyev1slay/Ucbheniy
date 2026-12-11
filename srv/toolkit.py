# ---------- 2.3.3 «Учебные инструменты»: реестр модулей и сами модули ----------
# Каждый инструмент описан манифестом: что делает, что ему нужно, ходит ли в сеть, статус лицензии и проверка здоровья.
# Внешние программы (Pandoc, JupyterLab, GROBID) не ставятся молча: если их нет, показывается инструкция.
# Материалы пользователя обрабатываются локально; в сеть уходят только явные запросы, и интерфейс говорит, что именно уходит.
import shutil as _shutil
import studykit

TOOLKIT_DIR = DATA_DIR / "toolkit"
LIB_DIR = TOOLKIT_DIR / "library"
STUDY_PATH = TOOLKIT_DIR / "study.json"
LIB_DIR.mkdir(parents=True, exist_ok=True)
LIB_EXT = {".pdf", ".docx", ".pptx", ".txt", ".md"}
PANDOC_EXT = {".odt", ".rtf", ".tex", ".epub", ".html", ".htm"}
TOOL_STATUSES = ("available", "disabled", "missing_dependency", "configuration_required", "unavailable", "blocked_by_compliance")

TOOLS = [
    {"id": "research", "name": "Поиск публикаций", "category": "research", "kind": "api", "open": "#/toolkit/research",
     "description": "Научные статьи по теме из OpenAlex, КиберЛенинки и Semantic Scholar: DOI, год, аннотация, запись по ГОСТ. Найденное добавляется в список литературы работы.",
     "inputs": ["тема или запрос"], "outputs": ["записи по ГОСТ Р 7.0.100", "RIS", "BibTeX"], "deps": [], "network": "required",
     "sends": "только поисковый запрос", "license": "CONDITIONAL", "license_ref": "Semantic Scholar API", "capabilities": ["search", "add_to_sources", "export_bib"]},
    {"id": "library", "name": "Библиотека материалов", "category": "knowledge", "kind": "builtin", "open": "#/toolkit/library",
     "description": "Лекции, методички и статьи в одном месте: поиск по всем файлам с номером страницы, предметы, метки и заметки. Ответ на вопрос по своим материалам со ссылками на страницы.",
     "inputs": ["PDF", "DOCX", "PPTX", "TXT", "MD"], "outputs": ["фрагменты со страницами", "ответ со ссылками"], "deps": ["pypdf"], "network": "none",
     "sends": "по кнопке «Спросить» в Claude уходят найденные фрагменты, не весь файл", "license": "GO", "license_ref": "pypdf", "capabilities": ["import", "search", "ask", "notes"]},
    {"id": "study", "name": "Карточки и тесты", "category": "study", "kind": "builtin", "open": "#/toolkit/study",
     "description": "Карточки из лекций с интервальным повторением, тесты с разбором, план подготовки к экзамену по датам, объяснение темы на трёх уровнях. Экспорт карточек для Anki.",
     "inputs": ["материалы из библиотеки", "работа", "свой текст"], "outputs": ["колоды", "тесты", "план"], "deps": ["ключ Claude"], "network": "required",
     "sends": "выбранный материал в Claude, чтобы составить карточки или тест", "license": "GO", "license_ref": "", "capabilities": ["cards", "srs", "quiz", "plan", "explain", "anki_export"]},
    {"id": "exam", "name": "Тренажёр экзамена", "category": "study", "kind": "builtin", "open": "#/toolkit/exam",
     "description": "Пробный экзамен по своим материалам: вопрос, твой ответ, разбор по критериям и что упущено. Ответы оцениваются только по материалам, пробелы называются прямо.",
     "inputs": ["материалы из библиотеки"], "outputs": ["вопросы", "оценка ответа"], "deps": ["ключ Claude"], "network": "required",
     "sends": "вопрос, твой ответ и найденные фрагменты материалов", "license": "GO", "license_ref": "", "capabilities": ["exam", "grade"]},
    {"id": "mermaid", "name": "Схемы из текста (Mermaid)", "category": "visual", "kind": "builtin", "open": "#/toolkit/diagram",
     "description": "Блок-схемы, UML, ER, последовательности и диаграммы Ганта из текста. Модель пишет код схемы по описанию, рисуется прямо в окне, экспорт в SVG и PNG. ГОСТ-схемы для работ по-прежнему рисует свой рисовальщик.",
     "inputs": ["описание или код Mermaid"], "outputs": ["SVG", "PNG"], "deps": ["static/vendor/mermaid.tiny.js"], "network": "none",
     "sends": "описание схемы в Claude только по кнопке «Нарисовать по описанию»", "license": "GO", "license_ref": "Mermaid", "capabilities": ["render", "generate", "export"]},
    {"id": "charts", "name": "Графики по данным", "category": "visual", "kind": "builtin", "open": "#/toolkit/charts",
     "description": "Таблица значений из Excel или лабы превращается в график с подписями осей, единицами и источником данных. PNG для отчёта.",
     "inputs": ["таблица CSV"], "outputs": ["PNG"], "deps": ["matplotlib"], "network": "none", "sends": "ничего", "license": "GO", "license_ref": "matplotlib",
     "capabilities": ["plot"]},
    {"id": "bib", "name": "Библиография: RIS и BibTeX", "category": "research", "kind": "builtin", "open": "#/toolkit/research",
     "description": "Импорт списка литературы из Zotero, Mendeley, eLibrary (RIS, BibTeX) в работу и экспорт обратно. Только открытые форматы, код Zotero не используется.",
     "inputs": [".ris", ".bib"], "outputs": [".ris", ".bib"], "deps": [], "network": "none", "sends": "ничего", "license": "GO", "license_ref": "Zotero", "capabilities": ["import", "export"]},
    {"id": "workspace", "name": "Предметы", "category": "workspace", "kind": "builtin", "open": "#/toolkit/subjects",
     "description": "Всё по одному предмету рядом: работы, лабораторные, материалы, колоды карточек и дедлайны.",
     "inputs": [], "outputs": [], "deps": [], "network": "none", "sends": "ничего", "license": "GO", "license_ref": "", "capabilities": ["group"]},
    {"id": "jupyter", "name": "JupyterLab", "category": "lab", "kind": "local", "open": "",
     "description": "Код лабы на Python как тетрадь .ipynb и открытие её в JupyterLab, если он установлен. Приложение его не ставит.",
     "inputs": ["лаба на Python"], "outputs": [".ipynb"], "deps": ["jupyter lab"], "network": "none", "sends": "ничего", "license": "GO", "license_ref": "JupyterLab",
     "install": "Поставь JupyterLab сам: в терминале «uv tool install jupyterlab» или «pip install jupyterlab», потом нажми «Проверить».",
     "capabilities": ["export_ipynb", "open"]},
    {"id": "pandoc", "name": "Pandoc", "category": "knowledge", "kind": "local", "open": "",
     "description": "Если установлен, библиотека материалов принимает ещё .odt, .rtf, .tex, .epub и .html. Запускается отдельной программой, в приложение не входит.",
     "inputs": [".odt", ".rtf", ".tex", ".epub", ".html"], "outputs": ["текст"], "deps": ["pandoc"], "network": "none", "sends": "ничего", "license": "CONDITIONAL", "license_ref": "Pandoc",
     "install": "Скачай установщик с pandoc.org/installing.html, поставь и нажми «Проверить». Можно указать путь к pandoc.exe в настройке ниже.",
     "settings": [["pandoc_path", "Путь к pandoc (необязательно)"]], "capabilities": ["convert"]},
    {"id": "grobid", "name": "GROBID", "category": "research", "kind": "service", "open": "",
     "description": "Сервер, который разбирает научный PDF на заголовок, авторов, разделы и список литературы. Приложение подключается к нему по адресу, если ты его запустил.",
     "inputs": ["PDF"], "outputs": ["метаданные", "список литературы"], "deps": ["сервер GROBID"], "network": "optional",
     "sends": "PDF на адрес сервера, который ты укажешь (обычно на этом же компьютере)", "license": "CONDITIONAL", "license_ref": "GROBID",
     "install": "Запусти GROBID отдельно (обычно Docker: docker run -p 8070:8070 grobid/grobid) и впиши адрес, например http://localhost:8070.",
     "settings": [["grobid_url", "Адрес сервера GROBID"]], "capabilities": ["pdf_refs"]},
]
TOOL_BY_ID = {t["id"]: t for t in TOOLS}


def _tk():
    return load_settings().get("toolkit") or {}


def _which_pandoc():
    p = (_tk().get("pandoc_path") or "").strip()
    return p if p and Path(p).exists() else _shutil.which("pandoc")


def _which_jupyter():
    return _shutil.which("jupyter-lab") or _shutil.which("jupyter")


def tool_health(t):
    """Статус без побочных эффектов. Внешний сервис проверяется коротким запросом только по кнопке (check=True)."""
    tk = _tk()
    if t["id"] in (tk.get("disabled") or []):
        return "disabled", "выключен в настройках"
    cands = {c["component_name"]: c for c in _candidates()}
    ref = cands.get(t.get("license_ref") or "")
    if ref and ref["compatibility_status"] not in ("GO", "CONDITIONAL") and ref["usage_mode"] in ("embedded", "vendored", "fork") and not ref.get("approved"):
        return "blocked_by_compliance", f"лицензия {ref['license_expression']}: встраивание запрещено до решения владельца"
    if t["id"] in ("study", "exam") and not (load_settings().get("api_key") or os.environ.get("ANTHROPIC_API_KEY")):
        return "configuration_required", "нужен ключ Claude: «Настройки» → «Claude и AI»"
    if t["id"] == "mermaid" and not (RES_DIR / "static" / "vendor" / "mermaid.tiny.js").exists():
        return "missing_dependency", "нет файла static/vendor/mermaid.tiny.js"
    if t["id"] == "pandoc":
        p = _which_pandoc()
        if not p:
            return "missing_dependency", "Pandoc не найден"
        return "available", p
    if t["id"] == "jupyter":
        j = _which_jupyter()
        return ("available", j) if j else ("missing_dependency", "JupyterLab не найден")
    if t["id"] == "grobid":
        return ("configuration_required", "не указан адрес сервера") if not (tk.get("grobid_url") or "").strip() else ("available", tk["grobid_url"])
    if t["id"] == "charts":
        import importlib.util
        if importlib.util.find_spec("matplotlib") is None:
            return "missing_dependency", "нет matplotlib"
    return "available", ""


def _candidates():
    try:
        return json.loads((RES_DIR / "docs" / "oss_candidates.json").read_text(encoding="utf-8"))["candidates"]
    except (OSError, ValueError, KeyError):
        return []


@app.get("/api/toolkit")
def toolkit_list():
    cands = {c["component_name"]: c for c in _candidates()}
    out = []
    for t in TOOLS:
        st, why = tool_health(t)
        ref = cands.get(t.get("license_ref") or "")
        out.append(t | {"status": st, "status_note": why, "license_detail": ({"name": ref["component_name"], "license": ref["license_expression"],
                        "decision": ref["compatibility_status"], "notes": ref["notes"]} if ref else None)})
    return {"tools": out, "settings": {k: v for k, v in _tk().items()}, "statuses": TOOL_STATUSES,
            "candidates": [{k: c[k] for k in ("component_name", "license_expression", "compatibility_status", "usage_mode", "integration", "decision", "notes", "repository_url", "version_or_commit", "evidence_url", "checked_at")} for c in cands.values()]}


@app.put("/api/toolkit")
def toolkit_settings(body: dict):
    s = load_settings()
    tk = s.setdefault("toolkit", {})
    if "toggle" in body:
        tid, on = body["toggle"].get("id"), bool(body["toggle"].get("on"))
        dis = [x for x in tk.get("disabled") or [] if x != tid]
        if not on and tid in TOOL_BY_ID:
            dis.append(tid)
        tk["disabled"] = dis
    for k in ("grobid_url", "pandoc_path"):
        if k in body:
            v = str(body[k] or "").strip()[:300]
            if k == "grobid_url" and v and not re.match(r"^https?://", v):
                raise HTTPException(400, "Адрес GROBID начинается с http:// или https://")
            tk[k] = v
    for k in ("s2_consent", "jupyter_consent"):
        if k in body:
            tk[k] = bool(body[k])
    write_settings(s)
    return toolkit_list()


@app.post("/api/toolkit/{tid}/check")
def toolkit_check(tid: str):
    t = TOOL_BY_ID.get(tid)
    if not t:
        raise HTTPException(404, "Нет такого инструмента")
    st, why = tool_health(t)
    if tid == "grobid" and st == "available":
        try:
            r = httpx.get(_tk()["grobid_url"].rstrip("/") + "/api/isalive", timeout=5)
            st, why = ("available", "сервер отвечает") if r.status_code == 200 else ("unavailable", f"сервер ответил {r.status_code}")
        except httpx.HTTPError as e:
            st, why = "unavailable", f"сервер не отвечает ({type(e).__name__})"
    if tid in ("pandoc", "jupyter") and st == "available":
        try:
            exe = _which_pandoc() if tid == "pandoc" else _which_jupyter()
            args = [exe, "--version"] if tid == "pandoc" else [exe, "--version"]
            out = subprocess.run(args, capture_output=True, text=True, timeout=20)
            why = (out.stdout or out.stderr).strip().splitlines()[0][:80] if out.returncode == 0 else "не запускается"
            st = "available" if out.returncode == 0 else "unavailable"
        except (OSError, subprocess.SubprocessError) as e:
            st, why = "unavailable", str(e)[:80]
    return {"id": tid, "status": st, "status_note": why}


def _need(tid):
    st, why = tool_health(TOOL_BY_ID[tid])
    if st != "available":
        raise HTTPException(409, f"«{TOOL_BY_ID[tid]['name']}» недоступен: {why}")


# ---------- поиск публикаций ----------
@app.get("/api/research/search")
def research_search(q: str, bases: str = "openalex,cyberleninka", since: str = "", lang: str = "ru"):
    _need("research")
    bs = [b for b in bases.split(",") if b in ("openalex", "cyberleninka", "s2")]
    if "s2" in bs and not _tk().get("s2_consent"):
        raise HTTPException(428, "Для Semantic Scholar нужно согласие: запрос уйдёт на их сервер")
    rows, errors = sources_db.search([q], n=40, since=int(since) if since.isdigit() else None, proxy=load_settings()["proxy"],
                                     bases=tuple(bs) or ("openalex",), lang_ru=lang == "ru")
    return {"items": rows, "errors": errors, "attribution": sources_db.S2_ATTRIBUTION if "s2" in bs else "",
            "note": "Найдены метаданные каталогов. Содержание статьи программа не читала: перед ссылкой открой источник."}


def _src_heading_of(p):
    items = tu.parse_plan(p.get("plan", ""))
    return next((i["heading"] for i in items if i["kind"] == "sources"), None)


@app.post("/api/research/add")
def research_add(body: dict):
    """Добавить найденное в список литературы работы: дубли по DOI и названию пропускаются, нумерация продолжается."""
    p = load_project(body["project_id"])
    h = _src_heading_of(p)
    if not h:
        raise HTTPException(400, "В плане работы нет раздела со списком литературы")
    src = p["sections"].get(h, "") or ""
    lines = quality.source_lines(src)
    have = {re.sub(r"[^\wа-яё]+", "", t.lower())[:60] for t in lines.values()}
    n, added = (max(lines) if lines else 0), []
    for w in body.get("items") or []:
        entry = w.get("gost") or sources_db.gost_entry(w)
        key = re.sub(r"[^\wа-яё]+", "", entry.lower())[:60]
        if any(key[:40] in x or x[:40] in key for x in have) or (w.get("doi") and w["doi"].lower() in src.lower()):
            continue
        n += 1
        added.append(f"{n}. {entry}")
        have.add(key)
    if added:
        HIST.add("project", p["id"], "sections:" + h, src, "до добавления источников из поиска")
        p["sections"][h] = (src.rstrip() + "\n" if src.strip() else "") + "\n".join(added)
        save_project(p)
    return {"added": len(added), "skipped": len(body.get("items") or []) - len(added)}


def _entries_of(p):
    h = _src_heading_of(p)
    out = []
    for _, t in sorted(quality.source_lines(p["sections"].get(h, "") if h else "").items()):
        pr = srcverify.parse(t)
        e = studykit.entry_from_parsed(pr)
        if not e["title"]:
            e["title"] = t[:200]
        out.append(e)
    return out


@app.get("/api/projects/{pid}/bib")
def project_bib(pid: str, fmt: str = "ris"):
    p = load_project(pid)
    es = _entries_of(p)
    data = studykit.to_bibtex(es) if fmt == "bibtex" else studykit.to_ris(es)
    from fastapi.responses import Response
    name = f"sources_{pid}.{'bib' if fmt == 'bibtex' else 'ris'}"
    return Response(data.encode("utf-8"), media_type="text/plain; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.post("/api/projects/{pid}/bib_import")
async def project_bib_import(pid: str, file: UploadFile = File(...)):
    data = (await read_limited(file, "json")).decode("utf-8", "replace")
    es = studykit.bib_parse(data) if file.filename.lower().endswith(".bib") else studykit.ris_parse(data)
    if not es:
        raise HTTPException(400, "В файле не нашлось записей RIS или BibTeX")
    items = [{"title": e["title"], "year": e.get("year"), "doi": e.get("doi", ""), "authors": e.get("authors") or [], "journal": e.get("journal", ""),
              "volume": e.get("volume", ""), "issue": e.get("issue", ""), "pages": e.get("pages", ""), "url": e.get("url", ""),
              "surname_first": True} for e in es]
    return research_add({"project_id": pid, "items": items}) | {"found": len(es)}


# ---------- библиотека материалов ----------
def _lib_index():
    f = LIB_DIR / "index.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    except (OSError, ValueError):
        return []


def _lib_save_index(idx):
    storage.write_json(LIB_DIR / "index.json", idx)


def _lib_doc(did):
    if not re.fullmatch(r"[a-f0-9]{12}", did or ""):
        raise HTTPException(404, "Нет такого материала")
    f = LIB_DIR / f"{did}.json"
    if not f.exists():
        raise HTTPException(404, "Нет такого материала")
    return json.loads(f.read_text(encoding="utf-8"))


def _extract_pages(name, data):
    ext = Path(name).suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader
        r = PdfReader(io.BytesIO(data))
        pages = []
        for i, pg in enumerate(r.pages, 1):
            try:
                t = pg.extract_text() or ""
            except Exception:  # noqa: BLE001  битая страница не валит весь файл
                t = ""
            if t.strip():
                pages.append({"page": i, "label": f"стр. {i}", "text": t})
        return pages, len(r.pages)
    if ext == ".pptx":
        from pptx import Presentation
        prs = Presentation(io.BytesIO(data))
        pages = []
        for i, sl in enumerate(prs.slides, 1):
            t = "\n".join(sh.text_frame.text for sh in sl.shapes if getattr(sh, "has_text_frame", False) and sh.text_frame.text.strip())
            if t.strip():
                pages.append({"page": i, "label": f"слайд {i}", "text": t})
        return pages, len(prs.slides)
    if ext == ".docx":
        from docx import Document
        d = Document(io.BytesIO(data))
        text = "\n".join(p.text for p in d.paragraphs)
        for tb in d.tables:
            text += "\n" + "\n".join(" | ".join(c.text for c in row.cells) for row in tb.rows)
        ch = studykit.chunk_text(text)
        return ch, len(ch)
    if ext in (".txt", ".md"):
        ch = studykit.chunk_text(data.decode("utf-8", "replace"))
        return ch, len(ch)
    if ext in PANDOC_EXT:
        exe = _which_pandoc()
        if not exe:
            raise HTTPException(400, f"Для {ext} нужен Pandoc: «Учебные инструменты» → Pandoc")
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / ("in" + ext)
            src.write_bytes(data)
            out = subprocess.run([exe, str(src), "-t", "plain", "--wrap=none"], capture_output=True, text=True, timeout=120)
            if out.returncode != 0:
                raise HTTPException(400, f"Pandoc не смог прочитать файл: {out.stderr[:200]}")
            ch = studykit.chunk_text(out.stdout)
            return ch, len(ch)
    raise HTTPException(400, "Поддерживаются PDF, DOCX, PPTX, TXT и MD" + (" (плюс .odt, .rtf, .tex, .epub, .html с Pandoc)" if _which_pandoc() else ""))


@app.post("/api/library")
async def library_add(file: UploadFile = File(...), subject: str = Form(""), tags: str = Form("")):
    _need("library")
    data = await read_limited(file, "doc")
    name = Path(file.filename or "file").name[:160]          # только имя: без путей и «..»
    pages, total = _extract_pages(name, data)
    if not pages:
        raise HTTPException(400, "Текст не извлёкся: возможно, это скан. Распознай его через «Фото в текст» и добавь как TXT")
    did = uuid.uuid4().hex[:12]
    doc = {"id": did, "title": Path(name).stem, "file": name, "subject": subject.strip()[:80],
           "tags": [x.strip()[:30] for x in tags.split(",") if x.strip()][:10], "notes": "", "added": time.time(),
           "pages_total": total, "pages": pages, "chars": sum(len(p["text"]) for p in pages)}
    storage.write_json(LIB_DIR / f"{did}.json", doc)
    idx = [x for x in _lib_index() if x["id"] != did]
    idx.insert(0, {k: doc[k] for k in ("id", "title", "file", "subject", "tags", "notes", "added", "pages_total", "chars")} | {"units": len(pages)})
    _lib_save_index(idx)
    return idx[0]


@app.get("/api/library")
def library_list():
    return {"items": _lib_index(), "subjects": sorted({x["subject"] for x in _lib_index() if x.get("subject")})}


@app.get("/api/library/search")
def library_search(q: str, subject: str = ""):
    docs = [_lib_doc(x["id"]) for x in _lib_index() if not subject or x.get("subject") == subject]
    return {"items": studykit.search(docs, q, 20, subject)}


@app.get("/api/library/{did}")
def library_get(did: str):
    return _lib_doc(did)


@app.patch("/api/library/{did}")
def library_edit(did: str, body: dict):
    doc = _lib_doc(did)
    for k, lim in (("title", 160), ("subject", 80), ("notes", 4000)):
        if k in body:
            doc[k] = str(body[k] or "").strip()[:lim]
    if "tags" in body:
        doc["tags"] = [str(x).strip()[:30] for x in (body["tags"] or []) if str(x).strip()][:10]
    storage.write_json(LIB_DIR / f"{did}.json", doc)
    idx = _lib_index()
    for x in idx:
        if x["id"] == did:
            x.update({k: doc[k] for k in ("title", "subject", "tags", "notes")})
    _lib_save_index(idx)
    return {"ok": True}


@app.delete("/api/library/{did}")
def library_delete(did: str):
    _lib_doc(did)
    (LIB_DIR / f"{did}.json").unlink(missing_ok=True)
    _lib_save_index([x for x in _lib_index() if x["id"] != did])
    return {"ok": True}


def _context(q, subject="", doc_ids=None, k=8):
    docs = [_lib_doc(x["id"]) for x in _lib_index() if (not subject or x.get("subject") == subject) and (not doc_ids or x["id"] in doc_ids)]
    hits = studykit.search(docs, q, k, subject)
    by = {d["id"]: d for d in docs}
    frags = []
    for h in hits:
        d = by[h["doc"]]
        page = next((p for p in d["pages"] if p["page"] == h["page"]), None)
        if page:
            frags.append({"ref": f"{d['title']}, {page.get('label') or 'стр. ' + str(page['page'])}", "text": page["text"][:2600], "doc": d["id"], "page": page["page"]})
    return frags


ASK_SCHEMA = {"type": "object", "additionalProperties": False, "properties": {
    "answer": {"type": "string"}, "refs": {"type": "array", "items": {"type": "string"}}, "gaps": {"type": "string"}},
    "required": ["answer", "refs", "gaps"]}


@app.post("/api/library/ask")
def library_ask(body: dict):
    """Ответ строго по найденным фрагментам. Чего нет в материалах, называется в gaps, а не досочиняется."""
    q = str(body.get("q") or "").strip()
    if len(q) < 3:
        raise HTTPException(400, "Сформулируй вопрос")
    frags = _context(q, body.get("subject", ""), body.get("doc_ids"))
    if not frags:
        return {"answer": "", "refs": [], "gaps": "В библиотеке не нашлось подходящих фрагментов. Добавь материалы по этой теме.", "fragments": []}
    ctx = "\n\n".join(f"[{i}] {f['ref']}\n{f['text']}" for i, f in enumerate(frags, 1))
    llm = make_llm(task="text")
    r = llm.complete_json("Ты помогаешь студенту разбираться в его учебных материалах. Отвечаешь строго JSON.",
                          f"Вопрос: {q}\n\nФрагменты материалов:\n{ctx}\n\nОтветь только по этим фрагментам, коротко и понятно. После каждого утверждения "
                          "ставь номер фрагмента в квадратных скобках. refs: подписи использованных фрагментов. gaps: чего в материалах нет для полного ответа "
                          "(пустая строка, если всё есть). Ничего не добавляй от себя.", ASK_SCHEMA, 3000) or {}
    return {"answer": r.get("answer", ""), "refs": r.get("refs") or [], "gaps": r.get("gaps", ""),
            "fragments": [{"n": i, "ref": f["ref"], "doc": f["doc"], "page": f["page"]} for i, f in enumerate(frags, 1)]}


# ---------- карточки, тесты, план, объяснение, экзамен ----------
def _study():
    try:
        return json.loads(STUDY_PATH.read_text(encoding="utf-8")) if STUDY_PATH.exists() else {"decks": {}}
    except (OSError, ValueError):
        return {"decks": {}}


def _study_save(d):
    storage.write_json(STUDY_PATH, d)


def _material(body, limit=60000):
    """Текст для карточек и тестов: материал из библиотеки, раздел работы или вставленный текст. Плюс подпись источника."""
    if body.get("doc_id"):
        d = _lib_doc(body["doc_id"])
        pages = d["pages"]
        if body.get("pages"):
            a, b = body["pages"]
            pages = [p for p in pages if a <= p["page"] <= b]
        return "\n\n".join(f"[{p.get('label')}]\n{p['text']}" for p in pages)[:limit], d["title"], d.get("subject", "")
    if body.get("project_id"):
        p = load_project(body["project_id"])
        items = tu.writable(tu.parse_plan(p.get("plan", "")))
        return "\n\n".join(f"[{i['heading']}]\n{p['sections'].get(i['heading'], '')}" for i in items if (p["sections"].get(i["heading"]) or "").strip())[:limit], \
            p.get("name") or p.get("topic", ""), (p.get("title") or {}).get("discipline", "") if isinstance(p.get("title"), dict) else ""
    t = str(body.get("text") or "")
    if len(t) < 200:
        raise HTTPException(400, "Выбери материал или вставь хотя бы абзац текста")
    return t[:limit], body.get("title") or "Свой текст", body.get("subject", "")


CARDS_SCHEMA = {"type": "object", "additionalProperties": False, "properties": {"cards": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "properties": {"front": {"type": "string"}, "back": {"type": "string"},
                                                                   "hint": {"type": "string"}, "source": {"type": "string"}},
    "required": ["front", "back", "hint", "source"]}}}, "required": ["cards"]}


@app.post("/api/study/cards")
def study_cards(body: dict):
    _need("study")
    text, title, subject = _material(body)
    n = max(5, min(60, int(body.get("n") or 20)))
    llm = make_llm(task="text")
    r = llm.complete_json("Ты составляешь учебные карточки для активного вспоминания. Отвечаешь строго JSON.",
                          f"Составь {n} карточек по материалу «{title}». front: короткий вопрос, на который можно ответить по памяти. back: точный ответ "
                          "1-3 предложения строго по материалу. hint: подсказка, не выдающая ответ. source: метка фрагмента в квадратных скобках из текста "
                          "(например «стр. 4»). Только то, что есть в материале.\n\nМатериал:\n" + text, CARDS_SCHEMA, 8000) or {}
    cards = [c | {"id": uuid.uuid4().hex[:8], "ef": 2.5, "reps": 0, "interval": 0, "due": dt_today()} for c in (r.get("cards") or []) if c.get("front") and c.get("back")]
    if not cards:
        raise HTTPException(502, "Модель не вернула карточки")
    d = _study()
    did = uuid.uuid4().hex[:10]
    d["decks"][did] = {"id": did, "title": body.get("deck_title") or title, "subject": body.get("subject") or subject, "created": time.time(), "cards": cards}
    _study_save(d)
    return d["decks"][did]


def dt_today():
    return time.strftime("%Y-%m-%d")


@app.get("/api/study/decks")
def study_decks():
    d = _study()
    today = dt_today()
    return {"decks": [{k: v for k, v in x.items() if k != "cards"} | {"total": len(x["cards"]), "due": sum(1 for c in x["cards"] if (c.get("due") or "") <= today)}
                      for x in sorted(d["decks"].values(), key=lambda x: -x.get("created", 0))]}


@app.get("/api/study/decks/{did}")
def study_deck(did: str):
    d = _study()
    if did not in d["decks"]:
        raise HTTPException(404, "Нет такой колоды")
    deck = d["decks"][did]
    return deck | {"due_cards": studykit.due_cards(deck["cards"])}


@app.post("/api/study/decks/{did}/grade")
def study_grade(did: str, body: dict):
    d = _study()
    deck = d["decks"].get(did)
    if not deck:
        raise HTTPException(404, "Нет такой колоды")
    card = next((c for c in deck["cards"] if c["id"] == body.get("card")), None)
    if not card:
        raise HTTPException(404, "Нет такой карточки")
    studykit.sm2(card, int(body.get("q", 3)))
    _study_save(d)
    return card


@app.delete("/api/study/decks/{did}")
def study_deck_delete(did: str):
    d = _study()
    d["decks"].pop(did, None)
    _study_save(d)
    return {"ok": True}


@app.get("/api/study/decks/{did}/anki")
def study_anki(did: str):
    deck = _study()["decks"].get(did)
    if not deck:
        raise HTTPException(404, "Нет такой колоды")
    from fastapi.responses import Response
    return Response(studykit.anki_tsv(deck["cards"], deck.get("subject") or "").encode("utf-8"), media_type="text/plain; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="anki_{did}.txt"'})


QUIZ_SCHEMA = {"type": "object", "additionalProperties": False, "properties": {"questions": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "properties": {
        "q": {"type": "string"}, "options": {"type": "array", "items": {"type": "string"}}, "answer": {"type": "integer"},
        "why": {"type": "string"}, "source": {"type": "string"}}, "required": ["q", "options", "answer", "why", "source"]}}}, "required": ["questions"]}


@app.post("/api/study/quiz")
def study_quiz(body: dict):
    _need("study")
    text, title, _ = _material(body)
    n = max(3, min(30, int(body.get("n") or 10)))
    level = {"easy": "простые, на узнавание", "mid": "средние, на понимание", "hard": "сложные, на применение и сравнение"}.get(body.get("level"), "средние, на понимание")
    llm = make_llm(task="text")
    r = llm.complete_json("Ты составляешь тесты по учебному материалу. Отвечаешь строго JSON.",
                          f"Составь {n} вопросов ({level}) по материалу «{title}». У каждого 4 варианта, answer: номер верного с нуля, why: короткий разбор, "
                          "почему верен этот вариант и в чём ловушка остальных. source: метка фрагмента из текста. Только по материалу.\n\nМатериал:\n" + text,
                          QUIZ_SCHEMA, 8000) or {}
    qs = [x for x in (r.get("questions") or []) if len(x.get("options") or []) >= 2 and 0 <= int(x.get("answer", -1)) < len(x["options"])]
    if not qs:
        raise HTTPException(502, "Модель не вернула вопросы")
    return {"title": title, "questions": qs}


@app.post("/api/study/plan")
def study_plan(body: dict):
    topics = body.get("topics") or []
    if isinstance(topics, str):
        topics = [x for x in re.split(r"\n|;", topics)]
    try:
        return studykit.exam_plan(topics, body.get("exam_date"), hours_per_day=float(body.get("hours") or 2))
    except ValueError:
        raise HTTPException(400, "Дата экзамена в формате ГГГГ-ММ-ДД")


@app.post("/api/study/explain")
def study_explain(body: dict):
    _need("study")
    topic = str(body.get("topic") or "").strip()
    if len(topic) < 3:
        raise HTTPException(400, "Напиши тему")
    level = {"simple": "просто, как другу, с бытовым примером", "lecture": "как на хорошей лекции, с терминами и примером",
             "deep": "углублённо: определения, механизм, ограничения, связь с соседними темами"}.get(body.get("level"), "как на хорошей лекции")
    frags = _context(topic, body.get("subject", ""))
    ctx = "\n\n".join(f"[{i}] {f['ref']}\n{f['text'][:1800]}" for i, f in enumerate(frags[:5], 1))
    llm = make_llm(task="text")
    text = llm.complete("Ты объясняешь учебную тему студенту. Пишешь по-русски, коротко и понятно.",
                        f"Объясни тему «{topic}» {level}." + (f"\nОпирайся на материалы студента и ставь номер фрагмента [n] там, где берёшь из них:\n{ctx}" if ctx else
                        "\nМатериалов по теме в библиотеке нет: объясняй по общим знаниям и в конце скажи, что стоит сверить с лекциями.")
                        + "\nВ конце дай 2 вопроса для самопроверки.", 2500)
    return {"text": text, "fragments": [{"n": i, "ref": f["ref"]} for i, f in enumerate(frags[:5], 1)]}


EXAM_Q_SCHEMA = {"type": "object", "additionalProperties": False, "properties": {"question": {"type": "string"}, "source": {"type": "string"}},
                 "required": ["question", "source"]}
EXAM_G_SCHEMA = {"type": "object", "additionalProperties": False, "properties": {
    "score": {"type": "integer"}, "good": {"type": "string"}, "missing": {"type": "string"}, "wrong": {"type": "string"},
    "model_answer": {"type": "string"}, "refs": {"type": "array", "items": {"type": "string"}}},
    "required": ["score", "good", "missing", "wrong", "model_answer", "refs"]}


@app.post("/api/study/exam/question")
def exam_question(body: dict):
    _need("exam")
    idx = [x for x in _lib_index() if not body.get("subject") or x.get("subject") == body["subject"]]
    if not idx:
        raise HTTPException(400, "Сначала добавь материалы по предмету в «Библиотеку материалов»")
    import random
    d = _lib_doc(random.choice(idx)["id"])
    page = random.choice(d["pages"])
    llm = make_llm(task="text")
    r = llm.complete_json("Ты экзаменатор. Отвечаешь строго JSON.",
                          f"По фрагменту материала «{d['title']}» ({page.get('label')}) задай один экзаменационный вопрос, на который можно ответить по этому "
                          f"фрагменту. source: «{d['title']}, {page.get('label')}».\n\n{page['text'][:3000]}", EXAM_Q_SCHEMA, 800) or {}
    return {"question": r.get("question", ""), "source": r.get("source", ""), "doc": d["id"], "page": page["page"]}


@app.post("/api/study/exam/grade")
def exam_grade(body: dict):
    _need("exam")
    q, ans = str(body.get("question") or ""), str(body.get("answer") or "")
    if not ans.strip():
        raise HTTPException(400, "Напиши ответ")
    frags = []
    if body.get("doc") and body.get("page"):
        d = _lib_doc(body["doc"])
        frags = [p for p in d["pages"] if p["page"] == int(body["page"])]
    frags = [{"ref": body.get("source", ""), "text": p["text"][:3000]} for p in frags] or _context(q, body.get("subject", ""), k=4)
    ctx = "\n\n".join(f"[{f['ref']}]\n{f['text'][:2500]}" for f in frags)
    llm = make_llm(task="review")
    r = llm.complete_json("Ты строгий, но справедливый экзаменатор. Оцениваешь только по материалам. Отвечаешь строго JSON.",
                          f"Вопрос: {q}\nОтвет студента: {ans}\n\nМатериалы:\n{ctx}\n\nОцени ответ от 0 до 5 по полноте, точности и терминам. good: что верно. "
                          "missing: что упущено по материалам. wrong: что неверно (пусто, если ничего). model_answer: эталон в 2-4 предложения строго по материалам. "
                          "refs: подписи фрагментов. Если в материалах нет данных для оценки части ответа, так и скажи в missing.", EXAM_G_SCHEMA, 2000) or {}
    r["score"] = max(0, min(5, int(r.get("score") or 0)))
    return r


# ---------- графики по данным ----------
@app.post("/api/charts/plot")
def charts_plot(body: dict):
    _need("charts")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    lines = [ln.strip() for ln in str(body.get("data") or "").strip().splitlines() if ln.strip()]
    # разделитель один на всю таблицу: «Время, мс» в заголовке не должно рваться на два столбца
    sep = "\t" if any("\t" in ln for ln in lines) else ";" if any(";" in ln for ln in lines) else ","
    rows = [[c.strip() for c in ln.split(sep)] for ln in lines]
    if len(rows) < 2:
        raise HTTPException(400, "Нужны хотя бы две строки: заголовок и данные")
    head, body_rows = rows[0], rows[1:]
    try:
        xs = [r[0] for r in body_rows]
        series = [(head[j] if j < len(head) else f"ряд {j}", [float(r[j].replace(",", ".")) for r in body_rows]) for j in range(1, len(head))]
    except (ValueError, IndexError):
        raise HTTPException(400, "Во всех столбцах, кроме первого, должны быть числа. Разделитель: точка с запятой, табуляция или запятая")
    try:
        xnum = [float(x.replace(",", ".")) for x in xs]
    except ValueError:
        xnum = None
    kind = body.get("kind") if body.get("kind") in ("line", "bar", "scatter") else "line"
    fig, ax = plt.subplots(figsize=(7, 4.2), dpi=150)
    for i, (name, ys) in enumerate(series):
        if kind == "bar":
            w = 0.8 / max(1, len(series))
            pos = [k + i * w - 0.4 + w / 2 for k in range(len(xs))]
            ax.bar(pos, ys, width=w, label=name)
            ax.set_xticks(range(len(xs)), xs)
        elif kind == "scatter":
            ax.scatter(xnum or range(len(xs)), ys, label=name, s=18)
        else:
            ax.plot(xnum or range(len(xs)), ys, marker="o", ms=3, label=name)
    if kind != "bar" and not xnum:
        ax.set_xticks(range(len(xs)), xs)
    unit = lambda lab, u: f"{lab}, {u}" if u else lab
    ax.set_xlabel(unit(body.get("x_label") or head[0], body.get("x_unit", "")))
    ax.set_ylabel(unit(body.get("y_label") or (series[0][0] if len(series) == 1 else "значение"), body.get("y_unit", "")))
    ax.grid(alpha=.3)
    if len(series) > 1:
        ax.legend()
    if body.get("source"):
        fig.text(0.01, 0.01, "Источник данных: " + str(body["source"])[:120], fontsize=7, color="#555")
    fig.tight_layout(rect=(0, 0.03 if body.get("source") else 0, 1, 1))
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    return {"png": base64.b64encode(buf.getvalue()).decode(), "caption": f"Рисунок N – {body.get('title') or 'График'}"}


# ---------- схемы Mermaid по описанию ----------
@app.post("/api/diagram/mermaid")
def diagram_mermaid(body: dict):
    _need("mermaid")
    desc = str(body.get("description") or "").strip()
    if len(desc) < 10:
        raise HTTPException(400, "Опиши схему подробнее")
    kind = {"flow": "flowchart TD", "sequence": "sequenceDiagram", "class": "classDiagram", "er": "erDiagram", "state": "stateDiagram-v2",
            "gantt": "gantt"}.get(body.get("kind"), "flowchart TD")
    llm = make_llm(task="text")
    code = llm.complete("Ты пишешь код диаграмм Mermaid. Отвечаешь только кодом, без пояснений и без ```.",
                        f"Тип: {kind}. Подписи по-русски, короткие. Не придумывай элементов, которых нет в описании.\nОписание: {desc}", 2000)
    code = re.sub(r"^```\w*\s*|\s*```$", "", code.strip())
    return {"code": code}


# ---------- лаборатория: тетрадь Jupyter ----------
@app.post("/api/labs/{lid}/ipynb")
def lab_ipynb(lid: str):
    lab = load_lab(lid)
    files = [f for f in lab.get("files") or [] if str(f.get("name", "")).endswith(".py")]
    if not files:
        raise HTTPException(400, "В лабе нет файлов на Python")
    nb = studykit.to_ipynb(lab_name(lab), lab.get("task", ""), files)
    out = EXPORTS_DIR / "Jupyter"
    out.mkdir(parents=True, exist_ok=True)
    path = out / (re.sub(r'[\\/:*?"<>|]+', "_", lab_name(lab))[:80] + ".ipynb")
    path.write_text(nb, encoding="utf-8")
    return {"path": str(path), "name": path.name}


@app.post("/api/labs/{lid}/jupyter")
def lab_jupyter(lid: str):
    """Открыть тетрадь в JupyterLab. Только если он установлен и пользователь согласился запускать внешнюю программу."""
    _need("jupyter")
    if not _tk().get("jupyter_consent"):
        raise HTTPException(428, "Нужно согласие на запуск JupyterLab")
    r = lab_ipynb(lid)
    exe = _which_jupyter()
    args = [exe, r["path"]] if exe.endswith("jupyter-lab") or exe.endswith("jupyter-lab.exe") else [exe, "lab", r["path"]]
    subprocess.Popen(args, cwd=str(Path(r["path"]).parent), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     **({"creationflags": 0x08000000} if os.name == "nt" else {}))
    return r | {"started": True}


# ---------- GROBID: список литературы из научного PDF ----------
@app.post("/api/grobid/refs")
async def grobid_refs(file: UploadFile = File(...)):
    _need("grobid")
    data = await read_limited(file, "doc")
    url = _tk()["grobid_url"].rstrip("/") + "/api/processReferences"
    try:
        r = httpx.post(url, files={"input": (Path(file.filename).name, data, "application/pdf")}, data={"consolidateCitations": "0"}, timeout=120)
    except httpx.HTTPError as e:
        raise HTTPException(502, f"GROBID не отвечает: {type(e).__name__}")
    if r.status_code != 200:
        raise HTTPException(502, f"GROBID ответил {r.status_code}")
    return {"items": grobid_parse(r.text)}


def grobid_parse(tei):
    """TEI от GROBID → записи для поиска и ГОСТ. Разбор регулярками: структура biblStruct стабильная."""
    out = []
    for b in re.findall(r"<biblStruct[^>]*>(.*?)</biblStruct>", tei or "", re.S):
        title = re.search(r'<title[^>]*level="a"[^>]*>(.*?)</title>', b, re.S) or re.search(r'<title[^>]*level="m"[^>]*>(.*?)</title>', b, re.S)
        if not title:
            continue
        authors = [f"{re.sub('<[^>]+>', '', s).strip()} {re.sub('<[^>]+>', '', f).strip()}".strip()
                   for f, s in re.findall(r"<persName[^>]*>.*?<forename[^>]*>(.*?)</forename>.*?<surname>(.*?)</surname>", b, re.S)]
        year = re.search(r'<date[^>]*when="(\d{4})', b)
        journal = re.search(r'<title[^>]*level="j"[^>]*>(.*?)</title>', b, re.S)
        doi = re.search(r'<idno type="DOI">(.*?)</idno>', b)
        out.append({"title": re.sub("<[^>]+>", "", title.group(1)).strip(), "authors": authors, "year": int(year.group(1)) if year else None,
                    "journal": re.sub("<[^>]+>", "", journal.group(1)).strip() if journal else "", "doi": doi.group(1) if doi else "", "base": "GROBID"})
    for w in out:
        w["gost"] = sources_db.gost_entry(w)
    return out


# ---------- предметы ----------
@app.get("/api/subjects")
def subjects():
    def subj(x):
        return (x or "").strip() or "Без предмета"
    S_ = {}
    for p in list_projects():
        pp = load_project(p["id"])
        t = pp.get("title") if isinstance(pp.get("title"), dict) else {}
        S_.setdefault(subj(t.get("discipline") or pp.get("discipline")), {"works": [], "labs": [], "library": [], "decks": []})["works"].append(
            {"id": p["id"], "name": p.get("name") or p.get("topic", ""), "href": f"#/p/{p['id']}/text"})
    for lab in list_labs():
        S_.setdefault(subj(lab.get("discipline")), {"works": [], "labs": [], "library": [], "decks": []})["labs"].append(
            {"id": lab["id"], "name": lab["name"], "href": f"#/lab/{lab['id']}/task"})
    for d in _lib_index():
        S_.setdefault(subj(d.get("subject")), {"works": [], "labs": [], "library": [], "decks": []})["library"].append({"id": d["id"], "name": d["title"]})
    for d in _study()["decks"].values():
        S_.setdefault(subj(d.get("subject")), {"works": [], "labs": [], "library": [], "decks": []})["decks"].append({"id": d["id"], "name": d["title"]})
    return {"subjects": [{"name": k, **v} for k, v in sorted(S_.items(), key=lambda kv: (kv[0] == "Без предмета", kv[0]))]}
