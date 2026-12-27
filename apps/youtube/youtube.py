import ipaddress
import json
import os
import re
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib import parse, request

BASE = Path(__file__).resolve().parent
PID = BASE / "youtube.pid"
DATOS = BASE / "youtube.json"
LOG = BASE / "youtube.log"
NOMBRE = "TV comedor TT Francis"
TELE = "192.168.1.128"
PUERTO = 8796
RED = ipaddress.ip_network("192.168.1.0/24")
SSDP = ("239.255.255.250", 1900)
DIAL = "urn:dial-multiscreen-org:service:dial:1"
OFICIAL = "111299001912"
TIZENTUBE = "xvvl3S1TT1.TizenTubeStandalone"

cerrojo = threading.Lock()
abriendo = threading.Lock()


def anota(texto):
    if LOG.exists() and LOG.stat().st_size > 100_000:
        LOG.write_text("\n".join(LOG.read_text().splitlines()[-200:]) + "\n")
    with LOG.open("a") as f:
        f.write(f"{datetime.now():%d-%m %H:%M:%S} {texto}\n")


def datos(**nuevos):
    with cerrojo:
        try:
            d = json.loads(DATOS.read_text())
        except (OSError, ValueError):
            d = {}
        cambios = {k: v for k, v in nuevos.items() if v and d.get(k) != v}
        if "uuid" not in d:
            cambios["uuid"] = str(uuid.uuid4())
        if cambios:
            d.update(cambios)
            DATOS.write_text(json.dumps(d))
            DATOS.chmod(0o600)
        return d


def pide(ruta, metodo="GET", espera=2):
    with request.urlopen(request.Request(f"http://{TELE}:{ruta}", method=metodo), timeout=espera) as r:
        return json.loads(r.read() or b"{}")


def servicio():
    try:
        d = pide("8091/youtube")
    except (OSError, ValueError):
        return None
    return d


def app(ident, metodo="GET"):
    try:
        return pide(f"8001/api/v2/applications/{ident}", metodo)
    except (OSError, ValueError):
        return {}


def ficha():
    try:
        d = pide("8001/api/v2/")["device"]
    except (OSError, ValueError, KeyError):
        return None
    datos(mac=d.get("wifiMac"))
    return d


def despertar():
    mac = datos().get("mac", "")
    if not re.fullmatch(r"([0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}", mac):
        return
    paquete = b"\xff" * 6 + bytes.fromhex(mac.replace(":", "")) * 16
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for destino in (str(RED.broadcast_address), "255.255.255.255"):
            s.sendto(paquete, (destino, 9))


def encender(limite):
    primera = True
    while time.monotonic() < limite:
        d = ficha()
        if d and d.get("PowerState", "on") == "on":
            return primera
        primera = False
        despertar()
        time.sleep(1)
    raise TimeoutError("la tele no se enciende")


def lanzar():
    import sdb
    sdb.orden(f"0 was_execute {TIZENTUBE}")


def filtrado(segundos):
    s = servicio()
    return bool(s) and s["ahora"] - s["ultimaConexion"] < segundos * 1000


def abrir(cerrar=False):
    with abriendo:
        inicio = time.monotonic()
        limite = inicio + 75
        encendida = encender(limite)
        s = servicio()
        while not s or not s.get("filtro"):
            if time.monotonic() > limite:
                raise TimeoutError("el filtro no responde")
            time.sleep(1)
            s = servicio()
        intentos = lanzado = 0
        while time.monotonic() < limite:
            pasado = time.monotonic() - lanzado
            if not intentos or pasado > 25 or pasado > 8 and not filtrado(pasado + 1):
                if intentos or cerrar:
                    app(OFICIAL, "DELETE")
                    time.sleep(2)
                try:
                    lanzar()
                except Exception as e:
                    anota(f"lanzar: {e}")
                intentos += 1
                lanzado = time.monotonic()
            time.sleep(1)
            s = servicio()
            if s and s["enlaces"] and s["pantalla"] and s["conClave"]:
                anota(f"abierto en {time.monotonic() - inicio:.0f} s, encendida={encendida}, intentos={intentos}")
                return
        raise TimeoutError("YouTube no se conecta")


def emparejar(codigo):
    campos = parse.urlencode({"codigo": codigo, "nombre": NOMBRE, "dispositivo": datos()["uuid"]})
    pide(f"8091/emparejar?{campos}", "POST", 15)


def recibir(codigo):
    try:
        abrir()
        if codigo:
            emparejar(codigo)
        anota("movil enlazado" if codigo else "abierto sin codigo")
    except OSError as e:
        anota(f"fallo al enviar: {e}")


def ip_propia():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect((TELE, 9))
        return s.getsockname()[0]


class Dial(BaseHTTPRequestHandler):
    server_version = "Linux/1 UPnP/1.0 TV/1"
    sys_version = ""
    timeout = 10

    def log_message(self, *a):
        pass

    def responde(self, codigo, cuerpo="", **cabeceras):
        b = cuerpo.encode()
        self.send_response(codigo)
        for k, v in cabeceras.items():
            self.send_header(k.replace("_", "-"), v)
        if b:
            self.send_header("Content-Type", "text/xml; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def permitida(self):
        origen = self.headers.get("Origin", "")
        anfitrion = self.headers.get("Host", "").split(":")[0]
        web = origen.startswith("http") and not re.fullmatch(r"https://([\w-]+\.)*youtube\.com", origen)
        if ipaddress.ip_address(self.client_address[0]) in RED and anfitrion == self.server.ip and not web:
            return True
        self.responde(403)
        return False

    def do_GET(self):
        if not self.permitida():
            return
        ruta = self.path.split("?")[0]
        raiz = f"http://{self.server.ip}:{PUERTO}"
        if ruta == "/dd.xml":
            return self.responde(200, f"""<?xml version="1.0"?>
<root xmlns="urn:schemas-upnp-org:device-1-0"><specVersion><major>1</major><minor>0</minor></specVersion>
<device><deviceType>urn:dial-multiscreen-org:device:dial:1</deviceType><friendlyName>{NOMBRE}</friendlyName>
<manufacturer>Francis</manufacturer><modelName>TizenTube</modelName><UDN>uuid:{datos()['uuid']}</UDN>
<serviceList><service><serviceType>{DIAL}</serviceType><serviceId>urn:dial-multiscreen-org:serviceId:dial</serviceId>
<controlURL>/nada</controlURL><eventSubURL>/nada</eventSubURL><SCPDURL>/nada</SCPDURL></service></serviceList></device></root>""",
                                 Application_URL=f"{raiz}/apps")
        if ruta == "/apps/YouTube":
            s = servicio()
            activo = bool(s and s["enlaces"])
            return self.responde(200, f"""<?xml version="1.0" encoding="UTF-8"?>
<service xmlns="urn:dial-multiscreen-org:schemas:dial" dialVer="2.1"><name>YouTube</name><options allowStop="false"/>
<state>{'running' if activo else 'stopped'}</state>{'<link rel="run" href="run"/>' if activo else ''}
<additionalData></additionalData></service>""")
        self.responde(404)

    def do_POST(self):
        if not self.permitida():
            return
        if self.path == "/primenot" and self.client_address[0] == TELE:
            if not primenot_reciente():
                anota("primen't abierto desde su icono")
                abrir_primenot("icono")
            return self.responde(204)
        if self.path.split("?")[0] != "/apps/YouTube":
            return self.responde(404)
        largo = int(self.headers.get("Content-Length") or 0)
        if largo > 4096:
            return self.responde(413)
        campos = parse.parse_qs(self.rfile.read(largo).decode("utf-8", "replace"))
        codigo = campos.get("pairingCode", [""])[0]
        if codigo and not re.fullmatch(r"[\w-]{4,80}", codigo):
            return self.responde(400)
        anota(f"cast desde {self.client_address[0]}, campos {sorted(campos)}")
        threading.Thread(target=recibir, args=(codigo,), daemon=True).start()
        self.responde(201, LOCATION=f"http://{self.server.ip}:{PUERTO}/apps/YouTube/run")

    def do_DELETE(self):
        if self.permitida():
            self.responde(405)


def anunciar(ip):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
    s.bind(SSDP)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, struct.pack("4s4s", socket.inet_aton(SSDP[0]), socket.inet_aton(ip)))
    salida = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    salida.bind((ip, 0))
    ident = datos()["uuid"]
    while True:
        try:
            mensaje, origen = s.recvfrom(2048)
            if not mensaje.startswith(b"M-SEARCH") or ipaddress.ip_address(origen[0]) not in RED:
                continue
            busca = re.search(rb"(?im)^ST:\s*(\S+)", mensaje)
            if not busca or busca[1].decode("latin1") not in (DIAL, f"uuid:{ident}"):
                continue
            salida.sendto((f"HTTP/1.1 200 OK\r\nCACHE-CONTROL: max-age=1800\r\nEXT:\r\nLOCATION: http://{ip}:{PUERTO}/dd.xml\r\n"
                           f"SERVER: Linux/1 UPnP/1.0 TV/1\r\nST: {DIAL}\r\nUSN: uuid:{ident}::{DIAL}\r\n\r\n").encode(), origen)
        except OSError:
            time.sleep(1)


def primenot_abierto():
    try:
        return b"primenot.py" in Path(f"/proc/{int((BASE / 'primenot.pid').read_text())}/cmdline").read_bytes()
    except (OSError, ValueError):
        return False


def abrir_primenot(destino):
    subprocess.Popen([sys.executable, str(BASE / "primenot.py"), destino], cwd=str(BASE), start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def primenot_reciente():
    try:
        return primenot_abierto() and time.time() - (BASE / "primenot.pid").stat().st_mtime < 25
    except OSError:
        return False


def vigilar():
    antes = None
    revisado = 0
    while True:
        abierto = primenot_abierto()
        time.sleep(5 if abierto else 1)
        try:
            ahora = bool(pide(f"8001/api/v2/applications/{OFICIAL}").get("running"))
        except (OSError, ValueError):
            antes = None
            time.sleep(4)
            continue
        if not abierto and (BASE / "primenot.puerto").exists() and time.monotonic() - revisado > 30:
            revisado = time.monotonic()
            abrir_primenot("reenganchar")
        if ahora != antes:
            anota(f"motor {'en marcha' if ahora else 'parado'}{' al encender' if antes is None else ''}")
        if ahora and antes is None and not abriendo.locked():
            time.sleep(15)
            s = servicio()
            if s and not s["enlaces"] and not filtrado(20) and not abriendo.locked():
                anota("motor precargado sin filtro, se cierra")
                app(OFICIAL, "DELETE")
        if ahora and antes is False and not abriendo.locked():
            desde = time.monotonic()
            while not (bien := filtrado(time.monotonic() - desde + 3)) and time.monotonic() - desde < 4:
                time.sleep(0.5)
            if not bien and not abriendo.locked() and servicio():
                anota("YouTube abierto sin filtro, se cambia")
                try:
                    abrir(cerrar=True)
                except OSError as e:
                    anota(f"fallo al cambiar: {e}")
        antes = ahora


def vivo():
    try:
        return b"youtube.py" in Path(f"/proc/{int(PID.read_text())}/cmdline").read_bytes()
    except (OSError, ValueError):
        return False


def main():
    if vivo():
        if PID.stat().st_mtime >= Path(__file__).stat().st_mtime:
            return
        os.kill(int(PID.read_text()), signal.SIGTERM)
        time.sleep(1)
    PID.write_text(str(os.getpid()))
    ip = ip_propia()
    ficha()
    servicio()
    web = ThreadingHTTPServer((ip, PUERTO), Dial)
    web.daemon_threads = True
    web.ip = ip
    threading.Thread(target=anunciar, args=(ip,), daemon=True).start()
    threading.Thread(target=vigilar, daemon=True).start()
    anota("en marcha")
    web.serve_forever()


if __name__ == "__main__":
    if sys.argv[1:] == ["estado"]:
        memoria = re.search(r"VmRSS.*", Path(f"/proc/{PID.read_text()}/status").read_text()) if vivo() else None
        print(json.dumps(servicio()), memoria and memoria[0], LOG.read_text()[-1500:] if LOG.exists() else "")
    else:
        main()
