# -*- coding: utf-8 -*-
"""O Guia das ferramentas: o catálogo da tabela de ações por grupo, com o
que cada ferramenta faz, e o que ainda está em construção.

Mostra as ferramentas do modo (numa release, só as prontas), **sem**
filtrar pelo leiaute aberto: o selo diz para qual SPED cada uma vale.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QDialog, QDialogButtonBox, QFrame, QLabel,
                             QScrollArea, QVBoxLayout, QWidget)

from sped_tables.interface import acoes
from sped_tables.interface import tema_tokens as megui
from sped_tables.interface.comum import cartao_com_titulo

E = megui.ESPACO
SELOS = {acoes.ICMS: "Só EFD ICMS/IPI", acoes.CONTRIB: "Só EFD Contribuições"}


def _rotulo(texto, papel):
    lbl = QLabel(texto)
    lbl.setProperty("role", papel)
    lbl.setWordWrap(True)
    return lbl


class DialogoGuiaFerramentas(QDialog):
    def __init__(self, modo, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Guia das ferramentas")
        self.resize(760, 640)
        self.secoes = []
        raiz = QVBoxLayout(self)
        raiz.addWidget(_rotulo(
            "As ferramentas estão agrupadas pelo assunto do problema. Cada "
            "uma diz o que faz; a que vale para um SPED só traz o selo.",
            "dica"))
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        conteudo = QWidget()
        coluna = QVBoxLayout(conteudo)
        # folga para a barra de rolagem não cobrir a borda dos cartões
        coluna.setContentsMargins(0, 0, E["3"], 0)
        coluna.setSpacing(E["4"])
        rolagem.setWidget(conteudo)
        raiz.addWidget(rolagem, 1)

        visiveis = acoes.visiveis(modo=modo)
        for grupo, titulo in acoes.GRUPOS:
            lista = [a for a in visiveis if a.onde == grupo]
            if not lista:
                continue
            self.secoes.append(titulo)
            caixa, interno = cartao_com_titulo(
                "%02d" % len(self.secoes), titulo)
            for a in lista:
                interno.addSpacing(E["2"])
                interno.addWidget(_rotulo(acoes.nome(a), "secao"))
                if a.quando in SELOS:
                    interno.addWidget(_rotulo(SELOS[a.quando], "dica"))
                interno.addWidget(_rotulo(a.descricao, "cartaoTexto"))
            coluna.addWidget(caixa)

        self.secoes.append("Em construção")
        caixa, interno = cartao_com_titulo(
            "—", "Em construção",
            "Previsto, ainda sem ferramenta pronta.")
        for titulo, texto in acoes.EM_CONSTRUCAO:
            interno.addWidget(_rotulo(titulo, "secao"))
            interno.addWidget(_rotulo(texto, "cartaoTexto"))
        coluna.addWidget(caixa)
        coluna.addStretch(1)

        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botoes.button(QDialogButtonBox.StandardButton.Close).setText("Fechar")
        botoes.rejected.connect(self.reject)
        raiz.addWidget(botoes)
