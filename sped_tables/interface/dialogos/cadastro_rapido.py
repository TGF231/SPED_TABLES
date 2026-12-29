# -*- coding: utf-8 -*-
"""Cadastro rápido de empresa: pelo SPED, por um XML ou pela consulta
pública do CNPJ.

Os três atalhos só **preenchem** o formulário de sempre
(`FormularioEmpresa`) para a pessoa conferir; grava o botão *Gravar
cadastro*. Empresa já cadastrada é **atualizada** — nome, UF e o regime
que a fonte disser —, sem perder o resto do cadastro (fontes de XML, CST
sem crédito, tabela CSOSN). A consulta só roda no clique e manda só o CNPJ
(`infra/consulta_cnpj.py`).
"""

import copy

from PyQt6.QtWidgets import (
    QDialog, QFileDialog, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QVBoxLayout,
)

from sped_tables.dominio import empresas as emp_mod
from sped_tables.dominio import xml_fiscal as xf
from sped_tables.infra import cadastro, consulta_cnpj
from sped_tables.interface import tema_tokens as megui
from sped_tables.interface.comum import (definir_papel, em_segundo_plano,
                                         informar, respostas_da_sessao,
                                         rolavel)
from sped_tables.interface.formulario_empresa import FormularioEmpresa
from sped_tables.infra.paralelo import Cancelado
from sped_tables.interface.aviso_embutido import Caixa

E = megui.ESPACO


class DialogoCadastroRapido(QDialog):
    def __init__(self, parent=None, doc=None):
        super().__init__(parent)
        self.setWindowTitle("Nova empresa")
        self.doc = doc
        self.empresa = None
        self.resize(760, 760)
        lay = QVBoxLayout(self)
        lay.setSpacing(E["3"])

        linha = QHBoxLayout()
        linha.addWidget(QLabel("CNPJ"))
        self.ed_cnpj = QLineEdit()
        self.ed_cnpj.setPlaceholderText("só números ou formatado")
        linha.addWidget(self.ed_cnpj, 1)
        # sem internet e sem SPED/XML à mão: o formulário em branco
        b_mao = QPushButton("Preencher à mão")
        b_mao.clicked.connect(self.a_mao)
        linha.addWidget(b_mao)
        lay.addLayout(linha)
        self.lbl_cnpj = QLabel("")
        self.lbl_cnpj.setWordWrap(True)
        lay.addWidget(self.lbl_cnpj)

        cartoes = QHBoxLayout()
        for titulo, texto, botao, slot in (
                ("Do SPED", "CNPJ, nome, UF e (no EFD Contribuições) o "
                 "regime de PIS/COFINS do 0000/0110.",
                 "Do SPED aberto" if doc is not None else "Escolher SPED…",
                 self.do_sped),
                ("De um XML", "Nome e UF da empresa na nota; o CRT do "
                 "emitente diz se é do Simples.", "Escolher XML…",
                 self.do_xml),
                ("Consulta pública", "Pela base da Receita (BrasilAPI, com "
                 "a Minha Receita de reserva). Envia só o CNPJ.",
                 "Consultar CNPJ", self.da_consulta)):
            cx = QGroupBox(titulo)
            v = QVBoxLayout(cx)
            dica = QLabel(texto)
            dica.setWordWrap(True)
            dica.setProperty("role", "dica")
            v.addWidget(dica, 1)
            b = QPushButton(botao)
            b.clicked.connect(slot)
            v.addWidget(b)
            cartoes.addWidget(cx, 1)
        lay.addLayout(cartoes)

        self.form = FormularioEmpresa("Dados da empresa", self.gravar)
        self.form.b_gravar.hide()          # o botão do diálogo grava
        lay.addWidget(rolavel(self.form), 1)

        rod = QHBoxLayout()
        rod.addStretch(1)
        b_cancelar = QPushButton("Cancelar")
        b_cancelar.clicked.connect(self.reject)
        rod.addWidget(b_cancelar)
        self.b_gravar = QPushButton("Gravar cadastro")
        self.b_gravar.setProperty("role", "primario")
        self.b_gravar.setEnabled(False)
        self.b_gravar.clicked.connect(self.gravar)
        rod.addWidget(self.b_gravar)
        lay.addLayout(rod)

    # ------------------------------------------------------------ fontes
    def _cnpj(self):
        return emp_mod.so_digitos(self.ed_cnpj.text())

    def _aviso(self, texto, papel="erro"):
        self.lbl_cnpj.setText(texto)
        definir_papel(self.lbl_cnpj, papel)

    def do_sped(self):
        doc = self.doc
        if doc is None:
            caminho, _ = QFileDialog.getOpenFileName(
                self, "SPED da empresa", "",
                "Arquivos SPED (*.txt);;Todos os arquivos (*)")
            if not caminho:
                return
            from sped_tables.dominio.sped_model import SpedDocument
            try:
                doc = SpedDocument.carregar(caminho)
            except Exception as exc:                        # noqa: BLE001
                Caixa.warning(self, "Nova empresa",
                                    "Não foi possível ler o SPED: %s" % exc)
                return
        emp = emp_mod.empresa_do_arquivo(doc)
        if not emp.cnpj:
            self._aviso("O arquivo não traz CNPJ no registro 0000.")
            return
        self._preencher(emp, com_regime=doc.layout == "CONTRIB",
                        origem="o SPED")

    def do_xml(self):
        caminho, _ = QFileDialog.getOpenFileName(
            self, "XML de uma nota da empresa", "",
            "XML (*.xml);;Todos os arquivos (*)")
        if not caminho:
            return
        try:
            nota = xf.ler_documento(caminho)
        except OSError as exc:
            self._aviso("Não foi possível ler o XML: %s" % exc)
            return
        if not isinstance(nota, xf.NFe):
            self._aviso("O arquivo não é o XML de uma NF-e/NFC-e.")
            return
        cnpj = self._cnpj() or emp_mod.so_digitos(
            nota.emit.cnpj if nota.emit else "")
        emp = emp_mod.a_partir_do_xml(nota, cnpj)
        if emp is None:
            self._aviso("O CNPJ informado não é o emitente nem o "
                        "destinatário dessa nota.")
            return
        self._preencher(emp, com_regime=emp.regime_federal == "simples",
                        origem="o XML")

    def a_mao(self):
        cnpj = self._cnpj()
        if not emp_mod.cnpj_valido(cnpj):
            self._aviso("CNPJ inválido: confira os dígitos.")
            return
        self._preencher(emp_mod.Empresa(cnpj=cnpj), com_regime=False,
                        origem="o CNPJ digitado")

    def da_consulta(self):
        cnpj = self._cnpj()
        if not emp_mod.cnpj_valido(cnpj):
            self._aviso("CNPJ inválido: confira os dígitos antes de "
                        "consultar.")
            return
        titulo = "Consulta de CNPJ"
        try:
            dados = em_segundo_plano(
                self, titulo, "Consultando a base pública da Receita…",
                lambda _p, cancelar: consulta_cnpj.consultar(
                    cnpj, cancelar=cancelar))
        except Cancelado:
            return
        except consulta_cnpj.ConsultaFalhou as exc:
            informar(self, titulo, str(exc))
            return
        emp = emp_mod.a_partir_da_consulta(dados, cnpj)
        self._preencher(emp, com_regime=dados.get("regime") is not None,
                        origem="a consulta (%s)" % dados.get("fonte", ""))

    # ------------------------------------------------------------- dados
    def _preencher(self, novo, com_regime, origem):
        """Mostra no formulário a empresa da fonte. Já cadastrada, parte do
        cadastro e troca só o que a fonte sabe."""
        existente = cadastro.carregar_empresas().get(novo.cnpj)
        if existente is not None:
            base = copy.deepcopy(existente)
            base.nome = novo.nome or base.nome
            base.uf = novo.uf or base.uf
            if com_regime:
                for campo in ("regime_federal", "regime_pis_cofins",
                              "aliq_pis_saida", "aliq_cofins_saida",
                              "aliq_pis_credito", "aliq_cofins_credito"):
                    setattr(base, campo, getattr(novo, campo))
            novo = base
        self.empresa = novo
        self.ed_cnpj.setText(emp_mod.formatar_cnpj(novo.cnpj))
        self.form.mostrar(novo)
        self.b_gravar.setEnabled(True)
        self._aviso(
            ("Já cadastrada: os dados vindos de %s atualizam o cadastro. "
             if existente is not None else "Preenchido com %s. ") % origem
            + "Confira antes de gravar.", "dica")

    def gravar(self):
        if self.empresa is None:
            return
        e = self.form.aplicar(self.empresa)
        if e is None:
            return
        mapa = cadastro.carregar_empresas()
        mapa[e.cnpj] = e
        cadastro.manter_respostas(mapa)
        respostas_da_sessao(self, mapa)
        try:
            cadastro.salvar_empresas(mapa)
        except Exception as exc:                            # noqa: BLE001
            Caixa.critical(self, "Nova empresa", str(exc))
            return
        self.accept()
