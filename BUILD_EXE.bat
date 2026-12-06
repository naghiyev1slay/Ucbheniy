@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Сборка Учебного писателя в .exe

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY goto nopython

if not exist ".venv\Scripts\python.exe" (
  echo Создаю окружение...
  %PY% -m venv .venv
  if errorlevel 1 goto nopython
)
if not exist ".venv\installed.txt" (
  echo Устанавливаю библиотеки, 1-3 минуты...
  ".venv\Scripts\python.exe" -m pip install --upgrade pip -q
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt -q
  if errorlevel 1 goto pipfail
  ".venv\Scripts\python.exe" -m pip install "pywebview>=5,<7" -q
  ".venv\Scripts\python.exe" -m pip install pillow-heif -q
  ".venv\Scripts\python.exe" -m pip install pywin32 -q
  echo ok> ".venv\installed.txt"
)
echo Ставлю PyInstaller...
".venv\Scripts\python.exe" -m pip install -q pyinstaller
if errorlevel 1 goto pipfail
echo Собираю программу, 2-5 минут...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean UchebnyPisatel.spec
if errorlevel 1 (
  echo Сборка не удалась. Пришли скриншот этого окна.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" tools\after_build.py
explorer "dist\UchebnyPisatel"
pause
exit /b 0

:nopython
echo.
echo Не найден Python. Установи Python 3.12 с сайта python.org
echo и при установке отметь галочку "Add python.exe to PATH". Потом запусти этот файл снова.
pause
exit /b 1

:pipfail
echo.
echo Не удалось установить библиотеки. Проверь интернет и запусти файл ещё раз.
pause
exit /b 1
