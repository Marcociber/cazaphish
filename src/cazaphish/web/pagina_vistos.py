"""La página «Recién vistos»: los sospechosos que ha guardado "cazaphish vigilar"."""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import urlencode

from cazaphish.detector import AVISO, VEREDICTOS, nivel_de
from cazaphish.dominio import desactivar
from cazaphish.web.html import Html, componer, unir
from cazaphish.web.paginas import _pagina

if TYPE_CHECKING:  # historial.py usa SQLite, que no existe en la versión pública.
    from cazaphish.historial import Visto

_RUTA = "/vistos"
_COMO_VIGILAR = """<h2>Cómo buscarlos</h2>
<p>Abre otra terminal y escribe <code>cazaphish vigilar</code>. Los sospechosos aparecerán aquí
al actualizar la página.</p>"""


def vistos(lista: list[Visto]) -> Html:
    if lista:
        cuerpo = componer(
            """<p>Primero, los más recientes. <strong>No visites estos dominios.</strong></p>
<ul class="vistos">{filas}</ul>
<p class="aviso">{aviso}</p>""",
            filas=unir(map(_fila, lista)),
            aviso=AVISO,
        )
    else:
        cuerpo = componer("<p>Todavía no hay ninguno.</p>" + _COMO_VIGILAR)
    return _con_portada(
        componer(
            '<section>{cuerpo}<p><a class="boton" href="{ruta}">Actualizar</a></p></section>',
            cuerpo=cuerpo,
            ruta=_RUTA,
        )
    )


def _fila(v: Visto) -> Html:
    nivel = nivel_de(v.nota)
    return componer(
        """<li><strong>{dominio}</strong><br>
<b class="{nivel}">{nota} de 100 · {veredicto}</b><br>
{marca}{motivo}. Visto el {fecha}.
<a href="/?{consulta}">Ver la explicación</a></li>""",
        dominio=desactivar(v.dominio),
        nivel=nivel,
        nota=v.nota,
        veredicto=VEREDICTOS[nivel],
        marca=f"{v.marca}: " if v.marca else "",
        motivo=v.motivo,
        fecha=v.fecha.astimezone().strftime("%d/%m/%Y a las %H:%M"),
        consulta=urlencode({"dominio": v.dominio}),
    )


def historial_ilegible() -> Html:
    return _con_portada(
        componer(
            '<section><p class="error" role="alert">No puedo leer el historial. Puedes '
            "borrarlo con <code>cazaphish vistos --borrar</code> y empezar de nuevo.</p></section>"
        )
    )


def solo_instalado() -> Html:
    """La versión pública se ejecuta en el navegador, que no puede leer los registros."""
    return _con_portada(
        componer(
            """<section>
<p>Esta parte necesita el programa instalado en tu ordenador.</p>
<p><a class="boton" href="https://github.com/Marcociber/cazaphish#instalación-en-3-pasos">Cómo
instalarlo</a></p>
</section>"""
        )
    )


def _con_portada(cuerpo: Html) -> Html:
    contenido = componer(
        """<section class="portada"><h1>Recién vistos</h1>
<p>Dominios sospechosos que acaban de aparecer en certificados de Internet.</p></section>{cuerpo}""",
        cuerpo=cuerpo,
    )
    return _pagina("Recién vistos", _RUTA, contenido)
