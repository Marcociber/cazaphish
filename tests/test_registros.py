import gzip
import io
import json
from datetime import UTC, datetime

import pytest

from cazaphish import registros
from cazaphish.registros import ErrorDeRed, Registro

HOY = datetime(2026, 12, 23, tzinfo=UTC)
REGISTRO = Registro("Prueba2027h1", "https://registro.example/")


def ficha(nombre, desde, hasta, estado="usable"):
    return {
        "description": nombre,
        "monitoring_url": f"https://{nombre}.example/",
        "state": {estado: {}},
        "temporal_interval": {
            "start_inclusive": f"{desde}T00:00:00Z",
            "end_exclusive": f"{hasta}T00:00:00Z",
        },
    }


LISTA = {
    "operators": [
        {"name": "Otro", "tiled_logs": [ficha("Otro2027h1", "2027-01-01", "2027-07-01")]},
        {
            "name": "Google",
            "logs": [{"description": "Formato antiguo"}],
            "tiled_logs": [
                ficha("Pasado2026h1", "2026-01-01", "2026-07-01"),
                ficha("Bueno2026h2", "2026-07-01", "2027-01-01"),
                ficha("Bueno2027h1", "2027-01-01", "2027-07-01"),
                ficha("Bueno2028h1", "2028-01-01", "2028-07-01"),
                ficha("Congelado2027h1", "2027-01-01", "2027-07-01", "readonly"),
            ],
        },
    ]
}


@pytest.fixture
def responder(monkeypatch):
    """Sustituye Internet por una respuesta preparada."""

    def preparar(datos):
        def abrir(peticion, timeout):
            if isinstance(datos, Exception):
                raise datos
            return io.BytesIO(datos)

        monkeypatch.setattr(registros._navegador, "open", abrir)

    return preparar


def test_elige_solo_los_registros_activos_y_google_primero():
    familias = registros.familias_activas(LISTA, HOY)
    nombres = [[r.nombre for r in familia] for familia in familias]
    assert nombres == [["Bueno2026h2", "Bueno2027h1"], ["Otro2027h1"]]


@pytest.mark.parametrize("datos", [b"no es json", b"[]", b"{}", b'{"operators": []}'])
def test_una_lista_rara_da_un_error_claro(responder, datos):
    responder(datos)
    with pytest.raises(ErrorDeRed):
        registros.leer_familias()


def test_lee_la_lista_comprimida(responder):
    lista = json.loads(json.dumps(LISTA).replace("2027-07-01", "2999-01-01"))
    responder(gzip.compress(json.dumps(lista).encode()))
    assert registros.leer_familias()


def test_lee_el_tamano(responder):
    responder(b"registro.example\n1574106049\nhuella=\n\nfirma\n")
    assert registros.leer_tamano(REGISTRO) == 1574106049


@pytest.mark.parametrize("datos", [b"", b"una linea", b"a\n-5\n", b"a\nhola\n", b"a\n" + b"9" * 50])
def test_un_tamano_raro_da_un_error_claro(responder, datos):
    responder(datos)
    with pytest.raises(ErrorDeRed):
        registros.leer_tamano(REGISTRO)


@pytest.mark.parametrize(
    ("numero", "ruta"), [(5, "005"), (1000, "x001/000"), (1234067, "x001/x234/067")]
)
def test_ruta_del_bloque(numero, ruta):
    assert registros.ruta_del_bloque(numero) == ruta


def test_una_bomba_de_compresion_se_corta(responder):
    responder(gzip.compress(bytes(registros._MAXIMO_BYTES + 1)))
    with pytest.raises(ErrorDeRed, match="demasiado grande"):
        registros.leer_bloque(REGISTRO, 1)


def test_una_respuesta_enorme_se_corta(responder):
    responder(bytes(registros._MAXIMO_BYTES + 1))
    with pytest.raises(ErrorDeRed, match="demasiado grande"):
        registros.leer_bloque(REGISTRO, 1)


@pytest.mark.parametrize("fallo", [TimeoutError(), ConnectionResetError(), b"\x1f\x8bdanado"])
def test_los_fallos_de_red_son_siempre_error_de_red(responder, fallo):
    responder(fallo)
    with pytest.raises(ErrorDeRed):
        registros.leer_bloque(REGISTRO, 1)


def test_solo_https():
    with pytest.raises(ErrorDeRed, match="HTTPS"):
        registros.leer_tamano(Registro("x", "file:///etc/"))


def test_no_sigue_redirecciones():
    assert registros._SinRedirecciones().redirect_request() is None
