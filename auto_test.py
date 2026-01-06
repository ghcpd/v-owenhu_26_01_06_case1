import os
import platform
import subprocess
import datetime
import sys

def log(message):
    timestamp = datetime.datetime.now().isoformat()
    with open('logs/test_run.log', 'a') as f:
        f.write(f"[{timestamp}] {message}\n")

def run_command(cmd, description):
    log(f"Running {description}: {cmd}")
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=os.getcwd())
        log(f"Output: {result.stdout}")
        if result.stderr:
            log(f"Stderr: {result.stderr}")
        log(f"Exit code: {result.returncode}")
        status = "TEST PASSED" if result.returncode == 0 else "TEST FAILED"
        log(status)
        return result.returncode == 0
    except Exception as e:
        log(f"Error: {str(e)}")
        log("TEST FAILED")
        return False

def main():
    os.makedirs('logs', exist_ok=True)
    
    system = platform.system()
    log(f"Detected environment: {system}")
    
    if system == 'Windows':
        setup_cmd = 'run_test.bat'  # Assuming setup is minimal
        test_cmd = 'run_test.bat'
    else:
        setup_cmd = 'bash setup.sh'
        test_cmd = 'bash run_test.sh'
    
    # Setup
    run_command(setup_cmd, "setup")
    
    # Test both
    success1 = run_command(f"python input_backup.py", "input_backup.py")
    success2 = run_command(f"python input.py", "input.py")
    
    if success2 and not success1:
        log("Security fixes verified: secured version works, original has issues.")
    else:
        log("Unexpected results.")

if __name__ == "__main__":
    main()