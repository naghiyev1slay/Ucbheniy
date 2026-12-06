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
