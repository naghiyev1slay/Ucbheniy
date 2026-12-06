"""Импорт отчёта Антиплагиата: цветные (отмеченные) куски из PDF или Word и привязка их к абзацам работы.
Дальше переписываются только эти абзацы, остальной текст не трогается."""
import io
import re


def _norm(t):
    return re.sub(r"\s+", " ", re.sub(r"[^\wа-яё ]+", " ", (t or "").lower().replace("ё", "е"))).strip()


def _is_dark(rgb):
    return rgb is None or all(c < 0.25 for c in rgb)


def fragments_from_pdf(data):
    """Отмеченный текст: напечатанный цветом или лежащий на цветной заливке (так отчёты подсвечивают заимствования)."""
    from pypdf import PdfReader
    r = PdfReader(io.BytesIO(data))
    chunks, cur = [], []
    st = {"fill": None, "rect": None, "rects": []}

    def to_page(x, y, cm):
        return x * cm[0] + y * cm[2] + cm[4], x * cm[1] + y * cm[3] + cm[5]

    def before(op, args, cm, tm):
        try:
            if op in (b"rg", b"sc", b"scn") and len(args) >= 3:
                st["fill"] = tuple(float(a) for a in args[:3])
            elif op == b"g" and args:
                v = float(args[0])
                st["fill"] = (v, v, v)
            elif op == b"k" and len(args) >= 4:
                c, m, y, k = (float(a) for a in args[:4])
                st["fill"] = ((1 - c) * (1 - k), (1 - m) * (1 - k), (1 - y) * (1 - k))
            elif op == b"re" and len(args) == 4:
                x, y, w, h = (float(a) for a in args)
                x1, y1 = to_page(x, y, cm)
                x2, y2 = to_page(x + w, y + h, cm)
                st["rect"] = (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
            elif op in (b"f", b"F", b"f*") and st["rect"]:
                f = st["fill"]
                if f is not None and not _is_dark(f) and not all(c > 0.92 for c in f) and max(f) - min(f) > 0.1:
                    st["rects"].append(st["rect"])  # цветная заливка под текстом
                st["rect"] = None
        except (TypeError, ValueError):
            pass

    def text(t, cm, tm, font, size):
        if not t.strip():
            return
        x, y = to_page(tm[4], tm[5], cm)
        f = st["fill"]
        colored = f is not None and not _is_dark(f) and not all(c > 0.85 for c in f)
        on_mark = any(r[0] - 1 <= x <= r[2] + 1 and r[1] - 3 <= y <= r[3] + 3 for r in st["rects"][-400:])
        if colored or on_mark:
            cur.append(t)
        elif cur:
            chunks.append(" ".join(cur))
            cur.clear()
    full = []
    for page in r.pages:
        st["rects"] = []
        page.extract_text(visitor_operand_before=before, visitor_text=text)
        if cur:
            chunks.append(" ".join(cur))
            cur.clear()
        full.append(page.extract_text() or "")
    return [re.sub(r"\s+", " ", c).strip() for c in chunks if len(_norm(c).split()) >= 5], "\n".join(full)


def fragments_from_docx(data):
    """Куски с выделением цветом, заливкой или цветным шрифтом."""
    from docx import Document
    from docx.oxml.ns import qn
    d = Document(io.BytesIO(data))
    chunks, full = [], []
    for p in d.paragraphs:
        full.append(p.text)
        cur = []
        for run in p.runs:
            rpr = run._r.rPr
            marked = run.font.highlight_color is not None
            if rpr is not None and not marked:
                shd = rpr.find(qn("w:shd"))
                if shd is not None and (shd.get(qn("w:fill")) or "auto").lower() not in ("auto", "ffffff", "000000"):
                    marked = True
            col = run.font.color.rgb if run.font.color is not None and run.font.color.type is not None else None
            if col is not None and not marked:
                rgb = tuple(int(str(col)[i:i + 2], 16) / 255 for i in (0, 2, 4))
                marked = not _is_dark(rgb)
            if marked:
                cur.append(run.text)
            elif cur:
                chunks.append("".join(cur))
                cur = []
        if cur:
            chunks.append("".join(cur))
    return [c.strip() for c in chunks if len(_norm(c).split()) >= 5], "\n".join(full)


def originality(text):
    t = re.sub(r"\s+", " ", text or "")
    m = re.search(r"оригинальн\w*\W{0,5}[^%\d]{0,40}(\d{1,3}(?:[.,]\d{1,2})?)\s*%", t, re.I) or \
        re.search(r"(\d{1,3}(?:[.,]\d{1,2})?)\s*%[^%\d]{0,40}оригинальн", t, re.I)
    return float(m.group(1).replace(",", ".")) if m else None


def _flat(t):
    """Без пробелов и знаков: в PDF-отчётах слова часто склеены, а порядок кусков сбит."""
    return re.sub(r"[^\wа-яё]+", "", (t or "").lower().replace("ё", "е"))


def _paragraphs(text):
    return re.split(r"\n\s*\n|\n", text or "")


def match(fragments, sections, k=18, need=0.35):
    """sections: {раздел: текст}. Абзац отмечен, если заметная часть его 18-символьных кусков есть в отмеченном тексте отчёта.
    Возвращает ({раздел: [номера абзацев]}, сколько кусков отчёта не нашли место в работе)."""
    marked = _flat(" ".join(fragments))
    if not marked:
        return {}, 0
    pool = {marked[i:i + k] for i in range(0, max(1, len(marked) - k + 1))}  # все сдвиги: абзац может начинаться иначе
    marks, chosen = {}, []
    for h, text in sections.items():
        for i, par in enumerate(_paragraphs(text)):
            f = _flat(par)
            if len(f) < 40:
                continue
            sh = [f[j:j + k] for j in range(0, len(f) - k + 1, 3)]
            hit = [x for x in sh if x in pool]
            if sh and (len(hit) / len(sh) >= need or len(hit) * 3 >= 120):
                marks.setdefault(h, []).append(i)
                chosen.append(f)
    found = "|".join(chosen)
    lost = sum(1 for fr in fragments if not any(_flat(fr)[j:j + k] in found for j in range(0, max(1, len(_flat(fr)) - k + 1), 3)))
    return marks, lost


def mark_section(text, idx):
    """Отмечает абзацы для модели: ⟦ПЕРЕПИСАТЬ⟧ ... ⟦/ПЕРЕПИСАТЬ⟧. Деление на абзацы как в match()."""
    parts = re.split(r"(\n\s*\n|\n)", text or "")
    out, n = [], 0
    for chunk in parts:
        if re.fullmatch(r"\n\s*\n|\n", chunk or ""):
            out.append(chunk)
            continue
        out.append(f"⟦ПЕРЕПИСАТЬ⟧{chunk}⟦/ПЕРЕПИСАТЬ⟧" if n in idx and chunk.strip() else chunk)
        n += 1
    return "".join(out)
