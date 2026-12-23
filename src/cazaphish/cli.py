"""Los comandos de la terminal. Aquí solo se muestra lo que decide el detector."""

import argparse
import os
import sys
import textwrap

from cazaphish import __version__
from cazaphish.detector import Resultado, analizar
from cazaphish.dominio import DominioInvalido

_COLORES = {"alto": "31", "medio": "33", "bajo": "32"}
_VEREDICTOS = {
    "alto": "MUY SOSPECHOSO",
    "medio": "SOSPECHOSO",
    "bajo": "SIN SEÑALES CLARAS",
}
_AVISO = (
    "Esto es una pista, no una prueba. Un dominio legítimo puede dar una nota alta y uno "
    "peligroso puede dar 0. Cazaphish no visita las páginas."
)

# .example está reservado (RFC 2606): nadie puede registrar estos dominios.
EJEMPLOS = (
    ("www.correos.es", "Un dominio oficial, para comparar."),
    ("paypa1.example", "El último carácter es un 1, no una l."),
    ("netfliix.example", "Sobra una letra."),
    ("santander.acceso-clientes.example", "La marca está en el subdominio."),
    ("dgt-multa-pago.example", "Marca, miedo y prisa en el mismo nombre."),
    ("аmazon.example", "La primera letra es una а cirílica."),
    ("panaderia-lola.example", "Un negocio cualquiera."),
)


def _pintar(texto: str, nivel: str) -> str:
    if not sys.stdout.isatty() or "NO_COLOR" in os.environ:
        return texto
    return f"\x1b[1;{_COLORES[nivel]}m{texto}\x1b[0m"


def _parrafo(texto: str, sangria: str = "  ") -> str:
    return textwrap.fill(texto, 80, initial_indent=sangria, subsequent_indent=sangria)


def _cabecera(r: Resultado) -> str:
    barra = "█" * round(r.nota / 5)
    return _pintar(f"[{barra:░<20}] {r.nota}/100  {_VEREDICTOS[r.nivel]}", r.nivel)


def _mostrar(r: Resultado) -> None:
    print(f"\n{r.dominio.texto}")
    if r.dominio.ascii != r.dominio.texto:
        print(f"  (por dentro: {r.dominio.ascii})")
    print(f"  {_cabecera(r)}\n")
    if r.aclaracion:
        print(_parrafo(r.aclaracion))
    elif not r.motivos:
        print(_parrafo("No se parece a ninguna marca de la lista ni tiene señales raras."))
    for motivo in r.motivos:
        print(f"  +{motivo.puntos}  {motivo.senal.titulo}")
        print(_parrafo(motivo.detalle, "       "))
        print(_parrafo(f"Qué es: {motivo.senal.que_es}", "       "))
        print(_parrafo(f"Por qué: {motivo.senal.por_que}", "       "))
        print(_parrafo(f"Protégete: {motivo.senal.como_protegerse}", "       "))
        print()
    if r.marca and r.motivos:
        print(f"  Web oficial de {r.marca.nombre}: {r.marca.oficiales[0]}")


def _comando_analizar(args: argparse.Namespace) -> int:
    codigo = 0
    for texto in args.dominio:
        try:
            _mostrar(analizar(texto))
        except DominioInvalido as error:
            # ascii() muestra los caracteres de control sin ejecutarlos.
            print(f"No puedo analizar {ascii(texto)}: {error}", file=sys.stderr)
            codigo = 2
    if codigo == 0 or len(args.dominio) > 1:
        print("\n" + _parrafo(_AVISO))
    return codigo


def _comando_demo(args: argparse.Namespace) -> int:
    print("\nEjemplos de Cazaphish. Salvo el primero, son dominios inventados.")
    for texto, comentario in EJEMPLOS:
        resultado = analizar(texto)
        print(f"\n  {resultado.dominio.texto}")
        print(f"  {_cabecera(resultado)}")
        print(_parrafo(comentario))
        for motivo in resultado.motivos:
            print(f"    +{motivo.puntos}  {motivo.senal.titulo}")
    print("\n  Para ver la explicación completa de uno:")
    print("    cazaphish analizar paypa1.example\n")
    print(_parrafo(_AVISO))
    return 0


def _crear_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cazaphish",
        description="Detecta dominios que imitan a marcas conocidas y explica por qué.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    comandos = parser.add_subparsers(required=True, metavar="COMANDO")

    p = comandos.add_parser("analizar", help="puntúa un dominio de 0 a 100 y explica los motivos")
    p.add_argument("dominio", nargs="+", metavar="DOMINIO", help="un dominio o una URL")
    p.set_defaults(ejecutar=_comando_analizar)

    p = comandos.add_parser("demo", help="enseña ejemplos ficticios, sin internet")
    p.set_defaults(ejecutar=_comando_demo)
    return parser


def main(argv: list[str] | None = None) -> int:
    # Algunas terminales de Windows no usan UTF-8 y fallarían con "█" o letras cirílicas.
    for salida in (sys.stdout, sys.stderr):
        if hasattr(salida, "reconfigure"):
            salida.reconfigure(encoding="utf-8", errors="replace")
    args = _crear_parser().parse_args(argv)
    return args.ejecutar(args)
