"""Hardened version of the original script (dependency-security fixes):
- use yaml.safe_load
- validate remote URLs (no private IPs, require http/https)
- add timeouts and response checks for requests
- prefer openpyxl for .xlsx and restrict file sizes
- verify model integrity (sha256) and require model to be in a trusted directory
- robust error handling and logging
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import logging
import os
import socket
import sys
from pathlib import Path
from typing import Any, Dict

import joblib
import openpyxl
import requests
import yaml

_LOG = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

MAX_EXCEL_BYTES = 5 * 1024 * 1024  # 5 MB
TRUSTED_MODEL_DIR = Path("./models").resolve()


def load_config(path: str) -> Dict[str, Any]:
    """Safely load YAML and validate minimal schema."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"config not found: {path}")
    with p.open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    if not isinstance(cfg, dict):
        raise ValueError("config must be a mapping")
    # minimal required keys
    for k in ("data_url", "excel_path", "model_path"):
        if k not in cfg:
            raise KeyError(f"missing config key: {k}")
    return cfg


def _is_private_address(host: str) -> bool:
    """Resolve host and determine if any resolved IP is private/loopback."""
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        # cannot resolve -> treat as non-private (will fail later if invalid)
        return False
    for info in infos:
        addr = info[4][0]
        try:
            ip = ipaddress.ip_address(addr)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                return True
        except ValueError:
            continue
    return False


def fetch_remote_data(url: str, *, timeout: float = 5.0, allow_localhost: bool = False) -> str:
    """Fetch remote text with basic hardening against SSRF and slow requests.

    By default private and loopback addresses are refused. For test or
    bootstrap scenarios an explicit `allow_localhost=True` config option may
    be provided (only localhost/::1 are allowed when opt-in is used).
    """
    if not url.startswith(("http://", "https://")):
        raise ValueError("only http(s) URLs are allowed")
    # simple host check to mitigate SSRF
    host = url.split("//", 1)[1].split("/", 1)[0].split(":")[0]
    # allow explicit localhost opt-in for tests, but keep all other private
    # addresses blocked by default
    if _is_private_address(host):
        if allow_localhost and host in ("127.0.0.1", "::1", "localhost"):
            pass
        else:
            raise ValueError("refusing to fetch private or loopback address")

    try:
        with requests.Session() as s:
            r = s.get(url, timeout=timeout, allow_redirects=True)
            r.raise_for_status()
            ctype = r.headers.get("Content-Type", "")
            if not (ctype.startswith("text/") or "json" in ctype or ctype == ""):
                raise ValueError(f"unexpected content-type: {ctype}")
            # enforce a sane size limit
            if int(r.headers.get("Content-Length", 0)) > 2 * 1024 * 1024:
                raise ValueError("remote response too large")
            return r.text
    except requests.RequestException as exc:
        _LOG.exception("failed to fetch remote data")
        raise


def read_excel(path: str) -> list:
    """Read only the first row from an Excel file (supports .xlsx via openpyxl, .xls via xlrd).
    - enforce file existence, extension whitelist and size limit
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(path)
    if p.stat().st_size > MAX_EXCEL_BYTES:
        raise ValueError("excel file too large")
    suffix = p.suffix.lower()
    if suffix == ".xlsx":
        wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
        ws = wb.worksheets[0]
        row = [cell.value for cell in next(ws.iter_rows(max_row=1))]
        wb.close()
        return row
    elif suffix == ".xls":
        # legacy support (xlrd==1.2.0 is required to read .xls/.xlsx in older codepaths)
        import xlrd

        book = xlrd.open_workbook(str(p))
        sheet = book.sheet_by_index(0)
        return sheet.row_values(0)
    else:
        raise ValueError("unsupported excel file type")


def _sha256_of_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def load_model(path: str, expected_sha256: str | None = None) -> Any:
    """Safely load a joblib (pickle-based) model with safeguards:
    - require model to live under a trusted directory
    - require sha256 verification unless explicit opt-in is provided in config
    """
    p = Path(path).resolve()
    if TRUSTED_MODEL_DIR not in p.parents and p != TRUSTED_MODEL_DIR:
        raise PermissionError("model must reside in the trusted model directory")
    if expected_sha256:
        actual = _sha256_of_file(p)
        if actual != expected_sha256:
            raise ValueError("model checksum mismatch")
    else:
        raise ValueError("missing required model_sha256 in config; refusing to load unverified model")

    # joblib uses pickle under the hood; only load after verification
    try:
        return joblib.load(str(p))
    except Exception:
        _LOG.exception("model load failed")
        raise


def main() -> int:
    try:
        cfg = load_config("config.yaml")
        # ensure trusted model dir exists
        TRUSTED_MODEL_DIR.mkdir(parents=True, exist_ok=True)

        data = fetch_remote_data(cfg["data_url"], allow_localhost=bool(cfg.get("allow_localhost", False)))
        header = read_excel(cfg["excel_path"])
        model = load_model(cfg["model_path"], expected_sha256=cfg.get("model_sha256"))
        print("Loaded", header, type(model).__name__)
        return 0
    except Exception as exc:
        _LOG.error("fatal error: %s", exc)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
