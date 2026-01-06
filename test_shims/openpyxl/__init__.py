"""Tiny pure-Python shim implementing the minimal openpyxl surface used in tests.
- Workbook() with .active and .save(path)
- load_workbook(path, ...)
- Worksheet.iter_rows(max_row=1) -> yields rows of cells with .value

This is a test-only shim; it serializes the workbook to a JSON blob at save() and
load_workbook reads that JSON back (keeps everything pure-python).
"""
import json
from pathlib import Path


class _Cell:
    def __init__(self, value):
        self.value = value


class Worksheet:
    def __init__(self):
        self._rows = []

    @property
    def max_row(self):
        return len(self._rows)

    def append(self, row):
        self._rows.append(list(row))

    def iter_rows(self, max_row=None):
        upto = 1 if max_row == 1 else len(self._rows)
        for r in self._rows[:upto]:
            yield [ _Cell(v) for v in r ]


class Workbook:
    def __init__(self):
        self._ws = Worksheet()
        self.worksheets = [self._ws]

    @property
    def active(self):
        return self._ws

    def save(self, path):
        path = Path(path)
        data = {"rows": self._ws._rows}
        path.write_text(json.dumps(data))

    def close(self):
        # no-op for the shim (real openpyxl closes file handles)
        return None


def load_workbook(path, read_only=False, data_only=False):
    p = Path(path)
    text = p.read_text()
    try:
        payload = json.loads(text)
        wb = Workbook()
        for r in payload.get("rows", []):
            wb.active.append(r)
        return wb
    except Exception:
        raise
