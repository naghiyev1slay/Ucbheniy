# flake8: noqa
"""Часть server.py: Лабы extra: пакет из методички.
Выполняется в пространстве имён server.py (см. SRV_PARTS там), поэтому импорты и общие функции берутся оттуда."""

# ---------- лабы extra: пакет из методички ----------
def new_batch():
    lab = new_lab()
    return {"id": uuid.uuid4().hex[:10], "kind": "batch", "created": time.time(), "updated": time.time(),
            "name": "", "discipline": "", "variant": "", "language": "", "materials": [], "wishes": "",
            "style_wishes": "", "options": lab["options"], "title_page": lab["title_page"], "items": []}


def bpath(bid):
    if not bid.isalnum():
        raise HTTPException(400, "bad id")
    return BATCH_DIR / f"{bid}.json"


def load_batch(bid):
    f = bpath(bid)
    if not f.exists():
        raise HTTPException(404, "Пакет не найден")
    b = new_batch()
    saved = json.loads(f.read_text(encoding="utf-8"))
    for k in ("options", "title_page"):
        b[k].update(saved.pop(k, {}) or {})
    b.update(saved)
    return b


def save_batch(b):
    b["updated"] = time.time()
    storage.write_json(bpath(b["id"]), b)


@app.get("/api/batches")
def list_batches():
    out = []
    for f in BATCH_DIR.glob("*.json"):
        try:
            b = new_batch() | json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        items = b["items"]
        out.append({"id": b["id"], "name": b["name"] or b["discipline"] or "Пакет лабораторных",
                    "discipline": b["discipline"], "variant": b["variant"], "language": b["language"],
                    "total": len(items), "selected": sum(1 for i in items if i.get("selected")),
                    "done": sum(1 for i in items if i.get("status") == "done"), "updated": b["updated"]})
    out.sort(key=lambda x: -x["updated"])
    return out


@app.post("/api/batches")
def create_batch(body: dict | None = None):
    b = new_batch()
    if body:
        b.update({k: v for k, v in body.items() if k in b and k not in ("id", "kind")})
    save_batch(b)
    return b


@app.get("/api/batches/{bid}")
def get_batch(bid: str):
    return load_batch(bid)


@app.put("/api/batches/{bid}")
def put_batch(bid: str, body: dict):
    b = load_batch(bid)
    b.update({k: v for k, v in body.items() if k in b and k not in ("id", "created", "kind")})
    save_batch(b)
    return {"ok": True}


@app.delete("/api/batches/{bid}")
def delete_batch(bid: str):
    to_trash("batch", bpath(bid))
    return {"ok": True}


@app.post("/api/batches/{bid}/material")
async def batch_material(bid: str, file: UploadFile = File(...), ocr: int = 0):
    text = await read_upload(file, ocr)
    extra = await material_pdf(file)
    if extra:
        (MAT_PDF_DIR / f"{extra['pdf']}.txt").write_text(text[:MANUAL_LIMIT], encoding="utf-8")
    b = load_batch(bid)
    b["materials"].append({"name": file.filename, "text": text[:MANUAL_LIMIT], **extra})
    save_batch(b)
    return {"materials": [mat_info(m) for m in b["materials"]],
            "empty": len(text.strip()) < 200}


@app.post("/api/stream/batch_list")
def stream_batch_list(body: dict):
    b = load_batch(body["batch_id"])
    if not b["materials"]:
        return JSONResponse({"error": "Сначала загрузи методичку"}, status_code=400)
    limit = max(1, min(40, int(body.get("limit") or 40)))
    fake_lab = {**b, "number": "", "title": "", "task": "",
                "materials": [dict(m, text=prompts.labs_outline(m["text"])) for m in b["materials"]]}  # все лабы методички видны
    static, _ = prompts.build_lab_system_parts(dict(fake_lab, _refs=refs_for_lab(fake_lab)), limit=120000)
    prompt = prompts.batch_list_prompt(b, limit)

    def gen():
        llm = make_llm(doc=("batch", b["id"], b.get("name") or b.get("discipline") or "Лабы extra"), task="plan")
        yield from llm.stream(static, prompt, 16000, mark=False)
        if llm.truncated:
            yield "\n\n[[ОБРЕЗАНО: список не поместился целиком, найди оставшиеся работы повторно или добавь вручную]]"
    return stream_response(gen)


@app.post("/api/parse_batch_list")
def parse_batch_list(body: dict):
    raw = body.get("raw", "")
    items = []
    parts = re.split(r"^[ \t]*===\s*LAB:\s*([^=\n]*?)\s*===[ \t]*$", raw, flags=re.M)
    for i in range(1, len(parts), 2):
        num, chunk = parts[i].strip(), parts[i + 1] if i + 1 < len(parts) else ""
        m_title = re.search(r"^\s*Тема:\s*(.+)$", chunk, re.M)
        m_task = re.search(r"^\s*Задание:\s*([\s\S]*)$", chunk, re.M)
        items.append({"number": num, "title": (m_title.group(1).strip() if m_title else ""),
                      "task": (m_task.group(1).strip() if m_task else chunk.strip()),
                      "selected": True, "lab_id": "", "status": "", "error": ""})
    return {"items": items}


@app.post("/api/batches/{bid}/make_lab/{idx}")
def batch_make_lab(bid: str, idx: int):
    """Создаёт (или пересоздаёт) обычную лабораторную из пункта пакета."""
    b = load_batch(bid)
    it = b["items"][idx]
    lab = None
    if it.get("lab_id") and lpath(it["lab_id"]).exists():
        lab = load_lab(it["lab_id"])
    fresh = lab is None
    if fresh:
        lab = new_lab()
    lab.update({"discipline": b["discipline"], "number": it["number"], "title": it["title"], "task": it["task"],
                "variant": b["variant"], "language": b["language"], "materials": b["materials"]})
    if fresh:  # у уже созданной лабы титульник, галочки и пожелания могли поправить руками: не затираем
        lab.update({"wishes": b["wishes"], "style_wishes": b["style_wishes"], "options": dict(b["options"]),
                    "title_page": dict(b["title_page"])})
    save_lab(lab)
    it["lab_id"] = lab["id"]
    save_batch(b)
    return {"lab_id": lab["id"]}
