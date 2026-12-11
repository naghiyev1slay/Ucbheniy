"""Раздел «Качество»: все локальные проверки одним прогоном, без запросов к API.
Каждая находка: группа, тяжесть, что не так, где, кусок текста и, если можно, способ исправить.
Группы: «Чистка текста», «Сверка фактов и связей», «Антиплагиат», «Взгляд преподавателя»."""
import datetime as _dt
import hashlib
import re
from collections import Counter

import preflight
import quality
import textutils as tu

G_CLEAN, G_FACTS, G_PLAG, G_TEACH = "clean", "facts", "plagiat", "teacher"
GROUPS = {G_CLEAN: "Чистка текста", G_FACTS: "Сверка фактов и связей", G_PLAG: "Антиплагиат", G_TEACH: "Взгляд преподавателя"}

# стоп-обороты с лимитом на раздел: по одному разу можно, дальше это уже манера
STOP_PHRASES = [("а не", 2), ("сводится к", 1), ("обратная сторона", 1), ("с одной стороны", 1), ("играет важную роль", 0),
                ("в современном мире", 0), ("на сегодняшний день", 0), ("стоит отметить", 0), ("важно отметить", 0),
                ("является неотъемлемой", 0), ("широкий спектр", 0)]
STOP_WORDS = set("""и в во не на что с со как а но к ко по из у за от до для о об при это его ее её их же ли бы то так
также или либо если чтобы который которая которые которых которой этот эта эти этого этой этих все всё всех она он оно
они мы вы я ты был была были было быть есть будет может могут можно нужно только уже еще ещё даже очень более менее""".split())
APPX_RE = re.compile(r"\bприложени[еиюяй]\w*\s+([А-ЯA-Z])\b")
ACCESS_RE = re.compile(r"(дата обращения\s*:?\s*)(\d{1,2})\.(\d{1,2})\.(\d{4})", re.I)
CODE_BLOCK_RE = re.compile(r"```[^\n]*\n([\s\S]*?)```")


# 2.3.2: единый формат замечания. Старые поля (group, sev, title, where, frag, fix, href) остались для совместимости
CATS = {"assignment": "Соответствие заданию", "structure": "Структура", "goals": "Цель и задачи", "content": "Содержательность",
        "logic": "Логика", "methodology": "Методология", "sources": "Источники", "facts": "Фактическая точность",
        "figures": "Таблицы и рисунки", "code": "Код и вычисления", "formatting": "Оформление", "export": "Экспорт",
        "originality": "Оригинальность", "grammar": "Грамотность"}
SEVERITIES = ("critical", "high", "medium", "low", "info")
SEV_NAMES = {"critical": "блокирует сдачу", "high": "существенно", "medium": "желательно", "low": "мелочь", "info": "к сведению"}
# почему это важно: короткое объяснение по категории, если у находки нет своего
CAT_WHY = {"assignment": "Преподаватель проверяет работу по заданию и методичке: пропущенный пункт видно сразу.",
           "structure": "Без этого раздела или с обрывом работа выглядит недоделанной, её не примут.",
           "goals": "Задачи из введения должны решаться в разделах и отражаться в выводах, иначе цель не достигнута.",
           "content": "Служебные метки, заглушки и повторы выдают черновик и снижают оценку.",
           "logic": "Противоречия и выводы без опоры первыми бросаются в глаза при чтении.",
           "methodology": "Методы должны соответствовать задачам и давать заявленные результаты.",
           "sources": "Ссылки и список литературы проверяют формально: номера, порядок, связь с текстом.",
           "facts": "Неподтверждённые цифры, авторы и результаты легко проверить, и это подрывает доверие ко всей работе.",
           "figures": "Рисунки и таблицы нумеруются по порядку и упоминаются в тексте до появления.",
           "code": "Результаты программы должны воспроизводиться: запуск подтверждает, что код работает.",
           "formatting": "Оформление проверяют по методичке и ГОСТ ещё до чтения текста.",
           "export": "Файл должен открываться без ошибок, со стилями, таблицами и рисунками.",
           "grammar": "Опечатки и ошибки в пунктуации преподаватель видит с первой страницы, они снижают оценку за оформление.",
           "originality": "Процент совпадений не равен плагиату: цитаты, термины и библиография законно совпадают. Решает человек по правилам вуза."}
# что сделает кнопка «Исправить»
FIX_ACTION = {"clean": "Удалит служебные метки и подставит данные профиля в заглушки. Смысл текста не меняется.",
              "renumber": "Перенумерует источники по порядку первого упоминания и поправит все ссылки [n].",
              "access_dates": "Поставит сегодняшнюю дату обращения во всех записях с устаревшей датой.",
              "drop_uncited": "Удалит из списка источники без ссылок и перенумерует остальные. Сначала спросит.",
              "write": "Откроет раздел, чтобы дописать его моделью.",
              "need": "Откроет форму «Нужно от тебя»: без твоих данных раздел не пишется.",
              "remark": "Модель исправит только этот раздел по замечанию, остальное не тронет. Старая версия сохранится.",
              "plagiat": "Переработает только абзацы с вероятным заимствованием, сохранив ссылки на авторов.",
              "figures": "Откроет схемы, которые ещё не нарисованы.",
              "code_level": "Уберёт из кода конструкции не по уровню курса."}
AUTO_KINDS = {"clean", "renumber", "access_dates"}       # безопасно без подтверждения
USER_KINDS = {"need", "drop_uncited"}                    # требуют решения пользователя
_CAT_RX = [(r"Раздел (оборван|короткий|не написан)|ждёт твоих данных|приложени", "structure"),
           (r"Оригинальность", "originality"),
           (r"методичк", "assignment"),
           (r"[Зз]адач|[Цц]ель ", "goals"),
           (r"Оформление|рамк|штамп|Word не собрался", "formatting"),
           (r"Источник|источник|литератур|ссылк|дат[аы] обращения|\[\d", "sources"),
           (r"[Рр]исун|[Тт]аблиц|схем", "figures"),
           (r"[Кк]од|[Лл]истинг|запуск|[Пп]рограмм", "code"),
           (r"метк|заглушк|служебн|обрыв|повторяется|[Оо]борот", "content")]
_BLOCKING = re.compile(r"не написан|Нет списка литературы|не собрался|выдуман|оборван|Не выполнено по методичке|ни разу не запускалась")
_GROUP_CAT = {G_CLEAN: "content", G_FACTS: "facts", G_PLAG: "originality", G_TEACH: "logic"}


def _cat(group, title):
    for rx, c in _CAT_RX:
        if re.search(rx, title or ""):
            return c
    return _GROUP_CAT.get(group, "content")


def _severity(sev, title):
    if sev == "crit":
        return "critical" if _BLOCKING.search(title or "") else "high"
    return {"warn": "medium", "info": "low"}.get(sev, "medium")


def P(group, sev, title, where="", frag="", fix=None, href="", cat=None, severity=None, why="", action="", status=None):
    cat = cat if cat in CATS else _cat(group, title)
    severity = severity if severity in SEVERITIES else _severity(sev, title)
    kind = (fix or {}).get("kind")
    sid = hashlib.md5(f"{cat}|{re.sub(chr(92) + 'd+', '#', title or '')}|{where}".encode("utf-8"), usedforsecurity=False).hexdigest()[:10]
    return {"id": sid, "group": group, "sev": "crit" if severity in ("critical", "high") else ("info" if severity in ("low", "info") else "warn"),
            "severity": severity, "category": cat, "title": title, "where": where, "frag": (frag or "")[:160], "evidence": (frag or "")[:160],
            "why": why or CAT_WHY.get(cat, ""), "action": action or FIX_ACTION.get(kind, ""), "auto": kind in AUTO_KINDS,
            "fix": fix, "href": href, "status": status or ("needs_user" if kind in USER_KINDS else "open")}


def section_statuses(p, items, alloc, skipped=()):
    """Те же пять статусов, что видит пользователь в списке разделов."""
    need = {f.get("section") for f in (p.get("passport") or {}).get("need") or [] if not str(f.get("value") or "").strip()}
    out = {}
    for it in tu.writable(items):
        h, t = it["heading"], p["sections"].get(it["heading"], "") or ""
        if not t.strip():
            out[h] = "skip" if h in skipped else ("wait" if h in need else "empty")
        elif "⟦раздел не дописан⟧" in t or "[[ОБРЕЗАНО" in t:
            out[h] = "cut"
        elif "[нужны твои данные" in t.lower() or h in need:
            out[h] = "wait"
        elif it["kind"] not in ("sources", "keywords", "defs", "appendix") and not tu.ends_complete(t):
            out[h] = "cut"
        elif (alloc.get(h) or 0) >= 100 and len(t.split()) < alloc[h] * 0.7:
            out[h] = "short"
        else:
            out[h] = "ready"
    return out


def repeats(text, where=""):
    """Слова чаще ~1% текста и стоп-обороты сверх лимита на раздел."""
    out = []
    words = [w.lower() for w in re.findall(r"[А-Яа-яЁё]{4,}", text or "")]
    if len(words) >= 400:
        c = Counter(w for w in words if w not in STOP_WORDS)
        lim = max(8, int(len(words) * 0.01))
        hot = [(w, n) for w, n in c.most_common(6) if n > lim]
        if hot:
            out.append(P(G_CLEAN, "warn", "Слово повторяется слишком часто: " + ", ".join(f"«{w}» {n} раз" for w, n in hot[:4]), where))
    low = (text or "").lower()
    for ph, lim in STOP_PHRASES:
        n = len(re.findall(r"(?<![а-яё])" + re.escape(ph) + r"(?![а-яё])", low))
        if n > lim:
            out.append(P(G_CLEAN, "warn", f"Оборот «{ph}» встречается {n} раз" + (f" при лимите {lim}" if lim else ""), where))
    return out


def project_checks(p, items, alloc, ctx=None):
    """Локальный прогон по работе. ctx: что знает сервер (src_check, факты, docx-проверка, штамп)."""
    ctx = ctx or {}
    out = []
    todo = tu.writable(items)
    src_h = next((i["heading"] for i in items if i["kind"] == "sources"), None)
    texts = [(i["heading"], p["sections"].get(i["heading"], "") or "") for i in todo]
    body = [(h, t) for h, t in texts if h != src_h]
    href = f"#/p/{p['id']}/text"
    # 1. статусы разделов
    st = section_statuses(p, items, alloc, ctx.get("skipped", ()))
    for h, s in st.items():
        if s == "cut":
            out.append(P(G_CLEAN, "crit", "Раздел оборван", h, fix={"kind": "write", "section": h}, href=href))
        elif s == "short":
            out.append(P(G_CLEAN, "crit", f"Раздел короткий: {len((p['sections'].get(h) or '').split())} из {alloc.get(h)} слов", h,
                         fix={"kind": "write", "section": h}, href=href))
        elif s == "empty":
            out.append(P(G_CLEAN, "crit", "Раздел не написан", h, fix={"kind": "write", "section": h}, href=href))
        elif s == "wait":
            out.append(P(G_CLEAN, "warn", "Раздел ждёт твоих данных", h, fix={"kind": "need"}, href=href))
    # 2. служебные метки, заглушки, обрывки
    clean_fix = False
    for h, t in texts:
        if not t.strip():
            continue
        for f in preflight.check_text(h, t, skip_markup=h == src_h):
            fixable = f["kind"] in ("service",) or "метк" in f["what"] or "служебн" in f["what"]
            clean_fix = clean_fix or fixable
            out.append(P(G_CLEAN, "crit" if f["sev"] == "err" else "warn", f["what"][:1].upper() + f["what"][1:], h, f.get("frag"),
                         fix={"kind": "clean"} if fixable else None, href=href))
        if h != src_h:
            out += repeats(t, h)
        # код в основном тексте длиннее 15 строк: полный листинг в приложение
        for m in CODE_BLOCK_RE.finditer(t):
            n = len([x for x in m.group(1).split("\n") if x.strip()])
            if n > 15 and not re.search(r"приложени", h, re.I):
                out.append(P(G_TEACH, "warn", f"Фрагмент кода {n} строк в основном тексте: оставь до 15, полный код в приложение А", h))
    # 3. ссылки на источники, рисунки, таблицы, приложения
    src_text = p["sections"].get(src_h, "") if src_h else ""
    refs = quality.check_refs(body, src_text)
    for msg in refs["problems"]:
        fix = {"kind": "renumber"} if "по порядку" in msg and refs.get("can_renumber") else (
            {"kind": "drop_uncited"} if "нет ни одной ссылки в тексте" in msg and p.get("work_type") == "Научная статья" else None)
        out.append(P(G_FACTS, "crit", msg, src_h or "", fix=fix, href=href))
    n_src = refs["entries"]
    if src_h and p.get("work_type", "").lower().startswith(("курсов", "выпускн")) and 0 < n_src < 15:
        out.append(P(G_FACTS, "crit", f"Источников {n_src}, а для курсовой по ГОСТ Р 7.0.100-2018 нужно 15-25", src_h, href=href))
    if src_h and not n_src:
        out.append(P(G_FACTS, "crit", "Нет списка литературы: без него работа не получает статус «готова»", src_h,
                     fix={"kind": "write", "section": src_h}, href=href))
    for msg in quality.check_numbering(body):
        out.append(P(G_FACTS, "crit", msg, href=href))
    for msg in ctx.get("leftovers") or []:
        out.append(P(G_FACTS, "warn", msg, fix={"kind": "figures"} if "схем" in msg else None, href=href))
    have_appx = {}
    for it in items:
        m = re.search(r"приложени\w*\s+([А-ЯA-Z])\b", it["heading"], re.I)
        if m:
            letter = m.group(1).upper()
            t = p["sections"].get(it["heading"], "") or ""
            listing = bool(p.get("files")) and re.search(r"листинг|код|программ", it["heading"], re.I)
            have_appx[letter] = bool(t.strip()) or bool(listing)
    for h, t in body:
        for m in APPX_RE.finditer(t):
            L = m.group(1).upper()
            if not have_appx.get(L):
                why = "в плане его нет" if L not in have_appx else "оно пустое или пропущено"
                out.append(P(G_FACTS, "crit", f"Текст ссылается на приложение {L}, но {why}", h, preflight._ctx(t, m), href=href))
                break
    # 4. даты обращения: ставятся текущие
    today = _dt.date.today()
    old = 0
    for m in ACCESS_RE.finditer(src_text):
        try:
            d = _dt.date(int(m.group(4)), int(m.group(3)), int(m.group(2)))
        except ValueError:
            continue
        if (today - d).days > 180 or d > today:
            old += 1
    if old:
        out.append(P(G_FACTS, "warn", f"Устаревшие даты обращения к источникам: {old}", src_h or "", fix={"kind": "access_dates"}, href=href))
    sc = ctx.get("src_check")
    if sc:
        for n in sc.get("missing", [])[:8]:
            out.append(P(G_FACTS, "crit", f"Источник {n} не найден ни в одном каталоге: возможно, выдуман", src_h or "", href=href, cat="sources",
                         why="Каталоги Crossref, OpenAlex, Google Книги и Open Library не знают такой записи. Проверены метаданные, а не содержание.",
                         action="Найди источник вручную или замени его реальным.", status="needs_user"))
        for n, note in sc.get("partial", [])[:6]:
            out.append(P(G_FACTS, "warn", f"Источник {n}: {note}", src_h or "", href=href, cat="sources"))
        for n, cf in sc.get("conflicts", [])[:6]:
            diff_ = "; ".join(f"{c['field']}: в записи «{c['entry']}», в каталоге «{c['catalog']}»" for c in cf)
            out.append(P(G_FACTS, "crit", f"Источник {n}: расхождение с каталогом", src_h or "", diff_, href=href, cat="sources", severity="high",
                         why="Метаданные записи и каталога не совпадают. Какой вариант верный, решает человек: программа не выбирает молча.",
                         action="Открой первоисточник и исправь запись вручную.", status="needs_user"))
        if sc.get("unavailable"):
            out.append(P(G_FACTS, "info", f"Не проверено источников: {sc['unavailable']} (каталоги не ответили)", src_h or "", href=href,
                         cat="sources", severity="info", why="Без связи с каталогами существование источника не подтверждено и не опровергнуто.",
                         action="Повтори сверку позже на странице «Источники»."))
    # 5. паспорт: имена из паспорта, которых нет в тексте, и стек, который спорит сам с собой
    ps = p.get("passport") or {}
    if ps.get("stack"):
        full = " ".join(t for _, t in body).lower()
        rivals = [("flask", "django"), ("flask", "fastapi"), ("postgresql", "mysql"), ("postgresql", "sqlite"), ("react", "vue"),
                  ("uvicorn", "gunicorn")]
        stack = ps["stack"].lower()
        for a, b in rivals:
            if a in full and b in full and not (a in stack and b in stack):
                keep = a if a in stack else b if b in stack else ""
                out.append(P(G_FACTS, "crit", f"В тексте упоминаются и {a}, и {b}" + (f", а в паспорте только {keep}" if keep else ""), href=href))
    # 6. взгляд преподавателя без модели: оформление, методичка, рамка, код
    for msg in ctx.get("format_err") or []:
        out.append(P(G_TEACH, "crit", "Оформление: " + msg, href=f"#/p/{p['id']}/export"))
    for msg in ctx.get("format_warn") or []:
        out.append(P(G_TEACH, "warn", "Оформление: " + msg, href=f"#/p/{p['id']}/export"))
    for msg in ctx.get("checklist_fail") or []:
        out.append(P(G_TEACH, "crit", "Не выполнено по методичке: " + msg, href=f"#/p/{p['id']}/check"))
    for msg in ctx.get("stamp") or []:
        out.append(P(G_TEACH, "crit", msg, href=f"#/p/{p['id']}/export"))
    for msg in ctx.get("code") or []:
        out.append(P(G_TEACH, "warn", msg, href=f"#/p/{p['id']}/code"))
    if clean_fix:
        pass
    return out


def lab_checks(lab, ctx=None):
    ctx = ctx or {}
    out = []
    href = f"#/lab/{lab['id']}"
    for i in ctx.get("kit") or []:
        if not i["ok"]:
            out.append(P(G_FACTS, "crit", f"В комплекте нет: {i['item']}", "", i["why"], href=href))
    rep = lab.get("report") or ""
    if rep.strip():
        for f in preflight.check_text("Отчёт", rep, skip_markup=True):
            fixable = f["kind"] == "service" or "метк" in f["what"] or "служебн" in f["what"]
            out.append(P(G_CLEAN, "crit" if f["sev"] == "err" else "warn", f["what"][:1].upper() + f["what"][1:], "Отчёт", f.get("frag"),
                         fix={"kind": "clean"} if fixable else None, href=href + "/report"))
        out += repeats(rep, "Отчёт")
    run = lab.get("last_run") or {}
    if lab.get("files") and run and not run.get("ok"):
        out.append(P(G_TEACH, "crit", "Последний запуск закончился ошибкой", href=href + "/code"))
    # 2.3.2: вывод программы в отчёте должен быть из настоящего запуска
    shown = report_output_lines(rep)
    if shown and lab.get("files"):
        if not run:
            out.append(P(G_FACTS, "crit", "Вывод программы в отчёте не подтверждён запуском", "Отчёт", shown[0], href=href + "/code", cat="code",
                         severity="high", why="Программа в приложении ни разу не запускалась, значит вывод в отчёте написан, а не получен.",
                         action="Запусти программу на странице кода и обнови отчёт по реальному выводу."))
        elif run.get("ok"):
            got = (run.get("stdout") or "").lower()
            miss = [x for x in shown if x.lower() not in got]
            if len(miss) > len(shown) / 2:
                out.append(P(G_FACTS, "warn", "Вывод в отчёте отличается от последнего запуска", "Отчёт", miss[0], href=href + "/report", cat="code",
                             why="Строки вывода в отчёте не находятся в выводе последнего запуска.",
                             action="Сверь раздел «Результаты» с выводом запуска и поправь отчёт."))
    for msg in ctx.get("code_level") or []:
        out.append(P(G_TEACH, "warn", msg, fix={"kind": "code_level"}, href=href + "/code"))
    return out


def report_output_lines(rep):
    """Строки «вывода программы» из отчёта: блоки ``` после слов «вывод», «результат», «консоль». Код отсекается."""
    out = []
    for m in re.finditer(r"(?:вывод|результат\w*|консол\w*)[^\n]{0,80}\n+```[^\n]*\n([\s\S]*?)```", rep or "", re.I):
        for ln in m.group(1).split("\n"):
            x = ln.strip()
            if len(x) > 3 and not re.search(r"[;{}]\s*$|^\s*(def|class|import|using|public|private|static|#include|for|while|if)\b", x):
                out.append(x[:120])
    return out[:20]


def run_status(obj):
    """Чем подтверждена работоспособность кода: запуском, только статикой или ничем."""
    run = obj.get("last_run") or {}
    if not obj.get("files"):
        return {"state": "none", "text": "кода нет"}
    if run.get("ok"):
        return {"state": "run", "text": "работоспособность подтверждена запуском в приложении", "ts": run.get("ts", 0)}
    if run:
        return {"state": "failed", "text": "последний запуск закончился ошибкой", "ts": run.get("ts", 0)}
    return {"state": "static", "text": "запуска не было: о работоспособности можно судить только по коду"}


def deck_checks(slides, no_title=False):
    out = []
    titles = " | ".join((s.get("title") or "").lower() for s in slides or [])
    if slides and not re.search(r"вывод|заключени|итог", titles):
        out.append(P(G_TEACH, "warn", "Нет слайда «Выводы» с двумя-тремя тезисами"))
    if slides and not re.search(r"вопрос|цель|задач|проблем|актуальн", titles):
        out.append(P(G_TEACH, "warn", "Нет слайда с вопросом доклада или целью"))
    for i, s in enumerate(slides or [], 1):
        if len((s.get("title") or "").split()) > 8 and s.get("type") not in ("title", "end"):
            out.append(P(G_TEACH, "warn", "Заголовок слайда длиннее восьми слов", f"слайд {i}", s.get("title", "")))
    for f in preflight.check_slides(slides, no_title):
        out.append(P(G_CLEAN, "crit" if f["sev"] == "err" else "warn", f["what"][:1].upper() + f["what"][1:], f.get("where", ""), f.get("frag")))
    return out


# ---------- исправления без модели ----------
def fix_access_dates(src_text):
    today = _dt.date.today().strftime("%d.%m.%Y")
    return ACCESS_RE.sub(lambda m: m.group(1) + today, src_text)


def drop_uncited(texts, src_text):
    """Удаляет из списка источники без ссылок и перенумеровывает по порядку упоминания."""
    entries = quality.source_lines(src_text)
    cited = set()
    for _, t in texts:
        for m in quality.REF_RE.finditer(t or ""):
            cited.update(quality._nums(m.group(1)))
    keep = [ln for ln in src_text.split("\n") if not (re.match(r"^\s*(\d+)[.)]\s", ln) and int(re.match(r"^\s*(\d+)", ln).group(1)) not in cited)]
    new_src = "\n".join(keep)
    if not entries:
        return texts, src_text
    return quality.renumber(texts, new_src)


SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}


def summarize(problems):
    problems = [x if "severity" in x else P(x.get("group", G_FACTS), x.get("sev", "warn"), x.get("title", ""), x.get("where", ""),
                                             x.get("frag", ""), x.get("fix"), x.get("href", "")) for x in problems]
    problems = sorted(problems, key=lambda x: (SEV_ORDER.get(x["severity"], 4), list(GROUPS).index(x["group"]) if x["group"] in GROUPS else 9))
    crit = sum(1 for x in problems if x["severity"] in ("critical", "high"))
    by = {g: [x for x in problems if x["group"] == g] for g in GROUPS}
    # «к сведению» это не проблема: в итог «найдено проблем» не входит, но в списке видно
    return {"total": sum(1 for x in problems if x["severity"] != "info"), "info": sum(1 for x in problems if x["severity"] == "info"),
            "crit": crit, "problems": problems,
            "blocking": sum(1 for x in problems if x["severity"] == "critical"),
            "by_sev": {s: sum(1 for x in problems if x["severity"] == s) for s in SEVERITIES},
            "cats": [{"id": c, "name": n, "count": sum(1 for x in problems if x["category"] == c)} for c, n in CATS.items()
                     if any(x["category"] == c for x in problems)],
            "groups": [{"id": g, "name": n, "count": len(by[g]), "crit": sum(1 for x in by[g] if x["sev"] == "crit")} for g, n in GROUPS.items()]}


def diff(before, after):
    """Сравнение двух прогонов по id: что исправлено, что осталось, что появилось."""
    b, a = {x["id"]: x for x in before}, {x["id"]: x for x in after}
    return {"fixed": [b[k] for k in b if k not in a], "left": [a[k] for k in a if k in b], "new": [a[k] for k in a if k not in b]}
