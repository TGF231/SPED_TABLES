# -*- coding: utf-8 -*-
"""Contrato do tema: nenhuma cor literal na interface, folha completa nos
dois temas e nas duas densidades."""

import glob
import os
import re
import unittest

from tests.test_interface import _app

RAIZ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(
    __file__))), "sped_tables", "interface")
COR = re.compile(r"#[0-9A-Fa-f]{6}\b|#[0-9A-Fa-f]{3}\b")


class TesteTema(unittest.TestCase):

    def test_nenhuma_cor_literal_fora_do_tema(self):
        # cor literal some no tema escuro: tudo sai de tema.atual()
        achados = []
        for arq in glob.glob(os.path.join(RAIZ, "**", "*.py"), recursive=True):
            # tema.py e os tokens do MegUI (gerados) são onde a cor mora
            if os.path.basename(arq) in ("tema.py", "tema_tokens.py"):
                continue
            with open(arq, encoding="utf-8") as f:
                for n, linha in enumerate(f, 1):
                    if COR.search(linha):
                        achados.append("%s:%d" % (os.path.relpath(arq, RAIZ), n))
        self.assertEqual(achados, [])

    def test_camadas_da_tela_se_distinguem(self):
        from sped_tables.interface import tema

        def luminancia(hexa):
            h = hexa.lstrip("#")
            canais = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
            r, g, b = [c / 12.92 if c <= 0.04045
                       else ((c + 0.055) / 1.055) ** 2.4 for c in canais]
            return 0.2126 * r + 0.7152 * g + 0.0722 * b

        def contraste(a, b):
            menor, maior = sorted((luminancia(a), luminancia(b)))
            return (maior + 0.05) / (menor + 0.05)

        for p in (tema.CLARO, tema.ESCURO):
            with self.subTest(tema=p.nome):
                self.assertGreaterEqual(contraste(p.surface, p.caixa), 1.2)
                self.assertGreaterEqual(
                    contraste(p.caixa, p.cartao_caixa), 1.2)
                for fundo in (p.caixa, p.cartao_caixa):
                    self.assertGreaterEqual(contraste(p.ink, fundo), 4.5)
                    self.assertGreaterEqual(contraste(p.ink_2, fundo), 4.5)
                # os números da faixa, texto pequeno sobre o cartão
                for cor in (p.bad_texto, p.warn_texto, p.ok_texto):
                    self.assertGreaterEqual(
                        contraste(cor, p.surface_2), 4.5, cor)

    def test_folha_pinta_a_caixa_com_o_tom_dela(self):
        _app()
        from sped_tables.interface import tema
        qss = tema.folha_estilo()
        regra = qss[qss.index('QFrame[role="caixaFerramentas"] {'):]
        self.assertIn("background: %s;" % tema.atual().caixa,
                      regra[:regra.index("}")])

    def test_faixa_usa_os_tons_de_texto(self):
        _app()
        from sped_tables.interface import tema
        qss = tema.folha_estilo()
        for papel, cor in (("erro", "bad_texto"), ("aviso", "warn_texto"),
                           ("ok", "ok_texto"), ("achadoErro", "bad_texto"),
                           ("achadoAviso", "warn_texto")):
            regra = qss[qss.index(
                'QWidget#faixaValidacao QLabel[role="%s"]' % papel):]
            self.assertIn(getattr(tema.atual(), cor),
                          regra[:regra.index("}")], papel)

    def test_folha_sem_marcador_sobrando(self):
        _app()
        from sped_tables.interface import tema
        antes = (tema.e_escuro(), tema.densidade())
        try:
            for escuro in (False, True):
                for dens in tema.DENSIDADES:
                    tema.definir_escuro(escuro)
                    tema.definir_densidade(dens)
                    qss = tema.folha_estilo()
                    self.assertNotIn("$", qss)
                    self.assertIn(tema.atual().accent_linha, qss)
        finally:
            tema.definir_escuro(antes[0])
            tema.definir_densidade(antes[1])


if __name__ == "__main__":
    unittest.main()


class TestFormaMegui3(unittest.TestCase):
    """MegUI 3: camadas por tom, dois raios, botão por tom e nada que se
    mova no hover. Antes (MegUI 2) o cartão tinha sombra e subia 2 px."""

    def setUp(self):
        _app()
        from sped_tables.interface import tema
        self.tema = tema
        self.escuro = tema.e_escuro()
        self.addCleanup(tema.definir_escuro, self.escuro)

    def _cartao(self):
        from sped_tables.interface.cartao_ferramenta import CartaoFerramenta
        return CartaoFerramenta("Ferramenta", "dica")

    def test_cartao_sem_sombra(self):
        # o efeito gráfico rasteriza o widget e tira o ClearType do texto
        self.assertIsNone(self._cartao().graphicsEffect())

    def test_cartao_nao_sobe_no_hover(self):
        from PyQt6.QtCore import QEvent, QPointF
        from PyQt6.QtGui import QEnterEvent
        c = self._cartao()
        c.move(10, 40)
        c.show()
        self.addCleanup(c.close)
        p = QPointF(5, 5)
        _app().sendEvent(c, QEnterEvent(p, p, p))
        self.assertEqual(c.y(), 40)
        _app().sendEvent(c, QEvent(QEvent.Type.Leave))
        self.assertEqual(c.y(), 40)

    def test_nenhum_raio_de_pilula(self):
        # dois raios (8 e 12) e a marca de 6; o resto é concêntrico e menor
        from sped_tables.interface import tema_tokens as megui
        for escuro in (False, True):
            self.tema.definir_escuro(escuro)
            qss = self.tema.folha_estilo()
            raios = {int(r) for r in re.findall(r"radius:\s*(\d+)px", qss)}
            self.assertTrue(raios, "a folha não tem raio")
            self.assertLessEqual(max(raios), megui.RAIOS["cartao"])

    def test_botao_preenchido_por_tom(self):
        self.tema.definir_escuro(False)
        p = self.tema.atual()
        tom = self.tema.tom(p.ink, self.tema.TOM_BOTAO)
        self.assertTrue(tom.startswith("rgba("))
        qss = self.tema.folha_estilo()
        bloco = qss[qss.index("QPushButton {"):]
        bloco = bloco[:bloco.index("}")]
        self.assertIn(tom, bloco)
        self.assertNotIn("border: 1px solid " + p.border_2, bloco)

    def test_mistura(self):
        self.assertEqual(self.tema.mistura("#000000", "#FFFFFF", 50),
                         "#808080")
        self.assertEqual(self.tema.mistura("#123456", "#FFFFFF", 0),
                         "#123456")

    def test_acento_cheio_so_na_acao_primaria(self):
        # o acento como preenchimento aparece só nas regras da ação
        # primária (accent / primario); no resto é accent_linha
        self.tema.definir_escuro(True)
        p = self.tema.atual()
        qss = self.tema.folha_estilo()
        for regra in re.findall(r"([^{}]+)\{([^}]*)\}", qss):
            seletor, corpo = regra
            if re.search(r"background:\s*%s;" % re.escape(p.accent), corpo):
                self.assertTrue(
                    "accent" in seletor or "primario" in seletor, seletor)


class TestFontesDoMegui(unittest.TestCase):
    def test_inter_e_jetbrains_carregam(self):
        from tests.test_interface import _app
        from sped_tables.interface import tema
        _app()
        familias = tema.carregar_fontes()
        self.assertIn("Inter", familias)
        self.assertIn("JetBrains Mono", familias)
