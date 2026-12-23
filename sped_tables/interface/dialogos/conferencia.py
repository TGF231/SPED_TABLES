# -*- coding: utf-8 -*-
"""Conferência XML × SPED e correlações de CFOP."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from sped_tables.infra import cadastro
from sped_tables.dominio import conferencia as cf
from sped_tables.interface.comum import informar
from sped_tables.interface.aviso_embutido import Caixa


class DialogoCorrelacoesCFOP(QDialog):
    """Tabela editável de CFOP de saída -> CFOPs de entrada válidos.

    Persiste em JSON (via `infra.cadastro`) e devolve o novo
    mapa pelo callback `on_salvar`."""

    def __init__(self, mapa, caminho, on_salvar, parent=None):
        super().__init__(parent)
        self.caminho = caminho
        self.on_salvar = on_salvar
        self.setWindowTitle("Correlações de CFOP — entradas (NF-e 55)")
        self.resize(560, 560)
        lay = QVBoxLayout(self)

        info = QLabel(
            "Para cada <b>CFOP de saída</b> do fornecedor (5xxx/6xxx), informe "
            "os <b>CFOPs de entrada</b> válidos no SPED (1xxx/2xxx), separados "
            "por vírgula.<br>Ex.: <b>5403</b> → <b>1401, 1403</b>. Itens cujo "
            "CFOP de entrada não estiver na lista são apontados na conferência.")
        info.setWordWrap(True)
        info.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(info)

        self.tab = QTableWidget(0, 2)
        self.tab.setHorizontalHeaderLabels(
            ["CFOP saída (fornecedor)", "CFOPs entrada válidos"])
        self.tab.horizontalHeader().setStretchLastSection(True)
        self.tab.verticalHeader().setVisible(False)
        lay.addWidget(self.tab, 1)
        self._preencher(mapa)

        linha_btn = QHBoxLayout()
        b_add = QPushButton("Adicionar")
        b_add.clicked.connect(self._adicionar)
        b_del = QPushButton("Remover")
        b_del.clicked.connect(self._remover)
        b_padrao = QPushButton("Restaurar padrão")
        b_padrao.clicked.connect(self._restaurar)
        linha_btn.addWidget(b_add)
        linha_btn.addWidget(b_del)
        linha_btn.addWidget(b_padrao)
        linha_btn.addStretch(1)
        lay.addLayout(linha_btn)

        rodape = QHBoxLayout()
        rodape.addStretch(1)
        b_salvar = QPushButton("Salvar")
        b_salvar.clicked.connect(self._salvar)
        b_fechar = QPushButton("Fechar")
        b_fechar.clicked.connect(self.reject)
        rodape.addWidget(b_salvar)
        rodape.addWidget(b_fechar)
        lay.addLayout(rodape)

    def _preencher(self, mapa):
        self.tab.setRowCount(0)
        for cfop in sorted(mapa):
            destinos = ", ".join(sorted(mapa[cfop]))
            self._nova_linha(cfop, destinos)

    def _nova_linha(self, saida="", entrada=""):
        i = self.tab.rowCount()
        self.tab.insertRow(i)
        self.tab.setItem(i, 0, QTableWidgetItem(saida))
        self.tab.setItem(i, 1, QTableWidgetItem(entrada))

    def _adicionar(self):
        self._nova_linha()
        self.tab.scrollToBottom()
        self.tab.editItem(self.tab.item(self.tab.rowCount() - 1, 0))

    def _remover(self):
        linhas = sorted({i.row() for i in self.tab.selectedItems()},
                        reverse=True)
        for r in linhas:
            self.tab.removeRow(r)

    def _restaurar(self):
        if Caixa.question(
                self, "Restaurar padrão",
                "Substituir a tabela atual pelas correlações padrão?") \
                == Caixa.StandardButton.Yes:
            self._preencher(cf.normalizar_correlacoes(
                cf.CORRELACOES_CFOP_PADRAO))

    def _coletar(self):
        d = {}
        for i in range(self.tab.rowCount()):
            s = self.tab.item(i, 0)
            e = self.tab.item(i, 1)
            saida = s.text() if s else ""
            entrada = e.text() if e else ""
            if saida.strip():
                d[saida] = entrada
        return cf.normalizar_correlacoes(d)

    def _salvar(self):
        mapa = self._coletar()
        try:
            cadastro.salvar_correlacoes(mapa, self.caminho)
        except Exception as exc:  # noqa: BLE001
            Caixa.critical(self, "Salvar",
                                 "Não foi possível gravar:\n%s" % exc)
            return
        self.on_salvar(mapa)
        informar(
            self, "Correlações de CFOP",
            "Correlações salvas (%d CFOP de saída)." % len(mapa))
        self.accept()
