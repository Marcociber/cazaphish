import io
import json
import urllib.error
from datetime import UTC, datetime, timedelta

import pytest

from cazaphish import registros
from cazaphish.antiguedad import LISTA_OFICIAL, a_quien_preguntar, completar, mirar
from cazaphish.cli import main
from cazaphish.detector import analizar
from cazaphish.web.rutas import responder

HOY = datetime(2026, 12, 23, 12, tzinfo=UTC)
LISTA = json.dumps(
    {"services": [[["com", "net"], ["http://viejo.example/", "https://registro.example/v1/"]]]}
)


def ficha(dias=5, empresa="Registrador, S.L."):
    alta = (HOY - timedelta(days=dias)).isoformat().replace("+00:00", "Z")
    return json.dumps(
        {
            "events": [
                {"eventAction": "expiration", "eventDate": "2030-01-01T00:00:00Z"},
                {"eventAction": "registration", "eventDate": alta},
            ],
            "entities": [
                {"roles": ["registrar"], "vcardArray": ["vcard", [["fn", {}, "text", empresa]]]}
            ],
        }
    )


def test_solo_envia_el_dominio_registrado():
    d = analizar("https://ana.correo.malo.com/entrar?correo=ana@casa.example").dominio
    assert a_quien_preguntar(LISTA, d) == "https://registro.example/v1/domain/malo.com"
    assert a_quien_preguntar(LISTA, analizar("españa.com").dominio).endswith("/xn--espaa-rta.com")
    assert a_quien_preguntar(LISTA, analizar("malo.es").dominio) == ""


@pytest.mark.parametrize(
    "dias, puntos", [(0, 30), (29, 30), (30, 15), (89, 15), (90, 0), (9000, 0)]
)
def test_los_puntos_dependen_de_los_dias(dias, puntos):
    r = completar(analizar("panaderia-lola.com"), 200, ficha(dias), HOY)
    assert r.nota == puntos
    assert r.registro.endswith("con Registrador, S.L.")


def test_ser_nuevo_avisa_pero_no_llega_al_nivel_mas_alto():
    assert completar(analizar("panaderia-lola.com"), 200, ficha(), HOY).nivel == "medio"
    antes = analizar("bbva-clientes.com")
    assert completar(antes, 200, ficha(), HOY).nota == antes.nota + 30
    assert completar(analizar("login-pago.top"), 200, ficha(), HOY).nota == 40  # El tope sin marca.


@pytest.mark.parametrize(
    "codigo, texto, esperado",
    [
        (0, "", "no publica"),
        (404, "", "no parece registrado"),
        (429, "", "No se ha podido"),
        (200, "<html>", "No se ha podido"),
        (200, "[]", "No se ha podido"),
        (200, '{"events": []}', "No se ha podido"),
        (200, "[" * 200_000, "No se ha podido"),
        (200, '{"events": [{"eventAction": "registration", "eventDate": "ayer"}]}', "No se ha"),
    ],
)
def test_sin_una_respuesta_clara_la_nota_no_cambia(codigo, texto, esperado):
    antes = analizar("bbva-clientes.com")
    r = completar(antes, codigo, texto, HOY)
    assert esperado in r.registro
    assert (r.nota, r.motivos) == (antes.nota, antes.motivos)


def test_el_registrador_no_puede_manipular_la_terminal():
    assert "\x1b" not in completar(analizar("a-b.com"), 200, ficha(empresa="\x1b[2J"), HOY).registro


@pytest.mark.parametrize("dominio", ["www.correos.es", "malo.pages.dev"])
def test_no_pregunta_cuando_no_aporta_nada(dominio):
    r = mirar(analizar(dominio), lambda d: pytest.fail("ha preguntado"))
    assert "No se ha consultado" in r.registro


@pytest.fixture
def internet(monkeypatch):
    """Sustituye Internet por la lista oficial y un registro de prueba."""
    pedidas = []

    def abrir(peticion, timeout):
        pedidas.append(peticion.full_url)
        if peticion.full_url == LISTA_OFICIAL:
            return io.BytesIO(LISTA.encode())
        if "nolibre" in peticion.full_url:
            return io.BytesIO(ficha(9000).encode())
        raise urllib.error.HTTPError(peticion.full_url, 404, "", {}, None)

    monkeypatch.setattr(registros._navegador, "open", abrir)
    registros._lista_de_antiguedad.cache_clear()
    yield pedidas
    registros._lista_de_antiguedad.cache_clear()


def test_consulta_desde_la_terminal(internet, capsys):
    assert main(["analizar", "--a-fondo", "nolibre.com", "libre.com", "malo.es"]) == 0
    salida = " ".join(capsys.readouterr().out.split())
    for texto in ("hace 24 años, con Registrador, S.L.", "no parece registrado", "no publica"):
        assert texto in salida
    assert internet.count(LISTA_OFICIAL) == 1
    assert len(internet) == 3


def test_si_no_lo_pides_no_se_conecta(internet, capsys):
    main(["analizar", "nolibre.com"])
    assert internet == []


def test_la_web_ofrece_el_boton_y_ensena_el_resultado():
    def preguntar(dominio):
        return 200, ficha(9000, "<script>")

    antes = responder("/", "dominio=malo.com", preguntar)[1]
    assert "Mirar más a fondo" in antes and "Se registró" not in antes
    despues = responder("/", "dominio=malo.com&fondo=si", preguntar)[1]
    assert "Se registró" in despues and "&lt;script&gt;" in despues
    assert "/informe?dominio=malo.com&amp;fondo=si" in despues
    assert "Se registró" in responder("/informe", "dominio=malo.com&fondo=si", preguntar)[1]
    assert "Mirar más a fondo" not in responder("/", "dominio=malo.pages.dev")[1]
