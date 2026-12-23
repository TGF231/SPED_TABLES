# -*- coding: utf-8 -*-
"""O cartão de ferramenta da tela das ferramentas."""

import unittest

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from tests.test_interface import _app


def com_o_visual_do_programa(caso):
    """Carrega as fontes do programa e devolve o `tema`; a densidade volta
    no fim do teste. A folha de estilo vai no widget medido, não no
    aplicativo: nele o Qt repoliria toda janela que a suíte já criou."""
    from sped_tables.interface import tema
    _app()
    tema.carregar_fontes()
    caso.addCleanup(tema.definir_densidade, tema.densidade())
    return tema


class TestCartaoFerramenta(unittest.TestCase):
    def setUp(self):
        self.app = _app()
        from sped_tables.interface.cartao_ferramenta import CartaoFerramenta
        self.Cartao = CartaoFerramenta
        self.c = CartaoFerramenta("Alterar PIS/COFINS", "Alterar PIS/COFINS…")
        self.emitidos = []
        self.c.clicado.connect(lambda: self.emitidos.append(1))

    def test_papel_e_nome(self):
        c = self.c
        self.assertEqual(c.property("role"), "cartaoFerramenta")
        self.assertTrue(c.lbl_nome.wordWrap())
        # o nome pode quebrar depois da barra: largura zero só no exibido
        self.assertEqual(c.lbl_nome.text(),
                         "Alterar PIS/" + chr(0x200B) + "COFINS")
        self.assertEqual(c.accessibleName(), "Alterar PIS/COFINS")
        self.assertEqual(c.toolTip(), "Alterar PIS/COFINS…")
        self.assertEqual(c.focusPolicy(), Qt.FocusPolicy.StrongFocus)
        self.assertTrue(c.lbl_destino.isHidden())

    def test_tamanho_vem_de_quem_arruma(self):
        c = self.c
        c.definir_tamanho(128, 98)
        self.assertEqual((c.minimumWidth(), c.height()), (128, 98))
        self.assertEqual(c.layout().contentsMargins().left(), 12)
        # abaixo de 96 px de altura o cartão encolhe a margem
        c.definir_tamanho(108, 74)
        self.assertEqual(c.layout().contentsMargins().left(), 8)

    def test_altura_para_cabe_o_nome(self):
        c = self.Cartao("Conferir o CST de PIS/COFINS pelo NCM e o resto")
        largo, estreito = c.altura_para(300), c.altura_para(110)
        self.assertGreater(estreito, largo)

    def test_medir_nao_mexe_no_cartao_e_guarda_o_resultado(self):
        from unittest import mock
        from sped_tables.interface import cartao_ferramenta as cf
        tema = com_o_visual_do_programa(self)
        c = self.Cartao("Conferir o CST de PIS/COFINS pelo NCM")
        c.setStyleSheet(tema.folha_estilo())
        c.definir_tamanho(150, 128)
        antes = c.altura_para(110, True), c.largura_minima(True)
        self.assertEqual(c.lbl_nome.property("role"), "cartaoNome")
        with mock.patch.object(cf, "definir_papel",
                               wraps=cf.definir_papel) as trocas:
            self.assertEqual(
                (c.altura_para(110, True), c.largura_minima(True)), antes)
        trocas.assert_not_called()
        # outra folha (tema, densidade, escala): a medida é refeita
        c.setStyleSheet(tema.folha_estilo() +
                        'QLabel[role="cartaoNomeCompacto"] '
                        '{ font-size: 30px; }'
                        'QFrame[role="cartaoFerramenta"] '
                        'QLabel[role="cartaoNomeCompacto"] '
                        '{ font-size: 30px; }')
        self.assertGreater(c.altura_para(110, True), antes[0])

    def test_marca_do_outro_sped(self):
        tema = com_o_visual_do_programa(self)
        c = self.Cartao("Recalcular E110", "<p>Apura.</p>",
                        "EFD Contribuições")
        c.setStyleSheet(tema.folha_estilo())
        abre = "Abre o EFD Contribuições"
        self.assertEqual(c.accessibleName(), "Recalcular E110. " + abre)
        self.assertIn(abre, c.toolTip())
        c.resize(200, 128)
        c.definir_tamanho(150, 128)
        c.show()
        self.addCleanup(c.close)
        self.assertEqual(c.lbl_destino.text(), "↗ EFD Contribuições")
        # pequeno: só a seta, o nome do destino fica na dica
        c.definir_tamanho(108, 74)
        self.assertEqual(c.lbl_destino.text(), "↗")

    def test_clique_emite(self):
        QTest.mouseClick(self.c, Qt.MouseButton.LeftButton)
        self.assertEqual(len(self.emitidos), 1)

    def test_clique_direito_nao_emite(self):
        QTest.mouseClick(self.c, Qt.MouseButton.RightButton)
        self.assertEqual(self.emitidos, [])

    def test_enter_e_espaco_emitem(self):
        for tecla in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            QTest.keyClick(self.c, tecla)
        self.assertEqual(len(self.emitidos), 3)

    def test_tecla_segurada_nao_repete(self):
        from PyQt6.QtCore import QEvent
        from PyQt6.QtGui import QKeyEvent
        ev = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Return,
                       Qt.KeyboardModifier.NoModifier, "", True)
        self.c.keyPressEvent(ev)
        self.assertEqual(self.emitidos, [])

    def test_desabilitado_nao_emite(self):
        self.c.setEnabled(False)
        QTest.mouseClick(self.c, Qt.MouseButton.LeftButton)
        QTest.keyClick(self.c, Qt.Key.Key_Return)
        self.assertEqual(self.emitidos, [])


if __name__ == "__main__":
    unittest.main()
