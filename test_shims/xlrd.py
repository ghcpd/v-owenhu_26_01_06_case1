"""Minimal xlrd shim to read the JSON 'xlsx' files produced by the openpyxl shim.
Implements open_workbook(path) -> object with sheet_by_index(0).row_values(0)
"""
import json
from pathlib import Path


class _Sheet:
    def __init__(self, rows):
        self._rows = rows

    def row_values(self, idx):
        return self._rows[idx]


class _Book:
    def __init__(self, rows):
        self._rows = rows

    def sheet_by_index(self, idx):
        return _Sheet(self._rows)


def open_workbook(path):
    p = Path(path)
    text = p.read_text()
    payload = json.loads(text)
    rows = payload.get("rows", [])
    return _Book(rows)
