import json
import os
import re
import signal
import sys
import time
from pathlib import Path

import prime_web as p

BASE = Path(__file__).resolve().parent
PID = BASE / "primenot.pid"
BUNDLE = BASE / "primenot.js"
LOG = BASE / "primenot.log"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
INICIO = "https://www.primevideo.com/"
GUARDA = "(() => { const r = navigator.requestMediaKeySystemAccess && navigator.requestMediaKeySystemAccess.bind(navigator); if (r) navigator.requestMediaKeySystemAccess = (k, c) => /playready/i.test(k) ? Promise.reject(new DOMException('no', 'NotSupportedError')) : r(k, c); })();"
APP = "PrimeDani1.PrimeWeb"


def log(msg):
    with LOG.open("a") as f:
        f.write(time.strftime("%H:%M:%S ") + msg + "\n")


def anterior():
    try:
        pid = int(PID.read_text())
        if pid != os.getpid():
            os.kill(pid, signal.SIGTERM)
            time.sleep(0.5)
    except (OSError, ValueError):
        pass


class Sesion:
    def __init__(self, puerto, bundle):
        self.puerto = puerto
        self.bundle = bundle
        self.ws = None

    def conectar(self):
        self.ws = p.Ws(p._pagina(self.puerto))
        self.ws.cmd("Page.enable")
        self.ws.cmd("Network.setUserAgentOverride", userAgent=UA, platform="Win32")
        self.ws.cmd("Page.addScriptToEvaluateOnNewDocument", source=GUARDA)
        self.ws.cmd("Page.addScriptToEvaluateOnNewDocument", source=self.bundle)

    def evaluar(self, expr):
        return self.ws.cmd("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True).get("result", {}).get("value")

    def ir(self, url):
        self.ws.cmd("Page.navigate", url=url)


def esperar_web(puerto, segundos=25):
    fin = time.time() + segundos
    while time.time() < fin:
        try:
            ws = p.Ws(p._pagina(puerto))
            v = ws.cmd("Runtime.evaluate", expression="location.host", returnByValue=True).get("result", {}).get("value")
            ws.s.close()
            if v == "www.primevideo.com":
                return True
        except OSError:
            pass
        time.sleep(0.7)
    return False


def destino_reanudar(ses, compact):
    js = """(async () => {
      const r = await fetch('/detail/%s', {headers: {accept: 'application/json', 'x-requested-with': 'XMLHttpRequest'}, credentials: 'include'});
      const j = await r.json();
      const a = j.body.atf.state, id = a.pageTitleId;
      const acts = (a.action.atf[id] || {}).primaryActions || [];
      const pb = (acts.find(x => x.payload && x.payload.playback && !x.payload.playback.isTrailer) || {}).payload.playback;
      return pb ? pb.playbackURL : '';
    })()""" % compact
    for _ in range(3):
        try:
            url = ses.evaluar(js)
            if url:
                return url
        except OSError:
            ses.conectar()
        time.sleep(1)
    return ""


def main():
    destino = sys.argv[1] if len(sys.argv) > 1 else ""
    anterior()
    PID.write_text(str(os.getpid()))
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    bundle = BUNDLE.read_text()
    p._sdb(f"0 kill {APP.split('.')[0]}")
    time.sleep(1)
    r = p._sdb(f"0 debug {APP}")
    m = re.search(r"port:\s*(\d+)", r)
    if not m:
        log("sin puerto: " + r.strip())
        return
    puerto = m[1]
    log(f"lanzada en {puerto} destino={destino}")
    try:
        ws, _ = p._esperar(puerto, p.LISTA, 25)
        ws.s.close()
    except OSError:
        log("la web no cargó")
    ses = Sesion(puerto, bundle)
    ses.conectar()
    ses.ir(INICIO)
    time.sleep(4)
    if destino.startswith("reanudar:"):
        try:
            ses.conectar()
        except OSError:
            pass
        url = destino_reanudar(ses, destino.split(":", 1)[1])
        log(f"reanudar {url}")
        if url:
            pila = json.dumps([{"name": "home", "path": "/"}, {"name": "detail", "link": "/detail/" + destino.split(":", 1)[1]}])
            ses.evaluar(f"sessionStorage.setItem('pn_stack', {json.dumps(pila)}); 1")
            ses.ir("https://www.primevideo.com" + url)
    fallos = 0
    recargas = 0
    while True:
        time.sleep(2)
        try:
            if ses.evaluar("window.__primenot === true ? 1 : 0") == 0:
                recargas += 1
                log(f"documento sin inyectar ({recargas})")
                if recargas <= 3:
                    ses.conectar()
                    ses.ws.cmd("Page.reload")
            fallos = 0
        except OSError:
            try:
                ses.conectar()
                fallos = 0
                log("reenganchado")
            except OSError:
                fallos += 1
                if fallos > 5:
                    log("app cerrada")
                    break
    try:
        PID.unlink()
    except OSError:
        pass


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        pass
    except Exception as e:
        log("error " + repr(e))
