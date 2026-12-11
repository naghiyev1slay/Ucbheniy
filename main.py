"""Точка входа: поднимает локальный сервер и открывает окно приложения.
Если окно (pywebview) недоступно, открывает приложение в браузере."""
import json
import socket
import sys
import threading
import time
import os
import traceback
import webbrowser
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
DATA = APP_DIR / "data"
DATA.mkdir(exist_ok=True)
LOG = DATA / "log.txt"
# pythonw.exe запускает без консоли: пишем вывод в лог, иначе uvicorn падает на пустом stderr
try:  # 2.3.4: лог не растёт бесконечно: больше 5 МБ уходит в log.old.txt
    if LOG.exists() and LOG.stat().st_size > 5 * 1024 * 1024:
        os.replace(LOG, LOG.with_name("log.old.txt"))
except OSError:
    pass


if sys.stdout is None or sys.stderr is None:
    import logsafe
    _log = logsafe.Redact(open(LOG, "a", encoding="utf-8", buffering=1))
    sys.stdout = sys.stdout or _log
    sys.stderr = sys.stderr or _log

WIN = sys.platform.startswith("win")


def message_box(title, text, ok_cancel=False):
    """Окно с ошибкой или вопросом, даже если интерфейс не поднялся."""
    if WIN:
        import ctypes
        flags = 0x01 if ok_cancel else 0x00
        return ctypes.windll.user32.MessageBoxW(None, text, title, flags | 0x40 | 0x10000) == 1
    print(f"{title}: {text}")
    return True


def fatal(text):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] {text}\n")
    except OSError:
        pass
    message_box("Учебный писатель не запустился",
                f"{text.strip().splitlines()[-1][:400]}\n\nПодробности в файле:\n{LOG}\n\n"
                "Чаще всего помогает удалить папку .venv и снова запустить START.bat.")
    sys.exit(1)


try:
    import uvicorn  # noqa: E402
    if not FROZEN:
        sys.path.insert(0, str(APP_DIR))
    import server  # noqa: E402
    app = server.app
except Exception:  # noqa: BLE001
    fatal(traceback.format_exc())

INSTANCE = DATA / "instance.json"
WINSTATE = DATA / "window.json"


def free_port(start=8765):
    for port in range(start, start + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return start


def alive(port):
    try:
        import urllib.request
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/version", timeout=1.5) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def wait_ready(port, timeout=20):
    t0 = time.time()
    while time.time() - t0 < timeout:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.1)
    return False


def window_geometry():
    """Размер окна по экрану: на ноутбуке с масштабом 150% окно 1400x900 не влезало."""
    w, h, x, y = 1400, 900, None, None
    try:
        saved = json.loads(WINSTATE.read_text(encoding="utf-8"))
        w, h, x, y = saved["w"], saved["h"], saved.get("x"), saved.get("y")
    except Exception:  # noqa: BLE001
        pass
    if WIN:
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # noqa: BLE001
            pass
        try:
            import ctypes
            from ctypes import wintypes
            rect = wintypes.RECT()
            ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rect), 0)  # рабочая область без панели задач
            scale = ctypes.windll.user32.GetDpiForSystem() / 96
            sw, sh = (rect.right - rect.left) / scale, (rect.bottom - rect.top) / scale
            w, h = int(min(w, sw - 20)), int(min(h, sh - 20))
            if x is not None and (x < 0 or y < 0 or x > sw - 100 or y > sh - 100):
                x = y = None
        except Exception:  # noqa: BLE001
            pass
    return max(w, 900), max(h, 560), x, y


def save_geometry(win):
    try:
        WINSTATE.write_text(json.dumps({"w": win.width, "h": win.height, "x": win.x, "y": win.y}), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def main():
    # второй запуск: приложение уже открыто, два сервера с одними данными перезаписывали бы друг друга
    try:
        prev = json.loads(INSTANCE.read_text(encoding="utf-8"))
        if prev.get("port") and alive(prev["port"]):
            if prev.get("browser"):
                webbrowser.open(f"http://127.0.0.1:{prev['port']}/")
            message_box("Учебный писатель", "Приложение уже открыто. Посмотри на панель задач.")
            return
    except Exception:  # noqa: BLE001
        pass
    if WIN:
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("UchebnyPisatel.App")  # своё лицо в панели задач
        except Exception:  # noqa: BLE001
            pass

    port = free_port()
    url = f"http://127.0.0.1:{port}/"
    uv_server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=uv_server.run, daemon=True).start()
    if not wait_ready(port):
        fatal("Не удалось запустить локальный сервер.")

    browser_mode = "--browser" in sys.argv
    INSTANCE.write_text(json.dumps({"port": port, "browser": browser_mode}), encoding="utf-8")
    if not browser_mode:
        try:
            import webview
            webview.settings["ALLOW_DOWNLOADS"] = True  # кнопки «Скачать» иначе молча ничего не делают
            w, h, x, y = window_geometry()
            win = webview.create_window("Учебный писатель", url, width=w, height=h, x=x, y=y, min_size=(900, 560),
                                        text_select=True)

            def on_closing():
                save_geometry(win)
                if server.LAST_PING.get("busy") and time.time() - server.LAST_PING["t"] < 30:
                    return message_box("Закрыть приложение?",
                                       "Сейчас идёт генерация, очередь на ночь или пакет лаб. Если закрыть, работа остановится.\n\nЗакрыть?",
                                       ok_cancel=True)
                return True
            win.events.closing += on_closing
            storage = DATA / "webview"
            storage.mkdir(exist_ok=True)
            # не приватный режим: тема, стекло, масштаб и прочие настройки окна сохраняются между запусками
            webview.start(private_mode=False, storage_path=str(storage))
            INSTANCE.unlink(missing_ok=True)
            return
        except Exception as e:  # noqa: BLE001
            print(f"Окно недоступно ({e}), открываю в браузере.")
            INSTANCE.write_text(json.dumps({"port": port, "browser": True}), encoding="utf-8")

    print(f"Учебный писатель работает: {url}")
    print("Не закрывай это окно, пока пользуешься приложением.")
    webbrowser.open(url)
    # в режиме браузера закрываемся сами, когда вкладку закрыли больше чем на 3 минуты.
    # после сна ноутбука даём вкладке время отозваться: считаем по монотонным часам и ждём три пропуска подряд
    started, misses, last_tick = time.monotonic(), 0, time.monotonic()
    try:
        while True:
            time.sleep(10)
            now = time.monotonic()
            woke = now - last_tick > 60  # был сон
            last_tick = now
            if woke:
                misses = 0
                server.LAST_PING["t"] = time.time()
                continue
            last = server.LAST_PING["t"]
            if last and time.time() - last > 180:
                misses += 1
                if misses >= 3:
                    break
            else:
                misses = 0
            if not last and now - started > 900:
                break
    except KeyboardInterrupt:
        pass
    INSTANCE.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001
        fatal(traceback.format_exc())
