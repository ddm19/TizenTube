import json
import re
import socket
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from urllib import parse, request

BASE = Path(__file__).resolve().parent
SALIDA = BASE / "prueba_movil.log"
API = "https://www.youtube.com/api/lounge/"
DIAL = "urn:dial-multiscreen-org:service:dial:1"
inicio = time.monotonic()


def di(texto):
    with SALIDA.open("a") as f:
        f.write(f"{time.monotonic() - inicio:6.1f} {texto}\n")


def manda(url, datos=None, **cab):
    cuerpo = parse.urlencode(datos).encode() if isinstance(datos, dict) else datos
    return request.urlopen(request.Request(url, cuerpo, headers=cab), timeout=15)


def buscar():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(3)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
    s.sendto(f'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: "ssdp:discover"\r\nMX: 2\r\nST: {DIAL}\r\n\r\n'.encode(),
             ("239.255.255.250", 1900))
    vistos = {}
    try:
        while True:
            r = s.recvfrom(2048)[0].decode("latin1")
            u = re.search(r"(?i)location:\s*(\S+)", r)[1]
            if u in vistos:
                continue
            with manda(u) as d:
                vistos[u] = (re.search(r"<friendlyName>(.*?)<", d.read().decode())[1], d.headers.get("Application-URL"))
            di(f"encontrado {vistos[u][0]} {u}")
    except TimeoutError:
        return vistos


def trozos(texto):
    while texto:
        n, _, resto = texto.partition("\n")
        if not n.strip().isdigit():
            return
        yield from json.loads(resto[:int(n)])
        texto = resto[int(n):]


def main(video, segundos, nombre="TV comedor"):
    SALIDA.write_text("")
    elegido = next((a for n, a in buscar().values() if n.startswith(nombre)), None)
    if not elegido:
        return di("no aparece la tele")
    codigo = str(uuid.uuid4())
    with manda(f"{elegido.rstrip('/')}/YouTube", f"pairingCode={codigo}&theme=cl".encode(), **{"Content-Type": "text/plain"}) as r:
        di(f"lanzado {r.status}")
    pantalla = None
    while not pantalla and time.monotonic() - inicio < 90:
        time.sleep(1)
        try:
            with manda(API + "pairing/get_screen", {"pairing_code": codigo}) as r:
                pantalla = json.load(r)["screen"]
        except OSError:
            pass
    if not pantalla:
        return di("sin emparejar")
    di(f"emparejado con {pantalla.get('name')} {pantalla['screenId'][:8]}")
    ficha = pantalla["loungeToken"]
    base = {"app": "web", "mdx-version": "3", "name": "Prueba", "id": str(uuid.uuid4()), "device": "REMOTE_CONTROL",
            "capabilities": "que,dsdtr,atp,vsp", "magnaKey": "cloudPairedDevice", "ui": "false", "theme": "cl",
            "deviceContext": "user_agent=dunno&window_width_points=&window_height_points=&os_name=android&ms=",
            "loungeIdToken": ficha}
    with manda(API + "bc/bind?RID=1&VER=8&CVER=1&auth_failure_option=send_error", base) as r:
        eventos = list(trozos(r.read().decode()))
    sid = next(e[1][1] for e in eventos if e[1][0] == "c")
    gs = next(e[1][1] for e in eventos if e[1][0] == "S")
    comun = {"name": "Prueba", "loungeIdToken": ficha, "SID": sid, "AID": eventos[-1][0], "gsessionid": gs,
             "device": "REMOTE_CONTROL", "app": "youtube-desktop", "VER": "8", "v": "2"}
    di("conectado")

    def escucha():
        try:
            with request.urlopen(API + "bc/bind?" + parse.urlencode({**comun, "RID": "rpc", "CI": "0", "TYPE": "xmlhttp"}),
                                 timeout=segundos + 30) as r:
                while True:
                    n = r.readline().strip()
                    if not n:
                        return
                    for _, (tipo, *args) in json.loads(r.read(int(n))):
                        if tipo not in ("noop", "loungeStatus", "onVolumeChanged", "onHasPreviousNextChanged"):
                            di(f"{tipo} {json.dumps(args)[:230]}")
        except Exception as e:
            di(f"escucha: {e}")

    threading.Thread(target=escucha, daemon=True).start()
    n = 1

    def orden(nombre, **campos):
        nonlocal n
        n += 1
        with manda(API + "bc/bind?" + parse.urlencode({**comun, "RID": n}),
                   {"count": 1, "ofs": n - 1, "req0__sc": nombre, **{f"req0_{k}": v for k, v in campos.items()}}) as r:
            di(f"{nombre} {r.status}")

    for v in video.split(","):
        orden("setPlaylist", videoId=v)
        time.sleep(segundos)
        orden("getNowPlaying")
        time.sleep(2)
    orden("pause")
    time.sleep(2)
    di("fin")


if __name__ == "__main__":
    if sys.argv[1] == "fondo":
        subprocess.Popen([sys.executable, __file__, *sys.argv[2:]], start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=(BASE / "prueba_movil.err").open("w"))
    else:
        main(sys.argv[1], int(sys.argv[2]), *sys.argv[3:4])
