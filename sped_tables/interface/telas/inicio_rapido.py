# -*- coding: utf-8 -*-
"""A tela do Quick Support: a tela das ferramentas (`TelaFerramentas`) e,
sem arquivo, um convite a abrir (ou soltar) um SPED."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from sped_tables.interface.telas.ferramentas import TelaFerramentas
from sped_tables.interface.telas.inicial import TelaInicial
from sped_tables.version import APP_NAME


class InicioRapido(TelaFerramentas):
    def __init__(self, janela, parent=None):
        super().__init__(janela, parent)
        self.setAcceptDrops(True)

    def _montar_sem_arquivo(self):
        pag = QWidget()
        v = QVBoxLayout(pag)
        v.addStretch(1)
        titulo = QLabel(APP_NAME + " — Quick Support")
        titulo.setProperty("role", "tituloInicial")
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(titulo)
        texto = QLabel("Solte aqui um arquivo SPED (.txt) para corrigir, "
                       "conferir ou recalcular — sem cadastro de empresa.")
        texto.setProperty("role", "dica")
        texto.setAlignment(Qt.AlignmentFlag.AlignCenter)
        texto.setWordWrap(True)
        v.addWidget(texto)
        linha = QHBoxLayout()
        linha.addStretch(1)
        b = QPushButton("Abrir arquivo…")
        b.setProperty("role", "accent")
        b.clicked.connect(lambda: self.janela.abrir())
        linha.addWidget(b)
        linha.addStretch(1)
        v.addLayout(linha)
        v.addStretch(2)
        return pag

    # ---------------------------------------------------- arrastar e soltar
    def dragEnterEvent(self, evento):
        if TelaInicial._caminho_do_evento(evento):
            evento.acceptProposedAction()

    def dropEvent(self, evento):
        caminho = TelaInicial._caminho_do_evento(evento)
        if caminho:
            evento.acceptProposedAction()
            self.janela.abrir_caminho(caminho)
