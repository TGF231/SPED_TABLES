# -*- coding: utf-8 -*-
"""A tela do Companion: **uma** empresa, sem lista.

Sem empresa, o primeiro uso em passos: (1) cadastrar a empresa pelo
cadastro rápido, (2) dizer onde ficam os XMLs, (3) pronto. Com empresa, o
cabeçalho (nome, CNPJ, regimes), o cartão dos XMLs — cada fonte, se está
acessível e quantos documentos da empresa o índice já conhece —, os meses
arquivados dos dois leiautes e os botões do dia a dia.
"""

import os

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
)

from sped_tables.aplicacao import leitura_xml
from sped_tables.dominio import empresas as emp_mod
from sped_tables.dominio import fontes_xml
from sped_tables.infra import arquivos as arq_mod
from sped_tables.infra import cadastro
from sped_tables.interface import tema_tokens as megui
from sped_tables.interface.comum import (abrir_janela, cartao, cartao_com_titulo,
                                         em_segundo_plano, informar,
                                         sem_travar)
from sped_tables.interface.formulario_fontes import EditorFontesXml
from sped_tables.interface.telas.inicial import TelaInicial, _esvaziar
from sped_tables.infra.paralelo import Cancelado
from sped_tables.version import APP_NAME

E = megui.ESPACO
MESES = 12
ROTULOS = dict(emp_mod.REGIMES_FEDERAIS + emp_mod.REGIMES_PIS_COFINS)


class _DialogoFontes(QDialog):
    """Onde ficam os XMLs da empresa: só o editor das fontes."""

    def __init__(self, empresa, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Onde ficam os XMLs")
        self.empresa = empresa
        lay = QVBoxLayout(self)
        dica = QLabel("Pastas e conexões do banco do ERP. São lidas juntas, "
                      "sem repetir documento, e só os XMLs da empresa "
                      "entram.")
        dica.setWordWrap(True)
        dica.setProperty("role", "dica")
        lay.addWidget(dica)
        self.editor = EditorFontesXml()
        self.editor.mostrar(fontes_xml.de_lista(empresa.fontes_xml))
        lay.addWidget(self.editor)
        rod = QHBoxLayout()
        rod.addStretch(1)
        b = QPushButton("Cancelar")
        b.clicked.connect(self.reject)
        rod.addWidget(b)
        b = QPushButton("Gravar")
        b.setProperty("role", "primario")
        b.clicked.connect(self.accept)
        rod.addWidget(b)
        lay.addLayout(rod)
        self.setMinimumWidth(560)


class InicioCompanion(QWidget):
    def __init__(self, janela, parent=None):
        super().__init__(parent)
        self.janela = janela
        self.setAcceptDrops(True)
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
        self.paginas = QStackedWidget()
        raiz.addWidget(self.paginas)
        raiz.addStretch(1)
        self.pag_primeiro_uso = self._montar_primeiro_uso()
        self.paginas.addWidget(self.pag_primeiro_uso)
        self.pag_empresa = self._montar_empresa()
        self.paginas.addWidget(self.pag_empresa)
        self.empresa = None
        self.recarregar()

    # ------------------------------------------------------------ montagem
    def _montar_primeiro_uso(self):
        pag = QWidget()
        v = QVBoxLayout(pag)
        v.setSpacing(E["3"])
        titulo = QLabel(APP_NAME + " — Companion")
        titulo.setProperty("role", "tituloInicial")
        v.addWidget(titulo)
        dica = QLabel("O programa acompanha uma empresa só. Três passos e "
                      "está pronto.")
        dica.setProperty("role", "dica")
        v.addWidget(dica)
        # os três passos lado a lado, no cartão do megstation.com
        passos = QHBoxLayout()
        passos.setSpacing(E["4"])
        for n, nome, texto in (
                (1, "Cadastrar a empresa",
                 "Pelo SPED, por um XML ou pela consulta do CNPJ."),
                (2, "Dizer onde ficam os XMLs",
                 "Pastas e/ou banco do ERP; o mesmo documento não entra "
                 "duas vezes."),
                (3, "Trabalhar o mês",
                 "Abrir o SPED do mês ou gerar pelos XMLs.")):
            quadro, interno = cartao_com_titulo("%02d" % n, nome, texto)
            interno.addStretch(1)
            if n == 1:
                self.b_cadastrar = QPushButton("Cadastrar a empresa…")
                self.b_cadastrar.setProperty("role", "accent")
                self.b_cadastrar.clicked.connect(self.cadastrar)
                interno.addWidget(self.b_cadastrar, 0,
                                  Qt.AlignmentFlag.AlignLeft)
            passos.addWidget(quadro, 1)
        v.addLayout(passos)
        v.addStretch(1)
        return pag

    def _montar_empresa(self):
        pag = QWidget()
        v = QVBoxLayout(pag)
        v.setSpacing(E["3"])
        topo = QHBoxLayout()
        self.lbl_empresa = QLabel("")
        self.lbl_empresa.setProperty("role", "tituloInicial")
        self.lbl_empresa.setWordWrap(True)
        topo.addWidget(self.lbl_empresa, 1)
        self.b_ultimo = QPushButton("Abrir último")
        self.b_ultimo.setProperty("role", "accent")
        self.b_ultimo.clicked.connect(self._abrir_ultimo)
        topo.addWidget(self.b_ultimo)
        for texto, slot in (("Abrir arquivo…", lambda: self.janela.abrir()),
                            ("Gerar pelos XMLs…",
                             lambda: self.janela.gerar_de_xml())):
            b = QPushButton(texto)
            b.clicked.connect(slot)
            topo.addWidget(b)
        v.addLayout(topo)
        self.lbl_regimes = QLabel("")
        self.lbl_regimes.setProperty("role", "dica")
        v.addWidget(self.lbl_regimes)

        quadro = cartao()
        vx = QVBoxLayout(quadro)
        sub = QLabel("XMLs")
        sub.setProperty("role", "subtitulo")
        vx.addWidget(sub)
        self.lbl_fontes = QLabel("")
        self.lbl_fontes.setWordWrap(True)
        self.lbl_fontes.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse)
        vx.addWidget(self.lbl_fontes)
        linha = QHBoxLayout()
        b = QPushButton("Onde ficam os XMLs…")
        b.clicked.connect(self.configurar_fontes)
        linha.addWidget(b)
        self.b_reler = QPushButton("Reler")
        self.b_reler.clicked.connect(self.reler)
        linha.addWidget(self.b_reler)
        linha.addStretch(1)
        vx.addLayout(linha)
        v.addWidget(quadro)

        quadro = cartao()
        vm = QVBoxLayout(quadro)
        sub = QLabel("Meses arquivados")
        sub.setProperty("role", "subtitulo")
        vm.addWidget(sub)
        dica = QLabel("Arquivado aqui não quer dizer entregue: o arquivo "
                      "pode ter sido transmitido sem passar pelo programa.")
        dica.setProperty("role", "dica")
        dica.setWordWrap(True)
        vm.addWidget(dica)
        self.grade_meses = QGridLayout()
        vm.addLayout(self.grade_meses)
        v.addWidget(quadro)
        return pag

    # --------------------------------------------------------------- dados
    def recarregar(self):
        self.empresa = cadastro.empresa_unica()
        if self.empresa is None:
            self.paginas.setCurrentWidget(self.pag_primeiro_uso)
            return
        e = self.empresa
        self.lbl_empresa.setText("%s  ·  %s" % (
            e.nome or "(sem nome)", emp_mod.formatar_cnpj(e.cnpj)))
        self.lbl_regimes.setText("%s · PIS/COFINS %s · %s" % (
            ROTULOS.get(e.regime_federal, e.regime_federal),
            ROTULOS.get(e.regime_pis_cofins, e.regime_pis_cofins).lower(),
            e.uf or "UF?"))
        self._mostrar_fontes()
        self._mostrar_meses()
        self._ultimo = next((h for h in arq_mod.historico(
            e.cnpj, contrib_da_matriz=True) if h.get("existe")), None)
        self.b_ultimo.setEnabled(self._ultimo is not None)
        self.paginas.setCurrentWidget(self.pag_empresa)

    def _mostrar_fontes(self):
        fontes = fontes_xml.de_lista(self.empresa.fontes_xml)
        # o banco do ERP é lido por período, ao gerar: Reler lê as pastas
        self.b_reler.setEnabled(any(f.tipo == "pasta" for f in fontes))
        if not fontes:
            self.lbl_fontes.setText(
                "Nenhuma fonte ainda. Aponte as pastas e/ou o banco do ERP "
                "onde ficam os XMLs da empresa.")
            return
        # pasta de rede fora do ar faz o isdir esperar: confere numa
        # thread, e a tela mostra "conferindo…" até lá
        self.lbl_fontes.setText("\n".join(
            "• %s%s" % (f.descricao(),
                        " — conferindo…" if f.tipo == "pasta" else "")
            for f in fontes))
        cnpj = self.empresa.cnpj

        def conferir():
            linhas = []
            for f in fontes:
                if f.tipo != "pasta":
                    linhas.append("• %s" % f.descricao())
                elif not os.path.isdir(f.destino):
                    linhas.append("• %s — não encontrada" % f.descricao())
                else:
                    n = leitura_xml.contar_no_indice(f.destino, cnpj)
                    linhas.append(
                        "• %s — %d documento(s) da empresa já lido(s)"
                        % (f.descricao(), n) if n else
                        "• %s — nada lido ainda: use Reler" % f.descricao())
            return "\n".join(linhas)

        def mostrar(texto):
            if isinstance(texto, Exception):
                texto = "Não foi possível conferir as pastas: %s" % texto
            self.lbl_fontes.setText(texto)
        sem_travar(self, "fontes", conferir, mostrar)

    def _mostrar_meses(self):
        _esvaziar(self.grade_meses)
        cob = arq_mod.cobertura(MESES, {self.empresa.cnpj: self.empresa.nome})
        cnpj = self.empresa.cnpj
        linha = next((x for x in cob["empresas"] if x["cnpj"] == cnpj), None)
        # o Contribuições da filial é o da matriz (mesma raiz, num C010)
        matriz = [x for x in cob["empresas"]
                  if x["cnpj"] != cnpj and x["cnpj"][:8] == cnpj[:8]]
        for n, cel in enumerate(linha["celulas"] if linha else []):
            contrib = cel["contrib"] or any(x["celulas"][n]["contrib"]
                                            for x in matriz)
            marcas = [nome for tem, nome in ((cel["icms"], "ICMS/IPI"),
                                             (contrib, "Contribuições"))
                      if tem]
            rotulo = QLabel("%s\n%s" % (arq_mod.formatar_periodo(
                cel["periodo"]), " · ".join(marcas) or "—"))
            rotulo.setProperty("role", "info" if marcas else "dica")
            self.grade_meses.addWidget(rotulo, n // 6, n % 6)

    # -------------------------------------------------------------- ações
    def cadastrar(self):
        from sped_tables.interface.dialogos.cadastro_rapido import (
            DialogoCadastroRapido)
        dlg = DialogoCadastroRapido(self.janela, doc=self.janela.doc)

        def aplicar():
            if dlg.empresa is not None:
                cadastro.definir_empresa_unica(dlg.empresa)
                self.recarregar()
        abrir_janela(self.janela, dlg, ao_aceitar=aplicar)

    def configurar_fontes(self):
        if self.empresa is None:
            return
        dlg = _DialogoFontes(self.empresa, self.janela)

        def aplicar():
            self.empresa.fontes_xml = fontes_xml.para_lista(
                dlg.editor.fontes())
            cadastro.definir_empresa_unica(self.empresa)
            self.recarregar()
        abrir_janela(self.janela, dlg, ao_aceitar=aplicar)

    def reler(self):
        """Lê as fontes uma vez: o índice passa a saber de quem é cada XML
        e a contagem fica certa. Só as pastas: o banco do ERP é lido por
        período, quando se gera ou confere o mês."""
        if self.empresa is None:
            return
        fontes = [f for f in fontes_xml.de_lista(self.empresa.fontes_xml)
                  if f.tipo == "pasta"]
        cnpj = self.empresa.cnpj
        try:
            lote = em_segundo_plano(
                self, "XMLs", "Lendo os XMLs da empresa…",
                lambda prog, canc: leitura_xml.ler_fontes(
                    fontes, cnpj, progresso=prog, cancelar=canc))
        except Cancelado:
            return
        self.recarregar()
        falhas = leitura_xml.falhas_de_fonte(lote)
        if falhas:
            informar(self.janela, "XMLs", "\n".join(
                "%s: %s" % (f[len("fonte "):], m) for f, m in falhas))

    def _abrir_ultimo(self):
        if self._ultimo is not None:
            self.janela.abrir_caminho(self._ultimo["caminho"])

    def dragEnterEvent(self, evento):
        if TelaInicial._caminho_do_evento(evento):
            evento.acceptProposedAction()

    def dropEvent(self, evento):
        caminho = TelaInicial._caminho_do_evento(evento)
        if caminho:
            evento.acceptProposedAction()
            self.janela.abrir_caminho(caminho)
