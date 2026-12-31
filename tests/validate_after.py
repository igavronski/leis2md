#!/usr/bin/env python3
"""Valida a saída Markdown de _formatar_lei_html.py em um arquivo HTML real de lei."""

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
import _formatar_lei_html as fmt


def main():
    parser = argparse.ArgumentParser(
        description="Verifica linhas iniciadas por '(', cabeçalhos duplicados e formatação de revogados."
    )
    parser.add_argument(
        "-i", "--input", required=True, type=Path,
        help="Arquivo HTML de lei (ex.: L13019_2014-MROSC.html).",
    )
    parser.add_argument(
        "-o", "--output", type=Path, default=None,
        help="Caminho opcional para salvar o Markdown gerado.",
    )
    args = parser.parse_args()

    if not args.input.exists():
        print(f"Erro: arquivo não encontrado: {args.input}", file=sys.stderr)
        sys.exit(1)

    raw = fmt.ler_arquivo_html(args.input)
    md = fmt.converter_html_para_markdown(raw)
    if args.output is not None:
        args.output.write_text(md, encoding="utf-8")

    lines = md.split("\n")
    print(f"Total lines: {len(lines)}, MD len: {len(md)}")

    paren_lines = []
    for i, line in enumerate(lines):
        if line.strip().startswith("("):
            prev = ""
            for j in range(i - 1, -1, -1):
                if lines[j].strip():
                    prev = lines[j].strip()
                    break
            paren_lines.append((i + 1, prev, line.strip()))
    print(f"\n=== LINHAS INICIADAS POR '(' ({len(paren_lines)}) ===")
    for ln, pv, cu in paren_lines:
        print(f"  L{ln:4d}: PREV={pv[-60:]!r} || CURR={cu[:100]!r}")

    non_empty = [line.strip() for line in lines if line.strip()]
    dups = 0
    print("\n=== CABEÇALHOS CONSECUTIVOS DUPLICADOS ===")
    for i in range(len(non_empty) - 1):
        a, b = non_empty[i], non_empty[i + 1]
        if a.startswith("###### Art.") and a == b:
            print(f"  DUP ART: {a}")
            dups += 1
        ma = re.match(r"^(\s*\* \*\*[IVXLCDM]+ —\*\*)", a)
        mb = re.match(r"^(\s*\* \*\*[IVXLCDM]+ —\*\*)", b)
        if ma and mb and ma.group(1) == mb.group(1):
            print(f"  DUP INCISO: {a[:60]} || {b[:60]}")
            dups += 1
    print(f"Total: {dups}")

    bad_sp = len(re.findall(r" [;.:]\s*$", md, re.M))
    print(f"\nLinhas terminando com ' ;' / ' .' / ' :': {bad_sp}")

    print("\n=== TÍTULOS '#' CONTENDO NOTA LEGISLATIVA ===")
    for i, line in enumerate(lines):
        if line.startswith("#") and re.search(r"Reda[çc][ãa]o|Inclu[íi]d|Revogad|VETAD|Vig[êe]ncia", line, re.I):
            print(f"  L{i + 1}: {line[:140]!r}")


if __name__ == "__main__":
    main()
