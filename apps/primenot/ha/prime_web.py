import base64
import json
import os
import re
import socket
import struct
import time
import urllib.request

TV = "192.168.1.128"
APP = "PrimeDani1.PrimeWeb"
class Ws:
    def __init__(self, url):
        m = re.match(r"ws://([^:/]+):(\d+)(/.*)", url)
        self.s = socket.create_connection((m[1], int(m[2])), timeout=10)
        clave = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall(f"GET {m[3]} HTTP/1.1\r\nHost: {m[1]}:{m[2]}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {clave}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        cab = b""
        while b"\r\n\r\n" not in cab:
            cab += self.s.recv(1)
        if b" 101 " not in cab.split(b"\r\n")[0]:
            raise OSError(cab.split(b"\r\n")[0].decode())
        self.n = 0

    def _leer(self, k):
        d = bytearray()
        while len(d) < k:
            p = self.s.recv(min(k - len(d), 1 << 18))
            if not p:
                raise OSError("cerrado")
            d += p
        return bytes(d)

    def _trama(self):
        datos = b""
        while True:
            a, b = self._leer(2)
            k = b & 127
            if k == 126:
                k = struct.unpack(">H", self._leer(2))[0]
            elif k == 127:
                k = struct.unpack(">Q", self._leer(8))[0]
            datos += self._leer(k)
            if a & 0x80:
                return datos.decode("utf-8", "replace")

    def cmd(self, metodo, **params):
        self.n += 1
        carga = json.dumps({"id": self.n, "method": metodo, "params": params}).encode()
        masc = os.urandom(4)
        k = len(carga)
        if k < 126:
            cab = bytes([0x81, 0x80 | k])
        elif k < 65536:
            cab = bytes([0x81, 0xFE]) + struct.pack(">H", k)
        else:
            cab = bytes([0x81, 0xFF]) + struct.pack(">Q", k)
        self.s.sendall(cab + masc + bytes(c ^ masc[i % 4] for i, c in enumerate(carga)))
        while True:
            m = json.loads(self._trama())
            if m.get("id") == self.n:
                return m.get("result", {})


def _pagina(puerto, espera=15):
    fin = time.time() + espera
    while time.time() < fin:
        try:
            for t in json.load(urllib.request.urlopen(f"http://{TV}:{puerto}/json", timeout=3)):
                if t.get("type") == "page" and t.get("webSocketDebuggerUrl"):
                    return t["webSocketDebuggerUrl"]
        except OSError:
            pass
        time.sleep(0.1)
    raise OSError("sin página de depuración")


def _sdb(orden):
    import sdb as canal
    for intento in range(4):
        try:
            return canal.orden(orden)
        except OSError:
            time.sleep(1.5)
    return canal.orden(orden)
