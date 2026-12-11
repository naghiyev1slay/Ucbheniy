"""Комплект лабораторной: инструкция «Как запустить» по шаблону из того, что реально лежит в архиве,
файл «Подготовка к защите.txt» из меток сложности в коде и проверка комплекта перед упаковкой.
Инструкцию модель не пишет: шаблон не ошибается в именах файлов и командах."""
import re
from pathlib import PurePosixPath

MARK_RE = re.compile(r"\[(легко|средне|сложно)(?:\s*[:,]\s*([^\]\n]{0,160}))?\]", re.I)
COMMENT_PREFIX = re.compile(r"^\s*(#|//|--|;|/\*+|\*|<!--|')\s?")


def _names(files):
    return [str(f.get("name") or "") for f in files]


def entry_python(files):
    names = [n for n in _names(files) if n.endswith(".py")]
    for pref in ("main.py", "app.py", "run.py", "server.py"):
        hit = next((n for n in names if PurePosixPath(n).name == pref), None)
        if hit:
            return hit
    with_main = [f["name"] for f in files if f["name"].endswith(".py") and "__main__" in (f.get("content") or "")]
    return (with_main or names or [""])[0]


def run_instructions(paths, files=None, title=""):
    """paths: имена файлов в архиве кода. Возвращает текст инструкции или пусто, если запускать нечего."""
    files = files or []
    low = [p.lower() for p in paths]
    out = [f"Как запустить{': ' + title if title else ''}", ""]
    sln = next((p for p in paths if p.lower().endswith(".sln")), None)
    csproj = next((p for p in paths if p.lower().endswith(".csproj")), None)
    if sln or csproj:
        if sln:
            out += [f"1. Открой файл «{PurePosixPath(sln).name}» в Visual Studio.", "2. Нажми Ctrl+F5 (запуск без отладки)."]
        out += ["", "Без Visual Studio: открой папку с файлом .csproj в терминале и выполни", "   dotnet run",
                "Нужен .NET SDK: https://dotnet.microsoft.com/download"]
        return "\n".join(out)
    if any(p.endswith(".py") for p in low):
        entry = entry_python([f for f in files if f.get("name") in paths] or [{"name": p, "content": ""} for p in paths])
        if any(PurePosixPath(p).name == "requirements.txt" for p in low):
            out += ["1. Установи библиотеки:", "   pip install -r requirements.txt", "2. Запусти программу:", f"   python {entry}"]
        else:
            out += ["Запусти программу командой:", f"   python {entry}"]
        out += ["", "Нужен Python 3.10 или новее: https://www.python.org/downloads/"]
        return "\n".join(out)
    cpp = [p for p in paths if p.lower().endswith((".cpp", ".cc", ".cxx", ".c"))]
    if cpp:
        comp = "gcc" if all(p.lower().endswith(".c") for p in cpp) else "g++"
        srcs = " ".join(PurePosixPath(p).name for p in cpp)
        out += ["Собери и запусти:", f"   {comp} {srcs} -o program", "   ./program        (в Windows: program.exe)",
                "", "Или открой файлы в Visual Studio или Code::Blocks и нажми «Собрать и запустить»."]
        return "\n".join(out)
    java = [p for p in paths if p.lower().endswith(".java")]
    if java:
        main = next((p for p in java if "main" in PurePosixPath(p).stem.lower()), java[0])
        out += ["Собери и запусти:", "   javac *.java", f"   java {PurePosixPath(main).stem}"]
        return "\n".join(out)
    html = next((p for p in paths if p.lower().endswith(".html")), None)
    if html:
        out += [f"Открой файл «{PurePosixPath(html).name}» в браузере (двойной щелчок)."]
        return "\n".join(out)
    nb = next((p for p in paths if p.lower().endswith(".ipynb")), None)
    if nb:
        out += [f"Открой «{PurePosixPath(nb).name}» в Jupyter или VS Code и выполни ячейки по порядку."]
        return "\n".join(out)
    return ""


def defense_notes(files):
    """Метки [легко], [средне], [сложно] в комментариях кода переносятся в отдельный файл, а из кода убираются.
    Возвращает (очищенные файлы, текст «Подготовки к защите» или пусто)."""
    rows, cleaned = [], []
    for f in files:
        content = f.get("content") or ""
        if not MARK_RE.search(content):
            cleaned.append(f)
            continue
        lines = content.split("\n")
        for i, ln in enumerate(lines):
            m = MARK_RE.search(ln)
            if not m:
                continue
            block = MARK_RE.sub("", ln)
            block = COMMENT_PREFIX.sub("", block).strip(" -—:*/#") or "блок"
            q = (m.group(2) or "").strip()
            rows.append((m.group(1).lower(), f["name"], i + 1, block, q))
            lines[i] = re.sub(r"\s*" + MARK_RE.pattern, "", ln, flags=re.I).rstrip()
        cleaned.append(dict(f, content="\n".join(lines)))
    if not rows:
        return cleaned, ""
    order = {"сложно": 0, "средне": 1, "легко": 2}
    rows.sort(key=lambda r: (order.get(r[0], 3), r[1], r[2]))
    out = ["Подготовка к защите", "", "Какие места кода сложные и что про них могут спросить.", ""]
    for lvl, name, line, block, q in rows:
        out.append(f"[{lvl}] {name}, строка {line}: {block}")
        if q:
            out.append(f"    Могут спросить: {q}")
    return cleaned, "\n".join(out) + "\n"


def kit_check(has_code, has_report, has_instr, shots, has_task, need_shot=True):
    """Чек-лист перед упаковкой: красным только то, чего не хватает."""
    items = [("Код программы", has_code, "нет файлов программы"),
             ("Отчёт Word", has_report, "отчёт ещё не написан: шаг «Отчёт»"),
             ("Инструкция «Как запустить»", has_instr or not has_code, "не понял, как запускать: нет .sln, .py или .cpp"),
             ("Скриншот запуска", bool(shots) or not need_shot, "нет снимка: запусти программу во вкладке «Код»"),
             ("Текст задания", has_task, "задание не сохранено вместе с работой")]
    return [{"item": n, "ok": bool(ok), "why": "" if ok else why} for n, ok, why in items]
