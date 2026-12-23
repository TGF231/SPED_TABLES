# -*- coding: utf-8 -*-
"""O cartão de ferramenta da tela do Quick Support."""

import unittest

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from tests.test_interface import _app


class TestCartaoFerramenta(unittest.TestCase):
    def setUp(self):
        self.app = _app()
        from sped_tables.interface.cartao_ferramenta import CartaoFerramenta
        self.Cartao = CartaoFerramenta
        self.c = CartaoFerramenta("Alterar PIS/COFINS", "Alterar PIS/COFINS…")
        self.emitidos = []
        self.c.clicado.connect(lambda: self.emitidos.append(1))

    def test_papel_e_medidas(self):
        c = self.c
        self.assertEqual(c.property("role"), "cartaoFerramenta")
        self.assertEqual(c.width(), self.Cartao.LARGURA)
        self.assertGreaterEqual(c.minimumHeight(), self.Cartao.ALTURA)
        self.assertTrue(c.lbl_nome.wordWrap())
        self.assertEqual(c.lbl_nome.text(), "Alterar PIS/COFINS")
        self.assertEqual(c.toolTip(), "Alterar PIS/COFINS…")
        self.assertEqual(c.focusPolicy(), Qt.FocusPolicy.StrongFocus)

    def test_cartao_pequeno_e_quadrado(self):
        """A pessoa: ocupavam espaço demais — menores, quase quadrados."""
        self.assertEqual(self.Cartao.LARGURA, self.Cartao.ALTURA)
        self.assertLess(self.Cartao.LARGURA, 160)
        m = self.c.layout().contentsMargins()
        # 16 px dentro do cartão, em toda tela (MegUI 3)
        self.assertLessEqual(m.left(), 16)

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
