#!/bin/bash

# Setup script for Linux/macOS
# This script creates a virtual environment and installs dependencies

set -e

echo "Setting up Python environment for dependency security audit..."

# Check if Python 3 is available
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is not installed"
    exit 1
fi

# Create virtual environment
echo "Creating virtual environment..."
python3 -m venv venv

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip

# Install dependencies from requirements.txt
echo "Installing dependencies..."
pip install -r requirements.txt

# Create logs directory
mkdir -p logs

echo "Environment setup complete!"
echo "To activate the environment, run: source venv/bin/activate"
