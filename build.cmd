@echo off
setlocal
cd /d "%~dp0"
python -m PyInstaller --noconfirm --clean --onefile --windowed --icon "%~dp0assets\icon.ico" --name ClientHunter --distpath "%~dp0dist" --workpath "%~dp0build\pyinstaller" --specpath "%~dp0build\pyinstaller" "%~dp0src\app.py"
if errorlevel 1 pause
endlocal
