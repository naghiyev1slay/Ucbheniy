"""Учебные инструменты 2.3.3: логика без сервера и без сети, чтобы её можно было проверять тестами.
Интервальное повторение (SM-2), план подготовки к экзамену, поиск по библиотеке материалов с номерами страниц,
импорт и экспорт библиографии (RIS, BibTeX), экспорт карточек в текстовый формат для Anki, тетрадь .ipynb.
Код Anki, Zotero и PyMuPDF здесь не используется: только открытые форматы и публично описанные алгоритмы."""
import datetime as dt
import json
import math
import re
from collections import Counter

# ---------- интервальное повторение: SM-2 (П. Возняк, 1987, описан публично) ----------
def sm2(card, q, today=None):
    """q: 0-5 (0 не вспомнил ... 5 легко). Меняет ef, interval, reps, due. Возвращает карточку."""
    today = today or dt.date.today()
    q = max(0, min(5, int(q)))
    ef = float(card.get("ef", 2.5))
    reps = int(card.get("reps", 0))
    interval = int(card.get("interval", 0))
    if q < 3:
        reps, interval = 0, 1
    else:
        reps += 1
        interval = 1 if reps == 1 else 6 if reps == 2 else max(1, round(interval * ef))
    ef = max(1.3, ef + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)))
    card.update(ef=round(ef, 3), reps=reps, interval=interval, due=(today + dt.timedelta(days=interval)).isoformat(), last=today.isoformat())
    return card


def due_cards(cards, today=None, limit=30):
    today = (today or dt.date.today()).isoformat()
    return [c for c in cards if (c.get("due") or "") <= today][:limit]


# ---------- план подготовки к экзамену ----------
def exam_plan(topics, exam_date, start=None, hours_per_day=2.0):
    """Темы по дням до экзамена: новая тема, повтор через 1, 3 и 7 дней, последний день целиком на повторение."""
    start = start or dt.date.today()
    if isinstance(exam_date, str):
        exam_date = dt.date.fromisoformat(exam_date)
    topics = [t.strip() for t in topics if t and t.strip()]
    days = (exam_date - start).days
    if days < 1 or not topics:
        return {"days": [], "warning": "До экзамена меньше дня или нет тем" if topics else "Добавь темы"}
    learn_days = max(1, days - 1)                        # последний день перед экзаменом только повтор
    per_day = math.ceil(len(topics) / learn_days)
    plan = {start + dt.timedelta(days=i): {"learn": [], "review": []} for i in range(days)}
    for i, t in enumerate(topics):
        d0 = start + dt.timedelta(days=i // per_day)
        plan[d0]["learn"].append(t)
        for gap in (1, 3, 7):
            d = d0 + dt.timedelta(days=gap)
            if d < exam_date and t not in plan[d]["review"]:
                plan[d]["review"].append(t)
    last = exam_date - dt.timedelta(days=1)
    if last in plan:
        plan[last]["review"] = topics[:]
    out = []
    for d in sorted(plan):
        x = plan[d]
        load = len(x["learn"]) * 1.0 + len(x["review"]) * 0.35
        out.append({"date": d.isoformat(), "learn": x["learn"], "review": x["review"], "hours": round(min(hours_per_day * 1.5, max(0.5, load * hours_per_day / max(1, per_day))), 1)})
    warn = f"Тем много: по {per_day} новых в день. Если не успеваешь, сдвинь часть на повтор." if per_day > 3 else ""
    return {"days": out, "warning": warn, "per_day": per_day}


# ---------- поиск по библиотеке материалов ----------
STOP = set("""и в во не на что с со как а но к по из у за от до для о об при это его ее её их же ли бы то так также или если
который которая которые этот эта эти все она он оно они мы вы был была были быть есть может можно""".split())


def tokens(text):
    return [w[:7] for w in re.findall(r"[а-яёa-z0-9]{3,}", (text or "").lower().replace("ё", "е")) if w not in STOP]


def search(docs, query, limit=20, subject=""):
    """docs: [{id, title, subject, pages: [{page, text}]}]. BM25 по страницам. Ответ: фрагменты с номером страницы."""
    q = tokens(query)
    if not q:
        return []
    units = [(d, p) for d in docs if not subject or d.get("subject") == subject for p in d.get("pages") or []]
    if not units:
        return []
    N = len(units)
    tf = [Counter(tokens(p["text"])) for _, p in units]
    lens = [sum(c.values()) or 1 for c in tf]
    avg = sum(lens) / N
    df = Counter(w for c in tf for w in set(c) if w in q)
    res = []
    for (d, p), c, ln in zip(units, tf, lens):
        sc = 0.0
        for w in q:
            if c[w]:
                idf = math.log(1 + (N - df[w] + 0.5) / (df[w] + 0.5))
                sc += idf * c[w] * 2.2 / (c[w] + 1.2 * (0.25 + 0.75 * ln / avg))
        if sc > 0:
            res.append((sc, d, p))
    res.sort(key=lambda x: -x[0])
    out = []
    for sc, d, p in res[:limit]:
        out.append({"doc": d["id"], "title": d.get("title", ""), "subject": d.get("subject", ""), "page": p["page"],
                    "label": p.get("label") or f"стр. {p['page']}", "score": round(sc, 2), "snippet": snippet(p["text"], q)})
    return out


def snippet(text, q, width=260):
    low = (text or "").lower().replace("ё", "е")
    pos = min([i for i in (low.find(w) for w in q) if i >= 0] or [0])
    a = max(0, pos - width // 3)
    s = re.sub(r"\s+", " ", text[a:a + width]).strip()
    return ("…" if a else "") + s + ("…" if a + width < len(text) else "")


def chunk_text(text, size=2400, label="фрагмент"):
    """Текст без страниц (Word, txt): куски по абзацам примерно одной длины, нумерация «фрагмент N»."""
    parts, cur = [], ""
    for par in re.split(r"\n\s*\n|\n", text or ""):
        if len(cur) + len(par) > size and cur:
            parts.append(cur)
            cur = ""
        cur += par + "\n"
    if cur.strip():
        parts.append(cur)
    return [{"page": i, "label": f"{label} {i}", "text": t.strip()} for i, t in enumerate(parts, 1)]


# ---------- библиография: RIS и BibTeX ----------
def ris_parse(text):
    """Записи RIS (Zotero, Mendeley, eLibrary) → [{type, title, authors, year, journal, volume, issue, pages, doi, url, publisher, city}]"""
    out, cur = [], None
    for ln in (text or "").splitlines():
        m = re.match(r"^([A-Z][A-Z0-9])\s{2}-\s?(.*)$", ln)
        if not m:
            continue
        tag, val = m.group(1), m.group(2).strip()
        if tag == "TY":
            cur = {"type": val, "authors": []}
        elif cur is None:
            continue
        elif tag == "ER":
            out.append(cur)
            cur = None
        elif tag in ("AU", "A1", "A2"):
            cur["authors"].append(val)
        elif tag in ("TI", "T1") and not cur.get("title"):
            cur["title"] = val
        elif tag in ("PY", "Y1", "DA") and not cur.get("year"):
            y = re.search(r"\d{4}", val)
            cur["year"] = int(y.group()) if y else None
        elif tag in ("JO", "JF", "T2", "BT") and not cur.get("journal"):
            cur["journal"] = val
        elif tag == "VL":
            cur["volume"] = val
        elif tag == "IS":
            cur["issue"] = val
        elif tag == "SP":
            cur["pages"] = val
        elif tag == "EP" and cur.get("pages"):
            cur["pages"] += "–" + val
        elif tag == "DO":
            cur["doi"] = val
        elif tag == "UR":
            cur["url"] = val
        elif tag == "PB":
            cur["publisher"] = val
        elif tag == "CY":
            cur["city"] = val
    return [x for x in out if x.get("title")]


def bib_parse(text):
    """BibTeX → тот же формат. Без вложенных макросов, этого хватает для экспорта Zotero и Google Академии."""
    out = []
    for m in re.finditer(r"@(\w+)\s*\{\s*[^,]*,(.*?)\n\}", text or "", re.S):
        typ, body = m.group(1).lower(), m.group(2)
        f = {k.lower(): re.sub(r"[{}]", "", v).strip() for k, v in re.findall(r"(\w+)\s*=\s*[{\"](.*?)[}\"]\s*,?\s*$", body, re.M)}
        if not f.get("title"):
            continue
        y = re.search(r"\d{4}", f.get("year", ""))
        out.append({"type": typ, "title": f["title"], "authors": [a.strip() for a in f.get("author", "").split(" and ") if a.strip()],
                    "year": int(y.group()) if y else None, "journal": f.get("journal") or f.get("booktitle", ""), "volume": f.get("volume", ""),
                    "issue": f.get("number", ""), "pages": f.get("pages", "").replace("--", "–"), "doi": f.get("doi", ""), "url": f.get("url", ""),
                    "publisher": f.get("publisher", ""), "city": f.get("address", "")})
    return out


def to_ris(entries):
    L = []
    for e in entries:
        L.append("TY  - " + ("JOUR" if e.get("journal") else "BOOK"))
        L += [f"AU  - {a}" for a in e.get("authors") or []]
        for tag, k in (("TI", "title"), ("PY", "year"), ("JO", "journal"), ("VL", "volume"), ("IS", "issue"), ("SP", "pages"),
                       ("DO", "doi"), ("UR", "url"), ("PB", "publisher"), ("CY", "city")):
            if e.get(k):
                L.append(f"{tag}  - {e[k]}")
        L.append("ER  - ")
        L.append("")
    return "\n".join(L)


def to_bibtex(entries):
    out = []
    for i, e in enumerate(entries, 1):
        sur = re.sub(r"[^\wа-яё]", "", ((e.get("authors") or ["src"])[0].split(",")[0].split() or ["src"])[0].lower()) or "src"
        key = f"{sur}{e.get('year') or ''}_{i}"
        typ = "article" if e.get("journal") else "book"
        fields = [("author", " and ".join(e.get("authors") or [])), ("title", e.get("title")), ("year", e.get("year")),
                  ("journal" if typ == "article" else "publisher", e.get("journal") or e.get("publisher")), ("volume", e.get("volume")),
                  ("number", e.get("issue")), ("pages", (e.get("pages") or "").replace("–", "--")), ("doi", e.get("doi")), ("url", e.get("url")),
                  ("address", e.get("city"))]
        body = ",\n".join(f"  {k} = {{{v}}}" for k, v in fields if v)
        out.append(f"@{typ}{{{key},\n{body}\n}}")
    return "\n\n".join(out) + "\n"


def entry_from_parsed(p):
    """Разобранная запись списка литературы (srcverify.parse) → поля для RIS/BibTeX."""
    return {"title": p.get("title", ""), "authors": [p["surname"]] if p.get("surname") else [], "year": p.get("year"),
            "doi": p.get("doi", ""), "url": p.get("url", "")}


# ---------- карточки для Anki: текстовый формат «вопрос<TAB>ответ<TAB>метки» ----------
def anki_tsv(cards, tag=""):
    clean = lambda s: re.sub(r"[\t\r\n]+", " ", str(s or "")).strip()
    head = "#separator:tab\n#html:false\n#columns:Front\tBack\tTags\n"
    return head + "\n".join(f"{clean(c.get('front'))}\t{clean(c.get('back'))}\t{clean(tag).replace(' ', '_')}" for c in cards) + "\n"


# ---------- тетрадь Jupyter (.ipynb, формат nbformat 4 описан открыто) ----------
def to_ipynb(title, task, files):
    cells = [{"cell_type": "markdown", "metadata": {}, "source": [f"# {title}\n\n", (task or "")[:4000]]}]
    for f in files:
        if not str(f.get("name", "")).endswith(".py"):
            continue
        cells.append({"cell_type": "markdown", "metadata": {}, "source": [f"## {f['name']}"]})
        cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
                      "source": [ln + "\n" for ln in (f.get("content") or "").split("\n")]})
    return json.dumps({"cells": cells, "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                                                    "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5},
                      ensure_ascii=False, indent=1)
