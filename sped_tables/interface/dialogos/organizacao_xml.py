# -*- coding: utf-8 -*-
"""Organização dos XMLs (Full System): a pasta de entrada, a estratégia e
o prazo de guarda. `PainelOrganizacao` é um widget só, para o diálogo das
Configurações e para a página do instalador."""

import os

from PyQt6.QtWidgets import (
    QCheckBox, QDialog, QFileDialog, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QRadioButton, QSpinBox, QVBoxLayout, QWidget,
)

from sped_tables.aplicacao import organizacao_xml as caso
from sped_tables.dominio import organizacao_xml as org_mod
from sped_tables.interface import tema_tokens as megui


class PainelOrganizacao(QWidget):
    """Os campos da organização; `organizacao()` devolve a
    `Organizacao`, ou None enquanto não há pasta de entrada."""

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(megui.ESPACO["3"])

        caixa = QGroupBox("Pasta de entrada dos XMLs soltos")
        linha = QHBoxLayout(caixa)
        self.ed_entrada = QLineEdit()
        self.ed_entrada.setPlaceholderText("Onde os XMLs chegam (as "
                                           "subpastas entram)")
        linha.addWidget(self.ed_entrada, 1)
        b = QPushButton("Escolher…")
        b.clicked.connect(self._escolher)
        linha.addWidget(b)
        v.addWidget(caixa)

        cartoes = QHBoxLayout()
        self.rb_entrada = QRadioButton("Organizar na própria pasta")
        self.rb_appdata = QRadioButton("Recortar para a pasta do programa")
        for botao, texto in (
                (self.rb_entrada, "Cria, dentro da pasta de entrada, uma "
                 "pasta por CNPJ da empresa e por mês da emissão. Os XMLs "
                 "continuam onde a equipe já os procura."),
                (self.rb_appdata, "Tira os XMLs da pasta de entrada e os "
                 "guarda, por CNPJ e mês, na pasta de dados do programa. A "
                 "entrada fica vazia, pronta para o próximo lote.")):
            cartao = QGroupBox()
            interno = QVBoxLayout(cartao)
            interno.addWidget(botao)
            dica = QLabel(texto)
            dica.setWordWrap(True)
            dica.setProperty("role", "dica")
            interno.addWidget(dica)
            cartoes.addWidget(cartao, 1)
        self.rb_entrada.setChecked(True)
        v.addLayout(cartoes)

        caixa = QGroupBox("Por quanto tempo guardar")
        lp = QVBoxLayout(caixa)
        linha = QHBoxLayout()
        self.sp_meses = QSpinBox()
        self.sp_meses.setRange(1, 600)
        self.sp_meses.setValue(org_mod.PRAZO_LEGAL)
        self.sp_meses.setSuffix(" meses")
        self.sp_meses.valueChanged.connect(self._atualizar_aviso)
        linha.addWidget(self.sp_meses)
        self.ck_nunca = QCheckBox("Nunca apagar")
        self.ck_nunca.toggled.connect(self._atualizar_aviso)
        linha.addWidget(self.ck_nunca)
        linha.addStretch(1)
        lp.addLayout(linha)
        dica = QLabel("Conta pelo mês da emissão. Antes de apagar, o "
                      "programa mostra a lista e pede confirmação.")
        dica.setWordWrap(True)
        dica.setProperty("role", "dica")
        lp.addWidget(dica)
        self.lbl_aviso = QLabel("")
        self.lbl_aviso.setWordWrap(True)
        self.lbl_aviso.setProperty("role", "aviso")
        lp.addWidget(self.lbl_aviso)
        v.addWidget(caixa)
        self._atualizar_aviso()

    def _escolher(self):
        pasta = QFileDialog.getExistingDirectory(self, "Pasta de entrada")
        if pasta:
            self.ed_entrada.setText(os.path.normpath(pasta))

    def _atualizar_aviso(self, *_):
        self.sp_meses.setEnabled(not self.ck_nunca.isChecked())
        aviso = org_mod.aviso_de_retencao(
            None if self.ck_nunca.isChecked() else self.sp_meses.value())
        self.lbl_aviso.setText(aviso or "")
        self.lbl_aviso.setHidden(not aviso)

    def mostrar(self, org):
        if org is None:
            return
        self.ed_entrada.setText(org.pasta_entrada)
        (self.rb_appdata if org.estrategia == org_mod.APPDATA
         else self.rb_entrada).setChecked(True)
        self.ck_nunca.setChecked(org.retencao_meses is None)
        if org.retencao_meses is not None:
            self.sp_meses.setValue(org.retencao_meses)
        self._atualizar_aviso()

    def organizacao(self):
        entrada = self.ed_entrada.text().strip()
        if not entrada:
            return None
        if self.rb_appdata.isChecked():
            estrategia, raiz = org_mod.APPDATA, caso.raiz_appdata()
        else:
            estrategia, raiz = org_mod.NA_ENTRADA, entrada
        meses = None if self.ck_nunca.isChecked() else self.sp_meses.value()
        return org_mod.Organizacao(estrategia, entrada, raiz, meses)


class DialogoOrganizacao(QDialog):
    def __init__(self, atual=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Organização dos XMLs")
        lay = QVBoxLayout(self)
        self.painel = PainelOrganizacao()
        self.painel.mostrar(atual)
        lay.addWidget(self.painel)
        rod = QHBoxLayout()
        rod.addStretch(1)
        b_cancelar = QPushButton("Cancelar")
        b_cancelar.clicked.connect(self.reject)
        rod.addWidget(b_cancelar)
        b_gravar = QPushButton("Gravar")
        b_gravar.setProperty("role", "primario")
        b_gravar.clicked.connect(self._gravar)
        rod.addWidget(b_gravar)
        lay.addLayout(rod)
        self.setMinimumWidth(620)

    def _gravar(self):
        if self.painel.organizacao() is None:
            self.painel.ed_entrada.setFocus()
            return
        self.accept()
