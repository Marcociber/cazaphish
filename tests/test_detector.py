import pytest

from cazaphish.detector import MARCAS, analizar
from cazaphish.senales import MAXIMO_SIN_MARCA


@pytest.mark.parametrize(
    ("dominio", "marca", "codigo"),
    [
        ("paypa1.example", "PayPal", "caracteres_parecidos"),
        ("аррӏе.example", "Apple", "caracteres_parecidos"),
        ("rnicrosoft.example", "Microsoft", "caracteres_parecidos"),
        ("paypa1-login.example", "PayPal", "caracteres_parecidos"),
        ("netfliix.example", "Netflix", "erratas"),
        ("bacnosantander.example", "Banco Santander", "erratas"),
        ("santander.es.malo.example", "Banco Santander", "marca_en_subdominio"),
        ("caixabank.example", "CaixaBank", "otra_extension"),
        ("pay-pal.example", "PayPal", "otra_extension"),
        ("bbva-login.example", "BBVA", "marca_con_anadidos"),
        ("agencia-tributaria-aviso.example", "Agencia Tributaria", "marca_con_anadidos"),
        ("lcloud.example", "Apple", "caracteres_parecidos"),
        ("lcloud-login.example", "Apple", "caracteres_parecidos"),
        ("lcloudlogin.example", "Apple", "caracteres_parecidos"),
        ("my1cloud.example", "Apple", "caracteres_parecidos"),
        ("ic1oud.example", "Apple", "caracteres_parecidos"),
        ("icloud-id.example", "Apple", "marca_con_anadidos"),
        ("loginbbva.example", "BBVA", "marca_incrustada"),
        ("minetflixgratis.example", "Netflix", "marca_incrustada"),
    ],
)
def test_detecta_imitaciones(dominio, marca, codigo):
    r = analizar(dominio)
    assert r.marca.nombre == marca
    assert r.motivos[0].codigo == codigo
    assert r.nivel != "bajo"


@pytest.mark.parametrize("marca", MARCAS, ids=lambda m: m.nombre)
def test_los_dominios_oficiales_dan_cero(marca):
    for oficial in marca.oficiales:
        assert analizar(f"www.{oficial}").nota == 0


@pytest.mark.parametrize(
    "dominio",
    [
        "santander.es",  # Ayuntamiento de Santander
        "sede.agenciatributaria.gob.es",
        "github.io",
        "pineapple.example",
        "zaragoza.example",
        "amazonas.example",
        "viajesamazonas.example",
        "micorreo.example",
        "correo.example",
        "stream.example",
        "finance.example",
        "globalcloud.example",
        "digitalcloud.example",
        "llcloud.example",
        "gcloud.example",
        "ai-cloud.example",
        "panaderia-lola.example",
        "wikipedia.org",
    ],
)
def test_no_molesta_a_los_legitimos(dominio):
    r = analizar(dominio)
    assert r.nota == 0, r.motivos


def test_terminar_igual_que_un_oficial_no_basta():
    assert analizar("falsopaypal.com").nota > 0
    assert analizar("google.malo.example").nota > 0


def test_las_senales_de_contexto_suman():
    assert analizar("bbva-login.example").nota == 45 + 15
    assert analizar("bbva-login-pago.example").nota == 45 + 25
    assert analizar("bbva-login.top").nota == 45 + 15 + 10
    assert analizar("bbva.github.io").nota == 50 + 10


def test_singular_y_plural_cuentan_una_vez():
    assert analizar("clientes.example").nota == 15


def test_sin_marca_hay_un_tope():
    r = analizar("login-pago-urgente-cuenta-aviso.verificar.a.b.top")
    assert r.marca is None
    assert sum(m.puntos for m in r.motivos) >= r.nota
    assert r.nota <= MAXIMO_SIN_MARCA
    assert r.nivel != "alto"


def test_la_marca_no_cuenta_como_gancho():
    codigos = [m.codigo for m in analizar("seguridadsocial.example").motivos]
    assert codigos == ["otra_extension"]


def test_la_nota_nunca_pasa_de_cien():
    r = analizar("pаypal-login-pago.verificar.cuenta.segura.top")
    assert sum(m.puntos for m in r.motivos) > 100
    assert r.nota == 100


@pytest.mark.parametrize(
    "dominio",
    [
        "x7k2p-9f3qz.pages.dev",
        "as2updk-8458884365-jikamgq.pages.dev",
        "kie3ei-3.usuario10tr7g.workers.dev",  # Una parte rara en cada etiqueta.
    ],
)
def test_nombres_al_azar_en_un_alojamiento_gratuito(dominio):
    r = analizar(dominio)
    assert "nombre_al_azar" in [m.codigo for m in r.motivos]
    assert r.nivel == "medio"


@pytest.mark.parametrize(
    "dominio",
    [
        "resplendent-souffle-d9c72f.netlify.app",  # El código que añade Netlify.
        "p5-svelte5.netlify.app",
        "ana2001-tienda24.github.io",
        "x7k2p-9f3qz.example",  # Fuera de un alojamiento no lo miramos.
    ],
)
def test_no_confunde_nombres_corrientes_con_el_azar(dominio):
    assert "nombre_al_azar" not in [m.codigo for m in analizar(dominio).motivos]


@pytest.mark.parametrize(
    "dominio, marca",
    [
        ("roblox.com.et", "Roblox"),
        ("aramex.track-wb.com", "Aramex"),
        ("eng-start-terezor.pages.dev", "Trezor"),
        ("kutxabank-acceso.example", "Kutxabank"),
        ("mrw-envio.example", "MRW"),
    ],
)
def test_marcas_anadidas_por_phishing_real(dominio, marca):
    r = analizar(dominio)
    assert r.marca.nombre == marca
    assert r.nota >= 45


@pytest.mark.parametrize(
    "palabra", ["banca-movil", "mercado", "tresor", "revolution", "open-banking", "general-ledger"]
)
def test_las_marcas_nuevas_no_molestan_a_palabras_corrientes(palabra):
    assert analizar(f"{palabra}.example").marca is None
