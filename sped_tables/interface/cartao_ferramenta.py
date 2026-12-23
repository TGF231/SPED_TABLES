# -*- coding: utf-8 -*-
"""O cartão de uma ferramenta na tela das ferramentas.

Um `QFrame` com o papel `cartaoFerramenta` (a camada e o raio do cartão do
MegUI, sem contorno nem sombra) e o nome da ferramenta. O hover só troca o
tom e o foco ganha o anel: nada se move (MegUI 3, lei 6). Clique com o botão esquerdo, Enter
ou Espaço emitem `clicado` — o cartão recebe foco pelo Tab como um botão.
"""

from PyQt6.QtCore import QEvent, Qt, pyqtSignal
from PyQt6.QtWidgets import QFrame, QLabel, QVBoxLayout

from sped_tables.interface import tema_tokens as megui
from sped_tables.interface.comum import definir_papel

E = megui.ESPACO
_TECLAS = (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space)
# abaixo disto o cartão encolhe a margem e a letra, e a marca do destino é
# só a seta, no canto de baixo
ALTURA_COMPACTA = 96
_SETA = "↗"
# o nome pode quebrar depois da barra ("PIS/COFINS"): largura zero, só no
# texto exibido
_QUEBRA = chr(0x200B)


class CartaoFerramenta(QFrame):
    """`destino` é o outro SPED, quando a ferramenta mora nele ("EFD
    Contribuições"): o cartão leva a marca ↗. O tamanho vem de quem arruma
    a tela (`definir_tamanho`)."""

    clicado = pyqtSignal()
    # o Qt já chama `changeEvent` de dentro do construtor da base
    _medidas = None

    def __init__(self, rotulo, dica="", destino="", parent=None):
        super().__init__(parent)
        self.setProperty("role", "cartaoFerramenta")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.destino = destino
        self._compacto = False
        self._medidas = {}      # o que já se mediu, por forma e largura
        nome_acessivel = rotulo
        if destino:
            abre = "Abre o %s" % destino
            dica += "<p>%s</p>" % abre
            nome_acessivel = "%s. %s" % (rotulo, abre)
        if dica:
            self.setToolTip(dica)
        self.setAccessibleName(nome_acessivel)
        v = QVBoxLayout(self)
        v.setSpacing(E["meio"])
        self.lbl_nome = QLabel(rotulo.replace("/", "/" + _QUEBRA))
        self.lbl_nome.setProperty("role", "cartaoNome")
        self.lbl_nome.setWordWrap(True)
        v.addWidget(self.lbl_nome)
        v.addStretch(1)
        # fora do leiaute: fica na folga que a margem de baixo reserva
        self.lbl_destino = QLabel(self)
        self.lbl_destino.setProperty("role", "destino")
        self.lbl_destino.setVisible(bool(destino))
        self._margem()
        self._marcar_destino()

    def click(self):
        """Como o de um botão: aciona o cartão (atalhos e testes)."""
        if self.isEnabled():
            self.clicado.emit()

    # ------------------------------------------------------------- medidas
    def _folga(self, compacto):
        return E["2"] if compacto else E["3"]

    def _reserva(self, compacto):
        """Altura a mais, embaixo do nome, para a marca do destino. No
        cartão pequeno ela também usa a margem de baixo."""
        if not self.destino:
            return 0
        if compacto:
            return E["2"]
        self.lbl_destino.ensurePolished()
        return E["meio"] + self.lbl_destino.sizeHint().height()

    def _margem(self):
        m = self._folga(self._compacto)
        self.layout().setContentsMargins(
            m, m, m, m + self._reserva(self._compacto))

    def _bordas(self, compacto):
        """Margens e o contorno da folha de estilo, dos dois lados."""
        self.ensurePolished()
        return 2 * (self._folga(compacto) + self.frameWidth())

    def _vestir(self, compacto):
        """Deixa o nome com a letra da forma."""
        papel = "cartaoNomeCompacto" if compacto else "cartaoNome"
        if self.lbl_nome.property("role") != papel:
            definir_papel(self.lbl_nome, papel)
        self.lbl_nome.ensurePolished()

    def _medir(self, compacto, largura, conta):
        """`conta()` com o nome na letra da forma, guardada: a tela pergunta
        os mesmos tamanhos a cada redimensionamento, e trocar o papel repole
        o rótulo. O cartão fica como estava."""
        chave = (compacto, largura)
        if chave not in self._medidas:
            self._vestir(compacto)
            self._medidas[chave] = conta()
            self._vestir(self._compacto)
        return self._medidas[chave]

    def largura_minima(self, compacto):
        """A menor largura em que a palavra mais comprida cabe inteira."""
        return self._medir(compacto, None, lambda: (
            self.lbl_nome.minimumSizeHint().width()
            + self._bordas(compacto)))

    def altura_para(self, largura, compacto=None):
        """A altura que o nome (e a marca) pedem numa largura. `compacto`
        None: a forma compacta se ela bastar abaixo de `ALTURA_COMPACTA`."""
        if compacto is None:
            baixa = self.altura_para(largura, True)
            if baixa < ALTURA_COMPACTA:
                return baixa
            compacto = False

        def conta():
            bordas = self._bordas(compacto)
            return (self.lbl_nome.heightForWidth(largura - bordas) + bordas
                    + self._reserva(compacto))
        return self._medir(compacto, largura, conta)

    def changeEvent(self, evento):
        # outra fonte, folha ou escala: as medidas guardadas não valem mais
        if self._medidas is not None and evento.type() in (
                QEvent.Type.FontChange, QEvent.Type.StyleChange,
                QEvent.Type.DevicePixelRatioChange):
            self._medidas.clear()
        super().changeEvent(evento)

    def definir_tamanho(self, largura_minima, altura, compacto=None):
        self._compacto = (altura < ALTURA_COMPACTA if compacto is None
                          else compacto)
        self._vestir(self._compacto)
        self._margem()
        self.setMinimumWidth(largura_minima)
        self.setFixedHeight(altura)
        self._marcar_destino()

    def _marcar_destino(self):
        """"↗ EFD …", ou só a seta quando o cartão é pequeno ou o nome do
        destino não cabe (ele fica na dica)."""
        if not self.destino:
            return
        inteiro = "%s %s" % (_SETA, self.destino)
        lado = self._folga(self._compacto) + self.frameWidth()
        util = self.width() - 2 * lado
        cabe = (not self._compacto and
                self.lbl_destino.fontMetrics().horizontalAdvance(inteiro)
                <= util)
        self.lbl_destino.setText(inteiro if cabe else _SETA)
        tamanho = self.lbl_destino.sizeHint()
        # pequeno: no canto, mais perto da borda que o nome
        baixo = E["meio"] if self._compacto else lado
        x = lado if cabe else self.width() - lado - tamanho.width()
        self.lbl_destino.setGeometry(
            x, self.height() - baixo - tamanho.height(),
            tamanho.width(), tamanho.height())

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._marcar_destino()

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
