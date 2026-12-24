import collections
import re
import sys
import time

from cdpev import Cdp

puerto = re.findall(r"lanzada en (\d+)", open("primenot.log").read())[-1]
segundos = float(sys.argv[1]) if len(sys.argv) > 1 else 24
c = Cdp(puerto)
c.cmd("Profiler.enable")
c.cmd("Profiler.setSamplingInterval", interval=4000)
c.cmd("Profiler.start")
c.cmd("Page.reload")
time.sleep(segundos)
perfil = c.cmd("Profiler.stop", timeout=120)["profile"]
nodos = {n["id"]: n for n in perfil["nodes"]}
padre = {}
for n in perfil["nodes"]:
    for h in n.get("children", []):
        padre[h] = n["id"]
cuenta = collections.Counter(perfil["samples"])
total = sum(cuenta.values())
ms = (perfil["endTime"] - perfil["startTime"]) / 1000 / total


def nombre(f):
    u = f["url"].split("?")[0].split("/")[-1][:24] or "-"
    return f"{u} {(f['functionName'] or 'anon')[:28]} {f['lineNumber']}:{f['columnNumber']}"


propio = collections.Counter()
incl = collections.Counter()
for nid, k in cuenta.items():
    propio[nombre(nodos[nid]["callFrame"])] += k
    vistos = set()
    x = nid
    while x in nodos:
        nm = nombre(nodos[x]["callFrame"])
        if nm not in vistos:
            vistos.add(nm)
            incl[nm] += k
        x = padre.get(x)
print("total", round(total * ms))
print("== propio")
for n, k in propio.most_common(22):
    print(round(k * ms), n)
print("== inclusivo SDK")
for n, k in [(n, k) for n, k in incl.most_common(400) if n.startswith("ATVWebPlayerSDK")][:30]:
    print(round(k * ms), n)
