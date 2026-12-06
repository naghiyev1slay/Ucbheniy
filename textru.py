"""Проверка уникальности через API text.ru (https://api.text.ru/doc/api/ru): нужен свой ключ (userkey).
Текст отправляется частями, результат опрашивается, совпавшие слова превращаются в куски текста,
которые дальше привязываются к абзацам так же, как при импорте отчёта Антиплагиата."""
import json
import re

import httpx

API = "https://api.text.ru/post"
PART = 40000  # длинная работа уходит частями: слишком большой текст text.ru отклоняет (ошибка 13)


class TextRuError(Exception):
    pass


def _post(data, proxy=None):
    with httpx.Client(proxy=proxy or None, timeout=60) as c:
        r = c.post(API, data=data)
        r.raise_for_status()
        return r.json()


def split_parts(text, size=PART):
    parts, cur = [], ""
    for par in text.split("\n"):
        if len(cur) + len(par) + 1 > size and cur:
            parts.append(cur)
            cur = ""
        cur += par + "\n"
    if cur.strip():
        parts.append(cur)
    return parts


def submit(text, key, proxy=None):
    uids = []
    for part in split_parts(text):
        j = _post({"userkey": key, "text": part, "copying": "noadd"}, proxy)
        if j.get("error_code"):
            raise TextRuError(f"text.ru: {j.get('error_desc') or j['error_code']}")
        uids.append(j["text_uid"])
    return uids


def result(uid, key, proxy=None):
    """None, пока проверка не закончена (код 81 или 181). Иначе словарь с уникальностью, адресами и кусками."""
    j = _post({"userkey": key, "uid": uid, "jsonvisible": "detail"}, proxy)
    code = str(j.get("error_code") or "")
    if code[-2:] == "81":
        return None
    if code:
        raise TextRuError(f"text.ru: {j.get('error_desc') or code}")
    rj = j.get("result_json") or "{}"
    rj = json.loads(rj) if isinstance(rj, str) else rj
    words = (rj.get("clear_text") or "").split()
    marked = set()
    urls = []
    for u in rj.get("urls") or []:
        idx = [int(x) for x in re.findall(r"\d+", str(u.get("words") or ""))]
        marked.update(idx)
        urls.append({"url": u.get("url", ""), "plagiat": float(u.get("plagiat") or 0)})
    frags, run = [], []
    for i in range(len(words)):
        if i in marked:
            run.append(words[i])
        elif run:
            if len(run) >= 5:
                frags.append(" ".join(run))
            run = []
    if len(run) >= 5:
        frags.append(" ".join(run))
    return {"unique": float(j.get("text_unique") or rj.get("unique") or 0), "urls": urls, "fragments": frags, "words": len(words)}
