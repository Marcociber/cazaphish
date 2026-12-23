import http.client
import re
import sqlite3
import subprocess
import sys
import threading
from urllib.parse import quote

import pytest

from cazaphish import historial, registros
from cazaphish.detector import analizar
from cazaphish.juego import partida
from cazaphish.web.html import Html, componer, unir
from cazaphish.web.rutas import responder
from cazaphish.web.servidor import Servidor, hosts_permitidos

ATAQUE = "\"><script>alert(1)</script>'"


@pytest.fixture(scope="module")
def servidor():
    with Servidor(0) as s:
        threading.Thread(target=s.serve_forever, daemon=True).start()
        yield s
        s.shutdown()


@pytest.fixture
def pedir(servidor):
    def _pedir(ruta, host=None, metodo="GET"):
        conexion = http.client.HTTPConnection("127.0.0.1", servidor.server_port, timeout=5)
        conexion.request(metodo, ruta, headers={"Host": host} if host else {})
        respuesta = conexion.getresponse()
        texto = respuesta.read().decode(errors="replace")
        conexion.close()
        return respuesta, texto

    return _pedir


@pytest.fixture(autouse=True)
def ruta_historial(monkeypatch, tmp_path):
    ruta = tmp_path / "historial.sqlite3"
    monkeypatch.setattr(historial, "ruta_por_defecto", lambda: ruta)
    return ruta


def test_las_plantillas_escapan_por_defecto():
    assert componer("<b>{x}</b>", x="<i>") == "<b>&lt;i&gt;</b>"
    assert componer("<b>{x}</b>", x=componer("<i>")) == "<b><i></b>"
    assert unir(["<i>", Html("<i>")]) == "&lt;i&gt;<i>"


def test_analiza_un_dominio(pedir):
    respuesta, texto = pedir("/?dominio=paypa1.example")
    assert respuesta.status == 200
    for esperado in ("<b>60</b>", "paypal.com", "Qué es:", "no una prueba"):
        assert esperado in texto


@pytest.mark.parametrize("ruta", ["/?dominio=", "/informe?dominio=", "/reto?nombre="])
def test_un_texto_malicioso_se_muestra_pero_no_se_ejecuta(pedir, ruta):
    respuesta, texto = pedir(ruta + quote(ATAQUE))
    assert respuesta.status == 400
    assert "<script>" not in texto
    assert "&lt;script&gt;" in texto


@pytest.mark.parametrize(
    "ruta", ["/", "/?dominio=a", "/vistos", "/jugar", "/reto", "/nada", "/estilos.css"]
)
def test_cabeceras_de_seguridad(pedir, ruta):
    respuesta, _ = pedir(ruta)
    politica = respuesta.getheader("Content-Security-Policy")
    assert "default-src 'none'" in politica
    assert "script-src 'self';" in politica
    assert "unsafe" not in politica
    assert respuesta.getheader("X-Content-Type-Options") == "nosniff"
    assert respuesta.getheader("Referrer-Policy") == "no-referrer"


@pytest.mark.parametrize(
    "ruta",
    ["/", "/?dominio=1uzbrava.example", "/vistos", "/jugar", "/reto", "/colores", "/informe"],
)
def test_las_paginas_cumplen_la_politica(pedir, ruta):
    """El navegador ignoraría en silencio un estilo o un script escrito dentro de la página."""
    respuesta, texto = pedir(ruta)
    assert respuesta.status == 200
    assert texto.count("<script") == texto.count('<script src="/panel.js"></script>') == 1
    assert "<style" not in texto
    assert not re.search(r"\s(style|on\w+)=", texto)


def test_todo_lo_que_carga_la_pagina_existe(pedir):
    pagina, estilos = pedir("/")[1], pedir("/estilos.css")[1]
    recursos = re.findall(r'(?:src|rel="[^"]*" href)="(/[^"]+)"', pagina)
    recursos += ["/" + r for r in re.findall(r'url\("([^"]+)"\)', estilos)]
    assert len(recursos) == 5
    for recurso in recursos:
        assert pedir(recurso)[0].status == 200


def test_solo_escucha_en_este_ordenador(servidor):
    assert servidor.server_address[0] == "127.0.0.1"


@pytest.mark.parametrize("host", ["malo.example", "127.0.0.1.malo.example", "localhost"])
def test_rechaza_otros_hosts(pedir, host):
    respuesta, texto = pedir("/?dominio=paypa1.example", host=host)
    assert respuesta.status == 403
    assert "paypa1" not in texto


def test_en_codespaces_acepta_solo_su_propio_enlace(monkeypatch):
    monkeypatch.setenv("CODESPACE_NAME", "mi-espacio")
    monkeypatch.setenv("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN", "app.github.dev")
    assert "mi-espacio-8765.app.github.dev" in hosts_permitidos(8765)
    assert len(hosts_permitidos(8765)) == 3


def test_solo_acepta_get(pedir):
    assert pedir("/", metodo="POST")[0].status == 501


def test_no_se_puede_salir_de_la_carpeta(pedir):
    assert pedir("/../servidor.py")[0].status == 404
    assert pedir("/estaticos/estilos.css")[0].status == 404


def test_una_partida_completa(pedir):
    aciertos = 0
    for numero, ronda in enumerate(partida(7)):
        respuesta = "oficial" if ronda.oficial else "sospechoso"
        ruta = f"/jugar?semilla=7&ronda={numero}&aciertos={aciertos}&respuesta={respuesta}"
        _, texto = pedir(ruta)
        aciertos += 1
        assert "Bien visto" in texto
        assert f"aciertos={aciertos}" in texto
    assert "<h1>6 de 6</h1>" in pedir("/jugar?semilla=7&ronda=6&aciertos=6")[1]


def test_la_pregunta_no_revela_la_respuesta(pedir):
    ronda = partida(7)[0]
    assert ronda.leccion not in pedir("/jugar?semilla=7&ronda=0")[1]


@pytest.mark.parametrize("valor", ["-1", "abc", "9" * 5000, "%C2%B2", "1e9"])
def test_numeros_manipulados(pedir, valor):
    ruta = f"/jugar?semilla={valor}&ronda={valor}&aciertos={valor}"
    assert pedir(ruta)[0].status == 200


def test_el_reto(pedir):
    assert "Pillado" in pedir("/reto?nombre=1uzbrava")[1]
    assert "Sospecho de ti" in pedir("/reto?nombre=luzbraba")[1]
    assert "oficial" in pedir("/reto?nombre=luzbrava")[1]
    assert "punto ciego" in pedir("/reto?nombre=patata")[1]


def test_compara_letra_a_letra(pedir):
    _, texto = pedir("/?dominio=paypa1.example")
    assert '<b class="cambia">1</b>' in texto
    assert '<b class="original">l</b>' in texto
    assert "es un número" in texto
    assert "Letra a letra" not in pedir("/?dominio=www.correos.es")[1]


def test_la_boya_y_los_motivos_llevan_sus_datos(pedir):
    _, texto = pedir("/?dominio=santander.acceso-clientes.example")
    assert 'id="mar" data-nota="75"' in texto
    assert 'data-foco="santander"' in texto
    assert 'data-foco="acceso clientes"' in texto


def test_el_informe(pedir):
    _, texto = pedir("/informe?dominio=dgt-multa-pago.example")
    for esperado in ("Guardar como PDF", "017", "no es un peritaje", "dgt-multa-pago.example"):
        assert esperado in texto


def test_las_rutas_no_necesitan_la_red():
    """La versión pública las ejecuta en el navegador, donde no hay servidor que valga."""
    codigo = (
        "import sys, cazaphish.web.rutas;"
        "sys.exit(bool({'http.server', 'socket', 'sqlite3', 'webbrowser'} & set(sys.modules)))"
    )
    assert subprocess.run([sys.executable, "-c", codigo]).returncode == 0


def test_recien_vistos_vacio_explica_como_empezar(pedir):
    respuesta, texto = pedir("/vistos")
    assert respuesta.status == 200
    assert "cazaphish vigilar" in texto


def test_recien_vistos_no_enlaza_a_los_dominios(pedir, ruta_historial):
    historial.guardar([analizar("bbva-login.example")], ruta_historial)
    _, texto = pedir("/vistos")
    assert "bbva-login[.]example" in texto
    assert 'href="/?dominio=bbva-login.example"' in texto
    assert "http" not in texto.split("<main>")[1]


def test_recien_vistos_escapa_un_historial_manipulado(pedir, ruta_historial):
    historial.guardar([analizar("bbva-login.example")], ruta_historial)
    with sqlite3.connect(ruta_historial) as conexion:
        conexion.execute("UPDATE vistos SET dominio = ?, motivo = ?", (ATAQUE, ATAQUE))
    conexion.close()
    assert "<script>" not in pedir("/vistos")[1]


def test_recien_vistos_con_el_historial_danado(pedir, ruta_historial):
    ruta_historial.write_text("esto no es una base de datos" * 100)
    respuesta, texto = pedir("/vistos")
    assert respuesta.status == 500
    assert "No puedo leer el historial" in texto


def test_la_version_publica_explica_que_hay_que_instalarlo():
    codigo, texto = responder("/vistos", "")
    assert codigo == 200
    assert "necesita el programa instalado" in texto


@pytest.mark.parametrize("origen, consultas", [("same-origin", 1), ("none", 1), ("cross-site", 0)])
def test_otra_web_no_puede_lanzar_consultas(servidor, monkeypatch, origen, consultas):
    hechas = []
    respuestas = (404, ""), (503, "")
    monkeypatch.setattr(registros, "consultar", lambda d: hechas.append(d) or respuestas)
    conexion = http.client.HTTPConnection("127.0.0.1", servidor.server_port, timeout=5)
    conexion.request("GET", "/?dominio=malo.com&fondo=si", headers={"Sec-Fetch-Site": origen})
    assert conexion.getresponse().status == 200
    conexion.close()
    assert len(hechas) == consultas
