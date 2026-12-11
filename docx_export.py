"""Сборка Word-файла: поля и шрифты по ГОСТ 7.32, титульный лист, содержание, нумерация."""
import io
import re

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from textutils import fix_dashes

CENTER = WD_ALIGN_PARAGRAPH.CENTER
LEFT = WD_ALIGN_PARAGRAPH.LEFT
JUSTIFY = WD_ALIGN_PARAGRAPH.JUSTIFY
FONT = "Times New Roman"
DEFAULT_FMT = {"font": "Times New Roman", "size": 14, "spacing": 1.5, "indent": 1.25,
               "left": 30, "right": 15, "top": 20, "bottom": 20, "bullets": "dash"}


def _fmt(fmt):
    f = dict(DEFAULT_FMT)
    for k, v in (fmt or {}).items():
        if v not in (None, ""):
            f[k] = v
    for k in ("size", "spacing", "indent", "left", "right", "top", "bottom"):
        try:
            f[k] = float(str(f[k]).replace(",", "."))
        except ValueError:
            f[k] = DEFAULT_FMT[k]
    return f


def _font(style, name, size, bold=None):
    style.font.name = name
    style.font.size = Pt(size)
    if bold is not None:
        style.font.bold = bold
    rPr = style.element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        rFonts.attrib.pop(qn(a), None)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rFonts.set(qn(a), name)


def _setup(doc, fmt=None):
    f = _fmt(fmt)
    doc._fmtv = f
    hy = OxmlElement("w:autoHyphenation")  # переносы слов: без них при выравнивании по ширине огромные пробелы
    hy.set(qn("w:val"), "true")
    doc.settings.element.append(hy)
    caps = OxmlElement("w:doNotHyphenateCaps")
    caps.set(qn("w:val"), "true")
    doc.settings.element.append(caps)
    font, size = f["font"], f["size"]
    sec = doc.sections[0]
    sec.page_height, sec.page_width = Cm(29.7), Cm(21)
    sec.left_margin, sec.right_margin = Cm(f["left"] / 10), Cm(f["right"] / 10)
    sec.top_margin, sec.bottom_margin = Cm(f["top"] / 10), Cm(f["bottom"] / 10)

    normal = doc.styles["Normal"]
    _font(normal, font, size)
    lang = OxmlElement("w:lang")
    lang.set(qn("w:val"), "ru-RU")
    normal.element.get_or_add_rPr().append(lang)
    pf = normal.paragraph_format
    pf.line_spacing = f["spacing"]
    pf.first_line_indent = Cm(f["indent"])
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.alignment = JUSTIFY

    for name in ("Heading 1", "Heading 2", "Heading 3"):
        s = doc.styles[name]
        _font(s, font, size, bold=True)
        s.font.italic = False
        s.font.color.rgb = RGBColor(0, 0, 0)
        hf = s.paragraph_format
        hf.alignment = CENTER if name == "Heading 1" else LEFT
        hf.first_line_indent = Cm(0) if name == "Heading 1" else Cm(f["indent"])
        hf.space_before = Pt(0) if name == "Heading 1" else Pt(12)
        hf.space_after = Pt(12)
        hf.line_spacing = f["spacing"]
        hf.keep_with_next = True
    doc.styles["Heading 1"].paragraph_format.page_break_before = True

    code = doc.styles.add_style("Код", WD_STYLE_TYPE.PARAGRAPH)
    code.base_style = normal
    _font(code, "Courier New", 12)  # шрифт кода 12 pt, как просят методички
    cf = code.paragraph_format
    cf.first_line_indent = Cm(0)
    cf.line_spacing = 1.0
    cf.alignment = LEFT

    lb = doc.styles["List Bullet"]
    _font(lb, font, size)
    lf = lb.paragraph_format
    lf.left_indent = Cm(f["indent"] + 0.63)
    lf.first_line_indent = Cm(-0.63)
    lf.line_spacing = f["spacing"]
    lf.space_after = Pt(0)
    lf.alignment = JUSTIFY


def _field(paragraph, instr, placeholder=""):
    def fld(t):
        el = OxmlElement("w:fldChar")
        el.set(qn("w:fldCharType"), t)
        return el

    r1 = paragraph.add_run()
    r1._r.append(fld("begin"))
    r2 = paragraph.add_run()
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = instr
    r2._r.append(it)
    r3 = paragraph.add_run()
    r3._r.append(fld("separate"))
    paragraph.add_run(placeholder)
    r5 = paragraph.add_run()
    r5._r.append(fld("end"))


def _page_numbers(doc, skip_first):
    sec = doc.sections[0]
    sec.different_first_page_header_footer = skip_first or sec.different_first_page_header_footer
    p = sec.footer.paragraphs[0]
    p.alignment = CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    _field(p, "PAGE", "1")


def _line(doc, text="", align=CENTER, bold=False, size=14, indent=None):
    p = doc.add_paragraph(style="Normal")
    f = p.paragraph_format
    f.first_line_indent = Cm(0)
    f.alignment = align
    f.line_spacing = 1.0
    if indent is not None:
        f.left_indent = Cm(indent)
    if text:
        r = p.add_run(text)
        r.bold = bold
        r.font.size = Pt(size)
    return p


def _wrap_count(text, width_chars):
    import math
    return max(1, math.ceil(len(text) / width_chars)) if text else 1


def _title_page(doc, t, heading, lines):
    """t: поля титульника; heading: «КУРСОВОЙ ПРОЕКТ»; lines: [(текст, жирный)].
    Город и год стоят в нижнем колонтитуле первой страницы, поэтому длинная тема не выталкивает их на вторую."""
    import time as _t
    FULL, NARROW, BUDGET = 64, 34, 40  # знаков в строке по центру, в правом блоке; строк на странице без колонтитула
    top, mid, bottom = [], [], []
    for l in ((t.get("ministry") or "") + "\n" + (t.get("university") or "")).splitlines():
        if l.strip():
            top.append((l.strip(), False, CENTER, None, 14))
    for key in ("faculty", "department"):
        v = (t.get(key) or "").strip()
        if v:
            if key == "department" and not v.lower().startswith("кафедра"):
                v = f"Кафедра {v}"
            top.append((v, False, CENTER, None, 14))
    mid.append((heading, True, CENTER, None, 16))
    for text, bold in lines:
        if text:
            mid.append((text, bold, CENTER, None, 14))
    spec = (t.get("specialty") or "").strip()
    if spec:
        mid.append(("", False, CENTER, None, 14))
        mid.append((f"Направление подготовки (специальность): {spec}", False, CENTER, None, 14))
    group = (t.get("group") or "").strip()
    fem = (t.get("gender") or "") == "f"
    who = ("Выполнила:" if fem else "Выполнил:") + (f" студент{'ка' if fem else ''} группы {group}" if group else "")
    bottom.append((who, False, LEFT, 7.5, 14))
    if t.get("student"):
        bottom.append((t["student"].strip(), False, LEFT, 7.5, 14))
    if t.get("supervisor"):
        bottom.append(("", False, LEFT, 7.5, 14))
        bottom.append(("Проверил:" if t.get("_lab") else "Руководитель:", False, LEFT, 7.5, 14))
        bottom.append((t["supervisor"].strip(), False, LEFT, 7.5, 14))
    for extra in ("org_supervisor", "head", "normcontrol"):
        if t.get(extra):
            label = {"org_supervisor": "Руководитель от организации:", "head": "Заведующий кафедрой:", "normcontrol": "Нормоконтролёр:"}[extra]
            bottom += [("", False, LEFT, 7.5, 14), (label, False, LEFT, 7.5, 14), (t[extra].strip(), False, LEFT, 7.5, 14)]

    def count(block):
        return sum(_wrap_count(x[0], NARROW if x[3] else FULL) * (1.2 if x[4] > 14 else 1) for x in block)
    free = max(2, int(BUDGET - count(top) - count(mid) - count(bottom)))
    gap1 = max(1, int(free * 0.45))
    gap2 = max(1, int(free - gap1))
    # отступы между блоками интервалом перед абзацем, а не пустыми строками
    LINE = Pt(16.5)  # пустая строка 14 pt при одинарном интервале
    if not mid:
        gap2 += gap1
    for x in top:
        _line(doc, x[0], align=x[2], bold=x[1], size=x[4], indent=x[3])
    first = True
    for x in mid:
        pp = _line(doc, x[0], align=x[2], bold=x[1], size=x[4], indent=x[3])
        if first:
            pp.paragraph_format.space_before = LINE * gap1
            first = False
    last, first = None, True
    for x in bottom:
        last = _line(doc, x[0], align=x[2], bold=x[1], size=x[4], indent=x[3])
        if first:
            last.paragraph_format.space_before = LINE * gap2
            first = False
    (last or _line(doc)).add_run().add_break(WD_BREAK.PAGE)
    import textutils as _tu
    city_year = _tu.city_year(t.get("city"), (t.get("year") or "").strip() or _t.strftime("%Y"), bool(t.get("city_comma")))
    sec = doc.sections[0]
    sec.different_first_page_header_footer = True
    fp = sec.first_page_footer.paragraphs[0]
    fp.alignment = CENTER
    fp.paragraph_format.first_line_indent = Cm(0)
    r = fp.add_run(city_year)
    r.font.size = Pt(14)


def _toc(doc):
    """Место под содержание. Сами строки содержания вписываются в конце сборки (_fill_toc), уже с номерами страниц:
    даже если в Word на вопрос об обновлении нажать «Нет», содержание не будет пустым."""
    h = _line(doc, "СОДЕРЖАНИЕ", bold=True)
    h.paragraph_format.space_after = Pt(12)
    p = doc.add_paragraph(style="Normal")
    p.paragraph_format.first_line_indent = Cm(0)
    doc._toc_marker = p
    upd = OxmlElement("w:updateFields")
    upd.set(qn("w:val"), "true")
    doc.settings.element.append(upd)


def _estimate_pages(doc, start_page):
    """Примерные номера страниц заголовков: по объёму текста, разрывам страниц и картинкам.
    Word пересчитает их точно при обновлении поля, PDF через Word тоже."""
    f = getattr(doc, "_fmtv", DEFAULT_FMT)
    per_page = 1800 * (14 / float(f["size"])) ** 2 * (1.5 / float(f["spacing"]))
    page, used, out = start_page, 0.0, []
    body = doc.element.body
    marker = getattr(doc, "_toc_marker", None)
    started = marker is None
    from docx.text.paragraph import Paragraph
    for el in body.iterchildren():
        tag = el.tag.split("}")[-1]
        if not started:
            if marker is not None and el is marker._p:
                started = True
            continue
        if tag == "tbl":
            used += 0.035 * len(el.findall(qn("w:tr")))
            continue
        if tag != "p":
            continue
        p = Paragraph(el, doc)
        st = (p.style.name if p.style is not None else "") or ""
        if st == "Heading 1" and used > 0.02:
            page += 1
            used = 0.0
        if st.startswith("Heading"):
            lvl = int(st[-1]) if st[-1].isdigit() else 1
            title = p.text.strip()
            nxt = el.getnext()
            if re.match(r"^ПРИЛОЖЕНИЕ\s*\S?$", title) and nxt is not None and nxt.tag.endswith("}p"):
                title += " " + Paragraph(nxt, doc).text.strip()  # в содержании приложение с названием
            out.append((lvl, title, page + int(used)))
        if el.xpath(".//w:drawing"):
            used += 0.45
        n = len(p.text)
        used += max(1, n) / per_page if st != "Код" else 1 / 52
        while used >= 1:
            page += 1
            used -= 1
    return out


def _fill_toc(doc, start_page=3):
    marker = getattr(doc, "_toc_marker", None)
    if marker is None:
        return
    entries = [e for e in _estimate_pages(doc, start_page) if e[1] and e[0] <= 3]
    from docx.enum.text import WD_TAB_ALIGNMENT, WD_TAB_LEADER
    sec = doc.sections[0]
    width = sec.page_width - sec.left_margin - sec.right_margin
    anchor = marker._p
    paras = []
    from docx.enum.style import WD_STYLE_TYPE
    for lvl in (1, 2, 3):  # встроенные стили содержания Word «toc 1..3»: содержание структурное, а не просто текст
        name = f"toc {lvl}"
        if name not in [s.name for s in doc.styles]:
            st = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            st.base_style = doc.styles["Normal"]
            st.paragraph_format.first_line_indent = Cm(0)
            st.paragraph_format.left_indent = Cm(0.6 * (lvl - 1))
            st.paragraph_format.space_after = Pt(0)
    for lvl, text, page in entries:
        p = OxmlElement("w:p")
        anchor.addprevious(p)
        from docx.text.paragraph import Paragraph
        par = Paragraph(p, marker._parent)
        par.style = doc.styles[f"toc {min(3, lvl)}"]
        pf = par.paragraph_format
        pf.first_line_indent = Cm(0)
        pf.left_indent = Cm(0.6 * (lvl - 1))
        pf.alignment = LEFT
        pf.tab_stops.add_tab_stop(width, WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        paras.append((par, text, page))
    if not paras:
        return

    def fld(t):
        el = OxmlElement("w:fldChar")
        el.set(qn("w:fldCharType"), t)
        return el
    first = paras[0][0]
    r = first.add_run()
    r._r.append(fld("begin"))
    r2 = first.add_run()
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = 'TOC \\o "1-3" \\h \\z \\u'
    r2._r.append(it)
    first.add_run()._r.append(fld("separate"))
    for par, text, page in paras:
        par.add_run(text)
        par.add_run("\t")
        rp = par.add_run(str(page))
        rp._r.set(qn("w:rsidR"), "00TOC000")
    paras[-1][0].add_run()._r.append(fld("end"))
    anchor.getparent().remove(anchor)
    doc._toc_marker = None


def _clean_inline(t):
    t = re.sub(r"^#+\s*", "", t)
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", t)
    t = re.sub(r"__(.+?)__", r"\1", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", t)
    return t.replace("`", "")


def _fig_key(line):
    t = line.strip().strip("[]")
    t = re.sub(r"^(Рисунок|Рис\.|Схема|Диаграмма|График)\s*\d*\s*[.:]?\s*", "", t, flags=re.I)
    return re.sub(r"\s+", " ", t).strip().lower()


def _figure_for(doc, line, take=False):
    """Нарисованная схема для заглушки. Если строку чуть переписали («Вариант Б», стилизация),
    схема находится по похожести, а не отвязывается. Одинаковые заглушки получают свои картинки (ключ#2)."""
    figs = getattr(doc, "_figs", None)
    if not figs or not figs.get("dir"):
        return None
    m = figs.get("map") or {}
    k = _fig_key(line)
    seen = figs.setdefault("seen", {})
    used = figs.setdefault("used", set())
    n = seen.get(k, 0) + 1
    cands = ([f"{k}#{n}"] if n > 1 else []) + [k]
    key = next((c for c in cands if c in m and m[c].get("file") and (figs["dir"] / m[c]["file"]).exists()
                and (c not in used or c == k and n == 1)), None)
    if key is None:
        import difflib
        free = [c for c in m if c not in used and m[c].get("file") and (figs["dir"] / m[c]["file"]).exists()]
        best = difflib.get_close_matches(k, [c.split("#")[0] for c in free], n=1, cutoff=0.72)
        key = next((c for c in free if c.split("#")[0] == best[0]), None) if best else None
    if key is None:
        return None
    if take:
        seen[k] = n
        used.add(key)
    return m[key]


PLACEHOLDER = re.compile(r"^\[(Рисунок|Рис\.|Скриншот|Схема|Таблица|Формула)[^\]]*\]$", re.I)


def _table(doc, rows):
    rows = [r for r in rows if not re.fullmatch(r"[\s|:\-]+", r)]
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    if not cells:
        return
    ncol = max(len(r) for r in cells)
    tbl = doc.add_table(rows=len(cells), cols=ncol)
    tbl.style = "Table Grid"
    trpr = tbl.rows[0]._tr.get_or_add_trPr()  # шапка повторяется на каждой странице
    hdr = OxmlElement("w:tblHeader")
    hdr.set(qn("w:val"), "true")
    trpr.append(hdr)
    for i, r in enumerate(cells):
        for j in range(ncol):
            cell = tbl.cell(i, j)
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.alignment = LEFT
            run = p.add_run(_clean_inline(r[j]) if j < len(r) else "")
            run.font.size = Pt(12)
            run.bold = i == 0
    doc.add_paragraph("", style="Normal")


TABLE_CAP_RE = re.compile(r"^(Таблица)\s+([А-ЯA-Z]?\.?\d+(?:\.\d+)?)\s*[.:–—-]?\s*(.*)$")
FIG_REF_RE = re.compile(r"(?<![\wё])(рисун\w*|рис\.)(\s*)(\d+)", re.I)
TAB_REF_RE = re.compile(r"(?<![\wё])(таблиц\w*|табл\.)(\s*)(\d+)", re.I)


GREEK = {"alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "Delta": "Δ", "epsilon": "ε", "lambda": "λ", "mu": "μ",
         "pi": "π", "rho": "ρ", "sigma": "σ", "Sigma": "Σ", "tau": "τ", "phi": "φ", "omega": "ω", "Omega": "Ω", "theta": "θ"}
SUP = str.maketrans("0123456789+-n", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ")
SUB = str.maketrans("0123456789+-", "₀₁₂₃₄₅₆₇₈₉₊₋")


def latex_to_text(s):
    """Простой LaTeX в читаемый текст: \\frac{a}{b} -> (a)/(b), x^{2} -> x², \\cdot -> ·."""
    s = s.strip().strip("$").strip()
    for _ in range(4):
        s = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", r"(\1)/(\2)", s)
        s = re.sub(r"\\sqrt\{([^{}]*)\}", r"√(\1)", s)
    s = re.sub(r"\^\{([0-9+\-n]+)\}|\^([0-9n])", lambda m: (m.group(1) or m.group(2)).translate(SUP), s)
    s = re.sub(r"_\{([0-9+\-]+)\}|_([0-9])", lambda m: (m.group(1) or m.group(2)).translate(SUB), s)
    for a, b in (("\\cdot", "·"), ("\\times", "×"), ("\\leq", "≤"), ("\\geq", "≥"), ("\\neq", "≠"), ("\\pm", "±"),
                 ("\\sum", "∑"), ("\\infty", "∞"), ("\\approx", "≈"), ("\\left", ""), ("\\right", ""), ("\\,", " ")):
        s = s.replace(a, b)
    s = re.sub(r"\\([A-Za-z]+)", lambda m: GREEK.get(m.group(1), m.group(1)), s)
    return s.replace("{", "").replace("}", "")


FORMULA_LINE_RE = re.compile(r"^(\$\$?.+\$?\$|[^а-яё]{0,4}[A-Za-zА-Яα-ωΔΣ][\w₀-₉⁰-⁹()]*\s*=\s*[^=]{1,160}?)\s*(?:[,.]?\s*\((\d+(?:\.\d+)?)\))?\s*$")


def _formula(doc, line):
    """Формула по ГОСТ: по центру, номер (1) у правого края."""
    m = FORMULA_LINE_RE.match(line.strip())
    body, num = (m.group(1), m.group(2)) if m else (line, None)
    body = latex_to_text(body).rstrip(",. ")
    f = getattr(doc, "_formulas", None)
    if f is None:
        f = doc._formulas = {"n": 0}
    f["n"] += 1
    from docx.enum.text import WD_TAB_ALIGNMENT
    sec = doc.sections[0]
    width = sec.page_width - sec.left_margin - sec.right_margin
    p = doc.add_paragraph(style="Normal")
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.alignment = LEFT
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.tab_stops.add_tab_stop(int(width / 2), WD_TAB_ALIGNMENT.CENTER)
    p.paragraph_format.tab_stops.add_tab_stop(width, WD_TAB_ALIGNMENT.RIGHT)
    p.add_run(f"\t{body}\t({num or f['n']})")
    doc._after_formula = True


def is_formula_line(t):
    s = t.strip()
    if s.startswith("$") or "\\frac" in s:
        return True
    if not FORMULA_LINE_RE.match(s) or len(s) > 170:
        return False
    words = re.findall(r"[а-яё]{4,}", s.lower())
    return len(words) <= 2 and "=" in s


def number_map(texts):
    """Старые номера рисунков и таблиц -> новые сквозные, чтобы ссылки «на рисунке 2» в тексте совпадали с подписями."""
    figs, tabs, fn, tn = {}, {}, 0, 0
    for txt in texts:
        for line in (txt or "").split("\n"):
            s = _clean_inline(line.strip())
            if PLACEHOLDER.match(s) and re.match(r"^\[(Рисунок|Рис\.|Скриншот|Схема)", s, re.I):
                fn += 1
                m = re.match(r"^\[(?:Рисунок|Рис\.|Скриншот|Схема)\s*(\d+)", s, re.I)
                if m:
                    figs.setdefault(int(m.group(1)), fn)
            m = TABLE_CAP_RE.match(s)
            if m and m.group(2).isdigit():
                tn += 1
                tabs.setdefault(int(m.group(2)), tn)
    return figs, tabs


def _renumber_refs(doc, t):
    figs, tabs = getattr(doc, "_refmap", ({}, {}))
    if figs:
        t = FIG_REF_RE.sub(lambda m: m.group(1) + m.group(2) + str(figs.get(int(m.group(3)), m.group(3))), t)
    if tabs:
        t = TAB_REF_RE.sub(lambda m: m.group(1) + m.group(2) + str(tabs.get(int(m.group(3)), m.group(3))), t)
    return t


def add_text(doc, text):
    in_code, code, table = False, [], []
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        if not in_code and line.count("|") >= 2 and not line.strip().startswith("```"):
            table.append(line)
            nxt = lines[idx + 1] if idx + 1 < len(lines) else ""
            if nxt.count("|") < 2:
                _table(doc, table)
                table = []
            continue
        s = line.rstrip()
        if s.strip().startswith("```"):
            if in_code:
                for c in code:
                    doc.add_paragraph(c, style="Код")
                doc.add_paragraph("", style="Код")
                code, in_code = [], False
            else:
                in_code = True
            continue
        if in_code:
            code.append(s)
            continue
        t = s.strip()
        if not t:
            continue
        mh = re.match(r"^(#{1,6})\s+(.+)$", t) or (re.match(r"^((\d+\.){2,}\d*)\s+([А-ЯЁA-Z].{2,110})$", t) if not t.endswith((".", ":", ";")) else None)
        if mh:  # подзаголовки внутри раздела: «### Текст» или «2.1.1 Текст»
            txt = _clean_inline(mh.group(2) if mh.group(1).startswith("#") else t).strip("* ")
            hp = doc.add_paragraph(txt, style="Heading 3")
            hp.paragraph_format.keep_with_next = True
            continue
        t = _clean_inline(t)
        mt = TABLE_CAP_RE.match(t)
        if mt and len(t) < 200:  # подпись таблицы по ГОСТ: слева, без отступа, над таблицей
            tabs = getattr(doc, "_tabs", None)
            if tabs is None:
                tabs = doc._tabs = {"n": 0}
            tabs["n"] += 1
            name = mt.group(3).strip().rstrip(".")
            cp = doc.add_paragraph(f"Таблица {tabs['n']}" + (f" – {name}" if name else ""), style="Normal")
            cp.paragraph_format.first_line_indent = Cm(0)
            cp.paragraph_format.alignment = LEFT
            cp.paragraph_format.keep_with_next = True
            continue
        if PLACEHOLDER.match(t):
            f = _figure_for(doc, t, take=True)
            if f:  # заглушка заменяется нарисованной схемой
                doc._figs["n"] += 1
                # подпись из схемы, а если её нет, из самой заглушки: «Рисунок N» без названия ГОСТ не допускает
                cap = f.get("caption") or re.sub(r"^\[?(Рисунок|Рис\.|Схема|Диаграмма|Скриншот)\s*\d*\s*[.:–—-]?\s*", "", t.strip("[]"), flags=re.I)
                _picture(doc, doc._figs["dir"] / f["file"], fig_caption(doc._figs["n"], cap))
                continue
            figs = getattr(doc, "_figs", None)
            if figs is not None and re.match(r"^\[(Рисунок|Рис\.|Скриншот)", t, re.I):
                figs["n"] += 1  # сквозная нумерация вместе с нарисованными схемами
                t = re.sub(r"^\[(Рисунок|Рис\.|Скриншот)\s*\d*\s*[.:–—-]?\s*", f"[Рисунок {figs['n']} – ", t, flags=re.I)
            p = doc.add_paragraph(style="Normal")
            p.paragraph_format.alignment = CENTER
            p.paragraph_format.first_line_indent = Cm(0)
            r = p.add_run(t)
            r.font.highlight_color = WD_COLOR_INDEX.YELLOW
            continue
        if is_formula_line(t):
            _formula(doc, t)
            continue
        if getattr(doc, "_after_formula", False) and re.match(r"^где\b", t):
            doc._after_formula = False  # «где S – ...» по ГОСТ пишется без абзацного отступа
            gp = doc.add_paragraph(_renumber_refs(doc, t), style="Normal")
            gp.paragraph_format.first_line_indent = Cm(0)
            continue
        doc._after_formula = False
        t = _renumber_refs(doc, t)
        if re.match(r"^[-*•–—]\s+", t):
            _bullet(doc, re.sub(r"^[-*•–—]\s+", "", t))
        else:
            doc._list_n = 0
            doc.add_paragraph(t, style="Normal")
    for c in code:
        doc.add_paragraph(c, style="Код")


LETTERS = "абвгдежзиклмнопрстуфхцшщэюя"


def _bullet(doc, text):
    """Маркер списка из настроек оформления: тире (по умолчанию, как требуют многие кафедры), точка или буквы а), б)."""
    kind = getattr(doc, "_fmtv", DEFAULT_FMT).get("bullets", "dash")
    if kind == "dot":
        doc.add_paragraph(text, style="List Bullet")
        return
    n = getattr(doc, "_list_n", 0)
    doc._list_n = n + 1
    mark = {"dash": "–", "letter": (LETTERS[n % len(LETTERS)] + ")"), "num": f"{n + 1})"}.get(kind, "–")
    p = doc.add_paragraph(f"{mark} {text}", style="Normal")
    if kind in ("letter", "num") and n == 0 and text[:1].isupper():
        pass
    p.paragraph_format.first_line_indent = Cm(float(getattr(doc, "_fmtv", DEFAULT_FMT).get("indent", 1.25)))


def _heading(doc, it):
    if it["level"] == 1:
        p = doc.add_paragraph(it["heading"], style="Heading 1")
        if it["num"]:
            p.paragraph_format.alignment = LEFT
            p.paragraph_format.first_line_indent = Cm(1.25)
    else:
        p = doc.add_paragraph(it["heading"], style="Heading 2" if it["level"] == 2 else "Heading 3")
    return p


def _appendix_heading(doc, it):
    """ГОСТ 7.32: «ПРИЛОЖЕНИЕ А» по центру, название отдельной строкой ниже."""
    m = re.match(r"^ПРИЛОЖЕНИ[ЕЯ]\s*([А-ЯA-Z0-9]?)\s*[.:–—-]?\s*(.*)$", it["heading"].strip(), re.I)
    letter, name = (m.group(1), m.group(2).strip()) if m else ("", "")
    p = doc.add_paragraph(f"ПРИЛОЖЕНИЕ {letter}".strip(), style="Heading 1")
    p.paragraph_format.alignment = CENTER
    if name:
        p.paragraph_format.keep_with_next = True
        n = doc.add_paragraph(name[:1].upper() + name[1:], style="Normal")
        n.paragraph_format.alignment = CENTER
        n.paragraph_format.first_line_indent = Cm(0)
        n.paragraph_format.space_after = Pt(12)
        n.runs[0].bold = True
    return p


def _update_fields_on_open(doc):
    """updateFields в settings.xml: Word сам обновит содержание и номера страниц при открытии."""
    try:
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        st = doc.settings.element
        if st.find(qn("w:updateFields")) is None:
            el = OxmlElement("w:updateFields")
            el.set(qn("w:val"), "true")
            st.append(el)
    except Exception:  # noqa: BLE001
        pass


URL_IN_TEXT = re.compile(r"https?://[^\s<>\"«»)\]]+[^\s<>\"«»)\].,;:]")


def _linkify(doc):
    """2.3.4: адреса в тексте (обычно в списке литературы) становятся настоящими гиперссылками. Вид не меняется:
    тот же шрифт и цвет, без синего подчёркивания, как требует ГОСТ. Ссылка просто открывается по Ctrl+щелчку."""
    import copy
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    for par in doc.paragraphs:
        for run in list(par.runs):
            text = run.text
            if "http" not in text or run._r.getparent() is not par._p:
                continue
            if any(run._r.find(qn(t)) is not None for t in ("w:tab", "w:br", "w:drawing", "w:fldChar", "w:instrText")):
                continue  # в прогоне есть не только текст: не трогаем
            parts = []
            pos = 0
            for m in URL_IN_TEXT.finditer(text):
                parts += [("t", text[pos:m.start()]), ("u", m.group(0))]
                pos = m.end()
            if not any(k == "u" for k, _ in parts):
                continue
            parts.append(("t", text[pos:]))
            rpr = run._r.rPr
            anchor = run._r
            for kind, chunk in parts:
                if not chunk:
                    continue
                r = OxmlElement("w:r")
                if rpr is not None:
                    r.append(copy.deepcopy(rpr))
                t = OxmlElement("w:t")
                t.set(qn("xml:space"), "preserve")
                t.text = chunk
                r.append(t)
                if kind == "u":
                    h = OxmlElement("w:hyperlink")
                    h.set(qn("r:id"), par.part.relate_to(chunk, RT.HYPERLINK, is_external=True))
                    h.append(r)
                    anchor.addnext(h)
                    anchor = h
                else:
                    anchor.addnext(r)
                    anchor = r
            run._r.getparent().remove(run._r)


def _save(doc):
    import fileprops  # автор, название и дата из профиля вместо «python-docx» и 2013 года
    fileprops.apply_core(doc.core_properties, getattr(doc, "_uw_title", ""))
    _update_fields_on_open(doc)
    try:
        _linkify(doc)
    except Exception:  # noqa: BLE001  гиперссылки это удобство: без них документ всё равно собирается
        pass
    bio = io.BytesIO()
    doc.save(bio)
    return bio.getvalue()


def build_docx(p, items, fix=True, title=True, toc=True, fmt=None, fig_dir=None, frame=None, title_tpl=None):
    """title_tpl: титульник из образца в «Моих данных» (docx одной страницей): вёрстка как есть, поля из профиля."""
    tpl_ok = bool(title and title_tpl)
    doc = Document(io.BytesIO(title_tpl)) if tpl_ok else Document()
    doc._uw_title = p.get("topic") or ""
    _setup(doc, fmt)
    doc._figs = {"map": p.get("figures") or {}, "dir": fig_dir, "n": 0}
    doc._refmap = number_map([p["sections"].get(it["heading"], "") for it in items])
    if tpl_ok:
        import docx_tools
        import time as _t
        t = p.get("title") or {}
        docx_tools.fill_title(doc, {"title": p.get("topic"), "discipline": p.get("discipline"), "work_type": p.get("work_type"),
                                    "student": t.get("student"), "group": t.get("group"), "supervisor": t.get("supervisor"),
                                    "city": t.get("city"), "year": t.get("year") or _t.strftime("%Y")})
        last = doc.paragraphs[-1] if doc.paragraphs else doc.add_paragraph()
        last.add_run().add_break(WD_BREAK.PAGE)
    elif title:
        lines = []
        if p.get("discipline"):
            lines.append((f"по дисциплине «{p['discipline']}»", False))
        lines += [("на тему:", False), (f"«{p['topic']}»", True)]
        _title_page(doc, p.get("title", {}), p["work_type"].upper(), lines)
    if toc:
        _toc(doc)
    first = True
    for it in items:
        if it["kind"] == "appendix_sub":
            continue  # подпункты приложения пишутся внутри самого приложения
        h = _appendix_heading(doc, it) if it["kind"] == "appendix" else _heading(doc, it)
        if first and not (title or toc):
            h.paragraph_format.page_break_before = False
        first = False
        txt = p["sections"].get(it["heading"], "")
        if it["kind"] == "appendix" and p.get("files") and is_listing_appendix(it["heading"]):
            _listing(doc, p["files"])
            continue
        if it["leaf"] and txt.strip():
            if fix and it["kind"] not in ("sources", "defs"):
                txt = fix_dashes(txt)
            add_text(doc, txt)
    _abstract_stats(doc, p, items, start_page=3 if title else 2)
    _fill_toc(doc, start_page=3 if title else 2)
    _page_numbers(doc, skip_first=title)
    if frame:  # рамка и штамп по ГОСТ 2.104: номер листа уже в штампе
        import gost_frame
        gost_frame.apply(doc, frame)
    return _save(doc)


def _abstract_stats(doc, p, items, start_page):
    """В реферате по ГОСТ 7.32 первая строка «45 с., 10 рис., 5 табл., 25 источн., 2 прил.»: числа считаем по готовому документу."""
    from docx.text.paragraph import Paragraph
    body = list(doc.element.body.iterchildren())
    idx = next((i for i, el in enumerate(body) if el.tag.endswith("}p") and Paragraph(el, doc).text.strip().upper() == "РЕФЕРАТ"), None)
    if idx is None:
        return
    est = _estimate_pages(doc, start_page)
    pages = (est[-1][2] + 1) if est else start_page
    figs = (getattr(doc, "_figs", {}) or {}).get("n", 0)
    tabs = (getattr(doc, "_tabs", {}) or {}).get("n", 0)
    src_txt = next((p["sections"].get(i["heading"], "") for i in items if i["kind"] == "sources"), "")
    srcs = len(re.findall(r"^\s*\d+[.)]\s+\S", src_txt, re.M))
    appx = sum(1 for i in items if i["kind"] == "appendix")
    line = ", ".join(x for x in [f"{pages} с.", f"{figs} рис." if figs else "", f"{tabs} табл." if tabs else "",
                                 f"{srcs} источн." if srcs else "", f"{appx} прил." if appx else ""] if x)
    for el in body[idx + 1: idx + 6]:
        if not el.tag.endswith("}p"):
            continue
        par = Paragraph(el, doc)
        if re.match(r"^\s*(Отч[её]т|Работа|Пояснительная записка)?\s*\d+\s*с\.?", par.text):
            for r in par.runs[1:]:
                r.text = ""
            if par.runs:
                par.runs[0].text = line
            return
        if par.text.strip():
            new = OxmlElement("w:p")
            el.addprevious(new)
            np_ = Paragraph(new, doc)
            np_.style = doc.styles["Normal"]
            np_.add_run(line)
            return


def build_plain_docx(text, fmt=None, heading=None):
    doc = Document()
    _setup(doc, fmt)
    if heading:
        h = doc.add_paragraph(heading, style="Heading 1")
        h.paragraph_format.page_break_before = False
    add_text(doc, text)
    _page_numbers(doc, skip_first=False)
    return _save(doc)


LISTING_HEAD_RE = re.compile(r"листинг|исходн\w*\s+(код|текст)|текст\s+программ|код\s+программ|программн\w*\s+код", re.I)
NOT_LISTING_RE = re.compile(r"руководств|методик|техническ\w*\s+задани|испытан|ошибок|инструкц|описани", re.I)
SERVICE_FILE_RE = re.compile(r"(\.designer\.(cs|vb)$|assemblyinfo\.cs$|\.(csproj|vbproj|vcxproj|sln|user|resx|filters|suo|lock|pyc|png|jpg|ico|exe|dll|pdb)$|"
                             r"(^|/)(bin|obj|\.vs|\.idea|__pycache__|node_modules|packages|debug|release)/|(^|/)(package-lock\.json|\.gitignore|requirements\.txt)$)", re.I)


def is_listing_appendix(heading):
    """«Приложение А. Листинг программы» это листинг, а «Руководство пользователя программы» нет."""
    return bool(LISTING_HEAD_RE.search(heading or "")) and not NOT_LISTING_RE.search(heading or "")


def listing_files(files):
    """В листинг идёт только код, написанный человеком: без Form1.Designer.cs, файлов проекта и служебного."""
    return [f for f in files if not SERVICE_FILE_RE.search(f["name"].replace("\\", "/")) and not f.get("no_listing")]


LISTING_IMAGES = {"on": False}  # сервер включает по настройке «Листинги картинками»


def _listing(doc, files):
    for n, f in enumerate(listing_files(files), 1):
        cap = doc.add_paragraph(style="Normal")
        cap.paragraph_format.first_line_indent = Cm(0)
        cap.paragraph_format.space_before = Pt(6)
        cap.paragraph_format.keep_with_next = True
        cap.add_run(f"Листинг {n} – Файл {f['name']}")
        if LISTING_IMAGES["on"]:
            try:
                import codetools
                for png in codetools.listing_pngs(f["name"], f["content"]):
                    _code_image(doc, png)
                continue
            except Exception:  # noqa: BLE001
                pass  # нет pygments или шрифта: обычный текст
        for line in f["content"].split("\n"):
            doc.add_paragraph(line.rstrip(), style="Код")


def _code_image(doc, png):
    """Картинка кода шириной в страницу; высота по пропорции, но не больше 23 см, чтобы влезла с подписью."""
    from PIL import Image
    with Image.open(io.BytesIO(png)) as im:
        w, h = im.size
    width = Cm(16.5)
    if h / w * 16.5 > 23:
        width = Cm(23 * w / h)
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Cm(0)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.add_run().add_picture(io.BytesIO(png), width=width)


def fig_caption(n, text):
    """Подпись по ГОСТ 7.32: «Рисунок 1 – Название»."""
    text = re.sub(r"^(Рисунок|Рис\.)\s*\d*\s*[.:–—-]?\s*", "", (text or "").strip()).rstrip(".")
    return f"Рисунок {n} – {text}" if text else f"Рисунок {n}"


def _picture(doc, path, caption):
    """Размер по самой картинке: узкая высокая блок-схема умещается на страницу, вывод консоли в три строки не раздувается."""
    from PIL import Image
    try:
        with Image.open(path) as im:
            w, h = im.size
    except Exception:  # noqa: BLE001
        w, h = 1000, 700
    width = min(15.5, max(5.0, w / 150 * 2.54))   # естественный размер при 150 точках на дюйм
    if width * h / w > 21.5:                         # высокая картинка: ужимаем до высоты страницы с подписью
        width = max(4.0, 21.5 * w / h)
    p = doc.add_paragraph(style="Normal")
    p.paragraph_format.alignment = CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.keep_with_next = True  # рисунок и подпись не разъезжаются по страницам
    p.add_run().add_picture(str(path), width=Cm(width))
    c = doc.add_paragraph(caption, style="Normal")
    c.paragraph_format.alignment = CENTER
    c.paragraph_format.first_line_indent = Cm(0)
    c.paragraph_format.space_after = Pt(6)


def is_result_placeholder(line):
    """Скриншот консоли ставится только туда, где ждут результат запуска, а не на место блок-схемы."""
    s = line.lower()
    if re.search(r"схем|диаграм|алгоритм|структур|график|модел|er-|uml|класс", s):
        return False
    return bool(re.search(r"скриншот|результат|вывод|работ\w* программ|запуск|консол|окн|экран|выполнен|тест|пример", s)) or len(s) < 30


LAB_HEAD_RE = re.compile(r"^(?:\*\*|__)?\s*(?:\d+[.)]\s*)?((?:Цель|Задание|Постановка задачи|Ход|Выполнение|Теоретическ|Описание|Результат|Тестирование|Вывод|Заключение|Контрольные вопросы|Ответы на контрольные|Листинг|Алгоритм|Блок-схема|Список литературы|Список использованных)[^.!?]{0,60}?)\s*:?\s*(?:\*\*|__)?$", re.I)


def build_lab_docx(lab, fmt=None, title=True, listing=True, fix=True, shots_dir=None, fig_dir=None, title_tpl=None):
    """title_tpl: титульник из принятой работы (docx одной страницей), LAB-02. Тогда документ строится поверх него."""
    smp = lab.get("sample") or {}
    if smp.get("use_format") and smp.get("format"):  # LAB-01: оформление как в образце
        fmt = {**(fmt or DEFAULT_FMT), **{k: v for k, v in smp["format"].items() if k in DEFAULT_FMT}}
    tpl_ok = bool(title and title_tpl and smp.get("use_title", True))
    doc = Document(io.BytesIO(title_tpl)) if tpl_ok else Document()
    doc._uw_title = lab.get("topic") or lab.get("title") or ""
    _setup(doc, fmt)
    doc._figs = {"map": lab.get("figures") or {}, "dir": fig_dir, "n": 0}
    doc._refmap = number_map([lab.get("report") or ""])
    shots = [s for s in (lab.get("shots") or []) if shots_dir and (shots_dir / s["file"]).exists()]
    used = {"n": 0}
    t = dict(lab.get("title_page", {}))
    t["_lab"] = True
    if title:
        lines = [(f"по лабораторной работе № {lab.get('number') or ''}".strip(), True)]
        if lab.get("discipline"):
            lines.append((f"по дисциплине «{lab['discipline']}»", False))
        if lab.get("title"):
            lines.append((f"на тему: «{lab['title']}»", False))
        if lab.get("variant"):
            lines.append((f"Вариант {lab['variant']}", False))
        if tpl_ok:
            import docx_tools
            import time as _t
            docx_tools.fill_title(doc, {"number": lab.get("number"), "title": lab.get("title"), "variant": lab.get("variant"),
                                        "discipline": lab.get("discipline"), "year": t.get("year") or _t.strftime("%Y")})
            last = doc.paragraphs[-1] if doc.paragraphs else doc.add_paragraph()
            last.add_run().add_break(WD_BREAK.PAGE)
        else:
            _title_page(doc, t, "ОТЧЁТ", lines)

    sections, cur = [], None
    for line in (lab.get("report") or "").split("\n"):
        m = re.match(r"^#{1,3}\s+(.+)$", line.strip()) or LAB_HEAD_RE.match(line.strip())
        if m:
            cur = [m.group(1).strip().strip("*"), []]
            sections.append(cur)
        elif cur is None:
            if line.strip():
                cur = ["", [line]]
                sections.append(cur)
        else:
            cur[1].append(line)

    files = lab.get("files") or []
    insert_at = len(sections)
    for i, (h, _) in enumerate(sections):
        if re.search(r"вывод|заключени|контрольн", h, re.I):
            insert_at = i
            break
    has_listing = any(re.search(r"листинг", h, re.I) for h, _ in sections)

    def heading(text):
        p = doc.add_paragraph(text, style="Heading 2")
        p.paragraph_format.alignment = LEFT

    fig = doc._figs

    def put_text(txt):
        # заглушки «[Рисунок N. ...]» заменяем скриншотами запуска по порядку
        buf = []
        for line in txt.split("\n"):
            if shots and used["n"] < len(shots) and PLACEHOLDER.match(line.strip()) and not _figure_for(doc, line) \
                    and re.match(r"^\[(Рисунок|Рис\.|Скриншот)", line.strip(), re.I) and is_result_placeholder(line):
                if buf:
                    add_text(doc, "\n".join(buf))
                    buf = []
                s = shots[used["n"]]
                used["n"] += 1
                fig["n"] += 1
                cap = re.sub(r"^\[(Рисунок|Рис\.|Скриншот)\s*\d*\.?\s*", "", line.strip()).rstrip("]").strip() or s.get("caption") or "Результат работы программы"
                _picture(doc, shots_dir / s["file"], fig_caption(fig["n"], cap))
            else:
                buf.append(line)
        if buf:
            add_text(doc, "\n".join(buf))

    for i, (h, body) in enumerate(sections):
        if listing and files and not has_listing and i == insert_at:
            heading("Листинг программы")
            _listing(doc, files)
        if h:
            heading(h)
        txt = "\n".join(body)
        if re.search(r"листинг", h, re.I) and listing and files:
            _listing(doc, files)
            continue
        put_text(fix_dashes(txt) if fix else txt)
        if re.search(r"результат", h, re.I):
            while shots and used["n"] < len(shots):  # оставшиеся скриншоты кладём в «Результаты»
                s = shots[used["n"]]
                used["n"] += 1
                fig["n"] += 1
                _picture(doc, shots_dir / s["file"], fig_caption(fig["n"], s.get("caption") or "Результат работы программы"))
    if listing and files and not has_listing and insert_at >= len(sections):
        heading("Листинг программы")
        _listing(doc, files)
    _page_numbers(doc, skip_first=title)
    return _save(doc)


# ---------- научная статья ----------
def _para(doc, text="", align=JUSTIFY, bold=False, italic=False, indent=True, size=None, space_after=0, label=None):
    p = doc.add_paragraph(style="Normal")
    f = p.paragraph_format
    f.alignment = align
    if not indent:
        f.first_line_indent = Cm(0)
    f.space_after = Pt(space_after)
    if label:
        r = p.add_run(label)
        r.bold = True
        if size:
            r.font.size = Pt(size)
    if text:
        r = p.add_run(text)
        r.bold = bold
        r.italic = italic
        if size:
            r.font.size = Pt(size)
    return p


def _parse_kv(text, keys):
    out = {}
    for k in keys:
        m = re.search(rf"^\s*{k}\s*[:.]\s*(.+?)(?=^\s*(?:{'|'.join(keys)})\s*[:.]|\Z)", text, re.M | re.S | re.I)
        if m:
            out[k.lower()] = " ".join(m.group(1).split())
    return out


def build_article_docx(p, items, fmt=None, fix=True, fig_dir=None):
    doc = Document()
    doc._uw_title = p.get("topic") or ""
    _setup(doc, fmt)
    doc._figs = {"map": p.get("figures") or {}, "dir": fig_dir, "n": 0}
    doc._refmap = number_map([p["sections"].get(it["heading"], "") for it in items])
    a = p.get("article") or {}
    secs = p["sections"]
    by_kind = {}
    for it in items:
        by_kind.setdefault(it["kind"], it)
    get = lambda k: secs.get(by_kind[k]["heading"], "").strip() if k in by_kind else ""
    kw_raw = get("keywords")
    udk = (a.get("udk") or "").strip()
    m = re.search(r"УДК\s*([\d.:()\-+/\s]+)", kw_raw)
    if not udk and m:
        udk = m.group(1).strip()
    m2 = re.search(r"Ключевые слова\s*[:.]\s*(.+)", kw_raw, re.I)
    keywords = m2.group(1).strip() if m2 else re.sub(r"УДК.*\n?", "", kw_raw).strip()
    m3 = re.search(r"^\s*Название\s*[:.]\s*(.+)$", kw_raw, re.I | re.M)
    title = (a.get("title") or "").strip() or (m3.group(1).strip().strip("«»\"").rstrip(".") if m3 else "") or p["topic"]

    if udk:
        _para(doc, f"УДК {udk}", align=LEFT, indent=False, space_after=6)
    _para(doc, title.upper(), align=CENTER, bold=True, indent=False, space_after=6)
    import fileprops
    prof_ru, prof_en = fileprops.article_authors()
    # шапка из профиля «Мои данные»: ФИО, аффилиация, email; заглушку «[ФИО авторов не указаны]» не ставим
    for line in ((a.get("authors") or "").splitlines() or prof_ru):
        if line.strip():
            _para(doc, line.strip(), align=CENTER, italic=True, indent=False)
    _para(doc, "", indent=False)
    abstract = get("abstract")
    if abstract:
        _para(doc, fix_dashes(" ".join(abstract.split())) if fix else abstract, label="Аннотация. ")
    if keywords:
        _para(doc, keywords.rstrip("."), label="Ключевые слова: ", space_after=12)

    for it in items:
        if it["kind"] in ("abstract", "keywords", "abstract_en"):
            continue
        txt = secs.get(it["heading"], "")
        head = it["title"] if it["kind"] not in ("sources",) else "Список литературы"
        if it["kind"] in ("intro", "conclusion"):
            head = head.capitalize()
        hp = _para(doc, head, align=CENTER, bold=True, indent=False, space_after=6)
        hp.paragraph_format.space_before = Pt(12)
        hp.paragraph_format.keep_with_next = True
        if txt.strip() and it["leaf"]:
            if it["kind"] == "appendix" and p.get("files") and re.search(r"листинг|код|программ", it["heading"], re.I):
                _listing(doc, p["files"])
                continue
            add_text(doc, fix_dashes(txt) if fix and it["kind"] != "sources" else txt)

    en = _parse_kv(get("abstract_en"), ["Title", "Authors", "Abstract", "Keywords"])
    if en:
        _para(doc, "", indent=False)
        if en.get("title"):
            _para(doc, en["title"].upper(), align=CENTER, bold=True, indent=False, space_after=6)
        en_auth = en.get("authors") if en.get("authors") and "[" not in en.get("authors") else "\n".join(prof_en)
        for line in (en_auth or "").splitlines():
            if line.strip():
                _para(doc, line.strip(), align=CENTER, italic=True, indent=False, space_after=6)
        if en.get("abstract"):
            _para(doc, en["abstract"], label="Abstract. ")
        if en.get("keywords"):
            _para(doc, en["keywords"].rstrip("."), label="Keywords: ")
    _page_numbers(doc, skip_first=False)
    return _save(doc)


# ---------- шаблоны ----------
def _highlight_runs(p, text):
    for part in re.split(r"(\[[^\]]+\])", text):
        if not part:
            continue
        r = p.add_run(part)
        if part.startswith("[") and part.endswith("]"):
            r.font.highlight_color = WD_COLOR_INDEX.YELLOW


def _rehighlight(p):
    """Перестраивает абзац так, чтобы куски в [скобках] были жёлтыми, а размер и жирность остались."""
    if "[" not in p.text or not p.runs:
        return
    r0 = p.runs[0]
    size, bold, txt = r0.font.size, r0.bold, p.text
    had_break = any(r._r.find(qn("w:br")) is not None for r in p.runs)  # разрыв страницы после титульника не теряем
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    for part in re.split(r"(\[[^\]]+\])", txt):
        if not part:
            continue
        r = p.add_run(part)
        r.font.size, r.bold = size, bold
        if part.startswith("["):
            r.font.highlight_color = WD_COLOR_INDEX.YELLOW
    if had_break:
        p.add_run().add_break(WD_BREAK.PAGE)


def _memo_box(doc, title):
    """Врезка с памяткой на отдельной странице. Возвращает ячейку, куда пишется текст."""
    br = doc.add_paragraph()
    br.add_run().add_break(WD_BREAK.PAGE)
    tbl = doc.add_table(rows=1, cols=1)
    tbl.style = "Table Grid"
    cell = tbl.cell(0, 0)
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), "F2F2F2")
    tcPr.append(shd)
    p = cell.paragraphs[0]
    p.paragraph_format.first_line_indent = Cm(0)
    r = p.add_run(title.upper())
    r.bold = True
    r.font.size = Pt(12)
    note = cell.add_paragraph()
    note.paragraph_format.first_line_indent = Cm(0)
    rn = note.add_run("Это подсказка для тебя. Удали этот блок перед сдачей работы.")
    rn.italic = True
    rn.font.size = Pt(11)
    rn.font.highlight_color = WD_COLOR_INDEX.YELLOW
    return cell


def build_template_docx(kind, name, text, t, fmt=None):
    doc = Document()
    _setup(doc, fmt)
    t = dict(t or {})
    if kind not in ("article",):
        t.setdefault("student", "")
        t["student"] = t.get("student") or "[Фамилия И.О.]"
        t["group"] = t.get("group") or "[группа]"
        t["supervisor"] = "[должность, Фамилия И.О.]"
        t["university"] = t.get("university") or "[Министерство науки и высшего образования РФ]\n[Полное название вуза]"
        t["department"] = t.get("department") or "[название кафедры]"
        t["city"] = t.get("city") or "[Город]"
        heading = {"lab": "ОТЧЁТ", "practice": "ОТЧЁТ"}.get(kind, name.upper())
        lines = []
        if kind == "lab":
            lines.append(("по лабораторной работе № [N]", True))
        if kind == "practice":
            lines.append(("о прохождении [вид практики] практики", True))
        lines += [("по дисциплине «[Название дисциплины]»", False), ("на тему: «[Тема работы]»", True)]
        _title_page(doc, t, heading, lines)
        # подсказки в [скобках] на титульнике подсвечиваем так же, как в тексте: их легко пропустить
        sec = doc.sections[0]
        for p in list(doc.paragraphs) + list(sec.first_page_footer.paragraphs):
            _rehighlight(p)
    if kind == "title":
        _page_numbers(doc, skip_first=True)
        return _save(doc)
    memo = None  # «Памятка по оформлению»: серая врезка, не глава и не пункт содержания
    for line in text.split("\n"):
        s = line.strip()
        if not s:
            continue
        m = re.match(r"^(#{1,3})\s+(.+)$", s)
        if m and re.search(r"памятк", m.group(2), re.I):
            memo = _memo_box(doc, m.group(2).strip("* "))
            continue
        if memo is not None:
            s = s.replace("**", "")
            mp = memo.add_paragraph()
            mp.paragraph_format.first_line_indent = Cm(0)
            mp.paragraph_format.line_spacing = 1.0
            mp.paragraph_format.space_after = Pt(3)
            if m:
                r = mp.add_run(m.group(2).strip("* "))
                r.bold = True
                r.font.size = Pt(12)
            else:
                r = mp.add_run(("• " if re.match(r"^[-*•]\s+", s) else "") + re.sub(r"^[-*•]\s+", "", s))
                r.font.size = Pt(12)
            continue
        if m:
            lvl = len(m.group(1))
            st = "Heading 1" if lvl <= 2 else "Heading 2"
            hp = doc.add_paragraph(style=st)
            hp.paragraph_format.page_break_before = False
            hp.paragraph_format.space_before = Pt(12)
            _highlight_runs(hp, m.group(2).strip("*"))
            continue
        s = s.replace("**", "")
        if re.match(r"^[-*•]\s+", s):
            p = doc.add_paragraph(style="List Bullet")
            _highlight_runs(p, re.sub(r"^[-*•]\s+", "", s))
        else:
            p = doc.add_paragraph(style="Normal")
            _highlight_runs(p, s)
    _page_numbers(doc, skip_first=kind != "article")
    return _save(doc)


def fix_toc_pages(docx_path, pdf_path):
    """Номера страниц в содержании по готовому PDF. Возвращает True, если что-то поменялось и docx перезаписан."""
    import pypdf
    from docx import Document as _D
    pages = [(pg.extract_text() or "") for pg in pypdf.PdfReader(str(pdf_path)).pages]
    norm = lambda s: re.sub(r"\s+", " ", s).strip().lower()  # noqa: E731
    d = _D(str(docx_path))
    toc = [p for p in d.paragraphs if (p.style.name or "").startswith("toc ")]
    if not toc:
        return False
    toc_page = next((i for i, t in enumerate(pages) if "СОДЕРЖАНИЕ" in t), 0)
    changed, cur = False, toc_page + 1
    for par in toc:
        title = par.text.split("\t")[0].strip()
        num_run = next((r for r in reversed(par.runs) if r._r.get(qn("w:rsidR")) == "00TOC000"), None)
        if not title or num_run is None:
            continue
        key = norm(title)[:40]
        found = next((i for i in range(cur, len(pages)) if any(norm(ln).startswith(key) for ln in pages[i].split("\n"))), None)
        if found is None:
            continue
        cur = found
        if num_run.text != str(found + 1):
            num_run.text = str(found + 1)
            changed = True
    if changed:
        d.save(str(docx_path))
    return changed
