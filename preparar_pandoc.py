#!/usr/bin/env python3
"""
Prepare ChatGPT-exported Markdown for Pandoc -> DOCX.

What it does:
- Converts MathJax image wrappers whose alt text contains the formula into LaTeX math.
- Keeps non-mathematical/empty-alt images and their image references.
- Normalizes duplicated LaTeX backslashes without collapsing matrix row breaks.
- Repairs Markdown-escaped list markers.
- Writes a new file; never overwrites the original.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path
from collections import Counter

IMAGE_RE = re.compile(
    r"\[!\[(?P<alt>.*?)\]\[(?P<ref>image\d+)\]\]\((?P<url>(?:\\.|[^)])*)\)"
)

def collapse_latex_backslashes(text: str) -> str:
    """Turn doubled LaTeX command slashes into one; preserve \\ row breaks."""
    def fix(match: re.Match[str]) -> str:
        count = len(match.group(0))
        # 2 -> 1, 4 -> 2, 6 -> 3; odd runs round up conservatively.
        return "\\" * ((count + 1) // 2)
    return re.sub(r"\\{2,}", fix, text)

def normalize_latex(text: str) -> str:
    # Preserve LaTeX row-break spacing such as \\[6pt] before collapsing
    # duplicated export escapes.
    text = re.sub(
        r"\\{2,3}\[(\d+(?:\.\d+)?(?:pt|em|ex))\]",
        lambda m: r"\\[" + m.group(1) + "]",
        text,
    )

    # Norm delimiters are \|. Some exported formulas contain four slashes
    # before |; unlike matrix row breaks, these must collapse to one.
    text = re.sub(r"\\{2,}(?=\|)", r"\\", text)
    text = collapse_latex_backslashes(text)

    # These are Markdown escapes in this export, not intended LaTeX commands.
    # Remove all leading slashes before these punctuation characters.
    text = re.sub(r"\\+([_<>+=\-\*\[\]])", r"\1", text)

    # Convert TeX constructs not supported by Pandoc's math reader.
    text = re.sub(
        r"\\left\[\{([^{}]+)\\atop([^{}]+)\}\\right\]",
        lambda m: r"\left[\begin{matrix}" + m.group(1) + r"\\" +
                  m.group(2) + r"\end{matrix}\right]",
        text,
    )
    text = re.sub(
        r"\\left\\\{\{([^{}]+)\\atop([^{}]+)\}\\right\\\}",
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

    # Pandoc's TeX reader does not accept \acute inside \text; preserve
    # the Spanish text as Unicode instead.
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

        # A wrapper occupying its entire source line is display math.
        line_start = text.rfind("\n", 0, match.start()) + 1
        line_end = text.find("\n", match.end())
        if line_end < 0:
            line_end = len(text)
        standalone = text[line_start:line_end].strip() == match.group(0)

        source_note = f"<!-- Original MathJax URL: {url} -->"
        if standalone:
            stats["display_math_from_images"] += 1
            # The URL is retained in an HTML comment for provenance; the
            # redundant raster image is replaced by editable LaTeX math.
            return r"\[" + alt + r"\] " + source_note
        stats["inline_math_from_images"] += 1
        return r"\(" + alt + r"\) " + source_note

    return IMAGE_RE.sub(replace, text), converted_refs, stats

def normalize_direct_math(text: str, stats: Counter) -> str:
    # Display math: source contains mostly two or three backslashes around [ ].
    display_re = re.compile(r"(?<!\\)\\{2,3}\[(.*?)(?<!\\)\\{2,3}\]", re.S)

    def display_replace(match: re.Match[str]) -> str:
        stats["existing_display_math_normalized"] += 1
        return r"\[" + normalize_latex(match.group(1)) + r"\]"

    text = display_re.sub(display_replace, text)

    # Inline math: one or two backslashes around ( ).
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
        description="Normalize ChatGPT Markdown/LaTeX for Pandoc DOCX conversion."
    )
    parser.add_argument("input", nargs="?", default="tu_archivo.md")
    parser.add_argument("-o", "--output", default=None)
    parser.add_argument("--keep-math-pngs", action="store_true",
                        help="Keep image definitions even when their math image was converted.")
    args = parser.parse_args()

    source = Path(args.input)
    if not source.is_file():
        parser.error(f"No existe el archivo: {source}")

    destination = Path(args.output) if args.output else source.with_name(
        source.stem + "_pandoc.md"
    )

    original = source.read_text(encoding="utf-8-sig")
    stats: Counter = Counter()

    # Convert image wrappers before normalizing direct math, so the LaTeX
    # extracted from image alt text is handled consistently.
    prepared, converted_refs, image_stats = replace_math_images(original)
    stats.update(image_stats)
    prepared = normalize_direct_math(prepared, stats)
    prepared = repair_markdown_lists(prepared, stats)

    if not args.keep_math_pngs:
        prepared = remove_converted_image_definitions(prepared, converted_refs, stats)

    # Preserve the source's final-newline convention and all other text.
    if original.endswith("\n") and not prepared.endswith("\n"):
        prepared += "\n"
    destination.write_text(prepared, encoding="utf-8", newline="\n")

    print(f"Entrada:  {source} ({len(original):,} caracteres)")
    print(f"Salida:   {destination} ({len(prepared):,} caracteres)")
    print(f"Referencias de imágenes matemáticas convertidas: {len(converted_refs):,}")
    for key in sorted(stats):
        print(f"{key}: {stats[key]:,}")
    print("\nEl original no se ha modificado.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
