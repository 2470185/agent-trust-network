@echo off
rem Double-click to watch 3 agents finish quiz jobs, then the 3 attacks.
rem Start start-app.bat first if you want to watch it live on the dashboard.
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" ( echo Run start-app.bat first. & pause & exit /b 1 )
".venv\Scripts\python.exe" run.py demo
echo.
echo ================  Now the three attacks  ================
".venv\Scripts\python.exe" run.py attack all
echo.
pause
