@echo off

echo Running test for input_backup.py
python input_backup.py
echo Exit code: %errorlevel%

echo Running test for input.py
python input.py
echo Exit code: %errorlevel%