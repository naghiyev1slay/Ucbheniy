"""MANIFEST.json: SHA-256 всех файлов программы. Его проверяет обновление из архива (/api/update).
Запуск перед упаковкой архива: python tools/make_manifest.py"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_TOP = {"data", "Готовые работы", "prompts.json", ".venv", ".uv", "Резервные копии", ".update_staging", ".update_rollback",
            ".git", "build", "dist", "MANIFEST.json", ".pytest_cache"}


def files():
    for p in sorted(ROOT.rglob("*")):
        rel = p.relative_to(ROOT).as_posix()
        if not p.is_file() or rel.split("/")[0] in SKIP_TOP or "__pycache__" in rel or p.suffix in (".pyc", ".zip"):
            continue
        yield rel, p


def main():
    out = {"app": "Учебный писатель", "version": (ROOT / "VERSION").read_text(encoding="utf-8").strip(),
           "files": {rel: hashlib.sha256(p.read_bytes()).hexdigest() for rel, p in files()}}
    (ROOT / "MANIFEST.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"MANIFEST.json: {len(out['files'])} файлов, версия {out['version']}")


if __name__ == "__main__":
    main()
