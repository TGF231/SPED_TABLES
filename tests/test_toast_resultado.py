"""O resultado das ferramentas do Quick é um toast flutuante, centralizado
embaixo: some sozinho quando é só informação, fica quando traz botão."""

import os
import tempfile
import unittest
from unittest import mock

from tests.test_interface import _app


class TestToastResultado(unittest.TestCase):
    def setUp(self):
        _app()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        amb = mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": self.tmp.name,
                                           "SPED_TABLES_MODO": "quick"})
        amb.start()
        self.addCleanup(amb.stop)
        from sped_tables.interface.janela import JanelaPrincipal
        self.j = JanelaPrincipal()
        self.j.resize(1200, 800)
        self.tela = self.j.tela_inicial
        self.tela.resize(1200, 760)

    def test_flutua_sem_entrar_no_leiaute(self):
        self.assertEqual(self.tela.layout().indexOf(self.tela.cx_resultado),
                         -1)

    def test_centralizado_embaixo(self):
        self.tela.resultado("Feito", "Tudo certo.")
        cx = self.tela.cx_resultado
        g = self.tela._geometria_do_toast()
        centro = g.x() + g.width() // 2
        self.assertLessEqual(abs(centro - self.tela.width() // 2), 1)
        self.assertGreater(g.y(), self.tela.height() // 2)
        self.assertLessEqual(g.bottom(), self.tela.height())
        self.assertFalse(cx.isHidden())

    def test_so_informacao_some_sozinho(self):
        self.tela.resultado("Feito", "Tudo certo.")
        self.assertTrue(self.tela._relogio_toast.isActive())
        self.tela._relogio_toast.timeout.emit()
        self.assertTrue(self.tela.cx_resultado.isHidden())

    def test_com_botao_fica(self):
        self.tela.resultado("Feito", "Agora recalcule.",
                            [("Recalcular", lambda: None)])
        self.assertFalse(self.tela._relogio_toast.isActive())

    def test_mouse_em_cima_segura(self):
        from PyQt6.QtCore import QEvent
        self.tela.resultado("Feito", "Tudo certo.")
        self.tela.eventFilter(self.tela.cx_resultado, QEvent(QEvent.Type.Enter))
        self.assertFalse(self.tela._relogio_toast.isActive())
        self.tela.eventFilter(self.tela.cx_resultado, QEvent(QEvent.Type.Leave))
        self.assertTrue(self.tela._relogio_toast.isActive())


if __name__ == "__main__":
    unittest.main()
