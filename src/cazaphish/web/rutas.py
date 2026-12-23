"""Decide qué página corresponde a cada dirección.

No usa la red. Por eso sirve igual para el servidor local y para la versión pública, que
ejecuta este mismo archivo dentro del navegador.
"""

import random
from collections.abc import Callable
from datetime import datetime
from urllib.parse import parse_qs

from cazaphish import antiguedad, juego
from cazaphish.detector import Resultado, analizar
from cazaphish.dominio import DominioInvalido
from cazaphish.web import pagina_vistos, paginas


def _numero(parametros: dict[str, str], nombre: str, maximo: int, defecto: int = 0) -> int:
    """Lee un número de la dirección. Cualquiera puede cambiarla, así que lo acotamos."""
    texto = parametros.get(nombre, "")
    if not (texto.isascii() and texto.isdigit() and len(texto) <= 10):
        return defecto
    return min(int(texto), maximo)


def responder(ruta: str, consulta: str, preguntar: Callable | None = None) -> tuple[int, str]:
    """Devuelve el código HTTP y el HTML. "consulta" es lo que va detrás de la "?".

    "preguntar" consulta el registro de un dominio. Sin él, no hay análisis a fondo.
    """
    p = {clave: valores[0] for clave, valores in parse_qs(consulta).items()}

    def estudiar(texto: str) -> Resultado:
        resultado = analizar(texto)
        a_fondo = preguntar and p.get("fondo") == "si"
        return antiguedad.mirar(resultado, preguntar) if a_fondo else resultado

    if ruta == "/":
        texto = p.get("dominio", "")
        if not texto:
            return 200, paginas.analizar()
        try:
            return 200, paginas.analizar(texto, estudiar(texto))
        except DominioInvalido as error:
            return 400, paginas.analizar(texto, error=str(error))

    if ruta == "/informe":
        texto = p.get("dominio", "")
        if not texto:
            return 200, paginas.pedir_informe()
        try:
            return 200, paginas.informe(estudiar(texto), datetime.now())
        except DominioInvalido as error:
            return 400, paginas.pedir_informe(texto, str(error))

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

    if ruta == "/colores":
        return 200, paginas.colores()

    if ruta == "/vistos":
        # El servidor local responde antes que esto, con el historial de verdad.
        return 200, pagina_vistos.solo_instalado()

    return 404, paginas.no_encontrada()
