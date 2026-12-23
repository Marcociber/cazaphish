"""El vigilante. Une las piezas: descarga bloques, saca los dominios y los analiza."""

import time
from collections import OrderedDict
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from cazaphish import registros
from cazaphish.certificados import ENTRADAS_POR_BLOQUE, DatosIlegibles, nombres_del_bloque
from cazaphish.detector import Resultado, analizar
from cazaphish.dominio import DominioInvalido, cargar_json
from cazaphish.registros import ErrorDeRed, Registro

_PAUSA = 5  # Segundos entre consultas, para no molestar al registro.
_DESCARGAS_A_LA_VEZ = 4
_MAXIMO_ATRASO = 40  # Bloques. Con una conexión lenta, preferimos saltar a lo más nuevo.
_FALLOS_SEGUIDOS = 5
_MAXIMO_RECORDADOS = 200_000

DOMINIOS_DEMO = tuple(cargar_json("demo.json"))


@dataclass
class Vigilante:
    """Los contadores son públicos para que la terminal pueda enseñar el progreso."""

    nota_minima: int
    revisados: int = 0
    sospechosos: int = 0
    bytes_leidos: int = 0
    bloques_saltados: int = 0
    _recordados: OrderedDict[str, None] = field(default_factory=OrderedDict)
    _avisados: set[tuple] = field(default_factory=set)

    def revisar(self, nombres: list[str]) -> list[Resultado]:
        """Analiza los nombres nuevos y devuelve los que llegan a la nota mínima."""
        hallazgos = []
        for nombre in nombres:
            # "*.ejemplo.com" y "ejemplo.com" suelen venir juntos y son el mismo dominio.
            nombre = nombre.lower().removeprefix("*.")
            if nombre in self._recordados:
                continue
            self._recordados[nombre] = None
            if len(self._recordados) > _MAXIMO_RECORDADOS:
                self._recordados.popitem(last=False)
            try:
                resultado = analizar(nombre)
            except DominioInvalido:
                continue
            self.revisados += 1
            if resultado.nota >= self.nota_minima and self._es_dueno_nuevo(resultado):
                self.sospechosos += 1
                hallazgos.append(resultado)
        return hallazgos

    def _es_dueno_nuevo(self, r: Resultado) -> bool:
        """Avisa una sola vez por dueño y marca, aunque tenga cientos de subdominios."""
        clave = (r.dominio.principal, r.dominio.extension, r.marca)
        if clave in self._avisados:
            return False
        self._avisados.add(clave)
        return True

    def vigilar(self, segundos: float) -> Iterator[list[Resultado]]:
        """Entrega los hallazgos de cada bloque, aunque no haya ninguno.

        Lanza ErrorDeRed si no puede empezar o si la conexión falla varias veces seguidas.
        """
        final = time.monotonic() + segundos
        siguientes = _empezar()
        fallos = 0
        descargas = ThreadPoolExecutor(_DESCARGAS_A_LA_VEZ)
        try:
            while time.monotonic() < final:
                try:
                    for registro in siguientes:
                        for bloque in self._bloques_nuevos(registro, siguientes, descargas):
                            yield self._revisar_bloque(bloque)
                            if time.monotonic() >= final:
                                return
                    fallos = 0
                except ErrorDeRed:
                    fallos += 1
                    if fallos == _FALLOS_SEGUIDOS:
                        raise
                time.sleep(max(0, min(_PAUSA, final - time.monotonic())))
        finally:
            descargas.shutdown(wait=False, cancel_futures=True)

    def _bloques_nuevos(
        self, registro: Registro, siguientes: dict[Registro, int], descargas: ThreadPoolExecutor
    ) -> Iterator[bytes]:
        # Solo leemos bloques completos: los que están a medias cambian a cada momento.
        completos = registros.leer_tamano(registro) // ENTRADAS_POR_BLOQUE
        saltados = max(0, completos - siguientes[registro] - _MAXIMO_ATRASO)
        self.bloques_saltados += saltados
        siguientes[registro] += saltados
        numeros = range(siguientes[registro], completos)
        leer = registros.leer_bloque
        for datos, tamano in descargas.map(lambda n: leer(registro, n), numeros):
            siguientes[registro] += 1
            self.bytes_leidos += tamano
            yield datos

    def _revisar_bloque(self, bloque: bytes) -> list[Resultado]:
        hallazgos = []
        try:
            for nombres in nombres_del_bloque(bloque):
                hallazgos += self.revisar(nombres)
        except DatosIlegibles:
            pass  # Bloque dañado: nos quedamos con lo leído y seguimos con el siguiente.
        return hallazgos


def _empezar() -> dict[Registro, int]:
    """Elige la primera familia que responda y apunta cuál es su último bloque completo."""
    ultimo_error = ErrorDeRed("No hay registros disponibles.")
    for familia in registros.leer_familias():
        try:
            return {
                registro: max(0, registros.leer_tamano(registro) // ENTRADAS_POR_BLOQUE - 1)
                for registro in familia
            }
        except ErrorDeRed as error:
            ultimo_error = error
    raise ultimo_error
