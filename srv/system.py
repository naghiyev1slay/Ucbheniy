# flake8: noqa
"""Часть server.py: PDF, поиск, обновление, уведомления, перенос настроек.
Выполняется в пространстве имён server.py (см. SRV_PARTS там), поэтому импорты и общие функции берутся оттуда."""

# ---------- PDF ----------
def docx_to_pdf(src: Path) -> Path:
    dst = src.with_suffix(".pdf")
    word_err = ""
    try:  # старый PDF рядом нельзя выдать за новый, если конвертация не удалась
        dst.unlink()
    except FileNotFoundError:
        pass
    except OSError:
        raise HTTPException(409, f"Файл {dst.name} открыт в другой программе: закрой его и попробуй снова.")
    if sys.platform.startswith("win"):
        try:
            import pythoncom
            import win32com.client
            pythoncom.CoInitialize()
            word = win32com.client.DispatchEx("Word.Application")
            word.Visible = False
            word.DisplayAlerts = 0
            try:
                d = word.Documents.Open(str(src.resolve()), ReadOnly=False)
                try:
                    for toc in d.TablesOfContents:
                        toc.Update()  # в PDF содержание уже с номерами страниц
                    d.Fields.Update()
                except Exception:  # noqa: BLE001
                    pass
                d.SaveAs2(str(dst.resolve()), FileFormat=17)
                d.Close(False)
            finally:
                word.Quit()
            return dst
        except ImportError:
            pass
        except Exception as e:  # noqa: BLE001
            word_err = f" Word ответил: {e}"
    import shutil
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    for cand in (r"C:\Program Files\LibreOffice\program\soffice.exe", r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"):
        if not soffice and Path(cand).exists():
            soffice = cand
    if soffice:
        conv = lambda: subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", str(src.parent), str(src)],  # noqa: E731
                                      capture_output=True, timeout=180)
        try:
            conv()
        except subprocess.TimeoutExpired:
            raise HTTPException(504, "LibreOffice не успел сделать PDF за 3 минуты. Закрой другие окна LibreOffice и попробуй ещё раз.")
        if dst.exists():
            # LibreOffice не пересчитывает поле содержания: берём настоящие номера страниц из PDF и собираем ещё раз (DOC-01)
            try:
                import docx_export as _dx
                if _dx.fix_toc_pages(src, dst):
                    conv()
            except Exception:  # noqa: BLE001
                pass
            return dst
    raise HTTPException(400, "Для PDF нужен Microsoft Word или LibreOffice на компьютере." + word_err)


@app.post("/api/pdf")
def make_pdf(body: dict):
    src = (EXPORTS_DIR / body["filename"]).resolve()
    if EXPORTS_DIR.resolve() not in src.parents or not src.exists() or src.suffix.lower() != ".docx":
        raise HTTPException(404, "Файл Word не найден, сначала собери его")
    pdf = docx_to_pdf(src)
    return {"path": str(pdf), "filename": str(pdf.relative_to(EXPORTS_DIR))}


# ---------- поиск по всему ----------
def _snip(text, q, n=90):
    i = _yo(text).find(q)
    if i < 0:
        return text[:n]
    a = max(0, i - n // 2)
    return ("…" if a else "") + text[a:i + len(q) + n // 2].replace("\n", " ") + "…"


def _yo(s):
    return (s or "").lower().replace("ё", "е")


@app.get("/api/search")
def search_all(q: str = ""):
    q = _yo(q.strip())
    if len(q) < 2:
        return []
    out = []
    for f in PROJECTS_DIR.glob("*.json"):
        try:
            p = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        name = p.get("name") or p.get("topic") or "Работа"
        in_plan = {it["heading"] for it in tu.parse_plan(p.get("plan", ""))}
        if q in _yo(name + " " + p.get("topic", "")):
            out.append({"kind": "work", "title": name, "sub": p.get("work_type", ""), "href": f"#/p/{p['id']}/text", "score": 3})
        for h, t in (p.get("sections") or {}).items():
            if h not in in_plan:
                continue  # текст, отвязавшийся от плана, не показываем
            if q in _yo(h):
                out.append({"kind": "section", "title": h, "sub": name, "href": f"#/p/{p['id']}/text", "section": h, "score": 2})
            elif q in _yo(t):
                out.append({"kind": "section", "title": h, "sub": name, "snip": _snip(t, q), "href": f"#/p/{p['id']}/text", "section": h, "score": 1})
    for f in LABS_DIR.glob("*.json"):
        try:
            lab = new_lab() | json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        name = lab_name(lab)
        hay = " ".join([name, lab["discipline"], lab["task"], lab["report"]] + [x["name"] + " " + x["content"] for x in lab["files"]]).lower()
        hay = _yo(hay)
        if q in hay:
            where = next((t for t in [lab["task"], lab["report"]] + [x["content"] for x in lab["files"]] if q in _yo(t)), "")
            out.append({"kind": "lab", "title": name, "sub": lab["discipline"], "snip": _snip(where, q) if where else "",
                        "href": f"#/lab/{lab['id']}/code", "score": 3 if q in _yo(name) else 1})
    for f in DECKS_DIR.glob("*.json"):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if q in _yo(json.dumps(d.get("slides", []), ensure_ascii=False) + (d.get("topic") or "")):
            out.append({"kind": "deck", "title": d.get("name") or d.get("topic") or "Презентация", "sub": "презентация",
                        "href": f"#/deck/{d['id']}", "score": 2})
    out.sort(key=lambda x: -x["score"])
    return out[:40]


# ---------- обновление из архива ----------
APP_VERSION = "1.0"
KEEP = {"data", "Готовые работы", "prompts.json", ".venv", ".uv", "Резервные копии", ".update_staging", ".update_rollback"}


@app.get("/api/version")
def version():
    v = RES_DIR / "VERSION"
    return {"version": v.read_text(encoding="utf-8").strip() if v.exists() else APP_VERSION}


def deps_fingerprint():
    """Что описывает библиотеки: uv.lock, а у старых версий requirements.txt."""
    return "\n".join((APP_DIR / n).read_text(encoding="utf-8") if (APP_DIR / n).exists() else "" for n in ("uv.lock", "requirements.txt"))


def find_uv():
    """uv из папки программы (так его ставит START.bat) или из PATH."""
    import shutil
    for p in (APP_DIR / ".uv" / ("uv.exe" if os.name == "nt" else "uv"),):
        if p.exists():
            return str(p)
    return shutil.which("uv") or ""


def deps_sync():
    """Библиотеки ровно по uv.lock через uv sync; без uv запасной путь через pip и requirements.txt.
    Возвращает (получилось, чем ставили)."""
    uv = find_uv()
    if uv and (APP_DIR / "uv.lock").exists():
        env = dict(os.environ, UV_LINK_MODE="copy", UV_NO_PROGRESS="1")
        for extra in (["--extra", "window", "--extra", "heic"], []):
            try:
                r = subprocess.run([uv, "sync", "--frozen", "-q", *extra], cwd=str(APP_DIR), env=env,
                                   capture_output=True, text=True, timeout=900)
            except (OSError, subprocess.TimeoutExpired):
                break
            if r.returncode == 0:
                return True, "uv"
    try:
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", str(APP_DIR / "requirements.txt")],
                           capture_output=True, text=True, timeout=900)
    except (OSError, subprocess.TimeoutExpired):
        return False, "pip"
    return r.returncode == 0, "pip"


@app.post("/api/update")
async def update_app(file: UploadFile = File(...)):
    """Обновление из zip (P2-09 аудита): пределы размера и числа файлов, проверка распакованного объёма и SHA-256 по
    MANIFEST.json, распаковка во временную папку, проверка синтаксиса Python, замена с копией старых файлов и откат,
    если не встали библиотеки. MANIFEST защищает от повреждённого архива, но не подписан: подделку целиком он не отличит."""
    if FROZEN:
        raise HTTPException(400, "Это версия .exe: чтобы обновить, закрой программу и замени папку программы новой. Папки data и «Готовые работы» перенеси в новую.")
    check_upload(file, "update")
    file.file.seek(0)
    try:
        z = zipfile.ZipFile(file.file)  # читается с диска, а не целиком в память
    except zipfile.BadZipFile:
        raise HTTPException(400, "Это не zip-архив")
    infos = z.infolist()
    if len(infos) > UPDATE_MAX_FILES:
        raise HTTPException(400, f"В архиве больше {UPDATE_MAX_FILES} файлов: это не обновление программы")
    unpacked = sum(i.file_size for i in infos)
    if unpacked > UPDATE_MAX_UNPACKED:
        raise HTTPException(400, f"В распакованном виде архив занял бы {unpacked // MB} МБ, предел {UPDATE_MAX_UNPACKED // MB} МБ")
    for i in infos:
        if i.file_size > 50 * MB and i.file_size > 200 * max(1, i.compress_size):
            raise HTTPException(400, f"Подозрительно сжатый файл «{i.filename}»: архив отклонён")
    names = [i.filename for i in infos]
    root = next((n[: -len("server.py")] for n in names if n.endswith("server.py") and n.count("/") <= 1), None)
    if root is None or not ({root + "static/app.js", root + "static/js/99-start.js"} & set(names)):
        raise HTTPException(400, "В архиве нет файлов приложения (server.py и папка static)")
    plan = []  # (имя в архиве, относительный путь)
    for i in infos:
        n = i.filename
        if not n.startswith(root) or n.endswith("/"):
            continue
        rel = n[len(root):].replace("\\", "/")
        if not rel or rel.split("/")[0] in KEEP or ".." in rel.split("/") or "__pycache__" in rel:
            continue
        if rel.startswith("/") or re.match(r"^[A-Za-z]:", rel) or Path(rel).is_absolute():
            continue  # абсолютный путь внутри архива писал бы за пределы папки программы
        t = (APP_DIR / rel).resolve()
        if APP_DIR.resolve() not in t.parents:
            continue
        plan.append((n, rel))
    manifest = None
    if root + "MANIFEST.json" in names:
        try:
            manifest = json.loads(z.read(root + "MANIFEST.json").decode("utf-8"))
            assert isinstance(manifest.get("files"), dict)
        except Exception:  # noqa: BLE001
            raise HTTPException(400, "MANIFEST.json в архиве повреждён")
    import hashlib
    import shutil
    stage = APP_DIR / ".update_staging"
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir()
    try:
        hashes = {}
        for n, rel in plan:
            t = stage / rel
            t.parent.mkdir(parents=True, exist_ok=True)
            h = hashlib.sha256()
            with z.open(n) as src, open(t, "wb") as out:
                for chunk in iter(lambda: src.read(1024 * 1024), b""):
                    h.update(chunk)
                    out.write(chunk)
            hashes[rel] = h.hexdigest()
        if manifest:
            want = {k: v for k, v in manifest["files"].items()}
            bad = [r for r, hv in hashes.items() if r != "MANIFEST.json" and want.get(r) != hv]
            lost = [r for r in want if r not in hashes]
            if bad or lost:
                raise HTTPException(400, "Архив не совпадает с MANIFEST.json: " + ", ".join((bad + lost)[:5]) +
                                    ". Скачай обновление заново.")
        for rel in hashes:
            if rel.endswith(".py"):
                try:
                    compile((stage / rel).read_text(encoding="utf-8"), rel, "exec")
                except SyntaxError as e:
                    raise HTTPException(400, f"В обновлении ошибка в {rel}, строка {e.lineno}: обновление не установлено")
        await run_in_threadpool(BACKUPS.make, "перед обновлением")
        old_req = deps_fingerprint()
        rollback = APP_DIR / ".update_rollback"
        shutil.rmtree(rollback, ignore_errors=True)
        rollback.mkdir()
        created = []
        for rel in hashes:
            cur = APP_DIR / rel
            if cur.exists():
                (rollback / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(cur, rollback / rel)
            else:
                created.append(rel)

        def undo():
            for rel in hashes:
                if (rollback / rel).exists():
                    shutil.copy2(rollback / rel, APP_DIR / rel)
            for rel in created:
                (APP_DIR / rel).unlink(missing_ok=True)
        try:
            for rel in hashes:
                (APP_DIR / rel).parent.mkdir(parents=True, exist_ok=True)
                os.replace(stage / rel, APP_DIR / rel)
        except OSError as e:
            undo()
            raise HTTPException(500, f"Не удалось заменить файлы ({e}). Всё возвращено как было.")
        pip_msg = ""
        if deps_fingerprint() != old_req:
            ok, how = deps_sync()
            if not ok:
                undo()
                deps_sync()  # окружение возвращается к старому uv.lock, насколько получится
                raise HTTPException(500, "Не удалось поставить новые библиотеки, поэтому обновление отменено и старая версия "
                                         "возвращена. Проверь интернет и попробуй снова или запусти START.bat.")
            pip_msg = f"Новые библиотеки установлены ({how})."
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return {"ok": True, "files": len(hashes), "pip": pip_msg, "version": version()["version"], "manifest": bool(manifest),
            "warning": "" if manifest else "В архиве нет MANIFEST.json, поэтому целостность файлов не проверена."}


# ---------- уведомления Windows ----------
TOAST_PS = r"""
$ErrorActionPreference = 'Stop'
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] > $null
$t = [Security.SecurityElement]::Escape($env:SW_TITLE)
$b = [Security.SecurityElement]::Escape($env:SW_BODY)
$x = New-Object Windows.Data.Xml.Dom.XmlDocument
$x.LoadXml("<toast><visual><binding template='ToastGeneric'><text>$t</text><text>$b</text></binding></visual><audio src='ms-winsoundevent:Notification.Default'/></toast>")
$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show([Windows.UI.Notifications.ToastNotification]::new($x))
"""


def _win_balloon(title, body):
    """Уведомление через значок в трее (pywin32): без скрытого PowerShell, на который ругаются антивирусы."""
    import win32api
    import win32con
    import win32gui
    wc = win32gui.WNDCLASS()
    wc.hInstance = win32api.GetModuleHandle(None)
    wc.lpszClassName = f"UchebnyPisatelNotify{int(time.time() * 1000)}"
    wc.lpfnWndProc = {win32con.WM_DESTROY: lambda *a: 0}
    cls = win32gui.RegisterClass(wc)
    hwnd = win32gui.CreateWindow(cls, "Учебный писатель", 0, 0, 0, 0, 0, 0, 0, wc.hInstance, None)
    icon = None
    ico = RES_DIR / "icon.ico"
    if ico.exists():
        try:
            icon = win32gui.LoadImage(wc.hInstance, str(ico), win32con.IMAGE_ICON, 0, 0, win32con.LR_LOADFROMFILE | win32con.LR_DEFAULTSIZE)
        except Exception:  # noqa: BLE001
            icon = None
    icon = icon or win32gui.LoadIcon(0, win32con.IDI_APPLICATION)
    nid = (hwnd, 0, win32gui.NIF_ICON | win32gui.NIF_MESSAGE | win32gui.NIF_TIP, win32con.WM_USER + 20, icon, "Учебный писатель")
    win32gui.Shell_NotifyIcon(win32gui.NIM_ADD, nid)
    win32gui.Shell_NotifyIcon(win32gui.NIM_MODIFY, (hwnd, 0, win32gui.NIF_INFO, win32con.WM_USER + 20, icon, "Учебный писатель",
                                                    body[:250], 200, title[:60], 0x00000004))
    time.sleep(8)
    win32gui.Shell_NotifyIcon(win32gui.NIM_DELETE, (hwnd, 0))
    win32gui.DestroyWindow(hwnd)
    win32gui.UnregisterClass(cls, wc.hInstance)
    return True


def show_toast(title, body):
    if not sys.platform.startswith("win"):
        return False
    try:
        return _win_balloon(title, body)
    except Exception:  # noqa: BLE001
        pass  # нет pywin32: пробуем через PowerShell
    env = dict(os.environ, SW_TITLE=title[:120], SW_BODY=body[:300])
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", TOAST_PS],
                           env=env, capture_output=True, timeout=20, creationflags=0x08000000)
        if r.returncode == 0:
            return True
    except Exception:  # noqa: BLE001
        pass
    try:  # хотя бы звук
        import ctypes
        ctypes.windll.user32.MessageBeep(0x40)
    except Exception:  # noqa: BLE001
        pass
    return False


@app.post("/api/notify")
def notify(body: dict):
    s = load_settings()
    if not s["notify"].get("on", True) and not body.get("test"):
        return {"ok": False, "off": True}
    title, text = body.get("title") or "Учебный писатель", body.get("body") or "Готово"
    threading.Thread(target=show_toast, args=(title, text), daemon=True).start()
    return {"ok": True, "windows": sys.platform.startswith("win")}


# ---------- перенос настроек ----------
CONFIG_PARTS = {
    "profile": ("Профиль студента и требования вуза", ["profile", "requirements"]),
    "models": ("Подключение (Anthropic, OctavApi, шлюз) и бюджет", ["provider", "provider_model", "model", "style_model", "search_model", "task_models", "base_url", "api_format",
                                                  "proxy", "reseller", "prices", "budget"]),
    "format": ("Оформление по ГОСТ", ["format"]),
    "persona": ("Персонализация и настройки кода", ["persona", "code"]),
    "filter": ("Стоп-слова и правила стиля", ["filter"]),
    "style": ("Мой стиль", ["style_profile"]),
    "memory": ("Мышечная память", ["memory"]),
    "notify": ("Уведомления и резервные копии", ["notify", "backup"]),
    "prompts": ("Промпты", []),
    "look": ("Внешний вид (тема, стекло, размер)", []),
    "key": ("API-ключ", ["api_key"]),
}


@app.post("/api/config/export")
def config_export(body: dict):
    s = load_settings()
    parts = [p for p in body.get("parts") or CONFIG_PARTS if p in CONFIG_PARTS]
    out = {"app": "Учебный писатель", "version": version()["version"], "exported": time.strftime("%Y-%m-%d %H:%M"), "parts": {}}
    for p in parts:
        if p == "prompts":
            out["parts"][p] = prompts.load_overrides()
        elif p == "look":
            out["parts"][p] = body.get("look") or {}
        elif p == "style":
            sp = dict(s["style_profile"])
            if not body.get("with_samples"):
                sp.pop("samples", None)  # тексты старых работ в файл переноса не кладём
            out["parts"][p] = {"style_profile": sp}
        else:
            out["parts"][p] = {k: s.get(k) for k in CONFIG_PARTS[p][1]}
            if p == "notify":
                out["parts"][p]["backup"] = {k: v for k, v in s["backup"].items() if k not in ("last_hash", "dir")}
    name = f"Учебный писатель настройки {time.strftime('%Y-%m-%d')}.json"
    EXPORTS_DIR.mkdir(exist_ok=True)
    f = EXPORTS_DIR / name
    storage.write_json(f, out)
    return {"path": str(f), "filename": name, "parts": list(out["parts"])}


@app.post("/api/config/inspect")
async def config_inspect(file: UploadFile = File(...)):
    try:
        data = json.loads((await read_limited(file, "json")).decode("utf-8-sig"))
        assert data.get("app") == "Учебный писатель" and isinstance(data.get("parts"), dict)
    except Exception:  # noqa: BLE001
        raise HTTPException(400, "Это не файл настроек «Учебного писателя»")
    CONFIG_CACHE["data"] = data
    return {"exported": data.get("exported"), "version": data.get("version"),
            "parts": [{"id": p, "title": CONFIG_PARTS[p][0]} for p in data["parts"] if p in CONFIG_PARTS]}


CONFIG_CACHE = {}


@app.post("/api/config/import")
def config_import(body: dict):
    data = CONFIG_CACHE.get("data")
    if not data:
        raise HTTPException(400, "Сначала выбери файл настроек")
    BACKUPS.make("перед импортом настроек")
    s = load_settings()
    done, look = [], None
    for p in body.get("parts") or []:
        v = data["parts"].get(p)
        if v is None or p not in CONFIG_PARTS:
            continue
        if p == "prompts":
            ov = prompts.load_overrides()
            ov.update({k: t for k, t in v.items() if k in prompts.DEFAULTS and isinstance(t, str)})
            storage.write_json(prompts.PROMPTS_PATH, ov)
        elif p == "look":
            look = v
        elif p == "memory":
            have = {m["text"].lower() for m in s.get("memory") or []}
            s["memory"] = ((s.get("memory") or []) + [m for m in v.get("memory") or [] if m.get("text", "").lower() not in have])[:MEMORY_MAX]
        elif p == "style":
            sp = v.get("style_profile") or {}
            keep = s["style_profile"].get("samples") or []
            s["style_profile"].update(sp)
            if "samples" not in sp:
                s["style_profile"]["samples"] = keep
        else:
            for k in CONFIG_PARTS[p][1]:
                if k not in v:
                    continue
                if isinstance(s.get(k), dict) and isinstance(v[k], dict):
                    s[k].update(v[k])
                elif k == "api_key" and not v[k]:
                    continue
                else:
                    s[k] = v[k]
        done.append(CONFIG_PARTS[p][0])
    write_settings(s)
    load_settings()
    return {"ok": True, "done": done, "look": look}


@app.middleware("http")
async def req_id_mw(request, call_next):
    import llm as _llm
    _llm.REQ.set(request.headers.get("x-req-id", ""))
    return await call_next(request)


@app.post("/api/cancel")
def cancel_request(body: dict):
    import llm as _llm
    _llm.cancel(body.get("id", ""))
    return {"ok": True}


@app.middleware("http")
async def no_stale_ui(request, call_next):
    resp = await call_next(request)
    if not request.url.path.startswith("/api/"):  # после обновления браузер не должен брать старые скрипты из кэша
        resp.headers["Cache-Control"] = "no-cache, must-revalidate"
    return resp
