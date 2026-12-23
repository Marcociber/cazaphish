"""Las páginas. Cada función recibe datos y devuelve HTML: no sabe nada de la red."""

import unicodedata
from datetime import datetime
from urllib.parse import urlencode

from cazaphish import a_fondo, detector, juego
from cazaphish.detector import AVISO, VEREDICTOS, Motivo, Resultado
from cazaphish.dominio import Dominio
from cazaphish.parecidos import tramo_distinto
from cazaphish.web.html import Html, componer, unir

# Dirección, nombre en el menú y trazo del icono.
_SECCIONES = (
    ("/", "Inicio", "M4 13 14 4l10 9M7 11v12h14V11"),
    ("/vistos", "Vistos", "M14 4a10 10 0 1 1 0 20 10 10 0 0 1 0-20zM14 9v5l4 3"),
    ("/jugar", "Jugar", "M8 3h12v22H8zM11 13l2 2 4-5M13 21h2"),
    ("/reto", "Reto", "M3 14c4-8 13-9 18-2l4-4v12l-4-4c-5 7-14 6-18-2zM9 13v.1"),
    ("/colores", "Colores", "M14 3c5 7 8 10 8 14a8 8 0 0 1-16 0c0-4 3-7 8-14zM14 21a4 4 0 0 0 4-4"),
)


def _pagina(
    seccion: str, titular: str, texto: str, pieza: Html, resto: Html = Html(), nota: int = 0
) -> Html:
    """La estructura de todas las páginas.

    "pieza" va sobre el mar y "resto" debajo. "nota" es cuánto se hunde la boya.
    """
    enlaces = unir(
        componer(
            """<a href="{href}"{actual}><svg viewBox="0 0 28 28" aria-hidden="true">
<path d="{icono}"/></svg>{nombre}</a>""",
            href=href,
            nombre=nombre,
            icono=icono,
            actual=componer(' aria-current="page"') if href == seccion else "",
        )
        for href, nombre, icono in _SECCIONES
    )
    return componer(
        """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>{titular} · Cazaphish</title>
<link rel="icon" href="/icono.svg" type="image/svg+xml">
<link rel="stylesheet" href="/estilos.css">
<script src="/panel.js"></script>
</head>
<body>
<div class="lado"><p class="marca"><svg viewBox="0 0 46 52" aria-hidden="true">
<path d="M23 1l19 7v17c0 13-8 21-19 26C12 46 4 38 4 25V8zM23 10v8"/>
<path class="boya" d="M14 28a9 10 0 0 1 18 0z"/>
<path class="blanco" d="M14 28h18c0 6-5 9-9 11-4-2-9-5-9-11z"/></svg>Cazaphish</p>
<nav aria-label="Secciones">{enlaces}</nav></div>
<main>
<div class="mar"><canvas id="mar" data-nota="{nota}" aria-hidden="true"></canvas>
<header role="status"><h1>{titular}</h1><p>{texto}</p></header>
<div id="agua"></div>
<div class="pieza">{pieza}</div></div>
<div class="resto" id="resto">{resto}</div>
</main>
</body>
</html>""",
        titular=titular,
        texto=texto,
        enlaces=enlaces,
        nota=nota,
        pieza=pieza,
        resto=resto,
    )


# --- Piezas que comparten varias páginas ---


def _anatomia(d: Dominio) -> Html:
    """El dominio partido en trozos que se pueden tocar. Lo importante es saber quién manda.

    Son botones de opción normales: la hoja de estilos enseña la explicación del elegido.
    """
    trozos = [
        ("dueno", d.principal, "El dueño", "Alguien ha registrado este nombre junto con la "
         "extensión, y manda sobre todo lo que va delante."),
        ("extension", f".{d.extension}", "La extensión", "El dueño se lee justo antes de aquí. "
         "Por eso conviene leer de derecha a izquierda."),
    ]  # fmt: skip
    if d.subdominios:
        libre = ".".join(d.subdominios) + "."
        trozos.insert(0, ("libre", libre, "Texto libre", "Lo de delante lo escribe el dueño "
                          "como quiera. Puede poner el nombre de cualquier marca."))  # fmt: skip
    return componer(
        """<fieldset class="anatomia"><legend>Toca cada parte del dominio</legend>
{botones}{textos}</fieldset>{ascii}""",
        botones=unir(
            componer(
                """<input type="radio" name="parte" id="parte-{id}"{marcado}>
<label for="parte-{id}">{texto}</label>""",
                id=id_,
                texto=texto,
                marcado=componer(" checked") if id_ == "dueno" else "",
            )
            for id_, texto, _, _ in trozos
        ),
        textos=unir(
            componer(
                '<p class="de-{id}"><strong>{nombre}.</strong> {que}</p>',
                id=id_,
                nombre=nombre,
                que=que,
            )
            for id_, _, nombre, que in trozos
        ),
        ascii=componer("<p>Por dentro se escribe <code>{a}</code></p>", a=d.ascii)
        if d.ascii != d.texto
        else "",
    )


def _letra_a_letra(r: Resultado) -> Html:
    """Pone el enlace encima de la marca y señala las letras que cambian."""
    if not r.parecido:
        return Html()
    falso, bueno = r.parecido
    inicio, fin = tramo_distinto(falso, bueno)
    ancho = max(len(falso), len(bueno))

    def fila(nombre: str, texto: str, clase: str) -> Html:
        corte = len(texto) - fin
        letras = [*texto[:corte], *" " * (ancho - len(texto)), *texto[corte:]]
        return componer(
            '<p><span class="quien">{nombre}</span>{letras}</p>',
            nombre=nombre,
            letras=unir(
                componer(
                    '<b class="{clase}">{letra}</b>',
                    clase=clase if inicio <= n < ancho - fin else "",
                    letra=letra,
                )
                for n, letra in enumerate(letras)
            ),
        )

    rara = falso[inicio : len(falso) - fin]
    nota = "Lo marcado es lo que cambia respecto a la marca."
    if len(rara) == 1 and (que_es := _que_letra_es(rara)):
        nota = f"La «{rara}» del enlace es {que_es}."
    return componer(
        '<h2>Letra a letra</h2><div class="letras">{falso}{bueno}</div><p>{nota}</p>',
        falso=fila("Enlace", falso, "cambia"),
        bueno=fila("Marca", bueno, "original"),
        nota=nota,
    )


def _que_letra_es(letra: str) -> str:
    if letra.isdigit():
        return "un número"
    alfabeto = unicodedata.name(letra, "?").split()[0]
    return {"CYRILLIC": "una letra cirílica", "GREEK": "una letra griega"}.get(alfabeto, "")


def _nota(r: Resultado) -> Html:
    # Un SVG y no un style="left:..." porque la política de seguridad prohíbe estilos sueltos.
    return componer(
        """<div class="nota {nivel}"><p><b>{nota}</b> de 100 · {veredicto}</p>
<svg viewBox="0 0 100 6" preserveAspectRatio="none" aria-hidden="true">
<path class="bajo" d="M0 2h29v4H0z"/><path class="medio" d="M30 2h29v4H30z"/>
<path class="alto" d="M60 2h40v4H60z"/><rect x="{nota}" width="1" height="6"/></svg></div>""",
        nivel=r.nivel,
        nota=r.nota,
        veredicto=VEREDICTOS[r.nivel],
    )


def _oficial(r: Resultado) -> Html:
    if not (r.marca and r.motivos):
        return Html()
    return componer(
        "<p>La web oficial de {marca} es <code>{web}</code></p>",
        marca=r.marca.nombre,
        web=r.marca.oficiales[0],
    )


def _motivo(m: Motivo, nivel: str, abierto: bool) -> Html:
    return componer(
        """<details{abierto} data-foco="{foco}"><summary><b class="puntos {nivel}">+{puntos}</b>
<span><strong>{titulo}</strong><br>{detalle}</span></summary>
<p><b>Qué es:</b> {que_es}</p>
<p><b>Por qué es sospechoso:</b> {por_que}</p>
<p><b>Cómo protegerte:</b> {como}</p></details>""",
        abierto=componer(" open") if abierto else "",
        nivel=nivel,
        foco=" ".join(m.foco),
        puntos=m.puntos,
        titulo=m.senal.titulo,
        detalle=m.detalle,
        que_es=m.senal.que_es,
        por_que=m.senal.por_que,
        como=m.senal.como_protegerse,
    )


def _explicacion(r: Resultado, todo_abierto: bool = False) -> Html:
    if r.aclaracion:
        return componer("<p>{a}</p>", a=r.aclaracion)
    if not r.motivos:
        return componer("<p>No se parece a ninguna marca de la lista ni tiene señales raras.</p>")
    return componer(
        '<div class="motivos">{motivos}</div>',
        motivos=unir(
            _motivo(m, r.nivel, todo_abierto or n == 0) for n, m in enumerate(r.motivos)
        ),
    )


def _formulario(
    ruta: str, campo: str, texto: str, etiqueta: str, boton: str, error: str, ejemplos: Html
) -> Html:
    # Los de "data-vivo" se consultan mientras escribes (ver panel.js).
    es_reto = ruta == "/reto"
    return componer(
        """<form class="tarjeta" action="{ruta}"{vivo}>
<label for="{campo}">{etiqueta}</label>
<div class="campo"><input id="{campo}" name="{campo}" value="{texto}" maxlength="2048" required
 autocomplete="off" autocapitalize="off" spellcheck="false">{final}<button>{boton}</button></div>
<div id="fallo">{error}</div>{ejemplos}</form>""",
        ruta=ruta,
        campo=campo,
        texto=texto,
        etiqueta=etiqueta,
        boton=boton,
        vivo=componer(" data-vivo") if es_reto else "",
        final=componer("<code>.example</code>") if es_reto else "",
        error=componer('<p class="error" role="alert">{e}</p>', e=error) if error else "",
        ejemplos=ejemplos,
    )


def _ejemplos(ruta: str, campo: str, notas: dict[str, int]) -> Html:
    """Enlaces de prueba. Con "data-nota", la boya se hunde al pasar el ratón por encima."""
    return componer(
        '<p class="pruebas">Prueba con {enlaces}</p>',
        enlaces=unir(
            componer(
                '<a href="{ruta}?{consulta}" data-nota="{nota}">{texto}</a> ',
                ruta=ruta,
                consulta=urlencode({campo: texto}),
                nota=nota,
                texto=texto,
            )
            for texto, nota in notas.items()
        ),
    )


# --- Inicio y analizar ---

# Identificador, dirección, nombre, descripción y el icono en cuatro capas: color de los
# botones, claro, color de la boya y trazo. Las dos últimas empiezan ocultas.
_ACCESOS = (
    ("jugar", "/jugar", "¿Real o phishing?", "Seis enlaces. ¿Picas o no?",
     "M18 4h28a6 6 0 0 1 6 6v44a6 6 0 0 1-6 6H18a6 6 0 0 1-6-6V10a6 6 0 0 1 6-6z",
     "M17 11h30v39H17z", "M22 17h20v13H31l-6 6v-6h-3z", "M22 42h20M29 55h6"),
    ("reto", "/reto", "Engaña a Cazaphish", "Inventa un dominio que cuele",
     "M9 12h46a6 6 0 0 1 6 6v18a6 6 0 0 1-6 6H9a6 6 0 0 1-6-6V18a6 6 0 0 1 6-6z",
     "M9 18h46v18H9z", "M47 27a5 5 0 1 1 0 .1z", "M16 27h14M42 32v15a8 8 0 0 1-16 0l5 4"),
    ("vistos", "/vistos", "Recién vistos", "Dominios que acaban de aparecer",
     "M20 4h34v44H20z", "M10 12h34v44H10z", "M37 39a9 9 0 1 1 0 .1zM40 46h12v15l-6-4-6 4z",
     "M17 22h20M17 30h14M17 38h10"),
    ("colores", "/colores", "Colores", "Compón los tuyos",
     "M12 6h40a6 6 0 0 1 6 6v40a6 6 0 0 1-6 6H12a6 6 0 0 1-6-6V12a6 6 0 0 1 6-6z",
     "M12 12h40v40H12z", "M22 22a5 5 0 1 1 0 .1zM36 32a5 5 0 1 1 0 .1zM26 43a5 5 0 1 1 0 .1z",
     "M17 22h2M32 22h15M17 32h14M44 32h3M17 43h4M36 43h11"),
    ("informe", "/informe", "Informe", "Para guardar o denunciar",
     "M10 8h44v52H10z", "M16 16h32v38H16z", "M23 4h18v10H23z", "M22 26h20M22 34h20M22 42h12"),
    ("leer", "/?dominio=www.correos.es", "Leer un dominio", "Quién manda en una dirección",
     "M26 4a22 22 0 1 1 0 44 22 22 0 0 1 0-44z", "M26 11a15 15 0 1 1 0 30 15 15 0 0 1 0-30z",
     "M40 45l5-5 16 15-6 6z", "M18 27h4M27 27h8"),
)  # fmt: skip
_OCULTOS = ("informe", "leer")
_EJEMPLOS = ("santander.acceso-clientes.example", "netfliix.example", "www.correos.es")


def analizar(texto: str = "", resultado: Resultado | None = None, error: str = "") -> Html:
    formulario = _formulario(
        "/",
        "dominio",
        texto,
        "Dominio o dirección completa",
        "Analizar",
        error,
        _ejemplos("/", "dominio", {e: detector.analizar(e).nota for e in _EJEMPLOS}),
    )
    if resultado:
        return _pagina(
            "/",
            _titular(resultado),
            resultado.dominio.texto,
            formulario,
            _resultado(resultado),
            resultado.nota,
        )
    return _pagina(
        "/",
        "¿Quién hay detrás de ese enlace?",
        "Pega un dominio. Cuanto más sospechoso sea, más se hunde la boya. No lo visitaremos.",
        formulario,
        _accesos(),
    )


def _titular(r: Resultado) -> str:
    # No decimos "esto es falso": a nuestra lista puede faltarle un dominio oficial.
    if r.aclaracion:
        return f"Sí, es de {r.marca.nombre}" if r.marca else "Es un dominio conocido"
    if r.marca and r.nivel == "alto":
        return f"Ojo: parece imitar a {r.marca.nombre}"
    if r.marca:
        return f"Se parece a {r.marca.nombre}, pero no está en su lista"
    if r.motivos:
        return "No imita a ninguna marca, pero tiene algo raro"
    return "No se parece a ninguna marca"


def _accesos() -> Html:
    tarjetas = unir(
        componer(
            """<a class="tarjeta viva" href="{href}" data-acceso="{id}"{oculto}>
<svg viewBox="0 0 64 64" aria-hidden="true"><path fill="url(#t-accion)" d="{a}"/>
<path fill="url(#t-linea)" d="{b}"/><path fill="url(#t-boya)" d="{c}"/><path class="trazo" d="{d}"/>
</svg><span><strong>{nombre}</strong><br>{que}</span></a>""",
            id=id_,
            href=href,
            oculto=componer(" hidden") if id_ in _OCULTOS else "",
            nombre=nombre,
            que=que,
            **dict(zip("abcd", capas, strict=True)),
        )
        for id_, href, nombre, que, *capas in _ACCESOS
    )
    # Elegir accesos necesita JavaScript, así que es panel.js quien quita el "hidden".
    return componer(
        """<svg class="tintes" aria-hidden="true">
<linearGradient id="t-accion" y2="1"><stop/><stop offset="1"/></linearGradient>
<linearGradient id="t-linea" y2="1"><stop/><stop offset="1"/></linearGradient>
<linearGradient id="t-boya" y2="1"><stop/><stop offset="1"/></linearGradient></svg>
<div class="accesos">{tarjetas}<details id="elegir" hidden>
<summary>Elige tus accesos</summary>{opciones}</details></div>""",
        tarjetas=tarjetas,
        opciones=unir(
            componer(
                '<label><input type="checkbox" value="{id}">{nombre}</label>',
                id=acceso[0],
                nombre=acceso[2],
            )
            for acceso in _ACCESOS
        ),
    )


def _a_fondo(r: Resultado) -> Html:
    """Lo que se ha averiguado o, si no se ha preguntado, el botón para hacerlo."""
    if r.hallazgos:
        return unir(componer("<p><strong>{a}.</strong> {b}</p>", a=a, b=b) for a, b in r.hallazgos)
    if a_fondo.por_que_no(r):
        return Html()
    return componer(
        """<p><a class="boton" href="/?{consulta}">Mirar más a fondo</a></p>
<p class="aviso">Pregunta por internet al registro de .{extension} cuándo se creó este dominio,
y a Cloudflare si tiene correo. Verán qué dominio consultas y tu dirección IP. La página
sospechosa no se visita.</p>""",
        consulta=urlencode({"dominio": r.dominio.texto, "fondo": "si"}),
        extension=r.dominio.extension,
    )


def _resultado(r: Resultado) -> Html:
    return componer(
        """<div class="dos"><section class="tarjeta">{anatomia}{letras}</section>
<section class="tarjeta resumen">{nota}{oficial}{a_fondo}<p class="aviso">{aviso}</p>
<p><a class="boton" href="/informe?{consulta}">Crear un informe</a></p></section></div>
<section class="tarjeta">{explicacion}</section>""",
        anatomia=_anatomia(r.dominio),
        letras=_letra_a_letra(r),
        nota=_nota(r),
        oficial=_oficial(r),
        a_fondo=_a_fondo(r),
        aviso=AVISO,
        # El informe tiene que dar la misma nota que esta página.
        consulta=urlencode({"dominio": r.dominio.texto} | ({"fondo": "si"} if r.hallazgos else {})),
        explicacion=_explicacion(r),
    )


# --- Informe ---


def pedir_informe(texto: str = "", error: str = "") -> Html:
    return _pagina(
        "/informe",
        "Informe",
        "Para guardarlo o adjuntarlo a una denuncia.",
        _formulario(
            "/informe",
            "dominio",
            texto,
            "¿De qué dominio quieres el informe?",
            "Crear el informe",
            error,
            Html(),
        ),
    )


def informe(r: Resultado, fecha: datetime) -> Html:
    contenido = componer(
        """<article class="tarjeta informe">
<p class="solo-pantalla aviso">Para guardarlo en PDF, pulsa Ctrl+P (Cmd+P en Mac)
y elige «Guardar como PDF».</p>
<h2><code>{dominio}</code></h2>
<p>El dueño es <strong>{dueno}</strong>.{ascii}</p>
{nota}{oficial}{hallazgos}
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
        dominio=r.dominio.texto,
        dueno=f"{r.dominio.principal}.{r.dominio.extension}",
        ascii=componer(" Por dentro se escribe <code>{a}</code>.", a=r.dominio.ascii)
        if r.dominio.ascii != r.dominio.texto
        else "",
        nota=_nota(r),
        oficial=_oficial(r),
        hallazgos=_a_fondo(r) if r.hallazgos else "",
        explicacion=_explicacion(r, todo_abierto=True),
        aviso=AVISO,
    )
    return _pagina(
        "/informe",
        "Informe de un dominio",
        f"Generado con Cazaphish el {fecha:%d/%m/%Y a las %H:%M}.",
        contenido,
        nota=r.nota,
    )


# --- ¿Real o phishing? ---


def jugar(semilla: int, numero: int, aciertos: int, respuesta: str) -> Html:
    rondas = juego.partida(semilla)
    if numero >= len(rondas):
        return _final(min(aciertos, len(rondas)), len(rondas))

    ronda = rondas[numero]
    estado = {"semilla": semilla, "ronda": numero, "aciertos": aciertos}
    titular, texto, nota = "¿Real o phishing?", "Lee el enlace y decide.", 0
    if respuesta in ("oficial", "sospechoso"):
        acierta = (respuesta == "oficial") == ronda.oficial
        estado |= {"ronda": numero + 1, "aciertos": aciertos + acierta}
        titular, nota = ("Bien visto", 0) if acierta else ("Has picado", 90)
        texto = "Era la web oficial." if ronda.oficial else "Era sospechoso."
        abajo = componer(
            """<p class="leccion">{leccion}</p>
<p><a class="boton" href="/jugar?{siguiente}">{texto}</a></p>
{anatomia}""",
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
        """<section class="tarjeta">
<p class="aviso">Enlace {numero} de {total} · {aciertos} aciertos</p>
<progress max="{total}" value="{hechas}" aria-label="Enlaces respondidos"></progress>
<p>{situacion} La web oficial de {marca} es <code>{oficial}</code></p>
<p class="enlace"><code>{dominio}</code></p>
{abajo}</section>""",
        numero=numero + 1,
        total=len(rondas),
        hechas=estado["ronda"],
        aciertos=estado["aciertos"],
        situacion=ronda.situacion,
        marca=marca.nombre,
        oficial=marca.oficiales[0],
        dominio=ronda.dominio,
        abajo=abajo,
    )
    return _pagina("/jugar", titular, texto, contenido, nota=nota)


def _final(aciertos: int, total: int) -> Html:
    if aciertos == total:
        comentario = "No se te ha escapado ninguno."
    elif aciertos >= total / 2:
        comentario = "Buen ojo. Recuerda: busca al dueño justo antes de la extensión."
    else:
        comentario = "Para eso está el juego. Lee cada dominio de derecha a izquierda y repite."
    contenido = componer(
        """<section class="tarjeta"><p class="opciones">
<a class="boton" href="/jugar">Jugar otra vez</a>
<a class="boton" href="/reto">Ahora, engáñame tú</a></p></section>"""
    )
    return _pagina("/jugar", f"{aciertos} de {total}", comentario, contenido)


# --- Engaña a Cazaphish ---


_EJEMPLOS_DEL_RETO = ("1uzbrava", "luzbrava-ayuda", "nublado-banca")


def reto(texto: str = "", resultado: Resultado | None = None, error: str = "") -> Html:
    nombres = [m.nombre for m in juego.MARCAS_FICTICIAS]
    return _pagina(
        "/reto",
        _titular_del_reto(resultado) if resultado else "Engaña a Cazaphish",
        f"Inventa un dominio que imite a {', '.join(nombres[:-1])} o {nombres[-1]}, "
        "tres marcas ficticias.",
        _formulario(
            "/reto",
            "nombre",
            texto.strip().removesuffix(".example"),
            "Tu dominio falso",
            "Intentarlo",
            error,
            _ejemplos(
                "/reto",
                "nombre",
                {e: juego.intentar_enganar(e).nota for e in _EJEMPLOS_DEL_RETO},
            ),
        ),
        _resultado_del_reto(resultado) if resultado else Html(),
        resultado.nota if resultado else 0,
    )


def _titular_del_reto(r: Resultado) -> str:
    if r.marca and not r.motivos:
        return "Ese es el oficial, así no vale"
    if r.marca:
        return "Pillado" if r.nivel == "alto" else "Sospecho de ti"
    return "De momento no pico"


def _resultado_del_reto(r: Resultado) -> Html:
    if r.marca:
        detalle = _explicacion(r)
        resumen = componer("{nota}{oficial}", nota=_nota(r), oficial=_oficial(r))
    else:
        resumen = componer(
            """<h2>¿Es un punto ciego?</h2>
<p>Si alguien lo confundiría con la marca, has encontrado un punto ciego de Cazaphish.
Si no se parece, no cuenta.</p>"""
        )
        detalle = componer(
            "<h2>Esto es lo que he buscado</h2><ul>{lista}</ul>",
            lista=unir(
                componer("<li><strong>{t}.</strong> {q}</li>", t=s.titulo, q=s.que_es)
                for s in juego.senales_no_encontradas(r)
            ),
        )
    return componer(
        """<div class="dos"><section class="tarjeta">{anatomia}{letras}</section>
<section class="tarjeta resumen">{resumen}</section></div>
<section class="tarjeta">{detalle}</section>""",
        anatomia=_anatomia(r.dominio),
        letras=_letra_a_letra(r),
        resumen=resumen,
        detalle=detalle,
    )


# --- Colores ---


# Barra lateral, botones, fondo, mar y boya.
_TINTAS = ("lado", "accion", "cielo", "mar", "boya")
_MEZCLAS = {
    "Marea": ("#0d1f33", "#1259e0", "#f4f7fb", "#0b4a8c", "#f4502f"),
    "Puerto": ("#2b1220", "#b3173a", "#faf5f6", "#173f63", "#f5a800"),
    "Faro": ("#17181a", "#f2c200", "#f6f6f4", "#1d4a5f", "#e0301e"),
    "Noche": ("#070d16", "#5fa5fa", "#131d2a", "#0c3a6b", "#ff6545"),
}


def colores() -> Html:
    mezclas = unir(
        componer(
            """<button type="button" class="viva" data-mezcla="{todas}">
<svg viewBox="0 0 160 84" aria-hidden="true"><path fill="{cielo}" d="M0 0h160v84H0z"/>
<path fill="{mar}" d="M34 40c30-8 40 8 66 0s40 6 60 0v44H34z"/>
<path fill="{lado}" d="M0 0h34v84H0z"/><path fill="{accion}" d="M46 56h50v16H46z"/>
<circle fill="{boya}" cx="130" cy="42" r="12"/></svg>{nombre}</button>""",
            nombre=nombre,
            todas=" ".join(tintas),
            **dict(zip(_TINTAS, tintas, strict=True)),
        )
        for nombre, tintas in _MEZCLAS.items()
    )
    campos = unir(
        componer(
            '<label><input type="color" data-tinta="{id}">{nombre}</label>',
            id=id_,
            nombre=nombre,
        )
        for id_, nombre in zip(
            _TINTAS, ("Barra lateral", "Botones", "Fondo", "Mar", "Boya"), strict=True
        )
    )
    contenido = componer(
        """<section class="tarjeta">
<noscript><p>Para componer los colores hace falta JavaScript.</p></noscript>
<h2>Parte de una mezcla</h2><div class="mezclas">{mezclas}</div>
<h2>O compón la tuya</h2><div class="tintas">{campos}</div>
<p class="aviso">Si con un color no se leyera el texto, se aclara u oscurece lo justo.</p>
<p><button type="button" data-mezcla="">Volver a los originales</button></p></section>""",
        mezclas=mezclas,
        campos=campos,
    )
    return _pagina(
        "/colores", "Ponlo a tu gusto", "Se guarda en este navegador, solo para ti.", contenido
    )


# --- Errores ---


def no_encontrada() -> Html:
    return _pagina(
        "",
        "Esta página no existe",
        "Puede que el enlace esté mal escrito.",
        componer('<p><a class="boton" href="/">Volver al inicio</a></p>'),
    )
