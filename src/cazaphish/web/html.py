"""HTML seguro por defecto: todo dato se escapa, salvo que ya sea HTML nuestro.

Si alguien analiza "<script>...", el navegador debe mostrar ese texto, no ejecutarlo.
Escapar a mano en cada sitio es fácil de olvidar, así que aquí lo raro es no escapar.
"""

from collections.abc import Iterable
from html import escape


class Html(str):
    """Texto que ya es HTML de confianza. Solo debe crearse en este archivo."""


def _escapar(valor: object) -> Html:
    return valor if isinstance(valor, Html) else Html(escape(str(valor)))


def componer(plantilla: str, **datos: object) -> Html:
    """Rellena los huecos {así} de una plantilla nuestra, escapando cada dato."""
    return Html(plantilla.format(**{clave: _escapar(valor) for clave, valor in datos.items()}))


def unir(trozos: Iterable[object]) -> Html:
    return Html("".join(_escapar(trozo) for trozo in trozos))
