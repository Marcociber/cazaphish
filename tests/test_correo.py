import json

import pytest

from cazaphish.correo import completar, direccion
from cazaphish.detector import analizar


def respuesta(*servidores, estado=0):
    return json.dumps({"Status": estado, "Answer": [{"type": 15, "data": s} for s in servidores]})


def test_solo_envia_el_dominio_registrado():
    d = analizar("https://ana.correo.malo.com/entrar?correo=ana@casa.example").dominio
    assert direccion(d).endswith("&name=malo.com")


@pytest.mark.parametrize(
    "texto, puntos, esperado",
    [
        (respuesta("10 mx.malo.example."), 0, "Tiene servidor"),
        (respuesta(), 10, "No tiene"),
        ('{"Status": 0}', 10, "No tiene"),
        (respuesta("0 ."), 10, "No tiene"),  # Dice expresamente que no recibe correo.
        (respuesta(estado=3), 0, "no existe"),
        (respuesta(estado=2), 0, "No se ha podido"),
        ("<html>", 0, "No se ha podido"),
        ("[]", 0, "No se ha podido"),
        ('{"Status": 0, "Answer": [{"type": 15, "data": ""}]}', 0, "No se ha podido"),
    ],
)
def test_solo_suma_si_es_seguro_que_no_tiene_correo(texto, puntos, esperado):
    antes = analizar("bbva-clientes.com")
    r = completar(antes, 200, texto)
    assert r.nota == antes.nota + puntos
    assert esperado in r.hallazgos[0][1]


def test_un_error_del_servidor_no_cuenta():
    assert completar(analizar("malo.com"), 503, respuesta()).nota == 0
