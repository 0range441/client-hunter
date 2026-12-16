@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo --- heartbeat ---
type "data\heartbeat.json" 2>nul
echo.
echo --- last log ---
powershell -NoProfile -Command "Get-Content -Encoding UTF8 'logs\agent.log' -Tail 15"
echo.
pause
