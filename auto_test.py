import os
import sys
import subprocess
import platform
import venv
import socket
import time
from datetime import datetime

ROOT = os.path.abspath(os.path.dirname(__file__))
VENV_DIR = os.path.join(ROOT, ".test_env")
LOG_DIR = os.path.join(ROOT, "logs")
LOG_FILE = os.path.join(LOG_DIR, "test_run.log")
REQUIREMENTS = os.path.join(ROOT, "requirements.txt")


def _timestamp():
    return datetime.utcnow().isoformat() + "Z"


def _write_log(entry):
    os.makedirs(LOG_DIR, exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(entry + "\n")


def _find_free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _run(cmd, cwd=ROOT, timeout=300):
    proc = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout)
    return proc.returncode, proc.stdout


def main():
    # 1) Create venv
    print("Creating virtual environment...")
    if os.path.isdir(VENV_DIR):
        print("Removing existing .test_env")
        subprocess.run([sys.executable, "-c", f"import shutil; shutil.rmtree('{VENV_DIR}')"])
    venv.create(VENV_DIR, with_pip=True)

    # Choose the venv python
    if platform.system() == "Windows":
        vpython = os.path.join(VENV_DIR, "Scripts", "python.exe")
    else:
        vpython = os.path.join(VENV_DIR, "bin", "python")

    # 2) Install requirements
    print("Installing requirements into virtual environment...")
    code, out = _run([vpython, "-m", "pip", "install", "--upgrade", "pip"]) 
    _write_log(f"{_timestamp()} | pip-upgrade | {vpython} -m pip install --upgrade pip | exit={code} | output:\n{out}")
    code, out = _run([vpython, "-m", "pip", "install", "-r", REQUIREMENTS])
    _write_log(f"{_timestamp()} | pip-install | {vpython} -m pip install -r requirements.txt | exit={code} | output:\n{out}")
    if code != 0:
        print("Failed to install requirements; see logs.")
        print(out)
        return 1

    # 3) Start a tiny HTTP server to serve remote data
    port = _find_free_port()
    server_dir = os.path.join(ROOT, "test_server")
    os.makedirs(server_dir, exist_ok=True)
    with open(os.path.join(server_dir, "data.txt"), "w", encoding="utf-8") as f:
        f.write("hello from local test server")

    server_proc = subprocess.Popen([vpython, "-m", "http.server", str(port), "--directory", server_dir], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    time.sleep(1)

    try:
        # 4) Create test resources (excel, model, config) inside the venv environment
        create_cmd = [vpython, "-c", (
            "from xlwt import Workbook; wb=Workbook(); ws=wb.add_sheet('S'); ws.write(0,0,'col1'); ws.write(0,1,'col2'); wb.save('test.xls');"
            "import joblib, hashlib, json, yaml; model={'name':'demo'}; joblib.dump(model,'model.pkl');"
            f"h=hashlib.sha256(open('model.pkl','rb').read()).hexdigest(); cfg={{'data_url':'http://127.0.0.1:{port}/data.txt','excel_path':'test.xls','model_path':'model.pkl','model_checksum':h}};"
            "open('config.json','w',encoding='utf-8').write(json.dumps(cfg)); open('config.yaml','w',encoding='utf-8').write(yaml.safe_dump(cfg))"
        )]
        code, out = _run(create_cmd)
        _write_log(f"{_timestamp()} | create-resources | {create_cmd} | exit={code} | output:\n{out}")
        if code != 0:
            print("Failed to create test resources:")
            print(out)
            return 1

        # 5) Run input_backup.py
        print("Running input_backup.py...")
        cmd = [vpython, os.path.join(ROOT, "input_backup.py")]
        code, out = _run(cmd)
        _write_log(f"{_timestamp()} | run | {' '.join(cmd)} | exit={code} | output:\n{out}")
        status = "TEST PASSED" if code == 0 else "TEST FAILED"
        _write_log(f"{_timestamp()} | result | input_backup.py | {status}")

        # 6) Run secured input.py
        print("Running input.py (secured)...")
        cmd2 = [vpython, os.path.join(ROOT, "input.py")]
        code2, out2 = _run(cmd2)
        _write_log(f"{_timestamp()} | run | {' '.join(cmd2)} | exit={code2} | output:\n{out2}")
        status2 = "TEST PASSED" if code2 == 0 else "TEST FAILED"
        _write_log(f"{_timestamp()} | result | input.py | {status2}")

        print("Runs complete. See logs/test_run.log for details.")
        return 0 if (code == 0 and code2 == 0) else 2

    finally:
        # Terminate server
        try:
            server_proc.terminate()
            server_proc.wait(timeout=3)
        except Exception:
            server_proc.kill()


if __name__ == "__main__":
    sys.exit(main())