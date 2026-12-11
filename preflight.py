"""Финальная проверка готового материала перед выдачей (QA-01 бэклога). Без модели, по всему документу:
технические заглушки и обрывки генерации, служебные фразы модели, разрывы слов, смешение латиницы и кириллицы
внутри слова, повторы слов, двойные пробелы, пустые разделы и слайды. У каждой находки есть место и фрагмент."""
import re

PLACEHOLDERS = [
    (r"⟦раздел не дописан⟧", "раздел не дописан (генерация прервалась)"),
    (r"\[\[ОБРЕЗАНО[^\]]*\]\]", "ответ модели обрезан по длине"),
    (r"\[источник не подтверждён, проверьте\]", "неподтверждённый источник"),
    (r"Место для изображения", "незаполненное место под картинку"),
    (r"\[(?:вписать|впиши|вставить|вставьте|указать|укажите|заполнить|число|название|ФИО|Фамилия И\.?\s?О\.?|группа|Город|N|ваш[аеи]?|дата|год|ссылка|e-?mail|руководитель|кафедра|вуз)\b[^\]]{0,80}\]", "заглушка для данных"),
    (r"\[[^\]\n]{0,40}не указан[ыоа]?[^\]\n]{0,40}\]", "заглушка для данных"),
    (r"\[(?:легко|средне|сложно)[^\]\n]{0,120}\]", "служебная метка сложности"),
    (r"(?im)^\s*(?:подпись|заголовок|подзаголовок)\s*:", "служебная метка «подпись:» или «заголовок:»"),
    (r"(?im)^\s*(?:это|здесь будет)\s+(?:содержание|текст)\s+(?:раздела|подраздела|главы)\b", "служебная фраза вместо текста"),
    (r"\b(?:Lorem ipsum|TODO|FIXME|XXX)\b", "служебная пометка"),
    (r"```", "остаток разметки кода"),
    (r"(?m)^#{1,6}\s", "остаток разметки заголовка «#»"),
    (r"\*\*[^*\n]+\*\*", "остаток жирной разметки «**»"),
]
SERVICE = re.compile(r"(?im)^\s*(?:I['’]ll|I will|Let me|Here (?:is|are)|Here['’]s|I['’]ve|Based on (?:my|the) |Sure[,!]|Okay[,!]|"
                     r"Конечно[,!]|Вот (?:ваш|готов|исправленн)\w*|Надеюсь, это поможет|Как языковая модель|Ниже (?:приведён|представлен)\w* (?:текст|раздел))")
BROKEN = re.compile(r"\b([А-Яа-яЁё]{2,})-\s+([а-яё]{2,})\b")        # «сгене- рировать»: перенос, оставшийся в тексте
SOFT = re.compile("­")
MIXED = re.compile(r"\b(?=[\wА-Яа-яЁё]*[A-Za-z])(?=[\wА-Яа-яЁё]*[А-Яа-яЁё])[A-Za-zА-Яа-яЁё]{3,}\b")
REPEAT = re.compile(r"\b([А-Яа-яЁё]{2,})\s+\1\b", re.I)
LEGIT_HYPHEN = {"то", "либо", "нибудь", "таки", "ка", "де", "так"}


# служебные метки, которые модель оставляет в тексте; убираются автоматически, без вопроса пользователю
LABEL_FIXES = [
    (re.compile(r"\s*\[(?:легко|средне|сложно)(?:\s*[:,][^\]\n]{0,120})?\]", re.I), ""),
    (re.compile(r"(?im)^(\s*)(?:подпись|заголовок|подзаголовок|текст слайда|текст раздела|содержание раздела)\s*:\s*"), r"\1"),
    (re.compile(r"(?im)^\s*(?:это|здесь (?:будет|находится|приведено)|далее следует)\s+(?:содержание|текст)\s+(?:раздела|подраздела|главы|пункта)\b[^\n]*\n?"), ""),
    (re.compile(r"(?im)^\s*(?:раздел|подраздел)\s+\d+(?:\.\d+)*\s*:\s*содержание\s*\.?\s*\n?"), ""),
]
# заглушки, которые можно заполнить из профиля «Мои данные»
PROFILE_SLOTS = [
    (r"\[(?:ФИО(?: студента| автора| авторов)?(?: не указан[оаы]?)?|Фамилия И\.?\s?О\.?|Фамилия Имя Отчество)\]", "fio_short"),
    (r"\[(?:группа|номер группы)\]", "group"),
    (r"\[(?:город)\]", "city"),
    (r"\[(?:вуз|название вуза|университет)\]", "university"),
    (r"\[(?:кафедра|название кафедры)\]", "department"),
    (r"\[(?:руководитель|ФИО руководителя)\]", "supervisor"),
    (r"\[(?:e-?mail|email|почта)\]", "email"),
]


def clean(text, profile=None):
    """Чистка текста: служебные метки, служебные фразы модели, заглушки, которые есть чем заполнить из профиля.
    Возвращает (текст, сколько исправлено). Заглушки без данных остаются и попадают в отчёт «Качества»."""
    t, n = text or "", 0
    for rx, rep in LABEL_FIXES:
        t, k = rx.subn(rep, t)
        n += k
    lines = t.split("\n")
    keep = [ln for ln in lines if not (SERVICE.match(ln) and len(ln) < 160)]  # короткая служебная строка целиком
    if len(keep) != len(lines):
        n += len(lines) - len(keep)
        t = re.sub(r"\n{3,}", "\n\n", "\n".join(keep)).strip("\n")
    for rx, key in PROFILE_SLOTS:
        val = ((profile or {}).get(key) or "").strip()
        if val:
            t, k = re.subn(rx, val, t, flags=re.I)
            n += k
    return t, n


def _ctx(text, m, width=40):
    a, b = max(0, m.start() - width), min(len(text), m.end() + width)
    return ("…" if a else "") + text[a:b].replace("\n", " ") + ("…" if b < len(text) else "")


def check_text(where, text, skip_markup=False):
    out = []
    t = text or ""
    for rx, what in PLACEHOLDERS:
        if skip_markup and what.startswith("остаток"):
            continue
        for m in re.finditer(rx, t):
            out.append({"where": where, "kind": "placeholder", "sev": "err", "what": what, "frag": _ctx(t, m)})
    for m in SERVICE.finditer(t):
        out.append({"where": where, "kind": "service", "sev": "err", "what": "служебная фраза модели", "frag": _ctx(t, m)})
    for m in BROKEN.finditer(t):
        if m.group(2).lower() not in LEGIT_HYPHEN:
            out.append({"where": where, "kind": "broken", "sev": "warn", "what": "слово разорвано переносом", "frag": _ctx(t, m)})
    if SOFT.search(t):
        out.append({"where": where, "kind": "broken", "sev": "warn", "what": "мягкие переносы внутри слов", "frag": ""})
    for m in MIXED.finditer(t):
        w = m.group(0)
        lat, cyr = sum(c.isascii() for c in w), sum(not c.isascii() for c in w)
        if min(lat, cyr) <= 2 and not re.search(r"\d", w):  # «cистема» с латинской c: опечатка, а не «Wi-Fi-роутер»
            out.append({"where": where, "kind": "typo", "sev": "warn", "what": f"латиница и кириллица в одном слове «{w}»", "frag": _ctx(t, m)})
    for m in REPEAT.finditer(t):
        if m.group(1).lower() not in ("так", "что", "все", "чуть", "еле", "едва", "кое"):
            out.append({"where": where, "kind": "typo", "sev": "warn", "what": f"слово повторяется: «{m.group(0)}»", "frag": _ctx(t, m)})
    if re.search(r"[^\s] {2,}[^\s]", t.replace("\n", " ")) and not re.search(r"\|", t):
        out.append({"where": where, "kind": "space", "sev": "warn", "what": "двойные пробелы", "frag": ""})
    return out


def check_project(texts, empty_ok=()):
    """texts: [(раздел, текст)]. Пустой листовой раздел тоже находка."""
    out = []
    for where, t in texts:
        if not (t or "").strip():
            if where not in empty_ok:
                out.append({"where": where, "kind": "empty", "sev": "err", "what": "раздел пустой", "frag": ""})
            continue
        out += check_text(where, t, skip_markup=False)
    return out


def check_slides(slides, no_title=False):
    out = []
    for i, s in enumerate(slides or [], 1):
        where = f"слайд {i}"
        if no_title and s.get("type") == "title":
            continue
        parts = [s.get("title", ""), s.get("subtitle", ""), *(s.get("bullets") or []), *(s.get("left") or []), *(s.get("right") or [])]
        body = "\n".join(x for x in parts if x)
        if s.get("type") not in ("title", "end", "section") and not any((s.get(k) or []) for k in ("bullets", "left", "right", "table")) \
                and not s.get("code") and not s.get("pic") and s.get("type") != "image":
            out.append({"where": where, "kind": "empty", "sev": "err", "what": "на слайде нет содержания", "frag": s.get("title", "")})
        out += check_text(where, body, skip_markup=False)
        if s.get("type") == "image" and not s.get("pic") and not s.get("_has_image"):
            out.append({"where": where, "kind": "placeholder", "sev": "warn", "what": "слайд с картинкой: картинка ещё не подобрана",
                        "frag": s.get("image", "")})
    return out
