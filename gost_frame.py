"""Рамка и основная надпись (штамп) по ГОСТ 2.104 для пояснительной записки курсового проекта.
Рамка: прозрачная картинка во весь лист за текстом (20 мм слева, по 5 мм с остальных сторон).
Штамп: настоящая таблица в нижнем колонтитуле. На первом листе после титульного форма 2 (40 мм),
на остальных форма 2а (15 мм). Номер листа и число листов ставятся полями Word и считаются сами."""
import copy
import io

from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt

DPI = 300


def _px(mm):
    return int(round(mm / 25.4 * DPI))


def frame_png():
    """Лист A4 с рамкой: прозрачный, только линии. Толщина основной линии около 0,6 мм."""
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (_px(210), _px(297)), (255, 255, 255, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([_px(20), _px(5), _px(205), _px(292)], outline=(0, 0, 0, 255), width=_px(0.6))
    bio = io.BytesIO()
    img.save(bio, "PNG")
    return bio.getvalue()


def _float_behind(run, png, width_mm=210, height_mm=297):
    """Картинка во весь лист за текстом, привязанная к странице (а не к абзацу)."""
    run.add_picture(io.BytesIO(png), width=Mm(width_mm), height=Mm(height_mm))
    inline = run._r.find(".//" + qn("wp:inline"))
    graphic = inline.find(qn("a:graphic"))
    docpr = inline.find(qn("wp:docPr"))
    anchor = OxmlElement("wp:anchor")
    for k, v in dict(distT="0", distB="0", distL="0", distR="0", simplePos="0", relativeHeight="0", behindDoc="1",
                     locked="1", layoutInCell="1", allowOverlap="1").items():
        anchor.set(k, v)
    sp = OxmlElement("wp:simplePos")
    sp.set("x", "0")
    sp.set("y", "0")
    anchor.append(sp)
    for tag, rel in (("wp:positionH", "page"), ("wp:positionV", "page")):
        el = OxmlElement(tag)
        el.set("relativeFrom", rel)
        off = OxmlElement("wp:posOffset")
        off.text = "0"
        el.append(off)
        anchor.append(el)
    ext = OxmlElement("wp:extent")
    ext.set("cx", str(Mm(width_mm)))
    ext.set("cy", str(Mm(height_mm)))
    anchor.append(ext)
    eff = OxmlElement("wp:effectExtent")
    for k in ("l", "t", "r", "b"):
        eff.set(k, "0")
    anchor.append(eff)
    anchor.append(OxmlElement("wp:wrapNone"))
    anchor.append(copy.deepcopy(docpr))
    anchor.append(OxmlElement("wp:cNvGraphicFramePr"))
    anchor.append(copy.deepcopy(graphic))
    inline.getparent().replace(inline, anchor)


def _field(par, code, size):
    r = par.add_run()
    r.font.size = Pt(size)
    r.italic = True
    for kind, text in (("begin", None), (None, code), ("separate", None), (None, "1"), ("end", None)):
        if kind:
            fc = OxmlElement("w:fldChar")
            fc.set(qn("w:fldCharType"), kind)
            r._r.append(fc)
        elif text == code:
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = f" {code} "
            r._r.append(it)
        else:
            t = OxmlElement("w:t")
            t.text = text
            r._r.append(t)


def _cell(table, r, c, text="", size=9, align=WD_ALIGN_PARAGRAPH.CENTER, bold=False, field=None):
    cell = table.cell(r, c)
    par = cell.paragraphs[0]
    par.alignment = align
    pf = par.paragraph_format
    pf.first_line_indent = Mm(0)
    pf.left_indent = Mm(0)
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.line_spacing = Pt(size + 1.5)  # строка ровно под кегль: в ячейку 5 мм цифра влезает целиком
    if text:
        run = par.add_run(text)
        run.font.size = Pt(size)
        run.italic = True
        run.bold = bold
    if field:
        _field(par, field, size)
    return cell


def _grid(table, widths_mm, height_mm, rows):
    tbl = table._tbl
    tblPr = tbl.tblPr
    lay = OxmlElement("w:tblLayout")
    lay.set(qn("w:type"), "fixed")
    tblPr.append(lay)
    ind = OxmlElement("w:tblInd")  # абзацы колонтитула начинаются от поля 25 мм, а рамка на 20 мм
    ind.set(qn("w:w"), str(int(-5 * 56.7) + 28))  # минус поле ячейки, иначе таблица вылезает за рамку
    ind.set(qn("w:type"), "dxa")
    tblPr.append(ind)
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        b = OxmlElement(f"w:{side}")
        b.set(qn("w:val"), "single")
        b.set(qn("w:sz"), "12" if side in ("top", "left", "bottom", "right") else "6")
        b.set(qn("w:color"), "000000")
        borders.append(b)
    tblPr.append(borders)
    mar = OxmlElement("w:tblCellMar")
    for side in ("left", "right", "top", "bottom"):
        m = OxmlElement(f"w:{side}")
        m.set(qn("w:w"), "28")
        m.set(qn("w:type"), "dxa")
        mar.append(m)
    tblPr.append(mar)
    grid = tbl.tblGrid
    for gc, w in zip(grid.findall(qn("w:gridCol")), widths_mm):
        gc.set(qn("w:w"), str(int(w * 56.7)))
    for row in table.rows:
        row.height = Mm(height_mm)
        trPr = row._tr.get_or_add_trPr()
        hr = trPr.find(qn("w:trHeight"))
        if hr is not None:
            hr.set(qn("w:hRule"), "exact")
        for c, w in zip(row.cells, widths_mm):
            c.width = Mm(w)
    table.alignment = WD_TABLE_ALIGNMENT.LEFT


def stamp_form2(footer, info):
    """Форма 2 (ГОСТ 2.104): 185 x 40 мм. Колонки 7, 10, 23, 15, 10 | 70 | 5, 5, 5, 15, 20."""
    W = [7, 10, 23, 15, 10, 70, 5, 5, 5, 15, 20]
    t = footer.add_table(rows=8, cols=11, width=Mm(185))
    _grid(t, W, 5, 8)
    t.cell(0, 5).merge(t.cell(2, 10))  # обозначение документа
    t.cell(3, 5).merge(t.cell(7, 5))   # наименование
    t.cell(3, 6).merge(t.cell(3, 8))   # «Лит.»
    t.cell(5, 6).merge(t.cell(7, 10))  # организация
    for r in range(4, 8):
        t.cell(r, 0).merge(t.cell(r, 1))  # «Разраб.» занимает графы «Изм.» и «Лист», фамилия в графе «№ докум.»
    _cell(t, 0, 5, info.get("designation", ""), 14)
    for c, lab in enumerate(["Изм.", "Лист", "№ докум.", "Подп.", "Дата"]):
        _cell(t, 3, c, lab, 7)
    for r, (role, name) in enumerate([("Разраб.", info.get("student", "")), ("Пров.", info.get("supervisor", "")),
                                      ("Н. контр.", info.get("norm", "")), ("Утв.", info.get("head", ""))], start=4):
        _cell(t, r, 0, role, 7, align=WD_ALIGN_PARAGRAPH.LEFT)
        _cell(t, r, 2, name, 8, align=WD_ALIGN_PARAGRAPH.LEFT)
    title_cell = _cell(t, 3, 5, info.get("title", ""), 10)
    if info.get("doc_name"):
        p = title_cell.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        rr = p.add_run(info["doc_name"])
        rr.font.size = Pt(10)
        rr.italic = True
    _cell(t, 3, 6, "Лит.", 7)
    _cell(t, 3, 9, "Лист", 7)
    _cell(t, 3, 10, "Листов", 7)
    _cell(t, 4, 6, info.get("lit", "У"), 8)
    _cell(t, 4, 9, field="PAGE", size=7.5)
    _cell(t, 4, 10, field="NUMPAGES", size=7.5)
    _cell(t, 5, 6, info.get("org", ""), 10)
    return t


def stamp_form2a(footer, info):
    """Форма 2а: 185 x 15 мм. Колонки 7, 10, 23, 15, 10 | 110 | 10."""
    W = [7, 10, 23, 15, 10, 110, 10]
    t = footer.add_table(rows=3, cols=7, width=Mm(185))
    _grid(t, W, 5, 3)
    t.cell(0, 5).merge(t.cell(2, 5))
    t.cell(1, 6).merge(t.cell(2, 6))
    for c, lab in enumerate(["Изм.", "Лист", "№ докум.", "Подп.", "Дата"]):
        _cell(t, 2, c, lab, 7)
    _cell(t, 0, 5, info.get("designation", ""), 14)
    _cell(t, 0, 6, "Лист", 7)
    _cell(t, 1, 6, field="PAGE", size=9)
    return t


def apply(doc, info):
    """Отделяет титульный лист своим разделом и ставит рамку со штампом на все остальные листы."""
    from docx.enum.section import WD_SECTION
    body = doc.element.body
    # конец титульного листа: первый разрыв страницы в документе
    br = next((b for b in body.iter(qn("w:br")) if b.get(qn("w:type")) == "page"), None)
    if br is not None:
        par = br.getparent().getparent()  # w:r -> w:p
        br.getparent().remove(br)
        sect = copy.deepcopy(body.find(qn("w:sectPr")))
        pPr = par.find(qn("w:pPr"))
        if pPr is None:
            pPr = OxmlElement("w:pPr")
            par.insert(0, pPr)
        pPr.append(sect)
        doc.sections[-1].start_type = WD_SECTION.NEW_PAGE
    sec = doc.sections[-1]
    # ссылки на колонтитулы титульного листа отвязываем, иначе рамка легла бы и на титульник
    for ref in list(sec._sectPr):
        if ref.tag in (qn("w:headerReference"), qn("w:footerReference")):
            sec._sectPr.remove(ref)
    for hf in (sec.header, sec.first_page_header, sec.footer, sec.first_page_footer):
        hf.is_linked_to_previous = False
    sec.different_first_page_header_footer = True
    sec.left_margin, sec.right_margin, sec.top_margin, sec.bottom_margin = Mm(25), Mm(10), Mm(12), Mm(24)
    sec.header_distance, sec.footer_distance = Mm(5), Mm(5)
    png = frame_png()
    for hdr in (sec.header, sec.first_page_header):
        p = hdr.paragraphs[0] if hdr.paragraphs else hdr.add_paragraph()
        _float_behind(p.add_run(), png)
    stamp_form2(sec.first_page_footer, info)
    stamp_form2a(sec.footer, info)
    for ft in (sec.footer, sec.first_page_footer):
        # пустой абзац перед таблицей убираем, а после таблицы Word требует абзац: делаем его в 1 пт
        first = ft.paragraphs[0] if ft.paragraphs else None
        if first is not None and not first.text.strip() and first._p.getnext() is not None and first._p.getnext().tag == qn("w:tbl"):
            first._p.getparent().remove(first._p)
        tail = ft.add_paragraph()
        tail.paragraph_format.space_before = tail.paragraph_format.space_after = Pt(0)
        tail.paragraph_format.first_line_indent = Mm(0)
        tail.paragraph_format.line_spacing = Pt(1)
        tail.add_run("").font.size = Pt(1)
    return doc
