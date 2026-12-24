import queue
import re
import time

from cdpev import Cdp

puerto = re.findall(r"lanzada en (\d+)", open("primenot.log").read())[-1]
c = Cdp(puerto)
c.cmd("Debugger.enable", timeout=60)
fin = time.time() + 4
vistos = []
while time.time() < fin:
    try:
        ev = c.eventos.get(timeout=0.5)
    except queue.Empty:
        continue
    if ev.get("method") == "Debugger.scriptParsed":
        vistos.append(ev["params"])
for s in vistos:
    u = s["url"]
    largo = s["endLine"]
    if u.startswith("blob:") or "ueeQl6a8" in u:
        fuente = c.cmd("Debugger.getScriptSource", scriptId=s["scriptId"])["scriptSource"]
        print("==", u[:90], len(fuente), "init:", s.get("stackTrace", {}).get("callFrames", [{}])[0].get("url", "")[:80] if s.get("stackTrace") else "")
        print(re.sub(r"\s+", " ", fuente[:400]))
        print("..", re.findall(r"[A-Za-z_]{6,}", fuente)[:0] or "", sorted(set(re.findall(r"\b(?:fingerprint|webgl|canvas|wasm|WebAssembly|captcha|bot|telemetry|csm|weblab|aplus|ads?Manager|Shaka|hls|dash|MediaSource|EME)\w*", fuente, re.I)))[:25])
c.cmd("Debugger.disable")
print("scripts:", len(vistos))
