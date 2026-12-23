"""El servidor. Recibe peticiones, llama al detector y devuelve páginas.

Solo escucha en 127.0.0.1: desde otro ordenador no se puede entrar.
"""

import os
import random
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from urllib.parse import parse_qs, urlsplit

from cazaphish import juego
from cazaphish.detector import analizar
from cazaphish.dominio import DominioInvalido
from cazaphish.web import paginas

_ESTATICOS = {
    "/estilos.css": ("estilos.css", "text/css; charset=utf-8"),
    "/icono.svg": ("icono.svg", "image/svg+xml"),
}

_CABECERAS = {
    # No hay JavaScript, y el navegador tiene orden de no ejecutarlo. Si algún día se nos
    # colara un texto sin escapar, seguiría sin poder hacer nada.
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'self'; img-src 'self'; "
        "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


def _numero(parametros: dict[str, str], nombre: str, maximo: int, defecto: int = 0) -> int:
    """Lee un número de la dirección. Cualquiera puede cambiarla, así que lo acotamos."""
    texto = parametros.get(nombre, "")
    if not (texto.isascii() and texto.isdigit() and len(texto) <= 10):
        return defecto
    return min(int(texto), maximo)


def _responder(ruta: str, p: dict[str, str]) -> tuple[int, str]:
    if ruta == "/":
        texto = p.get("dominio", "")
        if not texto:
            return 200, paginas.analizar()
        try:
            return 200, paginas.analizar(texto, analizar(texto))
        except DominioInvalido as error:
            return 400, paginas.analizar(texto, error=str(error))

    if ruta == "/informe":
        texto = p.get("dominio", "")
        try:
            return 200, paginas.informe(analizar(texto), datetime.now())
        except DominioInvalido as error:
            return 400, paginas.analizar(texto, error=str(error))

    if ruta == "/jugar":
        semilla = _numero(p, "semilla", 10**9, defecto=random.randrange(10**9))
        ronda = _numero(p, "ronda", juego.RONDAS_POR_PARTIDA)
        aciertos = _numero(p, "aciertos", ronda)
        return 200, paginas.jugar(semilla, ronda, aciertos, p.get("respuesta", ""))

    if ruta == "/reto":
        texto = p.get("nombre", "")
        if not texto:
            return 200, paginas.reto()
        try:
            return 200, paginas.reto(texto, juego.intentar_enganar(texto))
        except DominioInvalido as error:
            return 400, paginas.reto(texto, error=str(error))

    return 404, paginas.no_encontrada()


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
            self._enviar(200, (carpeta / archivo).read_text(encoding="utf-8"), tipo)
            return
        parametros = {clave: valores[0] for clave, valores in parse_qs(url.query).items()}
        self._enviar(*_responder(url.path, parametros), "text/html; charset=utf-8")

    def _enviar(self, codigo: int, texto: str, tipo: str) -> None:
        cuerpo = texto.encode("utf-8", errors="replace")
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
