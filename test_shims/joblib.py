"""Minimal shim of joblib API used by tests — uses pickle under the hood.
This file is only for the auto_test.py shim-mode and MUST NOT be used in production.
"""
import pickle
from pathlib import Path


def dump(obj, filename):
    p = Path(filename)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("wb") as f:
        pickle.dump(obj, f)
    return [str(p)]


def load(filename):
    with open(filename, "rb") as f:
        return pickle.load(f)
