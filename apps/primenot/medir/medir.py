import json
import re
import sys
import time
import urllib.request

sys.path.insert(0, "/config/tv")
sys.dont_write_bytecode = True
from cdpev import Cdp

TV = "192.168.1.128"
OFICIAL = f"http://{TV}:8001/api/v2/applications/3201910019365"
LOG = "/config/tv/primenot.log"
SALIDA = "/tmp/medida.json"

SONDA = r"""
(() => {
  if (window.__m) return;
  const m = window.__m = { eventos: [], largas: [], pintados: {} };
  try { new PerformanceObserver((l) => l.getEntries().forEach((e) => { if (e.name === 'keydown') m.eventos.push([Math.round(e.startTime), Math.round(e.processingStart - e.startTime), Math.round(e.processingEnd - e.processingStart), e.duration]); })).observe({ type: 'event', durationThreshold: 16, buffered: true }); } catch (e) {}
  try { new PerformanceObserver((l) => l.getEntries().forEach((e) => m.largas.push([Math.round(e.startTime), Math.round(e.duration)]))).observe({ type: 'longtask', buffered: true }); } catch (e) {}
  m.fotogramas = (ms) => new Promise((r) => { const t0 = performance.now(); let p = t0; const d = []; const f = (t) => { d.push(Math.round(t - p)); p = t; t - t0 < ms ? requestAnimationFrame(f) : r(d.slice(1)); }; requestAnimationFrame(f); });
  m.espera = (fn, ms) => new Promise((r) => { const t0 = performance.now(); const f = () => { let v; try { v = fn(); } catch (e) {} if (v) return r(Math.round(performance.now() - t0)); if (performance.now() - t0 > ms) return r(-1); requestAnimationFrame(f); }; f(); });
})()
"""

FILAS = "document.querySelector('#primenot [class*=pn_track_]')"
IMAGENES = """(() => { const h = innerHeight, w = innerWidth; const v = [...document.querySelectorAll('#primenot img')].filter((i) => { const r = i.getBoundingClientRect(); return r.width && r.top < h && r.bottom > 0 && r.left < w && r.right > 0; }); return v.length > 0 && v.every((i) => i.complete); })()"""

TECLAS = {"izq": 37, "arriba": 38, "der": 39, "abajo": 40, "ok": 13, "atras": 10009}


def puerto_log():
    p = re.findall(r"lanzada en (\d+) destino=(\S*) \(([\d.]+)s\)", open(LOG).read())
    return p[-1] if p else (None, "", "")


class Pagina:
    def __init__(self, puerto):
        self.c = Cdp(puerto)
        self.c.cmd("Page.enable")
        self.c.cmd("Page.addScriptToEvaluateOnNewDocument", source=SONDA)
        self.js(SONDA)

    def js(self, expr, espera=False, timeout=60):
        r = self.c.cmd("Runtime.evaluate", timeout=timeout, expression=expr, returnByValue=True, awaitPromise=espera)
        return r.get("result", {}).get("value")

    def hasta(self, expr, tope):
        t0 = time.time()
        while time.time() - t0 < tope:
            try:
                if self.js(expr, timeout=20):
                    return round(time.time() - t0, 2)
            except OSError:
                pass
            time.sleep(0.05)
        return -1

    def tecla(self, k):
        n = TECLAS[k]
        for t in ("rawKeyDown", "keyUp"):
            self.c.cmd("Input.dispatchKeyEvent", type=t, windowsVirtualKeyCode=n, nativeVirtualKeyCode=n)

    def metricas(self):
        self.c.cmd("Performance.enable")
        return {x["name"]: x["value"] for x in self.c.cmd("Performance.getMetrics").get("metrics", [])}


def red(pg):
    return json.loads(pg.js("""JSON.stringify((() => { const t = {}; for (const e of performance.getEntriesByType('resource')) { const k = e.initiatorType; t[k] = t[k] || [0, 0, 0]; t[k][0]++; t[k][1] += e.transferSize; t[k][2] += e.decodedBodySize; } const n = performance.getEntriesByType('navigation')[0] || {}; const p = {}; performance.getEntriesByType('paint').forEach((e) => (p[e.name] = Math.round(e.startTime))); return { recursos: t, html: [n.transferSize, n.decodedBodySize], respuesta: Math.round(n.responseStart), fin: Math.round(n.responseEnd), dcl: Math.round(n.domContentLoadedEventStart), load: Math.round(n.loadEventEnd), pintado: p, nodosAmazon: document.querySelectorAll('body *').length - document.querySelectorAll('#primenot *').length, nodosPropios: document.querySelectorAll('#primenot *').length, largas: window.__m ? window.__m.largas : [], dpr: devicePixelRatio, vista: [innerWidth, innerHeight] }; })())"""))


def imagenes(pg):
    return pg.js("""JSON.stringify([...document.querySelectorAll('#primenot img')].filter((i) => i.naturalWidth).slice(0, 6).map((i) => [i.naturalWidth, i.naturalHeight, i.clientWidth, i.src.slice(-60)]))""")


def en_fila(pg):
    if pg.js("!!document.querySelector('#primenot [class*=pn_dots_]')"):
        pg.tecla("abajo")
        time.sleep(1)


def portada(boton):
    r = {}
    n = len(open(LOG).read())
    print("ESPERANDO", flush=True)
    t0 = None
    if boton:
        fin = time.time() + 120
        while time.time() < fin and t0 is None:
            try:
                d = json.load(urllib.request.urlopen(OFICIAL, timeout=2))
                if d.get("visible"):
                    t0 = time.time()
            except OSError:
                pass
            time.sleep(0.05)
        r["oficial_visible"] = bool(t0)
    pg = None
    fin = time.time() + 120
    while time.time() < fin:
        m = re.findall(r"lanzada en (\d+) destino=(\S*) \(([\d.]+)s\)", open(LOG).read()[n:])
        if m:
            ahora = time.time()
            r["daemon_s"] = float(m[-1][2])
            t0 = t0 or ahora - r["daemon_s"]
            r["navegando"] = round(ahora - t0, 2)
            pg = Pagina(m[-1][0])
            break
        time.sleep(0.05)
    if not pg:
        r["error"] = "sin lanzamiento"
        return r, None
    pg.hasta("location.hostname === 'www.primevideo.com' && !!document.getElementById('primenot')", 60)
    r["interfaz"] = round(time.time() - t0, 2)
    pg.hasta("!!" + FILAS, 60)
    r["filas"] = round(time.time() - t0, 2)
    pg.hasta(IMAGENES, 60)
    r["imagenes"] = round(time.time() - t0, 2)
    time.sleep(4)
    r["red"] = red(pg)
    r["img"] = imagenes(pg)
    return r, pg


def teclas(pg):
    r = {}
    for nombre, lista in (("abajo", ["abajo"] * 5), ("der", ["der"] * 8), ("izq", ["izq"] * 4), ("arriba", ["arriba"] * 4)):
        foto, ev = [], []
        for k in lista:
            pg.js("window.__m.eventos.length = 0; window.__f = window.__m.fotogramas(450); 1")
            pg.tecla(k)
            f = pg.js("window.__f", espera=True) or []
            time.sleep(0.15)
            e = pg.js("JSON.stringify(window.__m.eventos)")
            foto.append([len(f), max(f or [0])])
            ev.append((json.loads(e or "[]") or [None])[0])
        r[nombre] = {"foco_ms": [x[3] if x else "<16" for x in ev], "detalle": ev, "fotogramas_450ms_y_peor": foto}
    return r


def ficha(pg):
    r = {}
    for i in range(2):
        en_fila(pg)
        pg.js("window.__f = window.__m.espera(() => document.querySelector('#primenot [class*=pn_lower_]'), 20000); 1")
        pg.tecla("ok")
        a = pg.js("window.__f", espera=True)
        b = pg.js("window.__m.espera(() => [...document.querySelectorAll('#primenot img')].every((x) => x.complete || x.loading === 'lazy'), 15000)", espera=True)
        time.sleep(1.5)
        pg.js("window.__f = window.__m.espera(() => document.querySelector('#primenot [class*=pn_track_]'), 20000); 1")
        pg.tecla("atras")
        c = pg.js("window.__f", espera=True)
        time.sleep(1)
        r[f"vez{i + 1}"] = {"abrir_ms": a, "logo_extra_ms": b, "volver_ms": c}
    return r


def video(pg, t0):
    a = pg.hasta("!!document.getElementById('pn-load') || /autoplay=1/.test(location.search)", 30)
    pagina = round(time.time() - t0, 2)
    pg.hasta("!!window.__pnReady", 90)
    r = {"pagina": pagina, "imagen": round(time.time() - t0, 2)}
    r["marcas"] = pg.js("""JSON.stringify((() => { const n = performance.getEntriesByType('navigation')[0] || {}; const o = performance.timeOrigin; const v = [...document.querySelectorAll('video')].find((x) => x.videoWidth); const s = performance.getEntriesByType('resource'); const b = (re) => s.filter((e) => re.test(e.name)).slice(0, 4).map((e) => [e.name.split('?')[0].slice(-45), Math.round(e.startTime), Math.round(e.responseEnd), e.transferSize, e.decodedBodySize]); return { html: Math.round(n.responseEnd), dcl: Math.round(n.domContentLoadedEventStart), listo: Math.round(window.__pnReady - o), video: v && [v.videoWidth, v.videoHeight, v.currentTime], sdk: b(/WebPlayerSDK/), web: b(/DVWebClient/), pb: b(/GetVodPlaybackResources/), manifiesto: b(/\\.mpd/), segmentos: b(/\\.mp4|\\.m4s/), largas: window.__m ? window.__m.largas : [], sdkinfo: window.__pnsdk, total: [s.length, s.reduce((x, e) => x + e.transferSize, 0)] }; })())""")
    return r


def reproducir(pg):
    en_fila(pg)
    pg.tecla("ok")
    pg.hasta("!!document.querySelector('#primenot [class*=pn_lower_]')", 20)
    time.sleep(2)
    t0 = time.time()
    pg.tecla("ok")
    r = video(pg, t0)
    time.sleep(6)
    t0 = time.time()
    pg.tecla("atras")
    pg.hasta("!!document.getElementById('primenot')", 60)
    a = round(time.time() - t0, 2)
    pg.hasta("!!document.querySelector('#primenot [class*=pn_lower_], #primenot [class*=pn_track_]')", 60)
    r["salir"] = {"interfaz": a, "contenido": round(time.time() - t0, 2)}
    return r


def alexa():
    r = {}
    n = len(open(LOG).read())
    print("ESPERANDO", flush=True)
    fin = time.time() + 120
    while time.time() < fin:
        m = re.findall(r"lanzada en (\d+) destino=reanudar\S* \(([\d.]+)s\)", open(LOG).read()[n:])
        if m:
            t0 = time.time() - float(m[-1][1])
            pg = Pagina(m[-1][0])
            r["daemon_s"] = float(m[-1][1])
            r.update(video(pg, t0))
            return r, pg
        time.sleep(0.05)
    return {"error": "sin lanzamiento"}, None


def main():
    que = sys.argv[1]
    r = {"cuando": time.strftime("%H:%M:%S")}
    try:
        if que in ("boton", "directo"):
            r["portada"], pg = portada(que == "boton")
            if pg:
                if "corto" not in sys.argv:
                    r["teclas"] = teclas(pg)
                    r["ficha"] = ficha(pg)
                    r["reproducir"] = reproducir(pg)
                r["metricas"] = {k: round(v, 2) for k, v in pg.metricas().items() if re.search("Duration|Nodes|JSHeapUsed", k)}
        elif que == "alexa":
            r["alexa"], pg = alexa()
        elif que == "js":
            pg = Pagina(puerto_log()[0])
            r["js"] = pg.js(open(sys.argv[2]).read(), espera=True)
    except Exception as e:
        r["fallo"] = repr(e)
    with open(SALIDA, "a") as f:
        f.write(json.dumps(r) + "\n")
    print("HECHO", flush=True)


main()
