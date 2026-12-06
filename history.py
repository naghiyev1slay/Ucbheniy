"""История версий: снимки полей документа перед перезаписью, чтобы можно было откатиться."""
import json
import storage
import threading
import time
from pathlib import Path

MAX_PER_FIELD = 40
AUTO_GAP = 600  # автоснимок при ручной правке не чаще раза в 10 минут на поле
_lock = threading.Lock()


class History:
    def __init__(self, folder: Path):
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)

    def _path(self, kind, did):
        if not (kind.isalnum() and did.isalnum()):
            raise ValueError("bad id")
        return self.folder / f"{kind}_{did}.json"

    def _load(self, kind, did):
        f = self._path(kind, did)
        if f.exists():
            try:
                return json.loads(f.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                pass
        return {}

    def add(self, kind, did, field, value, label="", auto=False):
        if value in (None, "", [], {}):
            return False
        with _lock:
            data = self._load(kind, did)
            items = data.setdefault(field, [])
            if items and items[-1]["value"] == value:
                return False
            if auto and items and time.time() - items[-1]["ts"] < AUTO_GAP:
                return False
            items.append({"ts": time.time(), "label": label or ("автосохранение" if auto else ""), "value": value})
            data[field] = items[-MAX_PER_FIELD:]
            storage.write_json(self._path(kind, did), data)
            return True

    def list(self, kind, did, field=None):
        data = self._load(kind, did)
        if field:
            return [{"i": i, "ts": v["ts"], "label": v["label"], "value": v["value"]} for i, v in enumerate(data.get(field, []))][::-1]
        return {k: len(v) for k, v in data.items()}

    def get(self, kind, did, field, i):
        return self._load(kind, did).get(field, [])[i]["value"]

    def rename_field(self, kind, did, old, new):
        with _lock:
            data = self._load(kind, did)
            if old in data:
                data[new] = data.pop(old) + data.get(new, [])
                storage.write_json(self._path(kind, did), data)

    def auto_diff(self, kind, did, old: dict, new: dict, fields):
        """Сравнивает старую и новую версию документа и снимает старые значения изменившихся полей."""
        for f in fields:
            if f == "sections":
                o, n = old.get("sections") or {}, new.get("sections")
                if n is None:
                    continue
                for h, val in o.items():
                    if val and n.get(h, val) != val:
                        self.add(kind, did, f"sections:{h}", val, auto=True)
            elif f in new and old.get(f) and new[f] != old.get(f):
                self.add(kind, did, f, old[f], auto=True)

    # ---------- метки версий: снимок всей работы с названием ----------
    MAX_NAMED, MAX_AUTO = 40, 15

    def _vpath(self, kind, did):
        return self.folder / f"versions_{kind}_{did}.json"

    def _vload(self, kind, did):
        f = self._vpath(kind, did)
        if f.exists():
            try:
                return json.loads(f.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                pass
        return []

    def checkpoint(self, kind, did, label, snap, auto=False):
        """Именованная версия всей работы. Автоматические (перед правками по замечаниям, ночной очередью)
        хранятся отдельно и вытесняются раньше названных вручную."""
        self._path(kind, did)  # проверка id
        with _lock:
            items = self._vload(kind, did)
            if items and items[-1]["snap"] == snap and items[-1]["auto"] == auto:
                items[-1]["label"] = label or items[-1]["label"]
            else:
                items.append({"id": f"{int(time.time() * 1000)}", "ts": time.time(), "label": label or "без названия",
                              "auto": auto, "snap": snap})
            named = [x for x in items if not x["auto"]][-self.MAX_NAMED:]
            autos = [x for x in items if x["auto"]][-self.MAX_AUTO:]
            items = sorted(named + autos, key=lambda x: x["ts"])
            storage.write_json(self._vpath(kind, did), items)
            return items[-1]["id"]

    def checkpoints(self, kind, did):
        return [{k: v for k, v in x.items() if k != "snap"} | {"words": sum(len(str(t).split()) for t in (x["snap"].get("sections") or {}).values())}
                for x in self._vload(kind, did)][::-1]

    def checkpoint_get(self, kind, did, vid):
        for x in self._vload(kind, did):
            if x["id"] == vid:
                return x
        raise KeyError(vid)

    def checkpoint_edit(self, kind, did, vid, label=None, delete=False):
        with _lock:
            items = self._vload(kind, did)
            if delete:
                items = [x for x in items if x["id"] != vid]
            else:
                for x in items:
                    if x["id"] == vid:
                        x["label"], x["auto"] = label or x["label"], False  # названная вручную больше не вытесняется
            storage.write_json(self._vpath(kind, did), items)

    def relabel(self, kind, did, field, i, label):
        """Название у отдельной версии раздела в «Истории»."""
        with _lock:
            data = self._load(kind, did)
            if field in data and 0 <= i < len(data[field]):
                data[field][i]["label"] = label
                storage.write_json(self._path(kind, did), data)
