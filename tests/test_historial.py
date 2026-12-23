import sqlite3

from cazaphish import historial
from cazaphish.detector import analizar


def test_guarda_y_devuelve_lo_mas_nuevo_primero(tmp_path):
    ruta = tmp_path / "nueva" / "h.sqlite3"
    assert historial.ultimos(10, ruta) == []
    assert not ruta.exists()
    historial.guardar([analizar("paypa1.example"), analizar("bbva-login.example")], ruta)
    primero, segundo = historial.ultimos(10, ruta)
    assert (primero.dominio, primero.marca) == ("bbva-login.example", "BBVA")
    assert (segundo.dominio, segundo.nota) == ("paypa1.example", 60)
    assert segundo.fecha.tzinfo
    assert len(historial.ultimos(1, ruta)) == 1


def test_no_repite_dominios(tmp_path):
    ruta = tmp_path / "h.sqlite3"
    for _ in range(3):
        historial.guardar([analizar("paypa1.example")], ruta)
    assert len(historial.ultimos(10, ruta)) == 1


def test_borrar(tmp_path):
    ruta = tmp_path / "h.sqlite3"
    historial.guardar([analizar("paypa1.example")], ruta)
    historial.borrar(ruta)
    historial.borrar(ruta)  # Borrar dos veces no falla.
    assert not ruta.exists()


def test_cierra_el_archivo(tmp_path):
    """En Windows no se puede borrar un archivo que siga abierto."""
    ruta = tmp_path / "h.sqlite3"
    historial.guardar([analizar("paypa1.example")], ruta)
    with sqlite3.connect(ruta) as conexion:
        conexion.execute("DELETE FROM vistos")
    conexion.close()
    ruta.unlink()
