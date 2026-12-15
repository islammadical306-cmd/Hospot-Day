@echo off
cd /d "%~dp0"
if not exist .venv (
  echo First run run_backend.bat once to create the environment and install packages.
  pause
  exit /b 1
)
call .venv\Scripts\activate
python desktop_app.py
