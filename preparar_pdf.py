#!/usr/bin/env python3
"""
Conversión integral Markdown -> PDF mediante el normalizador y Pandoc + XeLaTeX.

Requisitos:
- Python 3
- Pandoc
- XeLaTeX (TeX Live o MiKTeX)
- preparar_pandoc.py en la misma carpeta
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def run_checked(command: list[str], description: str, cwd: Path | None = None) -> None:
    print(f"\n==> {description}")
    print(" ".join(f'"{part}"' if " " in part else part for part in command))
    try:
        subprocess.run(command, check=True, cwd=cwd)
    except FileNotFoundError as exc:
        raise SystemExit(
            f"\nERROR: No se encuentra '{command[0]}'. Comprueba la instalación y el PATH."
        ) from exc
    except subprocess.CalledProcessError as exc:
        raise SystemExit(
            f"\nERROR: {description} ha fallado (código {exc.returncode}). "
            "El mensaje de Pandoc/LaTeX anterior indica el punto que hay que revisar."
        ) from exc


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Normaliza un Markdown y lo convierte a PDF con Pandoc + XeLaTeX."
    )
    parser.add_argument("input", help="Markdown de entrada, por ejemplo todas_las_matematicas.md")
    parser.add_argument("-o", "--output", help="PDF de salida (por defecto: <nombre>_pandoc.pdf)")
    parser.add_argument("--engine", default="xelatex",
                        choices=("xelatex", "lualatex", "pdflatex"),
                        help="Motor LaTeX (por defecto: xelatex).")
    parser.add_argument("--keep-tex", action="store_true",
                        help="Conserva el .tex intermedio junto al PDF.")
    args = parser.parse_args()

    source = Path(args.input).expanduser().resolve()
    if not source.is_file():
        parser.error(f"No existe el archivo de entrada: {source}")

    script_dir = Path(__file__).resolve().parent
    normalizer = script_dir / "preparar_pandoc.py"
    if not normalizer.is_file():
        raise SystemExit(
            f"ERROR: No encuentro {normalizer}. Coloca ambos scripts en la misma carpeta."
        )

    pandoc = shutil.which("pandoc")
    engine = shutil.which(args.engine)
    if not pandoc:
        raise SystemExit("ERROR: Pandoc no está instalado o no está disponible en PATH.")
    if not engine:
        raise SystemExit(
            f"ERROR: No encuentro {args.engine}. Instala TeX Live/MiKTeX y revisa el PATH."
        )

    prepared = source.with_name(source.stem + "_pandoc.md")
    output = Path(args.output).expanduser().resolve() if args.output else source.with_name(
        source.stem + "_pandoc.pdf"
    )
    output.parent.mkdir(parents=True, exist_ok=True)

    run_checked(
        [sys.executable, str(normalizer), str(source), "--output", str(prepared)],
        "Normalizando Markdown, LaTeX e identificadores de encabezado"
    )

    command = [
        pandoc,
        str(prepared),
        "--from=markdown+tex_math_single_backslash+tex_math_dollars+header_attributes",
        "--standalone",
        f"--pdf-engine={args.engine}",
        "--pdf-engine-opt=-halt-on-error",
        "--variable=papersize:a4",
        "--variable=fontsize:11pt",
        "--variable=geometry:margin=2.2cm",
        "--resource-path",
        str(source.parent),
        "--output",
        str(output),
    ]
    run_checked(command, "Generando PDF", cwd=source.parent)

    print("\nConversión terminada.")
    print(f"Markdown original:  {source}")
    print(f"Markdown preparado: {prepared}")
    print(f"PDF:                {output}")
    if args.keep_tex:
        tex = output.with_suffix(".tex")
        tex_command = [
            pandoc, str(prepared),
            "--from=markdown+tex_math_single_backslash+tex_math_dollars+header_attributes",
            "--standalone", "--to=latex",
            "--variable=papersize:a4", "--variable=fontsize:11pt",
            "--variable=geometry:margin=2.2cm",
            "--resource-path", str(source.parent),
            "--output", str(tex),
        ]
        run_checked(tex_command, "Guardando LaTeX intermedio", cwd=source.parent)
        print(f"LaTeX intermedio:   {tex}")
    print("\nEl Markdown original no se ha modificado.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
