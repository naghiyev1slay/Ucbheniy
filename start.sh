#!/usr/bin/env bash
# Запуск на macOS или Linux. Как START.bat на Windows: uv ставится в папку программы (.uv), сам скачивает
# Python 3.12 и ставит библиотеки ровно по uv.lock. Если uv поставить не вышло, запасной путь через pip.
set -u
cd "$(dirname "$0")"
export UV_LINK_MODE=copy UV_NO_PROGRESS=1

UV="$PWD/.uv/uv"
[ -x "$UV" ] || UV="$(command -v uv 2>/dev/null || true)"
if [ -z "$UV" ] || [ ! -x "$UV" ]; then
  echo "Первый запуск: скачиваю uv..."
  if command -v curl >/dev/null 2>&1; then
    curl -LsSf https://astral.sh/uv/install.sh 2>/dev/null | env UV_UNMANAGED_INSTALL="$PWD/.uv" sh >/dev/null 2>&1
  elif command -v wget >/dev/null 2>&1; then
    wget -qO- https://astral.sh/uv/install.sh 2>/dev/null | env UV_UNMANAGED_INSTALL="$PWD/.uv" sh >/dev/null 2>&1
  fi
  UV="$PWD/.uv/uv"
fi

if [ -x "$UV" ]; then
  [ -x .venv/bin/python ] || echo "Ставлю Python и библиотеки, это займёт 1-2 минуты..."
  if ! "$UV" sync --frozen --extra window --extra heic -q; then
    echo "Окно приложения или HEIC не установились, ставлю основное. Приложение откроется в браузере."
    "$UV" sync --frozen -q || { echo "Не удалось установить библиотеки. Проверь интернет и запусти start.sh ещё раз."; exit 1; }
  fi
  exec .venv/bin/python main.py "$@"
fi

# ---------- запасной путь: свой Python и pip ----------
echo "uv не установился, пробую через pip."
PY=python3
command -v "$PY" >/dev/null 2>&1 || { echo "Нужен Python 3.11 или новее: https://www.python.org/downloads/"; exit 1; }
if [ ! -x .venv/bin/python ]; then
  "$PY" -m venv .venv || { echo "Не удалось создать .venv"; exit 1; }
fi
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
  .venv/bin/python -m pip install -q "pywebview>=5,<7" >/dev/null 2>&1 || echo "Окно приложения недоступно: откроется браузер."
  .venv/bin/python -m pip install -q pillow-heif >/dev/null 2>&1 || echo "pillow-heif не установился: фото HEIC не распознаются, JPG и PNG работают."
fi
exec .venv/bin/python main.py "$@"
