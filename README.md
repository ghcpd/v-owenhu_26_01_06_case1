# Dependency Security Audit — input.py (summary)

## What I changed ✅
- Hardened `input.py` to mitigate dependency-related risks (safe YAML parsing, SSRF protections, timeouts, model integrity checks, limited Excel parsing).
- Kept a byte-for-byte copy of the original as `input_backup.py`.
- Added automated tests and environment scripts (`auto_test.py`, `setup.sh`, `run_test.*`, `Dockerfile`).
- Added `requirements.txt` with pinned versions and `report.json` with the audit details.

---

## Files generated (what to open first) 🔎
- `input_backup.py` — original source (unchanged).
- `input.py` — hardened, production-ready implementation.
- `report.json` — structured findings and remediation plans.
- `requirements.txt` — pinned dependencies used for tests.
- `auto_test.py` — automatic environment detection and validation runner.
- `setup.sh` / `run_test.sh` / `run_test.bat` — environment + test helpers.
- `Dockerfile` — container image to run `auto_test.py`.
- `logs/test_run.log` — test execution logs (created by `auto_test.py`).

---

## Summary of dependency security risks (short)
- yaml.load() (PyYAML): critical — arbitrary code execution via YAML constructors.
- joblib.load(): critical — pickle-based deserialization of untrusted model files.
- requests usage: high — no timeout, no host validation (SSRF/DoS risk).
- xlrd reliance: medium — deprecated/fragile for modern `.xlsx`; unpinned versions can break parsing.
- Missing dependency pinning: medium — allows accidental vulnerable transitive upgrades.

---

## How to reproduce (Linux/macOS)
1. ./setup.sh
2. ./run_test.sh

## How to reproduce (Windows)
1. run `run_test.bat` from PowerShell or cmd.exe

## How to run just the auto-check
- ./auto_test.py  (or)  .venv\Scripts\python.exe auto_test.py

## Interpreting `logs/test_run.log`
Each line is a JSON object with: timestamp, file, cmd, output, exit_code. Lines with `TEST PASSED` / `TEST FAILED` show final per-run status. The overall auto-test prints `AUTO TEST OVERALL: PASS` when all checks meet expected behaviour.
## Troubleshooting
- If `pip install -r requirements.txt` fails building wheels (error about `PyYAML` or similar), you are missing a C build toolchain.
  - On Windows: install **Build Tools for Visual Studio** (C++ workload) or use a prebuilt Python wheel.
  - On Linux: install `build-essential` and the Python dev headers (e.g. `python3-dev`).
  - CI: prefer official manylinux wheels or use an image that already has the packages installed.

---

## Recommendations (next steps) 💡
1. Integrate `requirements.txt` into CI and schedule weekly `dependabot` / SCA scans.
2. Replace pickle-based model exchange with a safer format (ONNX, TorchScript, or signed artifacts) where feasible.
3. Add runtime allowlist for remote endpoints and stronger model provenance checks (signatures).

