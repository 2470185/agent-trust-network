@echo off
rem Double-click to start the Agent Trust Network and open the dashboard.
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title Agent Trust Network - start

rem Already running? Then just open the dashboard.
netstat -ano | findstr /r /c:":8000 .*LISTENING" >nul
if not errorlevel 1 (
    echo The network is already running.
    start "" "http://127.0.0.1:8000/dashboard/"
    exit /b 0
)

set "PY=python"
where py >nul 2>nul && set "PY=py -3"
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
if errorlevel 1 (
    echo Python 3.11 or newer is needed. Install it from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" during install. Then run this file again.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo First run: creating a private Python environment in .venv ...
    %PY% -m venv .venv
    if errorlevel 1 ( echo Could not create the environment. & pause & exit /b 1 )
)

echo Installing packages (first run takes a minute) ...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 ( echo Package install failed. Check your internet connection. & pause & exit /b 1 )

if not exist ".env" ".venv\Scripts\python.exe" run.py setup

echo Starting the network server in its own window ...
start "Agent Trust Network server" cmd /k ".venv\Scripts\python.exe run.py server"
timeout /t 5 /nobreak >nul
start "" "http://127.0.0.1:8000/dashboard/"

echo.
echo  Dashboard:        http://127.0.0.1:8000/dashboard/
echo  See agents work:  double-click run-demo.bat
echo  Stop everything:  double-click stop-app.bat
echo  Admin token for the STOP button is the ADMIN_TOKEN line in the .env file.
echo.
pause
