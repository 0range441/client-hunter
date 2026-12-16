@echo off
cd /d "%~dp0"
python "%~dp0src\auditor.py" --once
pause
