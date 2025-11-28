@echo off

python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo Python is not found. Please install Python from https://www.python.org/
    pause
    exit /b
)

if not exist .venv (
    echo Creating virtual environment...
    python -m venv .venv
)

echo Installing requirements...
.venv\Scripts\pip install -r requirements.txt

echo Starting Minecraft Server Manager...
.venv\Scripts\python manage_server.py

pause
