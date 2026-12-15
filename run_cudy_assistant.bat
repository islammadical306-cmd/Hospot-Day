@echo off
cd /d "%~dp0"
if exist .venv\Scripts\activate call .venv\Scripts\activate
python cudy_wr1200_assistant.py
pause
