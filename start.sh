#!/usr/bin/env bash
# Запуск на macOS или Linux. Как START.bat на Windows: окружение создаётся один раз, а при изменении
# requirements.txt (после обновления программы) библиотеки доустанавливаются сами.
set -u
cd "$(dirname "$0")"

PY=python3
command -v "$PY" >/dev/null 2>&1 || { echo "Нужен Python 3.11 или новее: https://www.python.org/downloads/"; exit 1; }

if [ ! -x .venv/bin/python ]; then
  echo "Создаю окружение .venv..."
  "$PY" -m venv .venv || { echo "Не удалось создать .venv"; exit 1; }
fi

# хеш requirements.txt: если он изменился с прошлой установки, ставим библиотеки заново
sum_of() { if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | cut -d' ' -f1; else sha256sum "$1" | cut -d' ' -f1; fi; }
WANT="$(sum_of requirements.txt)"
HAVE="$(cat .venv/.requirements.sha256 2>/dev/null || true)"
if [ "$WANT" != "$HAVE" ]; then
  echo "Устанавливаю библиотеки..."
  .venv/bin/python -m pip install -q --upgrade pip >/dev/null 2>&1 || true
  if .venv/bin/python -m pip install -q -r requirements.txt; then
    echo "$WANT" > .venv/.requirements.sha256
  else
    echo "Не все библиотеки установились. Проверь интернет и запусти start.sh ещё раз."
  fi
  .venv/bin/python -m pip install -q pywebview >/dev/null 2>&1 || echo "Окно приложения недоступно: откроется браузер."
  # фото с iPhone (HEIC) для распознавания
  .venv/bin/python -m pip install -q pillow-heif >/dev/null 2>&1 || echo "pillow-heif не установился: фото HEIC не распознаются, JPG и PNG работают."
fi

exec .venv/bin/python main.py "$@"
