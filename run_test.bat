@echo off
REM Create venv and install deps, then run both scripts
python -m venv .test_env
.test_env\Scripts\python -m pip install --upgrade pip
.test_env\Scripts\python -m pip install -r requirements.txt

.test_env\Scripts\python input_backup.py
.test_env\Scripts\python input.py

echo Manual run finished.
