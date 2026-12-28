@echo off
rem Double-click for the demo-video walkthrough: big captions, press Enter between scenes.
rem Start start-app.bat first so the dashboard shows everything live.
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" ( echo Run start-app.bat first. & pause & exit /b 1 )
mode con: cols=100 lines=50
".venv\Scripts\python.exe" run.py walkthrough
pause
