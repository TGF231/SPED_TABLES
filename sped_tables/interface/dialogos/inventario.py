# -*- coding: utf-8 -*-
"""Inventário (bloco H) a partir do sistema ou de planilha, comparação e
atualização do 0200."""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QFileDialog,
    QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget,
)

from sped_tables.dominio import erp
from sped_tables.dominio.sped_model import negativo_no_inventario
from sped_tables.infra.paralelo import Cancelado
from sped_tables.interface.comum import exportar_csv
from sped_tables.interface import tema
from sped_tables.interface import tema_tokens as megui
from sped_tables.interface.comum import _br, calcular
from sped_tables.interface.comum import (abrir_janela, arquivo_alterado,
                                         em_segundo_plano, informar,
                                         janela_de)
from sped_tables.interface.aviso_embutido import Caixa


# ---------------------------------------------------------------------------
# Diálogo de resultado da conferência de entradas (NF-e 55)
# ---------------------------------------------------------------------------
class DialogoComparaInventario(QDialog):
    """Resultado da comparação entre o inventário escriturado (H010) e a
    planilha — por código e quantidade, sem alterar o arquivo."""

    COLS = ["Situação", "Código do item", "Qtde. SPED", "Qtde. lida",
            "Diferença"]

    def __init__(self, res, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Comparar com o inventário atual")
        self.resize(760, 560)
        lay = QVBoxLayout(self)

        resumo = QLabel(
            "Conferem: <b>%d</b> &nbsp;·&nbsp; Quantidade divergente: "
            "<b>%d</b> &nbsp;·&nbsp; Só no SPED: <b>%d</b> &nbsp;·&nbsp; "
            "Só nos dados lidos: <b>%d</b><br>Soma das quantidades — SPED: "
            "<b>%s</b> &nbsp;|&nbsp; dados lidos: <b>%s</b>"
            % (res["iguais"], len(res["divergentes"]), len(res["so_sped"]),
               len(res["so_planilha"]), _br(res["tot_sped"]),
               _br(res["tot_planilha"])))
        resumo.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(resumo)

        pal = tema.atual()
        linhas = []
        for cod, qs, qp, dif in res["divergentes"]:
            linhas.append(("Quantidade difere", cod, _br(qs), _br(qp),
                           _br(dif), pal.bad))
        for cod, q in res["so_sped"]:
            linhas.append(("Só no SPED", cod, _br(q), "—", "", pal.warn))
        for cod, q in res["so_planilha"]:
            linhas.append(("Só nos dados lidos", cod, "—", _br(q), "", pal.info))

        self.tab = QTableWidget(len(linhas), len(self.COLS))
        self.tab.setHorizontalHeaderLabels(self.COLS)
        self.tab.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tab.setAlternatingRowColors(True)
        # a ordenação só é ligada depois de preencher: com ela ativa, cada
        # setItem reordena a tabela e as células seguintes caem em outra linha
        self.tab.setSortingEnabled(False)
        self.tab.horizontalHeader().setStretchLastSection(True)
        for i, ln in enumerate(linhas):
            for c, v in enumerate(ln[:5]):
                it = QTableWidgetItem(str(v))
                if c == 0:
                    it.setForeground(QColor(ln[5]))
                self.tab.setItem(i, c, it)
        # o indicador -1 precisa vir ANTES de ligar a ordenação: o
        # QTableWidget ordena o próprio modelo e, depois de ordenado,
        # não há como voltar à ordem de montagem (divergentes -> só no SPED -> só na planilha).
        # O clique no cabeçalho continua ordenando normalmente.
        self.tab.horizontalHeader().setSortIndicator(
            -1, Qt.SortOrder.AscendingOrder)
        self.tab.setSortingEnabled(True)
        # sem limitar a precisão, o ajuste de largura mede as 5 células de
        # cada linha — num inventário inteiro (11 mil itens) isso trava a
        # abertura do diálogo por segundos. As 200 primeiras bastam.
        self.tab.horizontalHeader().setResizeContentsPrecision(200)
        self.tab.resizeColumnsToContents()
        lay.addWidget(self.tab, 1)

        self._linhas = linhas
        rod = QHBoxLayout()
        if not linhas:
            ok = QLabel("O inventário atual e os dados lidos conferem integralmente.")
            ok.setProperty("role", "ok")
            rod.addWidget(ok)
        rod.addStretch(1)
        b_csv = QPushButton("Exportar CSV")
        b_csv.clicked.connect(self._exportar)
        b_csv.setEnabled(bool(linhas))
        b_fechar = QPushButton("Fechar")
        b_fechar.clicked.connect(self.accept)
        rod.addWidget(b_csv)
        rod.addWidget(b_fechar)
        lay.addLayout(rod)

    def _exportar(self):
        exportar_csv(self, "Exportar comparação", "comparacao_inventario.csv",
                     self.COLS, (ln[:5] for ln in self._linhas))


class DialogoAtualizar0200(QDialog):
    """Escolha, campo a campo, do que a planilha vai corrigir no cadastro
    0200 já existente.

    Existe porque "sobrescrever tudo" não é seguro: no arquivo real que
    motivou a função, a planilha corrigia 447 NCM truncados — e ao mesmo
    tempo plantaria `TIPO_ITEM` inválido em 1.273 itens que estavam certos.
    Quem decide é quem conhece a empresa, mas só depois de ver os números.
    """

    COLS = ["", "Campo", "Itens", "Exemplo"]

    def __init__(self, previa, avisos=None, parent=None, registro="0200",
                 sujeito="O inventário lido", titulo=None,
                 botao="Aplicar e importar"):
        super().__init__(parent)
        self.setWindowTitle(titulo or "Atualizar o cadastro %s pelos "
                            "dados lidos" % registro)
        self.resize(760, 460)
        self.previa = previa
        avisos = avisos or {}
        lay = QVBoxLayout(self)

        total = sum(len(v) for v in previa.values())
        lay.addWidget(QLabel(
            "%s mudaria <b>%d</b> valor(es) no cadastro %s. Marque o que "
            "deve ser corrigido:" % (sujeito, total, registro)))

        pal = tema.atual()
        self.tab = QTableWidget(len(previa), len(self.COLS))
        self.tab.setHorizontalHeaderLabels(self.COLS)
        self.tab.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tab.setAlternatingRowColors(True)
        self.tab.horizontalHeader().setStretchLastSection(True)
        self._campos = []
        ordem = sorted(previa.items(), key=lambda x: -len(x[1]))
        for i, (campo, lst) in enumerate(ordem):
            self._campos.append(campo)
            _qtd, _txt, desmarcar = avisos.get(campo, (0, "", False))
            it = QTableWidgetItem("")
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            # campo cujo valor novo é inválido nasce desmarcado
            it.setCheckState(Qt.CheckState.Unchecked if desmarcar
                             else Qt.CheckState.Checked)
            self.tab.setItem(i, 0, it)
            rot = QTableWidgetItem(campo)
            if campo in avisos:
                rot.setForeground(QColor(pal.bad if desmarcar else pal.warn))
            self.tab.setItem(i, 1, rot)
            self.tab.setItem(i, 2, QTableWidgetItem(str(len(lst))))
            exemplo = "; ".join("%s: %s → %s" % (c, a or "(vazio)", b)
                                for c, a, b in lst[:2])
            self.tab.setItem(i, 3, QTableWidgetItem(exemplo))
        self.tab.resizeColumnsToContents()
        lay.addWidget(self.tab, 1)

        for campo, (qtd, texto, desmarcar) in sorted(avisos.items()):
            av = QLabel("⚠ <b>%s</b> — %d item(ns): %s.%s"
                        % (campo, qtd, texto,
                           " Deixei desmarcado." if desmarcar else ""))
            av.setWordWrap(True)
            av.setProperty("role", "erro" if desmarcar else "aviso")
            lay.addWidget(av)

        nota = QLabel(
            "Coluna não mapeada e valor vazio nunca apagam o que já está no "
            "cadastro.")
        nota.setWordWrap(True)
        nota.setProperty("role", "dica")
        lay.addWidget(nota)

        rod = QHBoxLayout()
        rod.addStretch(1)
        b_ok = QPushButton(botao)
        b_ok.clicked.connect(self.accept)
        b_ca = QPushButton("Cancelar")
        b_ca.clicked.connect(self.reject)
        rod.addWidget(b_ok)
        rod.addWidget(b_ca)
        lay.addLayout(rod)

    def escolhidos(self):
        """Campos marcados, no formato aceito por `importar_inventario_h010`."""
        return {self._campos[i] for i in range(self.tab.rowCount())
                if self.tab.item(i, 0).checkState() == Qt.CheckState.Checked}


class DialogoImportarInventario(QDialog):
    """Lê o estoque do sistema da empresa numa data, ou uma planilha
    (XLSX/CSV), e gera o inventário do bloco H (H005 e H010),
    criando no 0200 apenas os itens que ainda não estão cadastrados."""

    # (chave canônica, rótulo, obrigatório, palavras-chave p/ auto-detecção)
    CAMPOS = [
        ("cod_item", "Código do item (COD_ITEM)", True,
         ("cod_item", "codigo do item", "cod. item", "cod item", "codigo",
          "código", "cod prod", "produto", "item")),
        ("descr_item", "Descrição (0200)", False,
         ("descr", "descricao", "descrição", "nome do produto", "nome")),
        ("unid", "Unidade (UNID; vazia: a do 0200)", False,
         ("unid", "unidade", "un.")),
        ("qtd", "Quantidade (QTD)", True,
         ("qtd", "quantidade", "quant", "estoque", "saldo")),
        ("vl_unit", "Valor unitário (VL_UNIT)", False,
         ("vl_unit", "valor unitario", "valor unitário", "vl unit",
          "unitario", "unitário", "custo", "preco", "preço")),
        ("vl_item", "Valor total (VL_ITEM)", False,
         ("vl_item", "valor total", "vl total", "total")),
        ("ind_prop", "Indicador de propriedade (IND_PROP)", False,
         ("ind_prop", "propriedade", "posse")),
        ("cod_part", "Participante (COD_PART)", False,
         ("cod_part", "participante", "fornecedor")),
        ("txt_compl", "Complemento (TXT_COMPL)", False,
         ("txt_compl", "complement", "observ", "obs")),
        ("cod_cta", "Conta contábil (COD_CTA)", False,
         ("cod_cta", "conta contabil", "conta contábil", "conta")),
        ("vl_item_ir", "Valor item IR (VL_ITEM_IR)", False,
         ("vl_item_ir", "valor ir", "ir")),
        ("tipo_item", "Tipo do item (0200)", False, ("tipo",)),
        ("cod_ncm", "NCM (0200)", False, ("ncm",)),
        ("cod_barra", "Código de barras (0200)", False,
         ("barra", "ean", "gtin")),
        ("ex_ipi", "EX IPI (0200)", False, ("ex_ipi", "ex ipi")),
        ("cod_gen", "Gênero (0200)", False, ("cod_gen", "genero", "gênero")),
        ("aliq_icms", "Alíquota ICMS (0200)", False,
         ("aliq_icms", "aliquota", "alíquota", "aliq")),
        ("cest", "CEST (0200)", False, ("cest",)),
    ]
    MOTIVOS = [("01", "01 - Final do período"),
               ("02", "02 - Mudança de tributação da mercadoria"),
               ("03", "03 - Solicitação da baixa cadastral/paralisação"),
               ("04", "04 - Alteração de regime de pagamento"),
               ("05", "05 - Determinação dos fiscos"),
               ("06", "06 - Controle das mercadorias sujeitas a ST")]

    def __init__(self, doc, dt_padrao, parent=None):
        super().__init__(parent)
        self.doc = doc
        self.cabecalho = []
        self.linhas_brutas = []
        self.numeros_linha = []      # linha de cada uma na planilha
        self.posicao = None          # a do sistema; None: veio de planilha
        self.setWindowTitle("Importar inventário (bloco H)")
        self.resize(720, 640)
        lay = QVBoxLayout(self)

        com_erp = self._tem_erp()
        info = QLabel(
            ("Informe a data e clique em <b>Ler do sistema…</b>, ou selecione "
             if com_erp else "Selecione ")
            + "a planilha com o inventário (a primeira linha deve ser o "
            "cabeçalho). As colunas são reconhecidas automaticamente pelo nome; "
            "ajuste o mapeamento se necessário. Basta código, quantidade e "
            "valor: a unidade sai do <b>0200</b>, e o item que ainda não "
            "está nele é cadastrado com a descrição e a unidade da planilha"
            + (" ou, faltando, do cadastro do sistema (o E-Trade deste "
               "computador é achado sozinho)." if com_erp else "."))
        info.setWordWrap(True)
        lay.addWidget(info)

        lin = QHBoxLayout()
        self.ed_arq = QLineEdit()
        self.ed_arq.setPlaceholderText("Planilha .xlsx / .csv")
        b_sel = QPushButton("Selecionar…")
        b_sel.clicked.connect(self._escolher)
        b_erp = QPushButton("Ler do sistema…")
        b_erp.setToolTip("O estoque do sistema da empresa na data do "
                         "inventário, com o cadastro dos produtos.\n"
                         "O E-Trade deste computador é achado sozinho; os "
                         "outros, em Configurações → Conexões com sistemas.")
        b_erp.clicked.connect(self._do_erp)
        lin.addWidget(self.ed_arq, 1)
        lin.addWidget(b_sel)
        lin.addWidget(b_erp)
        b_erp.setVisible(com_erp)
        lay.addLayout(lin)

        cab = QHBoxLayout()
        cab.addWidget(QLabel("Data do inventário:"))
        self.ed_dt = QLineEdit(dt_padrao or "")
        self.ed_dt.setPlaceholderText("DDMMAAAA")
        self.ed_dt.setMaximumWidth(110)
        self.ed_dt.textChanged.connect(self._data_mudou)
        cab.addWidget(self.ed_dt)
        cab.addSpacing(megui.ESPACO["3"])
        cab.addWidget(QLabel("Motivo:"))
        self.cb_motivo = QComboBox()
        for _c, rot in self.MOTIVOS:
            self.cb_motivo.addItem(rot)
        cab.addWidget(self.cb_motivo, 1)
        cab.addSpacing(megui.ESPACO["3"])
        cab.addWidget(QLabel("IND_PROP padrão:"))
        self.ed_prop = QLineEdit("0")
        self.ed_prop.setMaximumWidth(40)
        cab.addWidget(self.ed_prop)
        lay.addLayout(cab)

        self.chk_atualizar = QCheckBox(
            "Atualizar o cadastro (0200) dos itens que já existem com os "
            "dados lidos")
        self.chk_atualizar.setToolTip(
            "Use quando o 0200 do arquivo é que está errado — NCM truncado, "
            "descrição velha, CEST ausente.\n"
            "Só mexe nas colunas lidas, e célula vazia não apaga o "
            "que já está no cadastro.")
        lay.addWidget(self.chk_atualizar)

        # o nome e o padrão são os do relatório de estoque do E-Trade
        self.chk_inativos = QCheckBox("Não incluir produtos inativos")
        self.chk_inativos.setChecked(True)
        self.chk_inativos.setVisible(False)
        self.chk_inativos.setToolTip(
            "Produto inativo hoje pode ter tido estoque na data do "
            "inventário.\nDesmarque para incluir os que tinham saldo.")
        self.chk_inativos.toggled.connect(self._inativos_mudou)
        lay.addWidget(self.chk_inativos)

        self.grupo = QGroupBox("Mapeamento das colunas")
        scr = QScrollArea()
        scr.setWidgetResizable(True)
        interno = QWidget()
        form = QFormLayout(interno)
        self.combos = {}
        for chave, rotulo, obrig, _kw in self.CAMPOS:
            cb = QComboBox()
            cb.addItem("(não usar)")
            self.combos[chave] = cb
            form.addRow(rotulo + (" *" if obrig else ""), cb)
        scr.setWidget(interno)
        gl = QVBoxLayout(self.grupo)
        gl.addWidget(scr)
        lay.addWidget(self.grupo, 1)

        self.lbl = QLabel(("Leia do sistema ou selecione" if com_erp
                           else "Selecione") + " uma planilha para começar.")
        self.lbl.setWordWrap(True)
        lay.addWidget(self.lbl)

        rod = QHBoxLayout()
        b_conf = QPushButton("Conferir com o 0200")
        b_conf.clicked.connect(self._conferir)
        b_comp = QPushButton("Comparar com inventário atual")
        b_comp.setToolTip("Compara o H010 já escriturado com a planilha "
                          "(código e quantidade), sem alterar o arquivo")
        b_comp.clicked.connect(self._comparar)
        self.b_imp = QPushButton("Importar inventário")
        self.b_imp.clicked.connect(self._importar)
        self.b_imp.setEnabled(False)
        b_fechar = QPushButton("Fechar")
        b_fechar.clicked.connect(self.reject)
        rod.addWidget(b_conf)
        rod.addWidget(b_comp)
        rod.addStretch(1)
        rod.addWidget(self.b_imp)
        rod.addWidget(b_fechar)
        lay.addLayout(rod)

    def _tem_erp(self):
        """O Quick Support não fala com o ERP (`Modo.tem_erp`)."""
        modo = getattr(janela_de(self), "modo", None)
        return modo is None or modo.tem_erp

    def _definir_posicao(self, posicao):
        """A origem das linhas: a posição lida do sistema, ou None, a
        planilha. Do sistema não há coluna a mapear, e a prévia fica no
        lugar do mapeamento."""
        self.posicao = posicao
        self.grupo.setVisible(posicao is None)
        self.chk_inativos.setVisible(posicao is not None)
        self.layout().setStretchFactor(self.lbl, 0 if posicao is None else 1)
        self.lbl.setContentsMargins(
            0, 0 if posicao is None else megui.ESPACO["3"], 0, 0)
        self.lbl.setAlignment(
            Qt.AlignmentFlag.AlignLeft
            | (Qt.AlignmentFlag.AlignVCenter if posicao is None
               else Qt.AlignmentFlag.AlignTop))

    # ------------------------------------------------------------ leitura
    def _escolher(self):
        caminho, _ = QFileDialog.getOpenFileName(
            self, "Planilha do inventário", "",
            "Planilhas (*.xlsx *.xlsm *.csv);;Todos (*.*)")
        if not caminho:
            return
        self.ed_arq.setText(caminho)
        try:
            lido = em_segundo_plano(
                self, "Planilha", "Lendo a planilha…",
                lambda _progresso, cancelar: self._ler(caminho, cancelar))
            self.cabecalho, self.linhas_brutas, self.numeros_linha = lido
        except Cancelado:
            self.ed_arq.clear()
            return
        except Exception as exc:  # noqa: BLE001
            Caixa.critical(self, "Planilha",
                                 "Não foi possível ler:\n%s" % exc)
            return
        for cb in self.combos.values():
            cb.clear()
            cb.addItem("(não usar)")
            for h in self.cabecalho:
                cb.addItem(str(h))
        self._auto_mapear()
        self._definir_posicao(None)
        self.lbl.setText("Planilha lida: %d linha(s), %d coluna(s)."
                         % (len(self.linhas_brutas), len(self.cabecalho)))
        self.b_imp.setEnabled(True)

    def _do_erp(self):
        """O estoque do sistema no lugar da planilha: as linhas já chegam
        nas chaves canônicas, e cada combo aponta para a sua. Só lê: quem
        grava é o *Importar inventário*, depois da prévia."""
        from sped_tables.aplicacao import erp as caso
        from sped_tables.interface.dialogos.erp import (escolher_conexao,
                                                        no_banco)
        titulo = "Inventário pelo sistema"
        dt = self.ed_dt.text().strip()
        try:
            caso.data_do_inventario(dt)
        except caso.ErroDeBanco as exc:
            Caixa.warning(self, titulo, str(exc))
            return
        par = escolher_conexao(self, self.doc, "estoque", titulo)
        if par is None:
            return
        cfg, conexao = par
        posicao = no_banco(self, titulo, "Lendo o estoque do sistema…",
                           lambda: caso.inventario(
                               cfg, conexao, dt,
                               sem_inativos=self.chk_inativos.isChecked()))
        if posicao is None:
            return
        if not posicao.linhas and not posicao.inativos:
            informar(self, titulo, "\n".join(
                ["Nenhum item com saldo em %s."
                 % posicao.dia.strftime("%d/%m/%Y")]
                + self._avisos_da_posicao(posicao)))
            return
        self.ed_arq.setText("Sistema: %s" % conexao.nome)
        self._mostrar_posicao(posicao)

    def _mostrar_posicao(self, posicao):
        linhas = posicao.linhas
        chaves = [c for c, _r, _o, _k in self.CAMPOS]
        self.cabecalho = chaves
        self.linhas_brutas = [[ln.get(k) for k in chaves] for ln in linhas]
        self.numeros_linha = list(range(1, len(linhas) + 1))
        for chave, cb in self.combos.items():
            cb.clear()
            cb.addItem("(não usar)")
            cb.addItems(chaves)
            tem = any(ln.get(chave) not in (None, "") for ln in linhas)
            cb.setCurrentIndex(chaves.index(chave) + 1 if tem else 0)
        self._definir_posicao(posicao)
        self._data_mudou(self.ed_dt.text())

    def _inativos_mudou(self, marcado):
        p = self.posicao
        if p is not None:
            self._mostrar_posicao(erp.posicao_do_inventario(
                p.registros, p.dia, p.custo_de_hoje, marcado))

    @staticmethod
    def _avisos_da_posicao(p):
        """O que a pessoa precisa saber antes de gravar, uma frase cada."""
        avisos = []
        if p.linhas and p.custo_de_hoje:
            avisos.append("O valor é o custo de hoje, não o da data.")
        if p.inativos:
            avisos.append(
                ("%d item(ns) inativos hoje tinham saldo na data e ficaram "
                 "de fora. Para incluí-los, desmarque \"Não incluir produtos "
                 "inativos\"." if p.sem_inativos else
                 "%d item(ns) inativos hoje entram: tinham saldo na data.")
                % p.inativos)
        if p.sem_custo:
            avisos.append("%d item(ns) sem custo entram com valor zero."
                          % p.sem_custo)
        fora = ["%d %s" % (n, texto) for n, texto in (
            (p.negativos, "com quantidade negativa"),
            (p.zerados, "com saldo zero")) if n]
        if fora:
            avisos.append("Ficaram de fora: %s." % " e ".join(fora))
        return avisos

    def _previa(self):
        p = self.posicao
        texto = ("Estoque em <b>%s</b>: <b>%d</b> item(ns) com saldo."
                 % (p.dia.strftime("%d/%m/%Y"), len(p.linhas)))
        if p.linhas:
            texto += (" Nada foi gravado ainda: confira e clique em "
                      "<b>Importar inventário</b>.")
        avisos = self._avisos_da_posicao(p)
        if avisos:
            texto += ("<br><span style='color:%s'>%s</span>"
                      % (tema.atual().warn, "<br>".join(avisos)))
        return texto

    def _data_mudou(self, texto):
        """A quantidade lida do sistema é a de um dia: com outra data no
        campo, o H005 diria um dia e os itens, outro."""
        if self.posicao is None:
            return
        dia = self.posicao.dia
        igual = texto.strip() == dia.strftime("%d%m%Y")
        self.b_imp.setEnabled(igual and bool(self.posicao.linhas))
        self.lbl.setText(self._previa() if igual else
                         "A data mudou: o estoque lido é o de <b>%s</b>. "
                         "Clique em <b>Ler do sistema…</b> para ler o da "
                         "data nova." % dia.strftime("%d/%m/%Y"))

    @staticmethod
    def _ler(caminho, cancelar=lambda: False):
        """Devolve (cabecalho, linhas, números das linhas na planilha) da
        primeira aba/arquivo — o número é o que a pessoa vê no Excel, para a
        mensagem de célula inválida apontar o lugar certo."""
        if caminho.lower().endswith(".csv"):
            import csv
            linhas = []
            # UTF-8 primeiro, e com `-sig` para comer o BOM: latin-1 aceita
            # qualquer byte e nunca falha, então tentá-lo antes tornava o
            # resto código morto — CSV salvo do Excel em UTF-8 entrava com a
            # acentuação corrompida e com o BOM colado no **nome da primeira
            # coluna**, o que sozinho já quebrava o mapeamento do cabeçalho.
            for enc in ("utf-8-sig", "utf-8", "latin-1"):
                try:
                    with open(caminho, encoding=enc, newline="") as fh:
                        amostra = fh.read(4096)
                        fh.seek(0)
                        try:
                            dialeto = csv.Sniffer().sniff(amostra, ";,\t")
                        except csv.Error:
                            dialeto = csv.excel
                            dialeto.delimiter = ";"
                        linhas = list(csv.reader(fh, dialeto))
                    break
                except UnicodeDecodeError:
                    continue
            if not linhas:
                return [], [], []
            return (linhas[0], linhas[1:],
                    list(range(2, len(linhas) + 1)))
        import openpyxl
        wb = openpyxl.load_workbook(caminho, read_only=True, data_only=True)
        ws = wb.active
        linhas, numeros = [], []
        cabecalho = []
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            if i % 500 == 0 and cancelar():
                raise Cancelado
            if i == 0:
                cabecalho = [("" if v is None else v) for v in row]
                continue
            if all(v is None or str(v).strip() == "" for v in row):
                continue
            linhas.append(list(row))
            numeros.append(i + 1)
        return cabecalho, linhas, numeros

    def _auto_mapear(self):
        """Pré-seleciona cada coluna pelo nome do cabeçalho."""
        norm = [str(h).strip().lower() for h in self.cabecalho]
        usados = set()
        for chave, _rot, _ob, palavras in self.CAMPOS:
            achou = None
            for p in palavras:                      # 1º: igualdade
                for j, h in enumerate(norm):
                    if j not in usados and h == p:
                        achou = j
                        break
                if achou is not None:
                    break
            if achou is None:                       # 2º: contém
                for p in palavras:
                    for j, h in enumerate(norm):
                        if j not in usados and p in h:
                            achou = j
                            break
                    if achou is not None:
                        break
            if achou is not None:
                usados.add(achou)
                self.combos[chave].setCurrentIndex(achou + 1)

    def _linhas_mapeadas(self):
        """Converte as linhas da planilha em dicts com as chaves canônicas."""
        mapa = {}
        for chave, _r, _o, _k in self.CAMPOS:
            i = self.combos[chave].currentIndex() - 1
            if i >= 0:
                mapa[chave] = i
        faltando = [rot for ch, rot, ob, _k in self.CAMPOS
                    if ob and ch not in mapa]
        if faltando:
            Caixa.warning(
                self, "Mapeamento",
                "Informe a coluna para: %s" % ", ".join(faltando))
            return None
        out = []
        for k, row in enumerate(self.linhas_brutas):
            d = {}
            for chave, i in mapa.items():
                d[chave] = row[i] if i < len(row) else None
            if k < len(self.numeros_linha):
                d["_linha"] = self.numeros_linha[k]
            if str(d.get("cod_item") or "").strip():
                out.append(d)
        return out

    def _completar(self, linhas):
        """Itens fora do 0200 sem descrição ou unidade na planilha: completa
        pelo cadastro de produtos do ERP da empresa. Sem ERP, as linhas
        voltam como vieram — a conferência aponta e a importação recusa."""
        from sped_tables.aplicacao import erp as caso
        from sped_tables.interface.dialogos.erp import (escolher_conexao,
                                                        no_banco)
        if not self._tem_erp():
            return linhas
        codigos = self.doc.codigos_0200()
        if not any(str(ln.get("cod_item") or "").strip() not in codigos
                   and self.doc.falta_no_cadastro(ln) for ln in linhas):
            return linhas
        titulo = "Completar pelo ERP"
        par = escolher_conexao(self, self.doc, "produtos", titulo,
                               opcional=True)
        if par is None:
            return linhas
        cfg, conexao = par
        completas = no_banco(
            self, titulo, "Lendo o cadastro de produtos do ERP…",
            lambda: caso.completar_inventario(cfg, conexao, linhas, codigos))
        return linhas if completas is None else completas

    # ------------------------------------------------------------- ações
    def _conferir(self):
        linhas = self._linhas_mapeadas()
        if linhas is None:
            return
        linhas = self._completar(linhas)
        c = self.doc.conferir_itens_inventario(linhas)
        div = c["divergentes"]
        pal = tema.atual()
        texto = ("<b>%d</b> item(ns) lidos · <b>%d</b> já cadastrados no "
                 "0200 · <b>%d</b> serão criados."
                 % (len(linhas), len(c["existentes"]), len(c["novos"])))
        if c["duplicados"]:
            texto += ("<br><span style='color:%s'>%d código(s) repetido(s) nos "
                      "dados lidos — só a primeira ocorrência será usada.</span>"
                      % (pal.warn, len(c["duplicados"])))
        if c.get("sem_qtd") or c.get("sem_valor"):
            texto += ("<br><span style='color:%s'>%d item(ns) com quantidade "
                      "zero e %d sem valor — serão escriturados como estão."
                      "</span>" % (pal.warn, c.get("sem_qtd", 0), c.get("sem_valor", 0)))
        if c.get("sem_cadastro"):
            texto += ("<br><span style='color:%s'>%d item(ns) fora do 0200 "
                      "sem descrição ou unidade%s — a importação os "
                      "recusa: %s%s</span>"
                      % (pal.bad, len(c["sem_cadastro"]),
                         " (nem na planilha, nem no ERP)"
                         if self._tem_erp() else "",
                         ", ".join(c["sem_cadastro"][:5]),
                         " …" if len(c["sem_cadastro"]) > 5 else ""))
        if c.get("ncm_truncado"):
            texto += ("<br><span style='color:%s'>%d item(ns) com NCM de 7 "
                      "dígitos no <b>0200 deste arquivo</b> (zero à esquerda "
                      "perdido) — o NCM lido confere; corrija o cadastro."
                      "</span>" % (pal.warn, len(c["ncm_truncado"])))
        if div:
            amostra = "; ".join("%s: %s (0200) ≠ %s (lido)"
                                % (d[0], d[2][:24], d[3][:24]) for d in div[:3])
            texto += ("<br><span style='color:%s'>%d divergência(s) com o "
                      "cadastro 0200 — o cadastro atual é mantido. %s%s</span>"
                      % (pal.bad, len(div), amostra, " …" if len(div) > 3 else ""))
        self.lbl.setText(texto)

    def _comparar(self):
        """Compara o inventário já escriturado com a planilha, sem alterar."""
        linhas = self._linhas_mapeadas()
        if linhas is None:
            return
        res = self.doc.comparar_inventario_h010(linhas)
        if res["sem_h010"]:
            informar(
                self, "Comparar inventário",
                "O arquivo ainda não tem inventário escriturado (nenhum H010) "
                "para comparar. Use \"Importar inventário\" para gerá-lo.")
            return
        n = (len(res["divergentes"]) + len(res["so_sped"])
             + len(res["so_planilha"]))
        self.lbl.setText(
            "Comparação com o inventário atual: <b>%d</b> item(ns) conferem, "
            "<b>%d</b> com quantidade diferente, <b>%d</b> só no SPED, "
            "<b>%d</b> só nos dados lidos."
            % (res["iguais"], len(res["divergentes"]), len(res["so_sped"]),
               len(res["so_planilha"])))
        abrir_janela(self, DialogoComparaInventario(res, self))
        if n == 0:
            self.lbl.setText(self.lbl.text() + "  ✔ Tudo confere.")

    def _sem_negativos(self, linhas):
        """Saldo negativo não entra no bloco H (o PVA recusa o sinal): a
        pessoa decide deixar os itens de fora ou parar para acertar o
        estoque. Devolve as linhas que seguem, ou None (parar). Só o valor
        negativo não se pergunta: o item tem saldo, e a importação recusa."""
        fora = [ln for ln in linhas if negativo_no_inventario(ln, "qtd")]
        if not fora:
            return linhas
        amostra = "\n".join("• %s: %s" % (ln["cod_item"], ln["qtd"])
                            for ln in fora[:5])
        resp = Caixa.question(
            self, "Quantidade negativa",
            "%d item(ns) estão com quantidade negativa, que o PVA recusa:"
            "\n\n%s%s\n\nImportar o inventário sem esses itens?"
            % (len(fora), amostra, "\n• …" if len(fora) > 5 else ""),
            Caixa.StandardButton.Yes | Caixa.StandardButton.No)
        if resp != Caixa.StandardButton.Yes:
            return None
        return [ln for ln in linhas if not negativo_no_inventario(ln, "qtd")]

    def _importar(self):
        linhas = self._linhas_mapeadas()
        if linhas is None:
            return
        linhas = self._sem_negativos(linhas)
        if linhas is None:
            return
        linhas = self._completar(linhas)
        dt = self.ed_dt.text().strip()
        if len(dt) != 8 or not dt.isdigit():
            Caixa.critical(self, "Data",
                                 "Informe a data do inventário (DDMMAAAA).")
            return
        n_h = sum(1 for r in self.doc.registros if r.reg in ("H005", "H010"))
        if n_h:
            resp = Caixa.question(
                self, "Inventário existente",
                "Já existem %d registro(s) H005/H010 no arquivo. Eles serão "
                "substituídos pelo inventário lido. Continuar?" % n_h,
                Caixa.StandardButton.Yes | Caixa.StandardButton.No)
            if resp != Caixa.StandardButton.Yes:
                return
        # correção do cadastro existente: mostra a prévia e deixa escolher
        # campo a campo antes de gravar qualquer coisa
        if self.chk_atualizar.isChecked():
            previa = self.doc.previa_atualizacao_0200(linhas)
            if not previa:
                informar(
                    self, "Atualizar o cadastro 0200",
                    "O cadastro dos itens já existentes está igual aos "
                    "dados lidos — nada a corrigir.")
            else:
                avisos = self.doc.avisos_previa_0200(linhas, previa)
                dlg = DialogoAtualizar0200(previa, avisos, self)
                abrir_janela(self, dlg, ao_aceitar=lambda: self._gravar(
                    linhas, dt, dlg.escolhidos()))
                return
        self._gravar(linhas, dt, set())

    def _gravar(self, linhas, dt, atualizar):
        ok, res = calcular(
            self, "Importar inventário", self.doc.importar_inventario_h010,
            linhas, dt_inv=dt,
            mot_inv=self.MOTIVOS[self.cb_motivo.currentIndex()][0],
            ind_prop_padrao=self.ed_prop.text().strip() or "0",
            atualizar_0200=atualizar)
        if not ok:
            return
        if res.get("erro"):
            Caixa.critical(self, "Importar inventário", res["erro"])
            return
        arquivo_alterado(self)
        extra = ""
        if res.get("atualizados_0200"):
            por_campo = ", ".join(
                "%s (%d)" % (c, n)
                for c, n in sorted(res["campos_0200"].items(),
                                   key=lambda x: -x[1]))
            extra += ("\n• %d cadastro(s) do 0200 corrigido(s) pelos dados lidos"
                      "\n   %s" % (res["atualizados_0200"], por_campo))
        if res["ignorados"]:
            extra += ("\n• %d código(s) repetido(s) ignorado(s)"
                      % len(res["ignorados"]))
        informar(
            self, "Importar inventário",
            "Inventário gerado:\n\n"
            "• %d registro(s) H010\n"
            "• Valor total do inventário: %s\n"
            "• %d item(ns) novo(s) cadastrado(s) no 0200\n"
            "• %d unidade(s) nova(s) no 0190%s"
            % (res["itens"], _br(res["vl_inv"]), res["novos_0200"],
               res["novos_0190"], extra))
        self.accept()
