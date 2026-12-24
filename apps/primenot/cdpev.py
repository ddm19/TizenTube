import json
import queue
import threading
import time

import prime_web as p


class Cdp:
    def __init__(self, puerto):
        self.ws = p.Ws(p._pagina(puerto))
        self.ws.s.settimeout(None)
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

    def cmd(self, metodo, timeout=15, **params):
        with self.cv:
            self.ws.n += 1
            n = self.ws.n
        import os, struct
        carga = json.dumps({"id": n, "method": metodo, "params": params}).encode()
        masc = os.urandom(4)
        k = len(carga)
        cab = bytes([0x81, 0x80 | k]) if k < 126 else (bytes([0x81, 0xFE]) + struct.pack(">H", k) if k < 65536 else bytes([0x81, 0xFF]) + struct.pack(">Q", k))
        self.ws.s.sendall(cab + masc + bytes(c ^ masc[i % 4] for i, c in enumerate(carga)))
        fin = time.time() + timeout
        with self.cv:
            while n not in self.respuestas:
                if not self.vivo or time.time() > fin:
                    raise OSError("sin respuesta " + metodo)
                self.cv.wait(0.5)
            return self.respuestas.pop(n).get("result", {})
