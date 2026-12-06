# flake8: noqa
"""Часть server.py: Схемы и графики.
Выполняется в пространстве имён server.py (см. SRV_PARTS там), поэтому импорты и общие функции берутся оттуда."""

# ---------- схемы и графики ----------
import diagrams  # noqa: E402

FIG_DIR = DATA_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)
PH_RE = re.compile(r"^\[(Рисунок|Рис\.|Схема|Диаграмма|График)[^\]]*\]$", re.I)


def fig_key(line):
    t = line.strip().strip("[]")
    t = re.sub(r"^(Рисунок|Рис\.|Схема|Диаграмма|График)\s*\d*\s*[.:]?\s*", "", t, flags=re.I)
    return re.sub(r"\s+", " ", t).strip().lower()


def placeholders(texts):
    """Заглушки по порядку. Одинаковые подписи в разных местах получают свои ключи: «окно программы#2»."""
    out, seen = [], {}
    for where, txt in texts:
        for line in (txt or "").split("\n"):
            t = line.strip()
            if PH_RE.match(t) and not re.match(r"^\[(Скриншот)", t, re.I):
                k = fig_key(t)
                if not k:
                    continue
                seen[k] = seen.get(k, 0) + 1
                key = k if seen[k] == 1 else f"{k}#{seen[k]}"
                out.append({"key": key, "line": t, "where": where})
    return out


def fig_doc(kind, did):
    if kind == "project":
        p = load_project(did)
        order = [it["heading"] for it in tu.parse_plan(p["plan"])]
        return p, [(h, p["sections"][h]) for h in order if p["sections"].get(h)], save_project, pdoc(p)
    lab = load_lab(did)
    return lab, [("Отчёт", lab["report"])], save_lab, ldoc(lab)


@app.post("/api/figures/scan")
def figures_scan(body: dict):
    obj, texts, _, _ = fig_doc(body["kind"], body["id"])
    figs = obj.get("figures") or {}
    items = placeholders(texts)
    for it in items:
        f = figs.get(it["key"])
        it["figure"] = f if f and f.get("file") and (FIG_DIR / f["file"]).exists() else None
        it["skip"] = bool(f and f.get("skip"))
    return {"items": items}


@app.post("/api/figures/make")
def figures_make(body: dict):
    kind, did = body["kind"], body["id"]
    obj, texts, saver, doc = fig_doc(kind, did)
    line = body.get("line") or f"[Рисунок. {body.get('description', '')}]"
    key = body.get("key") or fig_key(line)
    ctx = ""
    for where, txt in texts:
        if line in (txt or ""):
            ctx = f"Раздел «{where}»:\n{txt[:7000]}"
            break
    if not ctx and body.get("description"):
        ctx = body["description"]
    if obj.get("files"):
        ctx += "\n\nКод программы:\n" + prompts.code_digest(obj["files"], 30000)
    if kind == "lab" and obj.get("task"):
        ctx = f"Задание: {obj['task']}\n\n" + ctx
    hint = f"\nНужный тип схемы: {body['type']}." if body.get("type") else ""
    prompt = prompts.fill(prompts.get("figure_spec"), caption=key, topic=obj.get("topic") or obj.get("title") or "", context=ctx) + hint
    try:
        llm = make_llm(task="plan", doc=doc)
        spec = llm.complete_json("Ты рисуешь схемы для учебных работ и отвечаешь строго JSON. "
                                 "Если рисунок нельзя собрать из блоков (скриншот, фото), верни {\"type\":\"skip\"}.",
                                 prompt, diagrams.figure_schema(), 9000)
        if llm.truncated:
            raise HTTPException(400, "Схема получилась слишком большой и не поместилась в ответ. Упрости подпись или раздели схему на две.")
        if not isinstance(spec, dict) or spec.get("type") in (None, "skip"):
            spec = None
    except HTTPException:
        raise
    except (ValueError, json.JSONDecodeError):
        raise HTTPException(400, "Модель ответила не в формате схемы. Попробуй ещё раз.")
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, friendly_error(e))
    obj = fig_doc(kind, did)[0]
    obj.setdefault("figures", {})
    if spec is None:
        obj["figures"][key] = {"skip": True, "caption": key}
        saver(obj)
        return {"skip": True, "key": key}
    try:
        png = diagrams.render(spec)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"Не получилось нарисовать схему: {e}")
    name = f"{kind}_{did}_{int(time.time() * 1000)}.png"
    (FIG_DIR / name).write_bytes(png)
    old = (obj.get("figures") or {}).get(key) or {}
    if old.get("file"):
        (FIG_DIR / old["file"]).unlink(missing_ok=True)  # старая картинка не копится на диске
    caption = re.sub(r"^\[(Рисунок|Рис\.|Схема|Диаграмма|График)\s*\d*\s*[.:]?\s*", "", line.strip(), flags=re.I).rstrip("]").strip()
    obj["figures"][key] = {"file": name, "type": spec.get("type"), "caption": caption or key, "spec": spec}
    saver(obj)
    return {"key": key, "line": line, "figure": obj["figures"][key]}


@app.post("/api/figures/delete")
def figures_delete(body: dict):
    obj, _, saver, _ = fig_doc(body["kind"], body["id"])
    old = obj.get("figures", {}).pop(body["key"], None) or {}
    if old.get("file"):
        (FIG_DIR / old["file"]).unlink(missing_ok=True)
    saver(obj)
    return {"ok": True}


@app.get("/api/figures/img/{name}")
def figure_img(name: str):
    f = (FIG_DIR / name).resolve()
    if f.parent != FIG_DIR.resolve() or not f.exists():
        raise HTTPException(404)
    return FileResponse(f, media_type="image/png")
