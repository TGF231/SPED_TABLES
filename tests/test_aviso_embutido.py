# -*- coding: utf-8 -*-
"""O aviso embutido (spec 2026-12-14, Parte C): a pergunta aparece dentro
da área de quem perguntou, cabe na tela e não abre janela nenhuma."""

import unittest

from PyQt6.QtCore import QEvent, Qt, QTimer
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QMainWindow,
                             QPushButton, QVBoxLayout, QWidget)

from tests.test_interface import _app


def _responder(acao, ms=0):
    """Responde à caixa assim que ela aparecer (o `exec` espera)."""
    QTimer.singleShot(ms, acao)


def _caixa_aberta(area):
    from sped_tables.interface.aviso_embutido import Caixa
    abertas = [c for c in area.findChildren(Caixa) if c.isVisible()]
    assert abertas, "nenhum aviso aberto"
    return abertas[-1]


def _tecla(area, tecla):
    veu = _caixa_aberta(area).parentWidget()
    QApplication.sendEvent(veu, QKeyEvent(QEvent.Type.KeyPress, tecla,
                                          Qt.KeyboardModifier.NoModifier))


class TestAvisoEmbutido(unittest.TestCase):
    def setUp(self):
        _app()
        from sped_tables.interface.aviso_embutido import Caixa
        self.Caixa = Caixa
        self.janela = QMainWindow()
        central = QWidget()
        h = QHBoxLayout(central)
        # A: uma ferramenta embutida (diálogo dentro da tela); B: o vizinho
        # o QDialog sempre soma Qt.Dialog no construtor: é o setParent com
        # Widget (o que o anfitrião faz) que o põe dentro da tela
        self.ferramenta = QDialog()
        self.ferramenta.setParent(central, Qt.WindowType.Widget)
        QVBoxLayout(self.ferramenta).addWidget(QPushButton("dentro"))
        self.vizinho = QPushButton("fora")
        h.addWidget(self.ferramenta)
        h.addWidget(self.vizinho)
        self.janela.setCentralWidget(central)
        self.janela.resize(900, 600)
        self.janela.show()
        self.ferramenta.show()      # o anfitrião mostra a ferramenta
        QApplication.processEvents()
        self.addCleanup(self.janela.close)

    def test_pergunta_cobre_so_a_area_de_quem_pergunta(self):
        vistos = {}

        def olhar():
            cx = _caixa_aberta(self.ferramenta)
            vistos["janela"] = cx.isWindow()
            vistos["vizinho"] = self.vizinho.isEnabled()
            cliques = []
            self.vizinho.clicked.connect(lambda: cliques.append(1))
            self.vizinho.click()
            vistos["clicou"] = cliques
            cx.button(self.Caixa.StandardButton.Yes).click()
        _responder(olhar)
        antes = set(map(id, QApplication.topLevelWidgets()))
        r = self.Caixa.question(self.ferramenta.layout().itemAt(0).widget(),
                                "Gravar", "Gravar a correção?")
        self.assertEqual(r, self.Caixa.StandardButton.Yes)
        self.assertEqual(vistos, {"janela": False, "vizinho": True,
                                  "clicou": [1]})
        # nenhuma janela nova
        self.assertEqual([w for w in QApplication.topLevelWidgets()
                          if w.isVisible() and w.isWindow()
                          and id(w) not in antes], [])

    def test_enter_e_esc(self):
        _responder(lambda: _tecla(self.ferramenta, Qt.Key.Key_Return))
        self.assertEqual(self.Caixa.question(self.ferramenta, "t", "x"),
                         self.Caixa.StandardButton.Yes)
        _responder(lambda: _tecla(self.ferramenta, Qt.Key.Key_Escape))
        self.assertEqual(self.Caixa.question(self.ferramenta, "t", "x"),
                         self.Caixa.StandardButton.No)

    def test_area_destruida_devolve_cancelar(self):
        cx = self.Caixa(self.ferramenta)
        cx.setText("Continuar?")
        b_ok = cx.addButton("Continuar", self.Caixa.ButtonRole.AcceptRole)
        b_canc = cx.addButton("Cancelar", self.Caixa.ButtonRole.RejectRole)
        _responder(self.ferramenta.deleteLater)
        cx.exec()
        self.assertIs(cx.clickedButton(), b_canc)
        self.assertIsNot(cx.clickedButton(), b_ok)

    def test_duas_perguntas_em_areas_diferentes(self):
        respostas = []

        def segunda():
            # com a da ferramenta aberta, a janela pergunta também
            _responder(lambda: _caixa_aberta(self.ferramenta).button(
                self.Caixa.StandardButton.No).click())
            respostas.append(self.Caixa.question(self.vizinho, "b", "y"))
        _responder(segunda)
        _responder(lambda: _caixa_aberta(self.janela.centralWidget()).button(
            self.Caixa.StandardButton.Yes).click(), 30)
        respostas.append(self.Caixa.question(self.ferramenta, "a", "x"))
        self.assertEqual(respostas, [self.Caixa.StandardButton.Yes,
                                     self.Caixa.StandardButton.No])

    def test_tela_pequena_nao_corta_texto_nem_botoes(self):
        """A queixa: em resolução menor o texto cortava e o OK sumia."""
        self.janela.resize(420, 260)
        QApplication.processEvents()
        medidas = {}

        def olhar():
            cx = _caixa_aberta(self.janela.centralWidget())
            area = cx.parentWidget().rect()
            medidas["dentro"] = area.contains(cx.geometry())
            ok = cx.buttons()[0]
            medidas["ok"] = cx.rect().contains(ok.geometry())
            medidas["rola"] = cx._rolagem.isVisible()
            ok.click()
        _responder(olhar)
        self.Caixa.warning(self.vizinho, "Corrigir campos pelo leiaute — "
                           "título comprido de propósito",
                           "\n".join("linha %d do aviso" % i
                                     for i in range(40)))
        self.assertEqual(medidas, {"dentro": True, "ok": True, "rola": True})

    def test_sem_janela_cai_na_caixa_do_windows(self):
        from unittest import mock
        from PyQt6.QtWidgets import QMessageBox
        self.janela.close()
        with mock.patch("sped_tables.interface.aviso_embutido.area_de",
                        return_value=None), \
                mock.patch.object(QMessageBox, "exec", lambda s: 0):
            cx = self.Caixa(None)
            cx.setText("x")
            b = cx.addButton("Fechar", self.Caixa.ButtonRole.RejectRole)
            cx.exec()
        self.assertIs(cx.clickedButton(), b)

    def test_andamento_embutido_segura_a_janela_e_cancela(self):
        """A barra de andamento é um cartão sobre a área, sem janela; o
        resto da janela não recebe clique enquanto o trabalho roda, e Esc
        cancela."""
        from sped_tables.interface.aviso_embutido import Progresso
        antes = set(map(id, QApplication.topLevelWidgets()))
        barra = Progresso("Lendo…", "Cancelar", 0, 10, self.vizinho)
        barra.setWindowTitle("XMLs")
        barra.show()
        QApplication.processEvents()
        self.assertTrue(barra.isVisible())
        self.assertFalse(barra.isWindow())
        self.assertEqual([w for w in QApplication.topLevelWidgets()
                          if w.isVisible() and id(w) not in antes], [])
        barra.setMaximum(10)
        barra.setValue(4)
        cliques = []
        self.vizinho.clicked.connect(lambda: cliques.append(1))
        from PyQt6.QtTest import QTest
        QTest.mouseClick(self.vizinho, Qt.MouseButton.LeftButton)
        self.assertEqual(cliques, [])
        QTest.keyClick(self.vizinho, Qt.Key.Key_Escape)
        self.assertTrue(barra.wasCanceled())
        barra.close()
        QApplication.processEvents()
        QTest.mouseClick(self.vizinho, Qt.MouseButton.LeftButton)
        self.assertEqual(cliques, [1])

    def test_pergunta_segura_atalho_e_foco(self):
        """Com a pergunta sem resposta, o atalho da janela não dispara e o
        foco não sai do cartão (Tab, clique): nada de abrir outro arquivo
        no meio da pergunta."""
        from PyQt6.QtGui import QKeySequence, QShortcut
        from PyQt6.QtTest import QTest
        disparos = []
        atalho = QShortcut(QKeySequence("Ctrl+O"), self.janela)
        atalho.activated.connect(lambda: disparos.append(1))
        vistos = {}

        def olhar():
            cx = _caixa_aberta(self.ferramenta)
            QTest.keyClick(self.vizinho, Qt.Key.Key_O,
                           Qt.KeyboardModifier.ControlModifier)
            self.vizinho.setFocus()
            QTest.qWait(20)
            foco = QApplication.focusWidget()
            vistos["foco_no_cartao"] = foco is not None and (
                foco is cx or cx.isAncestorOf(foco))
            cx.button(self.Caixa.StandardButton.No).click()
        _responder(olhar)
        self.janela.activateWindow()
        self.Caixa.question(self.ferramenta, "t", "x")
        self.assertEqual(disparos, [])
        self.assertEqual(vistos, {"foco_no_cartao": True})
        # respondida, o atalho volta
        QTest.keyClick(self.vizinho, Qt.Key.Key_O,
                       Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(disparos, [1])

    def _clicar_pela_janela(self, w):
        """O clique como o Windows o entrega: à `QWindow`, que o repassa
        ao widget. `w.click()` e `QTest` no widget pulam essa passagem."""
        QTest.mouseClick(self.janela.windowHandle(), Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier,
                         w.mapTo(self.janela, w.rect().center()))

    def test_clique_de_verdade_chega_ao_cartao(self):
        from sped_tables.interface import aviso_embutido as ae
        surdo, fora = [], []
        self.vizinho.clicked.connect(lambda: fora.append(1))

        def clicar(rotulo):
            topo = ae._PILHA[-1]
            self._clicar_pela_janela(self.vizinho)      # segue barrado
            self._clicar_pela_janela(next(
                b for b in topo.findChildren(QPushButton)
                if b.text() == rotulo))
            limite.start()

        # o que sobra de um `singleShot` responderia à pergunta do teste
        # seguinte: este para junto com o teste
        limite = QTimer(self.janela)
        limite.setSingleShot(True)
        limite.setInterval(200)
        limite.timeout.connect(
            lambda: ae._PILHA and (surdo.append(1), ae.dispensar()))
        self.addCleanup(limite.stop)

        QTimer.singleShot(50, lambda: clicar("OK"))
        self.assertEqual(ae.Pergunta.getItem(self.ferramenta, "Filial",
                                             "Qual?", ["1", "2"]), ("1", True))
        limite.stop()
        QTimer.singleShot(50, lambda: clicar("Sim"))
        self.assertEqual(self.Caixa.question(self.ferramenta, "a", "b"),
                         self.Caixa.StandardButton.Yes)
        self.assertEqual((surdo, fora), ([], []))

    def test_barra_de_titulo_vale_com_pergunta_aberta(self):
        from sped_tables.interface import aviso_embutido as ae
        from sped_tables.interface.barra_titulo import BarraTitulo
        barra = BarraTitulo(self.janela)
        self.janela.setMenuWidget(barra)
        QApplication.processEvents()
        cliques = []
        barra.botoes[0].clicked.disconnect()
        barra.botoes[0].clicked.connect(lambda: cliques.append(1))

        def clicar():
            self._clicar_pela_janela(barra.botoes[0])
            ae.dispensar()
        QTimer.singleShot(50, clicar)
        self.assertEqual(self.Caixa.question(self.ferramenta, "a", "b"),
                         self.Caixa.StandardButton.No)
        self.assertEqual(cliques, [1])

    def test_fechar_a_janela_cancela_a_pergunta_antes(self):
        from sped_tables.interface import aviso_embutido as ae
        from sped_tables.interface.janela import JanelaPrincipal
        j = JanelaPrincipal()
        j.show()
        self.addCleanup(j.close)
        QTimer.singleShot(50, j.close)
        self.assertEqual(ae.Pergunta.getItem(j, "Filial", "Qual?", ["1"]),
                         ("", False))
        QTest.qWait(50)
        self.assertFalse(j.isVisible())

    def test_pergunta_durante_o_andamento_responde(self):
        """Pergunta aberta com a barra de andamento à vista: o cartão de
        cima é o que recebe o clique (antes, o andamento o engolia e o
        programa travava)."""
        from PyQt6.QtTest import QTest
        from sped_tables.interface.aviso_embutido import Progresso, _PILHA
        barra = Progresso("Lendo…", "Cancelar", 0, 0, self.vizinho)
        barra.show()
        self.addCleanup(barra.close)

        def clicar():
            cx = _caixa_aberta(self.janela.centralWidget())
            QTest.mouseClick(cx.button(self.Caixa.StandardButton.Yes),
                             Qt.MouseButton.LeftButton)
        _responder(clicar)
        self.assertEqual(self.Caixa.question(self.vizinho, "t", "x"),
                         self.Caixa.StandardButton.Yes)
        self.assertEqual(_PILHA, [barra])      # a barra segue segurando
        barra.close()
        self.assertEqual(_PILHA, [])

    def test_erro_no_trabalho_solta_a_janela(self):
        """O trabalho que levanta não deixa a janela sem mouse e teclado."""
        from sped_tables.interface.aviso_embutido import _GUARDA, _PILHA
        from sped_tables.interface.comum import em_segundo_plano

        def quebra(_p, _c):
            raise ValueError("defeito")
        with self.assertRaises(ValueError):
            em_segundo_plano(self.vizinho, "t", "x", quebra)
        self.assertEqual((_PILHA, _GUARDA), ([], []))

    def test_avisos_de_resultado_nao_se_empilham(self):
        from sped_tables.interface.aviso_embutido import Veu
        for n in range(3):
            cx = self.Caixa(self.Caixa.Icon.Information, "t", str(n),
                            self.Caixa.StandardButton.Ok, self.vizinho)
            cx.mostrar()
        QApplication.processEvents()
        area = self.janela.centralWidget()
        visiveis = [v for v in area.findChildren(Veu) if v.isVisible()]
        self.assertEqual(len(visiveis), 1)
        self.assertEqual(visiveis[0].caixa.text(), "2")

    def test_dialogo_pequeno_e_pergunta_de_uma_linha(self):
        from sped_tables.interface.aviso_embutido import Pergunta

        def escolher():
            from PyQt6.QtWidgets import QInputDialog
            dlg = self.ferramenta.findChildren(QInputDialog)[-1]
            self.assertFalse(dlg.isWindow())
            dlg.setTextValue("Loja 2")
            dlg.accept()
        _responder(escolher)
        self.assertEqual(Pergunta.getItem(self.ferramenta, "XMLs",
                                          "Conexão:", ["Loja 1", "Loja 2"]),
                         ("Loja 2", True))

        def desistir():
            from PyQt6.QtWidgets import QInputDialog
            self.ferramenta.findChildren(QInputDialog)[-1].reject()
        _responder(desistir)
        self.assertEqual(Pergunta.getText(self.ferramenta, "t", "Valor:"),
                         ("", False))



class TestSemCaixaDoWindows(unittest.TestCase):
    """Nada de janela separada para avisar ou perguntar: a interface usa a
    `Caixa` embutida (também na partida do programa: sem janela, ela cai
    sozinha na caixa do Windows). Ficam de fora, nominalmente, a moldura
    das subjanelas, o tema, o estilo e a própria `Caixa`."""
    EXCECOES = {"barra_titulo.py", "tema.py", "aviso_embutido.py",
                "estilo.py"}

    def test_sem_caixa_do_windows(self):
        import os
        import re
        raiz = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "sped_tables", "interface")
        achados = []
        for pasta, _d, arquivos in os.walk(raiz):
            for nome in arquivos:
                if not nome.endswith(".py") or nome in self.EXCECOES:
                    continue
                with open(os.path.join(pasta, nome), encoding="utf-8") as f:
                    if re.search(r"\b(QMessageBox|QProgressDialog|"
                                 r"QInputDialog)\b", f.read()):
                        achados.append(nome)
        self.assertEqual(achados, [])


if __name__ == "__main__":
    unittest.main()
