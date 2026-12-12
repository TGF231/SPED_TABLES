"""Leiaute em fluxo: os itens seguem lado a lado e quebram para a linha de
baixo quando a largura acaba, como palavras num parágrafo.

Serve para grupos de botões de tamanho variado dentro de uma área com
rolagem só vertical: a altura acompanha a largura (``heightForWidth``), e
nada força a barra de rolagem horizontal — que a pessoa pediu para não
existir.
"""

from PyQt6.QtCore import QPoint, QRect, QSize, Qt
from PyQt6.QtWidgets import QLayout


class LeiauteFluxo(QLayout):
    def __init__(self, parent=None, espaco=0):
        super().__init__(parent)
        self._itens = []
        self._espaco = espaco

    # ------------------------------------------------- contrato do QLayout
    def addItem(self, item):
        self._itens.append(item)

    def count(self):
        return len(self._itens)

    def itemAt(self, i):
        return self._itens[i] if 0 <= i < len(self._itens) else None

    def takeAt(self, i):
        return self._itens.pop(i) if 0 <= i < len(self._itens) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, largura):
        return self._arrumar(QRect(0, 0, largura, 0), so_medir=True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._arrumar(rect, so_medir=False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        # só a altura de um item: a largura nunca empurra a área para os
        # lados (item mais largo que a linha é encolhido em _arrumar)
        alt = max((i.minimumSize().height() for i in self._itens), default=0)
        m = self.contentsMargins()
        return QSize(m.left() + m.right(), alt + m.top() + m.bottom())

    # ------------------------------------------------------------- arranjo
    def _arrumar(self, rect, so_medir):
        m = self.contentsMargins()
        area = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, alt_linha = area.x(), area.y(), 0
        for item in self._itens:
            dica = item.sizeHint()
            if dica.width() > area.width():
                dica.setWidth(max(area.width(), 0))
            if x > area.x() and x + dica.width() > area.right() + 1:
                x = area.x()
                y += alt_linha + self._espaco
                alt_linha = 0
            if not so_medir:
                item.setGeometry(QRect(QPoint(x, y), dica))
            x += dica.width() + self._espaco
            alt_linha = max(alt_linha, dica.height())
        return y + alt_linha - rect.y() + m.bottom()
