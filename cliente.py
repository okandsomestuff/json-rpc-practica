"""
CLIENTE - Sistema Distribuido Touch con JSON-RPC
=================================================
El cliente SOLO habla con el Servidor 1.
No sabe si hay un Servidor 2, ni si hay concurrencia interna.
Eso es la TRANSPARENCIA de los SDA.

Uso:
  python cliente.py                   (menú interactivo)
  python cliente.py touch mi_archivo  (modo directo)
  python cliente.py estado            (ver estado del servidor)
  python cliente.py demo              (crea 25 archivos para probar el límite)
"""

import sys
import json
import requests
from datetime import datetime

#confiiguracion
URL_S1  = "http://192.168.1.1:5000"   # ← Cambia a la IP real del Servidor 1
TIMEOUT = 5

_id_counter = 0

def _next_id() -> int:
    global _id_counter
    _id_counter += 1
    return _id_counter


def llamar(method: str, params: dict = {}) -> dict:
    """Envía una petición JSON-RPC 2.0 al Servidor 1 y retorna el resultado."""
    payload = {
        "jsonrpc": "2.0",
        "id":      _next_id(),
        "method":  method,
        "params":  params,
    }
    try:
        r = requests.post(URL_S1, json=payload, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        print(f"[ERROR] No se pudo conectar al servidor en {URL_S1}")
        sys.exit(1)
    except requests.exceptions.Timeout:
        print(f"[ERROR] Tiempo de espera agotado conectando a {URL_S1}")
        sys.exit(1)


def cmd_touch(nombre: str):
    """Crea un archivo remoto usando el método touch."""
    if not nombre:
        print("[ERROR] Debes indicar un nombre de archivo.")
        return

    ts  = datetime.now().strftime("%H:%M:%S")
    res = llamar("touch", {"nombre": nombre})

    if "error" in res:
        print(f"[{ts}] ✗ Error {res['error']['code']}: {res['error']['message']}")
        return

    r = res["result"]
    servidor = r.get("servidor", "?")
    ruta     = r.get("ruta", r.get("archivo", "?"))
    total    = r.get("total", "?")
    delegado = r.get("delegado_desde")

    print(f"[{ts}] ✔ Archivo creado")
    print(f"       Nombre   : {r['archivo']}")
    print(f"       Servidor : {servidor}")
    print(f"       Ruta     : {ruta}")
    print(f"       Total en ese servidor: {total}")
    if delegado:
        print(f"       (Delegado desde {delegado})")


def cmd_estado():
    """Muestra el estado del servidor."""
    res = llamar("estado")
    if "error" in res:
        print(f"[ERROR] {res['error']['message']}")
        return

    r = res["result"]
    print(f"\n{'═'*45}")
    print(f"  Estado de {r['servidor']}")
    print(f"{'═'*45}")
    print(f"  Directorio : {r['directorio']}")
    print(f"  Archivos   : {r['total']} / {r.get('limite', '∞')}")
    if r["archivos"]:
        print(f"  Listado    :")
        for f in r["archivos"]:
            print(f"    • {f}")
    else:
        print(f"  Listado    : (vacío)")
    print(f"{'═'*45}\n")


def cmd_demo():
    """Crea 25 archivos numerados para demostrar el desbordamiento al Servidor 2."""
    print(f"\n[DEMO] Creando 25 archivos — el límite es 20.\n")
    for i in range(1, 26):
        nombre = f"demo_{i:03d}.txt"
        cmd_touch(nombre)
    print(f"\n[DEMO] Listo. Los últimos 5 fueron al Servidor 2.\n")


def menu_interactivo():
    print("╔══════════════════════════════════════════╗")
    print("║   Cliente JSON-RPC · Sistema Distribuido ║")
    print("║   Transparencia de concurrencia: SDA     ║")
    print("╚══════════════════════════════════════════╝")
    print(f"  Servidor principal: {URL_S1}\n")

    while True:
        print("Opciones:")
        print("  1) Crear archivo (touch)")
        print("  2) Ver estado del servidor")
        print("  3) Demo (crear 25 archivos)")
        print("  0) Salir")
        opcion = input("\nElige una opción: ").strip()

        if opcion == "1":
            nombre = input("Nombre del archivo: ").strip()
            cmd_touch(nombre)
        elif opcion == "2":
            cmd_estado()
        elif opcion == "3":
            cmd_demo()
        elif opcion == "0":
            print("Hasta luego.")
            break
        else:
            print("Opción no válida.\n")


# punto de entrada

if __name__ == "__main__":
    args = sys.argv[1:]

    if not args:
        menu_interactivo()
    elif args[0] == "touch" and len(args) >= 2:
        cmd_touch(args[1])
    elif args[0] == "estado":
        cmd_estado()
    elif args[0] == "demo":
        cmd_demo()
    else:
        print(__doc__)
