@echo off
echo Setting up Teaching Assistant...
echo.

REM Check Python installation
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.9+ from https://python.org
    pause
    exit /b 1
)

echo Installing dependencies...
pip install -r requirements.txt

echo.
echo Setup complete!
echo.
echo IMPORTANT: Before running, you must:
echo 1. Copy .env.example to .env
echo 2. Add your Anthropic API key to .env
echo.
pause
