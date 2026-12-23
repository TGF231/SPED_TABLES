# -*- coding: utf-8 -*-
"""A tela das ferramentas: os banners do Assistente e dos registros no alto
e os cartões por grupo embaixo (spec 2026-12-14, Parte B)."""

import os
import re
import unittest
from unittest import mock

from tests.fabrica import PastaTemporaria, icms_basico
from tests import test_interface as ti
from tests.test_interface import TEM_QT, _app, _esperar


@unittest.skipUnless(TEM_QT, "PyQt6 não instalado")
class TestBannerAssistente(unittest.TestCase):
    def setUp(self):
        _app()
        from sped_tables.interface.telas.ferramentas import BannerAssistente
        self.b = BannerAssistente()

    def test_conta_so_erros_e_diz_a_etapa(self):
        self.b.atualizar(3, 2, 6)
        self.assertIn("3 problemas", self.b.lbl_texto.text())
        self.assertIn("etapa 2 de 6", self.b.lbl_texto.text())

    def test_sem_problema(self):
        self.b.atualizar(0, 6, 6)
        self.assertIn("Nenhum problema que o PVA recuse",
                      self.b.lbl_texto.text())

    def test_um_problema_no_singular(self):
        self.b.atualizar(1, 3, 6)
        self.assertIn("1 problema ", self.b.lbl_texto.text() + " ")

    def test_banner_estreito_cresce_sem_cortar(self):
        """Em janela estreita o texto quebra e o banner fica mais alto que
        o mínimo, em vez de cortar."""
        b = self.b
        b.lbl_texto.setText("texto comprido " * 12)
        b.ensurePolished()
        self.assertTrue(b.hasHeightForWidth())
        self.assertGreater(b.heightForWidth(200), b.ALTURA_BANNER)
        self.assertEqual(b.minimumHeight(), b.ALTURA_BANNER)

    def test_banner_sem_acento(self):
        from sped_tables.interface import tema
        self.assertEqual(self.b.property("role"), "cartaoBanner")
        for regra in re.findall(r'QFrame\[role="cartaoBanner"\][^{:]*\{[^}]*\}',
                                tema.folha_estilo()):
            self.assertNotIn("accent", regra)


@unittest.skipUnless(TEM_QT, "PyQt6 não instalado")
class TestTelaFerramentas(unittest.TestCase):
    setUpClass = classmethod(ti.TestJanela.setUpClass.__func__)
    tearDownClass = classmethod(ti.TestJanela.tearDownClass.__func__)
    setUp = ti.TestJanela.setUp
    tearDown = ti.TestJanela.tearDown
    _falhas = ti.TestJanela._falhas

    def _quick(self, p):
        with mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p,
                                          "SPED_TABLES_MODO": "quick"}):
            j = self.ed.JanelaPrincipal()
            self.assertTrue(j.abrir_caminho(icms_basico().gravar(p)))
            _esperar()
        return j

    def test_banners_no_alto_e_cartoes_por_grupo(self):
        from sped_tables.interface import acoes
        from sped_tables.interface.telas.ferramentas import TelaFerramentas
        with PastaTemporaria() as p:
            j = self._quick(p)
            t = j.tela_inicial
            self.assertIsInstance(t, TelaFerramentas)
            # o Quick não tem assistente (`Modo.tem_assistente`)
            self.assertFalse(t.banner_assistente.isVisibleTo(t))
            self.assertTrue(t.banner_registros.isVisibleTo(t))
            esperados = {a.atributo for a in acoes.visiveis(modo="quick")
                         if a.onde in dict(acoes.GRUPOS)
                         and acoes.aparece(a, j.doc.layout)
                         and acoes.habilitada(a, j.doc.layout)}
            self.assertEqual(set(t.botoes), esperados)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_banner_registros_mostra_a_planilha_e_volta(self):
        with PastaTemporaria() as p:
            j = self._quick(p)
            j.tela_inicial.banner_registros.click()
            self.assertIs(j.pilha.currentWidget(), j.tabs_topo)
            j.act_ferramentas.trigger()
            self.assertIs(j.pilha.currentWidget(), j.tela_inicial)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    # ------------------------------------------- a tela única nos três modos
    _janela_no_modo = ti.TestJanela._janela_no_modo

    def _com_arquivo(self, modo, p, montador=None):
        from tests.fabrica import contrib_basico
        j = self._janela_no_modo(modo, p)
        with mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}):
            self.assertTrue(j.abrir_caminho(
                (montador or contrib_basico)().gravar(p)))
            _esperar(400)
        return j

    def test_tres_modos_abrem_na_tela_de_ferramentas(self):
        from sped_tables.interface.comum import anfitriao_de
        for modo in ("quick", "companion", "full"):
            with self.subTest(modo=modo), PastaTemporaria() as p:
                j = self._com_arquivo(modo, p)
                t = j.tela_ferramentas
                self.assertIs(j.pilha.currentWidget(), t)
                self.assertIs(anfitriao_de(t), t)
                if modo == "companion":
                    # empresa sem cadastro: o cadastro rápido abre já
                    # dentro da tela, por cima dos cartões
                    self.assertEqual(
                        [type(t.area_painel.widget(i)).__name__
                         for i in range(t.area_painel.count())],
                        ["DialogoCadastroRapido"])
                    t.fechar_paineis()
                if modo != "quick":
                    self.assertTrue(t.banner_assistente.isVisibleTo(t))
                    self.assertRegex(t.banner_assistente.lbl_texto.text(),
                                     r"problema|Nenhum")
                j.sessao.alterado = False
                j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_sem_arquivo_cada_modo_mantem_sua_tela(self):
        for modo in ("quick", "companion", "full"):
            with self.subTest(modo=modo), PastaTemporaria() as p:
                j = self._com_arquivo(modo, p)
                j.fechar_arquivo()
                self.assertIs(j.pilha.currentWidget(), j.tela_inicial)
                if modo != "quick":
                    self.assertIsNot(j.tela_inicial, j.tela_ferramentas)
                j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_configuracao_sem_arquivo_abre_dentro_e_volta(self):
        """Sem arquivo, as configurações também abrem dentro da janela; ao
        fechar, a tela de antes volta."""
        for modo in ("quick", "companion", "full"):
            with self.subTest(modo=modo), PastaTemporaria() as p:
                j = self._janela_no_modo(modo, p)
                t = j.tela_ferramentas
                antes = j.pilha.currentWidget()
                with mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}):
                    j.mostrar_base_referencia()
                dlg = j._janelas["DialogoBaseReferencia"]
                self.assertFalse(dlg.isWindow())
                self.assertIs(j.pilha.currentWidget(), t)
                self.assertIs(t.paginas.currentWidget(), t.pag_ferramenta)
                self.assertEqual(t.b_voltar.text(), "← Voltar")
                t.b_voltar.click()
                self.assertEqual(t.area_painel.count(), 0)
                self.assertIs(j.pilha.currentWidget(), antes)
                j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_abrir_arquivo_com_configuracao_aberta(self):
        """A configuração aberta sem arquivo sai quando um arquivo abre; a
        ferramenta seguinte volta para as ferramentas, não para a tela
        guardada antes."""
        with PastaTemporaria() as p:
            j = self._janela_no_modo("full", p)
            t = j.tela_ferramentas
            with mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}):
                j.mostrar_base_referencia()
                self.assertTrue(j.abrir_caminho(icms_basico().gravar(p)))
                _esperar(400)
            self.assertEqual(t.area_painel.count(), 0)
            self.assertIsNone(getattr(t, "_voltar_para", None))
            self.assertIs(j.pilha.currentWidget(), t)
            j.act_versoes.trigger()
            self.assertEqual(t.b_voltar.text(), "← Ferramentas")
            t.b_voltar.click()
            self.assertIs(j.pilha.currentWidget(), t)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_dialogo_fora_da_arvore_usa_o_anfitriao_da_janela(self):
        """Um diálogo montado sem pai e passado adiante não vira janela
        solta: usa a tela das ferramentas da janela principal."""
        from PyQt6.QtWidgets import QDialog
        from sped_tables.interface.comum import abrir_janela, anfitriao_de
        with PastaTemporaria() as p:
            j = self._janela_no_modo("full", p)
            j.show()
            solto = QDialog()
            self.assertIs(anfitriao_de(solto), j.tela_ferramentas)
            dlg = QDialog()
            abrir_janela(solto, dlg)
            self.assertFalse(dlg.isWindow())
            dlg.reject()
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_ferramenta_abre_dentro_no_companion(self):
        with PastaTemporaria() as p:
            j = self._com_arquivo("companion", p)
            t = j.tela_ferramentas
            t.fechar_paineis()           # o cadastro rápido da empresa
            j.act_alterar_pis_cofins.trigger()
            self.assertEqual(t.area_painel.count(), 1)
            self.assertIs(t.paginas.currentWidget(), t.pag_ferramenta)
            t.b_voltar.click()
            self.assertEqual(t.area_painel.count(), 0)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_ferramenta_embutida_marca_o_arquivo_como_alterado(self):
        """Embutida, a ferramenta é filha do painel, não da janela: quem
        procurava a janela em `parent()` gravava sem marcar a alteração, e
        fechar o arquivo perdia tudo sem perguntar."""
        from PyQt6.QtWidgets import QDialog, QVBoxLayout
        from sped_tables.interface.comum import (abrir_janela,
                                                 arquivo_alterado, janela_de)
        for modo in ("quick", "companion", "full"):
            with self.subTest(modo=modo), PastaTemporaria() as p:
                j = self._com_arquivo(modo, p, icms_basico)
                t = j.tela_ferramentas
                t.fechar_paineis()
                dlg = QDialog(j)
                QVBoxLayout(dlg)
                abrir_janela(j, dlg)
                _esperar()
                self.assertIsNot(dlg.parent(), j)
                self.assertIs(janela_de(dlg), j)
                self.assertFalse(j.alterado)
                arquivo_alterado(dlg)
                _esperar()
                self.assertTrue(j.alterado)
                # refazer as abas não tira a pessoa da ferramenta
                self.assertEqual(t.area_painel.count(), 1)
                self.assertIs(t.paginas.currentWidget(), t.pag_ferramenta)
                j.sessao.alterado = False
                j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_nenhum_dialogo_procura_a_janela_no_parent(self):
        import glob
        from sped_tables.interface import dialogos
        pasta = os.path.dirname(dialogos.__file__)
        achados = []
        for cam in glob.glob(os.path.join(pasta, "*.py")):
            with open(cam, encoding="utf-8") as fh:
                achados += ["%s:%d" % (os.path.basename(cam), n)
                            for n, linha in enumerate(fh, 1)
                            if "self.parent()" in linha]
        self.assertEqual(achados, [], "use comum.janela_de(self)")

    def test_assistente_aparece_pelo_banner_e_pela_acao(self):
        from sped_tables.interface.telas.assistente import PainelAssistente
        with PastaTemporaria() as p:
            j = self._com_arquivo("companion", p)
            for acionar in (j.tela_ferramentas.banner_assistente.click,
                            j.act_assistente.trigger):
                j.mostrar_ferramentas()
                acionar()
                self.assertIs(j.pilha.currentWidget(), j.tabs_topo)
                self.assertIsInstance(j.tabs_bloco.currentWidget(),
                                      PainelAssistente)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_barra_sem_assistente_e_diagnostico(self):
        from sped_tables.interface import acoes
        porid = {a.atributo: a for a in acoes.ACOES}
        self.assertNotEqual(porid["act_assistente"].onde, acoes.BARRA)
        self.assertNotEqual(porid["act_diagnostico"].onde, acoes.BARRA)
        # a volta da planilha às ferramentas vale nos três modos
        self.assertEqual(set(porid["act_ferramentas"].modos),
                         {"quick", "companion", "full"})


if __name__ == "__main__":
    unittest.main()
