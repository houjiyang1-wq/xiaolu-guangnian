#!/usr/bin/env python3
import os
import subprocess
import time
from pathlib import Path
from urllib.request import urlopen


PYTHON = "/usr/local/bin/python3"
O5_WRAPPER = "/maixapp/modelbest/current/apps/map_omni_cam2/main.py"
MEMORY_SERVICE = "xiaolu-memoir.service"


def service_ready() -> bool:
    try:
        with urlopen("http://127.0.0.1:8787/health", timeout=0.8) as response:
            return response.status == 200
    except Exception:
        return False


def ensure_memory_service() -> bool:
    if service_ready():
        return True
    try:
        subprocess.run(
            ["systemctl", "start", MEMORY_SERVICE],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except OSError as error:
        print(f"xiaolu: cannot start memory service: {error}", flush=True)
        return False
    for _ in range(10):
        time.sleep(0.2)
        if service_ready():
            return True
    return False


def main() -> int:
    print("xiaolu: launching O5 Harness", flush=True)
    if not ensure_memory_service():
        print(
            "xiaolu: memory service is unavailable; launching chat without tools",
            flush=True,
        )
    if not Path(PYTHON).is_file():
        print(f"xiaolu: missing interpreter: {PYTHON}", flush=True)
        return 1
    if not Path(O5_WRAPPER).is_file():
        print(f"xiaolu: missing O5 wrapper: {O5_WRAPPER}", flush=True)
        return 1
    os.execv(PYTHON, [PYTHON, O5_WRAPPER])
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
