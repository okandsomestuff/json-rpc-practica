"""
SERVIDOR 1 - Computadora Principal
====================================
Puerto: 5000
- Crea archivos en ./archivos/ hasta el LIMITE (20)
- Si se alcanza el límite, delega automáticamente al Servidor 2
- Transparencia de concurrencia: múltiples clientes pueden
  hacer peticiones simultáneas sin conflictos (threading.Lock)
- El cliente nunca sabe si hay concurrencia ni cuántos servidores hay
"""

import os
import json
import threading
import requests
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler

# configuracion
HOST_S1    = "0.0.0.0"
PORT_S1    = 5000
DIRECTORIO = "archivos"
LIMITE     = 20
URL_S2     = "http://192.168.1.2:5001"   # ip

os.makedirs(DIRECTORIO, exist_ok=True)

# Lock global: garantiza transparencia de concurrencia
# Varios clientes pueden llamar a la vez; el lock serializa el acceso crítico
_lock = threading.Lock()


# lofica

def _contar_archivos() -> int:
    return len([f for f in os.listdir(DIRECTORIO)
                if os.path.isfile(os.path.join(DIRECTORIO, f))])


def _crear_local(nombre: str) -> dict:
    ruta = os.path.join(DIRECTORIO, nombre)
    if os.path.exists(ruta):
        raise FileExistsError(f"'{nombre}' ya existe en Servidor 1")
    open(ruta, "w").close()
    return {
        "ok":       True,
        "archivo":  nombre,
        "servidor": "Servidor 1",
        "ruta":     os.path.abspath(ruta),
        "total":    _contar_archivos(),
        "limite":   LIMITE,
        "ts":       datetime.now().isoformat(),
    }


def _delegar_s2(nombre: str) -> dict:
    payload = {
        "jsonrpc": "2.0",
        "id":      1,
        "method":  "touch",
        "params":  {"nombre": nombre},
    }
    try:
        r = requests.post(URL_S2, json=payload, timeout=5)
        r.raise_for_status()
        data = r.json()
        if "error" in data:
            raise RuntimeError(data["error"]["message"])
        return data["result"]
    except requests.exceptions.ConnectionError:
        raise RuntimeError(f"No se pudo conectar al Servidor 2 ({URL_S2})")


def rpc_touch(params: dict) -> dict:
    """
    Crea un archivo vacío (estilo touch de Linux).
    Transparencia de concurrencia: el lock asegura que dos clientes
    simultáneos no creen el mismo archivo ni lean un conteo desactualizado.
    El cliente nunca percibe la sincronización interna.
    """
    nombre = os.path.basename(params.get("nombre", "").strip())
    if not nombre:
        raise ValueError("El nombre del archivo no puede estar vacío")

    with _lock:                         # empieza sección crítica (transparente al cliente)
        total = _contar_archivos()
        if total < LIMITE:
            return _crear_local(nombre)
        else:
            resultado = _delegar_s2(nombre)
            resultado["delegado_desde"] = "Servidor 1 (límite alcanzado)"
            return resultado


def rpc_estado(_params: dict) -> dict:
    """Devuelve estadísticas del servidor."""
    with _lock:
        archivos = os.listdir(DIRECTORIO)
    return {
        "servidor":   "Servidor 1",
        "directorio": os.path.abspath(DIRECTORIO),
        "total":      len(archivos),
        "limite":     LIMITE,
        "archivos":   sorted(archivos),
        "ts":         datetime.now().isoformat(),
    }


METODOS = {
    "touch":  rpc_touch,
    "estado": rpc_estado,
}


# SERVIDOR HTTP / JSON-RPC 2.0

def _respuesta_ok(rid, resultado):
    return {"jsonrpc": "2.0", "id": rid, "result": resultado}

def _respuesta_error(rid, code, mensaje):
    return {"jsonrpc": "2.0", "id": rid,
            "error": {"code": code, "message": mensaje}}


class JSONRPCHandler(BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        ts = datetime.now().strftime("%H:%M:%S")
        print(f"[S1 {ts}] {fmt % args}")

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body   = self.rfile.read(length)

        try:
            req = json.loads(body)
        except json.JSONDecodeError:
            self._send(400, _respuesta_error(None, -32700, "JSON inválido"))
            return

        rid    = req.get("id")
        method = req.get("method", "")
        params = req.get("params", {})

        if method not in METODOS:
            self._send(200, _respuesta_error(rid, -32601, f"Método '{method}' no existe"))
            return

        try:
            resultado = METODOS[method](params)
            self._send(200, _respuesta_ok(rid, resultado))
        except FileExistsError as e:
            self._send(200, _respuesta_error(rid, 409, str(e)))
        except (ValueError, RuntimeError) as e:
            self._send(200, _respuesta_error(rid, 400, str(e)))
        except Exception as e:
            self._send(200, _respuesta_error(rid, -32603, f"Error interno: {e}"))

    def _send(self, status: int, data: dict):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", len(body))
        self.end_headers()
        self.wfile.write(body)


# arranque

if __name__ == "__main__":
    # ThreadingHTTPServer: cada petición corre en su propio hilo (concurrencia real)
    from http.server import ThreadingHTTPServer
    server = ThreadingHTTPServer((HOST_S1, PORT_S1), JSONRPCHandler)
    print(f"╔══════════════════════════════════════════╗")
    print(f"║  Servidor 1 escuchando en puerto {PORT_S1}   ║")
    print(f"║  Límite de archivos locales : {LIMITE}        ║")
    print(f"║  Servidor 2 configurado en  : {URL_S2} ║")
    print(f"║  Transparencia de concurrencia: ON (Lock)║")
    print(f"╚══════════════════════════════════════════╝")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[S1] Servidor detenido.")
