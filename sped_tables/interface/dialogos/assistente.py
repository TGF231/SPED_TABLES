# -*- coding: utf-8 -*-
"""Assistente de correção: a linha das seis etapas e as tarefas de cada uma.

A janela só apresenta. Quem decide as etapas é `dominio/assistente.py`; quem
diagnostica e executa é a janela principal, por duas funções recebidas:
`montar(rediagnosticar)` devolve as etapas e `acionar(acao)` roda a ação de
uma tarefa. Cada tarefa pendente tem o botão que a resolve — ninguém precisa
procurar a opção num menu.
"""

from html import escape

from PyQt6.QtCore import QEvent, QTimer
from PyQt6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)

from sped_tables.dominio import assistente as ass
from sped_tables.interface.comum import definir_papel

# o estado vai no sinal, não só na cor
SINAL_ETAPA = {ass.CONCLUIDO: "✔", ass.PARCIAL: "◐", ass.NAO_FEITO: "○"}
SINAL_TAREFA = {ass.FEITA: ("✔", "ok"), ass.PENDENTE: ("●", "erro"),
                ass.OPCIONAL: ("○", "dica")}
NOME_ESTADO = {ass.CONCLUIDO: "concluída", ass.PARCIAL: "parcial",
               ass.NAO_FEITO: "não feita"}


class DialogoAssistente(QDialog):
    def __init__(self, montar, acionar, pai=None):
        super().__init__(pai)
        self._montar = montar
        self._acionar = acionar
        self.etapas = []
        self.atual = 0
        self.botoes = {}              # ação da tarefa -> botão (etapa à vista)
        self._rediagnosticar = False
        self.setWindowTitle("Assistente de correção")
        self.resize(820, 560)
        lay = QVBoxLayout(self)

        self.linha = QHBoxLayout()
        self.passos = []
        for i, (_id, _nome) in enumerate(ass.ETAPAS):
            b = QPushButton("")
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.clicked.connect(lambda _c=False, n=i: self.ir(n))
            self.passos.append(b)
            self.linha.addWidget(b)
        lay.addLayout(self.linha)

        self.titulo = QLabel("")
        lay.addWidget(self.titulo)

        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setFrameShape(QFrame.Shape.NoFrame)
        lay.addWidget(self.area, 1)

        self.resumo = QLabel("")
        self.resumo.setWordWrap(True)
        lay.addWidget(self.resumo)

        rodape = QHBoxLayout()
        self.b_verificar = QPushButton("Verificar novamente")
        self.b_verificar.clicked.connect(
            lambda _c=False: self.agendar(rediagnosticar=True))
        self.b_voltar = QPushButton("◀ Voltar")
        self.b_voltar.clicked.connect(lambda _c=False: self.ir(self.atual - 1))
        self.b_avancar = QPushButton("Avançar ▶")
        self.b_avancar.clicked.connect(
            lambda _c=False: self.ir(self.atual + 1))
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.reject)
        rodape.addWidget(self.b_verificar)
        rodape.addStretch(1)
        for b in (self.b_voltar, self.b_avancar, fechar):
            b.setAutoDefault(False)
            rodape.addWidget(b)
        self.b_verificar.setAutoDefault(False)
        lay.addLayout(rodape)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(300)
        self._timer.timeout.connect(self._atualizar_agendado)

        self.atualizar(rediagnosticar=False)
        self.ir(ass.proxima(self.etapas))

    # ------------------------------------------------------------ dados
    def agendar(self, rediagnosticar=False):
        """Atualiza daqui a pouco: várias alterações seguidas viram uma
        atualização só, e nunca no meio do clique que a pediu."""
        self._rediagnosticar = self._rediagnosticar or rediagnosticar
        self._timer.start()

    def _atualizar_agendado(self):
        re, self._rediagnosticar = self._rediagnosticar, False
        self.atualizar(rediagnosticar=re)

    def atualizar(self, rediagnosticar=False):
        try:
            etapas = self._montar(rediagnosticar)
        except Exception as exc:                            # noqa: BLE001
            # dentro de um slot do Qt a exceção derrubaria o processo
            self.resumo.setText("Falha ao verificar o arquivo: %s" % exc)
            definir_papel(self.resumo, "erro")
            return
        if etapas is None:            # o arquivo foi fechado
            self.reject()
            return
        self.etapas = etapas
        for i, (b, e) in enumerate(zip(self.passos, etapas)):
            b.setText("%s  %d. %s" % (SINAL_ETAPA[e.estado], i + 1, e.nome))
            b.setToolTip("%s: %s" % (e.nome, NOME_ESTADO[e.estado]))
        faltam = ass.faltam(etapas)
        if faltam:
            self.resumo.setText("Falta: " + "; ".join(
                "%s (%d)" % par for par in faltam) + ".")
            definir_papel(self.resumo, "aviso")
        else:
            self.resumo.setText("Conferência concluída: arquivo corrigido, "
                                "salvo e validado no PVA.")
            definir_papel(self.resumo, "ok")
        self._mostrar()

    # ----------------------------------------------------------- etapas
    def ir(self, indice):
        if not self.etapas:
            return
        self.atual = max(0, min(indice, len(self.etapas) - 1))
        self._mostrar()

    def _mostrar(self):
        etapa = self.etapas[self.atual]
        self.passos[self.atual].setChecked(True)
        self.b_voltar.setEnabled(self.atual > 0)
        self.b_avancar.setEnabled(self.atual < len(self.etapas) - 1)
        n = len(etapa.pendentes)
        self.titulo.setText(
            "<b>Etapa %d de %d — %s</b>: %s" % (
                self.atual + 1, len(self.etapas), escape(etapa.nome),
                "%d tarefa(s) pendente(s)" % n if n else "nada pendente"))
        corpo = QWidget()
        lay = QVBoxLayout(corpo)
        self.botoes = {}
        if not etapa.tarefas:
            vazio = QLabel("Nada a corrigir: o diagnóstico não acusou "
                           "problema nesta etapa.")
            definir_papel(vazio, "ok")
            lay.addWidget(vazio)
        for t in etapa.tarefas:
            lay.addWidget(self._linha_da_tarefa(t))
        lay.addStretch(1)
        self.area.setWidget(corpo)    # a área apaga o corpo anterior

    def _linha_da_tarefa(self, t):
        quadro = QFrame()
        linha = QHBoxLayout(quadro)
        sinal, papel = SINAL_TAREFA[t.estado]
        marca = QLabel(sinal)
        definir_papel(marca, papel)
        linha.addWidget(marca)
        textos = QVBoxLayout()
        textos.addWidget(QLabel("<b>%s</b>" % escape(t.titulo)))
        detalhe = QLabel(t.detalhe)
        detalhe.setWordWrap(True)
        definir_papel(detalhe, "dica")
        textos.addWidget(detalhe)
        linha.addLayout(textos, 1)
        if t.acao:
            b = QPushButton(t.botao)
            b.setAutoDefault(False)
            b.clicked.connect(lambda _c=False, a=t.acao: self._clicar(a))
            linha.addWidget(b)
            self.botoes[t.acao] = b
        return quadro

    def _clicar(self, acao):
        self._acionar(acao)
        self.agendar()

    def changeEvent(self, evento):
        # voltou a ser a janela da vez: salvar, XMLs e validada podem ter
        # mudado por fora (sem refazer o diagnóstico, que é o que pesa)
        if evento.type() == QEvent.Type.ActivationChange \
                and self.isActiveWindow():
            self.agendar()
        super().changeEvent(evento)
