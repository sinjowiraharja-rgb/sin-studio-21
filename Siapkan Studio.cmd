@echo off
cd /d "%~dp0"
python -m venv .venv
if errorlevel 1 (
  echo Gagal membuat lingkungan Python. Periksa pemasangan Python.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo Gagal memasang paket Python. Periksa koneksi internet.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" check_ready.py
pause
