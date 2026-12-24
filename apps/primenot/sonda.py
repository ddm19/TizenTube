import re, sys
from pathlib import Path
import prime_web as p
puerto = re.findall(r"lanzada en (\d+)", Path("/config/tv/primenot.log").read_text())[-1]
expr = Path(sys.argv[1]).read_text() if len(sys.argv) > 1 else "JSON.stringify([typeof tizen, typeof webapis, typeof tizen == 'object' ? Object.keys(tizen).slice(0, 15) : 0, location.href.slice(0, 60)])"
ws = p.Ws(p._pagina(puerto))
print(ws.cmd("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True).get("result", {}).get("value"))
