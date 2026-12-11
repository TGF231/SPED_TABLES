# -*- coding: utf-8 -*-
"""A escolha do modo de execução: um cartão por modo, com o que ele faz."""

from PyQt6.QtWidgets import (QDialog, QGroupBox, QHBoxLayout, QLabel,
                             QPushButton, QVBoxLayout)

from sped_tables.dominio import modos


class DialogoModo(QDialog):
    """Mostra os três modos e devolve o escolhido em `escolhido`.

    Fechar sem escolher deixa `escolhido` em None: quem chama decide o que
    fazer (na primeira execução, seguir no padrão sem gravar)."""

    def __init__(self, atual=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Modo de execução")
        self.escolhido = None
        self._botoes = {}
        lay = QVBoxLayout(self)
        intro = QLabel(
            "O modo decide o que o programa mostra e como ele trabalha. "
            "Dá para trocar depois, em Configurações → Modo de execução; "
            "a troca vale na próxima vez que o programa abrir.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        for modo in modos.MODOS.values():
            caixa = QGroupBox(modo.rotulo + (
                "  (em uso)" if modo.id == atual else ""))
            interno = QVBoxLayout(caixa)
            texto = QLabel(modo.descricao)
            texto.setWordWrap(True)
            interno.addWidget(texto)
            linha = QHBoxLayout()
            linha.addStretch(1)
            botao = QPushButton("Usar o %s" % modo.rotulo)
            if modo.id == modos.PADRAO:
                botao.setProperty("role", "primario")
            botao.clicked.connect(
                lambda _marcado=False, m=modo.id: self.escolher(m))
            self._botoes[modo.id] = botao
            linha.addWidget(botao)
            interno.addLayout(linha)
            lay.addWidget(caixa)
        self.setMinimumWidth(520)

    def escolher(self, id_):
        """Marca o modo e fecha aceitando."""
        self.escolhido = id_
        self.accept()
