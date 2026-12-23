"""Las páginas. Cada función recibe datos y devuelve HTML: no sabe nada de la red."""

from datetime import datetime
from urllib.parse import urlencode

from cazaphish import juego
from cazaphish.detector import AVISO, VEREDICTOS, Motivo, Resultado
from cazaphish.dominio import Dominio
from cazaphish.web.html import Html, componer, unir

_SECCIONES = (
    ("/", "Analizar"),
    ("/vistos", "Recién vistos"),
    ("/jugar", "¿Real o phishing?"),
    ("/reto", "Engaña a Cazaphish"),
)


def _pagina(titulo: str, ruta: str, contenido: Html) -> Html:
    enlaces = unir(
        componer(
            '<a href="{href}"{actual}>{texto}</a>',
            href=href,
            texto=texto,
            actual=componer(' aria-current="page"') if href == ruta else "",
        )
        for href, texto in _SECCIONES
    )
    return componer(
        """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>{titulo} · Cazaphish</title>
<link rel="icon" href="/icono.svg" type="image/svg+xml">
<link rel="stylesheet" href="/estilos.css">
</head>
<body>
<header class="barra"><strong>Cazaphish</strong><nav>{enlaces}</nav></header>
<main>{contenido}</main>
</body>
</html>""",
        titulo=titulo,
        enlaces=enlaces,
        contenido=contenido,
    )


# --- Piezas que comparten varias páginas ---


def _anatomia(d: Dominio) -> Html:
    """El dominio con su dueño destacado, que es la lección más importante."""
    delante = ".".join(d.subdominios)
    return componer(
        """<div class="anatomia">
{delante}<p class="dueno"><span>{dueno}</span><small>quién es el dueño</small></p>
</div>{ascii}""",
        delante=componer(
            '<p class="delante"><span>{texto}.</span><small>texto libre</small></p>',
            texto=delante,
        )
        if delante
        else "",
        dueno=f"{d.principal}.{d.extension}",
        ascii=componer("<p>Por dentro se escribe <code>{a}</code></p>", a=d.ascii)
        if d.ascii != d.texto
        else "",
    )


def _nota(r: Resultado) -> Html:
    # Un SVG y no un style="width:..." porque la política de seguridad prohíbe estilos sueltos.
    return componer(
        """<div class="nota {nivel}">
<p><b>{nota}</b> de 100 · {veredicto}</p>
<svg viewBox="0 0 100 4" preserveAspectRatio="none" aria-hidden="true">
<rect class="fondo" width="100" height="4"/><rect class="valor" width="{nota}" height="4"/>
</svg>
</div>""",
        nivel=r.nivel,
        nota=r.nota,
        veredicto=VEREDICTOS[r.nivel],
    )


def _motivo(m: Motivo) -> Html:
    return componer(
        """<li><b class="puntos">+{puntos}</b><div>
<h3>{titulo}</h3>
<p>{detalle}</p>
<p><b>Qué es:</b> {que_es}</p>
<p><b>Por qué es sospechoso:</b> {por_que}</p>
<p><b>Cómo protegerte:</b> {como}</p>
</div></li>""",
        puntos=m.puntos,
        titulo=m.senal.titulo,
        detalle=m.detalle,
        que_es=m.senal.que_es,
        por_que=m.senal.por_que,
        como=m.senal.como_protegerse,
    )


def _explicacion(r: Resultado) -> Html:
    if r.aclaracion:
        return componer("<p>{a}</p>", a=r.aclaracion)
    if not r.motivos:
        return componer("<p>No se parece a ninguna marca de la lista ni tiene señales raras.</p>")
    oficial = ""
    if r.marca:
        oficial = componer(
            "<p>La web oficial de {marca} es <strong>{web}</strong>.</p>",
            marca=r.marca.nombre,
            web=r.marca.oficiales[0],
        )
    return componer(
        '{oficial}<ul class="motivos">{motivos}</ul>',
        oficial=oficial,
        motivos=unir(map(_motivo, r.motivos)),
    )


def _error(mensaje: str) -> Html:
    return componer('<p class="error" role="alert">{m}</p>', m=mensaje) if mensaje else Html()


# --- Analizar ---


def analizar(texto: str = "", resultado: Resultado | None = None, error: str = "") -> Html:
    contenido = componer(
        """<section class="portada">
<h1>¿Quién hay detrás de ese enlace?</h1>
<form action="/">
<label for="dominio">Pega un dominio o una dirección completa. No la visitaremos.</label>
<div class="campo">
<input id="dominio" name="dominio" value="{texto}" maxlength="2048" required
 autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="paypa1.example">
<button>Analizar</button>
</div>{error}
</form>
</section>{resultado}""",
        texto=texto,
        error=_error(error),
        resultado=_resultado(resultado) if resultado else _ejemplos(),
    )
    return _pagina("Analizar un dominio", "/", contenido)


def _ejemplos() -> Html:
    ejemplos = (
        "santander.acceso-clientes.example",
        "dgt-multa-pago.example",
        "netfliix.example",
        "www.correos.es",
    )
    return componer(
        "<section><h2>Prueba con uno de estos</h2><ul>{enlaces}</ul></section>",
        enlaces=unir(
            componer(
                '<li><a href="/?{consulta}">{e}</a></li>', consulta=urlencode({"dominio": e}), e=e
            )
            for e in ejemplos
        ),
    )


def _resultado(r: Resultado) -> Html:
    return componer(
        """<section>
{anatomia}
{nota}
{explicacion}
<p class="aviso">{aviso}</p>
<p><a class="boton" href="/informe?{consulta}">Crear un informe</a></p>
</section>""",
        anatomia=_anatomia(r.dominio),
        nota=_nota(r),
        explicacion=_explicacion(r),
        aviso=AVISO,
        consulta=urlencode({"dominio": r.dominio.texto}),
    )


# --- Informe ---


def informe(r: Resultado, fecha: datetime) -> Html:
    contenido = componer(
        """<article class="informe">
<p class="solo-pantalla aviso">Para guardarlo en PDF, pulsa Ctrl+P (Cmd+P en Mac)
y elige «Guardar como PDF».</p>
<h1>Informe de un dominio</h1>
<p>Generado con Cazaphish el {fecha}.</p>
{anatomia}
{nota}
<h2>Motivos</h2>
{explicacion}
<h2>Para completar a mano</h2>
<dl class="rellenar"><dt>Cómo te llegó (SMS, correo, anuncio)</dt><dd></dd>
<dt>Cuándo</dt><dd></dd><dt>Qué datos diste, si diste alguno</dt><dd></dd></dl>
<h2>Qué hacer ahora</h2>
<ul>
<li>Si has dado datos bancarios, llama ya a tu banco al número de tu tarjeta.</li>
<li>Si has escrito una contraseña, cámbiala en la web oficial.</li>
<li>Guarda el mensaje original y haz capturas.</li>
<li>En España, el 017 de INCIBE ayuda gratis con dudas de ciberseguridad, y puedes avisar del
fraude en incibe.es/ciudadania/ayuda/reporte-de-fraude.</li>
<li>Si has perdido dinero, denúncialo ante la Policía o la Guardia Civil.</li>
</ul>
<p class="aviso">{aviso} Este informe no es un peritaje.</p>
</article>""",
        fecha=fecha.strftime("%d/%m/%Y a las %H:%M"),
        anatomia=_anatomia(r.dominio),
        nota=_nota(r),
        explicacion=_explicacion(r),
        aviso=AVISO,
    )
    return _pagina(f"Informe de {r.dominio.texto}", "/informe", contenido)


# --- ¿Real o phishing? ---


def jugar(semilla: int, numero: int, aciertos: int, respuesta: str) -> Html:
    rondas = juego.partida(semilla)
    if numero >= len(rondas):
        return _final(min(aciertos, len(rondas)), len(rondas))

    ronda = rondas[numero]
    estado = {"semilla": semilla, "ronda": numero, "aciertos": aciertos}
    if respuesta in ("oficial", "sospechoso"):
        acierta = (respuesta == "oficial") == ronda.oficial
        estado |= {"ronda": numero + 1, "aciertos": aciertos + acierta}
        abajo = componer(
            """<div class="respuesta" role="status">
<h2>{titular}</h2>
<p>{leccion}</p>
{anatomia}
<p><a class="boton" href="/jugar?{siguiente}">{texto}</a></p>
</div>""",
            titular=("Bien visto" if acierta else "No era eso")
            + (": es la web oficial." if ronda.oficial else ": es sospechoso."),
            leccion=ronda.leccion,
            anatomia=_anatomia(ronda.analizar().dominio),
            siguiente=urlencode(estado),
            texto="Siguiente" if numero + 1 < len(rondas) else "Ver el resultado",
        )
    else:
        abajo = componer(
            """<p class="opciones">
<a class="boton" href="/jugar?{oficial}">Es la web oficial</a>
<a class="boton" href="/jugar?{sospechoso}">Es sospechoso</a>
</p>""",
            oficial=urlencode(estado | {"respuesta": "oficial"}),
            sospechoso=urlencode(estado | {"respuesta": "sospechoso"}),
        )

    marca = next(m for m in juego.MARCAS_FICTICIAS if m.nombre == ronda.marca)
    contenido = componer(
        """<section class="portada">
<p>Enlace {numero} de {total} · {aciertos} aciertos</p>
<h1>¿Real o phishing?</h1>
<p>{situacion} La web oficial de {marca} es <strong>{oficial}</strong>.</p>
<p class="enlace">{dominio}</p>
</section>
<section>{abajo}</section>""",
        numero=numero + 1,
        total=len(rondas),
        aciertos=estado["aciertos"],
        situacion=ronda.situacion,
        marca=marca.nombre,
        oficial=marca.oficiales[0],
        dominio=ronda.dominio,
        abajo=abajo,
    )
    return _pagina("¿Real o phishing?", "/jugar", contenido)


def _final(aciertos: int, total: int) -> Html:
    if aciertos == total:
        comentario = "No se te ha escapado ninguno."
    elif aciertos >= total / 2:
        comentario = "Buen ojo. Recuerda: busca al dueño justo antes de la extensión."
    else:
        comentario = "Para eso está el juego. Lee cada dominio de derecha a izquierda y repite."
    contenido = componer(
        """<section class="portada"><h1>{aciertos} de {total}</h1><p>{comentario}</p></section>
<section><p class="opciones"><a class="boton" href="/jugar">Jugar otra vez</a>
<a class="boton" href="/reto">Ahora, engáñame tú</a></p></section>""",
        aciertos=aciertos,
        total=total,
        comentario=comentario,
    )
    return _pagina("Resultado", "/jugar", contenido)


# --- Engaña a Cazaphish ---


def reto(texto: str = "", resultado: Resultado | None = None, error: str = "") -> Html:
    marcas = unir(
        componer("<li>{nombre}: <strong>{web}</strong></li>", nombre=m.nombre, web=m.oficiales[0])
        for m in juego.MARCAS_FICTICIAS
    )
    contenido = componer(
        """<section class="portada">
<h1>Engaña a Cazaphish</h1>
<p>Inventa un dominio que imite a una de estas marcas ficticias sin que te pille:</p>
<ul>{marcas}</ul>
<form action="/reto">
<label for="nombre">Tu dominio falso. La parte .example la ponemos nosotros.</label>
<div class="campo">
<input id="nombre" name="nombre" value="{texto}" maxlength="240" required
 autocomplete="off" autocapitalize="off" spellcheck="false">
<span>.example</span>
<button>Intentarlo</button>
</div>{error}
</form>
</section>{resultado}""",
        marcas=marcas,
        texto=texto.strip().removesuffix(".example"),
        error=_error(error),
        resultado=_resultado_del_reto(resultado) if resultado else "",
    )
    return _pagina("Engaña a Cazaphish", "/reto", contenido)


def _resultado_del_reto(r: Resultado) -> Html:
    if r.marca and not r.motivos:
        titular, texto = "Ese es el dominio oficial", "Así no vale: tienes que imitarlo."
        detalle = _anatomia(r.dominio)
    elif r.marca:
        titular = "Pillado" if r.nivel == "alto" else "Sospecho de ti"
        texto = "Esto es lo que te ha delatado:"
        detalle = componer("{nota}{lista}", nota=_nota(r), lista=_explicacion(r))
    else:
        titular = "No he visto ninguna imitación"
        texto = (
            "¿Alguien lo confundiría con la marca? Si crees que sí, has encontrado un punto "
            "ciego de Cazaphish. Si no se parece, no cuenta. Esto es lo que he buscado:"
        )
        detalle = componer(
            "<ul>{lista}</ul>",
            lista=unir(
                componer("<li><strong>{t}.</strong> {q}</li>", t=s.titulo, q=s.que_es)
                for s in juego.senales_no_encontradas(r)
            ),
        )
    return componer(
        '<section role="status"><h2>{titular}</h2><p>{texto}</p>{detalle}</section>',
        titular=titular,
        texto=texto,
        detalle=detalle,
    )


# --- Errores ---


def no_encontrada() -> Html:
    contenido = componer(
        '<section class="portada"><h1>Esta página no existe</h1>'
        '<p><a class="boton" href="/">Volver a analizar</a></p></section>'
    )
    return _pagina("No encontrada", "", contenido)
