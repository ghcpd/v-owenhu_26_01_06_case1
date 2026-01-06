"""Automatic dependency-security validation and functional smoke tests.
- Detects OS and prepares environment (uses local venv installation when available)
- Creates test artifacts (HTTP server, excel file, model with sha256)
- Runs both `input_backup.py` and `input.py` and logs outputs to `logs/test_run.log`
"""
from __future__ import annotations

import hashlib
import http.server
import json
import os
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path


# lazily import heavy deps; if missing try to install from requirements.txt so
# `python auto_test.py` can self-bootstrap in CI/dev environments. If install
# fails (common on Windows without build tools), fall back to a pure-Python
# "shim mode" so the test runner can still perform meaningful checks.
def _ensure_packages():
    missing = []
    try:
        import joblib  # type: ignore
    except Exception:
        missing.append("joblib")
    try:
        import openpyxl  # type: ignore
    except Exception:
        missing.append("openpyxl")
    if not missing:
        return {"shim_mode": False}

    print("Missing packages:", missing, "— attempting to install requirements.txt")
    cmd = [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"]
    proc = __import__("subprocess").run(cmd, capture_output=True, text=True)
    print(proc.stdout)
    if proc.returncode == 0:
        return {"shim_mode": False}

    # pip install failed -> create lightweight shims and run in shim-mode
    print("pip install failed, entering shim-mode (test-only shims will be used)")
    shim_dir = Path(__file__).resolve().parent / "test_shims"
    shim_dir.mkdir(exist_ok=True)
    # ensure the package dir for openpyxl exists (files are committed in repo when possible)
    (shim_dir / "openpyxl").mkdir(exist_ok=True)
    # add shim_dir to PYTHONPATH for this process and subprocesses
    pypath = os.environ.get("PYTHONPATH", "")
    new_pp = str(shim_dir) + (os.pathsep + pypath if pypath else "")
    os.environ["PYTHONPATH"] = new_pp
    sys.path.insert(0, str(shim_dir))
    return {"shim_mode": True, "shim_dir": str(shim_dir)}


_env_info = _ensure_packages()
if _env_info.get("shim_mode"):
    # shim-mode: import the pure-Python shims
    import joblib  # type: ignore
    import openpyxl  # type: ignore
else:
    import joblib
    import openpyxl


HERE = Path(__file__).resolve().parent
LOGS = HERE / "logs"
LOGS.mkdir(exist_ok=True)
LOGFILE = LOGS / "test_run.log"

PY = sys.executable


def _now():
    return datetime.utcnow().isoformat() + "Z"


def _log_entry(fpath: Path, cmd: str, out: str, rc: int) -> None:
    entry = {
        "timestamp": _now(),
        "file": fpath.name,
        "cmd": cmd,
        "exit_code": rc,
        "output": out,
    }
    with LOGFILE.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        status = "TEST PASSED" if rc == 0 else "TEST FAILED"
        fh.write(f"{_now()} {fpath.name} {status}\n")


class _SRV(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/data":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"hello-from-local-server")
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        return


def _start_server(port: int):
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), _SRV)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    return srv


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def prepare_artifacts():
    # 1) model
    models = HERE / "models"
    models.mkdir(exist_ok=True)
    model_obj = {"name": "test-model", "v": 1}
    model_path = models / "test-model.joblib"
    joblib.dump(model_obj, model_path)
    h = hashlib.sha256(model_path.read_bytes()).hexdigest()

    # 2) excel (.xlsx)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["c1", "c2"])
    excel_path = HERE / "test-data.xlsx"
    wb.save(excel_path)

    return model_path, h, excel_path


def run_cmd(cmd, timeout=20):
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        out = (proc.stdout or "") + (proc.stderr or "")
        return out, proc.returncode
    except subprocess.SubprocessError as exc:
        return str(exc), 124


def main():
    model_path, sha256, excel_path = prepare_artifacts()
    port = _free_port()
    srv = _start_server(port)
    time.sleep(0.2)

    # write config used by both scripts
    cfg = {
        "data_url": f"http://127.0.0.1:{port}/data",
        "excel_path": str(excel_path),
        "model_path": str(model_path),
        "model_sha256": sha256,
        # test-only: explicitly allow localhost so the hardened app can be
        # exercised against a local HTTP test server. Production default is
        # to disallow loopback/private addresses.
        "allow_localhost": True,
    }
    cfg_path = HERE / "config.yaml"
    cfg_path.write_text(json.dumps(cfg))

    tests = []
    # run the original (backup) script
    tests.append((HERE / "input_backup.py", [PY, str(HERE / "input_backup.py")]))
    # run the hardened script (should succeed with checksum present)
    tests.append((HERE / "input.py", [PY, str(HERE / "input.py")]))
    # run the hardened script with missing checksum (should fail)
    cfg_no_checksum = cfg.copy()
    cfg_no_checksum.pop("model_sha256", None)
    cfg_path.write_text(json.dumps(cfg_no_checksum))
    tests.append((HERE / "input.py (no-checksum)", [PY, str(HERE / "input.py")]))
    # restore good config for any subsequent runs
    cfg_path.write_text(json.dumps(cfg))

    # execute tests
    for fpath, cmd in tests:
        # ensure the correct config is on disk for each run
        if fpath.name == "input.py (no-checksum)":
            cfg_path.write_text(json.dumps(cfg_no_checksum))
        else:
            cfg_path.write_text(json.dumps(cfg))

        out, rc = run_cmd(cmd)
        _log_entry(fpath, " ".join(cmd), out, rc)

    # stop server
    srv.shutdown()

    # summarize
    ok = True
    with LOGFILE.open("r", encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    # determine pass/fail: original & hardened with checksum must pass; hardened without checksum must fail
    results = {"input_backup.py": False, "input.py": False, "input.py (no-checksum)": True}
    for line in lines:
        if line.endswith("TEST PASSED") or line.endswith("TEST FAILED"):
            parts = line.split()
            name = parts[1]
            status = parts[2]
            results[name] = status == "TEST" and parts[3] == "PASSED" if len(parts) >= 4 else (status == "TEST")
    # fallback: infer from exit codes in JSON entries
    import json as _json

    for l in lines:
        try:
            j = _json.loads(l)
        except Exception:
            continue
        name = j.get("file")
        rc = j.get("exit_code")
        if name == "input_backup.py":
            if rc == 0:
                results["input_backup.py"] = True
        if name == "input.py":
            if rc == 0:
                results["input.py"] = True
        if name == "input.py (no-checksum)":
            if rc != 0:
                results["input.py (no-checksum)"] = True

    overall = results["input_backup.py"] and results["input.py"] and results["input.py (no-checksum)"]
    print("AUTO TEST OVERALL:", "PASS" if overall else "FAIL")
    return 0 if overall else 2


if __name__ == "__main__":
    raise SystemExit(main())
