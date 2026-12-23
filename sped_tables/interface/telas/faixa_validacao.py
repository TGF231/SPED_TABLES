# -*- coding: utf-8 -*-
"""A faixa da validação, no alto da tela das ferramentas (spec 2026-12-23):
o resultado do diagnóstico em destaque e, ao lado, a etapa do assistente.
É horizontal e baixa: a altura que sobra é das ferramentas.

A faixa só apresenta: quem confere é o controlador, que lhe entrega os
números do mesmo diagnóstico que o assistente usa. O Quick Support não tem
assistente, e o diagnóstico ocupa a faixa toda.

Não cabendo os dois cartões lado a lado, o do assistente vai para baixo: a
faixa não pode impedir a janela de encolher.
"""

from PyQt6.QtCore import QEvent, QSize, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QBoxLayout, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
    QVBoxLayout, QWidget,
)

from sped_tables.interface import icones, tema
from sped_tables.interface import tema_tokens as megui
from sped_tables.interface.comum import cartao, definir_papel

E = megui.ESPACO


def _rotulo(papel):
    r = QLabel("")
    r.setProperty("role", papel)
    return r


class _Totais(QWidget):
    """Os totais: a frase (a ressalva, ou o estado sozinho), que quebra
    linha, e embaixo as contagens, cada uma com o seu papel de cor. `text()`
    é tudo numa frase só."""

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(E["meio"])
        self._frase = _rotulo("dica")
        self._frase.setWordWrap(True)
        v.addWidget(self._frase)
        self._contagens = QWidget()
        linha = QHBoxLayout(self._contagens)
        linha.setContentsMargins(0, 0, 0, 0)
        linha.setSpacing(E["2"])
        self._numeros = [_rotulo("dica") for _ in range(2)]
        linha.addWidget(self._numeros[0])
        linha.addWidget(QLabel("·"))
        linha.addWidget(self._numeros[1])
        linha.addStretch(1)
        v.addWidget(self._contagens)
        self._partes = []

    def definir(self, frase=None, contagens=()):
        """`frase`: `(texto, papel)` ou None; `contagens`: duas dessas, ou
        nenhuma."""
        self._partes = []
        if frase is not None:
            self._escrever(self._frase, *frase)
        self._frase.setVisible(frase is not None)
        for rotulo, parte in zip(self._numeros, contagens):
            self._escrever(rotulo, *parte)
        self._contagens.setVisible(bool(contagens))

    def _escrever(self, rotulo, texto, papel):
        rotulo.setText(texto)
        definir_papel(rotulo, papel)
        self._partes.append(rotulo)

    def quebra(self):
        """A frase divide a largura com os achados, para quebrar linha."""
        return not self._frase.isHidden()

    def partes(self):
        return list(self._partes)

    def text(self):
        return " · ".join(r.text() for r in self._partes)


class _Linha(QLabel):
    """Uma linha só: o que não cabe vira reticências, e o texto inteiro fica
    na dica."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTextFormat(Qt.TextFormat.PlainText)
        # a largura é a do cartão, não a do texto
        self.setSizePolicy(QSizePolicy.Policy.Ignored,
                           QSizePolicy.Policy.Fixed)

    def definir(self, texto):
        self.setToolTip(texto)
        self.cortar()

    def cortar(self):
        self.setText(self.fontMetrics().elidedText(
            self.toolTip(), Qt.TextElideMode.ElideRight,
            self.contentsRect().width()))

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self.cortar()

    def changeEvent(self, evento):
        super().changeEvent(evento)
        if evento.type() == QEvent.Type.FontChange:
            self.cortar()


class FaixaValidacao(QWidget):
    ver_diagnostico = pyqtSignal()
    tentar_de_novo = pyqtSignal()
    continuar = pyqtSignal()

    def __init__(self, com_assistente, parent=None):
        super().__init__(parent)
        # a folha dá aos números daqui o tom de texto (contraste no cartão)
        self.setObjectName("faixaValidacao")
        self._compacta = False
        self._falhou = False
        lay = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(E["3"])

        # a faixa não cresce: a altura que sobra é das ferramentas
        self.setSizePolicy(QSizePolicy.Policy.Preferred,
                           QSizePolicy.Policy.Maximum)

        # diagnóstico: título e totais, os principais e o botão
        self.cartao_diagnostico, self._h_diag = self._cartao()
        self.lbl_totais = _Totais()
        self.icone_diagnostico = QLabel()
        self._v_diag = self._coluna("Diagnóstico", self.lbl_totais,
                                    self.icone_diagnostico)
        self._h_diag.addLayout(self._v_diag)
        self.divisor = QFrame()
        self.divisor.setProperty("role", "divisorVertical")
        self._h_diag.addWidget(self.divisor)
        # sem achado a área continua ali, segurando o botão à direita
        area = self._area = QWidget()
        grade = QGridLayout(area)
        grade.setContentsMargins(0, 0, 0, 0)
        grade.setHorizontalSpacing(E["2"])
        grade.setVerticalSpacing(0)
        grade.setColumnStretch(1, 1)
        self.quantidades, self.linhas = [], []
        for i in range(3):
            qtd, linha = _rotulo("achadoErro"), _Linha()
            linha.setProperty("role", "achado")
            qtd.setAlignment(Qt.AlignmentFlag.AlignRight
                             | Qt.AlignmentFlag.AlignVCenter)
            grade.addWidget(qtd, i, 0)
            grade.addWidget(linha, i, 1)
            self.quantidades.append(qtd)
            self.linhas.append(linha)
        self._h_diag.addWidget(area, 1, Qt.AlignmentFlag.AlignVCenter)
        self.b_diagnostico = QPushButton("Ver diagnóstico")
        self.b_diagnostico.clicked.connect(self._acionar_diagnostico)
        self._h_diag.addWidget(self.b_diagnostico, 0,
                               Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(self.cartao_diagnostico, 2)

        # assistente: título e etapa, e o botão
        self.cartao_assistente, self._h_assistente = self._cartao()
        self.lbl_etapa = QLabel("")
        self.lbl_etapa.setWordWrap(True)
        self.icone_assistente = QLabel()
        self._v_assistente = self._coluna("Assistente de correção",
                                          self.lbl_etapa,
                                          self.icone_assistente)
        self._h_assistente.addLayout(self._v_assistente, 1)
        self.b_continuar = QPushButton("Continuar")
        self.b_continuar.setProperty("role", "accent")
        self.b_continuar.clicked.connect(lambda _m=False:
                                         self.continuar.emit())
        self._h_assistente.addWidget(self.b_continuar, 0,
                                     Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(self.cartao_assistente, 1)
        self.cartao_assistente.setVisible(com_assistente)

        self._ha_linhas = 0
        self._medir()
        self.desenhar_icones()
        self.conferindo()

    def _cartao(self):
        quadro = cartao(self)
        h = QHBoxLayout(quadro)
        h.setSpacing(E["4"])
        return quadro, h

    def desenhar_icones(self):
        """Os ícones dos títulos, na paleta em uso."""
        lado = E["4"]
        for rotulo, nome in ((self.icone_diagnostico, "diagnostico"),
                             (self.icone_assistente, "assistente")):
            rotulo.setPixmap(icones.icone(nome, tema.atual()).pixmap(
                lado, lado))

    def _coluna(self, titulo, conteudo, icone):
        v = QVBoxLayout()
        v.addStretch(1)
        nome = _rotulo("cartaoNome")
        nome.setText(titulo)
        cabeca = QHBoxLayout()
        cabeca.setSpacing(E["2"])
        cabeca.addWidget(icone)
        cabeca.addWidget(nome, 1)
        v.addLayout(cabeca)
        v.addWidget(conteudo)
        v.addStretch(1)
        return v

    def _medir(self):
        """Folgas do cartão: menores na forma compacta."""
        folga = E["2"] if self._compacta else E["3"]
        for h in (self._h_diag, self._h_assistente):
            h.setContentsMargins(E["4"], folga, E["4"], folga)
        for v in (self._v_diag, self._v_assistente):
            v.setSpacing(0 if self._compacta else E["1"])

    # ----------------------------------------------------------------- forma
    def minimumSizeHint(self):
        """A largura mínima é a da forma empilhada."""
        minimo = self.layout().minimumSize()
        if self.cartao_assistente.isHidden():
            return minimo
        return QSize(max(c.minimumSizeHint().width() for c in
                         (self.cartao_diagnostico, self.cartao_assistente)),
                     minimo.height())

    def _arrumar(self):
        """Lado a lado ou empilhados, pela largura de agora e pelo que os
        cartões dizem — nunca pela forma anterior."""
        lado_a_lado = (
            self.cartao_diagnostico.minimumSizeHint().width()
            + self.layout().spacing()
            + self.cartao_assistente.minimumSizeHint().width())
        empilhar = (not self.cartao_assistente.isHidden()
                    and self.width() < lado_a_lado)
        direcao = (QBoxLayout.Direction.TopToBottom if empilhar
                   else QBoxLayout.Direction.LeftToRight)
        if self.layout().direction() != direcao:
            self.layout().setDirection(direcao)
            self.updateGeometry()

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._arrumar()

    def event(self, evento):
        # o conteúdo mudou (a ressalva chegou): a largura que os dois pedem
        # pode ter mudado sem a janela mudar
        if evento.type() == QEvent.Type.LayoutRequest:
            self._arrumar()
        return super().event(evento)

    # --------------------------------------------------------------- estados
    def conferindo(self):
        self._apresentar(("Conferindo o arquivo…", "dica"))
        self.lbl_etapa.setText("")

    def mostrar(self, erros, avisos, principais, ressalva=""):
        """`principais`: `[(quantidade, gravidade, texto)]`. Com `ressalva`
        a conferência foi parcial, e a falta de achado não aprova nada."""
        frase, contagens = None, ()
        if ressalva:
            frase = ("Conferência parcial: " + ressalva.rstrip("."), "aviso")
        if erros or avisos:
            contagens = (
                ("%d %s que o PVA recusa"
                 % (erros, "erro" if erros == 1 else "erros"),
                 "erro" if erros else "dica"),
                ("%d %s" % (avisos, "aviso" if avisos == 1 else "avisos"),
                 "aviso" if avisos else "dica"))
        elif not ressalva:
            frase = ("Nenhum problema nas verificações automáticas", "ok")
        self._apresentar(frase, contagens, principais)

    def falhou(self):
        self._apresentar(("Não foi possível conferir o arquivo", "erro"),
                         falha=True)
        self.lbl_etapa.setText("")

    def etapa(self, numero, total, nome):
        self.lbl_etapa.setText("Etapa %d de %d: %s" % (numero, total, nome))

    def definir_compacta(self, compacta):
        """Em janela baixa, só os totais."""
        self._compacta = bool(compacta)
        self._medir()
        self._mostrar_linhas()

    # ------------------------------------------------------------- interno
    def _apresentar(self, frase, contagens=(), principais=(), falha=False):
        self._falhou = falha
        self.b_diagnostico.setText("Tentar de novo" if falha
                                   else "Ver diagnóstico")
        self.lbl_totais.definir(frase, contagens)
        self._ha_linhas = min(len(principais), len(self.linhas))
        for qtd, linha, (n, gravidade, texto) in zip(
                self.quantidades, self.linhas, principais):
            qtd.setText(str(n))
            definir_papel(qtd, "achadoErro" if gravidade == "erro"
                          else "achadoAviso")
            linha.definir(texto)
        self._mostrar_linhas()

    def _mostrar_linhas(self):
        mostradas = 0 if self._compacta else self._ha_linhas
        for i, (qtd, linha) in enumerate(zip(self.quantidades, self.linhas)):
            qtd.setVisible(i < mostradas)
            linha.setVisible(i < mostradas)
        self.divisor.setVisible(bool(mostradas))
        # na forma compacta, sem a lista, a ressalva usa a largura dela
        self._area.setVisible(not (self._compacta
                                   and self.lbl_totais.quebra()))
        # a frase que quebra linha divide a largura com os achados
        self._h_diag.setStretchFactor(self._v_diag,
                                      int(self.lbl_totais.quebra()))

    def _acionar_diagnostico(self):
        (self.tentar_de_novo if self._falhou
         else self.ver_diagnostico).emit()
