import json, re, time
import prime_web as p
import primenot as pn
bundle = pn.BUNDLE.read_text()
p._sdb('0 kill PrimeDani1'); time.sleep(1)
P = re.search(r'port:\s*(\d+)', p._sdb('0 debug PrimeDani1.PrimeWeb'))[1]
print("puerto", P, "web", pn.esperar_web(P))
ws = p.Ws(p._pagina(P))
ws.cmd("Network.setUserAgentOverride", userAgent=pn.UA, platform="Win32")
ws.cmd("Page.navigate", url=pn.INICIO)
time.sleep(9)
ws = p.Ws(p._pagina(P))
r = ws.cmd("Runtime.evaluate", expression=bundle + "\n;'cargado'", returnByValue=True)
print("eval", json.dumps(r)[:700])
t0 = time.time()
while time.time() - t0 < 30:
    time.sleep(3)
    try:
        print(round(time.time() - t0), ws.cmd("Runtime.evaluate", expression="JSON.stringify([window.__primenot, !!document.getElementById('primenot'), (document.getElementById('primenot')||{innerText:''}).innerText.slice(0,100)])", returnByValue=True).get("result", {}).get("value"))
    except OSError as e:
        print("ws", repr(e)[:60]); break
