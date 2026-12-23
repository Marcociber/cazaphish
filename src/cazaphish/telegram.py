"""Los avisos por Telegram. Conecta con tu bot y guarda su clave solo en tu ordenador.

La clave da control total del bot y Telegram obliga a ponerla en la dirección. Por eso
ningún error enseña la dirección ni el fallo original: los mensajes los escribimos aquí.
"""

import json
import os
import re
import time
import urllib.error
import urllib.request
from http.client import HTTPException
from pathlib import Path

from cazaphish import historial

_ESPERA = 25  # Segundos. Tiene que superar a _ESCUCHA.
_ESCUCHA = 10  # Segundos que Telegram retiene la respuesta si aún no hay mensajes.
_MAXIMO_BYTES = 1024 * 1024
_ERRORES = {
    401: "Telegram no reconoce esa clave. Cópiala entera desde @BotFather.",
    404: "Telegram no reconoce esa clave. Cópiala entera desde @BotFather.",
    409: "Otro programa ya usa este bot. Crea uno solo para Cazaphish.",
    429: "Telegram pide ir más despacio. Espera unos minutos.",
}


class ErrorDeTelegram(Exception):
    """No se ha podido hablar con Telegram. Su texto nunca contiene la clave."""


def ruta_por_defecto() -> Path:
    return historial.ruta_por_defecto().with_name("telegram.json")


def _llamar(clave: str, metodo: str, **datos):
    # Con este formato, la clave no puede cambiar la dirección a la que llamamos.
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", clave):
        raise ErrorDeTelegram("Eso no parece una clave. Es como 123456:ABC-def.")
    peticion = urllib.request.Request(
        f"https://api.telegram.org/bot{clave}/{metodo}",
        data=json.dumps(datos).encode(),
        headers={"Content-Type": "application/json"},
    )
    # "from None" oculta el error original, que podría llevar la clave.
    try:
        with urllib.request.urlopen(peticion, timeout=_ESPERA) as respuesta:
            return json.loads(respuesta.read(_MAXIMO_BYTES))["result"]
    except urllib.error.HTTPError as error:
        mensaje = _ERRORES.get(error.code, f"Telegram ha respondido con el error {error.code}.")
        raise ErrorDeTelegram(mensaje) from None
    except (OSError, HTTPException, ValueError, KeyError, TypeError):
        raise ErrorDeTelegram("No he podido conectar con Telegram.") from None


def nombre_del_bot(clave: str) -> str:
    return _llamar(clave, "getMe")["username"]


def esperar_inicio(clave: str, codigo: str, segundos: float = 180) -> int:
    """Devuelve el chat que envía el código. Así nadie más puede apuntarse a los avisos."""
    final = time.monotonic() + segundos
    siguiente = 0
    while time.monotonic() < final:
        for novedad in _llamar(clave, "getUpdates", offset=siguiente, timeout=_ESCUCHA):
            siguiente = novedad["update_id"] + 1
            mensaje = novedad.get("message", {})
            es_privado = mensaje.get("chat", {}).get("type") == "private"
            if es_privado and mensaje.get("text") == f"/start {codigo}":
                return mensaje["chat"]["id"]
    raise ErrorDeTelegram("No me ha llegado tu «Iniciar» a tiempo. Vuelve a intentarlo.")


def enviar(clave: str, chat: int, texto: str) -> None:
    # Sin vista previa: para crearla, Telegram visitaría los enlaces del mensaje.
    _llamar(
        clave, "sendMessage", chat_id=chat, text=texto, link_preview_options={"is_disabled": True}
    )


def guardar(clave: str, chat: int, ruta: Path) -> None:
    ruta.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    borrar(ruta)
    # 0o600: en macOS y Linux, solo tu usuario puede leerlo, ya desde que se crea.
    descriptor = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with open(descriptor, "w", encoding="utf-8") as archivo:
        json.dump({"clave": clave, "chat": chat}, archivo)


def borrar(ruta: Path) -> None:
    ruta.unlink(missing_ok=True)
