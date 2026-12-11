# flake8: noqa
"""Часть server.py: Лабораторные, офисные файлы, экспорт кода.
Выполняется в пространстве имён server.py (см. SRV_PARTS там), поэтому импорты и общие функции берутся оттуда."""

# ---------- лабораторные ----------
def new_lab():
    return {
        "id": uuid.uuid4().hex[:10], "kind": "lab", "created": time.time(), "updated": time.time(),
        "name": "", "discipline": "", "number": "", "title": "", "variant": "", "language": "",
        "task": "", "materials": [], "wishes": "", "style_wishes": "",
        "options": {"code": True, "comments": True, "comment_level": 1, "comment_marks": False, "tests": True, "howto": False,
                    "report": True, "auto_shots": True, "questions": True, "screenshots": True, "algorithm": False, "listing": True,
                    "explain": False},
        "code_raw": "", "files": [], "notes": "", "report": "", "explain": "", "explain_orig": {}, "shots": [], "last_input": "", "figures": {}, "last_run": {},
        "title_page": title_from_profile(), "export": {"title": True, "fix": True},
        "status": "", "grade": "", "base": False, "status_at": 0, "trainer_log": [],
    }


def lpath(lid):
    if not lid.isalnum():
        raise HTTPException(400, "bad id")
    return LABS_DIR / f"{lid}.json"


def load_lab(lid):
    f = lpath(lid)
    if not f.exists():
        raise HTTPException(404, "Лабораторная не найдена")
    lab = new_lab()
    try:
        saved = storage.read_json(f)
    except ValueError:
        raise HTTPException(500, "Файл лабораторной повреждён. Восстанови его из резервной копии в «Настройках».")
    so = saved.get("options") if isinstance(saved.get("options"), dict) else {}
    if "comment_level" not in so:  # лаба из версии до 2.1: был только флажок
        so["comment_level"] = 1 if so.get("comments", True) else 0
    saved["options"] = so
    for k in ("options", "title_page", "export"):
        v = saved.pop(k, {})
        if isinstance(v, dict):
            lab[k].update(v)
    if not isinstance(saved.get("files", []), list):
        saved.pop("files")
    lab.update(saved)
    return lab


def save_lab(lab):
    lab["updated"] = time.time()
    storage.write_json(lpath(lab["id"]), lab)


def lab_name(lab):
    if lab.get("name"):
        return lab["name"]
    n = f"ЛР {lab['number']}" if lab.get("number") else "Лабораторная"
    return f"{n}. {lab['title']}" if lab.get("title") else n


@app.get("/api/labs")
def list_labs():
    out = []
    for f in LABS_DIR.glob("*.json"):
        try:
            lab = new_lab() | json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        out.append({"id": lab["id"], "name": lab_name(lab), "discipline": lab["discipline"],
                    "language": lab["language"], "variant": lab["variant"], "updated": lab["updated"],
                    "files": len(lab["files"]), "report": bool(lab["report"].strip()),
                    "need_report": lab["options"].get("report", True), "cost": SPEND.doc_cost("lab", lab["id"]),
                    "status": lab["status"], "grade": lab["grade"], "base": lab["base"]})
    out.sort(key=lambda x: -x["updated"])
    return out


@app.post("/api/labs")
def create_lab(body: dict | None = None):
    lab = new_lab()
    per = load_settings()["persona"]
    if per.get("language"):
        lab["language"] = per["language"]
    if per.get("discipline"):
        lab["discipline"] = per["discipline"]
    lab["options"]["comment_level"] = {"нет": 0, "мало": 1, "средне": 2, "подробно": 3}.get(per.get("comments"), 1)
    if body:
        src = body.pop("copy_from", None)
        if src:
            old = load_lab(src)
            for k in ("discipline", "language", "materials", "options", "title_page", "wishes", "style_wishes", "variant"):
                lab[k] = old[k]
            lab["number"] = str(int(old["number"]) + 1) if str(old.get("number", "")).isdigit() else ""
        lab.update({k: v for k, v in body.items() if k in lab and k not in ("id", "kind")})
    save_lab(lab)
    return lab


@app.get("/api/labs/{lid}")
def get_lab(lid: str):
    return load_lab(lid)


@app.put("/api/labs/{lid}")
def put_lab(lid: str, body: dict):
    with storage.LOCK:
        lab = load_lab(lid)
        HIST.auto_diff("lab", lid, lab, body, ["files", "report", "explain"])
        lab.update({k: v for k, v in body.items() if k in lab and k not in PROTECTED + ("kind", "explain_orig")})
        save_lab(lab)
    return {"ok": True, "updated": lab["updated"]}


@app.post("/api/labs/{lid}/explain_freeze")
def lab_explain_freeze(lid: str, body: dict):
    """LAB-07: готовое объяснение сохраняется неизменяемым оригиналом. Правки идут в отдельную редакцию (поле explain).
    Новый оригинал появляется только после новой генерации; прошлый уходит в историю версий, а не теряется."""
    with storage.LOCK:
        lab = load_lab(lid)
        text = str(body.get("text") or "")
        if not text.strip() or text.strip() != (lab.get("explain") or "").strip():
            raise HTTPException(400, "Оригинал фиксируется только из только что созданного объяснения")
        old = lab.get("explain_orig") or {}
        if old.get("text"):
            HIST.add("lab", lid, "explain", old["text"], f"оригинал от {time.strftime('%d.%m.%Y %H:%M', time.localtime(old.get('at') or 0))}")
        lab["explain_orig"] = {"text": text, "at": int(time.time()), "words": len(text.split())}
        save_lab(lab)
    return {"ok": True, "explain_orig": lab["explain_orig"]}


@app.post("/api/labs/{lid}/patch")
def patch_lab(lid: str, body: dict):
    return put_lab(lid, body)


@app.delete("/api/labs/{lid}")
def delete_lab(lid: str):
    to_trash("lab", lpath(lid))
    return {"ok": True}


MAT_PDF_DIR = DATA_DIR / "material_pdf"


async def material_pdf(file: UploadFile):
    """PDF методички лабы или пакета храним целиком: его можно отправить Claude со схемами и таблицами.
    Возвращает поле для материала: {"pdf": имя, "pages": N, "fits": bool} или пустой словарь."""
    if not file.filename.lower().endswith(".pdf"):
        return {}
    if not 0 < upload_size(file) <= PDF_MAX_BYTES:  # больший PDF работает текстом, в память его не читаем
        return {}
    await file.seek(0)
    data = await file.read()
    import hashlib
    h = hashlib.md5(data, usedforsecurity=False).hexdigest()[:16]
    MAT_PDF_DIR.mkdir(parents=True, exist_ok=True)
    (MAT_PDF_DIR / f"{h}.pdf").write_bytes(data)
    try:
        from pypdf import PdfReader
        pages = len((await run_in_threadpool(PdfReader, io.BytesIO(data))).pages)
    except Exception:  # noqa: BLE001
        pages = 0
    return {"pdf": h, "pages": pages, "fits": 0 < pages <= PDF_MAX_PAGES, "pdf_on": False}


def mat_info(m):
    return {"name": m["name"], "chars": len(m.get("text", "")), "pdf": bool(m.get("pdf")), "pages": m.get("pages", 0),
            "fits": m.get("fits", False), "pdf_on": m.get("pdf_on", False)}


@app.post("/api/{kind}/{did}/material_pdf")
def toggle_material_pdf(kind: str, did: str, body: dict):
    """Включить или выключить отправку PDF целиком для материала № i."""
    if kind not in ("labs", "batches"):
        raise HTTPException(400, "bad kind")
    obj = load_lab(did) if kind == "labs" else load_batch(did)
    i = int(body.get("i", -1))
    if not (0 <= i < len(obj["materials"])) or not obj["materials"][i].get("pdf"):
        raise HTTPException(400, "У этого материала нет PDF")
    obj["materials"][i]["pdf_on"] = bool(body.get("on")) and obj["materials"][i].get("fits", False)
    (save_lab if kind == "labs" else save_batch)(obj)
    return {"materials": [mat_info(m) for m in obj["materials"]]}


@app.post("/api/labs/{lid}/material")
async def add_material(lid: str, file: UploadFile = File(...), ocr: int = 0):
    text = await read_upload(file, ocr)
    extra = await material_pdf(file)
    if extra:
        (MAT_PDF_DIR / f"{extra['pdf']}.txt").write_text(text[:MANUAL_LIMIT], encoding="utf-8")
    lab = load_lab(lid)
    lab["materials"].append({"name": file.filename, "text": text[:MANUAL_LIMIT], **extra})
    save_lab(lab)
    total = sum(len(m["text"]) for m in lab["materials"])
    return {"materials": [mat_info(m) for m in lab["materials"]],
            "empty": len(text.strip()) < 200,
            "warning": (f"Материалы большие ({total // 1000} тыс. знаков). В запрос пойдут начало методички и раздел твоей лабы по её номеру, "
                        "поэтому укажи номер лабы.") if total > 120000 else ""}


@app.post("/api/stream/lab_code")
def stream_lab_code(body: dict):
    lab = load_lab(body["lab_id"])
    request = (body.get("request") or "").strip()
    if not (lab["task"].strip() or lab["materials"] or lab["title"].strip()):
        return JSONResponse({"error": "Добавь текст задания или методичку, иначе непонятно, что решать."}, status_code=400)
    prompt = prompts.lab_revise_prompt(lab, request) if request and lab["files"] else prompts.lab_code_prompt(lab)
    if request and not lab["files"]:
        prompt += f"\n\nДополнительно: {request}"

    def gen():
        llm = make_llm(doc=ldoc(lab), task="code")
        yield from llm.stream(prompts.build_lab_system_parts(eco_l(lab)), prompt, 16000, mark=False)
        if llm.truncated:
            yield "\n\n[[ОБРЕЗАНО: код упёрся в лимит длины. Попроси доработать оставшиеся файлы]]"
    return stream_response(gen)


@app.post("/api/stream/lab_report")
def stream_lab_report(body: dict):
    lab = lab_with_sample(load_lab(body["lab_id"]))
    prompt = prompts.lab_report_prompt(lab)
    run = lab.get("last_run") or {}
    if run.get("ok") and run.get("stdout"):
        prompt += ("\n\nПрограмма запускалась. Настоящий вывод консоли (в «Результатах» опирайся только на него, числа не придумывай):\n"
                   f"<вывод>\n{run['stdout']}\n</вывод>")
    else:
        prompt += ("\n\nПрограмма в приложении не запускалась, настоящего вывода нет. Не придумывай вывод, числа и замеры времени: "
                   "в «Результатах работы» опиши, что программа должна вывести по коду, без конкретных чисел, "
                   "и оставь отдельной строкой заглушку [Рисунок N. Результат работы программы] для скриншота.")
    if body.get("wishes"):
        prompt += f"\n\nПожелания к отчёту: {body['wishes']}"

    def gen():
        llm = make_llm(doc=ldoc(lab), task="report")
        yield from llm.stream(prompts.build_lab_system_parts(eco_l(lab)), prompt, 10000)
    return stream_response(gen)


def lab_doc_entries(lab, explain=True):
    out = []
    if lab["options"].get("report", True) and lab["report"].strip():
        e = lab["export"]
        lab2 = dict(lab_with_sample(lab), title_page=title_merged(lab.get("title_page")))  # пустые поля из профиля
        data = build_lab_docx(lab2, load_settings()["format"], title=e.get("title", True),
                              listing=lab["options"].get("listing", True), fix=e.get("fix", True), shots_dir=SHOTS_DIR, fig_dir=DATA_DIR / "figures",
                              title_tpl=lab_title_tpl(lab))
        out.append((f"Отчёт {lab_folder_name(lab)}.docx", data))
    if (lab.get("task") or "").strip():  # задание хранится вместе с работой: проверка идёт по методичке
        out.append((f"Задание {lab_folder_name(lab)}.txt", lab["task"].strip().encode("utf-8")))
    if explain and lab["options"].get("explain") and lab["explain"].strip():
        out.append((f"Объяснение {lab_folder_name(lab)}.md", lab["explain"].encode("utf-8")))
        orig = (lab.get("explain_orig") or {}).get("text") or ""
        if orig.strip() and orig.strip() != lab["explain"].strip():
            out.append((f"Объяснение {lab_folder_name(lab)} (оригинал).md", orig.encode("utf-8")))
    return out


@app.post("/api/labs/{lid}/export_zip")
def lab_zip(lid: str, body: dict):
    lab = load_lab(lid)
    docs = lab_doc_entries(lab, body.get("explain", True)) if body.get("doc", True) else []
    if not body.get("doc", True) and body.get("explain", True):
        docs = [e for e in lab_doc_entries(lab, True) if e[0].endswith(".md")]
    code = code_entries(lab["files"], lab["notes"], title=lab_name(lab), language=lab.get("language", "")) if body.get("code", True) else []
    zname = tu.slugify(f"{lab['discipline']} {lab_folder_name(lab)}" if lab.get("discipline") else lab_folder_name(lab), 100)
    return {"archives": pack(zname, docs, code, body.get("mode", "all"), "Отчёт", "Код")}


@app.post("/api/labs_zip")
def labs_zip(body: dict):
    labs = [load_lab(i) for i in body.get("ids", [])]
    if not labs:
        raise HTTPException(400, "Не выбрано ни одной лабораторной")
    want_doc, want_code, mode = body.get("doc", True), body.get("code", True), body.get("mode", "all")
    discs = {l["discipline"] for l in labs if l["discipline"]}
    nums = sorted({str(l["number"]) for l in labs if l.get("number")}, key=lambda x: (len(x), x))
    span = f" ЛР {nums[0]}-{nums[-1]}" if len(nums) > 1 else (f" ЛР {nums[0]}" if nums else "")
    name = tu.slugify("Лабораторные " + (next(iter(discs)) if len(discs) == 1 else "") + span + time.strftime(" %Y-%m-%d %H-%M"), 100)
    docs, code, together, per = [], [], [], []
    used = set()
    for lab in labs:
        folder = lab_folder_name(lab)
        if len(discs) > 1:
            folder = f"{tu.slugify(lab['discipline'] or 'Без дисциплины', 40)}/{folder}"
        base, n = folder, 2
        while folder in used:  # две одинаковые лабы не затирают друг друга в архиве
            folder = f"{base} ({n})"
            n += 1
        used.add(folder)
        d = lab_doc_entries(lab, body.get("explain", True)) if want_doc else []
        c = code_entries(lab["files"], lab["notes"], prefix=f"{folder}/", title=lab_name(lab), language=lab.get("language", "")) if want_code else []
        docs += d
        code += c
        together += [(f"{folder}/{a}", b) for a, b in d] + [(f"{folder}/Код/{a[len(folder) + 1:]}", b) for a, b in c]
        if mode == "per_lab":  # LAB-04: свой архив у каждой лабы, внутри только её отчёт и код
            own = [(a, b) for a, b in d] + [(f"Код/{a[len(folder) + 1:]}", b) for a, b in c]
            if own:
                zn = tu.slugify(f"{lab['discipline']} {folder.split('/')[-1]}" if lab.get("discipline") else folder.split("/")[-1], 100)
                per.append(make_zip(f"{zn}.zip", own))
    if mode == "per_lab":
        if not per:
            raise HTTPException(400, "Нечего упаковывать")
        return {"archives": per}
    if mode == "separate":
        return {"archives": pack(name, docs, code, "separate", "Отчёты", "Код")}
    if not together:
        raise HTTPException(400, "Нечего упаковывать")
    return {"archives": [make_zip(f"{name}.zip", together)]}


def safe_rel(name):
    """Путь файла кода внутри папки: без «..», абсолютных путей и запрещённых имён Windows, точки в папках сохраняются."""
    raw = name.replace("\\", "/").lstrip("/")
    raw = re.sub(r"^[A-Za-z]:/?", "", raw)
    parts = [p for p in raw.split("/") if p not in ("", ".", "..")]
    clean = []
    for p in parts:
        p = "".join(c for c in p if c.isalnum() or c in "._- +#").strip(" .") or "file"
        if p.split(".")[0].lower() in tu.WIN_RESERVED:
            p = "_" + p
        clean.append(p[:80])
    if not clean:
        clean = ["file.txt"]
    return Path(*clean)


def write_code_file(target: Path, content: str):
    # C и C++ Visual Studio по умолчанию читает в кодировке Windows, поэтому таким файлам нужен BOM
    bom = target.suffix.lower() in (".c", ".cpp", ".cc", ".h", ".hpp", ".cxx", ".cs")
    data = ("\ufeff" if bom and not content.startswith("\ufeff") else "") + content
    path = str(target)
    if os.name == "nt" and len(path) > 240 and not path.startswith("\\\\?\\"):
        path = "\\\\?\\" + os.path.abspath(path)  # длинные пути Windows
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(data)


def lab_folder_name(lab):
    name = lab_name(lab)
    if lab.get("variant"):
        name += f" (вариант {lab['variant']})"
    return tu.slugify(name, 70)


def lab_folder(lab):
    disc = tu.slugify(lab.get("discipline") or "Без дисциплины", 50)
    return EXPORTS_DIR / disc / lab_folder_name(lab)


@app.post("/api/labs/{lid}/export")
def export_lab(lid: str):
    lab = load_lab(lid)
    folder = lab_folder(lab)
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    code_dir = folder / "Код"
    if code_dir.exists():  # старый код убираем, иначе переименованный файл лежал бы рядом с новым
        import shutil
        shutil.rmtree(code_dir, ignore_errors=True)
    for f in code_layout(lab["files"], lab_name(lab), lab.get("language", "")):
        real = office.materialize(f) if office.is_spec(f["name"]) else None
        target = code_dir / safe_rel(real[0] if real else f["name"])
        target.parent.mkdir(parents=True, exist_ok=True)
        if real:  # описание книги Excel или документа Word превращается в настоящий файл
            target.write_bytes(real[1])
        else:
            write_code_file(target, f["content"])
        written.append(str(target.relative_to(folder)))
    report_name = None
    if lab["options"].get("report", True) and lab["report"].strip():
        e = lab["export"]
        data = build_lab_docx(lab, load_settings()["format"], title=e.get("title", True),
                              listing=lab["options"].get("listing", True), fix=e.get("fix", True), shots_dir=SHOTS_DIR, fig_dir=DATA_DIR / "figures",
                              title_tpl=lab_title_tpl(lab))
        rp = keep_old(folder / f"Отчёт {lab_folder_name(lab)}.docx")
        rp.write_bytes(data)
        report_name = rp.name
        written.append(rp.name)
    if lab["options"].get("explain") and lab["explain"].strip():
        ep = folder / f"Объяснение {lab_folder_name(lab)}.md"
        ep.write_text(lab["explain"], encoding="utf-8")
        orig = (lab.get("explain_orig") or {}).get("text") or ""
        if orig.strip() and orig.strip() != lab["explain"].strip():
            (folder / f"Объяснение {lab_folder_name(lab)} (оригинал).md").write_text(orig, encoding="utf-8")
        written.append(ep.name)
    if not written:
        raise HTTPException(400, "Нечего сохранять: нет ни кода, ни отчёта")
    warn = leftovers(lab, [("Отчёт", lab["report"])], shots=bool(lab.get("shots"))) if report_name else []
    return {"folder": str(folder), "files": written, "report": str(folder / report_name) if report_name else None,
            "report_name": report_name, "rel": str(folder.relative_to(EXPORTS_DIR)), "warnings": warn}


# ---------- LAB-01, LAB-02: принятая работа как образец оформления, структуры и титульника ----------
LAB_TITLES = DATA_DIR / "lab_titles"
LAB_TITLES.mkdir(parents=True, exist_ok=True)


def lab_title_tpl(lab):
    f = LAB_TITLES / f"{lab['id']}.docx"
    if (lab.get("sample") or {}).get("has_title") and f.exists():
        return f.read_bytes()
    return sample_title_tpl("lab") if not lab.get("sample") else None  # образец отчёта из «Моих данных»


def lab_with_sample(lab):
    """Своего образца у лабы нет: берём образец отчёта по лабораторной из «Моих данных»."""
    if lab.get("sample"):
        return lab
    m = sample_meta("lab")
    if not m:
        return lab
    return dict(lab, sample={"name": m.get("name"), "format": m.get("format") or {}, "structure": m.get("structure") or [],
                             "has_title": m.get("has_title"), "use_format": True, "use_title": bool(m.get("has_title")),
                             "use_structure": bool(m.get("structure")), "global": True})


@app.post("/api/labs/{lid}/sample")
async def lab_sample(lid: str, file: UploadFile = File(...)):
    lab = load_lab(lid)
    name = (file.filename or "").lower()
    if not name.endswith(".docx"):
        raise HTTPException(400, "Нужен файл Word .docx. Из PDF и сканов оформление точно не извлечь: шрифт, поля и интервалы "
                                 "там не хранятся как настройки. Открой работу в Word и сохрани как .docx.")
    data = await read_limited(file, "docx")
    try:
        fmt = docx_tools.format_from_sample(data)
        struct = docx_tools.sample_structure(data)
        tpl, lines = docx_tools.title_template(data)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"Не удалось разобрать файл: {e}")
    if tpl:
        (LAB_TITLES / f"{lid}.docx").write_bytes(tpl)
    lab["sample"] = {"name": file.filename, "format": fmt["format"], "notes": fmt["notes"], "structure": struct,
                     "title_lines": lines[:30], "has_title": bool(tpl), "use_format": True, "use_title": bool(tpl), "use_structure": bool(struct)}
    save_lab(lab)
    return lab["sample"]


@app.delete("/api/labs/{lid}/sample")
def lab_sample_delete(lid: str):
    lab = load_lab(lid)
    lab.pop("sample", None)
    (LAB_TITLES / f"{lid}.docx").unlink(missing_ok=True)
    save_lab(lab)
    return {"ok": True}


@app.post("/api/labs/{lid}/sample/share")
def lab_sample_share(lid: str):
    """Тот же образец всем лабам этой дисциплины: обычно у преподавателя один шаблон на все работы."""
    src = load_lab(lid)
    if not src.get("sample"):
        raise HTTPException(400, "У этой лабы нет образца")
    tpl = LAB_TITLES / f"{lid}.docx"
    n = 0
    for f in LABS_DIR.glob("*.json"):
        try:
            other = load_lab(f.stem)
        except Exception:  # noqa: BLE001
            continue
        if other["id"] == lid or (other.get("discipline") or "") != (src.get("discipline") or ""):
            continue
        other["sample"] = dict(src["sample"])
        if tpl.exists():
            (LAB_TITLES / f"{other['id']}.docx").write_bytes(tpl.read_bytes())
        save_lab(other)
        n += 1
    return {"labs": n}


@app.get("/api/labs/{lid}/kit")
def lab_kit(lid: str):
    """Проверка комплекта перед упаковкой: код, отчёт, инструкция, скриншот запуска, задание."""
    import labkit
    lab = load_lab(lid)
    code = code_entries(lab["files"], lab["notes"], title=lab_name(lab), language=lab.get("language", "")) if lab["files"] else []
    shots = [s for s in lab.get("shots") or [] if (SHOTS_DIR / s["file"]).exists()]
    has_report = bool(lab["options"].get("report", True) and (lab.get("report") or "").strip())
    items = labkit.kit_check(bool(lab["files"]), has_report, any(n.endswith("Как запустить.txt") for n, _ in code),
                             shots, bool((lab.get("task") or "").strip() or lab.get("materials")),
                             need_shot=bool(lab["files"]))
    return {"items": items, "ok": all(i["ok"] for i in items)}


def code_level_for(lab=None):
    """Курс для уровня кода: ручной выбор в «Качество → Дополнительно» или курс из профиля."""
    q = load_settings().get("quality") or {}
    m = str(q.get("code_level") or "auto")
    if m in ("1", "3"):
        return int(m)
    if m == "as_is":
        return 0
    c = fileprops.course_level()
    return 1 if c == 1 else (3 if c >= 2 else 0)
