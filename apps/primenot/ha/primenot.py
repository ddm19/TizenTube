import base64
import json
import os
import queue
import re
import signal
import sys
import threading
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
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
INICIO = "https://www.primevideo.com/"
APP = "PrimeDani1.PrimeWeb"
ESTADO = f"http://{p.TV}:8001/api/v2/applications/{APP}"
YOUTUBE = f"http://{p.TV}:8001/api/v2/applications/111299001912"
VIDA_MAX = 2 * 3600
VIDEOS_MAX = 4
OCULTA_MAX = 30 * 60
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
    if LOG.exists() and LOG.stat().st_size > 100_000:
        LOG.write_text("\n".join(LOG.read_text().splitlines()[-300:]) + "\n")
    with LOG.open("a") as f:
        f.write(time.strftime("%H:%M:%S ") + msg + "\n")


def otro_vivo():
    try:
        return b"primenot.py" in Path(f"/proc/{int(PID.read_text())}/cmdline").read_bytes()
    except (OSError, ValueError):
        return False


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


def proceso():
    try:
        d = json.loads(PUERTO.read_text())
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def contar_video():
    d = proceso()
    if d:
        PUERTO.write_text(json.dumps({**d, "videos": d["videos"] + 1}))


def cerrar_youtube():
    try:
        with urllib.request.urlopen(YOUTUBE, timeout=2) as r:
            if not json.load(r).get("running"):
                return
        urllib.request.urlopen(urllib.request.Request(YOUTUBE, method="DELETE"), timeout=3).close()
        log("youtube cerrado")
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


class Oculta(Exception):
    pass


class Daemon:
    def __init__(self, puerto, bundle):
        self.puerto = puerto
        self.bundle = bundle
        self.c = None
        self.modo = "ui"
        self.visto = time.time()

    def conectar(self, espera=15):
        if self.c:
            self.c.cerrar()
        self.c = Cdp(self.puerto, espera)
        self.c.cmd("Page.enable")
        self.c.cmd("Network.setUserAgentOverride", userAgent=UA, platform="Win32")
        self.c.cmd("Page.addScriptToEvaluateOnNewDocument", source=GUARDA_JS.read_text() if GUARDA_JS.exists() else GUARDA_VIEJA)
        self.c.cmd("Page.addScriptToEvaluateOnNewDocument", source=self.bundle)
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

    def recibida(self, rid, peticion):
        cab = {k.lower(): v for k, v in peticion["headers"].items()}
        self.c.cmd("Fetch.fulfillRequest", requestId=rid, responseCode=200, body=base64.b64encode(b"{}").decode(), responseHeaders=[
            {"name": "content-type", "value": "application/json"},
            {"name": "cache-control", "value": "no-store"},
            {"name": "access-control-allow-origin", "value": cab.get("origin", INICIO[:-1])},
            {"name": "access-control-allow-credentials", "value": "true"},
            {"name": "access-control-allow-methods", "value": "GET, POST, PUT, OPTIONS"},
            {"name": "access-control-allow-headers", "value": cab.get("access-control-request-headers", "content-type")},
        ])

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
                contar_video()
            elif "responseStatusCode" in ev:
                self.c.cmd("Fetch.continueRequest", requestId=rid)
            elif ev.get("resourceType") == "Document" and url in (INICIO, INICIO + "?pn=inicio"):
                self.c.cmd("Fetch.fulfillRequest", requestId=rid, responseCode=200, body=VACIA,
                           responseHeaders=[{"name": "content-type", "value": "text/html; charset=utf-8"}, {"name": "cache-control", "value": "no-store"}])
                self.poner_modo("ui")
            elif ev.get("resourceType") == "Document":
                self.c.cmd("Fetch.continueRequest", requestId=rid)
                if "autoplay=1" in url:
                    self.poner_modo("player")
            elif self.modo == "player" and ev.get("resourceType") != "Image" and any(t in url for t in TELEMETRIA):
                self.recibida(rid, ev["request"])
            elif self.modo == "player" and ev.get("resourceType") in ("Image", "Font"):
                self.c.cmd("Fetch.failRequest", requestId=rid, errorReason="BlockedByClient")
            elif "getVideoAds" in url or "/getAds?" in url:
                self.c.cmd("Fetch.failRequest", requestId=rid, errorReason="BlockedByClient")
            elif ev.get("resourceType") == "Script" and self.modo != "player":
                self.c.cmd("Fetch.failRequest", requestId=rid, errorReason="BlockedByClient")
            else:
                self.c.cmd("Fetch.continueRequest", requestId=rid)
        except Exception as e:
            log("fetch " + repr(e)[:120])
            try:
                self.c.cmd("Fetch.continueRequest", requestId=rid)
            except Exception:
                pass

    def atender(self):
        pregunta, desde = None, time.time()
        while self.c.vivo:
            ahora = time.time()
            if pregunta is None and ahora - desde > 10:
                pregunta, desde = self.c.enviar("Runtime.evaluate", True, expression="document.visibilityState", returnByValue=True), ahora
            elif pregunta is not None:
                r = self.c.recoger(pregunta)
                if r is not None:
                    pregunta = None
                    if r.get("result", {}).get("value") != "hidden":
                        self.visto = ahora
                    elif ahora - self.visto > OCULTA_MAX:
                        raise Oculta
                elif ahora - desde > 60:
                    raise OSError("la página no responde")
            try:
                ev = self.c.eventos.get(timeout=0.5)
            except queue.Empty:
                continue
            if ev.get("method") == "Fetch.requestPaused":
                self.pausado(ev["params"])


def en_marcha():
    d = proceso()
    if not d or time.time() - d["arranque"] > VIDA_MAX or d["videos"] >= VIDEOS_MAX:
        return None
    try:
        with urllib.request.urlopen(ESTADO, timeout=1) as r:
            return json.load(r).get("running") and d["puerto"]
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


def cerrar_app(motivo):
    try:
        p._sdb(f"0 kill {APP.split('.')[0]}")
        PUERTO.unlink(missing_ok=True)
        log("app cerrada: " + motivo)
    except OSError as e:
        log("no se pudo cerrar " + repr(e)[:80])


def reenganchar(bundle):
    d = proceso()
    try:
        with urllib.request.urlopen(ESTADO, timeout=2) as r:
            viva = json.load(r).get("running")
    except (OSError, ValueError):
        return None
    if not d or not viva:
        PUERTO.unlink(missing_ok=True)
        return None
    try:
        dm = Daemon(d["puerto"], bundle)
        dm.conectar(3)
        visible = dm.c.cmd("Runtime.evaluate", 5, expression="document.visibilityState", returnByValue=True).get("result", {}).get("value")
    except OSError:
        PUERTO.unlink(missing_ok=True)
        return None
    if visible == "hidden":
        dm.c.cerrar()
        cerrar_app("quedó oculta sin vigilancia")
        return None
    return dm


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
    PUERTO.write_text(json.dumps({"puerto": m[1], "arranque": time.time(), "videos": 0}))
    return d


def main():
    destino = sys.argv[1] if len(sys.argv) > 1 else ""
    t0 = time.time()
    if destino == "reenganchar" and otro_vivo():
        return
    anterior()
    PID.write_text(str(os.getpid()))
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    bundle = BUNDLE.read_text()
    if destino == "reenganchar":
        d = reenganchar(bundle)
    else:
        d = (destino != "icono" and al_frente(bundle)) or desde_cero(bundle)
    if not d:
        PID.unlink(missing_ok=True)
        return
    if destino == "reenganchar":
        pass
    elif destino.startswith("reanudar:"):
        d.poner_modo("player")
        d.c.enviar("Page.navigate", url=f"{INICIO}detail/{destino[9:]}?autoplay=1&pn=reanudar")
    else:
        d.c.enviar("Page.navigate", url=f"{INICIO}?pn=inicio")
    log(f"lanzada en {d.puerto} destino={destino} ({time.time() - t0:.1f}s)")
    if destino != "reenganchar":
        threading.Thread(target=cerrar_youtube, daemon=True).start()
    fallos = 0
    while True:
        try:
            d.atender()
            d.conectar()
            fallos = 0
            log("reenganchado")
            if d.c.cmd("Runtime.evaluate", expression="window.__primenot === true ? 1 : 0", returnByValue=True).get("result", {}).get("value") == 0:
                d.c.enviar("Page.reload")
        except Oculta:
            d.c.cerrar()
            cerrar_app("30 min en segundo plano")
            break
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
