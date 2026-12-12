# -*- coding: utf-8 -*-
"""Conferência XML × SPED e correlações de CFOP."""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView, QDialog, QHBoxLayout, QLabel,
    QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from sped_tables.interface.comum import exportar_csv
from sped_tables.infra import cadastro
from sped_tables.dominio import conferencia as cf
from sped_tables.interface import tema
from sped_tables.interface.comum import informar


class DialogoDiscrepanciasC175(QDialog):
    """Relatório das discrepâncias entre os C170 fictícios (itens do XML da
    NFC-e modelo 65) e o C175 já escriturado, após a importação."""

    COLS = ["nNF", "Grupo (CFOP · CST/alíq.)", "Campo", "Valor itens (XML)",
            "Valor C175 (SPED)"]

    def __init__(self, resumo, divergencias, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Validação do C175 (modelo 65) por item")
        self.resize(820, 560)
        lay = QVBoxLayout(self)

        info = QLabel(
            "Foram criados <b>%d</b> itens C170 fictícios em <b>%d</b> "
            "documento(s) modelo 65, a partir dos XMLs. Edite-os no <b>Modo "
            "Relatório</b> (fonte C170) se precisar corrigir algum item e, ao "
            "final, use <b>Ferramentas → PIS/COFINS Direto → Refazer o resumo da NFC-e a partir dos itens (C175)</b> para "
            "consolidar o C175 correto e remover os fictícios.<br>"
            "As linhas abaixo mostram onde a soma dos itens diverge do C175 "
            "atualmente escriturado." % (resumo.get("itens", 0),
                                         resumo.get("docs", 0)))
        info.setWordWrap(True)
        lay.addWidget(info)

        sem_xml = resumo.get("sem_xml") or []
        if sem_xml:
            aviso = QLabel("Documentos modelo 65 sem XML correspondente na "
                           "pasta: %d." % len(sem_xml))
            aviso.setProperty("role", "aviso")
            lay.addWidget(aviso)

        self.tab = QTableWidget(len(divergencias), len(self.COLS))
        self.tab.setHorizontalHeaderLabels(self.COLS)
        self.tab.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tab.setAlternatingRowColors(True)
        self.tab.setSortingEnabled(False)   # ligada só depois de preencher
        self.tab.horizontalHeader().setStretchLastSection(True)
        for i, d in enumerate(divergencias):
            vals = [d["nnf"], d["grupo"], d["campo"], d["xml"], d["sped"]]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(str(v))
                if c >= 3:
                    it.setForeground(QColor(tema.atual().bad))
                self.tab.setItem(i, c, it)
        # o indicador -1 precisa vir ANTES de ligar a ordenação: o
        # QTableWidget ordena o próprio modelo e, depois de ordenado,
        # não há como voltar à ordem de montagem (documento a documento).
        # O clique no cabeçalho continua ordenando normalmente.
        self.tab.horizontalHeader().setSortIndicator(
            -1, Qt.SortOrder.AscendingOrder)
        self.tab.setSortingEnabled(True)
        self.tab.resizeColumnsToContents()
        lay.addWidget(self.tab, 1)

        lbl = QLabel("%d discrepância(s)." % len(divergencias))
        lbl.setProperty("role", "ok" if not divergencias else "erro")
        rod = QHBoxLayout()
        rod.addWidget(lbl)
        rod.addStretch(1)
        b_csv = QPushButton("Exportar CSV")
        b_csv.clicked.connect(lambda: self._exportar(divergencias))
        b_csv.setEnabled(bool(divergencias))
        b_fechar = QPushButton("Fechar")
        b_fechar.clicked.connect(self.accept)
        rod.addWidget(b_csv)
        rod.addWidget(b_fechar)
        lay.addLayout(rod)

    def _exportar(self, divs):
        exportar_csv(self, "Exportar discrepâncias", "discrepancias_c175.csv",
                     self.COLS,
                     ([d["nnf"], d["grupo"], d["campo"], d["xml"], d["sped"]]
                      for d in divs))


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
        b_add = QPushButton("➕ Adicionar")
        b_add.clicked.connect(self._adicionar)
        b_del = QPushButton("➖ Remover")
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
        if QMessageBox.question(
                self, "Restaurar padrão",
                "Substituir a tabela atual pelas correlações padrão?") \
                == QMessageBox.StandardButton.Yes:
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
            QMessageBox.critical(self, "Salvar",
                                 "Não foi possível gravar:\n%s" % exc)
            return
        self.on_salvar(mapa)
        informar(
            self, "Correlações de CFOP",
            "Correlações salvas (%d CFOP de saída)." % len(mapa))
        self.accept()
