
import os
import sys
import time
import subprocess
import webbrowser
import urllib.request

folder = os.path.dirname(os.path.abspath(__file__))

python_exe = os.path.join(
    os.path.dirname(sys.executable), "python.exe"
)

command = [
    python_exe,
    "-m", "uvicorn",
    "main:app",
    "--host", "127.0.0.1",
    "--port", "8000"
]

subprocess.Popen(
    command,
    cwd=folder,
    creationflags=subprocess.CREATE_NEW_CONSOLE
)

url = "http://127.0.0.1:8000"

for _ in range(20):
    try:
        urllib.request.urlopen(url, timeout=1)
        webbrowser.open(url)
        break
    except Exception:
        time.sleep(1)
else:
    webbrowser.open(url)
