"""Сверка списка литературы с реальными каталогами (SRC-01 бэклога).

Для каждой записи ищется подтверждение без модели и бесплатно:
DOI -> Crossref; ISBN -> Google Books, затем Open Library; иначе поиск по названию в Google Books, OpenAlex и Crossref.
Найденная запись сравнивается по названию, году и фамилии автора. Итог:
  ok        подтверждено, есть ссылка на карточку в каталоге;
  partial   похожая запись найдена, но год или автор не совпали: показываем, что именно;
  url       ссылка из записи открывается, но в каталогах запись не найдена (сайты, документация);
  missing   ничего не найдено: запись нельзя выдавать как факт, её надо проверить вручную.
Приложение ничего не дописывает в запись само: выходные данные из каталога показываются как подсказка.
"""
import difflib
import hashlib
import re

UA = {"User-Agent": "UchebnyPisatel/2.3 (study app; source check)"}
MARK = "[источник не подтверждён, проверьте]"


def _norm(s):
    s = (s or "").lower().replace("ё", "е")
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def key(entry):
    return hashlib.sha1(_norm(entry).encode("utf-8"), usedforsecurity=False).hexdigest()[:16]


def parse(entry):
    """Из строки ГОСТ: фамилия первого автора, название, год, ISBN, DOI, URL."""
    e = re.sub(r"^\s*\d+[.)]\s*", "", entry or "").replace(MARK, "").strip()
    doi = re.search(r"\b(10\.\d{4,9}/[^\s,;]+[^\s,;.])", e)
    isbn = re.search(r"ISBN[:\s]*([\d\-–Xx ]{10,20})", e)
    url = re.search(r"(https?://[^\s<>)\]]+)", e)
    bare = re.sub(r"ISBN[:\s]*[\d\-–Xx ]{10,20}|10\.\d{4,9}/\S+|https?://\S+|дата обращения[^)]*", " ", e)
    years = [int(y) for y in re.findall(r"\b(19[5-9]\d|20[0-4]\d)\b", bare)]
    m = re.match(r"([А-ЯЁA-Z][а-яёa-z\-]+),?\s+[А-ЯЁA-Z]\.", e)
    surname = m.group(1) if m else ""
    # название: после «Фамилия, И. О.» до « : » или « / »
    rest = e[m.end():] if m else e
    rest = re.sub(r"^[\sА-ЯЁA-Z.]*\s", " ", rest, count=1) if m else rest
    title = re.split(r"\s+[:/]\s+|\s+—\s+|\.\s+—\s+|\s+\[", rest.strip(" .,"), maxsplit=1)[0].strip(" .,")
    if not m:  # без автора: «Название : вид / ...» или «ГОСТ ...»
        title = re.split(r"\s+[:/]\s+|\.\s+—\s+|\s+—\s+|\s+\[", e, maxsplit=1)[0].strip(" .,")
    isbn_digits = re.sub(r"[^\dXx]", "", isbn.group(1)) if isbn else ""
    return {"surname": surname, "title": title[:300], "year": years[-1] if years else None,
            "isbn": isbn_digits if len(isbn_digits) in (10, 13) else "", "doi": doi.group(1).rstrip(".") if doi else "",
            "url": url.group(1).rstrip(".,") if url else ""}


def _sim(a, b):
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return 0.0
    if a in b or b in a:
        return 0.95 if min(len(a), len(b)) > 12 else 0.8
    return difflib.SequenceMatcher(None, a, b).ratio()


def judge(p, found):
    """found: {"title", "authors": [..], "year", "link", "source"} -> статус и пояснение."""
    ts = _sim(p["title"], found.get("title", ""))
    if ts < 0.72:
        return None
    issues, conflicts = [], []
    fy = found.get("year")
    if p["year"] and fy and abs(int(p["year"]) - int(fy)) > 1:
        issues.append(f"год в каталоге {fy}, в записи {p['year']}")
        conflicts.append({"field": "год", "entry": str(p["year"]), "catalog": str(fy)})
    if p["surname"] and found.get("authors"):
        if not any(_norm(p["surname"]) in _norm(a) for a in found["authors"]):
            issues.append(f"автор в каталоге: {', '.join(found['authors'][:3])}")
            conflicts.append({"field": "автор", "entry": p["surname"], "catalog": ", ".join(found["authors"][:3])})
    status = "ok" if not issues and ts >= 0.8 else "partial"
    return {"status": status, "source": found.get("source", ""), "link": found.get("link", ""),
            "found": {"title": found.get("title", ""), "authors": found.get("authors", [])[:4], "year": fy},
            "conflicts": conflicts, "scope": "metadata",
            "note": "; ".join(issues) or ("название совпадает не полностью" if status == "partial" else "")}


# 2.3.2: статусы для пользователя. Внутренние ok/partial/url/offline/missing остались ради кэша прошлых проверок
STD = {"ok": "verified", "partial": "partially_verified", "url": "partially_verified", "offline": "unavailable", "missing": "unverified"}
STD_NAMES = {"verified": "подтверждён", "partially_verified": "подтверждён частично", "conflict": "расхождение с каталогом",
             "unverified": "не найден", "unavailable": "каталоги недоступны"}


def std_status(r):
    """verified, partially_verified, conflict, unverified, unavailable. Конфликт метаданных важнее «частично»."""
    if not r:
        return ""
    if r.get("conflicts"):
        return "conflict"
    return STD.get(r.get("status"), "unverified")


# ---------- каталоги ----------
def _gbooks(c, q):
    r = c.get("https://www.googleapis.com/books/v1/volumes", params={"q": q, "maxResults": 5, "printType": "books"})
    out = []
    if r.status_code == 200:
        for it in (r.json().get("items") or [])[:5]:
            v = it.get("volumeInfo") or {}
            y = re.match(r"\d{4}", v.get("publishedDate") or "")
            out.append({"title": " ".join(x for x in (v.get("title"), v.get("subtitle")) if x), "authors": v.get("authors") or [],
                        "year": int(y.group()) if y else None, "link": v.get("infoLink") or "", "source": "Google Книги"})
    return out


def _openlibrary(c, isbn):
    r = c.get("https://openlibrary.org/api/books", params={"bibkeys": f"ISBN:{isbn}", "format": "json", "jscmd": "data"})
    if r.status_code != 200:
        return []
    d = (r.json() or {}).get(f"ISBN:{isbn}")
    if not d:
        return []
    y = re.search(r"\d{4}", d.get("publish_date") or "")
    return [{"title": d.get("title", ""), "authors": [a.get("name", "") for a in d.get("authors") or []],
             "year": int(y.group()) if y else None, "link": d.get("url", ""), "source": "Open Library"}]


def _crossref_doi(c, doi):
    r = c.get(f"https://api.crossref.org/works/{doi}")
    if r.status_code != 200:
        return []
    m = r.json().get("message") or {}
    return [_crossref_item(m)]


def _crossref_item(m):
    parts = ((m.get("issued") or {}).get("date-parts") or [[None]])[0]
    return {"title": " ".join(m.get("title") or []), "authors": [f"{a.get('family', '')} {a.get('given', '')}".strip() for a in m.get("author") or []],
            "year": parts[0] if parts else None, "link": m.get("URL", ""), "source": "Crossref"}


def _crossref_q(c, q):
    r = c.get("https://api.crossref.org/works", params={"query.bibliographic": q, "rows": 3})
    if r.status_code != 200:
        return []
    return [_crossref_item(m) for m in (r.json().get("message") or {}).get("items") or []]


def _openalex(c, q):
    r = c.get("https://api.openalex.org/works", params={"search": q, "per-page": 5})
    if r.status_code != 200:
        return []
    out = []
    for w in r.json().get("results") or []:
        loc = (w.get("primary_location") or {}).get("landing_page_url") or w.get("doi") or ""
        out.append({"title": w.get("title") or "", "authors": [(a.get("author") or {}).get("display_name", "") for a in w.get("authorships") or []],
                    "year": w.get("publication_year"), "link": loc, "source": "OpenAlex"})
    return out


def verify(entry, client):
    """Одна запись. client: httpx.Client (в тестах подменяется)."""
    p = parse(entry)
    tried = []

    def best(cands):
        res = [j for j in (judge(p, f) for f in cands) if j]
        res.sort(key=lambda j: (j["status"] != "ok", j["status"] != "partial"))
        return res[0] if res else None
    steps = []
    if p["doi"]:
        steps.append(("Crossref (DOI)", lambda: _crossref_doi(client, p["doi"])))
    if p["isbn"]:
        steps.append(("Google Книги (ISBN)", lambda: _gbooks(client, f"isbn:{p['isbn']}")))
        steps.append(("Open Library (ISBN)", lambda: _openlibrary(client, p["isbn"])))
    if p["title"] and len(p["title"]) > 6:
        q = f"intitle:{p['title']}" + (f" inauthor:{p['surname']}" if p["surname"] else "")
        steps.append(("Google Книги (название)", lambda: _gbooks(client, q)))
        steps.append(("OpenAlex (название)", lambda: _openalex(client, p["title"])))
        steps.append(("Crossref (название)", lambda: _crossref_q(client, f"{p['title']} {p['surname']}".strip())))
    partial = None
    for name, fn in steps:
        try:
            j = best(fn())
        except Exception as e:  # noqa: BLE001
            tried.append(f"{name}: нет связи ({type(e).__name__})")
            continue
        tried.append(name)
        if j and j["status"] == "ok":
            return {**j, "parsed": p, "tried": tried}
        if j and not partial:
            partial = j
    if partial:
        return {**partial, "parsed": p, "tried": tried}
    if p["url"]:
        try:
            r = client.get(p["url"], follow_redirects=True)
            if r.status_code < 400:
                return {"status": "url", "source": "сайт", "link": p["url"], "found": {}, "parsed": p, "tried": tried + ["ссылка"],
                        "note": "ссылка открывается; это сайт или документация, в каталогах книг такой записи нет"}
            tried.append(f"ссылка: код {r.status_code}")
        except Exception as e:  # noqa: BLE001
            tried.append(f"ссылка: не открылась ({type(e).__name__})")
    offline = tried and all("нет связи" in t for t in tried)
    return {"status": "offline" if offline else "missing", "source": "", "link": "", "found": {}, "parsed": p, "tried": tried,
            "note": "каталоги недоступны, проверка не выполнена" if offline else "ни в одном каталоге не найдено: проверьте вручную или замените"}


def verify_all(entries, proxy=None, cache=None, client=None):
    """entries: строки списка. cache: {ключ: результат}, чтобы не проверять одно и то же повторно."""
    import httpx
    cache = cache if cache is not None else {}
    own = client is None
    client = client or httpx.Client(proxy=proxy or None, timeout=15, headers=UA)
    out = []
    try:
        for e in entries:
            k = key(e)
            if k in cache and cache[k].get("status") not in ("offline",):
                out.append({**cache[k], "entry": e, "key": k})
                continue
            r = verify(e, client)
            cache[k] = r
            out.append({**r, "entry": e, "key": k})
    finally:
        if own:
            client.close()
    return out
