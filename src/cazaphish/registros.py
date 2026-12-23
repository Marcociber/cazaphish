"""La red. Es el único archivo que se conecta a Internet.

Solo habla con dos listas oficiales y con los registros que aparecen en ellas: los de
certificados y, si pides un análisis a fondo, los que apuntan cuándo se crea cada dominio.
El análisis a fondo pregunta también al DNS de Cloudflare.
Nunca con los dominios que se analizan.
"""

import json
import urllib.error
import urllib.request
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from http.client import HTTPException

from cazaphish import __version__, antiguedad, correo
from cazaphish.dominio import Dominio

LISTA_OFICIAL = "https://www.gstatic.com/ct/log_list/v3/log_list.json"

# Desde marzo de 2026 un certificado web dura 200 días como máximo.
_DURACION_MAXIMA = timedelta(days=200)
_ESPERA = 15  # Segundos.
_MAXIMO_BYTES = 16 * 1024 * 1024


class ErrorDeRed(Exception):
    """No se ha podido leer un registro o la lista oficial."""


@dataclass(frozen=True)
class Registro:
    """Una parte de un registro: guarda los certificados que caducan en ciertas fechas."""

    nombre: str
    url: str

    @property
    def familia(self) -> str:
        """La parte fija del nombre: "Google ParcelYard" en "Google ParcelYard2027h1"."""
        return self.nombre.split("20")[0]


class _SinRedirecciones(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # Una redirección podría llevarnos a un sitio que no está en la lista.


_navegador = urllib.request.build_opener(_SinRedirecciones)


def _descomprimir(datos: bytes) -> bytes:
    """Descomprime con un tope: unos pocos KB pueden esconder varios GB."""
    descompresor = zlib.decompressobj(wbits=zlib.MAX_WBITS | 16)
    try:
        resultado = descompresor.decompress(datos, _MAXIMO_BYTES)
    except zlib.error as error:
        raise ErrorDeRed("Una respuesta ha llegado dañada.") from error
    if not descompresor.eof:
        raise ErrorDeRed("Una respuesta está incompleta o es demasiado grande.")
    return resultado


def descargar(url: str, formato: str = "*/*") -> tuple[bytes, int]:
    """Devuelve el contenido y los bytes que han viajado por la red."""
    if not url.startswith("https://"):
        raise ErrorDeRed("La dirección de un registro no usa HTTPS.")
    peticion = urllib.request.Request(
        url,
        headers={
            "User-Agent": f"cazaphish/{__version__}",
            "Accept": formato,
            "Accept-Encoding": "gzip",
        },
    )
    try:
        with _navegador.open(peticion, timeout=_ESPERA) as respuesta:
            datos = respuesta.read(_MAXIMO_BYTES + 1)
    except (OSError, HTTPException, ValueError) as error:
        raise ErrorDeRed(f"No he podido conectar: {error}") from error
    if len(datos) > _MAXIMO_BYTES:
        raise ErrorDeRed("Una respuesta es demasiado grande.")
    es_gzip = datos.startswith(b"\x1f\x8b")
    return (_descomprimir(datos) if es_gzip else datos), len(datos)


def familias_activas(lista: dict, ahora: datetime) -> list[list[Registro]]:
    """Agrupa los registros que hoy reciben certificados, con los de Google delante."""
    familias: dict[str, list[Registro]] = {}
    operadores = sorted(lista["operators"], key=lambda o: o["name"] != "Google")
    for operador in operadores:
        for datos in operador.get("tiled_logs", []):
            fechas = datos["temporal_interval"]
            desde = datetime.fromisoformat(fechas["start_inclusive"])
            hasta = datetime.fromisoformat(fechas["end_exclusive"])
            if "usable" in datos["state"] and desde < ahora + _DURACION_MAXIMA and hasta > ahora:
                registro = Registro(datos["description"], datos["monitoring_url"])
                familias.setdefault(registro.familia, []).append(registro)
    return list(familias.values())


def leer_familias() -> list[list[Registro]]:
    datos, _ = descargar(LISTA_OFICIAL)
    try:
        familias = familias_activas(json.loads(datos), datetime.now(UTC))
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise ErrorDeRed("La lista oficial de registros ha cambiado de formato.") from error
    if not familias:
        raise ErrorDeRed("La lista oficial no tiene ningún registro activo.")
    return familias


def leer_tamano(registro: Registro) -> int:
    """Cuántos certificados tiene ya el registro. Está en la segunda línea del "checkpoint"."""
    datos, _ = descargar(registro.url + "checkpoint")
    lineas = datos.split(b"\n")
    if len(lineas) < 2 or not lineas[1].isdigit() or len(lineas[1]) > 18:
        raise ErrorDeRed(f"{registro.nombre} ha respondido algo inesperado.")
    return int(lineas[1])


def ruta_del_bloque(numero: int) -> str:
    """El bloque 1234567 está en "x001/x234/567"."""
    resto, ultimo = divmod(numero, 1000)
    ruta = f"{ultimo:03d}"
    while resto:
        resto, parte = divmod(resto, 1000)
        ruta = f"x{parte:03d}/{ruta}"
    return ruta


def leer_bloque(registro: Registro, numero: int) -> tuple[bytes, int]:
    return descargar(f"{registro.url}tile/data/{ruta_del_bloque(numero)}")


@lru_cache(maxsize=1)
def _lista_de_antiguedad() -> str:
    return descargar(antiguedad.LISTA_OFICIAL)[0].decode()


def _preguntar(preparar: Callable[[], str], formato: str = "*/*") -> tuple[int, str]:
    """Devuelve el código HTTP y la respuesta. "preparar" da la dirección, o "" si no hay."""
    try:
        url = preparar()
        return (200, descargar(url, formato)[0].decode()) if url else (antiguedad.SIN_SERVIDOR, "")
    except ErrorDeRed as error:
        return getattr(error.__cause__, "code", 503), ""
    except (ValueError, KeyError, TypeError):
        return 503, ""  # La lista o la respuesta no se entienden.


def consultar(d: Dominio) -> tuple[tuple[int, str], tuple[int, str]]:
    """Las dos preguntas del análisis a fondo: al registro de la extensión y al DNS."""
    return (
        _preguntar(lambda: antiguedad.direccion(_lista_de_antiguedad(), d)),
        _preguntar(lambda: correo.direccion(d), correo.FORMATO),
    )
