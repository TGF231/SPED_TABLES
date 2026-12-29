# -*- coding: utf-8 -*-
"""Resultados de verificação: diagnóstico, revisão, validação de campos e a lista de ocorrências."""

import re

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QFrame, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QScrollArea, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from sped_tables.dominio import diagnostico
from sped_tables.dominio import validacao
from sped_tables.interface import tema
from sped_tables.interface.comum import (abrir_janela, arquivo_alterado,
                                         campo, cartao, definir_papel, informar,
                                         marcar_erro)
from sped_tables.interface.fluxo import LeiauteFluxo
from sped_tables.interface import tema_tokens as megui
from sped_tables.interface.aviso_embutido import Caixa


class DialogoValidacao(QDialog):
    """Campos fora do domínio do leiaute, em duas naturezas:

    o que tem **conserto mecânico** (zero à esquerda perdido, texto de vazio)
    é normalizado em lote pelo botão; o que exige **decisão fiscal** fica na
    lista, com a coluna *Corrigir para* — já preenchida quando há um valor
    provável (`Ocorrencia.proposta`) — para gravar ali mesmo.
    """

    COLS = ["Bloco", "Registro", "Campo", "Valor", "Problema", "Sugestão",
            "Corrigir para"]
    COL_CORRIGIR = 6
    LIMITE = 20000          # além disto a tabela vira peso morto

    def __init__(self, doc, achados, ir_callback, parent=None,
                 info_tabelas=""):
        super().__init__(parent)
        self.doc = doc
        self.achados = achados
        self.ir_callback = ir_callback
        self.setWindowTitle("Validar campos pelo leiaute")
        self.resize(940, 580)
        lay = QVBoxLayout(self)

        self.lbl = QLabel()
        self.lbl.setWordWrap(True)
        lay.addWidget(self.lbl)
        if info_tabelas:
            proc = QLabel(info_tabelas)
            proc.setWordWrap(True)
            proc.setProperty("role", "info")
            lay.addWidget(proc)

        filtros = QHBoxLayout()
        filtros.addWidget(QLabel("Mostrar:"))
        self.cb_nat = QComboBox()
        self.cb_nat.addItem("Todos", "todos")
        self.cb_nat.addItem("Com conserto automático", "auto")
        self.cb_nat.addItem("Exigem correção manual", "manual")
        self.cb_nat.currentIndexChanged.connect(self._repovoar)
        filtros.addWidget(self.cb_nat)
        filtros.addSpacing(megui.ESPACO["3"])
        filtros.addWidget(QLabel("Campo:"))
        self.cb_campo = QComboBox()
        self.cb_campo.currentIndexChanged.connect(self._repovoar)
        filtros.addWidget(self.cb_campo, 1)
        lay.addLayout(filtros)

        dica = QLabel("Digite o valor certo em <b>Corrigir para</b> e grave. "
                      "O valor provável já vem preenchido — confira antes.")
        dica.setProperty("role", "dica")
        lay.addWidget(dica)

        self.tab = QTableWidget(0, len(self.COLS))
        self.tab.setHorizontalHeaderLabels(self.COLS)
        gatilhos = QAbstractItemView.EditTrigger
        self.tab.setEditTriggers(gatilhos.DoubleClicked
                                 | gatilhos.SelectedClicked
                                 | gatilhos.EditKeyPressed
                                 | gatilhos.AnyKeyPressed)
        self.tab.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows)
        self.tab.verticalHeader().setVisible(False)
        self.tab.horizontalHeader().setStretchLastSection(True)
        self.tab.horizontalHeader().setResizeContentsPrecision(200)
        self.tab.cellDoubleClicked.connect(self._ir)
        self.tab.itemChanged.connect(self._contar_correcoes)
        lay.addWidget(self.tab, 1)

        rod = QHBoxLayout()
        self.b_norm = QPushButton()
        self.b_norm.clicked.connect(self._normalizar)
        rod.addWidget(self.b_norm)
        rod.addStretch(1)
        self.b_gravar = QPushButton()
        self.b_gravar.setProperty("role", "accent")
        self.b_gravar.clicked.connect(self._gravar)
        rod.addWidget(self.b_gravar)
        b_ir = QPushButton("Ir para o registro")
        b_ir.clicked.connect(self._ir_selecionado)
        rod.addWidget(b_ir)
        b_fechar = QPushButton("Fechar")
        b_fechar.clicked.connect(self.close)
        rod.addWidget(b_fechar)
        lay.addLayout(rod)

        self._montar_combo_campos()
        self._repovoar()

    # ------------------------------------------------------------ montagem
    def _montar_combo_campos(self):
        atual = self.cb_campo.currentData()
        self.cb_campo.blockSignals(True)
        self.cb_campo.clear()
        self.cb_campo.addItem("(todos)", "")
        vistos = {}
        for o in self.achados:
            vistos[o.campo] = vistos.get(o.campo, 0) + 1
        for campo, n in sorted(vistos.items(), key=lambda x: -x[1]):
            self.cb_campo.addItem("%s (%d)" % (campo, n), campo)
        if atual:
            i = self.cb_campo.findData(atual)
            if i >= 0:
                self.cb_campo.setCurrentIndex(i)
        self.cb_campo.blockSignals(False)

    def _filtrados(self):
        nat = self.cb_nat.currentData()
        campo = self.cb_campo.currentData()
        out = []
        for o in self.achados:
            if campo and o.campo != campo:
                continue
            if nat == "auto" and o.sugestao is None:
                continue
            if nat == "manual" and o.sugestao is not None:
                continue
            out.append(o)
        return out

    def _repovoar(self):
        pal = tema.atual()
        lista = self._filtrados()
        auto = sum(1 for o in self.achados if o.sugestao is not None)
        self.lbl.setText(
            "<b>%d</b> campo(s) fora do domínio do leiaute: <b>%d</b> com "
            "conserto automático e <b>%d</b> que dependem de decisão sua."
            % (len(self.achados), auto, len(self.achados) - auto))
        mostrados = lista[:self.LIMITE]
        self._mostrados = mostrados
        self.tab.blockSignals(True)
        self.tab.setSortingEnabled(False)
        self.tab.setRowCount(len(mostrados))
        so_leitura = (Qt.ItemFlag.ItemIsSelectable
                      | Qt.ItemFlag.ItemIsEnabled)
        for i, o in enumerate(mostrados):
            vals = [o.bloco, o.reg, o.campo, o.valor, o.motivo,
                    ("(esvaziar)" if o.sugestao == "" else o.sugestao)
                    if o.sugestao is not None else "—",
                    o.proposta or o.sugestao or ""]
            for j, v in enumerate(vals):
                it = QTableWidgetItem(str(v))
                if j == 0:
                    it.setData(Qt.ItemDataRole.UserRole, o.uid)
                    it.setData(Qt.ItemDataRole.UserRole + 1, i)
                if j == 5:
                    it.setForeground(QColor(pal.ok if o.sugestao is not None
                                            else pal.warn))
                if j == self.COL_CORRIGIR:
                    it.setToolTip("Valor que vai para o arquivo ao gravar.")
                    if o.proposta:
                        it.setForeground(QColor(pal.info))
                else:
                    it.setFlags(so_leitura)
                self.tab.setItem(i, j, it)
        self.tab.blockSignals(False)
        # o indicador -1 antes de ligar preserva a ordem de montagem
        self.tab.horizontalHeader().setSortIndicator(
            -1, Qt.SortOrder.AscendingOrder)
        self.tab.setSortingEnabled(True)
        self.tab.resizeColumnsToContents()
        if len(lista) > self.LIMITE:
            self.lbl.setText(self.lbl.text() +
                             "<br>Mostrando as %d primeiras de %d — use os "
                             "filtros para reduzir." % (self.LIMITE,
                                                        len(lista)))
        n_auto = sum(1 for o in lista if o.sugestao is not None)
        self.b_norm.setText("Normalizar %d campo(s) desta lista" % n_auto)
        self.b_norm.setEnabled(n_auto > 0)
        self._contar_correcoes()

    def _correcoes(self):
        """`(Ocorrencia, novo)` das linhas cuja coluna *Corrigir para* traz
        um valor diferente do atual. Coluna vazia não grava nada: esvaziar
        é o *Normalizar*."""
        out = []
        for linha in range(self.tab.rowCount()):
            chave = self.tab.item(linha, 0)
            it = self.tab.item(linha, self.COL_CORRIGIR)
            if chave is None or it is None:
                continue
            o = self._mostrados[chave.data(Qt.ItemDataRole.UserRole + 1)]
            novo = it.text().strip()
            if novo and novo != o.valor:
                out.append((o, novo))
        return out

    def _contar_correcoes(self, *_):
        n = len(self._correcoes())
        self.b_gravar.setText("Gravar %d correção(ões)" % n)
        self.b_gravar.setEnabled(n > 0)

    # -------------------------------------------------------------- ações
    def _normalizar(self):
        lista = [o for o in self._filtrados() if o.sugestao is not None]
        if not lista:
            return
        por_campo = {}
        for o in lista:
            por_campo[o.campo] = por_campo.get(o.campo, 0) + 1
        detalhe = ", ".join("%s (%d)" % (c, n) for c, n in
                            sorted(por_campo.items(), key=lambda x: -x[1]))
        caixa = Caixa(self)
        caixa.setWindowTitle("Normalizar campos")
        caixa.setTextFormat(Qt.TextFormat.RichText)
        caixa.setIcon(Caixa.Icon.Question)
        inventario = (
            "<br><br>Os itens do inventário (H010) com quantidade zero saem "
            "do arquivo, e o cadastro deles (0200) também quando nenhum outro "
            "registro os cita." if any(o.reg == "H010" for o in lista) else "")
        caixa.setText("Serão corrigidos <b>%d</b> campo(s):<br><br>%s%s"
                      "<br><br>Continuar?" % (len(lista), detalhe, inventario))
        b_ok = caixa.addButton("Normalizar",
                               Caixa.ButtonRole.AcceptRole)
        caixa.addButton("Cancelar", Caixa.ButtonRole.RejectRole)
        caixa.setDefaultButton(b_ok)
        caixa.exec()
        if caixa.clickedButton() is not b_ok:
            return

        res = validacao.normalizar(self.doc, lista)
        self._depois_de_gravar("Normalizar campos", res)

    def _gravar(self):
        correcoes = self._correcoes()
        if not correcoes:
            return
        res = validacao.corrigir(self.doc, correcoes)
        self._depois_de_gravar("Corrigir campos", res)

    def _depois_de_gravar(self, titulo, res):
        arquivo_alterado(self)
        # revalida: o que sobrou é o que precisa de decisão humana — e o
        # valor digitado que ainda não serve volta para a lista
        dom, _i = validacao.dominios_do_documento(self.doc)
        self.achados = validacao.validar(self.doc, dominios_pva=dom)
        self._montar_combo_campos()
        self._repovoar()
        inv = res.get("inventario") or {"itens": 0}
        removidos = ("\n\n%d item(ns) com quantidade zero removido(s) do "
                     "inventário e %d cadastro(s) sem uso do 0200."
                     % (inv["itens"], inv["cadastros"])
                     if inv["itens"] else "")
        informar(
            self, titulo,
            "%d campo(s) corrigido(s).%s\n\n%s"
            % (res["campos"], removidos,
               "\n".join("• %s: %d" % (c, n)
                         for c, n in sorted(res["por_campo"].items(),
                             key=lambda x: -x[1]))))

    def _ir(self, row, col):
        if col == self.COL_CORRIGIR:
            return                        # o duplo-clique ali edita
        it = self.tab.item(row, 0)
        if it is not None and self.ir_callback is not None:
            self.ir_callback(it.data(Qt.ItemDataRole.UserRole))

    def _ir_selecionado(self):
        linhas = {i.row() for i in self.tab.selectedIndexes()}
        if linhas:
            self._ir(min(linhas), 0)


# ---------------------------------------------------------------------------
# Diálogo de revisão de erros
# ---------------------------------------------------------------------------
class DialogoDiagnostico(QDialog):
    """Diagnóstico do arquivo, no mesmo desenho que o PVA usa para reprovar —
    e com o **atalho para o módulo que corrige** cada grupo.

    Roda sozinho ao abrir o arquivo: o valor de saber que faltam 13 mil campos
    está em saber antes de começar a trabalhar, não depois de transmitir.

    Dois níveis, separados por título: **Erros**, o que o arquivo prova que
    está errado, e **Conferir**, a suspeita que pode estar certa. O caso a
    conferir abre em `ao_ver(achado)`, a lista onde fica o *Está certo*;
    `ao_mostrar_aceitos()` desfaz as respostas.
    """

    COLS = ["", "O que corrige", "Casos", "Onde fica"]
    DET = ["Nível", "Registro", "Campo", "Problema", "Quantidade"]
    NIVEIS = {"erro": "Erro", "aviso": "Conferir"}

    def __init__(self, achados, info, acoes, ir_callback, parent=None,
                 ao_revisar=None, ao_ver=None, ao_mostrar_aceitos=None):
        super().__init__(parent)
        self._grupos = []
        self._linhas = []            # o grupo de cada linha; None no título
        self._detalhados = []        # o achado de cada linha do detalhe
        self.ao_ver = ao_ver
        self.acoes = acoes or {}
        self.ir_callback = ir_callback
        self.setWindowTitle("Diagnóstico")
        self.resize(940, 600)
        lay = QVBoxLayout(self)

        self.cab = QLabel()
        lay.addWidget(self.cab)
        self.origem = QLabel()
        self.origem.setWordWrap(True)
        lay.addWidget(self.origem)

        self.resumo = QTableWidget(0, len(self.COLS))
        self.resumo.setHorizontalHeaderLabels(self.COLS)
        self.resumo.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.resumo.verticalHeader().setVisible(False)
        self.resumo.horizontalHeader().setStretchLastSection(True)
        self.resumo.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows)
        self.resumo.currentCellChanged.connect(self._grupo_mudou)
        lay.addWidget(QLabel("<b>Correções sugeridas</b>"))
        lay.addWidget(self.resumo, 1)

        lay.addWidget(QLabel("<b>Detalhe</b> — duplo-clique leva ao registro "
                             "ou, com vários casos, à lista deles"))
        self.det = QTableWidget(0, len(self.DET))
        self.det.setHorizontalHeaderLabels(self.DET)
        self.det.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.det.verticalHeader().setVisible(False)
        self.det.horizontalHeader().setStretchLastSection(True)
        self.det.cellDoubleClicked.connect(self._ir)
        lay.addWidget(self.det, 1)

        self.nota = QLabel()
        self.nota.setWordWrap(True)
        self.nota.setProperty("role", "aviso")
        lay.addWidget(self.nota)

        self.cx_aceitos = QWidget()
        linha = QHBoxLayout(self.cx_aceitos)
        linha.setContentsMargins(0, 0, 0, 0)
        self.lbl_aceitos = QLabel()
        self.lbl_aceitos.setProperty("role", "dica")
        linha.addWidget(self.lbl_aceitos)
        self.b_aceitos = QPushButton("Mostrar de novo")
        self.b_aceitos.setToolTip("Desfaz as respostas \"Está certo\" desta "
                                  "empresa: os casos voltam à lista.")
        if ao_mostrar_aceitos is not None:
            self.b_aceitos.clicked.connect(
                lambda _=False: ao_mostrar_aceitos())
        self.b_aceitos.setVisible(ao_mostrar_aceitos is not None)
        linha.addWidget(self.b_aceitos)
        linha.addStretch(1)
        lay.addWidget(self.cx_aceitos)

        rod = QHBoxLayout()
        if ao_revisar is not None:
            # a lista ocorrência a ocorrência, para a correção manual; era
            # o item de menu *Revisar erros*, ao lado deste
            b_rev = QPushButton("Revisar ocorrências…")
            b_rev.setToolTip("Cada verificação com a lista das ocorrências "
                             "— para corrigir à mão, na grade.")
            b_rev.clicked.connect(lambda _=False: ao_revisar())
            rod.addWidget(b_rev)
        rod.addStretch(1)
        b = QPushButton("Fechar")
        b.clicked.connect(self.close)
        rod.addWidget(b)
        lay.addLayout(rod)
        self.atualizar(achados, info)

    def atualizar(self, achados, info):
        """Mostra este resultado. Roda ao abrir e de novo depois de cada
        alteração no arquivo, com a tela aberta: a lista de antes da
        correção dizia que ela não tinha funcionado."""
        atual = self._grupo(self.resumo.currentRow())
        escolhido = atual[0] if atual is not None else None
        self.achados = achados
        erros, conferir = diagnostico.por_nivel(achados)
        # sem o leiaute do arquivo na base valeram só as regras embutidas:
        # "nenhum problema" não pode soar como aprovação (nem sair em verde)
        parcial = bool(info.get("fora_da_base") or info.get("sem_base")
                       or info.get("depois_do_9999"))
        if achados:
            texto_cab, papel_cab = (diagnostico.texto_dos_niveis(achados),
                                    "erro" if erros else "aviso")
        elif parcial:
            texto_cab, papel_cab = (
                "Nenhum problema nas regras embutidas — a conferência pelo "
                "leiaute não rodou.", "aviso")
        else:
            texto_cab, papel_cab = (
                "Nenhum problema nas verificações automáticas.", "ok")
        self.cab.setText(texto_cab)
        definir_papel(self.cab, papel_cab)

        if info.get("depois_do_9999"):
            texto_origem = (
                "Há registros depois do encerramento do arquivo (9999): as "
                "outras verificações não rodaram, porque olhariam cada nota "
                "com registros que não são dela.")
        elif info.get("fora_da_base") and info.get("mais_nova_que_a_base"):
            # o remédio é outro: não é arquivo velho, é base velha
            texto_origem = (
                "A versão %s do leiaute deste arquivo é mais nova que a base "
                "de referência em uso%s: valeram apenas as regras embutidas, "
                "que cobrem menos que o validador oficial. Importe uma base "
                "mais nova em Configurações → Base de referência…"
                % (info["fora_da_base"],
                   " (%s)" % info["base"] if info.get("base") else ""))
        elif info.get("fora_da_base"):
            texto_origem = (
                "A versão %s do leiaute deste arquivo não está na base de "
                "referência (ela guarda os últimos 5 anos): valeram apenas "
                "as regras embutidas, que cobrem menos que o validador "
                "oficial." % info["fora_da_base"])
        elif info.get("sem_base"):
            texto_origem = (
                "Base de referência indisponível: valeram apenas as regras "
                "embutidas no programa, que cobrem menos que o validador "
                "oficial.")
        else:
            texto_origem = (
                "Verificado com o leiaute da versão %s (%s registros) — o "
                "que o validador declara: tipo, tamanho, obrigatoriedade, "
                "enumerações, tabelas e referências entre registros."
                % (info.get("versao") or "?",
                   info.get("registros_descritor", "?")))
        self.origem.setText(texto_origem)
        definir_papel(self.origem, "aviso" if parcial else "info")

        self._mostrar_grupos(erros, conferir)
        self.resumo.setColumnWidth(0, 28)

        regras = info.get("regras_do_pva") or []
        self.nota.setText(
            "⚠ O PVA aplica ainda <b>%d regra(s) compostas</b> aos "
            "registros deste arquivo que este programa não reproduz "
            "(condições implementadas em Java, como "
            "<i>%s</i>). Validar no PVA continua sendo necessário."
            % (len(regras), ", ".join(regras[:3])) if regras else "")
        self.nota.setVisible(bool(regras))

        aceitos = info.get("aceitos") or 0
        self.lbl_aceitos.setText("%d caso(s) marcados como certos" % aceitos)
        self.cx_aceitos.setVisible(bool(aceitos))

        self.det.setRowCount(0)
        self._detalhados = []
        # o mesmo grupo de antes ou, sem ele, o primeiro
        linhas = [i for i, g in enumerate(self._linhas) if g is not None]
        if linhas:
            self.resumo.setCurrentCell(next(
                (i for i in linhas if self._linhas[i][0] == escolhido),
                linhas[0]), 1)

    def _grupo(self, linha):
        return self._linhas[linha] if 0 <= linha < len(self._linhas) \
            else None

    def _mostrar_grupos(self, erros, conferir):
        """O resumo: os grupos com algum erro sob *Erros*, os que só têm
        avisos sob *Conferir*."""
        pal = tema.atual()
        self._grupos = erros + conferir
        self._linhas = []
        self.resumo.setRowCount(0)
        self.resumo.clearSpans()
        self.resumo.setRowCount(len(self._grupos) + bool(erros)
                                + bool(conferir))
        for titulo, grupos, marca, cor in (
                ("Erros", erros, "●", pal.bad),
                ("Conferir", conferir, "○", pal.warn)):
            if not grupos:
                continue
            it = QTableWidgetItem(titulo)
            it.setFlags(Qt.ItemFlag.ItemIsEnabled)      # não se escolhe
            fonte = it.font()
            fonte.setBold(True)
            it.setFont(fonte)
            self.resumo.setItem(len(self._linhas), 0, it)
            self.resumo.setSpan(len(self._linhas), 0, 1, len(self.COLS))
            self._linhas.append(None)
            for grupo in grupos:
                self._mostrar_grupo(len(self._linhas), grupo, marca, cor)
                self._linhas.append(grupo)
        self.resumo.resizeColumnsToContents()

    def _mostrar_grupo(self, i, grupo, marca, cor):
        mod, onde, total, _lst = grupo
        it = QTableWidgetItem(marca)
        it.setForeground(QColor(cor))
        it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self.resumo.setItem(i, 0, it)
        self.resumo.setItem(i, 1, QTableWidgetItem(mod))
        # o número é o do título em que o grupo está; o resto vai por extenso
        n = diagnostico.erros_do_grupo(grupo)
        itn = QTableWidgetItem("%d (+%d a conferir)" % (n, total - n)
                               if 0 < n < total else "%d" % total)
        itn.setTextAlignment(Qt.AlignmentFlag.AlignRight
                             | Qt.AlignmentFlag.AlignVCenter)
        self.resumo.setItem(i, 2, itn)
        fn = self.acoes.get(mod)
        if fn:
            b = QPushButton("Abrir: %s" % mod)
            b.clicked.connect(lambda _=False, f=fn: f())
            self.resumo.setCellWidget(i, 3, b)
        else:
            self.resumo.setItem(i, 3, QTableWidgetItem(onde))

    def _grupo_mudou(self, linha, *_a):
        grupo = self._grupo(linha)
        if grupo is None:
            return
        self._detalhados = lst = sorted(
            grupo[3], key=lambda a: (a.gravidade != "erro", -a.quantidade))
        pal = tema.atual()
        self.det.setRowCount(len(lst))
        for i, a in enumerate(lst):
            vals = (self.NIVEIS[a.gravidade], a.reg, a.campo, a.detalhe,
                    "%d" % a.quantidade)
            for j, v in enumerate(vals):
                it = QTableWidgetItem(str(v))
                if j == 0:
                    it.setForeground(QColor(pal.bad if a.gravidade == "erro"
                                            else pal.warn))
                if j == 4:
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight
                                        | Qt.AlignmentFlag.AlignVCenter)
                self.det.setItem(i, j, it)
        self.det.resizeColumnsToContents()

    def _ir(self, row, _col):
        """A lista dos casos, quando há vários — ou um só a conferir, que é
        lá que se diz que está certo; senão, o registro."""
        if not 0 <= row < len(self._detalhados):
            return
        a = self._detalhados[row]
        if self.ao_ver is not None and (len(a.ocorrencias) > 1 or a.chaves):
            self.ao_ver(a)
        elif a.uid is not None and self.ir_callback is not None:
            self.ir_callback(a.uid)


class DialogoOcorrencias(QDialog):
    """Lista item a item de **uma** regra, com o registro da linha escolhida
    aberto para corrigir ali mesmo (`doc` e `ao_alterar`) e o botão *Ir ao
    registro*.

    Fica atrás de um clique de propósito: a listagem completa só ajuda quando
    a correção é manual, registro a registro. Antes só o duplo-clique levava
    ao registro — e no Quick Support, onde a grade não está à vista, não
    levava a lugar nenhum.

    Com `ao_aceitar(chaves)` e algum caso a conferir na lista, aparece o
    *Está certo*, que vale para os casos a conferir da seleção.
    """

    COLS = ["Bloco", "Registro", "Descrição"]
    LARGURA_CAMPO = 160
    # acima disto os campos do registro rolam, e a lista fica com o resto
    ALTURA_MAX_CAMPOS = 260

    def __init__(self, titulo, problemas, ir_callback, parent=None,
                 doc=None, ao_alterar=None, ao_aceitar=None):
        super().__init__(parent)
        self.ir_callback = ir_callback
        self.ao_aceitar = ao_aceitar
        self.doc = doc
        self.ao_alterar = ao_alterar
        self.problemas = list(problemas)
        self._editores = []          # [(índice do campo, QLineEdit)]
        self._registro = None
        self._corrigidos = {}        # {(uid, descrição): texto da linha}
        self.setWindowTitle(titulo)
        self.resize(860, 620)
        lay = QVBoxLayout(self)
        dica = self.lbl_dica = QLabel(self._texto_da_dica())
        dica.setProperty("role", "dica")
        dica.setWordWrap(True)
        lay.addWidget(dica)
        self.tab = QTableWidget(0, len(self.COLS))
        self.tab.setHorizontalHeaderLabels(self.COLS)
        self.tab.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tab.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows)
        self.tab.setSelectionMode(
            QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tab.verticalHeader().setVisible(False)
        self.tab.horizontalHeader().setStretchLastSection(True)
        self.tab.horizontalHeader().setResizeContentsPrecision(200)
        self._preencher()
        self.tab.cellDoubleClicked.connect(self._ir)
        self.tab.currentCellChanged.connect(
            lambda linha, *_: self._mostrar(linha))
        self.tab.itemSelectionChanged.connect(self._selecao_mudou)
        lay.addWidget(self.tab, 1)

        # o registro da linha escolhida, campo a campo
        self.cx_registro = cartao()
        cx = QVBoxLayout(self.cx_registro)
        self.lbl_registro = QLabel("")
        self.lbl_registro.setProperty("role", "cartaoNome")
        cx.addWidget(self.lbl_registro)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # o fundo é o do cartão: sem o papel, a área pintava o fundo da
        # janela dentro dele (a faixa escura em volta dos campos)
        rolagem.setProperty("role", "campo")
        rolagem.viewport().setAutoFillBackground(False)
        self.rolagem = rolagem
        corpo = QWidget()
        corpo.setProperty("role", "campo")
        self.fluxo = LeiauteFluxo(corpo, espaco=megui.ESPACO["2"])
        self.fluxo.setContentsMargins(0, 0, 0, 0)
        rolagem.setWidget(corpo)
        cx.addWidget(rolagem)
        self.lbl_status = QLabel("")
        self.lbl_status.setProperty("role", "dica")
        self.lbl_status.setWordWrap(True)
        cx.addWidget(self.lbl_status)
        self.cx_registro.setVisible(doc is not None)
        lay.addWidget(self.cx_registro)

        rod = QHBoxLayout()
        self.b_ir = QPushButton("Ir ao registro")
        self.b_ir.clicked.connect(lambda: self._ir(self.tab.currentRow(), 0))
        rod.addWidget(self.b_ir)
        self.b_gravar = QPushButton("Gravar a correção")
        self.b_gravar.setProperty("role", "accent")
        self.b_gravar.clicked.connect(self.gravar)
        self.b_gravar.setVisible(doc is not None)
        rod.addWidget(self.b_gravar)
        self.b_certo = QPushButton("Está certo")
        self.b_certo.setToolTip(
            "Tira da lista os casos a conferir da seleção e os iguais a eles "
            "(o mesmo produto com a mesma tributação; diferença de valor, só "
            "aquele valor). Erro não se aceita: precisa de correção.")
        self.b_certo.clicked.connect(self.aceitar)
        self.b_certo.setVisible(ao_aceitar is not None
                                and any(p.chave for p in problemas))
        rod.addWidget(self.b_certo)
        rod.addStretch(1)
        b = QPushButton("Fechar")
        b.clicked.connect(self.close)
        rod.addWidget(b)
        lay.addLayout(rod)
        self._escolher(0)

    def _texto_da_dica(self):
        return ("%d ocorrência(s). Escolha uma linha para corrigir o "
                "registro aqui ou ir até ele na grade."
                if self.doc is not None else
                "%d ocorrência(s). Escolha uma linha e vá ao registro.") \
            % len(self.problemas)

    def _preencher(self):
        self.tab.setRowCount(len(self.problemas))
        for i, p in enumerate(self.problemas):
            texto = self._corrigidos.get((p.uid, p.descricao), p.descricao)
            for j, v in enumerate((p.bloco, p.reg, texto)):
                it = QTableWidgetItem(v)
                if j == 0:
                    it.setData(Qt.ItemDataRole.UserRole, p.uid)
                self.tab.setItem(i, j, it)
        self.tab.resizeColumnsToContents()

    def _escolher(self, linha):
        """Escolhe a linha (a última, se a lista encurtou) e mostra o
        registro dela."""
        linha = min(linha, len(self.problemas) - 1)
        if linha >= 0:
            self.tab.selectRow(linha)
        self._mostrar(linha)
        self._selecao_mudou()

    # ----------------------------------------------------------- está certo
    def _chaves_escolhidas(self):
        """As chaves dos casos a conferir da seleção (erro não tem)."""
        return [c for c in dict.fromkeys(
            self.problemas[i.row()].chave
            for i in self.tab.selectionModel().selectedRows()) if c]

    def _selecao_mudou(self):
        self.b_certo.setEnabled(bool(self._chaves_escolhidas()))

    def aceitar(self):
        """Marca como certos os casos a conferir da seleção: saem da lista
        com todos os que têm a mesma chave. A lista vazia se fecha."""
        chaves = set(self._chaves_escolhidas())
        if not chaves or self.ao_aceitar is None:
            return
        linha = min(i.row() for i in
                    self.tab.selectionModel().selectedRows())
        if not self.ao_aceitar(chaves):
            return
        self.problemas = [p for p in self.problemas
                          if p.chave not in chaves]
        if not self.problemas:
            self.reject()        # o close() não tira o painel embutido
            return
        self.tab.blockSignals(True)
        self.tab.clearSelection()
        self._preencher()
        self.tab.blockSignals(False)
        self.lbl_dica.setText(self._texto_da_dica())
        self._escolher(linha)

    # ------------------------------------------------------------- registro
    def _uid(self, linha):
        it = self.tab.item(linha, 0) if linha >= 0 else None
        return it.data(Qt.ItemDataRole.UserRole) if it is not None else None

    def _mostrar(self, linha):
        uid = self._uid(linha)
        self.b_ir.setEnabled(uid is not None)
        if self.doc is None:
            return
        while self.fluxo.count():
            w = self.fluxo.takeAt(0).widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        self._editores = []
        self.lbl_status.setText("")
        reg = next((r for r in self.doc.registros if r.uid == uid), None) \
            if uid is not None else None
        self._registro = reg
        self.b_gravar.setEnabled(reg is not None)
        if reg is None:
            self.lbl_registro.setText(
                "Registro não encontrado no arquivo (já removido?)."
                if uid is not None else "")
            return
        self.lbl_registro.setText("Registro %s — corrija o campo e grave"
                                  % reg.reg)
        nomes = self.doc.colunas(reg.reg, [reg])
        descricao = self.problemas[linha].descricao \
            if 0 <= linha < len(self.problemas) else ""
        pelo_nome = pelo_valor = None
        for i in range(1, len(reg.campos)):
            nome = nomes[i] if i < len(nomes) else "Campo %02d" % i
            edt = QLineEdit(reg.campos[i])
            edt.setFixedWidth(self.LARGURA_CAMPO)
            caixa = campo(nome, edt)
            caixa.setFixedWidth(self.LARGURA_CAMPO)
            self.fluxo.addWidget(caixa)
            self._editores.append((i, edt))
            # o campo que a descrição cita: pelo nome, senão pelo valor
            # (valor de um dígito casaria com qualquer número do texto)
            valor = reg.campos[i]
            if pelo_nome is None and re.search(
                    r"\b%s\b" % re.escape(nome), descricao):
                pelo_nome = edt
            if pelo_valor is None and len(valor) > 1 and re.search(
                    r"\b%s\b" % re.escape(valor), descricao):
                pelo_valor = edt
        acusado = pelo_nome or pelo_valor
        if acusado is not None:
            marcar_erro(acusado, "Campo apontado pela verificação.")
            acusado.setFocus()
            # o campo acusado pode estar abaixo da dobra: rola até ele
            # depois de o fluxo assentar
            QTimer.singleShot(0, lambda w=acusado.parentWidget():
                              self.rolagem.ensureWidgetVisible(w))
        self._ajustar_altura()

    def _ajustar_altura(self):
        """A área dos campos tem a altura deles, até o máximo: com altura
        fixa sobrava um vão vazio ou cortava a segunda linha, e mudava com a
        escala da tela (refeito a cada redimensionamento)."""
        largura = self.rolagem.viewport().width()
        if largura <= 0 or self.fluxo.count() == 0:
            return
        alt = self.fluxo.heightForWidth(largura)
        self.rolagem.setFixedHeight(min(alt, self.ALTURA_MAX_CAMPOS))

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        if self.doc is not None:
            self._ajustar_altura()

    def gravar(self):
        """Grava os campos alterados do registro escolhido. A lista não se
        refaz: quem diz se ficou certo é o Diagnóstico, que confere de novo
        a cada alteração."""
        reg = self._registro
        if reg is None or self.doc is None:
            return
        mudou = 0
        for i, edt in self._editores:
            novo = edt.text()
            if novo != reg.valor(i):
                self.doc.alterar_campo(reg, i, novo)
                mudou += 1
        if not mudou:
            self.lbl_status.setText("Nada mudou neste registro.")
            return
        if self.ao_alterar is not None:
            self.ao_alterar()
        linha = self.tab.currentRow()
        it = self.tab.item(linha, 2)
        if it is not None:
            p = self.problemas[linha]
            texto = "Corrigido (%d campo(s)). Era: %s" % (mudou, p.descricao)
            # guardado: o *Está certo* noutra linha refaz a lista
            self._corrigidos[(p.uid, p.descricao)] = texto
            it.setText(texto)
        # o registro já não é o que a chave descreve
        for p in self.problemas:
            if p.uid == reg.uid:
                p.chave = ""
        self._selecao_mudou()
        self.lbl_status.setText(
            "%d campo(s) gravado(s) no %s. Salve o arquivo para manter."
            % (mudou, reg.reg))

    def _ir(self, row, _col):
        uid = self._uid(row)
        if uid is not None and self.ir_callback is not None:
            self.ir_callback(uid)


class DialogoRevisao(QDialog):
    """Painel de revisão: **um resumo por regra**, com o atalho para a função
    que corrige cada uma.

    A versão anterior listava as ocorrências uma a uma — 1.887 linhas dizendo
    "COD_ITEM tal não é referenciado", numa tela onde não havia como corrigir
    nenhuma. O que a pessoa precisa saber ali é *quantos* e *qual função
    resolve*; a lista detalhada só interessa quando a correção é manual, e por
    isso ficou atrás do botão "Ver ocorrências".
    """

    COLS = ["", "Verificação", "Ocorrências", "Como corrigir"]

    def __init__(self, por_regra, ir_callback, parent=None, acoes=None,
                 doc=None, ao_alterar=None):
        """`por_regra` é `[(rotulo, [problemas])]`; `acoes` mapeia o rótulo
        para (texto do botão, função); `doc` e `ao_alterar` deixam corrigir
        o registro na lista de ocorrências."""
        super().__init__(parent)
        self.doc = doc
        self.ao_alterar = ao_alterar
        self.ir_callback = ir_callback
        self.acoes = acoes or {}
        self.setWindowTitle("Revisão de erros")
        self.resize(860, 420)
        lay = QVBoxLayout(self)

        self.lbl = QLabel()
        lay.addWidget(self.lbl)
        dica = QLabel("Cada linha mostra quantos erros a verificação achou e "
                      "qual função resolve. Sem correção automática, "
                      "\"Ver ocorrências\" abre a lista para corrigir na "
                      "grade. Aqui aparecem também os casos marcados como "
                      "Está certo no Diagnóstico.")
        dica.setWordWrap(True)
        dica.setProperty("role", "dica")
        lay.addWidget(dica)

        self.tab = QTableWidget(0, len(self.COLS))
        self.tab.setHorizontalHeaderLabels(self.COLS)
        self.tab.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tab.verticalHeader().setVisible(False)
        self.tab.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(self.tab, 1)

        rod = QHBoxLayout()
        rod.addStretch(1)
        b_fechar = QPushButton("Fechar")
        b_fechar.clicked.connect(self.close)
        rod.addWidget(b_fechar)
        lay.addLayout(rod)
        self.atualizar(por_regra)

    def atualizar(self, por_regra):
        """Mostra estas ocorrências: ao abrir e depois de cada alteração no
        arquivo (ver `DialogoDiagnostico.atualizar`)."""
        self.por_regra = dict(por_regra)
        self.problemas = [p for _r, ps in por_regra for p in ps]
        pal = tema.atual()
        total = len(self.problemas)
        self.lbl.setText("<b>%d</b> ocorrência(s) em %d verificação(ões)."
                         % (total, len(por_regra)))
        definir_papel(self.lbl, "ok" if total == 0 else "erro")
        ordem = sorted(((r, len(ps)) for r, ps in por_regra),
                       key=lambda x: -x[1])
        self.tab.setRowCount(0)
        self.tab.setRowCount(len(ordem))
        for i, (rotulo, n) in enumerate(ordem):
            marca = QTableWidgetItem("✔" if n == 0 else "●")
            marca.setForeground(QColor(pal.ok if n == 0 else pal.bad))
            marca.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tab.setItem(i, 0, marca)
            self.tab.setItem(i, 1, QTableWidgetItem(rotulo))
            it_n = QTableWidgetItem("%d" % n)
            it_n.setTextAlignment(Qt.AlignmentFlag.AlignRight
                                  | Qt.AlignmentFlag.AlignVCenter)
            if n:
                it_n.setForeground(QColor(pal.bad))
            self.tab.setItem(i, 2, it_n)
            self.tab.setCellWidget(i, 3, self._acao(rotulo, n))
        self.tab.resizeColumnsToContents()
        self.tab.setColumnWidth(0, 28)

    def _acao(self, rotulo, n):
        """Botão da linha: a correção em massa quando existe, senão a lista."""
        if not n:
            return QLabel("  —")
        par = self.acoes.get(rotulo)
        b = QPushButton(par[0] if par else "Ver ocorrências…")
        if par:
            b.clicked.connect(lambda _=False, fn=par[1]: fn())
        else:
            b.clicked.connect(
                lambda _=False, t=rotulo: self._ver(t, self.por_regra.get(t,
                                                                          [])))
        return b

    def _ver(self, titulo, problemas):
        if not problemas:
            informar(self, titulo,
                     "Sem ocorrências para listar.")
            return
        self._dlg = abrir_janela(self, DialogoOcorrencias(
            titulo, problemas, self.ir_callback, self, doc=self.doc,
            ao_alterar=self.ao_alterar))
