import io
import json
import os
import urllib.error

import pytest

from cazaphish import cli, telegram
from cazaphish.telegram import ErrorDeTelegram

CLAVE = "123456:clave-SECRETA_de-prueba"


@pytest.fixture
def ruta(monkeypatch, tmp_path):
    destino = tmp_path / "datos" / "telegram.json"
    monkeypatch.setattr(telegram, "ruta_por_defecto", lambda: destino)
    return destino


@pytest.fixture
def falso_telegram(monkeypatch):
    """Sustituye la red. Cada método responde lo que diga `respuestas`."""
    respuestas, llamadas = {"getMe": {"username": "mi_bot"}, "sendMessage": {}}, []

    def abrir(peticion, timeout):
        metodo = peticion.full_url.rsplit("/", 1)[1]
        assert peticion.full_url == f"https://api.telegram.org/bot{CLAVE}/{metodo}"
        llamadas.append((metodo, json.loads(peticion.data)))
        respuesta = respuestas[metodo]
        if isinstance(respuesta, Exception):
            raise respuesta
        if isinstance(respuesta, bytes):
            return io.BytesIO(respuesta)
        return io.BytesIO(json.dumps({"ok": True, "result": respuesta}).encode())

    monkeypatch.setattr(telegram.urllib.request, "urlopen", abrir)
    return respuestas, llamadas


def mensaje(numero, chat, texto, tipo="private"):
    return {
        "update_id": numero,
        "message": {"chat": {"id": chat, "type": tipo}, "text": texto},
    }


def test_solo_acepta_el_chat_que_envia_el_codigo(falso_telegram):
    respuestas, _ = falso_telegram
    respuestas["getUpdates"] = [
        {"update_id": 1},
        mensaje(2, 66, "/start"),
        mensaje(3, 66, "/start otro"),
        mensaje(4, 66, "/start bueno", "group"),
        mensaje(5, 7, "/start bueno"),
    ]
    assert telegram.esperar_inicio(CLAVE, "bueno") == 7


def test_deja_de_esperar(falso_telegram):
    falso_telegram[0]["getUpdates"] = []
    with pytest.raises(ErrorDeTelegram, match="a tiempo"):
        telegram.esperar_inicio(CLAVE, "bueno", segundos=0.01)


@pytest.mark.parametrize(
    "clave", ["", "hola", "123456:abc/../otro", "123456:abc\n", "1:a?b", "1:a@malo.example"]
)
def test_rechaza_claves_raras_sin_conectarse(falso_telegram, clave):
    with pytest.raises(ErrorDeTelegram, match="no parece"):
        telegram.nombre_del_bot(clave)
    assert falso_telegram[1] == []


@pytest.mark.parametrize(
    "fallo",
    [
        urllib.error.HTTPError(f"https://x/bot{CLAVE}/getMe", 401, CLAVE, {}, None),
        urllib.error.HTTPError(f"https://x/bot{CLAVE}/getMe", 500, CLAVE, {}, None),
        urllib.error.URLError(CLAVE),
        TimeoutError(CLAVE),
        CLAVE.encode(),
        b"[]",
    ],
)
def test_ningun_error_ensena_la_clave(falso_telegram, ruta, monkeypatch, capsys, fallo):
    falso_telegram[0]["getMe"] = fallo
    monkeypatch.setattr(cli, "getpass", lambda texto: CLAVE)
    assert cli.main(["telegram"]) == 1
    salida = capsys.readouterr()
    assert "Telegram" in salida.err
    assert "SECRETA" not in salida.out + salida.err
    assert not ruta.exists()


def test_conectar_y_borrar(falso_telegram, ruta, monkeypatch, capsys):
    respuestas, llamadas = falso_telegram
    respuestas["getUpdates"] = [mensaje(1, 7, "/start codigo")]
    monkeypatch.setattr(cli, "getpass", lambda texto: f" {CLAVE}\n")
    monkeypatch.setattr(cli.secrets, "token_urlsafe", lambda n: "codigo")

    assert cli.main(["telegram"]) == 0
    salida = capsys.readouterr().out
    assert "https://t.me/mi_bot?start=codigo" in salida
    assert "SECRETA" not in salida
    metodo, datos = llamadas[-1]
    assert (metodo, datos["chat_id"]) == ("sendMessage", 7)
    assert datos["link_preview_options"] == {"is_disabled": True}
    assert json.loads(ruta.read_text(encoding="utf-8")) == {"clave": CLAVE, "chat": 7}

    assert cli.main(["telegram", "--borrar"]) == 0
    assert not ruta.exists()


@pytest.mark.skipif(os.name == "nt", reason="Windows no usa estos permisos")
def test_solo_tu_usuario_puede_leer_la_clave(ruta):
    ruta.parent.mkdir()
    ruta.write_text("antiguo")
    ruta.chmod(0o644)
    telegram.guardar(CLAVE, 7, ruta)
    assert ruta.stat().st_mode & 0o777 == 0o600


def test_cancelar_no_guarda_nada(ruta, monkeypatch, capsys):
    def cancelar(texto):
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "getpass", cancelar)
    assert cli.main(["telegram"]) == 1
    assert "Cancelado" in capsys.readouterr().out
    assert not ruta.exists()
