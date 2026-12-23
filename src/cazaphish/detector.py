"""Paso 3: el detector. Recibe un dominio y devuelve una nota de 0 a 100 con motivos."""

from dataclasses import dataclass, replace

from cazaphish.dominio import ALOJAMIENTOS, Dominio, cargar_json, leer_dominio
from cazaphish.parecidos import distancia, esqueleto, mezcla_alfabetos, partes_al_azar
from cazaphish.senales import CONTEXTO, IMITACION, MAXIMO_SIN_MARCA, Senal


@dataclass(frozen=True)
class Marca:
    nombre: str
    nombres_clave: tuple[str, ...]
    oficiales: tuple[str, ...]
    ajenos_legitimos: tuple[str, ...] = ()


@dataclass(frozen=True)
class Motivo:
    codigo: str
    puntos: int
    detalle: str
    foco: tuple[str, ...] = ()  # Las partes del dominio que lo provocan.

    @property
    def senal(self) -> Senal:
        return (IMITACION | CONTEXTO)[self.codigo]


@dataclass(frozen=True)
class Resultado:
    dominio: Dominio
    nota: int
    nivel: str
    marca: Marca | None = None
    motivos: tuple[Motivo, ...] = ()
    aclaracion: str = ""
    # El trozo del dominio y la marca que imita, si se pueden comparar letra a letra.
    parecido: tuple[str, str] | None = None
    # Título y texto de lo averiguado en el análisis a fondo.
    hallazgos: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class _Coincidencia:
    codigo: str
    marca: Marca
    clave: str
    trozo: str
    etiqueta: str


def crear_marcas(datos: list[dict]) -> tuple[Marca, ...]:
    return tuple(
        Marca(
            m["nombre"],
            tuple(m["nombres_clave"]),
            tuple(m["oficiales"]),
            tuple(m.get("ajenos_legitimos", ())),
        )
        for m in datos
    )


MARCAS = crear_marcas(cargar_json("marcas.json"))
_LISTAS = cargar_json("listas.json")
_GANCHOS = frozenset(_LISTAS["palabras_gancho"])
_EXTENSIONES_ABUSADAS = frozenset(_LISTAS["extensiones_abusadas"]["lista"])
_PALABRAS_NORMALES = frozenset(_LISTAS["palabras_normales"])

# Las claves cortas (dhl, bbva, apple) aparecen por casualidad en muchas palabras:
# "pineapple" contiene "apple". Con ellas somos más estrictos.
_LARGO_SEGURO = 6


VEREDICTOS = {
    "alto": "Muy sospechoso",
    "medio": "Sospechoso",
    "bajo": "Sin señales claras",
}
AVISO = (
    "Esto es una pista, no una prueba. Un dominio legítimo puede dar una nota alta y uno "
    "peligroso puede dar 0. Cazaphish no visita las páginas."
)


def nivel_de(nota: int) -> str:
    if nota >= 60:
        return "alto"
    return "medio" if nota >= 30 else "bajo"


def analizar(texto: str, marcas: tuple[Marca, ...] = MARCAS) -> Resultado:
    """Analiza un dominio o una URL. Lanza DominioInvalido si no se puede leer.

    Los juegos pasan su propia lista de marcas ficticias en "marcas".
    """
    dominio = leer_dominio(texto)

    if aclaracion := _es_conocido(dominio, marcas):
        marca, mensaje = aclaracion
        return Resultado(dominio, 0, "bajo", marca, aclaracion=mensaje)

    coincidencia = _buscar_imitacion(dominio, marcas)
    motivos = _senales_de_contexto(dominio, coincidencia)
    if coincidencia:
        motivos.insert(0, _explicar(coincidencia, dominio))

    nota = min(sum(m.puntos for m in motivos), 100 if coincidencia else MAXIMO_SIN_MARCA)
    marca = coincidencia.marca if coincidencia else None
    return Resultado(
        dominio, nota, nivel_de(nota), marca, tuple(motivos), parecido=_parecido(coincidencia)
    )


# Los errores que puede dar una respuesta de Internet dañada o con otro formato.
ILEGIBLE = (
    ValueError, KeyError, TypeError, AttributeError, IndexError, RecursionError, StopIteration
)  # fmt: skip


def sumar(r: Resultado, motivo: Motivo) -> Resultado:
    """Añade un motivo del análisis a fondo y recalcula la nota con los mismos topes."""
    nota = min(r.nota + motivo.puntos, 100 if r.marca else MAXIMO_SIN_MARCA)
    return replace(r, nota=nota, nivel=nivel_de(nota), motivos=(*r.motivos, motivo))


def anotar(r: Resultado, titulo: str, texto: str) -> Resultado:
    return replace(r, hallazgos=(*r.hallazgos, (titulo, texto)))


def _pertenece(dominio: str, base: str) -> bool:
    # El punto es imprescindible: "falsopaypal.com" termina en "paypal.com" y no es suyo.
    return dominio == base or dominio.endswith("." + base)


def _es_conocido(dominio: Dominio, marcas: tuple[Marca, ...]) -> tuple[Marca | None, str] | None:
    texto = dominio.texto
    if _pertenece(texto, "gob.es"):
        return None, "La extensión .gob.es está reservada a la Administración española."
    if texto in ALOJAMIENTOS:
        return None, "Es la página principal de un servicio de alojamiento conocido."
    for marca in marcas:
        if any(_pertenece(texto, oficial) for oficial in marca.oficiales):
            return marca, f"Está en nuestra lista de dominios oficiales de {marca.nombre}."
        if any(_pertenece(texto, ajeno) for ajeno in marca.ajenos_legitimos):
            return None, f"Comparte nombre con {marca.nombre}, pero es de otra entidad legítima."
    return None


def _trozos(etiqueta: str) -> list[str]:
    """Parte por los guiones y prueba también a unir hasta tres partes seguidas.

    "mi-pay-pal" da: mi, pay, pal, mipay, paypal, mipaypal.
    """
    partes = [p for p in etiqueta.split("-") if p]
    return [
        "".join(partes[i : i + largo])
        for largo in (1, 2, 3)
        for i in range(len(partes) - largo + 1)
    ]


def _comparar(trozo: str, clave: str) -> str | None:
    """Devuelve el tipo de parecido entre un trozo del dominio y una marca, si lo hay."""
    if trozo == clave:
        return "exacto"
    if trozo in _PALABRAS_NORMALES:
        return None

    trozo_visto, clave_vista = esqueleto(trozo), esqueleto(clave)
    if trozo_visto == clave_vista:
        return "caracteres_parecidos"

    if len(clave) >= _LARGO_SEGURO:
        comun = clave[1:]
        if comun in _PALABRAS_NORMALES and comun in trozo and clave not in trozo:
            return "caracteres_parecidos" if _disfraza_la_inicial(trozo, clave) else None
        erratas_permitidas = 2 if len(clave) >= 9 else 1
        if abs(len(trozo) - len(clave)) <= erratas_permitidas:
            if distancia(trozo, clave) <= erratas_permitidas:
                return "erratas"
        if any(normal in trozo for normal in _PALABRAS_NORMALES if clave in normal):
            return None
        if clave in trozo:
            return "marca_incrustada"
        if clave_vista in trozo_visto:
            return "caracteres_parecidos"
    elif clave in trozo and trozo.replace(clave, "", 1) in _GANCHOS:
        return "marca_incrustada"
    return None


def _disfraza_la_inicial(trozo: str, clave: str) -> bool:
    """Para marcas que son una letra más una palabra corriente, como "i" + "cloud".

    En "globalcloud", la "l" es el final de "global" y no una "i" disfrazada. Solo
    sospechamos de una "l" si lo que sobra es un gancho, como en "lcloudlogin".
    """
    delante, _, detras = trozo.partition(clave[1:])
    inicial, resto = delante[-1:], delante[:-1] + detras
    if esqueleto(inicial) != esqueleto(clave[0]):
        return False
    return inicial != "l" or resto in _GANCHOS


def _buscar_imitacion(dominio: Dominio, marcas: tuple[Marca, ...]) -> _Coincidencia | None:
    """Compara cada trozo del dominio con cada marca y se queda con lo más sospechoso."""
    encontradas = []
    for etiqueta in dominio.etiquetas:
        es_principal = etiqueta is dominio.etiquetas[-1]
        for trozo in _trozos(etiqueta):
            for marca in marcas:
                for clave in marca.nombres_clave:
                    codigo = _comparar(trozo, clave)
                    if codigo == "exacto":
                        if not es_principal:
                            codigo = "marca_en_subdominio"
                        elif trozo == etiqueta.replace("-", ""):
                            codigo = "otra_extension"
                        else:
                            codigo = "marca_con_anadidos"
                    if codigo:
                        encontradas.append(_Coincidencia(codigo, marca, clave, trozo, etiqueta))
    # Si empatan, gana la clave más larga: "bancosantander" dice más que "santander".
    return max(encontradas, key=lambda c: (IMITACION[c.codigo].puntos, len(c.clave)), default=None)


def _parecido(c: _Coincidencia | None) -> tuple[str, str] | None:
    if c is None or c.codigo not in ("caracteres_parecidos", "erratas"):
        return None
    # Si el trozo es mucho más largo, comparar letra a letra no enseña nada.
    return (c.trozo, c.clave) if abs(len(c.trozo) - len(c.clave)) <= 2 else None


def _explicar(c: _Coincidencia, dominio: Dominio) -> Motivo:
    detalle = {
        "caracteres_parecidos": f"«{c.trozo}» se ve casi igual que «{c.clave}».",
        "erratas": f"«{c.trozo}» se escribe casi igual que «{c.clave}».",
        "marca_en_subdominio": (
            f"«{c.clave}» va delante, pero el dominio real es "
            f"«{dominio.principal}.{dominio.extension}»."
        ),
        "otra_extension": f"Usa «{c.clave}» con la extensión .{dominio.extension}.",
        "marca_con_anadidos": f"Une «{c.clave}» a otras palabras: «{c.etiqueta}».",
        "marca_incrustada": f"«{c.trozo}» contiene «{c.clave}».",
    }[c.codigo]
    foco = c.clave if c.codigo == "marca_incrustada" else c.trozo
    puntos = IMITACION[c.codigo].puntos
    return Motivo(c.codigo, puntos, f"{detalle} Marca: {c.marca.nombre}.", (foco,))


def _buscar_ganchos(dominio: Dominio, coincidencia: _Coincidencia | None) -> list[str]:
    texto = "-".join(dominio.etiquetas)
    if coincidencia:
        # Quitamos la marca para no contar la "seguridad" de "seguridadsocial".
        texto = texto.replace(coincidencia.clave, "-")
    palabras = texto.split("-")
    vistos = {
        gancho
        for gancho in _GANCHOS
        # Las palabras largas valen también pegadas a otras ("milogin").
        if gancho in palabras
        or (len(gancho) >= 5 and any(p.startswith(gancho) or p.endswith(gancho) for p in palabras))
    }
    # "clientes" también contiene "cliente": nos quedamos solo con la más larga.
    return sorted(g for g in vistos if not any(g != otro and g in otro for otro in vistos))


def _senales_de_contexto(dominio: Dominio, coincidencia: _Coincidencia | None) -> list[Motivo]:
    motivos = []

    def anadir(codigo: str, detalle: str, extra: int = 0, foco: tuple[str, ...] = ()) -> None:
        motivos.append(Motivo(codigo, CONTEXTO[codigo].puntos + extra, detalle, foco))

    if ganchos := _buscar_ganchos(dominio, coincidencia):
        extra = 10 if len(ganchos) > 1 else 0
        anadir("palabras_gancho", f"Contiene: {', '.join(ganchos)}.", extra, tuple(ganchos))
    if any(mezcla_alfabetos(etiqueta) for etiqueta in dominio.etiquetas):
        anadir("alfabetos_mezclados", f"Escrito sin camuflaje es {dominio.ascii}")
    if dominio.extension in _EXTENSIONES_ABUSADAS:
        anadir("extension_abusada", f"La extensión es .{dominio.extension}.")
    if dominio.extension in ALOJAMIENTOS:
        anadir("alojamiento_gratuito", f"Está alojado en {dominio.extension}.")
        if len(raras := partes_al_azar(dominio.etiquetas)) >= 2:
            anadir("nombre_al_azar", f"Contiene: {', '.join(raras)}.", foco=raras)
    guiones = sum(e.count("-") for e in dominio.etiquetas)
    if guiones >= 3 or len(dominio.subdominios) >= 3 or len(dominio.texto) > 45:
        anadir(
            "forma_rara",
            f"{len(dominio.texto)} caracteres, {guiones} guiones "
            f"y {len(dominio.subdominios)} subdominios.",
        )
    return motivos
