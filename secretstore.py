"""2.3.4: хранение ключей API. На Windows ключи шифруются средствами системы (DPAPI, CryptProtectData):
расшифровать файл настроек может только тот же пользователь Windows на том же компьютере. Скопированный на другой
компьютер settings.json ключей не раскрывает, их просто нужно ввести заново.

На других системах DPAPI нет: ключ хранится как раньше, а файл настроек доступен только владельцу (права 600).

Формат в settings.json: "api_key": "" и "secrets": {"api_key": "dpapi:<base64>"}. Старые настройки с открытым ключом
переводятся в этот формат при первом сохранении, ключ при этом не теряется.
"""
import base64
import os
import sys

SECRET_KEYS = ("api_key", "textru_key")
PREFIX = "dpapi:"
ENTROPY = b"UchebnyPisatel/settings/v1"  # дополнительная соль: blob не подойдёт другой программе того же пользователя


def available():
    return sys.platform.startswith("win")


def _blob(data):
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
    buf = ctypes.create_string_buffer(data, len(data))
    return DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf, DATA_BLOB


def _call(fn_name, data):
    import ctypes
    inp, _keep, DATA_BLOB = _blob(data)
    ent, _keep2, _ = _blob(ENTROPY)
    out = DATA_BLOB()
    fn = getattr(ctypes.windll.crypt32, fn_name)
    if fn_name == "CryptProtectData":
        ok = fn(ctypes.byref(inp), "UchebnyPisatel", ctypes.byref(ent), None, None, 0x01, ctypes.byref(out))  # UI_FORBIDDEN
    else:
        ok = fn(ctypes.byref(inp), None, ctypes.byref(ent), None, None, 0x01, ctypes.byref(out))
    if not ok:
        raise OSError(f"{fn_name}: ошибка {ctypes.GetLastError()}")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


def protect(text):
    return PREFIX + base64.b64encode(_call("CryptProtectData", text.encode("utf-8"))).decode("ascii")


def unprotect(value):
    return _call("CryptUnprotectData", base64.b64decode(value[len(PREFIX):])).decode("utf-8")


def seal(saved):
    """Перед записью на диск: открытые ключи уходят в зашифрованный раздел secrets (только где есть DPAPI)."""
    if not available():
        return saved
    out = dict(saved)
    sec = dict(out.get("secrets") or {})
    for k in SECRET_KEYS:
        v = out.get(k)
        if v:
            try:
                sec[k] = protect(v)
                out[k] = ""
            except Exception:  # noqa: BLE001
                pass  # не получилось зашифровать: ключ остаётся как был, лучше так, чем потерять его
        elif k in out and not v:
            sec.pop(k, None)  # пользователь стёр ключ
    out["secrets"] = sec
    return out


def unseal(saved):
    """После чтения с диска: расшифровать ключи. Не расшифровался (другой компьютер или пользователь): ключ пуст,
    флаг secrets_lost подсказывает интерфейсу попросить ввести его заново."""
    sec = saved.pop("secrets", None) or {}
    lost = []
    for k, v in sec.items():
        if saved.get(k):
            continue
        if isinstance(v, str) and v.startswith(PREFIX):
            try:
                saved[k] = unprotect(v)
            except Exception:  # noqa: BLE001
                saved[k] = ""
                lost.append(k)
    if lost:
        saved["secrets_lost"] = lost
    return saved


def restrict(path):
    """Права только для владельца там, где это работает (Linux, macOS)."""
    if os.name == "posix":
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
