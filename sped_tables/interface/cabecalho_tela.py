# -*- coding: utf-8 -*-
"""O alto de uma tela: o botão de voltar e o nome dela.

É o mesmo na planilha, no assistente e em toda ferramenta: mesmo lugar na
janela, para a pessoa não ter de procurar por onde sair (spec 2026-12-23).
"""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from sped_tables.interface import tema_tokens as megui

E = megui.ESPACO
# o recuo do alto e dos lados das telas que levam o cabeçalho: é dele que
# sai o "mesmo lugar" do botão
MARGEM_LADO = E["6"]
MARGEM_TOPO = E["4"]

VOLTAR_AS_FERRAMENTAS = "← Voltar às ferramentas"
VOLTAR = "← Voltar"


class CabecalhoTela(QWidget):
    voltar = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(E["4"])
        self.b_voltar = QPushButton(VOLTAR_AS_FERRAMENTAS)
        self.b_voltar.clicked.connect(lambda _c=False: self.voltar.emit())
        # no alto: título que quebra em duas linhas não desce o botão
        h.addWidget(self.b_voltar, 0, Qt.AlignmentFlag.AlignTop)
        self.lbl_titulo = QLabel("")
        self.lbl_titulo.setProperty("role", "subtitulo")
        self.lbl_titulo.setWordWrap(True)
        h.addWidget(self.lbl_titulo, 1)

    def definir(self, titulo, texto_voltar):
        self.lbl_titulo.setText(titulo)
        self.b_voltar.setText(texto_voltar)
