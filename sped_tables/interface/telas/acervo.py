# -*- coding: utf-8 -*-
"""A lista de SPEDs do Full System: empresa × período, com a situação de
cada leiaute, ordenável, com busca, filtros e os totais do que está na
lista. Duplo clique abre o arquivo (a coluna do leiaute decide qual).

Quem monta as linhas é `dominio.painel_acervo`; aqui só apresentação.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from sped_tables.dominio import empresas as emp_mod
from sped_tables.dominio import painel_acervo as pa
from sped_tables.infra import arquivos as arq_mod
from sped_tables.infra import cadastro, versoes
from sped_tables.interface import tema
from sped_tables.interface import tema_tokens as megui
from sped_tables.interface.comum import cartao_de_numero, informar

E = megui.ESPACO
COLUNAS = ("Empresa", "CNPJ", "Período", "ICMS/IPI", "Contribuições",
           "Atualizado em")
COL_ICMS, COL_CONTRIB = 3, 4
ORDEM = Qt.ItemDataRole.UserRole + 1


class _Item(QTableWidgetItem):
    """Ordena pela chave guardada em `ORDEM` (período AAAAMM, data ISO),
    não pelo texto mostrado (MM/AAAA)."""

    def __lt__(self, outro):
        return (self.data(ORDEM) or "") < (outro.data(ORDEM) or "")


def _texto_celula(cel):
    """`(texto, token da cor)`; o estado está no texto, não só na cor."""
    if cel is None:
        return "—", None
    partes = ["v%d" % cel.versao]
    if cel.validada:
        partes.append("✔ validada")
        token = "ok"
    elif cel.alterado_depois:
        partes.append("alterada após validar")
        token = "warn"
    else:
        partes.append("não validada")
        token = None
    if cel.alteracoes:
        partes.append("%d alteraç%s" % (cel.alteracoes,
                                        "ão" if cel.alteracoes == 1
                                        else "ões"))
    return " · ".join(partes), token


def _data(iso):
    """2026-09-10 10:00:00 -> 10/09/2026 10:00."""
    if len(iso or "") < 10:
        return iso or ""
    return "%s/%s/%s %s" % (iso[8:10], iso[5:7], iso[:4], iso[11:16])


class TelaAcervo(QWidget):
    def __init__(self, janela, parent=None):
        super().__init__(parent)
        self.janela = janela
        self.linhas = []
        self._visiveis = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(E["2"])

        faixa = QHBoxLayout()
        faixa.setSpacing(E["3"])
        self.totais = {}
        for chave, legenda in (("empresas", "empresas na lista"),
                               ("periodos", "períodos arquivados"),
                               ("validados", "validados no PVA"),
                               ("pendentes", "sem validar")):
            quadro, valor, _texto = cartao_de_numero(legenda)
            self.totais[chave] = valor
            faixa.addWidget(quadro, 1)
        lay.addLayout(faixa)

        filtros = QHBoxLayout()
        self.ed_busca = QLineEdit()
        self.ed_busca.setPlaceholderText("Buscar por nome ou CNPJ")
        self.ed_busca.setClearButtonEnabled(True)
        self.ed_busca.textChanged.connect(self._filtrar)
        filtros.addWidget(self.ed_busca, 2)
        self.cb_situacao = QComboBox()
        for chave, rotulo in pa.SITUACOES:
            self.cb_situacao.addItem(rotulo, chave)
        self.cb_situacao.currentIndexChanged.connect(self._filtrar)
        filtros.addWidget(self.cb_situacao, 1)
        filtros.addWidget(QLabel("de"))
        self.cb_de = QComboBox()
        filtros.addWidget(self.cb_de)
        filtros.addWidget(QLabel("até"))
        self.cb_ate = QComboBox()
        filtros.addWidget(self.cb_ate)
        for cb in (self.cb_de, self.cb_ate):
            cb.currentIndexChanged.connect(self._filtrar)
        lay.addLayout(filtros)

        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela.verticalHeader().setVisible(False)
        cab = self.tabela.horizontalHeader()
        cab.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in range(1, len(COLUNAS)):
            cab.setSectionResizeMode(
                col, QHeaderView.ResizeMode.ResizeToContents)
        cab.setSortIndicator(0, Qt.SortOrder.AscendingOrder)
        self.tabela.setSortingEnabled(True)
        self.tabela.cellDoubleClicked.connect(self._abrir)
        self.tabela.setMinimumHeight(megui.LAYOUT["aba"]["max"] * 2)
        lay.addWidget(self.tabela, 1)

        self.lbl_nota = QLabel(
            "Duplo clique abre o arquivo. Sem arquivo aqui não quer dizer "
            "não entregue: o SPED pode ter sido transmitido sem passar pelo "
            "programa.")
        self.lbl_nota.setProperty("role", "dica")
        self.lbl_nota.setWordWrap(True)
        lay.addWidget(self.lbl_nota)

    # --------------------------------------------------------------- dados
    def recarregar(self):
        cadastradas = {c: e.nome
                       for c, e in cadastro.carregar_empresas().items()}
        self.linhas = pa.montar(arq_mod.carregar_indice(),
                                versoes.resumo_do_acervo(), cadastradas)
        periodos = sorted({l.periodo for l in self.linhas if l.periodo},
                          reverse=True)
        for cb, rotulo in ((self.cb_de, "início"), (self.cb_ate, "fim")):
            atual = cb.currentData()
            cb.blockSignals(True)
            cb.clear()
            cb.addItem(rotulo, "")
            for p in periodos:
                cb.addItem(arq_mod.formatar_periodo(p), p)
            cb.setCurrentIndex(max(0, cb.findData(atual)))
            cb.blockSignals(False)
        self._filtrar()

    def _filtrar(self, *_):
        self._visiveis = pa.filtrar(
            self.linhas, self.ed_busca.text(),
            self.cb_situacao.currentData() or "",
            self.cb_de.currentData() or "", self.cb_ate.currentData() or "")
        for chave, n in pa.totais(self._visiveis).items():
            self.totais[chave].setText("%d" % n)
        self._preencher()

    def _preencher(self):
        cores = tema.atual()
        t = self.tabela
        t.setSortingEnabled(False)
        t.setRowCount(len(self._visiveis))
        for i, l in enumerate(self._visiveis):
            valores = [
                (l.nome or "(sem nome)", (l.nome or "").upper(), None),
                (emp_mod.formatar_cnpj(l.cnpj), l.cnpj, None),
                (arq_mod.formatar_periodo(l.periodo) or "nada arquivado",
                 l.periodo, None),
            ]
            for cel in (l.icms, l.contrib):
                texto, token = _texto_celula(cel)
                valores.append((texto, texto, token))
            valores.append((_data(l.atualizado_em), l.atualizado_em, None))
            for col, (texto, chave, token) in enumerate(valores):
                item = _Item(texto)
                item.setData(ORDEM, chave)
                item.setData(Qt.ItemDataRole.UserRole, i)
                if token:
                    item.setForeground(QColor(getattr(cores, token)))
                t.setItem(i, col, item)
        t.setSortingEnabled(True)

    def linha_da_tabela(self, n):
        """A `Linha` mostrada na linha `n` da tabela (ordenada como está)."""
        item = self.tabela.item(n, 0)
        return self._visiveis[item.data(Qt.ItemDataRole.UserRole)]

    # -------------------------------------------------------------- ações
    def _abrir(self, n, coluna):
        linha = self.linha_da_tabela(n)
        preferido = {COL_ICMS: "ICMS", COL_CONTRIB: "CONTRIB"}.get(coluna)
        candidatos = [h for h in arq_mod.historico(linha.cnpj)
                      if h["periodo"] == linha.periodo and h.get("existe")]
        candidatos.sort(key=lambda h: h.get("layout") != preferido)
        if candidatos:
            self.janela.abrir_caminho(candidatos[0]["caminho"])
            return
        informar(self, "Período não arquivado",
                 "Não há cópia de %s para %s neste sistema.\n\nIsso não "
                 "significa que o arquivo não foi entregue — apenas que ele "
                 "nunca foi aberto aqui."
                 % (arq_mod.formatar_periodo(linha.periodo) or "nenhum mês",
                    linha.nome or emp_mod.formatar_cnpj(linha.cnpj)))
