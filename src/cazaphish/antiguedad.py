"""El análisis a fondo: cuándo se registró un dominio y con qué empresa.

Lo dice el registro de cada extensión (Verisign lleva .com) en un formato común, RDAP.
Aquí no se usa la red: solo se decide a quién preguntar y se entiende la respuesta. Por eso
sirve igual para el programa instalado y para la versión pública.
"""

import json
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

from cazaphish.detector import Motivo, Resultado, nivel_de
from cazaphish.dominio import ALOJAMIENTOS, Dominio
from cazaphish.senales import CONTEXTO, MAXIMO_SIN_MARCA

# La lista oficial de qué servidor responde por cada extensión.
LISTA_OFICIAL = "https://data.iana.org/rdap/dns.json"
SIN_SERVIDOR = 0  # Código nuestro para "esta extensión no publica el dato".

_ILEGIBLE = (
    ValueError, KeyError, TypeError, AttributeError, IndexError, RecursionError, StopIteration
)  # fmt: skip


def mirar(r: Resultado, preguntar: Callable[[Dominio], tuple[int, str]]) -> Resultado:
    """El análisis a fondo completo. "preguntar" es lo único que usa la red."""
    if motivo := por_que_no(r):
        return replace(r, registro=motivo)
    return completar(r, *preguntar(r.dominio))


def por_que_no(r: Resultado) -> str:
    """Los casos en que la consulta no aportaría nada. Si no es ninguno, devuelve ""."""
    if r.aclaracion:
        return "No se ha consultado, porque ya es un dominio conocido."
    if r.dominio.extension in ALOJAMIENTOS:
        return f"No se ha consultado: la fecha sería la de {r.dominio.extension}."
    return ""


def a_quien_preguntar(lista: str, d: Dominio) -> str:
    """La dirección de la consulta, o "" si la extensión no publica el dato.

    Solo lleva el dominio registrado: ni los subdominios ni el resto del enlace, que pueden
    contener el correo de la víctima.
    """
    partes = d.ascii.split(".")[len(d.subdominios) :]
    for extensiones, servidores in json.loads(lista)["services"]:
        if partes[-1] in extensiones:
            servidor = next((s for s in servidores if s.startswith("https://")), "")
            return servidor and f"{servidor.rstrip('/')}/domain/{'.'.join(partes)}"
    return ""


def completar(r: Resultado, codigo: int, texto: str, ahora: datetime | None = None) -> Resultado:
    """Añade al resultado lo que ha respondido el registro. "codigo" es el código HTTP."""
    if codigo == SIN_SERVIDOR:
        return replace(r, registro=f"La extensión .{r.dominio.extension} no publica este dato.")
    if codigo == 404:
        return replace(r, registro="El registro no lo encuentra: hoy no parece registrado.")
    try:
        if codigo != 200:
            raise ValueError
        alta, empresa = _leer(json.loads(texto))
        dias = max(((ahora or datetime.now(UTC)) - alta).days, 0)
    except _ILEGIBLE:
        # No saberlo no es buena ni mala señal: la nota se queda como estaba.
        return replace(r, registro="No se ha podido consultar. Eso no dice nada bueno ni malo.")

    registro = f"Se registró el {alta:%d/%m/%Y}, {_hace(dias)}{empresa and f', con {empresa}'}"
    registro = registro.rstrip(".") + "."  # Muchas empresas ya acaban en punto: «Inc.».
    if dias >= 90:
        # Ser antiguo no resta puntos: también se piratean webs con años de historia.
        return replace(r, registro=registro)
    # Con menos de un mes llega por sí solo a «Sospechoso», pero nunca a «Muy sospechoso».
    puntos = CONTEXTO["dominio_joven"].puntos * (2 if dias < 30 else 1)
    nota = min(r.nota + puntos, 100 if r.marca else MAXIMO_SIN_MARCA)
    motivo = Motivo("dominio_joven", puntos, f"Se registró {_hace(dias)}.")
    return replace(
        r, nota=nota, nivel=nivel_de(nota), motivos=(*r.motivos, motivo), registro=registro
    )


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
    except _ILEGIBLE:
        return ""


def _hace(dias: int) -> str:
    if dias == 0:
        return "hoy mismo"
    numero, unidad = (dias, "día") if dias < 365 else (dias // 365, "año")
    return f"hace {numero} {unidad}{'s' if numero > 1 else ''}"
