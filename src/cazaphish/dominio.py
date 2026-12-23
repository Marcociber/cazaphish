"""Paso 1: convertir lo que escribe el usuario en un dominio limpio.

Aquí nunca se conecta con el dominio ni se consulta el DNS: solo se trabaja con texto.
"""

import ipaddress
import json
import unicodedata
from dataclasses import dataclass
from importlib import resources
from urllib.parse import urlsplit


def cargar_json(nombre: str):
    ruta = resources.files("cazaphish") / "datos" / nombre
    return json.loads(ruta.read_text(encoding="utf-8"))


_LISTAS = cargar_json("listas.json")
ALOJAMIENTOS = frozenset(_LISTAS["alojamientos_gratuitos"])
_EXTENSIONES_DE_VARIAS_PARTES = ALOJAMIENTOS | set(_LISTAS["extensiones_dobles"])


_MAXIMO_ENTRADA = 2048


class DominioInvalido(ValueError):
    """El texto recibido no es un dominio que se pueda analizar."""


@dataclass(frozen=True)
class Dominio:
    """Un dominio troceado. Para "www.mi-banco.com.es":

    subdominios = ("www",), principal = "mi-banco", extension = "com.es"
    """

    subdominios: tuple[str, ...]
    principal: str
    extension: str

    @property
    def etiquetas(self) -> tuple[str, ...]:
        return (*self.subdominios, self.principal)

    @property
    def texto(self) -> str:
        return ".".join((*self.etiquetas, self.extension))

    @property
    def ascii(self) -> str:
        """La forma que usa Internet por dentro: "ñ.es" pasa a ser "xn--ida.es"."""
        return ".".join(_a_ascii(parte) for parte in self.texto.split("."))

    @property
    def registrado(self) -> str:
        """Lo único que se envía en el análisis a fondo: sin subdominios ni resto del enlace."""
        return ".".join(self.ascii.split(".")[len(self.subdominios) :])


def _a_ascii(etiqueta: str) -> str:
    if etiqueta.isascii():
        return etiqueta
    return "xn--" + etiqueta.encode("punycode").decode("ascii")


def _normalizar(texto: str) -> str:
    # NFKC unifica variantes del mismo carácter, como las letras de ancho completo.
    return unicodedata.normalize("NFKC", texto).lower().replace("\u3002", ".")


def _extraer_host(texto: str) -> str:
    # Los navegadores leen "\" como "/". Sin este cambio, "https://malo\@bueno.com"
    # nos parecería bueno.com, cuando en realidad lleva a "malo".
    url = texto.strip().replace("\\", "/").replace("[.]", ".")  # Deshace desactivar().
    if "://" not in url:
        url = "//" + url
    try:
        host = urlsplit(url).hostname
    except ValueError:
        host = None
    return (host or "").removeprefix("*.").removesuffix(".")


def desactivar(dominio: str) -> str:
    """Escribe "malo.com" como "malo[.]com", para que nadie lo abra sin querer."""
    return dominio.replace(".", "[.]")


def _limpiar_etiqueta(etiqueta: str) -> str:
    if etiqueta.startswith("xn--"):
        try:
            etiqueta = _normalizar(etiqueta[4:].encode("ascii").decode("punycode"))
        except (UnicodeError, OverflowError, ValueError):
            raise DominioInvalido("Contiene una parte 'xn--' mal formada.") from None
    # Solo letras, números, tildes sueltas y guiones. Así también quedan fuera los
    # caracteres de control, que podrían manipular lo que se ve en la terminal.
    validos = (c.isalnum() or c == "-" or unicodedata.category(c)[0] == "M" for c in etiqueta)
    if not etiqueta or etiqueta != etiqueta.strip("-") or not all(validos):
        raise DominioInvalido("No parece un dominio. Escribe algo como ejemplo.com")
    if len(_a_ascii(etiqueta)) > 63:
        raise DominioInvalido("Una de las partes supera los 63 caracteres permitidos.")
    return etiqueta


def leer_dominio(texto: str) -> Dominio:
    """Acepta un dominio o una URL completa y devuelve el dominio troceado."""
    if len(texto) > _MAXIMO_ENTRADA:
        raise DominioInvalido(f"Es demasiado largo: el máximo son {_MAXIMO_ENTRADA} caracteres.")
    host = _extraer_host(_normalizar(texto))
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise DominioInvalido("Es una dirección IP. Cazaphish solo analiza nombres de dominio.")

    partes = [_limpiar_etiqueta(parte) for parte in host.split(".")]
    if len(partes) < 2:
        raise DominioInvalido("Falta la extensión. Escribe algo como ejemplo.com")

    # Con "banco.com.es", la extensión es "com.es" y no solo "es".
    tamano = 2 if len(partes) > 2 and ".".join(partes[-2:]) in _EXTENSIONES_DE_VARIAS_PARTES else 1
    dominio = Dominio(tuple(partes[: -tamano - 1]), partes[-tamano - 1], ".".join(partes[-tamano:]))
    if len(dominio.ascii) > 253:
        raise DominioInvalido("Supera los 253 caracteres permitidos.")
    return dominio
