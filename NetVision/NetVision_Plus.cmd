@echo off
setlocal
title NetVision - Control Center
pushd "%~dp0" || exit /b 1
if not exist "venv\Scripts\python.exe" (
  echo Missing venv. Follow the Quick start steps in README.md first.
  pause
  exit /b 1
)
"venv\Scripts\python.exe" -u "start_plus.py"
if errorlevel 1 pause
popd
