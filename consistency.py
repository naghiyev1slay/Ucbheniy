"""Карта сквозной согласованности работы (2.3.2): цель → задачи → разделы → выводы, тезисы → источники.
Без модели и без запросов: грубые основы слов (первые 6 букв) и пересечения множеств. Ничего не исправляет само:
расхождение показывает и ждёт решения пользователя, потому что исправление может потребовать новых данных."""
import re

import quality
import textutils as tu

STOP = set("""работы работа данной данного данных является являются рамках основе помощью который которая которые
также более менее этого этой этих между после перед через возможность возможности использование использования
следующие следующих основные основных различные различных необходимо необходимость""".split())
GOAL_RE = re.compile(r"[Цц]ел(?:ь|ью)\s+(?:данной\s+|настоящей\s+)?(?:курсовой\s+|выпускной\s+)?(?:работы|исследования|проекта|статьи)?\s*"
                     r"(?:является|—|-|:|заключается\s+в(?:\s+том,\s+чтобы)?|состоит\s+в)\s*(.+?)(?:\.\s|\.$|\n)", re.S)
TASKS_HEAD_RE = re.compile(r"(?:поставлены|решаются|решить|определены|сформулированы)?[^.\n]{0,60}?задачи\s*[:\-—]?\s*\n?", re.I)
ITEM_RE = re.compile(r"^\s*(?:\d+[.)]|[-–•*]|[а-я]\))\s*(.+)$", re.M)


def stems(text):
    words = re.findall(r"[а-яёa-z]{5,}", (text or "").lower().replace("ё", "е"))
    return {w[:6] for w in words if w not in STOP}


def overlap(a, b):
    """Доля основ a, найденных в b."""
    return len(a & b) / len(a) if a else 0.0


def goal_and_tasks(intro):
    """Цель одной строкой и список задач из введения. Пусто, если не нашлось: тогда это замечание, а не догадка."""
    t = intro or ""
    m = GOAL_RE.search(t)
    goal = re.sub(r"\s+", " ", m.group(1)).strip(" ;,") if m else ""
    tasks = []
    h = re.search(r"задач[иа]\s*(?:работы|исследования)?[^.\n:]{0,60}[:]\s*", t, re.I)
    if h:
        tail = t[h.end():h.end() + 2500]
        items = [x.strip(" ;.") for x in ITEM_RE.findall(tail)]
        if not items:  # в одну строку через точку с запятой
            line = re.split(r"\n\s*\n", tail)[0]
            items = [x.strip(" ;.") for x in re.split(r";\s*", line) if len(x.strip()) > 8]
        stop = next((i for i, x in enumerate(items) if re.match(r"(Объект|Предмет|Метод|Практическ|Структур|Работа состоит)", x)), None)
        tasks = [x for x in items[:stop] if 8 < len(x) < 300][:10]
    return goal, tasks


FIELD_RE = {
    "object": re.compile(r"[Оо]бъект(?:ом)?\s*(?:исследования|работы|изучения)?\s*(?:является|выступает|—|-|:)\s*(.+?)(?:\.\s|\.$|\n)", re.S),
    "subject": re.compile(r"[Пп]редмет(?:ом)?\s*(?:исследования|работы|изучения)?\s*(?:является|выступает|—|-|:)\s*(.+?)(?:\.\s|\.$|\n)", re.S),
    "hypothesis": re.compile(r"[Гг]ипотез[аы]\s*(?:исследования|работы)?\s*(?:состоит\s+в\s+том,?\s*что|заключается\s+в\s+том,?\s*что|—|-|:)\s*(.+?)(?:\.\s|\.$|\n)", re.S),
    "methods": re.compile(r"[Мм]етод(?:ы|ами)?\s*(?:исследования|работы)?\s*(?:—|-|:|являются|включают|использованы|применялись)\s*(.+?)(?:\.\s|\.$|\n)", re.S),
}
METHOD_WORDS = re.compile(r"анализ|синтез|сравнени|моделировани|эксперимент|наблюдени|анкетирован|опрос|тестировани|"
                          r"проектировани|классификац|обобщени|статистическ|математическ|абстрагирован|индукц|дедукц|измерени|расч[её]т", re.I)


def intro_fields(intro):
    """Объект, предмет, гипотеза и методы из введения. Нет во введении: пустая строка, не догадка."""
    out = {}
    for k, rx in FIELD_RE.items():
        m = rx.search(intro or "")
        out[k] = re.sub(r"\s+", " ", m.group(1)).strip(" ;,") if m else ""
    out["method_list"] = sorted({m.group(0).lower()[:8] for m in METHOD_WORDS.finditer(out["methods"])})
    return out


RESULT_RE = re.compile(r"[^.!?\n]*\b(?:в результате|получен[аоы]?|разработан[аоы]?|создан[аоы]?|спроектирован[аоы]?|реализован[аоы]?|"
                       r"выявлен[аоы]?|установлен[аоы]?|определен[аоы]?|рассчитан[аоы]?|построен[аоы]?|проведен[аоы]?|показал[аио]?|"
                       r"позволил[аио]?|сократил[аио]?|увеличил[аио]?|снизил[аио]?|протестирован[аоы]?)\b[^.!?\n]*[.!?]?", re.I)
NUM_RE = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)?\s?(?:%|процент\w*|раз\w*|мс|с\b|мин|руб\w*|шт\w*|записей|строк|абонент\w*)?")


def results(concl, body_text):
    """Результаты из заключения и числа в них, которых нет в разделах (заключение не должно приносить новых цифр)."""
    res = [re.sub(r"\s+", " ", m.group(0)).strip() for m in RESULT_RE.finditer(concl or "")]
    body_nums = {re.sub(r"\s", "", n.group(0)).replace(",", ".").rstrip("%") for n in NUM_RE.finditer(body_text or "")}
    unsupported = []
    for r in res:
        for n in NUM_RE.finditer(r):
            v = re.sub(r"\s", "", n.group(0)).replace(",", ".")
            core = re.match(r"\d+(?:\.\d+)?", v).group(0)
            if len(core) >= 2 and core not in {re.match(r"\d+(?:\.\d+)?", b).group(0) for b in body_nums if re.match(r"\d", b)}:
                unsupported.append((core, r))
    return res[:12], unsupported[:6]


def citations(texts):
    """{номер источника: [разделы, где на него ссылаются]}"""
    out = {}
    for h, t in texts:
        for m in quality.REF_RE.finditer(t or ""):
            for n in quality._nums(m.group(1)):
                out.setdefault(n, [])
                if h not in out[n]:
                    out[n].append(h)
    return out


def build(p, items=None):
    """Карта и замечания. items: план, уже разобранный сервером."""
    items = items or tu.parse_plan(p.get("plan", ""))
    sec = p.get("sections") or {}
    intro_h = next((i["heading"] for i in items if i["kind"] == "intro"), None)
    concl_h = next((i["heading"] for i in items if i["kind"] == "conclusion"), None)
    src_h = next((i["heading"] for i in items if i["kind"] == "sources"), None)
    body = [i for i in tu.writable(items) if i["kind"] not in ("intro", "conclusion", "sources", "keywords", "abstract", "abstract_en", "defs", "appendix")]
    goal, tasks = goal_and_tasks(sec.get(intro_h, "") if intro_h else "")
    concl = sec.get(concl_h, "") if concl_h else ""
    cs = stems(concl)
    rows = []
    for t in tasks:
        ts = stems(t)
        best, score = "", 0.0
        for i in body:
            sc = max(overlap(ts, stems(i["heading"])) * 1.2, overlap(ts, stems((sec.get(i["heading"]) or "")[:2500])))
            if sc > score:
                best, score = i["heading"], sc
        rows.append({"task": t, "section": best if score >= 0.34 else "", "score": round(min(score, 1.0), 2),
                     "in_conclusion": overlap(ts, cs) >= 0.3 if concl.strip() else None})
    texts = [(i["heading"], sec.get(i["heading"], "") or "") for i in tu.writable(items) if i["heading"] != src_h]
    cites = citations(texts)
    entries = quality.source_lines(sec.get(src_h, "") if src_h else "")
    srcs = [{"n": n, "entry": e[:120], "used_in": cites.get(n, [])} for n, e in sorted(entries.items())]
    fields = intro_fields(sec.get(intro_h, "") if intro_h else "")
    body_text = " ".join((sec.get(i["heading"]) or "") for i in body).lower()
    fields["methods_unused"] = [w for w in fields["method_list"] if w not in body_text]
    res, unsup = results(concl, body_text)
    fields["results"], fields["results_unsupported"] = res, [{"number": n, "sentence": r} for n, r in unsup]
    fields["hypothesis_in_conclusion"] = (bool(re.search(r"гипотез|подтверд|опроверг", concl, re.I)) if fields["hypothesis"] and concl.strip() else None)
    m = {"goal": goal, "tasks": rows, **{k: fields[k] for k in ("object", "subject", "hypothesis", "methods", "methods_unused", "hypothesis_in_conclusion", "results", "results_unsupported")}, "goal_in_conclusion": (overlap(stems(goal), cs) >= 0.3) if goal and concl.strip() else None,
         "sources": srcs, "intro": intro_h or "", "conclusion": concl_h or "",
         "ready": bool(intro_h and (sec.get(intro_h) or "").strip())}
    return m, findings(m, p)


def findings(m, p):
    """Пропуски и разрывы связей. Статус needs_user: чинить вслепую нельзя."""
    import qcheck
    out = []
    href = f"#/p/{p.get('id', '')}/text"
    if not m["ready"]:
        return out
    if not m["goal"]:
        out.append(qcheck.P(qcheck.G_TEACH, "warn", "Во введении не найдена цель работы в явном виде", m["intro"], cat="goals",
                            action="Добавь во введение фразу «Цель работы: ...» одним предложением.", status="needs_user", href=href))
    if not m["tasks"]:
        out.append(qcheck.P(qcheck.G_TEACH, "warn", "Во введении не найден список задач", m["intro"], cat="goals",
                            action="Перечисли во введении 3-6 задач списком: каждая решается в своём разделе.", status="needs_user", href=href))
    for r in m["tasks"]:
        if not r["section"]:
            out.append(qcheck.P(qcheck.G_TEACH, "crit", "Задача из введения не решается ни в одном разделе", m["intro"], r["task"], cat="goals",
                                severity="high", action="Добавь раздел или фрагмент, который решает эту задачу, либо убери задачу из введения.",
                                status="needs_user", href=href))
        if r["in_conclusion"] is False:
            out.append(qcheck.P(qcheck.G_TEACH, "warn", "Результат задачи не отражён в заключении", m["conclusion"], r["task"], cat="goals",
                                action="Добавь в заключение вывод по этой задаче: что получено и где это показано.", status="needs_user", href=href))
    wt = (p.get("work_type") or "").lower()
    research = ("курсовая работа" in wt or "выпускн" in wt or "диплом" in wt or "вкр" in wt or "магистер" in wt)
    if research and not m.get("object"):
        out.append(qcheck.P(qcheck.G_TEACH, "warn", "Во введении не указан объект исследования", m["intro"], cat="goals", severity="medium",
                            action="Добавь фразу «Объект исследования: ...»: что изучается в целом.", status="needs_user", href=href))
    if research and not m.get("subject"):
        out.append(qcheck.P(qcheck.G_TEACH, "warn", "Во введении не указан предмет исследования", m["intro"], cat="goals", severity="medium",
                            action="Добавь фразу «Предмет исследования: ...»: какая сторона объекта изучается.", status="needs_user", href=href))
    for w in m.get("methods_unused") or []:
        out.append(qcheck.P(qcheck.G_TEACH, "warn", "Метод заявлен во введении, но в разделах не применяется", m["intro"], w, cat="methodology",
                            severity="medium", action="Покажи этот метод в разделах или убери его из списка методов.", status="needs_user", href=href))
    if m.get("hypothesis_in_conclusion") is False:
        out.append(qcheck.P(qcheck.G_TEACH, "warn", "Гипотеза есть во введении, но в заключении не сказано, подтвердилась ли она", m["conclusion"],
                            m["hypothesis"], cat="goals", action="Напиши в заключении, подтвердилась гипотеза или нет и на каких данных.",
                            status="needs_user", href=href))
    if m.get("conclusion") and len(((p.get("sections") or {}).get(m["conclusion"]) or "").strip()) > 200 and not m.get("results"):
        out.append(qcheck.P(qcheck.G_TEACH, "warn", "В заключении нет конкретных результатов", m["conclusion"], cat="goals", severity="medium",
                            action="Перечисли, что получено по каждой задаче: что разработано, что установлено, какие цифры получены в разделах."))
    for u in m.get("results_unsupported") or []:
        out.append(qcheck.P(qcheck.G_FACTS, "warn", f"Число {u['number']} в заключении не встречается в разделах", m["conclusion"], u["sentence"],
                            cat="facts", severity="high", why="Заключение подводит итог разделам. Новая цифра в нём выглядит выдуманной.",
                            action="Покажи, откуда число (таблица, расчёт, запуск программы), или убери его.", status="needs_user"))
    prev = (p.get("consistency_seen") or {}).get("goal")
    if prev and m["goal"] and stems(prev) != stems(m["goal"]):
        out.append(qcheck.P(qcheck.G_TEACH, "warn", "Цель работы изменилась после прошлой проверки", m["intro"], m["goal"], cat="goals",
                            severity="high", action="Проверь, что задачи, выводы и заключение соответствуют новой цели.", status="needs_user", href=href))
    if m["goal_in_conclusion"] is False:
        out.append(qcheck.P(qcheck.G_TEACH, "warn", "В заключении не сказано, достигнута ли цель", m["conclusion"], m["goal"], cat="goals",
                            action="Закончи заключение фразой о том, как выполнение задач привело к цели.", status="needs_user", href=href))
    return out
