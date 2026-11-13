import os
import sys
import time
import subprocess
import urllib.request
import urllib.error
import json

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

ARTIFACT_DIR = r"C:\Users\Vivek\.gemini\antigravity\brain\1434d863-00b4-42d1-81c1-92d91887846e"
SCREENSHOT_PATH = os.path.join(ARTIFACT_DIR, "page3_customer_risk.png")
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

def check_backend_ready(timeout=25):
    url = "http://127.0.0.1:8000/api/risk/summary"
    start = time.time()
    while time.time() - start < timeout:
        try:
            req = urllib.request.Request(url, headers={'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=3) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode('utf-8'))
                    if data.get("kpis", {}).get("total_customers") == 1918:
                        print("Backend verified: 1,918 customers loaded and Risk API responding 200 OK.")
                        return True
        except Exception:
            time.sleep(1)
    return False

def check_frontend_ready(timeout=20):
    url = "http://127.0.0.1:5173"
    start = time.time()
    while time.time() - start < timeout:
        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=2) as resp:
                if resp.status in (200, 304):
                    print("Frontend verified: HTTP 200 OK on http://127.0.0.1:5173.")
                    return True
        except Exception:
            time.sleep(0.5)
    return False

def main():
    log_dir = os.path.abspath("scratch")
    os.makedirs(log_dir, exist_ok=True)
    backend_log = open(os.path.join(log_dir, "backend_page3.log"), "w", encoding="utf-8")
    frontend_log = open(os.path.join(log_dir, "frontend_page3.log"), "w", encoding="utf-8")

    python_exe = os.path.abspath(r"customer_churn_clv\.venv\Scripts\python.exe")

    print(">>> 1. Starting FastAPI backend...")
    backend_proc = subprocess.Popen(
        [python_exe, "-u", "backend/run.py"],
        cwd=os.getcwd(),
        stdout=backend_log,
        stderr=subprocess.STDOUT
    )

    if not check_backend_ready():
        print("Backend failed to start. Check scratch/backend_page3.log")
        backend_proc.kill()
        sys.exit(1)

    print(">>> 2. Starting Frontend preview...")
    frontend_dir = os.path.abspath("frontend")
    vite_proc = subprocess.Popen(
        ["cmd", "/c", "npm", "run", "preview", "--", "--port", "5173", "--host", "127.0.0.1"],
        cwd=frontend_dir,
        stdout=frontend_log,
        stderr=subprocess.STDOUT
    )

    if not check_frontend_ready():
        print("Frontend failed to start. Check scratch/frontend_page3.log")
        vite_proc.kill()
        backend_proc.kill()
        sys.exit(1)

    print(">>> 3. Giving React app 6.5 seconds to fetch Page 3 API and render charts...")
    time.sleep(6.5)

    print(">>> 4. Taking headless Chrome screenshot of Page 3 (Customer Risk & Retention)...")
    chrome_cmd = [
        CHROME_PATH,
        "--headless=new",
        "--hide-scrollbars",
        "--window-size=1920,2800",
        f"--screenshot={SCREENSHOT_PATH}",
        "http://127.0.0.1:5173/?tab=retention"
    ]
    res = subprocess.run(chrome_cmd, capture_output=True, text=True)
    print(f"Chrome exit code: {res.returncode}")

    print(">>> 5. Shutting down background test servers...")
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(backend_proc.pid)], capture_output=True)
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(vite_proc.pid)], capture_output=True)
    backend_log.close()
    frontend_log.close()

    if os.path.exists(SCREENSHOT_PATH):
        size_kb = os.path.getsize(SCREENSHOT_PATH) / 1024
        print(f"SUCCESS: Screenshot saved at {SCREENSHOT_PATH} ({size_kb:.1f} KB)")
    else:
        print(f"ERROR: Screenshot file not found at {SCREENSHOT_PATH}")
        sys.exit(1)

if __name__ == "__main__":
    main()
