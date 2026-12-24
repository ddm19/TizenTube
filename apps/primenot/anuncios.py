import json, re, time
from pathlib import Path
import prime_web as p
import primenot as pn
from cdpev import Cdp
salida = Path("/config/tv/disc"); salida.mkdir(exist_ok=True)
p._sdb('0 kill PrimeDani1'); time.sleep(1)
P = re.search(r'port:\s*(\d+)', p._sdb('0 debug PrimeDani1.PrimeWeb'))[1]
ws, _ = p._esperar(P, p.LISTA, 25); ws.s.close()
c = Cdp(P)
c.cmd("Page.enable"); c.cmd("Network.enable")
c.cmd("Network.setUserAgentOverride", userAgent=pn.UA, platform="Win32")
c.cmd("Page.addScriptToEvaluateOnNewDocument", source=pn.GUARDA)
c.cmd("Page.addScriptToEvaluateOnNewDocument", source="setInterval(() => document.querySelectorAll('video').forEach(v => v.muted = true), 300)")
c.cmd("Page.navigate", url="https://www.primevideo.com/detail/0JD84EVO288JTFECGHZN9Q5XQZ?autoplay=1&t=0")
peticiones, cuerpos = [], {}
fin = time.time() + 70
while time.time() < fin:
    try:
        e = c.eventos.get(timeout=1)
    except Exception:
        continue
    if e.get("method") == "Network.requestWillBeSent":
        u = e["params"]["request"]["url"]
        if not re.search(r"\.(png|jpe?g|webp|gif|svg|woff2?|css)(\?|$)", u):
            peticiones.append([round(time.time() - fin + 70, 1), e["params"]["request"]["method"], u[:400], e["params"].get("type")])
    elif e.get("method") == "Network.loadingFinished":
        rid = e["params"]["requestId"]
        cuerpos[rid] = True
    elif e.get("method") == "Network.responseReceived":
        u = e["params"]["response"]["url"]
        if re.search(r"GetPlaybackResources|playback|cuepoint|ads?[/?_]|vast|vmap|manifest|\.mpd", u, re.I):
            rid = e["params"]["requestId"]
            def cuerpo(rid=rid, u=u):
                time.sleep(2)
                try:
                    b = c.cmd("Network.getResponseBody", requestId=rid)
                    (salida / f"cuerpo_{len(list(salida.glob('cuerpo_*')))}.txt").write_text(u + "\n" + b.get("body", "")[:400000])
                except OSError as ex:
                    pass
            import threading; threading.Thread(target=cuerpo, daemon=True).start()
vids = c.cmd("Runtime.evaluate", expression="JSON.stringify([...document.querySelectorAll('video')].map(v => [v.videoWidth, Math.round(v.currentTime), Math.round(v.duration), v.paused]))", returnByValue=True).get("result", {}).get("value")
(salida / "peticiones.json").write_text(json.dumps({"vids": vids, "peticiones": peticiones}, indent=0))
print("hecho", len(peticiones), vids)
c.cmd("Runtime.evaluate", expression="document.querySelectorAll('video').forEach(v => v.pause()); 1")
