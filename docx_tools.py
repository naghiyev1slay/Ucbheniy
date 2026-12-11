"""Импорт готовой работы из Word и проверка оформления."""
import io
import re

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

STRUCT = re.compile(r"^(ВВЕДЕНИЕ|ЗАКЛЮЧЕНИЕ|СОДЕРЖАНИЕ|ОГЛАВЛЕНИЕ|СПИСОК\s+(ИСПОЛЬЗОВАННЫХ\s+|ИСПОЛЬЗУЕМЫХ\s+|ИСПОЛЬЗОВАННОЙ\s+|ИСПОЛЬЗУЕМОЙ\s+)?(ИСТОЧНИКОВ|ЛИТЕРАТУРЫ)|"
                    r"БИБЛИОГРАФИЧЕСКИЙ СПИСОК|ПРИЛОЖЕНИЕ\b.*|РЕФЕРАТ|АННОТАЦИЯ|ОБОЗНАЧЕНИЯ И СОКРАЩЕНИЯ|ТЕРМИНЫ И ОПРЕДЕЛЕНИЯ)[.:]?$", re.I)
NUM_HEAD = re.compile(r"^(\d{1,2}(?:\.\d{1,2}){0,3})(\.?)\s+([А-ЯЁA-Z][^\n]{2,140})$")
MONO = ("courier", "consolas", "mono", "lucida console", "cascadia", "menlo")


def _pstyle(p):
    """Стиль абзаца с кэшем на документ: python-docx на каждый p.style перебирает все стили, на большой работе это секунды."""
    cache = p.part.__dict__.setdefault("_uw_style_cache", {})
    sid = p._p.style
    if sid not in cache:
        cache[sid] = p.style
    return cache[sid]


def _style_name(p):
    st = _pstyle(p)
    return (st.name or "").lower() if st is not None else ""


def _is_toc_line(p):
    name = _style_name(p)
    if name.startswith(("toc", "оглавление", "содержание")) or re.match(r"^(toc|оглавление)\s*\d", name):
        return True
    t = p.text
    if "\t" in t and re.search(r"\t\s*\d{1,3}\s*$", t):
        return True
    if re.search(r"\.{4,}\s*\d{1,3}\s*$", t):
        return True
    return bool(p._p.xpath(".//w:hyperlink[starts-with(@w:anchor,'_Toc')]"))


def _is_mono(p):
    name = _style_name(p)
    if re.search(r"код|code|листинг|source", name):
        return True
    fonts = [(r.font.name or "").lower() for r in p.runs if r.text.strip()]
    if not fonts and _pstyle(p) is not None and _pstyle(p).font is not None:
        fonts = [(_pstyle(p).font.name or "").lower()]
    return bool(fonts) and all(any(m in f for m in MONO) for f in fonts if f) and any(fonts)


def _is_heading(p):
    name = _style_name(p)
    t = p.text.strip()
    if not t or _is_toc_line(p):
        return None
    m = re.search(r"(heading|заголовок)\s*(\d)", name)
    if m:
        return int(m.group(2))
    if STRUCT.match(t) and len(t) < 90:
        return 1
    mm = NUM_HEAD.match(t)
    if mm and not t.endswith((".", ";", ",", ":")) and len(t) < 150 and int(mm.group(1).split(".")[0]) <= 30:
        bold = all((r.bold or (_pstyle(p) and _pstyle(p).font and _pstyle(p).font.bold)) for r in p.runs if r.text.strip())
        dotted = "." in mm.group(1) or mm.group(2) == "."
        # «2024 год стал переломным» не заголовок: номер больше 30 или нет ни жирного, ни точки в номере
        if bold or (dotted and len(t.split()) <= 12):
            return mm.group(1).count(".") + 1
    return None


def _omml_text(el):
    return "".join(x.text or "" for x in el.iter("{http://schemas.openxmlformats.org/officeDocument/2006/math}t"))


def import_docx(data: bytes, filename=""):
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    d = Document(io.BytesIO(data))
    plan, sections, cur, title_text = [], {}, None, []
    code_buf = []
    fig_n = {"n": 0}
    children = list(d.element.body.iterchildren())

    def flush_code():
        if code_buf and cur and cur != "__toc__":
            sections[cur].append("```\n" + "\n".join(code_buf) + "\n```")
        code_buf.clear()

    skip_next_caption = False
    for idx, child in enumerate(children):
        tag = child.tag.split("}")[-1]
        if tag == "p":
            p = Paragraph(child, d)
            t = p.text.strip()
            if cur not in (None, "__toc__") and _is_mono(p) and not _is_heading(p):
                code_buf.append(p.text.rstrip())  # код сохраняем блоком, с отступами
                continue
            flush_code()
            if _is_toc_line(p):
                continue
            lvl = _is_heading(p)
            if lvl:
                if re.match(r"^(СОДЕРЖАНИЕ|ОГЛАВЛЕНИЕ)[.:]?$", t, re.I):
                    cur = "__toc__"
                    continue
                t = t.rstrip(".:")
                heading = t if NUM_HEAD.match(t) else t.upper() if STRUCT.match(t) else t
                plan.append(heading)
                cur = heading
                sections.setdefault(cur, [])
                continue
            if cur is None:
                if t:
                    title_text.append(t)
                continue
            if cur == "__toc__":
                continue
            has_pic = bool(child.xpath(".//w:drawing|.//w:pict"))
            maths = child.xpath(".//m:oMath")
            if has_pic:  # картинка становится заглушкой с подписью, а не пропадает
                fig_n["n"] += 1
                nxt = Paragraph(children[idx + 1], d).text.strip() if idx + 1 < len(children) and children[idx + 1].tag.endswith("}p") else ""
                cap = re.sub(r"^(Рисунок|Рис\.)\s*\d+\s*[.:–—-]?\s*", "", nxt) if re.match(r"^(Рисунок|Рис\.)\s*\d", nxt) else "картинка из исходного файла"
                skip_next_caption = bool(re.match(r"^(Рисунок|Рис\.)\s*\d", nxt))
                sections[cur].append(f"[Рисунок {fig_n['n']}. {cap}]")
                if t:
                    sections[cur].append(t)
                continue
            if skip_next_caption and re.match(r"^(Рисунок|Рис\.)\s*\d", t):
                skip_next_caption = False
                continue
            skip_next_caption = False
            if maths and not t:
                sections[cur].append(" ".join(_omml_text(m) for m in maths))
                continue
            if t:
                if (p._p.pPr is not None and p._p.pPr.numPr is not None) or re.search(r"list|спис", _style_name(p)):
                    t = "- " + t  # автонумерация Word сама по себе в текст не попадает
                sections[cur].append(t)
        elif tag == "tbl" and cur and cur != "__toc__":
            flush_code()
            tb = Table(child, d)
            rows = []
            for row in tb.rows:
                cells = []
                for c in row.cells:
                    v = " ".join(c.text.split())
                    if not cells or cells[-1] != v:
                        cells.append(v)
                rows.append("| " + " | ".join(cells) + " |")
            if rows:
                sections[cur].append("\n".join(rows))  # вся таблица одним блоком, а не по строке
    flush_code()
    topic = ""
    joined = "\n".join(title_text)
    m = re.search(r"на\s+тему[:\s]*[«\"]?(.+?)[»\"]?(\n|$)", joined, re.I)
    if m:
        topic = m.group(1).strip(" «»\"")
    work_type = "Курсовая работа"
    for wt in ("Курсовой проект", "Курсовая работа", "Реферат", "Доклад", "Отчёт по практике", "Отчет по практике",
               "Выпускная квалификационная работа", "Эссе"):
        if wt.lower() in joined.lower():
            work_type = wt.replace("Отчет", "Отчёт")
            break
    if not topic:
        topic = re.sub(r"\.docx$", "", filename, flags=re.I)
    return {"topic": topic, "work_type": work_type, "plan": "\n".join(plan),
            "sections": {k: "\n\n".join(v) for k, v in sections.items() if k in plan}}


# ---------- проверка оформления ----------
def _eff(p, attr):
    """Эффективное значение свойства шрифта: run -> стиль абзаца -> базовые стили."""
    for r in p.runs:
        v = getattr(r.font, attr)
        if v is not None and r.text.strip():
            return v
    st = _pstyle(p)
    while st is not None:
        v = getattr(st.font, attr, None)
        if v is not None:
            return v
        st = st.base_style
    return None


def _pf(p, attr):
    v = getattr(p.paragraph_format, attr)
    st = _pstyle(p)
    while v is None and st is not None:
        v = getattr(st.paragraph_format, attr, None)
        st = st.base_style
    return v


def _is_body(p):
    t = p.text.strip()
    if not t or len(t) < 40:
        return False
    name = (_pstyle(p).name or "").lower() if _pstyle(p) is not None else ""
    if re.search(r"heading|заголов|title|caption|toc|оглав|list|спис|код|code", name):
        return False
    if re.match(r"^(Рисунок|Рис\.|Таблица|Листинг)\s*\d", t):
        return False
    if p.alignment == WD_ALIGN_PARAGRAPH.CENTER:
        return False
    if _is_mono(p) or _is_toc_line(p):
        return False
    return True


def _first_page_end(d):
    """Индекс абзаца, где кончается титульный лист (первый разрыв страницы)."""
    for i, p in enumerate(d.paragraphs[:80]):
        if p._p.xpath(".//w:br[@w:type='page']") or (p.paragraph_format.page_break_before and i > 0):
            return i
        if _is_heading(p) and i > 3:
            return i - 1
    return -1


def check_docx(data: bytes, fmt: dict, fix=False):
    d = Document(io.BytesIO(data))
    issues = {}

    def add(code, title, example=None, sev="warn"):
        it = issues.setdefault(code, {"code": code, "title": title, "count": 0, "examples": [], "sev": sev})
        it["count"] += 1
        if example and len(it["examples"]) < 4:
            it["examples"].append(example[:140])

    want = {k: float(fmt[k]) for k in ("left", "right", "top", "bottom", "size", "spacing", "indent")}
    font = fmt.get("font", "Times New Roman")
    for i, s in enumerate(d.sections):
        for side in ("left", "right", "top", "bottom"):
            v = getattr(s, f"{side}_margin")
            if v is not None and abs(v.mm - want[side]) > 1.2:
                add(f"margin_{side}", f"Поле {dict(left='левое', right='правое', top='верхнее', bottom='нижнее')[side]}: "
                                      f"{v.mm:.0f} мм вместо {want[side]:.0f}", sev="err")
                if fix:
                    setattr(s, f"{side}_margin", Cm(want[side] / 10))
    has_page = any("PAGE" in (el.text or "") for s in d.sections for el in s.footer._element.iter(qn("w:instrText"))) or \
        any("PAGE" in (el.get(qn("w:instr")) or "") for s in d.sections for el in s.footer._element.iter(qn("w:fldSimple")))
    if not has_page:
        add("pages", "Нет нумерации страниц в нижнем колонтитуле", sev="err")
        if fix:
            p = d.sections[0].footer.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for t, txt in (("begin", None), (None, "PAGE"), ("separate", None), (None, None), ("end", None)):
                r = p.add_run()
                if t:
                    fc = OxmlElement("w:fldChar")
                    fc.set(qn("w:fldCharType"), t)
                    r._r.append(fc)
                elif txt:
                    it = OxmlElement("w:instrText")
                    it.set(qn("xml:space"), "preserve")
                    it.text = txt
                    r._r.append(it)
                else:
                    r.text = "1"

    empty_run = 0
    fig_nums, tab_nums = [], []
    in_biblio = False
    first_break = _first_page_end(d)
    for pi, p in enumerate(d.paragraphs):
        t = p.text
        if re.match(r"^\s*\[(Рисунок|Рис\.|Скриншот|Схема|Таблица|Формула)[^\]]*\]\s*$", t):
            add("placeholder", "Незаполненная заглушка: вставь картинку или удали строку", t.strip(), sev="err")
        if "нажмите «Да», чтобы обновить содержание" in t or "Откройте файл в Word" in t:
            add("toc_empty", "Содержание не обновлено: открой файл в Word, нажми «Да» или F9 на содержании", sev="err")
        mcap = re.match(r"^(Рисунок|Таблица)\s+\d+(\.\d+)?\s*([,.:])\s+\S", t.strip())
        if mcap:
            add("caption", "Подпись не по ГОСТ 7.32: нужно «Рисунок 1 – Название» через тире", t.strip(), sev="err")
        if STRUCT.match(t.strip()) and re.search(r"ЛИТЕРАТУР|ИСТОЧНИК|СОКРАЩ|ОБОЗНАЧ", t.upper()):
            in_biblio = True
        elif _is_heading(p):
            in_biblio = False
        if not t.strip():
            empty_run += 1
            if empty_run == 2:
                add("empty", "Несколько пустых строк подряд (отступы лучше делать интервалами)")
            continue
        empty_run = 0
        m = re.match(r"^(Рисунок|Рис\.)\s*(\d+)", t.strip())
        if m:
            fig_nums.append(int(m.group(2)))
        m = re.match(r"^Таблица\s*(\d+)", t.strip())
        if m:
            tab_nums.append(int(m.group(1)))
        if "  " in t.strip() and not _is_mono(p):
            add("spaces", "Двойные пробелы", t.strip())
            if fix:
                for k, r in enumerate(p.runs):
                    lead = re.match(r"^\s*", r.text).group(0) if k == 0 else ""  # отступ в начале строки не трогаем
                    body = r.text[len(lead):]
                    while "  " in body:
                        body = body.replace("  ", " ")
                    r.text = lead + body
        if re.search(r"\s—\s", t) and not in_biblio and not _is_mono(p):
            add("dash", "Длинные тире «—» в тексте (в списке литературы по ГОСТ ставится «–», это не ошибка)", t.strip(), sev="info")
        if _is_heading(p) and t.strip().endswith(".") and not re.match(r"^\d+\.$", t.strip()):
            add("head_dot", "Точка в конце заголовка (по ГОСТ не ставится)", t.strip())
            if fix:
                for r in reversed(p.runs):
                    if r.text.strip():
                        r.text = r.text.rstrip().rstrip(".")
                        break
        if not _is_body(p):
            continue
        name = _eff(p, "name")
        size = _eff(p, "size")
        if name and name != font:
            add("font", f"Шрифт не {font}", f"{name}: {t.strip()}", sev="err")
        if size and abs(size.pt - want["size"]) > 0.4:
            add("size", f"Кегль не {want['size']:g}", f"{size.pt:g} пт: {t.strip()}", sev="err")
        ls = _pf(p, "line_spacing")
        if isinstance(ls, float) and abs(ls - want["spacing"]) > 0.05:
            add("spacing", f"Межстрочный интервал не {want['spacing']:g}", f"{ls:g}: {t.strip()}")
        fi = _pf(p, "first_line_indent")
        if fi is None or abs(fi.cm - want["indent"]) > 0.1:
            add("indent", f"Абзацный отступ не {want['indent']:g} см", t.strip())
        al = _pf(p, "alignment")
        if al not in (WD_ALIGN_PARAGRAPH.JUSTIFY, None) or al is None:
            add("align", "Текст не выровнен по ширине", t.strip(), sev="info")
        if fix:
            pf = p.paragraph_format
            pf.line_spacing = want["spacing"]
            pf.first_line_indent = Cm(want["indent"])
            pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            for r in p.runs:
                r.font.name = font
                r.font.size = Pt(want["size"])
                rpr = r._r.get_or_add_rPr()
                rf = rpr.find(qn("w:rFonts"))
                if rf is None:
                    rf = OxmlElement("w:rFonts")
                    rpr.insert(0, rf)
                for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
                    rf.set(qn(a), font)
    for nums, name in ((fig_nums, "рисунков"), (tab_nums, "таблиц")):
        if nums and nums != list(range(1, len(nums) + 1)) and not all(n == nums[0] for n in nums):
            add(f"num_{name}", f"Нумерация {name} идёт не по порядку: {', '.join(map(str, nums[:12]))}")
    if fix and empty_run >= 0:
        prev_empty = False
        for pi, p in enumerate(list(d.paragraphs)):
            if pi <= first_break:  # титульный лист выставлен пустыми строками, его не трогаем
                continue
            if _is_mono(p):
                prev_empty = False
                continue
            if not p.text.strip() and not p._p.xpath(".//w:drawing|.//w:br[@w:type='page']"):
                if prev_empty:
                    p._p.getparent().remove(p._p)
                prev_empty = True
            else:
                prev_empty = False
    order = {"err": 0, "warn": 1, "info": 2}
    res = sorted(issues.values(), key=lambda x: (order[x["sev"]], -x["count"]))
    out = None
    if fix:
        bio = io.BytesIO()
        d.save(bio)
        out = bio.getvalue()
    stats = {"paragraphs": len(d.paragraphs), "tables": len(d.tables), "sections": len(d.sections),
             "body_checked": sum(1 for p in d.paragraphs if _is_body(p))}
    return res, stats, out


# ---------- оформление по образцу ----------
def format_from_sample(data: bytes):
    """Берёт оформление из принятой работы: шрифт, кегль, интервал, отступ, поля, маркеры списков, подписи рисунков.
    По каждому параметру берётся самое частое значение среди абзацев основного текста."""
    from collections import Counter
    d = Document(io.BytesIO(data))
    start = _first_page_end(d) + 1
    fonts, sizes, spacing, indent, bullets, caps = Counter(), Counter(), Counter(), Counter(), Counter(), Counter()
    for p in d.paragraphs[start:]:
        t = p.text.strip()
        m = re.match(r"^(Рисунок|Рис\.)\s*\d+\s*([.–—-])", t)
        if m:
            caps[f"{m.group(1)} N {m.group(2)}"] += 1
        if re.match(r"^\s*[–—-]\s+\S", p.text):
            bullets["dash"] += 1
        elif re.match(r"^\s*[•●▪]\s+\S", p.text):
            bullets["dot"] += 1
        elif re.match(r"^\s*[а-я]\)\s+\S", p.text):
            bullets["letter"] += 1
        if not _is_body(p):
            continue
        w = len(t)
        f = _eff(p, "name")
        if f:
            fonts[f] += w
        s = _eff(p, "size")
        if s:
            sizes[round(s.pt * 2) / 2] += w
        ls = _pf(p, "line_spacing")
        if isinstance(ls, float):
            spacing[round(ls, 2)] += w
        elif ls is not None and hasattr(ls, "pt"):  # точный интервал в пунктах: переводим в множитель от кегля
            base = (s.pt if s else 14) * 1.15
            spacing[round(ls.pt / base * 4) / 4] += w
        fi = _pf(p, "first_line_indent")
        if fi is not None:
            indent[round(fi.cm, 2)] += w
    sec = d.sections[-1] if len(d.sections) > 1 else d.sections[0]
    out = {}
    if fonts:
        out["font"] = fonts.most_common(1)[0][0]
    if sizes:
        out["size"] = sizes.most_common(1)[0][0]
    if spacing:
        out["spacing"] = spacing.most_common(1)[0][0]
    if indent:
        out["indent"] = indent.most_common(1)[0][0]
    for k, v in (("left", sec.left_margin), ("right", sec.right_margin), ("top", sec.top_margin), ("bottom", sec.bottom_margin)):
        if v is not None:
            out[k] = round(v.mm)
    if bullets:
        out["bullets"] = bullets.most_common(1)[0][0]
    notes = []
    if caps:
        notes.append(f"Подписи рисунков в образце: «{caps.most_common(1)[0][0]} Название»")
    if not fonts and not sizes:
        notes.append("Не нашлось абзацев основного текста: возможно, это скан или файл почти пустой")
    return {"format": out, "notes": notes, "paragraphs": sum(sizes.values())}


# ---------- LAB-01, LAB-02: принятая лаба как образец ----------
def sample_structure(data: bytes):
    """Заголовки разделов из образца (без титульника): «Цель работы», «Ход работы», «Вывод». Содержание не берётся."""
    d = Document(io.BytesIO(data))
    start = _first_page_end(d) + 1
    out = []
    for p in d.paragraphs[start:]:
        t = re.sub(r"\s+", " ", p.text).strip().rstrip(":.")
        if not t or len(t) > 70:
            continue
        bold = p.runs and all((r.bold or (r.style and r.style.font.bold)) for r in p.runs if r.text.strip())
        if _is_heading(p) or (bold and len(t) < 50 and not re.match(r"^(Рисунок|Рис\.|Таблица|Листинг)\b", t)):
            if t not in out:
                out.append(t)
    return out[:20]


def title_template(data: bytes):
    """Титульный лист образца отдельным docx (всё до первого разрыва страницы) и его строки для показа.
    Возвращает (bytes или None, [строки])."""
    d = Document(io.BytesIO(data))
    end = _first_page_end(d)
    if end < 0:
        return None, []
    body = d.element.body
    paras = d.paragraphs
    keep_last = paras[end]._p
    lines = [p.text.strip() for p in paras[: end + 1] if p.text.strip()]
    started_drop = False
    for el in list(body.iterchildren()):
        if el.tag.endswith("}sectPr"):
            continue
        if started_drop:
            body.remove(el)
        elif el is keep_last:
            started_drop = True
    # разрыв страницы в конце титульника убираем: его поставит сборка отчёта
    for br in keep_last.xpath(".//w:br[@w:type='page']"):
        br.getparent().remove(br)
    out = io.BytesIO()
    d.save(out)
    return out.getvalue(), lines


def fill_title(doc, values):
    """Подстановка данных новой лабы в титульник из образца: номер работы, тема, вариант, год, студент, группа.
    Меняются только абзацы, где нашлось старое значение; оформление абзаца сохраняется."""
    rules = []
    if values.get("number"):
        rules.append((r"(лабораторн\w*\s+работ\w*\s*№\s*)\d+[\w.-]*", r"\g<1>" + str(values["number"])))
        rules.append((r"(^|\s)(№\s*)\d+(\s*$)", r"\g<1>\g<2>" + str(values["number"]) + r"\g<3>"))
    if values.get("title"):
        rules.append((r"(тем[аеуы]\s*:?\s*)[«\"][^»\"]{2,200}[»\"]", r"\g<1>«" + values["title"].replace("\\", "") + "»"))
    if values.get("variant"):
        rules.append((r"(Вариант\s*№?\s*)\d+", r"\g<1>" + str(values["variant"])))
    if values.get("year"):
        rules.append((r"\b20\d\d\b(?=\s*(г\.?)?\s*$)", str(values["year"])))
    if values.get("discipline"):
        rules.append((r"(дисциплин\w*\s*:?\s*)[«\"][^»\"]{2,200}[»\"]", r"\g<1>«" + values["discipline"] + "»"))
    if values.get("group"):
        rules.append((r"(групп\w*\s*№?\s*)[0-9A-Za-zА-Яа-яЁё][\wА-Яа-яЁё/-]{1,20}", r"\g<1>" + values["group"]))
    if values.get("work_type"):
        rules.append((r"^\s*(КУРСОВ\w+ (?:ПРОЕКТ|РАБОТА)|РЕФЕРАТ|ОТЧЁТ|ОТЧЕТ|ВЫПУСКНАЯ КВАЛИФИКАЦИОННАЯ РАБОТА)\s*$", values["work_type"].upper()))
    if values.get("city"):
        rules.append((r"^(\s*)[А-ЯЁ][а-яё]+(?:-[А-Яа-яЁё]+)*(,?\s*20\d\d)", r"\g<1>" + values["city"] + r"\g<2>"))
    name_rx = r"[А-ЯЁ][а-яё]+(?:-[А-ЯЁ][а-яё]+)?\s+[А-ЯЁ]\.\s?[А-ЯЁ]\."
    changed, role = 0, ""
    for p in doc.paragraphs:
        t = p.text
        new = t
        for rx, rep in rules:
            new = re.sub(rx, rep, new, flags=re.I | re.M)
        # ФИО меняются по роли строки: после «Выполнил» студент, после «Руководитель» или «Проверил» руководитель
        if re.search(r"выполнил|студент|обучающ", t, re.I):
            role = "student"
        elif re.search(r"руководител|проверил|преподавател|принял", t, re.I):
            role = "supervisor"
        who = values.get(role) if role else ""
        if who and re.search(name_rx, new):
            new = re.sub(name_rx, who.replace("\\", ""), new, count=1)
            role = ""
        if new != t and p.runs:
            p.runs[0].text = new
            for r in p.runs[1:]:
                r.text = ""
            changed += 1
    return changed
