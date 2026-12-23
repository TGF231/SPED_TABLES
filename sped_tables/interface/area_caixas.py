# -*- coding: utf-8 -*-
"""As ferramentas em caixas em relevo, lado a lado (spec 2026-12-23).

Quem decide linhas, colunas e o tamanho do cartão é `arranjo.arranjar`; aqui
só se medem os widgets e se aplica a geometria, à mão: rearranjar não recria
nem muda o pai de nenhum cartão, então o foco fica onde está.
"""

from PyQt6.QtCore import QEvent, QTimer
from PyQt6.QtWidgets import QFrame, QLabel, QWidget

from sped_tables.infra import falhas
from sped_tables.interface import arranjo, tema_tokens as megui
from sped_tables.interface.cartao_ferramenta import ALTURA_COMPACTA

E = megui.ESPACO
ENTRE_CAIXAS = E["3"]
ENTRE_CARTOES = E["2"]
FOLGA_DA_CAIXA = E["3"]     # margem interna, dos quatro lados

# os cartões `(largura, altura)`, do maior para o menor (mockup v3); o nome
# mais comprido pode pedir mais que isso, nunca menos
TAMANHOS = ((150, 128), (136, 112), (128, 98), (124, 88), (118, 74),
            (108, 74))


class _Caixa:
    """O quadro de um grupo: número, título e os cartões."""

    def __init__(self, pai, numero, titulo, cartoes):
        self.quadro = QFrame(pai)
        self.quadro.setProperty("role", "caixaFerramentas")
        self.numero = QLabel(str(numero), self.quadro)
        self.numero.setProperty("role", "cartaoNum")
        self.titulo = QLabel(titulo, self.quadro)
        self.titulo.setProperty("role", "cartaoNome")
        self.cartoes = cartoes
        for c in cartoes:
            c.setParent(self.quadro)
            c.show()
        self.quadro.show()

    def medir(self):
        """`(largura, altura)` do cabeçalho."""
        for rotulo in (self.numero, self.titulo):
            rotulo.ensurePolished()
        n, t = self.numero.sizeHint(), self.titulo.sizeHint()
        return n.width() + E["2"] + t.width(), max(n.height(), t.height())

    def posicionar(self, x, y, largura, altura, colunas, altura_cartao):
        self.quadro.setGeometry(x, y, largura, altura)
        _larg, cabeca = self.medir()
        n = self.numero.sizeHint()
        self.numero.setGeometry(FOLGA_DA_CAIXA, FOLGA_DA_CAIXA,
                                n.width(), cabeca)
        esquerda = FOLGA_DA_CAIXA + n.width() + E["2"]
        self.titulo.setGeometry(esquerda, FOLGA_DA_CAIXA,
                                largura - esquerda - FOLGA_DA_CAIXA, cabeca)
        util = largura - 2 * FOLGA_DA_CAIXA - (colunas - 1) * ENTRE_CARTOES
        topo = FOLGA_DA_CAIXA + cabeca + ENTRE_CARTOES
        for i, c in enumerate(self.cartoes):
            linha, col = divmod(i, colunas)
            # diferença de acumulados: as colunas fecham a largura certa
            ini = util * col // colunas
            fim = util * (col + 1) // colunas
            c.setGeometry(FOLGA_DA_CAIXA + ini + col * ENTRE_CARTOES,
                          topo + linha * (altura_cartao + ENTRE_CARTOES),
                          fim - ini, altura_cartao)


class AreaDeCaixas(QWidget):
    """`definir` monta as caixas; `rearranjar` as põe na área dada (a do
    visor da rolagem: a própria altura é a que o arranjo pedir)."""

    # o Qt já chama `changeEvent` de dentro do construtor da base
    _relogio = None

    def __init__(self, parent=None):
        super().__init__(parent)
        self._caixas = []
        self._area = (0, 0, 0)
        self.arranjo = None
        self._relogio = QTimer(self)
        self._relogio.setSingleShot(True)
        self._relogio.timeout.connect(self._refazer)

    def definir(self, grupos):
        """`grupos`: `[(título, [CartaoFerramenta, …]), …]`, na ordem."""
        for caixa in self._caixas:
            caixa.quadro.setParent(None)
            caixa.quadro.deleteLater()
        self._caixas = [_Caixa(self, n, titulo, list(cartoes))
                        for n, (titulo, cartoes) in enumerate(grupos, 1)]
        ordem = [c for caixa in self._caixas for c in caixa.cartoes]
        for antes, depois in zip(ordem, ordem[1:]):
            QWidget.setTabOrder(antes, depois)
        self.arranjo = None

    def _tamanhos(self, cartoes):
        """Os `TAMANHOS` alargados e esticados até o nome mais comprido
        caber, e a forma (compacta ou não) de cada um."""
        formas = {}
        for largura, altura in TAMANHOS:
            compacto = altura < ALTURA_COMPACTA
            largura = max([largura] + [c.largura_minima(compacto)
                                       for c in cartoes])
            altura = max([altura] + [c.altura_para(largura, compacto)
                                     for c in cartoes])
            formas.setdefault((largura, altura), compacto)
        return formas

    def rearranjar(self, largura, altura, barra=0):
        """`largura` × `altura` é a área sem a rolagem. Não cabendo, as
        caixas se arrumam na largura que a `barra` deixa: assim o resultado
        depende só da área, nunca de a barra já estar à vista."""
        self._area = (largura, altura, barra)
        cartoes = [c for caixa in self._caixas for c in caixa.cartoes]
        medidas_caixas, cabeca = [], 0
        for caixa in self._caixas:
            titulo, alto = caixa.medir()
            cabeca = max(cabeca, alto)
            medidas_caixas.append(arranjo.Caixa(
                len(caixa.cartoes), titulo + 2 * FOLGA_DA_CAIXA))
        medidas = arranjo.Medidas(
            ENTRE_CAIXAS, ENTRE_CARTOES, 2 * FOLGA_DA_CAIXA,
            2 * FOLGA_DA_CAIXA + cabeca + ENTRE_CARTOES)
        formas = self._tamanhos(cartoes)
        a = arranjo.arranjar(medidas_caixas, largura, altura,
                             list(formas), medidas)
        if barra and not a.cabe:
            largura -= barra
            a = arranjo.arranjar(medidas_caixas, largura, altura,
                                 list(formas), medidas)
        for c in cartoes:
            c.definir_tamanho(*a.cartao, compacto=formas[a.cartao])
        self._aplicar(a, medidas_caixas, medidas, largura)
        self.arranjo = a
        self.setMinimumHeight(a.altura)
        return a

    def _aplicar(self, a, caixas, medidas, largura):
        y = 0
        for linha in a.linhas:
            pedidas = [max(caixas[i].largura_titulo,
                           a.colunas[i] * a.cartao[0]
                           + (a.colunas[i] - 1) * ENTRE_CARTOES
                           + medidas.margem) for i in linha]
            fileiras = max(-(-caixas[i].itens // a.colunas[i])
                           for i in linha)
            altura = (medidas.cabeca + fileiras * a.cartao[1]
                      + (fileiras - 1) * ENTRE_CARTOES)
            util = largura - (len(linha) - 1) * ENTRE_CAIXAS
            total, acumulado, x = sum(pedidas), 0, 0
            for i, pedida in zip(linha, pedidas):
                ini = util * acumulado // total
                acumulado += pedida
                larg = util * acumulado // total - ini
                self._caixas[i].posicionar(x, y, larg, altura, a.colunas[i],
                                           a.cartao[1])
                x += larg + ENTRE_CAIXAS
            y += altura + ENTRE_CAIXAS

    def _refazer(self):
        try:
            if self.arranjo is not None:
                self.rearranjar(*self._area)
        except Exception:
            falhas.log.exception("rearranjar as caixas das ferramentas")

    def changeEvent(self, evento):
        super().changeEvent(evento)
        # fonte, escala ou folha de estilo: os filhos só são repolidos
        # depois, então a conta espera a volta do laço de eventos
        if self._relogio is not None and evento.type() in (
                QEvent.Type.FontChange,
                QEvent.Type.StyleChange,
                QEvent.Type.DevicePixelRatioChange):
            self._relogio.start(0)
