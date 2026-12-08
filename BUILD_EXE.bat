@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Сборка Учебного писателя в .exe

rem uv из папки программы или из PATH; если его нет, ставим в .uv, как START.bat
set "UV=%~dp0.uv\uv.exe"
set "UV_LINK_MODE=copy"
if not exist "%UV%" (
  where uv >nul 2>nul && for /f "delims=" %%i in ('where uv') do if not defined UV_SYS set "UV_SYS=%%i"
)
if not exist "%UV%" if defined UV_SYS set "UV=%UV_SYS%"
if not exist "%UV%" (
  echo Скачиваю uv...
  set "UV_UNMANAGED_INSTALL=%~dp0.uv"
  powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex" >nul 2>nul
  set "UV_UNMANAGED_INSTALL="
)
if not exist "%UV%" goto nouv

echo Ставлю библиотеки и PyInstaller по uv.lock...
"%UV%" sync --frozen --extra window --extra heic --group build -q
if errorlevel 1 goto pipfail
echo Собираю программу, 2-5 минут...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean UchebnyPisatel.spec
if errorlevel 1 (
  echo Сборка не удалась. Пришли скриншот этого окна.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" tools\after_build.py
rem обычный запуск PyInstaller в окружении не нужен: убираем, чтобы START.bat не тащил лишнее
"%UV%" sync --frozen --extra window --extra heic -q
explorer "dist\UchebnyPisatel"
pause
exit /b 0

:nouv
echo.
echo Не удалось скачать uv. Проверь интернет и запусти файл снова.
pause
exit /b 1

:pipfail
echo.
echo Не удалось установить библиотеки. Проверь интернет и запусти файл ещё раз.
pause
exit /b 1
