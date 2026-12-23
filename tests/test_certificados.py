import random

import pytest

from cazaphish.certificados import DatosIlegibles, nombres_del_bloque


def der(etiqueta, *partes):
    cuerpo = b"".join(partes)
    if len(cuerpo) < 0x80:
        return bytes([etiqueta, len(cuerpo)]) + cuerpo
    largo = len(cuerpo).to_bytes((len(cuerpo).bit_length() + 7) // 8, "big")
    return bytes([etiqueta, 0x80 | len(largo)]) + largo + cuerpo


def cuerpo_del_certificado(*nombres, critica=False):
    """Un certificado mínimo: número de serie y extensiones, sin el resto de campos."""
    lista = der(0x30, der(0x87, b"\x7f\0\0\1"), *(der(0x82, n.encode()) for n in nombres))
    otra = der(0x30, der(0x06, b"\x55\x1d\x0f"), der(0x04, b"\x03\x02\x05\xa0"))
    marca = der(0x01, b"\xff") if critica else b""
    san = der(0x30, der(0x06, b"\x55\x1d\x11"), marca, der(0x04, lista))
    return der(0x30, der(0x02, b"\1"), der(0xA3, der(0x30, otra, san)))


def con_longitud(tamano, datos):
    return len(datos).to_bytes(tamano, "big") + datos


def entrada(*nombres, pre=False, certificado=None, critica=False):
    cuerpo = cuerpo_del_certificado(*nombres, critica=critica)
    if certificado is None:
        certificado = cuerpo if pre else der(0x30, cuerpo, der(0x03, b"\0firma"))
    return (
        bytes(8)
        + (b"\0\1" + bytes(32) if pre else b"\0\0")
        + con_longitud(3, certificado)
        + con_longitud(2, b"extension")
        + (con_longitud(3, b"precertificado") if pre else b"")
        + con_longitud(2, bytes(64))
    )


def test_lee_certificados_y_precertificados():
    bloque = entrada("a.example", "*.a.example") + entrada("b.example", pre=True, critica=True)
    assert list(nombres_del_bloque(bloque)) == [["a.example", "*.a.example"], ["b.example"]]


def test_un_certificado_con_muchos_nombres():
    nombres = [f"web{n}.example" for n in range(100)]
    assert list(nombres_del_bloque(entrada(*nombres))) == [nombres]


@pytest.mark.parametrize(
    "roto", [b"", b"\x30", b"\x30\x84\xff\xff\xff\xff", b"\x30\x80", b"\x30\xff", b"\x04\x01a"]
)
def test_un_certificado_roto_no_estropea_los_demas(roto):
    bloque = entrada(certificado=roto) + entrada("b.example")
    assert list(nombres_del_bloque(bloque)) == [[], ["b.example"]]


def test_un_bloque_cortado_se_detecta():
    with pytest.raises(DatosIlegibles):
        list(nombres_del_bloque(entrada("a.example")[:-1]))


def test_datos_al_azar_nunca_provocan_otro_error():
    azar = random.Random(1)
    original = entrada("a.example", "b.example") + entrada("c.example", pre=True)
    for _ in range(3000):
        datos = bytearray(original)
        for _ in range(azar.randint(1, 6)):
            datos[azar.randrange(len(datos))] = azar.randrange(256)
        try:
            list(nombres_del_bloque(bytes(datos)))
        except DatosIlegibles:
            pass
