import pytest

from cazaphish.juego import (
    MARCAS_FICTICIAS,
    RONDAS,
    RONDAS_POR_PARTIDA,
    intentar_enganar,
    partida,
    senales_no_encontradas,
)


@pytest.mark.parametrize("ronda", RONDAS, ids=lambda r: r.dominio)
def test_el_detector_esta_de_acuerdo_con_cada_ronda(ronda):
    resultado = ronda.analizar()
    assert ronda.marca == resultado.marca.nombre
    assert (resultado.nota == 0) == ronda.oficial


def test_todo_lo_del_juego_usa_dominios_que_nadie_puede_registrar():
    dominios = [r.dominio for r in RONDAS] + [o for m in MARCAS_FICTICIAS for o in m.oficiales]
    assert all(d.endswith(".example") for d in dominios)


def test_la_misma_semilla_repite_la_partida():
    assert partida(7) == partida(7)
    assert len(set(partida(7))) == RONDAS_POR_PARTIDA


@pytest.mark.parametrize("nombre", ["1uzbrava", "1uzbrava.example", " 1uzbrava "])
def test_el_reto_siempre_se_queda_en_example(nombre):
    assert intentar_enganar(nombre).dominio.texto == "1uzbrava.example"
    assert intentar_enganar("luzbrava.com").dominio.extension == "example"


def test_el_reto_explica_lo_que_no_ha_encontrado():
    r = intentar_enganar("patata")
    assert r.marca is None
    assert len(senales_no_encontradas(r)) == 6
