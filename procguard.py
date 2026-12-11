"""Ограничения для запуска программ студента (Python и C#).

Это НЕ песочница. Программа работает с правами текущего пользователя Windows или macOS. Здесь только меры,
которые снижают вред от ошибок и случайно опасного кода:
- лимит памяти, числа процессов и размера файлов (Windows: Job Object, macOS и Linux: rlimit);
- по тайм-ауту и после завершения останавливается всё дерево процессов, а не только первый;
- для Python «защитный режим»: аудит-хук запрещает сеть (кроме 127.0.0.1), запуск других программ,
  запись за пределами рабочей папки и чтение файлов вне рабочей папки и установки Python.
Обойти защитный режим может код, который намеренно использует ctypes или нативные модули. Поэтому приложение
перед первым запуском предупреждает об этом и просит подтверждение.
"""
import os
import subprocess
import sys

IS_WIN = sys.platform.startswith("win")
NO_WINDOW = 0x08000000 if IS_WIN else 0
NEW_GROUP = 0x00000200 if IS_WIN else 0
MEM_LIMIT = 1536 * 1024 * 1024   # 1,5 ГБ на программу лабы
MAX_PROCS = 24                   # потоки не считаются, только процессы
FILE_LIMIT = 512 * 1024 * 1024   # самый большой файл, который программа может записать
OUT_LIMIT = 4 * 1024 * 1024      # сколько вывода программы держим в памяти (бесконечный print не съест память приложения)


# ---------- Windows: Job Object ----------
def _job_create(mem=MEM_LIMIT, procs=MAX_PROCS):
    if not IS_WIN:
        return None
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)

        class IO_COUNTERS(ctypes.Structure):
            _fields_ = [(n, ctypes.c_ulonglong) for n in ("r", "w", "o", "rb", "wb", "ob")]

        class BASIC(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]

        class EXTENDED(ctypes.Structure):
            _fields_ = [("Basic", BASIC), ("Io", IO_COUNTERS), ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                        ("PeakJobMemoryUsed", ctypes.c_size_t)]
        k32.CreateJobObjectW.restype = wintypes.HANDLE
        job = k32.CreateJobObjectW(None, None)
        if not job:
            return None
        info = EXTENDED()
        # KILL_ON_JOB_CLOSE 0x2000 | ACTIVE_PROCESS 0x8 | PROCESS_MEMORY 0x100 | JOB_MEMORY 0x200
        info.Basic.LimitFlags = 0x2000 | 0x8 | 0x100 | 0x200
        info.Basic.ActiveProcessLimit = procs
        info.ProcessMemoryLimit = mem
        info.JobMemoryLimit = mem * 2
        k32.SetInformationJobObject(wintypes.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info))
        return job
    except Exception:  # noqa: BLE001
        return None


def _job_attach(job, proc):
    if not job:
        return
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.AssignProcessToJobObject(wintypes.HANDLE(job), wintypes.HANDLE(int(proc._handle)))
    except Exception:  # noqa: BLE001
        pass


def _job_close(job, kill=True):
    if not job:
        return
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        if kill:
            k32.TerminateJobObject(wintypes.HANDLE(job), 1)
        k32.CloseHandle(wintypes.HANDLE(job))
    except Exception:  # noqa: BLE001
        pass


# ---------- macOS и Linux: rlimit в дочернем процессе ----------
def _posix_limits(mem):
    def apply():
        import resource
        for lim, val in ((getattr(resource, "RLIMIT_AS", None), mem), (resource.RLIMIT_FSIZE, FILE_LIMIT)):
            if lim is None or not val:
                continue
            try:
                resource.setrlimit(lim, (val, val))
            except (ValueError, OSError):
                pass
    return apply


def kill_tree(proc, job=None):
    """Останавливает процесс и всех его потомков."""
    if IS_WIN:
        if job:
            _job_close(job, kill=True)
        elif proc.poll() is None:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, creationflags=NO_WINDOW)
    else:
        import signal
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError):
            pass
    if proc.poll() is None:
        try:
            proc.kill()
        except OSError:
            pass


def popen(cmd, cwd=None, env=None, mem=MEM_LIMIT, **kw):
    """Popen с ограничениями. Возвращает (процесс, job); останавливать через kill_tree."""
    job = _job_create(mem or MEM_LIMIT) if IS_WIN else None
    extra = {"creationflags": NO_WINDOW | NEW_GROUP} if IS_WIN else {"start_new_session": True, "preexec_fn": _posix_limits(mem)}
    proc = subprocess.Popen(cmd, cwd=cwd, env=env, **extra, **kw)
    _job_attach(job, proc)
    return proc, job


def run(cmd, cwd=None, input=None, timeout=20, env=None, text=False, mem=MEM_LIMIT):
    """Как subprocess.run(capture_output=True), но с лимитами и остановкой всего дерева процессов.
    mem=None: без лимита виртуальной памяти на macOS и Linux (.NET резервирует её с запасом)."""
    kw = {"stdin": subprocess.PIPE, "stdout": subprocess.PIPE, "stderr": subprocess.PIPE}
    if text:
        kw.update(text=True, encoding="utf-8", errors="replace")
    proc, job = popen(cmd, cwd=cwd, env=env, mem=mem, **kw)
    # читаем вывод в потоках и ждём только основной процесс: дочерний процесс, державший канал вывода,
    # не должен заставлять ждать до тайм-аута
    import threading
    bufs = {"out": [], "err": []}
    sizes = {"out": 0, "err": 0}

    def pump(stream, key):
        """Читаем всё, чтобы программа не встала на полном канале, но храним не больше OUT_LIMIT."""
        try:
            for chunk in iter(lambda: stream.read(65536), "" if text else b""):
                if sizes[key] < OUT_LIMIT:
                    bufs[key].append(chunk)
                    sizes[key] += len(chunk)
                    if sizes[key] >= OUT_LIMIT:
                        bufs[key].append("\n[вывод обрезан: больше 4 МБ]\n" if text else "\n[вывод обрезан: больше 4 МБ]\n".encode())
        except (OSError, ValueError):
            pass
    th = [threading.Thread(target=pump, args=(proc.stdout, "out"), daemon=True),
          threading.Thread(target=pump, args=(proc.stderr, "err"), daemon=True)]
    for t in th:
        t.start()
    try:
        if input:
            try:
                proc.stdin.write(input)
            except (BrokenPipeError, OSError):
                pass
        try:
            proc.stdin.close()
        except OSError:
            pass
        timed_out = False
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
    finally:
        kill_tree(proc, job)  # вместе с оставшимися дочерними процессами
    for t in th:
        t.join(5)
    joiner = "" if text else b""
    out, err = joiner.join(bufs["out"]), joiner.join(bufs["err"])
    if timed_out:
        raise subprocess.TimeoutExpired(cmd, timeout, output=out, stderr=err)
    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)


# ---------- защитный режим Python ----------
# Вставляется в начало служебного скрипта запуска. Работает, если в окружении UW_GUARD=1.
PY_GUARD = r'''
import os as _o, sys as _s
if _o.environ.get("UW_GUARD") == "1":
    import tempfile as _t
    _rp = _o.path.realpath
    _root = _rp(_o.getcwd())
    _ok_read = {_root, _rp(_t.gettempdir()), _rp(_s.prefix), _rp(_s.base_prefix), _rp(_s.exec_prefix)}
    _ok_read |= {_rp(p) for p in _s.path if p and _o.path.isdir(p)}
    _ok_read |= {_rp(p) for p in ("C:/Windows/Fonts", "/usr/share", "/usr/lib", "/usr/local/share", "/usr/local/lib", "/System/Library/Fonts",
                                  "/Library/Fonts", "/dev", "/proc/self", "/opt/homebrew") if _o.path.isdir(p)}
    _deny = [_rp(p) for p in _o.environ.get("UW_DENY", "").split(_o.pathsep) if p]
    _ok_write = {_root, _rp(_t.gettempdir())}
    _loop = ("127.0.0.1", "localhost", "::1", "0.0.0.0", "")
    def _inside(p, roots):
        return any(p == r or p.startswith(r.rstrip("/\\") + _o.sep) for r in roots)
    def _stop(what):
        raise PermissionError("Защитный режим: программе лабы нельзя " + what + ". Если это нужно по заданию, выключи защитный режим в «Настройки» → «Код».")
    def _hook(ev, a):
        if ev in ("socket.getaddrinfo",):
            if str(a[0] or "") not in _loop: _stop("выходить в интернет (разрешён только 127.0.0.1)")
        elif ev in ("socket.connect", "socket.sendto", "socket.bind"):
            addr = a[1]
            host = addr[0] if isinstance(addr, tuple) else str(addr)
            if host not in _loop: _stop("выходить в интернет (разрешён только 127.0.0.1)")
        elif ev in ("subprocess.Popen", "os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.startfile", "os.fork", "os.forkpty", "pty.spawn"):
            _stop("запускать другие программы")
        elif ev == "open":
            path, mode, flags = (list(a) + [None, None, 0])[:3]
            if isinstance(path, int) or path is None: return
            try: p = _rp(_o.fsdecode(path))
            except Exception: return
            w = (isinstance(mode, str) and any(c in mode for c in "wax+")) or bool((flags or 0) & (_o.O_WRONLY | _o.O_RDWR | getattr(_o, "O_CREAT", 0) | getattr(_o, "O_APPEND", 0)))
            if _deny and _inside(p, _deny): _stop("читать файлы программы «Учебный писатель» (ключи и настройки)")
            if w and not _inside(p, _ok_write): _stop("записывать файлы вне своей рабочей папки")
            if not w and not _inside(p, _ok_read): _stop("читать файлы вне своей рабочей папки: " + p)
        elif ev in ("os.remove", "os.rmdir", "os.rename", "os.replace", "shutil.rmtree", "os.chmod", "os.truncate"):
            try: p = _rp(_o.fsdecode(a[0]))
            except Exception: return
            if not _inside(p, _ok_write): _stop("удалять и менять файлы вне своей рабочей папки")
    _s.addaudithook(_hook)
    del _hook
'''
