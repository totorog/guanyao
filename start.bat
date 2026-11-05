@echo off
setlocal
set PYTHONUTF8=1
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing. Follow README.md to create .venv and install requirements.txt.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" "scripts\launch.py" %*
if errorlevel 1 pause
