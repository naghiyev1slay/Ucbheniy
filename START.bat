@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Учебный писатель

rem подходящий Python: сначала 3.12 и 3.11, на них проверены все библиотеки, потом любой
set "PY="
py -3.12 -c "1" >nul 2>nul && set "PY=py -3.12"
if not defined PY py -3.11 -c "1" >nul 2>nul && set "PY=py -3.11"
if not defined PY py -3.13 -c "1" >nul 2>nul && set "PY=py -3.13"
if not defined PY where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY goto nopython

rem окружение сломалось (обновили или удалили Python): пересоздаём
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import sys" >nul 2>nul || (
    echo Окружение повреждено, создаю заново...
    rmdir /s /q .venv
  )
)
if not exist ".venv\Scripts\python.exe" (
  echo Первый запуск: создаю окружение, это займёт 1-2 минуты...
  %PY% -m venv .venv
  if errorlevel 1 goto nopython
  if exist ".venv\installed.txt" del ".venv\installed.txt"
)
rem библиотеки на месте? если нет, ставим заново, даже если раньше уже ставили
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, anthropic, docx, pptx, pypdf, PIL" >nul 2>nul || (
  if exist ".venv\installed.txt" del ".venv\installed.txt"
)
fc /b requirements.txt ".venv\requirements.txt" >nul 2>nul || (
  if exist ".venv\installed.txt" del ".venv\installed.txt"
)
if not exist ".venv\installed.txt" (
  echo Устанавливаю библиотеки...
  ".venv\Scripts\python.exe" -m pip install --upgrade pip -q
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt -q
  if errorlevel 1 goto pipfail
  echo Устанавливаю окно приложения...
  ".venv\Scripts\python.exe" -m pip install "pywebview>=5,<7" -q
  if errorlevel 1 echo Окно не установилось, приложение откроется в браузере.
  ".venv\Scripts\python.exe" -m pip install pillow-heif -q
  ".venv\Scripts\python.exe" -m pip install pywin32 -q
  copy /y requirements.txt ".venv\requirements.txt" >nul
  echo ok> ".venv\installed.txt"
)

rem запуск без консоли; если упадёт, main.py сам покажет окно с ошибкой
start "" ".venv\Scripts\pythonw.exe" main.py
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
