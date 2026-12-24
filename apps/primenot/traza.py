import re, time
import prime_web as p
import primenot as pn
bundle = pn.BUNDLE.read_text()
p._sdb('0 kill PrimeDani1'); time.sleep(1)
P = re.search(r'port:\s*(\d+)', p._sdb('0 debug PrimeDani1.PrimeWeb'))[1]
print("puerto", P, "web", pn.esperar_web(P))
s = pn.Sesion(P, bundle)
s.conectar(); print("conectado")
s.ir(pn.INICIO); print("navegando")
t0 = time.time()
while time.time() - t0 < 40:
    time.sleep(2)
    try:
        print(round(time.time() - t0), s.evaluar("JSON.stringify([location.href.slice(0,50), window.__primenot, !!document.getElementById('primenot'), (document.getElementById('primenot')||{}).innerText ? document.getElementById('primenot').innerText.slice(0,80) : ''])"))
    except OSError as e:
        print(round(time.time() - t0), "ws", repr(e)[:80])
        try:
            s.conectar(); print("reconectado")
        except OSError as e2:
            print("sin pagina", repr(e2)[:60])
