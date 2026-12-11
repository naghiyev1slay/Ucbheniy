"""Запись в лог без секретов: ключи API, токены и пароли прокси вычёркиваются, даже если попали в текст ошибки."""
import re


class Redact:
    """Ключи API и пароли прокси не попадают в лог, даже если оказались в тексте ошибки."""
    PAT = re.compile(r"(sk-ant-[A-Za-z0-9_\-]{6})[A-Za-z0-9_\-]+|((?:x-api-key|authorization|api_key|textru_key)[\"']?\s*[:=]\s*[\"']?(?:Bearer\s+)?)[^\s\"',}]+|(://[^/\s:@]+:)[^@\s/]+@", re.I)

    def __init__(self, f):
        self.f = f

    def write(self, t):
        return self.f.write(self.PAT.sub(lambda m: (m.group(1) + "…") if m.group(1) else (m.group(2) + "***") if m.group(2) else (m.group(3) + "***@"), t))

    def __getattr__(self, k):
        return getattr(self.f, k)
