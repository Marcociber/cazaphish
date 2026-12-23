"""Prepara en _site/ los archivos de la versión pública. Uso: python pagina/construir.py

Antes hay que descargar Pyodide: npm ci --prefix pagina
"""

import shutil
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PAGINA = RAIZ / "pagina"
MOTOR = RAIZ / "src" / "cazaphish"
PYODIDE = PAGINA / "node_modules" / "pyodide"
ARCHIVOS_DE_PYODIDE = (
    "pyodide.mjs",
    "pyodide.asm.mjs",
    "pyodide.asm.wasm",
    "python_stdlib.zip",
    "pyodide-lock.json",
)


def construir(destino: Path) -> None:
    shutil.rmtree(destino, ignore_errors=True)
    (destino / "pyodide").mkdir(parents=True)
    for nombre in ("index.html", "app.js"):
        shutil.copy(PAGINA / nombre, destino)
    for archivo in (MOTOR / "web" / "estaticos").iterdir():
        shutil.copy(archivo, destino)
    for nombre in ARCHIVOS_DE_PYODIDE:
        shutil.copy(PYODIDE / nombre, destino / "pyodide")
    with zipfile.ZipFile(destino / "cazaphish.zip", "w", zipfile.ZIP_DEFLATED) as motor:
        for archivo in sorted(MOTOR.rglob("*")):
            if archivo.suffix in (".py", ".json"):
                motor.write(archivo, archivo.relative_to(MOTOR.parent).as_posix())


if __name__ == "__main__":
    construir(RAIZ / "_site")
    print("Lista en _site/. Para verla: python -m http.server --directory _site")
