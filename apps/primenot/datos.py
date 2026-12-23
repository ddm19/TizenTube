import json, re, sys, time
from pathlib import Path
import prime_web as p
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
salida = Path("/config/tv/disc"); salida.mkdir(exist_ok=True)
URLS = {"ficha_j": "/detail/0HHCS02324Z5XLVFA2WCWMW36S", "portada_j": "/", "busqueda_j": "/search/ref=atv_nb_sug?phrase=la%20que%20se%20avecina", "episodio_j": "/detail/0JD84EVO288JTFECGHZN9Q5XQZ"}
p._sdb('0 kill PrimeDani1'); time.sleep(1)
P = re.search(r'port:\s*(\d+)', p._sdb('0 debug PrimeDani1.PrimeWeb'))[1]
ws, _ = p._esperar(P, p.LISTA, 20)
ws.cmd("Network.setUserAgentOverride", userAgent=UA, platform="Win32")
for nombre, u in URLS.items():
    js = "fetch(%s, {headers: {accept: 'application/json', 'x-requested-with': 'XMLHttpRequest'}, credentials: 'include'}).then(r => r.status + '|' + r.headers.get('content-type') + '|').then(async h => h + await (await fetch(%s, {headers: {accept: 'application/json', 'x-requested-with': 'XMLHttpRequest'}})).text())" % (json.dumps(u), json.dumps(u))
    try:
        t = ws.cmd("Runtime.evaluate", expression=js, returnByValue=True, awaitPromise=True).get("result", {}).get("value", "")
    except OSError as e:
        t = "error|" + repr(e); ws = p.Ws(p._pagina(P)); ws.cmd("Network.setUserAgentOverride", userAgent=UA, platform="Win32")
    cab, _, cuerpo = t.partition("|")[0], None, t.split("|", 2)[-1]
    (salida / f"{nombre}.json").write_text(cuerpo)
    print(nombre, t[:60].replace("\n", " "), len(cuerpo))
p._sdb('0 kill PrimeDani1')
