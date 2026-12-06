"""Код лабораторных и курсовых: запуск C# через dotnet, проект Visual Studio, снимок окна программы,
листинги картинками и пошаговая трассировка Python для «визуального отладчика»."""
import io
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

IS_WIN = sys.platform.startswith("win")
NO_WINDOW = 0x08000000 if IS_WIN else 0


def safe_env():
    """Программе лабы не нужны ключи и секреты из окружения."""
    return {k: v for k, v in os.environ.items() if not re.search(r"(KEY|TOKEN|SECRET|PASSWORD|ANTHROPIC|OPENAI)", k, re.I)}


def lang_of(files, language=""):
    lang = (language or "").lower()
    names = [f["name"].lower() for f in files or []]
    if "c#" in lang or "csharp" in lang or any(n.endswith((".cs", ".xaml")) for n in names):
        return "csharp"
    if "python" in lang or any(n.endswith(".py") for n in names):
        return "python"
    return ""


# ---------- C# ----------
_SDK_CACHE = {"t": 0, "v": []}


def dotnet_sdks():
    """Установленные .NET SDK: ['8.0.404', ...]. Пусто, если dotnet не установлен. Кэш на 5 минут."""
    if time.time() - _SDK_CACHE["t"] < 300:
        return _SDK_CACHE["v"]
    _SDK_CACHE.update(t=time.time(), v=_dotnet_sdks())
    return _SDK_CACHE["v"]


def _dotnet_sdks():
    exe = shutil.which("dotnet")
    if not exe:
        return []
    try:
        r = subprocess.run([exe, "--list-sdks"], capture_output=True, text=True, timeout=20, creationflags=NO_WINDOW)
    except Exception:  # noqa: BLE001
        return []
    return [ln.split()[0] for ln in r.stdout.splitlines() if ln.strip() and ln[0].isdigit()]


def target_framework(sdks=None):
    sdks = sdks if sdks is not None else dotnet_sdks()
    majors = sorted({int(v.split(".")[0]) for v in sdks if v.split(".")[0].isdigit()}, reverse=True)
    return f"net{majors[0]}.0" if majors else "net8.0"


def csharp_kind(files):
    text = "\n".join(f["content"] for f in files if f["name"].lower().endswith((".cs", ".xaml")))
    if any(f["name"].lower().endswith(".xaml") for f in files) or re.search(r"System\.Windows\.Controls|:\s*Window\b", text):
        return "wpf"
    if "System.Windows.Forms" in text or re.search(r":\s*Form\b", text):
        return "winforms"
    return "console"


TR = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюя", ["a", "b", "v", "g", "d", "e", "e", "zh", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r",
                                                   "s", "t", "u", "f", "kh", "ts", "ch", "sh", "sch", "", "y", "", "e", "yu", "ya"]))


def project_name(title):
    """Имя проекта Visual Studio латиницей: «ЛР 3 Массивы» -> «LR3_Massivy»."""
    t = "".join(TR.get(ch.lower(), ch).capitalize() if ch.isupper() else TR.get(ch, ch) for ch in (title or ""))
    words = [w for w in re.split(r"[^A-Za-z0-9]+", t) if w]
    n = "_".join([words[0] + (words[1] if len(words) > 1 and words[1].isdigit() else "")] + words[2 if len(words) > 1 and words[1].isdigit() else 1:]) if words else ""
    n = n[:40].strip("_")
    return n if n and n[0].isalpha() else ("Lab" + n if n else "Lab")


def csproj(kind="console", tfm="net8.0"):
    win = kind in ("winforms", "wpf")
    props = [f"<OutputType>{'WinExe' if win else 'Exe'}</OutputType>",
             f"<TargetFramework>{tfm}{'-windows' if win else ''}</TargetFramework>",
             "<ImplicitUsings>enable</ImplicitUsings>", "<Nullable>disable</Nullable>", "<LangVersion>latest</LangVersion>"]
    if kind == "winforms":
        props.append("<UseWindowsForms>true</UseWindowsForms>")
    if kind == "wpf":
        props.append("<UseWPF>true</UseWPF>")
    return ('<Project Sdk="Microsoft.NET.Sdk">\n\n  <PropertyGroup>\n    ' + "\n    ".join(props) +
            "\n  </PropertyGroup>\n\n</Project>\n")


def solution(name, proj_guid=None):
    """Файл .sln для Visual Studio 2022: папка открывается двойным щелчком, как у одногруппников."""
    pg = (proj_guid or str(uuid.uuid4())).upper()
    sg = str(uuid.uuid4()).upper()
    cs_type = "9A19103F-16F7-4668-BE54-9A1E7A4F7556"  # SDK-проект C#
    return (
        "\ufeff\nMicrosoft Visual Studio Solution File, Format Version 12.00\n# Visual Studio Version 17\n"
        "VisualStudioVersion = 17.0.31903.59\nMinimumVisualStudioVersion = 10.0.40219.1\n"
        f'Project("{{{cs_type}}}") = "{name}", "{name}\\{name}.csproj", "{{{pg}}}"\nEndProject\n'
        "Global\n\tGlobalSection(SolutionConfigurationPlatforms) = preSolution\n"
        "\t\tDebug|Any CPU = Debug|Any CPU\n\t\tRelease|Any CPU = Release|Any CPU\n\tEndGlobalSection\n"
        "\tGlobalSection(ProjectConfigurationPlatforms) = postSolution\n"
        f"\t\t{{{pg}}}.Debug|Any CPU.ActiveCfg = Debug|Any CPU\n\t\t{{{pg}}}.Debug|Any CPU.Build.0 = Debug|Any CPU\n"
        f"\t\t{{{pg}}}.Release|Any CPU.ActiveCfg = Release|Any CPU\n\t\t{{{pg}}}.Release|Any CPU.Build.0 = Release|Any CPU\n"
        "\tEndGlobalSection\n\tGlobalSection(SolutionProperties) = preSolution\n\t\tHideSolutionNode = FALSE\n\tEndGlobalSection\n"
        f"\tGlobalSection(ExtensibilityGlobals) = postSolution\n\t\tSolutionGuid = {{{sg}}}\n\tEndGlobalSection\nEndGlobal\n")


def vs_files(files, title):
    """Раскладка «как в Visual Studio»: Имя.sln рядом с папкой Имя/ с .csproj и исходниками.
    Возвращает список (относительный путь, текст). Свои .sln/.csproj из ответа модели заменяются нашими."""
    name = project_name(title)
    kind = csharp_kind(files)
    out = [(f"{name}.sln", solution(name)), (f"{name}/{name}.csproj", csproj(kind, target_framework()))]
    for f in files:
        n = f["name"].replace("\\", "/")
        if n.lower().endswith((".sln", ".csproj")):
            continue
        out.append((f"{name}/{n}", f["content"]))
    return out


BOOT_CS = r'''// служебный файл запуска «Учебного писателя»: UTF-8 в консоли и эхо ввода на картинке. В проект и листинг не попадает
using System.Runtime.CompilerServices;
using System.Text;
internal static class __UwBoot {
    [ModuleInitializer]
    internal static void Init() {
        try {
            Console.OutputEncoding = new UTF8Encoding(false);
            Console.InputEncoding = new UTF8Encoding(false);
            if (Console.IsInputRedirected) Console.SetIn(new __Echo(Console.In));
        } catch { }
    }
}
internal sealed class __Echo : System.IO.TextReader {
    private readonly System.IO.TextReader _r;
    public __Echo(System.IO.TextReader r) { _r = r; }
    public override string ReadLine() {
        var s = _r.ReadLine();
        if (s == null) throw new System.IO.EndOfStreamException("программа ждёт ввод, а входные данные закончились");
        Console.Out.WriteLine(s);
        return s;
    }
    public override int Read() { int c = _r.Read(); if (c >= 0) Console.Out.Write((char)c); return c; }
    public override int Peek() => _r.Peek();
}
'''


def _decode(b):
    if isinstance(b, str):
        return b
    for enc in ("utf-8", "cp866", "cp1251"):
        try:
            return (b or b"").decode(enc)
        except UnicodeDecodeError:
            continue
    return (b or b"").decode("utf-8", "replace")


def run_csharp(files, stdin="", timeout=20, work=None, capture_gui=True):
    """Собирает и запускает решение на C#. Нужен .NET SDK (dotnet). Папка work сохраняется между запусками,
    поэтому повторная сборка быстрее."""
    exe = shutil.which("dotnet")
    if not exe:
        return {"ok": False, "error": "Для запуска C# нужен .NET SDK. Установи его с dotnet.microsoft.com (версия 8 или новее) и перезапусти программу."}
    kind = csharp_kind(files)
    if kind != "console" and not IS_WIN:
        return {"ok": False, "error": "Программы с окном на WinForms и WPF запускаются только на Windows."}
    work = Path(work or (Path.home() / ".uw_cs" / "run"))
    src = work / "App"
    src.mkdir(parents=True, exist_ok=True)
    for old in list(src.rglob("*")):  # прошлые исходники убираем, bin/obj оставляем для быстрой сборки
        if old.is_file() and old.suffix.lower() in (".cs", ".xaml", ".csproj", ".resx", ".json", ".txt", ".csv") and "bin" not in old.parts and "obj" not in old.parts:
            old.unlink()
    for f in files:
        rel = Path(f["name"].replace("\\", "/"))
        if rel.is_absolute() or ".." in rel.parts or rel.suffix.lower() in (".sln", ".csproj"):
            continue
        t = src / rel
        t.parent.mkdir(parents=True, exist_ok=True)
        t.write_text(f["content"], encoding="utf-8-sig" if rel.suffix.lower() == ".cs" else "utf-8")
    (src / "App.csproj").write_text(csproj(kind, target_framework()), encoding="utf-8")
    if kind == "console":
        (src / "__UwBoot.cs").write_text(BOOT_CS, encoding="utf-8-sig")
    env = safe_env() | {"DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1", "DOTNET_CLI_UI_LANGUAGE": "ru"}
    try:
        b = subprocess.run([exe, "build", "-c", "Debug", "-nologo", "-v", "q", "-clp:NoSummary", "-p:GenerateDocumentationFile=false"],
                           cwd=src, capture_output=True, timeout=240, env=env, creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "Сборка C# не уложилась в 4 минуты"}
    blog = _decode(b.stdout) + _decode(b.stderr)
    if b.returncode != 0:
        errs = []
        for ln in blog.splitlines():
            m = re.search(r"([^\\/:\s]+\.(?:cs|xaml))\((\d+),(\d+)\):\s*error\s+(\w+):\s*(.+?)(?:\s*\[.*\])?$", ln)
            if m and ln not in errs:
                errs.append(f"{m.group(1)}, строка {m.group(2)}: {m.group(4)} {m.group(5)}")
        return {"ok": False, "code": b.returncode, "stdout": "", "stderr": "\n".join(dict.fromkeys(errs)) or blog[-4000:],
                "compile_error": True, "entry": "App", "gui": kind != "console", "lang": "csharp", "plots": []}
    out_dir = next((p for p in (src / "bin" / "Debug").glob("net*") if p.is_dir()), None)
    if not out_dir:
        return {"ok": False, "error": "Сборка прошла, но готовая программа не найдена"}
    if kind != "console":
        app = out_dir / "App.exe"
        res = run_gui([str(app)], cwd=out_dir, timeout=12) if capture_gui else {"ok": True}
        return {"ok": res.get("ok", False), "code": 0, "stdout": "", "stderr": res.get("error", ""), "entry": "App.exe",
                "gui": True, "window_png": res.get("png"), "lang": "csharp", "plots": [], "timeout": True}
    try:
        p = subprocess.run([exe, str(out_dir / "App.dll")], cwd=out_dir, input=stdin.encode("utf-8"), capture_output=True,
                           timeout=timeout, env=env, creationflags=NO_WINDOW)
        out, err, code, to = _decode(p.stdout), _decode(p.stderr), p.returncode, False
    except subprocess.TimeoutExpired as e:
        out, err, code, to = _decode(e.stdout or b""), f"Программа не завершилась за {timeout} с (возможно, бесконечный цикл или ждёт ввод).", -1, True
    needs = "EndOfStreamException" in err
    err = re.sub(r"\n\s+at [^\n]+", "", err)  # стек .NET длинный и бесполезен на картинке: оставляем сообщение
    return {"ok": code == 0, "code": code, "stdout": out[-20000:], "stderr": err[-6000:], "entry": "App", "timeout": to,
            "needs_input": needs, "gui": False, "lang": "csharp", "plots": [], "missing_module": ""}


# ---------- снимок окна программы (Windows) ----------
def run_gui(cmd, cwd=None, timeout=12, env=None):
    """Запускает программу с окном, ждёт главное окно, снимает именно его и закрывает программу."""
    if not IS_WIN:
        return {"ok": False, "error": "Снимок окна работает только на Windows"}
    try:
        proc = subprocess.Popen(cmd, cwd=cwd, env=env or safe_env(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as e:
        return {"ok": False, "error": f"Не удалось запустить программу: {e}"}
    try:
        png, deadline = None, time.time() + timeout
        while time.time() < deadline and proc.poll() is None:
            hwnd = _find_window(proc.pid)
            if hwnd:
                time.sleep(1.2)  # окну нужно дорисоваться
                png = capture_window(hwnd)
                break
            time.sleep(0.3)
        if png:
            return {"ok": True, "png": png}
        if proc.poll() is not None:
            err = _decode(proc.stderr.read() if proc.stderr else b"")
            return {"ok": False, "error": "Программа закрылась, не открыв окно" + (f": {err.strip()[-1500:]}" if err.strip() else "")}
        return {"ok": False, "error": f"За {timeout} с окно программы не появилось"}
    finally:
        if proc.poll() is None:
            proc.kill()


def _find_window(pid):
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        p = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) >= 0:
            r = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            if r.right - r.left > 80 and r.bottom - r.top > 60:
                found.append(hwnd)
        return True
    user32.EnumWindows(cb, 0)
    return found[0] if found else None


def capture_window(hwnd):
    """PrintWindow с PW_RENDERFULLCONTENT: окно снимается целиком, даже если его что-то перекрывает."""
    import ctypes
    from ctypes import wintypes
    from PIL import Image
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:  # noqa: BLE001
        pass
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    hdc = user32.GetWindowDC(hwnd)
    mdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mdc, bmp)
    ok = user32.PrintWindow(hwnd, mdc, 2)

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                    ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD), ("biSizeImage", wintypes.DWORD),
                    ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                    ("biClrImportant", wintypes.DWORD)]
    bi = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mdc)
    user32.ReleaseDC(hwnd, hdc)
    img = Image.frombuffer("RGB", (w, h), buf, "raw", "BGRX", 0, 1)
    if not ok or img.getextrema() == ((0, 0), (0, 0), (0, 0)):  # PrintWindow не сработал: снимаем экран по рамке окна
        from PIL import ImageGrab
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.4)
        img = ImageGrab.grab(bbox=(r.left, r.top, r.right, r.bottom))
    bio = io.BytesIO()
    img.save(bio, "PNG")
    return bio.getvalue()


# ---------- листинги картинками ----------
LEXERS = {".py": "python", ".cs": "csharp", ".cpp": "cpp", ".hpp": "cpp", ".h": "c", ".c": "c", ".java": "java", ".js": "javascript",
          ".ts": "typescript", ".pas": "delphi", ".asm": "nasm", ".sql": "sql", ".php": "php", ".go": "go", ".kt": "kotlin",
          ".html": "html", ".css": "css", ".xaml": "xml", ".m": "matlab"}


def _mono_font():
    for p in ("C:/Windows/Fonts/consola.ttf", "C:/Windows/Fonts/cour.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"):
        if Path(p).exists():
            return p
    return None


def listing_pngs(name, code, lines_per_image=55):
    """Код как в Visual Studio (стиль vs, номера строк). Длинный файл делится на несколько картинок,
    чтобы каждая помещалась на страницу."""
    from pygments import highlight
    from pygments.formatters import ImageFormatter
    from pygments.lexers import TextLexer, get_lexer_by_name
    try:
        lexer = get_lexer_by_name(LEXERS.get(Path(name).suffix.lower(), "text"))
    except Exception:  # noqa: BLE001
        lexer = TextLexer()
    font = _mono_font()
    lines = code.replace("\t", "    ").split("\n")
    out = []
    for start in range(0, max(1, len(lines)), lines_per_image):
        chunk = "\n".join(lines[start:start + lines_per_image])
        kw = dict(style="vs", line_numbers=True, line_number_start=start + 1, font_size=22, line_pad=4,
                  line_number_bg="#ffffff", line_number_fg="#2b91af", image_pad=14)
        if font:
            kw["font_name"] = font
        out.append(highlight(chunk, lexer, ImageFormatter(**kw)))
    return out


# ---------- визуальный отладчик Python ----------
TRACER = r'''
import json, sys, runpy, builtins, io
_rows, _limit = [], 400
_inputs = sys.stdin.read().split("\n")
def _inp(prompt=""):
    return _inputs.pop(0) if _inputs else ""
builtins.input = _inp
def _short(v):
    try:
        s = repr(v)
    except Exception:
        s = "?"
    return s if len(s) <= 40 else s[:37] + "..."
def _tr(frame, event, arg):
    if frame.f_code.co_filename != _entry:
        return _tr
    if event == "line" and len(_rows) < _limit:
        loc = {k: _short(v) for k, v in frame.f_locals.items() if not k.startswith("__") and not callable(v) and type(v).__name__ != "module"}
        _rows.append({"line": frame.f_lineno, "func": frame.f_code.co_name, "vars": loc})
    return _tr
_entry = sys.argv[1]
_out = io.StringIO(); _real = sys.stdout; sys.stdout = _out
err = ""
sys.settrace(_tr)
try:
    runpy.run_path(_entry, run_name="__main__")
except SystemExit:
    pass
except Exception as e:
    err = f"{type(e).__name__}: {e}"
finally:
    sys.settrace(None)
    sys.stdout = _real
print(json.dumps({"rows": _rows, "stdout": _out.getvalue()[-4000:], "error": err, "cut": len(_rows) >= _limit}, ensure_ascii=False))
'''


def trace_python(files, entry, stdin, python_cmd, timeout=15):
    """Пошаговая таблица: строка кода и значения переменных после каждого шага. До 400 шагов."""
    import json
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for f in files:
            rel = Path(f["name"].replace("\\", "/"))
            if rel.is_absolute() or ".." in rel.parts:
                continue
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(f["content"], encoding="utf-8")
        (root / "_trace.py").write_text(TRACER, encoding="utf-8")
        try:
            p = subprocess.run(python_cmd + ["_trace.py", str(root / entry)], cwd=root, input=stdin, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=timeout, env=safe_env() | {"PYTHONIOENCODING": "utf-8", "MPLBACKEND": "Agg"},
                               creationflags=NO_WINDOW)
        except subprocess.TimeoutExpired:
            return {"rows": [], "error": f"Программа не завершилась за {timeout} с"}
        try:
            return json.loads(p.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return {"rows": [], "error": (p.stderr or "не удалось снять трассировку")[-1500:]}
