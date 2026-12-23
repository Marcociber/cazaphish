"""Los dos juegos. Usan marcas inventadas y .example, que nadie puede registrar.

Así nadie sale de aquí con una dirección lista para engañar a gente de verdad.
"""

import random
from dataclasses import dataclass

from cazaphish.detector import Resultado, analizar, crear_marcas
from cazaphish.dominio import cargar_json
from cazaphish.senales import IMITACION, Senal

RONDAS_POR_PARTIDA = 6
_EXTENSION = ".example"
_DATOS = cargar_json("juego.json")
MARCAS_FICTICIAS = crear_marcas(_DATOS["marcas"])


@dataclass(frozen=True)
class Ronda:
    marca: str
    situacion: str
    dominio: str
    oficial: bool
    leccion: str

    def analizar(self) -> Resultado:
        return analizar(self.dominio, MARCAS_FICTICIAS)


RONDAS = tuple(Ronda(**datos) for datos in _DATOS["rondas"])


def partida(semilla: int) -> list[Ronda]:
    """Elige las rondas. La misma semilla da siempre la misma partida.

    Por eso el servidor no necesita recordar a los jugadores: la semilla va en la dirección.
    """
    return random.Random(semilla).sample(RONDAS, RONDAS_POR_PARTIDA)


def intentar_enganar(nombre: str) -> Resultado:
    """Modo reto: analiza el nombre inventado por el jugador, siempre dentro de .example."""
    nombre = nombre.strip().removesuffix(_EXTENSION)
    return analizar(nombre + _EXTENSION, MARCAS_FICTICIAS)


def senales_no_encontradas(resultado: Resultado) -> list[Senal]:
    vistas = {motivo.codigo for motivo in resultado.motivos}
    return [senal for codigo, senal in IMITACION.items() if codigo not in vistas]
