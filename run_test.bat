@echo off
python -m venv .venv
.venv\Scripts\pip.exe install --upgrade pip
.venv\Scripts\pip.exe install -r requirements.txt
.venv\Scripts\python.exe auto_test.py
IF %ERRORLEVEL% EQU 0 (
  echo TESTS PASSED
) ELSE (
  echo TESTS FAILED
)
