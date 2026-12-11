"""Разбор плана, распределение объёма, чтение файлов, поиск штампов."""
import hashlib
import io
import re
import time
from pathlib import Path

NUM_RE = re.compile(r"^(\d{1,2}(?:\.\d{1,2})*)\.?\s+(\S.*)$")
CHAPTER_RE = re.compile(r"^(?:ГЛАВА|Глава|глава|РАЗДЕЛ|Раздел)\s+(\d{1,2}|[IVX]{1,5})\s*[.:]?\s*(.*)$")
APPX_SUB_RE = re.compile(r"^([А-ЯA-Z])\.(\d{1,2})\.?\s+(\S.*)$")
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10}

STRUCT_KINDS = [
    (r"^ВВЕДЕНИЕ$", "intro"),
    (r"^ЗАКЛЮЧЕНИЕ$", "conclusion"),
    (r"^(СПИСОК\s+(ИСПОЛЬЗОВАННЫХ\s+|ИСПОЛЬЗУЕМЫХ\s+|ИСПОЛЬЗОВАННОЙ\s+|ИСПОЛЬЗУЕМОЙ\s+|РЕКОМЕНДУЕМОЙ\s+)?(ИСТОЧНИКОВ|ЛИТЕРАТУРЫ)|БИБЛИОГРАФИЧЕСКИЙ СПИСОК|БИБЛИОГРАФИЯ|ЛИТЕРАТУРА)", "sources"),
    (r"^ПРИЛОЖЕНИ[ЕЯ]\b", "appendix"),
    (r"^(СОДЕРЖАНИЕ|ОГЛАВЛЕНИЕ)( РАБОТЫ| ПРОЕКТА)?$", "toc"),
    # титульник, задание и календарный план собирает приложение (или их берут готовыми с кафедры): это не разделы
    # текста, иначе в Word получаются второй титульник и пустые страницы с одним заголовком (DOC-01)
    (r"^(ТИТУЛЬНЫЙ ЛИСТ|ТИТУЛ|ТИТУЛЬНИК|ЛИСТ ЗАДАНИЯ|ИНДИВИДУАЛЬНОЕ ЗАДАНИЕ|КАЛЕНДАРНЫЙ ПЛАН( ВЫПОЛНЕНИЯ.*)?|"
     r"ЗАДАНИЕ( НА (КУРСОВ|ВЫПУСКН|ДИПЛОМН|ПРАКТИК)\S*( \S+){0,3})?)$", "toc"),
    (r"^(ABSTRACT|АННОТАЦИЯ НА АНГЛИЙСКОМ.*|АНГЛОЯЗЫЧНЫЙ БЛОК.*|SUMMARY)$", "abstract_en"),
    (r"^(РЕФЕРАТ|АННОТАЦИЯ)$", "abstract"),
    (r"^КЛЮЧЕВЫЕ СЛОВА$", "keywords"),
    (r"^(ОПРЕДЕЛЕНИЯ|ОБОЗНАЧЕНИЯ|СОКРАЩЕНИЯ|ТЕРМИНЫ|СПИСОК (СОКРАЩЕНИЙ|ТЕРМИНОВ|ОБОЗНАЧЕНИЙ)|ПЕРЕЧЕНЬ (СОКРАЩЕНИЙ|ОБОЗНАЧЕНИЙ|ТЕРМИНОВ)|ГЛОССАРИЙ|ТЕРМИНЫ И ОПРЕДЕЛЕНИЯ|ОБОЗНАЧЕНИЯ И СОКРАЩЕНИЯ)", "defs"),
]
UPPER_KINDS = {"intro", "conclusion", "sources", "abstract", "defs", "keywords", "abstract_en"}
SPECIAL_KINDS = {"intro", "conclusion", "sources", "appendix", "abstract", "keywords", "abstract_en", "defs"}


def norm_title(h):
    """Название раздела без номера и знаков: «2.1. Реализация:» -> «реализация»."""
    h = re.sub(r"^(глава|раздел)\s+\S+\s*", "", (h or "").strip(), flags=re.I)
    h = re.sub(r"^[\dА-ЯA-Z]?[\d.]*\s*", "", h) if re.match(r"^[\d]", h) else h
    return re.sub(r"[^\wё ]", "", h.lower().replace("ё", "е")).strip()


def parse_plan(text):
    items = []
    for raw in (text or "").splitlines():
        line = raw.strip().strip("*#").strip()
        line = re.sub(r"^[-•–—]\s*", "", line)
        line = re.sub(r"\s*\.{3,}\s*\d+\s*$", "", line)  # строка из содержания с номером страницы
        line = re.sub(r"\t+\d+\s*$", "", line).strip()
        if not line:
            continue
        cm = CHAPTER_RE.match(line)
        if cm:  # «Глава 1. Теоретические основы» это глава номер 1
            n = cm.group(1)
            num = str(ROMAN.get(n.upper(), n)) if not n.isdigit() else n
            title = cm.group(2).strip().rstrip(".:;") or f"Глава {num}"
            items.append({"num": num, "title": title, "level": 1, "kind": "chapter", "heading": f"{num} {title}"})
            continue
        am = APPX_SUB_RE.match(line)
        if am and items and any(i["kind"] == "appendix" for i in items):
            # «А.1 Листинг модуля» это часть приложения, а не отдельная глава
            parent = next(i for i in reversed(items) if i["kind"] == "appendix")
            items.append({"num": "", "title": am.group(3).rstrip(".:"), "level": 2, "kind": "appendix_sub",
                          "heading": f"{am.group(1)}.{am.group(2)} {am.group(3).rstrip('.:')}", "parent": parent["heading"]})
            continue
        m = NUM_RE.match(line)
        if m and int(m.group(1).split(".")[0]) <= 30:
            num, title = m.group(1), m.group(2).strip().rstrip(".:;")
            level = num.count(".") + 1
            items.append({
                "num": num, "title": title, "level": level,
                "kind": "chapter" if level == 1 else "sub",
                "heading": f"{num} {title}",
            })
            continue
        clean = line.rstrip(".:;").strip()
        up = clean.upper()
        kind = "other"
        for pat, k in STRUCT_KINDS:
            if re.match(pat, up):
                kind = k
                break
        if kind == "toc":
            continue
        heading = up if kind in UPPER_KINDS else clean
        items.append({"num": "", "title": heading, "level": 1, "kind": kind, "heading": heading})

    # одинаковые заголовки («Выводы по главе») получают номер главы, иначе у них был бы один общий текст
    positions = {}
    for pos, it in enumerate(items):
        positions.setdefault(it["heading"], []).append(pos)
    for h, poss in positions.items():
        if len(poss) < 2:
            continue
        chaps = [next((x["num"].split(".")[0] for x in reversed(items[:p]) if x["num"]), "") for p in poss]
        unique = all(chaps) and len(set(chaps)) == len(chaps)
        for k, p in enumerate(poss):
            suffix = f" {chaps[k]}" if unique else f" ({k + 1})"
            items[p] = dict(items[p], heading=h + suffix, title=items[p]["title"] + suffix)

    for i, it in enumerate(items):
        nxt = items[i + 1] if i + 1 < len(items) else None
        it["leaf"] = not (it["num"] and nxt and nxt["num"].startswith(it["num"] + "."))
        if it["kind"] == "appendix" and nxt and nxt["kind"] == "appendix_sub":
            it["leaf"] = True  # подпункты приложения пишутся внутри него
        if it["kind"] == "appendix_sub":
            it["leaf"] = False
    return items


def writable(items):
    return [it for it in items if it["leaf"]]


def generation_order(todo):
    """Сначала основная часть, потом введение, заключение и источники."""
    prio = {"intro": 1, "conclusion": 2, "sources": 3, "abstract": 4, "keywords": 5, "abstract_en": 6, "defs": 7}
    return sorted(todo, key=lambda it: prio.get(it["kind"], 0))


def chapter_title(items, it):
    if not it["num"] or "." not in it["num"]:
        return ""
    top = it["num"].split(".")[0]
    for x in items:
        if x["num"] == top:
            return x["heading"]
    return ""


def allocate_words(todo, total_chars):
    total_words = total_chars / 7
    fixed = {"intro": 0.08, "conclusion": 0.06}
    present = {it["kind"] for it in todo}
    rest = 1.0 - sum(v for k, v in fixed.items() if k in present)
    body = [it for it in todo if it["kind"] not in SPECIAL_KINDS]
    words = {}
    for it in todo:
        k = it["kind"]
        if k == "abstract":
            w = 200
        elif k in ("keywords", "abstract_en", "defs"):
            w = 0
        elif k in fixed:
            w = max(250, total_words * fixed[k])
        elif k in ("sources", "appendix"):
            w = 0
        else:
            per = total_words * rest / max(1, len(body))
            w = max(min(200, per * 0.6), per)  # не раздуваем объём при подробном плане
        words[it["heading"]] = max(50, int(round(w / 50) * 50))
    return words


def clean_section(raw, heading):
    text = raw.strip()
    lines = text.split("\n")
    if lines:
        first = re.sub(r"[#*«»\"]", "", lines[0]).strip().lower()
        h = heading.lower()
        title_only = re.sub(r"^[\d.]+\s*", "", h)
        if first and (first == h or first == title_only or first.endswith(title_only)) and len(first) < len(h) + 15:
            text = "\n".join(lines[1:]).strip()
    return text


def digest(sections, todo, limit=700):
    out = []
    for it in todo:
        if it["kind"] in SPECIAL_KINDS and it["kind"] != "conclusion":
            continue
        t = sections.get(it["heading"], "").strip()
        if not t:
            continue
        short = t if len(t) <= limit * 2 else t[:limit] + " ... " + t[-limit:]
        out.append(f"[{it['heading']}]\n{short}")
    return "\n\n".join(out)


def outline_digest(sections, todo, exclude="", limit=3500):
    """Первые предложения каждого написанного раздела: разделы видят друг друга и не повторяются."""
    out, total = [], 0
    for it in todo:
        if it["heading"] == exclude or it["kind"] in SPECIAL_KINDS:
            continue
        t = sections.get(it["heading"], "").strip()
        if not t:
            continue
        sents = re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", t))
        line = f"[{it['heading']}] " + " ".join(sents[:2])[:300]
        if total + len(line) > limit:
            break
        out.append(line)
        total += len(line)
    return "\n".join(out)


ABBR_RE = re.compile(r"(?<![\wА-ЯЁ])([A-ZА-ЯЁ][A-ZА-ЯЁ0-9]{1,7}(?:-[A-ZА-ЯЁ0-9]+)?)(?![\wа-яё])")
ABBR_SKIP = {"ГОСТ", "РФ", "СССР", "США", "ООО", "ОАО", "ПАО", "ЗАО", "II", "III", "IV", "VI", "VII", "VIII", "IX", "XI", "XX", "XXI"}


def abbreviations_context(text, max_items=80):
    """Все сокращения из полного текста с примером употребления: список сокращений получается полным."""
    found = {}
    for m in ABBR_RE.finditer(text or ""):
        a = m.group(1)
        if a in ABBR_SKIP or a.isdigit() or len(a) < 2:
            continue
        if a not in found:
            s = max(0, m.start() - 90)
            found[a] = re.sub(r"\s+", " ", text[s:m.end() + 90])
        if len(found) >= max_items:
            break
    if not found:
        return "(сокращений в тексте не найдено)"
    return "Сокращения, найденные в тексте работы, с примером употребления:\n" + "\n".join(f"{a}: «…{ctx}…»" for a, ctx in found.items())


class FileReadError(ValueError):
    pass


class ScannedPDF(FileReadError):
    """В PDF нет текстового слоя: это скан."""


MAX_UPLOAD = 300 * 1024 * 1024  # общий предел из UPLOAD_LIMITS["doc"] в server.py


def _strip_rtf(s):
    s = re.sub(r"\\par[d]?", "\n", s)
    s = re.sub(r"\\'([0-9a-f]{2})", lambda m: bytes([int(m.group(1), 16)]).decode("cp1251", "ignore"), s)
    s = re.sub(r"\\u(-?\d+)\??", lambda m: chr(int(m.group(1)) % 65536), s)
    s = re.sub(r"\\[a-z]+-?\d* ?", "", s)
    return re.sub(r"[{}]", "", s)


def _doc_via_office(data, suffix):
    """Старый .doc и .rtf/.odt без библиотек: через Word (Windows) или LibreOffice, если они есть."""
    import os
    import shutil
    import subprocess
    import sys
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "in" + suffix)
        with open(src, "wb") as f:
            f.write(data)
        out = os.path.join(tmp, "in.txt")
        if sys.platform.startswith("win"):
            try:
                import pythoncom
                import win32com.client
                pythoncom.CoInitialize()
                word = win32com.client.DispatchEx("Word.Application")
                word.Visible = False
                try:
                    d = word.Documents.Open(src, ReadOnly=True)
                    d.SaveAs2(out, FileFormat=7, Encoding=65001)  # обычный текст UTF-8
                    d.Close(False)
                finally:
                    word.Quit()
                return open(out, encoding="utf-8", errors="ignore").read()
            except Exception:  # noqa: BLE001
                pass
        soffice = shutil.which("soffice") or shutil.which("libreoffice")
        for cand in (r"C:\Program Files\LibreOffice\program\soffice.exe", r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"):
            if not soffice and os.path.exists(cand):
                soffice = cand
        if soffice:
            subprocess.run([soffice, "--headless", "--convert-to", "txt:Text (encoded):UTF8", "--outdir", tmp, src],
                           capture_output=True, timeout=120)
            if os.path.exists(out):
                return open(out, encoding="utf-8", errors="ignore").read()
    return ""


def _docx_text(f):
    """Абзацы и таблицы (строка таблицы через « | ») из Word-файла: файла на диске или байтов в памяти."""
    from docx import Document
    try:
        d = Document(f)
    except Exception:  # noqa: BLE001
        raise FileReadError("Файл .docx повреждён или это не Word-документ")
    parts = [p.text for p in d.paragraphs]
    for t in d.tables:
        for row in t.rows:
            parts.append(" | ".join(c.text.strip() for c in row.cells))
    return "\n".join(parts)


def _pdf_text(f, strict=False):
    from pypdf import PdfReader
    try:
        r = PdfReader(f)
        text = "\n".join((pg.extract_text() or "") for pg in r.pages)
    except Exception:  # noqa: BLE001
        raise FileReadError("PDF не открылся: файл повреждён или защищён паролем")
    if strict and len(re.sub(r"\s", "", text)) < 200 * max(1, min(len(r.pages), 3)) / 3:
        raise ScannedPDF("В PDF нет текста, похоже это скан.")
    return text


def read_stream(filename, f, strict=False):
    """Как read_bytes, но PDF и DOCX читаются прямо из файла на диске, без копии всего файла в памяти."""
    name = (filename or "").lower()
    f.seek(0)
    if name.endswith(".docx"):
        text = _docx_text(f)
    elif name.endswith(".pdf"):
        text = _pdf_text(f, strict)
    else:
        return read_bytes(filename, f.read(), strict=strict)
    text = text.replace("\x00", "")
    if strict and not text.strip():
        raise FileReadError("В файле не нашлось текста")
    return text


def read_bytes(filename, data, strict=False):
    """Текст из файла. strict=True: неподдерживаемый или пустой файл даёт понятную ошибку, а не пустую строку,
    чтобы случайно перетащенный файл не стёр уже загруженную методичку."""
    name = (filename or "").lower()
    if len(data) > MAX_UPLOAD:
        raise FileReadError(f"Файл больше {MAX_UPLOAD // 1024 // 1024} МБ. Сожми его или загрузи нужные страницы.")
    text = None
    if name.endswith((".txt", ".md", ".csv", ".py", ".cs", ".cpp", ".c", ".h", ".java", ".js", ".html", ".htm", ".json", ".xml", ".sql")):
        for enc in ("utf-8-sig", "cp1251"):
            try:
                text = data.decode(enc)
                break
            except UnicodeDecodeError:
                pass
        if text is None:
            text = data.decode("utf-8", errors="ignore")
        if name.endswith((".html", ".htm")):
            text = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", text, flags=re.I)
            text = re.sub(r"<br\s*/?>|</p>|</div>|</h\d>|</li>", "\n", text, flags=re.I)
            text = re.sub(r"<[^>]+>", "", text)
    elif name.endswith(".docx"):
        text = _docx_text(io.BytesIO(data))
    elif name.endswith(".pdf"):
        text = _pdf_text(io.BytesIO(data), strict)
    elif name.endswith(".odt"):
        import zipfile
        try:
            xml = zipfile.ZipFile(io.BytesIO(data)).read("content.xml").decode("utf-8")
            xml = re.sub(r"</text:(p|h)>", "\n", xml)
            text = re.sub(r"<[^>]+>", "", xml)
        except Exception:  # noqa: BLE001
            raise FileReadError("Файл .odt не открылся")
    elif name.endswith(".rtf"):
        text = _strip_rtf(data.decode("latin-1", errors="ignore"))
    elif name.endswith(".doc"):
        text = _doc_via_office(data, ".doc")
        if not text.strip():
            raise FileReadError("Старый формат .doc открывается только через установленный Word или LibreOffice. "
                                "Пересохрани файл в Word как .docx или PDF.")
    elif name.endswith((".jpg", ".jpeg", ".png", ".heic", ".webp", ".bmp")):
        raise FileReadError("Это картинка. Для фото и сканов нажми «Из фото».")
    else:
        if strict:
            raise FileReadError(f"Формат «{Path(name).suffix or name}» не поддерживается. Подойдут PDF, DOCX, DOC, ODT, RTF, TXT.")
        return ""
    if strict and not (text or "").strip():
        raise FileReadError("В файле не нашлось текста.")
    return text or ""


def split_chunks(text, max_chars=6000):
    """Режет текст на куски по абзацам, не разрывая блоки кода. Текст из Word, где абзацы разделены
    одним переносом строки, тоже режется по абзацам, а не уходит одним огромным куском."""
    single = "\n\n" not in text.strip() and text.count("\n") > 3
    blocks, cur, in_code = [], [], False
    for line in text.split("\n"):
        if line.strip().startswith("```"):
            in_code = not in_code
        if (not line.strip() or (single and cur and not in_code)) and not in_code:
            if cur:
                blocks.append("\n".join(cur))
                cur = []
            if line.strip():
                cur.append(line)
        else:
            cur.append(line)
    if cur:
        blocks.append("\n".join(cur))
    out = []
    for b in blocks:  # один гигантский абзац режем по предложениям
        while len(b) > max_chars:
            cut = b.rfind(". ", 0, max_chars)
            cut = cut + 1 if cut > max_chars // 2 else max_chars
            out.append(b[:cut].strip())
            b = b[cut:].strip()
        out.append(b)
    blocks = out

    chunks, buf = [], ""
    for b in blocks:
        if buf and len(buf) + len(b) > max_chars:
            chunks.append(buf)
            buf = b
        else:
            buf = f"{buf}\n\n{b}" if buf else b
    if buf:
        chunks.append(buf)
    return chunks


VERB_END = re.compile(r"(ет|ит|ют|ят|ут|ат|ял|ал|ил|ел|ла|ло|ли|ть|ться|тся|ешь|ишь|ем|им|ена|ено|ены|ана|ано|аны|ан|ен|ятся|ются)$")
BIBLIO_RE = re.compile(r"^\s*\d+[.)]\s+\S.*(\b(М|СПб|Л|Киев|Минск)\.|URL|изд\w*|\bс\.|\bС\.|\bТ\.|№|\b(19|20)\d\d\b)")
DEF_RE = re.compile(r"^\s*[-•]?\s*[A-ZА-ЯЁ0-9][\w\-/.+#]{0,24}\s+[–—-]\s+\S")
CAPTION_RE = re.compile(r"^(\s*)(Рисунок|Рис\.|Таблица|Листинг)\s+([А-ЯA-Z]?\.?\d+(?:\.\d+)*)\s*[.:–—-]\s*(.+)$")
PROTECT_HEAD_RE = re.compile(r"^\s*#{0,6}\s*(\d+(\.\d+)*\.?\s+)?((список|перечень).*(литератур|источник|сокращ|обозначен|термин)|библиограф|сокращения|обозначения и сокращения|термины и определения)", re.I)
HEAD_RE = re.compile(r"^\s*(#{1,6}\s+\S|(\d+(\.\d+)*\.?\s+[А-ЯЁA-Z])|[А-ЯЁ][А-ЯЁ ]{4,}$)")
FORMULA_RE = re.compile(r"(=|\$|\\frac|[≤≥≠±×÷√∑])")


def protected_lines(lines):
    """Строки, где тире и кавычки трогать нельзя: список литературы, сокращения, подписи."""
    mask, zone = [], False
    for line in lines:
        s = line.strip()
        if PROTECT_HEAD_RE.match(s):
            zone = True
            mask.append(True)
            continue
        if zone and s and HEAD_RE.match(s) and not BIBLIO_RE.match(s):
            zone = False
        mask.append(zone or bool(BIBLIO_RE.match(line)) or bool(CAPTION_RE.match(line)))
    return mask


def _dash_line(line):
    m = CAPTION_RE.match(line)
    if m:  # подписи по ГОСТ 7.32: «Рисунок 1 – Название»
        return f"{m.group(1)}{m.group(2)} {m.group(3)} – {m.group(4).strip()}"
    if DEF_RE.match(line) and len(re.findall(r"\s[—–-]\s", line)) == 1 and len(line) < 220 and line.count(". ") <= 1:
        return re.sub(r"\s+[—–-]\s+", " – ", line, count=1)  # «ГОСТ – государственный стандарт» в перечне сокращений
    if FORMULA_RE.search(line):  # в формулах тире это минус
        line = re.sub(r"(?<=[\w)\]}])\s+[–—]\s+(?=[\w(\[{])", " - ", line)
    line = re.sub(r"(\d)\s*[–—]\s*(\d)", r"\1-\2", line)          # диапазоны 2010-2020
    line = re.sub(r"^(\s*)[–—]\s+", r"\1- ", line)                   # маркеры списка
    line = re.sub(r":\s*[–—]\s*", ": ", line)                           # прямая речь «сказал: — Привет»
    out, pos = [], 0
    for m in re.finditer(r"\s+[–—]\s+", line):
        left = line[pos:m.start()]
        sent_start = max(left.rfind(". "), left.rfind("! "), left.rfind("? "), left.rfind("; "))
        subj = left[sent_start + 1:] if sent_start >= 0 else left
        words = subj.split()
        right = line[m.end():]
        is_def = (right.lower().startswith(("это ", "то есть ")) or
                  (0 < len(words) <= 5 and "," not in subj and not any(VERB_END.search(w.lower().strip(".,:;«»()")) for w in words[1:])
                   and not words[0].lower() in ("это", "так", "тогда", "поэтому", "но", "и", "а")))
        out.append(left + (" – " if is_def else ", "))  # в определениях «X – это Y» тире обязательно
        pos = m.end()
    out.append(line[pos:])
    line = "".join(out)
    line = re.sub(r"(?<=\w)[–—](?=\w)", "-", line)
    line = re.sub(r",\s*,", ",", line)
    return line


def fix_dashes(text):
    out, in_code = [], False
    lines = text.split("\n")
    mask = protected_lines(lines)
    for line, prot in zip(lines, mask):
        if line.strip().startswith("```"):
            in_code = not in_code
            out.append(line)
            continue
        if in_code or looks_like_code(line):
            out.append(line)
            continue
        out.append(_dash_line(line) if not prot or CAPTION_RE.match(line) else line)
    return "\n".join(out)


CODE_LINE_RE = re.compile(r"(^ {4,}\S|^\t|[A-Za-z_]\w*\([^)]*\)\s*[;:{]?\s*$|\b(print|printf|cout|Console\.Write\w*|input|scanf|cin|return|def|var|let|const|int|string|void|public|private)\b.*[(;=]|[{};]\s*$|==|!=|:=|=>|->|<<|>>)")


def looks_like_code(line):
    s = line.strip()
    return bool(s) and bool(CODE_LINE_RE.search(line)) and not re.search(r"[а-яё]{4,}\s+[а-яё]{4,}\s+[а-яё]{4,}", re.sub(r"[\"«][^\"»]*[\"»]", "", s), re.I)


STAMPS = [
    ("длинное тире «—»", r"—"),
    ("среднее тире «–»", r"–"),
    ("важно/стоит/следует отметить", r"\b(важно|стоит|следует|необходимо|нужно) (отметить|подчеркнуть|сказать)"),
    ("в заключение / подводя итог", r"\b(в заключение|подводя итог\w*|в завершение)"),
    ("неотъемлемый", r"\bнеотъемлем\w*"),
    ("ключевой", r"\bключев\w*(?!\s+(пол|атрибут|слов|кадр|точк|ставк|значени))"),
    ("погрузиться", r"\bпогру(зи|жа)\w*"),
    ("многогранный", r"\bмногогранн\w*"),
    ("ландшафт", r"\bландшафт\w*"),
    ("играет важную/ключевую роль", r"\bигра\w* (важную|ключевую|значительную|огромную) роль"),
    ("в современном мире / на сегодняшний день", r"\b(в современном мире|на сегодняшний день|в наше время|в эпоху)"),
    ("данный", r"\bданн(ый|ая|ое|ые|ого|ой|ых|ым|ыми|ом|ую)\b"),
    ("является", r"\bявля(ется|ются)\b"),
    ("осуществлять", r"\bосуществл\w*"),
    ("представляет собой", r"\bпредставля\w* собой"),
    ("широкий спектр", r"\bширок\w* спектр\w*"),
    ("открывает новые возможности", r"\bоткрыва\w* (новые )?возможност\w*"),
    ("таким образом", r"\bтаким образом\b"),
    ("кроме того / более того", r"\b(кроме того|более того)\b"),
    ("немаловажный", r"\bнемаловажн\w*"),
]


# обычный научный язык: показываем, но почти не учитываем в оценке
SOFT_STAMPS = {"данный", "является", "осуществлять", "представляет собой", "таким образом", "кроме того / более того",
               "длинное тире «—»", "среднее тире «–»"}
SOFT_WEIGHT = 0.25


def find_stamps(text):
    res = []
    low = text.lower()
    for label, pat in STAMPS:
        ms = list(re.finditer(pat, low))
        if ms:
            examples = []
            for m in ms[:3]:
                a, b = max(0, m.start() - 40), min(len(text), m.end() + 40)
                examples.append("…" + text[a:b].replace("\n", " ") + "…")
            res.append({"label": label, "count": len(ms), "examples": examples, "soft": label in SOFT_STAMPS})
    res.sort(key=lambda r: (r.get("soft", False), -r["count"]))
    return res


def weighted_hits(items):
    return round(sum(r["count"] * (SOFT_WEIGHT if r.get("soft") else 1) for r in items), 1)


def find_spans(text):
    low = text.lower()
    spans = []
    for label, pat in STAMPS:
        for m in re.finditer(pat, low):
            spans.append([m.start(), m.end(), label])
    spans.sort()
    out, last = [], -1
    for s in spans:
        if s[0] >= last:
            out.append(s)
            last = s[1]
    return out


def stamp_score(text):
    words = max(1, len(text.split()))
    hits = weighted_hits(find_stamps(text))
    return hits, round(hits * 1000 / words, 1)


def short_hash(s):
    return hashlib.md5(s.encode("utf-8"), usedforsecurity=False).hexdigest()[:8]


WIN_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


def slugify(s, limit=80):
    s = (s or "").replace("C#", "C Sharp").replace("c#", "c sharp").replace("C++", "C plus plus").replace("c++", "c plus plus")
    s = re.sub(r"[^\w\-. ]", "", s, flags=re.UNICODE).strip(" .")
    s = re.sub(r"\s+", " ", s)
    if len(s) > limit:  # режем по границе слова, а не посреди
        cut = s[:limit].rsplit(" ", 1)[0]
        s = cut if len(cut) >= limit * 0.6 else s[:limit]
    s = s.strip(" .")
    if s.split(".")[0].lower() in WIN_RESERVED:
        s = "_" + s
    return s or ("work-" + short_hash(str(time.time())))


# ---------- фильтр стиля: стоп-слова и замены ----------
DEFAULT_BANNED = """важно отметить
стоит отметить
следует отметить
следует подчеркнуть
необходимо подчеркнуть
в заключение
подводя итог
подводя итоги
неотъемлемый
ключевой
погрузиться
многогранный
ландшафт
играет важную роль
играет ключевую роль
в современном мире
на сегодняшний день
в наше время
в эпоху
широкий спектр
открывает новые возможности
давайте рассмотрим
давайте разберёмся
революционный
беспрецедентный
незаменимый
инновационный подход
не просто, а
является неотъемлемой частью
в мире, где
трансформирует
бесшовный
синергия
комплексный подход
представляет собой
осуществлять
немаловажный
в рамках данной работы"""

DEFAULT_REPLACEMENTS = """важно отметить, что =>
стоит отметить, что =>
следует отметить, что =>
необходимо отметить, что =>
стоит подчеркнуть, что =>
на сегодняшний день => сегодня
в рамках данной работы => в этой работе
данный => этот
данная => эта
данное => это
данного => этого
данной => этой
данном => этом
данную => эту"""

DEFAULT_FILTER = {
    "banned": DEFAULT_BANNED, "replacements": DEFAULT_REPLACEMENTS, "rules": "",
    "fix_dashes": True, "quotes": True, "yo": False, "emoji": True, "markdown": True, "auto_apply": True,
}

EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF\U00002700-\U000027BF\U0001F000-\U0001F2FF\U00002600-\U000026FF️]")


def banned_list(f):
    return [x.strip() for x in (f.get("banned") or "").splitlines() if x.strip() and not x.strip().startswith("#")]


def replacement_list(f):
    out = []
    for line in (f.get("replacements") or "").splitlines():
        if "=>" not in line or line.strip().startswith("#"):
            continue
        a, b = line.split("=>", 1)
        if a.strip():
            out.append((a.strip(), b.strip()))
    return out


def _apply_replacements(text, reps):
    for src, dst in reps:
        pat = re.compile(r"(?<![\wё])" + re.escape(src) + r"(?![\wё])", re.I)

        def repl(m, dst=dst):
            orig = m.group(0)
            if not dst:
                return "\x00"  # маркер: следующую букву сделать заглавной, если это начало предложения
            if len(orig) > 1 and orig.isupper():
                return dst.upper()
            return dst[0].upper() + dst[1:] if orig[:1].isupper() else dst
        text = pat.sub(repl, text)

    def cap(m):
        before, letter = m.group(1), m.group(2)
        start = before == "" or re.search(r"[.!?]\s*$|\n\s*$|^\s*$", before) is not None
        return before + (letter.upper() if start else letter)
    # «Важно отметить, что система ...» -> «Система ...»
    text = re.sub(r"(^|[^\x00]*?)\x00\s*(\w?)", lambda m: cap(m), text, flags=re.M)
    return text.replace("\x00", "")


def _quotes(t):
    out = []
    for line in t.split("\n"):
        if looks_like_code(line):
            out.append(line)
            continue
        parts = re.split(r"(`[^`\n]*`)", line)  # в `коде` кавычки не трогаем
        for i in range(0, len(parts), 2):
            p = re.sub(r"[“„]([^”“\n]+)”", r"«\1»", parts[i])
            parts[i] = re.sub(r'(?<![\w=(\[,])"([^"\n]{1,200}?)"(?![\w)\]])', r"«\1»", p)
        out.append("".join(parts))
    return "\n".join(out)


def apply_filter(text, f=None, sources=False):
    """Локальная чистка текста после генерации. Код, список литературы, сокращения и подписи не трогает."""
    f = {**DEFAULT_FILTER, **(f or {})}
    reps = replacement_list(f)
    out, buf, in_code = [], [], False

    def clean_block(t, prot):
        if reps and not prot:
            t = _apply_replacements(t, reps)
        if f.get("markdown"):
            t = re.sub(r"\*\*(.+?)\*\*", r"\1", t)
            t = re.sub(r"__(.+?)__", r"\1", t)
        if f.get("emoji"):
            t = EMOJI_RE.sub("", t)
        if not prot:
            t = "\n".join(l if looks_like_code(l) else re.sub(r"(?<=\S) {2,}(?=\S)", " ", re.sub(r"[ \t]+([.,!?;:])(?=\s|$)", r"\1", l))
                          for l in t.split("\n"))
            if f.get("quotes"):
                t = _quotes(t)
        if f.get("yo"):
            t = t.replace("ё", "е").replace("Ё", "Е")
        return t

    def flush():
        if not buf:
            return
        lines = list(buf)
        buf.clear()
        mask = [True] * len(lines) if sources else protected_lines(lines)
        i = 0
        chunks = []
        while i < len(lines):  # группируем подряд идущие защищённые и обычные строки
            j = i
            while j < len(lines) and mask[j] == mask[i]:
                j += 1
            chunks.append(clean_block("\n".join(lines[i:j]), mask[i]))
            i = j
        t = "\n".join(chunks)
        if f.get("fix_dashes") and not sources:
            t = fix_dashes(t)
        elif f.get("fix_dashes"):  # в списке источников приводим только подписи
            t = "\n".join(_dash_line(l) if CAPTION_RE.match(l) else l for l in t.split("\n"))
        out.append(t)

    for line in text.split("\n"):
        if line.strip().startswith("```"):
            if not in_code:
                flush()
                in_code = True
            else:
                in_code = False
            out.append(line)
            continue
        if in_code:
            out.append(line)
        else:
            buf.append(line)
    flush()
    return "\n".join(out)


STEM_END = re.compile(r"(ыми|ими|ого|его|ому|ему|ая|яя|ое|ее|ые|ие|ый|ий|ой|ую|юю|ов|ев|ам|ям|ах|ях|ом|ем|ы|и|а|я|о|е|у|ю|ь|й)$")


def phrase_pattern(phrase):
    """Стоп-фраза с любыми окончаниями: «инновационный» ловит и «инновационные», и «инновационного»."""
    words = []
    for w in phrase.lower().split():
        w = w.strip(",.;:")
        if not w:
            continue
        stem = STEM_END.sub("", w) if len(w) > 4 else w
        if len(stem) < 3:
            stem = w
        words.append(re.escape(stem) + (r"[\wё]*" if stem != w or len(w) > 4 else ""))
    return r"(?<![\wё])" + r"[\s,]+(?:[\wё]+[\s,]+){0,3}?".join(words) if " а" in phrase or "," in phrase else \
        r"(?<![\wё])" + r"\s+".join(words)


def find_stamps_custom(text, f=None):
    """Встроенные штампы плюс свой список стоп-слов из настроек."""
    res = find_stamps(text)
    low = text.lower()
    known = {r["label"] for r in res}
    for phrase in banned_list(f or {}):
        p = phrase.lower()
        if p in known:
            continue
        ms = list(re.finditer(phrase_pattern(p), low))
        if ms:
            ex = ["…" + text[max(0, m.start() - 40):m.end() + 40].replace("\n", " ") + "…" for m in ms[:3]]
            res.append({"label": phrase, "count": len(ms), "examples": ex})
    res.sort(key=lambda r: -r["count"])
    return res


def find_spans_custom(text, f=None):
    spans = find_spans(text)
    low = text.lower()
    for phrase in banned_list(f or {}):
        for m in re.finditer(phrase_pattern(phrase.lower()), low):
            spans.append([m.start(), m.end(), phrase])
    spans.sort()
    out, last = [], -1
    for s in spans:
        if s[0] >= last:
            out.append(s)
            last = s[1]
    return out


# ---------- требования журнала к оформлению ----------
_NUM = r"(\d{1,2}(?:[.,]\d{1,2})?)"


def _f(v):
    return float(v.replace(",", "."))


def parse_format_req(text):
    """Достаёт из требований журнала шрифт, кегль, интервал, поля и абзацный отступ. Чего нет в тексте, того нет и в ответе."""
    t = " ".join((text or "").lower().replace("ё", "е").split())
    out = {}
    for name in ("times new roman", "arial", "calibri", "cambria", "georgia", "pt serif"):
        if name in t:
            out["font"] = " ".join(w.capitalize() if w not in ("new",) else "New" for w in name.split()).replace("Pt ", "PT ")
            break
    m = re.search(r"(?:кегль|размер шрифта|шрифт[а-я]*)[^.;]{0,40}?\b(1[0-6]|9)\s*(?:пт|pt|п\.|-?м|\b)", t)
    if m:
        out["size"] = float(m.group(1))
    m = re.search(r"интервал[а-я]*[^.;]{0,30}?(одинарн|полуторн|двойн|" + _NUM + r")", t)
    if m:
        w = m.group(1)
        v = 1.0 if w.startswith("один") else 1.5 if w.startswith("полутор") else 2.0 if w.startswith("двой") else _f(w)
        if 1 <= v <= 3:
            out["spacing"] = v
    unit = lambda v, u: _f(v) * (10 if u.startswith("с") else 1)  # noqa: E731
    m = re.search(r"пол[яей][^.;]{0,30}?(?:все|со всех сторон|по)?\s*" + _NUM + r"\s*(мм|см)", t)
    if m and not re.search(r"(верхн|нижн|лев|прав)[а-я]*\s*[-:–]?\s*" + _NUM, t[m.start():m.start() + 60]):
        v = unit(m.group(1), m.group(2))
        if 5 <= v <= 40:
            out.update(left=v, right=v, top=v, bottom=v)
    for key, root in (("top", "верхн"), ("bottom", "нижн"), ("left", "лев"), ("right", "прав")):
        m = re.search(root + r"[а-я]*(?:\s+поле)?\s*[-:–]?\s*" + _NUM + r"\s*(мм|см)", t)
        if m:
            v = unit(m.group(1), m.group(2))
            if 5 <= v <= 40:
                out[key] = v
    roots = {"верхн": "top", "нижн": "bottom", "лев": "left", "прав": "right"}
    for m in re.finditer(r"(верхн|нижн|лев|прав)[а-я]*\s+и\s+(верхн|нижн|лев|прав)[а-я]*(?:\s+пол[яе])?\s*[-:–]?\s*(?:по\s+)?" + _NUM + r"\s*(мм|см)", t):
        v = unit(m.group(3), m.group(4))
        if 5 <= v <= 40:
            out[roots[m.group(1)]] = out[roots[m.group(2)]] = v
    m = re.search(r"(?:абзацн[а-я]* отступ|отступ перв[а-я]* строки|красн[а-я]* строк[а-я]*)[^.;]{0,20}?" + _NUM + r"\s*(см|мм)?", t)
    if m:
        v = _f(m.group(1)) / (10 if (m.group(2) or "").startswith("м") else 1)
        if 0 <= v <= 2.5:
            out["indent"] = v
    return out


# ---------- DOC-02: город и год на титульнике ----------
CITY_SMALL = {"на", "под", "де", "ла", "ле", "дю", "у", "в"}


def fix_city(city):
    """«уФА» -> «Уфа», «ростов-на-дону» -> «Ростов-на-Дону». Город, введённый нормально, не трогаем.
    Сокращения вуза здесь не обрабатываются: их регистр сохраняется как введён."""
    c = re.sub(r"\s+", " ", (city or "").strip()).strip(" ,.")
    if not c or c.startswith("["):
        return c

    def ok_word(w):
        return w[:1].isupper() and (w[1:].islower() or not w[1:])
    parts = re.split(r"(\s|-)", c)
    words = [w for w in parts if w and w not in (" ", "-")]
    if all(ok_word(w) or w.lower() in CITY_SMALL and w.islower() for w in words):
        return c
    out = []
    for i, w in enumerate(parts):
        if not w or w in (" ", "-"):
            out.append(w)
        elif w.lower() in CITY_SMALL and i > 0:
            out.append(w.lower())
        else:
            out.append(w[:1].upper() + w[1:].lower())
    return "".join(out)


def city_year(city, year, comma=False):
    """Строка внизу титульника. По ГОСТ 7.32 «Уфа 2026»; с comma=True «Уфа, 2026», если так требует вуз."""
    c, y = fix_city(city), str(year or "").strip()
    return (f"{c}, {y}" if comma else f"{c} {y}") if c and y else (c or y)


END_OK_RE = re.compile(r"[.!?…»)\]\"':;]\s*$")


def ends_complete(text):
    """Текст кончается законченной мыслью: знак конца предложения, строка списка или таблицы, заголовок,
    закрытый блок кода, место под рисунок. Иначе считаем, что он оборван."""
    t = (text or "").rstrip()
    if not t:
        return True
    last = t.splitlines()[-1].strip()
    if t.endswith("```") or last.startswith(("|", "#", "-", "*", "•", "[")) or re.match(r"^\d+[.)]\s", last):
        return bool(END_OK_RE.search(last)) or last.startswith(("|", "#", "[")) or len(last) < 120
    return bool(END_OK_RE.search(t))
