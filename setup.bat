@echo off
cd /d "%~dp0"
powershell -NoProfile -File scripts\setup.ps1
exit /b %errorlevel%
