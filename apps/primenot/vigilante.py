import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
PID = BASE / "vigilante.pid"
URL = "http://192.168.1.128:8001/api/v2/applications/3201910019365"


def vivo(fichero):
    try:
        os.kill(int(fichero.read_text()), 0)
        return True
    except (OSError, ValueError):
        return False


def prime_visible():
    with urllib.request.urlopen(URL, timeout=2) as r:
        d = json.load(r)
    return bool(d.get("running")) and bool(d.get("visible", True))


def cerrar_prime():
    req = urllib.request.Request(URL, method="DELETE")
    try:
        urllib.request.urlopen(req, timeout=3).read()
    except OSError:
        pass


def main():
    if vivo(PID):
        return
    PID.write_text(str(os.getpid()))
    espera = 1
    while True:
        try:
            if prime_visible():
                cerrar_prime()
                subprocess.Popen([sys.executable, str(BASE / "primenot.py"), ""], cwd=str(BASE), start_new_session=True,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                time.sleep(20)
            espera = 1
        except OSError:
            espera = 5
        time.sleep(espera)


if __name__ == "__main__":
    main()
