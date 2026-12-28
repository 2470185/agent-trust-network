@echo off
rem Double-click to run the lint check and all tests.
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" ( echo Run start-app.bat first. & pause & exit /b 1 )
".venv\Scripts\python.exe" run.py test
pause
