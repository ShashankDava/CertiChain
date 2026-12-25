@echo off
cd /d "%~dp0"
powershell -NoProfile -File scripts\services.ps1 -Action Start
exit /b %errorlevel%
