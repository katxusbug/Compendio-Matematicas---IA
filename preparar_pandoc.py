#!/usr/bin/env python3
"""
Prepara Markdown exportado desde ChatGPT para Pandoc (DOCX/PDF/HTML).

Mejoras:
- Convierte envoltorios de imágenes MathJax cuya descripción contiene LaTeX.
- Normaliza delimitadores y barras invertidas duplicadas sin destruir \\ de matrices.
- Repara marcadores de listas escapados.
- Repara identificadores de encabezado incompatibles con Pandoc (por ejemplo,
  IDs que contienen \\mathbb), manteniendo intacto el título visible.
- Conserva el Markdown original y escribe un archivo derivado.
"""
from __future__ import annotations

import argparse
import re
import unicodedata
from pathlib import Path
from collections import Counter

IMAGE_RE = re.compile(
    r"\[!\[(?P<alt>.*?)\]\[(?P<ref>image\d+)\]\]\((?P<url>(?:\\.|[^)])*)\)"
)

HEADER_ID_RE = re.compile(
    r"(?m)^([ \t]{0,3}#{1,6}[ \t]+.*?)[ \t]+\{#([^}\r\n]+)\}[ \t]*$"
)

def safe_header_id(identifier: str) -> str:
    """Convierte un ID arbitrario en un identificador ASCII estable."""
    normalized = unicodedata.normalize("NFKD", identifier)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9-]+", "-", ascii_text)
    slug = re.sub(r"-{2,}", "-", slug).strip("-")
    return slug or "seccion"

def repair_header_attributes(text: str, stats: Counter) -> str:
    """
    Corrige únicamente IDs explícitos de encabezado que contienen caracteres
    no permitidos. El texto del encabezado (incluidas las fórmulas) no cambia.
    """
    def fix(match: re.Match[str]) -> str:
        old_id = match.group(2)
        if re.fullmatch(r"[A-Za-z0-9_-]+", old_id):
            return match.group(0)
        new_id = safe_header_id(old_id)
        stats["header_ids_repaired"] += 1
        stats["header_ids_repaired_examples"] += 1
        return f"{match.group(1)} {{#{new_id}}}"

    return HEADER_ID_RE.sub(fix, text)

def collapse_latex_backslashes(text: str) -> str:
    """Reduce barras duplicadas sin destruir separadores de filas en substack."""

    # Protege los separadores \\ dentro de substack.
    placeholder = "LATEX_SUBSTACK_ROW_SEPARATOR"
    text = re.sub(
        r"(\\substack\{[^{}\n]*?)\\\\(?=[^{}\n]*\})",
        lambda m: m.group(1) + placeholder,
        text,
    )

    def fix(match: re.Match[str]) -> str:
        count = len(match.group(0))
        return "\\" * ((count + 1) // 2)

    text = re.sub(r"\\{2,}", fix, text)

    # Restaura los separadores originales.
    return text.replace(placeholder, r"\\")
def normalize_latex(text: str) -> str:
    text = re.sub(
        r"\\{2,3}\[(\d+(?:\.\d+)?(?:pt|em|ex))\]",
        lambda m: r"\\[" + m.group(1) + "]",
        text,
    )
    text = re.sub(r"\\{2,}(?=\|)", r"\\", text)
    text = collapse_latex_backslashes(text)
    text = re.sub(r"\\+([_<>+=\-\*\[\]])", r"\1", text)

    text = re.sub(
        r"\\left\[\{([^{}]+)\\atop([^{}]+)\}\\right\]",
        lambda m: r"\left[\begin{matrix}" + m.group(1) + r"\\" +
                  m.group(2) + r"\end{matrix}\right]",
        text,
    )
    text = re.sub(
        r"\\left\\\{\{([^{}]+)\\atop([^{}]+)\\right\\\}",
        lambda m: r"\left\{\begin{matrix}" + m.group(1) + r"\\" +
                  m.group(2) + r"\end{matrix}\right\}",
        text,
    )
    text = text.replace(r"\centernot\implies", r"\nRightarrow")
    text = text.replace(r"\varprojlim", r"\lim_{\leftarrow}")
    text = text.replace(r"\rm ", r"\mathrm ")
    text = text.replace(r"\with", r"\mathbin{\&}")
    text = text.replace(r"\owedge", r"\mathbin{\star_{\mathrm{KN}}}")
    text = text.replace(r"\Sha", r"\mathrm{Ш}")

    accents = {
        r"\acute{a}": "á", r"\acute{e}": "é",
        r"\acute{i}": "í", r"\acute{o}": "ó",
        r"\acute{u}": "ú", r"\acute{A}": "Á",
        r"\acute{E}": "É", r"\acute{I}": "Í",
        r"\acute{O}": "Ó", r"\acute{U}": "Ú",
    }
    for source, target in accents.items():
        text = text.replace(source, target)
    return text.strip()

def replace_math_images(text: str) -> tuple[str, set[str], Counter]:
    converted_refs: set[str] = set()
    stats: Counter = Counter()

    def replace(match: re.Match[str]) -> str:
        alt = normalize_latex(match.group("alt"))
        ref = match.group("ref")
        url = match.group("url")
        converted_refs.add(ref)
        stats["math_image_wrappers_converted"] += 1

        line_start = text.rfind("\n", 0, match.start()) + 1
        line_end = text.find("\n", match.end())
        if line_end < 0:
            line_end = len(text)
        standalone = text[line_start:line_end].strip() == match.group(0)
        source_note = f"<!-- Original MathJax URL: {url} -->"
        if standalone:
            stats["display_math_from_images"] += 1
            return r"\[" + alt + r"\] " + source_note
        stats["inline_math_from_images"] += 1
        return r"\(" + alt + r"\) " + source_note

    return IMAGE_RE.sub(replace, text), converted_refs, stats


# Los enlaces exportados pueden contener comandos LaTeX sin delimitadores en
# el texto alternativo. Pandoc los pasa a LaTeX como texto y XeLaTeX falla
# con "Missing $ inserted". Extraemos la fórmula y conservamos la imagen.
MATH_LINK_RE = re.compile(
    r"(?m)^\[(?P<alt>[^\]\n]*\\(?:frac|dfrac|tfrac|sqrt|sum|int|prod|lim|mathbb|mathrm|mathbf|alpha|beta|gamma|theta|pi|left|right)[^\]\n]*)\]"
    r"\((?P<url>https?://[^)\s]+)\)[ \t]*$"
)

def repair_math_links(text: str, stats: Counter) -> str:
    """Convierte enlaces de imagen con LaTeX crudo en fórmula + imagen."""
    def replace(match: re.Match[str]) -> str:
        alt = match.group("alt").strip()
        url = match.group("url")
        pieces = alt.split("|", 1)
        main_label = pieces[0].strip()
        attribution = pieces[1].strip() if len(pieces) == 2 else ""

        formula_match = re.search(
            r"\\(?:frac|dfrac|tfrac|sqrt|sum|int|prod|lim|mathbb|mathrm|mathbf|alpha|beta|gamma|theta|pi|left|right)\b.*",
            main_label,
        )
        if not formula_match:
            safe_label = re.sub(r"\\([A-Za-z]+)", r"\\textbackslash{}\1", main_label)
            stats["math_link_labels_sanitized"] += 1
            suffix = f" (Fuente: {attribution})" if attribution else ""
            return f"[{safe_label}{suffix}]({url})"

        formula = normalize_latex(formula_match.group(0).strip())
        description = main_label[:formula_match.start()].strip().rstrip(".:")
        if not description:
            description = "Gráfico de la ecuación"
        source_note = f" (Fuente: {attribution})" if attribution else ""
        stats["math_links_repaired"] += 1
        return (
            f"{description}{source_note}\n\n"
            f"\\[{formula}\\]\n\n"
            f"[Ver gráfico: {description}]({url})"
        )

    return MATH_LINK_RE.sub(replace, text)

def normalize_direct_math(text: str, stats: Counter) -> str:
    display_re = re.compile(r"(?<!\\)\\{2,3}\[(.*?)(?<!\\)\\{2,3}\]", re.S)

    def display_replace(match: re.Match[str]) -> str:
        stats["existing_display_math_normalized"] += 1
        return r"\[" + normalize_latex(match.group(1)) + r"\]"

    text = display_re.sub(display_replace, text)
    inline_re = re.compile(r"(?<!\\)\\{1,2}\((.*?)(?<!\\)\\{1,2}\)", re.S)

    def inline_replace(match: re.Match[str]) -> str:
        stats["existing_inline_math_normalized"] += 1
        return r"\(" + normalize_latex(match.group(1)) + r"\)"

    return inline_re.sub(inline_replace, text)

def remove_converted_image_definitions(text: str, refs: set[str], stats: Counter) -> str:
    if not refs:
        return text
    ref_pattern = "|".join(re.escape(ref) for ref in sorted(refs, key=len, reverse=True))
    definition_re = re.compile(
        rf"(?m)^\[({ref_pattern})\]:\s*<data:image/[^>\n]*>\s*(?:\n|$)"
    )
    text, count = definition_re.subn("", text)
    stats["redundant_math_png_definitions_removed"] += count
    return text

def repair_markdown_lists(text: str, stats: Counter) -> str:
    text, n1 = re.subn(r"(?m)^([ \t]*)(\d+)\\\.(?=[ \t])", r"\1\2.", text)
    text, n2 = re.subn(r"(?m)^([ \t]*)\\-(?=[ \t])", r"\1-", text)
    stats["numbered_list_markers_repaired"] += n1
    stats["bullet_markers_repaired"] += n2
    return text

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Normaliza Markdown/LaTeX de ChatGPT para Pandoc."
    )
    parser.add_argument("input", nargs="?", default="tu_archivo.md")
    parser.add_argument("-o", "--output", default=None)
    parser.add_argument("--keep-math-pngs", action="store_true",
                        help="Conserva las definiciones de imágenes matemáticas convertidas.")
    args = parser.parse_args()

    source = Path(args.input).expanduser()
    if not source.is_file():
        parser.error(f"No existe el archivo: {source}")

    destination = Path(args.output).expanduser() if args.output else source.with_name(
        source.stem + "_pandoc.md"
    )
    original = source.read_text(encoding="utf-8-sig")
    stats: Counter = Counter()

    prepared, converted_refs, image_stats = replace_math_images(original)
    stats.update(image_stats)
    prepared = repair_math_links(prepared, stats)
    prepared = normalize_direct_math(prepared, stats)
    prepared = repair_markdown_lists(prepared, stats)
    prepared = repair_header_attributes(prepared, stats)

    if not args.keep_math_pngs:
        prepared = remove_converted_image_definitions(prepared, converted_refs, stats)

    if original.endswith("\n") and not prepared.endswith("\n"):
        prepared += "\n"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(prepared, encoding="utf-8", newline="\n")

    print(f"Entrada:  {source} ({len(original):,} caracteres)")
    print(f"Salida:   {destination} ({len(prepared):,} caracteres)")
    print(f"Referencias de imágenes matemáticas convertidas: {len(converted_refs):,}")
    for key in sorted(k for k in stats if k != "header_ids_repaired_examples"):
        print(f"{key}: {stats[key]:,}")
    print("\nEl original no se ha modificado.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
