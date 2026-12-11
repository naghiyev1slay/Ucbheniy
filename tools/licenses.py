"""Реестр лицензий и SBOM (2.3.3).

  python tools/licenses.py --refresh   обновить реестр: пакеты из uv.lock + лицензии с PyPI (нужен интернет)
  python tools/licenses.py --check     проверка для CI без сети: каждый пакет поставки есть в реестре и разрешён
  python tools/licenses.py --docs      пересобрать docs/oss_inventory.md и docs/sbom.cdx.json из реестра

Реестр: third_party_licenses.json в корне. Кандидаты (проекты, которые изучались, но не обязательно подключены):
docs/oss_candidates.json, их проверяют руками по файлу LICENSE на конкретном коммите.
Автоматическая классификация лицензий это подсказка, а не юридическое заключение: спорное помечается LEGAL_REVIEW."""
import argparse
import datetime as dt
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REG = ROOT / "third_party_licenses.json"
CAND = ROOT / "docs" / "oss_candidates.json"
DOC = ROOT / "docs" / "oss_inventory.md"
SBOM = ROOT / "docs" / "sbom.cdx.json"
ALLOWED = {"GO", "CONDITIONAL"}      # остальное (NO-GO, UNKNOWN, LEGAL_REVIEW) блокирует сборку без записи approved

# грубая классификация по SPDX и классификаторам PyPI
PERMISSIVE = re.compile(r"\b(MIT|BSD|Apache|PSF|Python Software Foundation|ISC|Unlicense|0BSD|Zlib|HPND|CC0|MIT-CMU|Historical Permission)\b", re.I)
WEAK = re.compile(r"\b(LGPL|MPL|Mozilla Public|EPL)\b", re.I)
STRONG = re.compile(r"\b(AGPL|Affero|GPL(?!.*Lesser)|General Public License(?!.*Lesser))\b", re.I)


# ручные решения для пакетов, где метаданные PyPI пустые или классификация вводит в заблуждение.
# Каждое с доказательством: файл LICENSE на конкретном коммите
MANUAL = {
    "clr-loader": {"license": "MIT", "status": "GO", "notes": "в метаданных PyPI лицензия пустая; файл LICENSE в репозитории: MIT",
                   "evidence": "https://raw.githubusercontent.com/pythonnet/clr-loader/1afb418e7187c2bf6cc525ca1340a9ed1d0808fe/LICENSE"},
    "pyinstaller": {"license": "GPL-2.0-or-later WITH Bootloader-exception", "status": "CONDITIONAL",
                    "notes": "только сборка .exe; исключение для загрузчика разрешает распространять собранные программы под любой лицензией. "
                             "Код PyInstaller в приложение не входит, кроме загрузчика под этим исключением",
                    "evidence": "https://pypi.org/project/pyinstaller/"},
    "pyinstaller-hooks-contrib": {"license": "GPL-2.0-or-later (хуки сборки) AND Apache-2.0 (runtime-хуки)", "status": "CONDITIONAL",
                                  "notes": "только сборка .exe. По файлу LICENSE хуки сборки под GPL, а runtime-хуки, которые попадают в .exe, под Apache-2.0",
                                  "evidence": "https://raw.githubusercontent.com/pyinstaller/pyinstaller-hooks-contrib/b3958c85c720bc027071c1507f35df330289b7e0/LICENSE"},
    "certifi": {"license": "MPL-2.0", "status": "CONDITIONAL", "notes": "MPL 2.0 действует пофайлово: пакет используется без изменений, "
                "текст лицензии лежит в дистрибутиве. Изменения в самих файлах certifi пришлось бы открыть", "evidence": "https://pypi.org/project/certifi/"},
}


def classify(lic):
    if not lic or lic.strip().upper() in ("UNKNOWN", "NONE"):
        return "UNKNOWN", "лицензия не указана в метаданных пакета"
    if STRONG.search(lic) and not WEAK.search(lic):
        return "NO-GO", "сильный копилефт: распространение вместе с приложением требует совместимой лицензии всего приложения"
    if WEAK.search(lic):
        return "CONDITIONAL", "слабый копилефт: можно использовать как отдельную библиотеку без изменения её кода, сохранив текст лицензии"
    if PERMISSIVE.search(lic):
        return "GO", "разрешительная лицензия: сохранить копирайт и текст лицензии"
    return "LEGAL_REVIEW", "лицензия не распознана автоматически"


def lock_packages():
    """Пакеты поставки (runtime и extras) и разработки из uv.lock через uv export."""
    def exp(*args):
        out = subprocess.run(["uv", "export", "--frozen", "--no-hashes", "--no-emit-project", "--no-header", *args],
                             cwd=ROOT, capture_output=True, text=True, check=True).stdout
        res = {}
        for ln in out.splitlines():
            m = re.match(r"^([A-Za-z0-9_.\-]+)==([^\s;]+)", ln)
            if m:
                res[m.group(1).lower()] = m.group(2)
        return res
    runtime = exp("--no-dev")
    extras = {k: v for k, v in exp("--no-dev", "--all-extras").items() if k not in runtime}
    dev = {k: v for k, v in exp("--only-dev").items() if k not in runtime and k not in extras}
    dev.update({k: v for k, v in exp("--only-group", "build").items() if k not in runtime and k not in extras})
    return runtime, extras, dev


def pypi_license(name, version):
    url = f"https://pypi.org/pypi/{name}/{version}/json"
    with urllib.request.urlopen(url, timeout=20) as r:
        info = json.load(r)["info"]
    lic = info.get("license_expression") or ""
    cls = [c.split("::")[-1].strip() for c in info.get("classifiers") or [] if c.startswith("License ::")]
    raw = (info.get("license") or "").strip()
    if not lic:
        lic = "; ".join(cls) or (raw.splitlines()[0][:80] if raw else "")
    return lic, f"https://pypi.org/project/{name}/{version}/"


def refresh():
    old = {e["component_name"]: e for e in json.loads(REG.read_text(encoding="utf-8"))["components"]} if REG.exists() else {}
    runtime, extras, dev = lock_packages()
    today = dt.date.today().isoformat()
    comps = []
    for scope, pkgs in (("runtime", runtime), ("optional", extras), ("dev", dev)):
        for name, ver in sorted(pkgs.items()):
            prev = old.get(name, {})
            try:
                lic, ev = pypi_license(name, ver)
            except Exception as e:  # noqa: BLE001
                lic, ev = prev.get("license_expression", ""), prev.get("evidence_url", f"PyPI недоступен: {e}")
            status, note = classify(lic)
            fix = MANUAL.get(name)
            if fix and (not lic or status not in ALLOWED):
                lic, status, note = fix["license"], fix["status"], fix["notes"]
                ev = fix.get("evidence", ev)
            if prev.get("approved"):
                status = prev["compatibility_status"]
            comps.append({
                "component_name": name, "repository_url": f"https://pypi.org/project/{name}/", "version_or_commit": ver,
                "checked_at": today, "license_expression": lic, "license_file_path": "в дистрибутиве пакета (dist-info)",
                "evidence_url": ev, "usage_mode": "dependency",
                "distribution_scope": {"runtime": "входит в .exe и ставится у пользователя", "optional": "ставится по желанию (окно, HEIC)",
                                       "dev": "только разработка и сборка, в поставку не входит"}[scope],
                "scope": scope, "obligations": obligations(status, lic), "transitive_components": [], "bundled_assets": [],
                "compatibility_status": status, "decision_owner": prev.get("decision_owner", "владелец репозитория"),
                "notes": prev.get("notes") or note, "remediation": prev.get("remediation", ""), "review_due": prev.get("review_due", ""),
                **({"approved": prev["approved"]} if prev.get("approved") else {})})
    REG.write_text(json.dumps({"generated": today, "tool": "tools/licenses.py", "components": comps}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"реестр: {len(comps)} пакетов")


def obligations(status, lic):
    if status == "GO":
        return ["attribution", "notices"]
    if status == "CONDITIONAL":
        return ["attribution", "notices", "source_of_library_on_request", "no_static_modification"]
    if status == "NO-GO":
        return ["source_disclosure", "same_license"]
    return ["legal_review"]


def check():
    """CI gate без сети: все пакеты поставки из uv.lock есть в реестре с разрешённым статусом."""
    if not REG.exists():
        print("нет third_party_licenses.json: запусти tools/licenses.py --refresh")
        return 1
    reg = {e["component_name"]: e for e in json.loads(REG.read_text(encoding="utf-8"))["components"]}
    runtime, extras, dev = lock_packages()
    bad = []
    for name, ver in {**runtime, **extras}.items():
        e = reg.get(name)
        if not e:
            bad.append(f"{name}=={ver}: нет в реестре")
        elif e["version_or_commit"] != ver:
            bad.append(f"{name}: в реестре {e['version_or_commit']}, в uv.lock {ver}: обнови реестр")
        elif e["compatibility_status"] not in ALLOWED and not e.get("approved"):
            bad.append(f"{name}=={ver}: статус {e['compatibility_status']} ({e['license_expression']}), нужно решение")
    cands = json.loads(CAND.read_text(encoding="utf-8"))["candidates"] if CAND.exists() else []
    for c in cands:
        if c["usage_mode"] in ("vendored", "embedded", "fork") and c["compatibility_status"] not in ALLOWED and not c.get("approved"):
            bad.append(f"кандидат {c['component_name']}: встроен в поставку со статусом {c['compatibility_status']}")
    # сторонние файлы в static/vendor должны быть записаны в реестр кандидатов вместе с лицензией
    known = {f for c in cands for f in c.get("files", [])}
    for f in sorted((ROOT / "static" / "vendor").glob("*.js")):
        rel = f.relative_to(ROOT).as_posix()
        if rel not in known:
            bad.append(f"{rel}: сторонний файл не записан в docs/oss_candidates.json")
        lic = f.with_name(f.name.split(".")[0] + ".LICENSE")
        if not lic.exists():
            bad.append(f"{rel}: рядом нет файла лицензии {lic.name}")
    if bad:
        print("Проверка лицензий не пройдена:\n- " + "\n- ".join(bad))
        return 1
    print(f"лицензии ок: {len(runtime) + len(extras)} пакетов поставки, {len(dev)} для разработки, {len(cands)} кандидатов")
    return 0


def docs():
    reg = json.loads(REG.read_text(encoding="utf-8"))
    cands = json.loads(CAND.read_text(encoding="utf-8")) if CAND.exists() else {"candidates": []}
    L = ["# Реестр open-source компонентов", "",
         "Собирается командой `python tools/licenses.py --docs`. Источник правды: `third_party_licenses.json` (пакеты из uv.lock) и "
         "`docs/oss_candidates.json` (проекты, рассмотренные для «Учебных инструментов»).", "",
         "> Автоматическая классификация лицензий помогает, но не заменяет юридическую проверку. Спорное помечено LEGAL_REVIEW.", "",
         "## Важно: лицензия самого приложения", "", cands.get("app_license_note", ""), "",
         "## Кандидаты для «Учебных инструментов»", "",
         "| Проект | Лицензия (по файлу) | Коммит | Проверено | Как используется | Решение |", "|---|---|---|---|---|---|"]
    for c in cands["candidates"]:
        L.append(f"| [{c['component_name']}]({c['repository_url']}) | {c['license_expression']} ([{c['license_file_path']}]({c['evidence_url']})) | "
                 f"`{c['version_or_commit'][:10]}` | {c['checked_at']} | {c['usage_mode']}: {c['integration']} | **{c['compatibility_status']}** {c['decision']} |")
    nogo = [c for c in cands["candidates"] if c["compatibility_status"] in ("NO-GO", "LEGAL_REVIEW")]
    if nogo:
        L += ["", "### NO-GO и LEGAL_REVIEW", ""]
        L += [f"- **{c['component_name']}** ({c['license_expression']}): {c['notes']}" for c in nogo]
    L += ["", "## Пакеты Python (uv.lock)", "", "| Пакет | Версия | Лицензия | Поставка | Статус |", "|---|---|---|---|---|"]
    for e in reg["components"]:
        L.append(f"| {e['component_name']} | {e['version_or_commit']} | {e['license_expression'] or '?'} | {e['scope']} | {e['compatibility_status']}"
                 f"{' (одобрено: ' + e['approved'] + ')' if e.get('approved') else ''} |")
    L += ["", "## Как обновлять", "", "1. После `uv lock`: `python tools/licenses.py --refresh` (нужен интернет, читает PyPI).",
          "2. Просмотри новые строки со статусами CONDITIONAL, NO-GO, UNKNOWN, LEGAL_REVIEW. Исключение оформляется полем "
          "`approved` (кто и когда разрешил) в third_party_licenses.json.",
          "3. `python tools/licenses.py --docs` пересобирает этот файл и SBOM `docs/sbom.cdx.json`.",
          "4. CI запускает `python tools/licenses.py --check` и падает на незарегистрированных или запрещённых пакетах."]
    DOC.write_text("\n".join(L) + "\n", encoding="utf-8")
    sbom = {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
            "metadata": {"timestamp": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                         "component": {"type": "application", "name": "uchebny-pisatel", "version": (ROOT / "VERSION").read_text(encoding="utf-8").strip()}},
            "components": [{"type": "library", "name": e["component_name"], "version": e["version_or_commit"],
                            "purl": f"pkg:pypi/{e['component_name']}@{e['version_or_commit']}",
                            "scope": "required" if e["scope"] == "runtime" else "optional" if e["scope"] == "optional" else "excluded",
                            "licenses": [{"expression": e["license_expression"]}] if re.fullmatch(r"[A-Za-z0-9.+\- ()]+", e["license_expression"] or "") and e["license_expression"]
                            else ([{"license": {"name": e["license_expression"][:120]}}] if e["license_expression"] else [])}
                           for e in reg["components"]]}
    for c in cands["candidates"]:  # встроенные файлы (static/vendor) тоже в SBOM
        if c["usage_mode"] in ("embedded", "vendored"):
            sbom["components"].append({"type": "library", "name": c["component_name"], "version": c["version_or_commit"],
                                       "scope": "required", "licenses": [{"expression": c["license_expression"]}],
                                       "externalReferences": [{"type": "vcs", "url": c["repository_url"]}]})
    SBOM.write_text(json.dumps(sbom, ensure_ascii=False, indent=1), encoding="utf-8")
    notices(reg, cands)
    print(f"{DOC.name}, {SBOM.name} и THIRD_PARTY_NOTICES.md обновлены")


SERVICES = [  # внешние сервисы: что уходит и чьи условия
    ("Anthropic Claude API", "текст запроса к модели", "условия Anthropic; ключ пользователя"),
    ("OpenAlex", "поисковый запрос", "данные CC0, указывается источник"),
    ("Crossref", "название, DOI источника", "метаданные открыты, вежливое использование API"),
    ("Google Books, Open Library", "название, ISBN источника", "условия сервисов, только метаданные"),
    ("КиберЛенинка", "поисковый запрос", "открытый доступ к метаданным статей"),
    ("Semantic Scholar API", "поисковый запрос, только после согласия", "Data provided by Semantic Scholar (Allen Institute for AI), указание источника обязательно"),
    ("text.ru", "текст для проверки, только по кнопке и с ключом пользователя", "условия text.ru"),
]


def notices(reg, cands):
    """THIRD_PARTY_NOTICES.md: что входит в поставку и под какими лицензиями. Тексты лицензий лежат в пакетах
    (site-packages/*.dist-info) и рядом со встроенными файлами (static/vendor/*.LICENSE)."""
    L = ["# Сторонние компоненты и уведомления", "",
         "Файл собирается командой `python tools/licenses.py --docs`. Авторские уведомления сторонних компонентов не удаляются:",
         "тексты лицензий Python-пакетов поставляются вместе с пакетами (папки *.dist-info), встроенных файлов: рядом с ними в `static/vendor`.", "",
         "Лицензия самого приложения: " + cands.get("app_license_note", ""), "",
         "## Встроено в поставку", ""]
    for c in cands["candidates"]:
        if c["usage_mode"] in ("embedded", "vendored"):
            L.append(f"- **{c['component_name']}** {c['version_or_commit'][:12]}, {c['license_expression']}. Источник: {c['repository_url']}. {c['integration']}")
    L += ["", "## Python-пакеты, которые ставятся вместе с приложением", "", "| Пакет | Версия | Лицензия | Примечание |", "|---|---|---|---|"]
    for e in reg["components"]:
        if e["scope"] in ("runtime", "optional"):
            note = "необязательный" if e["scope"] == "optional" else ""
            if e["compatibility_status"] == "CONDITIONAL":
                note = (note + "; " if note else "") + (e.get("notes") or "условия соблюдаются: см. docs/oss_inventory.md")[:160]
            L.append(f"| {e['component_name']} | {e['version_or_commit']} | {e['license_expression'] or '?'} | {note} |")
    L += ["", "## Не встроено (внешние программы и загрузки по кнопке)", ""]
    for c in cands["candidates"]:
        if c["usage_mode"].lower() in ("external_tool", "external_service", "runtime_download", "api", "service"):
            L.append(f"- {c['component_name']} ({c['license_expression']}): {c['integration']}. Статус: {c['compatibility_status']}.")
    L += ["", "## Происхождение материалов проекта", "",
          "| Файл | Происхождение |", "|---|---|",
          "| academic_skills/*/SKILL.md | написаны в проекте (2.3.2, 2.3.4), чужие тексты не копировались |",
          "| prompts.json, prompts.py | промпты проекта |",
          "| docs/badges/*.svg | собраны скриптом tools/badge.py проекта |",
          "| icon.ico, docs/logo.png | происхождение в репозитории не записано: владельцу подтвердить, что это собственная работа |",
          "| static/vendor/mermaid.tiny.js | @mermaid-js/tiny, MIT, лицензия и уведомления лежат рядом |",
          "| шрифты | не входят в поставку: используются системные шрифты Windows и Linux |",
          "| data/skills (miolamio) | не входит в поставку, скачивается пользователем, статус LEGAL_REVIEW |"]
    L += ["", "## Внешние сервисы", "", "| Сервис | Что отправляется | Условия |", "|---|---|---|"]
    L += [f"| {a} | {b} | {c} |" for a, b, c in SERVICES]
    (ROOT / "THIRD_PARTY_NOTICES.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--docs", action="store_true")
    a = ap.parse_args()
    if a.refresh:
        refresh()
    if a.docs:
        docs()
    if a.check:
        sys.exit(check())
