#!/usr/bin/env python3
"""Inspeciona blocos tachados (~~...~~) gerados pelo markitdown a partir de um HTML de lei."""

import argparse
import re
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
import _formatar_lei_html as fmt_html


def main():
    parser = argparse.ArgumentParser(
        description="Categoriza todos os blocos ~~...~~ produzidos pelo markitdown."
    )
    parser.add_argument(
        "-i", "--input", required=True, type=Path,
        help="Arquivo HTML de lei (ex.: L13019_2014-MROSC.html).",
    )
    args = parser.parse_args()

    if not args.input.exists():
        print(f"Erro: arquivo não encontrado: {args.input}", file=sys.stderr)
        sys.exit(1)

    try:
        from markitdown import MarkItDown
    except ImportError:
        print("Erro: pacote 'markitdown' não instalado.", file=sys.stderr)
        sys.exit(1)

    raw_html = fmt_html.ler_arquivo_html(args.input)
    utf8_html = re.sub(
        r"charset\s*=\s*(?:windows-1252|iso-8859-1)",
        "charset=utf-8",
        raw_html,
        flags=re.I,
    )
    with tempfile.NamedTemporaryFile(suffix=".html", mode="w", encoding="utf-8", delete=False) as tmp:
        tmp.write(utf8_html)
        utf8_path = Path(tmp.name)

    try:
        mkd = MarkItDown().convert(str(utf8_path)).text_content
    finally:
        utf8_path.unlink(missing_ok=True)

    matches = list(re.finditer(r"~~(.*?)~~", mkd, re.S))
    print(f"Total ~~...~~ blocks: {len(matches)}")
    print(f"Multiline ~~...~~ blocks: {sum(1 for m in matches if chr(10) in m.group(1))}")
    print(f"Unmatched '~~' count: {mkd.count('~~') - 2 * len(matches)}")

    cats = {"revogado": 0, "vigencia_or_note": 0, "inline_mid_line": 0, "other": 0}
    samples = {k: [] for k in cats}
    for m in matches:
        inner = m.group(1).strip()
        after = mkd[m.end():m.end() + 150].lstrip()
        before = mkd[max(0, m.start() - 40):m.start()]
        after_nolink = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", after)
        if re.match(r"^\(\s*(?:revogad[oa]|suprimid[oa])\b", after_nolink, re.I):
            cat = "revogado"
        elif re.match(r"^\(\s*(?:Reda|Inclu|Vig|Vide|VETAD)", after_nolink, re.I):
            cat = "vigencia_or_note"
        elif "\n" not in before[-5:] and before.strip() and not before.strip().endswith("|"):
            cat = "inline_mid_line"
        else:
            cat = "other"
        cats[cat] += 1
        if len(samples[cat]) < 6:
            samples[cat].append((inner[:90], after_nolink[:70]))

    print("Categories:", cats)
    for k, items in samples.items():
        if not items:
            continue
        print(f"\n=== {k} ===")
        for inn, aft in items:
            print(f"  IN : {inn!r}")
            print(f"  AFT: {aft!r}")


if __name__ == "__main__":
    main()
