@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -B -X utf8 OdiseaStream.py
) else (
    python -B -X utf8 OdiseaStream.py
)
if errorlevel 1 pause
