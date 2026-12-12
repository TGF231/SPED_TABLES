"""O leiaute em fluxo da tela do Quick: quebra linha em vez de alargar."""

import unittest

from PyQt6.QtWidgets import QPushButton, QWidget

from tests.test_interface import _app
from sped_tables.interface.fluxo import LeiauteFluxo


class TestLeiauteFluxo(unittest.TestCase):
    def setUp(self):
        _app()
        self.caixa = QWidget()
        self.lay = LeiauteFluxo(self.caixa, espaco=8)
        self.botoes = [QPushButton("Ferramenta de nome comprido %d" % n)
                       for n in range(6)]
        for b in self.botoes:
            self.lay.addWidget(b)

    def test_largura_minima_nao_empurra_para_os_lados(self):
        m = self.lay.contentsMargins()
        self.assertEqual(self.lay.minimumSize().width(),
                         m.left() + m.right())

    def test_estreito_quebra_em_mais_linhas(self):
        largo = self.lay.heightForWidth(2000)
        estreito = self.lay.heightForWidth(250)
        self.assertGreater(estreito, largo)

    def test_nenhum_item_passa_da_largura(self):
        self.caixa.resize(120, self.lay.heightForWidth(120))
        self.lay.setGeometry(self.caixa.rect())
        for b in self.botoes:
            self.assertLessEqual(b.geometry().right(), 120)


class TestJanelaSemAlca(unittest.TestCase):
    def test_barra_de_status_sem_alca_no_canto(self):
        import os, tempfile
        from unittest import mock
        _app()
        from sped_tables.interface.janela import JanelaPrincipal
        with tempfile.TemporaryDirectory() as p, \
                mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}):
            j = JanelaPrincipal()
            self.assertFalse(j.statusBar().isSizeGripEnabled())
            j.deleteLater()

    def test_barra_de_rolagem_nao_cobre_os_cartoes(self):
        # sem folga à direita a barra vertical encostava nos cartões das
        # ferramentas e cobria a borda deles
        import os, tempfile
        from unittest import mock
        _app()
        from sped_tables.interface.janela import JanelaPrincipal
        with tempfile.TemporaryDirectory() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "quick"}):
            j = JanelaPrincipal()
            tela = j.tela_inicial
            self.assertGreater(
                tela.coluna_etapas.contentsMargins().right(), 0)
            j.deleteLater()


if __name__ == "__main__":
    unittest.main()
