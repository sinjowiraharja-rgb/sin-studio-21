@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONDONTWRITEBYTECODE=1
set "STUDIO_PYTHON=python"
if exist ".venv\Scripts\python.exe" set "STUDIO_PYTHON=.venv\Scripts\python.exe"
"%STUDIO_PYTHON%" check_ready.py
if errorlevel 1 (
  echo Jalankan Siapkan Studio.cmd, lalu coba lagi.
  pause
  exit /b 1
)
"%STUDIO_PYTHON%" server.py
if errorlevel 1 pause
