"""Свойства готовых файлов из профиля «Мои данные»: автор, название, дата, пустое описание.
Без этого в каждом файле остаются «python-docx», «Steve Canny», 2013 год и «generated using python-pptx».
Заодно у презентаций 16:9 исправляется пометка «On-screen Show (4:3)» в docProps/app.xml."""
import datetime as _dt
import io
import re
import zipfile

PROFILE = {}  # сервер кладёт сюда settings["profile"] при каждой загрузке настроек


def author():
    p = PROFILE or {}
    return (p.get("student_full") or p.get("student") or "").strip()


def apply_core(cp, title=""):
    """cp: core_properties документа python-docx или python-pptx."""
    now = _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0, tzinfo=None)
    a = author()
    cp.author = a
    cp.last_modified_by = a
    cp.title = (title or "")[:250]
    cp.comments = ""
    cp.subject = ""
    cp.keywords = ""
    cp.category = ""
    cp.created = now
    cp.modified = now
    cp.revision = 1
    try:
        cp.last_printed = None
    except (AttributeError, ValueError, TypeError):
        pass


def fix_app_xml(data, widescreen=True):
    """Пост-обработка готового .pptx: формат показа 16:9 и имя приложения без «Microsoft Macintosh PowerPoint»."""
    src = zipfile.ZipFile(io.BytesIO(data))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for item in src.infolist():
            raw = src.read(item.filename)
            if item.filename == "docProps/app.xml":
                x = raw.decode("utf-8")
                if widescreen:
                    x = re.sub(r"<PresentationFormat>[^<]*</PresentationFormat>", "<PresentationFormat>Широкоэкранный (16:9)</PresentationFormat>", x)
                x = re.sub(r"<Application>[^<]*</Application>", "<Application>Учебный писатель</Application>", x)
                raw = x.encode("utf-8")
            z.writestr(item, raw)
    return out.getvalue()


# ---------- профиль ----------
PROFILE_FIELDS = [
    # ключ, подпись, обязательное, куда подставляется
    ("student_full", "ФИО полностью", True, "титульник, шапка статьи, автор в свойствах файлов"),
    ("student", "ФИО кратко (Фамилия И.О.)", True, "титульник, подписи"),
    ("student_en", "ФИО на английском", False, "английская часть статьи для РИНЦ"),
    ("group", "Группа", True, "титульник"),
    ("course", "Курс", False, "титульник; задаёт уровень кода в лабах"),
    ("university", "Вуз", True, "титульник, аффилиация в статье, слайд 1"),
    ("university_en", "Вуз на английском", False, "английская часть статьи"),
    ("faculty", "Факультет или институт", False, "титульник"),
    ("department", "Кафедра", False, "титульник, аффилиация в статье"),
    ("specialty", "Направление или специальность", False, "титульник"),
    ("supervisor", "Руководитель: ФИО", False, "титульник, шапка статьи, слайд 1"),
    ("supervisor_pos", "Руководитель: должность", False, "титульник"),
    ("city", "Город", True, "титульник"),
    ("year", "Год (пусто = текущий)", False, "титульник"),
    ("email", "Email", False, "шапка статьи"),
    ("ministry", "Министерство (верх титульника)", False, "титульник"),
]
NEED_BY_KIND = {  # без чего конкретный тип работы выйдет с пустыми местами
    "project": ["student", "student_full", "group", "university", "city"],
    "article": ["student_full", "university", "city"],
    "lab": ["student", "group", "university"],
    "deck": ["student", "university"],
}


def missing(kind="project", profile=None):
    p = profile if profile is not None else PROFILE
    labels = {k: lab for k, lab, _, _ in PROFILE_FIELDS}
    return [{"key": k, "label": labels.get(k, k)} for k in NEED_BY_KIND.get(kind, NEED_BY_KIND["project"])
            if not str((p or {}).get(k) or "").strip()]


def article_authors(profile=None):
    """Шапка статьи из профиля: строки по-русски и отдельно по-английски."""
    p = profile if profile is not None else PROFILE
    ru, en = [], []
    if (p.get("student_full") or p.get("student")):
        ru.append(p.get("student_full") or p.get("student"))
    aff = ", ".join(x for x in [p.get("department"), p.get("university"), p.get("city")] if (x or "").strip())
    if aff:
        ru.append(aff)
    if (p.get("email") or "").strip():
        ru.append(p["email"].strip())
    if (p.get("student_en") or "").strip():
        en.append(p["student_en"].strip())
    if (p.get("university_en") or "").strip():
        en.append(p["university_en"].strip())
    if en and (p.get("email") or "").strip():
        en.append(p["email"].strip())
    return ru, en


def course_level(profile=None):
    """Курс из профиля числом (1..6) или 0, если не указан."""
    p = profile if profile is not None else PROFILE
    m = re.search(r"\d", str(p.get("course") or ""))
    return int(m.group(0)) if m else 0
