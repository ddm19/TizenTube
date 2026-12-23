import json, re, sys, time
from pathlib import Path
import prime_web as p
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
HOOK = r"""(() => {
  const r = navigator.requestMediaKeySystemAccess.bind(navigator);
  navigator.requestMediaKeySystemAccess = (k, c) => /playready/i.test(k) ? Promise.reject(new DOMException('no', 'NotSupportedError')) : r(k, c);
  window.__log = [];
  const guarda = (u, t) => { try { if (/json|^\s*[\[{]/.test(t.slice(0, 20)) || /api|graphql|getPage|resources/i.test(u)) window.__log.push([String(u).slice(0, 300), t.length, t.slice(0, 1500)]); } catch (e) {} };
  const f = window.fetch;
  window.fetch = function (u, o) { const s = String(u && u.url || u); return f.apply(this, arguments).then(res => { try { res.clone().text().then(t => guarda(s, t)); } catch (e) {} return res; }); };
  const op = XMLHttpRequest.prototype.open, sd = XMLHttpRequest.prototype.send;
  XMLHttpRequest.prototype.open = function (m, u) { this.__u = u; return op.apply(this, arguments); };
  XMLHttpRequest.prototype.send = function () { this.addEventListener('load', () => { try { guarda(this.__u, typeof this.response === 'string' ? this.response : JSON.stringify(this.response)); } catch (e) {} }); return sd.apply(this, arguments); };
})();"""
FOTO = r"""JSON.stringify({
  url: location.href,
  scripts: [...document.scripts].map(s => [s.type, s.id, s.src.slice(0, 120), s.textContent.length, s.textContent.slice(0, 300)]).filter(x => x[3] > 500 || x[2]),
  globals: Object.keys(window).filter(k => /state|data|props|config|__/i.test(k)).slice(0, 60),
  log: window.__log || [],
  testids: [...new Set([...document.querySelectorAll('[data-testid]')].map(e => e.dataset.testid))].slice(0, 200)
})"""
salida = Path("/config/tv/disc"); salida.mkdir(exist_ok=True)
p._sdb('0 kill PrimeDani1'); time.sleep(1)
P = re.search(r'port:\s*(\d+)', p._sdb('0 debug PrimeDani1.PrimeWeb'))[1]
ws, _ = p._esperar(P, p.LISTA, 20)
def prep(w):
    w.cmd("Network.setUserAgentOverride", userAgent=UA, platform="Win32")
    w.cmd("Page.addScriptToEvaluateOnNewDocument", source=HOOK)
def ev(e):
    return ws.cmd("Runtime.evaluate", expression=e, returnByValue=True, awaitPromise=True).get("result", {}).get("value")
def poll(e, s):
    global ws
    fin = time.time() + s
    while time.time() < fin:
        try:
            v = ev(e)
            if v:
                return v
        except OSError:
            ws = p.Ws(p._pagina(P)); prep(ws)
        time.sleep(1)
    return ""
def foto(nombre, espera):
    time.sleep(espera)
    for y in range(4):
        poll("window.scrollBy(0, 900) || 1", 15); time.sleep(1.5)
    (salida / f"{nombre}.json").write_text(poll(FOTO, 10))
    (salida / f"{nombre}_h.json").write_text(poll("(document.getElementById('dv-web-page-hydration-data') || {}).textContent || 'x'", 10))
    print(nombre, (salida / f"{nombre}.json").stat().st_size)
PRUEBA = r"""(async () => { const out = []; for (const [u, h] of [['/detail/0HHC502324Z5XLVFA2WCWMW36S/', {}], ['/detail/0HHC502324Z5XLVFA2WCWMW36S/', {'accept': 'application/json'}], ['/detail/0HHC502324Z5XLVFA2WCWMW36S/?dvWebSPAClientVersion=1', {'accept': 'application/json', 'x-requested-with': 'XMLHttpRequest'}], ['/search/ref=atv_nb_sug?phrase=aquaman', {'accept': 'application/json', 'x-requested-with': 'XMLHttpRequest'}]]) { try { const r = await fetch(u, {headers: h, credentials: 'include'}); const t = await r.text(); out.push([u, JSON.stringify(h), r.status, r.headers.get('content-type'), t.length, t.slice(0, 200)]); } catch (e) { out.push(String(e)); } } return JSON.stringify(out); })()"""
prep(ws)
ws.cmd("Page.navigate", url="https://www.primevideo.com/")
foto("portada", 10)
(salida / "pruebas.json").write_text(poll(PRUEBA, 25))
ws.cmd("Page.navigate", url=p.BUSQUEDA)
time.sleep(3)
enlace = poll(p.RESULTADO, 15)
ev(f"setTimeout(() => location.assign({json.dumps(enlace)}), 100); 1")
foto("ficha", 8)
p._sdb('0 kill PrimeDani1')
