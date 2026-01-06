import hashlib
import ipaddress
import logging
import os
import socket
from urllib.parse import urlparse

import joblib
import openpyxl
import requests
import yaml

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

MAX_DOWNLOAD_BYTES = 1024 * 1024  # 1 MB


def load_config(path):
    with open(path, "r") as f:
        # Use safe_load to avoid arbitrary object deserialization
        cfg = yaml.safe_load(f.read())
    if not isinstance(cfg, dict):
        raise ValueError("config must be a mapping")
    return cfg


def _is_allowed_url(url, allow_local=False):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only http/https URLs are allowed")
    host = parsed.hostname
    if not host:
        raise ValueError("URL must include a hostname")

    # resolve addresses and check if private
    try:
        for res in socket.getaddrinfo(host, None):
            ip = res[4][0]
            addr = ipaddress.ip_address(ip)
            if addr.is_private or addr.is_loopback:
                if not allow_local:
                    raise ValueError("URL resolves to a private or loopback address; disallowed by policy")
    except socket.gaierror:
        raise ValueError("Could not resolve host")
    return True


def fetch_remote_data(url, allow_local=False, timeout=(5, 10)):
    _is_allowed_url(url, allow_local=allow_local)
    with requests.get(url, timeout=timeout, stream=True) as r:
        r.raise_for_status()
        content = []
        total = 0
        for chunk in r.iter_content(chunk_size=8192):
            if chunk:
                total += len(chunk)
                if total > MAX_DOWNLOAD_BYTES:
                    raise ValueError("Downloaded content exceeds maximum allowed size")
                content.append(chunk)
        return b"".join(content).decode(r.encoding or "utf-8", errors="replace")


def read_excel(path, allow_legacy_excel=False):
    # Only accept .xlsx files by default to avoid legacy format issues
    _, ext = os.path.splitext(path)
    ext = ext.lower()
    if ext != ".xlsx":
        if not allow_legacy_excel:
            raise ValueError("Only .xlsx files are supported. Convert your file to .xlsx or set allow_legacy_excel=True in config to enable legacy formats")
        # If legacy allowed, fall back to xlrd
        import xlrd

        book = xlrd.open_workbook(path)
        sheet = book.sheet_by_index(0)
        return sheet.row_values(0)

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    # read first row (values_only=True yields the raw cell values)
    return list(next(ws.iter_rows(values_only=True)))


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def load_model(path, expected_hash=None, allow_unverified=False):
    if expected_hash is None and not allow_unverified:
        raise ValueError("Model loading requires an expected SHA256 hash unless allow_unverified=True is set in config")
    if expected_hash:
        actual = _sha256_file(path)
        if actual.lower() != expected_hash.lower():
            raise ValueError("Model file hash does not match expected value")
    # joblib.load uses pickle; caller must ensure model source integrity
    return joblib.load(path)

def main():
    try:
        cfg = load_config("config.yaml")
        data_url = cfg.get("data_url")
        excel_path = cfg.get("excel_path")
        model_path = cfg.get("model_path")
        model_hash = cfg.get("model_hash")
        allow_local = cfg.get("allow_local", False)
        allow_legacy_excel = cfg.get("allow_legacy_excel", False)
        allow_unverified_model = cfg.get("allow_unverified_model", False)

        if not all([data_url, excel_path, model_path]):
            raise ValueError("config must include data_url, excel_path, and model_path")

        data = fetch_remote_data(data_url, allow_local=allow_local)
        header = read_excel(excel_path, allow_legacy_excel=allow_legacy_excel)
        model = load_model(model_path, expected_hash=model_hash, allow_unverified=allow_unverified_model)
        print("Loaded", header, model)
    except Exception as e:
        logger.exception("Failed to run main: %s", e)
        raise


if __name__ == "__main__":
    main()
