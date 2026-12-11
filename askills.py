"""Academic Skills: экспертные инструкции, которые приложение подклеивает к запросам при создании и проверке работ.

Где лежат:
  academic_skills/<name>/SKILL.md          встроенные (идут с приложением)
  data/academic_skills/<name>/SKILL.md     свои (перекрывают встроенные с тем же name, если прошли проверку формата)
Это не инструкции для разработчика: те в CLAUDE.md в корне репозитория.

SKILL.md: шапка между строками «---» (name, title, version, kinds, stages, needs, digest) и разделы
«Когда применять», «Когда не нужен», «Входные данные», «Алгоритм», «Критерии качества», «Типовые ошибки», «Формат результата».
digest: 2-4 строки для запросов генерации (дёшево). Для проверки берётся раздел «Критерии качества»."""
import json
import re
import time
from pathlib import Path

BUILTIN = Path(getattr(__import__("sys"), "_MEIPASS", Path(__file__).resolve().parent)) / "academic_skills"  # в .exe ресурсы во временной папке
USER_DIR = Path("data/academic_skills")   # сервер ставит DATA_DIR / "academic_skills"
LOG = Path("data/askills_route.jsonl")    # сервер ставит DATA_DIR / "askills_route.jsonl"
REQ_KEYS = ("name", "title", "version", "kinds", "stages", "digest")
REQ_SECTIONS = ("Когда применять", "Когда не нужен", "Входные данные", "Алгоритм", "Критерии качества", "Типовые ошибки", "Формат результата")
# 2.3.4: стандарт SKILL.md из ТЗ (назначение, область, вход, выход, правила, ограничения, качество, примеры, зависимости).
# Для своих навыков это рекомендация: без них навык работает, в диагностике видно предупреждение
REC_SECTIONS = ("Ограничения", "Примеры", "Зависимости")
LANGS = {"python", "csharp", "cpp", "java", "js", "pascal"}
CONTEXT_BUDGET = 6000  # символов экспертных правил в одном запросе: больше только раздувает промпт
KINDS = {"coursework", "thesis", "article", "essay", "lab", "software", "deck", "defense"}
STAGES = {"plan", "research", "write", "sources", "review", "fix", "final", "export", "defense"}

# цепочки из ТЗ 2.3.2: порядок важен, на каждом этапе берутся только навыки, у которых этот этап в stages
ROUTES = {
    # тематические навыки (расчёты, иллюстрации) стоят раньше общих: для подходящего раздела они конкретнее
    "coursework": ["research-expert", "methodology-expert", "calculations-statistics", "figures-tables", "coursework-expert",
                   "academic-writer", "anti-hallucination", "source-verification", "academic-editor", "gost-formatting",
                   "final-reviewer", "strict-professor"],
    "thesis": ["research-expert", "methodology-expert", "calculations-statistics", "figures-tables", "thesis-expert",
               "coursework-expert", "academic-writer", "anti-hallucination", "source-verification", "academic-editor",
               "gost-formatting", "final-reviewer", "strict-professor"],
    "article": ["research-expert", "methodology-expert", "calculations-statistics", "figures-tables", "academic-writer",
                "anti-hallucination", "source-verification", "originality-expert", "academic-editor", "final-reviewer"],
    "essay": ["research-expert", "academic-writer", "anti-hallucination", "source-verification", "academic-editor", "final-reviewer"],
    "lab": ["laboratory-expert", "software-engineering", "python-programming", "csharp-programming", "anti-hallucination",
            "calculations-statistics", "academic-writer", "academic-editor", "final-reviewer"],
    "software": ["software-engineering", "python-programming", "csharp-programming", "anti-hallucination", "final-reviewer"],
    "deck": ["presentation-expert", "anti-hallucination"],
    "defense": ["defense-trainer", "strict-professor"],
}
# сколько навыков максимум идёт в один запрос: больше только раздувает промпт
# на этапе написания важнее всего автор и защита от выдумок, остальные по месту
FIRST = {"write": ["academic-writer", "anti-hallucination"], "review": ["anti-hallucination", "final-reviewer"],
         ("lab", "write"): ["laboratory-expert", "software-engineering", "anti-hallucination"],
         ("software", "write"): ["software-engineering", "anti-hallucination"],
         ("deck", "write"): ["presentation-expert", "anti-hallucination"],
         ("thesis", "plan"): ["thesis-expert"]}
LIMIT = {"plan": 3, "research": 2, "write": 4, "sources": 2, "review": 4, "fix": 2, "final": 3, "export": 1, "defense": 2}


def lang_of(obj):
    """Язык кода лабы или программы по полю «язык» и расширениям файлов: python, csharp или пусто."""
    lang = str((obj or {}).get("language") or "").lower()
    names = " ".join(str(f.get("name", "")) for f in (obj or {}).get("files") or []).lower()
    if "c#" in lang or "csharp" in lang or ".cs " in names + " " or names.endswith(".cs"):
        return "csharp"
    if "python" in lang or "питон" in lang or re.search(r"\.py\b", names):
        return "python"
    return ""


_CACHE = {"at": 0, "skills": {}, "errors": {}}
# 2.3.4: выключенные навыки и импорт своих
IMPORT_MAX_FILES, IMPORT_MAX_BYTES = 40, 2 * 1024 * 1024
IMPORT_TEXT_EXT = {".md", ".txt"}  # кроме текста ничего не берём: скрипты из чужих навыков приложение не запускает и не хранит
IMPORT_DIRS = {"references", "templates", "examples"}


def disabled_path():
    return USER_DIR.parent / "askills_disabled.json"


def disabled():
    try:
        return set(json.loads(disabled_path().read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return set()


def set_enabled(name, on):
    d = disabled()
    (d.discard if on else d.add)(name)
    disabled_path().parent.mkdir(parents=True, exist_ok=True)
    import storage
    storage.write_json(disabled_path(), sorted(d))
    return sorted(d)


def import_skill(filename, data):
    """SKILL.md или zip с одной папкой навыка. Проверка формата до записи; из архива берутся только SKILL.md
    и текстовые .md/.txt в references, templates, examples. Остальное (скрипты, программы) пропускается и называется."""
    import io
    import zipfile
    files, skipped = {}, []
    low = (filename or "").lower()
    if low.endswith(".md"):
        files["SKILL.md"] = data
    elif low.endswith(".zip"):
        try:
            z = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile:
            raise ValueError("Архив повреждён")
        infos = [i for i in z.infolist() if not i.is_dir()]
        if len(infos) > IMPORT_MAX_FILES * 3:
            raise ValueError("В архиве слишком много файлов")
        names = [i.filename.replace("\\", "/") for i in infos]
        skill = [n for n in names if n.split("/")[-1] == "SKILL.md"]
        if len(skill) != 1:
            raise ValueError("В архиве должен быть ровно один SKILL.md")
        base = skill[0][: -len("SKILL.md")]
        total = 0
        for i, n in zip(infos, names):
            rel = n[len(base):] if n.startswith(base) else None
            parts = (rel or "").split("/")
            ok = rel is not None and ".." not in parts and not n.startswith("/") and ":" not in parts[0] and (
                rel == "SKILL.md" or (len(parts) == 2 and parts[0] in IMPORT_DIRS and Path(parts[1]).suffix.lower() in IMPORT_TEXT_EXT))
            if not ok:
                skipped.append(n)
                continue
            total += i.file_size
            if total > IMPORT_MAX_BYTES or len(files) >= IMPORT_MAX_FILES:
                raise ValueError("Навык слишком большой: больше 2 МБ текста или 40 файлов")
            files[rel] = z.read(i)
    else:
        raise ValueError("Нужен файл SKILL.md или zip-архив с папкой навыка")
    try:
        text = files["SKILL.md"].decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("SKILL.md должен быть в кодировке UTF-8")
    meta, err = parse(text)
    errs = [err] if err else validate(meta)
    if errs:
        raise ValueError("Формат навыка не прошёл проверку: " + "; ".join(errs))
    name = meta["name"]
    if not re.match(r"^[a-z0-9][a-z0-9-]{1,60}$", name):
        raise ValueError("name навыка: латиница, цифры и дефис, например my-skill")
    import storage
    target = USER_DIR / name
    for rel, raw in files.items():
        storage.atomic_write(target / rel, raw, keep_bak=False)
    load(force=True)
    return {"name": name, "title": meta["title"], "overrides": (BUILTIN / name / "SKILL.md").exists(), "files": len(files), "skipped": skipped}


def delete_user(name):
    """Удаляет только свой навык. Встроенный с тем же именем снова начнёт работать."""
    import shutil
    if not re.match(r"^[a-z0-9][a-z0-9-]{1,60}$", name or "") or not (USER_DIR / name / "SKILL.md").exists():
        raise FileNotFoundError(name)
    shutil.rmtree(USER_DIR / name)
    load(force=True)


def parse(text):
    """Шапка + разделы. Простой разбор без PyYAML: key: value, списки [a, b], многострочный «digest: |»."""
    m = re.match(r"\s*---\n(.*?)\n---\n(.*)\Z", text or "", re.S)
    if not m:
        return None, "нет шапки между строками ---"
    head, body = m.groups()
    meta, key = {}, None
    for line in head.split("\n"):
        if key and (line.startswith("  ") or not line.strip()):
            meta[key] += line[2:] + "\n"
            continue
        key = None
        mm = re.match(r"^([a-z_]+):\s*(.*)$", line)
        if not mm:
            continue
        k, v = mm.groups()
        if v == "|":
            meta[k], key = "", k
        elif v.startswith("[") and v.endswith("]"):
            meta[k] = [x.strip() for x in v[1:-1].split(",") if x.strip()]
        else:
            meta[k] = v.strip()
    if isinstance(meta.get("digest"), str):
        meta["digest"] = meta["digest"].strip()
    secs = {}
    for mm in re.finditer(r"^## (.+?)\n(.*?)(?=^## |\Z)", body, re.S | re.M):
        secs[mm.group(1).strip()] = mm.group(2).strip()
    meta["sections"] = secs
    return meta, ""


def validate(meta, folder=""):
    errs = [f"нет поля {k}" for k in REQ_KEYS if not meta.get(k)]
    if folder and meta.get("name") and meta["name"] != folder:
        errs.append(f"name «{meta['name']}» не совпадает с папкой «{folder}»")
    for k in ("kinds", "stages"):
        if meta.get(k) and not isinstance(meta[k], list):
            errs.append(f"{k} должен быть списком")
    errs += [f"неизвестный тип работы {k}" for k in meta.get("kinds") or [] if k not in KINDS]
    errs += [f"неизвестный этап {k}" for k in meta.get("stages") or [] if k not in STAGES]
    errs += [f"нет раздела «{s}»" for s in REQ_SECTIONS if s not in (meta.get("sections") or {})]
    if len(meta.get("digest") or "") > 700:
        errs.append("digest длиннее 700 символов: он идёт в каждый запрос")
    if not re.match(r"^\d+(\.\d+)*$", str(meta.get("version") or "")):
        errs.append("version должен быть вида 1.0")
    errs += [f"неизвестный язык {k}" for k in meta.get("langs") or [] if k not in LANGS]
    if meta.get("when"):
        try:
            re.compile(meta["when"])
        except re.error:
            errs.append("when: не регулярное выражение")
    return errs


def warnings(meta):
    """Не ошибки, а отступления от стандарта SKILL.md: навык работает, но описан неполно."""
    return [f"нет раздела «{s}»" for s in REC_SECTIONS if s not in (meta.get("sections") or {})]


def load(force=False):
    """Встроенные + свои. Свой навык с ошибками формата не перекрывает встроенный, ошибка видна в диагностике."""
    if not force and time.time() - _CACHE["at"] < 30:
        return _CACHE["skills"]
    skills, errors = {}, {}
    for origin, root in (("builtin", BUILTIN), ("user", USER_DIR)):
        if not root.exists():
            continue
        for f in sorted(root.glob("*/SKILL.md")):
            folder = f.parent.name
            try:
                meta, err = parse(f.read_text(encoding="utf-8"))
            except OSError as e:
                meta, err = None, str(e)
            errs = [err] if err else validate(meta, folder)
            if errs:
                errors[f"{origin}:{folder}"] = errs
                continue
            meta.update(origin=origin, path=str(f))
            skills[meta["name"]] = meta
    _CACHE.update(at=time.time(), skills=skills, errors=errors)
    return skills


def diagnostics():
    sk = load(force=True)
    off = disabled()
    return {"skills": [{"name": s["name"], "title": s["title"], "version": s["version"], "origin": s["origin"],
                        "kinds": s["kinds"], "stages": s["stages"], "enabled": s["name"] not in off,
                        "purpose": (s.get("sections") or {}).get("Когда применять", "")[:400],
                        "limits": (s.get("sections") or {}).get("Ограничения", "")[:400], "needs": s.get("needs") or [],
                        "langs": s.get("langs") or [], "warnings": warnings(s),
                        "overrides": s["origin"] == "user" and (BUILTIN / s["name"] / "SKILL.md").exists()} for s in sk.values()],
            "errors": [{"skill": k, "errors": v} for k, v in _CACHE["errors"].items()],
            "routes": ROUTES, "log": tail(20)}


def kind_of(obj, what="project"):
    """Тип работы приложения → тип для маршрутизации."""
    if what == "lab":
        return "lab"
    if what == "deck":
        return "deck"
    wt = (obj or {}).get("work_type", "").lower()
    if "выпускн" in wt or "диплом" in wt or "вкр" in wt:
        return "thesis"
    if "курсов" in wt:
        return "coursework"
    if "стать" in wt:
        return "article"
    if (obj or {}).get("files") and re.search(r"программ|проект|разработк", (obj or {}).get("topic", ""), re.I) and "курсов" not in wt:
        return "software"
    return "essay"


def route(kind, stage, ctx=None):
    """Какие навыки нужны на этом этапе и почему. ctx: has_code, has_data и т.п. уточняют выбор."""
    ctx = ctx or {}
    sk = load()
    off = disabled()
    out = []
    chain = ROUTES.get(kind, [])
    first = [n for n in FIRST.get((kind, stage), FIRST.get(stage, [])) if n in chain]
    # свои навыки с новыми именами встают сразу после обязательных: пользователь добавил их намеренно
    own = sorted(n for n, x in sk.items() if x.get("origin") == "user" and n not in chain and kind in x["kinds"])
    for name in first + own + [n for n in chain if n not in first]:
        s = sk.get(name)
        if not s or name in off or stage not in s["stages"] or (kind != "defense" and kind not in s["kinds"]):
            continue
        if name == "methodology-expert" and stage == "write" and not re.search(r"метод|практич|эксперимент|исследован|расч[её]т", ctx.get("heading", ""), re.I):
            continue
        if name == "software-engineering" and kind == "lab" and not ctx.get("has_code", True):
            continue
        if name == "originality-expert" and not ctx.get("has_plagiat"):
            continue
        if s.get("langs") and ctx.get("lang", "") not in s["langs"]:
            continue  # навык языка программирования только для своего языка
        if s.get("when") and stage == "write" and not re.search(s["when"], ctx.get("heading", "") + " " + ctx.get("hint", ""), re.I):
            continue  # тематический навык только для подходящего раздела
        why = {"plan": "планирование", "research": "работа с литературой", "write": "написание", "sources": "список литературы",
               "review": "проверка", "fix": "исправление", "final": "финальная проверка", "export": "оформление",
               "defense": "защита"}[stage]
        out.append((s, f"{s['title']}: этап «{why}», тип «{kind}»" + (" (свой навык)" if s.get("origin") == "user" else "")))
        if len(out) >= LIMIT.get(stage, 3):
            break
    return out


def log_route(kind, stage, picked, doc=""):
    """Журнал маршрутизации: что выбрано и почему. Без текста работы, ключей и личных данных."""
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        rec = {"ts": int(time.time()), "kind": kind, "stage": stage, "doc": str(doc)[:40],
               "skills": [{"name": s["name"], "version": s["version"], "why": why} for s, why in picked]}
        lines = LOG.read_text(encoding="utf-8").splitlines()[-499:] if LOG.exists() else []
        lines.append(json.dumps(rec, ensure_ascii=False))
        LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError:
        pass


def tail(n=20):
    try:
        return [json.loads(x) for x in LOG.read_text(encoding="utf-8").splitlines()[-n:]][::-1]
    except (OSError, ValueError):
        return []


def digest_block(kind, stage, ctx=None, doc="", log=True):
    """Короткий блок для запросов генерации."""
    picked = route(kind, stage, ctx)
    if not picked:
        return ""
    if log:
        log_route(kind, stage, picked, doc)
    lines, size = [], 0
    for s, _ in picked:
        line = f"[{s['title']}] " + " ".join(s["digest"].split())
        if size + len(line) > CONTEXT_BUDGET:
            break
        lines.append(line)
        size += len(line)
    return ("Экспертные правила (Academic Skills). Если правило расходится с методичкой или требованиями преподавателя, "
            "выполняй методичку:\n" + "\n".join(lines))


def review_block(kind, ctx=None, doc="", stage="review", log=True):
    """Для проверки: критерии качества и типовые ошибки выбранных навыков."""
    picked = route(kind, stage, ctx)
    if not picked:
        return ""
    if log:
        log_route(kind, stage, picked, doc)
    parts = []
    for s, _ in picked:
        sec = s["sections"]
        part = f"[{s['title']}]\nКритерии:\n{sec.get('Критерии качества', '')}\nТиповые ошибки:\n{sec.get('Типовые ошибки', '')}"
        if sum(len(x) for x in parts) + len(part) > CONTEXT_BUDGET * 2:
            break
        parts.append(part)
    return "Проверяй по критериям экспертов (Academic Skills). Методичка важнее этих критериев:\n" + "\n\n".join(parts)
