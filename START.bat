@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Учебный писатель

rem ---------- установка через uv ----------
rem uv лежит в папке программы (.uv), PATH и профиль не трогаются. Python ставить не нужно:
rem uv сам скачает Python 3.12 (.python-version), а версии библиотек возьмёт из uv.lock
set "UV=%~dp0.uv\uv.exe"
set "UV_LINK_MODE=copy"
set "UV_NO_PROGRESS=1"
if not exist "%UV%" (
  where uv >nul 2>nul && for /f "delims=" %%i in ('where uv') do if not defined UV_SYS set "UV_SYS=%%i"
)
if not exist "%UV%" if defined UV_SYS set "UV=%UV_SYS%"
if not exist "%UV%" (
  echo Первый запуск: скачиваю установщик uv, это несколько секунд...
  set "UV_UNMANAGED_INSTALL=%~dp0.uv"
  powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex" >nul 2>nul
  set "UV_UNMANAGED_INSTALL="
)
if not exist "%UV%" (
  echo uv не установился. Пробую старый способ через pip...
  goto legacy
)

rem окружение сломалось (обновили или удалили Python): пересоздаём
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import sys" >nul 2>nul || (
    echo Окружение повреждено, создаю заново...
    rmdir /s /q .venv
  )
)
rem uv sync быстрый: если всё уже стоит как в uv.lock, он ничего не скачивает
if not exist ".venv\Scripts\python.exe" echo Первый запуск: ставлю Python и библиотеки, это займёт 1-2 минуты...
"%UV%" sync --frozen --extra window --extra heic -q
if errorlevel 1 (
  echo Окно приложения или HEIC не установились, ставлю основное. Приложение откроется в браузере.
  "%UV%" sync --frozen -q
  if errorlevel 1 goto pipfail
)
goto run

rem ---------- запасной путь: свой Python и pip ----------
:legacy
set "PY="
py -3.12 -c "1" >nul 2>nul && set "PY=py -3.12"
if not defined PY py -3.11 -c "1" >nul 2>nul && set "PY=py -3.11"
if not defined PY py -3.13 -c "1" >nul 2>nul && set "PY=py -3.13"
if not defined PY where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY goto nopython
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import sys" >nul 2>nul || rmdir /s /q .venv
)
if not exist ".venv\Scripts\python.exe" (
  echo Создаю окружение...
  %PY% -m venv .venv
  if errorlevel 1 goto nopython
  if exist ".venv\installed.txt" del ".venv\installed.txt"
)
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
  ".venv\Scripts\python.exe" -m pip install "pywebview>=5,<7" -q
  if errorlevel 1 echo Окно не установилось, приложение откроется в браузере.
  ".venv\Scripts\python.exe" -m pip install pillow-heif -q
  copy /y requirements.txt ".venv\requirements.txt" >nul
  echo ok> ".venv\installed.txt"
)

:run
rem запуск без консоли; если упадёт, main.py сам покажет окно с ошибкой
start "" ".venv\Scripts\pythonw.exe" main.py
exit /b 0

:nopython
echo.
echo Не получилось ни поставить uv, ни найти Python.
echo Проверь интернет и запусти файл снова. Если не поможет, установи Python 3.12 с сайта python.org
echo и при установке отметь галочку "Add python.exe to PATH".
pause
exit /b 1

:pipfail
echo.
echo Не удалось установить библиотеки. Проверь интернет и запусти файл ещё раз.
pause
exit /b 1
