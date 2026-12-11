"""Учебный центр: главная, центр качества, смысловой поиск, память проекта и AI-лаборатория.
Отдельный модуль, чтобы server.py не разрастался дальше (пункт 19 чек-листа): сюда идёт новый код."""
import hashlib
import json
import math
import re
import time
from fastapi import APIRouter, File, HTTPException, Request, UploadFile

import askills
import consistency
import grammar
import plagiat
import prompts
import quality
import preflight
import qcheck
import storage
import textutils as tu
from docx_export import is_listing_appendix

router = APIRouter()
S = None  # сервер подставит себя при подключении: load_project, load_lab, make_llm и прочее


def attach(server_module):
    global S
    S = server_module


def _all(kind):
    folder = {"project": S.PROJECTS_DIR, "lab": S.LABS_DIR, "deck": S.DECKS_DIR}[kind]
    out = []
    for f in folder.glob("*.json"):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if kind == "lab":
            d = S.new_lab() | d
        out.append(d)
    return out


def _title(kind, d):
    if kind == "project":
        return d.get("name") or d.get("topic") or "Работа"
    if kind == "lab":
        return S.lab_name(d)
    return d.get("name") or d.get("topic") or "Презентация"


def _href(kind, d):
    return {"project": f"#/p/{d['id']}/text", "lab": f"#/lab/{d['id']}/code", "deck": f"#/deck/{d['id']}"}[kind]


# ---------- проверка одной работы (без модели) ----------
def project_report(p):
    items = tu.parse_plan(p.get("plan", ""))
    todo = tu.writable(items)
    src_h = next((i["heading"] for i in items if i["kind"] == "sources"), None)
    texts = [(i["heading"], p["sections"].get(i["heading"], "")) for i in todo]
    body = [(h, t) for h, t in texts if h != src_h]
    groups = []

    def group(name, problems, ok_text, warnings=(), skipped=""):
        groups.append({"name": name, "problems": [x for x in problems if x], "warnings": [x for x in warnings if x],
                       "ok": ok_text, "skipped": skipped})

    empty = [h for h, t in texts if not t.strip()]
    unfinished = [h for h, t in texts if "⟦раздел не дописан⟧" in (t or "")]
    facts = S.work_facts(p) if items else {}
    try:
        need = int(float(str(p.get("pages") or 0)))
    except ValueError:
        need = 0
    have = facts.get("страниц_примерно", 0)
    group("Полнота разделов", [f"Пустые разделы: {', '.join(empty[:6])}" if empty else "",
                              f"Недописанные разделы: {', '.join(unfinished[:6])}" if unfinished else "",
                              f"Объём около {have} стр., а нужно {need}" if need and have < need * 0.85 else ""],
          f"Все {len(todo)} разделов написаны")
    checklist = p.get("checklist") or []
    fails = [c["text"] for c in checklist if c.get("status") == "fail"]
    group("Соответствие методичке", ["Чек-лист по методичке ещё не составлен" if not checklist and p.get("manual") else "",
                                    *[f"Не выполнено: {x}" for x in fails[:8]],
                                    f"Не проверено требований: {sum(1 for c in checklist if not c.get('status'))}" if checklist and any(not c.get("status") for c in checklist) else ""],
          "Требования методички выполнены", skipped="" if checklist or p.get("manual") else "методички нет, проверять не по чему")
    refs = quality.check_refs(body, p["sections"].get(src_h, "") if src_h else "")
    old = facts.get("источников", 0) - facts.get("источников_за_5_лет", 0)
    group("Качество источников", refs["problems"] + [
        f"Старше 5 лет: {old} из {facts.get('источников', 0)}" if facts.get("источников") and old > facts["источников"] / 2 else "",
        f"Без года издания: {facts.get('источников_без_года')}" if facts.get("источников_без_года") else ""],
        f"Источников {facts.get('источников', 0)}, ссылки в порядке")
    sc = S.src_check_summary(p)  # SRC-01: сверка с каталогами
    if sc:
        miss = [f"Записи {', '.join(map(str, sc['missing'][:8]))} не найдены ни в одном каталоге: проверь вручную или замени"] if sc["missing"] else []
        part = [f"Запись {n}: {note}" for n, note in sc["partial"][:6]]
        unchecked = sc["total"] - sc["checked"]
        group("Реальность источников", miss, f"Все {sc['total']} записей найдены в каталогах или по ссылкам",
              part + ([f"Не сверено записей: {unchecked}. Нажми «Ссылки» → «Сверить с каталогами»"] if 0 < unchecked < sc["total"] else []),
              skipped="" if sc["checked"] else "список ещё не сверялся с каталогами: «Ссылки» → «Сверить с каталогами»")
    lo = S.leftovers(p, texts)
    group("Таблицы и рисунки", quality.check_numbering(body) + lo, "Нумерация и рисунки в порядке")
    stamps = []
    for h, t in body:
        if t and len(t.split()) > 150:
            hits, per1k = tu.stamp_score(t)
            if per1k > 8:
                stamps.append(f"«{h}»: штампов {per1k} на 1000 слов")
    group("Язык текста", stamps[:6], "Штампов немного")
    code = []
    if p.get("files"):
        run = p.get("last_run") or {}
        if not run:
            code.append("Программа ни разу не запускалась в приложении")
        elif not run.get("ok"):
            code.append("Последний запуск программы закончился ошибкой")
        if not any(is_listing_appendix(i["heading"]) for i in items if i["kind"] == "appendix"):
            code.append("В плане нет приложения с листингом программы")
    group("Проверка кода", code, "Программа запускалась без ошибок", skipped="" if p.get("files") else "программы в работе нет")
    fmt_issues, fmt_warn, fmt_skip = [], [], ""
    if items:
        try:
            data = S.render_work(p, items)
            issues, _, _ = S.docx_tools.check_docx(data, S.load_settings()["format"])
            name = lambda i: f"{i['title']}" + (f" ({i['count']} раз)" if i.get("count", 1) > 1 else "")  # noqa: E731
            fmt_issues = [name(i) for i in issues if i.get("sev") == "err"][:8]
            fmt_warn = [name(i) for i in issues if i.get("sev") == "warn"][:8]  # предупреждения тоже видны (P2-06)
        except Exception as e:  # noqa: BLE001
            fmt_issues = [f"Не удалось собрать Word для проверки: {e}"]
    else:
        fmt_skip = "нет плана, Word не собирался"
    group("Проверка оформления", fmt_issues, "Оформление Word по ГОСТ в порядке", fmt_warn, fmt_skip)
    _preflight_group(group, preflight.check_project([(h, t) for h, t in texts if t.strip()]))
    # DOC-03: рамка и штамп. Нужны ли они, видно по чек-листу методички и требованиям вуза
    need_txt = " ".join(c.get("text", "") for c in checklist) + " " + (S.load_settings().get("requirements") or "") + " " + (p.get("manual") or "")[:60000]
    need = bool(re.search(r"основн\w* надпис|штамп|рамк\w* по ГОСТ|ГОСТ 2\.104", need_txt, re.I))
    frame = S.project_frame(p)
    if frame or need:
        try:
            docx_bytes = S.render_work(p, items) if (frame and items) else None
        except Exception:  # noqa: BLE001
            docx_bytes = None
        st_err, st_warn = quality.check_stamp(frame, need, docx_bytes)
        group("Рамка и штамп", st_err, "Рамка и основная надпись на месте, поля заполнены", st_warn)
    else:
        group("Рамка и штамп", [], "", skipped="методичка не требует рамку, и в экспорте она выключена")
    total, score, checks = _score(groups, 6)
    actions = []
    if refs.get("can_renumber"):
        actions.append({"id": "renumber", "title": "Перенумеровать источники по порядку упоминания"})
    if any("схем" in x for x in lo):
        actions.append({"id": "figures", "title": "Нарисовать недостающие схемы"})
    if empty:
        actions.append({"id": "write", "title": "Дописать пустые разделы", "href": f"#/p/{p['id']}/text"})
    return {"groups": groups, "problems": total, "warnings": sum(len(g["warnings"]) for g in groups), "score": score, "checks": checks,
            "score_note": SCORE_NOTE, "actions": actions, "title": _title("project", p)}


def lab_report(lab):
    groups = []
    probs = []
    if not lab.get("files"):
        probs.append("Нет кода решения")
    run = lab.get("last_run") or {}
    if lab.get("files") and not run:
        probs.append("Код ни разу не запускался")
    elif run and not run.get("ok"):
        probs.append("Последний запуск закончился ошибкой")
    groups.append({"name": "Проверка кода", "problems": probs, "warnings": [], "ok": "Код запускался без ошибок", "skipped": ""})
    rep = []
    if lab["options"].get("report", True) and not (lab.get("report") or "").strip():
        rep.append("Отчёт не написан")
    rep += S.leftovers(lab, [("Отчёт", lab.get("report", ""))], shots=bool(lab.get("shots")))
    groups.append({"name": "Отчёт", "problems": rep, "warnings": [], "ok": "Отчёт написан, заглушек не осталось",
                   "skipped": "" if lab["options"].get("report", True) else "отчёт не нужен по настройкам лабы"})
    if (lab.get("report") or "").strip():
        _preflight_group(lambda *a, **k: groups.append({"name": a[0], "problems": [x for x in a[1] if x], "warnings": [x for x in (a[3] if len(a) > 3 else k.get("warnings", ())) if x],
                                                        "ok": a[2], "skipped": ""}),
                         preflight.check_text("Отчёт", lab["report"], skip_markup=True))
    total, score, checks = _score(groups, 10)
    return {"groups": groups, "problems": total, "warnings": sum(len(g.get("warnings") or []) for g in groups), "score": score, "checks": checks,
            "score_note": SCORE_NOTE, "actions": [], "title": _title("lab", lab)}


def _preflight_group(group, found):
    """QA-01: финальная вычитка без модели. В строке: где, что не так и кусок текста."""
    fmt = lambda f: f"{f['where']}: {f['what']}" + (f" ({f['frag'][:90]})" if f.get("frag") else "")  # noqa: E731
    errs = [fmt(f) for f in found if f["sev"] == "err"]
    warns = [fmt(f) for f in found if f["sev"] != "err"]
    group("Финальная вычитка", errs[:12] + ([f"…и ещё {len(errs) - 12}"] if len(errs) > 12 else []),
          "Заглушек, служебных фраз, разорванных слов и опечаток со смешанным алфавитом нет",
          warns[:12] + ([f"…и ещё {len(warns) - 12}"] if len(warns) > 12 else []))


SCORE_NOTE = "Ориентир по автоматическим проверкам, а не оценка за работу: ошибка снимает больше, предупреждение меньше, непроведённые проверки не учитываются."


def _score(groups, per_err):
    """Балл по выполненным проверкам: ошибки весят больше предупреждений (P2-06 аудита)."""
    done = [g for g in groups if not g.get("skipped")]
    total = sum(len(g["problems"]) for g in done)
    warns = sum(len(g.get("warnings") or []) for g in done)
    score = max(0, round(100 - total * per_err - warns * 2)) if done else 0
    return total, score, {"done": len(done), "all": len(groups)}


@router.get("/api/quality/{kind}/{did}")
def quality_report(kind: str, did: str):
    if kind == "project":
        return project_report(S.load_project(did))
    if kind == "lab":
        return lab_report(S.load_lab(did))
    raise HTTPException(400, "Неизвестный тип")


# ---------- главная «Мой учебный центр» ----------
def _progress(p):
    todo = tu.writable(tu.parse_plan(p.get("plan", "")))
    if not todo:
        return 0, 0
    done = sum(1 for i in todo if (p["sections"].get(i["heading"]) or "").strip() and "⟦раздел не дописан⟧" not in p["sections"][i["heading"]])
    return done, len(todo)


def _merge(items):
    """Несколько замечаний к одной работе показываем одной карточкой, а не списком из одинаковых заголовков."""
    out, by = [], {}
    for it in items:
        k = (it["title"], it.get("href", "").split("/")[2] if it.get("href", "").count("/") >= 2 else it.get("href"))
        if k in by:
            by[k]["text"] += " " + it["text"]
            continue
        by[k] = dict(it)
        out.append(by[k])
    return out


@router.get("/api/home")
def home():
    now = time.time()
    projects, labs, decks = _all("project"), _all("lab"), _all("deck")
    attention, suggest, active = [], [], []
    for p in projects:
        title = _title("project", p)
        done, total = _progress(p)
        st = p.get("status") or ""
        if st in ("passed", "passed_hard", "sent"):
            continue
        active.append({"kind": "project", "title": title, "sub": p.get("work_type", ""), "href": _href("project", p),
                       "done": done, "total": total, "status": st, "updated": p.get("updated", 0)})
        if st == "rework":
            attention.append({"title": title, "text": "Вернули на доработку: вставь замечания преподавателя и разбери их.", "href": f"#/p/{p['id']}/export"})
        if any("⟦раздел не дописан⟧" in (t or "") for t in p["sections"].values()):
            attention.append({"title": title, "text": "Есть недописанный раздел: генерация прервалась.", "href": _href("project", p)})
        fails = [c for c in p.get("checklist") or [] if c.get("status") == "fail"]
        if fails:
            attention.append({"title": title, "text": f"Не выполнено требований методички: {len(fails)}.", "href": f"#/p/{p['id']}/export"})
        items = tu.parse_plan(p.get("plan", ""))
        src_h = next((i["heading"] for i in items if i["kind"] == "sources"), None)
        if src_h and (p["sections"].get(src_h) or "").strip():
            body = [(i["heading"], p["sections"].get(i["heading"], "")) for i in tu.writable(items) if i["heading"] != src_h]
            r = quality.check_refs(body, p["sections"][src_h])
            if r["problems"]:
                attention.append({"title": title, "text": r["problems"][0] + ".", "hint": "Проверь ссылки [n] в редакторе списка литературы.", "href": _href("project", p)})
        if total and done == total and not p.get("slides"):
            suggest.append({"title": title, "text": "Текст готов: подготовь презентацию и речь к защите.", "href": f"#/p/{p['id']}/slides"})
        elif total and done == total and st == "":
            suggest.append({"title": title, "text": "Все разделы написаны: прогони «Проверку качества» и отметь статус «Готово к сдаче».", "href": "#/quality?project=" + p["id"]})
        elif total and done < total:
            suggest.append({"title": title, "text": f"Осталось написать разделов: {total - done} из {total}.", "href": _href("project", p)})
        elif not total:
            suggest.append({"title": title, "text": "Составь план работы.", "href": f"#/p/{p['id']}/plan"})
    for lab in labs:
        st = lab.get("status") or ""
        if st in ("passed", "passed_hard", "sent"):
            continue
        title = _title("lab", lab)
        steps = int(bool(lab.get("files"))) + int(bool((lab.get("report") or "").strip()) or not lab["options"].get("report", True))
        active.append({"kind": "lab", "title": title, "sub": lab.get("discipline", ""), "href": _href("lab", lab), "done": steps, "total": 2,
                       "status": st, "updated": lab.get("updated", 0)})
        if lab.get("files") and lab["options"].get("report", True) and not (lab.get("report") or "").strip():
            suggest.append({"title": title, "text": "Код готов, отчёт не написан.", "href": f"#/lab/{lab['id']}/report"})
        elif not lab.get("files") and lab.get("task"):
            suggest.append({"title": title, "text": "Задание есть, кода ещё нет.", "href": f"#/lab/{lab['id']}/code"})
        if (lab.get("last_run") or {}).get("ok") is False:
            attention.append({"title": title, "text": "Последний запуск кода закончился ошибкой.", "href": f"#/lab/{lab['id']}/code"})
        if re.search(r"\[(Рисунок|Скриншот)[^\]]*\]", lab.get("report") or "") and not lab.get("shots") and not lab.get("figures"):
            attention.append({"title": title, "text": "В отчёте остались незаполненные места под рисунки.", "href": f"#/lab/{lab['id']}/report"})
    deadlines = []
    try:
        for d in S.get_deadlines():
            if d.get("done") or not d.get("date"):
                continue
            left = math.ceil((time.mktime(time.strptime(d["date"], "%Y-%m-%d")) - time.mktime(time.strptime(time.strftime("%Y-%m-%d"), "%Y-%m-%d"))) / 86400)
            deadlines.append({"title": d.get("title") or "Без названия", "date": d["date"], "left": left, "link": d.get("link", "")})
            if left <= 3:
                attention.insert(0, {"title": d.get("title") or "Дедлайн", "text": "Сдать сегодня!" if left <= 0 else f"До сдачи {left} дн.", "href": "#/planner/deadlines"})
    except Exception:  # noqa: BLE001
        pass
    deadlines.sort(key=lambda x: x["date"])
    recent = []
    if S.EXPORTS_DIR.exists():
        files = [f for f in S.EXPORTS_DIR.rglob("*") if f.is_file() and f.suffix.lower() in (".docx", ".pptx", ".pdf", ".zip", ".xlsx")
                 and "_preview" not in f.parts and "Старые версии" not in f.parts]
        for f in sorted(files, key=lambda x: -x.stat().st_mtime)[:6]:
            recent.append({"name": f.name, "path": str(f), "rel": str(f.relative_to(S.EXPORTS_DIR)), "ts": f.stat().st_mtime})
    counts = {"passed": 0, "ready": 0, "progress": 0, "rework": 0}
    for kind, arr in (("project", projects), ("lab", labs), ("deck", decks)):
        for d in arr:
            st = d.get("status") or ""
            counts["passed" if st in ("passed", "passed_hard", "sent") else "ready" if st == "ready" else "rework" if st == "rework" else "progress"] += 1
    today = time.strftime("%Y-%m-%d")
    changed_today = sum(1 for arr in (projects, labs, decks) for d in arr if time.strftime("%Y-%m-%d", time.localtime(d.get("updated", 0))) == today)
    active.sort(key=lambda x: -x["updated"])
    attention = _merge(attention)
    suggest = _merge(suggest)
    return {"attention": attention[:6], "suggest": suggest[:6], "next": (suggest or [None])[0], "deadlines": deadlines[:5], "active": active[:8],
            "recent": recent, "counts": counts, "today": {"changed": changed_today, "spent": S.SPEND.today() if hasattr(S.SPEND, "today") else 0},
            "has_key": bool(S.load_settings()["api_key"]), "ts": now}


# ---------- смысловой поиск ----------
def _stem(w):
    w = w.lower().replace("ё", "е")
    return w[:6] if len(w) > 6 else w


def _tokens(t):
    return [_stem(w) for w in re.findall(r"[\wа-яё#+]{3,}", (t or "").lower())]


EXP_CACHE = {}


@router.get("/api/search_smart")
def search_smart(q: str = ""):
    """Поиск по смыслу: модель расширяет запрос синонимами и связанными терминами (один дешёвый запрос, с кэшем),
    дальше BM25 по всем разделам, коду, отчётам и заметкам."""
    q = q.strip()
    if len(q) < 3:
        return {"items": [], "terms": []}
    terms = EXP_CACHE.get(q.lower())
    if terms is None:
        try:
            llm = S.make_llm(task="review", doc=("search", "smart", "Смысловой поиск"))
            ans = llm.complete("Ты помогаешь искать по учебным работам студента-программиста.",
                               f"Запрос: «{q}». Напиши через запятую 12-20 слов и коротких терминов на русском и английском, "
                               "которые встречаются в текстах и коде на эту тему (синонимы, названия алгоритмов, функций, классов). Только список.", 300)
            terms = [t.strip() for t in re.split(r"[,;\n]", ans) if 2 < len(t.strip()) < 40][:20]
        except Exception:  # noqa: BLE001
            terms = []
        EXP_CACHE[q.lower()] = terms
    query = _tokens(q) * 2 + [t for term in terms for t in _tokens(term)]
    docs = []
    for p in _all("project"):
        name = _title("project", p)
        for h, t in (p.get("sections") or {}).items():
            if t.strip():
                docs.append({"kind": "section", "title": h, "sub": name, "href": _href("project", p), "section": h, "text": t})
        for f in p.get("files") or []:
            docs.append({"kind": "work", "title": f["name"], "sub": name + " · программа", "href": f"#/p/{p['id']}/code", "text": f["content"]})
    for lab in _all("lab"):
        name = _title("lab", lab)
        docs.append({"kind": "lab", "title": name, "sub": lab.get("discipline", ""), "href": _href("lab", lab),
                     "text": " ".join([lab.get("task", ""), lab.get("report", ""), lab.get("explain", "")] + [f["content"] for f in lab.get("files") or []])})
    for d in _all("deck"):
        docs.append({"kind": "deck", "title": _title("deck", d), "sub": "презентация", "href": _href("deck", d),
                     "text": json.dumps(d.get("slides", []), ensure_ascii=False)})
    if not docs or not query:
        return {"items": [], "terms": terms}
    toks = [_tokens(d["title"] + " " + d["text"][:60000]) for d in docs]
    avg = sum(len(t) for t in toks) / len(toks) or 1
    df = {}
    for t in toks:
        for w in set(t):
            df[w] = df.get(w, 0) + 1
    qset = set(query)
    out = []
    for d, t in zip(docs, toks):
        tf = {}
        for w in t:
            if w in qset:
                tf[w] = tf.get(w, 0) + 1
        if not tf:
            continue
        score = 0.0
        for w, f in tf.items():
            idf = math.log(1 + (len(docs) - df[w] + 0.5) / (df[w] + 0.5))
            score += idf * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * len(t) / avg)) * (2 if w in _tokens(q) else 1)
        best = max((w for w in tf), key=lambda w: tf[w])
        m = re.search(r"[^.\n]{0,60}" + re.escape(best[:5]) + r"[^.\n]{0,80}", d["text"], re.I)
        out.append({k: v for k, v in d.items() if k != "text"} | {"score": round(score, 2), "snip": m.group(0).strip() if m else ""})
    out.sort(key=lambda x: -x["score"])
    return {"items": out[:25], "terms": terms}


# ---------- память проекта ----------
MEM_KINDS = {"arch": "Архитектура", "tech": "Технологии", "decision": "Решения", "error": "Ошибки", "remark": "Замечания преподавателя",
             "rule": "Нельзя нарушать"}
MEM_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["items"], "properties": {"items": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "required": ["kind", "text"],
    "properties": {"kind": {"type": "string", "enum": list(MEM_KINDS)}, "text": {"type": "string"}}}}}}


@router.post("/api/projects/{pid}/memory_collect")
def memory_collect(pid: str):
    """Собирает память проекта из плана, кода, замечаний и чек-листа: архитектура, технологии, решения, ограничения."""
    p = S.load_project(pid)
    parts = [f"Тема: {p['topic']}", f"План:\n{p.get('plan', '')}"]
    if p.get("files"):
        parts.append("Код:\n" + prompts.code_digest(p["files"], 20000))
    if p.get("checklist"):
        parts.append("Требования методички:\n" + "\n".join(f"- {c['text']}" for c in p["checklist"]))
    if p.get("remarks_text"):
        parts.append("Замечания преподавателя:\n" + p["remarks_text"])
    for h, t in list(p["sections"].items())[:12]:
        if t.strip():
            parts.append(f"## {h}\n{t[:1500]}")
    prompt = ("Выпиши память этой студенческой работы: короткие факты, которые нужно помнить при написании следующих разделов, "
              "чтобы не было противоречий. Виды: arch (архитектура программы), tech (технологии и версии), decision (принятые решения), "
              "error (ошибки, которые уже возникали), remark (замечания преподавателя), rule (требования, которые нельзя нарушать). "
              "8-20 пунктов, каждый до 25 слов, только то, что прямо следует из материалов.\n\n" + "\n\n".join(parts)[:60000])
    try:
        llm = S.make_llm(task="review", doc=S.pdoc(p))
        items = (llm.complete_json("Ты внимательный научный руководитель.", prompt, MEM_SCHEMA, 3000) or {}).get("items") or []
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, S.friendly_error(e))
    p = S.load_project(pid)
    have = {m["text"] for m in p.get("project_memory") or []}
    p["project_memory"] = (p.get("project_memory") or []) + [{"kind": m["kind"], "text": m["text"].strip(), "on": True, "added": time.strftime("%d.%m.%Y")}
                                                              for m in items if m["text"].strip() and m["text"].strip() not in have]
    S.save_project(p)
    return {"items": p["project_memory"]}


# ---------- AI-лаборатория ----------
def _lab_file():
    return S.DATA_DIR / "ailab.json"


def _lab_load():
    f = _lab_file()
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            pass
    return {"auth": {}, "configs": [], "runs": [], "scenarios": []}


# ---------- вход в лабораторию (P1-02 аудита) ----------
# Пароль обязателен: пока он не задан, все действия лаборатории закрыты (fail-closed). Пароль хранится как PBKDF2-SHA256
# с личной солью, а вход выдаёт случайный токен сессии со сроком жизни. Токен идёт в заголовке, не в адресе.
PBKDF2_ITER = 310_000
SESSION_TTL = 12 * 3600
_SESSIONS = {}   # токен -> время окончания
_FAILS = []      # время неудачных попыток входа
MIN_PW = 8


def _pbkdf2(pw, salt, it=PBKDF2_ITER):
    return hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), bytes.fromhex(salt), it).hex()


def _legacy(pw):
    return hashlib.sha256(("uw-ailab:" + pw).encode("utf-8")).hexdigest()


def _set_password(d, pw):
    import secrets
    salt = secrets.token_hex(16)
    d["auth"] = {"algo": "pbkdf2_sha256", "iter": PBKDF2_ITER, "salt": salt, "hash": _pbkdf2(pw, salt)}
    d.pop("pw", None)


def _has_password(d):
    return bool((d.get("auth") or {}).get("hash") or d.get("pw"))


def _check_password(d, pw):
    import hmac
    a = d.get("auth") or {}
    if a.get("hash"):
        return hmac.compare_digest(_pbkdf2(pw, a["salt"], int(a.get("iter") or PBKDF2_ITER)), a["hash"])
    if d.get("pw") and hmac.compare_digest(_legacy(pw), d["pw"]):  # пароль из версии до 2.2: переводим на PBKDF2
        _set_password(d, pw)
        storage.write_json(_lab_file(), d)
        return True
    return False


def _new_session():
    import secrets
    now = time.time()
    for t in [t for t, exp in _SESSIONS.items() if exp < now]:
        _SESSIONS.pop(t, None)
    tok = secrets.token_urlsafe(32)
    _SESSIONS[tok] = now + SESSION_TTL
    return tok


def _rate_limit():
    now = time.time()
    _FAILS[:] = [t for t in _FAILS if now - t < 600]
    if len(_FAILS) >= 5:
        wait = int(600 - (now - _FAILS[0])) + 1
        raise HTTPException(429, f"Слишком много неверных попыток. Подожди {max(1, wait // 60)} мин.")


def _token(request):
    return request.headers.get("x-lab-token", "") if request is not None else ""


def _lab_auth(request):
    d = _lab_load()
    if not _has_password(d):
        raise HTTPException(403, "Сначала задай пароль AI-лаборатории")
    exp = _SESSIONS.get(_token(request))
    if not exp or exp < time.time():
        _SESSIONS.pop(_token(request), None)
        raise HTTPException(401, "Войди в AI-лабораторию заново")
    return d


@router.post("/api/ailab/setup")
def ailab_setup(body: dict):
    """Первичная настройка: только пока пароля нет."""
    d = _lab_load()
    if _has_password(d):
        raise HTTPException(409, "Пароль уже задан. Войди с ним.")
    pw = str(body.get("password") or "")
    if len(pw) < MIN_PW:
        raise HTTPException(400, f"Придумай пароль от {MIN_PW} символов")
    _set_password(d, pw)
    storage.write_json(_lab_file(), d)
    return {"token": _new_session(), "created": True}


@router.post("/api/ailab/login")
def ailab_login(body: dict):
    d = _lab_load()
    if not _has_password(d):
        raise HTTPException(403, "Пароль ещё не задан: сначала придумай его")
    _rate_limit()
    if not _check_password(d, str(body.get("password") or "")):
        _FAILS.append(time.time())
        raise HTTPException(403, "Неверный пароль")
    _FAILS.clear()
    return {"token": _new_session()}


@router.post("/api/ailab/logout")
def ailab_logout(request: Request):
    _SESSIONS.pop(_token(request), None)
    return {"ok": True}


@router.get("/api/ailab/state")
def ailab_state(request: Request):
    d = _lab_load()
    if not _has_password(d):
        return {"need_password": True, "new": True, "min": MIN_PW}
    exp = _SESSIONS.get(_token(request))
    if not exp or exp < time.time():
        return {"need_password": True}
    s = S.load_settings()
    models = sorted({s["model"], s["style_model"], s["search_model"], *[m for m in s["task_models"].values() if m], *S.GATEWAY_MODELS} - {""})
    return {"configs": d["configs"], "runs": d["runs"][:30], "scenarios": d["scenarios"], "models": models, "prompts": [{"key": k, "title": v.get("title", k), "text": prompts.get(k)} for k, v in prompts.DEFAULTS.items()]}


@router.post("/api/ailab/run")
def ailab_run(body: dict, request: Request):
    """Один прогон: модель, системный промпт, запрос. Время, токены и цена записываются."""
    d = _lab_auth(request)
    model = str(body.get("model") or "").strip()
    llm = S.make_llm(doc=("ailab", "run", "AI-лаборатория"))
    if model:
        llm.model, llm.fallback_model = model, ""
    # расход именно этого запроса, а не разница общего счётчика: параллельная генерация в него не попадёт (P2-07)
    mine = {"i": 0, "o": 0, "cr": 0, "cw": 0}
    prev = llm.on_usage

    def count(m, i, o, cr, cw, web):
        mine["i"] += i
        mine["o"] += o
        mine["cr"] += cr
        mine["cw"] += cw
        if prev:
            prev(m, i, o, cr, cw, web)
    llm.on_usage = count
    t0 = time.time()
    try:
        text = llm.complete(body.get("system") or "Ты полезный помощник.", body.get("prompt") or "", int(body.get("max_tokens") or 2000))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, S.friendly_error(e))
    sec = round(time.time() - t0, 1)
    inp, out = mine["i"] + mine["cr"], mine["o"]
    cost = S.SPEND.cost(S.load_settings()["prices"], llm.model, mine["i"], out, mine["cr"], mine["cw"], 0)
    run = {"ts": time.time(), "model": llm.model, "seconds": sec, "input": inp, "output": out, "cost": cost, "chars": len(text),
           "prompt": (body.get("prompt") or "")[:300], "label": body.get("label", "")}
    d = _lab_load()
    d["runs"] = [run] + d["runs"][:99]
    storage.write_json(_lab_file(), d)
    return run | {"text": text}


@router.post("/api/ailab/judge")
def ailab_judge(body: dict, request: Request):
    """Оценка качества: модель-судья сравнивает ответы по критериям и ставит баллы."""
    _lab_auth(request)
    answers = body.get("answers") or []
    crit = body.get("criteria") or "точность, полнота, язык без штампов, соответствие заданию"
    prompt = (f"Задание:\n{body.get('task', '')}\n\nКритерии: {crit}\n\n" +
              "\n\n".join(f"=== Ответ {i + 1} ({a.get('label', '')}) ===\n{a.get('text', '')[:12000]}" for i, a in enumerate(answers)) +
              "\n\nОцени каждый ответ от 1 до 10 по каждому критерию, потом итог. Таблица «Ответ | критерии... | Итог», под ней 2-3 строки, какой лучше и почему.")
    llm = S.make_llm(task="review", doc=("ailab", "judge", "AI-лаборатория"))
    try:
        return {"text": llm.complete("Ты беспристрастный эксперт по оценке текстов.", prompt, 2000)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, S.friendly_error(e))


@router.post("/api/ailab/save")
def ailab_save(body: dict, request: Request):
    d = _lab_auth(request)
    kind = "scenarios" if body.get("kind") == "scenario" else "configs"
    item = body.get("item") or {}
    item["name"] = str(item.get("name") or "Без названия")[:80]
    d[kind] = [x for x in d[kind] if x.get("name") != item["name"]] + ([item] if not body.get("delete") else [])
    storage.write_json(_lab_file(), d)
    return {kind: d[kind]}


@router.post("/api/ailab/apply")
def ailab_apply(body: dict, request: Request):
    """С версии 2.1 модель в приложении одна (Claude Opus 5.5), поэтому сделать рабочей другую модель нельзя."""
    _lab_auth(request)
    raise HTTPException(400, "В приложении одна модель для всех задач: Claude Opus 5.5. Лаборатория остаётся для сравнения промптов.")


# ---------- QA-01: вычитка орфографии моделью по кнопке ----------
PROOF_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["items"], "properties": {"items": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "required": ["where", "wrong", "right", "why"],
    "properties": {"where": {"type": "string"}, "wrong": {"type": "string"}, "right": {"type": "string"}, "why": {"type": "string"}}}}}}


def _proof_texts(kind, did):
    if kind == "project":
        p = S.load_project(did)
        items = tu.parse_plan(p.get("plan", ""))
        return p, [(i["heading"], p["sections"].get(i["heading"], "")) for i in tu.writable(items) if i["kind"] not in ("sources",)]
    lab = S.load_lab(did)
    return lab, [("Отчёт", lab.get("report", ""))]


@router.post("/api/proofread")
def proofread(body: dict):
    """Кусками до ~12 000 знаков. Каждая правка проверяется: неверный фрагмент должен реально быть в тексте раздела."""
    kind, did = body.get("kind"), body.get("id")
    obj, texts = _proof_texts(kind, did)
    texts = [(h, t) for h, t in texts if (t or "").strip()]
    chunks, cur = [], ""
    for h, t in texts:
        piece = f"[[{h}]]\n{t}\n\n"
        if cur and len(cur) + len(piece) > 12000:
            chunks.append(cur)
            cur = ""
        cur += piece
    if cur:
        chunks.append(cur)
    doc = ("project", did, _title("project", obj)) if kind == "project" else ("lab", did, S.lab_name(obj))
    llm = S.make_llm(task="proofread", doc=doc)
    found = []
    by = dict(texts)
    for ch in chunks:
        try:
            r = llm.complete_json("Ты внимательный корректор русского текста. Отвечаешь строго JSON.", prompts.fill(prompts.get("proofread"), text=ch),
                                  PROOF_SCHEMA, 6000)
        except Exception as e:  # noqa: BLE001
            raise HTTPException(400, S.friendly_error(e))
        for it in (r or {}).get("items") or []:
            w, rt = (it.get("wrong") or "").strip(), (it.get("right") or "").strip()
            where = it.get("where", "").strip("[] ")
            if w and rt and w != rt and where in by and w in by[where]:
                found.append({"where": where, "wrong": w, "right": rt, "why": it.get("why", "")})
    return {"items": found, "chunks": len(chunks)}


@router.post("/api/proofread/apply")
def proofread_apply(body: dict):
    kind, did = body.get("kind"), body.get("id")
    obj, _ = _proof_texts(kind, did)
    n = 0
    for it in body.get("items") or []:
        where, w, rt = it.get("where"), it.get("wrong", ""), it.get("right", "")
        if kind == "project" and where in obj["sections"] and w in obj["sections"][where]:
            S.HIST.add("project", did, f"sections:{where}", obj["sections"][where], "до вычитки")
            obj["sections"][where] = obj["sections"][where].replace(w, rt, 1)
            n += 1
        elif kind == "lab" and w in (obj.get("report") or ""):
            obj["report"] = obj["report"].replace(w, rt, 1)
            n += 1
    (S.save_project if kind == "project" else S.save_lab)(obj)
    return {"applied": n}



# ---------- раздел «Качество»: один прогон, одна карточка, исправления по кнопке ----------
def _q_project(p):
    items = tu.parse_plan(p.get("plan", ""))
    todo = tu.writable(items)
    alloc = tu.allocate_words(todo, S.safe_pages(p["pages"]) * S.CHARS_PER_PAGE)
    texts = [(i["heading"], p["sections"].get(i["heading"], "")) for i in todo]
    ctx = {"leftovers": S.leftovers(p, texts), "src_check": S.src_check_summary(p)}
    if items:
        try:
            data = S.render_work(p, items)
            issues, _, _ = S.docx_tools.check_docx(data, S.load_settings()["format"])
            ctx["format_err"] = [i["title"] for i in issues if i.get("sev") == "err"][:6]
            ctx["format_warn"] = [i["title"] for i in issues if i.get("sev") == "warn"][:4]
        except Exception as e:  # noqa: BLE001
            ctx["format_err"] = [f"Word не собрался: {e}"]
    ctx["checklist_fail"] = [c["text"] for c in p.get("checklist") or [] if c.get("status") == "fail"][:8]
    if p.get("files"):
        run = p.get("last_run") or {}
        ctx["code"] = ["Программа ни разу не запускалась в приложении"] if not run else (["Последний запуск закончился ошибкой"] if not run.get("ok") else [])
    probs = qcheck.project_checks(p, items, alloc, ctx)
    body = [(h, t) for h, t in texts if not re.search(r"ИСТОЧНИК|ЛИТЕРАТУР", h, re.I)]
    probs += plagiat.self_checks(body)
    probs += plagiat.analysis_checks(body)
    probs += grammar.check(body, lambda h: f"#/p/{p['id']}/text")
    cmap, cprobs = consistency.build(p, items)
    p["_cmap"] = cmap
    # запоминаем цель без смены «updated»: если её поменяют, следующая проверка скажет проверить задачи и заключение
    if cmap.get("goal") and (p.get("consistency_seen") or {}).get("goal") != cmap["goal"]:
        try:
            with S.storage.LOCK:
                cur = S.storage.read_json(S.ppath(p["id"]))
                cur["consistency_seen"] = {"goal": cmap["goal"], "at": time.time()}
                S.storage.write_json(S.ppath(p["id"]), cur)
        except Exception:  # noqa: BLE001
            pass
    return probs + cprobs


def _q_plagiat(p, target):
    R = p.get("plagiat") or {}
    if R.get("originality") is None:
        return [], {"checked": False, "target": target}
    orig = R["originality"]
    marks = sum(len(v) for v in (R.get("marks") or {}).values())
    cnt = R.get("counts") or plagiat.counts(R.get("classes") or plagiat.classify_marks(R.get("marks"), {
        i["heading"]: p["sections"].get(i["heading"], "") for i in tu.writable(tu.parse_plan(p.get("plan", "")))}))
    info = {"checked": True, "value": orig, "target": target, "marks": marks, "source": R.get("file", ""), "counts": cnt,
            "names": plagiat.CLASSES}
    out = []
    href = f"#/p/{p['id']}/check"
    legal = sum(cnt.get(k, 0) for k in ("quote", "term", "biblio", "boilerplate"))
    if orig < target:
        out.append(qcheck.P(qcheck.G_PLAG, "crit" if cnt.get("borrow") else "warn", f"Оригинальность {orig}% при требовании {target}%",
                            frag=f"Отмечено абзацев: {marks}, из них законных совпадений (цитаты, термины, библиография): {legal}",
                            fix={"kind": "plagiat"} if cnt.get("borrow") else None, href=href, cat="originality",
                            action=f"Переработает только вероятные заимствования ({cnt.get('borrow', 0)}), сохранив ссылки. Процент после этого не гарантирован: проверь отчёт заново."))
    if cnt.get("manual"):
        out.append(qcheck.P(qcheck.G_PLAG, "warn", f"Совпадения, которые нужно оценить самому: {cnt['manual']}", frag="цитаты без ссылки и короткие фрагменты",
                            href=href, cat="originality", status="needs_user", action="Добавь ссылку на источник или реши, нужна ли правка."))
    return out, info


def _q_coverage(kind, obj, pinfo, deep, stale):
    """2.3.4: что действительно проверено. Категория без проверки показывается как «не проверено», а не как «ошибок нет».
    checked: проверка прошла; partial: только часть правил или примерная оценка; stale: модельный разбор старше текста;
    not_checked: проверки не было; na: к этой работе не относится."""
    deep_st = ("stale" if stale else "checked") if deep or (obj.get("quality_run") or {}).get("deep_at") else "not_checked"
    has_code = bool(obj.get("files"))
    if kind == "project":
        cl = obj.get("checklist") or []
        cov = {"structure": "checked", "goals": "checked", "content": "checked", "sources": "checked", "figures": "checked",
               "formatting": "checked", "export": "checked",
               "assignment": ("checked" if all(c.get("status") in ("ok", "fail", "na") for c in cl) else "partial") if cl else "not_checked",
               "code": ("checked" if obj.get("last_run") else "not_checked") if has_code else "na",
               "logic": "partial" if deep_st == "not_checked" else deep_st,  # локально только связи цель-задачи-выводы
               "facts": deep_st, "methodology": deep_st,
               "originality": "checked" if (pinfo or {}).get("checked") else "partial",
               "grammar": "partial"}  # правила без словаря: орфография по словарю не проверяется  # без отчёта: только повторы и цитаты по тексту
    elif kind == "lab":
        cov = {k: "na" for k in qcheck.CATS}
        cov.update({"structure": "checked", "content": "checked", "formatting": "checked", "figures": "checked",
                    "code": "checked" if obj.get("last_run") else "not_checked", "facts": deep_st, "logic": deep_st, "grammar": "partial",
                    "assignment": "partial"})
    else:
        cov = {k: "na" for k in qcheck.CATS}
        cov.update({"structure": "checked", "content": "checked", "figures": "checked", "formatting": "checked"})
    return cov


def _q_lab_code_level(lab):
    """Уровень кода по курсу: первому курсу не нужны sealed, internal, Nullable, LangVersion."""
    lvl = S.code_level_for(lab) if hasattr(S, "code_level_for") else 0
    if lvl != 1:
        return []
    found = set()
    for f in lab.get("files") or []:
        c = f.get("content") or ""
        for w in ("sealed", "internal", "<Nullable>", "<LangVersion>", "record ", "init;"):
            if w in c:
                found.add(w.strip("<>; "))
    return [f"Для первого курса лишнее в коде: {', '.join(sorted(found))}"] if found else []


@router.get("/api/q/{kind}/{did}")
def quality_run(kind: str, did: str):
    """Все локальные проверки одним прогоном. Модельные (связи и взгляд преподавателя) приходят из кэша прогона."""
    qs = S.load_settings().get("quality") or {}
    if kind == "project":
        obj = S.load_project(did)
        probs = _q_project(obj)
        target = 85 if obj.get("work_type") == prompts.ARTICLE else int(qs.get("plagiat_target", 80) or 80)
        pl, pinfo = _q_plagiat(obj, target)
        probs += pl
    elif kind == "lab":
        obj = S.load_lab(did)
        kit = S.lab_kit(did)["items"]
        probs = qcheck.lab_checks(obj, {"kit": kit, "code_level": _q_lab_code_level(obj)})
        probs += grammar.check([("Отчёт", obj.get("report") or "")], lambda h: f"#/lab/{did}/report")
        pinfo = None
    elif kind == "deck":
        obj = S.load_deck(did)
        probs = qcheck.deck_checks(obj.get("slides") or [], obj.get("slides_title") is False)
        lay = (obj.get("quality_run") or {}).get("layout") or []
        probs += [qcheck.P(qcheck.G_TEACH, "warn", x["title"], x.get("where", "")) for x in lay]
        pinfo = None
    else:
        raise HTTPException(400, "Неизвестный тип")
    deep = (obj.get("quality_run") or {}).get("deep") or []
    stale = (obj.get("quality_run") or {}).get("deep_at", 0) < (obj.get("updated") or 0) - 5
    out = qcheck.summarize(probs + deep)
    out.update({"title": _title(kind, obj), "plagiat": pinfo, "deep_at": (obj.get("quality_run") or {}).get("deep_at", 0),
                "deep_stale": bool(deep) and stale, "settings": qs, "cat_names": qcheck.CATS, "sev_names": qcheck.SEV_NAMES,
                "map": obj.get("_cmap") if kind == "project" else None,
                "run_status": qcheck.run_status(obj) if kind in ("lab", "project") else None,
                "improve": (obj.get("quality_run") or {}).get("improve"),
                "coverage": _q_coverage(kind, obj, pinfo, deep, stale)})
    return out


DEEP_SCHEMA = {"type": "object", "additionalProperties": False, "properties": {"items": {"type": "array", "items": {
    "type": "object", "additionalProperties": False,
    "properties": {"group": {"type": "string", "enum": ["facts", "teacher"]}, "sev": {"type": "string", "enum": ["crit", "warn"]},
                   "severity": {"type": "string", "enum": ["critical", "high", "medium", "low", "info"]},
                   "category": {"type": "string", "enum": list(qcheck.CATS)},
                   "section": {"type": "string"}, "title": {"type": "string"}, "quote": {"type": "string"}, "why": {"type": "string"},
                   "fix": {"type": "string"}},
    "required": ["group", "sev", "severity", "category", "section", "title", "quote", "why", "fix"]}}}, "required": ["items"]}


@router.post("/api/q/{kind}/{did}/deep")
def quality_deep(kind: str, did: str):
    """Модельный проход: противоречия между разделами и с паспортом, факты (авторы, годы, версии), и
    финальное чтение глазами придирчивого преподавателя. Один запрос, ответ списком замечаний с цитатами."""
    if kind == "project":
        obj = S.load_project(did)
        items = tu.writable(tu.parse_plan(obj.get("plan", "")))
        parts = [f"### {i['heading']}\n{obj['sections'].get(i['heading'], '')[:9000]}" for i in items if (obj["sections"].get(i["heading"]) or "").strip()]
        what = f"{obj['work_type']} на тему «{obj['topic']}»"
        doc = ("project", did, _title("project", obj))
        heads = [i["heading"] for i in items]
    elif kind == "lab":
        obj = S.load_lab(did)
        code = S.prompts.files_block(obj.get("files") or [])[:30000]
        parts = [f"### Задание\n{(obj.get('task') or '')[:6000]}", f"### Код\n{code}", f"### Отчёт\n{(obj.get('report') or '')[:20000]}"]
        what = f"лабораторная работа «{S.lab_name(obj)}»"
        doc = ("lab", did, S.lab_name(obj))
        heads = ["Задание", "Код", "Отчёт"]
    else:
        raise HTTPException(400, "Для презентаций глубокая проверка не нужна")
    body = "\n\n".join(parts)[:150000]
    if not body.strip():
        raise HTTPException(400, "Проверять пока нечего")
    pb = prompts.passport_block(obj) if kind == "project" else ""
    prompt = (f"Проверь {what}.\n{pb}\n\nТекст:\n{body}\n\n"
              "Найди только настоящие проблемы, без придирок к стилю:\n"
              "group=facts: противоречия между разделами (разный стек, разные имена функций, разное число моделей или сущностей), "
              "противоречия с паспортом, выдуманные или сомнительные авторы, годы, версии библиотек, цифры без источника, "
              "ссылки [n] не по смыслу, ссылки на несуществующие таблицы, рисунки, приложения.\n"
              "group=teacher: что придирчивый преподаватель отметит при сдаче: неясная цель, выводы не следуют из работы, "
              "теория не связана с практикой, вода, жанр не тот, код не соответствует заданию.\n"
              "sev=crit, если с этим работу не примут; иначе warn. severity: critical (блокирует сдачу), high (существенно), medium, low. "
              "category: " + ", ".join(f"{k} ({v})" for k, v in qcheck.CATS.items()) + ". section: точное название раздела из списка: "
              + "; ".join(heads[:60]) + ". quote: короткая цитата из текста (до 15 слов), это доказательство. why: почему это проблема, "
              "одним предложением. fix: что именно поправить, одним предложением. Не выдумывай проблем: если не уверен, не пиши. "
              "Не ставь высокую тяжесть за стиль. Не больше 15 замечаний. Если всё хорошо, верни пустой список.\n\n"
              + askills.review_block("lab" if kind == "lab" else askills.kind_of(obj), {"has_code": bool(obj.get("files"))}, doc=did))
    llm = S.make_llm(doc=doc, task="review")
    try:
        r = llm.complete_json("Ты придирчивый преподаватель и научный руководитель. Отвечаешь строго JSON.", prompt, DEEP_SCHEMA, 6000) or {}
    except (ValueError, KeyError) as e:
        raise HTTPException(502, f"Проверка моделью не прошла: ответ не по формату ({e})")
    href = f"#/p/{did}/text" if kind == "project" else f"#/lab/{did}"
    deep = []
    for x in (r.get("items") or [])[:15]:
        sec = x.get("section", "")
        if sec not in heads:
            sec = next((h for h in heads if sec and sec.lower() in h.lower()), "")
        g = qcheck.G_FACTS if x.get("group") == "facts" else qcheck.G_TEACH
        deep.append(qcheck.P(g, x.get("sev", "warn"), x.get("title", "")[:200], sec, x.get("quote", ""),
                             fix={"kind": "remark", "section": sec, "remark": x.get("fix", "")} if sec and kind == "project" else None, href=href,
                             cat=x.get("category"), severity=x.get("severity"), why=x.get("why", "")[:300],
                             action=(f"{x.get('fix', '')} " + ("Модель исправит только этот раздел." if sec and kind == "project" else "")).strip()))
    obj = S.load_project(did) if kind == "project" else S.load_lab(did)
    obj.setdefault("quality_run", {})
    obj["quality_run"]["deep"] = deep
    obj["quality_run"]["deep_at"] = time.time() + 10
    (S.save_project if kind == "project" else S.save_lab)(obj)
    return {"items": deep}


@router.post("/api/q/{kind}/{did}/fix")
def quality_fix(kind: str, did: str, body: dict):
    """Исправление одной находки. Локальные правки сразу, правка по замечанию через модель (только нужный раздел).
    Всё, что меняет текст, сначала уходит в историю версий."""
    fx = body.get("fix") or {}
    k = fx.get("kind")
    prof = S.load_settings()["profile"]
    if kind == "lab":
        lab = S.load_lab(did)
        if k == "clean":
            t, n = preflight.clean(lab.get("report") or "", prof)
            if n:
                S.HIST.add("lab", did, "report", lab["report"], "до чистки текста")
                lab["report"] = t
            files, defense = __import__("labkit").defense_notes(lab.get("files") or [])
            lab["files"] = files
            S.save_lab(lab)
            return {"ok": True, "changed": n}
        if k == "code_level":
            n = 0
            for f in lab.get("files") or []:
                c = f.get("content") or ""
                new = re.sub(r"\b(?:sealed|internal)\s+(?=(?:static\s+)?(?:partial\s+)?(?:class|record|struct))", "", c)
                new = re.sub(r"\s*<(Nullable|LangVersion)>[^<]*</\1>", "", new)
                if new != c:
                    f["content"] = new
                    n += 1
            S.save_lab(lab)
            return {"ok": True, "changed": n}
        raise HTTPException(400, "Это исправляется на странице лабы")
    if kind != "project":
        raise HTTPException(400, "Это исправляется на странице работы")
    p = S.load_project(did)
    items = tu.parse_plan(p.get("plan", ""))
    todo = tu.writable(items)
    src_h = next((i["heading"] for i in items if i["kind"] == "sources"), None)
    if k == "clean":
        n = 0
        for i in todo:
            h = i["heading"]
            t = p["sections"].get(h, "") or ""
            new, c = preflight.clean(t, prof)
            if c:
                S.HIST.add("project", did, "sections:" + h, t, "до чистки текста")
                p["sections"][h] = new
                n += c
        S.save_project(p)
        return {"ok": True, "changed": n}
    if k == "access_dates" and src_h:
        t = p["sections"].get(src_h, "")
        S.HIST.add("project", did, "sections:" + src_h, t, "до обновления дат обращения")
        p["sections"][src_h] = qcheck.fix_access_dates(t)
        S.save_project(p)
        return {"ok": True, "changed": 1}
    if k in ("renumber", "drop_uncited") and src_h:
        texts = [(i["heading"], p["sections"].get(i["heading"], "")) for i in todo if i["heading"] != src_h]
        src = p["sections"].get(src_h, "")
        new_texts, new_src = (quality.renumber(texts, src) if k == "renumber" else qcheck.drop_uncited(texts, src))
        S.HIST.add("project", did, "sections:" + src_h, src, "до перенумерации источников")
        for h, t in new_texts:
            p["sections"][h] = t
        p["sections"][src_h] = new_src
        S.save_project(p)
        return {"ok": True, "changed": 1}
    if k == "remark":
        h = fx.get("section")
        t = p["sections"].get(h, "") if h else ""
        if not t.strip():
            raise HTTPException(400, "Раздел пуст")
        llm = S.make_llm(doc=("project", did, _title("project", p)), task="text")
        sb = prompts.skills_block(p, "fix", heading=h)
        prompt = (f"Раздел «{h}». Исправь в нём ровно это замечание: {fx.get('remark')}\n"
                  "Остальной текст не меняй: ни стиль, ни порядок абзацев, ни ссылки [n], ни заглушки [Рисунок N...]. "
                  "Не добавляй фактов, цифр и результатов, которых нет в работе: если для исправления нужны данные, поставь [нужны твои данные: ...]. "
                  + (sb + "\n" if sb else "") + "Верни раздел целиком, без пояснений.\n<<<\n" + t + "\n>>>")
        new = llm.complete(prompts.build_system(S.eco_p(p), include_plan=True), prompt, max(4000, int(len(t) / 2.2)))
        new = new.strip().strip("<>").strip()
        if len(new) < len(t) * 0.5:
            raise HTTPException(500, "Модель вернула слишком короткий текст, раздел не тронут")
        S.HIST.add("project", did, "sections:" + h, t, "до правки по замечанию «Качества»")
        p = S.load_project(did)
        p["sections"][h] = new
        qr = p.setdefault("quality_run", {})
        qr["deep"] = [x for x in qr.get("deep") or [] if not ((x.get("fix") or {}).get("remark") == fx.get("remark"))]
        S.save_project(p)
        return {"ok": True, "changed": 1, "section": h}
    raise HTTPException(400, "Это исправляется кнопкой на странице работы")


# ---------- 2.3.2: цикл адресного улучшения ----------
IMPROVE_MAX_ITER = 3
IMPROVE_MAX_REMARKS = 3   # сколько разделов модель правит за один запуск: дальше решает пользователь


@router.post("/api/q/{kind}/{did}/improve")
def quality_improve(kind: str, did: str, body: dict = None):
    """Проверка → исправление пакетом → перепроверка, до трёх итераций. Безопасные локальные правки делаются сами,
    правки моделью (по замечаниям проверки) только если попросили и не больше трёх разделов. Перед стартом точка восстановления.
    Остановка: нечего исправлять автоматически, итерация ничего не изменила или кончились итерации."""
    body = body or {}
    if kind != "project":
        raise HTTPException(400, "Цикл улучшения пока только для текстовых работ")
    with_model = bool(body.get("model"))
    S.versions_add("project", did, {"label": "перед циклом улучшения «Качества»", "auto": True})

    def run():
        q = quality_run("project", did)
        return [x for x in q["problems"]]
    start = run()
    log, cur, remarks_done = [], start, 0
    for it in range(1, IMPROVE_MAX_ITER + 1):
        todo = [x for x in cur if x.get("auto") and x["severity"] in ("critical", "high", "medium")]
        kinds = []
        for x in todo:
            k = (x.get("fix") or {}).get("kind")
            if k not in kinds:
                kinds.append(k)
        rem = []
        if with_model and remarks_done < IMPROVE_MAX_REMARKS:
            rem = [x for x in cur if (x.get("fix") or {}).get("kind") == "remark" and x["severity"] in ("critical", "high")]
            rem = rem[:IMPROVE_MAX_REMARKS - remarks_done]
        if not kinds and not rem:
            log.append({"iter": it, "applied": [], "note": "автоматически исправлять больше нечего"})
            break
        applied = []
        for k in kinds:
            try:
                r = quality_fix("project", did, {"fix": {"kind": k}})
                applied.append({"kind": k, "changed": r.get("changed", 0), "what": qcheck.FIX_ACTION.get(k, k)})
            except HTTPException as e:
                applied.append({"kind": k, "error": e.detail})
        for x in rem:
            try:
                quality_fix("project", did, {"fix": x["fix"]})
                remarks_done += 1
                applied.append({"kind": "remark", "section": x["where"], "what": x["title"][:120]})
            except HTTPException as e:
                applied.append({"kind": "remark", "section": x["where"], "error": e.detail})
        after = run()
        d = qcheck.diff(cur, after)
        log.append({"iter": it, "applied": applied, "fixed": len(d["fixed"]), "left": len(d["left"]), "new": len(d["new"]),
                    "new_titles": [x["title"][:100] for x in d["new"]][:5]})
        changed = any(a.get("changed") or a.get("kind") == "remark" and not a.get("error") for a in applied)
        cur = after
        if not changed or not d["fixed"]:
            break
    total = qcheck.diff(start, cur)
    res = {"before": len(start), "after": len(cur), "fixed": [x["title"][:120] for x in total["fixed"]][:30],
           "left": len(total["left"]), "new": [x["title"][:120] for x in total["new"]][:10],
           "need_user": sum(1 for x in cur if x.get("status") == "needs_user"),
           "blocking": sum(1 for x in cur if x["severity"] == "critical"), "log": log, "ts": time.time()}
    p = S.load_project(did)
    p.setdefault("quality_run", {})["improve"] = res
    S.save_project(p)
    return res


@router.post("/api/q/{kind}/{did}/report")
def quality_report_file(kind: str, did: str):
    """2.3.4: итоговый отчёт качества файлом Word в «Готовые работы/Отчёты о качестве»."""
    import qreport
    r = quality_run(kind, did)
    obj = S.load_project(did) if kind == "project" else S.load_lab(did) if kind == "lab" else S.load_deck(did)
    src = S.project_source_report(did) if kind == "project" else None
    name = _title(kind, obj)
    data = qreport.build(name, {"project": "Работа", "lab": "Лабораторная", "deck": "Презентация"}.get(kind, ""), r, src)
    folder = S.EXPORTS_DIR / "Отчёты о качестве"
    folder.mkdir(parents=True, exist_ok=True)
    f = S.keep_old(folder / f"Отчёт о качестве {tu.slugify(name, 70)}.docx")
    S.storage.atomic_write(f, data, keep_bak=False)
    return {"path": str(f), "name": f.name}


@router.get("/api/askills")
def askills_diag():
    """Диагностика Academic Skills: что загружено, ошибки формата, цепочки и журнал маршрутизации."""
    return askills.diagnostics()


@router.put("/api/askills/{name}")
def askills_toggle(name: str, body: dict):
    if name not in askills.load(force=True):
        raise HTTPException(404, "Навык не найден")
    return {"disabled": askills.set_enabled(name, bool(body.get("enabled")))}


@router.post("/api/askills/import")
async def askills_import(file: UploadFile = File(...)):
    data = await S.read_limited(file, "json")
    try:
        return askills.import_skill(file.filename, data)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.delete("/api/askills/{name}")
def askills_delete(name: str):
    try:
        askills.delete_user(name)
    except FileNotFoundError:
        raise HTTPException(404, "Своего навыка с таким именем нет")
    return {"ok": True}
