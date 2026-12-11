"""Обёртка над API: Anthropic (официальный и совместимые шлюзы) или OpenAI-совместимый шлюз."""
import json
import re

import contextvars
import time as _time

import anthropic
import httpx


class GatewayError(Exception):
    def __init__(self, status, text):
        super().__init__(f"{status}: {text[:300]}")
        self.status, self.text = status, text

MODELS = {
    "Claude Sonnet 5.5 (баланс цены и качества)": "claude-sonnet-5-5",
    "Claude Opus 5.5 (лучшее качество, дороже)": "claude-opus-5-5",
    "Claude Haiku 5.5 (быстро и дёшево)": "claude-haiku-5-5",
}


class LLM:
    def __init__(self, api_key, model, usage, proxy="", base_url="", api_format="anthropic"):
        self.api_format = api_format
        self.api_key, self.base_url, self.proxy = api_key, base_url, proxy
        # новые версии библиотеки шлют ключ как Bearer; многие шлюзы ждут x-api-key, поэтому отправляем оба
        kwargs = {"api_key": api_key, "max_retries": 3, "timeout": 600, "default_headers": {"x-api-key": api_key}}
        if proxy:
            kwargs["http_client"] = httpx.Client(proxy=proxy, timeout=600)
        if base_url:
            kwargs["base_url"] = base_url
        self.client = anthropic.Anthropic(**kwargs)
        self.model = model
        self.usage = usage  # общий счётчик токенов за сессию
        self.truncated = False
        self.on_usage = None  # колбэк учёта расхода: (модель, вход, выход, из кэша, в кэш, поисков)

    # ---------- OpenAI-совместимый шлюз ----------
    def _openai_url(self):
        return openai_url(self.base_url)

    def _openai_stream(self, system, prompt, max_tokens):
        sys_text = "\n\n".join(x for x in system if x) if isinstance(system, (tuple, list)) else system
        msgs = [{"role": "system", "content": sys_text}]
        for m in (prompt if isinstance(prompt, list) else [{"role": "user", "content": prompt}]):
            c = m["content"]
            if isinstance(c, list):  # картинки в формате Anthropic переводим в формат OpenAI
                conv = []
                for b in c:
                    if b.get("type") == "image":
                        src = b["source"]
                        conv.append({"type": "image_url", "image_url": {"url": f"data:{src['media_type']};base64,{src['data']}"}})
                    else:
                        conv.append({"type": "text", "text": b.get("text", "")})
                c = conv
            msgs.append({"role": m["role"], "content": c})
        body = {"model": self.model, "messages": msgs, "max_tokens": max_tokens, "stream": True,
                "stream_options": {"include_usage": True}}
        client = httpx.Client(proxy=self.proxy or None, timeout=httpx.Timeout(600, connect=30))
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        try:
            for attempt in range(2):
                with client.stream("POST", self._openai_url(), headers=headers, json=body) as r:
                    if r.status_code >= 400:
                        text = r.read().decode("utf-8", "ignore")
                        if attempt == 0 and r.status_code == 400 and "stream_options" in text:
                            body.pop("stream_options", None)  # некоторые шлюзы не знают этот параметр
                            continue
                        raise GatewayError(r.status_code, text)
                    inp = out = 0
                    for line in r.iter_lines():
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        try:
                            j = json.loads(data)
                        except ValueError:
                            continue
                        if j.get("usage"):
                            inp = j["usage"].get("prompt_tokens", inp) or inp
                            out = j["usage"].get("completion_tokens", out) or out
                        if is_cancelled():
                            raise Cancelled("Остановлено")
                        for ch in j.get("choices") or []:
                            piece = (ch.get("delta") or {}).get("content")
                            if piece:
                                yield piece
                            if ch.get("finish_reason") == "length":
                                self.truncated = True
                    self._track_numbers(inp, out, 0, 0, 0)
                    return
        finally:
            client.close()

    MAX_CONTINUE = 3  # сколько раз дописываем оборванный ответ

    def stream(self, system, prompt, max_tokens=8000, mark=True):
        """Если модель задачи недоступна (нет у шлюза, опечатка), один раз повторяем на основной модели.
        Ответ упёрся в лимит: модель сама дописывает с места обрыва (до MAX_CONTINUE раз), куски склеиваются
        без повторов. Только если и это не помогло, в конце идёт служебная метка «ОБРЕЗАНО».
        Нажали «Остановить» или шлюз не прислал статистику: расход всё равно записывается, по оценке."""
        started, sent = False, 0
        self._tracked = False
        self.continued = 0
        got = []
        try:
            try:
                for piece in self._stream_once(system, prompt, max_tokens):
                    started = True
                    sent += len(piece)
                    got.append(piece)
                    yield piece
            except Exception as e:  # noqa: BLE001
                fb = getattr(self, "fallback_model", "")
                if started or not fb or fb == self.model or not _is_model_error(e):
                    raise
                self.fell_back = f"{self.model} недоступна, использована {fb}"
                self.model = fb
                for piece in self._stream_once(system, prompt, max_tokens):
                    sent += len(piece)
                    got.append(piece)
                    yield piece
            # автодописывание: пользователь видит, что текст просто продолжается
            while self.truncated and getattr(self, "auto_continue", True) and self.continued < self.MAX_CONTINUE:
                self.continued += 1
                for piece in self.continue_from(system, prompt, "".join(got), max_tokens):
                    sent += len(piece)
                    got.append(piece)
                    yield piece
            if mark and self.truncated:
                yield "\n\n[[ОБРЕЗАНО: ответ упёрся в лимит длины, конец может быть потерян. Проверь его или попроси дописать]]"
        finally:
            if not self._tracked and (sent or started):
                inp = int(len(json.dumps(system, ensure_ascii=False) + json.dumps(prompt, ensure_ascii=False)) / 3.2)
                self.estimated = True
                self._track_numbers(inp, int(sent / 3.0), 0, 0, 0)

    pdf_resolver = None  # сервер ставит функцию id -> (pdf в base64 или None, текст методички)
    NO_DOCS = set()  # адреса шлюзов, которые не принимают PDF-документы и цитаты: шлём текст

    def _attach_pdf(self, system, prompt):
        """Метки ⟦PDF:id⟧ в системном промпте: вынимаем их и кладём PDF документами в первое сообщение.
        Шлюз OpenAI или PDF пропал: вместо документа вставляем текст."""
        sys_text = "\n\n".join(system) if isinstance(system, (tuple, list)) else system
        marks = list(dict.fromkeys(re.findall(r"⟦PDF:(\w+)⟧", sys_text or "")))
        if not marks:
            return system, prompt
        docs, repl = [], {}
        for pid in marks:
            b64, text = (LLM.pdf_resolver(pid) if LLM.pdf_resolver else (None, ""))
            if b64 and self.api_format != "openai" and self.base_url not in LLM.NO_DOCS:
                repl[pid] = ""
                docs.append({"type": "document", "title": "Методичка", "source": {"type": "base64", "media_type": "application/pdf", "data": b64}})
            else:
                repl[pid] = f"<материал>\n{text}\n</материал>"

        def fix(t):
            for pid, r in repl.items():
                t = t.replace(f"⟦PDF:{pid}⟧", r)
            return t
        system = tuple(fix(x) for x in system) if isinstance(system, (tuple, list)) else fix(system)
        if not docs:
            return system, prompt
        docs[-1]["cache_control"] = {"type": "ephemeral"}  # документы одинаковы между запросами: кэшируются
        msgs = [dict(x) for x in (prompt if isinstance(prompt, list) else [{"role": "user", "content": prompt}])]
        first = msgs[0]
        content = first["content"] if isinstance(first["content"], list) else [{"type": "text", "text": first["content"]}]
        first["content"] = docs + list(content)
        return system, msgs

    def continue_from(self, system, prompt, so_far, max_tokens=8000):
        """Продолжение оборванного ответа: прошлый ответ уходит как реплика ассистента, просьба продолжить как
        новая реплика пользователя. Начало продолжения, повторяющее хвост, отрезается (склейка без дублей)."""
        msgs = list(prompt) if isinstance(prompt, list) else [{"role": "user", "content": prompt}]
        tail = so_far.rstrip()
        msgs += [{"role": "assistant", "content": tail or "..."},
                 {"role": "user", "content": "Ответ оборвался на полуслове. Продолжи ровно с места обрыва: без повторов, "
                                             "без вступлений и пояснений, в том же стиле и формате. Последние слова: «"
                                             + tail[-160:] + "»"}]
        buf, head_done = "", False
        for piece in self._stream_once(system, msgs, max_tokens):
            if head_done:
                yield piece
                continue
            buf += piece
            if len(buf) >= 320:  # набрали достаточно, чтобы найти и отрезать повтор хвоста
                head_done = True
                yield glue_overlap(so_far, buf)
        if not head_done and buf:
            yield glue_overlap(so_far, buf)

    def _stream_once(self, system, prompt, max_tokens=8000, extra=None):
        started = False
        try:
            for piece in self._stream_core(system, prompt, max_tokens, extra):
                started = True
                yield piece
        except anthropic.BadRequestError as e:
            # шлюз (например OctavApi) может не знать PDF-документы: один раз запоминаем и повторяем с текстом
            if started or self.base_url in LLM.NO_DOCS or not self.base_url or not re.search(r"document|pdf|citation", str(e), re.I):
                raise
            LLM.NO_DOCS.add(self.base_url)
            yield from self._stream_core(system, prompt, max_tokens, extra)

    def _stream_core(self, system, prompt, max_tokens=8000, extra=None):
        self.truncated = False
        system, prompt = self._attach_pdf(system, prompt)
        if self.api_format == "openai":
            yield from self._openai_stream(system, prompt, max_tokens)
            return
        if isinstance(system, (tuple, list)):
            # (общая часть, изменяемая часть): общая кэшируется между запросами, например методичка в пакете лаб
            static, dynamic = system
            sys_blocks = [{"type": "text", "text": static, "cache_control": {"type": "ephemeral"}}]
            if dynamic.strip():
                sys_blocks.append({"type": "text", "text": dynamic})
        else:
            sys_blocks = [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]
        with self.client.messages.stream(
            model=self.model,
            max_tokens=max_tokens,
            system=sys_blocks,
            messages=prompt if isinstance(prompt, list) else [{"role": "user", "content": prompt}],
            **({"extra_body": extra} if extra else {}),
        ) as s:
            for text in s.text_stream:
                if is_cancelled():
                    raise Cancelled("Остановлено")
                yield text
            msg = s.get_final_message()
        self._track(msg.usage)
        if msg.stop_reason == "max_tokens":
            self.truncated = True

    # новый поиск отсеивает выдачу кодом до того, как она попадёт в контекст, и умеет читать страницы целиком (web_fetch);
    # старые модели и часть шлюзов его не знают, тогда один раз откатываемся на базовый поиск и запоминаем это
    SEARCH_NEW = [{"type": "web_search_20260318", "name": "web_search"},
                  {"type": "web_fetch_20260318", "name": "web_fetch", "max_uses": 4, "max_content_tokens": 30000}]
    SEARCH_OLD = [{"type": "web_search_20250305", "name": "web_search"}]
    OLD_SEARCH = set()  # (адрес, модель), где новый поиск не принят

    def search_stream(self, system, prompt, max_tokens=8000, max_uses=6):
        """Запрос с веб-поиском Claude. В конце добавляет список найденных и прочитанных ссылок."""
        if self.api_format == "openai":
            raise GatewayError(400, "web search: поиск в интернете работает только в формате Anthropic")
        key = (self.base_url, self.model)
        modern = key not in LLM.OLD_SEARCH and getattr(self, "search_mode", "auto") != "basic"
        started = False
        try:
            for piece in self._search_once(system, prompt, max_tokens, max_uses, modern):
                started = True
                yield piece
        except anthropic.BadRequestError as e:
            if not modern or started or not re.search(r"web_search|web_fetch|tool|allowed_callers|code_execution|20260", str(e), re.I):
                raise
            LLM.OLD_SEARCH.add(key)
            self.search_fallback = True
            yield from self._search_once(system, prompt, max_tokens, max_uses, False)

    def _search_once(self, system, prompt, max_tokens, max_uses, modern):
        tools = [dict(t) for t in (self.SEARCH_NEW if modern else self.SEARCH_OLD)]
        tools[0]["max_uses"] = max_uses
        messages = [{"role": "user", "content": prompt}]
        sources = {}
        final = []
        for _ in range(6):  # pause_turn: сервер может прервать длинный поиск, продолжаем
            # SRC-02 бэклога: текст модели перед поиском («I'll search for real sources now», «Сейчас поищу») в работу
            # не идёт. Текстовые блоки копятся, и любой следующий за ними поиск их сбрасывает: остаётся только ответ
            held, cur = [], None
            with self.client.messages.stream(
                model=self.model, max_tokens=max_tokens,
                system=[{"type": "text", "text": system}],
                tools=tools, messages=messages,
            ) as s:
                for ev in s:
                    if is_cancelled():
                        raise Cancelled("Остановлено")
                    et = getattr(ev, "type", "")
                    if et == "content_block_start":
                        bt = getattr(ev.content_block, "type", "")
                        if bt != "text":
                            held = []
                        cur = [] if bt == "text" else None
                    elif et == "content_block_delta" and cur is not None and getattr(ev.delta, "type", "") == "text_delta":
                        cur.append(ev.delta.text)
                    elif et == "content_block_stop" and cur is not None:
                        held.append("".join(cur))
                        cur = None
                msg = s.get_final_message()
            final = held
            self._track(msg.usage)
            for b in msg.content:
                t = getattr(b, "type", "")
                c = getattr(b, "content", None)
                if t == "web_search_tool_result" and isinstance(c, list):
                    for r in c:
                        url = getattr(r, "url", "")
                        if url and url not in sources:
                            sources[url] = getattr(r, "title", "") or url
                elif t == "web_fetch_tool_result" and c is not None and getattr(c, "url", ""):
                    doc = getattr(c, "content", None)
                    sources.setdefault(c.url, (getattr(doc, "title", "") or c.url) + " (прочитано целиком)")
            if msg.stop_reason != "pause_turn":
                break
            messages = messages + [{"role": "assistant", "content": [b.model_dump(exclude_none=True) for b in msg.content]}]
        answer = tu_strip_service("".join(final))
        if answer:
            yield answer
        if sources:
            yield "\n\n=== ИСТОЧНИКИ ===\n" + "\n".join(f"{t} | {u}" for u, t in list(sources.items())[:15])

    # ---------- ответ строго по JSON-схеме ----------
    NO_SCHEMA = set()

    def complete_json(self, system, prompt, schema, max_tokens=8000):
        """JSON по схеме через ограниченную генерацию (structured outputs): лишней запятой не бывает.
        Шлюз или модель не умеют: обычный ответ и терпеливый разбор."""
        key = (self.api_format, self.base_url, self.model)
        if self.api_format == "anthropic" and key not in LLM.NO_SCHEMA:
            try:
                try:
                    text = "".join(self._stream_once(system, prompt, max_tokens,
                                                     extra={"output_config": {"format": {"type": "json_schema", "schema": schema}}}))
                except Exception as e:  # noqa: BLE001
                    fb = getattr(self, "fallback_model", "")
                    if not fb or fb == self.model or not _is_model_error(e):
                        raise
                    self.fell_back = f"{self.model} недоступна, использована {fb}"  # резерв задан явно, причина в журнале
                    self.model = fb
                    text = "".join(self._stream_once(system, prompt, max_tokens,
                                                     extra={"output_config": {"format": {"type": "json_schema", "schema": schema}}}))
                self.json_strict = True
                return json.loads(text)
            except anthropic.BadRequestError as e:
                if not re.search(r"output_config|json_schema|format|schema|structured", str(e), re.I):
                    raise
                LLM.NO_SCHEMA.add(key)
            except ValueError:
                pass  # обрезанный ответ: ниже повтор обычным способом
        self.json_strict = False
        text = self.complete(system, prompt + "\n\nОтветь только JSON, без пояснений.", max_tokens)
        if re.match(r"^\s*SKIP\b", text) and "{" not in text:
            return {"type": "skip"}
        return loose_json(text)

    # ---------- документ с цитатами (чек-лист по методичке) ----------
    def cite(self, system, doc_text, title, prompt, max_tokens=6000, pdf_b64=None):
        """Ответ по документу с дословными цитатами. Возвращает [(текст, [цитаты])].
        Для OpenAI-шлюза цитат нет: один кусок со всем ответом."""
        if self.api_format == "openai" or self.base_url in LLM.NO_DOCS:
            return [(self.complete(system, f"Документ «{title}»:\n{doc_text}\n\n{prompt}", max_tokens), [])]
        try:
            return self._cite(system, doc_text, title, prompt, max_tokens, pdf_b64)
        except anthropic.BadRequestError as e:
            if not self.base_url or not re.search(r"document|pdf|citation", str(e), re.I):
                raise
            LLM.NO_DOCS.add(self.base_url)
            return [(self.complete(system, f"Документ «{title}»:\n{doc_text}\n\n{prompt}", max_tokens), [])]

    def _cite(self, system, doc_text, title, prompt, max_tokens, pdf_b64):
        if pdf_b64:
            doc = {"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": pdf_b64}}
        else:
            doc = {"type": "document", "source": {"type": "text", "media_type": "text/plain", "data": doc_text}}
        doc.update(title=title[:200], citations={"enabled": True}, cache_control={"type": "ephemeral"})
        content = [doc, {"type": "text", "text": prompt}]
        with self.client.messages.stream(model=self.model, max_tokens=max_tokens,
                                         system=[{"type": "text", "text": system}],
                                         messages=[{"role": "user", "content": content}]) as s:
            for _ in s.text_stream:
                if is_cancelled():
                    raise Cancelled("Остановлено")
            msg = s.get_final_message()
        self._track(msg.usage)
        self.truncated = msg.stop_reason == "max_tokens"
        out = []
        for b in msg.content:
            if getattr(b, "type", "") != "text":
                continue
            cites = [getattr(c, "cited_text", "") for c in (getattr(b, "citations", None) or []) if getattr(c, "cited_text", "")]
            out.append((b.text, cites))
        return out

    def _track(self, u):
        inp, out = u.input_tokens or 0, u.output_tokens or 0
        cr = getattr(u, "cache_read_input_tokens", 0) or 0
        cw = getattr(u, "cache_creation_input_tokens", 0) or 0
        stu = getattr(u, "server_tool_use", None)
        web = (getattr(stu, "web_search_requests", 0) or 0) if stu else 0  # чтение страниц (web_fetch) отдельно не оплачивается
        self._track_numbers(inp, out, cr, cw, web)

    def _track_numbers(self, inp, out, cr, cw, web):
        if not (inp or out or cr or cw):
            return  # шлюз не прислал статистику: stream() посчитает по оценке
        self._tracked = True
        self.usage["input"] += inp
        self.usage["output"] += out
        self.usage["cache_read"] += cr
        self.usage["cache_write"] += cw
        if self.on_usage:
            try:
                self.on_usage(self.model, inp, out, cr, cw, web)
            except Exception:  # noqa: BLE001
                pass

    def complete(self, system, prompt, max_tokens=8000):
        """Ответ целиком, без служебных меток. Обрезан ли он, смотри в self.truncated."""
        return "".join(self.stream(system, prompt, max_tokens, mark=False))


def loose_json(text):
    """Достаёт JSON из ответа без схемы: блок ```json, лишние запятые, «умные» кавычки, текст вокруг."""
    t = (text or "").strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", t)
    if m:
        t = m.group(1)
    starts = [i for i in (t.find("{"), t.find("[")) if i >= 0]
    if starts:
        st = min(starts)
        end = max(t.rfind("}"), t.rfind("]"))
        t = t[st:end + 1]
    for attempt in range(3):
        try:
            return json.loads(t)
        except ValueError:
            if attempt == 0:
                t = re.sub(r",\s*([}\]])", r"\1", t).replace("“", '"').replace("”", '"')
            elif attempt == 1:
                t = re.sub(r"//[^\n]*", "", t)
    return json.loads(t)


# «Остановить» в окне: id запроса приходит в заголовке, отмена отмечается здесь, и генерация обрывается на сервере,
# даже если это не поток (схема, распознавание фото, черновик перед стилизацией)
REQ = contextvars.ContextVar("req_id", default="")
CANCELLED = {}


class Cancelled(Exception):
    pass


def cancel(req_id):
    if req_id:
        CANCELLED[req_id] = _time.time()
        for k, t in list(CANCELLED.items()):
            if _time.time() - t > 3600:
                CANCELLED.pop(k, None)


def is_cancelled():
    rid = REQ.get()
    return bool(rid) and rid in CANCELLED


def glue_overlap(so_far, cont):
    """Продолжение без дублей: если модель начала с повтора конца уже написанного, повтор отрезается.
    Пробел добавляется, только когда прошлый кусок кончился знаком препинания, а новый начинается с буквы."""
    tail = so_far.rstrip()
    c2 = cont.lstrip()
    for k in range(min(len(tail), len(c2), 300), 3, -1):
        if tail.endswith(c2[:k]):
            cont = c2[k:]
            break
    if so_far[-1:].isspace():
        return cont.lstrip(" ")
    if so_far[-1:] in tuple(".!?:;,»)") and cont[:1].isalnum():
        return " " + cont
    return cont


def _is_model_error(e):
    t = str(e).lower()
    if isinstance(e, anthropic.NotFoundError):
        return True
    # повтор на запасной модели только когда модель и правда не найдена, а не при любой ошибке со словом «model»
    unknown = re.search(r"(model\S*\s+(not found|does not exist|is not available|not supported|unknown)|unknown model|invalid model|no such model|model_not_found)", t)
    if isinstance(e, GatewayError) and (e.status == 404 or unknown):
        return True
    if isinstance(e, anthropic.BadRequestError) and unknown:
        return True
    return False


SERVICE_RE = re.compile(
    r"^\s*(?:I['’]ll|I will|I'm going to|Let me|Now (?:I|let)|I need to|I['’]ve|I have (?:found|searched|gathered)|Based on (?:my|the) "
    r"(?:search|research|results)|Here (?:is|are)|Here['’]s|I found|Searching|Okay|OK,|Sure|Great|Сейчас (?:поищу|найду|соберу)|"
    r"Давайте (?:поищем|найдём)|Я (?:поищу|найду|соберу|выполню поиск)|Теперь (?:поищу|найду)|Выполняю поиск|Ищу )[^\n]*\n?",
    re.I | re.M)


def tu_strip_service(text):
    """Служебные фразы модели в начале ответа и отдельными строками: «I'll search for real sources now.» и т.п."""
    out = text
    for _ in range(3):
        new = SERVICE_RE.sub("", out.lstrip(), count=1) if SERVICE_RE.match(out.lstrip()) else out
        if new == out:
            break
        out = new
    # отдельные английские служебные строки внутри русского текста
    lines = [ln for ln in out.split("\n") if not (SERVICE_RE.match(ln) and not re.search(r"[а-яё]", ln, re.I))]
    return "\n".join(lines).strip()


def openai_url(base):
    """Адрес запроса OpenAI-совместимого шлюза из того, что вписал пользователь (P1-04 аудита):
    хост, хост/v1, хост/v1/chat/completions, с косой чертой в конце или без. Готовый адрес не удлиняется повторно."""
    b = (base or "https://api.openai.com/v1").strip().rstrip("/")
    if b.endswith("/chat/completions"):
        return b
    if re.search(r"/v\d+(beta)?$", b) or b.endswith("/openai"):
        return b + "/chat/completions"
    return b + "/v1/chat/completions"


def friendly_error(e):
    s = str(e)
    if isinstance(e, Cancelled):
        return "Остановлено"
    low = s.lower()
    if "send your octava api key" in low or re.search(r"\b2001\b", s) and "octava" in low:
        return "OctavApi не получил ключ: поле ключа пустое. Вставь ключ из раздела «Ключи» в «Настройках»."
    if "octava" in low or re.search(r"\b(2000|2001|5002|5003)\b", s):
        if "revoked" in low:
            return "Ключ OctavApi отозван в кабинете. Вставь действующий ключ."
        if "not accepted" in low or re.search(r"\b2001\b", s):
            return "OctavApi не принял ключ: лишний пробел или вставлен промокод вместо ключа. Промокод активируется только в кабинете."
        if re.search(r"\b2000\b", s):
            return "OctavApi не знает такой ID модели. В «Настройках» нажми «Проверить ключ»: приложение само найдёт ID Claude Opus 5.5."
        if re.search(r"\b500[23]\b", s):
            return "OctavApi временно перегружен. Повтори через несколько секунд, готовые разделы сохранены."
    if isinstance(e, GatewayError):
        t = e.text.lower()
        if "web search" in t:
            return "Поиск в интернете работает только в формате Anthropic. Переключи формат API в «Настройках» или вставь требования вручную."
        if e.status in (401, 403):
            return "Шлюз не принял ключ. Проверь ключ и адрес API в «Настройках»."
        if e.status == 404 or "model" in t and ("not found" in t or "does not exist" in t or "invalid" in t):
            return f"Шлюз не знает модель. Проверь её название в «Настройках». Ответ шлюза: {e.text[:200]}"
        if e.status == 402 or "insufficient" in t or "balance" in t or "quota" in t:
            return "На ключе закончился баланс."
        if e.status == 429:
            return "Шлюз ограничил частоту запросов. Подожди минуту и повтори."
        if e.status >= 500:
            return "Шлюз временно не отвечает. Повтори через пару минут."
        return f"Ошибка шлюза: {e.text[:300]}"
    if isinstance(e, (httpx.ConnectError, httpx.ConnectTimeout)):
        return "Нет связи с адресом API. Проверь Base URL, интернет или прокси."
    if isinstance(e, anthropic.AuthenticationError):
        return "API-ключ не принят. Открой «Настройки» и проверь ключ."
    if isinstance(e, anthropic.NotFoundError):
        return "Модель не найдена. Выбери другую модель в «Настройках»."
    if isinstance(e, anthropic.RateLimitError):
        return "Превышен лимит запросов. Подожди минуту и нажми ещё раз, готовые разделы сохранены."
    if isinstance(e, anthropic.PermissionDeniedError):
        return f"Доступ запрещён (возможно, регион или модель недоступны для ключа): {s}"
    if isinstance(e, anthropic.APIConnectionError):
        return "Нет связи с API. Проверь интернет, VPN или прокси в настройках."
    if isinstance(e, anthropic.BadRequestError):
        if "web_search" in s.lower() or "web search" in s.lower():
            return ("Веб-поиск недоступен для этого ключа. Включи его в console.anthropic.com "
                    "(Settings, Privacy или Organization settings, пункт Web search) или выбери другую модель.")
        if "credit" in s.lower() or "balance" in s.lower():
            return "На балансе API закончились средства. Пополни баланс в консоли Anthropic."
        return f"Запрос отклонён: {s}"
    if isinstance(e, anthropic.APIStatusError) and e.status_code in (500, 529):
        return "Сервер Anthropic перегружен. Повтори через пару минут."
    return f"Ошибка: {s}"
