@echo off
cd /d "%~dp0agents_office_app"
node bin\office.mjs
if errorlevel 1 pause

