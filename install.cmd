@echo off
setlocal
set "promptFlag=-ChooseProject"
if /i "%~1"=="--no-prompt" set "promptFlag="
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0install.ps1" -Quick %promptFlag%
set "result=%errorlevel%"
if defined promptFlag pause
exit /b %result%
