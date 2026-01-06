#!/usr/bin/env python3
import hashlib
import os
import platform
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

import joblib
import openpyxl

ROOT = Path(__file__).parent.resolve()
LOG_DIR = ROOT / "logs"
LOG_DIR.mkdir(exist_ok=True)
LOG_FILE = LOG_DIR / "test_run.log"

PY = sys.executable


def log_entry(name, cmd, output, exit_code):
    ts = datetime.utcnow().isoformat() + "Z"
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"{ts} | {name} | {cmd} | exit={exit_code}\n")
        f.write(output)
        f.write("\n---\n")
        f.write(("TEST PASSED\n" if exit_code == 0 else "TEST FAILED\n"))
        f.write("\n====\n")


def install_requirements():
    print("Installing requirements (best-effort)...")
    proc = subprocess.run([PY, "-m", "pip", "install", "-r", "requirements.txt"], capture_output=True, text=True)
    log_entry("install_requirements", "pip install -r requirements.txt", proc.stdout + proc.stderr, proc.returncode)
    if proc.returncode != 0:
        print("Warning: installing requirements failed; attempting per-package install as fallback")
        # try installing packages individually to maximize chance that some install
        with open(ROOT / "requirements.txt", "r", encoding="utf-8") as f:
            pkgs = [ln.strip() for ln in f.readlines() if ln.strip() and not ln.strip().startswith("#")]
        for pkg in pkgs:
            p = subprocess.run([PY, "-m", "pip", "install", pkg], capture_output=True, text=True)
            log_entry(f"install_{pkg}", f"pip install {pkg}", p.stdout + p.stderr, p.returncode)
            if p.returncode != 0:
                print(f"Warning: failed to install {pkg}; see logs for details")
        print("Continuing even if some packages failed to install; tests may still fail.")


def make_excel(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["col1", "col2", "col3"])
    wb.save(path)


def make_model(path, obj=None):
    if obj is None:
        obj = {"model": "dummy"}
    joblib.dump(obj, path)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def start_http_server(directory):
    # find free port
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    proc = subprocess.Popen([PY, "-m", "http.server", str(port), "--bind", "127.0.0.1"], cwd=str(directory), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # wait a bit
    time.sleep(0.5)
    return proc, port


def run_file(name, cmd):
    print(f"Running {name}: {cmd}")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    out = proc.stdout + proc.stderr
    log_entry(name, " ".join(cmd), out, proc.returncode)
    return proc.returncode


def main():
    # Install deps
    install_requirements()

    # Prepare test artifacts
    tmp = ROOT / "_test_artifacts"
    if tmp.exists():
        # attempt to remove; on Windows there may be transient locks — retry a few times
        for _ in range(5):
            try:
                shutil.rmtree(tmp)
                break
            except PermissionError:
                time.sleep(0.5)
        else:
            print("Warning: could not remove old _test_artifacts directory; proceeding to reuse it")
    tmp.mkdir(exist_ok=True)
    data_file = tmp / "data.txt"
    data_file.write_text("sample data for testing")

    excel_path = tmp / "sample.xlsx"
    make_excel(excel_path)

    model_path = tmp / "model.joblib"
    make_model(model_path)
    model_hash = sha256(model_path)

    # start http server to serve data.txt
    server_proc, port = start_http_server(tmp)
    data_url = f"http://127.0.0.1:{port}/data.txt"

    # create config for both runs
    cfg = {
        "data_url": data_url,
        "excel_path": str(excel_path),
        "model_path": str(model_path),
        "model_hash": model_hash,
        "allow_local": True
    }
    import yaml

    with open(ROOT / "config.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f)

    # Run backup (original) file
    rc1 = run_file("input_backup.py", [PY, "input_backup.py"])

    # Run secured input.py
    rc2 = run_file("input.py", [PY, "input.py"])

    # stop server
    server_proc.terminate()
    server_proc.wait(timeout=5)

    print(f"Results: backup_rc={rc1}, secured_rc={rc2}")
    overall = 0 if rc1 == 0 and rc2 == 0 else 2
    if overall == 0:
        print("All tests passed")
    else:
        print("Some tests failed; inspect logs/test_run.log")
    sys.exit(overall)


if __name__ == "__main__":
    main()
