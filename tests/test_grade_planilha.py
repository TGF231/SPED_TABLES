# -*- coding: utf-8 -*-
"""A grade onde tem de ser planilha: filtro e ordenação por coluna (o botão
do cabeçalho) e os atalhos do Excel."""

import copy
import unittest

from tests.fabrica import PastaTemporaria, icms_basico
from sped_tables.interface.aviso_embutido import Caixa

try:
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QDialog
    TEM_QT = True
except ImportError:                                         # pragma: no cover
    TEM_QT = False


class TestOrdemDosValores(unittest.TestCase):

    def test_numero_como_numero_texto_como_texto_vazio_no_fim(self):
        from sped_tables.interface.filtro_coluna import (chave_de_ordem,
                                                         valores_distintos)
        self.assertLess(chave_de_ordem("2"), chave_de_ordem("10"))
        self.assertLess(chave_de_ordem("999,99"), chave_de_ordem("1.234,56"))
        self.assertEqual(
            valores_distintos(["b", "10", "", "2", " b ", "A", None]),
            ["2", "10", "A", "b", ""])


@unittest.skipUnless(TEM_QT, "PyQt6 não instalado")
class TestGradePlanilha(unittest.TestCase):

    def setUp(self):
        from unittest import mock
        from tests.test_interface import _app, _esperar
        from sped_tables.interface import janela
        from sped_tables.interface.grade import BlocoWidget
        self.app = _app()
        Sim = Caixa.StandardButton.Yes
        for alvo, nome, valor in (
                (QDialog, "exec", lambda self: 1),
                (Caixa, "question", staticmethod(lambda *a, **k: Sim)),
                (Caixa, "warning", staticmethod(lambda *a, **k: Sim))):
            p = mock.patch.object(alvo, nome, valor)
            p.start()
            self.addCleanup(p.stop)
        pasta = PastaTemporaria()
        caminho = icms_basico(itens=[
            {"COD_ITEM": "P1", "VL_ITEM": "10,00", "CFOP": "1102"},
            {"COD_ITEM": "P2", "VL_ITEM": "2,00", "CFOP": "1102"},
            {"COD_ITEM": "P3", "VL_ITEM": "1.234,56", "CFOP": "1403"},
        ]).gravar(pasta.__enter__())
        self.addCleanup(pasta.__exit__, None, None, None)
        self.j = janela.JanelaPrincipal()
        self.assertTrue(self.j.abrir_caminho(caminho))
        _esperar()

        def fechar():
            self.j.alterado = False
            self.j.close()
        self.addCleanup(fechar)
        bloco = next(w for w in self.j.findChildren(BlocoWidget)
                     if w.bloco == "C")
        bloco.construir()
        mestre = bloco.widget_do_tipo("C100")
        mestre.tabela.setCurrentCell(0, 0)
        self.g = mestre.subwidget_de_tipo("C170")
        self.assertEqual(self.g.tabela.rowCount(), 3)
        self.col = self.g._colunas.index

    def _coluna(self, nome):
        j = self.col(nome)
        return [self.g.tabela.item(i, j).text()
                for i in range(self.g.tabela.rowCount())]

    def test_filtro_por_coluna_mostra_so_os_valores_marcados(self):
        g = self.g
        g.filtrar_coluna("CFOP", {"1102"})
        self.assertEqual(self._coluna("COD_ITEM"), ["P1", "P2"])
        self.assertIn("2 de 3 (filtrado)", g.lbl.text())
        self.assertEqual(g.cabecalho._filtradas, {self.col("CFOP")})
        # a lista de outra coluna só traz o que o filtro do CFOP deixa ver…
        popup = g.abrir_filtro(self.col("COD_ITEM"))
        self.assertEqual(popup._valores, ["P1", "P2"])
        popup.close()
        # …e a da própria coluna continua com todos os valores dela
        popup = g.abrir_filtro(self.col("CFOP"))
        self.assertEqual(popup._valores, ["1102", "1403"])
        self.assertEqual(popup.marcados(), {"1102"})
        popup.close()
        g.limpar_filtros()
        self.assertEqual(g.tabela.rowCount(), 3)
        self.assertEqual(g.cabecalho._filtradas, set())

    def test_ordenacao_e_so_da_tela(self):
        g = self.g
        antes = [r.valor(self.col("COD_ITEM")) for r in g._registros]
        g.ordenar_coluna("VL_ITEM", False)
        self.assertEqual(self._coluna("VL_ITEM"), ["1.234,56", "10,00", "2,00"])
        self.assertEqual(g.cabecalho._ordem, (self.col("VL_ITEM"), False))
        g.ordenar_coluna("VL_ITEM", True)
        self.assertEqual(self._coluna("COD_ITEM"), ["P2", "P1", "P3"])
        # a linha da grade continua apontando para o registro certo
        self.assertEqual(g._registro_da_linha(0).valor(self.col("COD_ITEM")),
                         "P2")
        g.ordenar_coluna("VL_ITEM", None)
        self.assertEqual(self._coluna("COD_ITEM"), antes)
        self.assertEqual([r.valor(self.col("COD_ITEM")) for r in g._registros],
                         antes)

    def test_lista_do_filtro_pesquisa_marca_e_confirma(self):
        from sped_tables.interface.filtro_coluna import PopupFiltro
        emitidos = []
        popup = PopupFiltro("CFOP", ["1102", "1403", ""], None, None)
        popup.filtrar.connect(emitidos.append)
        self.assertEqual(popup.marcados(), {"1102", "1403", ""})
        popup.confirmar()                       # tudo marcado = sem filtro
        self.assertEqual(emitidos, [None])
        popup = PopupFiltro("CFOP", ["1102", "1403", ""], None, None)
        popup.filtrar.connect(emitidos.append)
        popup._tudo.setCheckState(Qt.CheckState.Unchecked)
        self.assertEqual(popup.marcados(), set())
        self.assertFalse(popup.b_ok.isEnabled())
        popup.confirmar()                       # nada marcado não se aplica
        self.assertEqual(emitidos, [None])
        popup.pesquisa.setText("14")
        popup._tudo.setCheckState(Qt.CheckState.Checked)   # só os à vista
        self.assertEqual(popup.marcados(), {"1403"})
        popup.confirmar()
        self.assertEqual(emitidos, [None, {"1403"}])

    def test_selecionar_coluna_e_linha_inteiras(self):
        g = self.g
        g.tabela.setCurrentCell(1, self.col("CFOP"))
        g.selecionar_colunas()
        marcadas = {(ix.row(), ix.column())
                    for ix in g.tabela.selectedIndexes()}
        self.assertEqual(marcadas, {(i, self.col("CFOP")) for i in range(3)})
        g.tabela.setCurrentCell(1, self.col("CFOP"))
        g.selecionar_linhas()
        marcadas = {(ix.row(), ix.column())
                    for ix in g.tabela.selectedIndexes()}
        self.assertEqual(marcadas, {(1, c)
                                    for c in range(g.tabela.columnCount())})

    def test_delete_limpa_as_celulas_e_o_registro(self):
        g = self.g
        j = self.col("VL_ITEM")
        g.tabela.setCurrentCell(0, j)
        g.limpar_celulas()
        self.assertEqual(g.tabela.item(0, j).text(), "")
        self.assertEqual(g._registro_da_linha(0).valor(j), "")
        # a coluna REG não se apaga
        g.tabela.setCurrentCell(0, 0)
        g.limpar_celulas()
        self.assertEqual(g.tabela.item(0, 0).text(), "C170")

    def test_ctrl_seta_para_na_borda_dos_dados(self):
        g = self.g
        j = self.col("COD_ITEM")
        self.assertEqual(g.destino_do_salto(0, j, 1, 0), (2, j))
        self.assertEqual(g.destino_do_salto(2, j, -1, 0), (0, j))
        self.assertEqual(g.destino_do_salto(2, j, 1, 0), (2, j))   # já na borda
        # saindo de um trecho preenchido para um buraco, para depois dele
        g.tabela.item(1, j).setText("")
        self.assertEqual(g.destino_do_salto(0, j, 1, 0), (2, j))
        g.tabela.setCurrentCell(0, j)
        g.saltar(1, 0, estender=True)
        self.assertEqual({ix.row() for ix in g.tabela.selectedIndexes()},
                         {0, 1, 2})
        self.assertEqual(g.tabela.currentRow(), 2)

    def test_so_as_celulas_vistas_sao_criadas(self):
        """Inventário de 45 mil itens: uma célula por campo de cada linha
        travava a tela a cada aba, pesquisa e troca de tema."""
        from tests.test_interface import _esperar
        from sped_tables.interface.grade import MasterDetailWidget
        doc = self.j.doc
        modelo = next(r for r in doc.registros if r.reg == "0200")
        muitos = []
        for i in range(3000):
            r = copy.copy(modelo)
            r.campos = list(modelo.campos)
            r.set_valor(1, "X%d" % i)
            muitos.append(r)
        g = MasterDetailWidget(doc, "0200", lambda: muitos)
        self.addCleanup(g.deleteLater)
        t = g.tabela
        self.assertEqual(t.rowCount(), 3000)
        self.assertIsNotNone(t.ja_criado(0, 1))
        self.assertIsNone(t.ja_criado(2500, 1))
        # quem percorre a grade lê os registros, sem criar célula
        self.assertEqual(g.destino_do_salto(0, 1, 1, 0), (2999, 1))
        t.setCurrentCell(2500, 1)
        g._selecionar_faixas([((2500, 1), (2501, 1))])
        g._copiar()
        self.assertEqual(self.app.clipboard().text(), "X2500\nX2501")
        self.assertIsNone(t.ja_criado(2501, 1))
        g._aplicar_valor_em_selecao("Z")
        self.assertEqual(muitos[2501].valor(1), "Z")
        self.assertEqual(t.item(2501, 1).text(), "Z")
        # rolar até lá cria o que aparece, e o editor abre com o valor
        g.resize(900, 500)
        g.show()
        t.scrollTo(t.model().index(1500, 1))
        _esperar()
        self.assertEqual(t.ja_criado(1500, 1).text(), "X1500")
        t.setCurrentCell(2900, 1)
        t.edit(t.model().index(2900, 1))
        self.assertEqual(t.ja_criado(2900, 1).text(), "X2900")
        # a coluna REG continua fora da edição, mesmo sem ter sido vista
        self.assertFalse(t.item(2990, 0).flags()
                         & Qt.ItemFlag.ItemIsEditable)
        g.close()

    def test_remontar_as_abas_descarta_as_antigas(self):
        from PyQt6 import sip
        from PyQt6.QtCore import QCoreApplication, QEvent
        antiga = self.g
        self.j._montar_abas()
        QCoreApplication.sendPostedEvents(
            None, QEvent.Type.DeferredDelete.value)
        self.assertTrue(sip.isdeleted(antiga))

    def test_remontar_as_abas_nao_perde_a_conferencia_agendada(self):
        for remontar in (self.j._montar_abas, self.j.alternar_tema,
                         self.j.alternar_tema):
            self.j._marcar_alterado()
            remontar()
            painel = self.j._painel_assistente()
            self.assertTrue(painel._timer.isActive())
            self.assertTrue(painel._rediagnosticar)
            painel.cancelar_agenda()


if __name__ == "__main__":
    unittest.main()
