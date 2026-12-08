"""Проверки работы без интернета и без модели: ссылки [n] на список литературы, номера рисунков и таблиц,
пустые разделы. Сюда же собирается единый отчёт «Центра качества»."""
import re

REF_RE = re.compile(r"\[(\d+(?:\s*[-–]\s*\d+)?(?:\s*[,;]\s*\d+(?:\s*[-–]\s*\d+)?)*)(?:\s*[,;]\s*(?:с|c|p|pp|стр)\.\s*[\d\s–-]+)?\]")


def _nums(group):
    out = []
    for part in re.split(r"\s*[,;]\s*", group):
        m = re.match(r"^(\d+)\s*[-–]\s*(\d+)$", part.strip())
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if 0 < b - a < 30:
                out += list(range(a, b + 1))
                continue
        if part.strip().isdigit():
            out.append(int(part))
    return out


def source_lines(src):
    """Номера записей списка литературы: {номер: текст}."""
    out = {}
    for line in (src or "").split("\n"):
        m = re.match(r"^\s*(\d+)[.)]\s+(\S.*)$", line)
        if m:
            out[int(m.group(1))] = m.group(2).strip()
    return out


def check_refs(texts, sources):
    """texts: [(раздел, текст)] без списка литературы. Возвращает отчёт по ссылкам [n]."""
    entries = source_lines(sources)
    first, where = [], {}
    for head, t in texts:
        for m in REF_RE.finditer(t or ""):
            for n in _nums(m.group(1)):
                where.setdefault(n, head)
                if n not in first:
                    first.append(n)
    missing = [n for n in first if n not in entries]
    unused = [n for n in sorted(entries) if n not in where]
    ordered = [n for n in first if n in entries]
    order_ok = ordered == sorted(ordered) and (not ordered or ordered[0] == min(ordered))
    problems = []
    if not entries:
        problems.append("Список литературы пуст или записи не пронумерованы «1. ...»")
    if missing:
        problems.append("Ссылки на номера, которых нет в списке: " + ", ".join(f"[{n}] в «{where[n]}»" for n in missing[:8]))
    if unused:
        problems.append("Источники, на которые нет ни одной ссылки в тексте: " + ", ".join(map(str, unused[:15])))
    if entries and not first:
        problems.append("В тексте нет ни одной ссылки вида [1]")
    if ordered and not order_ok:
        problems.append("Источники пронумерованы не по порядку первого упоминания в тексте (по ГОСТ 7.32 нужен порядок упоминания)")
    return {"entries": len(entries), "refs": len(first), "missing": missing, "unused": unused,
            "order_ok": order_ok, "problems": problems, "can_renumber": bool(ordered) and not order_ok and not missing}


def renumber(texts, sources):
    """Перенумеровывает список по порядку первого упоминания и меняет ссылки в тексте.
    Источники без ссылок уходят в конец списка. Возвращает (новые тексты, новый список)."""
    entries = source_lines(sources)
    first = []
    for _, t in texts:
        for m in REF_RE.finditer(t or ""):
            for n in _nums(m.group(1)):
                if n in entries and n not in first:
                    first.append(n)
    order = first + [n for n in sorted(entries) if n not in first]
    new_no = {old: i + 1 for i, old in enumerate(order)}

    def fix(m):
        nums = sorted({new_no.get(n, n) for n in _nums(m.group(1))})
        tail = m.group(0)[len(m.group(1)) + 1:]  # «, с. 15]» или «]»
        return "[" + ", ".join(map(str, nums)) + tail
    new_texts = [(h, REF_RE.sub(fix, t or "")) for h, t in texts]
    lines = [f"{i + 1}. {entries[old]}" for i, old in enumerate(order)]
    return new_texts, "\n".join(lines)


NUM = r"\d+(?:\.\d+)?"
CAP_RE = {"fig": re.compile(r"^\s*\[?\s*(?:Рисунок|Рис\.)\s*(" + NUM + r")?", re.M | re.I),
          "tab": re.compile(r"^\s*Таблица\s*(" + NUM + r")?", re.M)}
REF_WORD = {"fig": r"(?:рисун\w*|рис\.)", "tab": r"(?:таблиц\w*|табл\.)"}
NAMES = {"fig": ("рисунок", "рисунка", "рисунки", "рисунков"), "tab": ("таблицу", "таблицы", "таблицы", "таблиц")}


def _key(n):
    return tuple(int(x) for x in n.split("."))


def _expand(chunk):
    """«2, 3 и 5», «2–4», «1.2-1.4»: все номера из перечисления."""
    out, prev, rng = [], None, False
    for tok in re.findall(NUM + r"|[–—-]", chunk):
        if tok in "–—-":
            rng = True
            continue
        if rng and prev and "." not in tok and "." not in prev and 0 < int(tok) - int(prev) <= 50:
            out += [str(i) for i in range(int(prev) + 1, int(tok) + 1)]
        elif rng and prev and tok.count(".") == 1 and prev.count(".") == 1 and tok.split(".")[0] == prev.split(".")[0]:
            a_, b_ = int(prev.split(".")[1]), int(tok.split(".")[1])
            out += [f"{tok.split('.')[0]}.{i}" for i in range(a_ + 1, b_ + 1)] if 0 < b_ - a_ <= 50 else [tok]
        else:
            out.append(tok)
        prev, rng = tok, False
    return out


def numbering_sets(body, kind):
    """Номера подписей (с повторами), подписи без номера и номера упоминаний в тексте вне подписей."""
    caps, unnumbered, text_lines = [], 0, []
    for line in body.split("\n"):
        m = CAP_RE[kind].match(line)
        if m and (m.group(1) or re.match(r"^\s*\[?\s*(?:Рисунок|Рис\.|Таблица)\s*[–—.-]", line, re.I)):
            if m.group(1):
                caps.append(m.group(1))
            else:
                unnumbered += 1
            continue
        text_lines.append(line)
    refs = set()
    rx = re.compile(REF_WORD[kind] + r"\s+((?:" + NUM + r")(?:\s*(?:,|и|–|—|-)\s*(?:" + NUM + r"))*)", re.I)
    for m in rx.finditer("\n".join(text_lines)):
        refs.update(_expand(m.group(1)))
    return caps, unnumbered, refs


def check_numbering(texts):
    """Рисунки и таблицы по множествам номеров (P2-05 аудита): ссылки без подписи, подписи без ссылки,
    повторы номеров, пропуски в нумерации и подписи без номера."""
    body = "\n".join(t or "" for _, t in texts)
    probs = []
    for kind in ("fig", "tab"):
        acc, gen, pl, gpl = NAMES[kind]
        caps, unnumbered, refs = numbering_sets(body, kind)
        cs = set(caps)
        for n in sorted(refs - cs, key=_key):
            probs.append(f"В тексте есть ссылка на {acc} {n}, а подписи с таким номером нет")
        missing = sorted(cs - refs, key=_key)
        if missing and not refs:
            probs.append(f"На {pl} нет ссылок в тексте: по ГОСТ на каждый нужна ссылка («на {'рисунке' if kind == 'fig' else 'таблице'} 1»)")
        else:
            for n in missing:
                probs.append(f"На {acc} {n} нет ссылки в тексте")
        for n in sorted({c for c in caps if caps.count(c) > 1}, key=_key):
            probs.append(f"Номер {gen} {n} повторяется в подписях")
        plain = sorted((int(c) for c in cs if "." not in c))
        if plain:
            gaps = [i for i in range(1, plain[-1] + 1) if i not in plain]
            if gaps:
                probs.append(f"Нумерация {gpl} с пропуском: нет номера {', '.join(map(str, gaps[:5]))}")
        chap = {}
        for c in cs:
            if "." in c:
                ch, k = map(int, c.split("."))
                chap.setdefault(ch, set()).add(k)
        for ch, ks in sorted(chap.items()):
            gaps = [f"{ch}.{i}" for i in range(1, max(ks) + 1) if i not in ks]
            if gaps:
                probs.append(f"Нумерация {gpl} с пропуском: нет номера {', '.join(gaps[:5])}")
        if unnumbered:
            probs.append(f"Подписей {gpl} без номера: {unnumbered}")
    return probs


# ---------- сравнение двух версий работы ----------
def _words(t):
    return len((t or "").split())


def compare(a, b, order=None):
    """a, b: снимки {"sections": {...}, "plan": ...}. Что изменилось по разделам и что могло потеряться."""
    sa, sb = a.get("sections") or {}, b.get("sections") or {}
    heads = list(order or []) + [h for h in list(sa) + list(sb) if h not in (order or [])]
    seen, rows = set(), []
    for h in heads:
        if h in seen:
            continue
        seen.add(h)
        x, y = sa.get(h, ""), sb.get(h, "")
        if x == y:
            if x.strip():
                rows.append({"heading": h, "status": "same", "before": _words(x), "after": _words(y)})
            continue
        wx, wy = _words(x), _words(y)
        if not x.strip():
            st = "new"
        elif not y.strip():
            st = "removed"
        elif wy < wx * 0.7:
            st = "shrunk"
        elif wy > wx * 1.3:
            st = "grown"
        else:
            st = "changed"
        lost = []
        for pat, name in ((r"^\s*\[(?:Рисунок|Рис\.)[^\]]*\]", "рисунок"), (r"^[^\n]*\|[^\n]*\|", "строка таблицы"),
                          (r"```", "блок кода"), (r"^\s*\$\$|\\\(", "формула")):
            cx, cy = len(re.findall(pat, x, re.M)), len(re.findall(pat, y, re.M))
            if cy < cx:
                lost.append(f"{name}: было {cx}, стало {cy}")
        rx = {n for m in REF_RE.finditer(x) for n in _nums(m.group(1))}
        ry = {n for m in REF_RE.finditer(y) for n in _nums(m.group(1))}
        if rx - ry:
            lost.append("пропали ссылки " + ", ".join(f"[{n}]" for n in sorted(rx - ry)[:6]))
        nums_x = set(re.findall(r"\b\d+[.,]?\d*\s*%|\b\d{3,}\b", x))
        nums_y = set(re.findall(r"\b\d+[.,]?\d*\s*%|\b\d{3,}\b", y))
        if len(nums_x - nums_y) >= 3:
            lost.append(f"пропало {len(nums_x - nums_y)} чисел и процентов")
        rows.append({"heading": h, "status": st, "before": wx, "after": wy, "lost": lost})
    tot_a = sum(_words(t) for t in sa.values())
    tot_b = sum(_words(t) for t in sb.values())
    warn = [f"«{r['heading']}»: " + "; ".join(r["lost"]) for r in rows if r.get("lost")]
    warn += [f"Раздел «{r['heading']}» стал пустым" for r in rows if r["status"] == "removed"]
    warn += [f"Раздел «{r['heading']}» сократился с {r['before']} до {r['after']} слов" for r in rows if r["status"] == "shrunk"]
    return {"rows": rows, "words_before": tot_a, "words_after": tot_b, "warnings": warn,
            "plan_changed": (a.get("plan") or "") != (b.get("plan") or "")}


# ---------- DOC-03: рамка и основная надпись (штамп) по ГОСТ 2.104 ----------
STAMP_FIELDS = [("designation", "обозначение документа"), ("student", "«Разраб.» (студент)"), ("supervisor", "«Пров.» (руководитель)"),
                ("org", "организация и группа"), ("norm", "«Н. контр.»"), ("head", "«Утв.»")]


def check_stamp(frame, need, docx_bytes=None):
    """frame: данные штампа или None (рамка выключена); need: методичка или чек-лист требуют рамку.
    Возвращает (ошибки, предупреждения). Готовый docx проверяется на наличие таблиц штампа в колонтитулах."""
    errs, warns = [], []
    if not frame:
        if need:
            errs.append("Методичка требует рамку и штамп, а в экспорте они выключены: «Экспорт» → «Рамка и штамп по ГОСТ 2.104»")
        return errs, warns
    for k, label in STAMP_FIELDS:
        v = str(frame.get(k) or "").strip()
        if not v:
            (errs if k in ("designation", "student") else warns).append(f"В штампе не заполнено: {label}")
    if re.fullmatch(r"[A-ZА-Я]{2}\.0{3}\.0{3}.*", str(frame.get("designation") or "")):
        warns.append("Обозначение документа по умолчанию (КП.000.000 ПЗ): впиши шифр по методичке")
    if docx_bytes:
        import io
        from docx import Document
        d = Document(io.BytesIO(docx_bytes))
        secs = d.sections
        body = secs[-1] if len(secs) > 1 else secs[0]
        has_first = any(t for t in body.first_page_footer.tables) if body.different_first_page_header_footer else False
        has_next = any(t for t in body.footer.tables)
        if not has_first:
            errs.append("В документе нет основной надписи по форме 2 на первом листе после титульника")
        if not has_next:
            errs.append("На последующих листах нет основной надписи по форме 2а")
        txt = " ".join(c.text for t in (body.first_page_footer.tables + body.footer.tables) for row in t.rows for c in row.cells)
        if frame.get("student") and str(frame["student"]).split()[0] not in txt:
            warns.append("Фамилия студента не нашлась в штампе готового документа")
    return errs, warns
