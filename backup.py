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
        h = hashlib.md5(usedforsecurity=False)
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

    SECRET_KEYS = ("api_key", "textru_key")

    @classmethod
    def strip_secrets(cls, s):
        """Ключи и пароль прокси в копию не попадают (если пользователь сам не включил «сохранять ключ»)."""
        for k in cls.SECRET_KEYS:
            if k in s:
                s[k] = ""
        s.pop("secrets", None)  # зашифрованные ключи тоже не копируем: на другом компьютере они всё равно не расшифруются
        px = str(s.get("proxy") or "")
        if "@" in px:  # http://логин:пароль@хост:порт → http://хост:порт
            scheme, _, rest = px.rpartition("://")
            s["proxy"] = (scheme + "://" if scheme else "") + rest.rsplit("@", 1)[1]
        return s

    @staticmethod
    def verify(path):
        """Целостность копии: архив читается, контрольные суммы сходятся, каждый JSON разбирается.
        Возвращает (ok, причина, число документов)."""
        try:
            with zipfile.ZipFile(path) as z:
                bad = z.testzip()
                if bad:
                    return False, f"повреждён файл внутри архива: {bad}", 0
                names = z.namelist()
                if "backup_info.json" not in names:
                    return False, "это не резервная копия приложения (нет backup_info.json)", 0
                docs = 0
                for n in names:
                    if n.endswith(".json"):
                        try:
                            json.loads(z.read(n))
                        except ValueError:
                            return False, f"файл {n} внутри копии не читается", 0
                        docs += n.startswith(("data/projects/", "data/labs/"))
                return True, "", docs
        except zipfile.BadZipFile:
            return False, "архив повреждён или обрезан", 0
        except OSError as e:
            return False, f"файл не читается: {e}", 0

    def make(self, reason="авто"):
        with self._lock:
            cfg = self.get_cfg()
            folder = self.folder()
            name = f"Резервная копия {time.strftime('%Y-%m-%d %H-%M-%S')}.zip"
            target = folder / name
            n = 1
            while target.exists():  # две копии в одну секунду не затирают друг друга
                n += 1
                name = f"Резервная копия {time.strftime('%Y-%m-%d %H-%M-%S')} ({n}).zip"
                target = folder / name
            tmp = folder / f".{name}.tmp"
            try:
                with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
                    for f in self._files():
                        if f.name == "settings.json" and f.parent == self.data_dir:
                            s = json.loads(f.read_text(encoding="utf-8"))
                            if not cfg.get("include_key"):
                                s = self.strip_secrets(s)
                            else:  # пользователь сам попросил копию с ключом: на другом компьютере DPAPI не расшифруется
                                import secretstore
                                s = secretstore.unseal(s)
                                s.pop("secrets_lost", None)
                            z.writestr("data/settings.json", json.dumps(s, ensure_ascii=False, indent=2))
                            continue
                        arc = "prompts.json" if f.name == "prompts.json" and f.parent == self.app_dir else \
                            "data/" + f.relative_to(self.data_dir).as_posix()
                        z.write(f, arc)
                    z.writestr("backup_info.json", json.dumps({"created": time.time(), "reason": reason, "format": 2}, ensure_ascii=False))
                ok, why, _ = self.verify(tmp)
                if not ok:
                    raise OSError(f"Копия не прошла проверку: {why}")
                import os
                os.replace(tmp, target)  # готовая копия появляется целиком или не появляется вовсе
            finally:
                if tmp.exists():
                    try:
                        tmp.unlink()
                    except OSError:
                        pass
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
        try:
            json.loads(data)
        except ValueError:
            raise ValueError("Эта работа в копии повреждена, восстановить её нельзя. Текущая версия не тронута.")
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
                broken = False
            except Exception:  # noqa: BLE001
                n, broken = 0, True
            out.append({"name": f.name, "size": f.stat().st_size, "time": f.stat().st_mtime, "reason": reason, "docs": n, "broken": broken})
        return out

    def plan(self, name):
        """Что будет восстановлено: список работ и лаб в копии, дата, есть ли настройки. Ничего не меняет."""
        f = self._resolve(name)
        ok, why, n = self.verify(f)
        info = {}
        if ok:
            with zipfile.ZipFile(f) as z:
                info = json.loads(z.read("backup_info.json"))
                names = z.namelist()
        return {"ok": ok, "error": why, "docs": self.docs(name) if ok else [], "count": n, "created": info.get("created"),
                "reason": info.get("reason", ""), "settings": ok and "data/settings.json" in names,
                "prompts": ok and "prompts.json" in names}

    def restore(self, name, keep_secrets=None):
        """Полное восстановление. Сначала проверка всей копии, потом копия текущих данных, потом запись файлов
        по одному атомарно. Файлы, которых нет в копии, не удаляются: восстановление возвращает, а не стирает."""
        import storage
        f = self._resolve(name)
        ok, why, _ = self.verify(f)
        if not ok:
            raise ValueError(f"Копию нельзя восстановить: {why}. Текущие данные не тронуты.")
        before = self.make("перед восстановлением")  # если что-то пойдёт не так, к текущему состоянию можно вернуться
        data_root = self.data_dir.resolve()
        written = 0
        with zipfile.ZipFile(f) as z:
            for item in z.namelist():
                if item == "backup_info.json" or item.endswith("/") or not self._safe_item(item):
                    continue
                data = z.read(item)
                if item == "prompts.json":
                    storage.atomic_write(self.app_dir / "prompts.json", data, keep_bak=False)
                    written += 1
                elif item.startswith("data/"):
                    t = (self.data_dir / item[5:]).resolve()
                    if data_root not in t.parents:
                        continue
                    if item == "data/settings.json" and keep_secrets:
                        s = json.loads(data)
                        for k, v in keep_secrets.items():  # ключей в копии нет: оставляем текущие
                            if v and not s.get(k):
                                s[k] = v
                        data = json.dumps(s, ensure_ascii=False, indent=2).encode("utf-8")
                    storage.atomic_write(t, data, keep_bak=False)
                    written += 1
        return {"files": written, "safety_copy": before["name"]}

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
