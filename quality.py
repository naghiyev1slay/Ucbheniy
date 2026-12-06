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


def check_numbering(texts):
    """Рисунки и таблицы: упоминания «рисунок 3» без такой подписи и подписи без упоминания."""
    body = "\n".join(t or "" for _, t in texts)
    caps_fig = len(re.findall(r"^\s*\[?(?:Рисунок|Рис\.)\s*\d*[.\s–-]", body, re.M | re.I))
    caps_tab = len(re.findall(r"^\s*Таблица\s+\d+", body, re.M))
    refs_fig = {int(x) for x in re.findall(r"(?:рисун\w*|рис\.)\s+(\d+)", body, re.I)}
    refs_tab = {int(x) for x in re.findall(r"(?:таблиц\w*|табл\.)\s+(\d+)", body, re.I)}
    probs = []
    if refs_fig and max(refs_fig) > caps_fig:
        probs.append(f"В тексте есть ссылка на рисунок {max(refs_fig)}, а рисунков всего {caps_fig}")
    if refs_tab and max(refs_tab) > caps_tab:
        probs.append(f"В тексте есть ссылка на таблицу {max(refs_tab)}, а таблиц с подписью всего {caps_tab}")
    if caps_fig and not refs_fig:
        probs.append("На рисунки нет ссылок в тексте: по ГОСТ на каждый рисунок нужна ссылка («на рисунке 1»)")
    if caps_tab and not refs_tab:
        probs.append("На таблицы нет ссылок в тексте")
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
