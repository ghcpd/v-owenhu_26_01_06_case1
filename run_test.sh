#!/bin/bash

# Run test script for Linux/macOS
# Tests both input_backup.py and the secured input.py

set -e

VENV_DIR="venv"
LOG_DIR="logs"

# Check if virtual environment exists
if [ ! -d "$VENV_DIR" ]; then
    echo "Virtual environment not found. Running setup.sh first..."
    bash setup.sh
fi

# Activate virtual environment
source "$VENV_DIR/bin/activate"

# Create logs directory if it doesn't exist
mkdir -p "$LOG_DIR"

echo "Running tests..."
python3 auto_test.py

echo "Tests completed. Check logs/test_run.log for details."
