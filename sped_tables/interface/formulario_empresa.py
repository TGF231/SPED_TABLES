# -*- coding: utf-8 -*-
"""O formulário de uma `Empresa`, um só para as duas telas que o usam.

O painel de empresas e o diálogo de rotinas tinham cada um a sua cópia —
com campos diferentes (o painel não editava o CST sem crédito, o diálogo não
mostrava a UF) e com a normalização da alíquota tendo de ser consertada duas
vezes. Agora os dois montam este formulário e só decidem o que fazer ao
gravar.
"""

import datetime

from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QGridLayout, QGroupBox, QLineEdit, QPushButton, QVBoxLayout, QWidget,
)

from sped_tables.dominio import empresas as emp_mod
from sped_tables.dominio import fontes_xml
from sped_tables.dominio import referencias
from sped_tables.interface import tema_tokens as megui
from sped_tables.interface.comum import campo
from sped_tables.interface.formulario_fontes import EditorFontesXml
from sped_tables.interface.aviso_embutido import Caixa


class FormularioEmpresa(QWidget):
    """Campos da empresa em três cartões — Empresa, PIS/COFINS e ICMS —, com
    o rótulo em cima de cada campo, e o botão principal *Gravar cadastro*
    (que chama `ao_gravar`). O `titulo` é o da primeira seção.

    Até a 1.1.0-dev.30 era um `QFormLayout` só, de 13 linhas: o rótulo mais
    comprido decidia a coluna dos campos, a lista do código de receita
    alargava a janela inteira, e numa tela mais baixa que o mínimo os campos
    se sobrepunham. Quem põe o formulário numa coluna estreita o envolve em
    `comum.rolavel`.
    """

    def __init__(self, titulo, ao_gravar, parent=None, gravavel=True):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(megui.ESPACO["3"])

        # ---- quem é a empresa
        self.ed_cnpj = QLineEdit()
        self.ed_cnpj.setReadOnly(True)
        self.ed_nome = QLineEdit()
        self.ed_uf = QLineEdit()
        self.cb_federal = self._combo(emp_mod.REGIMES_FEDERAIS)
        self.cb_federal.currentIndexChanged.connect(self._federal_mudou)
        self.cb_ativ = self._combo(emp_mod.ATIVIDADES)
        v.addWidget(self._secao(titulo, (
            ((0, 0, 1, 3), "CNPJ", self.ed_cnpj),
            ((0, 3, 1, 1), "UF", self.ed_uf),
            ((1, 0, 1, 4), "Nome", self.ed_nome),
            ((2, 0, 1, 2), "Regime federal", self.cb_federal),
            ((2, 2, 1, 2), "Atividade", self.cb_ativ))))

        # ---- PIS/COFINS
        self.cb_pc = self._combo(emp_mod.REGIMES_PIS_COFINS)
        self.cb_pc.currentIndexChanged.connect(self._regime_mudou)
        self.ed_pis_s, self.ed_cof_s = QLineEdit(), QLineEdit()
        self.ed_pis_c, self.ed_cof_c = QLineEdit(), QLineEdit()
        self.ed_cst_sem = QLineEdit()
        v.addWidget(self._secao("PIS/COFINS", (
            ((0, 0, 1, 3), "Regime", self.cb_pc),
            ((0, 3, 1, 1), "CST sem crédito", self.ed_cst_sem),
            ((1, 0, 1, 1), "PIS saída", self.ed_pis_s),
            ((1, 1, 1, 1), "COFINS saída", self.ed_cof_s),
            ((1, 2, 1, 1), "PIS crédito", self.ed_pis_c),
            ((1, 3, 1, 1), "COFINS crédito", self.ed_cof_c))))

        # ---- ICMS: código de receita do E116 (tabela da UF) e o CSOSN do
        # fornecedor do Simples no CST das entradas
        self.cb_cod_rec = QComboBox()
        self.cb_cod_rec.setEditable(True)
        # a descrição do código é longa: sem isto a lista alarga a janela
        self.cb_cod_rec.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.cb_cod_rec.setMinimumContentsLength(16)
        self.ed_uf.editingFinished.connect(self._carregar_cod_rec)
        self.ck_csosn = QCheckBox("Converter o CSOSN do Simples em CST")
        self.ck_csosn.setToolTip("Nas entradas, troca o CSOSN do fornecedor "
                                 "do Simples pelo CST correspondente")
        self.ed_origem = QLineEdit()
        self.ed_cst_st = QLineEdit()
        self.ed_csosn = QLineEdit()
        self.ed_csosn.setToolTip(
            "CSOSN=situação, separados por vírgula. Ex.: 101=00, 102=00, "
            "202=10, 500=60")
        v.addWidget(self._secao("ICMS", (
            ((0, 0, 1, 4), "Código de receita do ICMS a recolher (E116)",
             self.cb_cod_rec),
            ((1, 0, 1, 4), None, self.ck_csosn),
            ((2, 0, 1, 2), "Origem da mercadoria", self.ed_origem),
            ((2, 2, 1, 2), "Situação na compra com ST (1403/2403)",
             self.ed_cst_st),
            ((3, 0, 1, 4), "CSOSN → situação", self.ed_csosn))))

        # ---- onde ficam os XMLs: com isto preenchido, ninguém pergunta
        self.fontes = EditorFontesXml()
        self.cx_fontes = self._secao("Onde ficam os XMLs", (
            ((0, 0, 1, 4), None, self.fontes),))
        v.addWidget(self.cx_fontes)

        self.b_gravar = QPushButton("Gravar cadastro")
        self.b_gravar.setProperty("role", "primario")
        self.b_gravar.clicked.connect(ao_gravar)
        v.addWidget(self.b_gravar)
        # sem cadastro (Quick Support): os campos valem para a sessão, e
        # nem o botão de gravar nem as fontes de XML aparecem
        self.cx_fontes.setHidden(not gravavel)
        self.b_gravar.setHidden(not gravavel)
        v.addStretch(1)

    # ------------------------------------------------------------- montagem
    @staticmethod
    def _secao(titulo, campos):
        """Cartão (`QGroupBox`) com os campos numa grade de 4 colunas
        iguais: `((linha, coluna, linhas, colunas), rótulo, widget)`;
        rótulo None põe o widget sem rótulo."""
        caixa = QGroupBox(titulo)
        grade = QGridLayout(caixa)
        grade.setHorizontalSpacing(megui.ESPACO["3"])
        grade.setVerticalSpacing(megui.ESPACO["3"])
        for coluna in range(4):
            grade.setColumnStretch(coluna, 1)
        for posicao, rotulo, widget in campos:
            grade.addWidget(widget if rotulo is None
                            else campo(rotulo, widget), *posicao)
        return caixa

    @staticmethod
    def _combo(opcoes):
        cb = QComboBox()
        for chave, rotulo in opcoes:
            cb.addItem(rotulo, chave)
        return cb

    @staticmethod
    def _selecionar(combo, chave):
        i = combo.findData(chave)
        if i >= 0:
            combo.setCurrentIndex(i)

    def _carregar_cod_rec(self, atual=None):
        """Códigos de receita vigentes da UF, da tabela do PVA. Sem PVA a
        lista vem vazia e o campo aceita digitação."""
        if atual is None:
            atual = self._cod_rec()
        hoje = datetime.date.today().strftime("%d%m%Y")
        cods = referencias.atual().codigos_receita_icms(
            self.ed_uf.text().strip(), hoje)
        self.cb_cod_rec.blockSignals(True)
        self.cb_cod_rec.clear()
        self.cb_cod_rec.addItem("", "")
        for cod in sorted(cods):
            self.cb_cod_rec.addItem("%s — %s" % (cod, cods[cod]), cod)
        i = self.cb_cod_rec.findData(atual)
        if i >= 0:
            self.cb_cod_rec.setCurrentIndex(i)
        else:
            self.cb_cod_rec.setEditText(atual or "")
        self.cb_cod_rec.blockSignals(False)

    def _cod_rec(self):
        texto = self.cb_cod_rec.currentText().strip()
        i = self.cb_cod_rec.findText(texto)
        if i >= 0 and self.cb_cod_rec.itemData(i) is not None:
            return self.cb_cod_rec.itemData(i)
        return texto.split(" ")[0] if texto else ""

    # ---------------------------------------------------------- comportamento
    def _federal_mudou(self):
        """Sugere o regime de PIS/COFINS, sem impor: há exceções."""
        self._selecionar(self.cb_pc, emp_mod.sugerir_regime_pis_cofins(
            self.cb_federal.currentData()))

    def _regime_mudou(self):
        """Preenche as alíquotas nominais do regime escolhido."""
        padrao = emp_mod.ALIQUOTAS.get(self.cb_pc.currentData())
        if not padrao:
            return
        self.ed_pis_s.setText(padrao["pis_saida"])
        self.ed_cof_s.setText(padrao["cofins_saida"])
        self.ed_pis_c.setText(padrao["pis_credito"])
        self.ed_cof_c.setText(padrao["cofins_credito"])

    # -------------------------------------------------------------- dados
    def mostrar(self, empresa):
        """Preenche os campos com a `empresa`, sem disparar a troca de
        alíquotas que a mudança de regime faria."""
        self.cb_pc.blockSignals(True)
        self.cb_federal.blockSignals(True)
        try:
            self.ed_cnpj.setText(emp_mod.formatar_cnpj(empresa.cnpj)
                                 if empresa.cnpj else "")
            self.ed_nome.setText(empresa.nome)
            self.ed_uf.setText(empresa.uf)
            self._selecionar(self.cb_federal, empresa.regime_federal)
            self._selecionar(self.cb_pc, empresa.regime_pis_cofins)
            self._selecionar(self.cb_ativ, empresa.atividade)
            self.ed_pis_s.setText(empresa.aliq_pis_saida)
            self.ed_cof_s.setText(empresa.aliq_cofins_saida)
            self.ed_pis_c.setText(empresa.aliq_pis_credito)
            self.ed_cof_c.setText(empresa.aliq_cofins_credito)
            self.ed_cst_sem.setText(empresa.cst_entrada_sem_credito)
            self._carregar_cod_rec(empresa.cod_rec_icms)
            self.ck_csosn.setChecked(empresa.converter_csosn)
            self.ed_origem.setText(empresa.origem_csosn)
            self.ed_cst_st.setText(empresa.cst_compra_st)
            self.ed_csosn.setText(emp_mod.tabela_csosn_texto(
                empresa.csosn_cst))
            self.fontes.mostrar(fontes_xml.de_lista(empresa.fontes_xml))
        finally:
            self.cb_pc.blockSignals(False)
            self.cb_federal.blockSignals(False)

    def aplicar(self, empresa):
        """Grava os campos na `empresa` e a devolve.

        A alíquota é normalizada aqui: o campo é texto livre e o que estiver
        nele acaba gravado no arquivo fiscal pela rotina de correção — `1.65`
        digitado com ponto ia para o SPED com ponto.

        A tabela CSOSN → situação é conferida antes de tocar na empresa: par
        mal escrito avisa e devolve None, e quem chamou não grava.
        """
        try:
            tabela = emp_mod.tabela_csosn_de_texto(self.ed_csosn.text())
        except ValueError as exc:
            Caixa.warning(self, "Cadastro", str(exc))
            return None
        e = empresa
        e.nome = self.ed_nome.text().strip()
        e.uf = self.ed_uf.text().strip().upper()
        e.regime_federal = self.cb_federal.currentData()
        e.regime_pis_cofins = self.cb_pc.currentData()
        e.atividade = self.cb_ativ.currentData()
        n = emp_mod.normalizar_aliquota
        e.aliq_pis_saida = n(self.ed_pis_s.text())
        e.aliq_cofins_saida = n(self.ed_cof_s.text())
        e.aliq_pis_credito = n(self.ed_pis_c.text())
        e.aliq_cofins_credito = n(self.ed_cof_c.text())
        e.cst_entrada_sem_credito = self.ed_cst_sem.text().strip() or "70"
        e.cod_rec_icms = self._cod_rec()
        e.converter_csosn = self.ck_csosn.isChecked()
        e.origem_csosn = self.ed_origem.text()
        e.cst_compra_st = self.ed_cst_st.text()
        e.csosn_cst = tabela
        e.fontes_xml = fontes_xml.para_lista(self.fontes.fontes())
        e.__post_init__()          # o mesmo funil do cadastro gravado
        return e
