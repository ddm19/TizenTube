import base64
import json
import os
import queue
import re
import signal
import sys
import time
import urllib.request
from pathlib import Path

import prime_web as p
from cdpev import Cdp

BASE = Path(__file__).resolve().parent
PID = BASE / "primenot.pid"
BUNDLE = BASE / "primenot.js"
GUARDA_JS = BASE / "guarda.js"
LOG = BASE / "primenot.log"
PUERTO = BASE / "primenot.puerto"
MOTOR = Path("/tmp/primenot_motor")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
INICIO = "https://www.primevideo.com/"
APP = "PrimeDani1.PrimeWeb"
ESTADO = f"http://{p.TV}:8001/api/v2/applications/{APP}"
GUARDA_VIEJA = "(() => { const r = navigator.requestMediaKeySystemAccess && navigator.requestMediaKeySystemAccess.bind(navigator); if (r) navigator.requestMediaKeySystemAccess = (k, c) => /playready/i.test(k) ? Promise.reject(new DOMException('no', 'NotSupportedError')) : r(k, c); })();"
TELEMETRIA = ("unagi", "fls-na.amazon", "fls-eu.amazon", "/uedata", "Clickstream", "metric-batch", "/cdp/insights/")
SOLO_PLAYER = [{"urlPattern": "*", "resourceType": "Image", "requestStage": "Request"},
               {"urlPattern": "*", "resourceType": "Font", "requestStage": "Request"}] + \
              [{"urlPattern": f"*{t}*", "requestStage": "Request"} for t in TELEMETRIA]
SOLO_UI = [{"urlPattern": "*DVWebClient*", "resourceType": "Script", "requestStage": "Request"},
           {"urlPattern": "*WebPlayerSDK*", "resourceType": "Script", "requestStage": "Request"}]
PATRONES = [
    {"urlPattern": "*GetVodPlaybackResources*", "requestStage": "Response"},
    {"urlPattern": "*getVideoAds*", "requestStage": "Request"},
    {"urlPattern": "*/getAds?*", "requestStage": "Request"},
    {"urlPattern": f"{INICIO}*", "resourceType": "Document", "requestStage": "Request"},
]
VACIA = base64.b64encode(b"<!doctype html><html><head><meta charset=utf-8><title>Primen't</title></head><body style=background:#00050d></body></html>").decode()


def log(msg):
    with LOG.open("a") as f:
        f.write(time.strftime("%H:%M:%S ") + msg + "\n")


def anterior():
    try:
        pid = int(PID.read_text())
        if pid != os.getpid():
            os.kill(pid, signal.SIGTERM)
            for _ in range(25):
                time.sleep(0.02)
                os.kill(pid, 0)
    except (OSError, ValueError):
        pass


def sin_anuncios(cuerpo):
    j = json.loads(cuerpo)
    urls = (j.get("vodPlaylistedPlaybackUrls") or {}).get("result", {}).get("playbackUrls", {})
    lista = urls.get("intraTitlePlaylist") or []
    quitados = sum(1 for e in lista if e.get("type") != "Main")
    urls["intraTitlePlaylist"] = [e for e in lista if e.get("type") == "Main"]
    for clave in ("pauseAdsResolution", "pauseBehavior"):
        urls.pop(clave, None)
    for e in urls["intraTitlePlaylist"]:
        e["nonLinearAds"] = []
    j["auditPings"] = {"result": {}}
    return json.dumps(j), quitados


class Daemon:
    def __init__(self, puerto, bundle):
        self.puerto = puerto
        self.bundle = bundle
        self.c = None
        self.url = ""
        self.modo = "ui"

    def conectar(self, espera=15):
        if self.c:
            self.c.cerrar()
        self.c = Cdp(self.puerto, espera)
        self.c.cmd("Page.enable")
        self.c.cmd("Network.setUserAgentOverride", userAgent=UA, platform="Win32")
        self.c.cmd("Page.addScriptToEvaluateOnNewDocument", source=GUARDA_JS.read_text() if GUARDA_JS.exists() else GUARDA_VIEJA)
        self.c.cmd("Page.addScriptToEvaluateOnNewDocument", source=self.bundle)
        self.c.cmd("Runtime.addBinding", name="pnModo")
        self.c.cmd("Runtime.addBinding", name="pnMotor")
        self.c.cmd("Runtime.enable")
        self.patrones()

    def patrones(self):
        self.c.cmd("Fetch.enable", patterns=PATRONES + (SOLO_PLAYER if self.modo == "player" else SOLO_UI))

    def poner_modo(self, modo):
        if modo != self.modo:
            self.modo = modo
            try:
                self.patrones()
            except Exception as e:
                log("patrones " + repr(e)[:80])

    def motor(self):
        try:
            url, talla = json.loads(MOTOR.with_suffix(".json").read_text())
        except (OSError, ValueError):
            return
        datos = MOTOR.with_suffix(".b64")
        if datos.exists():
            self.c.cmd("Page.addCompilationCache", url=url, data=datos.read_text())
        else:
            self.c.cmd("Page.produceCompilationCache", scripts=[{"url": url}])

    def motor_visto(self, ficha):
        meta = MOTOR.with_suffix(".json")
        if meta.exists() and meta.read_text() == ficha:
            return
        MOTOR.with_suffix(".b64").unlink(missing_ok=True)
        meta.write_text(ficha)
        self.c.cmd("Page.produceCompilationCache", scripts=[{"url": json.loads(ficha)[0]}])

    def motor_compilado(self, datos):
        tmp = MOTOR.with_suffix(".tmp")
        tmp.write_text(datos)
        tmp.replace(MOTOR.with_suffix(".b64"))
        log(f"motor compilado guardado: {len(datos) * 3 // 4 >> 10} KB")

    def pausado(self, ev):
        rid = ev["requestId"]
        url = ev["request"]["url"]
        try:
            if "GetVodPlaybackResources" in url and "responseStatusCode" in ev:
                b = self.c.cmd("Fetch.getResponseBody", requestId=rid)
                cuerpo = base64.b64decode(b["body"]).decode() if b.get("base64Encoded") else b["body"]
                nuevo, quitados = sin_anuncios(cuerpo)
                cab = [h for h in ev.get("responseHeaders", []) if h["name"].lower() not in ("content-length", "content-encoding")]
                self.c.cmd("Fetch.fulfillRequest", requestId=rid, responseCode=ev["responseStatusCode"], responseHeaders=cab,
                           body=base64.b64encode(nuevo.encode()).decode())
                log(f"anuncios quitados: {quitados}")
            elif "responseStatusCode" in ev:
                self.c.cmd("Fetch.continueRequest", requestId=rid)
            elif ev.get("resourceType") == "Document" and re.fullmatch(re.escape(INICIO) + r"(\?pn=inicio)?", url):
                self.c.cmd("Fetch.fulfillRequest", requestId=rid, responseCode=200, body=VACIA,
                           responseHeaders=[{"name": "content-type", "value": "text/html; charset=utf-8"}, {"name": "cache-control", "value": "no-store"}])
            elif self.modo == "player" and (ev.get("resourceType") in ("Image", "Font") or any(t in url for t in TELEMETRIA)):
                self.c.cmd("Fetch.failRequest", requestId=rid, errorReason="BlockedByClient")
            elif "getVideoAds" in url or "/getAds?" in url:
                self.c.cmd("Fetch.failRequest", requestId=rid, errorReason="BlockedByClient")
            elif ev.get("resourceType") == "Script" and self.modo != "player" and not ("autoplay=1" in self.url or "atv_plr" in self.url):
                self.c.cmd("Fetch.failRequest", requestId=rid, errorReason="BlockedByClient")
            else:
                self.c.cmd("Fetch.continueRequest", requestId=rid)
        except Exception as e:
            log("fetch " + repr(e)[:120])
            try:
                self.c.cmd("Fetch.continueRequest", requestId=rid)
            except Exception:
                pass

    def evento(self, ev):
        metodo, datos = ev.get("method"), ev.get("params", {})
        if metodo == "Fetch.requestPaused":
            self.pausado(datos)
        elif metodo == "Runtime.bindingCalled" and datos.get("name") == "pnModo":
            self.poner_modo(datos.get("payload", "ui"))
        elif metodo == "Runtime.bindingCalled" and datos.get("name") == "pnMotor":
            self.motor_visto(datos["payload"])
        elif metodo == "Page.compilationCacheProduced":
            self.motor_compilado(datos["data"])
        elif metodo == "Page.frameNavigated" and not datos["frame"].get("parentId"):
            self.url = datos["frame"].get("url", "")
            if "autoplay=1" in self.url:
                self.motor()

    def atender(self):
        pulso = time.time() + 600
        while self.c.vivo:
            if time.time() > pulso:
                self.c.cmd("Runtime.evaluate", expression="1")
                pulso = time.time() + 600
            try:
                ev = self.c.eventos.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                self.evento(ev)
            except Exception as e:
                log(f"{ev.get('method')} {e!r}"[:160])


def en_marcha():
    try:
        with urllib.request.urlopen(ESTADO, timeout=1) as r:
            return json.load(r).get("running") and PUERTO.read_text()
    except (OSError, ValueError):
        return None


def al_frente(bundle):
    puerto = en_marcha()
    if not puerto:
        return None
    try:
        p._sdb(f"0 was_execute {APP}")
        d = Daemon(puerto, bundle)
        d.conectar(2)
        return d
    except Exception as e:
        log("no se pudo traer al frente " + repr(e)[:80])
        return None


def desde_cero(bundle):
    p._sdb(f"0 kill {APP.split('.')[0]}")
    time.sleep(0.5)
    r = p._sdb(f"0 debug {APP}")
    m = re.search(r"port:\s*(\d+)", r)
    if not m:
        log("sin puerto: " + r.strip())
        return None
    d = Daemon(m[1], bundle)
    d.conectar()
    PUERTO.write_text(m[1])
    return d


def main():
    destino = sys.argv[1] if len(sys.argv) > 1 else ""
    t0 = time.time()
    anterior()
    PID.write_text(str(os.getpid()))
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    bundle = BUNDLE.read_text()
    d = al_frente(bundle) or desde_cero(bundle)
    if not d:
        return
    if destino.startswith("reanudar:"):
        d.poner_modo("player")
        d.c.enviar("Page.navigate", url=f"{INICIO}detail/{destino[9:]}?autoplay=1&pn=reanudar")
    else:
        d.c.enviar("Page.navigate", url=f"{INICIO}?pn=inicio")
    log(f"lanzada en {d.puerto} destino={destino} ({time.time() - t0:.1f}s)")
    fallos = 0
    while True:
        try:
            d.atender()
            d.conectar()
            fallos = 0
            log("reenganchado")
            if d.c.cmd("Runtime.evaluate", expression="window.__primenot === true ? 1 : 0", returnByValue=True).get("result", {}).get("value") == 0:
                d.c.enviar("Page.reload")
        except Exception:
            fallos += 1
            if fallos > 3:
                log("app cerrada")
                break
            time.sleep(2)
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
