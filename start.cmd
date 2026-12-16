@echo off
cd /d "%~dp0"
start "" /B pythonw "%~dp0src\daemon.py"
