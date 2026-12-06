"""Локальный сервер приложения. Работает только на 127.0.0.1, наружу не виден."""
import base64
import io
import httpx
import json
import storage
import os
import re
import zipfile
import subprocess
import sys
import time
import threading
import uuid
from pathlib import Path

from fastapi import Body, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

import codetools
import office
import textru
import plagiat
import prompts
import quality
import sources_db
import textutils as tu
from docx_export import DEFAULT_FMT, build_article_docx, build_docx, build_lab_docx, build_plain_docx, build_template_docx
from llm import LLM, MODELS, friendly_error
from pptx_export import THEMES, build_pptx, parse_slides
from usage import DEFAULT_PRICES, Usage
from backup import Backups, default_dir
from history import History
import docx_tools
import runner

FROZEN = bool(getattr(sys, "frozen", False))  # запущено из .exe (PyInstaller)
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
RES_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))  # где лежат static и прочие ресурсы
DATA_DIR = APP_DIR / "data"
PROJECTS_DIR = DATA_DIR / "projects"
LABS_DIR = DATA_DIR / "labs"
DECKS_DIR = DATA_DIR / "decks"
BATCH_DIR = DATA_DIR / "batches"
EXPORTS_DIR = APP_DIR / "Готовые работы"
SETTINGS_PATH = DATA_DIR / "settings.json"
for d in (PROJECTS_DIR, LABS_DIR, DECKS_DIR, BATCH_DIR, EXPORTS_DIR):
    d.mkdir(parents=True, exist_ok=True)

CHARS_PER_PAGE = 1800
MANUAL_LIMIT = 400000  # храним методичку целиком; в запрос идёт нужная часть

# ---------- пределы загрузок (P1-03 аудита) ----------
# Крупные файлы поддерживаются намеренно: пределы высокие и свои у каждого вида загрузки. Размер проверяется
# до чтения (FastAPI уже держит большой файл во временном файле на диске), содержимое читается потоком.
MB = 1024 * 1024
UPLOAD_LIMITS = {
    "doc": (300 * MB, "методички и материалы (PDF, DOCX, TXT)"),
    "docx": (200 * MB, "документы Word"),
    "report": (200 * MB, "отчёты Антиплагиата"),
    "image": (40 * MB, "одно фото или картинка"),
    "ocr_total": (250 * MB, "все фото одного распознавания вместе"),
    "json": (20 * MB, "файл настроек"),
    "data": (2 * MB, "файл исходных данных лабы"),
    "update": (400 * MB, "архив обновления"),
}
UPDATE_MAX_UNPACKED = 1536 * MB
UPDATE_MAX_FILES = 20000


def upload_size(file):
    """Размер загруженного файла без чтения в память."""
    f = file.file
    pos = f.tell()
    f.seek(0, 2)
    size = f.tell()
    f.seek(pos)
    return size


def check_upload(file, kind):
    limit, what = UPLOAD_LIMITS[kind]
    size = upload_size(file)
    if size > limit:
        raise HTTPException(413, f"Файл «{file.filename}» весит {size / MB:.0f} МБ, а предел для этого вида загрузки "
                                 f"({what}) {limit // MB} МБ.")
    return size


async def read_limited(file, kind):
    """Проверка размера до чтения, потом содержимое целиком (для файлов, которые парсер ждёт байтами)."""
    check_upload(file, kind)
    await file.seek(0)
    return await file.read()
USAGE = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0}
SPEND = Usage(DATA_DIR / "usage.json")
HIST = History(DATA_DIR / "history")

from contextlib import asynccontextmanager  # noqa: E402


@asynccontextmanager
async def lifespan(_app):
    _start_background()  # новый способ запуска фоновых задач FastAPI (старый on_event устарел)
    yield


# справка OpenAPI и /docs в готовом приложении не нужны (P2-10 аудита)
app = FastAPI(title="Учебный писатель", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

# ---------- защита локального API от чужих сайтов (P2-10 аудита) ----------
# Сервер слушает только 127.0.0.1, но браузер может отправить туда запрос со стороннего сайта. Поэтому:
# 1) Host должен быть локальным (защита от DNS rebinding);
# 2) запрос, который что-то меняет, должен нести секрет этого запуска (заголовок X-UW-Token из страницы приложения)
#    или прийти со своего же адреса (Origin), как sendBeacon при закрытии окна.
import secrets as _secrets  # noqa: E402
from fastapi.responses import HTMLResponse  # noqa: E402
SESSION_SECRET = _secrets.token_urlsafe(32)
LOCAL_HOSTS = {"127.0.0.1", "localhost", "[::1]", "::1"}


@app.middleware("http")
async def local_only(request, call_next):
    host = (request.headers.get("host") or "").strip().lower()
    hostname = host.rsplit(":", 1)[0] if not host.startswith("[") else host.split("]")[0] + "]"
    if hostname not in LOCAL_HOSTS:
        return JSONResponse({"detail": "Запрос не к локальному приложению"}, status_code=403)
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        tok = request.headers.get("x-uw-token", "")
        origin = request.headers.get("origin", "")
        same = origin in (f"http://{host}", f"https://{host}")
        if not (_secrets.compare_digest(tok, SESSION_SECRET) if tok else same):
            return JSONResponse({"detail": "Запрос отклонён: он пришёл не из окна приложения"}, status_code=403)
    return await call_next(request)


from fastapi.exceptions import RequestValidationError  # noqa: E402


@app.exception_handler(RequestValidationError)
async def bad_request(request, exc):
    miss = [".".join(str(x) for x in e.get("loc", [])[1:]) for e in exc.errors()]
    return JSONResponse({"error": "В запросе не хватает данных: " + ", ".join(m for m in miss if m)}, status_code=400)


@app.exception_handler(Exception)
async def any_error(request, exc):
    if isinstance(exc, KeyError):
        return JSONResponse({"error": f"В запросе не хватает поля «{exc.args[0]}»"}, status_code=400)
    import traceback
    print(traceback.format_exc())
    return JSONResponse({"error": f"Внутренняя ошибка: {type(exc).__name__}: {str(exc)[:200]}. Подробности в data/log.txt"}, status_code=500)


def _backup_cfg():
    return load_settings()["backup"]


def _backup_set(values):
    s = load_settings()
    s["backup"].update(values)
    write_settings(s)


BACKUPS = Backups(APP_DIR, DATA_DIR, _backup_cfg, _backup_set)


def housekeeping():
    """При запуске: чистим корзину старше 30 дней и картинки, на которые больше ничто не ссылается."""
    time.sleep(15)
    try:
        trash_purge({})
    except Exception:  # noqa: BLE001
        pass
    try:
        refs = set()
        for d in (PROJECTS_DIR, LABS_DIR, TRASH_DIR):
            for f in d.glob("*.json") if d.exists() else []:
                txt = f.read_text(encoding="utf-8", errors="ignore")
                refs.update(re.findall(r"[\w\-]+\.png", txt))
        for folder in (DATA_DIR / "figures", SHOTS_DIR):
            for png in folder.glob("*.png") if folder.exists() else []:
                if png.name not in refs and time.time() - png.stat().st_mtime > 86400:
                    png.unlink(missing_ok=True)
    except Exception:  # noqa: BLE001
        pass


def _start_background():
    threading.Thread(target=BACKUPS.loop, daemon=True).start()
    threading.Thread(target=housekeeping, daemon=True).start()


@app.get("/api/backups")
def backups_list():
    return {"items": BACKUPS.list(), "folder": str(BACKUPS.folder())}


@app.post("/api/backups/now")
def backups_now():
    return BACKUPS.make("вручную")


@app.get("/api/net_check")
def net_check():
    """Есть ли связь с API: любой HTTP-ответ сервера значит, что интернет есть."""
    s = load_settings()
    url = (s["base_url"] or "https://api.anthropic.com").rstrip("/")
    try:
        import httpx
        httpx.get(url, timeout=6, proxy=s["proxy"] or None)
        return {"ok": True}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": str(e)[:200]}


@app.post("/api/backups/restore")
def backups_restore(body: dict):
    try:
        BACKUPS.restore(body["name"], keep_key=load_settings()["api_key"])
    except FileNotFoundError:
        raise HTTPException(404, "Копия не найдена")
    return {"ok": True}


@app.get("/api/backups/docs")
def backups_docs(name: str):
    try:
        return BACKUPS.docs(name)
    except FileNotFoundError:
        raise HTTPException(404, "Копия не найдена")


@app.post("/api/backups/restore_one")
def backups_restore_one(body: dict):
    try:
        BACKUPS.restore_one(body["name"], body["item"])
    except FileNotFoundError:
        raise HTTPException(404, "В копии нет такой работы")
    return {"ok": True}


LAST_PING = {"t": 0.0, "busy": False}


@app.get("/api/ping")
def ping(busy: int = 0):
    LAST_PING["t"] = time.time()
    LAST_PING["busy"] = bool(busy)  # идёт генерация или очередь: окно спросит перед закрытием
    return {"ok": True}


# ---------- настройки ----------
GATEWAY_MODELS = ["sonnet-5.5", "opus-5.5", "haiku-5.5", "fable-5.2", "fable-5.1", "opus-5", "sonnet-5",
                  "gpt-6.2-sol", "gpt-6.1-sol", "gpt-6-sol", "gpt-6.2-astra", "gpt-6-astra", "gpt-6-luna", "gpt-6.1-terra",
                  "gemini-4-argon", "gemini-4-neon", "gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.6-flash",
                  "gemini-3.5-flash-lite", "gemini-carbon", "grok-4.7", "grok-4.6", "deepseek-v4.1", "deepseek-v4.1-flash-1017",
                  "glm-5.4", "glm-5.3", "glm-5.3-flash", "kimi-k3.1-pro", "kimi-k3.1-pro-highspeed", "kimi-k3", "kimi-k2.7",
                  "qwen-3.8-max", "qwen-3.7-flash"]
# Модель одна на все задачи: Claude Opus 5.5. Выбор моделей убран из интерфейса (правка 4 версии 2.1).
# Для OpenAI-совместимого шлюза название модели можно вписать в «Подключении»: там имена бывают другие.
MAIN_MODEL = "claude-opus-5-5"
# OctavApi (octavapi.shop): один ключ на много моделей. Claude-модели принимаются в формате Anthropic по корневому адресу,
# список моделей отдаёт OpenAI-адрес /v1/models (проверка ключа без списания токенов).
OCTAVA_BASE = "https://octavapi.shop"
PROVIDERS = ("anthropic", "octava", "custom")
PROFILE_KEYS = ["student", "group", "university", "faculty", "specialty", "department", "course", "city", "ministry", "supervisor", "gender"]


def default_settings():
    s = {"api_key": "", "provider": "anthropic", "provider_model": "", "proxy": "", "base_url": "", "api_format": "anthropic", "model": MAIN_MODEL,
         "style_model": MAIN_MODEL, "search_model": MAIN_MODEL,
         "task_models": {k: "" for k in ("plan", "text", "code", "report", "explain", "review", "slides", "trainer")},
         "memory": [], "python_path": "", "textru_key": "", "code": {"vs_project": True, "listing_images": False, "guard": True, "run_ack": False},
         "persona": {"name": "", "work_type": "Курсовой проект", "pages": 30, "level": "студент бакалавриата", "discipline": "",
                     "language": "", "ide": "", "comments": "средне", "naming": "английские", "explain": "простыми словами",
                     "start": "home", "tips": True, "wishes": ""},
         "notify": {"on": True, "sound": True},
         "style_profile": {"use": False, "with_examples": True, "samples": [], "description": "", "examples": ""},
         "profile": {k: "" for k in PROFILE_KEYS}, "requirements": "", "format": dict(DEFAULT_FMT),
         "filter": dict(tu.DEFAULT_FILTER),
         "prices": json.loads(json.dumps(DEFAULT_PRICES)),
         "budget": {"limit_usd": 0, "rate_rub": 0, "block": True},
         "reseller": {"enabled": False, "balance": 1000000, "since": "", "out_factor": 1,
                      "mult": {"sonnet": 2, "opus": 4, "fable": 8, "haiku": 1}, "economy": False},
         "backup": {"enabled": True, "dir": "", "interval_min": 30, "keep": 30, "include_key": False,
                    "last_ts": 0, "last_hash": ""}}
    return s


MEMORY_MAX = 40
NESTED = ("profile", "format", "filter", "prices", "budget", "backup", "reseller", "task_models", "style_profile", "notify")
# прошлые значения по умолчанию: если в настройках лежит ровно такой текст, значит его не трогали, и берём новый
OLD_FILTER_DEFAULTS = {"replacements": [tu.DEFAULT_REPLACEMENTS.replace("на сегодняшний день => сегодня\n", "в настоящее время => сейчас\nна сегодняшний день => сейчас\n")]}


def load_settings():
    s = default_settings()
    if SETTINGS_PATH.exists():
        try:
            saved = storage.read_json(SETTINGS_PATH)
        except ValueError:
            saved = {}
        f = saved.get("filter") or {}
        for k, olds in OLD_FILTER_DEFAULTS.items():
            if f.get(k) in olds:
                f.pop(k)
        for k in NESTED:
            v = saved.pop(k, {}) or {}
            if k in ("prices", "reseller"):
                for kk, vv in v.items():
                    if isinstance(vv, dict) and isinstance(s[k].get(kk), dict):
                        s[k][kk].update(vv)
                    else:
                        s[k][kk] = vv
            else:
                s[k].update(v)
        s.update(saved)
    if s.get("provider") == "octava":
        s["base_url"], s["api_format"] = OCTAVA_BASE, "anthropic"
    elif s.get("provider") == "anthropic":
        s["base_url"], s["api_format"] = "", "anthropic"
    if s.get("api_format") != "openai":
        m = (s.get("provider_model") or "").strip() if s.get("provider") != "anthropic" else ""
        s["model"] = s["style_model"] = s["search_model"] = m or MAIN_MODEL
        s["task_models"] = {k: "" for k in s["task_models"]}
    prompts.PROFILE["profile"] = s["profile"]
    prompts.PROFILE["requirements"] = s["requirements"]
    prompts.PROFILE["filter"] = s["filter"]
    prompts.PROFILE["style_profile"] = s["style_profile"]
    prompts.PROFILE["memory"] = s.get("memory") or []
    prompts.PROFILE["persona"] = s.get("persona") or {}
    runner.PY_OVERRIDE["path"] = s.get("python_path") or ""
    runner.GUARD["on"] = s["code"].get("guard", True) is not False
    runner.GUARD["deny"] = [DATA_DIR] + ([Path(s["backup"]["dir"])] if s["backup"].get("dir") else [])
    import docx_export
    docx_export.LISTING_IMAGES["on"] = bool(s["code"].get("listing_images"))
    return s


def _strip_defaults(cur, dflt):
    """Сохраняем только то, что пользователь поменял. Тогда исправления значений по умолчанию
    (цены, стоп-слова, замены) в новых версиях доходят и до уже установленного приложения."""
    if isinstance(cur, dict) and isinstance(dflt, dict):
        out = {}
        for k, v in cur.items():
            if k in dflt:
                sv = _strip_defaults(v, dflt[k])
                if sv is not _SAME:
                    out[k] = sv
            else:
                out[k] = v
        return out if out else _SAME
    return _SAME if cur == dflt else cur


_SAME = object()


def write_settings(s):
    d = default_settings()
    out = {}
    for k, v in s.items():
        if k in ("filter", "prices", "reseller", "budget", "backup", "format", "notify"):
            sv = _strip_defaults(v, d.get(k))
            if sv is not _SAME:
                out[k] = sv
        else:
            out[k] = v
    storage.write_json(SETTINGS_PATH, out)


def title_from_profile():
    pr = load_settings()["profile"]
    return {"ministry": pr.get("ministry", ""), "university": pr.get("university", ""), "faculty": pr.get("faculty", ""),
            "specialty": pr.get("specialty", ""), "department": pr.get("department", ""),
            "student": pr.get("student", ""), "group": pr.get("group", ""), "supervisor": pr.get("supervisor", ""),
            "gender": pr.get("gender", ""), "city": pr.get("city", ""), "year": ""}  # пустой год = год сборки


def public_settings(s):
    k = s["api_key"]
    env = os.environ.get("ANTHROPIC_API_KEY", "")
    return {"has_key": bool(k), "key_hint": f"{k[:10]}…{k[-4:]}" if len(k) > 16 else "",
            "provider": s.get("provider", "anthropic"), "provider_model": s.get("provider_model", ""), "main_model": MAIN_MODEL,
            "env_key_hint": f"{env[:10]}…{env[-4:]}" if env and not k and len(env) > 16 else "",
            "onedrive": "onedrive" in str(APP_DIR).lower(), "app_dir": str(APP_DIR),
            "python_path": s.get("python_path", ""), "python_used": " ".join(runner.python_exe() or []),
            "has_textru": bool(s.get("textru_key")), "code": s["code"], "dotnet": codetools.dotnet_sdks()[-1:] or [], "persona": s["persona"],
            "proxy": s["proxy"], "base_url": s["base_url"], "api_format": s["api_format"], "model": s["model"],
            "style_model": s["style_model"], "search_model": s["search_model"], "task_models": s["task_models"],
            "gateway_models": GATEWAY_MODELS,
            "profile": s["profile"], "requirements": s["requirements"], "format": s["format"],
            "filter": s["filter"], "filter_default": tu.DEFAULT_FILTER, "memory": s.get("memory") or [], "notify": s["notify"],
            "style_profile": {k: v for k, v in s["style_profile"].items() if k != "samples"}
            | {"samples": [{"name": x["name"], "chars": len(x["text"])} for x in s["style_profile"]["samples"]]},
            "prices": s["prices"], "prices_default": DEFAULT_PRICES, "budget": s["budget"], "reseller": s["reseller"],
            "backup": {k: v for k, v in s["backup"].items() if k != "last_hash"},
            "backup_dir_default": str(default_dir(APP_DIR)),
            "models": [{"id": v, "label": lbl} for lbl, v in MODELS.items()]}


def make_llm(kind="model", doc=None, task=None):
    """doc: ("project"|"lab"|"deck"|"batch", id, название) для учёта расхода по работам."""
    s = load_settings()
    if not s["api_key"]:
        raise HTTPException(400, "Не указан API-ключ. Открой «Настройки» и вставь ключ.")
    b = s["budget"]
    limit = float(b.get("limit_usd") or 0)
    if limit and b.get("block", True) and SPEND.month() >= limit:
        raise HTTPException(400, f"Месячный лимит ${limit:g} исчерпан (потрачено ${SPEND.month():.2f}). "
                                 "Подними лимит или отключи блокировку в «Настройках», раздел «Расход».")
    r = s["reseller"]
    if r.get("enabled") and b.get("block", True) and float(r.get("balance") or 0):
        used = SPEND.units_total(r.get("since") or "")
        if used >= float(r["balance"]):
            raise HTTPException(400, f"Токены посредника закончились: потрачено {used:,.0f} из {float(r['balance']):,.0f}. "
                                     "Пополни ключ и обнови баланс в «Настройках».".replace(",", " "))
    model = (s["task_models"].get(task) or "").strip() if task else ""
    llm = LLM(s["api_key"], model or s[kind], USAGE, proxy=s["proxy"], base_url=s["base_url"], api_format=s["api_format"])
    llm.fallback_model = s["model"] if (model or s[kind]) != s["model"] else ""
    prices = s["prices"]
    llm.on_usage = lambda m, i, o, cr, cw, web: SPEND.add(prices, m, i, o, cr, cw, web, doc, reseller=r)
    return llm


SUMMARY_DIR = DATA_DIR / "summaries"
SUMMARY_DIR.mkdir(parents=True, exist_ok=True)


def summarize(text, doc=None):
    """Выжимка длинной методички. Делается один раз на каждый уникальный текст и хранится в data/summaries."""
    import hashlib
    h = hashlib.md5(text.encode("utf-8")).hexdigest()
    f = SUMMARY_DIR / f"{h}.txt"
    if f.exists():
        return f.read_text(encoding="utf-8")
    llm = make_llm(doc=doc, task="review")
    out = llm.complete("Ты аккуратно сжимаешь учебно-методические материалы, не теряя требований и заданий.",
                       prompts.fill(prompts.get("manual_summary"), text=text[:150000]), 12000)
    if llm.truncated:
        # обрезанная выжимка навсегда испортила бы все следующие лабы: не сохраняем, а дальше работаем с исходником
        return text[:60000]
    f.write_text(out, encoding="utf-8")
    return out


def economy_on():
    r = load_settings()["reseller"]
    return bool(r.get("economy"))


def eco_p(p):
    """Копия проекта для промпта: в режиме экономии длинная методичка заменяется выжимкой. Плюс эталонные работы."""
    p = dict(p, _refs=refs_for_project(p))
    if economy_on() and len(p.get("manual") or "") > 8000:
        return dict(p, manual=summarize(p["manual"], pdoc(p)))
    return p


def eco_l(lab):
    lab = dict(lab, _refs=refs_for_lab(lab))
    mats = lab.get("materials") or []
    total = sum(len(m.get("text", "")) for m in mats)
    if economy_on() and total > 8000:
        pdfs = [m for m in mats if m.get("pdf_on")]  # PDF целиком включён явно: его не сжимаем
        rest = [m for m in mats if not m.get("pdf_on")]
        if not rest:
            return lab
        joined = "\n\n".join(f"[{m['name']}]\n{m['text']}" for m in rest)
        return dict(lab, materials=pdfs + [{"name": "Выжимка методички", "text": summarize(joined, ldoc(lab))}])
    return lab


def pdoc(p):
    return ("project", p["id"], p.get("name") or p.get("topic") or "Работа")


@app.get("/api/usage")
def usage_summary():
    s = load_settings()
    r = s["reseller"]
    return SPEND.summary() | {"budget": s["budget"], "session": USAGE, "reseller": r,
                              "units_used": SPEND.units_total(r.get("since") or "")}


@app.get("/api/settings")
def get_settings():
    return public_settings(load_settings()) | {"usage": USAGE}


@app.put("/api/settings")
def put_settings(body: dict):
    s = load_settings()
    for k in ("proxy", "base_url", "api_format", "model", "style_model", "search_model", "requirements", "python_path", "provider_model"):
        if k in body:
            s[k] = (body[k] or "").strip()
    if body.get("provider") in PROVIDERS:
        if body["provider"] != s.get("provider"):
            s["provider_model"] = body.get("provider_model", "")
        s["provider"] = body["provider"]
        if s["provider"] == "custom" and s.get("base_url") in ("", OCTAVA_BASE) and "base_url" not in body:
            s["base_url"] = ""
    for k in ("profile", "format", "filter", "prices", "budget", "backup", "reseller", "task_models", "style_profile", "notify", "code", "persona"):
        if isinstance(body.get(k), dict):
            was = bool(s["reseller"].get("enabled"))
            s[k].update(body[k])
            if k == "reseller" and s["reseller"].get("enabled") and not was and not s["reseller"].get("since"):
                s["reseller"]["since"] = time.strftime("%Y-%m-%d")  # прошлые траты с официальным ключом не считаем
    if isinstance(body.get("memory"), list):
        s["memory"] = [{"text": str(m.get("text", "")).strip()[:600], "scope": m.get("scope") if m.get("scope") in prompts.MEMORY_SCOPES else "all",
                        "only": str(m.get("only", "")).strip()[:60],
                        "on": bool(m.get("on", True)), "added": m.get("added") or time.strftime("%d.%m.%Y"), "source": m.get("source", "")}
                       for m in body["memory"] if str(m.get("text", "")).strip()][:MEMORY_MAX]
    if "textru_key" in body:
        s["textru_key"] = str(body["textru_key"] or "").strip()
    if body.get("api_key"):
        s["api_key"] = body["api_key"].strip()
    if body.get("clear_key"):
        s["api_key"] = ""
    if body.get("use_env_key") and os.environ.get("ANTHROPIC_API_KEY"):
        s["api_key"] = os.environ["ANTHROPIC_API_KEY"].strip()
    write_settings(s)
    return public_settings(load_settings())  # заново: подключение (адрес, формат, модель) выводится из провайдера


def pick_opus(ids):
    """Из списка моделей шлюза выбирает Claude Opus 5.5: имена бывают claude-opus-5-5, claude-opus-5.5, opus-5.5 и т.п."""
    low = {i: i.lower().replace("_", "-") for i in ids}
    exact = [i for i, v in low.items() if "opus" in v and re.search(r"5[.-]?5(?!\d)", v)]
    if exact:
        return sorted(exact, key=lambda i: (("thinking" in low[i]) or ("fast" in low[i]), len(i)))[0]
    opus = [i for i, v in low.items() if "opus" in v]
    if opus:
        ver = lambda i: [int(x) for x in re.findall(r"\d+", low[i])[:2]]  # noqa: E731
        return sorted(opus, key=ver)[-1]
    return ""


@app.post("/api/settings/provider_models")
def provider_models(body: dict | None = None):
    """Проверка ключа шлюза без списания токенов: GET /v1/models. Находит ID Claude Opus 5.5 и по желанию сохраняет его."""
    s = load_settings()
    if not s["api_key"]:
        return {"ok": False, "message": "Сначала вставь ключ."}
    base = OCTAVA_BASE if s.get("provider") == "octava" else (s.get("base_url") or "https://api.anthropic.com").rstrip("/")
    url = base + ("/models" if base.endswith("/v1") else "/v1/models")
    try:
        with httpx.Client(proxy=s["proxy"] or None, timeout=30) as c:
            r = c.get(url, headers={"Authorization": f"Bearer {s['api_key']}", "x-api-key": s["api_key"], "anthropic-version": "2023-06-01"})
    except httpx.HTTPError as e:
        return {"ok": False, "message": f"Нет связи с {base}: {e}"}
    if r.status_code in (401, 403) or "2001" in r.text[:300]:
        t = r.text.lower()
        why = ("ключ отозван в кабинете, вставь действующий" if "revoked" in t else
               "лишний пробел или вставлен промокод вместо ключа" if "not accepted" in t else "проверь, что вставлен ключ из раздела «Ключи»")
        return {"ok": False, "message": f"Ключ не принят: {why}."}
    if r.status_code != 200:
        return {"ok": False, "message": f"Шлюз ответил {r.status_code}: {r.text[:200]}"}
    try:
        ids = [m.get("id") for m in (r.json().get("data") or []) if m.get("id")]
    except ValueError:
        return {"ok": False, "message": "Шлюз вернул не JSON: проверь адрес."}
    claude = [i for i in ids if "claude" in i.lower() or any(w in i.lower() for w in ("opus", "sonnet", "haiku"))]
    pick = pick_opus(ids)
    if body and body.get("apply") and pick:
        s["provider_model"] = pick
        write_settings(s)
        load_settings()
    return {"ok": True, "models": ids, "claude": claude, "pick": pick, "count": len(ids),
            "message": (f"Ключ работает, моделей: {len(ids)}. Claude Opus 5.5 на этом ключе: {pick}." if pick else
                        f"Ключ работает, моделей: {len(ids)}, но Claude Opus среди них не нашлось. Выбери ID вручную.")}


@app.post("/api/settings/test")
def test_key(body: dict | None = None):
    try:
        llm = make_llm()
        if body and body.get("model"):
            llm.model = body["model"].strip()
        llm.complete("Отвечай одним словом.", "Скажи: работает", 10)
        return {"ok": True, "message": f"Работает: модель {llm.model} ответила."}
    except HTTPException as e:
        return {"ok": False, "message": e.detail}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "message": friendly_error(e)}


# ---------- разделы сервера ----------
# server.py разбит на части по разделам (папка srv, пункт 19 чек-листа). Каждая часть выполняется в пространстве
# имён этого модуля: функции видны друг другу как в одном файле, а код каждого раздела лежит в своём файле.
SRV_PARTS = ['projects', 'uploads', 'generate', 'export', 'labs', 'decks', 'batches', 'tools', 'sources', 'queue', 'code', 'models', 'figures', 'memory', 'system']
for _part in SRV_PARTS:
    _f = RES_DIR / "srv" / f"{_part}.py"
    exec(compile(_f.read_text(encoding="utf-8"), str(_f), "exec"), globals())  # noqa: S102


import hub  # noqa: E402  новый код учебного центра живёт в отдельном модуле (пункт 19: server.py дальше не растёт)
hub.attach(sys.modules[__name__])
app.include_router(hub.router)
@app.get("/", include_in_schema=False)
@app.get("/index.html", include_in_schema=False)
def index_page():
    """Страница приложения с секретом этого запуска: чужой сайт прочитать его не может."""
    html = (RES_DIR / "static" / "index.html").read_text(encoding="utf-8")
    html = html.replace("<head>", f'<head>\n<meta name="uw-token" content="{SESSION_SECRET}">', 1)
    return HTMLResponse(html, headers={"Cache-Control": "no-store"})


app.mount("/", StaticFiles(directory=RES_DIR / "static", html=True), name="static")

