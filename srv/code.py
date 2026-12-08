# flake8: noqa
"""Часть server.py: Запуск кода, отладчик, тесты, проектировщик, офисные лабы.
Выполняется в пространстве имён server.py (см. SRV_PARTS там), поэтому импорты и общие функции берутся оттуда."""

# ---------- запуск Python-кода ----------
SHOTS_DIR = DATA_DIR / "shots"
SHOTS_DIR.mkdir(parents=True, exist_ok=True)


RUN_ACK_TEXT = ("RUN_ACK: Код запускается на твоём компьютере с твоими правами. Это не песочница: приложение ограничивает память, "
                "число процессов и время работы, а в защитном режиме запрещает Python-программе сеть, запуск других программ и "
                "доступ к файлам вне её папки. Код, который намеренно обходит защиту, всё равно может навредить. "
                "Запускай только код, который понимаешь или который написал Claude по твоему заданию.")


def need_run_ack(body):
    """Перед первым запуском кода пользователь подтверждает, что понимает риск (пункт P1-01 аудита)."""
    s = load_settings()
    if s["code"].get("run_ack"):
        return
    if (body or {}).get("ack"):
        s["code"]["run_ack"] = True
        write_settings(s)
        return
    raise HTTPException(428, RUN_ACK_TEXT)


def run_code(kind, did, files, language, stdin, timeout=20):
    """Запуск Python или C#: консоль рисуется картинкой, у программы с окном снимается само окно."""
    lang = codetools.lang_of(files, language)
    if lang == "python":
        r = runner.run_python(files, stdin, timeout=timeout)
    elif lang == "csharp":
        r = codetools.run_csharp(files, stdin, timeout=timeout, work=DATA_DIR / "run_cs" / f"{kind}_{did}")
    else:
        raise HTTPException(400, "Запуск работает для Python и C#")
    if r.get("error"):
        raise HTTPException(400, r["error"])
    name = f"{did}_{int(time.time() * 1000)}.png"
    if r.get("window_png"):
        (SHOTS_DIR / name).write_bytes(r.pop("window_png"))
        r["window"] = True
    else:
        r.pop("window_png", None)
        cmd = "dotnet run" if lang == "csharp" else f"python {r['entry']}"
        (SHOTS_DIR / name).write_bytes(runner.console_png(r["entry"], r["stdout"], "" if r["ok"] else r["stderr"], cmd=cmd))
    r["shot"], r["lang"] = name, lang
    return r


@app.post("/api/labs/{lid}/run")
def lab_run(lid: str, body: dict):
    need_run_ack(body)
    lab = load_lab(lid)
    stdin = body.get("stdin", "")
    if stdin and not stdin.endswith("\n"):
        stdin += "\n"
    r = run_code("lab", lid, lab["files"], lab.get("language", ""), stdin, int(body.get("timeout") or 20))
    name = r.pop("shot")
    plot_names = []
    for i, data in enumerate(r.pop("plots", []) or []):  # графики matplotlib тоже идут в отчёт
        pn = f"{lid}_{int(time.time() * 1000)}_plot{i + 1}.png"
        (SHOTS_DIR / pn).write_bytes(data)
        plot_names.append(pn)
    r["plot_shots"] = plot_names
    if r.get("compile_error"):
        r["stderr"] = "Ошибки компиляции:\n" + r["stderr"]
    with storage.LOCK:
        lab = load_lab(lid)
        lab["last_input"] = body.get("stdin", "")
        lab["last_run"] = {"ok": r["ok"], "stdout": r["stdout"][-4000:], "stderr": r.get("stderr", "")[-1500:], "ts": time.time()}
        # LAB-03: удачный запуск сам кладёт снимок и графики в отчёт. Прошлые автоснимки заменяются, добавленные вручную остаются
        if r["ok"] and lab["options"].get("auto_shots", True) and lab["options"].get("report", True):
            auto = [{"file": name, "caption": "Окно программы" if r.get("window") else "Результат работы программы", "auto": True}]
            auto += [{"file": pn, "caption": f"График {i + 1}" if len(plot_names) > 1 else "График", "auto": True} for i, pn in enumerate(plot_names)]
            lab["shots"] = [s for s in lab.get("shots") or [] if not s.get("auto")] + auto
            r["auto_added"] = len(auto)
        save_lab(lab)
    return r | {"shot": name}


@app.post("/api/projects/{pid}/run")
def project_run(pid: str, body: dict):
    """Программа курсового: запуск, снимок окна или консоли. Снимок потом ставится вместо нужной заглушки рисунка."""
    need_run_ack(body)
    p = load_project(pid)
    if not p.get("files"):
        raise HTTPException(400, "В работе нет программы")
    stdin = body.get("stdin", "")
    if stdin and not stdin.endswith("\n"):
        stdin += "\n"
    r = run_code("project", pid, p["files"], "", stdin, int(body.get("timeout") or 20))
    r.pop("plots", None)
    with storage.LOCK:
        p = load_project(pid)
        p["last_run"] = {"ok": r["ok"], "stdout": r.get("stdout", "")[-4000:], "ts": time.time()}
        save_project(p)
    return r


def _code_obj(kind, did):
    if kind == "project":
        p = load_project(did)
        return p, p.get("files") or [], "", p.get("topic", ""), pdoc(p)
    lab = load_lab(did)
    return lab, lab.get("files") or [], lab.get("language", ""), lab.get("task", ""), ldoc(lab)


@app.post("/api/code/{kind}/{did}/trace")
def code_trace(kind: str, did: str, body: dict):
    """Визуальный отладчик: значения переменных по шагам (только Python)."""
    need_run_ack(body)
    _, files, lang, _, _ = _code_obj(kind, did)
    if codetools.lang_of(files, lang) != "python":
        raise HTTPException(400, "Пошаговое выполнение работает для Python")
    exe = runner.python_exe()
    if not exe:
        raise HTTPException(400, "Не найден Python для запуска")
    return codetools.trace_python(files, runner.pick_entry(files), body.get("stdin", ""), exe)


TEST_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["cases"], "properties": {"cases": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "required": ["name", "input", "expected"],
    "properties": {"name": {"type": "string"}, "input": {"type": "string"}, "expected": {"type": "string"}}}}}}


def _norm_out(t):
    return re.sub(r"\s+", " ", (t or "").replace(",", ".")).strip().lower()


@app.post("/api/code/{kind}/{did}/tests")
def code_tests(kind: str, did: str, body: dict = Body(default={})):
    """Таблица тестирования: тест-кейсы придумывает модель, а фактический результат даёт настоящий запуск."""
    need_run_ack(body)
    obj, files, lang, task, doc = _code_obj(kind, did)
    lang = codetools.lang_of(files, lang)
    if lang not in ("python", "csharp"):
        raise HTTPException(400, "Таблица тестирования работает для Python и C#")
    if codetools.csharp_kind(files) != "console" and lang == "csharp" or any(runner.GUI_RE.search(f["content"]) for f in files if f["name"].endswith(".py")):
        raise HTTPException(400, "У программы с окном нет консольного ввода. Для неё тесты пишутся вручную по сценариям.")
    prompt = prompts.fill(prompts.get("test_cases"), task=task or obj.get("topic", ""), code=prompts.code_digest(files, 40000))
    try:
        llm = make_llm(task="review", doc=doc)
        cases = (llm.complete_json("Ты тестировщик учебных программ.", prompt, TEST_SCHEMA, 4000) or {}).get("cases") or []
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, friendly_error(e))
    rows = []
    for c in cases[:8]:
        stdin = c["input"].replace("\\n", "\n")
        if stdin and not stdin.endswith("\n"):
            stdin += "\n"
        r = runner.run_python(files, stdin, 15) if lang == "python" else codetools.run_csharp(files, stdin, 15, work=DATA_DIR / "run_cs" / f"{kind}_{did}")
        if r.get("error"):
            raise HTTPException(400, r["error"])
        out = (r.get("stdout") or "")
        # из вывода убираем эхо ввода и приглашения, оставляем последние строки, где обычно ответ
        tail = [ln for ln in out.strip().split("\n") if ln.strip() and ln.strip() not in stdin.split("\n")][-3:]
        actual = "\n".join(tail) if r.get("ok") else ("ошибка: " + (r.get("stderr") or "").strip().split("\n")[-1])[:200]
        exp = _norm_out(c["expected"])
        ok = bool(exp) and (exp in _norm_out(out) or all(tok in _norm_out(out) for tok in exp.split()))
        rows.append({"name": c["name"], "input": c["input"].replace("\\n", "\n"), "expected": c["expected"], "actual": actual, "pass": ok})
    md = "Таблица N – Результаты тестирования программы\n\n| № | Что проверяется | Входные данные | Ожидаемый результат | Фактический результат | Вывод |\n|---|---|---|---|---|---|\n"
    md += "\n".join(f"| {i + 1} | {x['name']} | {x['input'].strip().replace(chr(10), '; ') or 'нет'} | {x['expected']} | {x['actual'].replace(chr(10), '; ')} | {'совпадает' if x['pass'] else 'не совпадает'} |"
                     for i, x in enumerate(rows))
    return {"rows": rows, "passed": sum(x["pass"] for x in rows), "failed": sum(not x["pass"] for x in rows), "markdown": md}


DEV_TOOLS = {"tz": ("dev_tz", "Техническое задание"), "operator": ("dev_operator", "Руководство оператора"),
             "pmi": ("dev_pmi", "Программа и методика испытаний"), "arch": ("dev_arch", "Архитектура программы"),
             "structure": ("dev_structure", "Структура проекта"), "docs": ("dev_docs", "README"), "review": ("dev_review", "Code review"),
             "complexity": ("dev_complexity", "Сложность алгоритмов"), "security": ("dev_security", "Поиск уязвимостей"),
             "tests": ("dev_tests", "Модульные тесты")}
ESPD = {"tz": "ТЕХНИЧЕСКОЕ ЗАДАНИЕ", "operator": "РУКОВОДСТВО ОПЕРАТОРА", "pmi": "ПРОГРАММА И МЕТОДИКА ИСПЫТАНИЙ"}


@app.post("/api/stream/devtool")
def stream_devtool(body: dict):
    """AI-проектировщик программ: ЕСПД, архитектура, структура, README, ревью, сложность, уязвимости, тесты."""
    tool = body.get("tool")
    if tool not in DEV_TOOLS:
        return JSONResponse({"error": "Неизвестный инструмент"}, status_code=400)
    obj, files, lang, task, doc = _code_obj(body["kind"], body["id"])
    text = ""
    if body["kind"] == "project":
        text = "\n\n".join(f"## {h}\n{t[:3000]}" for h, t in obj["sections"].items() if t.strip())[:15000]
    prompt = prompts.fill(prompts.get(DEV_TOOLS[tool][0]), topic=obj.get("topic") or lab_name(obj) if body["kind"] == "lab" else obj.get("topic", ""),
                          task=task or obj.get("wishes", ""), text=text, code=prompts.code_digest(files, 60000) if files else "кода пока нет")
    if body.get("wishes"):
        prompt += f"\n\nПожелания: {body['wishes']}"

    def gen():
        llm = make_llm(task="report", doc=doc)
        yield from llm.stream("Ты опытный разработчик и преподаватель, пишешь документацию по ГОСТ ЕСПД и разбираешь студенческий код.", prompt, 12000)
    return stream_response(gen)


@app.post("/api/code/{kind}/{did}/devtool_save")
def devtool_save(kind: str, did: str, body: dict):
    """Результат инструмента сохраняется: документ ЕСПД в Word, README и тесты как файлы решения."""
    tool, text = body.get("tool"), body.get("text", "")
    obj, files, _, _, _ = _code_obj(kind, did)
    if tool in ("docs", "tests"):
        new = [{"name": "README.md", "lang": "markdown", "content": re.sub(r"^```\w*\n|```\s*$", "", text.strip())}] if tool == "docs" else \
            [{"name": n, "lang": "", "content": c} for n, c in re.findall(r"===\s*FILE:\s*(.+?)\s*===\s*\n```[\w#+-]*\n([\s\S]*?)```", text)]
        if not new:
            raise HTTPException(400, "В ответе нет файлов")
        names = {f["name"] for f in new}
        obj["files"] = [f for f in files if f["name"] not in names] + new
        for f in obj["files"][-len(new):]:
            f["no_listing"] = True  # тесты и README не нужны в листинге пояснительной записки
        (save_project if kind == "project" else save_lab)(obj)
        return {"files": obj["files"], "added": [f["name"] for f in new]}
    if tool in ESPD:
        name = f"{DEV_TOOLS[tool][1]} {obj.get('name') or obj.get('topic') or lab_name(obj)}"
        f = keep_old(EXPORTS_DIR / "ЕСПД" / (tu.slugify(name, 90) + ".docx"))
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(build_plain_docx(tu.fix_dashes(text), load_settings()["format"], heading=ESPD[tool]))
        obj.setdefault("espd", {})[tool] = text
        (save_project if kind == "project" else save_lab)(obj)
        return {"path": str(f), "filename": f.name, "rel": str(f.relative_to(EXPORTS_DIR))}
    raise HTTPException(400, "Этот результат сохраняется вручную: скопируй его в нужный раздел")


@app.post("/api/labs/{lid}/office")
def lab_office(lid: str, body: dict = Body(default={})):
    """Офисная лаба: модель описывает книгу Excel (формулы, диаграммы) или документ Word по JSON-схеме, файл собираем сами."""
    lab = load_lab(lid)
    kind = "docx" if "word" in (lab.get("language") or "").lower() or body.get("kind") == "docx" else "xlsx"
    prompt = prompts.fill(prompts.get("office_" + kind), task=lab.get("task", ""), variant=lab.get("variant", ""),
                          wishes=(body.get("request") or "") + ("\n" + lab["wishes"] if lab.get("wishes") else ""))
    try:
        llm = make_llm(doc=ldoc(lab), task="code")
        spec = llm.complete_json(prompts.build_lab_system_parts(eco_l(lab)), prompt, office.XLSX_SCHEMA if kind == "xlsx" else office.DOCX_SCHEMA, 16000)
        data = office.build_xlsx(spec) if kind == "xlsx" else office.build_docx(spec)
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, friendly_error(e))
    name = f"Результат.{kind}.json"
    with storage.LOCK:
        lab = load_lab(lid)
        HIST.add("lab", lid, "files", lab["files"], "до создания офисного файла")
        lab["files"] = [f for f in lab["files"] if f["name"] != name] + [{"name": name, "lang": "json", "content": json.dumps(spec, ensure_ascii=False, indent=1), "no_listing": True}]
        if spec.get("notes"):
            lab["notes"] = spec["notes"]
        shots = []
        if kind == "xlsx":  # картинки листа для отчёта: формулы и значения
            for formulas, cap in ((True, "Лист с формулами"), (False, "Лист с исходными данными")):
                sn = f"{lid}_{int(time.time() * 1000)}_{'f' if formulas else 'v'}.png"
                (SHOTS_DIR / sn).write_bytes(office.sheet_png(spec, formulas=formulas))
                shots.append({"file": sn, "caption": cap})
        save_lab(lab)
    tmp = EXPORTS_DIR / "_preview"
    tmp.mkdir(parents=True, exist_ok=True)
    (tmp / f"{lid}.{kind}").write_bytes(data)
    return {"files": lab["files"], "kind": kind, "shots": shots, "notes": spec.get("notes", ""),
            "sheets": [s_.get("name") for s_ in spec.get("sheets") or []], "preview_path": str(tmp / f"{lid}.{kind}")}


@app.post("/api/figures/attach")
def figures_attach(body: dict):
    """Снимок запуска (окно программы, консоль) становится картинкой для заглушки «[Рисунок N. ...]»."""
    obj, _, saver, _ = fig_doc(body["kind"], body["id"])
    shot = SHOTS_DIR / Path(body["shot"]).name
    if not shot.exists():
        raise HTTPException(404, "Снимок не найден")
    key, line = body["key"], body.get("line", "")
    name = f"{body['kind']}_{body['id']}_{int(time.time() * 1000)}.png"
    (FIG_DIR / name).write_bytes(shot.read_bytes())
    obj.setdefault("figures", {})
    old = obj["figures"].get(key) or {}
    if old.get("file"):
        (FIG_DIR / old["file"]).unlink(missing_ok=True)
    caption = re.sub(r"^\[(Рисунок|Рис\.)\s*\d*\s*[.:]?\s*", "", line.strip(), flags=re.I).rstrip("]").strip() or key
    obj["figures"][key] = {"file": name, "type": "screenshot", "caption": caption}
    saver(obj)
    return {"key": key, "figure": obj["figures"][key]}


@app.post("/api/labs/{lid}/pip")
def lab_pip(lid: str, body: dict):
    """Не хватает библиотеки (numpy и т.п.): ставим её в Python, которым запускается код, а не переписываем лабу."""
    mod = re.sub(r"[^\w.\-]", "", body.get("module", ""))
    if not mod:
        raise HTTPException(400, "Не указана библиотека")
    names = {"sklearn": "scikit-learn", "cv2": "opencv-python", "PIL": "pillow", "yaml": "pyyaml", "bs4": "beautifulsoup4"}
    exe = runner.python_exe()
    if not exe:
        raise HTTPException(400, "Не найден Python для запуска")
    r = subprocess.run(exe + ["-m", "pip", "install", "-q", names.get(mod, mod)], capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        raise HTTPException(400, f"Не удалось установить {mod}: {r.stderr.strip().splitlines()[-1] if r.stderr.strip() else 'ошибка pip'}")
    return {"ok": True}


@app.post("/api/labs/{lid}/datafile")
async def lab_datafile(lid: str, file: UploadFile = File(...)):
    """Файл с исходными данными из задания кладётся рядом с программой при запуске, но не попадает в листинг."""
    data = await read_limited(file, "data")
    for enc in ("utf-8-sig", "cp1251"):
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            text = None
    if text is None:
        raise HTTPException(400, "Это не текстовый файл. Подходят txt, csv, json и подобные.")
    with storage.LOCK:
        lab = load_lab(lid)
        name = Path(file.filename).name
        lab["files"] = [f for f in lab["files"] if f["name"] != name] + [{"name": name, "lang": "", "content": text, "no_listing": True}]
        save_lab(lab)
    return {"files": lab["files"]}


@app.get("/api/shots/{name}")
def get_shot(name: str):
    f = (SHOTS_DIR / name).resolve()
    if f.parent != SHOTS_DIR.resolve() or not f.exists():
        raise HTTPException(404)
    return FileResponse(f, media_type="image/png")


@app.post("/api/stream/test_input")
def stream_test_input(body: dict):
    lab = load_lab(body["lab_id"])
    prompt = prompts.fill(prompts.get("test_input"), task=lab["task"] or lab["title"], code=prompts.files_block(lab["files"]))

    def gen():
        llm = make_llm("style_model", doc=ldoc(lab), task="review")
        yield from llm.stream("Ты помогаешь проверить учебную программу. Отвечай только данными.", prompt, 400)
    return stream_response(gen)
