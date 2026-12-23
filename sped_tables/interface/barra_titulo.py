# -*- coding: utf-8 -*-
"""Barra de título própria (os ganchos nativos estão em `janela_custom`)."""

import os

from PyQt6.QtCore import QAbstractNativeEventFilter, Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QSizePolicy,
                             QToolButton, QWidget)

from sped_tables.infra import dados
from sped_tables.interface import janela_custom
from sped_tables.interface import tema_tokens as megui
from sped_tables.version import APP_NAME


class BarraTitulo(QWidget):
    """Barra de título do aplicativo, no lugar da barra do Windows.

    A janela continua nativa (ver `janela_custom`): esta barra só desenha. O
    arrasto, o duplo clique para maximizar e o menu de sistema são resolvidos
    pelo Windows, porque o WM_NCHITTEST devolve HTCAPTION na faixa dela — é
    por isso que não há aqui nenhum mousePressEvent para arrastar a janela.

    Além do título, mostra o que o usuário de SPED precisa saber sem procurar:
    **empresa e período** do arquivo aberto e se **há alterações não salvas** —
    hoje apenas um asterisco no fim do título, fácil de passar batido.
    """

    ALTURA = megui.LAYOUT["barraTitulo"]

    # O Windows 10/11 traz "Segoe MDL2 Assets", a fonte que o próprio sistema
    # usa nos botões de janela: com ela os três glifos têm o mesmo peso,
    # tamanho e alinhamento óptico. Misturar caracteres de fontes diferentes
    # (– □ ✕) dava um minimizar fino, um maximizar alto e um fechar grosso.
    FONTE_ICONES = "Segoe MDL2 Assets"
    GLIFOS = {
        "mdl2": {"min": "\uE921", "max": "\uE922", "restaurar": "\uE923",
                 "fechar": "\uE8BB"},
        # reserva para sistemas sem a fonte (ou fora do Windows)
        "texto": {"min": "\u2013", "max": "\u25a1", "restaurar": "\u2750",
                  "fechar": "\u2715"},
    }

    @staticmethod
    def _detectar_fonte():
        try:
            from PyQt6.QtGui import QFontDatabase
            if BarraTitulo.FONTE_ICONES in QFontDatabase.families():
                return "mdl2"
        except Exception:  # noqa: BLE001
            pass
        return "texto"

    def __init__(self, janela):
        super().__init__(janela)
        self.janela = janela
        self._fonte_icones = self._detectar_fonte()
        self.setObjectName("barraTitulo")
        # QWidget puro só pinta o fundo e a borda do QSS com este atributo;
        # sem ele a faixa ficava com o fundo da janela, e não com o dela
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        # altura mínima, nunca fixa: escala de DPI e texto grande fazem a
        # faixa crescer em vez de cortar o rótulo (MegUI 3, "Adaptação")
        self.setMinimumHeight(self.ALTURA)

        E = megui.ESPACO
        lay = QHBoxLayout(self)
        lay.setContentsMargins(E["2"], 0, 0, 0)
        lay.setSpacing(E["2"])

        self.lbl_icone = QLabel()
        cam = dados.recurso("icon.ico")
        if os.path.exists(cam):
            lado = megui.ESCALA_TIPO["titulo"]["px"]
            self.lbl_icone.setPixmap(QIcon(cam).pixmap(lado, lado))
        lay.addWidget(self.lbl_icone)

        self.lbl_app = QLabel(APP_NAME)
        self.lbl_app.setProperty("role", "tituloApp")
        lay.addWidget(self.lbl_app)

        # o contexto do arquivo, do mais ao menos importante: a empresa por
        # extenso, o período e o leiaute em etiquetas (é o que se confere de
        # relance antes de mexer), o nome do arquivo em segundo plano
        self.lbl_ctx = QLabel("")
        self.lbl_ctx.setProperty("role", "tituloCtx")
        lay.addWidget(self.lbl_ctx)
        self.lbl_periodo = QLabel("")
        self.lbl_leiaute = QLabel("")
        for marca in (self.lbl_periodo, self.lbl_leiaute):
            marca.setProperty("role", "marca")
            marca.hide()
            # no centro da faixa, com a altura do texto: sem o alinhamento
            # a etiqueta esticaria até a altura da barra
            lay.addWidget(marca, 0, Qt.AlignmentFlag.AlignVCenter)
        self.lbl_arquivo = QLabel("")
        self.lbl_arquivo.setProperty("role", "dica")
        lay.addWidget(self.lbl_arquivo)

        self.lbl_alterado = QLabel("\u25cf alterações não salvas")
        self.lbl_alterado.setProperty("role", "marcaAviso")
        self.lbl_alterado.hide()
        lay.addWidget(self.lbl_alterado, 0, Qt.AlignmentFlag.AlignVCenter)

        lay.addStretch(1)

        self.botoes = []
        for nome, slot in (("min", self.janela.showMinimized),
                           ("max", self._alternar_maximizada),
                           ("fechar", self.janela.close)):
            b = QToolButton(self)
            b.setObjectName("btn_%s" % nome)
            b.setText(self.GLIFOS[self._fonte_icones][nome])
            # a propriedade escolhe a regra de fonte na folha de estilo
            b.setProperty("iconfont", self._fonte_icones)
            # largura de botão de janela na escala; a altura acompanha a
            # faixa (mínima, nunca fixa)
            b.setMinimumSize(E["12"], self.ALTURA)
            b.setSizePolicy(QSizePolicy.Policy.Fixed,
                            QSizePolicy.Policy.Expanding)
            b.clicked.connect(slot)
            lay.addWidget(b)
            self.botoes.append(b)
        self.btn_max = self.botoes[1]

    def _alternar_maximizada(self):
        if self.janela.isMaximized():
            self.janela.showNormal()
        else:
            self.janela.showMaximized()
        self.sincronizar()

    def sincronizar(self, contexto=None, alterado=None):
        """Atualiza o contexto — o `{nome, periodo, leiaute, arquivo}` de
        `Sessao.identificacao()`, vazio sem arquivo — e o indicador."""
        if contexto is not None:
            self.lbl_ctx.setText(contexto.get("nome", ""))
            self.lbl_arquivo.setText(contexto.get("arquivo", ""))
            for marca, chave in ((self.lbl_periodo, "periodo"),
                                  (self.lbl_leiaute, "leiaute")):
                marca.setText(contexto.get(chave, ""))
                marca.setVisible(bool(contexto.get(chave)))
        if alterado is not None:
            self.lbl_alterado.setVisible(bool(alterado))
        glifos = self.GLIFOS[self._fonte_icones]
        self.btn_max.setText(glifos["restaurar"] if self.janela.isMaximized()
                             else glifos["max"])

    def area_arrastavel(self, x, y):
        """Falso sobre os botões — senão o Windows engoliria o clique.

        O WM_NCHITTEST pergunta isto antes de devolver HTCAPTION: tudo que for
        HTCAPTION é tratado como legenda e nunca chega ao widget.
        """
        for b in self.botoes:
            g = b.geometry()
            if (b.isVisible() and g.left() <= x <= g.right()
                    and g.top() <= y <= g.bottom()):
                return False
        return True


class BarraDialogo(BarraTitulo):
    """A mesma faixa nas subjanelas: ferramentas e caixas de mensagem.

    O título é o da própria janela, e os botões seguem o que ela tem: caixa
    de mensagem não minimiza nem maximiza, e a pergunta sem "cancelar" não
    fecha pelo X (o Qt desabilita o *Fechar* do menu de sistema; aqui o
    botão fica desabilitado junto).
    """

    def __init__(self, dlg):
        super().__init__(dlg)
        # fecha em cima do conteúdo com a divisória (ver o QSS)
        self.setProperty("subjanela", True)
        # sem a moldura do Windows a subjanela se confundia com a janela de
        # trás: a borda de 1 px é do QSS (`QDialog[emoldurado="true"]`), e a
        # margem de 1 px impede que a barra e o conteúdo a cubram
        dlg.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        dlg.setProperty("emoldurado", True)
        dlg.setContentsMargins(1, 1, 1, 1)
        dlg.style().unpolish(dlg)
        dlg.style().polish(dlg)
        self.lbl_ctx.hide()
        self.lbl_arquivo.hide()
        dlg.windowTitleChanged.connect(self.lbl_app.setText)
        self.sincronizar()

    def redimensionavel(self):
        return self.janela.minimumSize() != self.janela.maximumSize()

    def sincronizar(self, contexto=None, alterado=None):
        self.lbl_app.setText(self.janela.windowTitle())
        marcas = self.janela.windowFlags()
        self.botoes[0].setVisible(
            bool(marcas & Qt.WindowType.WindowMinimizeButtonHint))
        self.btn_max.setVisible(
            self.redimensionavel()
            and bool(marcas & Qt.WindowType.WindowMaximizeButtonHint))
        super().sincronizar()


class MolduraDasSubjanelas(QAbstractNativeEventFilter):
    """Dá a barra própria a todo diálogo do programa, sem que cada um peça.

    A janela principal trata as mensagens de moldura no `nativeEvent` dela.
    Nas subjanelas isso não serve: a caixa de `QMessageBox.question` nasce no
    C++ e não tem método Python para sobrescrever. Um filtro nativo da
    aplicação vê as mensagens de **todas** as janelas, e por isso é um só
    para as ferramentas (`comum.abrir_janela`), os avisos (`comum.informar`)
    e as perguntas modais.

    O diálogo é reconhecido quando o Windows avisa que ele vai aparecer —
    ainda invisível, o mesmo momento em que a janela principal aplica os
    ganchos (`showEvent`). A barra entra como barra de menu do leiaute
    (`QLayout.setMenuBar`), acima do conteúdo e fora das margens. Diálogo sem
    leiaute (o `QProgressDialog`, que se arruma à mão) fica com a moldura do
    Windows: não há onde pôr a barra.

    Todo o corpo é defensivo, como o de `janela_custom.tratar`: exceção aqui
    acontece dentro do despacho de mensagens, e "não tratei" é sempre seguro.
    """

    def __init__(self):
        super().__init__()
        self.barras = {}            # hwnd -> BarraDialogo

    def nativeEventFilter(self, _tipo, mensagem):
        try:
            hwnd, codigo = janela_custom.cabecalho(mensagem)
            barra = self.barras.get(hwnd)
            if barra is None:
                if (codigo in (janela_custom.WM_SHOWWINDOW,
                               janela_custom.WM_WINDOWPOSCHANGING)
                        and janela_custom.vai_aparecer(mensagem)):
                    self._emoldurar(hwnd)
                return False, 0
            if codigo == janela_custom.WM_NCDESTROY:
                del self.barras[hwnd]
                return False, 0
            if codigo == janela_custom.WM_SIZE:
                barra.sincronizar()          # maximizar troca o glifo
                return False, 0
            tratado, resultado = janela_custom.tratar(
                barra.janela, int(mensagem), barra.height(),
                barra.area_arrastavel, barra.redimensionavel())
            if tratado:
                return True, resultado
        except Exception:  # noqa: BLE001
            pass
        return False, 0

    def _emoldurar(self, hwnd):
        dlg = QWidget.find(hwnd)
        if (not isinstance(dlg, QDialog) or not dlg.isWindow()
                or dlg.layout() is None
                or dlg.windowFlags() & Qt.WindowType.FramelessWindowHint):
            return
        barra = dlg.layout().menuBar()
        if not isinstance(barra, BarraDialogo):
            if barra is not None:
                return               # o diálogo já tem barra de menu própria
            barra = BarraDialogo(dlg)
            dlg.layout().setMenuBar(barra)
            acomodar(dlg, barra)
        # o registro vem antes de `aplicar`: o SetWindowPos dele manda o
        # WM_NCCALCSIZE na hora, e é este filtro que responde
        self.barras[hwnd] = barra
        if janela_custom.aplicar(dlg):
            barra.botoes[-1].setEnabled(janela_custom.fechar_habilitado(hwnd))
            barra.sincronizar()
        else:
            del self.barras[hwnd]
            dlg.layout().setMenuBar(None)
            barra.deleteLater()


def acomodar(dlg, barra):
    """A barra entra depois de o diálogo se medir: o de tamanho fixo (a
    caixa de mensagem fixa o próprio tamanho antes de aparecer) não cresce
    sozinho, e os 44 px da barra comiam o texto e o OK. Refaz o tamanho
    fixo com a barra dentro, largo o bastante para o título."""
    if dlg.minimumSize() != dlg.maximumSize():
        return                       # redimensionável: o leiaute se ajusta
    # a barra entra no instante em que o Windows avisa que o diálogo vai
    # aparecer, depois de o Qt mostrar os filhos: sem o show ela fica
    # escondida e não pesa na medida do leiaute
    barra.show()
    dlg.layout().activate()
    dica = dlg.sizeHint()
    dlg.setFixedSize(max(dica.width(), barra.sizeHint().width()),
                     max(dica.height(), dlg.height() + barra.ALTURA))


def instalar(app):
    """Liga a barra própria das subjanelas. Devolve o filtro (ou None, onde
    a barra própria não vale). A referência fica em `app._moldura` — filtro
    coletado é filtro desligado, como os tradutores."""
    if not janela_custom.disponivel() or app.platformName() != "windows":
        return None
    app._moldura = MolduraDasSubjanelas()
    app.installNativeEventFilter(app._moldura)
    return app._moldura
