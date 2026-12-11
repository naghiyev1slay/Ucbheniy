"""Источники из научных баз без веб-поиска: OpenAlex (официальный открытый API) и КиберЛенинка.
У каждой записи настоящая ссылка или DOI, а запись по ГОСТ Р 7.0.100 собирается здесь, без модели."""
import html
import re
import time

import httpx

UA = {"User-Agent": "UchebnyPisatel/1.8 (study app)"}


def _clean(t):
    return html.unescape(re.sub(r"<[^>]+>", "", str(t or ""))).strip()


def _initials(names):
    return " ".join(n[0].upper() + "." for n in names if n and n[0].isalpha())


def author_gost(name, surname_first=False):
    """«Иван Иванович Иванов» или «Иванов Иван Иванович» -> («Иванов, И. И.», «И. И. Иванов»)."""
    parts = [p for p in re.split(r"[\s,]+", _clean(name)) if p]
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], parts[0]
    if surname_first:
        sur, rest = parts[0], parts[1:]
    else:
        sur, rest = parts[-1], parts[:-1]
    ini = _initials(rest)
    return f"{sur}, {ini}", f"{ini} {sur}"


def gost_entry(w, today=None):
    """Запись для списка литературы по ГОСТ Р 7.0.100-2018 (статья из журнала или электронный ресурс)."""
    today = today or time.strftime("%d.%m.%Y")
    authors = w.get("authors") or []
    sf = w.get("surname_first", False)
    head, tail = "", ""
    if authors:
        conv = [author_gost(a, sf) for a in authors[:4]]
        head = conv[0][0] + " "
        tail = " / " + ", ".join(c[1] for c in conv[:3]) + (" [и др.]" if len(authors) > 3 else "")
    out = f"{head}{w['title'].rstrip('.')}{tail}"
    if w.get("journal"):
        out += f" // {w['journal']}"
    if w.get("year"):
        out += f". – {w['year']}"
    if w.get("volume"):
        out += f". – Т. {w['volume']}"
    if w.get("issue"):
        out += f", № {w['issue']}" if w.get("volume") else f". – № {w['issue']}"
    if w.get("pages"):
        out += f". – С. {w['pages']}"
    if w.get("doi"):
        out += f". – DOI {w['doi']}"
    if w.get("url"):
        out += f". – URL: {w['url']} (дата обращения: {today}). – Текст : электронный"
    return out + "."


def openalex(query, n=15, since=None, lang_ru=True, proxy=None):
    params = {"search": query, "per-page": min(50, n), "select": "id,display_name,publication_year,doi,authorships,primary_location,biblio,language"}
    flt = []
    if lang_ru:
        flt.append("language:ru")
    if since:
        flt.append(f"from_publication_date:{since}-01-01")
    if flt:
        params["filter"] = ",".join(flt)
    with httpx.Client(proxy=proxy or None, timeout=20, headers=UA) as c:
        r = c.get("https://api.openalex.org/works", params=params)
        r.raise_for_status()
        out = []
        for w in r.json().get("results") or []:
            loc = w.get("primary_location") or {}
            src = loc.get("source") or {}
            bib = w.get("biblio") or {}
            pages = "–".join(x for x in (bib.get("first_page"), bib.get("last_page")) if x)
            doi = (w.get("doi") or "").replace("https://doi.org/", "")
            title = _clean(w.get("display_name"))
            if not title:
                continue
            out.append({"title": title, "year": w.get("publication_year"), "doi": doi,
                        "authors": [_clean((a.get("author") or {}).get("display_name")) for a in w.get("authorships") or []],
                        "journal": _clean(src.get("display_name")), "volume": bib.get("volume") or "", "issue": bib.get("issue") or "",
                        "pages": pages, "url": loc.get("landing_page_url") or (f"https://doi.org/{doi}" if doi else ""),
                        "base": "OpenAlex"})
        return out


def cyberleninka(query, n=15, proxy=None):
    """У КиберЛенинки нет официального API, это поиск, которым пользуется сам сайт. Сломается: просто вернём пусто."""
    with httpx.Client(proxy=proxy or None, timeout=20, headers=UA | {"Content-Type": "application/json"}) as c:
        r = c.post("https://cyberleninka.ru/api/search", json={"mode": "articles", "q": query, "size": min(50, n), "from": 0})
        r.raise_for_status()
        out = []
        for a in r.json().get("articles") or []:
            title = _clean(a.get("name"))
            if not title:
                continue
            link = a.get("link") or ""
            authors = a.get("authors") or []
            if isinstance(authors, str):
                authors = [x for x in re.split(r",\s*", authors) if x]
            out.append({"title": title, "year": a.get("year"), "doi": "", "authors": [_clean(x) for x in authors],
                        "surname_first": True, "journal": _clean(a.get("journal")), "volume": "", "issue": "", "pages": "",
                        "url": ("https://cyberleninka.ru" + link) if link.startswith("/") else link,
                        "annotation": _clean(a.get("annotation"))[:300], "base": "КиберЛенинка"})
        return out


S2_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
S2_ATTRIBUTION = "Данные о публикациях: Semantic Scholar (semanticscholar.org)"


def semantic_scholar(query, n=15, since=None, proxy=None, client=None):
    """Semantic Scholar Graph API (2.3.3). Уходит только текст запроса. Условия API требуют указывать источник данных:
    в интерфейсе подпись S2_ATTRIBUTION. Без ключа запросы общие для всех пользователей и могут упереться в лимит."""
    params = {"query": query, "limit": min(50, n), "fields": "title,year,authors,externalIds,venue,url,abstract,journal"}
    if since:
        params["year"] = f"{since}-"
    own = client is None
    c = client or httpx.Client(proxy=proxy or None, timeout=20, headers=UA)
    try:
        r = c.get(S2_URL, params=params)
        if getattr(r, "status_code", 200) == 429:
            raise RuntimeError("Semantic Scholar: слишком много запросов, попробуй через минуту")
        r.raise_for_status() if hasattr(r, "raise_for_status") else None
        out = []
        for w in (r.json() or {}).get("data") or []:
            title = _clean(w.get("title"))
            if not title:
                continue
            ids = w.get("externalIds") or {}
            doi = ids.get("DOI") or ""
            j = w.get("journal") or {}
            out.append({"title": title, "year": w.get("year"), "doi": doi, "authors": [_clean(a.get("name")) for a in w.get("authors") or []],
                        "journal": _clean(j.get("name") or w.get("venue")), "volume": j.get("volume") or "", "issue": "",
                        "pages": (j.get("pages") or "").strip(), "url": w.get("url") or (f"https://doi.org/{doi}" if doi else ""),
                        "annotation": _clean(w.get("abstract"))[:300], "base": "Semantic Scholar"})
        return out
    finally:
        if own:
            c.close()


def _key(t):
    return re.sub(r"[^\wа-яё]+", "", t.lower())[:80]


def search(queries, n=30, since=None, proxy=None, bases=("cyberleninka", "openalex"), lang_ru=True):
    """Ищет по нескольким запросам в выбранных базах, убирает повторы. Возвращает (записи, ошибки)."""
    found, seen, errors = [], set(), []
    for q in [q for q in queries if q.strip()][:4]:
        fns = {"cyberleninka": ("КиберЛенинка", lambda q=q: cyberleninka(q, 12, proxy)),
               "openalex": ("OpenAlex", lambda q=q: openalex(q, 12, since, lang_ru, proxy)),
               "s2": ("Semantic Scholar", lambda q=q: semantic_scholar(q, 12, since, proxy))}
        for name, fn in (fns[b] for b in bases if b in fns):
            try:
                rows = fn()
            except Exception as e:  # noqa: BLE001
                errors.append(f"{name}: {type(e).__name__}")
                continue
            for w in rows:
                k = _key(w["title"])
                if k in seen or (since and w.get("year") and int(w["year"]) < int(since)):
                    continue
                seen.add(k)
                w["gost"] = gost_entry(w)
                found.append(w)
    return found[:n], sorted(set(errors))
