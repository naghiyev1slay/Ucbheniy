"""Резервные копии данных на этом компьютере."""
import hashlib
import json
import threading
import time
import zipfile
from pathlib import Path


def default_dir(app_dir: Path) -> Path:
    docs = Path.home() / "Documents"
    if docs.exists():
        return docs / "Учебный писатель резервные копии"
    return app_dir / "Резервные копии"


class Backups:
    def __init__(self, app_dir: Path, data_dir: Path, get_cfg, set_cfg):
        self.app_dir, self.data_dir = app_dir, data_dir
        self.get_cfg, self.set_cfg = get_cfg, set_cfg
        self._lock = threading.Lock()

    def folder(self) -> Path:
        cfg = self.get_cfg()
        p = Path(cfg.get("dir") or default_dir(self.app_dir)).expanduser()
        p.mkdir(parents=True, exist_ok=True)
        return p

    def _files(self):
        out = []
        for f in sorted(self.data_dir.rglob("*")):
            if f.is_file() and (f.suffix == ".json" or (f.suffix == ".png" and f.parent.name in ("shots", "figures"))) \
                    and "log" not in f.name and not f.name.startswith(".") and f.parent.name not in ("summaries",):
                out.append(f)
        pj = self.app_dir / "prompts.json"
        if pj.exists():
            out.append(pj)
        return out

    def state_hash(self):
        """Отпечаток данных. Служебные поля самих копий (время, отпечаток) в него не входят,
        иначе запись об очередной копии меняла бы отпечаток и копии делались бы впустую каждые полчаса."""
        h = hashlib.md5()
        for f in self._files():
            if f.name == "usage.json":
                continue
            if f.name == "settings.json" and f.parent == self.data_dir:
                try:
                    s = json.loads(f.read_text(encoding="utf-8"))
                    (s.get("backup") or {}).pop("last_ts", None)
                    (s.get("backup") or {}).pop("last_hash", None)
                    h.update(json.dumps(s, sort_keys=True, ensure_ascii=False).encode())
                except Exception:  # noqa: BLE001
                    pass
                continue
            st = f.stat()
            h.update(f"{f}:{st.st_size}:{int(st.st_mtime)}".encode())
        return h.hexdigest()

    def make(self, reason="авто"):
        with self._lock:
            cfg = self.get_cfg()
            folder = self.folder()
            name = f"Резервная копия {time.strftime('%Y-%m-%d %H-%M-%S')}.zip"
            target = folder / name
            with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
                for f in self._files():
                    if f.name == "settings.json" and not cfg.get("include_key"):
                        s = json.loads(f.read_text(encoding="utf-8"))
                        s["api_key"] = ""
                        z.writestr("data/settings.json", json.dumps(s, ensure_ascii=False, indent=2))
                        continue
                    arc = "prompts.json" if f.name == "prompts.json" and f.parent == self.app_dir else \
                        "data/" + f.relative_to(self.data_dir).as_posix()
                    z.write(f, arc)
                z.writestr("backup_info.json", json.dumps({"created": time.time(), "reason": reason}, ensure_ascii=False))
            self.set_cfg({"last_ts": time.time(), "last_hash": self.state_hash()})
            self.prune()
            return {"name": name, "path": str(target)}

    def prune(self):
        """Храним: последние 10 копий, по одной за каждый из 14 последних дней и по одной в неделю за 2 месяца.
        Так ошибку трёхдневной давности ещё можно откатить, даже если сегодня копий было много."""
        keep_n = int(self.get_cfg().get("keep") or 30)
        files = sorted(self.folder().glob("Резервная копия *.zip"), key=lambda f: f.stat().st_mtime, reverse=True)
        keep, days, weeks = set(files[:10]), set(), set()
        now = time.time()
        for f in files:
            age = (now - f.stat().st_mtime) / 86400
            day = time.strftime("%Y-%m-%d", time.localtime(f.stat().st_mtime))
            week = time.strftime("%Y-%W", time.localtime(f.stat().st_mtime))
            if age <= 14 and day not in days:
                days.add(day)
                keep.add(f)
            elif age <= 62 and week not in weeks:
                weeks.add(week)
                keep.add(f)
        keep = set(sorted(keep, key=lambda f: f.stat().st_mtime, reverse=True)[:max(keep_n, 10)])
        for f in files:
            if f not in keep:
                try:
                    f.unlink()
                except OSError:
                    pass

    def _resolve(self, name):
        """Путь к копии только внутри папки копий (P2-08 аудита): одно имя файла .zip, без ../ и абсолютных путей."""
        name = str(name or "")
        if not name or name != Path(name).name or "/" in name or "\\" in name or not name.lower().endswith(".zip"):
            raise FileNotFoundError(name)
        root = self.folder().resolve()
        f = (root / name).resolve()
        if f.parent != root or not f.is_file():
            raise FileNotFoundError(name)
        return f

    @staticmethod
    def _safe_item(item):
        """Имя внутри zip: только относительный путь вида data/..., без .., абсолютных путей и букв дисков."""
        it = str(item or "").replace("\\", "/")
        parts = it.split("/")
        return bool(it) and not it.startswith("/") and ":" not in parts[0] and ".." not in parts and "" not in parts[:-1]

    def docs(self, name):
        """Список работ и лаб внутри копии, чтобы вернуть одну, не трогая остальные."""
        f = self._resolve(name)
        out = []
        with zipfile.ZipFile(f) as z:
            for item in z.namelist():
                m = item.split("/")
                if len(m) == 3 and m[0] == "data" and m[1] in ("projects", "labs") and m[2].endswith(".json"):
                    try:
                        d = json.loads(z.read(item))
                    except Exception:  # noqa: BLE001
                        continue
                    title = d.get("name") or d.get("topic") or (f"ЛР {d.get('number')}. {d.get('title', '')}" if m[1] == "labs" else "")
                    out.append({"item": item, "kind": "project" if m[1] == "projects" else "lab", "id": d.get("id"),
                                "name": title.strip() or "Без названия", "updated": d.get("updated", 0)})
        return out

    def restore_one(self, name, item):
        f = self._resolve(name)
        with zipfile.ZipFile(f) as z:
            m = str(item or "").split("/")
            if item not in z.namelist() or not self._safe_item(item) or len(m) != 3 or m[0] != "data" or m[1] not in ("projects", "labs") \
                    or not m[2].endswith(".json"):
                raise FileNotFoundError(item)
            data = z.read(item)
        t = (self.data_dir / item[5:]).resolve()
        if self.data_dir.resolve() not in t.parents:
            raise FileNotFoundError(item)
        import storage
        if t.exists():  # текущую версию прячем рядом, на случай если вернули не то
            storage.atomic_write(t.with_name(t.stem + f".before_restore_{int(time.time())}.json"), t.read_bytes(), keep_bak=False)
        storage.atomic_write(t, data)

    def list(self):
        out = []
        for f in sorted(self.folder().glob("Резервная копия *.zip"), key=lambda f: f.stat().st_mtime, reverse=True):
            reason = ""
            try:
                with zipfile.ZipFile(f) as z:
                    reason = json.loads(z.read("backup_info.json")).get("reason", "")
                    n = sum(1 for i in z.namelist() if i.startswith("data/") and "/" in i[5:])
            except Exception:  # noqa: BLE001
                n = 0
            out.append({"name": f.name, "size": f.stat().st_size, "time": f.stat().st_mtime, "reason": reason, "docs": n})
        return out

    def restore(self, name, keep_key=""):
        f = self._resolve(name)
        self.make("перед восстановлением")
        data_root = self.data_dir.resolve()
        with zipfile.ZipFile(f) as z:
            for item in z.namelist():
                if item == "backup_info.json" or item.endswith("/") or not self._safe_item(item):
                    continue
                if item == "prompts.json":
                    (self.app_dir / "prompts.json").write_bytes(z.read(item))
                elif item.startswith("data/"):
                    t = (self.data_dir / item[5:]).resolve()
                    if data_root not in t.parents:
                        continue
                    t.parent.mkdir(parents=True, exist_ok=True)
                    data = z.read(item)
                    if item == "data/settings.json" and keep_key:
                        s = json.loads(data)
                        if not s.get("api_key"):
                            s["api_key"] = keep_key
                        data = json.dumps(s, ensure_ascii=False, indent=2).encode("utf-8")
                    t.write_bytes(data)

    def loop(self):
        """Фоновая проверка: раз в минуту, копия делается только если данные менялись."""
        time.sleep(20)
        while True:
            try:
                cfg = self.get_cfg()
                if cfg.get("enabled", True):
                    due = time.time() - float(cfg.get("last_ts") or 0) >= float(cfg.get("interval_min") or 30) * 60
                    if due and self.state_hash() != cfg.get("last_hash") and self._files():
                        self.make("авто")
            except Exception:  # noqa: BLE001
                pass
            time.sleep(60)
