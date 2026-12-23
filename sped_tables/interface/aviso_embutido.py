# -*- coding: utf-8 -*-
"""Pergunta e aviso **dentro** da janela, no lugar da caixa do Windows.

Pedido da pessoa (spec 2026-12-14, Parte C): nada de janela separada, nem
para confirmar; tudo embutido, como num aplicativo web. E a caixa do
Windows, de tamanho fixo, cortava o texto e escondia os botões em tela
pequena ou com escala alta.

`Caixa` tem a mesma API que o programa usava da `QMessageBox` (os métodos
estáticos `question`/`warning`/`critical`/`information` e a montagem por
`addButton` + `exec` + `clickedButton`), então trocar uma pela outra é
trocar o nome. A diferença é onde ela aparece: um véu sobre **a área de
quem perguntou** — a ferramenta embutida que pediu, ou o conteúdo da janela
— com o cartão do aviso no meio. O resto da janela continua clicável.

`exec()` espera a resposta num laço de eventos local, como a caixa fazia:
quem chama continua síncrono. Se a área some no meio da espera (a
ferramenta fechou, o arquivo trocou), a resposta é a de cancelar.

Sem janela nenhuma (a partida do programa), cai na `QMessageBox`.

Pelo mesmo véu passam a barra de andamento (`Progresso`, no lugar da
`QProgressDialog`), os diálogos pequenos que esperam resposta
(`executar(dlg, pai)`, no lugar do `dlg.exec()`) e as perguntas de uma
linha (`Pergunta.getItem` / `getText`, no lugar da `QInputDialog`).
"""

from PyQt6 import sip
from PyQt6.QtCore import QEvent, QEventLoop, QObject, Qt, QTimer
from PyQt6.QtGui import QWindow
from PyQt6.QtWidgets import (
    QApplication, QDialog, QFrame, QHBoxLayout, QInputDialog, QLabel,
    QMainWindow, QMessageBox, QProgressBar, QProgressDialog, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

from sped_tables.interface import tema_tokens as megui
from sped_tables.interface.barra_titulo import BarraTitulo

E = megui.ESPACO
LARGURA_MAX = 560          # o cartão do aviso não passa disto

_SB = QMessageBox.StandardButton
_PAPEL = QMessageBox.ButtonRole
# os botões padrão com o rótulo em português e o papel de cada um
_PADRAO = {
    _SB.Ok: ("OK", _PAPEL.AcceptRole),
    _SB.Yes: ("Sim", _PAPEL.YesRole),
    _SB.No: ("Não", _PAPEL.NoRole),
    _SB.Cancel: ("Cancelar", _PAPEL.RejectRole),
    _SB.Save: ("Salvar", _PAPEL.AcceptRole),
    _SB.Discard: ("Descartar", _PAPEL.DestructiveRole),
    _SB.Close: ("Fechar", _PAPEL.RejectRole),
    _SB.Retry: ("Tentar de novo", _PAPEL.AcceptRole),
    _SB.Ignore: ("Ignorar", _PAPEL.AcceptRole),
    _SB.Abort: ("Interromper", _PAPEL.RejectRole),
}
_SAIDA = (_PAPEL.RejectRole, _PAPEL.NoRole)
# o ícone vira a cor do título (erro sempre com texto: a palavra vem dele)
_PAPEL_DO_ICONE = {
    QMessageBox.Icon.Critical: "erro",
    QMessageBox.Icon.Warning: "aviso",
    QMessageBox.Icon.Information: "info",
}


def area_de(pai):
    """Onde o aviso aparece: a ferramenta embutida de quem perguntou ou, na
    falta dela, o conteúdo da janela. None sem janela nenhuma."""
    w = pai
    while w is not None:
        if isinstance(w, QDialog) and not w.isWindow():
            return w                              # ferramenta embutida
        w = w.parentWidget()
    janela = pai.window() if pai is not None else \
        QApplication.activeWindow()
    if janela is None:
        janela = next((w for w in QApplication.topLevelWidgets()
                       if isinstance(w, QMainWindow)), None)
    if isinstance(janela, QMainWindow):
        return janela.centralWidget()
    return janela


class Caixa(QFrame):
    Icon = QMessageBox.Icon
    ButtonRole = QMessageBox.ButtonRole
    StandardButton = QMessageBox.StandardButton

    def __init__(self, *args, parent=None):
        icone, titulo, texto, botoes, pai = (
            QMessageBox.Icon.NoIcon, "", "", _SB.NoButton, parent)
        if len(args) == 1 or (args and isinstance(args[0], QWidget)):
            pai = args[0]
        elif args:
            icone, titulo, texto = (list(args) + ["", ""])[:3]
            if len(args) > 3:
                botoes = args[3]
            if len(args) > 4:
                pai = args[4]
        super().__init__(None)
        self._pai = pai
        self._icone = icone
        self._titulo = titulo
        self._texto = texto
        self._informativo = ""
        self._detalhe = ""
        self._formato = Qt.TextFormat.AutoText
        self._botoes = []           # (botão, papel, botão padrão ou None)
        self._padrao = None
        self._escape = None
        self._clicado = None
        self._laco = None
        self.setProperty("role", "avisoEmbutido")
        for padrao in _PADRAO:
            if botoes & padrao:
                self.addButton(padrao)

    # ---------------------------------------------- a API da QMessageBox
    def setIcon(self, icone):
        self._icone = icone

    def setWindowTitle(self, titulo):
        self._titulo = titulo
        super().setWindowTitle(titulo)

    def windowTitle(self):
        return self._titulo

    def setText(self, texto):
        self._texto = texto

    def text(self):
        return self._texto

    def setInformativeText(self, texto):
        self._informativo = texto

    def setDetailedText(self, texto):
        self._detalhe = texto

    def setTextFormat(self, formato):
        self._formato = formato

    def addButton(self, botao, papel=None):
        """Texto + papel, ou um botão padrão (`StandardButton`)."""
        padrao = None
        if isinstance(botao, _SB):
            padrao = botao
            rotulo, papel = _PADRAO.get(botao, (str(botao), _PAPEL.AcceptRole))
            botao = rotulo
        b = QPushButton(botao)
        b.clicked.connect(lambda _m=False, b=b: self._responder(b))
        self._botoes.append((b, papel, padrao))
        return b

    def buttons(self):
        return [b for b, _p, _s in self._botoes]

    def buttonRole(self, botao):
        return next((p for b, p, _s in self._botoes if b is botao),
                    _PAPEL.InvalidRole)

    def button(self, padrao):
        return next((b for b, _p, s in self._botoes if s == padrao), None)

    def _botao(self, b):
        return self.button(b) if isinstance(b, _SB) else b

    def setDefaultButton(self, botao):
        self._padrao = self._botao(botao)

    def setEscapeButton(self, botao):
        self._escape = self._botao(botao)

    def clickedButton(self):
        return self._clicado

    # ------------------------------------------------------------ espera
    def _botao_de_saida(self):
        if self._escape is not None:
            return self._escape
        saida = [b for b, p, _s in self._botoes if p in _SAIDA]
        if saida:
            return saida[-1]
        return self._botoes[0][0] if len(self._botoes) == 1 else None

    def _resultado(self):
        padrao = next((s for b, _p, s in self._botoes
                       if b is self._clicado), None)
        if padrao is not None:
            return padrao
        return self.buttons().index(self._clicado) \
            if self._clicado in self.buttons() else _SB.NoButton

    def _responder(self, botao):
        self._clicado = botao
        if self._laco is not None:
            self._laco.quit()
        self._fechar_veu()

    def exec(self):
        if not self._botoes:
            self.addButton(_SB.Ok)
        area = area_de(self._pai)
        if area is None:
            return self._na_caixa_do_windows()
        self._montar(area)
        self._laco = QEventLoop()
        area.destroyed.connect(self._laco.quit)
        self._veu.destroyed.connect(self._laco.quit)
        segurar(self)
        try:
            self._laco.exec()
        finally:
            soltar(self)
            self._laco = None
        if self._clicado is None:      # a área fechou sem resposta
            self._clicado = self._botao_de_saida()
        self._fechar_veu()
        return self._resultado()

    def mostrar(self):
        """Sem esperar: o aviso fica sobre a área até a pessoa responder
        (é o aviso de resultado de quem não tem a tela das ferramentas)."""
        if not self._botoes:
            self.addButton(_SB.Ok)
        area = area_de(self._pai)
        if area is None:
            self._na_caixa_do_windows()
            return
        # um aviso de resultado por área: o novo substitui o anterior, em
        # vez de empilhar véus
        anterior = getattr(area, "_aviso_solto", None)
        if anterior is not None and not sip.isdeleted(anterior):
            anterior._fechar_veu()
        area._aviso_solto = self
        self._montar(area)

    def _na_caixa_do_windows(self):
        cx = QMessageBox(self._icone, self._titulo, self._texto,
                         _SB.NoButton, self._pai)
        cx.setTextFormat(self._formato)
        if self._informativo:
            cx.setInformativeText(self._informativo)
        if self._detalhe:
            cx.setDetailedText(self._detalhe)
        equivalentes = {cx.addButton(b.text(), p): b
                        for b, p, _s in self._botoes}
        cx.exec()
        self._clicado = equivalentes.get(cx.clickedButton(),
                                         self._botao_de_saida())
        return self._resultado()

    # ----------------------------------------------------------- desenho
    def _montar(self, area):
        veu = Veu(area, self)
        self._veu = veu
        self.setParent(veu)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(E["6"], E["4"], E["6"], E["4"])
        lay.setSpacing(E["3"])
        titulo = QLabel(self._titulo)
        self._lbl_titulo = titulo
        titulo.setProperty("role", "cartaoNome")
        titulo.setWordWrap(True)
        papel = _PAPEL_DO_ICONE.get(self._icone)
        if papel:
            titulo.setProperty("role", papel)
        lay.addWidget(titulo)
        # o texto rola dentro do cartão quando não cabe: nunca corta nem
        # empurra os botões para fora da tela
        corpo = QWidget()
        corpo.setProperty("role", "campo")
        vc = QVBoxLayout(corpo)
        vc.setContentsMargins(0, 0, 0, 0)
        vc.setSpacing(E["2"])
        for texto in (self._texto, self._informativo, self._detalhe):
            if not texto:
                continue
            lbl = QLabel(texto)
            lbl.setWordWrap(True)
            lbl.setTextFormat(self._formato)
            lbl.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse)
            vc.addWidget(lbl)
        rolagem = QScrollArea()
        rolagem.setProperty("role", "campo")
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolagem.viewport().setAutoFillBackground(False)
        rolagem.setWidget(corpo)
        self._rolagem = rolagem
        lay.addWidget(rolagem, 1)
        linha = QHBoxLayout()
        linha.setSpacing(E["2"])
        linha.addStretch(1)
        for b, _p, _s in self._botoes:
            linha.addWidget(b)
        lay.addLayout(linha)
        if self._padrao is None:
            self._padrao = next((b for b, p, _s in self._botoes
                                 if p not in _SAIDA
                                 and p != _PAPEL.DestructiveRole),
                                self._botoes[0][0])
        from sped_tables.interface.comum import definir_papel
        definir_papel(self._padrao, "accent")
        veu.ajustar()
        self.show()          # o setParent esconde
        veu.show()
        veu.raise_()
        self._padrao.setFocus(Qt.FocusReason.OtherFocusReason)

    def altura_para(self, largura):
        """O que não rola (título, botões, margens) mais o texto inteiro na
        largura do cartão; não cabendo na área, o véu corta e o texto rola."""
        lay = self.layout()
        m = lay.contentsMargins()
        interno = largura - m.left() - m.right()
        fixo = lay.totalSizeHint().height() - self._rolagem.sizeHint().height()
        fixo += max(0, self._lbl_titulo.heightForWidth(interno)
                    - self._lbl_titulo.sizeHint().height())
        texto = self._rolagem.widget().layout().totalHeightForWidth(interno)
        if texto < 0:
            texto = self._rolagem.widget().sizeHint().height()
        return fixo + texto

    def _fechar_veu(self):
        veu = getattr(self, "_veu", None)
        if veu is not None:
            self._veu = None
            if not sip.isdeleted(veu):      # a área pode ter ido junto
                veu.hide()
                veu.deleteLater()

    def dispensar(self):
        saida = self._botao_de_saida()
        if saida is None:
            return False
        self._responder(saida)
        return True

    def tecla(self, evento):
        if evento.key() == Qt.Key.Key_Escape:
            self.dispensar()
            return True
        if evento.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            foco = QApplication.focusWidget()
            alvo = foco if foco in self.buttons() else self._padrao
            if alvo is not None:
                self._responder(alvo)
            return True
        return False


class Veu(QWidget):
    """O fundo translúcido sobre a área: segura o clique dela e centraliza
    o cartão, com largura e altura que cabem na área."""

    def __init__(self, area, caixa):
        super().__init__(area)
        self.setObjectName("veuAviso")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.caixa = caixa
        self.area = area
        area.installEventFilter(self)

    def ajustar(self):
        self.setGeometry(self.area.rect())
        largura = max(1, min(LARGURA_MAX, self.width() - 2 * E["4"]))
        alt = min(self.caixa.altura_para(largura),
                  max(1, self.height() - 2 * E["4"]))
        self.caixa.setGeometry((self.width() - largura) // 2,
                               (self.height() - alt) // 2, largura, alt)

    def eventFilter(self, obj, evento):
        if obj is self.area and evento.type() == QEvent.Type.Resize:
            self.ajustar()
        return False

    def keyPressEvent(self, evento):
        if not self.caixa.tecla(evento):
            super().keyPressEvent(evento)

    def mousePressEvent(self, evento):
        evento.accept()                  # o clique fica no véu


def _estatico(icone, botoes_padrao, padrao_padrao):
    def chamar(pai, titulo, texto, botoes=None, padrao=None):
        cx = Caixa(icone, titulo, texto,
                   botoes_padrao if botoes is None else botoes, pai)
        padrao = padrao_padrao if padrao is None else padrao
        if padrao is not None and cx.button(padrao) is not None:
            cx.setDefaultButton(padrao)
        return cx.exec()
    return staticmethod(chamar)


Caixa.question = _estatico(QMessageBox.Icon.Question,
                           _SB.Yes | _SB.No, None)
Caixa.warning = _estatico(QMessageBox.Icon.Warning, _SB.Ok, None)
Caixa.critical = _estatico(QMessageBox.Icon.Critical, _SB.Ok, None)
Caixa.information = _estatico(QMessageBox.Icon.Information, _SB.Ok, None)


# ======================================================== a guarda de entrada
_ENTRADA = {QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease,
            QEvent.Type.MouseButtonDblClick, QEvent.Type.KeyPress,
            QEvent.Type.KeyRelease, QEvent.Type.Wheel,
            QEvent.Type.Shortcut, QEvent.Type.ShortcutOverride}
_MOUSE = {QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease,
          QEvent.Type.MouseButtonDblClick}


def _dentro(cartao, w):
    """`w` é o cartão ou está nele — atravessando as janelinhas de dentro
    dele (a lista de uma caixa de escolha é uma janela à parte)."""
    while w is not None:
        if w is cartao:
            return True
        w = w.parentWidget()
    return False


def _na_barra_de_titulo(w):
    while isinstance(w, QWidget):
        if isinstance(w, BarraTitulo):
            return True
        w = w.parentWidget()
    return False


class _Guarda(QObject):
    """Enquanto há pergunta ou andamento à espera, **só o cartão de cima**
    recebe mouse, teclado e atalho — como a caixa modal fazia. Sem isto o
    Tab levava o foco para baixo do véu e Ctrl+O abria outro arquivo com a
    pergunta sem resposta; e uma pergunta aberta durante o andamento ficava
    surda, porque o filtro do andamento engolia os cliques dela.

    Os cartões formam uma pilha (`_PILHA`): o de cima é o que responde; a
    tecla dirigida para fora dele vai para a `tecla()` dele (Esc, Enter).

    O clique e a tecla de verdade passam pelo filtro **duas vezes**: o
    Windows os entrega à `QWindow`, e é ela que os repassa ao widget. A
    primeira passagem não diz a quem o evento vai: barrá-la deixava surdo o
    próprio cartão. Quem decide é a segunda, a do widget.

    Os botões da barra de título (minimizar, maximizar, fechar) são da
    janela, não do conteúdo, e continuam valendo (ver `dispensar`)."""

    def eventFilter(self, obj, evento):
        if not _PILHA:
            return False
        tipo = evento.type()
        topo = _PILHA[-1]
        if tipo == QEvent.Type.FocusIn and isinstance(obj, QWidget) \
                and not _dentro(topo, obj) and obj.isWindow() is False:
            # o foco não sai do cartão (Tab, clique programático): volta
            # depois que o Qt terminar a troca em curso
            QTimer.singleShot(0, lambda t=topo: _devolver_foco(t))
            return False
        if tipo not in _ENTRADA:
            return False
        if isinstance(obj, QWindow):
            return False
        if isinstance(obj, QWidget) and _dentro(topo, obj):
            return False
        if tipo in _MOUSE and _na_barra_de_titulo(obj):
            return False
        if tipo == QEvent.Type.KeyPress and not evento.isAutoRepeat():
            topo.tecla(evento)
        return True


def _devolver_foco(cartao):
    if sip.isdeleted(cartao) or not _PILHA or _PILHA[-1] is not cartao:
        return
    foco = QApplication.focusWidget()
    if foco is not None and _dentro(cartao, foco):
        return
    alvo = cartao.focusWidget()
    if alvo is None or not _dentro(cartao, alvo):
        alvo = getattr(cartao, "_padrao", None) or cartao
    alvo.setFocus(Qt.FocusReason.OtherFocusReason)


_PILHA = []
_GUARDA = []


def segurar(cartao):
    """Põe `cartao` no topo da pilha da guarda (instala o filtro no
    primeiro)."""
    if not _GUARDA:
        _GUARDA.append(_Guarda())
        QApplication.instance().installEventFilter(_GUARDA[0])
    _PILHA.append(cartao)
    # o foco entra no cartão (o widget que o tinha antes pode continuar
    # com ele, se a janela não estava ativa quando o cartão nasceu)
    QTimer.singleShot(0, lambda c=cartao: _devolver_foco(c))


def soltar(cartao):
    """Tira `cartao` da pilha; vazia, o filtro sai."""
    if cartao in _PILHA:
        _PILHA.remove(cartao)
    if not _PILHA and _GUARDA:
        QApplication.instance().removeEventFilter(_GUARDA.pop())


def esperando():
    """Há pergunta ou andamento segurando a janela?"""
    return bool(_PILHA)


def dispensar():
    """Responde ao cartão de cima como quem cancela. Devolve se quem fecha
    a janela pode tentar de novo: o andamento só recebe o pedido de
    cancelar, e a pergunta sem saída precisa de resposta."""
    return _PILHA[-1].dispensar()


# ================================================================ andamento
class Progresso(QFrame):
    """A barra de andamento embutida, com a API que o programa usava da
    `QProgressDialog`: `setLabelText`, `setMaximum`, `setValue`,
    `wasCanceled`, `show`, `close`. Esc ou o botão cancelam."""

    def __init__(self, texto, rotulo_cancelar, minimo, maximo, pai=None):
        super().__init__(None)
        self._pai = pai
        self._titulo = ""
        self._cancelado = False
        self._nativo = None
        self._veu = None
        self.setProperty("role", "avisoEmbutido")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(E["6"], E["4"], E["6"], E["4"])
        lay.setSpacing(E["3"])
        self._lbl_titulo = QLabel()
        self._lbl_titulo.setProperty("role", "cartaoNome")
        self._lbl_titulo.setWordWrap(True)
        lay.addWidget(self._lbl_titulo)
        self._lbl_texto = QLabel(texto)
        self._lbl_texto.setWordWrap(True)
        lay.addWidget(self._lbl_texto)
        self._barra = QProgressBar()
        self._barra.setRange(minimo, maximo)
        self._barra.setTextVisible(False)
        lay.addWidget(self._barra)
        linha = QHBoxLayout()
        linha.addStretch(1)
        self._b_cancelar = QPushButton(rotulo_cancelar or "Cancelar")
        self._b_cancelar.clicked.connect(self.cancelar)
        linha.addWidget(self._b_cancelar)
        lay.addLayout(linha)

    # --------------------------------------- a API da QProgressDialog
    def setWindowTitle(self, titulo):
        self._titulo = titulo
        self._lbl_titulo.setText(titulo)
        self._lbl_titulo.setVisible(bool(titulo))
        if self._nativo is not None:
            self._nativo.setWindowTitle(titulo)

    def setLabelText(self, texto):
        self._lbl_texto.setText(texto)
        if self._nativo is not None:
            self._nativo.setLabelText(texto)

    def setMaximum(self, n):
        self._barra.setMaximum(n)
        if self._nativo is not None:
            self._nativo.setMaximum(n)

    def setValue(self, n):
        self._barra.setValue(n)
        if self._nativo is not None:
            self._nativo.setValue(n)

    def setWindowModality(self, _modo):
        pass                    # sempre segura a janela (_Guarda)

    def setMinimumDuration(self, _ms):
        pass

    def setAutoReset(self, _sim):
        pass

    def wasCanceled(self):
        """Lido também da thread do trabalho: só um bool."""
        return self._cancelado

    def cancelar(self):
        self._cancelado = True
        self._b_cancelar.setEnabled(False)
        self._lbl_texto.setText("Cancelando…")

    def show(self):
        area = area_de(self._pai)
        if area is None:
            nativo = QProgressDialog(self._lbl_texto.text(),
                                     self._b_cancelar.text(),
                                     self._barra.minimum(),
                                     self._barra.maximum(), self._pai)
            nativo.setWindowTitle(self._titulo)
            nativo.setWindowModality(Qt.WindowModality.ApplicationModal)
            nativo.setMinimumDuration(0)
            nativo.setAutoReset(False)
            nativo.canceled.connect(self.cancelar)
            self._nativo = nativo
            nativo.show()
            return
        self._veu = Veu(area, self)
        self.setParent(self._veu)
        self._veu.ajustar()
        super().show()
        self._veu.show()
        self._veu.raise_()
        segurar(self)
        self._b_cancelar.setFocus(Qt.FocusReason.OtherFocusReason)

    def close(self):
        soltar(self)
        if self._nativo is not None:
            self._nativo.close()
            self._nativo = None
        veu, self._veu = self._veu, None
        if veu is not None and not sip.isdeleted(veu):
            veu.hide()
            veu.deleteLater()
        return True

    def altura_para(self, largura):
        return self.layout().totalHeightForWidth(largura)

    def dispensar(self):
        self.cancelar()
        return False

    def tecla(self, evento):
        if evento.key() == Qt.Key.Key_Escape:
            self.cancelar()
            return True
        return False


# ======================================================= diálogo pequeno
class _CartaoDialogo(QFrame):
    """O cartão do véu com um diálogo dentro, o título em cima."""

    def __init__(self, dlg):
        super().__init__(None)
        self.dlg = dlg
        self.setProperty("role", "avisoEmbutido")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(E["6"], E["4"], E["6"], E["4"])
        lay.setSpacing(E["2"])
        titulo = QLabel(dlg.windowTitle())
        titulo.setProperty("role", "cartaoNome")
        titulo.setWordWrap(True)
        titulo.setVisible(bool(dlg.windowTitle()))
        lay.addWidget(titulo)
        dlg.setParent(self, Qt.WindowType.Widget)
        lay.addWidget(dlg, 1)

    def altura_para(self, largura):
        alt = self.layout().totalHeightForWidth(largura)
        return alt if alt > 0 else self.layout().totalSizeHint().height()

    def dispensar(self):
        self.dlg.reject()
        return True

    def tecla(self, evento):
        return False


def executar(dlg, pai=None):
    """O `exec()` de um diálogo pequeno, dentro do véu da área de quem
    pediu. Devolve o código do diálogo (`Accepted`/`Rejected`); a área
    sumindo no meio, `Rejected`."""
    area = area_de(pai if pai is not None else dlg.parentWidget())
    if area is None:
        return dlg.exec()
    dlg.setProperty("embutido", True)       # não pinta a moldura no cartão
    cartao = _CartaoDialogo(dlg)
    veu = Veu(area, cartao)
    cartao.setParent(veu)
    laco = QEventLoop()
    dlg.finished.connect(laco.quit)
    area.destroyed.connect(laco.quit)
    veu.destroyed.connect(laco.quit)
    veu.ajustar()
    cartao.show()
    dlg.show()
    veu.show()
    veu.raise_()
    dlg.setFocus(Qt.FocusReason.OtherFocusReason)
    segurar(cartao)
    try:
        if not dlg.isHidden() and not sip.isdeleted(dlg):
            laco.exec()
    finally:
        soltar(cartao)
    codigo = QDialog.DialogCode.Rejected
    if not sip.isdeleted(dlg):
        codigo = dlg.result()
        dlg.setParent(None)     # quem chamou ainda lê os campos dele
    if not sip.isdeleted(veu):
        veu.hide()
        veu.deleteLater()
    return codigo


class Pergunta:
    """`getItem` e `getText` da `QInputDialog`, embutidos."""

    @staticmethod
    def getItem(pai, titulo, rotulo, itens, atual=0, editavel=False):
        dlg = QInputDialog()
        dlg.setWindowTitle(titulo)
        dlg.setLabelText(rotulo)
        dlg.setComboBoxItems(list(itens))
        dlg.setComboBoxEditable(editavel)
        if itens:
            dlg.setTextValue(list(itens)[atual])
        dlg.setOkButtonText("OK")
        dlg.setCancelButtonText("Cancelar")
        ok = executar(dlg, pai) == QDialog.DialogCode.Accepted
        return (dlg.textValue() if ok else ""), ok

    @staticmethod
    def getText(pai, titulo, rotulo, texto=""):
        dlg = QInputDialog()
        dlg.setWindowTitle(titulo)
        dlg.setLabelText(rotulo)
        dlg.setTextValue(texto)
        dlg.setOkButtonText("OK")
        dlg.setCancelButtonText("Cancelar")
        ok = executar(dlg, pai) == QDialog.DialogCode.Accepted
        return (dlg.textValue() if ok else ""), ok
