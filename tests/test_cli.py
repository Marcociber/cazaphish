import socket

import pytest

from cazaphish import historial, registros
from cazaphish.cli import EJEMPLOS, main
from cazaphish.detector import analizar


@pytest.fixture(autouse=True)
def sin_internet(monkeypatch):
    def prohibido(*args, **kwargs):
        raise AssertionError("Cazaphish ha intentado conectarse")

    monkeypatch.setattr(socket, "socket", prohibido)
    monkeypatch.setattr(socket, "getaddrinfo", prohibido)


@pytest.fixture(autouse=True)
def historial_de_prueba(monkeypatch, tmp_path):
    ruta = tmp_path / "historial.sqlite3"
    monkeypatch.setattr(historial, "ruta_por_defecto", lambda: ruta)
    return ruta


def test_analizar_explica_los_motivos(capsys):
    assert main(["analizar", "paypa1.example"]) == 0
    salida = capsys.readouterr().out
    for texto in ("60/100", "PayPal", "Qué es:", "Por qué:", "Protégete:", "no una prueba"):
        assert texto in salida
    assert "Web oficial de PayPal: paypal.com" in salida
    assert "malicioso" not in salida


def test_demo_muestra_todos_los_ejemplos(capsys):
    assert main(["demo"]) == 0
    salida = capsys.readouterr().out
    assert all(dominio in salida for dominio, _ in EJEMPLOS)


def test_un_error_no_impide_analizar_el_resto(capsys):
    assert main(["analizar", "\x1b[31mhola", "paypa1.example"]) == 2
    captura = capsys.readouterr()
    assert "\x1b" not in captura.err
    assert "60/100" in captura.out


@pytest.mark.parametrize("puerto", ["80", "70000", "hola"])
def test_rechaza_puertos_no_validos(puerto):
    with pytest.raises(SystemExit):
        main(["web", "--puerto", puerto])


def test_avisa_si_el_puerto_esta_ocupado(monkeypatch, capsys):
    def ocupado(*args, **kwargs):
        raise OSError(98, "Address already in use")

    monkeypatch.setattr("cazaphish.web.servidor.iniciar", ocupado)
    assert main(["web", "--puerto", "9000"]) == 1
    assert "--puerto" in capsys.readouterr().err


def test_vigilar_demo_no_usa_internet_ni_guarda_nada(monkeypatch, capsys, historial_de_prueba):
    monkeypatch.setattr("time.sleep", lambda segundos: None)
    assert main(["vigilar", "--demo"]) == 0
    salida = capsys.readouterr().out
    assert "paypa1[.]example" in salida
    assert "paypa1.example" not in salida
    assert "panaderia" not in salida
    assert not historial_de_prueba.exists()


def test_vigilar_guarda_y_vistos_lo_ensena(monkeypatch, capsys):
    def vigilar(self, segundos):
        yield []
        yield self.revisar(["paypa1.example"])
        raise KeyboardInterrupt

    monkeypatch.setattr("cazaphish.vigilante.Vigilante.vigilar", vigilar)
    assert main(["vigilar"]) == 0
    assert "1 dominios revisados, 1 sospechosos" in capsys.readouterr().out
    assert main(["vistos"]) == 0
    assert "60/100  paypa1[.]example" in capsys.readouterr().out
    assert main(["vistos", "--borrar"]) == 0
    assert main(["vistos"]) == 0
    assert "Todavía no hay nada" in capsys.readouterr().out


def test_vigilar_sin_conexion_lo_explica(monkeypatch, capsys):
    def sin_conexion():
        raise registros.ErrorDeRed("No he podido conectar.")

    monkeypatch.setattr(registros, "leer_familias", sin_conexion)
    assert main(["vigilar"]) == 1
    assert "No he podido conectar" in capsys.readouterr().err


def test_un_historial_danado_se_explica(capsys, historial_de_prueba):
    historial_de_prueba.write_text("esto no es una base de datos" * 100)
    assert main(["vistos"]) == 1
    assert "No puedo leer el historial" in capsys.readouterr().err


@pytest.mark.parametrize("opcion", [["--minutos", "0"], ["--nota", "101"], ["--nota", "hola"]])
def test_vigilar_rechaza_opciones_no_validas(opcion):
    with pytest.raises(SystemExit):
        main(["vigilar", *opcion])


def test_se_puede_analizar_un_dominio_desactivado():
    assert analizar("paypa1[.]example").dominio.texto == "paypa1.example"
