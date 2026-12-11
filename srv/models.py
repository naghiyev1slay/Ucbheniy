# flake8: noqa
"""Часть server.py: Распознавание фото, автовыбор моделей, статусы.
Выполняется в пространстве имён server.py (см. SRV_PARTS там), поэтому импорты и общие функции берутся оттуда."""

# ---------- распознавание фото ----------
@app.post("/api/ocr")
async def ocr(files: list[UploadFile] = File(...)):
    import base64
    from PIL import Image
    heif = True
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
    except Exception:  # noqa: BLE001
        heif = False
    blocks = []
    total = 0
    for f in files[:10]:
        total += check_upload(f, "image")
        if total > UPLOAD_LIMITS["ocr_total"][0]:
            raise HTTPException(413, f"Фото вместе весят больше {UPLOAD_LIMITS['ocr_total'][0] // MB} МБ. Распознай их в несколько заходов.")
    for f in files[:10]:
        try:
            from PIL import ImageOps
            f.file.seek(0)
            im = Image.open(f.file)  # с диска, без копии в памяти; сверхбольшие картинки Pillow отклоняет сам
            im = ImageOps.exif_transpose(im)  # вертикальное фото с iPhone не уходит к модели боком
            im = im.convert("RGB")
            im.thumbnail((1800, 1800))
            bio = io.BytesIO()
            im.save(bio, "JPEG", quality=88)
            blocks.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                       "data": base64.b64encode(bio.getvalue()).decode()}})
        except Exception:  # noqa: BLE001
            if not heif and (f.filename or "").lower().endswith((".heic", ".heif")):
                raise HTTPException(400, f"«{f.filename}» в формате HEIC, а библиотека pillow-heif не установлена. Запусти START.bat "
                                         "(или start.sh на Mac) ещё раз или пришли фото в JPG или PNG.")
            raise HTTPException(400, f"Не удалось открыть «{f.filename}». Пришли фото в JPG или PNG.")
    blocks.append({"type": "text", "text": prompts.get("ocr")})
    try:
        llm = make_llm(task="plan", doc=("ocr", "photos", "Распознавание фото"))
        n = len(blocks) - 1
        # запрос к модели идёт минуты: в отдельном потоке, чтобы окно не замирало на это время
        text = await run_in_threadpool(llm.complete, "Ты точно переписываешь текст с фотографий учебных материалов.",
                                       [{"role": "user", "content": blocks}], min(32000, 3000 + 2500 * n))
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, friendly_error(e) + " Если модель не умеет читать картинки, выбери модель Claude.")
    return {"text": text.strip(), "truncated": bool(llm.truncated),
            "warning": "Текст не поместился целиком: распознай последние фото отдельно." if llm.truncated else ""}


# ---------- автовыбор моделей ----------
@app.post("/api/models/autodetect")
def models_autodetect(body: dict = Body(default={})):
    s = load_settings()
    gateway = bool(s["base_url"]) or s["api_format"] == "openai"
    fam = {"opus": ["opus-5.5", "claude-opus-5-5"], "sonnet": ["sonnet-5.5", "claude-sonnet-5-5"],
           "haiku": ["haiku-5.5", "claude-haiku-5-5"]}
    if not gateway:
        fam = {k: v[::-1] for k, v in fam.items()}
    found, tried, net_err = {}, [], None
    for family, names in fam.items():
        for name in names:
            tried.append(name)
            try:
                llm = LLM(s["api_key"], name, USAGE, proxy=s["proxy"], base_url=s["base_url"], api_format=s["api_format"])
                llm.complete("Ответь одним словом.", "ok", 5)
                found[family] = name
                break
            except Exception as e:  # noqa: BLE001
                if not _model_missing(e):
                    net_err = friendly_error(e)  # сбой сети или ключа это не «модель недоступна»
                    break
                continue
        if net_err:
            break
    if net_err:
        return {"ok": False, "message": f"Проверка прервана: {net_err} Настройки моделей не изменены."}
    if not found:
        return {"ok": False, "message": "Ни одна модель Claude не ответила. Проверь ключ, адрес API и формат."}
    strong = found.get("opus") or found.get("sonnet") or found.get("haiku")
    mid = found.get("sonnet") or strong
    cheap = found.get("haiku") or mid
    tm = {"plan": mid, "text": mid, "code": strong, "report": mid, "explain": cheap, "review": mid, "slides": mid,
          "trainer": cheap}
    if body.get("apply"):
        # ручной выбор не трогаем: заполняем только пустые задачи, если не просили заменить всё
        if body.get("replace_all"):
            s["task_models"].update(tm)
            s["model"], s["style_model"] = mid, mid
        else:
            for k, v in tm.items():
                if not s["task_models"].get(k):
                    s["task_models"][k] = v
        write_settings(s)
    return {"ok": True, "found": found, "task_models": tm, "model": mid, "applied": bool(body.get("apply")),
            "message": "Найдено: " + ", ".join(found.values()) + ". Предлагаю: код пишет самая сильная, проверки и объяснения дешёвая."}


def _model_missing(e):
    from llm import _is_model_error
    t = str(e).lower()
    return _is_model_error(e) or "not_found" in t or "404" in t


@app.get("/api/trainer_log/{kind}/{did}")
def trainer_log_get(kind: str, did: str):
    obj = load_project(did) if kind == "project" else load_lab(did)
    return {"msgs": obj.get("trainer_log") or []}


@app.post("/api/trainer_log/{kind}/{did}")
def trainer_log_put(kind: str, did: str, body: dict):
    """Диалог тренажёра защиты хранится в самой работе: ушёл на другую страницу, вернулся и продолжил."""
    with storage.LOCK:
        obj = load_project(did) if kind == "project" else load_lab(did)
        obj["trainer_log"] = (body.get("msgs") or [])[-60:]
        (save_project if kind == "project" else save_lab)(obj)
    return {"ok": True}


# ---------- статусы и эталоны ----------
STATUSES = ("", "ready", "sent", "rework", "passed", "passed_hard")


def _all(kind):
    d, maker = (PROJECTS_DIR, new_project) if kind == "project" else (LABS_DIR, new_lab)
    out = []
    for f in d.glob("*.json"):
        try:
            out.append(maker() | json.loads(f.read_text(encoding="utf-8")))
        except Exception:  # noqa: BLE001
            continue
    return out


def _is_base(x):
    return x.get("status") == "passed" and x.get("base")


def refs_for_lab(lab, n=2):
    cands = [x for x in _all("lab") if _is_base(x) and x["id"] != lab.get("id") and (x.get("files") or x.get("report", "").strip())]
    if not cands:
        return ""
    disc, lang = (lab.get("discipline") or "").strip().lower(), (lab.get("language") or "").strip().lower()
    # чужой эталон хуже, чем никакого: лаба на Python не задаёт стиль лабе на C#
    cands = [x for x in cands if (disc and x["discipline"].strip().lower() == disc) or (lang and x["language"].strip().lower() == lang)]
    if lang:
        cands = [x for x in cands if not x["language"].strip() or x["language"].strip().lower() == lang]
    if not cands:
        return ""

    def score(x):
        return ((2 if disc and x["discipline"].strip().lower() == disc else 0)
                + (1 if lang and x["language"].strip().lower() == lang else 0), x.get("status_at") or x["updated"])
    parts = []
    for x in sorted(cands, key=score, reverse=True)[:n]:
        block = [f"### Эталон: {lab_name(x)} ({x['discipline'] or 'дисциплина не указана'}, {x['language'] or 'язык не указан'})"]
        code, left = [], 3500
        for f in x.get("files") or []:
            if left <= 0:
                break
            code.append(f"Файл {f['name']}:\n{f['content'][:left]}")
            left -= len(f["content"])
        if code:
            block.append("Код:\n" + "\n\n".join(code))
        if x.get("report", "").strip():
            block.append("Отчёт (начало):\n" + x["report"].strip()[:2500])
        if x.get("explain", "").strip():
            block.append("Объяснение (начало):\n" + x["explain"].strip()[:1200])
        parts.append("\n".join(block))
    return "\n\n".join(parts)


def refs_for_project(p):
    cands = [x for x in _all("project") if _is_base(x) and x["id"] != p.get("id") and x.get("sections")]
    if not cands:
        return ""
    wt, disc = p.get("work_type"), (p.get("discipline") or "").strip().lower()
    cands = [x for x in cands if x["work_type"] == wt]  # реферат не задаёт стиль курсовому проекту
    if not cands:
        return ""
    x = max(cands, key=lambda x: ((2 if x["work_type"] == wt else 0) + (1 if disc and x["discipline"].strip().lower() == disc else 0),
                                  x.get("status_at") or x["updated"]))
    secs = [(h, t) for h, t in x["sections"].items() if t.strip()]
    intro = next((t for h, t in secs if "введен" in h.lower()), "")
    middle = max((t for h, t in secs if not re.search(r"введен|заключ|источник|литератур|приложен", h.lower())), key=len, default="")
    block = [f"### Эталон: {x['work_type']} «{x['topic']}»"]  # план эталона не даём: структура берётся из своей методички
    if intro:
        block.append("Введение (начало):\n" + intro[:1800])
    if middle:
        block.append("Фрагмент основной части:\n" + middle[:1500])
    if x.get("files"):
        block.append("Фрагмент кода программы:\n" + x["files"][0]["content"][:1500])
    return "\n".join(block)


@app.get("/api/refs")
def list_refs():
    out = []
    for p in _all("project"):
        done, total = progress(p)
        out.append({"kind": "project", "id": p["id"], "name": p["name"] or p["topic"] or "Без названия", "sub": p["work_type"],
                    "discipline": p["discipline"], "status": p["status"], "grade": p["grade"], "base": p["base"],
                    "ready": total and done == total, "updated": p["updated"]})
    for lab in _all("lab"):
        out.append({"kind": "lab", "id": lab["id"], "name": lab_name(lab), "sub": lab["language"] or "",
                    "discipline": lab["discipline"], "status": lab["status"], "grade": lab["grade"], "base": lab["base"],
                    "ready": bool(lab["files"]), "updated": lab["updated"]})
    out.sort(key=lambda x: -x["updated"])
    return out


@app.post("/api/status")
def set_status(body: dict):
    kind, did = body["kind"], body["id"]
    obj = load_project(did) if kind == "project" else load_deck(did) if kind == "deck" else load_lab(did)
    obj.setdefault("grade", "")
    obj.setdefault("base", False)
    if "status" in body and body["status"] in STATUSES:
        if body["status"] != obj.get("status"):
            obj["status_at"] = time.time()
            if body["status"] == "passed" and "base" not in body:
                obj["base"] = True  # сдано без затруднений: по умолчанию берём за основу
            if body["status"] != "passed":
                obj["base"] = False
        obj["status"] = body["status"]
    if "grade" in body:
        obj["grade"] = str(body["grade"])[:20]
    if "base" in body:
        obj["base"] = bool(body["base"]) and obj.get("status") == "passed"
    (save_project if kind == "project" else save_deck if kind == "deck" else save_lab)(obj)
    return {"status": obj.get("status", ""), "grade": obj["grade"], "base": obj["base"]}
