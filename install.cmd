@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" -Quick
set "result=%errorlevel%"
if /i not "%~1"=="--no-prompt" pause
exit /b %result%
