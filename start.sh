#!/usr/bin/env bash
# Запуск на macOS или Linux
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt && (.venv/bin/pip install -q pywebview || true)
fi
.venv/bin/python main.py "$@"
