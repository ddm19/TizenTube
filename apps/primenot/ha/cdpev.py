import json
import queue
import socket
import struct
import threading
import time

import prime_web as p


class Cdp:
    def __init__(self, puerto, espera=15):
        self.ws = p.Ws(p._pagina(puerto, espera))
        self.ws.s.settimeout(None)
        self.ws.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.envio = threading.Lock()
        self.eventos = queue.Queue()
        self.respuestas = {}
        self.cv = threading.Condition()
        self.vivo = True
        threading.Thread(target=self._leer, daemon=True).start()

    def _leer(self):
        try:
            while True:
                m = json.loads(self.ws._trama())
                if "id" in m:
                    with self.cv:
                        self.respuestas[m["id"]] = m
                        self.cv.notify_all()
                else:
                    self.eventos.put(m)
        except Exception:
            self.vivo = False
            with self.cv:
                self.cv.notify_all()

    def enviar(self, metodo, **params):
        with self.cv:
            self.ws.n += 1
            n = self.ws.n
        carga = json.dumps({"id": n, "method": metodo, "params": params}).encode()
        k = len(carga)
        cab = bytes([0x81, 0x80 | k]) if k < 126 else (bytes([0x81, 0xFE]) + struct.pack(">H", k) if k < 65536 else bytes([0x81, 0xFF]) + struct.pack(">Q", k))
        with self.envio:
            self.ws.s.sendall(cab + b"\0\0\0\0" + carga)
        return n

    def cmd(self, metodo, timeout=15, **params):
        n = self.enviar(metodo, **params)
        fin = time.time() + timeout
        with self.cv:
            while n not in self.respuestas:
                if not self.vivo or time.time() > fin:
                    raise OSError("sin respuesta " + metodo)
                self.cv.wait(0.5)
            return self.respuestas.pop(n).get("result", {})

    def cerrar(self):
        self.vivo = False
        try:
            self.ws.s.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.ws.s.close()
