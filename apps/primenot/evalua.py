import sys
import prime_web as p
ws = p.Ws(p._pagina(sys.argv[1]))
print(ws.cmd("Runtime.evaluate", expression=sys.argv[2], returnByValue=True, awaitPromise=True))
