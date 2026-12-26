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
    urllib.request.urlopen(urllib.request.Request(OFICIAL, method="POST"), timeout=5).read()
    t0 = time.time()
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
    return {k + str(v): [pulsar(pg, k) for _ in range(n)] for v, (k, n) in enumerate((("abajo", 4), ("der", 6), ("izq", 3), ("arriba", 3)))}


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
    t0 = time.time()
    pg.js(SERIE)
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


REDUCIR = r"""(async () => {
  const src = [...document.querySelectorAll('#primenot img')].map((i) => i.src).find((s) => /_CLs/.test(s)) || document.querySelector('#primenot img').src;
  const simple = src.replace(/\._.*_\./, '._UR480,270_.');
  const ops = { fin_UR: src.replace(/_\.(\w+)$/, '_UR480,270_.$1'), fin_SX: src.replace(/_\.(\w+)$/, '_SX480_.$1'), fin_SX_QL: src.replace(/_\.(\w+)$/, '_SX480_QL80_.$1'), antes_kv: src.replace(/_kv/, '_SX480_kv'), webp: src.replace(/_\.(\w+)$/, '_SX480_FMwebp_.$1'), simple };
  const r = {};
  for (const [k, u] of Object.entries({ original: src, ...ops })) {
    r[k] = await new Promise((ok) => { const i = new Image(); const t = performance.now(); i.onload = async () => { const c = Math.round(performance.now() - t); await i.decode().catch(() => 0); const e = performance.getEntriesByName(u)[0]; ok([i.naturalWidth, i.naturalHeight, c, Math.round(performance.now() - t), e && e.encodedBodySize]); }; i.onerror = () => ok('error'); i.src = u; });
  }
  r.src = src;
  return JSON.stringify(r);
})()"""


def pulsar(pg, k):
    pg.js("window.__m.eventos.length = 0; window.__f = window.__m.fotogramas(900); 1")
    pg.tecla(k)
    f = pg.js("window.__f", espera=True) or []
    ms = 0
    fin = time.time() + 6
    while time.time() < fin:
        e = json.loads(pg.js("JSON.stringify(window.__m.eventos)") or "[]")
        if e:
            ms = e[0][3]
            break
        time.sleep(0.1)
        if len(f) > 40:
            break
    time.sleep(0.4)
    return [ms, len(f), max(f or [0])]


def css(pg, regla):
    pg.js("(() => { const s = document.createElement('style'); s.className = 'pn-prueba'; s.textContent = %s; document.head.appendChild(s); })()" % json.dumps(regla))
    time.sleep(1.5)


def recorrido(pg):
    return {k: [pulsar(pg, k) for _ in range(n)] for k, n in (("der", 3), ("abajo", 2), ("izq", 2), ("arriba", 2))}


def variantes(pg):
    r = {}
    if pg.js("!!document.querySelector('#primenot [class*=pn_lower_]')"):
        pg.tecla("atras")
        time.sleep(4)
    en_fila(pg)
    r["reducir"] = json.loads(pg.js(REDUCIR, espera=True) or "{}")
    r["0_base"] = recorrido(pg)
    css(pg, "body > *:not(#primenot) { display: none !important; }")
    r["1_sin_web_amazon"] = recorrido(pg)
    css(pg, "[class*=pn_backdrop_] { transition: none !important; }")
    r["2_sin_fundido_fondo"] = recorrido(pg)
    op = next((k for k in ("fin_SX", "fin_UR", "antes_kv") if isinstance(r["reducir"].get(k), list) and r["reducir"][k][0] <= 500), None)
    r["operacion"] = op
    if op:
        cambio = {"fin_SX": "s.replace(/_\\.(\\w+)$/, '_SX480_.$1')", "fin_UR": "s.replace(/_\\.(\\w+)$/, '_UR480,270_.$1')", "antes_kv": "s.replace(/_kv/, '_SX480_kv')"}[op]
        pg.js("(() => { const f = (s) => %s; const p = () => document.querySelectorAll('#primenot [class*=pn_card_] img').forEach((i) => { if (!i.dataset.p) { i.dataset.p = 1; i.src = f(i.src); } }); p(); window.__p = setInterval(p, 200); })()" % cambio)
        time.sleep(4)
        r["3_caratulas_480"] = recorrido(pg)
    css(pg, "[class*=pn_dim_] { opacity: 1 !important; } [class*=pn_card_] { transition: none !important; box-shadow: none !important; }")
    r["4_sin_opacidad_ni_sombra"] = recorrido(pg)
    pg.js("(() => { const p = () => { const r = [...document.querySelectorAll('#primenot [class*=pn_row_]')]; r.forEach((x) => { const b = x.getBoundingClientRect(); x.style.visibility = b.bottom < -400 || b.top > innerHeight + 400 ? 'hidden' : ''; [...x.querySelectorAll('[class*=pn_card_]')].forEach((c) => { const q = c.getBoundingClientRect(); c.style.display = ''; c.style.visibility = q.right < -500 || q.left > innerWidth + 500 ? 'hidden' : ''; }); }); }; p(); window.__q = setInterval(p, 300); })()")
    time.sleep(2)
    r["5_solo_visibles"] = recorrido(pg)
    css(pg, "[class*=pn_backdrop_] { display: none !important; }")
    r["6_sin_fondo"] = recorrido(pg)
    css(pg, "[class*=pn_rows_], [class*=pn_track_] { transition: none !important; }")
    r["7_sin_animacion"] = recorrido(pg)
    pg.js("clearInterval(window.__p); clearInterval(window.__q); document.querySelectorAll('.pn-prueba').forEach((e) => e.remove()); 1")
    return r


SERIE = "setTimeout(() => location.assign('/detail/0HHCS02324Z5XLVFA2WCWMW36S?autoplay=1'), 0); 1"


def crudo(c, metodo, timeout=30, **params):
    n = c.enviar(metodo, **params)
    fin = time.time() + timeout
    with c.cv:
        while n not in c.respuestas:
            if time.time() > fin:
                return {"error": "timeout"}
            c.cv.wait(0.5)
        return c.respuestas.pop(n)


class Navegador(Cdp):
    def __init__(self, puerto):
        import prime_web as p
        url = json.load(urllib.request.urlopen(f"http://{TV}:{puerto}/json/version", timeout=3))["webSocketDebuggerUrl"]
        viejo, p._pagina = p._pagina, lambda *a: url
        try:
            super().__init__(puerto)
        finally:
            p._pagina = viejo


def perfil(pr):
    nodos = {n["id"]: n for n in pr["nodes"]}
    padre = {h: n["id"] for n in pr["nodes"] for h in n.get("children", [])}
    propio, ventana = {}, {}
    t = pr["startTime"]
    for s, d in zip(pr["samples"], pr["timeDeltas"]):
        t += d
        f = nodos[s]["callFrame"]
        clave = f"{f['functionName'] or 'anon'}@{f['url'].split('?')[0][-32:]}:{f['lineNumber']}:{f['columnNumber']}"
        propio[clave] = propio.get(clave, 0) + d
        seg = int((t - pr["startTime"]) / 1e6)
        raiz = s
        while padre.get(raiz) and nodos[padre[raiz]]["callFrame"]["functionName"] != "(root)":
            raiz = padre[raiz]
        g = nodos[raiz]["callFrame"]
        k = f"{g['functionName'] or 'anon'}@{g['url'].split('?')[0][-24:]}"
        ventana.setdefault(seg, {})
        ventana[seg][k] = ventana[seg].get(k, 0) + d
    return {"propio": [[k, round(v / 1000)] for k, v in sorted(propio.items(), key=lambda x: -x[1])[:45]],
            "segundos": {s: [[k, round(v / 1000)] for k, v in sorted(d.items(), key=lambda x: -x[1])[:3]] for s, d in ventana.items()}}


def traza(pg):
    r = {}
    if not pg.js("!!document.getElementById('primenot')"):
        pg.tecla("atras")
        pg.hasta("!!document.querySelector('#primenot [class*=pn_lower_], #primenot [class*=pn_track_]')", 30)
        time.sleep(2)
    evs = []
    nav = None
    if "perfil" in sys.argv:
        r["ini"] = [crudo(pg.c, "Profiler.enable"), crudo(pg.c, "Profiler.setSamplingInterval", interval=4000), crudo(pg.c, "Profiler.start")]
    else:
        try:
            nav = Navegador(puerto_log()[0])
            r["ini"] = crudo(nav, "Tracing.start", traceConfig={"includedCategories": ["devtools.timeline", "v8", "disabled-by-default-v8.compile"], "recordMode": "recordUntilFull"}, transferMode="ReportEvents")
        except Exception as e:
            r["ini"] = repr(e)
            return r
    pg.js(SERIE)
    time.sleep(1)
    r["listo"] = pg.hasta("!!window.__pnReady", 60)
    r["mem"] = pg.js("[performance.memory.usedJSHeapSize, performance.memory.totalJSHeapSize].map((x) => Math.round(x / 1048576)).join('/')")
    if not nav:
        x = crudo(pg.c, "Profiler.stop", 60)
        r["perfil"] = perfil(x["result"]["profile"]) if "result" in x else x
        return r
    r["fin"] = crudo(nav, "Tracing.end")
    fin = time.time() + 60
    while time.time() < fin:
        try:
            e = nav.eventos.get(timeout=5)
        except Exception:
            continue
        if e.get("method") == "Tracing.dataCollected":
            evs += e["params"]["value"]
        elif e.get("method") == "Tracing.tracingComplete":
            break
    ts0 = min((e["ts"] for e in evs if e.get("ts")), default=0)
    r["n"] = len(evs)
    sdk = next((e for e in evs if e["name"] == "EvaluateScript" and "ATVWebPlayerSDK.js" in json.dumps(e.get("args", {}))), None)
    if sdk:
        dentro = sorted((e for e in evs if e.get("ph") == "X" and e["tid"] == sdk["tid"] and e["pid"] == sdk["pid"] and sdk["ts"] <= e["ts"] < sdk["ts"] + sdk["dur"]), key=lambda e: (e["ts"], -e["dur"]))
        pila, suma = [], {}
        for e in dentro:
            while pila and pila[-1]["ts"] + pila[-1]["dur"] <= e["ts"]:
                pila.pop()
            if pila:
                q = suma[pila[-1]["name"]]
                q[1] -= e["dur"]
            s = suma.setdefault(e["name"], [0, 0])
            s[0] += 1
            s[1] += e["dur"]
            pila.append(e)
        r["motor"] = {"ini": round((sdk["ts"] - ts0) / 1000), "dur": round(sdk["dur"] / 1000), "propio": [[k, n, round(v / 1000)] for k, (n, v) in sorted(suma.items(), key=lambda x: -x[1][1])[:16]]}
    r["largos"] = sorted([[e["name"], round((e["ts"] - ts0) / 1000), round(e.get("dur", 0) / 1000), json.dumps(e.get("args", {}))[:160]] for e in evs if e.get("dur", 0) > 250000 and "GC_" not in e["name"]], key=lambda x: x[1])[:70]
    r["compilar"] = [[e["name"], round((e["ts"] - ts0) / 1000), round(e.get("dur", 0) / 1000), json.dumps(e.get("args", {}))[:400]] for e in evs if "ompile" in e["name"] and e.get("dur", 0) > 30000][:30]
    return r


def foto(pg, fotos, nombre):
    x = crudo(pg.c, "Page.captureScreenshot", 20, format="jpeg", quality=55, clip={"x": 0, "y": 0, "width": 1920, "height": 1080, "scale": 0.5})
    fotos[nombre] = x.get("result", {}).get("data") or str(x)[:200]


def comprobar(pg):
    fotos, r = {}, {}
    contar = "JSON.stringify([document.querySelectorAll('#primenot [class*=pn_layer_] [class*=pn_track_]').length, document.querySelectorAll('#primenot [class*=pn_layer_] img').length, [...document.querySelectorAll('#primenot img')].filter((i) => i.complete && !i.naturalWidth).length, (document.querySelector('#primenot [class*=pn_hint_], #primenot [class*=pn_loading_]') || {}).textContent])"

    def pulsa(*ks):
        for k in ks:
            pg.tecla(k)
            time.sleep(0.6)
    time.sleep(1)
    foto(pg, fotos, "portada")
    pulsa("abajo", "abajo", "der", "der")
    time.sleep(1.5)
    foto(pg, fotos, "fila")
    pulsa("ok")
    time.sleep(3)
    foto(pg, fotos, "ficha")
    pulsa("abajo", "abajo", "der")
    time.sleep(1.5)
    foto(pg, fotos, "episodios")
    pulsa("atras")
    time.sleep(1)
    foto(pg, fotos, "volver")
    pulsa("atras", "atras", "izq", "ok")
    pulsa("ok", "ok")
    time.sleep(5)
    r["buscar"] = pg.js(contar)
    foto(pg, fotos, "buscar")
    pulsa("atras", "atras", "atras")
    pulsa("der", "der", "ok")
    time.sleep(6)
    r["peliculas"] = pg.js(contar)
    foto(pg, fotos, "peliculas")
    pulsa("atras", "der", "ok")
    time.sleep(6)
    r["series"] = pg.js(contar)
    foto(pg, fotos, "series")
    with open("/tmp/fotos.json", "w") as f:
        json.dump(fotos, f)
    return r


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
        elif que == "variantes":
            pg = Pagina(puerto_log()[0])
            r["variantes"] = variantes(pg)
        elif que == "traza":
            pg = Pagina(puerto_log()[0])
            r["traza"] = traza(pg)
        elif que == "comprobar":
            pg = Pagina(puerto_log()[0])
            r["comprobar"] = comprobar(pg)
        elif que == "js":
            pg = Pagina(puerto_log()[0])
            r["js"] = pg.js(open(sys.argv[2]).read(), espera=True)
    except Exception as e:
        r["fallo"] = repr(e)
    with open(SALIDA, "a") as f:
        f.write(json.dumps(r) + "\n")
    print("HECHO", flush=True)


main()
