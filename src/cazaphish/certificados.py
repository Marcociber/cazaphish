"""Sacar los nombres de dominio de los certificados. Aquí no hay red: solo bytes.

Los registros públicos entregan los certificados en bloques de 256, llamados "tiles". El
formato está en https://c2sp.org/static-ct-api. Cualquiera puede registrar un certificado
con datos raros, así que comprobamos cada longitud antes de leer.
"""

from collections.abc import Iterator

ENTRADAS_POR_BLOQUE = 256

_PRECERTIFICADO = 1
_LARGO_HUELLA = 32

# Etiquetas de ASN.1 DER, el formato binario de los certificados.
_BOOLEANO = 0x01
_CADENA_DE_BYTES = 0x04
_OID = 0x06
_SECUENCIA = 0x30
_EXTENSIONES = 0xA3
_NOMBRE_DNS = 0x82
# 2.5.29.17, "nombres alternativos": la lista de dominios que cubre el certificado.
_OID_NOMBRES = b"\x55\x1d\x11"


class DatosIlegibles(ValueError):
    """Los bytes no siguen el formato esperado."""


class _Lector:
    """Avanza por unos bytes sin salirse nunca de ellos."""

    def __init__(self, datos: bytes) -> None:
        self._datos = datos
        self._posicion = 0

    def quedan(self) -> bool:
        return self._posicion < len(self._datos)

    def bytes(self, cantidad: int) -> bytes:
        fin = self._posicion + cantidad
        if fin > len(self._datos):
            raise DatosIlegibles("Los datos terminan antes de tiempo.")
        trozo = self._datos[self._posicion : fin]
        self._posicion = fin
        return trozo

    def numero(self, tamano: int) -> int:
        return int.from_bytes(self.bytes(tamano), "big")

    def con_longitud(self, tamano: int) -> bytes:
        """Lee un campo que empieza diciendo cuánto ocupa."""
        return self.bytes(self.numero(tamano))

    def der(self) -> tuple[int, bytes]:
        """Lee un elemento DER y devuelve su etiqueta y su contenido."""
        etiqueta = self.numero(1)
        largo = self.numero(1)
        if largo >= 0x80:  # Las longitudes grandes dicen primero cuántos bytes usan.
            largo = self.numero(largo & 0x7F)
        return etiqueta, self.bytes(largo)

    def der_de_tipo(self, esperada: int) -> bytes:
        etiqueta, contenido = self.der()
        if etiqueta != esperada:
            raise DatosIlegibles("El certificado no tiene la estructura esperada.")
        return contenido


def nombres_del_bloque(bloque: bytes) -> Iterator[list[str]]:
    """Devuelve los nombres de cada certificado del bloque.

    Un certificado roto da una lista vacía, para no perder los demás.
    """
    lector = _Lector(bloque)
    while lector.quedan():
        lector.bytes(8)  # La fecha en que entró en el registro.
        es_precertificado = lector.numero(2) == _PRECERTIFICADO
        if es_precertificado:
            lector.bytes(_LARGO_HUELLA)
        certificado = lector.con_longitud(3)
        lector.con_longitud(2)  # Extensiones del registro, que no usamos.
        if es_precertificado:
            lector.con_longitud(3)
        lector.con_longitud(2)  # Huellas de quienes firman el certificado.
        try:
            yield _nombres(certificado, es_precertificado)
        except DatosIlegibles:
            yield []


def _nombres(certificado: bytes, es_precertificado: bool) -> list[str]:
    cuerpo = _Lector(certificado).der_de_tipo(_SECUENCIA)
    if not es_precertificado:
        # Un certificado completo lleva dentro el cuerpo y la firma. Un precertificado,
        # que se publica antes de emitirlo, llega ya sin la firma.
        cuerpo = _Lector(cuerpo).der_de_tipo(_SECUENCIA)

    campos = _Lector(cuerpo)
    while campos.quedan():
        etiqueta, contenido = campos.der()
        if etiqueta == _EXTENSIONES:
            return _nombres_de_extensiones(_Lector(contenido).der_de_tipo(_SECUENCIA))
    return []


def _nombres_de_extensiones(contenido: bytes) -> list[str]:
    extensiones = _Lector(contenido)
    while extensiones.quedan():
        extension = _Lector(extensiones.der_de_tipo(_SECUENCIA))
        if extension.der_de_tipo(_OID) != _OID_NOMBRES:
            continue
        etiqueta, valor = extension.der()
        if etiqueta == _BOOLEANO:  # Marca opcional de "extensión crítica".
            etiqueta, valor = extension.der()
        if etiqueta != _CADENA_DE_BYTES:
            raise DatosIlegibles("La lista de nombres no tiene la estructura esperada.")
        lista = _Lector(_Lector(valor).der_de_tipo(_SECUENCIA))
        nombres = []
        while lista.quedan():
            tipo, nombre = lista.der()
            if tipo == _NOMBRE_DNS:  # También puede haber correos o direcciones IP.
                nombres.append(nombre.decode("ascii", errors="replace"))
        return nombres
    return []
