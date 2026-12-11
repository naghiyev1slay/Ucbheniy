"""2.3.4 Source Verification Report: отчёт по списку литературы одной работы.

Что считается (без модели и без сети, по строкам списка и кэшу сверки с каталогами):
- сколько источников, сколько сверено с каталогами, сколько недоступно при сверке;
- неполные записи: нет автора (кроме стандартов, законов и сборников), года, издательства или журнала, даты обращения у ссылки;
- тип источника: книга, статья, стандарт, нормативный акт, сайт;
- возможно не по теме: в названии нет ни одного слова темы и ключевых слов (оценка приблизительная, решает человек);
- повторы одного источника в списке;
- источники без ссылки в тексте и ссылки на номера, которых нет в списке.
Ничего не дописывает: если данных нет, отчёт говорит об этом.
"""
import re

import srcverify

TYPE_NAMES = {"book": "книга", "article": "статья", "standard": "стандарт", "law": "нормативный акт", "web": "сайт", "other": "другое"}
_STOP = set("и в во на по для с со к о об от из за при под над как что это или а но не при его их".split())


def stems(text):
    """Грубые основы слов: первые 5 букв слова длиннее трёх. Для русского языка этого хватает на сравнение тем."""
    return {w[:5] for w in re.findall(r"[а-яёa-z]{4,}", (text or "").lower().replace("ё", "е")) if w not in _STOP}


def kind_of(entry):
    e = entry or ""
    if re.search(r"\bГОСТ\b|\bISO\b|\bIEC\b|\bСТО\b|\bСП\s?\d", e):
        return "standard"
    if re.search(r"Федеральн\w+ закон|Постановлени|Приказ\b|Указ\b|Кодекс", e):
        return "law"
    if re.search(r"(?<!:)//", e):  # «// Журнал», но не https://
        return "article"
    if re.search(r"https?://", e) and not re.search(r"\b\d+\s*с\.", e):
        return "web"
    if re.search(r"\b\d+\s*с\.|ISBN|изд-во|Издательство|[МСПб]+\.\s*:", e):
        return "book"
    return "other"


def missing_fields(entry, kind, parsed):
    miss = []
    if kind not in ("standard", "law", "web") and not parsed["surname"] and not re.search(r"под ред\.|/\s*[А-ЯЁA-Z]\.\s?[А-ЯЁA-Z]?\.?\s?[А-ЯЁA-Z]", entry):
        miss.append("автор")
    if not parsed["year"] and kind != "web":
        miss.append("год")
    if len(parsed["title"]) < 5:
        miss.append("название")
    if kind == "book" and not re.search(r"[А-ЯЁA-Z][а-яёa-z\-.]*\s*:\s*[^,]{2,},\s*(19|20)\d\d", entry):
        miss.append("город и издательство")
    if kind == "article" and not re.search(r"(?<!:)//\s*\S{3,}", entry):
        miss.append("журнал")
    if parsed["url"] and not re.search(r"дата обращения", entry, re.I):
        miss.append("дата обращения")
    return miss


def build(p, lines, cache, refs=None, links=None):
    """lines: {номер: строка списка}, cache: p['src_check'], refs: итог quality.check_refs."""
    topic = " ".join([p.get("topic") or "", p.get("keywords") or "", p.get("discipline") or ""])
    tstems = stems(topic)
    items, seen = [], {}
    for n, t in sorted(lines.items()):
        parsed = srcverify.parse(t)
        kind = kind_of(t)
        g = (cache or {}).get(srcverify.key(f"{n}. {t}")) or {}
        status = srcverify.std_status(g) if g else "not_checked"
        miss = missing_fields(t, kind, parsed)
        title_st = stems(parsed["title"])
        relevant = None if not tstems or not title_st or kind in ("standard", "law") else bool(tstems & title_st)
        norm = srcverify._norm(parsed["title"])[:80]
        dup = seen.get(norm) if len(norm) > 12 else None
        if not dup and len(norm) > 12:
            seen[norm] = n
        reasons = []
        if status in ("unverified", "conflict"):
            reasons.append(srcverify.STD_NAMES.get(status, status))
        if status == "not_checked":
            reasons.append("не сверялся с каталогами")
        if miss:
            reasons.append("нет: " + ", ".join(miss))
        if relevant is False:
            reasons.append("возможно не по теме")
        if dup:
            reasons.append(f"повтор источника [{dup}]")
        if srcverify.MARK in t:
            reasons.append("помечен как неподтверждённый")
        link = None
        for u in URL_RE.findall(t):
            lk = (links or {}).get(u)
            if lk:
                link = lk
                if not lk["ok"]:
                    reasons.append(f"ссылка не открывается ({lk['code'] or lk['error']})")
        items.append({"n": n, "text": t, "type": kind, "type_name": TYPE_NAMES[kind], "status": status,
                      "status_name": srcverify.STD_NAMES.get(status, "не проверялся"), "year": parsed["year"],
                      "missing": miss, "relevant": relevant, "duplicate_of": dup, "manual": bool(reasons), "reasons": reasons,
                      "conflicts": g.get("conflicts") or [], "url": (URL_RE.findall(t) or [""])[0],
                      "link": link})
    refs = refs or {}
    unused = list(refs.get("unused") or [])
    for it in items:
        if it["n"] in unused:
            it["reasons"].append("нет ссылки в тексте")
            it["manual"] = True
    years = [i["year"] for i in items if i["year"]]
    return {
        "total": len(items),
        "checked": sum(1 for i in items if i["status"] not in ("not_checked", "unavailable")),
        "verified": sum(1 for i in items if i["status"] == "verified"),
        "incomplete": sum(1 for i in items if i["missing"]),
        "unavailable": sum(1 for i in items if i["status"] == "unavailable"),
        "with_url": sum(1 for i in items if i["url"]), "links_checked": sum(1 for i in items if i["link"]),
        "links_broken": sum(1 for i in items if i["link"] and not i["link"]["ok"]),
        "maybe_irrelevant": sum(1 for i in items if i["relevant"] is False),
        "duplicates": sum(1 for i in items if i["duplicate_of"]),
        "uncited": len(unused), "missing_refs": list(refs.get("missing") or []),
        "by_type": {TYPE_NAMES[k]: sum(1 for i in items if i["type"] == k) for k in TYPE_NAMES if any(i["type"] == k for i in items)},
        "fresh_5y": sum(1 for y in years if y >= 2021), "with_year": len(years),
        "manual": [i for i in items if i["manual"]],
        "items": items,
        "notes": ["«Возможно не по теме» считается по совпадению слов названия и темы: это подсказка, а не вердикт.",
                  "Сверка с каталогами подтверждает, что публикация существует, но не то, что её прочитали и она подходит."],
    }


URL_RE = re.compile(r"https?://[^\s<>\"«»)\]]+[^\s<>\"«»)\].,;:]")


def check_links(urls, proxy=None, client=None, cache=None, max_age=7 * 86400):
    """Открывается ли ссылка: HEAD, при отказе GET первых байт. Только по кнопке пользователя, через его прокси.
    Результат: {url: {"ok": bool, "code": int|None, "error": str, "at": time}}. Свежие результаты (неделя) не перепроверяются."""
    import time
    from concurrent.futures import ThreadPoolExecutor
    import httpx
    cache = dict(cache or {})
    todo = [u for u in dict.fromkeys(urls) if not (u in cache and time.time() - cache[u].get("at", 0) < max_age)]
    own = client is None
    client = client or httpx.Client(proxy=proxy or None, timeout=10, follow_redirects=True,
                                    headers={"User-Agent": "Mozilla/5.0 (UchebnyPisatel link check)"})

    def one(u):
        try:
            r = client.head(u)
            if r.status_code in (403, 405, 501) or r.status_code >= 500:
                r = client.get(u, headers={"Range": "bytes=0-1023"})
            return u, {"ok": r.status_code < 400, "code": r.status_code, "error": "", "at": time.time()}
        except Exception as e:  # noqa: BLE001
            return u, {"ok": False, "code": None, "error": type(e).__name__, "at": time.time()}
    try:
        with ThreadPoolExecutor(max_workers=6) as ex:
            for u, res in ex.map(one, todo[:80]):
                cache[u] = res
    finally:
        if own:
            client.close()
    return cache
