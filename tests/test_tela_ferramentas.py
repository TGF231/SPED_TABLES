# -*- coding: utf-8 -*-
"""A tela das ferramentas: a faixa da validação no alto
e os cartões por grupo embaixo (spec 2026-12-14, Parte B)."""

import os
import unittest
from unittest import mock

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QLineEdit

from sped_tables.infra import falhas
from tests.fabrica import PastaTemporaria, icms_basico
from tests import test_interface as ti
from tests.test_cartao_ferramenta import com_o_visual_do_programa
from tests.test_interface import TEM_QT, _esperar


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

    def test_faixa_no_alto_e_cartoes_por_grupo(self):
        from sped_tables.interface import acoes
        from sped_tables.interface.telas.ferramentas import TelaFerramentas
        with PastaTemporaria() as p:
            j = self._quick(p)
            t = j.tela_inicial
            self.assertIsInstance(t, TelaFerramentas)
            # o Quick não tem assistente (`Modo.tem_assistente`)
            self.assertFalse(t.faixa.cartao_assistente.isVisibleTo(t))
            self.assertTrue(t.faixa.cartao_diagnostico.isVisibleTo(t))
            esperados = {a.atributo for _c, _t, lista
                         in acoes.grupos_da_tela(j.doc.layout, "quick")
                         for a in lista}
            self.assertEqual(set(t.botoes), esperados)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_voltar_igual_em_toda_tela(self):
        with PastaTemporaria() as p:
            j = self._com_arquivo("companion", p)
            t = j.tela_ferramentas
            t.fechar_paineis()           # o cadastro rápido da empresa
            t.botoes["act_registros"].clicado.emit()
            self.assertIs(j.pilha.currentWidget(), j.pag_registros)
            cab = j.cabecalho_registros
            j.tabs_bloco.setCurrentIndex(1)
            self.assertEqual(cab.b_voltar.text(), "← Voltar às ferramentas")
            self.assertEqual(cab.lbl_titulo.text(), "Registros do arquivo")
            cab.b_voltar.click()
            self.assertIs(j.pilha.currentWidget(), t)
            j.act_assistente.trigger()
            self.assertEqual(cab.lbl_titulo.text(), "Assistente de correção")
            # o título segue a aba: Modo Relatório não é o assistente
            j.tabs_topo.setCurrentIndex(1)
            self.assertEqual(cab.lbl_titulo.text(), "Registros do arquivo")
            j.tabs_topo.setCurrentIndex(0)
            self.assertEqual(cab.lbl_titulo.text(), "Assistente de correção")
            # trocar o tema remonta as abas com os sinais bloqueados
            j.alternar_tema()
            self.assertEqual(cab.lbl_titulo.text(), "Assistente de correção")
            j.alternar_tema()
            j._montar_abas()
            self.assertEqual(cab.lbl_titulo.text(), "Assistente de correção")
            j.act_empresa.trigger()
            self.assertEqual(t.b_voltar.text(), "← Voltar às ferramentas")
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_registros_nao_abre_no_assistente(self):
        # o assistente é a primeira aba, e o cartão dos registros parava nele
        from sped_tables.interface.telas.assistente import PainelAssistente
        with PastaTemporaria() as p:
            j = self._com_arquivo("companion", p)
            t = j.tela_ferramentas
            t.fechar_paineis()
            abas, voltar = j.tabs_bloco, j.cabecalho_registros.b_voltar
            for _ in range(2):
                t.botoes["act_registros"].clicado.emit()
                self.assertNotIsInstance(abas.currentWidget(),
                                         PainelAssistente)
                self.assertEqual(j.cabecalho_registros.lbl_titulo.text(),
                                 "Registros do arquivo")
                voltar.click()
                j.act_assistente.trigger()      # e depois de passar por ele
                self.assertIsInstance(abas.currentWidget(), PainelAssistente)
                voltar.click()
            # a aba que a pessoa deixou aberta continua
            j.ver_registros()
            ultima = abas.count() - 1
            abas.setCurrentIndex(ultima)
            voltar.click()
            t.botoes["act_registros"].clicado.emit()
            self.assertEqual(abas.currentIndex(), ultima)
            # a pessoa arrastou a aba do assistente para o fim
            voltar.click()
            abas.tabBar().moveTab(0, ultima)
            j.act_assistente.trigger()
            voltar.click()
            t.botoes["act_registros"].clicado.emit()
            self.assertNotIsInstance(abas.currentWidget(), PainelAssistente)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_mesma_posicao(self):
        from PyQt6.QtCore import QPoint
        com_o_visual_do_programa(self)
        with PastaTemporaria() as p:
            j = self._com_arquivo("companion", p)
            j.resize(1200, 760)
            j.show()
            t = j.tela_ferramentas
            t.fechar_paineis()

            def onde(botao):
                _esperar()
                self.assertTrue(botao.isVisible())
                return botao.mapTo(j, QPoint(0, 0)), botao.size()

            t.botoes["act_registros"].clicado.emit()
            planilha = onde(j.cabecalho_registros.b_voltar)
            j.act_assistente.trigger()
            self.assertEqual(onde(j.cabecalho_registros.b_voltar), planilha)
            j.act_empresa.trigger()
            self.assertEqual(onde(t.b_voltar), planilha)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_voltar_da_planilha_guarda_a_edicao(self):
        from sped_tables.interface.grade import MasterDetailWidget
        with PastaTemporaria() as p:
            j = self._quick(p)

            def grade():
                j.ver_registros()
                alvo = next(b for b in j._blocos if b.bloco == "0")
                j.tabs_bloco.setCurrentWidget(alvo)
                alvo.construir()
                _esperar()
                return next(g for g in alvo.findChildren(MasterDetailWidget)
                            if g.tipo == "0150")

            g = grade()
            reg = g._registro_da_linha(0)
            col = next(c for c in range(g.tabela.columnCount())
                       if g.tabela.item(0, c).text() == reg.campos[2])
            j.show()
            j.activateWindow()
            _esperar()
            g.tabela.editItem(g.tabela.item(0, col))
            editor = g.tabela.findChild(QLineEdit)
            editor.selectAll()
            QTest.keyClicks(editor, "NOME EDITADO")
            # sem Enter: é o clique no botão que fecha o editor
            QTest.mouseClick(j.cabecalho_registros.b_voltar,
                             Qt.MouseButton.LeftButton)
            self.assertIs(j.pilha.currentWidget(), j.tela_ferramentas)
            self.assertTrue(j.alterado)
            self.assertEqual(grade().tabela.item(0, col).text(),
                             "NOME EDITADO")
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_empresas_diz_para_onde_volta(self):
        from PyQt6.QtWidgets import QPushButton
        with PastaTemporaria() as p:
            j = self._janela_no_modo("full", p)

            def texto():
                return [b.text()
                        for b in j.painel_empresas.findChildren(QPushButton)
                        if b.text().startswith("← Voltar")]

            with mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}):
                j.act_empresas.trigger()
                self.assertEqual(texto(), ["← Voltar"])
                j.act_empresas.trigger()
                self.assertTrue(j.abrir_caminho(icms_basico().gravar(p)))
                _esperar(400)
                j.act_empresas.trigger()
            self.assertEqual(texto(), ["← Voltar às ferramentas"])
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_voltar_do_painel_empresas_vai_para_as_ferramentas(self):
        from PyQt6.QtWidgets import QPushButton
        with PastaTemporaria() as p:
            j = self._com_arquivo("full", p)
            with mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}):
                j.tela_ferramentas.fechar_paineis()
                j.ver_registros()                  # partindo da planilha
                j.act_empresas.trigger()
                next(b for b in j.painel_empresas.findChildren(QPushButton)
                     if b.text() == "← Voltar às ferramentas").click()
            self.assertIs(j.pilha.currentWidget(), j.tela_ferramentas)
            self.assertFalse(j.act_empresas.isChecked())
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_voltar_devolve_o_foco_a_origem(self):
        from PyQt6.QtWidgets import QPushButton
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p}):
            j = self._com_arquivo("full", p)
            j.show()
            j.activateWindow()
            t = j.tela_ferramentas
            t.fechar_paineis()
            _esperar()

            def esc():
                QTest.keyClick(j.focusWidget(), Qt.Key.Key_Escape)

            def botao_dela():
                dlg = t.area_painel.currentWidget()
                next(b for b in dlg.findChildren(QPushButton)
                     if b.text().replace("&", "")
                     in ("Fechar", "Cancelar", "Cancel")).click()

            def aplicar():
                t.area_painel.currentWidget().accept()

            origens = {
                "cartão": (lambda: t.botoes["act_empresa"].click(),
                           lambda: t.botoes["act_empresa"]),
                "faixa": (lambda: t.faixa.b_diagnostico.click(),
                          lambda: t.faixa.b_diagnostico),
            }
            saidas = {"Esc": esc, "botão da ferramenta": botao_dela,
                      "Voltar": lambda: t.b_voltar.click(),
                      "Aplicar": aplicar}
            for origem, (abrir, alvo) in origens.items():
                for saida, sair in saidas.items():
                    with self.subTest(origem=origem, saida=saida):
                        abrir()
                        _esperar(60)
                        self.assertEqual(t.area_painel.count(), 1)
                        sair()
                        _esperar(400)
                        self.assertEqual(t.area_painel.count(), 0)
                        self.assertIs(j.pilha.currentWidget(), t)
                        self.assertIs(j.focusWidget(), alvo())
            # a planilha e o assistente
            for origem, abrir, alvo in (
                    ("planilha",
                     lambda: t.botoes["act_registros"].click(),
                     lambda: t.botoes["act_registros"]),
                    ("assistente", lambda: t.faixa.b_continuar.click(),
                     lambda: t.faixa.b_continuar)):
                with self.subTest(origem=origem):
                    abrir()
                    _esperar(60)
                    j.cabecalho_registros.b_voltar.click()
                    _esperar(400)
                    self.assertIs(j.pilha.currentWidget(), t)
                    self.assertIs(j.focusWidget(), alvo())
            # aberta pela barra: o foco não cai em Configurações
            with self.subTest(origem="barra"):
                j.act_base_referencia.trigger()
                _esperar(60)
                t.b_voltar.click()
                _esperar(60)
                self.assertNotIn(j.focusWidget(), [
                    j.toolbar.widgetForAction(a) for a in j.toolbar.actions()])
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_cartoes_refeitos_guardam_o_foco(self):
        with PastaTemporaria() as p:
            j = self._com_arquivo("full", p)
            j.show()
            t = j.tela_ferramentas
            t.fechar_paineis()
            t.botoes["act_cod_cta"].setFocus()
            with mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}):
                t.recarregar()
            _esperar()
            self.assertIs(j.focusWidget(), t.botoes["act_cod_cta"])
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_avisos_seguidos_nao_cortam(self):
        com_o_visual_do_programa(self)
        from sped_tables.interface import tema
        with PastaTemporaria() as p:
            j = self._com_arquivo("quick", p)
            j.setStyleSheet(tema.folha_estilo())
            j.resize(1200, 760)
            j.show()
            t = j.tela_ferramentas
            texto = ("Foram alterados 1.234 itens de 56 notas, e os totais "
                     "das notas foram refeitos. Recalcule o bloco M para que "
                     "a apuração acompanhe as alterações feitas agora nos "
                     "itens de entrada e de saída do período.")
            alturas = []
            for _vez in range(3):
                t.resultado("Alteração aplicada", texto,
                            (("Recalcular PIS/COFINS", lambda: None),))
                _esperar(300)
                alturas.append(t.cx_resultado.height())
                rotulo = t.lbl_resultado
                self.assertGreaterEqual(
                    rotulo.height(), rotulo.heightForWidth(rotulo.width()))
            self.assertEqual(len(set(alturas)), 1, alturas)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_achados_nos_tamanhos_do_aceite(self):
        com_o_visual_do_programa(self)
        from sped_tables.interface import tema
        with PastaTemporaria() as p:
            j = self._com_arquivo("full", p, icms_basico)
            j.setStyleSheet(tema.folha_estilo())
            j.show()
            t = j.tela_ferramentas
            t.fechar_paineis()
            for larg, alt, completa in ((1536, 830, True), (1200, 760, True),
                                        (1024, 700, False), (1200, 760, True)):
                with self.subTest(larg=larg, alt=alt):
                    j.resize(larg, alt)
                    _esperar()
                    self.assertEqual(not t.faixa._compacta, completa,
                                     t.height())
                    self.assertEqual(
                        t.rolagem.verticalScrollBar().maximum(), 0)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_etapa_anterior_nao_se_confunde_com_voltar(self):
        with PastaTemporaria() as p:
            j = self._com_arquivo("full", p)
            self.assertEqual(j._painel_assistente().b_voltar.text(),
                             "◀ Etapa anterior")
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_nome_da_planilha_vem_da_tabela_de_acoes(self):
        import dataclasses
        from sped_tables.interface import acoes
        outra = dataclasses.replace(acoes.por_atributo("act_registros"),
                                    rotulo="Nome de teste…")
        original = acoes.por_atributo
        with PastaTemporaria() as p, mock.patch.object(
                acoes, "por_atributo",
                lambda a: outra if a == "act_registros" else original(a)):
            j = self._quick(p)
            j.ver_registros()
            self.assertEqual(j.cabecalho_registros.lbl_titulo.text(),
                             "Nome de teste")
            j.sessao.alterado = False
            j.close()

    def test_diagnostico_abre_com_o_nome_da_acao(self):
        with PastaTemporaria() as p:
            j = self._com_arquivo("full", p)
            with mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}):
                j.tela_ferramentas.faixa.b_diagnostico.click()
            self.assertEqual(j.tela_ferramentas.lbl_ferramenta.text(),
                             "Diagnóstico")
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_janela_volta_a_encolher_e_a_faixa_empilha(self):
        visual = com_o_visual_do_programa(self)
        ressalva = ("a base de referência não cobre a versão deste arquivo, "
                    "e o leiaute não foi conferido; importe uma base mais "
                    "nova antes de transmitir")
        with PastaTemporaria() as p:
            j = self._com_arquivo("full", p, icms_basico)
            j.setStyleSheet(visual.folha_estilo())
            j.show()
            _esperar()
            outras = max(j.pilha.widget(i).minimumSizeHint().width()
                         for i in range(j.pilha.count())
                         if j.pilha.widget(i) is not j.tela_ferramentas)
            self.assertLessEqual(j.minimumSizeHint().width(),
                                 max(730, outras + 2 * 8))
            faixa = j.tela_ferramentas.faixa
            diag, assist = faixa.cartao_diagnostico, faixa.cartao_assistente
            for com_ressalva in (False, True):
                if com_ressalva:
                    faixa.mostrar(3, 9, [(2, "erro", "C190: x")], ressalva)
                for larg in (1200, 768, 1200, 1024, 768):
                    with self.subTest(larg=larg, ressalva=com_ressalva):
                        j.resize(larg, 700)
                        _esperar()
                        self.assertEqual(j.width(), larg)
                        if larg == 768:
                            self.assertGreater(assist.y(),
                                               diag.geometry().bottom())
                            self.assertEqual(assist.width(), diag.width())
                        else:
                            self.assertEqual(assist.y(), diag.y())
                            self.assertGreater(assist.x(),
                                               diag.geometry().right())
                        for c in (diag, assist):
                            self.assertTrue(faixa.rect().contains(
                                c.geometry()), c.geometry())
                            self.assertGreaterEqual(
                                c.height(), c.minimumSizeHint().height())
                        for b in (faixa.b_diagnostico, faixa.b_continuar):
                            self.assertGreaterEqual(b.width(),
                                                    b.sizeHint().width())
                        frase = faixa.lbl_totais.partes()[0]
                        self.assertGreaterEqual(
                            frase.height(),
                            frase.heightForWidth(frase.width()))
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_sem_arquivo_continua_voltar(self):
        with PastaTemporaria() as p:
            j = self._janela_no_modo("full", p)
            with mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}):
                j.mostrar_base_referencia()
            self.assertEqual(j.tela_ferramentas.b_voltar.text(), "← Voltar")
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_cartao_registros_mostra_a_planilha_e_volta(self):
        with PastaTemporaria() as p:
            j = self._quick(p)
            j.tela_inicial.botoes["act_registros"].clicado.emit()
            self.assertIs(j.pilha.currentWidget(), j.pag_registros)
            j.cabecalho_registros.b_voltar.click()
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
                    self.assertTrue(t.faixa.cartao_assistente.isVisibleTo(t))
                    self.assertRegex(t.faixa.lbl_etapa.text(),
                                     r"^Etapa \d de 6: ")
                j.sessao.alterado = False
                j.close()
        self.assertEqual(self.erros, [], self._falhas())

    # ------------------------------------------------------------ as caixas
    TAMANHOS_DO_ACEITE = ((1536, 830), (1200, 760), (1024, 700))

    def _sem_cortar(self, t):
        for c in t.botoes.values():
            nome = c.lbl_nome
            onde = (nome.text(), c.size(), nome.size())
            self.assertGreaterEqual(
                nome.height(), nome.heightForWidth(nome.width()), onde)
            self.assertGreaterEqual(
                nome.width(), nome.minimumSizeHint().width(), onde)
            self.assertTrue(c.parentWidget().rect().contains(c.geometry()),
                            onde)

    def test_tudo_cabe_sem_rolar(self):
        tema = com_o_visual_do_programa(self)
        for modo in ("quick", "companion", "full"):
            for montador in (icms_basico, None):
                with PastaTemporaria() as p:
                    j = self._com_arquivo(modo, p, montador)
                    t = j.tela_ferramentas
                    t.fechar_paineis()
                    t.limpar_resultado()
                    j.show()
                    for densidade in tema.DENSIDADES:
                        tema.definir_densidade(densidade)
                        j.setStyleSheet(tema.folha_estilo())
                        for larg, alt in self.TAMANHOS_DO_ACEITE:
                            with self.subTest(modo=modo, leiaute=j.doc.layout,
                                              densidade=densidade,
                                              janela=(larg, alt)):
                                j.resize(larg, alt)
                                _esperar(30)
                                self.assertEqual((j.width(), j.height()),
                                                 (larg, alt))
                                self.assertTrue(t.caixas.arranjo.cabe)
                                self.assertEqual(
                                    t.rolagem.verticalScrollBar().maximum(),
                                    0)
                                self._sem_cortar(t)
                    j.sessao.alterado = False
                    j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_rolagem_nao_depende_de_onde_a_janela_veio(self):
        tema = com_o_visual_do_programa(self)
        tema.definir_densidade("normal")
        with PastaTemporaria() as p:
            j = self._com_arquivo("full", p, icms_basico)
            j.setStyleSheet(tema.folha_estilo())
            t = j.tela_ferramentas
            t.fechar_paineis()
            j.show()

            def em(larg, alt):
                j.resize(larg, alt)
                _esperar(60)
                return t.caixas.arranjo

            barra = t.rolagem.verticalScrollBar()
            em(1600, 900)
            # cabe nesta por pouco: sem a largura da barra já não caberia
            aperto = (982, 740)
            de_cima = em(*aperto)
            self.assertTrue(de_cima.cabe)
            self.assertEqual(barra.maximum(), 0)
            em(800, 500)
            self.assertGreater(barra.maximum(), 0)
            self._sem_cortar(t)
            self.assertEqual(em(*aperto), de_cima)
            self.assertEqual(barra.maximum(), 0)
            for larg, alt in reversed(self.TAMANHOS_DO_ACEITE):
                with self.subTest(janela=(larg, alt)):
                    self.assertTrue(em(larg, alt).cabe)
                    self.assertEqual(barra.maximum(), 0)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_janela_minuscula_rola_sem_cortar(self):
        tema = com_o_visual_do_programa(self)
        with PastaTemporaria() as p:
            j = self._com_arquivo("full", p, icms_basico)
            j.setStyleSheet(tema.folha_estilo())
            t = j.tela_ferramentas
            t.fechar_paineis()
            j.show()
            j.resize(800, 600)
            _esperar(50)
            self.assertGreater(t.rolagem.verticalScrollBar().maximum(), 0)
            self._sem_cortar(t)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_foco_e_tab_depois_de_redimensionar(self):
        from sped_tables.interface import acoes
        with PastaTemporaria() as p:
            j = self._com_arquivo("quick", p)
            t = j.tela_ferramentas
            j.resize(1536, 830)
            j.show()
            j.activateWindow()
            _esperar(50)
            c = t.botoes["act_recalc_m"]
            c.setFocus()
            antes = t.caixas.arranjo
            j.resize(1024, 700)
            _esperar(50)
            self.assertNotEqual(t.caixas.arranjo, antes)
            self.assertIs(t.botoes["act_recalc_m"], c)
            self.assertIs(j.focusWidget(), c)
            ordem = [t.botoes[a.atributo] for _c, _t, lista
                     in acoes.grupos_da_tela("CONTRIB", "quick")
                     for a in lista]
            percurso = [ordem[0]]
            w = ordem[0].nextInFocusChain()
            while w is not ordem[0]:
                if w in ordem:
                    percurso.append(w)
                w = w.nextInFocusChain()
            self.assertEqual(percurso, ordem)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_cartao_do_outro_imposto(self):
        tema = com_o_visual_do_programa(self)
        with PastaTemporaria() as p:
            j = self._com_arquivo("quick", p, icms_basico)
            j.setStyleSheet(tema.folha_estilo())
            t = j.tela_ferramentas
            j.resize(1536, 830)
            j.show()
            _esperar(50)
            c = t.botoes["act_recalc_m"]
            self.assertEqual(c.lbl_destino.text(), "↗ EFD Contribuições")
            with mock.patch.object(j, "abrir_no_outro_sped") as chamado:
                c.click()
            chamado.assert_called_once_with("act_recalc_m")
            self.assertTrue(
                t.botoes["act_recalc_icms"].lbl_destino.isHidden())
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_faixa_compacta_em_tela_baixa(self):
        with PastaTemporaria() as p:
            j = self._com_arquivo("quick", p)
            t = j.tela_ferramentas
            j.show()
            for altura, compacta in ((900, False), (650, True), (900, False)):
                j.resize(1200, altura)
                _esperar(50)
                self.assertEqual(t.faixa._compacta, compacta, t.height())
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    # ------------------------------------------------- a faixa da validação
    TOTAIS = r"erros? que o PVA recusa|Nenhum problema|Conferência parcial"

    def test_faixa_nos_tres_modos(self):
        from sped_tables.interface.telas.assistente import PainelAssistente
        for modo in ("quick", "companion", "full"):
            with self.subTest(modo=modo), PastaTemporaria() as p:
                j = self._com_arquivo(modo, p)
                t = j.tela_ferramentas
                if modo == "companion":
                    t.fechar_paineis()           # o cadastro rápido
                self.assertTrue(t.faixa.cartao_diagnostico.isVisibleTo(t))
                self.assertRegex(t.faixa.lbl_totais.text(), self.TOTAIS)
                self.assertEqual(t.faixa.cartao_assistente.isVisibleTo(t),
                                 modo != "quick")
                self.assertEqual(j._painel_assistente() is None,
                                 modo == "quick")
                if modo == "quick":
                    # conferiu ao abrir sem abrir nada sozinho
                    self.assertEqual(t.area_painel.count(), 0)
                    self.assertIs(j.pilha.currentWidget(), t)
                j.sessao.alterado = False
                j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_ver_diagnostico_abre_a_ferramenta(self):
        with PastaTemporaria() as p:
            j = self._com_arquivo("quick", p)
            t = j.tela_ferramentas
            with mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}):
                t.faixa.b_diagnostico.click()
            self.assertIn("DialogoDiagnostico", j._janelas)
            self.assertEqual(t.area_painel.count(), 1)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_quick_reconfere_depois_de_alterar(self):
        with PastaTemporaria() as p:
            j = self._com_arquivo("quick", p)
            faixa = j.tela_ferramentas.faixa
            with mock.patch("sped_tables.dominio.diagnostico.verificar",
                            return_value=([], {})) as conferir:
                j._marcar_alterado()
                j._marcar_alterado()
                _esperar(400)
            self.assertEqual(conferir.call_count, 1)
            self.assertEqual(faixa.lbl_totais.text(),
                             "Nenhum problema nas verificações automáticas")
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_fechar_com_conferencia_agendada(self):
        with PastaTemporaria() as p:
            j = self._com_arquivo("quick", p)
            faixa = j.tela_ferramentas.faixa
            with mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}):
                j._marcar_alterado()
                j.sessao.alterado = False
                j.fechar_arquivo()
                _esperar(400)            # o relógio dispara sem arquivo
                primeiro = icms_basico().gravar(p)
                self.assertTrue(j.abrir_caminho(primeiro))
                _esperar(400)
                do_primeiro = faixa.lbl_totais.text()
                # o outro arquivo tem um erro a mais (linha sem o | inicial)
                segundo = os.path.join(p, "segundo.txt")
                with open(primeiro, "rb") as de, open(segundo, "wb") as para:
                    para.write(de.read() + b"linha quebrada\r\n")
                j._marcar_alterado()
                j.sessao.alterado = False
                j.fechar_arquivo()
                self.assertTrue(j.abrir_caminho(segundo))
                _esperar(400)
            self.assertIs(j._estado_do_assistente()["doc"], j.doc)
            self.assertRegex(faixa.lbl_totais.text(), self.TOTAIS)
            self.assertNotEqual(faixa.lbl_totais.text(), do_primeiro)
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_uma_conferencia_monta_as_etapas_uma_vez(self):
        from sped_tables.dominio import assistente as ass
        with PastaTemporaria() as p:
            j = self._com_arquivo("full", p)
            with mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}), \
                    mock.patch.object(ass, "montar",
                                      wraps=ass.montar) as montar:
                j._reconferir()
            self.assertEqual(montar.call_count, 1)
            self.assertRegex(j.tela_ferramentas.faixa.lbl_etapa.text(),
                             r"^Etapa \d de 6: ")
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_diagnostico_que_levanta(self):
        for modo in ("quick", "full"):
            with self.subTest(modo=modo), PastaTemporaria() as p:
                with mock.patch("sped_tables.dominio.diagnostico.verificar",
                                side_effect=RuntimeError("quebrou")):
                    if modo == "quick":      # sem painel, a falha vai ao log
                        with self.assertLogs(falhas.log, "ERROR"):
                            j = self._com_arquivo(modo, p)
                    else:
                        j = self._com_arquivo(modo, p)
                faixa = j.tela_ferramentas.faixa
                self.assertEqual(faixa.lbl_totais.text(),
                                 "Não foi possível conferir o arquivo")
                self.assertEqual(faixa.b_diagnostico.text(),
                                 "Tentar de novo")
                with mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}):
                    faixa.b_diagnostico.click()
                self.assertRegex(faixa.lbl_totais.text(), self.TOTAIS)
                self.assertEqual(faixa.b_diagnostico.text(),
                                 "Ver diagnóstico")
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
            self.assertEqual(t.b_voltar.text(), "← Voltar às ferramentas")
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

    def test_assistente_aparece_pela_faixa_e_pela_acao(self):
        from sped_tables.interface.telas.assistente import PainelAssistente
        with PastaTemporaria() as p:
            j = self._com_arquivo("companion", p)
            for acionar in (j.tela_ferramentas.faixa.b_continuar.click,
                            j.act_assistente.trigger):
                j.mostrar_ferramentas()
                acionar()
                self.assertIs(j.pilha.currentWidget(), j.pag_registros)
                self.assertIsInstance(j.tabs_bloco.currentWidget(),
                                      PainelAssistente)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_barra_sem_assistente_e_diagnostico(self):
        from sped_tables.interface import acoes
        porid = {a.atributo: a for a in acoes.ACOES}
        self.assertEqual(porid["act_assistente"].onde, acoes.FAIXA)
        self.assertEqual(porid["act_diagnostico"].onde, acoes.FAIXA)
        # a volta da planilha às ferramentas é o botão do alto dela
        self.assertNotIn("act_ferramentas", porid)


@unittest.skipUnless(TEM_QT, "PyQt6 não instalado")
class TestVerificacaoAberta(unittest.TestCase):
    """O Diagnóstico e a Revisão abertos acompanham o arquivo."""

    def test_corrigir_o_cod_gen_atualiza_as_duas_telas(self):
        from unittest import mock
        from sped_tables.dominio import diagnostico
        from sped_tables.interface.controladores import icms
        from tests.fabrica import PastaTemporaria, icms_basico
        from tests.test_interface import _app, _esperar
        from sped_tables.interface import janela
        _app()
        with PastaTemporaria() as p:
            j = janela.JanelaPrincipal()
            try:
                self.assertTrue(j.abrir_caminho(icms_basico().gravar(p)))
                _esperar()
                doc = j.doc
                gen = doc._ix("0200", "COD_GEN")
                item = next(r for r in doc.registros if r.reg == "0200")
                doc.alterar_campo(item, gen, "99")
                j._marcar_alterado()
                j.diagnosticar()
                diag = j._janelas["DialogoDiagnostico"]
                j.revisar_erros()
                revisao = j._janelas["DialogoRevisao"]
                modulo = diagnostico.MODULOS["cod_gen"][0]
                regra = "COD_GEN incoerente com o NCM (0200)"
                self.assertIn(modulo, [g[0] for g in diag._grupos])
                self.assertTrue(revisao.por_regra[regra])

                class Sim(icms.Caixa):
                    def exec(self):
                        return 1

                    def clickedButton(self):
                        return self.defaultButton()

                    def setDefaultButton(self, b):
                        self._padrao = b

                    def defaultButton(self):
                        return self._padrao
                with mock.patch.object(icms, "Caixa", Sim):
                    j.preencher_cod_gen()
                _esperar(600)
                self.assertNotEqual(item.valor(gen), "99")
                self.assertNotIn(modulo, [g[0] for g in diag._grupos])
                self.assertFalse(revisao.por_regra[regra])
            finally:
                j.alterado = False
                j.close()


if __name__ == "__main__":
    unittest.main()
