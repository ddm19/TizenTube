import collections
import re
import sys
import time

from cdpev import Cdp

puerto = re.findall(r"lanzada en (\d+)", open("primenot.log").read())[-1]
segundos = float(sys.argv[1]) if len(sys.argv) > 1 else 26
c = Cdp(puerto)
c.cmd("Profiler.enable")
c.cmd("Profiler.setSamplingInterval", interval=2000)
c.cmd("Profiler.start")
t0 = time.time()
c.cmd("Page.reload")
time.sleep(segundos)
perfil = c.cmd("Profiler.stop", timeout=120)["profile"]
nodos = {n["id"]: n for n in perfil["nodes"]}
cuenta = collections.Counter(perfil["samples"])
total = sum(cuenta.values())
fichero = collections.Counter()
funcion = collections.Counter()
for nid, k in cuenta.items():
    f = nodos[nid]["callFrame"]
    url = f["url"].split("?")[0].split("/")[-1][:40] or "(" + f["functionName"] + ")"
    fichero[url] += k
    funcion[url + " " + (f["functionName"] or "anon")[:30] + ":" + str(f["lineNumber"])] += k
ms = (perfil["endTime"] - perfil["startTime"]) / 1000 / total
print("total", round(total * ms), "ms")
for n, k in fichero.most_common(15):
    print(round(k * ms), n)
print("--")
for n, k in funcion.most_common(25):
    print(round(k * ms), n)
