"""2.3.3 University Toolkit: интервальное повторение, план к экзамену, поиск по материалам, RIS и BibTeX, адаптер Semantic Scholar,
разбор GROBID, реестр инструментов и статусы, библиотека и карточки через API, графики, тетрадь Jupyter, проверка лицензий.
Всё без сети: внешние сервисы и модель подменены."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import sources_db  # noqa: E402
import studykit  # noqa: E402

D0 = dt.date(2026, 12, 1)


@pytest.fixture(scope="module")
def srv():
    import server
    return server


@pytest.fixture()
def sandbox(srv, tmp_path, monkeypatch):
    """Свои папки для библиотеки и колод, настройки в памяти, подменённая модель."""
    lib = tmp_path / "library"
    lib.mkdir()
    monkeypatch.setattr(srv, "LIB_DIR", lib)
    monkeypatch.setattr(srv, "STUDY_PATH", tmp_path / "study.json")
    base = srv.load_settings()
    state = {"s": json.loads(json.dumps(base))}
    state["s"]["toolkit"] = {"disabled": [], "grobid_url": "", "s2_consent": False, "pandoc_path": "", "jupyter_consent": False}
    state["s"]["api_key"] = state["s"].get("api_key") or "sk-ant-test"
    monkeypatch.setattr(srv, "load_settings", lambda: json.loads(json.dumps(state["s"])))
    monkeypatch.setattr(srv, "write_settings", lambda s: state.update(s=json.loads(json.dumps(s))))
    calls = []

    class FakeLLM:
        def complete_json(self, system, prompt, schema, max_tokens=8000):
            calls.append(prompt)
            if "карточек" in prompt:
                return {"cards": [{"front": "Что такое первичный ключ?", "back": "Поле, однозначно определяющее запись.", "hint": "", "source": "[стр. 1]"},
                                  {"front": "Зачем нормализация?", "back": "Убирает избыточность.", "hint": "повторы", "source": "[стр. 2]"}]}
            if "Фрагменты материалов" in prompt:
                return {"answer": "Первичный ключ однозначно определяет запись [1].", "refs": ["стр. 1"], "gaps": ""}
            return {}

        def complete(self, system, prompt, max_tokens=8000):
            calls.append(prompt)
            return "```mermaid\nflowchart TD\n  A[Старт] --> B[Конец]\n```"

    monkeypatch.setattr(srv, "make_llm", lambda **kw: FakeLLM())
    return state, calls


@pytest.fixture()
def client(srv):
    from fastapi.testclient import TestClient
    c = TestClient(srv.app, base_url="http://127.0.0.1:8765")
    c.headers.update({"X-UW-Token": srv.SESSION_SECRET})
    return c


# ---------- studykit ----------
def test_sm2_intervals_grow_and_reset():
    c = {}
    seq = [studykit.sm2(c, 5, D0)["interval"], studykit.sm2(c, 5, D0)["interval"], studykit.sm2(c, 4, D0)["interval"]]
    assert seq[0] == 1 and seq[1] == 6 and seq[2] >= 15
    assert c["ef"] > 2.5 and c["due"] == (D0 + dt.timedelta(days=seq[2])).isoformat()
    studykit.sm2(c, 1, D0)
    assert c["reps"] == 0 and c["interval"] == 1 and c["ef"] >= 1.3


def test_due_cards():
    cards = [{"id": 1, "due": "2026-11-30"}, {"id": 2, "due": "2026-12-05"}, {"id": 3}]
    assert [c["id"] for c in studykit.due_cards(cards, D0)] == [1, 3]


def test_exam_plan_covers_all_topics_and_last_day_review():
    topics = [f"Тема {i}" for i in range(1, 9)]
    p = studykit.exam_plan(topics, D0 + dt.timedelta(days=6), start=D0)
    learned = [t for d in p["days"] for t in d["learn"]]
    assert sorted(learned) == sorted(topics) and len(p["days"]) == 6
    assert p["days"][-1]["review"] == topics and not p["days"][-1]["learn"]
    assert studykit.exam_plan(topics, D0, start=D0)["warning"]


def test_search_bm25_with_page_labels():
    docs = [{"id": "a", "title": "Лекция 3", "subject": "БД", "pages": [
        {"page": 1, "label": "стр. 1", "text": "Первичный ключ однозначно определяет запись таблицы."},
        {"page": 2, "label": "стр. 2", "text": "Третья нормальная форма убирает транзитивные зависимости."}]},
        {"id": "b", "title": "Сети", "subject": "Сети", "pages": [{"page": 1, "label": "стр. 1", "text": "Протокол TCP гарантирует доставку."}]}]
    r = studykit.search(docs, "нормальная форма")
    assert r and r[0]["doc"] == "a" and r[0]["label"] == "стр. 2"
    assert not studykit.search(docs, "нормальная форма", subject="Сети")


def test_ris_and_bibtex_roundtrip():
    ris = ("TY  - JOUR\nAU  - Codd, E. F.\nTI  - A relational model of data\nJO  - Communications of the ACM\nPY  - 1970\nVL  - 13\nIS  - 6\n"
           "SP  - 377\nEP  - 387\nDO  - 10.1145/362384.362685\nER  - \n")
    e = studykit.ris_parse(ris)
    assert len(e) == 1 and e[0]["year"] == 1970 and e[0]["doi"] == "10.1145/362384.362685" and e[0]["pages"] == "377\u2013387"  # по ГОСТ страницы через короткое тире
    bib = studykit.to_bibtex(e)
    back = studykit.bib_parse(bib)
    assert back[0]["title"] == e[0]["title"] and back[0]["year"] == 1970
    assert "TI  - A relational model of data" in studykit.to_ris(back)


def test_anki_tsv_and_ipynb():
    t = studykit.anki_tsv([{"front": "Вопрос\tс табом", "back": "Ответ\nв две строки"}], tag="БД")
    lines = t.splitlines()
    assert lines[0] == "#separator:tab" and lines[-1].count("\t") == 2
    nb = json.loads(studykit.to_ipynb("Лаба 1", "Сумма массива", [{"name": "main.py", "content": "print(1)"}, {"name": "data.txt", "content": "1 2"}]))
    assert nb["nbformat"] == 4 and any(c["cell_type"] == "code" and "print(1)" in "".join(c["source"]) for c in nb["cells"])
    assert not any("1 2" in "".join(c["source"]) for c in nb["cells"])


# ---------- внешние сервисы без сети ----------
class _Resp:
    def __init__(self, data, code=200):
        self._d, self.status_code = data, code

    def json(self):
        return self._d

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class _Client:
    def __init__(self, resp):
        self.resp, self.seen = resp, []

    def get(self, url, params=None):
        self.seen.append((url, params))
        return self.resp


def test_semantic_scholar_adapter_sends_only_query():
    data = {"data": [{"title": "Database normalization", "year": 2020, "authors": [{"name": "A. Smith"}], "externalIds": {"DOI": "10.1/x"},
                      "venue": "DB Journal", "journal": {"name": "DB Journal", "volume": "7", "pages": " 1-10"}, "abstract": "About 3NF."},
                     {"title": "", "year": 2021}]}
    c = _Client(_Resp(data))
    r = sources_db.semantic_scholar("нормализация", n=5, since=2019, client=c)
    assert len(r) == 1 and r[0]["doi"] == "10.1/x" and r[0]["pages"] == "1-10" and r[0]["base"] == "Semantic Scholar"
    url, params = c.seen[0]
    assert url == sources_db.S2_URL and params["query"] == "нормализация" and params["year"] == "2019-"
    assert set(params) == {"query", "limit", "fields", "year"}
    with pytest.raises(RuntimeError, match="слишком много"):
        sources_db.semantic_scholar("x", client=_Client(_Resp({}, 429)))


def test_grobid_parse(srv):
    tei = ('<listBibl><biblStruct><analytic><title level="a" type="main">Relational model</title><author><persName><forename>Edgar</forename>'
           '<surname>Codd</surname></persName></author></analytic><monogr><title level="j">CACM</title><imprint><date when="1970"/></imprint></monogr>'
           '<idno type="DOI">10.1145/362384.362685</idno></biblStruct><biblStruct><monogr><imprint/></monogr></biblStruct></listBibl>')
    r = srv.grobid_parse(tei)
    assert len(r) == 1 and r[0]["authors"] == ["Codd Edgar"] and r[0]["year"] == 1970 and r[0]["journal"] == "CACM" and r[0]["gost"]


# ---------- реестр и API ----------
def test_tool_manifests_complete(srv):
    need = {"id", "name", "category", "kind", "description", "inputs", "outputs", "deps", "network", "sends", "license", "capabilities"}
    ids = [t["id"] for t in srv.TOOLS]
    assert len(ids) == len(set(ids)) >= 10
    for t in srv.TOOLS:
        assert need <= set(t), t["id"]
        assert t["network"] in ("none", "optional", "required") and t["license"] in ("GO", "CONDITIONAL")


def test_toolkit_statuses_and_toggle(client, sandbox):
    st = {t["id"]: t["status"] for t in client.get("/api/toolkit").json()["tools"]}
    assert st["library"] == "available" and st["grobid"] == "configuration_required"
    assert all(s in ("available", "missing_dependency", "configuration_required") for s in st.values())
    r = client.put("/api/toolkit", json={"toggle": {"id": "charts", "on": False}}).json()
    assert {t["id"]: t["status"] for t in r["tools"]}["charts"] == "disabled"
    assert client.post("/api/charts/plot", json={"data": "a;b\n1;2"}).status_code == 409
    client.put("/api/toolkit", json={"toggle": {"id": "charts", "on": True}})
    assert client.put("/api/toolkit", json={"grobid_url": "ftp://x"}).status_code == 400


def test_s2_requires_consent(client, sandbox, srv, monkeypatch):
    monkeypatch.setattr(srv.sources_db, "semantic_scholar", lambda *a, **k: [{"title": "T", "year": 2024, "authors": [], "doi": "", "base": "Semantic Scholar"}])
    assert client.get("/api/research/search", params={"q": "базы данных", "bases": "s2"}).status_code == 428
    client.put("/api/toolkit", json={"s2_consent": True})
    r = client.get("/api/research/search", params={"q": "базы данных", "bases": "s2"}).json()
    assert r["items"] and r["attribution"]


def test_library_upload_search_ask(client, sandbox):
    _, calls = sandbox
    text = ("Первичный ключ однозначно определяет запись таблицы.\n\n" * 40 + "Третья нормальная форма убирает транзитивные зависимости.\n\n" * 40)
    r = client.post("/api/library", files={"file": ("../../лекция.txt", text.encode(), "text/plain")}, data={"subject": "БД", "tags": "ключи, нф"})
    assert r.status_code == 200, r.text
    doc = r.json()
    assert "/" not in doc["file"] and doc["units"] >= 2
    hits = client.get("/api/library/search", params={"q": "нормальная форма"}).json()["items"]
    assert hits and hits[0]["label"].startswith("фрагмент")
    a = client.post("/api/library/ask", json={"q": "что такое первичный ключ"}).json()
    assert "[1]" in a["answer"] and a["fragments"]
    sent = calls[-1]
    assert len(sent) < len(text)  # в модель ушли фрагменты, а не весь файл
    assert client.get("/api/library/../../etc").status_code in (400, 404)
    assert client.post("/api/library", files={"file": ("x.exe", b"MZ", "application/octet-stream")}).status_code == 400


def test_cards_grade_and_anki(client, sandbox):
    text = "Первичный ключ однозначно определяет запись. Нормализация убирает избыточность. " * 10
    dk = client.post("/api/study/cards", json={"text": text, "n": 5}).json()
    assert len(dk["cards"]) == 2
    d = client.get(f"/api/study/decks/{dk['id']}").json()
    assert len(d["due_cards"]) == 2
    client.post(f"/api/study/decks/{dk['id']}/grade", json={"card": d["due_cards"][0]["id"], "q": 5})
    d2 = client.get(f"/api/study/decks/{dk['id']}").json()
    assert len(d2["due_cards"]) == 1
    anki = client.get(f"/api/study/decks/{dk['id']}/anki").text
    assert anki.startswith("#separator:tab") and "первичный ключ" in anki.lower()


def test_chart_header_with_comma(client, sandbox):
    r = client.post("/api/charts/plot", json={"data": "n;Время, мс\n1000;12\n5000;64,5", "kind": "line", "source": "таблица 2"})
    assert r.status_code == 200, r.text
    import base64
    assert base64.b64decode(r.json()["png"])[:4] == b"\x89PNG"
    assert client.post("/api/charts/plot", json={"data": "x;y\n1;abc"}).status_code == 400


def test_mermaid_code_cleaned(client, sandbox):
    r = client.post("/api/diagram/mermaid", json={"description": "старт и конец программы", "kind": "flow"}).json()
    assert r["code"].startswith("flowchart TD") and "```" not in r["code"]


def test_license_gate():
    import shutil
    import subprocess
    if not shutil.which("uv"):
        pytest.skip("нет uv: проверка лицензий читает пакеты через uv export")
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "licenses.py"), "--check"], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr
    cands = json.loads((ROOT / "docs" / "oss_candidates.json").read_text(encoding="utf-8"))["candidates"]
    by = {c["component_name"]: c for c in cands}
    for name in ("Zotero", "PyMuPDF", "Anki", "Moodle", "Overleaf"):
        assert by[name]["compatibility_status"] == "NO-GO" and by[name]["usage_mode"] != "embedded"
    for c in cands:
        assert c["evidence_url"] and c["version_or_commit"] and c["checked_at"]
