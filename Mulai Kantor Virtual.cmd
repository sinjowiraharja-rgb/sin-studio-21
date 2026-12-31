@echo off
cd /d "%~dp0"
python setup_office.py
if errorlevel 1 (
  pause
  exit /b 1
)
cd /d "%~dp0agents_office_app"
node bin\office.mjs
if errorlevel 1 pause
