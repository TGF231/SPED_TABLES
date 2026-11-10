# -*- coding: utf-8 -*-
"""Versões do arquivo: lista, alterações, comparação, restaurar e validada.

A janela só apresenta: quem guarda as versões é `infra/versoes.py`, quem
calcula o que mudou é `dominio/alteracoes.py`, e quem restaura é a sessão.
"""

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QLabel,
    QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from sped_tables.dominio import alteracoes as alt
from sped_tables.infra import versoes
from sped_tables.interface.comum import definir_papel

LIMITE_DETALHE = 2000

TIPOS = {"campo": "alterado", "incluido": "incluído", "removido": "removido"}


def _data(texto):
    """'2026-11-10 14:03:22' -> '10/11/2026 14:03'."""
    if not texto or len(texto) < 16:
        return texto or ""
    return "%s/%s/%s %s" % (texto[8:10], texto[5:7], texto[:4], texto[11:16])


def _tamanho(n):
    return "%.1f MB" % (n / 1048576) if n >= 1048576 else \
        "%d KB" % max(1, round(n / 1024))


def _tabela(colunas):
    t = QTableWidget(0, len(colunas))
    t.setHorizontalHeaderLabels(colunas)
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.verticalHeader().setVisible(False)
    t.horizontalHeader().setSectionResizeMode(
        QHeaderView.ResizeMode.ResizeToContents)
    t.horizontalHeader().setStretchLastSection(True)
    return t


def _preencher(tabela, linhas):
    tabela.setRowCount(len(linhas))
    for i, valores in enumerate(linhas):
        for j, v in enumerate(valores):
            tabela.setItem(i, j, QTableWidgetItem(str(v)))


class DialogoAlteracoes(QDialog):
    """Resumo por registro e campo, e o detalhe do grupo escolhido."""

    def __init__(self, titulo, mudancas, observacao="", pai=None):
        super().__init__(pai)
        self.setWindowTitle(titulo)
        self.resize(900, 600)
        self.mudancas = mudancas
        lay = QVBoxLayout(self)

        if not mudancas:
            texto = observacao or "Nenhuma alteração."
        else:
            texto = "%d alterações." % len(mudancas)
            if observacao:
                texto += " " + observacao
        self.rotulo = QLabel(texto)
        lay.addWidget(self.rotulo)

        self.resumo = _tabela(["Registro", "Campo", "Tipo", "Quantidade"])
        self.grupos = alt.resumir(mudancas)
        _preencher(self.resumo, [(r, c, TIPOS.get(t, t), n)
                                 for r, c, t, n in self.grupos])
        self.resumo.itemSelectionChanged.connect(self._mostrar_grupo)
        lay.addWidget(self.resumo, 1)

        self.aviso = QLabel("")
        definir_papel(self.aviso, "dica")
        lay.addWidget(self.aviso)
        self.detalhe = _tabela(["Linha", "Antes", "Depois"])
        lay.addWidget(self.detalhe, 2)

        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.reject)
        rodape = QHBoxLayout()
        rodape.addStretch(1)
        rodape.addWidget(fechar)
        lay.addLayout(rodape)
        if self.grupos:
            self.resumo.selectRow(0)

    def _mostrar_grupo(self):
        linhas = self.resumo.selectionModel().selectedRows()
        if not linhas:
            return
        reg, campo, tipo, _n = self.grupos[linhas[0].row()]
        itens = [a for a in self.mudancas
                 if a["reg"] == reg and a.get("campo", "") == campo
                 and a["tipo"] == tipo]
        mostrar = itens[:LIMITE_DETALHE]
        if tipo == "campo":
            dados = [(a["linha"], a["de"], a["para"]) for a in mostrar]
        elif tipo == "incluido":
            dados = [(a["linha"], "", a["conteudo"]) for a in mostrar]
        else:
            dados = [(a["linha"], a["conteudo"], "") for a in mostrar]
        _preencher(self.detalhe, dados)
        self.aviso.setText(
            "Mostrando %d de %d." % (len(mostrar), len(itens))
            if len(itens) > LIMITE_DETALHE else "")


class DialogoVersoes(QDialog):
    """As versões do período aberto. `restaurar` pede à janela que traga a
    versão escolhida para o editor (a janela decide sobre as alterações
    pendentes)."""

    restaurar = pyqtSignal(int)

    COLUNAS = ["Nº", "Data", "Origem", "Registros", "Tamanho", "Alterações",
               "Validada no PVA", "Observação"]

    def __init__(self, chave, titulo="Versões do arquivo", pai=None):
        super().__init__(pai)
        self.chave = chave
        self.setWindowTitle(titulo)
        self.resize(1000, 480)
        lay = QVBoxLayout(self)
        dica = QLabel("Cada conteúdo que passou pelo programa: as "
                      "importações (como a exportação do ERP) e cada "
                      "salvamento. Selecione duas versões para compará-las.")
        dica.setWordWrap(True)
        definir_papel(dica, "dica")
        lay.addWidget(dica)

        self.tabela = _tabela(self.COLUNAS)
        self.tabela.itemSelectionChanged.connect(self._habilitar)
        lay.addWidget(self.tabela, 1)

        botoes = QHBoxLayout()
        self.b_alteracoes = QPushButton("Ver alterações…")
        self.b_comparar = QPushButton("Comparar…")
        self.b_restaurar = QPushButton("Restaurar")
        self.b_validada = QPushButton("Marcar como validada no PVA")
        for b, f in ((self.b_alteracoes, self.ver_alteracoes),
                     (self.b_comparar, self.comparar),
                     (self.b_restaurar, self._pedir_restauracao),
                     (self.b_validada, self.alternar_validada)):
            b.clicked.connect(f)
            botoes.addWidget(b)
        botoes.addStretch(1)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.reject)
        botoes.addWidget(fechar)
        lay.addLayout(botoes)
        self.janelas = []
        self.recarregar()

    # ----------------------------------------------------------- dados
    def recarregar(self):
        self.lista = versoes.listar(*self.chave)
        linhas = []
        for v in self.lista:
            obs = [v.get("observacao") or ""]
            if v.get("restaurada"):
                obs.append("restaura a v%d" % v["restaurada"])
            if not v["existe"]:
                obs.append("arquivo apagado pela limpeza")
            linhas.append((
                v["numero"], _data(v.get("criada_em")),
                versoes.ORIGENS.get(v["origem"], v["origem"]),
                v.get("registros") or "", _tamanho(v.get("tamanho") or 0),
                v.get("n_alteracoes") or "",
                _data(v.get("validada_em")) if v.get("validada_em") else "",
                "; ".join(o for o in obs if o)))
        _preencher(self.tabela, linhas)
        self._habilitar()

    def selecionadas(self):
        rows = sorted(i.row() for i in
                      self.tabela.selectionModel().selectedRows())
        return [self.lista[r] for r in rows]

    def _habilitar(self):
        sel = self.selecionadas()
        um = len(sel) == 1
        self.b_alteracoes.setEnabled(um and sel[0].get("base") is not None)
        self.b_comparar.setEnabled(len(sel) == 2
                                   and all(v["existe"] for v in sel))
        self.b_restaurar.setEnabled(um and sel[0]["existe"])
        self.b_validada.setEnabled(um)
        self.b_validada.setText(
            "Desmarcar validada" if um and sel[0].get("validada_em")
            else "Marcar como validada no PVA")

    # ---------------------------------------------------------- ações
    def _mostrar(self, dlg):
        self.janelas.append(dlg)
        dlg.finished.connect(lambda _c=0: self.janelas.remove(dlg)
                             if dlg in self.janelas else None)
        dlg.show()
        return dlg

    def ver_alteracoes(self):
        v = self.selecionadas()[0]
        return self._mostrar(DialogoAlteracoes(
            "Alterações da v%d (desde a v%d)" % (v["numero"], v["base"]),
            versoes.alteracoes(*self.chave, v["numero"]),
            v.get("observacao") or "", self))

    def comparar(self):
        from sped_tables.aplicacao.sessao import comparar_versoes
        a, b = self.selecionadas()
        try:
            mudancas = comparar_versoes(*self.chave, a["numero"], b["numero"])
        except FileNotFoundError as e:
            QMessageBox.warning(self, "Comparar versões", str(e))
            return None
        return self._mostrar(DialogoAlteracoes(
            "Da v%d para a v%d" % (a["numero"], b["numero"]), mudancas,
            pai=self))

    def _pedir_restauracao(self):
        self.restaurar.emit(self.selecionadas()[0]["numero"])

    def alternar_validada(self):
        v = self.selecionadas()[0]
        versoes.marcar_validada(*self.chave, v["numero"],
                                validada=not v.get("validada_em"))
        linha = self.tabela.currentRow()
        self.recarregar()
        self.tabela.selectRow(linha)
