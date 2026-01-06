@echo off
REM Run test script for Windows
REM Tests both input_backup.py and the secured input.py

setlocal enabledelayedexpansion

set VENV_DIR=venv
set LOG_DIR=logs

REM Check if virtual environment exists
if not exist "%VENV_DIR%\" (
    echo Virtual environment not found. Running setup first...
    python -m venv %VENV_DIR%
    call %VENV_DIR%\Scripts\activate.bat
    pip install --upgrade pip
    pip install -r requirements.txt
)

REM Activate virtual environment
call %VENV_DIR%\Scripts\activate.bat

REM Create logs directory if it doesn't exist
if not exist "%LOG_DIR%" mkdir %LOG_DIR%

echo Running tests...
python auto_test.py

echo Tests completed. Check logs\test_run.log for details.
pause
