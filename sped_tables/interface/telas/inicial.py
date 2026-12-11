# -*- coding: utf-8 -*-
"""Tela inicial: o painel do acervo — números, arquivos recentes, os períodos
de cada empresa e as pendências. Aceita arrastar-e-soltar."""

import os

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)

from sped_tables.aplicacao import organizacao_xml as org_xml
from sped_tables.dominio import modos
from sped_tables.infra import cadastro, config
from sped_tables.dominio import empresas as emp_mod
from sped_tables.infra import arquivos as arq_mod
from sped_tables.interface import tema_tokens as megui
from sped_tables.version import APP_NAME
from sped_tables.interface.comum import (cartao, cartao_de_numero,
                                         definir_papel, informar)

LEIAUTES = {"ICMS": "EFD ICMS/IPI", "CONTRIB": "EFD Contribuições"}
E = megui.ESPACO


def _esvaziar(leiaute):
    while leiaute.count():
        item = leiaute.takeAt(0)
        filho = item.widget()
        if filho is not None:
            # some já: o deleteLater só roda na volta ao laço de eventos, e
            # até lá o widget órfão continuaria desenhado por cima do novo
            filho.setParent(None)
            filho.deleteLater()
        elif item.layout() is not None:
            _esvaziar(item.layout())


class TelaInicial(QWidget):
    """O que a janela mostra enquanto nenhum arquivo está aberto.

    Usa o que o programa já sabe sem abrir arquivo — o histórico arquivado e
    o cadastro de empresas — para responder três perguntas de quem chega:
    *em que eu estava?*, *o que falta?* e *o que dá para fazer agora?*

    É um painel, não uma planilha: os números do acervo em cartões, os
    arquivos recentes em cartões com o botão de abrir, e cada empresa num
    cartão com uma ficha por mês — a planilha fica para a edição dos
    registros.
    """

    MESES = 8
    RECENTES = 4

    def __init__(self, janela, parent=None):
        super().__init__(parent)
        self.janela = janela
        self.setAcceptDrops(True)
        self._recentes = []

        externo = QVBoxLayout(self)
        externo.setContentsMargins(0, 0, 0, 0)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        externo.addWidget(rolagem)
        conteudo = QWidget()
        rolagem.setWidget(conteudo)
        raiz = QVBoxLayout(conteudo)
        raiz.setContentsMargins(E["6"], E["4"], E["6"], E["4"])
        raiz.setSpacing(E["3"])

        # ---------------------------------------------------------- topo
        topo = QHBoxLayout()
        titulo = QLabel(APP_NAME)
        titulo.setProperty("role", "tituloInicial")
        topo.addWidget(titulo)
        topo.addStretch(1)
        self.b_continuar = QPushButton("Continuar")
        self.b_continuar.setProperty("role", "accent")
        self.b_continuar.clicked.connect(self._continuar)
        topo.addWidget(self.b_continuar)
        b_abrir = QPushButton("Abrir arquivo…")
        b_abrir.clicked.connect(self.janela.abrir)
        topo.addWidget(b_abrir)
        raiz.addLayout(topo)

        # ------------------------------------------------------ números
        faixa = QHBoxLayout()
        faixa.setSpacing(E["3"])
        self.numeros = {}
        for chave, legenda in (("empresas", "empresas"),
                               ("periodos", "períodos arquivados"),
                               ("tamanho", "no acervo"),
                               ("pendencias", "pendências")):
            quadro, valor, texto = cartao_de_numero(legenda)
            self.numeros[chave] = (valor, texto)
            faixa.addWidget(quadro, 1)
        raiz.addLayout(faixa)

        # ----------------------------------------------------- recentes
        raiz.addWidget(self._subtitulo("Continuar de onde parou"))
        self.faixa_recentes = QHBoxLayout()
        self.faixa_recentes.setSpacing(E["3"])
        raiz.addLayout(self.faixa_recentes)

        # ----------------------------------------- períodos por empresa
        raiz.addWidget(self._subtitulo("Períodos por empresa"))
        legenda = QLabel(
            "Cada ficha é um mês; clique para abrir.   "
            "●● ICMS/IPI e Contribuições   ● um dos dois   "
            "— nada arquivado aqui (não significa não entregue)")
        legenda.setProperty("role", "dica")
        legenda.setWordWrap(True)
        raiz.addWidget(legenda)
        self.grade_empresas = QVBoxLayout()
        self.grade_empresas.setSpacing(E["2"])
        raiz.addLayout(self.grade_empresas)

        # ------------------------------------------- pendências e atalhos
        base = QHBoxLayout()
        base.setSpacing(E["3"])
        quadro = cartao()
        vp = QVBoxLayout(quadro)
        vp.addWidget(self._subtitulo("Pendências"))
        self.lbl_pend = QLabel("")
        self.lbl_pend.setWordWrap(True)
        self.lbl_pend.setAlignment(Qt.AlignmentFlag.AlignTop)
        vp.addWidget(self.lbl_pend, 1)
        base.addWidget(quadro, 2)

        # XMLs de entrada: só no Full System, que organiza por empresa
        self.lbl_entrada = None
        modo = getattr(self.janela, "modo", None)
        if modo is not None and modo.id == modos.FULL:
            quadro = cartao()
            vx = QVBoxLayout(quadro)
            vx.addWidget(self._subtitulo("XMLs de entrada"))
            self.lbl_entrada = QLabel("")
            self.lbl_entrada.setWordWrap(True)
            vx.addWidget(self.lbl_entrada, 1)
            linha = QHBoxLayout()
            self.b_organizar = QPushButton("Organizar agora")
            self.b_organizar.clicked.connect(
                lambda: self.janela.organizar_xmls())
            linha.addWidget(self.b_organizar)
            b = QPushButton("Configurar…")
            b.clicked.connect(lambda: self.janela.configurar_organizacao_xml())
            linha.addWidget(b)
            linha.addStretch(1)
            vx.addLayout(linha)
            base.addWidget(quadro, 1)

        quadro = cartao()
        va = QVBoxLayout(quadro)
        va.addWidget(self._subtitulo("Atalhos"))
        for texto, slot in (
                ("Empresas e histórico",
                 lambda: self.janela.mostrar_empresas(True)),
                ("Correlações de CFOP",
                 lambda: self.janela.editar_correlacoes_cfop()),
                ("Alternar tema", lambda: self.janela.alternar_tema())):
            b = QPushButton(texto)
            b.clicked.connect(slot)
            va.addWidget(b)
        va.addStretch(1)
        base.addWidget(quadro, 1)
        raiz.addLayout(base)
        raiz.addStretch(1)

        self.recarregar()

    @staticmethod
    def _subtitulo(texto):
        rotulo = QLabel(texto)
        rotulo.setProperty("role", "subtitulo")
        return rotulo

    # ------------------------------------------------------------ dados
    def recarregar(self):
        """Relê histórico e cadastro. Chamado ao voltar para esta tela."""
        cadastradas = cadastro.carregar_empresas()
        extras = {c: e.nome for c, e in cadastradas.items()}
        self._montar_empresas(
            arq_mod.cobertura(self.MESES, empresas_extras=extras))

        self._recentes = arq_mod.historico()
        atual = self._recentes[0] if self._recentes else None
        if atual:
            self.b_continuar.setEnabled(True)
            self.b_continuar.setText(
                "Continuar: %s · %s"
                % (atual.get("nome") or atual.get("cnpj"),
                   arq_mod.formatar_periodo(atual.get("periodo"))))
        else:
            self.b_continuar.setEnabled(False)
            self.b_continuar.setText("Continuar")
        self._montar_recentes()

        pend = arq_mod.pendencias(cadastradas)
        n_emp, n_per, n_bytes = arq_mod.resumo_acervo()
        n_pend = len(pend["sem_cadastro"]) + len(pend["sem_arquivo"])
        for chave, numero in (
                ("empresas", "%d" % n_emp), ("periodos", "%d" % n_per),
                ("tamanho", ("%.1f MB" % (n_bytes / (1024.0 * 1024.0))
                             ).replace(".", ",")),
                ("pendencias", "%d" % n_pend)):
            self.numeros[chave][0].setText(numero)
        definir_papel(self.numeros["pendencias"][1],
                      "aviso" if n_pend else "dica")
        self._montar_pendencias(pend)
        self._montar_entrada()

    def _montar_entrada(self):
        if self.lbl_entrada is None:
            return
        org = config.organizacao_xml()
        if org is None:
            self.lbl_entrada.setText(
                "Aponte a pasta onde os XMLs chegam: o programa os separa "
                "por empresa e mês, e cada apuração lê só os da empresa.")
            self.b_organizar.setEnabled(False)
            return
        n = org_xml.esperando(org)
        self.lbl_entrada.setText("%d XML(s) esperando em %s"
                                 % (n, org.pasta_entrada))
        self.b_organizar.setEnabled(bool(n))

    def _montar_recentes(self):
        """Um cartão por arquivo recente, com o botão de abrir; o último é
        a área de soltar."""
        _esvaziar(self.faixa_recentes)
        self.cartoes_recentes = []
        for h in [h for h in self._recentes if h.get("existe")][:self.RECENTES]:
            quadro = cartao()
            interno = QVBoxLayout(quadro)
            nome = QLabel("<b>%s</b>" % (h.get("nome") or
                                         emp_mod.formatar_cnpj(h.get("cnpj"))))
            nome.setWordWrap(True)
            interno.addWidget(nome)
            detalhe = QLabel("%s  ·  %s" % (
                arq_mod.formatar_periodo(h.get("periodo")),
                LEIAUTES.get(h.get("layout"), h.get("layout") or "")))
            detalhe.setProperty("role", "dica")
            interno.addWidget(detalhe)
            interno.addStretch(1)
            botao = QPushButton("Abrir")
            botao.clicked.connect(
                lambda _c=False, c=h["caminho"]: self.janela.abrir_caminho(c))
            interno.addWidget(botao)
            self.faixa_recentes.addWidget(quadro, 1)
            self.cartoes_recentes.append((quadro, botao))
        self.lbl_solte = QLabel(
            "Arraste um arquivo SPED (.txt) para esta janela")
        self.lbl_solte.setProperty("role", "solte")
        self.lbl_solte.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_solte.setWordWrap(True)
        self.faixa_recentes.addWidget(self.lbl_solte, 1)

    def _montar_empresas(self, dados):
        """Um cartão por empresa, com uma ficha por mês."""
        _esvaziar(self.grade_empresas)
        self._matriz = dados["empresas"]
        self._periodos = dados["periodos"]
        self.fichas = {}                  # (linha, coluna) -> botão do mês
        if not self._matriz:
            vazio = QLabel("Nenhuma empresa ainda: abra um arquivo SPED ou "
                           "cadastre uma empresa.")
            vazio.setProperty("role", "dica")
            self.grade_empresas.addWidget(vazio)
            return
        for i, emp in enumerate(self._matriz):
            quadro = cartao()
            linha = QGridLayout(quadro)
            linha.setHorizontalSpacing(E["1"])
            nome = QLabel("<b>%s</b>" % (emp["nome"] or
                                         emp_mod.formatar_cnpj(emp["cnpj"])))
            nome.setToolTip(emp_mod.formatar_cnpj(emp["cnpj"]))
            nome.setMinimumWidth(megui.LAYOUT["aba"]["max"])
            linha.addWidget(nome, 0, 0)
            linha.setColumnStretch(0, 1)
            for j, cel in enumerate(emp["celulas"], start=1):
                marca, estado, dica = self._marca(cel)
                ficha = QPushButton("%s %s" % (
                    arq_mod.formatar_periodo(self._periodos[j - 1]), marca))
                ficha.setProperty("role", "mes")
                ficha.setProperty("estado", estado)
                ficha.setToolTip(dica)
                ficha.setFlat(True)
                ficha.clicked.connect(
                    lambda _c=False, a=i, b=j: self._abrir_celula(a, b))
                linha.addWidget(ficha, 0, j)
                self.fichas[(i, j)] = ficha
            self.grade_empresas.addWidget(quadro)

    @staticmethod
    def _marca(cel):
        """`(marca, estado, dica)` do mês: o estado vai na cor da ficha, e
        também na marca e na dica — nunca só na cor."""
        if cel["icms"] and cel["contrib"]:
            return ("●●", "completo",
                    "ICMS/IPI e PIS/COFINS arquivados")
        if cel["icms"]:
            return "●", "icms", "só o EFD ICMS/IPI está arquivado"
        if cel["contrib"]:
            return "●", "contrib", "só o EFD Contribuições está arquivado"
        return "—", "vazio", "nada arquivado aqui neste período"

    def _montar_pendencias(self, pend):
        partes = []
        for cnpj, nome in pend["sem_cadastro"]:
            partes.append(
                "• <b>%s</b> tem arquivo mas não está cadastrada — sem o "
                "regime declarado, as rotinas de conferência não rodam para "
                "ela." % (nome or emp_mod.formatar_cnpj(cnpj)))
        for cnpj, nome in pend["sem_arquivo"]:
            partes.append(
                "• <b>%s</b> está cadastrada mas ainda não teve nenhum "
                "arquivo aberto aqui." % (nome or emp_mod.formatar_cnpj(cnpj)))
        if partes:
            self.lbl_pend.setText("<br>".join(partes))
            definir_papel(self.lbl_pend, "aviso")
        else:
            self.lbl_pend.setText("Nada pendente: todas as empresas com "
                                  "arquivo estão cadastradas.")
            definir_papel(self.lbl_pend, "ok")
        self.lbl_pend.setTextFormat(Qt.TextFormat.RichText)

    # ------------------------------------------------------------ ações
    def _continuar(self):
        if self._recentes:
            h = self._recentes[0]
            if h.get("existe"):
                self.janela.abrir_caminho(h["caminho"])

    def _abrir_celula(self, linha, coluna):
        if coluna == 0 or not getattr(self, "_matriz", None):
            return
        emp = self._matriz[linha]
        periodo = self._periodos[coluna - 1]
        for h in arq_mod.historico(emp["cnpj"]):
            if h["periodo"] == periodo and h.get("existe"):
                self.janela.abrir_caminho(h["caminho"])
                return
        informar(
            self, "Período não arquivado",
            "Não há cópia de %s para %s neste sistema.\n\nIsso não significa "
            "que o arquivo não foi entregue — apenas que ele nunca foi aberto "
            "aqui." % (arq_mod.formatar_periodo(periodo),
                       emp["nome"] or emp["cnpj"]))

    # -------------------------------------------------- arrastar e soltar
    def dragEnterEvent(self, evento):
        if self._caminho_do_evento(evento):
            evento.acceptProposedAction()

    def dropEvent(self, evento):
        caminho = self._caminho_do_evento(evento)
        if caminho:
            evento.acceptProposedAction()
            self.janela.abrir_caminho(caminho)

    @staticmethod
    def _caminho_do_evento(evento):
        dados = evento.mimeData()
        if not dados.hasUrls():
            return ""
        for url in dados.urls():
            caminho = url.toLocalFile()
            if caminho.lower().endswith(".txt") and os.path.isfile(caminho):
                return caminho
        return ""
