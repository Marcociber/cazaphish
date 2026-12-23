"""El historial. Guarda los dominios sospechosos en un archivo SQLite de tu ordenador."""

import os
import sqlite3
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from cazaphish.detector import Resultado


@dataclass(frozen=True)
class Visto:
    dominio: str
    nota: int
    marca: str
    motivo: str
    fecha: datetime


def ruta_por_defecto() -> Path:
    """La carpeta que cada sistema reserva para los datos de los programas."""
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "cazaphish" / "historial.sqlite3"


@contextmanager
def _abrir(ruta: Path) -> Iterator[sqlite3.Connection]:
    ruta.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    conexion = sqlite3.connect(ruta)
    try:
        with conexion:  # Confirma los cambios al salir, o los deshace si hay un error.
            conexion.execute(
                "CREATE TABLE IF NOT EXISTS vistos (dominio TEXT PRIMARY KEY, "
                "nota INTEGER NOT NULL, marca TEXT NOT NULL, motivo TEXT NOT NULL, "
                "fecha TEXT NOT NULL)"
            )
            yield conexion
    finally:
        conexion.close()


def guardar(resultados: list[Resultado], ruta: Path) -> None:
    fecha = datetime.now(UTC).isoformat(timespec="seconds")
    filas = [
        (
            r.dominio.texto,
            r.nota,
            r.marca.nombre if r.marca else "",
            r.motivos[0].senal.titulo if r.motivos else "",
            fecha,
        )
        for r in resultados
    ]
    with _abrir(ruta) as conexion:
        # Los "?" separan los datos de la orden: así un dominio no puede colar SQL.
        # Si un dominio ya estaba, conservamos la fecha en que lo vimos por primera vez.
        conexion.executemany("INSERT OR IGNORE INTO vistos VALUES (?, ?, ?, ?, ?)", filas)


def ultimos(cantidad: int, ruta: Path) -> list[Visto]:
    """Los más recientes primero."""
    if not ruta.exists():
        return []
    with _abrir(ruta) as conexion:
        filas = conexion.execute(
            "SELECT dominio, nota, marca, motivo, fecha FROM vistos "
            "ORDER BY fecha DESC, rowid DESC LIMIT ?",
            (cantidad,),
        ).fetchall()
    return [Visto(*fila[:4], datetime.fromisoformat(fila[4])) for fila in filas]


def borrar(ruta: Path) -> None:
    ruta.unlink(missing_ok=True)
