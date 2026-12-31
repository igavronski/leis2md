import tempfile
import unittest
from pathlib import Path

from _formatar_lei_html import (
    converter_html_para_markdown,
    extrair_texto_de_html,
    ler_arquivo_html,
)


class TestFormatarLeiHTML(unittest.TestCase):
    def test_ignora_texto_tachado_strike_s_del(self):
        html_input = """
        <p>Art. 1º <strike>Texto revogado antigo</strike>Texto vigente atual.</p>
        <p>Art. 2º <s><span>Outro revogado</span></s> <del>Mais um revogado</del>Vigente.</p>
        """
        resultado = converter_html_para_markdown(html_input)
        self.assertNotIn("revogado", resultado.lower())
        self.assertIn("###### Art. 1º\nTexto vigente atual.", resultado)
        self.assertIn("###### Art. 2º\nVigente.", resultado)

    def test_ignora_texto_tachado_via_css_line_through(self):
        html_input = """
        <td width="50%">
          <font face="Arial" size="2">
            <p class="MsoNormal" style="text-align: justify; text-indent:0">
              <span style="color: #800000; text-decoration:line-through">
                Estabelece o regime jurídico das parcerias voluntárias revogado.
              </span>
            </p>
          </font>
          <p class="MsoNormal" style="text-align: justify; text-indent:0">
            <font face="Arial" size="2">
              <span style="color: black"><a name="ementa"></a></span>
              <font color="#800000">
                Estabelece o regime jurídico das parcerias entre a administração pública.
                <a href="../../../_Ato2015-2018/2015/Lei/L13204.htm#art1">
                  <font color="#800000">(Redação dada pela Lei nº 13.204, de 2015)</font>
                </a>
              </font>
            </font>
          </p>
        </td>
        """
        resultado = converter_html_para_markdown(html_input)
        self.assertNotIn("voluntárias revogado", resultado.lower())
        self.assertIn("parcerias entre a administração pública", resultado)
        self.assertIn("(Redação dada pela Lei nº 13.204, de 2015)", resultado)

    def test_remove_nbsp_e_espacos_duplicados(self):
        html_input = "<p>&nbsp;&nbsp;&nbsp;Art.&nbsp;1º&nbsp;&nbsp;Texto&nbsp;com&nbsp;espaços.</p>"
        resultado = converter_html_para_markdown(html_input)
        self.assertNotIn("\xa0", resultado)
        self.assertNotIn("&nbsp;", resultado)
        self.assertIn("###### Art. 1º\nTexto com espaços.", resultado)

    def test_converte_entidades_html_para_utf8(self):
        html_input = """
        <p>CAP&Iacute;TULO I</p>
        <p>DAS DISPOSI&Ccedil;&Otilde;ES GERAIS</p>
        <p>Art. 1&ordm; &sect; 1&ordm; A aten&ccedil;&atilde;o &agrave; sa&uacute;de.</p>
        <p>I &#150; primeiro inciso;</p>
        <h2>N&Iacute;SIA TRINDADE LIMA</h2>
        """
        texto = extrair_texto_de_html(html_input)
        self.assertIn("CAPÍTULO I", texto)
        self.assertIn("DAS DISPOSIÇÕES GERAIS", texto)
        self.assertIn("Art. 1º § 1º A atenção à saúde.", texto)
        self.assertIn("I – primeiro inciso;", texto)
        self.assertIn("NÍSIA TRINDADE LIMA", texto)

    def test_converte_ordinais_superscritos_e_sublinhados(self):
        html_input = """
        <p>LEI N<sup>o</sup> 10.741, DE 1<sup><u>o</u></sup> DE OUTUBRO DE 2003.</p>
        <p>Art. 5<sup><u>o</u></sup> Texto do artigo.</p>
        <p>§ 2<u><sup>o</sup></u> Texto do parágrafo.</p>
        <p>Art. 6º Aplica-se à 1<sup><u>a</u></sup> e à 2<u><sup>a</sup></u> parcela, e à 3<sup>a</sup> via.</p>
        <p>Conforme as Leis n<sup><u>os</u></sup> 6.437 e 9.784.</p>
        """
        texto = extrair_texto_de_html(html_input)
        self.assertIn("LEI Nº 10.741, DE 1º DE OUTUBRO DE 2003.", texto)
        self.assertIn("Art. 5º Texto do artigo.", texto)
        self.assertIn("§ 2º Texto do parágrafo.", texto)
        self.assertIn("1ª e à 2ª parcela, e à 3ª via.", texto)
        self.assertIn("Leis nos 6.437 e 9.784.", texto)

    def test_ignora_script_style_e_head(self):
        html_input = """
        <html>
        <head><title>Pagina Ignorada</title><style>body { color: red; }</style></head>
        <body>
            <p>Art. 1º Conteúdo válido.</p>
            <script>var f5_cspm = { secret: 123 };</script>
        </body>
        </html>
        """
        resultado = converter_html_para_markdown(html_input)
        self.assertNotIn("Pagina Ignorada", resultado)
        self.assertNotIn("color: red", resultado)
        self.assertNotIn("f5_cspm", resultado)
        self.assertIn("Conteúdo válido.", resultado)

    def test_estrutura_markdown_completa(self):
        html_input = """
        <p>LEI Nº 10.741, DE 1º DE OUTUBRO DE 2003.</p>
        <p>TÍTULO I<br>Disposições Preliminares</p>
        <p>CAPÍTULO I<br>Do Direito à Vida</p>
        <p>Art. 3º É obrigação da família.</p>
        <p>§ 1º A garantia compreende:</p>
        <p>I &#150; atendimento preferencial;</p>
        <p>II – preferência na execução.</p>
        """
        resultado = converter_html_para_markdown(html_input)
        self.assertIn("# LEI Nº 10.741, DE 1º DE OUTUBRO DE 2003.", resultado)
        self.assertIn("### TÍTULO I — Disposições Preliminares", resultado)
        self.assertIn("#### CAPÍTULO I — Do Direito à Vida", resultado)
        self.assertIn("###### Art. 3º\nÉ obrigação da família.", resultado)
        self.assertIn("* **§ 1º** A garantia compreende:", resultado)
        self.assertIn("  * **I —** atendimento preferencial;", resultado)
        self.assertIn("  * **II —** preferência na execução.", resultado)

    def test_portaria_header_h1(self):
        html_input = "<h1>PORTARIA GM/MS N&ordm; 1.604, DE 18 DE OUTUBRO DE 2023</h1>"
        resultado = converter_html_para_markdown(html_input)
        self.assertEqual(resultado, "# PORTARIA GM/MS Nº 1.604, DE 18 DE OUTUBRO DE 2023")

    def test_leitura_arquivo_iso_8859_1(self):
        html_iso = (
            '<meta http-equiv="Content-Type" content="text/html; charset=iso-8859-1" />'
            "<p>Art. 1º Ação e proteção à saúde.</p>"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            caminho = Path(tmpdir) / "lei_iso.htm"
            caminho.write_bytes(html_iso.encode("iso-8859-1"))

            conteudo = ler_arquivo_html(caminho)
            resultado = converter_html_para_markdown(conteudo)
            self.assertIn("###### Art. 1º\nAção e proteção à saúde.", resultado)

    def test_preserva_cabecalho_de_dispositivos_revogados(self):
        html_input = """
        <p>X - às parcerias vigentes.
          <a href="#x">(Incluído pela Lei nº 13.204, de 2015)</a>
        </p>
        <p><strike>Art. 25. É permitida a atuação em rede.</strike>
          <a href="#r">(Revogado pela Lei nº 13.204, de 2015)</a>
        </p>
        <p><span style="text-decoration:line-through">I - primeira regra revogada;</span>
          <a href="#r">( Revogado pela Lei nº 13.204, de 2015)</a>
        </p>
        <p><s>a) <i> </i> alínea revogada;</s> (Revogada pela Lei nº 13.204, de 2015)</p>
        <p><del>§ 2º
          parágrafo revogado.</del> (Revogado pela Lei nº 13.204, de 2015)</p>
        <p><strike>Parágrafo único. Texto revogado do parágrafo único.</strike> (Revogado pela Lei nº 13.204, de 2015)</p>
        """
        resultado = converter_html_para_markdown(html_input)
        self.assertNotIn("atuação em rede", resultado)
        self.assertNotIn("primeira regra revogada", resultado)
        self.assertNotIn("alínea revogada", resultado)
        self.assertNotIn("parágrafo revogado", resultado)
        self.assertNotIn("Texto revogado do parágrafo único", resultado)
        self.assertIn("###### Art. 25.\n(Revogado pela Lei nº 13.204, de 2015)", resultado)
        self.assertIn("  * **I —** ( Revogado pela Lei nº 13.204, de 2015)", resultado)
        self.assertIn("a) (Revogada pela Lei nº 13.204, de 2015)", resultado)
        self.assertIn("* **§ 2º** (Revogado pela Lei nº 13.204, de 2015)", resultado)
        self.assertIn("* **Parágrafo único.** (Revogado pela Lei nº 13.204, de 2015)", resultado)

    def test_nao_duplica_cabecalho_quando_redacao_substituida(self):
        html_input = """
        <p><span style="text-decoration:line-through">Art. 45. Texto antigo.</span></p>
        <p>Art. 45. Texto novo. (Redação dada pela Lei nº 13.204, de 2015)</p>
        <p><span style="text-decoration:line-through">I - item antigo;</span></p>
        <p>I - item novo; (Redação dada pela Lei nº 13.204, de 2015)</p>
        """
        resultado = converter_html_para_markdown(html_input)
        self.assertEqual(resultado.count("###### Art. 45."), 1)
        self.assertEqual(resultado.count("  * **I —**"), 1)
        self.assertNotIn("Texto antigo", resultado)
        self.assertNotIn("item antigo", resultado)
        self.assertIn("Texto novo. (Redação dada pela Lei nº 13.204, de 2015)", resultado)

    def test_nao_preserva_referencia_minuscula_art_em_tachado(self):
        html_input = (
            "<p><strike>art. 34 da Lei nº 8.666, de 1993.</strike> "
            "(Revogado pela Lei nº 13.204, de 2015)</p>"
        )
        resultado = converter_html_para_markdown(html_input)
        self.assertEqual(resultado, "(Revogado pela Lei nº 13.204, de 2015)")

    def test_observacao_nao_quebra_linha_apos_pontuacao(self):
        html_input = """
        <p>Art. 2º Definições:</p>
        <p>
          <span>I - organização da sociedade civil;</span>
          <font color="#800000">
            <a href="#r">(Redação dada pela Lei nº 13.204, de 2015)</a>
          </font>
        </p>
        <p>
          <span>II - aprovação com ressalvas; ou</span>
          <a href="#r">(Incluído pela Lei nº 13.204, de 2015)</a>
        </p>
        <p>
          <span>Art. 3º É obrigação da família.</span>
          <a href="#v">(Vigência)</a>
        </p>
        """
        resultado = converter_html_para_markdown(html_input)
        self.assertIn(
            "  * **I —** organização da sociedade civil; (Redação dada pela Lei nº 13.204, de 2015)",
            resultado,
        )
        self.assertIn(
            "  * **II —** aprovação com ressalvas; ou (Incluído pela Lei nº 13.204, de 2015)",
            resultado,
        )
        self.assertIn("###### Art. 3º\nÉ obrigação da família. (Vigência)", resultado)

    def test_observacao_em_texto_puro_nao_vaza_para_proximo_dispositivo(self):
        from _formatar_lei_html import limpar_e_formatar_lei

        texto = (
            "Art. 1º Caput:\n"
            "VII - (revogado);\n"
            "(Redação dada pela Lei nº 13.204, de 2015) a) item seguinte;\n"
            "(Incluído pela Lei nº 13.204, de 2015)\n"
            "Parágrafo único.\n"
            "(Revogado)."
        )
        resultado = limpar_e_formatar_lei(texto)
        self.assertIn(
            "  * **VII —** (revogado); (Redação dada pela Lei nº 13.204, de 2015)",
            resultado,
        )
        self.assertIn("a) item seguinte; (Incluído pela Lei nº 13.204, de 2015)", resultado)
        self.assertIn("* **Parágrafo único.** (Revogado).", resultado)

    def test_formatar_lei_txt_observacoes(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "formatar_lei_txt",
            Path(__file__).resolve().parent / "_formatar-lei.py",
        )
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)

        texto = (
            "Art. 1º Caput:\n"
            "I - primeiro item;\n"
            "(Redação dada pela Lei nº 13.204, de 2015)\n"
            "II - segundo item:\n"
            "(Incluído pela Lei nº 13.204, de 2015) a) alínea;\n"
            "(Revogada)."
        )
        resultado = modulo.limpar_e_formatar_lei(texto)
        self.assertIn(
            "  * **I —** primeiro item; (Redação dada pela Lei nº 13.204, de 2015)",
            resultado,
        )
        self.assertIn(
            "  * **II —** segundo item: (Incluído pela Lei nº 13.204, de 2015)",
            resultado,
        )
        self.assertIn("a) alínea; (Revogada).", resultado)

    def test_formatar_lei_txt_remove_tachado_e_preserva_revogado(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "formatar_lei_txt",
            Path(__file__).resolve().parent / "_formatar-lei.py",
        )
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)

        texto = (
            "PORTARIA GM/MS N° 1.604, DE 18 DE OUTUBRO DE 2023\n\n"
            "~~Art. 1º Redação antiga substituída.~~\n\n"
            "Art. 1º Redação nova vigente.\n\n"
            "~~Art. 2º Artigo revogado inteiro.~~\n\n"
            "[(Revogado pela Lei nº 13.204, de 2015)](http://exemplo.gov.br)\n\n"
            "~~Parágrafo único.\nTexto revogado do parágrafo.~~\n\n"
            "[(Revogado pela Lei nº 13.204, de 2015)](http://exemplo.gov.br)\n\n"
            "~~I - inciso revogado;~~\n"
            "(Revogado pela Lei nº 13.204, de 2015)\n\n"
            "§ 1° Parágrafo com símbolo de grau."
        )
        resultado = modulo.limpar_e_formatar_lei(texto)
        self.assertIn("# PORTARIA GM/MS N° 1.604, DE 18 DE OUTUBRO DE 2023", resultado)
        self.assertNotIn("~~", resultado)
        self.assertNotIn("Redação antiga substituída", resultado)
        self.assertNotIn("Artigo revogado inteiro", resultado)
        self.assertNotIn("Texto revogado do parágrafo", resultado)
        self.assertNotIn("inciso revogado", resultado)
        self.assertEqual(resultado.count("###### Art. 1º"), 1)
        self.assertIn("###### Art. 2º\n(Revogado pela Lei nº 13.204, de 2015)", resultado)
        self.assertIn("* **Parágrafo único.** (Revogado pela Lei nº 13.204, de 2015)", resultado)
        self.assertIn("  * **I —** (Revogado pela Lei nº 13.204, de 2015)", resultado)
        self.assertIn("* **§ 1°** Parágrafo com símbolo de grau.", resultado)

    def test_consistencia_limpar_e_formatar_lei_entre_scripts(self):
        import importlib.util
        from _formatar_lei_html import limpar_e_formatar_lei as fmt_html_fn

        spec = importlib.util.spec_from_file_location(
            "formatar_lei_txt",
            Path(__file__).resolve().parent / "_formatar-lei.py",
        )
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)

        texto = (
            "PORTARIA GM/MS N° 1.604, DE 18 DE OUTUBRO DE 2023\n\n"
            "Art. 1º Caput:\n"
            "I - primeiro item;\n"
            "(Redação dada pela Lei nº 13.204, de 2015)\n"
            "§ 1° Texto do parágrafo.\n"
            "Parágrafo único. Texto do parágrafo único.\n"
            "(Vigência)"
        )
        self.assertEqual(modulo.limpar_e_formatar_lei(texto), fmt_html_fn(texto))


if __name__ == "__main__":
    unittest.main()
