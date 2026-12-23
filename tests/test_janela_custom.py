# -*- coding: utf-8 -*-
"""Barra de título própria — o que dá para conferir sem abrir janela.

O resto (arrastar, Snap, bordas, duplo clique) é o roteiro 2.3 do
docs/TESTES.md, conferido na tela.
"""

import ctypes
import sys
import unittest

from sped_tables.interface import janela_custom as jc


class TestMenuDeSistema(unittest.TestCase):

    def test_itens_conforme_o_estado(self):
        solta = jc.itens_do_menu(False)
        self.assertFalse(solta[jc.SC_RESTORE])
        self.assertTrue(solta[jc.SC_MOVE] and solta[jc.SC_SIZE]
                        and solta[jc.SC_MAXIMIZE])
        cheia = jc.itens_do_menu(True)
        self.assertTrue(cheia[jc.SC_RESTORE])
        self.assertFalse(cheia[jc.SC_MOVE] or cheia[jc.SC_SIZE]
                         or cheia[jc.SC_MAXIMIZE])
        self.assertTrue(cheia[jc.SC_CLOSE] and cheia[jc.SC_MINIMIZE])

    @unittest.skipUnless(sys.platform == "win32", "Win32")
    def test_clique_direito_fora_da_barra_segue_o_padrao(self):
        """Só o clique direito na faixa da barra (HTCAPTION) abre o menu;
        nas bordas, o Windows trata como sempre."""
        abertos = []
        msg = jc.MSG()
        msg.message = jc.WM_NCRBUTTONUP
        msg.wParam = jc.HTLEFT
        original = jc._menu_de_sistema
        jc._menu_de_sistema = lambda *a: abertos.append(a)
        try:
            ptr = ctypes.addressof(msg)
            self.assertEqual(jc.tratar(None, ptr, 30), (False, 0))
            msg.wParam = jc.HTCAPTION
            msg.lParam = (200 << 16) | 100
            self.assertEqual(jc.tratar(None, ptr, 30), (True, 0))
        finally:
            jc._menu_de_sistema = original
        self.assertEqual(len(abertos), 1)
        self.assertEqual(abertos[0][1:], (100, 200))

    @unittest.skipUnless(sys.platform == "win32", "Win32")
    def test_janela_de_tamanho_fixo_nao_tem_borda_de_redimensionar(self):
        """No canto da janela, a redimensionável devolve o canto; a de
        tamanho fixo (caixa de mensagem), a faixa de arrasto."""
        msg = jc.MSG()
        msg.message = jc.WM_NCHITTEST
        msg.lParam = 0                      # ponto (0, 0); janela nula em 0,0
        ptr = ctypes.addressof(msg)
        janela = _Janela()
        self.assertEqual(jc.tratar(janela, ptr, 30), (True, jc.HTTOPLEFT))
        self.assertEqual(jc.tratar(janela, ptr, 30, redimensionavel=False),
                         (True, jc.HTCAPTION))

    @unittest.skipUnless(sys.platform == "win32", "Win32")
    def test_tamanho_minimo_do_leiaute_continua_valendo(self):
        """Responder ao WM_GETMINMAXINFO tira do Qt a vez de informar o
        mínimo: sem repô-lo a janela encolhia até cortar o conteúdo."""
        info = jc.MINMAXINFO()
        msg = jc.MSG()
        msg.message = jc.WM_GETMINMAXINFO
        msg.lParam = ctypes.addressof(info)
        self.assertEqual(
            jc.tratar(_Janela(), ctypes.addressof(msg), 30), (True, 0))
        self.assertEqual((info.ptMinTrackSize.x, info.ptMinTrackSize.y),
                         (800, 400))


class _Janela:
    """O que `tratar` pergunta à janela: a escala e o tamanho mínimo."""

    def devicePixelRatioF(self):
        return 2.0

    def minimumSize(self):
        from PyQt6.QtCore import QSize
        return QSize(400, 200)


class TestBarraDasSubjanelas(unittest.TestCase):

    def setUp(self):
        from tests.test_interface import _app
        self.app = _app()

    def _dialogo(self, marcas=None):
        from PyQt6.QtWidgets import QDialog, QLabel, QVBoxLayout
        dlg = QDialog()
        if marcas is not None:
            dlg.setWindowFlags(marcas)
        dlg.setWindowTitle("Conferir C190")
        QVBoxLayout(dlg).addWidget(QLabel("conteúdo"))
        self.addCleanup(dlg.deleteLater)
        return dlg

    def test_titulo_e_botoes_seguem_a_janela(self):
        from PyQt6.QtCore import Qt
        from sped_tables.interface.barra_titulo import BarraDialogo
        T = Qt.WindowType
        dlg = self._dialogo(T.Window | T.WindowMinMaxButtonsHint
                            | T.WindowCloseButtonHint)
        barra = BarraDialogo(dlg)
        dlg.layout().setMenuBar(barra)
        ocultos = [b.objectName() for b in barra.botoes if b.isHidden()]
        self.assertEqual(ocultos, [])
        self.assertEqual(barra.lbl_app.text(), "Conferir C190")
        dlg.setWindowTitle("Outro")
        self.assertEqual(barra.lbl_app.text(), "Outro")
        # tamanho fixo: não maximiza nem tem borda de redimensionar
        dlg.setFixedSize(300, 200)
        barra.sincronizar()
        self.assertFalse(barra.redimensionavel())
        self.assertTrue(barra.btn_max.isHidden())

    def test_subjanela_tem_borda(self):
        """Sem a moldura do Windows a subjanela se confundia com a janela
        de trás: a borda de 1 px sai do QSS, em border_2 (o que flutua)."""
        from sped_tables.interface import tema
        from sped_tables.interface.barra_titulo import BarraDialogo
        dlg = self._dialogo()
        dlg.layout().setMenuBar(BarraDialogo(dlg))
        self.app.setStyleSheet(tema.folha_estilo())
        self.addCleanup(self.app.setStyleSheet, "")
        dlg.resize(300, 200)
        dlg.show()
        self.app.processEvents()
        self.assertEqual(dlg.contentsMargins().left(), 1)
        img = dlg.grab().toImage()
        self.assertEqual(img.pixelColor(0, 100).name(),
                         tema.atual().border_2.lower())
        dlg.close()

    def test_contexto_do_arquivo_na_barra_da_janela_principal(self):
        """Empresa por extenso, período e leiaute em pílulas (que somem
        sem valor) e o indicador de alteração só quando há o que salvar."""
        from sped_tables.interface.barra_titulo import BarraTitulo
        barra = BarraTitulo(self._dialogo())
        barra.sincronizar(contexto={"nome": "EMPRESA", "periodo": "08/2026",
                                    "leiaute": "EFD ICMS/IPI",
                                    "arquivo": "sped.txt"}, alterado=True)
        self.assertEqual(barra.lbl_ctx.text(), "EMPRESA")
        self.assertEqual((barra.lbl_periodo.text(), barra.lbl_leiaute.text(),
                          barra.lbl_arquivo.text()),
                         ("08/2026", "EFD ICMS/IPI", "sped.txt"))
        self.assertFalse(barra.lbl_periodo.isHidden()
                         or barra.lbl_alterado.isHidden())
        barra.sincronizar(contexto={}, alterado=False)
        self.assertTrue(barra.lbl_periodo.isHidden()
                        and barra.lbl_leiaute.isHidden()
                        and barra.lbl_alterado.isHidden())
        self.assertEqual(barra.lbl_ctx.text(), "")

    def test_campo_numerico_ganha_o_recuo_do_tema(self):
        """O Qt ignora o recuo horizontal do QSS no campo numérico e de
        data; o estilo o repõe como margem de texto do editor interno."""
        from PyQt6.QtWidgets import QDateEdit, QDoubleSpinBox, QSpinBox
        from sped_tables.interface import estilo, tema
        polidor = estilo.EstiloDoPrograma()
        for classe in (QSpinBox, QDoubleSpinBox, QDateEdit):
            campo = classe()
            self.addCleanup(campo.deleteLater)
            self.assertEqual(campo.lineEdit().textMargins().left(), 0)
            polidor.polish(campo)
            self.assertEqual(campo.lineEdit().textMargins().left(),
                             tema.recuo_do_campo())
        # com calendário o campo de data é montado como lista de escolha e
        # o Qt respeita o recuo: a margem dobraria
        com_calendario = QDateEdit()
        com_calendario.setCalendarPopup(True)
        self.addCleanup(com_calendario.deleteLater)
        polidor.polish(com_calendario)
        self.assertEqual(com_calendario.lineEdit().textMargins().left(), 0)
        antes = tema.densidade()
        self.addCleanup(tema.definir_densidade, antes)
        tema.definir_densidade("compacta")
        compacto = tema.recuo_do_campo()
        tema.definir_densidade("normal")
        self.assertLess(compacto, tema.recuo_do_campo())

    def test_caixa_de_tamanho_fixo_cresce_com_a_barra(self):
        """A caixa de mensagem fixa o próprio tamanho antes de aparecer, e
        a barra entra depois (quando o Windows avisa que ela vai aparecer):
        sem crescer, os 44 px da barra comiam o texto e o OK sumia."""
        from PyQt6.QtWidgets import QMessageBox
        from sped_tables.interface import barra_titulo
        cx = QMessageBox(QMessageBox.Icon.Information,
                         "Corrigir campos pelo leiaute",
                         "36 campo(s) corrigido(s).",
                         QMessageBox.StandardButton.Ok)
        cx.show()
        self.app.processEvents()
        self.assertEqual(cx.minimumSize(), cx.maximumSize())   # fixo
        barra = barra_titulo.BarraDialogo(cx)
        cx.layout().setMenuBar(barra)
        barra_titulo.acomodar(cx, barra)
        self.app.processEvents()
        self.assertGreaterEqual(cx.height(), cx.sizeHint().height())
        botao = cx.button(QMessageBox.StandardButton.Ok)
        fundo = botao.mapTo(cx, botao.rect().bottomLeft()).y()
        self.assertLessEqual(fundo, cx.height())
        cx.close()

    def test_caixa_de_mensagem_so_fecha(self):
        from sped_tables.interface.barra_titulo import BarraDialogo
        barra = BarraDialogo(self._dialogo())
        visiveis = [b.objectName() for b in barra.botoes if not b.isHidden()]
        self.assertEqual(visiveis, ["btn_fechar"])

    def test_fora_da_plataforma_do_windows_nao_ha_filtro(self):
        """A suíte roda em `offscreen`: ali não há mensagem nativa, e a
        barra nos diálogos ficaria sem os ganchos que a sustentam."""
        from sped_tables.interface import barra_titulo
        self.assertIsNone(barra_titulo.instalar(self.app))
        self.assertFalse(hasattr(self.app, "_moldura"))


if __name__ == "__main__":
    unittest.main()
