# -*- coding: utf-8 -*-
"""Filtro e ordenação por coluna, como na planilha.

Cada coluna da grade tem um botão no cabeçalho. Ele abre uma lista com os
valores da coluna, cada um com a sua caixa de marcar, uma pesquisa e as
duas ordenações — o filtro automático do Excel. O cabeçalho só **desenha** o
botão e avisa do clique; quem filtra e ordena é a grade
(`MasterDetailWidget`), que já decide quais registros mostra.

Filtrar e ordenar mexem só no que a grade **mostra**: a ordem e o conteúdo
do arquivo não mudam.
"""

from PyQt6.QtCore import QPointF, QRect, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QHeaderView, QLineEdit,
                             QListWidget, QListWidgetItem, QPushButton,
                             QVBoxLayout)

from sped_tables.interface import tema
from sped_tables.interface import tema_tokens as megui
from sped_tables.interface.comum import _num_celula

VAZIAS = "(Vazias)"
TUDO = "(Selecionar tudo)"


def chave_de_ordem(texto):
    """Ordena número como número e o resto como texto, com os vazios no
    fim: `2` vem antes de `10`, e `1.234,56` é comparado pelo valor."""
    texto = (texto or "").strip()
    if not texto:
        return (2, 0, "")
    numero = _num_celula(texto)
    if numero is not None:
        return (0, numero, "")
    return (1, 0, texto.lower())


def valores_distintos(textos):
    """Os valores da coluna, sem repetição, na ordem do filtro."""
    return sorted({(t or "").strip() for t in textos}, key=chave_de_ordem)


class CabecalhoFiltro(QHeaderView):
    """O cabeçalho da grade com um botão de filtro em cada coluna.

    Clicar no botão emite `botao(coluna)`; clicar no resto do cabeçalho
    seleciona a coluna, como sempre. O botão muda quando a coluna está
    filtrada ou ordenada: fica com o fundo e o contorno de seleção, e a seta
    aponta o sentido da ordenação.
    """

    botao = pyqtSignal(int)
    LADO = megui.ESPACO["4"]
    MARGEM = megui.ESPACO["1"]
    # o que a coluna precisa a mais de largura para o botão não cobrir o nome
    FOLGA = LADO + MARGEM

    def __init__(self, pai=None):
        super().__init__(Qt.Orientation.Horizontal, pai)
        self.setSectionsClickable(True)
        self.setHighlightSections(True)
        self._filtradas = set()
        self._ordem = None            # (coluna, crescente)
        self._pressionada = None

    def definir_estado(self, filtradas, ordem):
        self._filtradas, self._ordem = set(filtradas), ordem
        self.viewport().update()

    def _area(self, coluna):
        x = self.sectionViewportPosition(coluna)
        largura = self.sectionSize(coluna)
        return QRect(x + largura - self.LADO - self.MARGEM,
                     (self.height() - self.LADO) // 2, self.LADO, self.LADO)

    def _coluna_do_botao(self, pos):
        coluna = self.logicalIndexAt(pos)
        if coluna >= 0 and self._area(coluna).contains(pos):
            return coluna
        return None

    def paintSection(self, painter, rect, coluna):
        painter.save()
        super().paintSection(painter, rect, coluna)
        painter.restore()
        if rect.width() < 2 * self.FOLGA:
            return                    # coluna estreita demais: só o nome
        pal = tema.atual()
        area = self._area(coluna)
        ordenada = self._ordem is not None and self._ordem[0] == coluna
        ativa = ordenada or coluna in self._filtradas
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if ativa:
            painter.setPen(QPen(QColor(pal.accent_linha), 1))
            painter.setBrush(QColor(pal.accent_soft))
            painter.drawRoundedRect(area.adjusted(0, 0, -1, -1),
                                    tema.RAIO_MARCA, tema.RAIO_MARCA)
        caneta = QPen(QColor(pal.accent_linha if ativa else pal.ink_2))
        caneta.setWidthF(1.6)
        caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
        caneta.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(caneta)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        # a seta aponta para cima só na ordenação crescente
        cima = ordenada and self._ordem[1]
        topo, base = (0.62, 0.38) if cima else (0.38, 0.62)
        painter.drawPolyline(QPolygonF([
            QPointF(area.x() + area.width() * x, area.y() + area.height() * y)
            for x, y in ((0.28, topo), (0.50, base), (0.72, topo))]))
        painter.restore()

    def mousePressEvent(self, evento):
        if evento.button() == Qt.MouseButton.LeftButton:
            self._pressionada = self._coluna_do_botao(evento.position().toPoint())
            if self._pressionada is not None:
                return                # o clique é do botão, não da coluna
        super().mousePressEvent(evento)

    def mouseReleaseEvent(self, evento):
        pressionada, self._pressionada = self._pressionada, None
        if pressionada is not None:
            if self._coluna_do_botao(evento.position().toPoint()) == pressionada:
                self.botao.emit(pressionada)
            return
        super().mouseReleaseEvent(evento)


class PopupFiltro(QFrame):
    """A lista que o botão do cabeçalho abre: ordenar, pesquisar e marcar
    os valores que ficam à vista.

    `valores` são os distintos da coluna; `marcados` os que o filtro atual
    deixa passar (`None` = todos). Ao confirmar emite `filtrar(conjunto)` —
    `None` quando tudo ficou marcado, isto é, sem filtro. `ordenar(True)` é
    crescente, `ordenar(False)` decrescente e `ordenar(None)` desfaz.
    """

    filtrar = pyqtSignal(object)
    ordenar = pyqtSignal(object)

    def __init__(self, coluna, valores, marcados=None, ordem=None, pai=None):
        super().__init__(pai, Qt.WindowType.Popup)
        self.setProperty("role", "popup")
        self._valores = list(valores)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(*[megui.ESPACO["2"]] * 4)
        lay.setSpacing(megui.ESPACO["1"])

        self.b_crescente = QPushButton("Ordenar crescente")
        self.b_decrescente = QPushButton("Ordenar decrescente")
        self.b_sem_ordem = QPushButton("Desfazer a ordenação")
        self.b_sem_ordem.setEnabled(ordem is not None)
        for botao, sentido in ((self.b_crescente, True),
                               (self.b_decrescente, False),
                               (self.b_sem_ordem, None)):
            botao.clicked.connect(
                lambda _c=False, s=sentido: self._ordenar(s))
            lay.addWidget(botao)

        divisor = QFrame()
        divisor.setProperty("role", "divisor")
        divisor.setFixedHeight(1)
        lay.addWidget(divisor)

        self.pesquisa = QLineEdit()
        self.pesquisa.setPlaceholderText("Pesquisar em %s" % coluna)
        self.pesquisa.setClearButtonEnabled(True)
        self.pesquisa.textChanged.connect(self._pesquisar)
        lay.addWidget(self.pesquisa)

        self.lista = QListWidget()
        self.lista.setUniformItemSizes(True)
        self._tudo = self._item(TUDO)
        for valor in self._valores:
            item = self._item(valor or VAZIAS)
            item.setData(Qt.ItemDataRole.UserRole, valor)
            item.setCheckState(
                Qt.CheckState.Checked if marcados is None or valor in marcados
                else Qt.CheckState.Unchecked)
        self._acertar_tudo()
        self.lista.itemChanged.connect(self._mudou)
        lay.addWidget(self.lista, 1)

        rodape = QHBoxLayout()
        self.b_limpar = QPushButton("Limpar filtro")
        self.b_limpar.setEnabled(marcados is not None)
        self.b_limpar.clicked.connect(lambda _c=False: self._confirmar(None))
        self.b_ok = QPushButton("OK")
        self.b_ok.setProperty("role", "accent")
        self.b_ok.clicked.connect(lambda _c=False: self.confirmar())
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(lambda _c=False: self.close())
        rodape.addWidget(self.b_limpar)
        rodape.addStretch(1)
        rodape.addWidget(self.b_ok)
        rodape.addWidget(cancelar)
        lay.addLayout(rodape)
        self.resize(megui.LAYOUT["painelContexto"]["min"],
                    megui.LAYOUT["painelContexto"]["max"])

    def _item(self, texto):
        item = QListWidgetItem(texto, self.lista)
        item.setFlags(Qt.ItemFlag.ItemIsEnabled
                      | Qt.ItemFlag.ItemIsUserCheckable)
        item.setCheckState(Qt.CheckState.Checked)
        return item

    def _itens(self, so_visiveis=True):
        for i in range(1, self.lista.count()):
            item = self.lista.item(i)
            if not so_visiveis or not item.isHidden():
                yield item

    def _pesquisar(self, texto):
        alvo = (texto or "").strip().lower()
        for item in self._itens(so_visiveis=False):
            item.setHidden(bool(alvo) and alvo not in item.text().lower())
        self._acertar_tudo()

    def _acertar_tudo(self):
        """A caixa "(Selecionar tudo)" resume as que estão à vista."""
        estados = {item.checkState() for item in self._itens()}
        self.lista.blockSignals(True)
        self._tudo.setCheckState(
            Qt.CheckState.Checked if estados == {Qt.CheckState.Checked}
            else Qt.CheckState.Unchecked if estados <= {Qt.CheckState.Unchecked}
            else Qt.CheckState.PartiallyChecked)
        self.lista.blockSignals(False)

    def _mudou(self, item):
        if item is self._tudo:
            self.lista.blockSignals(True)
            for outro in self._itens():
                outro.setCheckState(item.checkState())
            self.lista.blockSignals(False)
        else:
            self._acertar_tudo()
        self.b_ok.setEnabled(self.marcados() != set())

    def marcados(self):
        """Os valores marcados entre os que estão à vista."""
        return {item.data(Qt.ItemDataRole.UserRole) for item in self._itens()
                if item.checkState() == Qt.CheckState.Checked}

    def confirmar(self):
        marcados = self.marcados()
        if not marcados:
            return                    # filtro que esconde tudo não se aplica
        self._confirmar(None if marcados == set(self._valores) else marcados)

    def _confirmar(self, marcados):
        self.filtrar.emit(marcados)
        self.close()

    def _ordenar(self, sentido):
        self.ordenar.emit(sentido)
        self.close()

    def keyPressEvent(self, evento):
        if evento.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.confirmar()
        else:
            super().keyPressEvent(evento)
