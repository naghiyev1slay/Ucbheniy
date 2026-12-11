# flake8: noqa
"""Часть server.py: Генерация плана и разделов потоком.
Выполняется в пространстве имён server.py (см. SRV_PARTS там), поэтому импорты и общие функции берутся оттуда."""

# ---------- генерация (потоком) ----------
def stream_response(gen_factory):
    """Открываем поток заранее: если ключ неверный, отдаём понятную ошибку JSON-ом."""
    try:
        gen = gen_factory()
        first = next(gen, "")
    except HTTPException as e:
        return JSONResponse({"error": e.detail}, status_code=400)
    except Exception as e:  # noqa: BLE001
        return JSONResponse({"error": friendly_error(e)}, status_code=502)

    def body():
        yield first
        try:
            yield from gen
        except Exception as e:  # noqa: BLE001
            yield f"\n\n[[ОШИБКА: {friendly_error(e)}]]"

    return StreamingResponse(body(), media_type="text/plain; charset=utf-8",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/stream/plan")
def stream_plan(body: dict):
    p = load_project(body["project_id"])
    wishes = body.get("wishes", p.get("plan_wishes", ""))

    def gen():
        llm = make_llm(doc=pdoc(p), task="plan")
        yield from llm.stream(prompts.build_system(eco_p(p), include_plan=False), prompts.plan_prompt(p, wishes), 2000)
    return stream_response(gen)


@app.post("/api/stream/section")
def stream_section(body: dict):
    p = load_project(body["project_id"])
    heading = body["heading"]
    items = tu.parse_plan(p["plan"])
    todo = tu.writable(items)
    it = next((x for x in todo if x["heading"] == heading), None)
    if it is None:
        return JSONResponse({"error": "Раздел не найден в плане"}, status_code=400)
    alloc = tu.allocate_words(todo, safe_pages(p["pages"]) * CHARS_PER_PAGE)
    words = alloc.get(heading, 400)
    prev_tail = ""
    if it["kind"] in ("chapter", "sub", "other"):
        for prev in reversed(todo[:todo.index(it)]):
            t = p["sections"].get(prev["heading"], "").strip()
            if t and prev["kind"] in ("chapter", "sub", "other"):
                prev_tail = t[-1500:]
                break
    dig = tu.digest(p["sections"], todo, limit=1500 if it["kind"] == "defs" else 700) \
        if it["kind"] in ("conclusion", "intro", "abstract", "keywords", "abstract_en") else ""
    if it["kind"] == "defs":
        # сокращения берём из всего текста программой, а не из обрывков разделов
        full = "\n".join(p["sections"].get(x["heading"], "") for x in todo if x["kind"] not in ("defs", "sources"))
        dig = tu.abbreviations_context(full)
    if it["kind"] == "intro" and dig:
        dig = "Что реально написано в главах (задачи и описание работы во введении должны с этим совпадать):\n" + dig
    if it["kind"] in ("chapter", "sub", "other"):
        others = tu.outline_digest(p["sections"], todo, exclude=heading)
        if others:
            prev_tail = (prev_tail + "\n\n" if prev_tail else "") + \
                "Краткое содержание уже написанных разделов (не повторяй их определения и рассуждения, не противоречь им):\n" + others
    if it["kind"] in ("abstract", "keywords", "abstract_en"):
        ab = next((p["sections"].get(x["heading"], "") for x in todo if x["kind"] == "abstract"), "")
        kw = next((p["sections"].get(x["heading"], "") for x in todo if x["kind"] == "keywords"), "")
        dig = (f"Аннотация:\n{ab}\n\n{kw}\n\n" if it["kind"] == "abstract_en" and ab else "") + dig
    wishes = body.get("wishes") or p["section_wishes"].get(heading, "")
    prompt = prompts.section_prompt(p, it, words, tu.chapter_title(items, it), prev_tail, dig, wishes)
    if body.get("variant"):
        prompt += ("\n\nЭто альтернативный вариант раздела: другая подача, другая структура абзацев и другие примеры, "
                   "тот же объём и тот же смысл. Не повторяй формулировки прошлой версии:\n<<<\n"
                   + p["sections"].get(heading, "")[:6000] + "\n>>>")
    max_tokens = {"sources": 6000, "appendix": 12000, "abstract": 2000, "keywords": 600, "defs": 3000,
                  "abstract_en": 3000}.get(it["kind"], min(16000, int(words * 3.2) + 1500))
    style_after = bool(body.get("style_after")) and it["kind"] not in ("sources", "keywords", "abstract_en", "defs")

    if it["kind"] == "appendix" and p["files"] and is_code_appendix(heading):
        def gen_fixed():
            yield "[Листинг программы вставится сюда автоматически из вкладки «Программа» при сборке Word]"
        return stream_response(gen_fixed)

    def gen():
        llm = make_llm(doc=pdoc(p), task="text")
        if not style_after:
            sysp = prompts.build_system(eco_p(p))
            got = []
            for piece in llm.stream(sysp, prompt, max_tokens, mark=False):
                got.append(piece)
                yield piece
            # раздел кончился на полуслове без признака лимита: один раз дописываем
            if not llm.truncated and it["kind"] not in ("sources", "keywords", "defs") and not tu.ends_complete("".join(got)):
                for piece in llm.continue_from(sysp, prompt, "".join(got), max_tokens):
                    got.append(piece)
                    yield piece
            if llm.truncated:
                yield "\n\n[[ОБРЕЗАНО: текст упёрся в лимит длины, проверь конец раздела]]"
            return
        draft = llm.complete(prompts.build_system(eco_p(p)), prompt, max_tokens)
        yield from rewrite_gen(draft, "", p.get("style_wishes", ""), pdoc(p))
    return stream_response(gen)


def is_code_appendix(heading):
    return bool(re.search(r"листинг|код|программ", heading, re.I))


@app.post("/api/stream/project_code")
def stream_project_code(body: dict):
    p = load_project(body["project_id"])
    request = (body.get("request") or "").strip()
    if not p["topic"].strip():
        return JSONResponse({"error": "Укажи тему работы"}, status_code=400)
    prompt = prompts.project_revise_prompt(p, request) if request and p["files"] else prompts.project_code_prompt(p, request)
    def gen():
        system = prompts.build_system(dict(eco_p(p), files=[]), include_plan=True)
        llm = make_llm(doc=pdoc(p), task="code")
        yield from llm.stream(system, prompt, 20000, mark=False)
        if llm.truncated:
            yield "\n\n[[ОБРЕЗАНО: код упёрся в лимит длины. Попроси доработать оставшиеся файлы]]"
    return stream_response(gen)


def ldoc(lab):
    return ("lab", lab["id"], lab_name(lab))


def skill_block(name, text, mode):
    """Материалы скилла, если они скачаны и включены в «Настройках». Подбор по всему тексту: один системный промпт на
    все куски, поэтому он кэшируется."""
    s = load_settings()
    if not (s.get("skills") or {}).get({"ru-editor": "editor", "en-ru-translator-adv": "translator"}[name], True):
        return ""
    return skillmat.block(name, text[:30000], 7000, academic=(mode != "live"))


def rewrite_gen(text, wishes, style_wishes, doc=None, mode="academic"):
    llm = make_llm("style_model", doc=doc, task="paraphrase")
    chunks = tu.split_chunks(text)
    prompts.PROFILE["_ctx_style_mode"] = mode
    mats = skill_block("ru-editor", text, mode)
    prev_out = ""
    for i, chunk in enumerate(chunks):
        if i:
            yield "\n\n"
        prompt = prompts.rewrite_prompt(chunk, wishes)
        if len(chunks) > 1:  # кусок видит соседей: без повторов и рваных переходов на стыках
            ctx = []
            if prev_out:
                ctx.append(f"Конец уже переписанного предыдущего куска (не повторяй, продолжи естественно):\n<<<\n{prev_out[-700:]}\n>>>")
            if i + 1 < len(chunks):
                ctx.append(f"Начало следующего куска (его не переписывай, только учти переход):\n<<<\n{chunks[i + 1][:400]}\n>>>")
            prompt += f"\n\nЭто кусок {i + 1} из {len(chunks)} длинного текста. Перепиши только кусок между тегами выше.\n" + "\n\n".join(ctx)
        out = []
        for piece in llm.stream(prompts.rewrite_system(style_wishes, mats), prompt, min(16000, len(chunk) // 2 + 2500)):
            out.append(piece)
            yield piece
        prev_out = "".join(out)


@app.post("/api/stream/rewrite")
def stream_rewrite(body: dict):
    text = body.get("text", "")
    if not text.strip():
        return JSONResponse({"error": "Пустой текст"}, status_code=400)
    style = body.get("style_wishes", "")
    doc, mode = None, body.get("style_mode") or "academic"
    if body.get("project_id"):
        p = load_project(body["project_id"])
        style = style or p.get("style_wishes", "")
        doc, mode = pdoc(p), p.get("style_mode") or "academic"
    return stream_response(lambda: rewrite_gen(text, body.get("wishes", ""), style, doc, mode))


@app.post("/api/stream/translate")
def stream_translate(body: dict):
    """Перевод английского текста (источника, статьи) на русский; кусками, с контекстом соседних кусков."""
    text = body.get("text", "")
    if not text.strip():
        return JSONResponse({"error": "Пустой текст"}, status_code=400)
    mode = body.get("style_mode") or "academic"

    def gen():
        llm = make_llm("style_model", task="translate")
        prompts.PROFILE["_ctx_style_mode"] = mode
        system = prompts.translate_system(skill_block("en-ru-translator-adv", text, mode))
        chunks = tu.split_chunks(text)
        prev = ""
        for i, chunk in enumerate(chunks):
            if i:
                yield "\n\n"
            prompt = prompts.translate_prompt(chunk)
            if len(chunks) > 1 and prev:
                prompt += f"\n\nКонец уже переведённого предыдущего куска (термины переводи так же, не повторяй его):\n<<<\n{prev[-700:]}\n>>>"
            out = []
            for piece in llm.stream(system, prompt, min(16000, len(chunk) + 3000)):
                out.append(piece)
                yield piece
            prev = "".join(out)
    return stream_response(gen)


# ---------- паспорт проекта: решения для всей работы одним запросом ----------
PASSPORT_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "stack": {"type": "string"}, "entities": {"type": "string"}, "routes": {"type": "string"},
        "names": {"type": "string"}, "example": {"type": "string"}, "numbers": {"type": "string"}, "terms": {"type": "string"},
        "need": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                 "properties": {"label": {"type": "string"}, "section": {"type": "string"}, "hint": {"type": "string"}},
                 "required": ["label", "section", "hint"]}},
    },
    "required": ["stack", "entities", "routes", "names", "example", "numbers", "terms", "need"],
}


@app.post("/api/projects/{pid}/passport")
def project_passport(pid: str, body: dict = None):
    """Первый запрос конвейера: паспорт проекта (JSON). Дальше он подкладывается в каждый промпт раздела,
    и разделы перестают спорить: один стек, одни имена функций, один сквозной пример. Поля need: данные,
    которые есть только у студента (замеры, эксперимент); пока они пусты, раздел ждёт данных и не пишется."""
    p = load_project(pid)
    if not (p.get("plan") or "").strip():
        raise HTTPException(400, "Сначала нужен план работы")
    heads = [it["heading"] for it in tu.writable(tu.parse_plan(p["plan"]))]
    code = prompts.files_block(p["files"])[:12000] if p.get("files") else ""
    prompt = (f"Тип работы: {p['work_type']}\nТема: {p['topic']}\nДисциплина: {p.get('discipline') or '-'}\n\nПлан:\n{p['plan']}\n\n"
              + (f"Методичка (начало):\n{p['manual'][:6000]}\n\n" if p.get("manual") else "")
              + (f"Код проекта (фрагмент):\n{code}\n\n" if code else "")
              + "Составь паспорт проекта: решения, которых будут держаться все разделы.\n"
              "stack: язык, фреймворки, СУБД и версии (если работа не про программирование, оставь пусто).\n"
              "entities: основные сущности и их поля. routes: маршруты, экраны или модули. names: имена функций, классов, шаблонов.\n"
              "example: один сквозной пример из предметной области темы, на котором держатся и теория, и практика.\n"
              "numbers: ожидаемые числа и показатели, только если они следуют из задания или кода; иначе пусто.\n"
              "terms: единое написание терминов (например: HTMX, а не htmx).\n"
              "need: только данные, которые может дать лишь студент: результаты его замеров, эксперимента, опроса, "
              "реальные показатели организации. Не включай то, что берётся из литературы или кода. section пиши точно "
              "как один из разделов плана: " + "; ".join(heads[:60]) + ". Если таких данных не нужно, верни пустой список.")
    llm = make_llm(doc=pdoc(p), task="plan")
    try:
        r = llm.complete_json("Ты научный руководитель и технический архитектор. Отвечаешь строго JSON.", prompt, PASSPORT_SCHEMA, 4000) or {}
    except (ValueError, KeyError) as e:
        raise HTTPException(502, f"Паспорт не составился: модель ответила не по формату ({e}). Попробуй ещё раз")
    old = {f.get("label"): f.get("value", "") for f in (p.get("passport") or {}).get("need") or []}
    need = []
    for f in r.get("need") or []:
        sec = f.get("section", "")
        if sec not in heads:  # раздел должен существовать, иначе статус «ждёт данных» повиснет на пустоте
            sec = next((h for h in heads if sec and (sec.lower() in h.lower() or h.lower() in sec.lower())), "")
        if sec:
            need.append({"label": f["label"][:120], "section": sec, "hint": f.get("hint", "")[:300], "value": old.get(f["label"], "")})
    p = load_project(pid)
    p["passport"] = {k: (r.get(k) or "").strip() for k in ("stack", "entities", "routes", "names", "example", "numbers", "terms")}
    p["passport"]["need"] = need
    p["passport"]["at"] = int(time.time())
    save_project(p)
    return p["passport"]
