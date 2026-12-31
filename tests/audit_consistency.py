#!/usr/bin/env python3
"""Audita consistência entre _formatar_lei_html.py e _formatar-lei.py (com e sem markitdown)."""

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
        description="Compara a saída de _formatar_lei_html.py e markitdown + _formatar-lei.py."
    )
    parser.add_argument(
        "-i", "--input", required=True, type=Path,
        help="Arquivo HTML de lei (ex.: L13019_2014-MROSC.html).",
    )
    parser.add_argument(
        "-o", "--out-dir", type=Path, default=None,
        help="Diretório opcional para salvar as saídas intermediárias.",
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
    extracted_txt = fmt_html.extrair_texto_de_html(raw_html)
    out_html = fmt_html.converter_html_para_markdown(raw_html)
    out_same_txt = fmt_txt.limpar_e_formatar_lei(extracted_txt)

    mkd_raw = MarkItDown().convert(str(args.input)).text_content
    out_mkd_txt = fmt_txt.limpar_e_formatar_lei(mkd_raw)

    if args.out_dir is not None:
        args.out_dir.mkdir(parents=True, exist_ok=True)
        (args.out_dir / "audit_out_html.md").write_text(out_html, encoding="utf-8")
        (args.out_dir / "audit_out_same_txt.md").write_text(out_same_txt, encoding="utf-8")
        (args.out_dir / "audit_markitdown_raw.md").write_text(mkd_raw, encoding="utf-8")
        (args.out_dir / "audit_out_mkd_txt.md").write_text(out_mkd_txt, encoding="utf-8")

    print("=== TAMANHOS ===")
    print(f"raw_html:         {len(raw_html):>8} chars")
    print(f"markitdown raw:   {len(mkd_raw):>8} chars, {len(mkd_raw.splitlines()):>5} lines")
    print(f"out_html:         {len(out_html):>8} chars, {len(out_html.splitlines()):>5} lines")
    print(f"out_same_txt:     {len(out_same_txt):>8} chars, {len(out_same_txt.splitlines()):>5} lines")
    print(f"out_mkd_txt:      {len(out_mkd_txt):>8} chars, {len(out_mkd_txt.splitlines()):>5} lines")

    print("\n=== CHECK 1: out_html vs out_same_txt (mesmo texto em limpar_e_formatar_lei) ===")
    print("Identical?", out_html == out_same_txt)
    if out_html != out_same_txt:
        diff1 = list(difflib.unified_diff(
            out_html.splitlines(), out_same_txt.splitlines(),
            fromfile="out_html", tofile="out_same_txt", n=1, lineterm="",
        ))
        print(f"Diff lines: {len(diff1)}")
        for line in diff1[:40]:
            print(line)

    print("\n=== CHECK 2: out_html vs out_mkd_txt (ponta a ponta) ===")
    print("Identical?", out_html == out_mkd_txt)
    diff2 = list(difflib.unified_diff(
        out_html.splitlines(), out_mkd_txt.splitlines(),
        fromfile="out_html", tofile="out_mkd_txt", n=1, lineterm="",
    ))
    sm = difflib.SequenceMatcher(None, out_html.splitlines(), out_mkd_txt.splitlines())
    print(f"Unified diff lines: {len(diff2)}")
    print(f"Line similarity ratio: {sm.ratio():.4f}")

    checks = [
        ("Marcadores '~~' no markitdown bruto", lambda s: mkd_raw.count("~~")),
        ("Marcadores '~~' no out_mkd_txt", lambda s: s.count("~~")),
        ("Art. 45. ocorrências", lambda s: len(re.findall(r"Art\.\s*45\.", s))),
        ("Entidades HTML não decodificadas", lambda s: len(re.findall(r"&[a-zA-Z]+;|&#\d+;", s))),
        ("Literal 'º'", lambda s: s.count("º")),
        ("Literal 'ª'", lambda s: s.count("ª")),
        ("Headings '# '", lambda s: len(re.findall(r"^# ", s, re.M))),
        ("Headings '#### '", lambda s: len(re.findall(r"^#### ", s, re.M))),
        ("Headings '##### '", lambda s: len(re.findall(r"^##### ", s, re.M))),
        ("Headings '###### '", lambda s: len(re.findall(r"^###### ", s, re.M))),
        ("Linhas '* **§'", lambda s: len(re.findall(r"^\* \*\*§", s, re.M))),
        ("Linhas '* **Parágrafo'", lambda s: len(re.findall(r"^\* \*\*Par[áa]grafo", s, re.M))),
        ("Linhas '  * **' (incisos)", lambda s: len(re.findall(r"^  \* \*\*", s, re.M))),
        ("Linhas iniciadas por '('", lambda s: len(re.findall(r"^\s*\(", s, re.M))),
        ("Links Markdown '[texto](url)'", lambda s: len(re.findall(r"\[[^\]]+\]\([^\)]+\)", s))),
        ("Linhas com '|' (tabela)", lambda s: sum(1 for l in s.splitlines() if "|" in l)),
    ]
    print(f"\n{'Métrica':<44} {'out_html':>10} {'out_mkd_txt':>12}")
    print("-" * 68)
    for label, fn in checks:
        left = "N/A" if "markitdown bruto" in label else fn(out_html)
        print(f"{label:<44} {left:>10} {fn(out_mkd_txt):>12}")


if __name__ == "__main__":
    main()
