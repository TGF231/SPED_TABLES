# -*- coding: utf-8 -*-
"""A tela de *Importar XMLs*: as diferenças por seção, o
lado do erro e as correções (`dominio/comparacao_xml.py`).

A tela não confere nem corrige: pede ao domínio e mostra. Os XMLs vêm do
lote da sessão — trocar de seção ou corrigir nunca relê a pasta; só o
*Trocar XMLs…* relê.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView, QDialog, QHBoxLayout, QLabel, QPushButton, QStackedWidget, QTabBar, QTableWidget, QTableWidgetItem,
    QVBoxLayout,
)

from sped_tables import version
from sped_tables.dominio import comparacao_xml as cx
from sped_tables.dominio import referencias
from sped_tables.dominio.sped_model import EntradaInvalida
from sped_tables.interface import tema
from sped_tables.interface.comum import (
    calcular, definir_papel, exportar_csv, informar, ler_pasta_xml,
    nfes_do_lote, proximo,
)
from sped_tables.interface.aviso_embutido import Caixa

COLUNAS = ["Nota", "Item", "Campo", "XML", "Arquivo", "Lado", "O que fazer"]
TITULO = "Importar XMLs"


def classificador():
    """O classificador de NCM da base de referência, sem perguntar nada:
    sem ele, as rotinas que precisam das tabelas ficam de fora (aviso)."""
    return referencias.atual().classificador_ncm()


def comparar(janela):
    """Compara o arquivo aberto da janela com o lote de XMLs da sessão."""
    lote = janela.sessao.xmls
    nfes = nfes_do_lote(lote) if lote is not None else []
    return cx.comparar(janela.doc, nfes, janela._empresa_da_sessao(),
                       janela.correlacoes_cfop, classificador())


class DialogoComparacaoXml(QDialog):

    def __init__(self, janela, comparacao, parent=None):
        super().__init__(parent or janela)
        self.j = janela
        self.doc = janela.doc
        self.setWindowTitle(TITULO)
        self.resize(1100, 640)
        self.comparacao = None
        self.secoes = []

        lay = QVBoxLayout(self)
        topo = QHBoxLayout()
        self.lbl_lote = QLabel()
        definir_papel(self.lbl_lote, "dica")
        topo.addWidget(self.lbl_lote, 1)
        self.b_trocar = QPushButton("Trocar XMLs…")
        self.b_trocar.clicked.connect(self.trocar_xmls)
        topo.addWidget(self.b_trocar)
        lay.addLayout(topo)

        self.lbl_avisos = QLabel()
        self.lbl_avisos.setWordWrap(True)
        definir_papel(self.lbl_avisos, "aviso")
        lay.addWidget(self.lbl_avisos)

        self.abas = QTabBar()
        self.abas.setExpanding(False)
        self.abas.currentChanged.connect(lambda _i: self._preencher())
        lay.addWidget(self.abas)

        self.pilha = QStackedWidget()
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(
            QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tabela.horizontalHeader().setStretchLastSection(True)
        self.tabela.itemSelectionChanged.connect(self._habilitar)
        self.lbl_vazio = QLabel("Nada a apontar nesta parte.")
        self.lbl_vazio.setAlignment(Qt.AlignmentFlag.AlignCenter)
        definir_papel(self.lbl_vazio, "dica")
        self.pilha.addWidget(self.tabela)
        self.pilha.addWidget(self.lbl_vazio)
        lay.addWidget(self.pilha, 1)

        botoes = QHBoxLayout()
        self.b_seguras = QPushButton()
        self.b_seguras.clicked.connect(self.corrigir_seguras)
        botoes.addWidget(self.b_seguras)
        self.b_selecionadas = QPushButton("Corrigir selecionadas")
        self.b_selecionadas.clicked.connect(self.corrigir_selecionadas)
        botoes.addWidget(self.b_selecionadas)
        # refazer pelo XML ainda não cumpre o critério de uma release
        self.b_refazer = None
        if not version.e_release():
            self.b_refazer = QPushButton(
                "Refazer pelo XML as notas de compra selecionadas")
            self.b_refazer.clicked.connect(self.refazer_pelo_xml)
            botoes.addWidget(self.b_refazer)
        # o resumo da NFC-e grava e ainda não passou no PVA
        self.b_nfce = None
        if not version.e_release():
            self.b_nfce = QPushButton(
                "Refazer pelos XMLs o resumo das NFC-e selecionadas")
            self.b_nfce.clicked.connect(self.refazer_nfce)
            botoes.addWidget(self.b_nfce)
        botoes.addStretch(1)
        self.b_exportar = QPushButton("Exportar…")
        self.b_exportar.clicked.connect(self.exportar)
        botoes.addWidget(self.b_exportar)
        b_fechar = QPushButton("Fechar")
        b_fechar.clicked.connect(self.reject)
        botoes.addWidget(b_fechar)
        lay.addLayout(botoes)

        self.atualizar(comparacao, primeira=True)

    # ------------------------------------------------------------ dados

    def _secao_atual(self):
        i = self.abas.currentIndex()
        return self.comparacao.secoes[i] if 0 <= i < len(
            self.comparacao.secoes) else None

    def atualizar(self, comparacao, primeira=False):
        """Mostra `comparacao`, mantendo a seção aberta. Na primeira vez,
        abre na primeira seção que tem diferença."""
        atual = None if primeira or self.comparacao is None else \
            self._secao_atual()
        self.comparacao = comparacao
        lote = self.j.sessao.xmls
        self.lbl_lote.setText("%d XML(s) · %s" % (
            comparacao.xmls, getattr(self.j.sessao, "origem_xmls", "") or
            ("lote" if lote is not None else "")))
        self.lbl_avisos.setText("\n".join(comparacao.avisos))
        self.lbl_avisos.setVisible(bool(comparacao.avisos))
        self.abas.blockSignals(True)
        while self.abas.count():
            self.abas.removeTab(0)
        self.secoes = []
        for s in comparacao.secoes:
            titulo = cx.TITULOS[s]
            self.secoes.append(titulo)
            self.abas.addTab("%s %d" % (titulo, len(comparacao.da_secao(s))))
        if atual is None:
            atual = next((s for s in comparacao.secoes
                          if comparacao.da_secao(s)), comparacao.secoes[0])
        self.abas.setCurrentIndex(comparacao.secoes.index(atual))
        self.abas.blockSignals(False)
        self._preencher()

    def _preencher(self):
        secao = self._secao_atual()
        difs = self.comparacao.da_secao(secao) if secao else []
        self._linhas = difs
        self.pilha.setCurrentWidget(self.tabela if difs else self.lbl_vazio)
        pal = tema.atual()
        self.tabela.clearSelection()
        self.tabela.setRowCount(len(difs))
        for i, d in enumerate(difs):
            fazer = d.explicacao.rstrip()
            if fazer and not fazer.endswith("."):
                fazer += "."
            if d.sugestao:
                fazer += " Sugerido: %s." % d.sugestao
            fazer = ("Seguro. " if d.segura else "Precisa de você. ") + fazer
            vals = [d.nota, d.item, d.campo, d.valor_xml, d.valor_arquivo,
                    cx.LADOS[d.lado], fazer]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(str(v))
                if c == 5:
                    it.setForeground(QColor(
                        pal.info if d.lado == cx.SEM_XML else pal.bad))
                elif c == 6:
                    it.setForeground(QColor(pal.ok if d.segura else pal.warn))
                self.tabela.setItem(i, c, it)
        self.tabela.resizeColumnsToContents()
        self._habilitar()

    def _selecionadas(self):
        linhas = {i.row() for i in self.tabela.selectedIndexes()}
        return [self._linhas[r] for r in sorted(linhas)
                if r < len(self._linhas)]

    def _habilitar(self):
        n = len(self.comparacao.seguras())
        self.b_seguras.setText("Corrigir o que é seguro (%d)" % n)
        self.b_seguras.setEnabled(n > 0)
        corrigiveis = [d for d in self._selecionadas()
                       if d.secao in cx.ORDEM_SEGURA + (cx.REGIME,)]
        self.b_selecionadas.setEnabled(bool(corrigiveis))
        if self.b_refazer is not None:
            self.b_refazer.setEnabled(bool(self._chaves_selecionadas()))
        if self.b_nfce is not None:
            self.b_nfce.setEnabled(bool(self._nfce_selecionadas()))

    def _arquivo_trocado(self):
        """A janela é solta: o arquivo pode ter sido fechado ou trocado
        enquanto ela estava aberta. Nesse caso ela se fecha sem gravar."""
        if self.j.doc is self.doc:
            return False
        self.reject()
        return True

    def _refazer(self):
        if self._arquivo_trocado():
            return
        self.atualizar(comparar(self.j))

    # ------------------------------------------------------------ ações

    def trocar_xmls(self):
        if self._arquivo_trocado():
            return
        if ler_pasta_xml(self.j, TITULO, "Pasta dos XMLs do período (as "
                         "subpastas entram)", reler=True) is None:
            return
        self._refazer()

    def _depois_de_corrigir(self, res, mexeu_situacao):
        """Grava o efeito, refaz a comparação e dá o aviso com o próximo
        passo — refazer o resumo e a apuração."""
        doc = self.doc
        aplicadas = sum(res.aplicadas.values())
        msg = "%d correção(ões) gravada(s)." % aplicadas
        for s, n in res.aplicadas.items():
            if n:
                msg += "\n• %s: %d" % (cx.TITULOS[s], n)
        if mexeu_situacao and doc.layout == "ICMS" and \
                res.aplicadas.get(cx.DATAS):
            # o ICMS da saída extemporânea vira débito especial (E110)
            calcular(self.j, TITULO, doc.recalcular_e110)
        if res.parou_em:
            msg += ("\n\nParou em %s: %s"
                    % (cx.TITULOS[res.parou_em], res.erro))
        if aplicadas:
            self.j._marcar_alterado()
            self.j._montar_abas()
        self._refazer()
        if doc.layout == "ICMS":
            passos = (proximo(self.j, "act_recalc_c190_massa"),
                      proximo(self.j, "act_apuracao_icms"))
        else:
            passos = (proximo(self.j, "act_recalc_m"),)
        informar(self.j, TITULO, msg, proximos=passos if aplicadas else ())

    def corrigir_seguras(self):
        seguras = self.comparacao.seguras()
        if self._arquivo_trocado() or not seguras:
            return
        contagem = "\n".join(
            "• %s: %d" % (cx.TITULOS[s], len([d for d in seguras
                                               if d.secao == s]))
            for s in cx.ORDEM_SEGURA if any(d.secao == s for d in seguras))
        if Caixa.question(
                self, TITULO,
                "Corrigir de uma vez o que tem uma resposta só:\n\n%s\n\n"
                "CST, CFOP e o imposto das compras que depende do crédito da "
                "sua empresa ficam para você decidir."
                % contagem) != Caixa.StandardButton.Yes:
            return
        mexeu = any(d.campo == "COD_SIT" for d in seguras)
        lote = self.j.sessao.xmls
        res = cx.corrigir_seguras(
            self.doc, nfes_do_lote(lote) if lote is not None else [],
            self.j._empresa_da_sessao(), self.j.correlacoes_cfop,
            classificador())
        self._depois_de_corrigir(res, mexeu)

    def corrigir_selecionadas(self):
        escolhidas = [d for d in self._selecionadas()
                      if d.secao in cx.ORDEM_SEGURA + (cx.REGIME,)]
        if self._arquivo_trocado() or not escolhidas:
            return
        mexeu = any(d.campo == "COD_SIT" for d in escolhidas)
        res = cx.corrigir(self.doc, self.j._empresa_da_sessao(), escolhidas)
        self._depois_de_corrigir(res, mexeu)

    def _chaves_selecionadas(self):
        """As chaves das notas de compra das linhas escolhidas."""
        i = self.doc._ix("C100", "CHV_NFE")
        uids = {r.uid: r for r in self.doc.registros}
        chaves = set()
        for d in self._selecionadas():
            if d.secao == cx.NFCE:
                continue            # a NFC-e tem o botão dela
            o = d.origem
            nfe = o[0] if isinstance(o, tuple) and o else o
            chave = getattr(nfe, "chave", None)
            if not chave and d.uid in uids:
                reg = uids[d.uid]
                while reg is not None and reg.reg != "C100":
                    reg = reg.pai
                if reg is not None and i is not None:
                    chave = (reg.valor(i) or "").strip()
            if chave:
                chaves.add(chave)
        return chaves

    def _nfce_selecionadas(self):
        return {d.origem for d in self._selecionadas()
                if d.secao == cx.NFCE}

    def refazer_nfce(self):
        """Refaz o resumo das NFC-e escolhidas pelos itens dos XMLs."""
        notas = self._nfce_selecionadas()
        if self._arquivo_trocado() or not notas:
            return
        if Caixa.question(
                self, TITULO,
                "Refazer o resumo de %d NFC-e pelos itens dos XMLs?\n\n"
                "Os valores passam a ser os do XML. Confira antes: o XML do "
                "caixa também erra (alíquota de outro regime, por exemplo)."
                % len(notas)) != Caixa.StandardButton.Yes:
            return
        lote = self.j.sessao.xmls
        try:
            res = cx.refazer_resumo_nfce(
                self.doc, nfes_do_lote(lote) if lote is not None else [],
                notas)
            feito = cx.Correcao(aplicadas={cx.NFCE: res["documentos"]})
        except EntradaInvalida as exc:
            feito = cx.Correcao(parou_em=cx.NFCE, erro=str(exc))
        self._depois_de_corrigir(feito, False)

    def refazer_pelo_xml(self):
        if self._arquivo_trocado():
            return
        chaves = self._chaves_selecionadas()
        if chaves:
            self.j.refazer_compras_pelo_xml(chaves, depois=self._refazer)

    def exportar(self):
        def linhas():
            for s in self.comparacao.secoes:
                for d in self.comparacao.da_secao(s):
                    yield [cx.TITULOS[s], d.nota, d.item, d.campo,
                           d.valor_xml, d.valor_arquivo, cx.LADOS[d.lado],
                           ("Seguro. " if d.segura else "Precisa de você. ")
                           + d.explicacao, d.sugestao]
        exportar_csv(self, TITULO, "comparacao_xmls.csv",
                     ["Seção"] + COLUNAS[:-1] + ["O que fazer", "Sugerido"],
                     linhas())
