@echo off
setlocal
cd /d "%~dp0"
title Offline Intelligent Learning Assistant (ILA) - Server

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" start.py %*
) else (
    python start.py %*
)

set launch_status=%ERRORLEVEL%
if %launch_status% neq 0 if not defined ILA_UNATTENDED pause
exit /b %launch_status%
