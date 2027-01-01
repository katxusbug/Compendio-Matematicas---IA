#!/usr/bin/env python3
"""
Convierte Markdown exportado desde ChatGPT a PDF mediante:
1) preparar_pandoc.py (normalización de Markdown/LaTeX)
2) Pandoc + XeLaTeX (PDF con fórmulas renderizadas)

Requisitos:
- Python 3
- Pandoc instalado y disponible en PATH
- XeLaTeX instalado y disponible en PATH
- preparar_pandoc.py en la misma carpeta que este script
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def run_checked(command: list[str], description: str) -> None:
    print(f"\n==> {description}")
    print(" ".join(f'"{part}"' if " " in part else part for part in command))
    try:
        subprocess.run(command, check=True)
    except FileNotFoundError as exc:
        raise SystemExit(
            f"\nERROR: No se encuentra el ejecutable '{command[0]}'. "
            "Comprueba que está instalado y añadido al PATH."
        ) from exc
    except subprocess.CalledProcessError as exc:
        raise SystemExit(
            f"\nERROR: {description} ha fallado (código {exc.returncode}). "
            "Revisa el mensaje anterior de Pandoc/LaTeX."
        ) from exc


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Prepara un Markdown y lo convierte a PDF con Pandoc + XeLaTeX."
    )
    parser.add_argument("input", help="Archivo Markdown de entrada, por ejemplo todas_las_matematicas.md")
    parser.add_argument(
        "-o", "--output",
        help="PDF de salida. Por defecto: <nombre>_pandoc.pdf"
    )
    parser.add_argument(
        "--engine",
        default="xelatex",
        choices=("xelatex", "lualatex", "pdflatex"),
        help="Motor LaTeX para generar el PDF (por defecto: xelatex)."
    )
    args = parser.parse_args()

    source = Path(args.input).expanduser()
    if not source.is_file():
        parser.error(f"No existe el archivo de entrada: {source}")

    script_dir = Path(__file__).resolve().parent
    normalizer = script_dir / "preparar_pandoc.py"
    if not normalizer.is_file():
        raise SystemExit(
            f"ERROR: No encuentro {normalizer}. "
            "Coloca preparar_pdf.py y preparar_pandoc.py en la misma carpeta."
        )

    pandoc = shutil.which("pandoc")
    engine = shutil.which(args.engine)
    if not pandoc:
        raise SystemExit("ERROR: Pandoc no está instalado o no está disponible en PATH.")
    if not engine:
        raise SystemExit(
            f"ERROR: No encuentro {args.engine}. Instala una distribución LaTeX "
            "(por ejemplo TeX Live o MiKTeX) y asegúrate de que {args.engine} está en PATH."
        )

    prepared = source.with_name(source.stem + "_pandoc.md")
    output = Path(args.output).expanduser() if args.output else source.with_name(
        source.stem + "_pandoc.pdf"
    )

    # Reutiliza el normalizador ya preparado; nunca modifica el Markdown original.
    run_checked(
        [sys.executable, str(normalizer), str(source), "--output", str(prepared)],
        "Normalizando Markdown y LaTeX"
    )

    # Pandoc escribe ecuaciones matemáticas en el PDF a través del motor LaTeX.
    command = [
        pandoc,
        str(prepared),
        "--from=markdown+tex_math_single_backslash+tex_math_dollars",
        "--standalone",
        f"--pdf-engine={args.engine}",
        "--variable=papersize:a4",
        "--variable=fontsize:11pt",
        "--variable=geometry:margin=2.2cm",
        "--output",
        str(output),
    ]
    run_checked(command, "Generando PDF")

    print("\nConversión terminada.")
    print(f"Markdown original: {source}")
    print(f"Markdown preparado: {prepared}")
    print(f"PDF: {output}")
    print("\nEl archivo Markdown original no se ha modificado.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
