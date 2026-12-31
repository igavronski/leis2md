#!/usr/bin/env python3
import argparse
import re
import sys
from pathlib import Path


REVOGACAO_RE = re.compile(r'^\(\s*(?:revogad[oa]|suprimid[oa])\b', re.IGNORECASE)
CABECALHO_DISPOSITIVO_RE = re.compile(
    r'^\s*(?:\*\*)?('
    r'Art\.\s*\d+[º°]?[A-Za-z-]*\.?'
    r'|Par[áa]grafo\s+[ÚúUu]nico\.?'
    r'|§\s*\d+[º°]?[A-Za-z-]*\.?'
    r'|[IVXLCDM]+(?:-[A-Z])?\s*[-–—]'
    r'|[a-z]\)'
    r'|\d+\.'
    r'|(?:T[ÍI]TULO|CAP[ÍI]TULO|LIVRO|SE[ÇC][ÃA]O|SUBSE[ÇC][ÃA]O|PARTE)\s+[IVXLCDM\d]+'
    r')(?=\s|\*|$)'
)
TACHADO_MD_RE = re.compile(r'~~(.*?)~~', re.DOTALL)


def remover_tachados_markdown(texto: str) -> str:
    """Remove trechos tachados em Markdown (~~...~~).

    Quando o trecho tachado começa com um cabeçalho estrutural (ex.: Art. 25., § 1º,
    Parágrafo único., I -, a)) e é seguido por anotação de revogação/supressão,
    preserva apenas o cabeçalho para manter claro qual dispositivo foi revogado.
    """
    def _substituir(match: re.Match) -> str:
        conteudo = match.group(1)
        apos = texto[match.end():].lstrip()
        if apos and REVOGACAO_RE.match(apos):
            match_hdr = CABECALHO_DISPOSITIVO_RE.match(conteudo)
            if match_hdr:
                cabecalho = re.sub(r'\s+', ' ', match_hdr.group(1)).strip()
                return f"{cabecalho} "
        return ""

    return TACHADO_MD_RE.sub(_substituir, texto)


def limpar_e_formatar_lei(texto: str) -> str:
    # 1. Normalização inicial de caracteres invisíveis e espaços
    texto = texto.replace('\x0c', '\n').replace('\xa0', ' ')

    # 2. Remover hyperlinks mantendo apenas o texto visível [texto](link) -> texto
    texto = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', texto)

    # 2.5. Remover trechos tachados em Markdown (~~...~~), preservando cabeçalhos revogados
    texto = remover_tachados_markdown(texto)

    # 3. Remover linhas soltas de interface/impressão
    linhas = texto.split('\n')
    linhas_filtradas = [
        l for l in linhas if l.strip().lower() not in ['imprimir', 'voltar', 'topo']
    ]
    texto = '\n'.join(linhas_filtradas)

    # 4. Pré-processamento: Unir prefixos jurídicos isolados em linhas separadas
    # Exemplo: "Art.\n18." -> "Art. 18."
    texto = re.sub(r'(?i)\bArt\.\s*\n+\s*(\d+[º°]?[A-Za-z-]*\.?)', r'Art. \1', texto)
    texto = re.sub(r'(?i)\bParágrafo\s*\n+\s*([Úu]nico|§?\s*\d+[º°]?)', r'Parágrafo \1', texto)

    # 5. Processar cabeçalhos estruturais (TÍTULO, CAPÍTULO, SEÇÃO) divididos em várias linhas
    lines = texto.split('\n')
    clean_lines = []
    i = 0
    n = len(lines)

    padrao_header = re.compile(
        r'^\s*(?:\*\*)?(TÍTULO|CAPÍTULO|LIVRO|SEÇÃO|SUBSEÇÃO|PARTE)\s+([IVXLCDM\d]+)(?:\*\*)?',
        re.IGNORECASE
    )
    # Trava no Artigo mesmo com ponto (Art\b\.?)
    padrao_bloqueio = re.compile(
        r'^\s*(?:\*\*)?(Art\b\.?|Parágrafo\b|§|TÍTULO\b|CAPÍTULO\b|LIVRO\b|SEÇÃO\b|SUBSEÇÃO\b|PARTE\b)',
        re.IGNORECASE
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

            rest = padrao_header.sub('', line).strip()
            rest = re.sub(r'^\*\*|\*\*$', '', rest).strip()
            title_parts = [rest] if rest else []

            i += 1
            while i < n:
                nxt = lines[i].strip()
                if not nxt:
                    i += 1
                    continue
                if padrao_bloqueio.match(nxt):
                    break

                nxt_clean = re.sub(r'^\*\*|\*\*$', '', nxt).strip()
                title_parts.append(nxt_clean)
                i += 1

                if len(' '.join(title_parts)) > 120:
                    break

            full_header = f"{tipo_header} {num_header}"
            if title_parts:
                full_header += " — " + ' '.join(title_parts)
            clean_lines.append(full_header)
        else:
            clean_lines.append(line)
            i += 1

    texto = '\n\n'.join(clean_lines)
# Padrão para reconhecer o início de QUALQUER elemento estrutural no corpo
    padrao_inicio = re.compile(
        r'^\s*(?:\*\*)?(?:'
        r'TÍTULO|CAPÍTULO|LIVRO|SEÇÃO|SUBSEÇÃO|PARTE|'
        r'Art\b\.?\s*\d+|'
        r'Parágrafo\s+[Úu]nico|'          # Corrigido: removido espaço antes de "nico"
        r'§\s*\d+|'
        r'[IVXLCDM]+\s*[-–—]|'            # Incisos (I -, II -, etc.)
        r'[a-z]\)\s+|'                    # Alíneas (a) , b) , etc.)
        r'\d+\.\s+|'                      # Itens numerados (1. , 2. , etc.)
        r'\([A-Za-z0-9\s°º-]+\)|#'
        r')',
        re.IGNORECASE
    )

    # Padrão para observações legislativas que devem permanecer ligadas ao bloco anterior
    padrao_obs_item = (
        r'\(\s*(?:'
        r'Reda[çc][ãa]o\s+dada|'
        r'Inclu[íi]d[oa]|'
        r'Revogad[oa]|'
        r'Vig[êe]ncia|'
        r'Vide\b|'
        r'VETAD[OA]|'
        r'Suprimid[oa]|'
        r'Alterad[oa]|'
        r'Acrescid[oa]|'
        r'Renumerad[oa]|'
        r'Produ[çc][ãa]o\s+de\s+efeitos?|'
        r'Promulga[çc][ãa]o|'
        r'Regulamento|'
        r'Mantid[oa]|'
        r'Rejeitad[oa]|'
        r'Suspens[ãa]o|'
        r'Declarad[oa]|'
        r'Exclu[íi]d[oa]|'
        r'Restabelecid[oa]|'
        r'Prorrogad[oa]'
        r')\b[^)]*\)'
    )
    padrao_observacoes_iniciais = re.compile(
        rf'^(?:{padrao_obs_item}(?:\s*{padrao_obs_item})*)(?:\s*[.:;!?]+)?',
        re.IGNORECASE
    )

    # Padrão que identifica final válido de bloco jurídico (inclui "; e" e "; ou")
    padrao_fim_bloco = re.compile(r'(?:[.:;!?]|;\s*(?:e|ou))$', re.IGNORECASE)

    # 6. Reconstrução de blocos do corpo dos artigos
    linhas = texto.split('\n')
    linhas_processadas = []
    buffer = ""

    for linha in linhas:
        linha_str = re.sub(r' {2,}', ' ', linha.strip())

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
            # Inicia novo bloco se a linha atual for um elemento estrutural
            # OU se o buffer anterior já encerrou uma frase/item (incluindo "; e" / "; ou")
            elif padrao_inicio.match(linha_str) or padrao_fim_bloco.search(buffer):
                linhas_processadas.append(buffer)
                buffer = linha_str
            else:
                buffer += " " + linha_str

    if buffer:
        linhas_processadas.append(buffer)

    texto_unificado = '\n\n'.join(linhas_processadas)

    # 7. Aplicação dos Cabeçalhos Markdown (H1 a H6)
    texto_unificado = re.sub(
        r'^((?:LEI|PORTARIA)\s+(?:ORGÂNICA|GM/MS|N[º°o]|COMPLEMENTAR).*)$',
        r'# \1',
        texto_unificado,
        flags=re.MULTILINE | re.IGNORECASE
    )
    texto_unificado = re.sub(
        r'^(LIVRO\s+[IVXLCDM\d]+.*|PARTE\s+.*)$',
        r'## \1',
        texto_unificado,
        flags=re.MULTILINE | re.IGNORECASE
    )
    texto_unificado = re.sub(
        r'^(TÍTULO\s+[IVXLCDM\d]+.*)$',
        r'### \1',
        texto_unificado,
        flags=re.MULTILINE | re.IGNORECASE
    )
    texto_unificado = re.sub(
        r'^(CAPÍTULO\s+[IVXLCDM\d]+.*)$',
        r'#### \1',
        texto_unificado,
        flags=re.MULTILINE | re.IGNORECASE
    )
    texto_unificado = re.sub(
        r'^(SEÇÃO\s+[IVXLCDM\d]+.*|SUBSEÇÃO\s+[IVXLCDM\d]+.*)$',
        r'##### \1',
        texto_unificado,
        flags=re.MULTILINE | re.IGNORECASE
    )
    texto_unificado = re.sub(
        r'^(Art\.\s*\d+[º°]?[A-Za-z-]*\.?)\s*(.*)$',
        r'###### \1\n\2',
        texto_unificado,
        flags=re.MULTILINE
    )

    # 8. Formatação de Parágrafos, Incisos e Alíneas
    texto_unificado = re.sub(
        r'^(Parágrafo\s+[Úuú]nico(?:\.|(?:\s*[-–—]))?|§\s*\d+[º°]?)\s*(.*)$',
        r'* **\1** \2',
        texto_unificado,
        flags=re.MULTILINE
    )
    texto_unificado = re.sub(
        r'^([IVXLCDM]+)\s*[-–—]\s*(.*)$',
        r'  * **\1 —** \2',
        texto_unificado,
        flags=re.MULTILINE
    )

    texto_unificado = re.sub(r'\n{3,}', '\n\n', texto_unificado)
    return texto_unificado.strip()


def main():
    parser = argparse.ArgumentParser(
        description="Formata leis brasileiras em Markdown limpo e semântico para uso em IAs como o NotebookLM."
    )
    parser.add_argument("-i", "--input", required=True, type=str, help="Arquivo de entrada (.txt ou .md)")
    parser.add_argument("-o", "--output", required=True, type=str, help="Arquivo de saída (.md)")

    args = parser.parse_args()

    caminho_entrada = Path(args.input)
    caminho_saida = Path(args.output)

    if not caminho_entrada.exists():
        print(f"Erro: Arquivo '{caminho_entrada}' não encontrado.", file=sys.stderr)
        sys.exit(1)

    try:
        with open(caminho_entrada, 'r', encoding='utf-8') as f:
            conteudo = f.read()

        resultado = limpar_e_formatar_lei(conteudo)

        caminho_saida.parent.mkdir(parents=True, exist_ok=True)

        with open(caminho_saida, 'w', encoding='utf-8') as f:
            f.write(resultado)

        print(f"Sucesso! Arquivo limpo e formatado salvo em: {caminho_saida}")

    except Exception as e:
        print(f"Erro no processamento: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
