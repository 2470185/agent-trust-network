@echo off
rem Double-click to stop the Agent Trust Network server.
setlocal
cd /d "%~dp0"
set "FOUND="
for /f "tokens=5" %%p in ('netstat -ano ^| findstr /r /c:":8000 .*LISTENING"') do (
    taskkill /F /PID %%p >nul 2>nul && set "FOUND=1"
)
taskkill /F /FI "WINDOWTITLE eq Agent Trust Network server*" >nul 2>nul
if defined FOUND ( echo Agent Trust Network stopped. ) else ( echo It was not running. )
timeout /t 3 >nul
