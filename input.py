import os
import sys
import json
import hashlib
import socket
from urllib.parse import urlparse

import requests
import xlrd
import joblib
import openpyxl
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

WORKSPACE_ROOT = os.path.abspath(os.path.dirname(__file__))


def load_config(path):
    """Load a JSON configuration file.

    JSON is used here to avoid needing PyYAML build tools in constrained
    environments; JSON parsing does not execute code.
    """
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _is_private_or_loopback(hostname):
    """Return True if hostname resolves to a loopback or private address.

    We allow http (non-HTTPS) only for localhost/private addresses to
    support local testing, otherwise require HTTPS.
    """
    try:
        infos = socket.getaddrinfo(hostname, None)
    except Exception:
        return False

    for family, _, _, _, sockaddr in infos:
        ip = sockaddr[0]
        # IPv4 private ranges and loopback
        if ip.startswith("127.") or ip == "::1":
            return True
        # RFC1918
        if ip.startswith(("10.", "172.", "192.")):
            return True
    return False


def fetch_remote_data(url, timeout=(5, 10)):
    """Fetch remote text with validation, retries and a timeout.

    - Validate scheme is http/https
    - Require HTTPS for non-local hosts
    - Use limited retries and connect/read timeouts
    """
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only http(s) URLs are allowed for data_url")

    host = parsed.hostname or ""
    if parsed.scheme != "https" and not _is_private_or_loopback(host):
        raise ValueError("Insecure HTTP is only permitted for localhost/private hosts")

    session = requests.Session()
    retries = Retry(total=3, backoff_factor=0.3, status_forcelist=(500, 502, 504))
    session.mount("https://", HTTPAdapter(max_retries=retries))
    session.mount("http://", HTTPAdapter(max_retries=retries))

    resp = session.get(url, timeout=timeout)
    resp.raise_for_status()
    return resp.text


def read_excel(path):
    """Read the first row of the first sheet from .xls or .xlsx files.

    Supports .xls (xlrd) and .xlsx (openpyxl). Performs path checks.
    """
    abs_path = os.path.abspath(path)
    if not os.path.isfile(abs_path):
        raise FileNotFoundError(f"Excel file not found: {path}")

    if not abs_path.startswith(WORKSPACE_ROOT):
        raise PermissionError("Excel path must be inside the repository workspace")

    _, ext = os.path.splitext(abs_path)
    ext = ext.lower()

    if ext == ".xls":
        book = xlrd.open_workbook(abs_path)
        sheet = book.sheet_by_index(0)
        return sheet.row_values(0)
    elif ext in (".xlsx", ".xlsm", ".xltx"):
        wb = openpyxl.load_workbook(abs_path, read_only=True, data_only=True)
        ws = wb[wb.sheetnames[0]]
        # return the first row values
        return [cell.value for cell in next(ws.iter_rows(min_row=1, max_row=1))]
    else:
        raise ValueError("Unsupported Excel file extension: must be .xls or .xlsx")


def _sha256_of_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def load_model(path, expected_checksum=None):
    """Load a joblib model after performing path and checksum checks.

    joblib.load de-serializes Python objects and can execute code from
    malicious pickles; we require a checksum or explicit trust boundary.
    """
    abs_path = os.path.abspath(path)
    if not os.path.isfile(abs_path):
        raise FileNotFoundError(f"Model file not found: {path}")

    if not abs_path.startswith(WORKSPACE_ROOT):
        raise PermissionError("Model path must be inside the repository workspace")

    checksum = _sha256_of_file(abs_path)
    if expected_checksum:
        if checksum != expected_checksum:
            raise ValueError("Model checksum mismatch: refusing to load unverified model")
    else:
        raise ValueError("Model checksum is required to safely load a joblib model")

    return joblib.load(abs_path)


def main():
    try:
        cfg = load_config("config.json")
        # Basic schema validation
        for k in ("data_url", "excel_path", "model_path"):
            if k not in cfg:
                raise KeyError(f"Missing required config key: {k}")

        data = fetch_remote_data(cfg["data_url"])
        header = read_excel(cfg["excel_path"])
        model = load_model(cfg["model_path"], expected_checksum=cfg.get("model_checksum"))

        print("Loaded", header, type(model))
        return 0

    except Exception as e:
        print("ERROR:", str(e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
