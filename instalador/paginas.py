# -*- coding: utf-8 -*-
"""As páginas do instalador: Modo → Pasta e atalho → (Companion) Empresa
→ XMLs → (Full) Organização dos XMLs → Resumo → Pronto. O Quick vai direto
da pasta ao resumo.

As perguntas reusam os widgets do programa — o cadastro rápido, o editor
das fontes de XML e o painel de organização — e o que se responde só é
gravado ao instalar (`instalacao.preparar_dados`). "Depois" não grava
nada: o programa oferece o passo ao abrir.
"""

import os
import subprocess

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QButtonGroup, QCheckBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QPushButton, QRadioButton, QVBoxLayout, QWidget, QWizard,
    QWizardPage,
)

from instalador import instalacao
from sped_tables.dominio import fontes_xml, modos
from sped_tables.interface.comum import cartao_com_titulo

P_MODO, P_PASTA, P_EMPRESA, P_XMLS, P_ORGANIZACAO, P_RESUMO, P_PRONTO = \
    range(7)


def _dica(texto):
    rotulo = QLabel(texto)
    rotulo.setWordWrap(True)
    rotulo.setProperty("role", "dica")
    return rotulo


class _AgoraOuDepois(QWidget):
    """Duas escolhas — fazer agora (mostra o conteúdo) ou depois."""

    def __init__(self, agora, depois, conteudo, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.rb_agora = QRadioButton(agora)
        self.rb_depois = QRadioButton(depois)
        grupo = QButtonGroup(self)
        for rb in (self.rb_agora, self.rb_depois):
            grupo.addButton(rb)
            v.addWidget(rb)
        self.conteudo = conteudo
        v.addWidget(conteudo, 1)
        self.rb_agora.toggled.connect(conteudo.setVisible)
        self.rb_depois.setChecked(True)
        conteudo.setVisible(False)

    def agora(self):
        return self.rb_agora.isChecked()


class PaginaModo(QWizardPage):
    def __init__(self, atual=None):
        super().__init__()
        self.setTitle("Como o programa vai trabalhar")
        self.setSubTitle("O modo decide o que o programa mostra. Dá para "
                         "trocar depois, reabrindo este instalador.")
        v = QVBoxLayout(self)
        # um cartão por modo, lado a lado (o cartão do megstation.com)
        linha = QHBoxLayout()
        self.grupo = QButtonGroup(self)
        self.botoes = {}
        for n, modo in enumerate(modos.MODOS.values(), 1):
            quadro, interno = cartao_com_titulo("%02d" % n, modo.rotulo,
                                                modo.descricao)
            interno.addStretch(1)
            rb = QRadioButton("Usar este modo")
            self.grupo.addButton(rb)
            self.botoes[modo.id] = rb
            interno.addWidget(rb)
            linha.addWidget(quadro, 1)
        v.addLayout(linha)
        self.botoes[atual if atual in self.botoes else modos.PADRAO] \
            .setChecked(True)
        v.addStretch(1)

    def modo(self):
        return next(m for m, rb in self.botoes.items() if rb.isChecked())

    def nextId(self):
        return P_PASTA


class PaginaPasta(QWizardPage):
    def __init__(self, destino, fixo=False):
        super().__init__()
        self.setTitle("Onde instalar")
        self.setSubTitle("Instala só para você, sem pedir administrador. "
                         "Seus dados (cadastro, cópias dos SPED) ficam na "
                         "pasta do usuário e não são apagados ao trocar de "
                         "modo ou atualizar.")
        v = QVBoxLayout(self)
        linha = QHBoxLayout()
        self.ed_destino = QLineEdit(destino)
        self.ed_destino.setReadOnly(fixo)
        linha.addWidget(self.ed_destino, 1)
        b = QPushButton("Procurar…")
        b.setEnabled(not fixo)
        b.clicked.connect(self._procurar)
        linha.addWidget(b)
        v.addLayout(linha)
        self.ck_atalho = QCheckBox("Criar atalho na área de trabalho")
        self.ck_atalho.setChecked(True)
        v.addWidget(self.ck_atalho)
        v.addWidget(_dica("Dados em: %s" % instalacao.dados_padrao()))
        v.addStretch(1)

    def _procurar(self):
        pasta = QFileDialog.getExistingDirectory(self, "Pasta de instalação")
        if pasta:
            self.ed_destino.setText(os.path.join(os.path.normpath(pasta),
                                                 "SPED Tables"))

    def validatePage(self):
        return bool(self.ed_destino.text().strip())

    def nextId(self):
        modo = self.wizard().pagina_modo.modo()
        return {modos.COMPANION: P_EMPRESA,
                modos.FULL: P_ORGANIZACAO}.get(modo, P_RESUMO)


class PaginaEmpresa(QWizardPage):
    def __init__(self):
        super().__init__()
        from sped_tables.interface.dialogos.cadastro_rapido import (
            DialogoCadastroRapido)
        self.setTitle("A empresa")
        self.setSubTitle("O Companion acompanha uma empresa só.")
        v = QVBoxLayout(self)
        self.cadastro = DialogoCadastroRapido()
        self.cadastro.setWindowFlags(Qt.WindowType.Widget)
        self.cadastro.b_gravar.hide()     # grava o instalador, ao instalar
        for b in self.cadastro.findChildren(QPushButton):
            if b.text() == "Cancelar":
                b.hide()
        self.escolha = _AgoraOuDepois(
            "Cadastrar agora", "Depois — o programa pede ao abrir",
            self.cadastro)
        v.addWidget(self.escolha)

    def empresa(self):
        """A empresa respondida (com o que foi editado no formulário), ou
        None se ficou para depois."""
        if not self.escolha.agora() or self.cadastro.empresa is None:
            return None
        return self.cadastro.form.aplicar(self.cadastro.empresa)

    def validatePage(self):
        if self.escolha.agora() and self.empresa() is None:
            QMessageBox.warning(self, "A empresa",
                                "Preencha a empresa por um dos atalhos "
                                "ou escolha cadastrar depois.")
            return False
        return True

    def nextId(self):
        # sem empresa, as fontes não têm onde ficar: o programa pergunta
        # as duas coisas ao abrir
        return P_XMLS if self.escolha.agora() else P_RESUMO


class PaginaXmls(QWizardPage):
    def __init__(self):
        super().__init__()
        from sped_tables.interface.formulario_fontes import EditorFontesXml
        self.setTitle("Onde ficam os XMLs")
        self.setSubTitle("Pastas e/ou o banco do ERP. São lidos juntos, sem "
                         "repetir documento, e só os da empresa entram.")
        v = QVBoxLayout(self)
        self.editor = EditorFontesXml()
        self.escolha = _AgoraOuDepois(
            "Apontar agora", "Depois — pelo cartão XMLs da tela inicial",
            self.editor)
        v.addWidget(self.escolha)

    def fontes(self):
        """As fontes apontadas, ou None (depois, ou nenhuma)."""
        if not self.escolha.agora():
            return None
        return fontes_xml.para_lista(self.editor.fontes()) or None

    def nextId(self):
        return P_RESUMO


class PaginaOrganizacao(QWizardPage):
    def __init__(self):
        super().__init__()
        from sped_tables.interface.dialogos.organizacao_xml import (
            PainelOrganizacao)
        self.setTitle("Organização dos XMLs")
        self.setSubTitle("Uma pasta de entrada com os XMLs de todas as "
                         "empresas; o programa os separa por CNPJ e mês.")
        v = QVBoxLayout(self)
        self.painel = PainelOrganizacao()
        self.escolha = _AgoraOuDepois(
            "Configurar agora", "Depois — em Configurações → Organização "
            "dos XMLs", self.painel)
        v.addWidget(self.escolha)

    def organizacao(self):
        return self.painel.organizacao() if self.escolha.agora() else None

    def validatePage(self):
        if self.escolha.agora() and self.organizacao() is None:
            QMessageBox.warning(self, "Organização dos XMLs",
                                "Informe a pasta de entrada ou escolha "
                                "configurar depois.")
            return False
        return True

    def nextId(self):
        return P_RESUMO


class PaginaResumo(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Resumo")
        self.setCommitPage(True)
        self.setButtonText(QWizard.WizardButton.CommitButton, "Instalar")
        v = QVBoxLayout(self)
        self.lbl = QLabel("")
        self.lbl.setWordWrap(True)
        self.lbl.setTextFormat(Qt.TextFormat.RichText)
        v.addWidget(self.lbl)
        v.addStretch(1)

    def initializePage(self):
        a = self.wizard()
        modo = a.pagina_modo.modo()
        linhas = ["<b>Modo:</b> %s" % modos.por_id(modo).rotulo,
                  "<b>Pasta:</b> %s" % a.pagina_pasta.ed_destino.text(),
                  "<b>Atalho na área de trabalho:</b> %s" % (
                      "sim" if a.pagina_pasta.ck_atalho.isChecked()
                      else "não"),
                  "<b>Dados:</b> %s" % a.pasta_dados]
        if modo == modos.COMPANION:
            emp = a.pagina_empresa.empresa()
            linhas.append("<b>Empresa:</b> %s" % (
                "%s (%s)" % (emp.nome, emp.cnpj) if emp else "depois"))
            fontes = a.pagina_xmls.fontes() if emp else None
            linhas.append("<b>XMLs:</b> %s" % (
                "%d fonte(s)" % len(fontes) if fontes else "depois"))
        if modo == modos.FULL:
            org = a.pagina_organizacao.organizacao()
            linhas.append("<b>Pasta de entrada dos XMLs:</b> %s" % (
                org.pasta_entrada if org else "depois"))
        self.lbl.setText("<br>".join(linhas))

    def validatePage(self):
        return self.wizard().instalar()

    def nextId(self):
        return P_PRONTO


class PaginaPronto(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Pronto")
        v = QVBoxLayout(self)
        self.lbl = QLabel("")
        self.lbl.setWordWrap(True)
        v.addWidget(self.lbl)
        self.ck_abrir = QCheckBox("Abrir o programa agora")
        self.ck_abrir.setChecked(True)
        v.addWidget(self.ck_abrir)
        v.addStretch(1)

    def initializePage(self):
        r = self.wizard().resultado
        self.lbl.setText("O SPED Tables (%s) foi instalado em %s."
                         % (modos.por_id(r.modo).rotulo, r.destino))

    def nextId(self):
        return -1


class Assistente(QWizard):
    """O instalador inteiro. `atual` = o `instalacao.json` de uma
    instalação existente (trocar de modo / atualizar)."""

    def __init__(self, payload, destino, atual=None, versao=""):
        super().__init__()
        self.setWindowTitle("Instalar o SPED Tables")
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)
        self.setOption(QWizard.WizardOption.NoBackButtonOnLastPage)
        self.setOption(QWizard.WizardOption.NoCancelButtonOnLastPage)
        # à mão: o .qm do Qt pode não ter vindo no pacote
        for botao, texto in ((QWizard.WizardButton.BackButton, "< Voltar"),
                             (QWizard.WizardButton.NextButton, "Avançar >"),
                             (QWizard.WizardButton.CancelButton, "Cancelar"),
                             (QWizard.WizardButton.FinishButton, "Concluir")):
            self.setButtonText(botao, texto)
        self.payload = payload
        self.versao = versao
        self.atual = atual
        self.pasta_dados = (atual or {}).get("pasta_dados") \
            or instalacao.dados_padrao()
        self.resultado = None
        self.pagina_modo = PaginaModo((atual or {}).get("modo"))
        self.pagina_pasta = PaginaPasta(destino, fixo=atual is not None)
        self.pagina_empresa = PaginaEmpresa()
        self.pagina_xmls = PaginaXmls()
        self.pagina_organizacao = PaginaOrganizacao()
        for n, pagina in ((P_MODO, self.pagina_modo),
                          (P_PASTA, self.pagina_pasta),
                          (P_EMPRESA, self.pagina_empresa),
                          (P_XMLS, self.pagina_xmls),
                          (P_ORGANIZACAO, self.pagina_organizacao),
                          (P_RESUMO, PaginaResumo()),
                          (P_PRONTO, PaginaPronto())):
            self.setPage(n, pagina)
        self.setStartId(P_MODO)
        self.resize(820, 680)
        self.finished.connect(self._ao_terminar)

    def instalar(self):
        modo = self.pagina_modo.modo()
        destino = self.pagina_pasta.ed_destino.text().strip()
        try:
            self.resultado = instalacao.instalar(
                modo, destino, self.payload,
                atalho=self.pagina_pasta.ck_atalho.isChecked(),
                pasta_dados=self.pasta_dados, versao=self.versao)
            empresa = None
            if modo == modos.COMPANION:
                empresa = self.pagina_empresa.empresa()
                fontes = self.pagina_xmls.fontes()
                if empresa is not None and fontes is not None:
                    # somadas às do formulário da empresa, sem repetir
                    empresa.fontes_xml = fontes_xml.para_lista(
                        fontes_xml.de_lista(empresa.fontes_xml)
                        + fontes_xml.de_lista(fontes))
            instalacao.preparar_dados(
                self.pasta_dados, modo, empresa=empresa,
                organizacao=self.pagina_organizacao.organizacao()
                if modo == modos.FULL else None)
        except (instalacao.InstalacaoFalhou, OSError) as exc:
            QMessageBox.critical(self, "Instalar o SPED Tables", str(exc))
            return False
        if self.resultado.sobrou:
            QMessageBox.warning(
                self, "Instalar o SPED Tables",
                "Não foi possível apagar o executável do modo anterior (ele "
                "está aberto?):\n%s\n\nFeche-o e apague o arquivo à mão."
                % "\n".join(self.resultado.sobrou))
        return True

    def _ao_terminar(self, codigo):
        pronto = self.page(P_PRONTO)
        if self.resultado is not None and codigo and \
                pronto.ck_abrir.isChecked():
            subprocess.Popen([self.resultado.executavel],
                             cwd=self.resultado.destino)
