"""2.3.4 Release gates: сохранность данных, резервные копии с реальным восстановлением, пределы запуска кода и запросов,
честные цены и покрытие проверок, отчёт по источникам, содержимое и вид итоговых DOCX и PPTX."""
import io
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import storage  # noqa: E402
from backup import Backups  # noqa: E402


@pytest.fixture(scope="module")
def srv():
    import server
    return server


@pytest.fixture()
def client(srv):
    from fastapi.testclient import TestClient
    c = TestClient(srv.app, base_url="http://127.0.0.1:8765")
    c.headers.update({"X-UW-Token": srv.SESSION_SECRET})
    return c


# ---------- резервные копии ----------
@pytest.fixture()
def bk(tmp_path):
    app, data, copies = tmp_path / "app", tmp_path / "data", tmp_path / "copies"
    for d in (app, data / "projects", data / "labs"):
        d.mkdir(parents=True)
    cfg = {"dir": str(copies)}
    b = Backups(app, data, lambda: cfg, lambda c: cfg.update(c))
    storage.write_json(data / "projects" / "p1.json", {"id": "p1", "name": "Курсовая", "sections": {"ВВЕДЕНИЕ": "Текст введения"}})
    storage.write_json(data / "labs" / "l1.json", {"id": "l1", "number": 1, "title": "Массивы"})
    storage.write_json(data / "settings.json", {"api_key": "sk-ant-SECRET", "textru_key": "TR-SECRET",
                                                "proxy": "http://user:pass@10.0.0.1:3128", "model": "claude-opus-5-5"})
    (app / "prompts.json").write_text('{"x": 1}', encoding="utf-8")
    return b, data, app, copies


def test_backup_roundtrip_restores_real_data(bk):
    b, data, app, copies = bk
    made = b.make("тест")
    ok, why, n = Backups.verify(copies / made["name"])
    assert ok and n == 2, why
    assert not list(copies.glob(".*.tmp"))  # временный файл не остался
    # пользователь испортил работу и удалил лабу
    storage.write_json(data / "projects" / "p1.json", {"id": "p1", "name": "Курсовая", "sections": {"ВВЕДЕНИЕ": ""}})
    (data / "labs" / "l1.json").unlink()
    plan = b.plan(made["name"])
    assert plan["ok"] and plan["count"] == 2 and {d["id"] for d in plan["docs"]} == {"p1", "l1"}
    r = b.restore(made["name"], keep_secrets={"api_key": "sk-ant-NEW", "textru_key": "", "proxy": ""})
    assert r["files"] >= 4 and r["safety_copy"]
    assert json.loads((data / "projects" / "p1.json").read_text(encoding="utf-8"))["sections"]["ВВЕДЕНИЕ"] == "Текст введения"
    assert (data / "labs" / "l1.json").exists()
    s = json.loads((data / "settings.json").read_text(encoding="utf-8"))
    assert s["api_key"] == "sk-ant-NEW" and s["model"] == "claude-opus-5-5"
    # копия «перед восстановлением» хранит испорченное состояние, к нему можно вернуться
    with zipfile.ZipFile(copies / r["safety_copy"]) as z:
        assert json.loads(z.read("data/projects/p1.json"))["sections"]["ВВЕДЕНИЕ"] == ""


def test_backup_has_no_secrets(bk):
    b, data, app, copies = bk
    made = b.make("тест")
    with zipfile.ZipFile(copies / made["name"]) as z:
        raw = z.read("data/settings.json").decode("utf-8")
    assert "SECRET" not in raw and "user:pass" not in raw and "10.0.0.1:3128" in raw


def test_corrupted_backup_refused_data_untouched(bk):
    b, data, app, copies = bk
    made = b.make("тест")
    f = copies / made["name"]
    before = (data / "projects" / "p1.json").read_bytes()
    truncated = copies / "Резервная копия обрезанная.zip"
    truncated.write_bytes(f.read_bytes()[: len(f.read_bytes()) // 2])
    garbage = copies / "Резервная копия мусор.zip"
    garbage.write_bytes(b"PK\x03\x04 not a zip at all")
    for bad in (truncated, garbage):
        assert not Backups.verify(bad)[0]
        with pytest.raises(ValueError, match="не тронуты"):
            b.restore(bad.name)
    assert (data / "projects" / "p1.json").read_bytes() == before
    listed = {x["name"]: x for x in b.list()}
    assert listed[garbage.name]["broken"] and not listed[made["name"]]["broken"]


def test_restore_one_rejects_broken_item(bk):
    b, data, app, copies = bk
    bad = copies / "Резервная копия битая.zip"
    copies.mkdir(exist_ok=True)
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("data/projects/p1.json", "{не json")
        z.writestr("backup_info.json", "{}")
    before = (data / "projects" / "p1.json").read_bytes()
    with pytest.raises(ValueError):
        b.restore_one(bad.name, "data/projects/p1.json")
    assert (data / "projects" / "p1.json").read_bytes() == before


def test_backup_api_errors(client, srv, monkeypatch, tmp_path):
    cfg = {"dir": str(tmp_path)}
    monkeypatch.setattr(srv, "BACKUPS", Backups(tmp_path, tmp_path / "d", lambda: cfg, lambda c: None))
    (tmp_path / "Резервная копия плохая.zip").write_bytes(b"xx")
    r = client.post("/api/backups/restore", json={"name": "Резервная копия плохая.zip"})
    assert r.status_code == 422 and "не тронуты" in r.json()["detail"]
    assert client.get("/api/backups/plan", params={"name": "Резервная копия плохая.zip"}).json()["ok"] is False
    assert client.post("/api/backups/restore", json={"name": "../x.zip"}).status_code == 404


def test_storage_falls_back_to_bak(tmp_path):
    f = tmp_path / "p.json"
    storage.write_json(f, {"v": 1})
    storage.write_json(f, {"v": 2})  # прошлая версия ушла в .bak
    f.write_text('{"v": 3', encoding="utf-8")  # обрыв записи посреди файла
    assert storage.read_json(f) == {"v": 1}
    assert not list(tmp_path.glob(".*.tmp"))


# ---------- запуск кода и запросы ----------
def test_runner_output_is_capped():
    import procguard
    r = procguard.run([sys.executable, "-c", "import sys\nfor i in range(3000): sys.stdout.write('x' * 4096)"], timeout=30, text=True)
    out = r.stdout if hasattr(r, "stdout") else r[0]
    assert len(out) < procguard.OUT_LIMIT + 70000 and "вывод обрезан" in out


def test_request_size_limit(client):
    r = client.post("/api/projects", content=b"{}", headers={"Content-Type": "application/json", "Content-Length": str(60 * 1024 * 1024)})
    assert r.status_code == 413
    r = client.post("/api/projects", content=b"{}", headers={"Content-Type": "application/json", "Content-Length": "abc"})
    assert r.status_code == 400


def test_local_guard_still_blocks_foreign(srv):
    from fastapi.testclient import TestClient
    c = TestClient(srv.app, base_url="http://127.0.0.1:8765")
    assert c.post("/api/projects", json={}).status_code == 403  # без секрета окна
    assert TestClient(srv.app, base_url="http://evil.example").get("/api/projects").status_code == 403


# ---------- цены и честность отчётов ----------
def test_prices_match_anthropic_table():
    from usage import DEFAULT_PRICES, Usage, known_model
    assert DEFAULT_PRICES["claude-opus-5-5"]["cache_read"] == 0.20
    assert DEFAULT_PRICES["claude-fable-5"]["cache_read"] == 1.00
    assert DEFAULT_PRICES["claude-haiku-5-5"]["long_x"] * DEFAULT_PRICES["claude-haiku-5-5"]["in"] == pytest.approx(0.50)
    # Haiku: запрос длиннее 100 тыс. токенов целиком по повышенной цене
    assert Usage.cost(DEFAULT_PRICES, "claude-haiku-5-5", 120000, 0, 0, 0) == pytest.approx(120000 * 0.5 / 1e6)
    assert known_model("claude-opus-5.5") and not known_model("gpt-something")


def test_old_wrong_prices_migrated(srv, monkeypatch, tmp_path):
    f = tmp_path / "settings.json"
    storage.write_json(f, {"prices": {"claude-opus-5-5": {"in": 4.0, "out": 20.0, "cache_read": 0.40, "cache_write": 5.0},
                                      "claude-sonnet-5-5": {"in": 9.9, "out": 10.0, "cache_read": 0.10, "cache_write": 2.5}}})
    monkeypatch.setattr(srv, "SETTINGS_PATH", f)
    s = srv.load_settings()
    assert s["prices"]["claude-opus-5-5"]["cache_read"] == 0.20
    assert s["prices"]["claude-sonnet-5-5"]["in"] == 9.9  # своё значение пользователя не трогаем


def test_quality_coverage_not_checked(client, srv):
    p = srv.new_project()
    p.update(topic="Учёт телефонных абонентов", plan="ВВЕДЕНИЕ\n1 Анализ предметной области\nЗАКЛЮЧЕНИЕ\nСПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ",
             sections={"ВВЕДЕНИЕ": "Цель работы: разработать программу учёта абонентов.", "1 Анализ предметной области": "Текст.",
                       "ЗАКЛЮЧЕНИЕ": "Программа разработана.", "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ": "1. Дейт, К. Дж. Введение в системы баз данных. – М. : Вильямс, 2018. – 1328 с."})
    srv.save_project(p)
    try:
        cov = client.get(f"/api/q/project/{p['id']}").json()["coverage"]
        assert cov["originality"] == "partial" and cov["facts"] == "not_checked" and cov["structure"] == "checked"
        assert cov["code"] == "na" and cov["logic"] == "partial"
    finally:
        srv.ppath(p["id"]).unlink()


def test_source_report():
    import srcreport
    p = {"topic": "Разработка базы данных учёта телефонных абонентов", "keywords": "", "discipline": ""}
    lines = {1: "Дейт, К. Дж. Введение в системы баз данных / К. Дж. Дейт. – М. : Вильямс, 2018. – 1328 с.",
             2: "Кулинарная книга бабушки. – 2015.",
             3: "Дейт, К. Дж. Введение в системы баз данных / К. Дж. Дейт. – М. : Вильямс, 2019. – 1328 с.",
             4: "ГОСТ 7.32-2017. Отчёт о научно-исследовательской работе. – М. : Стандартинформ, 2017. – 32 с.",
             5: "Телефонные абоненты и базы данных [Электронный ресурс]. – URL: https://example.org/db"}
    r = srcreport.build(p, lines, {}, {"unused": [2], "missing": [7]})
    by = {i["n"]: i for i in r["items"]}
    assert r["total"] == 5 and r["checked"] == 0
    assert by[1]["type"] == "book" and not by[1]["missing"] and by[1]["relevant"] is True
    assert by[2]["relevant"] is False and "автор" in by[2]["missing"] and "нет ссылки в тексте" in by[2]["reasons"]
    assert by[3]["duplicate_of"] == 1 and by[4]["type"] == "standard" and by[4]["relevant"] is None
    assert by[5]["type"] == "web" and "дата обращения" in by[5]["missing"]
    assert r["missing_refs"] == [7] and r["maybe_irrelevant"] == 1 and r["duplicates"] == 1
    assert all(i["manual"] for i in r["items"])  # ни один не сверен с каталогами: всё требует проверки


# ---------- итоговые документы ----------
def _sample_project(srv):
    p = srv.new_project()
    plan = "ВВЕДЕНИЕ\n1 АНАЛИЗ ПРЕДМЕТНОЙ ОБЛАСТИ\n1.1 Описание задачи\n2 ПРОЕКТИРОВАНИЕ\nЗАКЛЮЧЕНИЕ\nСПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ"
    body = ("Учёт телефонных абонентов требует хранения сведений о договорах и тарифах [1]. " * 12).strip()
    table = "Таблица 1 – Поля таблицы абонентов\n| Поле | Тип | Описание |\n|---|---|---|\n| id | INTEGER | Номер |\n| fio | TEXT | ФИО |"
    p.update(topic="Разработка ПО для учёта сведений о телефонных абонентах", plan=plan, sections={
        "ВВЕДЕНИЕ": body + "\n\nЦель работы: разработать программу учёта абонентов.",
        "1.1 Описание задачи": body + "\n\n" + table + "\n\nДанные приведены в таблице 1.",
        "2 ПРОЕКТИРОВАНИЕ": body + "\n\nСтоимость разговора рассчитывается по формуле\n\nS = t · c\n\nгде t – длительность, c – тариф.",
        "ЗАКЛЮЧЕНИЕ": body,
        "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ": "1. Дейт, К. Дж. Введение в системы баз данных / К. Дж. Дейт. – М. : Вильямс, 2018. – 1328 с."})
    return p


def test_docx_export_content(srv):
    import docx
    from docx.shared import Mm
    import textutils as tu
    p = _sample_project(srv)
    data = srv.render_work(p, tu.parse_plan(p["plan"]))
    d = docx.Document(io.BytesIO(data))
    sec = d.sections[0]
    assert abs(sec.page_width - Mm(210)) < Mm(1) and abs(sec.page_height - Mm(297)) < Mm(1)  # A4
    fmt = srv.load_settings()["format"]
    assert abs(sec.left_margin - Mm(fmt.get("margin_left", 30))) < Mm(1)
    text = "\n".join(x.text for x in d.paragraphs)
    for h in ("ВВЕДЕНИЕ", "АНАЛИЗ ПРЕДМЕТНОЙ ОБЛАСТИ", "ЗАКЛЮЧЕНИЕ", "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ"):
        assert h in text
    assert "|---|" not in text and "| id |" not in text  # таблица стала таблицей Word, а не текстом с чёрточками
    assert d.tables and any("INTEGER" in c.text for t in d.tables for r in t.rows for c in r.cells)
    xml = "".join(part.blob.decode("utf-8", "ignore") for part in d.part.package.parts if part.partname.endswith(".xml"))
    assert "PAGE" in xml  # номера страниц полем
    assert "TOC" in xml or "СОДЕРЖАНИЕ" in text
    issues, _, _ = srv.docx_tools.check_docx(data, fmt)
    assert not [i for i in issues if i.get("sev") == "err"], issues


@pytest.mark.skipif(not shutil.which("soffice"), reason="нет LibreOffice: визуальная проверка DOCX не запускалась (NOT_RUN)")
def test_docx_renders_without_blank_pages(srv, tmp_path):
    import textutils as tu
    from pypdf import PdfReader
    p = _sample_project(srv)
    f = tmp_path / "work.docx"
    f.write_bytes(srv.render_work(p, tu.parse_plan(p["plan"])))
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(tmp_path), str(f)], capture_output=True, timeout=180)
    pdf = tmp_path / "work.pdf"
    assert pdf.exists(), "LibreOffice не открыл документ"
    pages = PdfReader(str(pdf)).pages
    assert len(pages) >= 4
    blank = [i + 1 for i, pg in enumerate(pages) if len((pg.extract_text() or "").strip()) < 3]
    assert not blank, f"пустые страницы: {blank}"


def test_pptx_shapes_inside_slide(srv):
    from pptx import Presentation
    import pptx_export
    long = "Проанализировать предметную область учёта абонентов связи, существующие решения и требования заказчика"
    slides = [{"type": "title", "title": "Учёт телефонных абонентов", "bullets": []},
              {"type": "bullets", "title": "Цель и задачи работы по разработке программного обеспечения учёта", "bullets": [long] * 9},
              {"type": "table", "title": "Структура базы данных", "bullets": [], "table": [["Поле", "Тип", "Описание"]] + [[f"pole{i}", "TEXT", long] for i in range(14)]},
              {"type": "code", "title": "Фрагмент кода", "bullets": [], "code": "\n".join(f"print({i})  # строка кода номер {i}" for i in range(60))},
              {"type": "end", "title": "Спасибо за внимание", "bullets": []}]
    import pytest as _p  # noqa: F401
    for theme in pptx_export.THEMES:
        _check_slides(Presentation(io.BytesIO(pptx_export.build_pptx(slides, theme, {"topic": "Учёт абонентов"}))), theme)


def _check_slides(prs, theme):
    _check_overlaps(prs, theme)
    _check_bounds(prs, theme)


def _check_overlaps(prs, theme):
    """Текстовые блоки, таблицы и картинки не налезают друг на друга (допуск 0,1 см на рамки)."""
    tol = 36000
    for n, sl in enumerate(prs.slides, 1):
        boxes = []
        for sh in sl.shapes:
            if sh.left is None:
                continue
            content = (sh.has_text_frame and sh.text_frame.text.strip()) or sh.shape_type in (13, 19) or getattr(sh, "has_table", False)
            if content:
                boxes.append((sh.name, sh.left + tol, sh.top + tol, sh.left + sh.width - tol, sh.top + sh.height - tol))
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                inter = min(a[3], b[3]) > max(a[1], b[1]) and min(a[4], b[4]) > max(a[2], b[2])
                assert not inter, (theme, n, a[0], b[0])


def _check_bounds(prs, theme):
    W, H = prs.slide_width, prs.slide_height
    for n, sl in enumerate(prs.slides, 1):
        for sh in sl.shapes:
            if sh.left is None:
                continue
            content = (sh.has_text_frame and sh.text_frame.text.strip()) or sh.shape_type in (13, 19) or getattr(sh, "has_table", False)
            if not content:  # декоративные круги и полосы специально выходят за край слайда
                continue
            assert sh.left >= -1 and sh.top >= -1 and sh.left + sh.width <= W + 12700 and sh.top + sh.height <= H + 12700, (theme, n, sh.name)
            if sh.has_text_frame:
                for para in sh.text_frame.paragraphs:
                    for run in para.runs:
                        if run.font.size:
                            assert run.font.size.pt >= 10, (theme, n, sh.name, run.font.size.pt)


# ---------- свои Academic Skills ----------
SKILL = """---
name: {name}
title: Мой навык
version: 1.0
kinds: [coursework]
stages: [write]
digest: Пиши короче.
---
# Мой навык

## Когда применять
Курсовые.

## Когда не нужен
Всегда остальное.

## Входные данные
Текст.

## Алгоритм
1. Сократить.

## Критерии качества
Коротко.

## Типовые ошибки
Вода.

## Формат результата
Текст.
"""


@pytest.fixture()
def skills_dir(tmp_path, monkeypatch):
    import askills
    monkeypatch.setattr(askills, "USER_DIR", tmp_path / "academic_skills")
    askills.load(force=True)
    yield askills
    monkeypatch.undo()
    askills.load(force=True)


def test_skill_import_toggle_delete(skills_dir):
    ak = skills_dir
    r = ak.import_skill("SKILL.md", SKILL.format(name="short-writer").encode())
    assert r["name"] == "short-writer" and not r["overrides"]
    names = [s["name"] for s, _ in ak.route("coursework", "write", {"heading": "1.1 Анализ"})]
    assert "short-writer" in names and names[:2] == ["academic-writer", "anti-hallucination"]
    ak.set_enabled("short-writer", False)
    assert "short-writer" not in [s["name"] for s, _ in ak.route("coursework", "write", {})]
    ak.set_enabled("anti-hallucination", False)
    assert "anti-hallucination" not in [s["name"] for s, _ in ak.route("coursework", "write", {})]
    ak.set_enabled("anti-hallucination", True)
    ak.delete_user("short-writer")
    assert "short-writer" not in ak.load(force=True)
    with pytest.raises(FileNotFoundError):
        ak.delete_user("anti-hallucination")  # встроенный удалить нельзя


def test_skill_import_zip_is_safe(skills_dir):
    ak = skills_dir
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("my-skill/SKILL.md", SKILL.format(name="my-skill"))
        z.writestr("my-skill/references/gost.md", "ГОСТ 7.32")
        z.writestr("my-skill/scripts/run.py", "import os; os.system('rm -rf /')")
        z.writestr("my-skill/../../evil.md", "x")
        z.writestr("my-skill/tool.exe", b"MZ")
    r = ak.import_skill("my-skill.zip", buf.getvalue())
    root = ak.USER_DIR / "my-skill"
    assert r["files"] == 2 and len(r["skipped"]) == 3
    assert (root / "references" / "gost.md").exists() and not (root / "scripts").exists() and not (root / "tool.exe").exists()
    assert not (ak.USER_DIR.parent / "evil.md").exists() and not (ak.USER_DIR / "evil.md").exists()
    with pytest.raises(ValueError, match="проверку"):
        ak.import_skill("SKILL.md", b"---\nname: bad\n---\n# x")
    with pytest.raises(ValueError):
        ak.import_skill("x.exe", b"MZ")


def test_wipe_requires_word_and_backup_first(client, srv, monkeypatch, tmp_path):
    data, copies = tmp_path / "data", tmp_path / "copies"
    (data / "projects").mkdir(parents=True)
    storage.write_json(data / "projects" / "p1.json", {"id": "p1", "name": "Курсовая"})
    storage.write_json(data / "settings.json", {"api_key": "k"})
    cfg = {"dir": str(copies)}
    monkeypatch.setattr(srv, "DATA_DIR", data)
    monkeypatch.setattr(srv, "SETTINGS_PATH", data / "settings.json")
    monkeypatch.setattr(srv, "BACKUPS", Backups(tmp_path, data, lambda: cfg, lambda c: None))
    assert client.post("/api/data/wipe", json={"confirm": "да"}).status_code == 400
    assert (data / "projects" / "p1.json").exists()
    r = client.post("/api/data/wipe", json={"confirm": "УДАЛИТЬ"}).json()
    assert r["removed"] >= 1 and not (data / "projects").exists() and (data / "settings.json").exists()
    srv.BACKUPS.restore(r["backup"])  # из копии перед удалением всё возвращается
    assert json.loads((data / "projects" / "p1.json").read_text(encoding="utf-8"))["name"] == "Курсовая"


def test_consistency_fields_and_goal_change():
    import consistency
    import textutils as tu
    intro = ("Цель работы: разработать программу учёта телефонных абонентов.\n"
             "Задачи работы:\n1. Проанализировать предметную область учёта абонентов.\n2. Спроектировать базу данных абонентов.\n"
             "Объект исследования: процесс учёта абонентов связи.\nПредмет исследования: программные средства учёта абонентов.\n"
             "Гипотеза: автоматизация сократит время поиска абонента.\nМетоды исследования: анализ, моделирование, анкетирование.\n")
    plan = "ВВЕДЕНИЕ\n1 Анализ предметной области учёта абонентов\n2 Проектирование базы данных абонентов\nЗАКЛЮЧЕНИЕ"
    p = {"id": "x", "work_type": "Курсовая работа", "plan": plan, "sections": {
        "ВВЕДЕНИЕ": intro, "1 Анализ предметной области учёта абонентов": "Проведён анализ предметной области учёта абонентов.",
        "2 Проектирование базы данных абонентов": "Построена модель базы данных абонентов, выполнено моделирование.",
        "ЗАКЛЮЧЕНИЕ": "Разработана программа учёта телефонных абонентов. Проанализирована предметная область, спроектирована база данных абонентов."}}
    m, f = consistency.build(p, tu.parse_plan(plan))
    assert m["object"].startswith("процесс учёта") and m["subject"] and m["hypothesis"]
    assert m["methods_unused"] == ["анкетиро"]  # анализ и моделирование есть в разделах, анкетирования нет
    titles = [x["title"] for x in f]
    assert any("Метод заявлен" in t for t in titles) and any("Гипотеза" in t for t in titles)
    p["consistency_seen"] = {"goal": "изучить историю телефонной связи"}
    _, f2 = consistency.build(p, tu.parse_plan(plan))
    assert any("Цель работы изменилась" in x["title"] for x in f2)


def test_self_originality_checks():
    import plagiat
    para = "Система учёта абонентов хранит сведения о договорах, тарифах и платежах, что позволяет быстро находить нужного абонента по номеру телефона и фамилии."
    long_q = "«Информационная система представляет собой совокупность технических и программных средств для сбора и обработки данных»"
    texts = [("1 Анализ", para + "\n\n" + long_q + " [3]. Ещё текст."), ("2 Проект", para + "\n\nКак пишет автор, " + long_q + ". Конец.")]
    f = plagiat.self_checks(texts)
    t = [x["title"] for x in f]
    assert t.count("Абзац почти дословно повторяется внутри работы") == 2  # абзац и повторённая цитата
    assert t.count("Прямая цитата без ссылки на источник") == 1  # первая цитата со ссылкой [3], вторая без
    assert all(x["category"] == "originality" for x in f)


@pytest.mark.skipif(not shutil.which("soffice"), reason="нет LibreOffice: PDF не проверялся (NOT_RUN)")
def test_pdf_export_fresh_file(client, srv, monkeypatch, tmp_path):
    import textutils as tu
    from pypdf import PdfReader
    monkeypatch.setattr(srv, "EXPORTS_DIR", tmp_path)
    p = _sample_project(srv)
    (tmp_path / "work.docx").write_bytes(srv.render_work(p, tu.parse_plan(p["plan"])))
    (tmp_path / "work.pdf").write_bytes(b"%PDF-1.4 old broken")  # старый файл не должен выдаваться за новый
    r = client.post("/api/pdf", json={"filename": "work.docx"})
    assert r.status_code == 200, r.text
    reader = PdfReader(str(tmp_path / "work.pdf"))
    assert len(reader.pages) >= 4 and "ВВЕДЕНИЕ" in "".join(pg.extract_text() or "" for pg in reader.pages)
    assert client.post("/api/pdf", json={"filename": "../x.docx"}).status_code == 404


def test_log_redacts_secrets():
    import logsafe
    buf = io.StringIO()
    logsafe.Redact(buf).write('key sk-ant-api03-ABCDEFGHIJKLMNOP proxy http://user:secret@1.2.3.4:80 {"api_key": "sk-x-1", '
                              '"textru_key": "TR1"} Authorization: Bearer tok123')
    out = buf.getvalue()
    for bad in ("ABCDEFGHIJKLMNOP", "secret@", "sk-x-1", "TR1", "tok123"):
        assert bad not in out
    assert "1.2.3.4:80" in out and "sk-ant-api03" in out  # видно, что ключ был, но не сам ключ


def test_results_link_and_new_numbers():
    import consistency
    import textutils as tu
    plan = "ВВЕДЕНИЕ\n1 Разработка программы учёта абонентов\nЗАКЛЮЧЕНИЕ"
    intro = "Цель работы: разработать программу учёта абонентов.\nЗадачи работы:\n1. Разработать программу учёта абонентов."
    body = "Программа учёта абонентов разработана. Поиск абонента занимает 12 мс на базе из 5000 записей."
    concl = ("Разработана программа учёта абонентов. Поиск абонента занимает 12 мс. "
             "Внедрение сократило время обслуживания на 37 %. " + "Работа выполнена полностью. " * 8)
    p = {"id": "x", "plan": plan, "sections": {"ВВЕДЕНИЕ": intro, "1 Разработка программы учёта абонентов": body, "ЗАКЛЮЧЕНИЕ": concl}}
    m, f = consistency.build(p, tu.parse_plan(plan))
    assert any("Разработана программа" in r for r in m["results"])
    assert [u["number"] for u in m["results_unsupported"]] == ["37"]  # 12 есть в разделах, 37 нет
    assert any("Число 37" in x["title"] for x in f)
    p["sections"]["ЗАКЛЮЧЕНИЕ"] = "Работа интересная и полезная, тема важная и актуальная. " * 6
    _, f2 = consistency.build(p, tu.parse_plan(plan))
    assert any("нет конкретных результатов" in x["title"] for x in f2)


def test_grammar_rules():
    import grammar
    t = ('В течении года программа работала . Кто то писал "отзыв".  Затем система система упала,после чего всё заработало. '
         'Учёт абонентов - важная задача. Слово прогрaмма. См. рис. 2. и т. д. продолжение. Согласно приказа директора (п. 3.')
    titles = " | ".join(x["title"] for x in grammar.check_text("1", t))
    for want in ("в течение", "через дефис", "повторяется", "Пробел перед", "Нет пробела после", "Двойной пробел", "Дефис вместо тире",
                 "ёлочек", "латинские", "Непарные скобки", "согласно"):
        assert want in titles, want
    assert "строчной" not in titles  # «рис. 2. и т. д. продолжение» не ошибка
    clean = "Программа учёта абонентов разработана. Поиск выполняется по номеру телефона [1]. Код: `a  ,b`."
    assert grammar.check_text("1", clean) == []
    assert all(x["category"] == "grammar" for x in grammar.check_text("1", t))


def test_quality_report_file(client, srv, monkeypatch, tmp_path):
    import docx
    monkeypatch.setattr(srv, "EXPORTS_DIR", tmp_path)
    p = _sample_project(srv)
    srv.save_project(p)
    try:
        r = client.post(f"/api/q/project/{p['id']}/report")
        assert r.status_code == 200, r.text
        d = docx.Document(r.json()["path"])
        text = "\n".join(x.text for x in d.paragraphs) + "\n".join(c.text for t in d.tables for row in t.rows for c in row.cells)
        assert "Что проверено" in text and "NOT CHECKED" in text and "Источники" in text and "Цель" in text
        assert "Отчёты о качестве" in r.json()["path"]
    finally:
        srv.ppath(p["id"]).unlink()


def test_link_check_with_fake_network():
    import httpx
    import srcreport

    def handler(req):
        u = str(req.url)
        if "dead" in u:
            return httpx.Response(404)
        if "nohead" in u and req.method == "HEAD":
            return httpx.Response(405)
        if "boom" in u:
            raise httpx.ConnectError("нет связи")
        return httpx.Response(200)
    c = httpx.Client(transport=httpx.MockTransport(handler))
    urls = ["https://ok.example/a", "https://dead.example/x", "https://nohead.example/y", "https://boom.example/z"]
    res = srcreport.check_links(urls, client=c)
    assert res[urls[0]]["ok"] and not res[urls[1]]["ok"] and res[urls[1]]["code"] == 404
    assert res[urls[2]]["ok"]  # HEAD запрещён, GET открылся
    assert not res[urls[3]]["ok"] and res[urls[3]]["error"] == "ConnectError"
    lines = {1: "Учёт абонентов [Электронный ресурс]. – URL: https://dead.example/x (дата обращения: 01.12.2026)."}
    r = srcreport.build({"topic": "учёт абонентов"}, lines, {}, {}, res)
    assert r["links_broken"] == 1 and "ссылка не открывается (404)" in r["items"][0]["reasons"]
    again = srcreport.check_links(urls, client=httpx.Client(transport=httpx.MockTransport(lambda r: 1 / 0)), cache=res)
    assert again == res  # свежие результаты не перепроверяются


def test_paraphrase_check():
    import plagiat
    before = ("По данным Росстата, в 2023 году число абонентов мобильной связи составило 256 млн [4, с. 12]. "
              "Операторы применяют систему CRM и биллинг BSS для учёта договоров и платежей абонентов, что упрощает расчёты.")
    good = ("Как отмечает Росстат, к 2023 году абонентов мобильной связи стало 256 млн [4, с. 12]. "
            "Для учёта договоров и платежей операторы используют CRM и биллинговую систему BSS: так расчёты проще.")
    bad = "Абонентов мобильной связи очень много, операторы ведут учёт с помощью разных программ."
    assert plagiat.paraphrase_check(before, good) == []
    kinds = {x["kind"] for x in plagiat.paraphrase_check(before, bad)}
    assert {"citations", "numbers", "terms"} <= kinds
    long_before = before * 2
    assert "shrunk" in {x["kind"] for x in plagiat.paraphrase_check(long_before, bad)}
    assert "too_close" in {x["kind"] for x in plagiat.paraphrase_check(before, before.replace("составило", "было"))}


def test_analysis_advice():
    import plagiat
    retell = " ".join(f"Автор {i} описывает подход к учёту абонентов связи [{i}]." for i in range(1, 11))
    own = retell + " Таким образом, подходы различаются по способу хранения данных, поэтому для нашей задачи подходит второй."
    t1 = [x["title"] for x in plagiat.analysis_checks([("1.1", retell + " Очевидно, что это лучший метод.")])]
    assert "Раздел почти целиком пересказывает источники без своего анализа" in t1 and "Утверждение без доказательства" in t1
    assert not [x for x in plagiat.analysis_checks([("1.1", own + " " + own)]) if "пересказывает" in x["title"]]


def test_skills_standard_and_routing_2_3_4():
    import askills
    sk = askills.load(force=True)
    assert len([s for s in sk.values() if s["origin"] == "builtin"]) == 20
    for s in sk.values():
        assert not askills.validate(s, s["name"]) and not askills.warnings(s), s["name"]
    names = lambda kind, stage, **ctx: [s["name"] for s, _ in askills.route(kind, stage, ctx)]  # noqa: E731
    lab_py = names("lab", "write", lang="python", has_code=True)
    assert "python-programming" in lab_py and "csharp-programming" not in lab_py
    assert "csharp-programming" in names("lab", "write", lang="csharp", has_code=True)
    assert not {"python-programming", "csharp-programming"} & set(names("lab", "write", lang="", has_code=True))
    assert "calculations-statistics" in names("coursework", "write", heading="3.2 Расчёт экономической эффективности")
    assert "calculations-statistics" not in names("coursework", "write", heading="1.1 История телефонной связи")
    assert "figures-tables" in names("coursework", "write", heading="2.1 Проектирование структуры базы данных")
    assert names("thesis", "plan")[0] == "thesis-expert" and "thesis-expert" not in names("coursework", "plan")
    assert names("deck", "write")[:2] == ["presentation-expert", "anti-hallucination"]
    assert askills.lang_of({"files": [{"name": "Program.cs"}]}) == "csharp" and askills.lang_of({"language": "Python 3"}) == "python"
    block = askills.digest_block("coursework", "write", {"heading": "3.2 Расчёт"}, log=False)
    assert "методичку" in block and len(block) < askills.CONTEXT_BUDGET + 400


def test_secret_store_migration(srv, monkeypatch, tmp_path):
    import secretstore
    # на Linux DPAPI нет: подменяем шифрование обратимым преобразованием и проверяем логику миграции
    monkeypatch.setattr(secretstore, "available", lambda: True)
    monkeypatch.setattr(secretstore, "protect", lambda t: "dpapi:" + t[::-1])
    monkeypatch.setattr(secretstore, "unprotect", lambda v: v[len("dpapi:"):][::-1])
    f = tmp_path / "settings.json"
    storage.write_json(f, {"api_key": "sk-ant-OLDPLAIN1234567890", "textru_key": "TR-1"})  # старый формат, ключ открыт
    monkeypatch.setattr(srv, "SETTINGS_PATH", f)
    s = srv.load_settings()
    assert s["api_key"] == "sk-ant-OLDPLAIN1234567890"
    srv.write_settings(s)
    raw = f.read_text(encoding="utf-8")
    assert "OLDPLAIN" not in raw and "TR-1" not in raw and "dpapi:" in raw
    assert srv.load_settings()["api_key"] == "sk-ant-OLDPLAIN1234567890"
    # другой компьютер: blob не расшифровывается, ключ пуст и интерфейс просит ввести его заново
    monkeypatch.setattr(secretstore, "unprotect", lambda v: (_ for _ in ()).throw(OSError("чужой blob")))
    s2 = srv.load_settings()
    assert s2["api_key"] == "" and srv.public_settings(s2)["key_lost"]
    # в резервную копию не попадает ни открытый ключ, ни зашифрованный
    assert "secrets" not in Backups.strip_secrets(json.loads(raw))


def test_secret_store_real_roundtrip_windows():
    import secretstore
    if not secretstore.available():
        pytest.skip("DPAPI есть только на Windows (NOT_RUN здесь)")
    v = secretstore.protect("sk-ant-test")
    assert v.startswith("dpapi:") and secretstore.unprotect(v) == "sk-ant-test"


def test_old_formats_load(srv, client):
    """Файлы прошлых версий: без новых полей, с null там, где теперь словарь. Открываются, новые поля по умолчанию."""
    import uuid
    pid, lid, did = (uuid.uuid4().hex[:10] for _ in range(3))
    storage.write_json(srv.ppath(pid), {"id": pid, "topic": "Старая работа", "plan": "ВВЕДЕНИЕ", "sections": {"ВВЕДЕНИЕ": "текст"},
                                        "options": None, "title": [], "export": None})
    storage.write_json(srv.lpath(lid), {"id": lid, "title": "Старая лаба", "options": {"comments": False}, "files": None})
    storage.write_json(srv.dpath(did), {"id": did, "topic": "Старая презентация", "title_page": None, "slides": None})
    try:
        p = client.get(f"/api/projects/{pid}").json()
        assert p["sections"]["ВВЕДЕНИЕ"] == "текст" and isinstance(p["options"], dict) and isinstance(p["title"], dict)
        lab = client.get(f"/api/labs/{lid}").json()
        assert lab["options"]["comment_level"] == 0 and lab["files"] == []
        d = client.get(f"/api/decks/{did}").json()
        assert d["slides"] == [] and isinstance(d["title_page"], dict)
        assert client.get(f"/api/q/project/{pid}").status_code == 200
    finally:
        for f in (srv.ppath(pid), srv.lpath(lid), srv.dpath(did)):
            f.unlink(missing_ok=True)


def test_concurrent_section_saves(srv, client):
    """Два источника правок одновременно (редактор и генерация): ни одна правка не теряется."""
    from concurrent.futures import ThreadPoolExecutor
    p = srv.new_project()
    p.update(plan="\n".join(f"{i} Раздел" for i in range(1, 21)))
    srv.save_project(p)
    try:
        def put(i):
            return client.put(f"/api/projects/{p['id']}", json={"sections_patch": {f"{i} Раздел": f"текст {i}"}}).status_code
        with ThreadPoolExecutor(max_workers=8) as ex:
            assert set(ex.map(put, range(1, 21))) == {200}
        got = client.get(f"/api/projects/{p['id']}").json()["sections"]
        assert all(got.get(f"{i} Раздел") == f"текст {i}" for i in range(1, 21))
    finally:
        srv.ppath(p["id"]).unlink()


def test_docx_figures_formulas_links(srv, monkeypatch, tmp_path):
    import docx
    import textutils as tu
    from docx_export import _fig_key
    from PIL import Image
    figs = tmp_path / "figures"
    figs.mkdir()
    Image.new("RGB", (800, 500), "white").save(figs / "er.png")
    monkeypatch.setattr(srv, "DATA_DIR", tmp_path)
    p = _sample_project(srv)
    ph = "[Рисунок 1 – ER-диаграмма базы данных абонентов]"
    p["sections"]["2 ПРОЕКТИРОВАНИЕ"] += f"\n\nСтруктура базы показана на рисунке 1.\n\n{ph}\n\nСтоимость считается по формуле\n\n$S = t \\cdot c$\n\nгде t – длительность, c – тариф."
    p["sections"]["СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ"] += "\n2. Учёт абонентов [Электронный ресурс]. – URL: https://example.org/abonent (дата обращения: 01.12.2026)."
    p["figures"] = {_fig_key(ph): {"file": "er.png"}}
    d = docx.Document(io.BytesIO(srv.render_work(p, tu.parse_plan(p["plan"]))))
    assert len(d.inline_shapes) >= 1  # картинка встала, а не осталась заглушкой
    text = [x.text for x in d.paragraphs]
    assert ph not in text  # заглушка в квадратных скобках не осталась
    assert "Рисунок 1 – ER-диаграмма базы данных абонентов" in text  # подпись по ГОСТ с названием, даже если у схемы нет своей подписи
    assert any("(1)" in t and "S = t" in t for t in text)  # формула с номером справа
    links = [r for r in d.part.rels.values() if r.reltype.endswith("/hyperlink")]
    assert any(r.target_ref == "https://example.org/abonent" for r in links)
    assert any("https://example.org/abonent" in t for t in text)  # текст ссылки на месте


def test_ocr_does_not_freeze_server(srv, monkeypatch):
    """Долгий запрос к модели из async-обработчика не должен останавливать остальные запросы (окно не замирает).
    Настоящий uvicorn в потоке: TestClient на каждый запрос заводит свой цикл событий и блокировку не показывает."""
    import socket
    import threading
    import time as _t
    import httpx
    import uvicorn
    from PIL import Image

    class Slow:
        truncated = False

        def complete(self, *a, **k):
            _t.sleep(1.5)
            return "текст с фото"
    monkeypatch.setattr(srv, "make_llm", lambda **kw: Slow())
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    server = uvicorn.Server(uvicorn.Config(srv.app, host="127.0.0.1", port=port, log_level="error"))
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{port}"
    for _ in range(50):
        try:
            httpx.get(base + "/api/projects", timeout=1)
            break
        except httpx.HTTPError:
            _t.sleep(0.1)
    buf = io.BytesIO()
    Image.new("RGB", (40, 40), "white").save(buf, "PNG")
    res = {}
    hdr = {"X-UW-Token": srv.SESSION_SECRET}

    def ocr():
        res["ocr"] = httpx.post(base + "/api/ocr", files=[("files", ("a.png", buf.getvalue(), "image/png"))], headers=hdr, timeout=10).status_code
    t1 = threading.Thread(target=ocr)
    t1.start()
    _t.sleep(0.4)
    t0 = _t.time()
    assert httpx.get(base + "/api/projects", timeout=10).status_code == 200
    took = _t.time() - t0
    t1.join()
    server.should_exit = True
    th.join(5)
    assert res["ocr"] == 200 and took < 0.8, took
