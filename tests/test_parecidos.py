import pytest

from cazaphish.parecidos import distancia, esqueleto, mezcla_alfabetos, tramo_distinto


@pytest.mark.parametrize("copia", ["paypa1", "paypai", "páypal", "pаypal", "раураl"])
def test_esqueleto_iguala_lo_que_se_ve_igual(copia):
    assert copia != "paypal"
    assert esqueleto(copia) == esqueleto("paypal")


@pytest.mark.parametrize(
    ("a", "b", "esperada"),
    [
        ("google", "google", 0),
        ("gogle", "google", 1),
        ("googgle", "google", 1),
        ("goofle", "google", 1),
        ("googel", "google", 1),
        ("", "abc", 3),
        ("abc", "", 3),
        ("casa", "perro", 5),
    ],
)
def test_distancia(a, b, esperada):
    assert distancia(a, b) == esperada


def test_mezcla_alfabetos():
    assert mezcla_alfabetos("аmazon")
    assert not mezcla_alfabetos("españa")
    assert not mezcla_alfabetos("почта")


@pytest.mark.parametrize(
    ("falso", "bueno", "esperado"),
    [
        ("1uzbrava", "luzbrava", (0, 7)),
        ("netfliix", "netflix", (6, 1)),
        ("igual", "igual", (5, 0)),
        ("abc", "xyz", (0, 0)),
    ],
)
def test_tramo_distinto(falso, bueno, esperado):
    assert tramo_distinto(falso, bueno) == esperado
