"""El análisis a fondo: junta lo que dicen el registro del dominio y el DNS.

Ninguno de estos archivos usa la red. "preguntar" es la función que hace las consultas: el
programa instalado usa la de registros.py y la versión pública, el navegador.
"""

from collections.abc import Callable
from dataclasses import replace

from cazaphish import antiguedad, correo
from cazaphish.detector import Resultado
from cazaphish.dominio import ALOJAMIENTOS, Dominio

Respuesta = tuple[int, str]  # El código HTTP y el texto.


def mirar(r: Resultado, preguntar: Callable[[Dominio], tuple[Respuesta, Respuesta]]) -> Resultado:
    if motivo := por_que_no(r):
        return replace(r, hallazgos=(("Análisis a fondo", motivo),))
    del_registro, del_dns = preguntar(r.dominio)
    return correo.completar(antiguedad.completar(r, *del_registro), *del_dns)


def por_que_no(r: Resultado) -> str:
    """Los casos en que la consulta no aportaría nada. Si no es ninguno, devuelve ""."""
    if r.aclaracion:
        return "No se ha consultado, porque ya es un dominio conocido."
    if r.dominio.extension in ALOJAMIENTOS:
        return f"No se ha consultado: los datos serían los de {r.dominio.extension}."
    return ""
