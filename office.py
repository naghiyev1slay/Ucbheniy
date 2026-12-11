"""Офисные лабораторные: настоящая книга Excel с формулами и диаграммами и документ Word с нужным оформлением.
Модель отвечает описанием по JSON-схеме, файл собирается здесь (openpyxl и python-docx)."""
import io
import json
import re


def _o(props, req=()):
    return {"type": "object", "properties": props, "required": list(req), "additionalProperties": False}


def _a(item):
    return {"type": "array", "items": item}


S = {"type": "string"}
N = {"type": "number"}
B = {"type": "boolean"}

XLSX_SCHEMA = _o({
    "sheets": _a(_o({
        "name": S,
        "cells": _a(_o({"ref": S, "value": S, "bold": B, "fill": S, "number_format": S, "align": S, "wrap": B}, ["ref", "value"])),
        "col_widths": _a(_o({"col": S, "width": N}, ["col", "width"])),
        "merges": _a(S),
        "borders": _a(S),
        "charts": _a(_o({"type": {"type": "string", "enum": ["bar", "col", "line", "pie", "scatter"]}, "title": S, "data": S, "categories": S,
                         "anchor": S, "x_title": S, "y_title": S, "titles_from_data": B}, ["type", "data", "anchor"])),
        "freeze": S,
    }, ["name", "cells"])),
    "notes": S,
}, ["sheets"])

DOCX_SCHEMA = _o({
    "page": _o({"orientation": {"type": "string", "enum": ["portrait", "landscape"]}, "left": N, "right": N, "top": N, "bottom": N, "columns": N}),
    "header": S, "footer": S, "page_numbers": B,
    "blocks": _a(_o({
        "type": {"type": "string", "enum": ["heading", "paragraph", "bullets", "numbers", "table", "pagebreak", "toc", "image_placeholder"]},
        "text": S, "level": N, "items": _a(S), "rows": _a(_a(S)), "header_row": B,
        "font": S, "size": N, "bold": B, "italic": B, "underline": B, "color": S, "highlight": S,
        "align": {"type": "string", "enum": ["left", "center", "right", "justify"]}, "spacing": N, "indent": N, "space_after": N,
    }, ["type"])),
    "notes": S,
}, ["blocks"])


# ---------- Excel ----------
def build_xlsx(spec):
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, LineChart, PieChart, Reference, ScatterChart, Series
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import range_boundaries
    wb = Workbook()
    wb.remove(wb.active)
    thin = Side(style="thin", color="000000")
    for sh in spec.get("sheets") or []:
        ws = wb.create_sheet(re.sub(r"[\[\]:*?/\\]", "", sh.get("name") or "Лист1")[:31] or "Лист1")
        for c in sh.get("cells") or []:
            ref, v = c["ref"].upper().strip(), c.get("value", "")
            if not re.fullmatch(r"[A-Z]{1,3}\d{1,6}", ref):
                continue
            cell = ws[ref]
            if isinstance(v, str) and v.startswith("="):
                cell.value = v  # настоящая формула: Excel посчитает её при открытии
            else:
                t = str(v).strip()
                num = t.replace("\u00a0", "").replace(" ", "").replace(",", ".")
                if re.fullmatch(r"-?\d+", num) and not (len(num.lstrip("-")) > 1 and num.lstrip("-").startswith("0")):
                    cell.value = int(num)  # число, а не текст: иначе формулы его не посчитают
                elif re.fullmatch(r"-?\d+\.\d+", num):
                    cell.value = float(num)
                else:
                    cell.value = t
            if c.get("bold"):
                cell.font = Font(bold=True)
            if c.get("fill") and re.fullmatch(r"#?[0-9A-Fa-f]{6}", c["fill"]):
                cell.fill = PatternFill("solid", fgColor=c["fill"].lstrip("#").upper())
            if c.get("number_format"):
                cell.number_format = c["number_format"]
            if c.get("align") or c.get("wrap"):
                cell.alignment = Alignment(horizontal=c.get("align") or None, wrap_text=bool(c.get("wrap")), vertical="center")
        for w in sh.get("col_widths") or []:
            if re.fullmatch(r"[A-Za-z]{1,3}", w["col"]):
                ws.column_dimensions[w["col"].upper()].width = max(3, min(80, w["width"]))
        for m in sh.get("merges") or []:
            try:
                ws.merge_cells(m)
            except ValueError:
                pass
        for rng in sh.get("borders") or []:
            try:
                c1, r1, c2, r2 = range_boundaries(rng)
            except ValueError:
                continue
            for row in ws.iter_rows(min_row=r1, max_row=r2, min_col=c1, max_col=c2):
                for cell in row:
                    cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)
        if sh.get("freeze"):
            try:
                ws.freeze_panes = sh["freeze"]
            except Exception:  # noqa: BLE001
                pass
        for ch in sh.get("charts") or []:
            try:
                c1, r1, c2, r2 = range_boundaries(ch["data"])
            except ValueError:
                continue
            kind = ch["type"]
            chart = {"bar": BarChart, "col": BarChart, "line": LineChart, "pie": PieChart, "scatter": ScatterChart}[kind]()
            if kind == "bar":
                chart.type = "bar"
            elif kind == "col":
                chart.type = "col"
            data = Reference(ws, min_col=c1, min_row=r1, max_col=c2, max_row=r2)
            cats = None
            if ch.get("categories"):
                try:
                    a1, b1, a2, b2 = range_boundaries(ch["categories"])
                    cats = Reference(ws, min_col=a1, min_row=b1, max_col=a2, max_row=b2)
                except ValueError:
                    cats = None
            if kind == "scatter" and cats is not None:
                for col in range(c1, c2 + 1):
                    ys = Reference(ws, min_col=col, min_row=r1, max_row=r2)
                    chart.series.append(Series(ys, cats, title_from_data=bool(ch.get("titles_from_data"))))
            else:
                chart.add_data(data, titles_from_data=bool(ch.get("titles_from_data")))
                if cats is not None:
                    chart.set_categories(cats)
            chart.title = ch.get("title") or None
            if kind != "pie":
                chart.x_axis.title = ch.get("x_title") or None
                chart.y_axis.title = ch.get("y_title") or None
            chart.width, chart.height = 16, 8
            ws.add_chart(chart, ch.get("anchor") or "H2")
    if not wb.sheetnames:
        wb.create_sheet("Лист1")
    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue()


def sheet_png(spec, formulas=True, max_rows=30, max_cols=10):
    """Картинка листа для отчёта: сетка с заголовками A, B, C и номерами строк, в ячейках формулы (режим «Показать формулы»)."""
    from PIL import Image, ImageDraw, ImageFont
    sh = (spec.get("sheets") or [{}])[0]
    cells = {}
    for c in sh.get("cells") or []:
        m = re.fullmatch(r"([A-Z]{1,3})(\d{1,6})", c["ref"].upper().strip())
        if m:
            col = 0
            for ch in m.group(1):
                col = col * 26 + ord(ch) - 64
            cells[(int(m.group(2)), col)] = (str(c.get("value", "")), c.get("bold"), c.get("fill"))
    if not cells:
        cells[(1, 1)] = ("(пусто)", False, None)
    rows = min(max_rows, max(r for r, _ in cells))
    cols = min(max_cols, max(c for _, c in cells))
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/calibri.ttf", 15)
        bold = ImageFont.truetype("C:/Windows/Fonts/calibrib.ttf", 15)
    except OSError:
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
            bold = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 13)
        except OSError:
            font = bold = ImageFont.load_default()
    widths = []
    for c in range(1, cols + 1):
        w = max([font.getlength(cells.get((r, c), ("",))[0][:40]) for r in range(1, rows + 1)] + [60])
        widths.append(int(min(320, w + 16)))
    rh, hw = 24, 40
    W, H = hw + sum(widths) + 1, rh * (rows + 1) + 1
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, rh], fill=(240, 240, 240))
    d.rectangle([0, 0, hw, H], fill=(240, 240, 240))
    x = hw
    for i, w in enumerate(widths):
        name = ""
        n = i + 1
        while n:
            n, r = divmod(n - 1, 26)
            name = chr(65 + r) + name
        d.text((x + w / 2 - font.getlength(name) / 2, 4), name, fill=(60, 60, 60), font=font)
        x += w
    for r in range(1, rows + 1):
        y = r * rh
        d.text((hw / 2 - font.getlength(str(r)) / 2, y + 4), str(r), fill=(60, 60, 60), font=font)
        x = hw
        for c, w in enumerate(widths, start=1):
            v, b, fill = cells.get((r, c), ("", False, None))
            if fill and re.fullmatch(r"#?[0-9A-Fa-f]{6}", fill):
                d.rectangle([x, y, x + w, y + rh], fill="#" + fill.lstrip("#"))
            shown = v if formulas or not v.startswith("=") else ""
            t = shown[:int(w / 6.5)]
            num = re.fullmatch(r"-?\d+([.,]\d+)?", t.strip() or "x")
            tx = x + w - 6 - font.getlength(t) if num else x + 5
            d.text((tx, y + 4), t, fill="black", font=bold if b else font)
            x += w
    for r in range(rows + 2):
        d.line([0, r * rh, W, r * rh], fill=(210, 210, 210))
    x = 0
    for w in [hw] + widths:
        d.line([x, 0, x, H], fill=(210, 210, 210))
        x += w
    d.line([W - 1, 0, W - 1, H], fill=(210, 210, 210))
    bio = io.BytesIO()
    img.save(bio, "PNG")
    return bio.getvalue()


# ---------- Word ----------
def build_docx(spec):
    from docx import Document
    from docx.enum.section import WD_ORIENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_COLOR_INDEX
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Mm, Pt, RGBColor
    doc = Document()
    sec = doc.sections[0]
    pg = spec.get("page") or {}
    if pg.get("orientation") == "landscape":
        sec.orientation = WD_ORIENT.LANDSCAPE
        sec.page_width, sec.page_height = sec.page_height, sec.page_width
    for k in ("left", "right", "top", "bottom"):
        if pg.get(k):
            setattr(sec, f"{k}_margin", Mm(max(5, min(60, pg[k]))))
    if pg.get("columns") and int(pg["columns"]) > 1:
        cols = sec._sectPr.find(qn("w:cols")) or OxmlElement("w:cols")
        cols.set(qn("w:num"), str(int(pg["columns"])))
        sec._sectPr.append(cols)
    AL = {"left": WD_ALIGN_PARAGRAPH.LEFT, "center": WD_ALIGN_PARAGRAPH.CENTER, "right": WD_ALIGN_PARAGRAPH.RIGHT, "justify": WD_ALIGN_PARAGRAPH.JUSTIFY}
    HL = {"yellow": WD_COLOR_INDEX.YELLOW, "green": WD_COLOR_INDEX.BRIGHT_GREEN, "cyan": WD_COLOR_INDEX.TURQUOISE, "pink": WD_COLOR_INDEX.PINK,
          "gray": WD_COLOR_INDEX.GRAY_25}

    def fmt_par(p, b):
        if b.get("align") in AL:
            p.alignment = AL[b["align"]]
        pf = p.paragraph_format
        if b.get("spacing"):
            pf.line_spacing = float(b["spacing"])
        if b.get("indent") is not None:
            pf.first_line_indent = Cm(float(b["indent"]))
        if b.get("space_after") is not None:
            pf.space_after = Pt(float(b["space_after"]))
        for r in p.runs:
            if b.get("font"):
                r.font.name = b["font"]
                r._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), b["font"])
            if b.get("size"):
                r.font.size = Pt(float(b["size"]))
            for a in ("bold", "italic", "underline"):
                if b.get(a):
                    setattr(r.font, a, True)
            if b.get("color") and re.fullmatch(r"#?[0-9A-Fa-f]{6}", b["color"]):
                r.font.color.rgb = RGBColor.from_string(b["color"].lstrip("#").upper())
            if b.get("highlight") in HL:
                r.font.highlight_color = HL[b["highlight"]]

    for b in spec.get("blocks") or []:
        t = b["type"]
        if t == "heading":
            p = doc.add_heading(b.get("text", ""), level=max(1, min(3, int(b.get("level") or 1))))
            fmt_par(p, b)
        elif t == "paragraph":
            fmt_par(doc.add_paragraph(b.get("text", "")), b)
        elif t in ("bullets", "numbers"):
            for it in b.get("items") or []:
                fmt_par(doc.add_paragraph(it, style="List Bullet" if t == "bullets" else "List Number"), b)
        elif t == "table" and b.get("rows"):
            rows = b["rows"]
            ncol = max(len(r) for r in rows)
            tb = doc.add_table(rows=len(rows), cols=ncol)
            tb.style = "Table Grid"
            for i, r in enumerate(rows):
                for j in range(ncol):
                    cell = tb.cell(i, j)
                    cell.text = r[j] if j < len(r) else ""
                    if i == 0 and b.get("header_row", True):
                        for run in cell.paragraphs[0].runs:
                            run.bold = True
        elif t == "pagebreak":
            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        elif t == "toc":
            p = doc.add_paragraph()
            r = p.add_run()
            for kind, txt in (("begin", None), (None, 'TOC \\o "1-3" \\h \\z \\u'), ("separate", None), ("txt", "Обновите поле: правой кнопкой, «Обновить поле»"), ("end", None)):
                if kind in ("begin", "separate", "end"):
                    fc = OxmlElement("w:fldChar")
                    fc.set(qn("w:fldCharType"), kind)
                    r._r.append(fc)
                elif kind == "txt":
                    tt = OxmlElement("w:t")
                    tt.text = txt
                    r._r.append(tt)
                else:
                    it = OxmlElement("w:instrText")
                    it.set(qn("xml:space"), "preserve")
                    it.text = txt
                    r._r.append(it)
        elif t == "image_placeholder":
            p = doc.add_paragraph(f"[Рисунок. {b.get('text', '')}]")
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if spec.get("header"):
        sec.header.paragraphs[0].text = spec["header"]
    if spec.get("footer") or spec.get("page_numbers"):
        fp = sec.footer.paragraphs[0]
        fp.text = spec.get("footer", "")
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if spec.get("page_numbers"):
            r = fp.add_run(" ")
            for kind in ("begin", "instr", "end"):
                if kind == "instr":
                    it = OxmlElement("w:instrText")
                    it.text = " PAGE "
                    r._r.append(it)
                else:
                    fc = OxmlElement("w:fldChar")
                    fc.set(qn("w:fldCharType"), kind)
                    r._r.append(fc)
    import fileprops
    fileprops.apply_core(doc.core_properties, getattr(doc, "_uw_title", ""))
    bio = io.BytesIO()
    doc.save(bio)
    return bio.getvalue()


# ---------- хранение в файлах лабы ----------
def is_spec(name):
    return name.lower().endswith((".xlsx.json", ".docx.json"))


def materialize(f):
    """Файл-описание «Результат.xlsx.json» превращается в настоящий «Результат.xlsx» при сохранении и в архиве."""
    if not is_spec(f["name"]):
        return None
    spec = json.loads(f["content"])
    real = f["name"][:-5]
    return real, (build_xlsx(spec) if real.lower().endswith(".xlsx") else build_docx(spec))
