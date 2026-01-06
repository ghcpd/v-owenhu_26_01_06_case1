import os
import yaml
import requests
import joblib
import hmac
import hashlib
import logging
from urllib.parse import urlparse

# prefer openpyxl for xlsx files; xlrd may be used for legacy xls files
try:
    import openpyxl
except Exception:
    openpyxl = None
try:
    import xlrd
except Exception:
    xlrd = None

def load_config(path):
    """Load YAML config safely using yaml.safe_load."""
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f.read())

def fetch_remote_data(url, timeout=5, allowed_hosts=None):
    """Fetch remote data with timeout and optional host whitelist.

    Raises ValueError on invalid URL or disallowed host.
    """
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only http/https URLs are allowed")
    host = parsed.hostname
    if allowed_hosts:
        hosts = [h.strip() for h in allowed_hosts.split(",") if h.strip()]
        if host not in hosts:
            raise ValueError(f"Host {host} not in allowed hosts")

    try:
        resp = requests.get(url, timeout=timeout)
        resp.raise_for_status()
        return resp.text
    except Exception as e:
        logging.exception("Failed to fetch remote data")
        raise

def read_excel(path):
    """Read first row (header) from Excel file. Supports .xlsx (preferred) and .xls (fallback).

    Uses openpyxl for .xlsx and xlrd for .xls. Raises RuntimeError if neither library is available.
    """
    _, ext = os.path.splitext(path.lower())
    if ext == ".xlsx":
        if not openpyxl:
            raise RuntimeError("openpyxl is required to read .xlsx files")
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        ws = wb.worksheets[0]
        return list(next(ws.iter_rows(values_only=True)))
    elif ext == ".xls":
        if not xlrd:
            raise RuntimeError("xlrd is required to read .xls files")
        book = xlrd.open_workbook(path)
        sheet = book.sheet_by_index(0)
        return sheet.row_values(0)
    else:
        raise ValueError("Unsupported Excel file extension; use .xls or .xlsx")

def _verify_model_signature(path, key_env="MODEL_SIGNING_KEY"):
    """Verify HMAC-SHA256 signature for the model. Signature stored in path + '.sig'.

    Raises ValueError if verification fails or signature/key missing.
    """
    key = os.environ.get(key_env)
    sig_path = f"{path}.sig"
    if not key:
        raise ValueError("Model signature key not set in environment")
    if not os.path.exists(sig_path):
        raise ValueError("Signature file missing for model")
    with open(path, "rb") as mf:
        data = mf.read()
    expected = hmac.new(key.encode(), data, hashlib.sha256).hexdigest()
    with open(sig_path, "r", encoding="utf-8") as sf:
        provided = sf.read().strip()
    if not hmac.compare_digest(expected, provided):
        raise ValueError("Model signature verification failed")
    return True


def load_model(path):
    """Load a joblib model only after verifying its HMAC signature.

    Requires environment variable MODEL_SIGNING_KEY and a signature file.
    """
    _verify_model_signature(path)
    return joblib.load(path)

def main():
    logging.basicConfig(level=logging.INFO)
    cfg = load_config("config.yaml")
    # Optional environment configuration
    allowed_hosts = os.environ.get("ALLOWED_HOSTS")
    data = fetch_remote_data(cfg["data_url"], timeout=5, allowed_hosts=allowed_hosts)
    header = read_excel(cfg["excel_path"])
    model = load_model(cfg["model_path"])
    print("Loaded", header, model)

if __name__ == "__main__":
    main()
