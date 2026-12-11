"""2.3.4: итоговый отчёт качества файлом Word. Собирается из того же прогона, что видно на экране «Качество»:
покрытие проверок (включая «не проверено»), итоги по важности, замечания по категориям, карта согласованности
и отчёт по источникам. Ничего не досчитывает и не оценивает сверх прогона."""
import io
import time

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

COV_NAMES = {"checked": "проверено", "partial": "частично, приблизительно", "stale": "устарело, нужен повтор",
             "not_checked": "NOT CHECKED: не проверялось", "na": "не относится"}
SEV_NAMES = {"critical": "Блокирует сдачу", "high": "Существенно", "medium": "Желательно", "low": "Мелочь", "info": "К сведению"}


def _shade(cell, color):
    tc = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:color"), "auto")
    sh.set(qn("w:fill"), color)
    tc.append(sh)


def _table(doc, rows, widths, head=True):
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = "Table Grid"
    for i, r in enumerate(rows):
        for j, v in enumerate(r):
            c = t.cell(i, j)
            c.width = Cm(widths[j])
            c.text = ""
            run = c.paragraphs[0].add_run(str(v))
            run.font.size = Pt(10)
            if head and i == 0:
                run.bold = True
                _shade(c, "E7E9EE")
    sp = doc.add_paragraph()  # отступ после таблицы, чтобы следующий текст не прилипал к рамке
    sp.paragraph_format.space_after = Pt(0)
    return t


def build(title, kind_name, r, src=None):
    """r: ответ quality_run, src: отчёт по источникам (для работ)."""
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Times New Roman"
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    st.font.size = Pt(12)
    for s in doc.sections:
        s.left_margin, s.right_margin, s.top_margin, s.bottom_margin = Cm(2.5), Cm(1.5), Cm(2), Cm(2)
    h = doc.add_heading("Отчёт о качестве", 0)
    h.alignment = WD_ALIGN_PARAGRAPH.LEFT
    doc.add_paragraph(f"{kind_name}: {title}")
    doc.add_paragraph(f"Сформирован: {time.strftime('%d.%m.%Y %H:%M')}. Отчёт показывает найденные проблемы, а не будущую оценку преподавателя.")

    doc.add_heading("Что проверено", 1)
    cov = r.get("coverage") or {}
    names = r.get("cat_names") or {}
    _table(doc, [["Категория", "Статус"]] + [[names.get(k, k), COV_NAMES.get(v, v)] for k, v in cov.items() if v != "na"], [8, 8])
    nc = [names.get(k, k) for k, v in cov.items() if v in ("not_checked", "stale")]
    if nc:
        doc.add_paragraph("Не проверялось или устарело: " + ", ".join(nc) + ". Отсутствие замечаний в этих категориях не означает, что ошибок нет.")

    doc.add_heading("Итог", 1)
    bs = r.get("by_sev") or {}
    _table(doc, [["Важность", "Сколько"]] + [[SEV_NAMES[k], bs.get(k, 0)] for k in SEV_NAMES], [8, 4])
    if r.get("run_status") and r["run_status"].get("text"):
        doc.add_paragraph("Запуск кода: " + r["run_status"]["text"])

    doc.add_heading("Замечания", 1)
    probs = r.get("problems") or []
    if not probs:
        doc.add_paragraph("В проверенных категориях замечаний нет.")
    by_cat = {}
    for x in probs:
        by_cat.setdefault(x.get("category") or "content", []).append(x)
    for cat, xs in by_cat.items():
        doc.add_heading(f"{names.get(cat, cat)}: {len(xs)}", 2)
        for x in xs:
            p = doc.add_paragraph(style="List Number")
            p.add_run(f"{SEV_NAMES.get(x.get('severity'), '')}. ").bold = True
            p.add_run(x.get("title") or "")
            if x.get("where"):
                p.add_run(f" Где: {x['where']}.")
            if x.get("frag"):
                q = doc.add_paragraph(f"«{x['frag']}»")
                q.paragraph_format.left_indent = Cm(1)
                for run in q.runs:
                    run.italic = True
                    run.font.size = Pt(10)
            for label, key in (("Почему важно", "why"), ("Что сделать", "action")):
                if x.get(key):
                    d = doc.add_paragraph(f"{label}: {x[key]}")
                    d.paragraph_format.left_indent = Cm(1)
                    d.runs[0].font.size = Pt(10)

    m = r.get("map") or {}
    if m.get("ready") or m.get("goal"):
        doc.add_heading("Карта согласованности", 1)
        rows = [["Звено", "Что найдено"], ["Цель", m.get("goal") or "не найдена"], ["Объект", m.get("object") or "не указан"],
                ["Предмет", m.get("subject") or "не указан"], ["Гипотеза", m.get("hypothesis") or "нет"], ["Методы", m.get("methods") or "не указаны"]]
        _table(doc, rows, [4, 12])
        if m.get("tasks"):
            doc.add_paragraph("")
            _table(doc, [["Задача", "Раздел", "В заключении"]] +
                   [[t.get("task", ""), t.get("section") or "не найден", {True: "да", False: "нет", None: "нет заключения"}.get(t.get("in_conclusion"))]
                    for t in m["tasks"]], [8, 5, 3])
        if m.get("results"):
            doc.add_paragraph("Результаты в заключении:")
            for x in m["results"]:
                doc.add_paragraph(x, style="List Bullet")

    if src and src.get("total"):
        doc.add_heading("Источники", 1)
        _table(doc, [["Показатель", "Сколько"], ["Всего", src["total"]], ["Сверено с каталогами", src["checked"]],
                     ["С неполными данными", src["incomplete"]], ["Каталоги не ответили", src["unavailable"]],
                     ["Возможно не по теме (приблизительно)", src["maybe_irrelevant"]], ["Повторы", src["duplicates"]],
                     ["Без ссылки в тексте", src["uncited"]]], [10, 4])
        if src.get("manual"):
            doc.add_paragraph("Проверить вручную:")
            for i in src["manual"]:
                doc.add_paragraph(f"[{i['n']}] {i['text']} ({'; '.join(i['reasons'])})", style="List Bullet")
        for n in src.get("notes") or []:
            doc.add_paragraph(n)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
