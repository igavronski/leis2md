#!/usr/bin/env python3
import argparse
import html
import re
import sys
from html.parser import HTMLParser
from pathlib import Path


class LeiHTMLParser(HTMLParser):
    """Extrai texto limpo de HTML jurídico, ignorando textos tachados (tags e CSS) e scripts.

    Quando um bloco tachado começa com um cabeçalho estrutural (ex.: Art. 25., § 1º, I -, a))
    e é seguido de anotação de revogação/supressão, o cabeçalho é preservado para evitar
    ambiguidade na leitura do dispositivo revogado.
    """

    IGNORED_TAGS = {"script", "style", "head", "title", "noscript"}
    STRIKE_TAGS = {"strike", "s", "del"}
    VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
    BLOCK_TAGS = {
        "p", "div", "br", "tr", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6",
        "blockquote", "li", "hr", "table", "center"
    }
    LINE_THROUGH_RE = re.compile(r"text-decoration(?:-line)?\s*:\s*[^;]*\bline-through\b", re.IGNORECASE)
    REVOGACAO_RE = re.compile(r"^\(\s*(?:revogad[oa]|suprimid[oa])\b", re.IGNORECASE)
    CABECALHO_DISPOSITIVO_RE = re.compile(
        r"^\s*("
        r"Art\.\s*\d+[º°]?[A-Za-z-]*\.?"
        r"|Par[áa]grafo\s+[ÚúUu]nico\.?"
        r"|§\s*\d+[º°]?[A-Za-z-]*\.?"
        r"|[IVXLCDM]+(?:-[A-Z])?\s*[-–—]"
        r"|[a-z]\)"
        r"|\d+\."
        r"|(?:T[ÍI]TULO|CAP[ÍI]TULO|LIVRO|SE[ÇC][ÃA]O|SUBSE[ÇC][ÃA]O|PARTE)\s+[IVXLCDM\d]+"
        r")(?=\s|$)"
    )

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self._stack: list[tuple[str, bool, bool]] = []
        self._ignore_depth = 0
        self._strike_depth = 0
        self._current_block: list[tuple[bool, str]] = []
        self._lines: list[str] = []

    def _is_strike_element(self, tag: str, attrs) -> bool:
        if tag in self.STRIKE_TAGS:
            return True
        for attr_name, attr_value in attrs:
            if attr_name and attr_name.lower() == "style" and attr_value:
                if self.LINE_THROUGH_RE.search(attr_value):
                    return True
        return False

    def _append_text(self, text: str):
        if self._ignore_depth > 0 or not text:
            return
        normalized = re.sub(r"[\r\n\t]+", " ", text).replace("\xa0", " ").replace("\x0c", " ")
        is_strike = self._strike_depth > 0
        if self._current_block and self._current_block[-1][0] == is_strike:
            self._current_block[-1] = (is_strike, self._current_block[-1][1] + normalized)
        else:
            self._current_block.append((is_strike, normalized))

    def _flush_block(self):
        if not self._current_block:
            return

        segments = [
            (is_strike, re.sub(r" {2,}", " ", text).strip())
            for is_strike, text in self._current_block
        ]
        segments = [(is_strike, text) for is_strike, text in segments if text]
        self._current_block = []

        if not segments:
            return

        output_parts: list[str] = []
        total = len(segments)
        for idx, (is_strike, text) in enumerate(segments):
            if not is_strike:
                output_parts.append(text)
                continue

            next_visible = ""
            for j in range(idx + 1, total):
                if not segments[j][0]:
                    next_visible = segments[j][1]
                    break

            if next_visible and self.REVOGACAO_RE.match(next_visible):
                match_hdr = self.CABECALHO_DISPOSITIVO_RE.match(text)
                if match_hdr:
                    output_parts.append(match_hdr.group(1).strip())

        if output_parts:
            self._lines.append(" ".join(output_parts))

    def handle_starttag(self, tag: str, attrs):
        tag = tag.lower()
        is_ignored = tag in self.IGNORED_TAGS
        is_strike = self._is_strike_element(tag, attrs)

        if tag not in self.VOID_TAGS:
            self._stack.append((tag, is_ignored, is_strike))
            if is_ignored:
                self._ignore_depth += 1
            if is_strike:
                self._strike_depth += 1

        if self._ignore_depth == 0 and tag in self.BLOCK_TAGS:
            self._flush_block()

    def handle_startendtag(self, tag: str, attrs):
        tag = tag.lower()
        if self._ignore_depth == 0 and tag in self.BLOCK_TAGS:
            self._flush_block()

    def handle_endtag(self, tag: str):
        tag = tag.lower()
        if tag in self.VOID_TAGS:
            return

        # Fecha a tag correspondente no topo ou próxima na pilha (lida com HTML malformado)
        for idx in range(len(self._stack) - 1, -1, -1):
            open_tag, _, _ = self._stack[idx]
            if open_tag == tag:
                # Remove tudo até a tag correspondente
                while len(self._stack) > idx:
                    _, popped_ignored, popped_strike = self._stack.pop()
                    if popped_ignored and self._ignore_depth > 0:
                        self._ignore_depth -= 1
                    if popped_strike and self._strike_depth > 0:
                        self._strike_depth -= 1
                break

        if self._ignore_depth == 0 and tag in self.BLOCK_TAGS:
            self._flush_block()

    def handle_data(self, data: str):
        self._append_text(data)

    def handle_entityref(self, name: str):
        if self._ignore_depth == 0:
            if name.lower() == "nbsp":
                self._append_text(" ")
            else:
                self._append_text(html.unescape(f"&{name};"))

    def handle_charref(self, name: str):
        if self._ignore_depth == 0:
            # Trata &#150; (en-dash em Windows-1252, muito comum no Planalto)
            if name == "150":
                self._append_text("–")
            elif name == "151":
                self._append_text("—")
            elif name == "160":
                self._append_text(" ")
            else:
                self._append_text(html.unescape(f"&#{name};"))

    def get_text(self) -> str:
        self._flush_block()
        return "\n".join(self._lines)


def ler_arquivo_html(caminho: Path) -> str:
    """Lê o arquivo HTML tentando UTF-8 e fazendo fallback para Windows-1252 / ISO-8859-1."""
    dados = caminho.read_bytes()
    cabecalho = dados[:2048].decode("ascii", errors="ignore").lower()
    if "iso-8859-1" in cabecalho or "windows-1252" in cabecalho:
        return dados.decode("cp1252", errors="replace")

    try:
        return dados.decode("utf-8")
    except UnicodeDecodeError:
        return dados.decode("cp1252", errors="replace")


def normalizar_ordinais_html(conteudo_html: str) -> str:
    """Converte combinações de <sup>/<u> com 'o' ou 'a' nos caracteres ordinais º e ª."""
    padrao_o = re.compile(
        r"(?i)<sup[^>]*>\s*(?:<u[^>]*>\s*o\s*</u>|o)\s*</sup>|<u[^>]*>\s*<sup[^>]*>\s*o\s*</sup>\s*</u>"
    )
    padrao_a = re.compile(
        r"(?i)<sup[^>]*>\s*(?:<u[^>]*>\s*a\s*</u>|a)\s*</sup>|<u[^>]*>\s*<sup[^>]*>\s*a\s*</sup>\s*</u>"
    )

    conteudo_html = padrao_o.sub("º", conteudo_html)
    conteudo_html = padrao_a.sub("ª", conteudo_html)
    return conteudo_html


def extrair_texto_de_html(conteudo_html: str) -> str:
    conteudo_html = normalizar_ordinais_html(conteudo_html)
    parser = LeiHTMLParser()
    parser.feed(conteudo_html)
    parser.close()
    return parser.get_text()


def limpar_e_formatar_lei(texto: str) -> str:
    # 1. Normalização inicial de caracteres invisíveis e espaços
    texto = texto.replace("\x0c", "\n").replace("\xa0", " ")

    # 2. Remover hyperlinks em formato markdown se houver [texto](link) -> texto
    texto = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", texto)

    # 3. Remover linhas soltas de interface/impressão
    linhas = texto.split("\n")
    linhas_filtradas = [
        l for l in linhas
        if l.strip().lower() not in ["imprimir", "voltar", "topo"]
    ]
    texto = "\n".join(linhas_filtradas)

    # 4. Pré-processamento: Unir prefixos jurídicos isolados em linhas separadas
    texto = re.sub(r"(?i)\bArt\.\s*\n+\s*(\d+[º°]?[A-Za-z-]*\.?)", r"Art. \1", texto)
    texto = re.sub(r"(?i)\bParágrafo\s*\n+\s*([Úu]nico|§?\s*\d+[º°]?)", r"Parágrafo \1", texto)

    # 5. Processar cabeçalhos estruturais (TÍTULO, CAPÍTULO, SEÇÃO) divididos em várias linhas
    lines = texto.split("\n")
    clean_lines = []
    i = 0
    n = len(lines)

    padrao_header = re.compile(
        r"^\s*(?:\*\*)?(TÍTULO|CAPÍTULO|LIVRO|SEÇÃO|SUBSEÇÃO|PARTE)\s+([IVXLCDM\d]+)(?:\*\*)?",
        re.IGNORECASE,
    )
    padrao_bloqueio = re.compile(
        r"^\s*(?:\*\*)?(Art\b\.?|Parágrafo\b|§|TÍTULO\b|CAPÍTULO\b|LIVRO\b|SEÇÃO\b|SUBSEÇÃO\b|PARTE\b)",
        re.IGNORECASE,
    )

    while i < n:
        line = lines[i].strip()
        if not line:
            i += 1
            continue

        match_h = padrao_header.match(line)
        if match_h:
            tipo_header = match_h.group(1).upper()
            num_header = match_h.group(2).upper()

            rest = padrao_header.sub("", line).strip()
            rest = re.sub(r"^\*\*|\*\*$", "", rest).strip()
            title_parts = [rest] if rest else []

            i += 1
            while i < n:
                nxt = lines[i].strip()
                if not nxt:
                    i += 1
                    continue
                if padrao_bloqueio.match(nxt):
                    break

                nxt_clean = re.sub(r"^\*\*|\*\*$", "", nxt).strip()
                title_parts.append(nxt_clean)
                i += 1

                if len(" ".join(title_parts)) > 120:
                    break

            full_header = f"{tipo_header} {num_header}"
            if title_parts:
                full_header += " — " + " ".join(title_parts)
            clean_lines.append(full_header)
        else:
            clean_lines.append(line)
            i += 1

    texto = "\n\n".join(clean_lines)

    # Padrão para reconhecer o início de QUALQUER elemento estrutural no corpo
    padrao_inicio = re.compile(
        r"^\s*(?:\*\*)?(?:"
        r"TÍTULO|CAPÍTULO|LIVRO|SEÇÃO|SUBSEÇÃO|PARTE|"
        r"Art\b\.?\s*\d+|"
        r"Parágrafo\s+[Úu]nico|"
        r"§\s*\d+|"
        r"[IVXLCDM]+\s*[-–—]|"
        r"[a-z]\)\s+|"
        r"\d+\.\s+|"
        r"\([A-Za-z0-9\s°º-]+\)|#"
        r")",
        re.IGNORECASE,
    )

    # Padrão para observações legislativas que devem permanecer ligadas ao bloco anterior
    padrao_obs_item = (
        r"\(\s*(?:"
        r"Reda[çc][ãa]o\s+dada|"
        r"Inclu[íi]d[oa]|"
        r"Revogad[oa]|"
        r"Vig[êe]ncia|"
        r"Vide\b|"
        r"VETAD[OA]|"
        r"Suprimid[oa]|"
        r"Alterad[oa]|"
        r"Acrescid[oa]|"
        r"Renumerad[oa]|"
        r"Produ[çc][ãa]o\s+de\s+efeitos?|"
        r"Promulga[çc][ãa]o|"
        r"Regulamento|"
        r"Mantid[oa]|"
        r"Rejeitad[oa]|"
        r"Suspens[ãa]o|"
        r"Declarad[oa]|"
        r"Exclu[íi]d[oa]|"
        r"Restabelecid[oa]|"
        r"Prorrogad[oa]"
        r")\b[^)]*\)"
    )
    padrao_observacoes_iniciais = re.compile(
        rf"^(?:{padrao_obs_item}(?:\s*{padrao_obs_item})*)(?:\s*[.:;!?]+)?",
        re.IGNORECASE,
    )

    # Padrão que identifica final válido de bloco jurídico (inclui "; e" e "; ou")
    padrao_fim_bloco = re.compile(r"(?:[.:;!?]|;\s*(?:e|ou))$", re.IGNORECASE)

    # 6. Reconstrução de blocos do corpo dos artigos
    linhas = texto.split("\n")
    linhas_processadas = []
    buffer = ""

    for linha in linhas:
        linha_str = re.sub(r" {2,}", " ", linha.strip())

        if not linha_str:
            continue

        if not buffer:
            buffer = linha_str
        else:
            match_obs = padrao_observacoes_iniciais.match(linha_str)
            if match_obs:
                obs = match_obs.group(0).strip()
                resto = linha_str[match_obs.end():].strip()
                buffer += " " + obs
                if resto:
                    linhas_processadas.append(buffer)
                    buffer = resto
            elif padrao_inicio.match(linha_str) or padrao_fim_bloco.search(buffer):
                linhas_processadas.append(buffer)
                buffer = linha_str
            else:
                buffer += " " + linha_str

    if buffer:
        linhas_processadas.append(buffer)

    texto_unificado = "\n\n".join(linhas_processadas)

    # 7. Aplicação dos Cabeçalhos Markdown (H1 a H6)
    texto_unificado = re.sub(
        r"^((?:LEI|PORTARIA)\s+(?:ORGÂNICA|GM/MS|N[º°o]|COMPLEMENTAR).*)$",
        r"# \1",
        texto_unificado,
        flags=re.MULTILINE | re.IGNORECASE,
    )
    texto_unificado = re.sub(
        r"^(LIVRO\s+[IVXLCDM\d]+.*|PARTE\s+.*)$",
        r"## \1",
        texto_unificado,
        flags=re.MULTILINE | re.IGNORECASE,
    )
    texto_unificado = re.sub(
        r"^(TÍTULO\s+[IVXLCDM\d]+.*)$",
        r"### \1",
        texto_unificado,
        flags=re.MULTILINE | re.IGNORECASE,
    )
    texto_unificado = re.sub(
        r"^(CAPÍTULO\s+[IVXLCDM\d]+.*)$",
        r"#### \1",
        texto_unificado,
        flags=re.MULTILINE | re.IGNORECASE,
    )
    texto_unificado = re.sub(
        r"^(SEÇÃO\s+[IVXLCDM\d]+.*|SUBSEÇÃO\s+[IVXLCDM\d]+.*)$",
        r"##### \1",
        texto_unificado,
        flags=re.MULTILINE | re.IGNORECASE,
    )
    texto_unificado = re.sub(
        r"^(Art\.\s*\d+[º°]?[A-Za-z-]*\.?)\s*(.*)$",
        r"###### \1\n\2",
        texto_unificado,
        flags=re.MULTILINE,
    )

    # 8. Formatação de Parágrafos, Incisos e Alíneas
    texto_unificado = re.sub(
        r"^(Parágrafo\s+[Úuú]nico(?:\.|(?:\s*[-–—]))?|§\s*\d+[º°]?)\s*(.*)$",
        r"* **\1** \2",
        texto_unificado,
        flags=re.MULTILINE,
    )
    texto_unificado = re.sub(
        r"^([IVXLCDM]+)\s*[-–—]\s*(.*)$",
        r"  * **\1 —** \2",
        texto_unificado,
        flags=re.MULTILINE,
    )

    texto_unificado = re.sub(r"\n{3,}", "\n\n", texto_unificado)
    return texto_unificado.strip()


def converter_html_para_markdown(conteudo_html: str) -> str:
    texto_extraido = extrair_texto_de_html(conteudo_html)
    return limpar_e_formatar_lei(texto_extraido)


def main():
    parser = argparse.ArgumentParser(
        description="Converte leis brasileiras em HTML para Markdown limpo e semântico."
    )
    parser.add_argument("-i", "--input", required=True, type=str, help="Arquivo de entrada (.html ou .htm)")
    parser.add_argument("-o", "--output", required=True, type=str, help="Arquivo de saída (.md)")

    args = parser.parse_args()

    caminho_entrada = Path(args.input)
    caminho_saida = Path(args.output)

    if not caminho_entrada.exists():
        print(f"Erro: Arquivo '{caminho_entrada}' não encontrado.", file=sys.stderr)
        sys.exit(1)

    try:
        conteudo_html = ler_arquivo_html(caminho_entrada)
        resultado = converter_html_para_markdown(conteudo_html)

        caminho_saida.parent.mkdir(parents=True, exist_ok=True)
        with open(caminho_saida, "w", encoding="utf-8") as f:
            f.write(resultado)

        print(f"Sucesso! Arquivo HTML convertido e salvo em: {caminho_saida}")

    except Exception as e:
        print(f"Erro no processamento: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
