"""Сборка презентаций PowerPoint из списка слайдов."""
import io
import re

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

THEMES = {
    "academic": {"name": "Строгая", "bg": "FFFFFF", "title": "1F2A44", "text": "2E3440", "muted": "6B7280",
                 "accent": "2F5BEA", "accent2": "E8EEFF", "dark_bg": "1F2A44", "dark_text": "FFFFFF",
                 "font_title": "Segoe UI Semibold", "font": "Segoe UI"},
    "modern": {"name": "Современная", "bg": "F7F7FB", "title": "1B1B3A", "text": "30304A", "muted": "70708A",
               "accent": "6D4AFF", "accent2": "ECE7FF", "dark_bg": "4B32C3", "dark_text": "FFFFFF",
               "font_title": "Segoe UI Semibold", "font": "Segoe UI"},
    "dark": {"name": "Тёмная", "bg": "141826", "title": "FFFFFF", "text": "D9DEEA", "muted": "8A93A8",
             "accent": "33C3F0", "accent2": "1F2537", "dark_bg": "0C0F1A", "dark_text": "FFFFFF",
             "font_title": "Segoe UI Semibold", "font": "Segoe UI"},
    "minimal": {"name": "Минимализм", "bg": "FFFFFF", "title": "111111", "text": "222222", "muted": "777777",
                "accent": "E4322B", "accent2": "F3F3F3", "dark_bg": "111111", "dark_text": "FFFFFF",
                "font_title": "Georgia", "font": "Calibri"},
    "green": {"name": "Природная", "bg": "FBFCF8", "title": "1E3A2B", "text": "2B3A31", "muted": "6B7A70",
              "accent": "2E8B57", "accent2": "E6F2EA", "dark_bg": "1E3A2B", "dark_text": "FFFFFF",
              "font_title": "Segoe UI Semibold", "font": "Segoe UI"},
    "ocean": {"name": "Океан", "bg": "F4F9FC", "title": "0B3954", "text": "1D3B4F", "muted": "5F7D8E",
              "accent": "0081A7", "accent2": "DDF0F5", "dark_bg": "0B3954", "dark_text": "FFFFFF",
              "font_title": "Segoe UI Semibold", "font": "Segoe UI"},
    "sunset": {"name": "Закат", "bg": "FFF9F4", "title": "3D1F12", "text": "40291D", "muted": "8A6E5F",
               "accent": "E8692C", "accent2": "FDE8DA", "dark_bg": "3D1F12", "dark_text": "FFFFFF",
               "font_title": "Segoe UI Semibold", "font": "Segoe UI"},
    "graphite": {"name": "Графит", "bg": "26292E", "title": "FFFFFF", "text": "E1E3E6", "muted": "9AA0A8",
                 "accent": "F2B705", "accent2": "33373D", "dark_bg": "1A1C20", "dark_text": "FFFFFF",
                 "font_title": "Segoe UI Semibold", "font": "Segoe UI"},
    "classic": {"name": "Университет", "bg": "FFFDF8", "title": "5B1A1A", "text": "2F2A26", "muted": "7D7268",
                "accent": "8C1C13", "accent2": "F5E9E4", "dark_bg": "5B1A1A", "dark_text": "FFFFFF",
                "font_title": "Georgia", "font": "Cambria"},
    "tech": {"name": "Технологии", "bg": "0F172A", "title": "F8FAFC", "text": "CBD5E1", "muted": "7C8BA1",
             "accent": "22C55E", "accent2": "1E293B", "dark_bg": "020617", "dark_text": "F8FAFC",
             "font_title": "Consolas", "font": "Segoe UI"},
    "pastel": {"name": "Пастель", "bg": "FFFBFE", "title": "4A3A5A", "text": "4B4453", "muted": "8C8494",
               "accent": "C084FC", "accent2": "F5EBFF", "dark_bg": "6B4E8C", "dark_text": "FFFFFF",
               "font_title": "Segoe UI Semibold", "font": "Segoe UI"},
    "print": {"name": "Для печати", "bg": "FFFFFF", "title": "000000", "text": "111111", "muted": "555555",
              "accent": "444444", "accent2": "EEEEEE", "dark_bg": "FFFFFF", "dark_text": "000000",
              "font_title": "Arial", "font": "Arial"},
}
FONTS = ["Segoe UI", "Calibri", "Arial", "Times New Roman", "Georgia", "Cambria", "Verdana", "Trebuchet MS", "Century Gothic", "Consolas"]


def _mix(a, b, k):
    """Смесь двух цветов hex: k=0 даёт a, k=1 даёт b."""
    pa, pb = [int(a[i:i + 2], 16) for i in (0, 2, 4)], [int(b[i:i + 2], 16) for i in (0, 2, 4)]
    return "".join(f"{round(x + (y - x) * k):02X}" for x, y in zip(pa, pb))


def _light(h):
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.299 * r + 0.587 * g + 0.114 * b > 150


def theme_for(theme, custom=None):
    """Тема плюс своё оформление поверх неё: цвета, шрифты. Недостающие цвета считаются из заданных."""
    th = dict(THEMES.get(theme, THEMES["academic"]))
    th["layout"] = LAYOUTS.get(theme, "bar")
    c = custom or {}
    if c.get("on") and c.get("layout") in LAYOUT_NAMES:
        th["layout"] = c["layout"]
    if not c.get("on"):
        return th
    ok = lambda v: isinstance(v, str) and re.fullmatch(r"#?[0-9A-Fa-f]{6}", v.strip() or "")  # noqa: E731
    for k in ("accent", "bg", "title", "text", "dark_bg"):
        if ok(c.get(k)):
            th[k] = c[k].strip().lstrip("#").upper()
    if ok(c.get("accent")) or ok(c.get("bg")):
        th["accent2"] = _mix(th["bg"], th["accent"], 0.14)
        th["muted"] = _mix(th["text"], th["bg"], 0.4)
    th["dark_text"] = "FFFFFF" if not _light(th["dark_bg"]) else "111111"
    if c.get("font") in FONTS:
        th["font"] = c["font"]
    if c.get("font_title") in FONTS:
        th["font_title"] = c["font_title"]
    return th


W, H = Inches(13.333), Inches(7.5)
SLIDE_TYPES = ["title", "bullets", "two_columns", "steps", "table", "code", "image", "end"]


# ---------- разбор ответа модели ----------
LABELS = r"(заголовок|подзаголовок|слева|справа|картинка|заметки докладчика|заметки|notes|речь)"


def _strip_md(t):
    t = re.sub(r"(\*\*|__)(.+?)\1", r"\2", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", t)
    return t.replace("`", "").strip()


def _clean_label(t):
    """«**Заголовок:** Текст», «### Заголовок: Текст», «*Заметки*: ...» приводит к «Заголовок: Текст»."""
    m = re.match(r"^[#>\s]*[*_]{0,3}\s*" + LABELS + r"\s*[*_]{0,3}\s*:\s*[*_]{0,3}\s*(.*)$", t, flags=re.I)
    if m:
        rest = re.sub(r"\s*[*_]{1,3}$", "", m.group(2))
        return f"{m.group(1).capitalize()}: {_strip_md(rest)}"
    return t


def parse_slides(raw):
    slides = []
    parts = re.split(r"^[ \t]*===\s*SLIDE:\s*([\w_]+)\s*===[ \t]*$", raw, flags=re.M)
    for i in range(1, len(parts), 2):
        kind = parts[i].strip().lower()
        if kind not in SLIDE_TYPES:
            kind = "bullets"
        body = parts[i + 1] if i + 1 < len(parts) else ""
        s = {"type": kind, "title": "", "subtitle": "", "bullets": [], "left_title": "", "left": [],
             "right_title": "", "right": [], "table": [], "code": "", "lang": "", "image": "", "notes": ""}
        m = re.search(r"```([\w+#.\-]*)[ \t]*\n([\s\S]*?)(?:```|$)", body)
        if m:
            s["lang"], s["code"] = m.group(1), m.group(2).rstrip()
            body = body[:m.start()] + body[m.end():]
        side = None
        notes = []
        in_notes = False
        for line in body.split("\n"):
            t = _clean_label(line.strip())
            if not t:
                continue
            low = t.lower()
            is_item = bool(re.match(r"^([-*•]|\d+[.)])\s+", t)) or t.count("|") >= 2
            if in_notes and is_item:
                in_notes = False  # пункт списка после заметок относится к слайду, а не к речи
            if in_notes and not re.match(r"^(заголовок|подзаголовок|слева|справа|картинка|вывод):", low):
                notes.append(t)
                continue
            if low.startswith("заголовок:"):
                s["title"] = t.split(":", 1)[1].strip()
            elif low.startswith("подзаголовок:"):
                s["subtitle"] = t.split(":", 1)[1].strip()
            elif low.startswith("слева:"):
                s["left_title"], side = t.split(":", 1)[1].strip(), "left"
            elif low.startswith("справа:"):
                s["right_title"], side = t.split(":", 1)[1].strip(), "right"
            elif low.startswith("картинка:"):
                s["image"] = t.split(":", 1)[1].strip()
            elif low.startswith("вывод:"):
                s["takeaway"] = _strip_md(t.split(":", 1)[1].strip())
            elif re.match(r"^(заметки( докладчика)?|notes|речь)\s*:", low):
                notes.append(t.split(":", 1)[1].strip())
                in_notes = True
            elif t.count("|") >= 2:
                if not re.fullmatch(r"[\s|:\-]+", t):
                    s["table"].append([c.strip() for c in t.strip("|").split("|")])
            elif re.match(r"^([-*•]|\d+[.)])\s+", t):
                item = _strip_md(re.sub(r"^([-*•]|\d+[.)])\s+", "", t).strip())
                (s[side] if side else s["bullets"]).append(item)
            elif not s["title"]:
                s["title"] = _strip_md(t.lstrip("#").strip())
            else:
                (s[side] if side else s["bullets"]).append(_strip_md(t))
        s["notes"] = " ".join(n for n in notes if n)
        slides.append(s)
    return slides


# ---------- рисование ----------
def rgb(h):
    return RGBColor.from_string(h)


def box(slide, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.RECTANGLE, radius=None):
    sh = slide.shapes.add_shape(shape, x, y, w, h)
    if fill:
        sh.fill.solid()
        sh.fill.fore_color.rgb = rgb(fill)
    else:
        sh.fill.background()
    if line:
        sh.line.color.rgb = rgb(line)
        sh.line.width = Pt(1.25)
    else:
        sh.line.fill.background()
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = radius
    sh.shadow.inherit = False
    return sh


CHAR_W = 0.62  # средняя ширина буквы в долях кегля с запасом: в LibreOffice Segoe UI заменяется более широким шрифтом
WORD_RE = re.compile(r"\S+")


def word_fit(lines, width_emu, size, bold=False, low=10):
    """PPT-04: кегль, при котором самое длинное слово целиком помещается в строку. Иначе PowerPoint
    рвёт слово посередине («Сгене|рировать»)."""
    words = [w for ln in lines for w in WORD_RE.findall(ln or "")]
    if not words:
        return size
    longest = max(len(w) for w in words)
    avail = width_emu / 12700 - 8  # минус внутренние поля
    k = CHAR_W * (1.1 if bold else 1.0)
    while size > low and longest * size * k > avail:
        size -= 1
    return size


def height_fit(lines, width_emu, height_emu, size, low=10):
    """Уменьшает кегль, пока текст по оценке помещается по высоте; не ниже low."""
    hpt = height_emu / 12700 * 0.95
    while size > low and _text_height(lines, size, width_emu) - len(lines) * size * 0.55 > hpt:
        size -= 1
    return size


def text(slide, x, y, w, h, value, size=20, color="000000", bold=False, font="Segoe UI",
         align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, italic=False, title=False, low=None, name=None):
    lines0 = value if isinstance(value, list) else [value]
    size = height_fit(lines0, w, h, word_fit(lines0, w, size, bold, low=low or 10), low=low or max(10, int(size * 0.6)))
    ph = None
    if title:  # заголовок кладётся в поле заголовка макета: он виден в структуре, читалке экрана и при смене макета
        try:
            ph = slide.shapes.title
        except (AttributeError, KeyError):
            ph = None
    if ph is not None and not ph.has_text_frame or (ph is not None and ph.text_frame.text):
        ph = None
    if ph is not None:
        tb = ph
        tb.left, tb.top, tb.width, tb.height = int(x), int(y), int(w), int(h)
        el = tb._element  # поле макета создаётся первым и оказалось бы под фоном и панелями темы: поднимаем наверх
        tree = el.getparent()
        tree.remove(el)
        tree.append(el)
    else:
        tb = slide.shapes.add_textbox(x, y, w, h)
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.05)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    lines = value if isinstance(value, list) else [value]
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        r = p.add_run()
        r.text = ln
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.italic = italic
        r.font.name = font
        r.font.color.rgb = rgb(color)
    return tb


def tbox(slide, x, y, w, h, value, size, color, font, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.MIDDLE, low=30):
    """Заголовок слайда: поле заголовка макета, жирный, от 36 pt (длинный не мельче 30)."""
    return text(slide, x, y, w, h, value, size=size, color=color, bold=True, font=font, align=align, anchor=anchor, title=True, low=low)


def _text_height(items, size, width_emu):
    """Примерная высота списка в пунктах: символов в строке по ширине поля, межабзацный отступ 0,55 кегля."""
    cpl = max(8, int(width_emu / 12700 / (size * 0.52)))
    lines = sum(max(1, -(-(len(it) + 3) // cpl)) for it in items)
    return lines * size * 1.2 + len(items) * size * 0.55


def fit_size(items, width_emu, height_emu, top=32, low=18):
    """Самый крупный кегль, при котором список заполняет поле и не вылезает за него."""
    hpt = height_emu / 12700 * 0.92
    for size in range(top, low - 1, -2):
        if _text_height(items, size, width_emu) <= hpt:
            return size
    return None


def bullets_box(slide, x, y, w, h, items, th, size=None, marker="●"):
    if not items:
        return
    if size is None:
        size = fit_size(items, w, h) or 18
    size = word_fit(items, w - Inches(0.4), size, low=12)  # маркер и отступ съедают часть ширины
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(size * 0.55)
        r1 = p.add_run()
        r1.text = f"{marker}  "
        r1.font.size = Pt(size * 0.6)
        r1.font.color.rgb = rgb(th["accent"])
        r1.font.name = th["font"]
        r2 = p.add_run()
        r2.text = it
        r2.font.size = Pt(size)
        r2.font.color.rgb = rgb(th["text"])
        r2.font.name = th["font"]


def bg(slide, color):
    f = slide.background.fill
    f.solid()
    f.fore_color.rgb = rgb(color)


# PPT-01: у тем разная композиция, а не только цвета. bar: полоса слева от заголовка; band: заголовок на цветной
# ленте во всю ширину; side: заголовок в боковой панели, содержимое справа; underline: заголовок по центру
# с чертой; card: содержимое на светлой карточке поверх тонированного фона
LAYOUTS = {"academic": "plain", "modern": "card", "dark": "band", "minimal": "underline", "green": "side",
           "ocean": "band", "sunset": "card", "graphite": "side", "classic": "underline", "tech": "side",
           "pastel": "card", "print": "bar"}
LAYOUT_NAMES = {"plain": "строгая, без декора", "bar": "полоса у заголовка", "band": "лента сверху", "side": "боковая панель",
                "underline": "заголовок по центру", "card": "карточка"}


def header(slide, s, th, n, total, footer, logo=None):
    """Рисует заголовок и подвал в композиции темы. Возвращает поле для содержимого (x, y, w, h)."""
    lay = th.get("layout", "bar")
    title = s["title"] or " "
    size = 36  # заголовок от 36 pt и минимум в 1,5 раза крупнее текста (текст 18-24 pt)
    muted, num_col = th["muted"], th["muted"]
    if lay == "plain":
        # строгая тема по умолчанию: без декоративных линий и полос, только заголовок и поле
        bg(slide, th["bg"])
        tbox(slide, Inches(0.8), Inches(0.35), Inches(11.7), Inches(1.15), title, size, th["title"], th["font_title"])
        body = (Inches(0.9), Inches(1.7), Inches(11.6), Inches(5.05))
    elif lay == "band":
        bg(slide, th["bg"])
        box(slide, 0, 0, W, Inches(1.35), fill=th["dark_bg"])
        box(slide, 0, Inches(1.35), W, Inches(0.06), fill=th["accent"])
        tbox(slide, Inches(0.8), Inches(0.2), Inches(11.0), Inches(0.95), title, size, th["dark_text"], th["font_title"], anchor=MSO_ANCHOR.MIDDLE)
        body = (Inches(0.9), Inches(1.75), Inches(11.6), Inches(5.0))
    elif lay == "side":
        bg(slide, th["bg"])
        box(slide, 0, 0, Inches(3.3), H, fill=th["dark_bg"])
        box(slide, Inches(3.3), 0, Inches(0.07), H, fill=th["accent"])
        tbox(slide, Inches(0.4), Inches(0.6), Inches(2.6), Inches(4.6), title, 36, th["dark_text"], th["font_title"], anchor=MSO_ANCHOR.TOP, low=20)
        box(slide, Inches(0.45), Inches(5.6), Inches(0.9), Inches(0.06), fill=th["accent"])
        num_col = th["dark_text"]
        body = (Inches(3.8), Inches(0.75), Inches(8.95), Inches(6.0))
    elif lay == "underline":
        bg(slide, th["bg"])
        tbox(slide, Inches(0.9), Inches(0.35), Inches(11.5), Inches(0.95), title, size, th["title"], th["font_title"], align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        box(slide, int(W / 2 - Inches(0.8)), Inches(1.33), Inches(1.6), Inches(0.06), fill=th["accent"])
        body = (Inches(0.9), Inches(1.7), Inches(11.6), Inches(5.05))
    elif lay == "card":
        bg(slide, th["accent2"])
        tbox(slide, Inches(0.8), Inches(0.3), Inches(11.4), Inches(0.95), title, size, th["title"], th["font_title"], anchor=MSO_ANCHOR.MIDDLE)
        box(slide, Inches(0.55), Inches(1.35), Inches(12.25), Inches(5.5), fill=th["bg"],
            shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.03)
        body = (Inches(0.9), Inches(1.6), Inches(11.55), Inches(5.0))
    else:
        bg(slide, th["bg"])
        box(slide, Inches(0.6), Inches(0.55), Inches(0.12), Inches(0.75), fill=th["accent"])
        tbox(slide, Inches(0.9), Inches(0.42), Inches(11.6), Inches(1.0), title, size, th["title"], th["font_title"], anchor=MSO_ANCHOR.MIDDLE)
        body = (Inches(0.9), Inches(1.65), Inches(11.6), Inches(5.1))
    if logo:
        lx, ly = (Inches(0.45), Inches(6.0)) if lay == "side" else (Inches(12.0), Inches(0.45))
        _picture(slide, logo, lx, ly, Inches(0.9), Inches(0.75))
    if lay == "side":
        text(slide, Inches(3.8), Inches(6.95), Inches(8), Inches(0.35), footer, size=11, color=muted, font=th["font"], name="uw-footer")
        text(slide, Inches(0.45), Inches(6.95), Inches(1.5), Inches(0.35), f"{n} / {total}", size=11, color=num_col, font=th["font"], name="uw-footer")
    else:
        text(slide, Inches(0.6), Inches(6.95), Inches(9), Inches(0.35), footer, size=11, color=muted, font=th["font"], name="uw-footer")
        text(slide, Inches(11.9), Inches(6.95), Inches(0.85), Inches(0.35), f"{n} / {total}", size=11, color=num_col,
             font=th["font"], align=PP_ALIGN.RIGHT, name="uw-footer")
    return body


def slide_title(prs, s, th, meta):
    sl = prs.slides.add_slide(prs.slide_layouts[6])
    lay = th.get("layout", "bar")
    if lay == "plain":  # строгая тема по умолчанию: никаких линий, полос и кругов
        th = dict(th, dark_bg=th["bg"], dark_text=th["title"])
        bg(sl, th["bg"])
    elif lay in ("underline", "card"):
        # светлый титул: фон темы, тёмный текст, акцент только линиями
        th = dict(th, dark_bg=th["bg"] if lay == "underline" else th["accent2"], dark_text=th["title"])
        bg(sl, th["dark_bg"])
        box(sl, Inches(1.0), Inches(1.45), Inches(11.3), Inches(0.04), fill=th["accent"])
        box(sl, Inches(1.0), Inches(6.35), Inches(11.3), Inches(0.04), fill=th["accent"])
    elif lay == "side":
        bg(sl, th["dark_bg"])
        box(sl, Inches(0), Inches(0), Inches(0.35), H, fill=th["accent"])
        box(sl, Inches(10.4), Inches(0), Inches(2.93), H, fill=th["accent"])
        _transparency(sl.shapes[-1], 75)
    else:
        bg(sl, th["dark_bg"])
        box(sl, Inches(0), Inches(0), Inches(0.35), H, fill=th["accent"])
        box(sl, Inches(9.8), Inches(-1.2), Inches(5), Inches(5), fill=th["accent"], shape=MSO_SHAPE.OVAL)
        _transparency(sl.shapes[-1], 70)
    if meta.get("logo"):
        _picture(sl, meta["logo"], Inches(11.3), Inches(0.4), Inches(1.6), Inches(1.3))
    head = [x for x in (meta.get("university"), _dep(meta.get("department"))) if x]
    if head:
        text(sl, Inches(1.0), Inches(0.45), Inches(9.6), Inches(1.1), head, size=14, color=th["dark_text"], font=th["font"])
    title = s["title"] or meta.get("topic", "")
    size = 40 if len(title) < 60 else 32 if len(title) < 110 else 26
    text(sl, Inches(1.0), Inches(1.7), Inches(10.8), Inches(2.4), title, size=size,
         color=th["dark_text"], bold=True, font=th["font_title"], anchor=MSO_ANCHOR.BOTTOM)
    if lay != "plain":  # в строгой теме черта под заголовком не нужна
        box(sl, Inches(1.0), Inches(4.3), Inches(1.4), Inches(0.08), fill=th["accent"])
    sub = s.get("subtitle") or " ".join(x for x in (meta.get("work_type"), f"по дисциплине «{meta['discipline']}»"
                                                    if meta.get("discipline") else "") if x)
    if sub:
        text(sl, Inches(1.0), Inches(4.5), Inches(10.5), Inches(0.8), sub, size=18, color=th["dark_text"], font=th["font"])
    lines = []
    if meta.get("student"):
        who = "Выполнила" if str(meta.get("gender", "")).lower().startswith(("ж", "f")) else "Выполнил"
        lines.append(f"{who}: {meta['student']}" + (f", группа {meta['group']}" if meta.get("group") else ""))
    if meta.get("supervisor"):
        lines.append("Руководитель: " + ", ".join(x for x in (meta.get("supervisor_title"), meta["supervisor"]) if x))
    if lines:
        text(sl, Inches(1.0), Inches(5.5), Inches(8.3), Inches(1.0), lines, size=16, color=th["dark_text"], font=th["font"])
    if meta.get("city_year"):
        text(sl, Inches(9.3), Inches(6.55), Inches(3.5), Inches(0.5), meta["city_year"], size=14, color=th["dark_text"],
             font=th["font"], align=PP_ALIGN.RIGHT)
    return sl


def _dep(d):
    d = (d or "").strip()
    if not d:
        return ""
    return d if d.lower().startswith("кафедр") else f"Кафедра {d}"


def _cut(t, n):
    """Обрезка по слову, а не посреди него."""
    t = " ".join((t or "").split())
    if len(t) <= n:
        return t
    cut = t[:n].rsplit(" ", 1)[0].rstrip(",.:;«(")
    return (cut or t[:n]) + "…"


def _transparency(shape, percent):
    from pptx.oxml.ns import qn
    sf = shape.fill._xPr.find(qn("a:solidFill"))
    if sf is None:
        return
    clr = sf[0]
    a = clr.makeelement(qn("a:alpha"), {"val": str((100 - percent) * 1000)})
    clr.append(a)


def slide_end(prs, s, th):
    sl = prs.slides.add_slide(prs.slide_layouts[6])
    if th.get("layout") == "plain":  # строгая тема: светлый фон без полос
        th = dict(th, dark_bg=th["bg"], dark_text=th["title"])
        bg(sl, th["bg"])
    else:
        bg(sl, th["dark_bg"])
        box(sl, Inches(0), H - Inches(0.3), W, Inches(0.3), fill=th["accent"])
    text(sl, Inches(1), Inches(2.4), Inches(11.3), Inches(1.4), s["title"] or "Спасибо за внимание", size=44, bold=True,
         color=th["dark_text"], font=th["font_title"], align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    if s.get("subtitle"):
        text(sl, Inches(1), Inches(3.9), Inches(11.3), Inches(0.8), s["subtitle"], size=20, color=th["dark_text"],
             font=th["font"], align=PP_ALIGN.CENTER)
    return sl


def slide_body(prs, s, th, n, total, footer, logo=None):
    sl = prs.slides.add_slide(prs.slide_layouts[5])  # «Только заголовок»: заголовок живёт в поле макета
    X, Y, BW, BH = header(sl, s, th, n, total, footer, logo)
    if s.get("takeaway") and s["type"] not in ("title", "end", "section", "sources"):
        # строка-вывод из заметок внизу слайда: что слушатель должен запомнить
        BH -= Inches(0.7)
        text(sl, X, Y + BH + Inches(0.15), BW, Inches(0.55), s["takeaway"], size=18, color=th["accent"], bold=True,
             font=th["font"], anchor=MSO_ANCHOR.MIDDLE, low=16, name="uw-takeaway")
    t = s["type"]
    if t == "two_columns":
        cw = int((BW - Inches(0.4)) / 2)
        for k, (ttl, items) in enumerate(((s["left_title"], s["left"]), (s["right_title"], s["right"]))):
            x = X + k * (cw + Inches(0.4))
            box(sl, x, Y, cw, BH, fill=th["accent2"], shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.04)
            text(sl, x + Inches(0.35), Y + Inches(0.25), cw - Inches(0.7), Inches(0.6), ttl or " ", size=22, bold=True,
                 color=th["accent"], font=th["font_title"])
            bullets_box(sl, x + Inches(0.35), Y + Inches(1.0), cw - Inches(0.7), BH - Inches(1.2), items, th,
                        size=22 if sum(map(len, items)) < 160 else 18 if sum(map(len, items)) < 300 else 15)
    elif t == "steps":
        items = s["bullets"][:6] or ["Этап"]
        k = len(items)
        gap = Inches(0.25)
        cw = int((BW - gap * (k - 1)) / k)
        if word_fit(items, cw - Inches(0.5), 12, low=11) < 12:
            # PPT-04: в узкую карточку длинное слово не влезает, этапы идут строками сверху вниз
            rh = min(Inches(1.1), int((BH - Inches(0.1) * (k - 1)) / k))
            for i, it in enumerate(items):
                y = Y + i * (rh + Inches(0.1))
                box(sl, X, y, BW, rh, fill=th["accent2"], shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12)
                d = min(Inches(0.62), rh - Inches(0.16))
                c = box(sl, X + Inches(0.2), y + int((rh - d) / 2), d, d, fill=th["accent"], shape=MSO_SHAPE.OVAL)
                tf = c.text_frame
                tf.paragraphs[0].alignment = PP_ALIGN.CENTER
                tf.vertical_anchor = MSO_ANCHOR.MIDDLE
                r = tf.paragraphs[0].add_run()
                r.text = str(i + 1)
                r.font.size = Pt(18)
                r.font.bold = True
                r.font.color.rgb = rgb("FFFFFF")
                r.font.name = th["font_title"]
                text(sl, X + Inches(0.4) + d, y, BW - Inches(0.6) - d, rh, it, size=20 if len(it) < 80 else 16,
                     color=th["text"], font=th["font"], anchor=MSO_ANCHOR.MIDDLE)
            return sl
        for i, it in enumerate(items):
            x = X + i * (cw + gap)
            box(sl, x, Y + Inches(0.4), cw, Inches(3.8), fill=th["accent2"], shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08)
            c = box(sl, x + Inches(0.3), Y + Inches(0.75), Inches(0.8), Inches(0.8), fill=th["accent"], shape=MSO_SHAPE.OVAL)
            tf = c.text_frame
            tf.paragraphs[0].alignment = PP_ALIGN.CENTER
            tf.vertical_anchor = MSO_ANCHOR.MIDDLE
            r = tf.paragraphs[0].add_run()
            r.text = str(i + 1)
            r.font.size = Pt(22)
            r.font.bold = True
            r.font.color.rgb = rgb("FFFFFF")
            r.font.name = th["font_title"]
            size = 20 if len(it) < 40 else 17 if len(it) < 70 else 14 if len(it) < 110 else 12
            if k >= 5:
                size -= 2
            text(sl, x + Inches(0.3), Y + Inches(1.8), cw - Inches(0.5), Inches(2.3), it, size=size, color=th["text"], font=th["font"])
    elif t == "table" and s["table"]:
        rows = s["table"]
        ncol = max(len(r) for r in rows)
        fs = _table_font(ncol)
        tbl = sl.shapes.add_table(len(rows), ncol, X, Y + Inches(0.1), BW, Inches(0.5) * len(rows)).table
        for i, r in enumerate(rows):
            tbl.rows[i].height = Inches(0.5)
            for j in range(ncol):
                cell = tbl.cell(i, j)
                cell.text = r[j] if j < len(r) else ""
                cell.margin_top = cell.margin_bottom = Inches(0.04)
                cell.fill.solid()
                cell.fill.fore_color.rgb = rgb(th["accent"] if i == 0 else (th["accent2"] if i % 2 == 0 else th["bg"]))
                for p in cell.text_frame.paragraphs:
                    for run in p.runs:
                        run.font.size = Pt(fs)
                        run.font.name = th["font"]
                        run.font.bold = i == 0
                        run.font.color.rgb = rgb("FFFFFF" if i == 0 else th["text"])
    elif t == "code" and s["code"]:
        lines = s["code"].split("\n")
        box(sl, X, Y, BW, BH, fill="1E1E2E", shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.03)
        size = _code_font(lines)
        text(sl, X + Inches(0.4), Y + Inches(0.3), BW - Inches(0.8), BH - Inches(0.5), lines, size=size, color="E6E6F0",
             font="Consolas")
        if s.get("lang"):
            text(sl, X + BW - Inches(1.8), Y + Inches(0.15), Inches(1.6), Inches(0.4), s["lang"], size=11, color="9A9AB0",
                 font="Consolas", align=PP_ALIGN.RIGHT)
    elif t == "sources":
        items = s["bullets"]
        bullets_box(sl, X + Inches(0.1), Y + Inches(0.1), BW, BH, items, th,
                    size=fit_size(items, BW - Inches(0.4), BH, top=20, low=11) or 11, marker="■")
    elif t == "image" and not s.get("_pic"):
        # PPT-03: картинки нет и нарисовать её не вышло. Заглушку «Место для изображения» в файл не ставим:
        # слайд собирается из тезисов, а описание картинки уходит в заметки докладчика
        items = s["bullets"] or ([s["image"]] if s.get("image") else [s.get("subtitle") or " "])
        bullets_box(sl, X + Inches(0.1), Y + Inches(0.15), BW, BH, items, th)
    elif t == "image" or (s.get("_pic") and t == "bullets"):
        iw = int(BW * 0.64) if s["bullets"] else BW
        pic = s.get("_pic")
        if pic:
            cap_h = Inches(0.45) if s.get("_cap") else 0
            _picture(sl, pic, X, Y, iw, BH - cap_h)
            if s.get("_cap"):
                text(sl, X, Y + BH - cap_h, iw, cap_h, s["_cap"], size=14, color=th["muted"], font=th["font"],
                     align=PP_ALIGN.CENTER)
        else:
            ph = box(sl, X, Y, iw, BH, fill=th["accent2"], line=th["accent"], shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.04)
            ph.line.dash_style = 4
            text(sl, X + Inches(0.4), Y + Inches(1.6), iw - Inches(0.8), Inches(2), ["Место для изображения", s["image"] or ""],
                 size=18, color=th["muted"], font=th["font"], align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        if s["bullets"]:
            bullets_box(sl, X + iw + Inches(0.4), Y + Inches(0.2), BW - iw - Inches(0.4), BH, s["bullets"], th,
                        size=fit_size(s["bullets"], BW - iw - Inches(0.4), BH, top=22, low=16) or 16)
    else:
        bullets_box(sl, X + Inches(0.1), Y + Inches(0.15), BW, BH, s["bullets"] or [s.get("subtitle") or ""], th)
    return sl


BODY_W, BODY_H = Inches(11.6), Inches(5.1)


def _table_font(ncol):
    return 20 if ncol <= 2 else 18 if ncol <= 3 else 16 if ncol <= 4 else 14


def _code_font(lines):
    n = len(lines)
    return 20 if n <= 10 else 18 if n <= 12 else 16 if n <= 15 else 14


READABLE = 22  # мельче этого кегля тезисы с проектора не читаются, лучше второй слайд
CODE_LINES = 19  # при кегле 14 столько строк помещается в поле кода


def _row_lines(row, ncol, fs):
    cpl = max(6, int(BODY_W / 12700 / ncol / (fs * 0.52)))
    return max(max(1, -(-len(c) // cpl)) for c in row) if row else 1


def _cont(s, part):
    t = dict(s)
    if part:
        t["title"] = _cut(s["title"], 60) + " (продолжение)"
    return t


def paginate(slides):
    """Длинный список, большая таблица и длинный код делятся на несколько слайдов, а не ужимаются в нечитаемый кегль."""
    out = []
    for s in slides:
        t = s["type"]
        if t == "bullets" and not s.get("_pic") and s["bullets"] and fit_size(s["bullets"], BODY_W, BODY_H, low=READABLE) is None:
            items = s["bullets"]
            k = 2
            while k < len(items):
                per = -(-len(items) // k)
                if all(fit_size(items[i:i + per], BODY_W, BODY_H, low=READABLE) for i in range(0, len(items), per)):
                    break
                k += 1
            per = -(-len(items) // k)
            parts = [items[i:i + per] for i in range(0, len(items), per)]
            for j, ch in enumerate(parts):
                out.append(dict(_cont(s, j), bullets=ch, notes=s["notes"] if j == 0 else ""))
        elif t == "table" and s["table"]:
            head, body = s["table"][0], s["table"][1:]
            ncol = max(len(r) for r in s["table"])
            fs = _table_font(ncol)
            limit = (BODY_H / 12700 - 10) / (fs * 1.25 + 8)  # строк текста на слайд
            pages, cur, used = [], [], _row_lines(head, ncol, fs)
            for r in body:
                h = _row_lines(r, ncol, fs)
                if cur and used + h > limit:
                    pages.append(cur)
                    cur, used = [], _row_lines(head, ncol, fs)
                cur.append(r)
                used += h
            pages.append(cur)
            for k, pg in enumerate(pages):
                out.append(dict(_cont(s, k), table=[head] + pg, notes=s["notes"] if k == 0 else ""))
        elif t == "code" and s["code"] and len(s["code"].split("\n")) > CODE_LINES:
            lines = s["code"].split("\n")
            for k in range(0, len(lines), CODE_LINES):
                out.append(dict(_cont(s, k), code="\n".join(lines[k:k + CODE_LINES]), notes=s["notes"] if k == 0 else ""))
        else:
            out.append(s)
    return out


def _norm(t):
    return re.sub(r"[^\w ]+", " ", (t or "").lower().replace("ё", "е")).split()


def match_images(slides, images):
    """Подставляет готовые схемы и скриншоты работы в слайды с картинкой: по названию, иначе по порядку."""
    free = list(images or [])
    for s in slides:
        if s["type"] != "image" or not free or s.get("_pic"):
            continue
        want = set(w for w in _norm(s.get("image") + " " + s.get("title", "")) if len(w) > 3 and w not in ("рисунок", "схема"))
        best, score = None, 0.0
        for im in free:
            have = set(w for w in _norm(im[0]) if len(w) > 3)
            sc = len(want & have) / max(1, len(have)) if have else 0
            # общий корень слова: «абонентов» и «абоненты»
            sc += 0.5 * len({w[:5] for w in want} & {w[:5] for w in have}) / max(1, len(have)) if have else 0
            if sc > score:
                best, score = im, sc
        if not best or score < 0.3:
            shot = any(w.startswith(("скрин", "окн", "интерфейс", "форм")) for w in want)
            pool = [im for im in free if ("скриншот" in im[0].lower()) == shot] or free
            best = pool[0]
        free.remove(best)
        s["_pic"], s["_cap"] = str(best[1]), best[0]
    return slides


def _picture(sl, path, x, y, w, h, alt=""):
    from PIL import Image
    try:
        with Image.open(path) as im:
            iw, ih = im.size
    except Exception:
        return
    k = min(w / iw, h / ih)
    pw, ph = int(iw * k), int(ih * k)
    pic = sl.shapes.add_picture(str(path), x + (w - pw) // 2, y + (h - ph) // 2, pw, ph)
    try:  # альтернативный текст из заголовка слайда, а не из имени файла
        t = sl.shapes.title.text_frame.text if sl.shapes.title is not None else ""
        pic._element.nvPicPr.cNvPr.set("descr", (alt or t or "Иллюстрация")[:250])
    except Exception:  # noqa: BLE001
        pass
    return pic


def build_pptx(slides, theme="academic", meta=None, custom=None):
    """meta: данные титульника, images [(подпись, путь)], photos {файл: путь} своих фото, logo, no_title."""
    th = theme_for(theme, custom)
    meta = meta or {}
    prs = Presentation()
    prs.slide_width, prs.slide_height = W, H
    src = [dict(s) for s in slides if not (meta.get("no_title") and s.get("type") == "title")]
    for s in src:  # слайд, отредактированный руками или из старой версии, может быть без части полей
        s.setdefault("type", "bullets")
        s["bullets"] = [str(b) for b in (s.get("bullets") or [])]
        s.setdefault("notes", "")
        s.setdefault("title", "")
    photos = meta.get("photos") or {}
    figs = meta.get("figs") or {}
    for s in src:
        if s.get("pic") and photos.get(s["pic"]):
            s["_pic"], s["_cap"] = str(photos[s["pic"]]), s.get("pic_cap") or ""
        elif s.get("fig") and figs.get(s["fig"]):  # схема, нарисованная по описанию слайда
            s["_pic"], s["_cap"] = str(figs[s["fig"]]), s.get("pic_cap") or ""
    src = add_sources(src, meta.get("sources"))
    slides = match_images(paginate(src), meta.get("images"))
    total = len(slides)
    footer = _cut(meta.get("topic") or "", 95)
    for n, s in enumerate(slides, 1):
        if s["type"] == "title":
            sl = slide_title(prs, s, th, meta)
        elif s["type"] == "end":
            sl = slide_end(prs, s, th)
        else:
            sl = slide_body(prs, s, th, n, total, footer, meta.get("logo") if (custom or {}).get("logo_all") else None)
        if s.get("notes"):
            sl.notes_slide.notes_text_frame.text = s["notes"]
    import fileprops  # автор, название и дата из профиля вместо «Steve Canny» и 2013 года, формат 16:9
    fileprops.apply_core(prs.core_properties, meta.get("topic") or "")
    set_lang(prs, "ru-RU")
    LAST_LAYOUT[:] = layout_check(prs)
    bio = io.BytesIO()
    prs.save(bio)
    return fileprops.fix_app_xml(bio.getvalue())


def unfilled_images(slides, meta=None):
    """Номера слайдов с картинкой, для которых нет ни своего фото, ни схемы, ни подходящего рисунка работы."""
    meta = meta or {}
    src = [dict(s, _src_index=i) for i, s in enumerate(slides) if not (meta.get("no_title") and s.get("type") == "title")]
    photos, figs = meta.get("photos") or {}, meta.get("figs") or {}
    for s in src:
        if (s.get("pic") and photos.get(s["pic"])) or (s.get("fig") and figs.get(s["fig"])):
            s["_pic"] = "x"
    done = match_images(src, meta.get("images"))
    out = []
    for s in done:
        if s.get("type") == "image" and not s.get("_pic"):
            out.append(s["_src_index"])
    return out


SRC_TITLE_RE = re.compile(r"источник|литератур|библиограф", re.I)
REF_RE = re.compile(r"\[(\d+(?:\s*[,;–-]\s*\d+)*)\]")


def cited_numbers(slides):
    """Номера [n] из тезисов, таблиц и заметок слайдов, с раскрытием диапазонов [2-4]."""
    out = set()
    for s in slides:
        blob = " ".join([s.get("title", ""), s.get("notes", ""), " ".join(s.get("bullets") or [])] +
                        [" ".join(c) for c in (s.get("columns") or []) if isinstance(c, list)])
        for m in REF_RE.finditer(blob):
            for part in re.split(r"\s*[,;]\s*", m.group(1)):
                ends = [int(x) for x in re.split(r"\s*[–-]\s*", part) if x.strip().isdigit()]
                if len(ends) == 2 and 0 < ends[1] - ends[0] < 50:
                    out.update(range(ends[0], ends[1] + 1))
                elif ends:
                    out.add(ends[0])
    return out


def add_sources(slides, sources, per=5):
    """PPT-02: слайд «Источники» перед завершающим. sources: {номер: запись}. Если в слайдах есть ссылки [n],
    берутся только они, иначе первые 8 записей. Свой слайд источников модель уже сделала: не дублируем."""
    if not sources or any(SRC_TITLE_RE.search(s.get("title") or "") for s in slides):
        return slides
    cited = sorted(n for n in cited_numbers(slides) if n in sources)
    nums = cited or sorted(sources)[:8]
    items = [f"{n}. {sources[n]}" for n in nums]
    pages = [items[i:i + per] for i in range(0, len(items), per)]
    add = [{"type": "sources", "title": "Источники" + (f" ({k + 1}/{len(pages)})" if len(pages) > 1 else ""),
            "bullets": pg, "notes": ""} for k, pg in enumerate(pages)]
    at = next((i for i in range(len(slides) - 1, -1, -1) if slides[i].get("type") == "end"), len(slides))
    return slides[:at] + add + slides[at:]


def check_links(slides, sources, bad=()):
    """Ссылки [n] на слайдах, которых нет в списке, и ссылки на неподтверждённые записи."""
    cited = cited_numbers(slides)
    return {"missing": sorted(n for n in cited if sources is not None and n not in sources),
            "unconfirmed": sorted(n for n in cited if n in set(bad))}


LAST_LAYOUT = []  # итог автопроверки последней собранной презентации


def set_lang(prs, lang="ru-RU"):
    """Язык текста на слайдах: проверка орфографии PowerPoint и озвучка читалкой работают по-русски."""
    from pptx.oxml.ns import qn
    for sl in prs.slides:
        for sh in sl.shapes:
            if not sh.has_text_frame:
                continue
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    r.font._rPr.set("lang", lang)
                end = p._p.find(qn("a:endParaRPr"))
                if end is not None:
                    end.set("lang", lang)


def layout_check(prs, min_pt=14):
    """Автопроверка после сборки по геометрии слайдов: текст мельче 14 pt (кроме колонтитула и номера),
    фигуры за краем слайда, текст, который по оценке не влезает в свой блок, пустая половина содержательного слайда."""
    out = []
    sw, sh_ = prs.slide_width, prs.slide_height
    for n, sl in enumerate(prs.slides, 1):
        where = f"слайд {n}"
        boxes = []
        for shp in sl.shapes:
            if shp.left is None or shp.width is None:
                continue
            if shp.left < -Inches(0.05) or shp.top < -Inches(0.05) or shp.left + shp.width > sw + Inches(0.05) or shp.top + shp.height > sh_ + Inches(0.05):
                if shp.width < sw * 2:  # фоновые круги темы намеренно выходят за край
                    if shp.shape_type != 1 or shp.has_text_frame and shp.text_frame.text.strip():
                        out.append({"where": where, "title": "Элемент выходит за край слайда"})
            if not shp.has_text_frame or not shp.text_frame.text.strip():
                if shp.shape_type == 13:  # картинка
                    boxes.append((shp.left, shp.top, shp.width, shp.height))
                continue
            if shp.name in ("uw-footer",):
                continue
            boxes.append((shp.left, shp.top, shp.width, shp.height))
            sizes = [r.font.size.pt for p in shp.text_frame.paragraphs for r in p.runs if r.font.size and re.search(r"\w", r.text)]
            if sizes and min(sizes) < min_pt:
                out.append({"where": where, "title": f"Текст мельче {min_pt} pt ({min(sizes):g} pt)"})
            lines = [p.text for p in shp.text_frame.paragraphs if p.text.strip()]
            if sizes and _text_height(lines, max(sizes), shp.width) - len(lines) * max(sizes) * 0.55 > shp.height / 12700 * 1.15:
                out.append({"where": where, "title": "Текст, похоже, не влезает в свой блок"})
        body = [b for b in boxes if b[1] > Inches(1.4) and b[3] < sh_ * 0.95]
        if body and n > 1:
            left = sum(min(b[0] + b[2], sw // 2) - b[0] for b in body if b[0] < sw // 2)
            right = sum(b[0] + b[2] - max(b[0], sw // 2) for b in body if b[0] + b[2] > sw // 2)
            if (left <= 0 or right <= 0) and max(b[2] for b in body) < sw * 0.4:
                out.append({"where": where, "title": "Половина слайда пустая"})
    seen, uniq = set(), []
    for x in out:
        k = (x["where"], x["title"])
        if k not in seen:
            seen.add(k)
            uniq.append(x)
    return uniq
