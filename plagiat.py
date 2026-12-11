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


# ---------- 2.3.2: добросовестная работа с совпадениями ----------
# Совпадение не равно плагиату. Цитаты, термины, библиография и шаблонные элементы законно совпадают и не переписываются.
CLASSES = {"quote": "корректная цитата", "term": "термин или определение", "biblio": "библиография",
           "boilerplate": "шаблонный элемент", "borrow": "вероятное заимствование", "manual": "нужна оценка человека"}
REWRITE = {"borrow"}   # переписываются только эти; «manual» ждёт решения человека
_REF = re.compile(r"\[\d+(?:[^\]]{0,30})\]")
_QUOTE = re.compile(r"[«\"„]([^»\"“]{20,})[»\"“]")
_BIB = re.compile(r"^\s*\d+[.)]\s+[А-ЯЁA-Z][^\n]{10,}\b(19|20)\d{2}\b")
_TERM = re.compile(r"(\s[—-]\s?это\s|\sназывается\s|\sпонимается\s|\sопределяется как\s|^\s*[А-ЯЁA-Z][\w\s-]{2,40}\s[—-]\s)")
_BOILER = re.compile(r"^(Цел(ь|ью) (данной )?(работы|исследования)|Объект(ом)? исследования|Предмет(ом)? исследования|"
                     r"Задачи (работы|исследования)|Актуальность темы|Практическая значимость|Структура работы|Работа состоит из)", re.I)


def classify(par):
    """Категория отмеченного абзаца и короткое объяснение, почему так."""
    t = (par or "").strip()
    if not t:
        return "manual", "пустой абзац"
    if _BIB.match(t):
        return "biblio", "похоже на библиографическую запись: совпадение законное"
    q = sum(len(m.group(1)) for m in _QUOTE.finditer(t))
    if q >= len(t) * 0.4:
        return ("quote", "цитата в кавычках со ссылкой: оставить как есть") if _REF.search(t) else \
            ("manual", "цитата в кавычках без ссылки: добавь ссылку на источник, переписывать не нужно")
    if len(t) < 260 and _TERM.search(t):
        return "term", "определение термина: формулировки терминов законно совпадают"
    if len(t) < 320 and _BOILER.match(t):
        return "boilerplate", "стандартная формулировка структуры работы"
    if len(t) < 120:
        return "manual", "короткий фрагмент: реши сам, нужна ли правка"
    if _REF.search(t):
        return "borrow", "пересказ источника близко к тексту: изложи своими словами и сохрани ссылку"
    return "borrow", "совпадает с внешним текстом без ссылки: изложи своими словами и укажи источник мысли"


def classify_marks(marks, sections):
    """{раздел: {номер абзаца: категория}} для отмеченных отчётом абзацев."""
    out = {}
    for h, idx in (marks or {}).items():
        pars = _paragraphs(sections.get(h, ""))
        out[h] = {str(i): classify(pars[i] if i < len(pars) else "")[0] for i in idx}
    return out


def counts(classes):
    c = {k: 0 for k in CLASSES}
    for v in (classes or {}).values():
        for cat in v.values():
            c[cat] = c.get(cat, 0) + 1
    return c


# ---------- 2.3.4: проверки самостоятельности без отчёта ----------
QUOTE_RE = re.compile(r"«([^«»]{25,})»")
REF_AFTER = re.compile(r"^\s*[\[(]\s*\d")


def _paras(text):
    return [p.strip() for p in re.split(r"\n\s*\n|\n", text or "") if len(p.strip()) > 120]


def _shingles(t, n=6):
    w = re.findall(r"[а-яёa-z0-9]+", t.lower().replace("ё", "е"))
    return {" ".join(w[i:i + n]) for i in range(max(0, len(w) - n + 1))}


def self_checks(texts):
    """texts: [(раздел, текст)]. Повторы абзацев внутри работы, доля прямых цитат, цитаты без ссылки на источник.
    Это не замена антиплагиату: находит то, что видно по самому тексту."""
    import qcheck
    out = []
    paras = [(h, p, _shingles(p)) for h, t in texts for p in _paras(t)]
    seen = set()
    for i, (h1, p1, s1) in enumerate(paras):
        if not s1:
            continue
        for h2, p2, s2 in paras[i + 1:]:
            if not s2 or (h2, p2[:60]) in seen:
                continue
            sim = len(s1 & s2) / min(len(s1), len(s2))
            if sim >= 0.6:
                seen.add((h2, p2[:60]))
                where = h1 if h1 == h2 else f"{h1} и {h2}"
                out.append(qcheck.P(qcheck.G_PLAG, "warn", "Абзац почти дословно повторяется внутри работы", where, p2[:160], cat="originality",
                                    severity="medium", action="Оставь мысль в одном месте, во втором сошлись на раздел или раскрой новый аспект.",
                                    status="needs_user"))
                break
    total = sum(len(t or "") for _, t in texts)
    quoted = 0
    for h, t in texts:
        for m in QUOTE_RE.finditer(t or ""):
            quoted += len(m.group(1))
            if len(m.group(1).split()) >= 8 and not REF_AFTER.match((t or "")[m.end():m.end() + 6]):
                out.append(qcheck.P(qcheck.G_PLAG, "warn", "Прямая цитата без ссылки на источник", h, m.group(1)[:160], cat="originality",
                                    severity="high", action="Поставь после кавычек ссылку [номер, с. страница] или перескажи своими словами со ссылкой.",
                                    status="needs_user"))
    if total > 3000 and quoted / total > 0.15:
        out.append(qcheck.P(qcheck.G_PLAG, "warn", f"Прямые цитаты занимают {round(quoted / total * 100)}% текста", "вся работа", cat="originality",
                            severity="medium", action="Оставь цитаты там, где важна точная формулировка, остальное перескажи и добавь свой анализ."))
    return out


CITE_RE = re.compile(r"\[\s*\d+(?:\s*[,–-]\s*\d+)*(?:\s*,\s*с\.\s*\d+(?:[–-]\d+)?)?\s*\]")
NUMS_RE = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)?")
TERM_RE = re.compile(r"\b(?:[A-Z][A-Za-z0-9+#.]{1,}|[А-ЯЁ]{2,}[а-яё]*)\b")


def paraphrase_check(before, after):
    """2.3.4: проверка пересказа после переработки. Пересказ корректен, если ссылки на источники, числа и термины
    остались, смысл не сжался до пустоты, а текст действительно пересказан, а не переставлен по словам.
    Возвращает список {kind, text}; пустой список значит, что проблем не видно."""
    out = []
    lost = sorted(set(CITE_RE.findall(before)) - set(CITE_RE.findall(after)))
    if lost:
        out.append({"kind": "citations", "text": "Пропали ссылки на источники: " + ", ".join(lost[:6]) + ". Пересказ чужой мысли всё равно требует ссылки."})
    nb, na = set(NUMS_RE.findall(before)), set(NUMS_RE.findall(after))
    changed = sorted(nb - na, key=len, reverse=True)
    if changed:
        out.append({"kind": "numbers", "text": "Числа из исходного текста исчезли или изменились: " + ", ".join(changed[:8]) + ". Проверь, что факты не искажены."})
    terms = sorted({t for t in TERM_RE.findall(before) if len(t) > 2} - set(TERM_RE.findall(after)))
    if terms:
        out.append({"kind": "terms", "text": "Пропали термины и названия: " + ", ".join(terms[:8]) + ". Термины при пересказе не заменяют."})
    lb, la = len(before.split()), len(after.split())
    if lb > 40 and la < lb * 0.6:
        out.append({"kind": "shrunk", "text": f"Текст сократился с {lb} до {la} слов: часть содержания могла потеряться."})
    sb, sa = _shingles(before, 4), _shingles(after, 4)
    if sb and sa and len(sb & sa) / min(len(sb), len(sa)) > 0.55:
        out.append({"kind": "too_close", "text": "Пересказ слишком близок к исходнику: совпадает больше половины оборотов. Лучше оформить как цитату со ссылкой или пересказать своими словами."})
    return out


ANALYSIS_MARKERS = re.compile(r"на наш взгляд|по нашему мнению|мы считаем|следовательно|таким образом|это означает|отсюда следует|"
                              r"можно сделать вывод|в отличие от|по сравнению с|однако|при этом|поэтому|сравнени|анализ показал|выявлено|автор работы",
                              re.I)
UNSUPPORTED_CLAIM = re.compile(r"[^.!?\n]*\b(?:очевидно|общеизвестно|все знают|бесспорно|доказано|никто не сомневается|как известно)\b[^.!?\n]*[.!?]", re.I)


def analysis_checks(texts):
    """Рекомендации по самостоятельному анализу и аргументации: раздел почти из одних пересказов со ссылками без своего
    вывода, и утверждения «очевидно», «доказано» без ссылки и без данных."""
    import qcheck
    out = []
    for h, t in texts:
        sents = [s for s in re.split(r"(?<=[.!?])\s+", t or "") if len(s.split()) > 4]
        if len(sents) < 8:
            continue
        cited = sum(1 for s in sents if CITE_RE.search(s))
        own = sum(1 for s in sents if ANALYSIS_MARKERS.search(s))
        if cited / len(sents) > 0.5 and own / len(sents) < 0.08:
            out.append(qcheck.P(qcheck.G_PLAG, "warn", "Раздел почти целиком пересказывает источники без своего анализа", h, cat="originality",
                                severity="medium", why="Самостоятельность работы видна по сравнению источников и собственным выводам, а не по числу ссылок.",
                                action="После пересказа добавь 2-3 предложения своего вывода: в чём авторы сходятся, где расходятся, что это значит для твоей темы."))
        for m in UNSUPPORTED_CLAIM.finditer(t or ""):
            if not CITE_RE.search(m.group(0)):
                out.append(qcheck.P(qcheck.G_TEACH, "warn", "Утверждение без доказательства", h, m.group(0).strip()[:160], cat="logic",
                                    severity="low", why="«Очевидно» и «доказано» без ссылки или данных преподаватель воспринимает как пустую аргументацию.",
                                    action="Подкрепи утверждение ссылкой на источник, данными или рассуждением, либо убери слово «очевидно»."))
                break
    return out
