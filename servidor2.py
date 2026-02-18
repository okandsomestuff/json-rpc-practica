"""
SERVIDOR 2 - Computadora Secundaria
=====================================
Puerto: 5001
- Recibe archivos cuando el Servidor 1 ha alcanzado su límite
- También implementa transparencia de concurrencia con Lock propio
- El cliente jamás interactúa directamente con este servidor
"""

import os
import json
import threading
from datetime import datetime
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

# ─── CONFIGURACIÓN ────────────────────────────────────────────────────────────
HOST_S2    = "0.0.0.0"
PORT_S2    = 5001
DIRECTORIO = "archivos"
# ──────────────────────────────────────────────────────────────────────────────

os.makedirs(DIRECTORIO, exist_ok=True)

_lock = threading.Lock()


# ─── LÓGICA DE NEGOCIO ────────────────────────────────────────────────────────

def _contar_archivos() -> int:
    return len([f for f in os.listdir(DIRECTORIO)
                if os.path.isfile(os.path.join(DIRECTORIO, f))])


def rpc_touch(params: dict) -> dict:
    nombre = os.path.basename(params.get("nombre", "").strip())
    if not nombre:
        raise ValueError("El nombre del archivo no puede estar vacío")

    with _lock:
        ruta = os.path.join(DIRECTORIO, nombre)
        if os.path.exists(ruta):
            raise FileExistsError(f"'{nombre}' ya existe en Servidor 2")
        open(ruta, "w").close()
        return {
            "ok":       True,
            "archivo":  nombre,
            "servidor": "Servidor 2",
            "ruta":     os.path.abspath(ruta),
            "total":    _contar_archivos(),
            "ts":       datetime.now().isoformat(),
        }


def rpc_estado(_params: dict) -> dict:
    with _lock:
        archivos = os.listdir(DIRECTORIO)
    return {
        "servidor":   "Servidor 2",
        "directorio": os.path.abspath(DIRECTORIO),
        "total":      len(archivos),
        "archivos":   sorted(archivos),
        "ts":         datetime.now().isoformat(),
    }


METODOS = {
    "touch":  rpc_touch,
    "estado": rpc_estado,
}


# ─── SERVIDOR HTTP / JSON-RPC 2.0 ─────────────────────────────────────────────

def _ok(rid, res):
    return {"jsonrpc": "2.0", "id": rid, "result": res}

def _err(rid, code, msg):
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": msg}}


class JSONRPCHandler(BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        ts = datetime.now().strftime("%H:%M:%S")
        print(f"[S2 {ts}] {fmt % args}")

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body   = self.rfile.read(length)

        try:
            req = json.loads(body)
        except json.JSONDecodeError:
            self._send(400, _err(None, -32700, "JSON inválido"))
            return

        rid    = req.get("id")
        method = req.get("method", "")
        params = req.get("params", {})

        if method not in METODOS:
            self._send(200, _err(rid, -32601, f"Método '{method}' no encontrado"))
            return

        try:
            resultado = METODOS[method](params)
            self._send(200, _ok(rid, resultado))
        except FileExistsError as e:
            self._send(200, _err(rid, 409, str(e)))
        except (ValueError, RuntimeError) as e:
            self._send(200, _err(rid, 400, str(e)))
        except Exception as e:
            self._send(200, _err(rid, -32603, f"Error interno: {e}"))

    def _send(self, status: int, data: dict):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", len(body))
        self.end_headers()
        self.wfile.write(body)


# ─── ARRANQUE ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    server = ThreadingHTTPServer((HOST_S2, PORT_S2), JSONRPCHandler)
    print(f"╔══════════════════════════════════════════╗")
    print(f"║  Servidor 2 escuchando en puerto {PORT_S2}   ║")
    print(f"║  Directorio : {os.path.abspath(DIRECTORIO)}   ║")
    print(f"║  Transparencia de concurrencia: ON (Lock)║")
    print(f"╚══════════════════════════════════════════╝")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[S2] Servidor detenido.")
