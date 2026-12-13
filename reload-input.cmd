@echo off
chcp 65001 >nul
setlocal
set "PIMEROOT=%ProgramFiles(x86)%\PIME"
if not exist "%PIMEROOT%\PIMELauncher.exe" set "PIMEROOT=%ProgramFiles%\PIME"
if not exist "%PIMEROOT%\PIMELauncher.exe" (
 echo PIME launcher not found.
 pause
 exit /b 1
)
echo Reloading PIME only. Switch to another input method before running this tool.
"%PIMEROOT%\PIMELauncher.exe" /quit
if errorlevel 1 (
 echo PIME quit request failed. Please report this message.
 pause
 exit /b 1
)
timeout /t 2 /nobreak >nul
start "" "%PIMEROOT%\PIMELauncher.exe"
echo Reload requested. Switch back to Smart Zhuyin and test again.
pause
