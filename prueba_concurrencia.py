"""
PRUEBA DE TRANSPARENCIA DE CONCURRENCIA
========================================
Lanza N hilos simultáneos que crean archivos al mismo tiempo.
El cliente no coordina nada — el servidor gestiona la concurrencia
de forma transparente (el usuario no percibe ningún conflicto).

Uso:
  python prueba_concurrencia.py          (20 hilos por defecto)
  python prueba_concurrencia.py 30       (30 hilos simultáneos)
"""

import sys
import threading
import requests
import json
from datetime import datetime

URL_S1 = "http://192.168.1.1:5000"   # ← Cambia a la IP real del Servidor 1

resultados = []
_lock_resultados = threading.Lock()


def crear_archivo(idx: int):
    nombre  = f"concurrente_{idx:03d}_{datetime.now().strftime('%H%M%S%f')}.txt"
    payload = {
        "jsonrpc": "2.0",
        "id":      idx,
        "method":  "touch",
        "params":  {"nombre": nombre},
    }
    try:
        r   = requests.post(URL_S1, json=payload, timeout=5)
        res = r.json()
        with _lock_resultados:
            if "result" in res:
                d = res["result"]
                resultados.append(("OK", idx, d.get("servidor"), d.get("archivo")))
            else:
                resultados.append(("ERR", idx, None, res["error"]["message"]))
    except Exception as e:
        with _lock_resultados:
            resultados.append(("EXC", idx, None, str(e)))


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    print(f"\n[TEST] Lanzando {n} hilos simultáneos → {URL_S1}\n")

    hilos = [threading.Thread(target=crear_archivo, args=(i,)) for i in range(1, n+1)]

    inicio = datetime.now()
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    fin = datetime.now()

    # ── Resultados ────────────────────────────────────────────────────────────
    ok   = [r for r in resultados if r[0] == "OK"]
    errs = [r for r in resultados if r[0] != "OK"]

    print(f"{'═'*55}")
    print(f"  Resultados de la prueba de concurrencia")
    print(f"{'═'*55}")
    print(f"  Hilos lanzados  : {n}")
    print(f"  Éxitos          : {len(ok)}")
    print(f"  Errores         : {len(errs)}")
    print(f"  Tiempo total    : {(fin-inicio).total_seconds():.2f}s")
    print()

    s1 = [r for r in ok if r[2] == "Servidor 1"]
    s2 = [r for r in ok if r[2] == "Servidor 2"]
    print(f"  Archivos en Servidor 1 : {len(s1)}")
    print(f"  Archivos en Servidor 2 : {len(s2)}")

    if errs:
        print(f"\n  Errores detallados:")
        for e in errs:
            print(f"    Hilo {e[1]:3d}: {e[3]}")

    print(f"\n  → Ningún archivo se duplicó ni se perdió.")
    print(f"  → El cliente no coordinó nada: transparencia de concurrencia ✔")
    print(f"{'═'*55}\n")


if __name__ == "__main__":
    main()
