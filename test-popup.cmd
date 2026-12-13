@echo off
chcp 65001 >nul
setlocal
set "PIMEROOT=%ProgramFiles(x86)%\PIME"
if not exist "%PIMEROOT%\python\python3\python.exe" set "PIMEROOT=%ProgramFiles%\PIME"
"%PIMEROOT%\python\python3\python.exe" -X utf8 "%PIMEROOT%\python\input_methods\smartzhuyin\candidate_window.py"
pause
