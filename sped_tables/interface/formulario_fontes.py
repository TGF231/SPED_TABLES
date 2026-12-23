# -*- coding: utf-8 -*-
"""*Onde ficam os XMLs*: as fontes de XML de uma empresa no formulário.

Uma lista de pastas e conexões do banco do ERP (`fontes_xml.FonteXml`),
lidas juntas e sem repetir documento (`leitura_xml.ler_fontes`). Com a
lista preenchida, as funções que precisam dos XMLs não perguntam mais de
onde eles vêm.
"""

from PyQt6.QtWidgets import (
    QFileDialog, QHBoxLayout, QListWidget, QListWidgetItem,
    QPushButton, QVBoxLayout, QWidget,
)
from PyQt6.QtCore import Qt

from sped_tables.dominio.fontes_xml import FonteXml
from sped_tables.interface import tema_tokens as megui
from sped_tables.interface.aviso_embutido import Caixa, Pergunta


def _conexoes_cadastradas():
    from sped_tables.aplicacao import erp as caso_erp
    return [c.nome for c in caso_erp.carregar().conexoes]


class EditorFontesXml(QWidget):
    """A lista de fontes com *Pasta…*, *Banco do ERP…* e *Remover*.
    `conexoes` devolve os nomes das conexões cadastradas em Conexões com
    sistemas."""

    def __init__(self, conexoes=_conexoes_cadastradas, parent=None):
        super().__init__(parent)
        self._conexoes = conexoes
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(megui.ESPACO["2"])
        self.lista = QListWidget()
        self.lista.setMaximumHeight(110)
        v.addWidget(self.lista)
        botoes = QHBoxLayout()
        for rotulo, metodo in (("Pasta…", self.adicionar_pasta),
                               ("Banco do ERP…", self.adicionar_conexao),
                               ("Remover", self.remover)):
            b = QPushButton(rotulo)
            b.clicked.connect(metodo)
            botoes.addWidget(b)
        botoes.addStretch(1)
        v.addLayout(botoes)

    def mostrar(self, fontes):
        self.lista.clear()
        for f in fontes:
            self._acrescentar(f)

    def fontes(self):
        return [self.lista.item(i).data(Qt.ItemDataRole.UserRole)
                for i in range(self.lista.count())]

    def _acrescentar(self, fonte):
        if any(f.chave() == fonte.chave() for f in self.fontes()):
            return
        item = QListWidgetItem(fonte.descricao())
        item.setData(Qt.ItemDataRole.UserRole, fonte)
        self.lista.addItem(item)

    def adicionar_pasta(self):
        pasta = QFileDialog.getExistingDirectory(
            self, "Pasta dos XMLs da empresa (as subpastas entram)")
        if pasta:
            self._acrescentar(FonteXml("pasta", pasta))

    def adicionar_conexao(self):
        nomes = self._conexoes()
        if not nomes:
            Caixa.information(
                self, "XMLs", "Nenhuma conexão cadastrada. Cadastre o "
                "banco do ERP em Configurações → Conexões com sistemas… "
                "e volte.")
            return
        nome, ok = Pergunta.getItem(self, "XMLs", "Conexão do ERP:",
                                        nomes, 0, False)
        if ok and nome:
            self._acrescentar(FonteXml("erp", nome))

    def remover(self):
        linha = self.lista.currentRow()
        if linha >= 0:
            self.lista.takeItem(linha)
