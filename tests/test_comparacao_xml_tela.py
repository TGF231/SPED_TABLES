# -*- coding: utf-8 -*-
"""A tela de *Comparar o arquivo com os XMLs*: uma ferramenta no lugar de
seis, abas por seção, corrigir o que é seguro e o próximo passo."""

import os
import unittest
from unittest import mock

from PyQt6.QtWidgets import QFileDialog, QMessageBox

from sped_tables.dominio import diagnostico
from sped_tables.interface import acoes
from tests.fabrica import PastaTemporaria, contrib_basico, icms_basico, nfe_xml
from tests.test_interface import _app, _esperar

REMOVIDAS = ("act_xmls", "act_conferir_itens", "act_conferir_c190",
             "act_datas_xml", "act_reducao_xml", "act_regenerar_entradas",
             # fase 2: a NFC-e entrou na comparação
             "act_validar_c175_65", "act_c170_ficticios_icms",
             "act_remover_ficticios_icms", "act_importar_xml",
             "act_regenerar_c175_65")


class TestComparacaoNaTela(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def setUp(self):
        self._pasta = PastaTemporaria()
        self.p = self._pasta.__enter__()
        self._env = mock.patch.dict(os.environ, {
            "SPED_TABLES_DADOS": os.path.join(self.p, "dados"),
            "SPED_TABLES_MODO": "full"})
        self._env.start()

    def tearDown(self):
        self._env.stop()
        self._pasta.__exit__(None, None, None)

    def _janela(self, montador, *xmls):
        from sped_tables.interface.janela import JanelaPrincipal
        pasta = os.path.join(self.p, "xmls")
        os.makedirs(pasta, exist_ok=True)
        for i, x in enumerate(xmls):
            with open(os.path.join(pasta, "n%d.xml" % i), "w",
                      encoding="utf-8") as fh:
                fh.write(x)
        j = JanelaPrincipal()
        self.assertTrue(j.abrir_caminho(montador.gravar(self.p)))
        _esperar()
        self.pasta_xml = pasta
        return j

    def _abrir(self, j):
        with mock.patch.object(QFileDialog, "getExistingDirectory",
                               staticmethod(lambda *a, **k: self.pasta_xml)):
            j.comparar_com_xmls()
        return getattr(j, "_janelas", {}).get("DialogoComparacaoXml")

    def _fechar(self, j):
        j.sessao.alterado = False
        j.close()

    def test_acao_unica_no_grupo_xml(self):
        atributos = {a.atributo for a in acoes.ACOES}
        for r in REMOVIDAS:
            self.assertNotIn(r, atributos)
        xml = [a.atributo for a in acoes.visiveis("1.0.0-dev", modo="full")
               if a.onde == acoes.GRUPO_XML]
        self.assertEqual(xml[0], "act_comparar_xmls")
        self.assertEqual(set(xml), {
            "act_comparar_xmls", "act_gerar_xml", "act_organizar_xmls"})

    def test_abas_com_contagem_por_leiaute(self):
        j = self._janela(icms_basico(), nfe_xml(itens=[{}, {"vICMS": "2.00"},
                                                      {}]))
        dlg = self._abrir(j)
        textos = [dlg.abas.tabText(i) for i in range(dlg.abas.count())]
        self.assertEqual(textos[:2], ["Notas 0", "Itens 1"])
        self.assertEqual(dlg.secoes, [
            "Notas", "Itens", "Resumo de ICMS (C190)", "Resumo da NFC-e",
            "Datas", "Redução de base", "Regime da empresa"])
        # abre na primeira seção com diferença
        self.assertEqual(dlg.abas.currentIndex(), 1)
        self._fechar(j)

        j = self._janela(contrib_basico(), nfe_xml())
        dlg = self._abrir(j)
        self.assertNotIn("Resumo de ICMS (C190)", dlg.secoes)
        self.assertNotIn("Redução de base", dlg.secoes)
        self._fechar(j)

    def test_corrigir_seguras_atualiza_e_oferece_proximo(self):
        j = self._janela(icms_basico(), nfe_xml(itens=[{}, {"vICMS": "2.00"},
                                                      {}]))
        dlg = self._abrir(j)
        avisos = []
        from sped_tables.interface.dialogos import comparacao_xml as tela
        with mock.patch.object(
                QMessageBox, "question",
                staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)), \
                mock.patch.object(tela, "informar",
                                  lambda *a, **k: avisos.append(k)):
            dlg.b_seguras.click()
        self.assertEqual(dlg.abas.tabText(1), "Itens 0")
        self.assertTrue(j.alterado)
        rotulos = [r for r, _f in avisos[-1]["proximos"]]
        self.assertIn(acoes.por_atributo("act_recalc_c190_massa").rotulo,
                      rotulos)
        self._fechar(j)

    def test_corrigir_selecionadas(self):
        j = self._janela(icms_basico(), nfe_xml(itens=[{}, {"vICMS": "2.00"},
                                                      {}]))
        dlg = self._abrir(j)
        self.assertFalse(dlg.b_selecionadas.isEnabled())
        dlg.tabela.selectRow(0)
        self.assertTrue(dlg.b_selecionadas.isEnabled())
        from sped_tables.interface.dialogos import comparacao_xml as tela
        with mock.patch.object(tela, "informar", lambda *a, **k: None):
            dlg.b_selecionadas.click()
        i = j.doc._ix("C170", "VL_ICMS")
        self.assertEqual([r.valor(i) for r in j.doc.registros
                          if r.reg == "C170"], ["1,80", "2,00", "1,80"])
        self._fechar(j)

    def test_arquivo_trocado_nao_grava_no_antigo(self):
        """Com a comparação aberta, outro arquivo foi aberto: corrigir não
        mexe no arquivo antigo nem marca o novo como alterado."""
        j = self._janela(icms_basico(), nfe_xml(itens=[{}, {"vICMS": "2.00"},
                                                      {}]))
        dlg = self._abrir(j)
        antigo = j.doc
        os.makedirs(os.path.join(self.p, "outro"))
        self.assertTrue(j.abrir_caminho(icms_basico().gravar(
            os.path.join(self.p, "outro"))))
        _esperar()
        dlg.tabela.selectRow(0)
        from sped_tables.interface.dialogos import comparacao_xml as tela
        with mock.patch.object(tela, "informar", lambda *a, **k: None), \
                mock.patch.object(QMessageBox, "question", staticmethod(
                    lambda *a, **k: QMessageBox.StandardButton.Yes)):
            dlg.corrigir_selecionadas()
            dlg.corrigir_seguras()
        i = antigo._ix("C170", "VL_ICMS")
        self.assertEqual([r.valor(i) for r in antigo.registros
                          if r.reg == "C170"], ["1,80", "1,80", "1,80"])
        self.assertFalse(j.alterado)
        self._fechar(j)

    def test_xmls_lidos_uma_vez_e_trocar_rele(self):
        j = self._janela(icms_basico(), nfe_xml())
        self._abrir(j)
        perguntas = []
        with mock.patch.object(
                QFileDialog, "getExistingDirectory",
                staticmethod(lambda *a, **k: perguntas.append(1) or "")):
            j.comparar_com_xmls()
            self.assertEqual(perguntas, [])
            j._janelas["DialogoComparacaoXml"].trocar_xmls()
            self.assertEqual(perguntas, [1])
        self._fechar(j)

    def test_lote_vazio_avisa(self):
        j = self._janela(icms_basico())            # pasta sem XML
        from sped_tables.interface.controladores import gerais
        avisos = []
        with mock.patch.object(gerais, "informar",
                               lambda *a, **k: avisos.append(a)):
            dlg = self._abrir(j)
        self.assertIsNone(dlg)
        self.assertTrue(avisos)
        self._fechar(j)

    def test_release_sem_refazer(self):
        with mock.patch("sped_tables.version.e_release",
                        lambda *a, **k: True):
            j = self._janela(icms_basico(), nfe_xml())
            dlg = self._abrir(j)
            self.assertIsNone(dlg.b_refazer)
            self.assertIsNone(dlg.b_nfce)
            self._fechar(j)

    def test_refazer_o_resumo_da_nfce(self):
        from tests.test_comparacao_xml import _xml_nfce_pis
        from tests.test_conferencia import _contrib_nfce
        j = self._janela(_contrib_nfce(), _xml_nfce_pis())
        dlg = self._abrir(j)
        self.assertEqual(dlg.secoes[dlg.abas.currentIndex()],
                         "Resumo da NFC-e")
        self.assertFalse(dlg.b_nfce.isEnabled())
        dlg.tabela.selectRow(0)
        self.assertTrue(dlg.b_nfce.isEnabled())
        from sped_tables.interface.dialogos import comparacao_xml as tela
        with mock.patch.object(QMessageBox, "question", staticmethod(
                lambda *a, **k: QMessageBox.StandardButton.Yes)), \
                mock.patch.object(tela, "informar", lambda *a, **k: None):
            dlg.b_nfce.click()
        self.assertTrue(j.alterado)
        self.assertEqual(j.doc.documentos_65_com_c170(), [])
        i = j.doc._ix("C175", "VL_PIS")
        self.assertEqual([r.valor(i) for r in j.doc.registros
                          if r.reg == "C175"], ["0,51"])
        self.assertEqual(dlg.comparacao.da_secao("nfce"), [])
        self._fechar(j)

    def test_refazer_a_nota_selecionada(self):
        j = self._janela(icms_basico(), nfe_xml(itens=[{}, {"vProd": "12.00"},
                                                      {}]))
        dlg = self._abrir(j)
        dlg.tabela.selectRow(0)
        dlg.b_refazer.click()
        self.assertFalse(j.alterado)            # a prévia vem antes
        j._janelas["DialogoRegenerarEntradas"].accept()
        i = j.doc._ix("C170", "VL_ITEM")
        self.assertEqual([r.valor(i) for r in j.doc.registros
                          if r.reg == "C170"], ["10,00", "12,00", "10,00"])
        self._fechar(j)

    def test_diagnostico_e_assistente_abrem_a_comparacao(self):
        nome = "Comparar o arquivo com os XMLs"
        self.assertEqual(diagnostico.MODULOS["data_es"][0], nome)
        j = self._janela(icms_basico(), nfe_xml())
        self.assertIn(nome, j._acoes_dos_modulos())
        from sped_tables.dominio import assistente as ass
        with mock.patch.object(QFileDialog, "getExistingDirectory",
                               staticmethod(lambda *a, **k: self.pasta_xml)):
            j._metodos_do_assistente()[ass.XMLS]()
        self.assertIn("DialogoComparacaoXml", j._janelas)
        self._fechar(j)


if __name__ == "__main__":
    unittest.main()
