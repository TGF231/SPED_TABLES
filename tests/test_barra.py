# -*- coding: utf-8 -*-
"""A barra de cima: ícones, ordem, larguras, atalhos e o menu das
Configurações (spec 2026-12-23, "Barra")."""

import os
import unittest
from unittest import mock

from tests.fabrica import PastaTemporaria, contrib_basico, icms_basico
from tests import test_interface as ti
from tests.test_cartao_ferramenta import com_o_visual_do_programa
from tests.test_interface import TEM_QT, _esperar

if TEM_QT:
    from PyQt6.QtCore import QSize, Qt
    from PyQt6.QtGui import QColor, QIcon, QKeySequence
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import (QFrame, QPushButton, QStyleOptionToolButton,
                                 QToolButton)

    from sped_tables.interface import acoes, icones, tema

ORDEM = ["Abrir", "Salvar", "Salvar como", "Abrir no PVA", "Empresas",
         "Ajuda", "Configurações", "Tema escuro", "Fechar arquivo"]
ICONES = ("abrir", "salvar", "salvar_como", "pva", "empresas", "ajuda",
          "config", "sol", "lua", "fechar", "diagnostico", "assistente")


def botoes(j):
    """Os botões visíveis da barra, da esquerda para a direita."""
    lista = []
    for a in j.toolbar.actions():
        w = j.toolbar.widgetForAction(a)
        if isinstance(w, QToolButton) and a.isVisible():
            lista.append(w)
    return lista


def rotulos(j):
    return [b.text() for b in botoes(j)]


def sem_texto(j):
    return [b.accessibleName() for b in botoes(j)
            if b.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly]


@unittest.skipUnless(TEM_QT, "PyQt6 não instalado")
class TestBarra(unittest.TestCase):
    setUpClass = classmethod(ti.TestJanela.setUpClass.__func__)
    tearDownClass = classmethod(ti.TestJanela.tearDownClass.__func__)
    setUp = ti.TestJanela.setUp
    tearDown = ti.TestJanela.tearDown
    _falhas = ti.TestJanela._falhas
    _janela_no_modo = ti.TestJanela._janela_no_modo

    def _com_arquivo(self, modo, p, montador=icms_basico):
        j = self._janela_no_modo(modo, p)
        with mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}):
            self.assertTrue(j.abrir_caminho(montador().gravar(p)))
            _esperar(400)
        return j

    def _fechar(self, j):
        j.sessao.alterado = False
        j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_ordem_da_barra(self):
        for modo, ordem in (("full", ORDEM),
                            ("quick", [r for r in ORDEM if r != "Empresas"])):
            with self.subTest(modo=modo), PastaTemporaria() as p:
                j = self._com_arquivo(modo, p)
                self.assertEqual(rotulos(j), ordem)
                self._fechar(j)

    def test_ordem_nao_depende_do_separador_de_fechar(self):
        import dataclasses
        sem = tuple(dataclasses.replace(a, separador=False)
                    if a.atributo == "act_fechar" else a for a in acoes.ACOES)
        with PastaTemporaria() as p, mock.patch.object(acoes, "ACOES", sem):
            j = self._com_arquivo("full", p)
            self.assertEqual(rotulos(j), ORDEM)
            self._fechar(j)

    def test_vao_entre_icone_e_texto_so_na_forma_com_texto(self):
        visual = com_o_visual_do_programa(self)
        with PastaTemporaria() as p:
            j = self._com_arquivo("full", p)
            j.setStyleSheet(visual.folha_estilo())
            j.show()
            for larg, com_texto in ((1536, True), (768, False), (1536, True)):
                j.resize(larg, 700)
                _esperar(50)
                for b in botoes(j):
                    with self.subTest(larg=larg, botao=b.accessibleName()):
                        # o que o Qt desenha: num QToolBar o lado do ícone
                        # é o da barra, não o do botão
                        o = QStyleOptionToolButton()
                        b.initStyleOption(o)
                        desenhado = b.icon().pixmap(
                            o.rect.size().boundedTo(o.iconSize)).size()
                        self.assertEqual(
                            desenhado, QSize(20 if com_texto else 16, 16))
            self._fechar(j)

    def test_todo_botao_tem_icone_nome_e_dica(self):
        with PastaTemporaria() as p:
            j = self._com_arquivo("full", p)
            for b in botoes(j):
                with self.subTest(botao=b.text()):
                    self.assertFalse(b.icon().isNull())
                    self.assertTrue(b.accessibleName())
                    self.assertIn(b.accessibleName(), b.toolTip())
            self._fechar(j)

    def test_icones_nos_dois_temas(self):
        for paleta in (tema.CLARO, tema.ESCURO):
            for nome in ICONES:
                with self.subTest(nome=nome, tema=paleta.nome):
                    icone = icones.icone(nome, paleta)
                    for modo, cor in ((QIcon.Mode.Normal, paleta.ink),
                                      (QIcon.Mode.Disabled, paleta.ink_3)):
                        for escala in (1, 1.5, 2):
                            img = icone.pixmap(QSize(16, 16), escala,
                                               modo).toImage()
                            # o traço é fino: vale o ponto mais cheio
                            forte = max(
                                (img.pixelColor(x, y)
                                 for x in range(img.width())
                                 for y in range(img.height())),
                                key=QColor.alpha)
                            self.assertEqual(img.width(), round(16 * escala))
                            self.assertGreater(forte.alpha(), 150)
                            for a, b in zip(forte.getRgb()[:3],
                                            QColor(cor).getRgb()[:3]):
                                self.assertAlmostEqual(a, b, delta=4)

    def test_toda_acao_tem_caminho(self):
        chamadas = []
        metodos = {a.metodo for a in acoes.ACOES if a.onde == acoes.FAIXA}
        with mock.patch.multiple(
                self.ed.JanelaPrincipal,
                **{m: (lambda _s, *_a, m=m, **_k: chamadas.append(m))
                   for m in metodos}):
            for modo in ("quick", "companion", "full"):
                with self.subTest(modo=modo), PastaTemporaria() as p:
                    cartoes = set()
                    for montador in (icms_basico, contrib_basico):
                        j = self._com_arquivo(modo, p, montador)
                        cartoes |= set(j.tela_ferramentas.botoes)
                        if montador is icms_basico:
                            self._fechar(j)
                    faixa = j.tela_ferramentas.faixa
                    chamadas.clear()
                    faixa.b_diagnostico.click()
                    if not faixa.cartao_assistente.isHidden():
                        faixa.b_continuar.click()
                    na_barra = set(j.toolbar.actions())
                    nas_configuracoes = set(j.menu_config.actions())
                    sem_caminho = [
                        a.atributo for a in acoes.visiveis(modo=modo)
                        if getattr(j, a.atributo) not in na_barra
                        and getattr(j, a.atributo) not in nas_configuracoes
                        and a.atributo not in cartoes
                        and a.metodo not in chamadas]
                    self.assertEqual(sem_caminho, [])
                    self._fechar(j)

    def test_configuracoes_nao_nasce_com_o_foco(self):
        with PastaTemporaria() as p:
            j = self._janela_no_modo("full", p)
            j.show()
            j.activateWindow()
            _esperar()
            self.assertIsNot(j.focusWidget(), j.b_config)
            # continua alcançável pelo Tab
            self.assertTrue(j.b_config.focusPolicy().value
                            & Qt.FocusPolicy.TabFocus.value)
            self._fechar(j)

    def test_tab_alcanca_todos_os_botoes(self):
        with PastaTemporaria() as p:
            j = self._com_arquivo("full", p)
            j.show()
            j.activateWindow()
            _esperar()
            self.assertNotIn(j.focusWidget(), botoes(j))
            for b in botoes(j):
                with self.subTest(b.accessibleName()):
                    self.assertTrue(b.focusPolicy().value
                                    & Qt.FocusPolicy.TabFocus.value)
                    # o clique não deixa o anel aceso
                    self.assertFalse(b.focusPolicy().value
                                     & Qt.FocusPolicy.ClickFocus.value)
            self._fechar(j)

    def test_menu_das_configuracoes(self):
        with PastaTemporaria() as p:
            j = self._com_arquivo("full", p)
            b = j.b_config
            self.assertIn(b, botoes(j))
            self.assertEqual(b.popupMode(),
                             QToolButton.ToolButtonPopupMode.InstantPopup)
            self.assertIs(b.menu(), j.menu_config)
            self.assertTrue(j.menu_config.toolTipsVisible())
            esperadas = [a for a in acoes.visiveis(modo="full")
                         if a.onde == acoes.MENU_CONFIG]
            self.assertEqual(j.menu_config.actions(),
                             [getattr(j, a.atributo) for a in esperadas])
            for a in esperadas:
                with self.subTest(a.atributo):
                    self.assertTrue(a.descricao.endswith("."))
                    self.assertEqual(getattr(j, a.atributo).toolTip(),
                                     acoes.dica(a))
            self._fechar(j)

    def test_atalhos_continuam_valendo(self):
        metodos = ("abrir", "salvar", "salvar_como")
        chamadas = []
        with PastaTemporaria() as p, mock.patch.multiple(
                self.ed.JanelaPrincipal,
                **{m: (lambda _s, m=m: chamadas.append(m))
                   for m in metodos}):
            j = self._com_arquivo("full", p)
            j.show()
            j.activateWindow()
            _esperar()
            esperados = []
            for a in acoes.ACOES:
                if not a.atalho:
                    continue
                teclas = QKeySequence(
                    getattr(QKeySequence.StandardKey, a.atalho))
                if teclas.isEmpty():
                    continue        # a plataforma não tem o atalho
                self.assertIn(getattr(j, a.atributo), j.toolbar.actions())
                QTest.keySequence(j, teclas)
                esperados.append(a.metodo)
            self.assertIn("abrir", esperados)
            self.assertIn("salvar", esperados)
            self.assertEqual(chamadas, esperados)
            self._fechar(j)

    def test_barra_estreita_nao_corta(self):
        visual = com_o_visual_do_programa(self)
        with PastaTemporaria() as p:
            j = self._com_arquivo("full", p)
            j.setStyleSheet(visual.folha_estilo())
            j.show()
            formas = {}
            for larg in (1536, 1200, 1024, 730, 1024, 1536):
                with self.subTest(larg=larg):
                    j.resize(larg, 700)
                    _esperar(50)
                    self.assertEqual(j.width(), larg)
                    ext = j.toolbar.findChild(QToolButton,
                                              "qt_toolbar_ext_button")
                    self.assertFalse(ext is not None and ext.isVisible())
                    self.assertEqual(len(botoes(j)), len(ORDEM))
                    for b in botoes(j):
                        self.assertTrue(b.isVisible(), b.accessibleName())
                        self.assertGreaterEqual(b.width(),
                                                b.sizeHint().width())
                        self.assertLess(
                            b.mapTo(j, b.rect().topRight()).x(), j.width())
                    # a forma depende só da largura, não do caminho até ela
                    self.assertEqual(formas.setdefault(larg, sem_texto(j)),
                                     sem_texto(j))
            self.assertEqual(formas[1536], [])
            self.assertEqual(formas[1024], ["Ajuda", "Tema escuro"])
            self.assertEqual(len(formas[730]), len(ORDEM))
            self._fechar(j)

    def test_trocar_tema_troca_tudo(self):
        def cores(j):
            tela = j.tela_ferramentas
            caixa = next(q for q in tela.findChildren(QFrame)
                         if q.property("role") == "caixaFerramentas")
            cartao = tela.botoes["act_recalc_icms"]
            return (caixa.grab().toImage().pixelColor(
                        2, caixa.height() // 2).name(),
                    cartao.grab().toImage().pixelColor(
                        cartao.width() // 2, 2).name())

        def chaves(j):
            faixa = j.tela_ferramentas.faixa
            return (j.act_abrir.icon().cacheKey(),
                    j.b_config.icon().cacheKey(),
                    faixa.icone_diagnostico.pixmap().cacheKey())

        com_o_visual_do_programa(self)
        antes_escuro = tema.e_escuro()
        tema.definir_escuro(False)
        self.addCleanup(self.app.setStyleSheet, self.app.styleSheet())
        self.app.setStyleSheet(tema.folha_estilo())
        try:
            with PastaTemporaria() as p, \
                    mock.patch("sped_tables.interface.janela.ajustes"):
                j = self._com_arquivo("full", p)
                j.resize(1536, 800)
                j.show()
                _esperar(100)
                sol_ou_lua = j.act_tema.icon().cacheKey()
                antigas = chaves(j)
                j.act_tema.trigger()
                _esperar(400)
                for a, n in zip(antigas, chaves(j)):
                    self.assertNotEqual(a, n)
                self.assertNotEqual(sol_ou_lua, j.act_tema.icon().cacheKey())
                self.assertEqual(cores(j), (
                    QColor(tema.ESCURO.caixa).name(),
                    QColor(tema.ESCURO.cartao_caixa).name()))
                self.assertEqual(rotulos(j)[-2], "Tema claro")
                self._fechar(j)
        finally:
            tema.definir_escuro(antes_escuro)

    def test_full_sem_arquivo_gera_pelos_xmls(self):
        rotulo = acoes.por_atributo("act_gerar_xml").rotulo

        def botao(j):
            return [b for b in j.tela_inicial.findChildren(QPushButton)
                    if b.text() == rotulo]

        chamadas = []
        with PastaTemporaria() as p, mock.patch.object(
                self.ed.JanelaPrincipal, "gerar_de_xml",
                lambda _s: chamadas.append(1)):
            with mock.patch("sped_tables.version.e_release",
                            lambda *_a: False):
                j = self._janela_no_modo("full", p)
            botao(j)[0].click()
            self.assertEqual(chamadas, [1])
            self._fechar(j)
            with mock.patch("sped_tables.version.e_release",
                            lambda *_a: True):
                j = self._janela_no_modo("full", p)
            self.assertEqual(botao(j), [])
            self._fechar(j)


if __name__ == "__main__":
    unittest.main()
