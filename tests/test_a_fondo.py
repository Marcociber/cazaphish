import io
import urllib.error

import pytest
from test_antiguedad import LISTA, ficha
from test_correo import respuesta

from cazaphish import registros
from cazaphish.a_fondo import mirar
from cazaphish.antiguedad import LISTA_OFICIAL
from cazaphish.cli import main
from cazaphish.detector import analizar
from cazaphish.web.rutas import responder


@pytest.mark.parametrize("dominio", ["www.correos.es", "malo.pages.dev"])
def test_no_pregunta_cuando_no_aporta_nada(dominio):
    r = mirar(analizar(dominio), lambda d: pytest.fail("ha preguntado"))
    assert "No se ha consultado" in r.hallazgos[0][1]


@pytest.fixture
def internet(monkeypatch):
    """Sustituye Internet por la lista oficial, un registro y un DNS de prueba."""
    pedidas = []

    def abrir(peticion, timeout):
        url = peticion.full_url
        pedidas.append(url)
        if url == LISTA_OFICIAL:
            return io.BytesIO(LISTA.encode())
        if "dns-query" in url:
            assert peticion.get_header("Accept") == "application/dns-json"
            return io.BytesIO(respuesta().encode())
        if "nolibre" in url:
            return io.BytesIO(ficha(9000).encode())
        raise urllib.error.HTTPError(url, 404, "", {}, None)

    monkeypatch.setattr(registros._navegador, "open", abrir)
    registros._lista_de_antiguedad.cache_clear()
    yield pedidas
    registros._lista_de_antiguedad.cache_clear()


def test_consulta_desde_la_terminal(internet, capsys):
    assert main(["analizar", "--a-fondo", "nolibre.com", "libre.com", "malo.es"]) == 0
    salida = " ".join(capsys.readouterr().out.split())
    for texto in ("con Registrador, S.L.", "no parece registrado", "no publica", "+10 Dominio sin"):
        assert texto in salida
    assert internet.count(LISTA_OFICIAL) == 1
    assert len(internet) == 6


def test_si_no_lo_pides_no_se_conecta(internet, capsys):
    main(["analizar", "nolibre.com"])
    assert internet == []


def test_la_web_ofrece_el_boton_y_ensena_el_resultado():
    def preguntar(dominio):
        return (200, ficha(9000, "<script>")), (200, respuesta())

    antes = responder("/", "dominio=malo.com", preguntar)[1]
    assert "Mirar más a fondo" in antes and "Se registró" not in antes
    despues = responder("/", "dominio=malo.com&fondo=si", preguntar)[1]
    assert "Se registró" in despues and "&lt;script&gt;" in despues
    assert "Dominio sin correo" in despues
    assert "/informe?dominio=malo.com&amp;fondo=si" in despues
    assert "Se registró" in responder("/informe", "dominio=malo.com&fondo=si", preguntar)[1]
    assert "Mirar más a fondo" not in responder("/", "dominio=malo.pages.dev")[1]
