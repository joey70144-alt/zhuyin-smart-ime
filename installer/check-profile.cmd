@echo off
chcp 65001 >nul
setlocal
set "PIMEROOT=%ProgramFiles(x86)%\PIME"
if not exist "%PIMEROOT%\PIMELauncher.exe" set "PIMEROOT=%ProgramFiles%\PIME"
"%PIMEROOT%\python\python3\python.exe" -X utf8 "%~dp0register_profile.py" diagnose
pause
