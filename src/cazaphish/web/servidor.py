"""El servidor. Recibe peticiones de la red y envía las páginas que decide rutas.py.

Solo escucha en 127.0.0.1: desde otro ordenador no se puede entrar.
"""

import os
import sqlite3
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from urllib.parse import urlsplit

from cazaphish import historial, registros
from cazaphish.web import pagina_vistos
from cazaphish.web.rutas import responder

_ESTATICOS = {
    "/estilos.css": ("estilos.css", "text/css; charset=utf-8"),
    "/panel.js": ("panel.js", "text/javascript; charset=utf-8"),
    "/icono.svg": ("icono.svg", "image/svg+xml"),
    "/atkinson-next.woff2": ("atkinson-next.woff2", "font/woff2"),
    "/atkinson-mono.woff2": ("atkinson-mono.woff2", "font/woff2"),
}

_MAXIMO_VISTOS = 100

_CABECERAS = {
    # El navegador solo ejecuta /panel.js, que es nuestro. Nada escrito dentro de la página
    # ni traído de otra web: si se nos colara un texto sin escapar, no podría hacer nada.
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; connect-src 'self'; style-src 'self'; "
        "font-src 'self'; img-src 'self'; "
        "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


def hosts_permitidos(puerto: int) -> set[str]:
    """Los nombres por los que aceptamos que nos llamen.

    Una web maliciosa puede hacer que su dominio apunte a 127.0.0.1 para leer programas
    locales como este (DNS rebinding). La delata la cabecera Host, que lleva su nombre.
    """
    hosts = {f"127.0.0.1:{puerto}", f"localhost:{puerto}"}
    codespace = os.environ.get("CODESPACE_NAME")
    dominio = os.environ.get("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN")
    if codespace and dominio:
        hosts.add(f"{codespace}-{puerto}.{dominio}")
    return hosts


def _responder_vistos() -> tuple[int, str]:
    try:
        lista = historial.ultimos(_MAXIMO_VISTOS, historial.ruta_por_defecto())
    except (OSError, sqlite3.Error):
        return 500, pagina_vistos.historial_ilegible()
    return 200, pagina_vistos.vistos(lista)


class _Manejador(BaseHTTPRequestHandler):
    timeout = 10  # Segundos. Evita que una conexión a medias ocupe un hilo para siempre.

    def do_GET(self) -> None:
        if self.headers.get("Host", "").lower() not in self.server.hosts:
            self._enviar(403, "Host no permitido.", "text/plain; charset=utf-8")
            return
        url = urlsplit(self.path)
        if url.path in _ESTATICOS:
            archivo, tipo = _ESTATICOS[url.path]
            carpeta = resources.files("cazaphish.web") / "estaticos"
            self._enviar(200, (carpeta / archivo).read_bytes(), tipo)
            return
        if url.path == "/vistos":
            pagina = _responder_vistos()
        else:
            # Otra web podría enlazar aquí para lanzar consultas sin que tú las pidas. El
            # navegador lo delata en esta cabecera, y entonces no preguntamos a nadie.
            es_tuya = self.headers.get("Sec-Fetch-Site", "none") in ("same-origin", "none")
            preguntar = registros.consultar_antiguedad if es_tuya else None
            pagina = responder(url.path, url.query, preguntar)
        self._enviar(*pagina, "text/html; charset=utf-8")

    def _enviar(self, codigo: int, cuerpo: str | bytes, tipo: str) -> None:
        if isinstance(cuerpo, str):
            cuerpo = cuerpo.encode("utf-8", errors="replace")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        for nombre, valor in _CABECERAS.items():
            self.send_header(nombre, valor)
        self.end_headers()
        self.wfile.write(cuerpo)

    def version_string(self) -> str:
        return "Cazaphish"

    def log_message(self, *args) -> None:
        """No guardamos registro: lo que analizas es cosa tuya."""


class Servidor(ThreadingHTTPServer):
    daemon_threads = True
    # En Windows, reutilizar la dirección dejaría que dos programas compartieran el puerto.
    allow_reuse_address = os.name != "nt"

    def __init__(self, puerto: int) -> None:
        super().__init__(("127.0.0.1", puerto), _Manejador)
        self.hosts = hosts_permitidos(self.server_port)


def iniciar(puerto: int, abrir_navegador: bool = True) -> None:
    with Servidor(puerto) as servidor:
        direccion = f"http://127.0.0.1:{servidor.server_port}/"
        print(f"Cazaphish está en {direccion}\nPulsa Ctrl+C para cerrarlo.", flush=True)
        if abrir_navegador:
            webbrowser.open(direccion)
        try:
            servidor.serve_forever()
        except KeyboardInterrupt:
            print("\nHasta la próxima.")
