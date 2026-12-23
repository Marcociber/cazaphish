"""Análisis a fondo: ¿tiene correo este dominio? Lo dicen sus registros MX en el DNS.

Una empresa casi siempre recibe correo en su dominio. Uno de usar y tirar no lo necesita.
"""

import json

from cazaphish.detector import ILEGIBLE, Motivo, Resultado, anotar, sumar
from cazaphish.dominio import Dominio
from cazaphish.senales import CONTEXTO

_NO_EXISTE = 3  # NXDOMAIN, en la numeración del DNS.
_MX = 15


FORMATO = "application/dns-json"  # Cloudflare exige pedirlo así.


def direccion(d: Dominio) -> str:
    """Preguntamos a Cloudflare, que borra sus registros en 25 horas, y no al propio dominio."""
    servidor = "https://cloudflare-dns.com/dns-query?type=MX&name="
    return servidor + d.registrado


def completar(r: Resultado, codigo: int, texto: str) -> Resultado:
    try:
        respuesta = json.loads(texto)
        if codigo != 200 or respuesta["Status"] not in (0, _NO_EXISTE):
            raise ValueError
        if respuesta["Status"] == _NO_EXISTE:
            return anotar(
                r, "Correo", "Hoy el dominio no existe en el DNS: su web no se puede abrir."
            )
        # "0 ." es la forma oficial de decir "aquí no se recibe correo" (RFC 7505).
        servidores = [
            a["data"]
            for a in respuesta.get("Answer", [])
            if a["type"] == _MX and a["data"].split()[-1] != "."
        ]
    except ILEGIBLE:
        return anotar(r, "Correo", "No se ha podido consultar. Eso no dice nada bueno ni malo.")
    if servidores:
        return anotar(r, "Correo", "Tiene servidor de correo, como casi todas las empresas.")
    puntos = CONTEXTO["sin_correo"].puntos
    motivo = Motivo("sin_correo", puntos, f"{r.dominio.registrado} no tiene servidor de correo.")
    return anotar(sumar(r, motivo), "Correo", "No tiene servidor de correo.")
