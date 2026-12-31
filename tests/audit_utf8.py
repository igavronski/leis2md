#!/usr/bin/env python3
"""Compara _formatar_lei_html.py e markitdown + _formatar-lei.py com HTML normalizado para UTF-8."""

import argparse
import difflib
import importlib.util
import re
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
import _formatar_lei_html as fmt_html


def _carregar_formatar_lei_txt():
    spec = importlib.util.spec_from_file_location(
        "formatar_lei_txt",
        REPO_ROOT / "_formatar-lei.py",
    )
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def main():
    parser = argparse.ArgumentParser(
        description="Audita consistência convertendo o HTML para UTF-8 antes de passar ao markitdown."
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

    fmt_txt = _carregar_formatar_lei_txt()
    raw_html = fmt_html.ler_arquivo_html(args.input)
    out_html = fmt_html.converter_html_para_markdown(raw_html)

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
        mkd_utf8 = MarkItDown().convert(str(utf8_path)).text_content
    finally:
        utf8_path.unlink(missing_ok=True)

    out_mkd_utf8 = fmt_txt.limpar_e_formatar_lei(mkd_utf8)

    sm = difflib.SequenceMatcher(None, out_html.splitlines(), out_mkd_utf8.splitlines())
    diff = list(difflib.unified_diff(out_html.splitlines(), out_mkd_utf8.splitlines(), n=1, lineterm=""))
    print(f"mkd_utf8 raw:   {len(mkd_utf8):>7} chars, {len(mkd_utf8.splitlines()):>5} lines")
    print(f"out_mkd_utf8:   {len(out_mkd_utf8):>7} chars, {len(out_mkd_utf8.splitlines()):>5} lines")
    print(f"out_html:       {len(out_html):>7} chars, {len(out_html.splitlines()):>5} lines")
    print(f"Similarity (UTF-8): {sm.ratio():.4f}, diff lines: {len(diff)}")

    for label, fn in [
        ("~~ markers", lambda s: s.count("~~")),
        ("Literal 'º'", lambda s: s.count("º")),
        ("Art. 45. count", lambda s: len(re.findall(r"Art\.\s*45\.", s))),
        ("Art. 37. count", lambda s: len(re.findall(r"Art\.\s*37\.", s))),
        ("Headings '# '", lambda s: len(re.findall(r"^# ", s, re.M))),
        ("Headings '#### '", lambda s: len(re.findall(r"^#### ", s, re.M))),
        ("Headings '##### '", lambda s: len(re.findall(r"^##### ", s, re.M))),
        ("Headings '###### '", lambda s: len(re.findall(r"^###### ", s, re.M))),
        ("'* **Parágrafo'", lambda s: len(re.findall(r"^\* \*\*Par[áa]grafo", s, re.M))),
        ("'* **§'", lambda s: len(re.findall(r"^\* \*\*§", s, re.M))),
        ("'  * **' (incisos)", lambda s: len(re.findall(r"^  \* \*\*", s, re.M))),
        ("Lines starting '('", lambda s: len(re.findall(r"^\s*\(", s, re.M))),
        ("Lines with '|'", lambda s: sum(1 for l in s.splitlines() if "|" in l)),
    ]:
        print(f"  {label:<24} html={fn(out_html):>5}  mkd_utf8={fn(out_mkd_utf8):>5}")


if __name__ == "__main__":
    main()
