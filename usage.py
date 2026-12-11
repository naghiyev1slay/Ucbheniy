"""Учёт расхода API: цены моделей, статистика по дням и работам, месячный лимит."""
import re
import json
import storage
import threading
import time
from pathlib import Path

# Цены в долларах за 1 млн токенов: platform.claude.com/docs/en/about-claude/pricing, сверено 11.12.2026. Правятся в «Настройках».
# 2.3.4: прошлые ошибочные значения по умолчанию. Если в настройках лежат ровно они, их подменяет актуальная цена
OLD_PRICE_DEFAULTS = {"claude-opus-5-5": {"cache_read": 0.40}, "claude-fable-5": {"cache_read": 0.25}}
DEFAULT_PRICES = {
    "claude-sonnet-5-5": {"in": 2.0, "out": 10.0, "cache_read": 0.10, "cache_write": 2.50},
    "claude-opus-5-5": {"in": 4.0, "out": 20.0, "cache_read": 0.20, "cache_write": 5.00},
    # Haiku 5.5 дешевле, но при запросе длиннее 100 тыс. токенов все ставки умножаются на 5
    "claude-haiku-5-5": {"in": 0.10, "out": 0.50, "cache_read": 0.01, "cache_write": 0.125, "long_x": 5, "long_from": 100000},
    # Fable: тарифы Anthropic на 08.12.2026 (5.2 дешевле 5 и 5.1 на 20 %)
    "claude-fable-5-2": {"in": 8.0, "out": 40.0, "cache_read": 0.20, "cache_write": 10.0},
    "claude-fable-5": {"in": 10.0, "out": 50.0, "cache_read": 1.00, "cache_write": 12.50},
}


def known_model(model):
    """Тариф известен точно: в имени модели есть семейство Claude. Иначе цена считается по Sonnet и помечается как примерная."""
    m = (model or "").lower()
    return any(k in m for k in ("opus", "sonnet", "haiku", "fable"))


def price_key(model):
    """Ключ тарифа по имени модели у шлюза: claude-opus-5.5, opus-5-5, claude-fable-5.2 и т.п."""
    m = (model or "").lower().replace("_", "-").replace(".", "-")
    if "fable" in m:
        return "claude-fable-5-2" if re.search(r"5-2(?!\d)", m) else "claude-fable-5"
    fam = next((k for k in ("opus", "haiku", "sonnet") if k in m), "sonnet")
    return f"claude-{fam}-5-5"
WEB_SEARCH_PRICE = 0.01  # $10 за 1000 поисковых запросов

_lock = threading.RLock()  # читатели тоже берут блокировку (P2-07), summary() вызывает month() и today()


class Usage:
    def __init__(self, path: Path):
        self.path = path
        self.data = {"days": {}, "docs": {}, "log": []}
        if path.exists():
            try:
                self.data.update(json.loads(path.read_text(encoding="utf-8")))
            except Exception:  # noqa: BLE001
                pass

    def save(self):
        storage.write_json(self.path, self.data)

    @staticmethod
    def cost(prices, model, inp, out, cr, cw, web=0):
        fk = price_key(model)
        p = prices.get(model) or DEFAULT_PRICES.get(model) or prices.get(fk) or DEFAULT_PRICES.get(fk) \
            or DEFAULT_PRICES["claude-sonnet-5-5"]  # у шлюзов имя модели другое (claude-opus-5.5): цену берём по семейству
        mult = 1
        if p.get("long_from") and (inp + cr + cw) > p["long_from"]:
            mult = p.get("long_x", 1)
        c = (inp * p["in"] + out * p["out"] + cr * p["cache_read"] + cw * p["cache_write"]) / 1e6 * mult
        return c + web * WEB_SEARCH_PRICE

    @staticmethod
    def units(reseller, model, inp, out, cr, cw):
        """Токены посредника: всё считается как вход (кэша нет), умножается на коэффициент модели."""
        r = reseller or {}
        mult = 1.0
        for key, m in (r.get("mult") or {}).items():
            if key and key in model:
                mult = float(m)
                break
        return (inp + cr + cw + out * float(r.get("out_factor") or 1)) * mult

    def add(self, prices, model, inp, out, cr, cw, web=0, doc=None, reseller=None, task=None, ms=None, retry=False):
        c = self.cost(prices, model, inp, out, cr, cw, web)
        un = self.units(reseller, model, inp, out, cr, cw)
        day = time.strftime("%Y-%m-%d")
        with _lock:
            d = self.data["days"].setdefault(day, {"cost": 0, "in": 0, "out": 0, "req": 0})
            d["cost"] += c
            d["units"] = d.get("units", 0) + un
            d["in"] += inp + cr + cw
            d["out"] += out
            d["req"] += 1
            if not known_model(model):
                d["approx"] = d.get("approx", 0) + 1
            if doc:
                key = f"{doc[0]}:{doc[1]}"
                e = self.data["docs"].setdefault(key, {"name": doc[2] if len(doc) > 2 else "", "cost": 0, "req": 0})
                e["cost"] += c
                e["units"] = e.get("units", 0) + un
                e["req"] += 1
                if len(doc) > 2 and doc[2]:
                    e["name"] = doc[2]
            # AI-01: учёт по модели и классу задачи: стоимость, токены, кэш, задержка, повторы
            bm = self.data.setdefault("by_model", {}).setdefault(model or "?", {}).setdefault(task or "text",
                {"req": 0, "cost": 0, "in": 0, "out": 0, "cr": 0, "cw": 0, "ms": 0, "retries": 0})
            bm["req"] += 1
            bm["cost"] += c
            bm["in"] += inp
            bm["out"] += out
            bm["cr"] += cr
            bm["cw"] += cw
            bm["ms"] += int(ms or 0)
            bm["retries"] += 1 if retry else 0
            self.data["log"] = (self.data["log"] + [{"t": int(time.time()), "m": model, "c": round(c, 5), "task": task or "",
                                                     "doc": f"{doc[0]}:{doc[1]}" if doc else ""}])[-300:]
            self.save()
        return c

    def _days(self):
        with _lock:
            return {k: dict(v) for k, v in self.data["days"].items()}

    def month(self, ym=None):
        ym = ym or time.strftime("%Y-%m")
        return sum(v["cost"] for k, v in self._days().items() if k.startswith(ym))

    def today(self):
        return self._days().get(time.strftime("%Y-%m-%d"), {}).get("cost", 0)

    def total(self):
        return sum(v["cost"] for v in self._days().values())

    def doc_cost(self, kind, did):
        with _lock:
            return self.data["docs"].get(f"{kind}:{did}", {}).get("cost", 0)

    def units_total(self, since=""):
        return sum(v.get("units", 0) for k, v in self._days().items() if k >= since)

    def summary(self):
        with _lock:
            return self._summary()

    def _summary(self):
        days = sorted(self._days().items())[-31:]
        top = sorted(((k, dict(v)) for k, v in self.data["docs"].items()), key=lambda kv: -kv[1]["cost"])[:10]
        month = time.strftime("%Y-%m")
        approx = sum(v.get("approx", 0) for k, v in self.data["days"].items() if k.startswith(month))
        return {"today": self.today(), "month": self.month(), "total": self.total(), "approx_month": approx,
                "units_today": self.data["days"].get(time.strftime("%Y-%m-%d"), {}).get("units", 0),
                "days": [{"day": k, **v} for k, v in days],
                "top": [{"key": k, **v} for k, v in top]}
