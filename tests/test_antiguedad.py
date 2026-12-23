import json
from datetime import UTC, datetime, timedelta

import pytest

from cazaphish.antiguedad import completar, direccion
from cazaphish.detector import analizar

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
    assert direccion(LISTA, d) == "https://registro.example/v1/domain/malo.com"
    assert direccion(LISTA, analizar("españa.com").dominio).endswith("/xn--espaa-rta.com")
    assert direccion(LISTA, analizar("malo.es").dominio) == ""


@pytest.mark.parametrize(
    "dias, puntos", [(0, 30), (29, 30), (30, 15), (89, 15), (90, 0), (9000, 0)]
)
def test_los_puntos_dependen_de_los_dias(dias, puntos):
    r = completar(analizar("panaderia-lola.com"), 200, ficha(dias), HOY)
    assert r.nota == puntos
    assert r.hallazgos[0][1].endswith("con Registrador, S.L.")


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
    assert esperado in r.hallazgos[0][1]
    assert (r.nota, r.motivos) == (antes.nota, antes.motivos)


def test_el_registrador_no_puede_manipular_la_terminal():
    r = completar(analizar("a-b.com"), 200, ficha(empresa="\x1b[2J"), HOY)
    assert "\x1b" not in r.hallazgos[0][1]
