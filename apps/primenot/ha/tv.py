import json
import sys
import time
from pathlib import Path

from samsungtvws import SamsungTVWS
from samsungtvws.rest import SamsungTVRest

HOST = "192.168.1.128"
PRIME = "3201910019365"
BASE = Path(__file__).resolve().parent


def ws():
    return SamsungTVWS(
        HOST,
        port=8002,
        token_file=str(BASE / "token"),
        name="Home Assistant",
        timeout=15,
        key_press_delay=0.4,
    )


def estado():
    print(json.dumps(SamsungTVRest(HOST, port=8001, timeout=5).rest_app_status(PRIME)))


def abrir():
    print(json.dumps(SamsungTVRest(HOST, port=8001, timeout=5).rest_app_run(PRIME)))


def teclas(lista):
    tv = ws()
    for k in lista.split(","):
        k = k.strip()
        if k.startswith("espera"):
            time.sleep(float(k[6:] or 1))
        elif k:
            tv.send_key(k)
    tv.close()
    print("ok")


def cerrar():
    print(json.dumps(SamsungTVRest(HOST, port=8001, timeout=5).rest_app_close(PRIME)))


def http(valor):
    import requests
    metodo, puerto_ruta, cuerpo = (valor.split("|", 2) + ["", "", ""])[:3]
    url = f"http://{HOST}:{puerto_ruta}"
    r = requests.request(metodo, url, data=cuerpo.encode() if cuerpo else None,
                         headers={"Content-Type": "text/plain; charset=utf-8"}, timeout=8)
    print(r.status_code, r.headers.get("Location", ""), r.text[:500])


def sdb(valor):
    import sdb as canal
    print(canal.orden(valor))


def lanzar(app):
    import sdb as canal
    print(canal.orden(f"0 was_execute {app}"))


def instalar(valor):
    import re
    import requests
    import firma
    import sdb as canal
    url, paquete = valor.split("|", 1)
    if not re.match(r"^https://(raw\.githubusercontent\.com|github\.com|cdn\.jsdelivr\.net/gh)/ddm19/", url):
        sys.exit("origen no permitido")
    if not re.fullmatch(r"[A-Za-z0-9]{10}", paquete):
        sys.exit("paquete no valido")
    apps = BASE / "apps"
    apps.mkdir(exist_ok=True)
    origen = apps / "origen.wgt"
    origen.write_bytes(requests.get(url, timeout=60).content)
    firmado = apps / f"{paquete}.wgt"
    firma.firmar_wgt(origen, firmado, BASE / "cert")
    print(canal.instalar(str(firmado), paquete))


def primenot(destino=""):
    import subprocess
    subprocess.Popen([sys.executable, str(BASE / "primenot.py"), destino], cwd=str(BASE), start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("ok")


def vigilante():
    import subprocess
    subprocess.Popen([sys.executable, str(BASE / "vigilante.py")], cwd=str(BASE), start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("ok")


def youtube(valor=""):
    import subprocess
    if valor == "estado":
        subprocess.run([sys.executable, str(BASE / "youtube.py"), "estado"], check=False)
        return
    subprocess.Popen([sys.executable, str(BASE / "youtube.py")], cwd=str(BASE), start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("ok")


acciones = {"http": http, "cerrar": cerrar, "estado": estado, "abrir": abrir, "teclas": teclas,
            "sdb": sdb, "lanzar": lanzar, "instalar": instalar, "primenot": primenot, "vigilante": vigilante,
            "youtube": youtube}
accion = sys.argv[1] if len(sys.argv) > 1 else ""
if accion not in acciones:
    sys.exit("accion invalida")
args = [a for a in sys.argv[2:3] if a]
acciones[accion](*args)
