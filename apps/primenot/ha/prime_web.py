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
BUSQUEDA = "https://www.primevideo.com/search/ref=atv_nb_sug?phrase=la%20que%20se%20avecina"
LEER = """(() => {
  const b = [...document.querySelectorAll('a[data-testid="dp-atf-play-button"][href*="watch?gti="]')];
  const e = b.find(x => /resume/.test(x.href)) || b.find(x => /reanudar|continuar/i.test(x.innerText)) || b[0];
  return e ? e.href : '';
})()"""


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
        d = b""
        while len(d) < k:
            p = self.s.recv(k - len(d))
            if not p:
                raise OSError("cerrado")
            d += p
        return d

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


def _pagina(puerto):
    fin = time.time() + 15
    while time.time() < fin:
        try:
            for t in json.load(urllib.request.urlopen(f"http://{TV}:{puerto}/json", timeout=3)):
                if t.get("type") == "page" and t.get("webSocketDebuggerUrl"):
                    return t["webSocketDebuggerUrl"]
        except OSError:
            pass
        time.sleep(1)
    raise OSError("sin página de depuración")


def _sdb(orden):
    import sdb as canal
    for intento in range(4):
        try:
            return canal.orden(orden)
        except OSError:
            time.sleep(1.5)
    return canal.orden(orden)


LISTA = "location.host == 'www.primevideo.com' && document.readyState == 'complete' ? 'ok' : ''"
RESULTADO = """(() => {
  const a = document.querySelector('a[href*="0HHC502324Z5XLVFA2WCWMW36S"]') || [...document.querySelectorAll('a[href*="/detail/"]')].find(x => /avecina/i.test(x.innerText + ' ' + (x.getAttribute('aria-label') || '') + ' ' + ((x.querySelector('img') || {}).alt || '')));
  return a ? a.getAttribute('href') : '';
})()"""


def _esperar(puerto, expr, segundos):
    ws = None
    fin = time.time() + segundos
    while time.time() < fin:
        try:
            if ws:
                ws.s.close()
            ws = Ws(_pagina(puerto))
            v = ws.cmd("Runtime.evaluate", expression=expr, returnByValue=True).get("result", {}).get("value", "")
            if v:
                return ws, v
        except OSError:
            ws = None
        time.sleep(1)
    raise OSError(f"sin respuesta: {expr[:40]}")


def episodio():
    paquete = APP.split(".")[0]
    _sdb(f"0 kill {paquete}")
    time.sleep(1)
    r = _sdb(f"0 debug {APP}")
    m = re.search(r"port:\s*(\d+)", r)
    if not m:
        raise OSError(r.strip())
    try:
        ws, _ = _esperar(m[1], LISTA, 20)
        ws.cmd("Page.navigate", url=BUSQUEDA)
        time.sleep(2)
        ws, enlace = _esperar(m[1], RESULTADO, 15)
        ws.cmd("Runtime.evaluate", expression=f"setTimeout(() => location.assign({json.dumps(enlace)}), 100); 1")
        time.sleep(3)
        ws, href = _esperar(m[1], LEER, 15)
    finally:
        _sdb(f"0 kill {paquete}")
    g = re.search(r"gti=(amzn1\.dv\.gti\.[0-9a-f-]+)", href)
    return g[1] if g else ""
