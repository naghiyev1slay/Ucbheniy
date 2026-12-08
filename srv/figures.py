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
    return make_figure(body)


TRANSIENT = ("перегруж", "временно", "timeout", "time out", "connection", "связ", "429", "500", "502", "503", "529", "overloaded",
             "не в формате схемы", "не получилось нарисовать")


@app.post("/api/figures/make_all")
def figures_make_all(body: dict):
    """FIG-01: все незаполненные места под рисунки по очереди, с ограниченными повторами и отчётом по каждому.
    Ни один рисунок не пропадает молча: в ответе и в документе (fig_report) есть итог по каждому месту."""
    kind, did = body["kind"], body["id"]
    obj, texts, saver, _ = fig_doc(kind, did)
    fs = load_settings().get("figures") or {}
    retries = max(0, min(3, int(fs.get("retries", 2))))
    max_run = max(1, min(50, int(body.get("max") or fs.get("max_run", 12))))  # AI-02: лимит схем за один запуск
    budget = float(fs.get("budget_usd") or 0)  # AI-02: потолок расхода за запуск, 0 = без потолка
    todo = figure_todo(obj, texts, body.get("redo"))
    left = max(0, len(todo) - max_run)
    todo = todo[:max_run]
    report, start_spend, stopped = [], SPEND.month(), ""
    for it in todo:
        if budget and SPEND.month() - start_spend >= budget:
            stopped = f"остановлено по потолку расхода ${budget:g} за запуск"
            break
        rec = {"key": it["key"], "line": it["line"], "where": it["where"], "attempts": 0, "status": "", "log": []}
        hint = ""
        for attempt in range(retries + 1):
            rec["attempts"] = attempt + 1
            try:
                r = make_figure({"kind": kind, "id": did, "line": it["line"], "key": it["key"], "hint": hint})
                rec["status"] = "skip" if r.get("skip") else "ok"
                if r.get("skip"):
                    rec["log"].append("модель: это скриншот или фото, схему не нарисовать")
                elif r.get("warning") and attempt < min(1, retries):
                    # качество проверяется геометрией схемы, а не числом токенов: одна перерисовка с подсказкой
                    rec["log"].append(f"попытка {attempt + 1}: {r['warning']} Перерисовываю с упрощёнными связями.")
                    hint = "\nПрошлая версия схемы получилась с пересечениями линий. Убери лишние и дублирующие связи, оставь главные."
                    continue
                elif r.get("warning"):
                    rec["log"].append(r["warning"])
                    rec["warning"] = r["warning"]
                break
            except HTTPException as e:
                msg = str(e.detail)
                rec["log"].append(f"попытка {attempt + 1}: {msg}")
                if not any(w in msg.lower() for w in TRANSIENT) or attempt == retries:
                    rec["status"], rec["error"] = "error", msg
                    break
                time.sleep(min(8, 2 * (attempt + 1)))  # временная ошибка: подождать и повторить
        report.append(rec)
    obj = fig_doc(kind, did)[0]
    spent = round(SPEND.month() - start_spend, 4)
    obj["fig_report"] = {"ts": time.time(), "items": report, "spent": spent, "left": left, "stopped": stopped}
    saver(obj)
    total = len(placeholders(texts))
    return {"total": total, "tried": len(report), "ok": sum(r["status"] == "ok" for r in report), "spent": spent,
            "left": left + (len(todo) - len(report)), "stopped": stopped, "max_run": max_run,
            "skip": [r for r in report if r["status"] == "skip"], "failed": [r for r in report if r["status"] == "error"], "items": report}


def figure_todo(obj, texts, redo=False):
    figs = obj.get("figures") or {}
    todo = [it for it in placeholders(texts)
            if redo or not ((figs.get(it["key"]) or {}).get("file") and (FIG_DIR / figs[it["key"]]["file"]).exists())]
    return [it for it in todo if not (figs.get(it["key"]) or {}).get("skip") or redo]


FIG_OUT_TOKENS = 1800  # средний ответ со схемой в JSON; по замерам на учебных схемах 1-3 тыс. токенов


@app.post("/api/figures/estimate")
def figures_estimate(body: dict):
    """AI-02: оценка расхода до запуска: сколько схем, какая модель, сколько в среднем и в худшем случае (все повторы)."""
    kind, did = body["kind"], body["id"]
    obj, texts, _, _ = fig_doc(kind, did)
    s = load_settings()
    fs = s.get("figures") or {}
    todo = figure_todo(obj, texts, body.get("redo"))
    max_run = max(1, min(50, int(fs.get("max_run", 12))))
    model = route_model(s, "figure")[0] or s["model"]
    ctx = sum(len(t or "") for _, t in texts)
    inp = int((len(prompts.get("figure_spec")) + min(ctx, 6000) + 1500) / 3.2)
    one = SPEND.cost(s["prices"], model, inp, 0, 0, 0) + SPEND.cost(s["prices"], model, 0, FIG_OUT_TOKENS, 0, 0)
    n = min(len(todo), max_run)
    retries = max(0, min(3, int(fs.get("retries", 2))))
    return {"count": len(todo), "run": n, "max_run": max_run, "model": model, "per_figure": round(one, 4),
            "total": round(one * n, 3), "worst": round(one * n * (1 + retries), 3), "retries": retries,
            "budget": float(fs.get("budget_usd") or 0)}


def make_figure(body):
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
    hint = (f"\nНужный тип схемы: {body['type']}." if body.get("type") else "") + str(body.get("hint") or "")[:400]
    prompt = prompts.fill(prompts.get("figure_spec"), caption=key, topic=obj.get("topic") or obj.get("title") or "", context=ctx) + hint
    try:
        llm = make_llm(task="figure", doc=doc)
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
        diagrams.LAST_GEOMETRY.clear()
        png = diagrams.render(spec)
        geo = dict(diagrams.LAST_GEOMETRY)
        from PIL import Image  # файл должен открываться и не быть пустым
        im = Image.open(io.BytesIO(png))
        im.load()
        if min(im.size) < 40:
            raise ValueError("пустая картинка")
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"Не получилось нарисовать схему: {e}")
    name = f"{kind}_{did}_{int(time.time() * 1000)}.png"
    (FIG_DIR / name).write_bytes(png)
    old = (obj.get("figures") or {}).get(key) or {}
    if old.get("file"):
        (FIG_DIR / old["file"]).unlink(missing_ok=True)  # старая картинка не копится на диске
    caption = re.sub(r"^\[(Рисунок|Рис\.|Схема|Диаграмма|График)\s*\d*\s*[.:]?\s*", "", line.strip(), flags=re.I).rstrip("]").strip()
    obj["figures"][key] = {"file": name, "type": spec.get("type"), "caption": caption or key, "spec": spec}
    if geo:
        # DIAG-01: итог проверки геометрии; остаток пересечений показываем, а не прячем
        obj["figures"][key]["geometry"] = geo
    saver(obj)
    warn = []
    if geo.get("crossings"):
        warn.append(f"линии пересекаются {geo['crossings']} раз")
    if geo.get("through"):
        warn.append(f"линия проходит через блок {geo['through']} раз")
    return {"key": key, "line": line, "figure": obj["figures"][key],
            "warning": ("Проверка схемы: " + ", ".join(warn) + ". Можно перерисовать или упростить связи.") if warn else ""}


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
