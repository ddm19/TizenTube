import json, re, sys
import prime_web as p
import urllib.request
puerto = sys.argv[1]
try:
    pags = json.load(urllib.request.urlopen(f"http://{p.TV}:{puerto}/json", timeout=4))
    print([ (x.get("type"), x.get("url", "")[:80]) for x in pags])
    ws = p.Ws(p._pagina(puerto))
    print(ws.cmd("Runtime.evaluate", expression="JSON.stringify({u: location.href.slice(0,90), v: [...document.querySelectorAll('video')].map(v => [v.videoWidth, v.videoHeight, Math.round(v.currentTime), v.paused, v.readyState]), pn: window.__primenot, osd: !!document.getElementById('pn-osd'), box: !!document.querySelector('.pn-player'), t: document.title})", returnByValue=True).get("result", {}).get("value"))
except Exception as e:
    print("error", repr(e)[:120])
