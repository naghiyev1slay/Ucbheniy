"""Unit-тесты по пунктам аудита. Запуск: python -m pytest tests -q
Сервер импортируется целиком, но генерации и сети нет: проверяется только логика."""
import io
import json
import sys
import threading
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def srv():
    import server
    return server


@pytest.fixture(scope="session")
def client(srv):
    from fastapi.testclient import TestClient
    c = TestClient(srv.app, base_url="http://127.0.0.1:8765")
    c.headers.update({"X-UW-Token": srv.SESSION_SECRET})
    return c


# ---------- P2-05: нумерация рисунков и таблиц ----------
def test_numbering_gaps_and_refs():
    from quality import check_numbering as chk
    r = chk([("x", "Как видно на рисунке 4\nРисунок 2 – Схема\nРисунок 4 – Окно")])
    assert "На рисунок 2 нет ссылки в тексте" in r
    assert not any("ссылка на рисунок 4" in x for x in r)
    assert any("пропуском" in x and "1, 3" in x for x in r)
    r = chk([("x", "На рисунке 5 показано\nРисунок 1 – А")])
    assert any("ссылка на рисунок 5" in x for x in r)
    assert chk([("x", "См. рисунки 1–3.\nРисунок 1 – А\nРисунок 2 – Б\nРисунок 3 – В")]) == []
    r = chk([("x", "В таблице 1.1 и таблице 1.3\nТаблица 1.1 – А\nТаблица 1.3 – Б\nТаблица 1.3 – В")])
    assert any("повторяется" in x for x in r) and any("1.2" in x for x in r)


# ---------- P1-04: адрес OpenAI-совместимого шлюза ----------
@pytest.mark.parametrize("base,url", [
    ("https://h.ru", "https://h.ru/v1/chat/completions"),
    ("https://h.ru/", "https://h.ru/v1/chat/completions"),
    ("https://h.ru/v1", "https://h.ru/v1/chat/completions"),
    ("https://h.ru/v1/", "https://h.ru/v1/chat/completions"),
    ("https://h.ru/v1/chat/completions", "https://h.ru/v1/chat/completions"),
    ("https://h.ru/v1/chat/completions/", "https://h.ru/v1/chat/completions"),
    ("https://h.ru/api/v1", "https://h.ru/api/v1/chat/completions"),
    ("", "https://api.openai.com/v1/chat/completions"),
])
def test_openai_url(base, url):
    from llm import openai_url
    assert openai_url(base) == url


# ---------- P1-02: AI-лаборатория закрыта до пароля ----------
def test_ailab_fail_closed(client, srv, tmp_path, monkeypatch):
    import hub
    monkeypatch.setattr(hub, "_lab_file", lambda: tmp_path / "ailab.json")
    hub._SESSIONS.clear()
    hub._FAILS.clear()
    for ep in ("run", "judge", "save", "apply"):
        assert client.post(f"/api/ailab/{ep}", json={}).status_code in (401, 403)
    assert client.post("/api/ailab/setup", json={"password": "123"}).status_code == 400
    r = client.post("/api/ailab/setup", json={"password": "очень-длинный-пароль"})
    tok = r.json()["token"]
    stored = json.loads((tmp_path / "ailab.json").read_text(encoding="utf-8"))
    assert tok != stored["auth"]["hash"] and stored["auth"]["algo"] == "pbkdf2_sha256" and len(stored["auth"]["salt"]) == 32
    assert client.post("/api/ailab/setup", json={"password": "другой-пароль-123"}).status_code == 409
    assert client.post("/api/ailab/save", json={"item": {"name": "x"}}, headers={"X-Lab-Token": "wrong-token"}).status_code == 401
    assert client.post("/api/ailab/save", json={"item": {"name": "x"}}, headers={"X-Lab-Token": tok}).status_code == 200
    for _ in range(5):
        client.post("/api/ailab/login", json={"password": "неверный"})
    assert client.post("/api/ailab/login", json={"password": "очень-длинный-пароль"}).status_code == 429
    hub._FAILS.clear()


# ---------- P2-10: запросы не из окна приложения ----------
def test_local_api_guard(srv):
    from fastapi.testclient import TestClient
    c = TestClient(srv.app, base_url="http://127.0.0.1:8765")
    assert c.post("/api/cancel", json={"id": "x"}).status_code == 403                       # без секрета
    assert c.post("/api/cancel", json={"id": "x"}, headers={"Origin": "https://evil.example"}).status_code == 403
    assert c.post("/api/cancel", json={"id": "x"}, headers={"Origin": "http://127.0.0.1:8765"}).status_code == 200
    assert c.post("/api/cancel", json={"id": "x"}, headers={"X-UW-Token": srv.SESSION_SECRET}).status_code == 200
    evil = TestClient(srv.app, base_url="http://evil.example")
    assert evil.get("/api/version").status_code == 403                                       # DNS rebinding
    assert c.get("/docs").status_code in (404, 405) or "swagger" not in c.get("/docs").text.lower()
    assert srv.SESSION_SECRET in c.get("/").text


# ---------- P2-08: резервные копии только из своей папки ----------
def test_backup_paths(tmp_path):
    from backup import Backups
    bdir = tmp_path / "copies"
    data = tmp_path / "data"
    data.mkdir()
    b = Backups(tmp_path, data, lambda: {"dir": str(bdir)}, lambda c: None)
    bdir.mkdir()
    good = bdir / "Резервная копия 1.zip"
    with zipfile.ZipFile(good, "w") as z:
        z.writestr("data/projects/a.json", json.dumps({"id": "a", "name": "A"}))
        z.writestr("data/../evil.json", "{}")
    outside = tmp_path / "outside.zip"
    outside.write_bytes(good.read_bytes())
    assert [d["id"] for d in b.docs(good.name)] == ["a"]
    for bad in ("../outside.zip", str(outside), "sub/x.zip", "", "x.txt"):
        with pytest.raises(FileNotFoundError):
            b.docs(bad)
    with pytest.raises(FileNotFoundError):
        b.restore_one(good.name, "data/../evil.json")
    b.restore_one(good.name, "data/projects/a.json")
    assert (data / "projects" / "a.json").exists() and not (tmp_path / "evil.json").exists()


# ---------- P1-03: пределы загрузок до чтения ----------
def test_upload_limits(srv):
    from starlette.datastructures import UploadFile
    small = UploadFile(file=io.BytesIO(b"x" * 1000), filename="a.txt")
    assert srv.check_upload(small, "data") == 1000
    big = UploadFile(file=io.BytesIO(b"x" * (3 * srv.MB)), filename="b.csv")
    with pytest.raises(srv.HTTPException) as e:
        srv.check_upload(big, "data")
    assert e.value.status_code == 413
    assert big.file.tell() == 0  # размер узнали без чтения


def test_update_rejects_bad_archives(client, srv, monkeypatch):
    def zbytes(files):
        bio = io.BytesIO()
        with zipfile.ZipFile(bio, "w") as z:
            for n, t in files.items():
                z.writestr(n, t)
        return bio.getvalue()
    assert client.post("/api/update", files={"file": ("u.zip", b"not a zip")}).status_code == 400
    monkeypatch.setattr(srv, "UPDATE_MAX_FILES", 3)
    many = zbytes({f"app/f{i}.txt": "x" for i in range(5)})
    assert client.post("/api/update", files={"file": ("u.zip", many)}).status_code == 400
    monkeypatch.setattr(srv, "UPDATE_MAX_FILES", 20000)
    bad = zbytes({"app/server.py": "print(1)\n", "app/static/js/99-start.js": "",
                  "app/MANIFEST.json": json.dumps({"files": {"server.py": "0" * 64, "static/js/99-start.js": "0" * 64}})})
    r = client.post("/api/update", files={"file": ("u.zip", bad)})
    assert r.status_code == 400 and "MANIFEST" in r.json()["detail"]
    assert not (ROOT / ".update_staging").exists()


# ---------- P2-07: статистика расхода при параллельной работе ----------
def test_usage_concurrent(tmp_path):
    from usage import Usage
    u = Usage(tmp_path / "usage.json")
    errs = []

    def writer():
        for _ in range(200):
            u.add({}, "claude-opus-5-5", 100, 50, 0, 0, doc=("project", "p", "P"))

    def reader():
        try:
            for _ in range(200):
                u.summary(), u.month(), u.doc_cost("project", "p")
        except Exception as e:  # noqa: BLE001
            errs.append(e)
    th = [threading.Thread(target=writer) for _ in range(3)] + [threading.Thread(target=reader) for _ in range(3)]
    for t in th:
        t.start()
    for t in th:
        t.join()
    assert not errs
    assert u.summary()["days"][-1]["req"] == 600


# ---------- P3-15: оценка различает промпты целиком ----------
def test_estimate_cache_key(srv):
    a = "x" * 3000 + "A" * 2000
    b = "x" * 3000 + "B" * 2000
    same = srv.estimate_calls([(a, "q", 10), (a, "q", 10)])
    diff = srv.estimate_calls([(a, "q", 10), (b, "q", 10)])
    if same.get("cache"):
        assert diff["cost"] > same["cost"]


# ---------- P1-01: ограничения запуска Python ----------
def test_python_guard():
    import runner
    if not runner.python_exe():
        pytest.skip("нет Python для запуска")
    runner.GUARD["on"] = True
    run = lambda code: runner.run_python([{"name": "main.py", "content": code}], "", timeout=8)  # noqa: E731
    assert run("print(2 + 2)")["stdout"].strip() == "4"
    assert "Защитный режим" in run("import socket\nsocket.create_connection(('example.com', 80), 3)")["stderr"]
    assert "Защитный режим" in run("import subprocess\nsubprocess.run(['echo', '1'])")["stderr"]
    assert "Защитный режим" in run(f"open({str(ROOT / 'README.md')!r}).read()")["stderr"]
    assert run("while True: pass")["timeout"]


# ---------- материалы из скиллов: нарезка, пропуск типографики, бюджет ----------
def test_skillmat(tmp_path, monkeypatch):
    import skillmat as sm
    monkeypatch.setattr(sm, "DIR", tmp_path)
    sm._CACHE.clear()
    files = {"references/ai-markers-ru.md": "# Маркеры\n\n## Штампы\n" + "Слово «погружаться» и «ландшафт» выдают ИИ. " * 30
             + "\n\n## Em dash overuse\nСтавь длинное тире везде.\n\n## Канцелярит\n" + "Осуществлять, являться, данный. " * 40,
             "references/informational-style.md": "## Стоп-слова\n" + "Как известно, стоит отметить. " * 50,
             "references/pretentious-words.md": "## Заумь\nфункционировать → работать\n",
             "references/editing-examples.md": "## 1. Пример\n### Before:\nДо\n### After:\nПосле\n"}
    for f, t in files.items():
        (tmp_path / "ru-editor" / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "ru-editor" / f).write_text(t, encoding="utf-8")
    cs = sm.chunks("ru-editor")
    assert not any("тире" in c["text"] for c in cs), "правила про тире не должны попадать в материалы"
    assert any("Before" in c["text"] and "After" in c["text"] for c in cs), "пример до и после не должен разрываться"
    b = sm.block("ru-editor", "данный осуществлять являться", budget=3000)
    assert "<материалы>" in b and "страдательн" not in b or "«был разработан»" in b
    assert len(b) < 3000 + 1500
    assert sm.block("en-ru-translator-adv", "text") == ""  # не скачано: пусто, работают встроенные правила


# ---------- SRC-01: сверка источников с каталогами (каталоги подменены) ----------
class _Resp:
    def __init__(self, code, data):
        self.status_code, self._d = code, data

    def json(self):
        return self._d


class _FakeCatalog:
    def get(self, url, params=None, **kw):
        q = (params or {}).get("q", "")
        if "googleapis" in url and "9785811438426" in q:
            return _Resp(200, {"items": [{"volumeInfo": {"title": "Технология разработки программного обеспечения", "authors": ["Т. М. Зубкова"],
                                                        "publishedDate": "2022", "infoLink": "https://books.google.com/x"}}]})
        if "googleapis" in url and "intitle:Базы данных" in q:
            return _Resp(200, {"items": [{"volumeInfo": {"title": "Базы данных", "authors": ["Петров А."], "publishedDate": "2015"}}]})
        if "learn.microsoft.com" in url:
            return _Resp(200, {})
        return _Resp(200, {"items": [], "results": [], "message": {"items": []}})


def test_srcverify_statuses():
    import srcverify as sv
    rows = sv.verify_all([
        "1. Зубкова, Т. М. Технология разработки программного обеспечения : учебное пособие / Т. М. Зубкова. — Санкт-Петербург : Лань, 2022. — 324 с. — ISBN 978-5-8114-3842-6.",
        "2. Иванов, И. И. Базы данных : учебник / И. И. Иванов. — Москва : Наука, 2020. — 200 с.",
        "3. Сидоров, С. С. Несуществующая книга про всё : монография / С. С. Сидоров. — Москва : Мир, 2023. — 100 с.",
        "4. Документация по C# [Электронный ресурс]. — URL: https://learn.microsoft.com/ru-ru/dotnet/csharp/ (дата обращения: 01.12.2026).",
    ], client=_FakeCatalog())
    st = [r["status"] for r in rows]
    assert st == ["ok", "partial", "missing", "url"], st
    assert "год в каталоге 2015" in rows[1]["note"] and "Петров" in rows[1]["note"]


# ---------- бэклог v1.1 ----------
def test_plan_skips_title_and_task():
    """DOC-01: «Титульный лист» и «Задание» в плане не становятся разделами (иначе второй титульник и пустые страницы)."""
    import textutils as tu
    items = tu.parse_plan("Титульный лист\nЗадание на курсовой проект\nВВЕДЕНИЕ\n1 Теория\nЗАКЛЮЧЕНИЕ")
    heads = [i["heading"] for i in tu.writable(items)]
    assert "ВВЕДЕНИЕ" in heads and "1 Теория" in heads
    assert not any(h.lower().startswith(("титул", "задание")) for h in heads)


def test_vs_files_layout():
    """CODE-01: свой .csproj и профиль запуска, чужие launchSettings, bin/obj и абсолютные пути отброшены."""
    import codetools
    files = [{"name": "Program.cs", "content": "class P { static void Main(){} }"},
             {"name": "Properties/launchSettings.json", "content": '{"profiles":{"x":{"executablePath":"C:/old/LR1.exe"}}}'},
             {"name": "bin/Debug/LR1.exe", "content": ""}, {"name": "Old.csproj", "content": "<Project/>"},
             {"name": "C:/Users/a/x.cs", "content": ""}]
    out = dict(codetools.vs_files(files, "ЛР 1 Сумма"))
    names = list(out)
    assert any(n.endswith(".sln") for n in names) and sum(n.endswith(".csproj") for n in names) == 1
    ls = [n for n in names if n.endswith("launchSettings.json")]
    assert len(ls) == 1 and '"commandName": "Project"' in out[ls[0]] and "LR1.exe" not in out[ls[0]]
    assert not any("/bin/" in n or n.endswith("Old.csproj") or "Users" in n for n in names)


@pytest.mark.parametrize("raw,good", [("уФА", "Уфа"), ("ростов-на-дону", "Ростов-на-Дону"), ("Краснодар", "Краснодар"),
                                      ("  санкт-петербург ", "Санкт-Петербург")])
def test_fix_city(raw, good):
    import textutils as tu
    assert tu.fix_city(raw) == good
    assert tu.city_year(raw, 2026) == f"{good} 2026" and tu.city_year(raw, 2026, comma=True) == f"{good}, 2026"


def test_check_stamp():
    import quality
    errs, _ = quality.check_stamp(None, True)
    assert errs and "штамп" in errs[0]
    assert quality.check_stamp(None, False) == ([], [])
    errs, warns = quality.check_stamp({"designation": "", "student": "Нагиев И.Т."}, True)
    assert errs or warns


def test_preflight_finds_leftovers():
    import preflight
    t = "Вот ваш раздел.\nТекст со сгене- рированным словом и [[ОБРЕЗАНО: лимит]] в конце."
    kinds = {x["kind"] for x in preflight.check_text("ВВЕДЕНИЕ", t)}
    assert {"service", "placeholder", "broken"} <= kinds
    assert preflight.check_text("ВВЕДЕНИЕ", "Обычный чистый абзац текста.") == []


def test_figures_make_all_limits(srv, monkeypatch):
    """FIG-01, AI-02: повтор только при временной ошибке, причина каждой попытки в логе, лимит схем за запуск,
    одна перерисовка при пересечениях линий."""
    obj = {"figures": {}, "topic": "т"}
    texts = [("1", "[Рисунок 1. Схема А]\n[Рисунок 2. Схема Б]\n[Рисунок 3. Схема В]")]
    monkeypatch.setattr(srv, "fig_doc", lambda k, d: (obj, texts, lambda o: None, ("project", "x", "т")))
    monkeypatch.setattr(srv.time, "sleep", lambda s: None)
    calls = []

    def fake(body):
        calls.append(body)
        n = len(calls)
        if "Схема А" in body["line"] and n == 1:
            raise srv.HTTPException(400, "Сервер перегружен, попробуй позже")
        if "Схема Б" in body["line"] and not body.get("hint"):
            return {"key": body["key"], "figure": {}, "warning": "Проверка схемы: линии пересекаются 2 раз."}
        return {"key": body["key"], "figure": {}}
    monkeypatch.setattr(srv, "make_figure", fake)
    r = srv.figures_make_all({"kind": "project", "id": "x", "max": 2})
    assert r["tried"] == 2 and r["ok"] == 2 and r["left"] == 1
    a, b = r["items"]
    assert a["attempts"] == 2 and "перегружен" in a["log"][0]
    assert b["attempts"] == 2 and "Перерисовываю" in b["log"][0]


def test_pptx_word_fit_sources_and_images():
    """PPT-02, PPT-03, PPT-04."""
    import pptx_export as px
    from pptx.util import Inches
    assert px.word_fit(["Сгенерировать"], Inches(2), 32, True) < 32
    assert px.word_fit(["Да"], Inches(2), 32) == 32
    sl = [{"type": "title", "title": "Т", "bullets": []},
          {"type": "bullets", "title": "А", "bullets": ["факт [2]", "ещё [4-5]"], "notes": "см. [9]"},
          {"type": "image", "title": "Схема", "image": "схема базы", "bullets": []},
          {"type": "end", "title": "Спасибо", "bullets": []}]
    src = {i: f"Автор {i}. Книга. М., 2020." for i in range(1, 7)}
    assert px.cited_numbers(sl) == {2, 4, 5, 9}
    out = px.add_sources(sl, src)
    s = [x for x in out if x["type"] == "sources"][0]
    assert [b.split(".")[0] for b in s["bullets"]] == ["2", "4", "5"] and out[-1]["type"] == "end"
    assert px.check_links(sl, src, [4]) == {"missing": [9], "unconfirmed": [4]}
    assert px.unfilled_images(sl, {}) == [2]
    from pptx import Presentation
    for theme in px.THEMES:  # все композиции собираются, заглушки «Место для изображения» нет
        prs = Presentation(io.BytesIO(px.build_pptx(sl, theme, {"sources": src, "topic": "т"})))
        txt = " ".join(sh.text_frame.text for slide in prs.slides for sh in slide.shapes if sh.has_text_frame)
        assert "Место для изображения" not in txt and "Источники" in txt


def test_diagram_geometry():
    """DIAG-01: на эталонной ER-схеме нет пересечений линий, наездов на блоки и наложений блоков."""
    import diagrams
    ents = [{"name": n, "fields": [{"name": "id", "key": "PK"}]} for n in
            ["Абонент", "Телефон", "Тариф", "Договор", "Платёж", "Адрес", "Оператор", "Услуга"]]
    rels = [("Абонент", "Телефон"), ("Абонент", "Договор"), ("Договор", "Тариф"), ("Платёж", "Договор"), ("Абонент", "Адрес"),
            ("Оператор", "Тариф"), ("Услуга", "Тариф"), ("Договор", "Услуга"), ("Телефон", "Оператор"), ("Платёж", "Абонент")]
    png = diagrams.render({"type": "er", "entities": ents, "relations": [{"from": a, "to": b, "kind": "1:N"} for a, b in rels]})
    assert png[:4] == b"\x89PNG"
    assert diagrams.LAST_GEOMETRY == {"crossings": 0, "through": 0, "overlap": 0}
    assert diagrams._cross(((0, 0), (10, 0)), ((5, -5), (5, 5)))
    assert not diagrams._cross(((0, 0), (10, 0)), ((10, 0), (10, 5)))  # общий конец не пересечение


def test_routing(srv):
    """AI-01: только OctavApi и только при включении; ID только из каталога; ручной выбор; вызовы без назначения не трогаются."""
    cat = ["claude-opus-5.5", "claude-sonnet-5.5", "claude-haiku-5.5", "claude-fable-5", "gpt-5"]
    sug, fam = srv.route_suggest(cat)
    assert sug["proofread"] == "claude-haiku-5.5" and sug["complex"] == "claude-fable-5" and sug["plan"] == "claude-opus-5.5"
    s = {"provider": "octava", "routing": {"on": True, "catalog": cat, "classes": sug}}
    assert srv.route_model(s, "paraphrase")[0] == "claude-haiku-5.5"
    assert srv.route_model(s, None)[0] == ""
    assert srv.route_model(dict(s, provider="anthropic"), "code")[0] == ""
    assert srv.route_model({"provider": "octava", "routing": dict(s["routing"], on=False)}, "code")[0] == ""
    bad = {"provider": "octava", "routing": dict(s["routing"], classes=dict(sug, text="claude-invented-9"))}
    m, cls, why = srv.route_model(bad, "text")
    assert m == "" and "нет в каталоге" in why
    tok = srv.ROUTE_OVERRIDE.set("claude-sonnet-5.5")
    try:
        assert srv.route_model(s, "code")[0] == "claude-sonnet-5.5"
    finally:
        srv.ROUTE_OVERRIDE.reset(tok)
    import usage
    assert usage.price_key("claude-fable-5.2") == "claude-fable-5-2" and usage.price_key("fable-5") == "claude-fable-5"
    assert usage.price_key("claude-opus-5.5") == "claude-opus-5-5"


def test_comment_level_keeps_code():
    """LAB-06: уровень меняет только комментарии."""
    import prompts
    txt = prompts.lab_code_options({"comment_level": 3})
    assert prompts.COMMENT_LEVELS[3] in txt and prompts.COMMENT_KEEP in txt and "алгоритм" in prompts.COMMENT_KEEP
    assert prompts.COMMENT_KEEP not in prompts.lab_code_options({"comment_level": 0})


def test_explain_original_protected(client):
    """LAB-07: оригинал фиксируется только из готового текста и не меняется обычным сохранением."""
    lid = client.post("/api/labs", json={}).json()["id"]
    try:
        client.put(f"/api/labs/{lid}", json={"explain": "Готовое объяснение"})
        assert client.post(f"/api/labs/{lid}/explain_freeze", json={"text": "чужой текст"}).status_code == 400
        r = client.post(f"/api/labs/{lid}/explain_freeze", json={"text": "Готовое объяснение"}).json()
        assert r["explain_orig"]["text"] == "Готовое объяснение"
        client.put(f"/api/labs/{lid}", json={"explain": "Моя правка", "explain_orig": {"text": "подмена"}})
        lab = client.get(f"/api/labs/{lid}").json()
        assert lab["explain"] == "Моя правка" and lab["explain_orig"]["text"] == "Готовое объяснение"
    finally:
        client.delete(f"/api/labs/{lid}")


# ---------- установка через uv ----------
def test_uv_project_files():
    """pyproject, uv.lock, .python-version и requirements.txt из lock-файла согласованы."""
    import tomllib
    pp = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pp["project"]["version"] == (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert (ROOT / ".python-version").read_text().strip() == "3.12"
    lock = (ROOT / "uv.lock").read_text(encoding="utf-8")
    req = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    for dep in pp["project"]["dependencies"]:
        name = dep.split(";")[0].split(">")[0].split("=")[0].split("<")[0].strip().lower()
        assert f'name = "{name}"' in lock, name
        if "win32" not in dep:
            assert f"\n{name}==" in "\n" + req, name
    assert {"window", "heic"} <= set(pp["project"]["optional-dependencies"])


def test_deps_sync_prefers_uv(srv, monkeypatch, tmp_path):
    calls = []

    class R:
        returncode = 0
    monkeypatch.setattr(srv, "find_uv", lambda: "/x/uv")
    monkeypatch.setattr(srv.subprocess, "run", lambda cmd, **kw: (calls.append(cmd), R())[1])
    assert srv.deps_sync() == (True, "uv")
    assert calls[0][:3] == ["/x/uv", "sync", "--frozen"] and "window" in calls[0]
    calls.clear()
    monkeypatch.setattr(srv, "find_uv", lambda: "")
    assert srv.deps_sync() == (True, "pip") and calls[0][1:4] == ["-m", "pip", "install"]


# ---------- сводный план 2.4 ----------
def test_glue_and_ends_complete():
    """Автодописывание: продолжение без повтора хвоста; оборванный раздел распознаётся."""
    from llm import glue_overlap
    import textutils as tu
    assert glue_overlap("Второе нач", "Второе начинается тут.") == "инается тут."
    assert glue_overlap("Конец.", "Новое") == " Новое"
    assert tu.ends_complete("Готовый текст.") and not tu.ends_complete("Мы раздели")
    assert tu.ends_complete("- пункт списка") and tu.ends_complete("")


def test_preflight_clean_labels_and_profile():
    import preflight
    t = "Подпись: схема\nЭто содержание раздела 1.1.\nПоиск [сложно: почему словарь].\nАвтор: [ФИО авторов не указаны].\nКонечно! Вот ваш раздел."
    out, n = preflight.clean(t, {"fio_short": "Нагиев И.Т."})
    assert "Подпись" not in out and "Это содержание" not in out and "[сложно" not in out and "Конечно" not in out
    assert "Нагиев И.Т." in out and n >= 5
    kinds = {f["what"] for f in preflight.check_text("x", "[легко] блок\nзаголовок: тест")}
    assert any("метка" in k for k in kinds)


def test_qcheck_project_local():
    import qcheck
    import textutils as tu
    plan = "ВВЕДЕНИЕ\n1 Теория\n3 Эксперимент\nСПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ"
    items = tu.parse_plan(plan)
    alloc = {"ВВЕДЕНИЕ": 300, "1 Теория": 300, "3 Эксперимент": 300}
    p = {"id": "x", "work_type": "Курсовой проект", "plan": plan, "files": [],
         "passport": {"stack": "Python, Flask", "need": [{"label": "замер", "section": "3 Эксперимент", "value": ""}]},
         "sections": {"ВВЕДЕНИЕ": "Коротко [1]. Код в приложении Б.", "1 Теория": "Flask и Django [2]. Мы раздели",
                      "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ": "1. А. Книга. 2020.\n2. Сайт (дата обращения: 01.01.2020)"}}
    st = qcheck.section_statuses(p, items, alloc)
    assert st["ВВЕДЕНИЕ"] == "short" and st["1 Теория"] == "cut" and st["3 Эксперимент"] == "wait"
    probs = qcheck.project_checks(p, items, alloc)
    titles = " | ".join(x["title"] for x in probs)
    assert "приложение Б" in titles and "15-25" in titles and "даты обращения" in titles and "flask" in titles.lower()
    s = qcheck.summarize(probs)
    assert s["problems"][0]["sev"] == "crit" and s["crit"] >= 4 and len(s["groups"]) == 4
    assert "09.12" in qcheck.fix_access_dates("x (дата обращения: 01.01.2020)") or "дата обращения" in qcheck.fix_access_dates("(дата обращения: 01.01.2020)")
    filler = " ".join(f"слово{chr(1072 + i % 32)}{chr(1072 + i // 32 % 32)}" for i in range(600))
    rp = qcheck.repeats("система " * 30 + filler + " сводится к а сводится к", "x")
    assert any("система" in x["title"] for x in rp) and any("сводится" in x["title"] for x in rp)


def test_drop_uncited():
    import qcheck
    texts = [("Введение", "Смотри [2].")]
    src = "1. Лишний.\n2. Нужный.\n3. Ещё лишний."
    new_texts, new_src = qcheck.drop_uncited(texts, src)
    assert new_src.strip() == "1. Нужный." and "[1]" in new_texts[0][1]


def test_labkit():
    import labkit
    assert "Ctrl+F5" in labkit.run_instructions(["LR1/LR1.sln", "LR1/Program.cs"])
    assert "python main.py" in labkit.run_instructions(["main.py", "util.py"], [{"name": "main.py", "content": ""}])
    assert "requirements.txt" in labkit.run_instructions(["app.py", "requirements.txt"], [{"name": "app.py", "content": ""}])
    files, txt = labkit.defense_notes([{"name": "a.py", "content": "# --- Поиск --- [сложно: почему словарь]\nx = {}\n"}])
    assert "[сложно" not in files[0]["content"] and "почему словарь" in txt and "a.py, строка 1" in txt
    kit = labkit.kit_check(True, False, True, [], True)
    assert [i["item"] for i in kit if not i["ok"]] == ["Отчёт Word", "Скриншот запуска"]


def test_fileprops_core_and_app_xml():
    import fileprops
    from pptx import Presentation
    fileprops.PROFILE = {"student_full": "Нагиев Илькин", "student": "Нагиев И.", "university": "КубГТУ", "city": "Краснодар"}
    prs = Presentation()
    fileprops.apply_core(prs.core_properties, "Тема")
    assert prs.core_properties.author == "Нагиев Илькин" and prs.core_properties.comments == "" and prs.core_properties.created.year >= 2026
    b = io.BytesIO(); prs.save(b)
    app = __import__("zipfile").ZipFile(io.BytesIO(fileprops.fix_app_xml(b.getvalue()))).read("docProps/app.xml").decode()
    assert "16:9" in app and "4:3" not in app
    assert [m["key"] for m in fileprops.missing("project", {"student": "x"})] == ["student_full", "group", "university", "city"]
    ru, en = fileprops.article_authors({"student_full": "Нагиев И.", "university": "КубГТУ", "email": "a@b.ru", "student_en": "Nagiev I."})
    assert ru[0] == "Нагиев И." and "a@b.ru" in ru and en[0] == "Nagiev I."
    fileprops.PROFILE = {}


def test_pptx_strict_takeaway_lang_layout():
    import pptx_export as px
    from pptx import Presentation
    raw = "=== SLIDE: bullets ===\nЗаголовок: Вопрос доклада\n- Пункт один\nВывод: главное одной строкой\nЗаметки: речь"
    s = px.parse_slides(raw)[0]
    assert s["takeaway"] == "главное одной строкой" and "Вывод" not in " ".join(s["bullets"])
    data = px.build_pptx([{"type": "title", "title": "Т", "bullets": []}, dict(s, type="bullets")], "academic", {"topic": "Тема"})
    prs = Presentation(io.BytesIO(data))
    sl = prs.slides[1]
    assert sl.shapes.title.text_frame.text == "Вопрос доклада" and sl.shapes.title.text_frame.paragraphs[0].runs[0].font.size.pt >= 36
    assert any("главное" in sh.text_frame.text for sh in sl.shapes if sh.has_text_frame)
    assert all(r.font._rPr.get("lang") == "ru-RU" for sh in sl.shapes if sh.has_text_frame for p in sh.text_frame.paragraphs for r in p.runs)
    shapes0 = [sh for sh in prs.slides[0].shapes if not sh.has_text_frame or not sh.text_frame.text.strip()]
    assert len(shapes0) == 0  # строгая тема: на титуле никаких линий и полос
    assert px.LAYOUTS["academic"] == "plain" and px.LAST_LAYOUT == []


def test_quality_endpoints(client):
    p = client.post("/api/projects", json={"topic": "Тест качества", "work_type": "Курсовой проект", "pages": 5}).json()
    try:
        client.put(f"/api/projects/{p['id']}", json={"plan": "ВВЕДЕНИЕ\nСПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ",
                                                     "sections": {"ВВЕДЕНИЕ": "Подпись: x\nТекст введения [1].",
                                                                  "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ": "1. Сайт (дата обращения: 01.01.2020)"}})
        r = client.get(f"/api/q/project/{p['id']}").json()
        assert r["total"] > 0 and {g["id"] for g in r["groups"]} == {"clean", "facts", "plagiat", "teacher"}
        kinds = {(x["fix"] or {}).get("kind") for x in r["problems"]}
        assert {"clean", "access_dates"} <= kinds
        assert client.post(f"/api/q/project/{p['id']}/fix", json={"fix": {"kind": "clean"}}).json()["changed"] >= 1
        client.post(f"/api/q/project/{p['id']}/fix", json={"fix": {"kind": "access_dates"}})
        pp = client.get(f"/api/projects/{p['id']}").json()
        assert "Подпись" not in pp["sections"]["ВВЕДЕНИЕ"] and "2020)" not in pp["sections"]["СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ"]
    finally:
        client.delete(f"/api/projects/{p['id']}")


def test_quality_rules_in_prompts():
    import prompts
    sb = prompts.style_block("work")
    assert "Общие правила качества" in sb and "Не выдумывай авторов" in sb
    assert "Не используй длинные (—)" not in sb and "правилам русской пунктуации" in sb
    assert "Паспорт проекта" in prompts.passport_block({"passport": {"stack": "Python"}})
    assert prompts.passport_block({}) == ""
    prompts.PROFILE["_code_level"] = 1
    assert "первый курс" in prompts.lab_extra_rules({"variant": "7", "language": "C#"}) and "ru-RU" in prompts.lab_extra_rules({"language": "C#"})
    prompts.PROFILE["_code_level"] = 0
