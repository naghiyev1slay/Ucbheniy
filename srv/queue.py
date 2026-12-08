# flake8: noqa
"""Часть server.py: Стоимость заранее, запрет сна, очередь на ночь.
Выполняется в пространстве имён server.py (см. SRV_PARTS там), поэтому импорты и общие функции берутся оттуда."""

# ---------- расчёт стоимости заранее ----------
def tok(text):
    return max(1, int(len(text or "") / 3.0))  # русский текст: примерно 3 символа на токен


import hashlib  # noqa: E402


def estimate_calls(calls, model_kind="model", searches=0):
    """calls: [(система, промпт, выход_токенов[, задача])]. Модель берётся по задаче, как при настоящей генерации.
    Кэш системного промпта живёт 5 минут: считаем его только для запросов, идущих подряд одной серией."""
    s = load_settings()
    r = s["reseller"]
    cache_ok = s["api_format"] == "anthropic" and not r.get("enabled")
    tot = {"inp": 0, "cr": 0, "cw": 0, "out": 0}
    cost = units = 0.0
    seen = set()
    models = set()
    for c in calls:
        system, prompt, o = c[0], c[1], c[2]
        task = c[3] if len(c) > 3 else ""
        model = route_model(s, task)[0] or (s["task_models"].get(task) if task else "") or s[model_kind]
        models.add(model)
        st, pt = tok(system), tok(prompt)
        inp = cr = cw = 0
        # весь промпт целиком: разные промпты с одинаковым началом кэшируются по отдельности (P3-15 аудита)
        key = (hashlib.sha256(system.encode("utf-8", "ignore")).hexdigest(), model, cache_ok)
        if cache_ok and st > 1024:
            if key in seen:
                cr = st
            else:
                cw = st
                seen.add(key)
        else:
            inp = st
        inp += pt
        cost += Usage.cost(s["prices"], model, inp, o, cr, cw)
        if r.get("enabled"):
            units += Usage.units(r, model, inp, o, cr, cw)
        for k, v in (("inp", inp), ("cr", cr), ("cw", cw), ("out", o)):
            tot[k] += v
    from usage import WEB_SEARCH_PRICE
    cost += searches * WEB_SEARCH_PRICE
    return {"requests": len(calls), "input": tot["inp"] + tot["cr"] + tot["cw"], "output": tot["out"], "cost": round(cost, 4),
            "units": round(units) if r.get("enabled") else None, "model": ", ".join(sorted(models)), "cache": cache_ok,
            "searches": searches, "note": "Оценка примерная: исправления по проверке и повторы при ошибках добавляют 10-30%."}


def project_calls(p, headings=None, review=False):
    items = tu.parse_plan(p["plan"])
    todo = tu.writable(items)
    alloc = tu.allocate_words(todo, safe_pages(p["pages"]) * CHARS_PER_PAGE)
    pe = dict(p, manual=(p.get("manual") or "") if not economy_on() else (p.get("manual") or "")[:9000])
    system = prompts.build_system(pe)
    mp = p.get("manual_pdf") or {}
    if p.get("manual_pdf_on") and mp.get("fits"):
        # страница PDF стоит примерно 1500-3000 токенов; для оценки берём 2200, то есть около 7000 символов
        system = re.sub(r"⟦PDF:\w+⟧", "x" * (mp["pages"] * 7000), system)
    calls = []
    for it in todo:
        if headings is not None and it["heading"] not in headings:
            continue
        if headings is None and p["sections"].get(it["heading"], "").strip():
            continue
        w = alloc.get(it["heading"], 400)
        o = {"sources": 1500, "keywords": 60, "abstract_en": 500, "defs": 400, "abstract": 500}.get(it["kind"], int(w * 2.5))
        extra = 4000 if it["kind"] in ("conclusion", "abstract", "defs") else 600
        calls.append((system, "x" * extra * 3, o, "text"))
        if review and it["kind"] not in ("sources", "keywords", "abstract_en", "defs"):
            calls.append((system, "x" * (o * 3 + 1500), 250, "review"))
            calls.append((system, "x" * (o * 3 + 1500), int(o * 0.3), "text"))  # примерно треть разделов правится после проверки
    return calls


@app.post("/api/estimate_pages")
def estimate_pages(body: dict):
    """Грубая оценка стоимости работы по объёму ещё до плана: для предупреждения о больших расходах (правка 8)."""
    pages = safe_pages(body.get("pages") or 30)
    kind = prompts.WORK_KINDS.get(body.get("work_type") or "", "course")
    n = max(5, round(pages / 2.6))  # примерно столько разделов в плане
    words = pages * CHARS_PER_PAGE / 7.2
    system = "x" * (14000 if kind == "vkr" else 9000)
    calls = [(system, "x" * 3000, 2500, "plan")]
    for _ in range(n):
        calls.append((system, "x" * 1800, int(words / n * 2.5), "text"))
    if body.get("review") or kind == "vkr":  # у ВКР проверка разделов рекомендуется
        for _ in range(n):
            calls.append((system, "x" * int(words / n * 7.5), 250, "review"))
    r = estimate_calls(calls)
    r["pages"] = pages
    r["level"] = "high" if pages >= 60 or r["cost"] >= 8 else "mid" if pages >= 35 or r["cost"] >= 3 else "low"
    return r


@app.post("/api/estimate")
def estimate(body: dict):
    kind = body.get("kind")
    review = bool(body.get("review"))
    if kind == "project":
        p = load_project(body["id"])
        calls = project_calls(p, body.get("headings"), review)
        if body.get("with_program") and not p["files"]:
            calls.append((prompts.build_system(dict(p, files=[])), "x" * 6000, 12000, "code"))
        if body.get("with_slides"):
            calls.append(("x" * 9000, "x" * 20000, 4000, "slides"))
        todo = tu.writable(tu.parse_plan(p["plan"]))
        need_src = any(i["kind"] == "sources" and (body.get("headings") is None or i["heading"] in body.get("headings")) and
                       not p["sections"].get(i["heading"], "").strip() for i in todo)
        searches = 10 if (p["options"].get("real_sources") and need_src) else 0
        if searches:
            calls.append(("x" * 3000, "x" * 40000, 4000, ""))  # результаты поиска приходят в контекст
        return estimate_calls(calls, searches=searches)
    if kind in ("lab", "batch"):
        labs = [load_lab(body["id"])] if kind == "lab" else []
        if kind == "batch":
            b = load_batch(body["id"])
            for it in b["items"]:
                if it.get("selected") and not it.get("skip") and it.get("status") != "done":
                    labs.append({**b, "number": it["number"], "title": it["title"], "task": it["task"]})
        calls = []
        for lab in labs:
            le = lab if not economy_on() else dict(lab, materials=[{"name": "в", "text": "x" * 9000}])
            a, bdyn = prompts.build_lab_system_parts(le)
            system = a + bdyn
            o = lab.get("options") or {}
            if o.get("code", True):
                calls.append((system, "x" * 2500, 4000, "code"))
                if review:
                    calls.append((system, "x" * 12000, 250, "review"))
            if o.get("report", True):
                calls.append((system, "x" * 13000, 2500, "report"))
                if review:
                    calls.append((system, "x" * 8000, 250, "review"))
            if o.get("explain"):
                calls.append((system, "x" * 14000, 2500, "explain"))
        return estimate_calls(calls)
    raise HTTPException(400, "unknown kind")


# ---------- не давать компьютеру уснуть, пока идёт очередь ----------
AWAKE = {"thread": None, "stop": None}


def _awake_loop(stop):
    """Запрет сна живёт в одном своём потоке: Windows привязывает его к потоку, который его поставил,
    поэтому включать и снимать нужно из одного и того же места."""
    import ctypes
    ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
    k = ctypes.windll.kernel32
    while not stop.wait(30):
        k.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
    k.SetThreadExecutionState(ES_CONTINUOUS)


@app.post("/api/keepawake")
def keepawake(body: dict):
    if not sys.platform.startswith("win"):
        return {"ok": False, "message": "только для Windows"}
    try:
        if body.get("on"):
            if AWAKE["thread"] and AWAKE["thread"].is_alive():
                return {"ok": True}
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
            stop = threading.Event()
            t = threading.Thread(target=_awake_loop, args=(stop,), daemon=True)
            t.start()
            AWAKE.update(thread=t, stop=stop)
        else:
            if AWAKE["stop"]:
                AWAKE["stop"].set()
            AWAKE.update(thread=None, stop=None)
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
        return {"ok": True, "note": "Не закрывай крышку ноутбука: в этом случае он всё равно уснёт."}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "message": str(e)}


# ---------- очередь на ночь ----------
QUEUE = DATA_DIR / "queue.json"


@app.get("/api/queue")
def get_queue():
    if QUEUE.exists():
        return json.loads(QUEUE.read_text(encoding="utf-8"))
    return {"items": [], "settings": {"review": True, "retries": 2, "stamps_max": 8, "export": True, "awake": True},
            "reports": []}


@app.put("/api/queue")
def put_queue(body: dict = Body(...)):
    storage.write_json(QUEUE, body)
    return {"ok": True}
