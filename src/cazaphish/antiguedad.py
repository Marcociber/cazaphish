"""Análisis a fondo: cuándo se registró un dominio y con qué empresa.

Lo dice el registro de cada extensión (Verisign lleva .com) en un formato común, RDAP.
"""

import json
from datetime import UTC, datetime

from cazaphish.detector import ILEGIBLE, Motivo, Resultado, anotar, sumar
from cazaphish.dominio import Dominio
from cazaphish.senales import CONTEXTO

# La lista oficial de qué servidor responde por cada extensión.
LISTA_OFICIAL = "https://data.iana.org/rdap/dns.json"
SIN_SERVIDOR = 0  # Código nuestro para "esta extensión no publica el dato".

_TITULO = "Registro del dominio"


def direccion(lista: str, d: Dominio) -> str:
    """A quién preguntar, o "" si la extensión no publica el dato."""
    extension = d.registrado.rsplit(".", 1)[-1]
    for extensiones, servidores in json.loads(lista)["services"]:
        if extension in extensiones:
            servidor = next((s for s in servidores if s.startswith("https://")), "")
            return servidor and f"{servidor.rstrip('/')}/domain/{d.registrado}"
    return ""


def completar(r: Resultado, codigo: int, texto: str, ahora: datetime | None = None) -> Resultado:
    """Añade al resultado lo que ha respondido el registro. "codigo" es el código HTTP."""
    if codigo == SIN_SERVIDOR:
        return anotar(r, _TITULO, f"La extensión .{r.dominio.extension} no publica este dato.")
    if codigo == 404:
        return anotar(r, _TITULO, "El registro no lo encuentra: hoy no parece registrado.")
    try:
        if codigo != 200:
            raise ValueError
        alta, empresa = _leer(json.loads(texto))
        dias = max(((ahora or datetime.now(UTC)) - alta).days, 0)
    except ILEGIBLE:
        # No saberlo no es buena ni mala señal: la nota se queda como estaba.
        return anotar(r, _TITULO, "No se ha podido consultar. Eso no dice nada bueno ni malo.")

    registro = f"Se registró el {alta:%d/%m/%Y}, {_hace(dias)}{empresa and f', con {empresa}'}"
    registro = registro.rstrip(".") + "."  # Muchas empresas ya acaban en punto: «Inc.».
    if dias < 90:
        # Con menos de un mes llega por sí solo a «Sospechoso», pero nunca a «Muy sospechoso».
        puntos = CONTEXTO["dominio_joven"].puntos * (2 if dias < 30 else 1)
        r = sumar(r, Motivo("dominio_joven", puntos, f"Se registró {_hace(dias)}."))
    # Ser antiguo no resta puntos: también se piratean webs con años de historia.
    return anotar(r, _TITULO, registro)


def _leer(ficha: dict) -> tuple[datetime, str]:
    fecha = next(e["eventDate"] for e in ficha["events"] if e["eventAction"] == "registration")
    alta = datetime.fromisoformat(fecha)
    return alta if alta.tzinfo else alta.replace(tzinfo=UTC), _empresa(ficha)


def _empresa(ficha: dict) -> str:
    """El registrador: la empresa que vendió el dominio, no su dueño."""
    try:
        entidad = next(e for e in ficha["entities"] if "registrar" in e["roles"])
        nombre = next(campo[3] for campo in entidad["vcardArray"][1] if campo[0] == "fn")
        # Fuera los caracteres de control, que podrían manipular lo que se ve en la terminal.
        return "".join(c for c in nombre if c.isprintable())[:80]
    except ILEGIBLE:
        return ""


def _hace(dias: int) -> str:
    if dias == 0:
        return "hoy mismo"
    numero, unidad = (dias, "día") if dias < 365 else (dias // 365, "año")
    return f"hace {numero} {unidad}{'s' if numero > 1 else ''}"
