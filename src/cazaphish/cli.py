"""Los comandos de la terminal. Aquí solo se muestra lo que decide el detector."""

import argparse
import os
import secrets
import sqlite3
import sys
import textwrap
import time
from datetime import datetime
from getpass import getpass

from cazaphish import __version__, a_fondo, historial, registros, telegram
from cazaphish.detector import AVISO, VEREDICTOS, Resultado, analizar
from cazaphish.dominio import DominioInvalido, desactivar
from cazaphish.registros import ErrorDeRed
from cazaphish.vigilante import DOMINIOS_DEMO, Vigilante
from cazaphish.web import servidor

_COLORES = {"alto": "31", "medio": "33", "bajo": "32"}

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
    return _pintar(f"[{barra:░<20}] {r.nota}/100  {VEREDICTOS[r.nivel].upper()}", r.nivel)


def _mostrar(r: Resultado) -> None:
    print(f"\n{r.dominio.texto}")
    if r.dominio.ascii != r.dominio.texto:
        print(f"  (por dentro: {r.dominio.ascii})")
    print(f"  {_cabecera(r)}\n")
    for titulo, texto in r.hallazgos:
        print(_parrafo(f"{titulo}: {texto}") + "\n")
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
            resultado = analizar(texto)
            if args.a_fondo:
                resultado = a_fondo.mirar(resultado, registros.consultar)
            _mostrar(resultado)
        except DominioInvalido as error:
            # ascii() muestra los caracteres de control sin ejecutarlos.
            print(f"No puedo analizar {ascii(texto)}: {error}", file=sys.stderr)
            codigo = 2
    if codigo == 0 or len(args.dominio) > 1:
        print("\n" + _parrafo(AVISO))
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
    print(_parrafo(AVISO))
    return 0


def _mostrar_hallazgo(r: Resultado) -> None:
    print(f"  {datetime.now():%H:%M:%S}  {desactivar(r.dominio.texto)}")
    if r.dominio.ascii != r.dominio.texto:
        print(f"            por dentro: {desactivar(r.dominio.ascii)}")
    print(f"            {_cabecera(r)}")
    marca = f"{r.marca.nombre}. " if r.marca else ""
    print(f"            {marca}{r.motivos[0].senal.titulo}\n", flush=True)


def _progreso(v: Vigilante) -> str:
    return (
        f"{v.revisados} dominios revisados, {v.sospechosos} sospechosos, "
        f"{v.bytes_leidos / 1_000_000:.0f} MB descargados"
    )


def _comando_vigilar(args: argparse.Namespace) -> int:
    vigilante = Vigilante(args.nota)
    if args.demo:
        print("\nDemostración con dominios inventados. No usa internet ni guarda nada.\n")
        for nombre in DOMINIOS_DEMO:
            time.sleep(0.4)
            for resultado in vigilante.revisar([nombre]):
                _mostrar_hallazgo(resultado)
        print(f"  {vigilante.revisados} dominios revisados, {vigilante.sospechosos} sospechosos.\n")
        print(_parrafo(AVISO))
        return 0

    print(f"\nLeyendo certificados nuevos durante {args.minutos} min. Ctrl+C para parar.")
    print("Gasta unos 20 MB por minuto. No visita ninguno de los dominios.\n", flush=True)
    ruta = historial.ruta_por_defecto()
    en_terminal = sys.stdout.isatty()
    codigo = 0
    try:
        for hallazgos in vigilante.vigilar(args.minutos * 60):
            if en_terminal:
                print("\r\x1b[K", end="")  # Borra la línea de progreso.
            if hallazgos:
                historial.guardar(hallazgos, ruta)
            for resultado in hallazgos:
                _mostrar_hallazgo(resultado)
            if en_terminal:
                print(f"  {_progreso(vigilante)}", end="", flush=True)
    except KeyboardInterrupt:
        pass
    except ErrorDeRed as error:
        print(f"\nNo puedo seguir leyendo los registros. {error}", file=sys.stderr)
        codigo = 1
    except (OSError, sqlite3.Error) as error:
        print(f"\nNo puedo guardar el historial en {ruta}: {error}", file=sys.stderr)
        codigo = 1
    print(f"\n\n  {_progreso(vigilante)}.")
    if vigilante.bloques_saltados:
        print(_parrafo("Tu conexión o tu ordenador no daban abasto y me he saltado certificados."))
    if vigilante.sospechosos:
        print("  Para volver a verlos: cazaphish vistos")
    print("\n" + _parrafo(AVISO))
    return codigo


def _comando_vistos(args: argparse.Namespace) -> int:
    ruta = historial.ruta_por_defecto()
    try:
        if args.borrar:
            historial.borrar(ruta)
            print("Historial borrado.")
            return 0
        vistos = historial.ultimos(args.cantidad, ruta)
    except (OSError, sqlite3.Error) as error:
        print(f"No puedo leer el historial en {ruta}: {error}", file=sys.stderr)
        return 1
    if not vistos:
        print("Todavía no hay nada guardado. Empieza con: cazaphish vigilar")
        return 0
    print()
    for v in vistos:
        marca = f"{v.marca}. " if v.marca else ""
        print(f"  {v.fecha.astimezone():%d/%m/%Y %H:%M}  {v.nota}/100  {desactivar(v.dominio)}")
        print(f"                    {marca}{v.motivo}")
    print("\n" + _parrafo(AVISO))
    return 0


def _comando_telegram(args: argparse.Namespace) -> int:
    ruta = telegram.ruta_por_defecto()
    try:
        if args.borrar:
            telegram.borrar(ruta)
            print("Clave borrada de este ordenador.")
            print("Para anularla del todo, envía /revoke a @BotFather.")
            return 0
        print("\n  1. En Telegram, abre https://t.me/BotFather y envíale /newbot.")
        print("  2. Copia la clave que te da y pégala aquí. No se verá al pegarla.\n")
        clave = getpass("  Clave del bot: ").strip()
        bot = telegram.nombre_del_bot(clave)
        codigo = secrets.token_urlsafe(16)
        print(f"\n  3. Abre este enlace y pulsa «Iniciar»: https://t.me/{bot}?start={codigo}")
        print(f"     Desde otro dispositivo, envía a @{bot}: /start {codigo}")
        print("\n  Espero 3 minutos. Ctrl+C para cancelar.", flush=True)
        chat = telegram.esperar_inicio(clave, codigo)
        telegram.enviar(clave, chat, "🎣 Cazaphish está conectado. Esto es una prueba.")
        telegram.guardar(clave, chat, ruta)
    except (KeyboardInterrupt, EOFError):
        print("\nCancelado. No he guardado nada.")
        return 1
    except telegram.ErrorDeTelegram as error:
        print(f"\n{error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"\nNo puedo usar el archivo {ruta}: {error.strerror}", file=sys.stderr)
        return 1
    print(f"\n  Listo: te he enviado un mensaje de prueba. La clave está en {ruta}")
    print("  No compartas ese archivo. Para quitarla: cazaphish telegram --borrar")
    return 0


def _comando_web(args: argparse.Namespace) -> int:
    try:
        servidor.iniciar(args.puerto, abrir_navegador=not args.sin_navegador)
    except OSError as error:
        print(f"No puedo usar el puerto {args.puerto}: {error.strerror}", file=sys.stderr)
        print("Prueba con otro: cazaphish web --puerto 9000", file=sys.stderr)
        return 1
    return 0


def _puerto(texto: str) -> int:
    puerto = int(texto)
    if not 1024 <= puerto <= 65535:
        raise ValueError
    return puerto


def _entre(minimo: int, maximo: int):
    def leer(texto: str) -> int:
        numero = int(texto)
        if not minimo <= numero <= maximo:
            raise argparse.ArgumentTypeError(f"tiene que estar entre {minimo} y {maximo}")
        return numero

    return leer


def _crear_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cazaphish",
        description="Detecta dominios que imitan a marcas conocidas y explica por qué.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    comandos = parser.add_subparsers(required=True, metavar="COMANDO")

    p = comandos.add_parser("analizar", help="puntúa un dominio de 0 a 100 y explica los motivos")
    p.add_argument("dominio", nargs="+", metavar="DOMINIO", help="un dominio o una URL")
    p.add_argument(
        "--a-fondo",
        action="store_true",
        help="pregunta por internet cuándo se registró y si tiene correo",
    )
    p.set_defaults(ejecutar=_comando_analizar)

    p = comandos.add_parser("demo", help="enseña ejemplos ficticios, sin internet")
    p.set_defaults(ejecutar=_comando_demo)

    p = comandos.add_parser("vigilar", help="busca dominios sospechosos en certificados nuevos")
    p.add_argument("--minutos", type=_entre(1, 1440), default=10, help="por defecto, 10")
    p.add_argument(
        "--nota", type=_entre(1, 100), default=60, help="nota mínima para avisar; por defecto, 60"
    )
    p.add_argument("--demo", action="store_true", help="dominios inventados y sin internet")
    p.set_defaults(ejecutar=_comando_vigilar)

    p = comandos.add_parser("vistos", help="enseña los sospechosos que ha guardado vigilar")
    p.add_argument("--cantidad", type=_entre(1, 1000), default=20, help="por defecto, 20")
    p.add_argument("--borrar", action="store_true", help="borra todo el historial")
    p.set_defaults(ejecutar=_comando_vistos)

    p = comandos.add_parser("telegram", help="conecta tu bot de Telegram")
    p.add_argument("--borrar", action="store_true", help="borra la clave de este ordenador")
    p.set_defaults(ejecutar=_comando_telegram)

    p = comandos.add_parser("web", help="abre el panel, los juegos y el informe en tu navegador")
    p.add_argument("--puerto", type=_puerto, default=8765, help="por defecto, 8765")
    p.add_argument("--sin-navegador", action="store_true", help="no abre el navegador")
    p.set_defaults(ejecutar=_comando_web)
    return parser


def main(argv: list[str] | None = None) -> int:
    # Algunas terminales de Windows no usan UTF-8 y fallarían con "█" o letras cirílicas.
    for salida in (sys.stdout, sys.stderr):
        if hasattr(salida, "reconfigure"):
            salida.reconfigure(encoding="utf-8", errors="replace")
    args = _crear_parser().parse_args(argv)
    return args.ejecutar(args)
