"""2.3.2 Academic Intelligence & Quality Engine: навыки и маршрутизация, единый формат замечаний, карта согласованности,
источники, оригинальность, проверки лаб, цикл улучшения и эталонные сценарии (бенчмарки).
Всё без сети и без модели: модельные части проверяются через формат и подменённые ответы."""
import io
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import askills  # noqa: E402
import consistency  # noqa: E402
import plagiat  # noqa: E402
import qcheck  # noqa: E402
import srcverify  # noqa: E402
import textutils as tu  # noqa: E402


@pytest.fixture(scope="module")
def srv():
    import server
    return server


@pytest.fixture(scope="module")
def client(srv):
    from fastapi.testclient import TestClient
    c = TestClient(srv.app, base_url="http://127.0.0.1:8765")
    c.headers.update({"X-UW-Token": srv.SESSION_SECRET})
    return c


# ---------- навыки ----------
def test_skills_load_and_validate():
    sk = askills.load(force=True)
    assert len(sk) >= 12 and not askills._CACHE["errors"], askills._CACHE["errors"]
    for s in sk.values():
        assert s["origin"] == "builtin" and not askills.validate(s, s["name"])
        assert len(s["digest"]) <= 700


def test_skill_validation_catches_errors(tmp_path, monkeypatch):
    d = tmp_path / "bad-skill"
    d.mkdir()
    (d / "SKILL.md").write_text("---\nname: other\ntitle: X\nversion: one\nkinds: [mars]\nstages: [write]\ndigest: |\n  кратко\n---\n## Алгоритм\n1. шаг\n",
                                encoding="utf-8")
    monkeypatch.setattr(askills, "USER_DIR", tmp_path)
    askills.load(force=True)
    errs = askills._CACHE["errors"]["user:bad-skill"]
    assert any("не совпадает с папкой" in e for e in errs) and any("неизвестный тип" in e for e in errs)
    assert any("version" in e for e in errs) and any("Критерии качества" in e for e in errs)
    askills.load(force=True)


def test_skill_user_override(tmp_path, monkeypatch):
    import re
    src = re.sub(r"version: [\d.]+", "version: 2.0", (askills.BUILTIN / "academic-writer" / "SKILL.md").read_text(encoding="utf-8"), count=1)
    (tmp_path / "academic-writer").mkdir()
    (tmp_path / "academic-writer" / "SKILL.md").write_text(src, encoding="utf-8")
    monkeypatch.setattr(askills, "USER_DIR", tmp_path)
    s = askills.load(force=True)["academic-writer"]
    assert s["origin"] == "user" and s["version"] == "2.0"
    monkeypatch.undo()
    askills.load(force=True)


@pytest.mark.parametrize("kind,stage,must,mustnot", [
    ("coursework", "plan", {"research-expert"}, {"academic-editor"}),
    ("coursework", "write", {"academic-writer", "anti-hallucination"}, {"strict-professor"}),
    ("coursework", "sources", {"source-verification"}, set()),
    ("coursework", "fix", {"academic-editor"}, {"research-expert"}),
    ("lab", "write", {"laboratory-expert", "software-engineering"}, {"coursework-expert"}),
    ("software", "review", {"software-engineering"}, {"coursework-expert"}),
    ("defense", "defense", {"defense-trainer", "strict-professor"}, set()),
])
def test_skill_routing(kind, stage, must, mustnot):
    names = {s["name"] for s, _ in askills.route(kind, stage, {"has_code": True})}
    assert must <= names and not (mustnot & names), names
    assert len(names) <= askills.LIMIT[stage]


def test_skill_route_log_has_no_text(tmp_path, monkeypatch):
    monkeypatch.setattr(askills, "LOG", tmp_path / "log.jsonl")
    txt = askills.digest_block("coursework", "write", {"heading": "1.1 Секретный раздел"}, doc="abc123")
    assert "Academic Skills" in txt
    rec = json.loads((tmp_path / "log.jsonl").read_text(encoding="utf-8").strip())
    assert rec["kind"] == "coursework" and rec["stage"] == "write" and rec["skills"]
    assert "Секретный" not in json.dumps(rec, ensure_ascii=False)


def test_skills_in_prompts(srv, monkeypatch):
    import prompts
    p = {"id": "t", "topic": "Учёт абонентов", "work_type": "Курсовая работа", "pages": 20, "plan": "ВВЕДЕНИЕ", "sections": {}}
    s = prompts.section_prompt(p, {"kind": "chapter", "heading": "1.1 Анализ", "level": 2}, 500)
    assert "Академический автор" in s and "Защита от выдумок" in s
    assert "Академический автор" not in prompts.section_prompt(p, {"kind": "keywords", "heading": "Ключевые слова", "level": 1}, 50)
    real = srv.load_settings
    monkeypatch.setattr(srv, "load_settings", lambda: dict(real(), quality=dict(real()["quality"], skills=False)))
    assert "Академический автор" not in prompts.section_prompt(p, {"kind": "chapter", "heading": "1.1", "level": 2}, 500)


# ---------- проверка промптов: плейсхолдеры и противоречия ----------
def test_prompt_placeholders_known():
    import prompts
    # каждая переменная {x} в шаблоне должна чем-то подставляться: общие переменные проекта, лабы или свои у шаблона
    common = set(prompts.project_vars({"topic": "t", "work_type": "Курсовая работа", "pages": 10, "plan": "", "sections": {}})) | \
        set(prompts.lab_vars({"task": "", "options": {}})) | set(prompts.search_vars())
    extra = {"words", "heading", "chapter", "prev_tail", "digest", "section_wishes", "authors", "text", "options", "code", "a", "b",
             "facts", "checklist", "diffs", "count", "purpose", "source", "extra", "request", "query", "kind", "manual", "lang",
             "wishes", "materials", "number", "files", "role", "outline", "input", "remarks", "level", "data", "items", "notes", "name"}
    # плюс всё, что код реально передаёт в fill(...) именованными аргументами
    for f in list(ROOT.glob("*.py")) + list((ROOT / "srv").glob("*.py")):
        src = f.read_text(encoding="utf-8")
        for m in re.finditer(r"fill\(", src):
            depth, i, buf = 0, m.end(), ""
            while i < len(src):
                ch = src[i]
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    if depth == 0:
                        break
                    depth -= 1
                buf += ch
                i += 1
            extra |= set(re.findall(r"\b([a-z_]+)=", buf))
    unknown = {}
    for key, v in prompts.DEFAULTS.items():
        for var in set(re.findall(r"(?<!\{)\{([a-z_]+)\}(?!\})", v["text"])):
            if var not in common | extra:
                unknown.setdefault(key, []).append(var)
    assert not unknown, unknown


def test_prompts_have_no_conflicting_rules():
    import prompts
    full = "\n".join(v["text"] for v in prompts.DEFAULTS.values())
    assert "Не используй длинные (—)" not in full          # тире теперь по правилам пунктуации
    assert not re.search(r"гарантир\w+ (оригинальност|уникальност|процент)", full, re.I)
    assert not re.search(r"обход\w* антиплагиат|невидим\w+ символ\w* (добав|встав)", full, re.I)
    assert "Никаких уловок против проверки" in prompts.DEFAULTS["plagiat_rewrite"]["text"]


# ---------- единый формат замечаний ----------
def test_finding_format():
    x = qcheck.P(qcheck.G_CLEAN, "crit", "Раздел не написан", "ВВЕДЕНИЕ", fix={"kind": "write", "section": "ВВЕДЕНИЕ"})
    for k in ("id", "category", "severity", "where", "evidence", "why", "action", "auto", "status"):
        assert k in x
    assert x["severity"] == "critical" and x["category"] == "structure" and not x["auto"]
    y = qcheck.P(qcheck.G_FACTS, "warn", "Устаревшие даты обращения к источникам: 3", fix={"kind": "access_dates"})
    assert y["severity"] == "medium" and y["category"] == "sources" and y["auto"] and y["action"]
    z = qcheck.P(qcheck.G_FACTS, "warn", "x", fix={"kind": "drop_uncited"})
    assert z["status"] == "needs_user"
    # id не зависит от чисел: «3 даты» и «5 дат» это одна и та же проблема
    assert y["id"] == qcheck.P(qcheck.G_FACTS, "warn", "Устаревшие даты обращения к источникам: 5", fix={"kind": "access_dates"})["id"]
    s = qcheck.summarize([x, y, z])
    assert s["blocking"] == 1 and s["by_sev"]["critical"] == 1 and s["problems"][0]["severity"] == "critical"
    d = qcheck.diff([x, y], [y, z])
    assert [i["id"] for i in d["fixed"]] == [x["id"]] and len(d["left"]) == 1 and len(d["new"]) == 1


# ---------- эталонные сценарии ----------
SRC16 = "\n".join(f"{i}. Автор{i} А. А. Книга номер {i}. Москва : Наука, {2018 + i % 6}. 200 с." for i in range(1, 17))
INTRO_OK = """Актуальность темы связана с ростом числа абонентов.
Цель работы: разработка программного обеспечения для учёта сведений о телефонных абонентах.
Для достижения цели поставлены задачи:
1) проанализировать предметную область учёта абонентов;
2) спроектировать базу данных абонентов;
3) реализовать интерфейс программы.
Объект исследования: процесс учёта абонентов."""
PLAN_OK = "ВВЕДЕНИЕ\n1 Анализ предметной области учёта абонентов\n2 Проектирование базы данных абонентов\n3 Реализация интерфейса программы\nЗАКЛЮЧЕНИЕ\nСПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ"


def _project(**kw):
    p = {"id": "bench", "topic": "Учёт абонентов", "work_type": "Курсовой проект", "plan": PLAN_OK, "sections": {
        "ВВЕДЕНИЕ": INTRO_OK,
        "1 Анализ предметной области учёта абонентов": "Предметная область учёта абонентов описана в работах [1], [2], [3], [4], [5], [6]. Анализ показал потребности.",
        "2 Проектирование базы данных абонентов": "База данных абонентов спроектирована по подходам [7], [8], [9], [10], [11].",
        "3 Реализация интерфейса программы": "Интерфейс программы реализован с учётом рекомендаций [12], [13], [14], [15], [16].",
        "ЗАКЛЮЧЕНИЕ": "Проанализирована предметная область учёта абонентов. Спроектирована база данных абонентов. Реализован интерфейс программы. "
                      "Цель разработки программного обеспечения для учёта абонентов достигнута.",
        "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ": SRC16}}
    p.update(kw)
    return p


def _checks(p):
    items = tu.parse_plan(p["plan"])
    alloc = {i["heading"]: 0 for i in tu.writable(items)}
    m, cf = consistency.build(p, items)
    return qcheck.project_checks(p, items, alloc, {}) + cf, m


def test_bench_1_good_coursework():
    probs, m = _checks(_project())
    assert all(t["section"] and t["in_conclusion"] for t in m["tasks"]) and m["goal_in_conclusion"]
    assert not [x for x in probs if x["severity"] in ("critical", "high")], [x["title"] for x in probs]


def test_bench_2_broken_structure():
    p = _project()
    p["sections"]["ВВЕДЕНИЕ"] = "Работа посвящена абонентам. Подробности в приложении Б."
    p["sections"]["2 Проектирование базы данных абонентов"] = ""
    probs, m = _checks(p)
    titles = " | ".join(x["title"] for x in probs)
    assert "Раздел не написан" in titles and "приложение Б" in titles
    assert "не найдена цель" in titles and "не найден список задач" in titles
    assert all(x["status"] == "needs_user" for x in probs if x["category"] == "goals")


def test_bench_3_lab_real_results():
    rep = "## Результаты\nВывод программы:\n```\nСумма: 15\nСреднее: 3.0\n```\n## Вывод\nСумма равна 15."
    lab = {"id": "l", "report": rep, "files": [{"name": "a.py", "content": "print(1)"}], "last_run": {"ok": True, "stdout": "Сумма: 15\nСреднее: 3.0\n"}}
    probs = qcheck.lab_checks(lab)
    assert not [x for x in probs if x["category"] == "code"], [x["title"] for x in probs]
    assert qcheck.run_status(lab)["state"] == "run"


def test_bench_4_lab_unconfirmed_results():
    rep = "## Результаты\nВывод программы:\n```\nСумма: 15\n```"
    lab = {"id": "l", "report": rep, "files": [{"name": "a.py", "content": "print(1)"}], "last_run": {}}
    probs = qcheck.lab_checks(lab)
    assert any(x["title"] == "Вывод программы в отчёте не подтверждён запуском" and x["severity"] == "high" for x in probs)
    assert qcheck.run_status(lab)["state"] == "static"
    lab["last_run"] = {"ok": True, "stdout": "Итог: 99"}
    assert any("отличается от последнего запуска" in x["title"] for x in qcheck.lab_checks(lab))


def test_bench_5_software_run_vs_static():
    assert qcheck.run_status({"files": [{"name": "Program.cs"}], "last_run": {"ok": False}})["state"] == "failed"
    assert qcheck.run_status({"files": [], "last_run": {}})["state"] == "none"


class _Catalog:
    """Подменённые каталоги: одна запись с другим годом, остальные не находятся."""
    def get(self, url, params=None, **kw):
        q = json.dumps(params or {}, ensure_ascii=False) + url

        class R:
            status_code = 200

            def __init__(s, data):
                s._d = data

            def json(s):
                return s._d
        if "googleapis" in url and "Базы данных" in q:
            return R({"items": [{"volumeInfo": {"title": "Базы данных", "authors": ["Иванов И. И."], "publishedDate": "2015"}}]})
        if "crossref" in url and "10.9999" in url:
            return R({"message": {}})
        return R({"items": [], "results": [], "message": {"items": []}, "docs": []})


def test_bench_6_fake_source_and_conflict():
    rows = srcverify.verify_all(["1. Иванов, И. И. Базы данных : учебник / И. И. Иванов. — Москва : Наука, 2020. — 200 с.",
                                 "2. Петров П. П. Квантовые абоненты. DOI: 10.9999/fake.2024"], client=_Catalog())
    st = [srcverify.std_status(r) for r in rows]
    assert st == ["conflict", "unverified"], (st, rows)
    assert rows[0]["conflicts"][0] == {"field": "год", "entry": "2020", "catalog": "2015"}
    assert rows[0]["scope"] == "metadata"          # проверены метаданные, а не содержание
    # конфликт показывается пользователю, а не исправляется молча
    p = _project()
    items = tu.parse_plan(p["plan"])
    sc = {"missing": [2], "partial": [], "conflicts": [(1, rows[0]["conflicts"])], "unavailable": 1}
    probs = qcheck.project_checks(p, items, {}, {"src_check": sc})
    conf = [x for x in probs if "расхождение с каталогом" in x["title"]]
    assert conf and conf[0]["status"] == "needs_user" and "2015" in conf[0]["evidence"]
    assert any("выдуман" in x["title"] for x in probs) and any("Не проверено источников" in x["title"] for x in probs)


def test_bench_7_legal_matches_not_rewritten():
    secs = {"Глава": "«Информационная система — это совокупность средств обработки информации» [3].\n"
                     "База данных — это организованная совокупность данных.\n"
                     "Цель работы: разработка программы учёта.\n"
                     "Нормализация снижает избыточность данных и упрощает поддержку целостности ссылочных связей между таблицами базы, "
                     "что подтверждается многими исследованиями реляционной модели и практикой проектирования информационных систем."}
    cls = plagiat.classify_marks({"Глава": [0, 1, 2, 3]}, secs)["Глава"]
    assert cls == {"0": "quote", "1": "term", "2": "boilerplate", "3": "borrow"}
    assert [i for i, c in cls.items() if c in plagiat.REWRITE] == ["3"]


def test_bench_8_goal_tasks_conclusion_mismatch():
    p = _project()
    p["sections"]["ВВЕДЕНИЕ"] = INTRO_OK.replace("3) реализовать интерфейс программы.", "3) реализовать интерфейс программы;\n4) провести нагрузочное тестирование сервера.")
    p["sections"]["ЗАКЛЮЧЕНИЕ"] = "Работа выполнена."
    probs, m = _checks(p)
    t4 = [t for t in m["tasks"] if "нагрузочное" in t["task"]][0]
    assert not t4["section"] and t4["in_conclusion"] is False and m["goal_in_conclusion"] is False
    titles = [x["title"] for x in probs]
    assert "Задача из введения не решается ни в одном разделе" in titles and "В заключении не сказано, достигнута ли цель" in titles


def test_bench_9_docx_export_keeps_structure(srv):
    from fastapi.testclient import TestClient
    c = TestClient(srv.app, base_url="http://127.0.0.1:8765")
    c.headers.update({"X-UW-Token": srv.SESSION_SECRET})
    pr = c.post("/api/projects", json={"topic": "Экспорт", "work_type": "Курсовой проект", "pages": 5}).json()
    try:
        plan = "ВВЕДЕНИЕ\n1 Таблицы и рисунки\nЗАКЛЮЧЕНИЕ\nСПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ\nПРИЛОЖЕНИЕ А Листинг"
        body = ("Данные приведены в таблице 1 [1].\n\nТаблица 1 – Абоненты\n\n| ФИО | Номер |\n|---|---|\n| Иванов | 123 |\n\n"
                "Схема показана на рисунке 1.\n\n[Рисунок 1. Схема базы данных]\n\nКод вынесен в приложение А.")
        c.put(f"/api/projects/{pr['id']}", json={"plan": plan, "sections": {"ВВЕДЕНИЕ": "Введение работы.", "1 Таблицы и рисунки": body,
                                                                           "ЗАКЛЮЧЕНИЕ": "Итог.", "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ": "1. Иванов И. И. Книга. М., 2022.",
                                                                           "ПРИЛОЖЕНИЕ А Листинг": "```python\nprint(1)\n```"}})
        p = srv.load_project(pr["id"])
        data = srv.render_work(p, tu.parse_plan(p["plan"]))
        from docx import Document
        d = Document(io.BytesIO(data))
        text = "\n".join(x.text for x in d.paragraphs)
        assert len(d.tables) >= 1 and "Иванов" in d.tables[0].cell(1, 0).text
        assert "ВВЕДЕНИЕ" in text and "ЗАКЛЮЧЕНИЕ" in text and re.search(r"ПРИЛОЖЕНИЕ\s+А", text)
        assert "Таблица 1" in text and "Иванов И. И. Книга" in text
        issues, _, _ = srv.docx_tools.check_docx(data, srv.load_settings()["format"])
        assert not [i for i in issues if i.get("sev") == "err" and i.get("code") != "placeholder"], issues
        assert any(i.get("code") == "placeholder" for i in issues)   # незаполненный рисунок честно отмечен
    finally:
        c.delete(f"/api/projects/{pr['id']}")


# ---------- цикл улучшения и новые поля ответа ----------
def test_quality_improve_loop(client, srv):
    p = client.post("/api/projects", json={"topic": "Цикл", "work_type": "Курсовой проект", "pages": 5}).json()
    try:
        client.put(f"/api/projects/{p['id']}", json={"plan": "ВВЕДЕНИЕ\nСПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ", "sections": {
            "ВВЕДЕНИЕ": "Подпись: x\nТекст введения [2], потом [1].",
            "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ": "1. Первый А. Книга. 2020. (дата обращения: 01.01.2020)\n2. Второй Б. Книга. 2021."}})
        r0 = client.get(f"/api/q/project/{p['id']}").json()
        assert r0["map"] is not None and r0["cat_names"]["sources"] == "Источники"
        res = client.post(f"/api/q/project/{p['id']}/improve", json={}).json()
        assert res["before"] > res["after"] and res["fixed"] and res["log"]
        pp = client.get(f"/api/projects/{p['id']}").json()
        intro = pp["sections"]["ВВЕДЕНИЕ"]
        assert "Подпись" not in intro and intro.index("[1]") < intro.index("[2]")      # перенумеровано по порядку упоминания
        assert "2020)" not in pp["sections"]["СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ"]
        assert any("перед циклом улучшения" in v["label"] for v in client.get(f"/api/versions/project/{p['id']}").json()["items"])
        assert client.get(f"/api/q/project/{p['id']}").json()["improve"]["after"] == res["after"]
    finally:
        client.delete(f"/api/projects/{p['id']}")


def test_askills_endpoint(client):
    d = client.get("/api/askills").json()
    assert len(d["skills"]) >= 12 and not d["errors"] and "coursework" in d["routes"]
