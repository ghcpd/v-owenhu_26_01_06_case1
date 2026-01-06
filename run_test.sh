#!/usr/bin/env bash
set -euo pipefail
# Create venv and install deps locally, then run both scripts
python -m venv .test_env
. .test_env/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

python input_backup.py || true
python input.py || true

echo "Manual run finished."