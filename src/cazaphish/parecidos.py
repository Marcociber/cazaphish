"""Paso 2: herramientas para medir si dos palabras se parecen."""

import re
import unicodedata

# Letras de otros alfabetos que a simple vista parecen latinas.
_OTROS_ALFABETOS = {
    # Cirílico
    "а": "a", "в": "b", "с": "c", "ԁ": "d", "е": "e", "һ": "h", "і": "i", "ј": "j",
    "к": "k", "ӏ": "l", "м": "m", "н": "h", "о": "o", "р": "p", "ԛ": "q", "ѕ": "s",
    "т": "t", "у": "y", "ԝ": "w", "х": "x",
    # Griego
    "α": "a", "ε": "e", "ι": "i", "κ": "k", "ν": "v", "ο": "o", "ρ": "p", "τ": "t",
    "υ": "u", "χ": "x",
    # Latinas poco habituales
    "ı": "i", "ɑ": "a", "ɡ": "g", "ł": "l", "ø": "o", "đ": "d",
}  # fmt: skip
_NUMEROS = {"0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b"}
_TABLA = str.maketrans(_OTROS_ALFABETOS | _NUMEROS)


def esqueleto(texto: str) -> str:
    """Reduce un texto a "cómo se ve": "pаypa1", "páypal" y "paypal" dan lo mismo.

    Solo sirve para comparar dos esqueletos entre sí, no para mostrarlo.
    """
    separado = unicodedata.normalize("NFD", texto)  # "á" pasa a ser "a" y una tilde suelta.
    sin_tildes = "".join(c for c in separado if not unicodedata.combining(c))
    # La i, la l y el 1 se confunden, así que las tres acaban siendo "l".
    return sin_tildes.translate(_TABLA).replace("i", "l").replace("rn", "m").replace("vv", "w")


def distancia(a: str, b: str) -> int:
    """Cuántas erratas separan dos palabras (distancia de Damerau-Levenshtein).

    Cuenta como una errata añadir, quitar o cambiar una letra, o intercambiar dos seguidas.
    """
    anterior: list[int] = []
    actual = list(range(len(b) + 1))
    for i, letra_a in enumerate(a, 1):
        previa, anterior, actual = anterior, actual, [i]
        for j, letra_b in enumerate(b, 1):
            coste = min(
                anterior[j] + 1,  # quitar
                actual[j - 1] + 1,  # añadir
                anterior[j - 1] + (letra_a != letra_b),  # cambiar
            )
            if i > 1 and j > 1 and letra_a == b[j - 2] and a[i - 2] == letra_b:
                coste = min(coste, previa[j - 2] + 1)  # intercambiar
            actual.append(coste)
    return actual[-1]


def tramo_distinto(a: str, b: str) -> tuple[int, int]:
    """Cuántas letras coinciden al principio y al final. Lo de en medio es lo que cambia.

    "1uzbrava" y "luzbrava" dan (0, 7): solo cambia la primera.
    """
    corto = min(len(a), len(b))
    inicio = 0
    while inicio < corto and a[inicio] == b[inicio]:
        inicio += 1
    fin = 0
    while fin < corto - inicio and a[-1 - fin] == b[-1 - fin]:
        fin += 1
    return inicio, fin


def mezcla_alfabetos(texto: str) -> bool:
    """True si una misma palabra combina, por ejemplo, letras latinas y cirílicas."""
    alfabetos = {unicodedata.name(c, "?").split()[0] for c in texto if c.isalpha()}
    return len(alfabetos & {"LATIN", "CYRILLIC", "GREEK"}) > 1


def partes_al_azar(etiquetas: tuple[str, ...]) -> tuple[str, ...]:
    """Partes con un número seguido de una letra ("jv5x") o con siete cifras seguidas.

    Una sola no basta: Netlify, Vercel o Heroku añaden una a los nombres de sus clientes.
    Un número al final tampoco cuenta, porque es muy normal: "ana2001", "tienda24".
    """
    partes = "-".join(etiquetas).split("-")
    return tuple(p for p in partes if re.search(r"[0-9][a-z]|[0-9]{7}", p))
