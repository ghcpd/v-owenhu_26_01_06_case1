#!/bin/bash

echo "Running test for input_backup.py"
python3 input_backup.py
echo "Exit code: $?"

echo "Running test for input.py"
python3 input.py
echo "Exit code: $?"