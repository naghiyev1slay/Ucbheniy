# ---------- «Мои данные»: образцы по одному на тип работы ----------
# Из образца берётся форма, а не текст: иначе антиплагиат найдёт совпадения с твоей же прошлой работой.
SAMPLES_DIR = DATA_DIR / "samples"
SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
SAMPLE_SLOTS = {
    "title": {"label": "Титульный лист", "ext": [".docx"], "takes": "Вёрстку один в один, поля заполняет из профиля"},
    "course": {"label": "Курсовая или курсовой проект", "ext": [".docx"], "takes": "Структуру, поля и шрифты, подписи рисунков, таблиц и листингов"},
    "article": {"label": "Научная статья", "ext": [".docx"], "takes": "Шапку (УДК, аннотации, ключевые слова) и оформление списка литературы"},
    "deck": {"label": "Презентация", "ext": [".pptx"], "takes": "Шрифты, цвета и число слайдов"},
    "lab": {"label": "Отчёт по лабораторной", "ext": [".docx"], "takes": "Разделы отчёта, оформление и титульник"},
    "rules": {"label": "Требования кафедры (методичка)", "ext": [".pdf", ".docx", ".txt"], "takes": "Правила оформления, которые подмешиваются в промпт"},
}


def sample_meta(slot):
    f = SAMPLES_DIR / f"{slot}.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    except (OSError, ValueError):
        return None


def sample_file(slot, ext=None):
    m = sample_meta(slot)
    if not m:
        return None
    f = SAMPLES_DIR / f"{slot}{ext or m.get('ext', '')}"
    return f if f.exists() else None


@app.get("/api/samples")
def samples_list():
    return {"slots": [{"slot": k, **v, "sample": sample_meta(k)} for k, v in SAMPLE_SLOTS.items()]}


def _pptx_design(data):
    """Шрифты, цвета темы и число слайдов из образца презентации (theme1.xml)."""
    import zipfile as _zf
    z = _zf.ZipFile(io.BytesIO(data))
    theme = next((n for n in z.namelist() if re.match(r"ppt/theme/theme\d+\.xml$", n)), None)
    out = {"slides": sum(1 for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n))}
    if theme:
        x = z.read(theme).decode("utf-8", "ignore")
        cols = dict(re.findall(r"<a:(dk1|lt1|dk2|lt2|accent1|accent2)>\s*<a:(?:srgbClr val|sysClr [^>]*lastClr)=\"([0-9A-Fa-f]{6})\"", x))
        fonts = re.findall(r"<a:(?:major|minor)Font>\s*<a:latin typeface=\"([^\"]+)\"", x)
        out.update({"accent": cols.get("accent1", ""), "dark": cols.get("dk2") or cols.get("dk1", ""),
                    "font_title": fonts[0] if fonts else "", "font": fonts[1] if len(fonts) > 1 else ""})
    return out


@app.post("/api/samples/{slot}")
async def sample_upload(slot: str, file: UploadFile = File(...)):
    if slot not in SAMPLE_SLOTS:
        raise HTTPException(404, "Нет такого образца")
    spec = SAMPLE_SLOTS[slot]
    name = file.filename or ""
    ext = Path(name).suffix.lower()
    if ext not in spec["ext"]:
        raise HTTPException(400, f"Для «{spec['label']}» нужен файл {', '.join(spec['ext'])}")
    data = await read_limited(file, "pdf" if ext == ".pdf" else "docx")
    meta = {"name": name, "ext": ext, "at": int(time.time())}
    try:
        if ext == ".docx" and slot in ("title", "course", "article", "lab"):
            fmt = docx_tools.format_from_sample(data)
            meta["format"], meta["notes"] = fmt["format"], fmt["notes"]
            meta["structure"] = docx_tools.sample_structure(data)
            tpl, lines = docx_tools.title_template(data)
            meta["has_title"], meta["title_lines"] = bool(tpl), lines[:30]
            if tpl:
                (SAMPLES_DIR / f"{slot}_title.docx").write_bytes(tpl)
        elif slot == "deck":
            meta["design"] = _pptx_design(data)
        elif slot == "rules":
            text = tu.read_bytes(name, data) or ""
            meta["chars"] = len(text)
            (SAMPLES_DIR / "rules.txt").write_text(text, encoding="utf-8")
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"Не удалось разобрать файл: {e}")
    for old in SAMPLES_DIR.glob(f"{slot}.*"):  # новый образец заменяет старый: всегда по одному
        if old.suffix != ".json":
            old.unlink(missing_ok=True)
    (SAMPLES_DIR / f"{slot}{ext}").write_bytes(data)
    storage.write_json(SAMPLES_DIR / f"{slot}.json", meta)
    return {"slot": slot, "sample": meta}


@app.delete("/api/samples/{slot}")
def sample_delete(slot: str):
    if slot not in SAMPLE_SLOTS:
        raise HTTPException(404, "Нет такого образца")
    for f in SAMPLES_DIR.glob(f"{slot}*"):
        f.unlink(missing_ok=True)
    return {"ok": True}


def sample_rules_text(limit=20000):
    f = SAMPLES_DIR / "rules.txt"
    return f.read_text(encoding="utf-8")[:limit] if sample_meta("rules") and f.exists() else ""


def sample_for_prompt(slot):
    """Что образец задаёт для модели: только структура и форма, без текста образца."""
    m = sample_meta(slot) or {}
    bits = []
    if m.get("structure"):
        bits.append("Структура разделов как в принятой работе того же типа: " + "; ".join(m["structure"][:20]) + ".")
    if slot == "article" and m.get("title_lines"):
        bits.append("Шапка статьи устроена как в образце журнала (УДК, авторы, аннотация и ключевые слова на двух языках).")
    if bits:
        bits.append("Из образца берётся только форма: не переписывай и не пересказывай его текст.")
    return "\n".join(bits)


def sample_title_tpl(slot="title"):
    """Титульник из образца: сначала отдельный слот «Титульный лист», потом титульник образца этого типа работы."""
    for s in ([slot] if slot == "title" else ["title", slot]):
        f = SAMPLES_DIR / f"{s}_title.docx"
        if (sample_meta(s) or {}).get("has_title") and f.exists():
            return f.read_bytes()
    return None


def sample_format(slot):
    m = sample_meta(slot) or {}
    return {k: v for k, v in (m.get("format") or {}).items()}
