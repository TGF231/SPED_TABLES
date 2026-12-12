# -*- coding: utf-8 -*-
"""O cartão de uma ferramenta na tela do Quick Support.

Um `QFrame` com o papel `cartaoFerramenta` (o mesmo fundo, borda e raio do
cartão do MegUI) e o nome da ferramenta. Clique com o botão esquerdo, Enter
ou Espaço emitem `clicado` — o cartão recebe foco pelo Tab como um botão.
"""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QFrame, QLabel, QVBoxLayout

from sped_tables.interface import tema_tokens as megui

E = megui.ESPACO
_TECLAS = (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space)


class CartaoFerramenta(QFrame):
    LARGURA = megui.LAYOUT["painelContexto"]["min"]
    ALTURA = 2 * megui.DENSIDADES["normal"]["alturaControle"]

    clicado = pyqtSignal()

    def __init__(self, rotulo, dica="", parent=None):
        super().__init__(parent)
        self.setProperty("role", "cartaoFerramenta")
        self.setFixedWidth(self.LARGURA)
        self.setMinimumHeight(self.ALTURA)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        if dica:
            self.setToolTip(dica)
        v = QVBoxLayout(self)
        v.setContentsMargins(E["4"], E["4"], E["4"], E["4"])
        self.lbl_nome = QLabel(rotulo)
        self.lbl_nome.setProperty("role", "cartaoNome")
        self.lbl_nome.setWordWrap(True)
        v.addWidget(self.lbl_nome)
        v.addStretch(1)

    def altura_do_conteudo(self):
        """A altura que o nome pede na largura real do cartão (o sizeHint
        do rótulo com quebra de linha usa uma largura de palpite)."""
        self.ensurePolished()
        self.lbl_nome.ensurePolished()
        m = self.layout().contentsMargins()
        largura = self.LARGURA - m.left() - m.right()
        return max(self.ALTURA, self.lbl_nome.heightForWidth(largura)
                   + m.top() + m.bottom())

    def mouseReleaseEvent(self, evento):
        if evento.button() == Qt.MouseButton.LeftButton \
                and self.rect().contains(evento.position().toPoint()) \
                and self.isEnabled():
            self.clicado.emit()
            evento.accept()
            return
        super().mouseReleaseEvent(evento)

    def keyPressEvent(self, evento):
        # tecla segurada não repete a ferramenta (recálculo sem diálogo)
        if evento.key() in _TECLAS and evento.isAutoRepeat():
            evento.accept()
            return
        if evento.key() in _TECLAS and self.isEnabled():
            self.clicado.emit()
            evento.accept()
            return
        super().keyPressEvent(evento)
