# flake8: noqa
"""Часть server.py: Работы: создание, сохранение, корзина, перенумерация плана.
Выполняется в пространстве имён server.py (см. SRV_PARTS там), поэтому импорты и общие функции берутся оттуда."""

# ---------- проекты ----------
def new_project():
    return {
        "id": uuid.uuid4().hex[:10], "created": time.time(), "updated": time.time(),
        "name": "", "work_type": "Курсовой проект", "topic": "", "discipline": "", "pages": 30,
        "level": "студент бакалавриата", "wishes": "", "style_wishes": "", "plan_wishes": "",
        "manual": "", "manual_name": "", "manual_pdf": None, "manual_pdf_on": False, "plagiat": None, "textru": {}, "project_memory": [], "remarks_text": "", "espd": {}, "last_input": "", "plan": "", "sections": {}, "section_wishes": {},
        "title": title_from_profile(),
        "export": {"title": True, "toc": True, "fix": True},
        "options": {"app": False, "listings": False, "appendix_code": False, "tables": False, "figures": False,
                    "examples": True, "formulas": False},
        "extras": {"defense_speech": "", "defense_questions": "", "slides_plan": ""},
        "files": [], "notes": "", "code_raw": "",
        "slides": [], "slides_theme": "academic", "slides_count": 10, "slides_wishes": "",
        "slides_title": True, "slides_sources": True, "slides_custom": {"on": False, "accent": "", "bg": "", "title": "", "text": "", "dark_bg": "",
                                                "font": "", "font_title": "", "layout": "", "logo": "", "logo_all": False}, "slides_photos": [],
        "article": {"authors": "", "journal": "", "journal_req": "", "udk": "", "title": ""},
        "style_mode": "academic", "passport": {}, "quality_run": {},
        "vkr": {"degree": "", "assignment": "", "base": "", "goal_tasks": "", "object_subject": "", "methods": "", "novelty": "",
                "approbation": "", "economics": False, "safety": False},
        "figures": {}, "checklist": [],
        "status": "", "grade": "", "base": False, "status_at": 0, "trainer_log": [], "found_sources": [],
    }


def ppath(pid):
    if not pid.isalnum():
        raise HTTPException(400, "bad id")
    return PROJECTS_DIR / f"{pid}.json"


def load_project(pid):
    f = ppath(pid)
    if not f.exists():
        raise HTTPException(404, "Проект не найден")
    p = new_project()
    try:
        saved = storage.read_json(f)
    except ValueError:
        raise HTTPException(500, "Файл работы повреждён. Восстанови его из резервной копии в «Настройках».")
    for k in ("title", "options", "extras", "export", "article", "vkr", "slides_custom"):
        v = saved.pop(k, {})
        if isinstance(v, dict):  # файл старой версии мог хранить здесь null или список: берём значения по умолчанию
            p[k].update(v)
    for k in ("sections", "plan", "topic"):
        if k in saved and not isinstance(saved[k], type(p[k])):
            saved.pop(k)
    p.update(saved)
    return p


def save_project(p):
    p["updated"] = time.time()
    storage.write_json(ppath(p["id"]), p)


def progress(p):
    todo = tu.writable(tu.parse_plan(p["plan"]))
    done = sum(1 for it in todo if p["sections"].get(it["heading"], "").strip())
    return done, len(todo)


@app.get("/api/projects")
def list_projects():
    out = []
    for f in PROJECTS_DIR.glob("*.json"):
        try:
            p = storage.read_json(f)
        except Exception:  # noqa: BLE001
            out.append({"id": f.stem, "name": f"Повреждённый файл {f.name}", "topic": "", "work_type": "ошибка", "updated": f.stat().st_mtime,
                        "done": 0, "total": 0, "words": 0, "cost": 0, "status": "", "grade": "", "base": False, "broken": True})
            continue
        p = new_project() | p
        done, total = progress(p)
        words = sum(len(t.split()) for t in p["sections"].values())
        out.append({"id": p["id"], "name": p["name"] or p["topic"] or "Без названия",
                    "topic": p["topic"], "work_type": p["work_type"], "updated": p["updated"],
                    "done": done, "total": total, "words": words, "cost": SPEND.doc_cost("project", p["id"]),
                    "status": p["status"], "grade": p["grade"], "base": p["base"]})
    out.sort(key=lambda x: -x["updated"])
    return out


@app.post("/api/projects")
def create_project(body: dict | None = None):
    p = new_project()
    per = load_settings()["persona"]  # умолчания из «Персонализации»
    for k in ("work_type", "level", "discipline"):
        if per.get(k):
            p[k] = per[k]
    if per.get("pages"):
        p["pages"] = per["pages"]
    if body:
        p.update({k: v for k, v in body.items() if k in p and k != "id"})
    save_project(p)
    return p


@app.get("/api/projects/{pid}")
def get_project(pid: str):
    return load_project(pid)


PROTECTED = ("id", "created", "figures", "status", "grade", "base", "status_at", "trainer_log")


def migrate_sections(p, old_plan, new_plan):
    """План поменялся: тексты переезжают к разделам с тем же названием, даже если сменился номер."""
    new_items = tu.parse_plan(new_plan)
    new_heads = {it["heading"] for it in new_items}
    orphans = {}
    for h in list(p["sections"]):
        if h not in new_heads and p["sections"][h].strip():
            orphans.setdefault(tu.norm_title(h), []).append(h)
    moved = {}
    for it in new_items:
        h = it["heading"]
        if p["sections"].get(h, "").strip():
            continue
        cands = orphans.get(tu.norm_title(h)) or []
        if not cands:
            import difflib
            best = difflib.get_close_matches(tu.norm_title(h), list(orphans), n=1, cutoff=0.86)
            cands = orphans.get(best[0]) if best else []
        if cands:
            old = cands.pop(0)
            p["sections"][h] = p["sections"].pop(old)
            moved[old] = h
            HIST.rename_field("project", p["id"], f"sections:{old}", f"sections:{h}")
    return moved


@app.put("/api/projects/{pid}")
def put_project(pid: str, body: dict):
    with storage.LOCK:
        p = load_project(pid)
        patch = body.pop("sections_patch", None)
        epatch = body.pop("extras_patch", None)
        if patch is not None:
            body["sections"] = {**p["sections"], **patch}
        if epatch is not None:
            body["extras"] = {**p["extras"], **epatch}
        HIST.auto_diff("project", pid, p, body, ["sections", "plan", "slides"])
        old_plan = p["plan"]
        if "pages" in body:
            try:
                body["pages"] = max(1, min(400, int(float(str(body["pages"]).replace(",", ".")))))
            except (TypeError, ValueError):
                body.pop("pages")  # «abc» в объёме не ломает работу
        p.update({k: v for k, v in body.items() if k in p and k not in PROTECTED})
        moved = migrate_sections(p, old_plan, p["plan"]) if "plan" in body and body["plan"] != old_plan else {}
        save_project(p)
    return {"ok": True, "updated": p["updated"], "moved": moved}


@app.post("/api/projects/{pid}/patch")
def patch_project(pid: str, body: dict):
    return put_project(pid, body)


@app.post("/api/projects/{pid}/section")
def put_section(pid: str, body: dict):
    """Запись одного раздела без риска затереть соседние (очередь, восстановление, частичный текст)."""
    with storage.LOCK:
        p = load_project(pid)
        h, text = body["heading"], body.get("text", "")
        HIST.auto_diff("project", pid, p, {"sections": {**p["sections"], h: text}}, ["sections"])
        p["sections"][h] = text
        save_project(p)
    return {"ok": True}


TRASH_DIR = DATA_DIR / "trash"
TRASH_DAYS = 30


def to_trash(kind, f: Path):
    """Удаление идёт в корзину на 30 дней: работу можно вернуть одной кнопкой."""
    if not f.exists():
        return
    TRASH_DIR.mkdir(parents=True, exist_ok=True)
    try:
        obj = storage.read_json(f)
    except Exception:  # noqa: BLE001
        obj = {}
    storage.write_json(TRASH_DIR / f"{kind}_{f.stem}.json", {"kind": kind, "deleted_at": time.time(), "data": obj})
    f.unlink()
    bak = f.with_suffix(".json.bak")
    if bak.exists():
        bak.unlink()


TRASH_PATHS = {"project": lambda i: ppath(i), "lab": lambda i: lpath(i), "deck": lambda i: dpath(i), "batch": lambda i: bpath(i)}


@app.get("/api/trash")
def trash_list():
    out = []
    for f in TRASH_DIR.glob("*.json") if TRASH_DIR.exists() else []:
        try:
            t = storage.read_json(f)
        except Exception:  # noqa: BLE001
            continue
        d = t.get("data") or {}
        name = d.get("name") or d.get("topic") or (lab_name(new_lab() | d) if t["kind"] == "lab" else "") or "Без названия"
        out.append({"file": f.name, "kind": t["kind"], "name": name, "deleted_at": t["deleted_at"],
                    "left_days": max(0, TRASH_DAYS - int((time.time() - t["deleted_at"]) / 86400))})
    out.sort(key=lambda x: -x["deleted_at"])
    return out


@app.post("/api/trash/restore")
def trash_restore(body: dict):
    f = TRASH_DIR / Path(body["file"]).name
    if not f.exists():
        raise HTTPException(404, "Уже нет в корзине")
    t = storage.read_json(f)
    d = t["data"]
    target = TRASH_PATHS[t["kind"]](d["id"])
    if target.exists():
        d["id"] = uuid.uuid4().hex[:10]
        target = TRASH_PATHS[t["kind"]](d["id"])
    storage.write_json(target, d)
    f.unlink()
    return {"ok": True, "kind": t["kind"], "id": d["id"]}


@app.post("/api/trash/purge")
def trash_purge(body: dict = Body(default={})):
    """Удалить навсегда: один файл или всё старше 30 дней. Схемы, скриншоты и история тоже стираются."""
    removed = 0
    for f in list(TRASH_DIR.glob("*.json")) if TRASH_DIR.exists() else []:
        try:
            t = storage.read_json(f)
        except Exception:  # noqa: BLE001
            f.unlink()
            continue
        if body.get("file") and f.name != Path(body["file"]).name:
            continue
        if not body.get("file") and not body.get("all") and time.time() - t["deleted_at"] < TRASH_DAYS * 86400:
            continue
        d = t.get("data") or {}
        for fig in (d.get("figures") or {}).values():
            if fig.get("file"):
                (DATA_DIR / "figures" / fig["file"]).unlink(missing_ok=True)
        for sh in d.get("shots") or []:
            if sh.get("file"):
                (SHOTS_DIR / sh["file"]).unlink(missing_ok=True)
        if d.get("id"):
            (DATA_DIR / "history" / f"{t['kind']}_{d['id']}.json").unlink(missing_ok=True)
        f.unlink()
        removed += 1
    return {"removed": removed}


@app.delete("/api/projects/{pid}")
def delete_project(pid: str):
    to_trash("project", ppath(pid))
    return {"ok": True}


@app.post("/api/projects/{pid}/duplicate")
def duplicate_project(pid: str):
    p = load_project(pid)
    p["id"] = uuid.uuid4().hex[:10]
    p["name"] = (p["name"] or p["topic"]) + " (копия)"
    p["created"] = time.time()
    p.update(status="", grade="", base=False, status_at=0)
    save_project(p)
    return p


@app.get("/api/profile/missing")
def profile_missing(kind: str = "project"):
    """Обязательные поля профиля для типа работы, которые не заполнены. Проверяется до генерации."""
    return {"missing": fileprops.missing(kind, load_settings()["profile"])}


@app.get("/api/profile/fields")
def profile_fields():
    return {"fields": [{"key": k, "label": lab, "required": req, "where": where} for k, lab, req, where in fileprops.PROFILE_FIELDS],
            "profile": load_settings()["profile"]}
