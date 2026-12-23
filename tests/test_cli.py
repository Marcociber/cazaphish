import socket

import pytest

from cazaphish.cli import EJEMPLOS, main


@pytest.fixture(autouse=True)
def sin_internet(monkeypatch):
    def prohibido(*args, **kwargs):
        raise AssertionError("Cazaphish ha intentado conectarse")

    monkeypatch.setattr(socket, "socket", prohibido)
    monkeypatch.setattr(socket, "getaddrinfo", prohibido)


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
