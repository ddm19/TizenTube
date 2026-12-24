import base64
import json
import os
import re
import signal
import sys
import time
from pathlib import Path

import prime_web as p
from cdpev import Cdp

BASE = Path(__file__).resolve().parent
PID = BASE / "primenot.pid"
BUNDLE = BASE / "primenot.js"
GUARDA_JS = BASE / "guarda.js"
LOG = BASE / "primenot.log"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
INICIO = "https://www.primevideo.com/"
APP = "PrimeDani1.PrimeWeb"
GUARDA_VIEJA = "(() => { const r = navigator.requestMediaKeySystemAccess && navigator.requestMediaKeySystemAccess.bind(navigator); if (r) navigator.requestMediaKeySystemAccess = (k, c) => /playready/i.test(k) ? Promise.reject(new DOMException('no', 'NotSupportedError')) : r(k, c); })();"
TELEMETRIA = ("unagi", "fls-na.amazon", "fls-eu.amazon", "/uedata", "Clickstream", "metric-batch", "/cdp/insights/")
SOLO_PLAYER = [{"urlPattern": "*", "resourceType": "Image", "requestStage": "Request"},
               {"urlPattern": "*", "resourceType": "Font", "requestStage": "Request"}] + \
              [{"urlPattern": f"*{t}*", "requestStage": "Request"} for t in TELEMETRIA]
PATRONES = [
    {"urlPattern": "*GetVodPlaybackResources*", "requestStage": "Response"},
    {"urlPattern": "*ATVWebPlayerSDK.js*", "requestStage": "Response"},
    {"urlPattern": "*getVideoAds*", "requestStage": "Request"},
    {"urlPattern": "*/getAds?*", "requestStage": "Request"},
    {"urlPattern": "*DVWebClient*", "resourceType": "Script", "requestStage": "Request"},
    {"urlPattern": "*WebPlayerSDK*", "resourceType": "Script", "requestStage": "Request"},
]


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

    def conectar(self):
        self.c = Cdp(self.puerto)
        self.c.cmd("Page.enable")
        self.c.cmd("Network.setUserAgentOverride", userAgent=UA, platform="Win32")
        self.c.cmd("Page.addScriptToEvaluateOnNewDocument", source=GUARDA_JS.read_text() if GUARDA_JS.exists() else GUARDA_VIEJA)
        self.c.cmd("Page.addScriptToEvaluateOnNewDocument", source=self.bundle)
        self.c.cmd("Runtime.addBinding", name="pnModo")
        self.c.cmd("Runtime.enable")
        self.patrones()

    def patrones(self):
        self.c.cmd("Fetch.enable", patterns=PATRONES + (SOLO_PLAYER if self.modo == "player" else []))

    def poner_modo(self, modo):
        if modo != self.modo:
            self.modo = modo
            try:
                self.patrones()
            except Exception as e:
                log("patrones " + repr(e)[:80])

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
            elif "ATVWebPlayerSDK.js" in url and ev.get("responseStatusCode") == 200:
                cab = [h for h in ev.get("responseHeaders", []) if h["name"].lower() not in ("cache-control", "expires", "age")]
                cab.append({"name": "Cache-Control", "value": "public, max-age=86400"})
                self.c.cmd("Fetch.continueResponse", requestId=rid, responseCode=200, responseHeaders=cab)
                log("sdk en caché 1 día")
            elif "responseStatusCode" in ev:
                self.c.cmd("Fetch.continueRequest", requestId=rid)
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

    def atender(self, segundos):
        fin = time.time() + segundos
        while time.time() < fin and self.c.vivo:
            try:
                ev = self.c.eventos.get(timeout=0.5)
            except Exception:
                continue
            if ev.get("method") == "Fetch.requestPaused":
                self.pausado(ev["params"])
            elif ev.get("method") == "Runtime.bindingCalled" and ev["params"].get("name") == "pnModo":
                self.poner_modo(ev["params"].get("payload", "ui"))
            elif ev.get("method") == "Page.frameNavigated" and not ev["params"]["frame"].get("parentId"):
                self.url = ev["params"]["frame"].get("url", "")


def main():
    destino = sys.argv[1] if len(sys.argv) > 1 else ""
    anterior()
    PID.write_text(str(os.getpid()))
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    t0 = time.time()
    bundle = BUNDLE.read_text()
    p._sdb(f"0 kill {APP.split('.')[0]}")
    time.sleep(0.5)
    r = p._sdb(f"0 debug {APP}")
    m = re.search(r"port:\s*(\d+)", r)
    if not m:
        log("sin puerto: " + r.strip())
        return
    d = Daemon(m[1], bundle)
    d.conectar()
    if destino.startswith("reanudar:"):
        d.poner_modo("player")
        d.c.cmd("Page.navigate", url=f"{INICIO}detail/{destino[9:]}?autoplay=1&pn=reanudar")
    else:
        d.c.cmd("Page.navigate", url=INICIO + ("?pn=" + destino if destino else ""))
    log(f"lanzada en {m[1]} destino={destino} ({time.time() - t0:.1f}s)")
    fallos = 0
    while True:
        d.atender(3600)
        try:
            d.conectar()
            fallos = 0
            log("reenganchado")
            if d.c.cmd("Runtime.evaluate", expression="window.__primenot === true ? 1 : 0", returnByValue=True).get("result", {}).get("value") == 0:
                d.c.cmd("Page.reload")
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
