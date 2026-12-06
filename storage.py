"""Надёжная запись файлов: сначала во временный файл, потом подмена. Свет выключился посреди записи, а старый файл цел."""
import json
import os
import threading
import time
from pathlib import Path

LOCK = threading.RLock()  # одна блокировка на все чтения-изменения-записи данных


def atomic_write(path, data, keep_bak=True):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = data.encode("utf-8") if isinstance(data, str) else data
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    with LOCK:
        with open(tmp, "wb") as f:
            f.write(raw)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass
        last = None
        for attempt in range(8):  # OneDrive и антивирус иногда держат файл долю секунды
            try:
                if keep_bak and path.exists() and path.suffix == ".json":
                    try:
                        os.replace(path, path.with_suffix(".json.bak"))
                    except OSError:
                        pass
                os.replace(tmp, path)
                return
            except PermissionError as e:
                last = e
                time.sleep(0.15 * (attempt + 1))
        try:
            tmp.unlink()
        except OSError:
            pass
        raise last


def read_json(path, default=None):
    """Читает JSON. Если файл повреждён, берёт резервную копию .bak рядом."""
    path = Path(path)
    for p in (path, path.with_suffix(".json.bak")):
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
    if default is not None:
        return default
    raise ValueError(f"Файл повреждён: {path.name}")


def write_json(path, obj):
    atomic_write(path, json.dumps(obj, ensure_ascii=False, indent=2))
