import pytest
from test_certificados import entrada

from cazaphish import registros, vigilante
from cazaphish.registros import ErrorDeRed, Registro
from cazaphish.vigilante import Vigilante

REGISTRO = Registro("Prueba2027h1", "https://registro.example/")


@pytest.fixture
def registro_falso(monkeypatch):
    """Un registro con 10 bloques completos. Cada consulta añade uno más."""
    estado = {"bloques": 10, "leidos": [], "fallos": 0}

    def tamano(registro):
        if estado["fallos"]:
            estado["fallos"] -= 1
            raise ErrorDeRed("sin conexión")
        estado["bloques"] += 1
        return (estado["bloques"] - 1) * 256 + 7

    def bloque(registro, numero):
        estado["leidos"].append(numero)
        return entrada(f"paypa1-{numero}.example", "panaderia.example"), 100

    monkeypatch.setattr(registros, "leer_familias", lambda: [[REGISTRO]])
    monkeypatch.setattr(registros, "leer_tamano", tamano)
    monkeypatch.setattr(registros, "leer_bloque", bloque)
    monkeypatch.setattr(vigilante, "_PAUSA", 0)
    return estado


def leer(v, cantidad):
    bloques = v.vigilar(60)
    hallazgos = [r.dominio.texto for _ in range(cantidad) for r in next(bloques)]
    bloques.close()
    return hallazgos


def test_empieza_por_lo_ultimo_y_no_repite_bloques(registro_falso):
    v = Vigilante(45)
    assert leer(v, 3) == [f"paypa1-{n}.example" for n in (9, 10, 11)]
    assert registro_falso["leidos"][:3] == [9, 10, 11]
    assert v.revisados == 4  # Tres falsos y una panadería, que solo cuenta una vez.
    assert v.sospechosos == 3


def test_aguanta_fallos_sueltos(registro_falso):
    bloques = Vigilante(45).vigilar(60)
    next(bloques)
    registro_falso["fallos"] = 4
    assert next(bloques)
    bloques.close()


def test_se_rinde_si_no_hay_conexion(registro_falso):
    bloques = Vigilante(45).vigilar(60)
    next(bloques)
    registro_falso["fallos"] = 99
    with pytest.raises(ErrorDeRed):
        list(bloques)


def test_si_se_atrasa_salta_a_lo_mas_nuevo(registro_falso):
    v = Vigilante(45)
    bloques = v.vigilar(60)
    next(bloques), next(bloques)  # Los bloques 9 y 10.
    registro_falso["bloques"] = 1000
    next(bloques)
    bloques.close()
    assert v.bloques_saltados == 1000 - 11 - vigilante._MAXIMO_ATRASO


def test_termina_cuando_se_acaba_el_tiempo(registro_falso):
    assert list(Vigilante(45).vigilar(0)) == []


def test_un_bloque_danado_no_detiene_la_vigilancia(registro_falso, monkeypatch):
    danado = entrada("paypa1.example") + b"basura"
    monkeypatch.setattr(registros, "leer_bloque", lambda registro, numero: (danado, 1))
    assert leer(Vigilante(45), 2) == ["paypa1.example"]


def test_avisa_una_vez_por_dueno():
    v = Vigilante(45)
    assert len(v.revisar([f"n{n}.api.paypal-malo.example" for n in range(50)])) == 1
    # En un alojamiento gratuito, cada nombre es de una persona distinta.
    assert len(v.revisar(["paypal-uno.pages.dev", "paypal-dos.pages.dev"])) == 2


def test_ignora_nombres_que_no_son_dominios():
    v = Vigilante(1)
    assert v.revisar(["", "*.", "\x1b[31mpaypal", "127.0.0.1", "xn--\ufffd.example"]) == []
    assert v.revisados == 0


def test_la_memoria_tiene_un_tope(monkeypatch):
    monkeypatch.setattr(vigilante, "_MAXIMO_RECORDADOS", 10)
    v = Vigilante(60)
    v.revisar([f"web{n}.example" for n in range(50)])
    assert len(v._recordados) == 10
