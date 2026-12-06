"""Запуск Python-решения лабораторной и картинка консоли для отчёта."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import procguard

BOOT = r'''
import builtins, io, os, runpy, sys
_real = sys.stdin
class _EchoIn(io.TextIOBase):
    """Ввод через sys.stdin тоже виден на картинке консоли, как будто его набрали с клавиатуры."""
    def readable(self): return True
    def readline(self, *a):
        line = _real.readline(*a)
        if line:
            sys.stdout.write(line if line.endswith("\n") else line + "\n"); sys.stdout.flush()
        return line
    def read(self, n=-1):
        data = _real.read(n)
        if data:
            sys.stdout.write(data); sys.stdout.flush()
        return data
    def __iter__(self):
        while True:
            line = self.readline()
            if not line:
                return
            yield line
    def fileno(self): return _real.fileno()
sys.stdin = _EchoIn()
def _inp(prompt=""):
    sys.stdout.write(str(prompt)); sys.stdout.flush()
    line = _real.readline()
    if not line:
        raise EOFError("программа ждёт ввод, а входные данные закончились")
    sys.stdout.write(line if line.endswith("\n") else line + "\n"); sys.stdout.flush()
    return line.rstrip("\n")
builtins.input = _inp
_plots = [0]
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as _plt
    def _show(*a, **k):
        # график сохраняется картинкой, чтобы попасть в отчёт
        for num in _plt.get_fignums():
            _plots[0] += 1
            _plt.figure(num).savefig(f"_plot_{_plots[0]}.png", dpi=120, bbox_inches="tight")
        _plt.close("all")
    _plt.show = _show
except Exception:
    _plt = None
entry = sys.argv[1]
sys.argv = [entry]
try:
    runpy.run_path(entry, run_name="__main__")
finally:
    if _plt is not None and _plt.get_fignums():
        _show()
'''


def clean_traceback(err):
    """Убирает из трассировки служебные строки запускалки, оставляет только файлы решения."""
    out, keep = [], True
    for ln in err.split("\n"):
        m = re.match(r'\s*File "(.+?)"', ln)
        if m:
            keep = not ("_boot.py" in m.group(1) or "runpy" in m.group(1) or m.group(1).startswith("<frozen"))
            if keep:
                out.append(ln)
            continue
        if ln.startswith("Traceback") or not ln.startswith(" "):
            keep = True
            out.append(ln)
        elif keep:
            out.append(ln)
    return "\n".join(out)


def pick_entry(files):
    names = [f["name"] for f in files if f["name"].endswith(".py")]
    for n in names:
        if Path(n).name == "main.py":
            return n
    for f in files:
        if f["name"].endswith(".py") and "__main__" in f["content"]:
            return f["name"]
    return names[0] if names else None


def is_python(lab):
    return "python" in (lab.get("language") or "").lower() or any(f["name"].endswith(".py") for f in lab.get("files") or [])


PY_OVERRIDE = {"path": ""}
GUARD = {"on": True, "deny": []}  # защитный режим Python и папки, которые программе лабы читать нельзя (ставит сервер)


def guard_env(root):
    """Окружение программы лабы: без секретов, с защитным режимом и кэшем matplotlib внутри рабочей папки."""
    env = {k: v for k, v in os.environ.items() if not re.search(r"(KEY|TOKEN|SECRET|PASSWORD|ANTHROPIC|OPENAI)", k, re.I)}
    env.update(PYTHONIOENCODING="utf-8", PYTHONUTF8="1", MPLBACKEND="Agg", PYTHONDONTWRITEBYTECODE="1",
               MPLCONFIGDIR=str(Path(root) / ".mplcfg"), UW_GUARD="1" if GUARD["on"] else "0",
               UW_DENY=os.pathsep.join(str(x) for x in GUARD["deny"]))
    return env


def python_exe():
    """Интерпретатор для запуска кода лаб. Сначала тот, что указан в настройках, потом системный Python
    (в нём обычно уже есть numpy, pandas и прочее), а окружение самого приложения последним."""
    import shutil
    if PY_OVERRIDE["path"] and Path(PY_OVERRIDE["path"]).exists():
        return [PY_OVERRIDE["path"]]
    for cand in (["py", "-3"], ["python"], ["python3"]):
        exe = shutil.which(cand[0])
        if exe and "WindowsApps" not in exe and Path(exe).resolve() != Path(sys.executable).resolve():
            return cand
    if not getattr(sys, "frozen", False):
        return [sys.executable]
    return None


GUI_RE = re.compile(r"^\s*(import|from)\s+(tkinter|PyQt5|PyQt6|PySide2|PySide6|wx|kivy|pygame)\b", re.M)


def run_python(files, stdin="", timeout=20):
    entry = pick_entry(files)
    if not entry:
        return {"ok": False, "error": "В решении нет .py файлов"}
    gui = any(GUI_RE.search(f["content"]) for f in files if f["name"].endswith(".py"))
    if gui:
        timeout = min(timeout, 6)  # окно программы само не закроется: даём поработать и останавливаем
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for f in files:
            rel = Path(f["name"].replace("\\", "/"))
            if rel.is_absolute() or ".." in rel.parts:
                continue
            t = root / rel
            t.parent.mkdir(parents=True, exist_ok=True)
            t.write_text(f["content"], encoding="utf-8")
        (root / "_boot.py").write_text(procguard.PY_GUARD + BOOT, encoding="utf-8")
        env = guard_env(root)
        exe = python_exe()
        if not exe:
            return {"ok": False, "error": "Для запуска кода нужен Python. Установи его с python.org (галочка «Add to PATH») и перезапусти программу."}
        if gui and sys.platform.startswith("win"):
            # программа с окном: ждём окно, снимаем именно его и закрываем программу
            import codetools
            g = codetools.run_gui(exe + ["_boot.py", entry], cwd=root, timeout=12, env=env)
            return {"ok": bool(g.get("ok")), "code": 0, "stdout": "", "stderr": g.get("error", ""), "entry": entry, "timeout": True,
                    "needs_input": False, "plots": [], "gui": True, "window_png": g.get("png"), "missing_module": ""}
        try:
            # лимиты памяти и процессов, по тайм-ауту останавливается всё дерево процессов (это не песочница, см. procguard)
            p = procguard.run(exe + ["_boot.py", entry], cwd=root, input=stdin, timeout=timeout, env=env, text=True)
            out, err, code, to = p.stdout, p.stderr, p.returncode, False
        except subprocess.TimeoutExpired as e:
            out = (e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
            err, code, to = ("Программа с окном работала, окно закрыто автоматически." if gui else
                             f"Программа не завершилась за {timeout} с (возможно, бесконечный цикл или ждёт ввод)."), (0 if gui else -1), True
        plots = [p.read_bytes() for p in sorted(root.glob("_plot_*.png"))[:6]]
    err = clean_traceback(err)
    needs_input = "EOFError" in err
    mm = re.search(r"ModuleNotFoundError: No module named '([\w.]+)'", err)
    return {"ok": code == 0, "code": code, "stdout": out[-20000:], "stderr": err[-8000:], "entry": entry,
            "timeout": to, "needs_input": needs_input, "plots": plots, "gui": gui,
            "missing_module": mm.group(1).split(".")[0] if mm else ""}


def _font(size):
    from PIL import ImageFont
    for path in ("C:/Windows/Fonts/consola.ttf", "C:/Windows/Fonts/cour.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "/System/Library/Fonts/Menlo.ttc"):
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def console_png(entry, transcript, error="", cols=96, max_lines=40, cmd=None):
    """Рисует окно консоли с выводом программы: так выглядит скриншот запуска в отчёте."""
    from PIL import Image, ImageDraw
    lines = [f"C:\\Лабораторная> {cmd or 'python ' + entry}"]
    for raw in (transcript.rstrip("\n") + ("\n" + error.strip() if error.strip() else "")).split("\n"):
        while len(raw) > cols:
            lines.append(raw[:cols])
            raw = raw[cols:]
        lines.append(raw)
    if len(lines) > max_lines:  # длинный вывод: начало с вводом и конец, а не случайная середина
        head = max_lines * 2 // 3
        lines = lines[:head] + ["..."] + lines[-(max_lines - head - 1):]
    lines.append("C:\\Лабораторная>")
    font = _font(16)
    ch_w = max(8, int(font.getlength("M"))) if hasattr(font, "getlength") else 9
    lh = 21
    w = min(cols, max(len(l) for l in lines) + 2) * ch_w + 40
    w = max(w, 520)
    h = len(lines) * lh + 70
    img = Image.new("RGB", (w, h), (12, 12, 12))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w, 32], fill=(32, 32, 32))
    d.text((14, 8), "Командная строка", fill=(220, 220, 220), font=_font(14))
    for i, (x, c) in enumerate(((w - 30, (196, 43, 28)), (w - 58, (90, 90, 90)), (w - 86, (90, 90, 90)))):
        d.rectangle([x - 8, 10, x + 8, 22], outline=c)
    y = 44
    for ln in lines:
        color = (231, 72, 86) if ("Error" in ln or "Traceback" in ln) else (204, 204, 204)
        d.text((16, y), ln, fill=color, font=font)
        y += lh
    import io
    bio = io.BytesIO()
    img.save(bio, "PNG")
    return bio.getvalue()
