# flake8: noqa
"""Часть server.py: Загрузка файлов, методичка PDF, Антиплагиат, оформление по образцу.
Выполняется в пространстве имён server.py (см. SRV_PARTS там), поэтому импорты и общие функции берутся оттуда."""

# ---------- чтение загруженных файлов ----------
def ocr_pdf(data, name):
    """Скан PDF: Claude сам читает PDF постранично как картинки (до 100 страниц за запрос)."""
    import base64
    s = load_settings()
    if s["api_format"] == "openai":
        raise HTTPException(400, "Скан PDF умеет читать только Claude в формате Anthropic. Переключи формат API или сфотографируй страницы и нажми «Из фото».")
    from pypdf import PdfReader, PdfWriter
    r = PdfReader(io.BytesIO(data))
    chunks, step = [], 90
    for a in range(0, len(r.pages), step):
        w = PdfWriter()
        for pg in r.pages[a:a + step]:
            w.add_page(pg)
        bio = io.BytesIO()
        w.write(bio)
        chunks.append(bio.getvalue())
    out = []
    llm = make_llm(task="plan", doc=("ocr", "pdf", f"Скан PDF {name}"))
    for i, ch in enumerate(chunks):
        block = [{"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": base64.b64encode(ch).decode()}},
                 {"type": "text", "text": prompts.get("ocr") + "\nТаблицы переписывай строками с « | » между ячейками. Схемы и рисунки опиши одной строкой в квадратных скобках."}]
        try:
            text = llm.complete("Ты точно переписываешь текст учебных материалов со сканов.", [{"role": "user", "content": block}], 16000)
        except HTTPException:
            raise
        except Exception as e:  # noqa: BLE001
            raise HTTPException(400, friendly_error(e))
        out.append(text)
    return "\n\n".join(out)


async def read_upload(file: UploadFile, ocr: int = 0):
    check_upload(file, "doc")  # размер до чтения, PDF и DOCX дальше читаются с диска потоком
    try:
        return await run_in_threadpool(tu.read_stream, file.filename, file.file, True)  # большой PDF разбирается не в главном потоке
    except tu.ScannedPDF:
        if ocr:
            await file.seek(0)
            return await run_in_threadpool(ocr_pdf, await file.read(), file.filename)
        raise HTTPException(409, "SCAN: В PDF нет текста, похоже это скан. Его может прочитать Claude: это стоит дороже обычного запроса.")
    except tu.FileReadError as e:
        raise HTTPException(400, str(e))



MANUAL_PDF_DIR = DATA_DIR / "manual_pdf"
PDF_MAX_BYTES, PDF_MAX_PAGES = 32 * 1024 * 1024, 100  # ограничения Claude на один PDF в запросе


def pdf_resolver(pid):
    """Для llm: PDF методички в base64 и её текст на случай шлюза, который PDF не принимает.
    pid вида «mat<хэш>» означает материал лабы или пакета."""
    if pid.startswith("mat"):
        f = MAT_PDF_DIR / f"{pid[3:]}.pdf"
        t = MAT_PDF_DIR / f"{pid[3:]}.txt"
        return (base64.b64encode(f.read_bytes()).decode() if f.exists() else None), (t.read_text(encoding="utf-8") if t.exists() else "")
    try:
        p = load_project(pid)
    except HTTPException:
        return None, ""
    f = MANUAL_PDF_DIR / f"{pid}.pdf"
    b64 = base64.b64encode(f.read_bytes()).decode() if f.exists() else None
    return b64, prompts.manual_for_prompt(p.get("manual") or "")


LLM.pdf_resolver = staticmethod(pdf_resolver)


@app.post("/api/projects/{pid}/manual")
async def upload_manual(pid: str, file: UploadFile = File(...), ocr: int = 0):
    text = await read_upload(file, ocr)
    p = load_project(pid)
    cut = len(text) > MANUAL_LIMIT
    p["manual"], p["manual_name"] = text[:MANUAL_LIMIT], file.filename
    # оригинал PDF храним: его можно отправлять Claude целиком, со схемами, таблицами и сканами
    MANUAL_PDF_DIR.mkdir(parents=True, exist_ok=True)
    pf = MANUAL_PDF_DIR / f"{pid}.pdf"
    pf.unlink(missing_ok=True)
    p["manual_pdf"] = None
    if file.filename.lower().endswith(".pdf"):
        size = upload_size(file)
        try:
            from pypdf import PdfReader
            file.file.seek(0)
            pages = len(PdfReader(file.file).pages)
        except Exception:  # noqa: BLE001
            pages = 0
        if 0 < size <= PDF_MAX_BYTES:  # целиком Claude принимает до 32 МБ; больший PDF работает текстом
            import shutil
            file.file.seek(0)
            with open(pf, "wb") as out:
                shutil.copyfileobj(file.file, out, 1024 * 1024)
            p["manual_pdf"] = {"pages": pages, "size": size, "fits": 0 < pages <= PDF_MAX_PAGES}
    save_project(p)
    return {"manual_name": file.filename, "chars": len(p["manual"]), "cut": cut,
            "empty": len(text.strip()) < 200,
            "warning": "Методичка очень длинная: в запросы пойдут её начало и конец, середина будет пропущена." if len(p["manual"]) > 90000 else ""}


@app.post("/api/projects/{pid}/plagiat_report")
async def plagiat_report(pid: str, file: UploadFile = File(...)):
    """Отчёт Антиплагиата (PDF или Word с цветной разметкой): отмеченные куски привязываются к абзацам работы."""
    data = await read_limited(file, "report")
    name = file.filename.lower()
    try:
        if name.endswith(".pdf"):
            frags, full = plagiat.fragments_from_pdf(data)
        elif name.endswith(".docx"):
            frags, full = plagiat.fragments_from_docx(data)
        else:
            raise HTTPException(400, "Нужен отчёт в PDF или .docx")
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"Не получилось прочитать отчёт: {e}")
    p = load_project(pid)
    items = tu.parse_plan(p["plan"])
    secs = {i["heading"]: p["sections"].get(i["heading"], "") for i in tu.writable(items) if i["kind"] not in ("sources", "defs")}
    marks, lost = plagiat.match(frags, secs)
    classes = plagiat.classify_marks(marks, secs)
    p["plagiat"] = {"file": file.filename, "originality": plagiat.originality(full), "fragments": len(frags), "lost": lost,
                    "marks": marks, "classes": classes, "counts": plagiat.counts(classes), "ts": time.time()}
    save_project(p)
    return p["plagiat"] | {"paragraphs": sum(len(v) for v in marks.values())}


def _plag_texts(p):
    items = tu.parse_plan(p["plan"])
    return {i["heading"]: p["sections"].get(i["heading"], "") for i in tu.writable(items) if i["kind"] not in ("sources", "defs")}


@app.post("/api/projects/{pid}/textru_check")
def textru_check(pid: str):
    """Отправить работу на проверку уникальности в text.ru. Результат забирается отдельным запросом через минуту-другую."""
    s = load_settings()
    if not s.get("textru_key"):
        raise HTTPException(400, "Нет ключа text.ru. Вставь его в «Настройках», блок «Проверка уникальности».")
    p = load_project(pid)
    text = "\n".join(t for t in _plag_texts(p).values() if t.strip())
    text = re.sub(r"^\s*\[(Рисунок|Скриншот)[^\]]*\]\s*$", "", text, flags=re.M)
    if len(text) < 300:
        raise HTTPException(400, "Текста слишком мало для проверки")
    try:
        uids = textru.submit(text, s["textru_key"], s["proxy"])
    except textru.TextRuError as e:
        raise HTTPException(400, str(e))
    except httpx.HTTPError as e:
        raise HTTPException(400, f"text.ru не ответил: {e}")
    p["textru"] = {"uids": uids, "ts": time.time(), "chars": len(text)}
    save_project(p)
    return {"parts": len(uids)}


@app.get("/api/projects/{pid}/textru_result")
def textru_result(pid: str):
    s = load_settings()
    p = load_project(pid)
    job = p.get("textru") or {}
    if not job.get("uids"):
        raise HTTPException(400, "Проверка не запускалась")
    res = []
    try:
        for uid in job["uids"]:
            r = textru.result(uid, s["textru_key"], s["proxy"])
            if r is None:
                return {"pending": True, "since": int(time.time() - job.get("ts", time.time()))}
            res.append(r)
    except textru.TextRuError as e:
        raise HTTPException(400, str(e))
    except httpx.HTTPError as e:
        raise HTTPException(400, f"text.ru не ответил: {e}")
    total = sum(r["words"] for r in res) or 1
    unique = round(sum(r["unique"] * r["words"] for r in res) / total, 2)
    frags = [f for r in res for f in r["fragments"]]
    urls = sorted({u["url"]: u for r in res for u in r["urls"]}.values(), key=lambda u: -u["plagiat"])[:10]
    secs = _plag_texts(p)
    marks, lost = plagiat.match(frags, secs)
    classes = plagiat.classify_marks(marks, secs)
    p = load_project(pid)
    p["plagiat"] = {"file": "text.ru", "originality": unique, "fragments": len(frags), "lost": lost, "marks": marks, "ts": time.time(), "urls": urls,
                    "classes": classes, "counts": plagiat.counts(classes)}
    p["textru"] = {}
    save_project(p)
    return p["plagiat"] | {"paragraphs": sum(len(v) for v in marks.values())}


@app.post("/api/stream/plagiat_section")
def stream_plagiat_section(body: dict):
    """Переписывает только отмеченные отчётом абзацы раздела, остальное возвращает как было."""
    p = load_project(body["project_id"])
    h = body["heading"]
    R = p.get("plagiat") or {}
    idx = (R.get("marks") or {}).get(h) or []
    text = p["sections"].get(h, "")
    # 2.3.2: цитаты, термины, библиографию и шаблонные элементы не трогаем; «нужна оценка человека» только по явной просьбе
    allow = plagiat.REWRITE | ({"manual"} if body.get("include_manual") else set())
    cls = (R.get("classes") or {}).get(h) or plagiat.classify_marks({h: idx}, {h: text})[h]
    idx = [i for i in idx if cls.get(str(i), "borrow") in allow]
    if not idx or not text.strip():
        return JSONResponse({"error": "В разделе нет абзацев, которые нужно перерабатывать"}, status_code=400)
    prompt = prompts.fill(prompts.get("plagiat_rewrite"), heading=h, text=plagiat.mark_section(text, set(idx)))

    def gen():
        llm = make_llm("style_model", doc=pdoc(p), task="style")
        out = llm.complete(prompts.build_system(eco_p(p), include_plan=False), prompt, max(4000, int(len(text) / 2.2)))
        yield re.sub(r"⟦/?ПЕРЕПИСАТЬ⟧", "", out).strip()
    return stream_response(gen)


@app.post("/api/plagiat/paraphrase_check")
def plagiat_paraphrase_check(body: dict):
    """Проверка пересказа после переработки: ссылки, числа, термины, объём, слишком близкий пересказ."""
    return {"issues": plagiat.paraphrase_check(str(body.get("before") or ""), str(body.get("after") or ""))}


@app.post("/api/format_from_sample")
async def format_from_sample(file: UploadFile = File(...)):
    """Оформление по образцу: принятая работа (.docx) задаёт шрифт, интервалы, отступы и поля."""
    if not file.filename.lower().endswith(".docx"):
        raise HTTPException(400, "Нужен файл Word .docx. Старый .doc сначала пересохрани в Word как .docx.")
    data = await read_limited(file, "docx")
    try:
        r = docx_tools.format_from_sample(data)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"Не получилось прочитать файл: {e}")
    return r


@app.post("/api/extract")
async def extract(file: UploadFile = File(...), ocr: int = 0):
    return {"text": await read_upload(file, ocr)}


@app.post("/api/parse")
def parse(body: dict):
    items = tu.parse_plan(body.get("plan", ""))
    todo = tu.writable(items)
    alloc = tu.allocate_words(todo, safe_pages(body.get("pages")) * CHARS_PER_PAGE)
    return {"items": items, "alloc": alloc, "order": [it["heading"] for it in tu.generation_order(todo)]}


def safe_pages(v, default=30):
    try:
        return max(1, min(400, int(float(str(v).replace(",", ".")))))
    except (TypeError, ValueError):
        return default
