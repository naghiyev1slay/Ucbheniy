"""Материалы из скиллов Claude для редактуры и перевода.

Сами файлы в код приложения не входят: у репозитория автора нет лицензии на распространение. Кнопка в «Настройках»
скачивает оригинальные .md с GitHub автора в data/skills, и дальше они используются только на этом компьютере.
Перед запросом из них выбираются куски, подходящие к тексту: целиком в каждый запрос они не идут.
"""
import json
import math
import re
import time
from pathlib import Path

REPO = "miolamio/claude-skills"
RAW = f"https://raw.githubusercontent.com/{REPO}/main/"
PAGE = f"https://github.com/{REPO}"

# какие файлы берём. typography.md не берём: там правила про длинные тире, а в приложении свои настройки типографики
SKILLS = {
    "ru-editor": {
        "title": "Редактор русского текста (ru-editor)",
        "use": "при переписывании: штампы ИИ, вводный мусор, заумь, канцелярит, примеры «до и после»",
        "files": ["references/ai-markers-ru.md", "references/informational-style.md", "references/pretentious-words.md",
                  "references/editing-examples.md"],
        "must": ["references/ai-markers-ru.md"],
    },
    "en-ru-translator-adv": {
        "title": "Переводчик с английского (en-ru-translator-adv)",
        "use": "при переводе английских источников: кальки, ложные друзья переводчика, термины, примеры",
        "files": ["SKILL.md", "references/anti-patterns.md", "references/glossary-strategy.md", "references/examples.md",
                  "references/informational-style.md"],
        "must": ["references/anti-patterns.md"],
    },
}
# куски про типографику и тире пропускаем в любом файле: у приложения свои правила
SKIP_HEAD = re.compile(r"тире|dash|кавычк|quot|типограф|typograph|буква «?ё|letter «?ё|emoji|эмодзи", re.I)
DIR = Path("data/skills")  # сервер ставит DATA_DIR / "skills"


def _meta_path(name):
    return DIR / name / "meta.json"


def status():
    out = []
    for name, sk in SKILLS.items():
        meta = {}
        try:
            meta = json.loads(_meta_path(name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        out.append({"id": name, "title": sk["title"], "use": sk["use"], "have": bool(meta.get("files")),
                    "date": meta.get("date", ""), "bytes": meta.get("bytes", 0), "url": f"{PAGE}/tree/main/{name}"})
    return out


def download(name, proxy=None):
    """Скачивает файлы скилла с GitHub автора. Возвращает число файлов и байт."""
    import httpx
    sk = SKILLS[name]
    got, size = [], 0
    with httpx.Client(proxy=proxy or None, timeout=40, follow_redirects=True) as c:
        for f in sk["files"]:
            r = c.get(RAW + f"{name}/{f}")
            if r.status_code != 200:
                raise RuntimeError(f"GitHub не отдал {name}/{f}: код {r.status_code}")
            t = r.text
            if len(t) > 400_000:
                raise RuntimeError(f"{name}/{f} подозрительно большой")
            dst = DIR / name / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(t, encoding="utf-8")
            got.append(f)
            size += len(t.encode("utf-8"))
    _meta_path(name).write_text(json.dumps({"date": time.strftime("%Y-%m-%d %H:%M"), "files": got, "bytes": size,
                                            "source": f"{PAGE}/tree/main/{name}"}, ensure_ascii=False), encoding="utf-8")
    _CACHE.pop(name, None)
    return {"files": len(got), "bytes": size}


def remove(name):
    import shutil
    shutil.rmtree(DIR / name, ignore_errors=True)
    _CACHE.pop(name, None)


# ---------- нарезка и подбор ----------
_CACHE = {}


def _split(file, text, limit=2600):
    """Куски по заголовкам ## и ### (в примерах только ##, чтобы «до» и «после» не разъезжались); мелкие куски
    склеиваются с соседними, слишком длинные делятся по абзацам."""
    depth = 2 if "example" in file else 3
    text = re.sub(r"^---\n.*?\n---\n", "", text, flags=re.S)  # служебная шапка SKILL.md
    parts, head, buf = [], "", []

    def flush():
        body = "\n".join(buf).strip()
        if body and not SKIP_HEAD.search(head):
            while len(body) > limit:
                cut = body.rfind("\n\n", 0, limit)
                cut = cut if cut > limit // 3 else limit
                parts.append({"file": file, "head": head, "text": body[:cut].strip()})
                body = body[cut:].strip()
            if body:
                parts.append({"file": file, "head": head, "text": body})
    for line in text.split("\n"):
        if re.match(r"^#{1,%d} " % depth, line):
            flush()
            head, buf = line.lstrip("# ").strip(), [line]
        else:
            buf.append(line)
    flush()
    merged = []
    for c in parts:
        if merged and len(merged[-1]["text"]) < 900 and len(merged[-1]["text"]) + len(c["text"]) <= limit:
            merged[-1]["text"] += "\n\n" + c["text"]
        else:
            merged.append(dict(c))
    return merged


def chunks(name):
    if name in _CACHE:
        return _CACHE[name]
    out = []
    for f in SKILLS[name]["files"]:
        p = DIR / name / f
        if p.exists():
            out += _split(f, p.read_text(encoding="utf-8"))
    _CACHE[name] = out
    return out


def _words(s):
    return [w[:6] for w in re.findall(r"[а-яёa-z]{4,}", s.lower())]


def pick(name, query, budget=7000):
    """Куски под конкретный текст: сначала обязательный файл (до половины бюджета), потом самые похожие по словам."""
    cs = chunks(name)
    if not cs:
        return []
    must = set(SKILLS[name].get("must") or [])
    df = {}
    for c in cs:
        for w in set(_words(c["head"] + " " + c["text"])):
            df[w] = df.get(w, 0) + 1
    q = set(_words(query))
    n = len(cs)

    def score(c):
        ws = set(_words(c["head"] + " " + c["text"]))
        return sum(math.log(1 + n / df[w]) for w in q & ws) / math.sqrt(1 + len(ws) / 60)
    chosen, used = [], 0
    for c in [c for c in cs if c["file"] in must]:
        if used + len(c["text"]) > budget // 2:
            break
        chosen.append(c)
        used += len(c["text"])
    for c in sorted((c for c in cs if c not in chosen), key=score, reverse=True):
        if used + len(c["text"]) > budget:
            continue
        chosen.append(c)
        used += len(c["text"])
    order = {id(c): i for i, c in enumerate(cs)}
    return sorted(chosen, key=lambda c: order[id(c)])


def block(name, query, budget=7000, academic=True):
    """Готовый блок для системного промпта или пустая строка, если материалов нет."""
    cs = pick(name, query, budget)
    if not cs:
        return ""
    rules = ["Правила о тире, кавычках, букве «ё» и эмодзи из этих материалов не применяй: типографику задают правила стиля выше."]
    if academic:
        rules.append("Это учебная научная работа. Из материалов не бери требования писать от первого лица, разговорно и только "
                     "активным залогом: обороты «в работе рассмотрено», «был разработан», термины и точные формулировки допустимы. "
                     "Бери борьбу со штампами ИИ, вводными словами без смысла, заумью, пустыми оценками и лишним канцеляритом.")
    body = "\n\n".join(f"[{c['file']} · {c['head']}]\n{c['text']}" for c in cs)
    return (f"Справочные материалы ({SKILLS[name]['title']}, источник {PAGE}). Используй их как свод примеров и правил.\n"
            + "\n".join(rules) + f"\n<материалы>\n{body}\n</материалы>")
