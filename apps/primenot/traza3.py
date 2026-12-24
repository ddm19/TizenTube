import json, re, time
import prime_web as p
import primenot as pn
bundle = pn.BUNDLE.read_text()
p._sdb('0 kill PrimeDani1'); time.sleep(1)
P = re.search(r'port:\s*(\d+)', p._sdb('0 debug PrimeDani1.PrimeWeb'))[1]
print("puerto", P, "web", pn.esperar_web(P))
ws = p.Ws(p._pagina(P))
ws.cmd("Network.setUserAgentOverride", userAgent=pn.UA, platform="Win32")
ws.cmd("Page.addScriptToEvaluateOnNewDocument", source=pn.GUARDA)
ws.cmd("Page.navigate", url=pn.INICIO)
time.sleep(10)
ws = p.Ws(p._pagina(P))
print("vivo", ws.cmd("Runtime.evaluate", expression="location.href", returnByValue=True).get("result", {}).get("value"))
for nombre, expr in [("solo_definir", "typeof React"), ("bundle", bundle + "\n;'cargado'")]:
    try:
        r = ws.cmd("Runtime.evaluate", expression=expr, returnByValue=True)
        print(nombre, json.dumps(r)[:600])
    except OSError as e:
        print(nombre, "ws", repr(e)[:80]); break
t0 = time.time()
while time.time() - t0 < 20:
    time.sleep(3)
    try:
        print(round(time.time() - t0), ws.cmd("Runtime.evaluate", expression="JSON.stringify([window.__primenot, !!document.getElementById('primenot'), (document.getElementById('primenot')||{innerText:''}).innerText.slice(0,80)])", returnByValue=True).get("result", {}).get("value"))
    except OSError as e:
        print("ws", repr(e)[:60]); break
