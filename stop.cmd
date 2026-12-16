@echo off
cd /d "%~dp0"
powershell -NoProfile -Command "$p=Get-Content -Raw -Encoding UTF8 'data\heartbeat.json' | ConvertFrom-Json; if($p.pid){ Stop-Process -Id $p.pid -Force -ErrorAction SilentlyContinue; Write-Host ('stopped ' + $p.pid) }"
