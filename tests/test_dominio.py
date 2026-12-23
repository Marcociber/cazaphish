import pytest

from cazaphish.dominio import DominioInvalido, leer_dominio


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("Ejemplo.COM", "ejemplo.com"),
        ("ejemplo.com.", "ejemplo.com"),
        ("https://ejemplo.com:8443/ruta?q=1#x", "ejemplo.com"),
        ("*.ejemplo.com", "ejemplo.com"),
        ("xn--espaa-rta.example", "españa.example"),
        ("ｅｊｅｍｐｌｏ.com", "ejemplo.com"),
        ("ejemplo。com", "ejemplo.com"),
        # Trucos para que parezca otro sitio: manda lo que va detrás de la arroba...
        ("https://santander.com@malo.example/", "malo.example"),
        # ...salvo con "\", que el navegador lee como "/".
        ("https://malo.example\\@santander.com", "malo.example"),
    ],
)
def test_limpia_la_entrada(entrada, esperado):
    assert leer_dominio(entrada).texto == esperado


def test_trocea_extensiones_dobles():
    d = leer_dominio("www.mi-banco.com.es")
    assert (d.subdominios, d.principal, d.extension) == (("www",), "mi-banco", "com.es")


def test_convierte_a_punycode():
    assert leer_dominio("españa.example").ascii == "xn--espaa-rta.example"


@pytest.mark.parametrize(
    "entrada",
    [
        "", " ", "hola", "192.168.1.1", "http://[::1]/", "http://[mal", "a..com", "-a.com",
        "a b.com", "a_b.com", "<script>.com", "a\x1b[31m.com", "a\u202eb.com", "xn--\x80.com",
        "xn--99999999999.com", "a" * 64 + ".com", ".".join(["a" * 60] * 5),
    ],
)  # fmt: skip
def test_rechaza_lo_que_no_es_un_dominio(entrada):
    with pytest.raises(DominioInvalido):
        leer_dominio(entrada)
