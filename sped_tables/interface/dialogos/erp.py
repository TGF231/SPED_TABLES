# -*- coding: utf-8 -*-
"""Conexões com sistemas: os sistemas (ERPs) e as conexões.

**Sistema** é o perfil de um ERP: o tipo de banco e, para cada informação
que o SPED Tables entende (produtos, participantes, XMLs, estoque), a
tabela e a coluna onde ela está — apontadas aqui, escolhendo da lista que o
próprio banco devolve, sem escrever SQL. **Conexão** é o banco de um
cliente que usa aquele sistema, vinculada ao CNPJ da empresa: abrir o SPED
da empresa já sabe de onde buscar.

Para o E-Trade nada disso é preciso: *Conectar ao E-Trade* acha o banco e a
filial sozinho (`dialogos/conexao_etrade.py`). Os sistemas e as conexões
ficam em **Avançado**, para os outros ERPs.

Falar com o banco pode demorar (servidor na rede, 10 s de espera para
conectar): tudo passa por `comum.em_segundo_plano`, com Cancelar.
"""

import json

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QFileDialog, QFormLayout,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QPlainTextEdit, QPushButton, QRadioButton, QScrollArea, QSplitter,
    QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from sped_tables.aplicacao import erp as caso
from sped_tables.dominio import erp, etrade
from sped_tables.dominio.empresas import dados_do_arquivo
from sped_tables.infra.paralelo import Cancelado
from sped_tables.interface import tema_tokens as megui
from sped_tables.interface.comum import (abrir_janela, cartao, definir_papel,
                                         em_segundo_plano, informar,
                                         janela_de)
from sped_tables.interface.aviso_embutido import Caixa, Pergunta
from sped_tables.interface.dialogos.conexao_etrade import (conectar,
                                                           tem_etrade, vigiar)

NAO_USAR = "(não usar)"
CODIFICACOES = ["", "WIN1252", "ISO8859_1", "UTF8", "NONE", "cp850",
                "cp1252", "latin-1", "utf8mb4"]
TITULO = "Conexões com sistemas"


def no_banco(pai, titulo, texto, trabalho):
    """Roda `trabalho()` fora da thread da interface. Devolve o resultado,
    ou None se a pessoa cancelou ou o banco recusou — o erro já foi
    mostrado."""
    def rodar(_progresso, cancelar):
        valor = trabalho()
        if cancelar():          # o banco respondeu depois do Cancelar
            raise Cancelado
        return valor
    try:
        return em_segundo_plano(pai, titulo, texto, rodar)
    except Cancelado:
        return None
    except (caso.ErroDeBanco, ValueError) as exc:
        Caixa.warning(pai, titulo, str(exc))
        return None


def escolher_conexao(pai, doc, entidade, titulo, opcional=False):
    """A conexão do ERP vinculada à empresa do arquivo que oferece a
    entidade: `(cfg, conexao)`, ou None — e aí a pessoa já sabe por quê.
    Sem nenhuma, liga a empresa ao E-Trade na hora. `opcional`: quem chama
    segue sem o ERP, e a pessoa só vê algo se houver um para conectar."""
    modo = getattr(janela_de(pai), "modo", None)
    if modo is not None and not modo.tem_erp:
        informar(pai, titulo, "O %s não lê o banco de outros sistemas."
                 % modo.rotulo)
        return None
    cnpj = dados_do_arquivo(doc)[0] if doc is not None else ""
    cfg = caso.carregar()
    candidatas = [c for c in caso.conexoes_da_empresa(cfg, cnpj, entidade)
                  if not _sem_filial(cfg, c)]
    if not candidatas:
        if opcional and not cfg.da_empresa(cnpj) and not tem_etrade():
            return None
        return _pelo_etrade(pai, cfg, cnpj, entidade, titulo)
    if len(candidatas) == 1:
        return cfg, candidatas[0]
    continua = vigiar(pai)
    nomes = [c.nome for c in candidatas]
    nome, ok = Pergunta.getItem(pai, titulo, "Conexão:", nomes, 0, False)
    if not ok or nome not in nomes or not continua():
        return None
    return cfg, candidatas[nomes.index(nome)]


def _sem_filial(cfg, conexao):
    """A conexão do E-Trade gravada por versão anterior não diz a filial:
    vale como não ligada, senão leria os dados de outra empresa."""
    sistema = cfg.sistema_da(conexao)
    return not conexao.empresa and (
        conexao.sistema == etrade.IDENT
        or (sistema is not None and etrade.precisa_de_filial(sistema)))


def _pelo_etrade(pai, cfg, cnpj, entidade, titulo):
    ent = erp.ENTIDADES[entidade]
    continua = vigiar(pai)
    if etrade.perfil().oferece(entidade):
        con = conectar(pai, cfg, cnpj, titulo)
        if con is not None:
            faltam = erp.problemas(cfg.sistema_da(con), entidade)
            if not faltam:
                return cfg, con
            informar(pai, titulo, "O E-Trade está conectado, mas a "
                     "configuração dele foi alterada: %s.\n\nCorrija em "
                     "Configurações → Conexões com sistemas → Avançado."
                     % "; ".join(faltam))
            return None
        if tem_etrade() or not continua():
            return None         # cancelou, ou já viu o que deu errado
    informar(
        pai, titulo,
        "Nenhuma conexão vinculada a esta empresa (CNPJ %s) traz %s.\n\n"
        "Conecte o sistema dela em Configurações → Conexões com sistemas."
        % (cnpj or "?", ent.rotulo.lower()))
    return None


# ============================================================ prévia
class DialogoPrevia(QDialog):
    """As linhas como o programa vai recebê-las."""

    def __init__(self, entidade, linhas, parent=None):
        super().__init__(parent)
        ent = erp.ENTIDADES[entidade]
        self.setWindowTitle("Pré-visualizar — %s" % ent.rotulo)
        self.resize(900, 420)
        lay = QVBoxLayout(self)
        infos = [i for i in ent.informacoes
                 if any(i.chave in ln for ln in linhas)]
        lay.addWidget(QLabel("%d linha(s) lida(s) do banco, já nas "
                             "informações do SPED Tables:" % len(linhas)))
        tab = QTableWidget(len(linhas), len(infos))
        tab.setHorizontalHeaderLabels([i.rotulo for i in infos])
        tab.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        for r, ln in enumerate(linhas):
            for c, info in enumerate(infos):
                v = ln.get(info.chave)
                if isinstance(v, bytes):
                    v = "(%d bytes)" % len(v)
                elif isinstance(v, str) and len(v) > 120:
                    v = v[:120] + "…"
                tab.setItem(r, c, QTableWidgetItem("" if v is None else
                                                   str(v)))
        tab.resizeColumnsToContents()
        lay.addWidget(tab, 1)
        b = QPushButton("Fechar")
        b.clicked.connect(self.accept)
        lay.addWidget(b, 0, Qt.AlignmentFlag.AlignRight)


# ======================================================== uma entidade
class EditorEntidade(QWidget):
    """De onde sai uma entidade: a tabela (ou consulta própria) e a coluna
    de cada informação."""

    def __init__(self, entidade, dono):
        super().__init__()
        self.entidade = entidade
        self.ent = erp.ENTIDADES[entidade]
        self.dono = dono
        self._colunas = []
        lay = QVBoxLayout(self)
        desc = QLabel(self.ent.descricao)
        desc.setWordWrap(True)
        desc.setProperty("role", "dica")
        lay.addWidget(desc)

        origem = QHBoxLayout()
        self.rb_tabela = QRadioButton("Tabela:")
        self.rb_tabela.setChecked(True)
        self.cb_tabela = QComboBox()
        self.cb_tabela.setEditable(True)
        self.cb_tabela.setMinimumWidth(260)
        self.rb_sql = QRadioButton("Consulta própria (para juntar tabelas)")
        origem.addWidget(self.rb_tabela)
        origem.addWidget(self.cb_tabela, 1)
        origem.addWidget(self.rb_sql)
        lay.addLayout(origem)
        self.ed_sql = QPlainTextEdit()
        self.ed_sql.setPlaceholderText(
            "SELECT P.CODIGO, P.DESCRICAO, N.NCM FROM PRODUTOS P "
            "JOIN NCM N ON N.ID = P.ID_NCM")
        self.ed_sql.setMaximumHeight(80)
        self.ed_sql.setVisible(False)
        lay.addWidget(self.ed_sql)
        self.rb_sql.toggled.connect(self._origem_mudou)

        botoes = QHBoxLayout()
        b_cols = QPushButton("Ler colunas")
        b_cols.setToolTip("Lê as colunas e uma linha de exemplo da tabela")
        b_cols.clicked.connect(self.ler_colunas)
        b_sug = QPushButton("Sugerir pelo nome")
        b_sug.clicked.connect(self.sugerir)
        b_prev = QPushButton("Pré-visualizar")
        b_prev.setToolTip("Lê as primeiras linhas como o programa vai "
                          "recebê-las")
        b_prev.clicked.connect(self.previsualizar)
        for b in (b_cols, b_sug, b_prev):
            botoes.addWidget(b)
        botoes.addStretch(1)
        lay.addLayout(botoes)

        scr = QScrollArea()
        scr.setWidgetResizable(True)
        interno = QWidget()
        self.form = QFormLayout(interno)
        self.cb_empresa = QComboBox()
        self.cb_empresa.setToolTip(
            "Só para bancos que guardam várias empresas: a coluna com o "
            "código da empresa (o valor fica em cada conexão)")
        linha_emp = QHBoxLayout()
        linha_emp.addWidget(self.cb_empresa, 1)
        linha_emp.addWidget(QLabel(""), 1)
        self.form.addRow("Coluna da empresa (opcional)", linha_emp)
        self.combos, self.exemplos = {}, {}
        for info in self.ent.informacoes:
            cb = QComboBox()
            ex = QLabel("")
            ex.setProperty("role", "dica")
            linha = QHBoxLayout()
            linha.addWidget(cb, 1)
            linha.addWidget(ex, 1)
            rot = info.rotulo + (" *" if info.obrigatoria else "")
            self.form.addRow(rot, linha)
            self.combos[info.chave] = cb
            self.exemplos[info.chave] = ex
        scr.setWidget(interno)
        lay.addWidget(scr, 1)
        self._preencher_combos([])

    # ------------------------------------------------------------ estado
    def _origem_mudou(self, sql):
        self.ed_sql.setVisible(sql)
        self.cb_tabela.setEnabled(not sql)

    def _preencher_combos(self, colunas, exemplo=None):
        self._colunas = list(colunas)
        atuais = {k: self._coluna(cb) for k, cb in self.combos.items()}
        atual_emp = self._coluna(self.cb_empresa)
        for chave, cb in list(self.combos.items()) + [("", self.cb_empresa)]:
            cb.blockSignals(True)
            cb.clear()
            cb.addItem(NAO_USAR)
            cb.addItems(self._colunas)
            cb.blockSignals(False)
        for chave, col in atuais.items():
            self._escolher(self.combos[chave], col)
        self._escolher(self.cb_empresa, atual_emp)
        exemplo = exemplo or {}
        for chave, cb in self.combos.items():
            v = exemplo.get(self._coluna(cb))
            if isinstance(v, bytes):
                v = "(%d bytes)" % len(v)
            txt = "" if v is None else str(v)
            self.exemplos[chave].setText(
                ("ex.: " + txt[:40]) if txt else "")
        self._exemplo = exemplo

    @staticmethod
    def _coluna(cb):
        t = cb.currentText()
        return "" if t == NAO_USAR else t

    @staticmethod
    def _escolher(cb, coluna):
        if not coluna:
            cb.setCurrentIndex(0)
            return
        i = cb.findText(coluna)
        if i < 0:                   # coluna do perfil que a lista não tem
            cb.addItem(coluna)
            i = cb.count() - 1
        cb.setCurrentIndex(i)

    def definir_tabelas(self, tabelas):
        atual = self.cb_tabela.currentText()
        self.cb_tabela.clear()
        self.cb_tabela.addItems(tabelas)
        self.cb_tabela.setCurrentText(atual)

    def carregar(self, mapeamento):
        self.rb_sql.setChecked(bool(mapeamento.sql))
        self.rb_tabela.setChecked(not mapeamento.sql)
        self.ed_sql.setPlainText(mapeamento.sql)
        self.cb_tabela.setCurrentText(mapeamento.tabela)
        self._preencher_combos(self._colunas)
        for chave, cb in self.combos.items():
            self._escolher(cb, mapeamento.colunas.get(chave, ""))
        self._escolher(self.cb_empresa, mapeamento.coluna_empresa)

    def mapeamento(self):
        sql = self.ed_sql.toPlainText().strip() if self.rb_sql.isChecked() \
            else ""
        return erp.Mapeamento(
            "" if sql else self.cb_tabela.currentText().strip(), sql,
            {k: self._coluna(cb) for k, cb in self.combos.items()},
            self._coluna(self.cb_empresa))

    # ------------------------------------------------------------ ações
    def _origem(self):
        return self.mapeamento().origem

    def ler_colunas(self):
        par = self.dono.para_ler_estrutura()
        if par is None:
            return
        sistema, conexao = par
        res = no_banco(self, TITULO, "Lendo as colunas…",
                       lambda: caso.amostra(sistema, conexao,
                                            self._origem(), 1))
        if res is None:
            return
        cols, linhas = res
        exemplo = dict(zip(cols, linhas[0])) if linhas else {}
        self._preencher_combos(cols, exemplo)
        if not any(self._coluna(cb) for cb in self.combos.values()):
            self.sugerir()

    def sugerir(self):
        if not self._colunas:
            informar(self, TITULO,
                     "Leia as colunas da tabela primeiro.")
            return
        for chave, col in erp.sugerir(self.entidade, self._colunas).items():
            if not self._coluna(self.combos[chave]):
                self._escolher(self.combos[chave], col)
        self._preencher_combos(self._colunas, self._exemplo)

    def previsualizar(self):
        par = self.dono.para_ler_estrutura()
        if par is None:
            return
        sistema, conexao = par
        sistema = erp.Sistema(sistema.nome, sistema.banco,
                              {self.entidade: self.mapeamento()})
        faltam = erp.problemas(sistema, self.entidade)
        if faltam:
            Caixa.warning(self, TITULO, "\n".join(faltam))
            return
        linhas = no_banco(self, TITULO, "Lendo do banco…",
                          lambda: caso.previa(sistema, conexao,
                                              self.entidade))
        if linhas is not None:
            abrir_janela(self, DialogoPrevia(self.entidade, linhas, self))


# ======================================================== o diálogo
class DialogoSistemasERP(QDialog):

    def __init__(self, parent=None, doc=None):
        super().__init__(parent)
        self.setWindowTitle(TITULO)
        self.resize(1080, 700)
        self.doc = doc
        self.cfg = caso.carregar()
        self._inicial = self._serial()
        self._con_atual = self._sis_atual = None
        lay = QVBoxLayout(self)
        lay.setSpacing(megui.ESPACO["3"])
        lay.addWidget(self._montar_etrade())
        if self.cfg.senhas_perdidas:
            perdida = QLabel(
                "A senha destas conexões não pôde ser lida (configuração "
                "trazida de outra conta ou computador) — informe de novo: %s"
                % ", ".join(self.cfg.senhas_perdidas))
            perdida.setProperty("role", "aviso")
            perdida.setWordWrap(True)
            lay.addWidget(perdida)
        self.b_avancado = QPushButton()
        self.b_avancado.setCheckable(True)
        self.b_avancado.toggled.connect(self._alternar_avancado)
        linha = QHBoxLayout()
        linha.addWidget(self.b_avancado)
        linha.addStretch(1)
        lay.addLayout(linha)
        self.cx_avancado = self._montar_avancado()
        lay.addWidget(self.cx_avancado, 1)
        lay.addStretch(0)           # fechado, o que sobra fica embaixo
        rod = QHBoxLayout()
        self.lbl = QLabel("")
        rod.addWidget(self.lbl, 1)
        self.b_salvar = QPushButton("Salvar")
        self.b_salvar.clicked.connect(self.salvar)
        b_fechar = QPushButton("Fechar")
        b_fechar.clicked.connect(self.close)
        rod.addWidget(self.b_salvar)
        rod.addWidget(b_fechar)
        lay.addLayout(rod)
        self._listar()
        if not self.cfg.sistemas:
            self.abas.setCurrentIndex(1)
        # quem já usa outro sistema encontra o que configurou à vista
        aberto = any(k != etrade.IDENT for k in self.cfg.sistemas)
        self.b_avancado.setChecked(aberto)
        self._alternar_avancado(aberto)

    # -------------------------------------------------------- E-Trade
    def _montar_etrade(self):
        quadro = cartao()
        e = megui.ESPACO
        lay = QVBoxLayout(quadro)
        lay.setContentsMargins(e["4"], e["4"], e["4"], e["4"])
        lay.setSpacing(e["2"])
        nome = QLabel("E-Trade")
        nome.setProperty("role", "cartaoNome")
        lay.addWidget(nome)
        texto = QLabel(
            "O programa encontra o E-Trade e a filial do arquivo aberto "
            "sozinho. Ele só lê os dados, nunca grava nada no sistema.")
        texto.setProperty("role", "cartaoTexto")
        texto.setWordWrap(True)
        lay.addWidget(texto)
        linha = QHBoxLayout()
        linha.setSpacing(e["3"])
        self.b_etrade = QPushButton("Conectar ao E-Trade")
        self.b_etrade.setProperty("role", "primario")
        self.b_etrade.clicked.connect(self.do_etrade)
        linha.addWidget(self.b_etrade)
        self.lbl_etrade = QLabel()
        self.lbl_etrade.setWordWrap(True)
        linha.addWidget(self.lbl_etrade, 1)
        lay.addLayout(linha)
        return quadro

    def _cnpj(self):
        return dados_do_arquivo(self.doc)[0] if self.doc else ""

    def _mostrar_etrade(self, conectada=None):
        """A linha do resultado: a conexão que acabou de ser feita ou, ao
        abrir a tela, a que a empresa já tem."""
        con = conectada or next(
            (c for c in self.cfg.da_empresa(self._cnpj())
             if c.sistema == etrade.IDENT and not _sem_filial(self.cfg, c)), None)
        if con is None:
            self.lbl_etrade.setText("Ainda não conectado.")
            definir_papel(self.lbl_etrade, "dica")
            return
        self.lbl_etrade.setText("✔ %s: banco %s, filial %s" % (
            "Conectado" if conectada else "Empresa já ligada", con.base,
            con.empresa))
        definir_papel(self.lbl_etrade, "ok")

    def do_etrade(self):
        self._guardar_conexao()
        self._guardar_sistema()
        # conectar grava a configuração inteira: o que está pela metade no
        # Avançado não vai junto sem a pessoa saber
        if self._serial() != self._inicial:
            r = Caixa.question(
                self, TITULO, "Há alterações não salvas em Avançado. Salvar "
                "e conectar?",
                Caixa.StandardButton.Yes | Caixa.StandardButton.Cancel)
            if r != Caixa.StandardButton.Yes or not self.salvar():
                return
        cfg = caso.carregar()
        con = conectar(self, cfg, self._cnpj(), TITULO)
        if con is None:
            return
        self._con_atual = self._sis_atual = None
        self.cfg = cfg
        self._listar(con=cfg.conexoes.index(con),
                     sis=self._sistemas_ordenados().index(
                         cfg.sistema_da(con)))
        self.abas.setCurrentIndex(0)        # a conexão nova, à vista
        self._inicial = self._serial()
        self._mostrar_etrade(con)

    # ------------------------------------------------------- avançado
    def _montar_avancado(self):
        caixa = QWidget()
        lay = QVBoxLayout(caixa)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(megui.ESPACO["2"])
        aviso = QLabel(
            "Para os outros sistemas: a conexão do banco e, em cada "
            "sistema, a tabela e as colunas de cada informação. Prefira um "
            "usuário do banco com permissão só de leitura.")
        aviso.setProperty("role", "dica")
        aviso.setWordWrap(True)
        lay.addWidget(aviso)
        self.abas = QTabWidget()
        self.abas.addTab(self._montar_conexoes(), "Conexões")
        self.abas.addTab(self._montar_sistemas(), "Sistemas (perfis de ERP)")
        lay.addWidget(self.abas, 1)
        return caixa

    def _alternar_avancado(self, aberto):
        self.b_avancado.setText("%s Avançado (outros sistemas)"
                                % ("▾" if aberto else "▸"))
        self.cx_avancado.setVisible(aberto)
        self.b_salvar.setVisible(aberto)

    # ------------------------------------------------------- conexões
    def _montar_conexoes(self):
        w = QSplitter()
        esq = QWidget()
        le = QVBoxLayout(esq)
        self.lst_con = QListWidget()
        self.lst_con.currentRowChanged.connect(self._mostrar_conexao)
        le.addWidget(self.lst_con, 1)
        bl = QHBoxLayout()
        b_nova = QPushButton("Nova")
        b_nova.clicked.connect(self.nova_conexao)
        b_exc = QPushButton("Excluir")
        b_exc.clicked.connect(self.excluir_conexao)
        bl.addWidget(b_nova)
        bl.addWidget(b_exc)
        le.addLayout(bl)
        w.addWidget(esq)

        dir_ = QWidget()
        f = QFormLayout(dir_)
        self.c_nome = QLineEdit()
        self.c_sistema = QComboBox()
        self.c_host = QLineEdit()
        self.c_host.setPlaceholderText("servidor ou IP (vazio = este "
                                       "computador)")
        b_inst = QPushButton("Instâncias…")
        b_inst.setToolTip("As instâncias do SQL Server deste computador")
        b_inst.clicked.connect(self._escolher_instancia)
        linha_host = QHBoxLayout()
        linha_host.addWidget(self.c_host, 1)
        linha_host.addWidget(b_inst)
        self.c_porta = QLineEdit()
        self.c_porta.setPlaceholderText("padrão do banco")
        self.c_base = QLineEdit()
        b_base = QPushButton("Procurar…")
        b_base.clicked.connect(self._escolher_base)
        linha_base = QHBoxLayout()
        linha_base.addWidget(self.c_base, 1)
        linha_base.addWidget(b_base)
        self.c_usuario = QLineEdit()
        self.c_senha = QLineEdit()
        self.c_senha.setEchoMode(QLineEdit.EchoMode.Password)
        self.c_cod = QComboBox()
        self.c_cod.setEditable(True)
        self.c_cod.addItems(CODIFICACOES)
        self.c_cod.lineEdit().setPlaceholderText("padrão do banco")
        self.c_empresa = QLineEdit()
        self.c_empresa.setPlaceholderText("código da empresa no ERP, se "
                                          "o banco tiver várias")
        self.c_cnpjs = QLineEdit()
        self.c_cnpjs.setPlaceholderText("CNPJs separados por vírgula")
        b_vinc = QPushButton("Vincular ao arquivo aberto")
        b_vinc.setEnabled(self.doc is not None)
        b_vinc.clicked.connect(self._vincular)
        linha_cnpj = QHBoxLayout()
        linha_cnpj.addWidget(self.c_cnpjs, 1)
        linha_cnpj.addWidget(b_vinc)
        f.addRow("Nome", self.c_nome)
        f.addRow("Sistema", self.c_sistema)
        f.addRow("Servidor", linha_host)
        f.addRow("Porta", self.c_porta)
        f.addRow("Banco / arquivo / pasta", linha_base)
        f.addRow("Usuário", self.c_usuario)
        f.addRow("Senha", self.c_senha)
        f.addRow("Codificação", self.c_cod)
        f.addRow("Empresa no ERP", self.c_empresa)
        f.addRow("Empresas (CNPJ)", linha_cnpj)
        b_testar = QPushButton("Testar conexão")
        b_testar.clicked.connect(self.testar)
        linha_testar = QHBoxLayout()
        linha_testar.addWidget(b_testar)
        linha_testar.addStretch(1)
        f.addRow("", linha_testar)
        dica = QLabel(
            "Firebird: caminho do .fdb no servidor (ou o apelido). SQL "
            "Server: servidor\\instância e o nome do banco; sem usuário, "
            "entra com a conta do Windows. DBF: a pasta dos arquivos. A "
            "senha é guardada cifrada pelo Windows.")
        dica.setWordWrap(True)
        dica.setProperty("role", "dica")
        f.addRow("", dica)
        self.form_con = dir_
        w.addWidget(dir_)
        w.setStretchFactor(1, 3)
        return w

    def _escolher_instancia(self):
        nomes = caso.instancias()
        if not nomes:
            informar(self, TITULO, "Nenhuma instância do SQL Server "
                     "instalada neste computador. Digite o servidor da "
                     "rede (servidor\\instância).")
            return
        atual = self.c_host.text().strip()
        i = next((k for k, n in enumerate(nomes)
                  if n.lower() == atual.lower()), 0)
        nome, ok = Pergunta.getItem(self, TITULO, "Instância:", nomes, i,
                                    False)
        if ok and nome in nomes:
            self.c_host.setText(nome)

    def _escolher_base(self):
        sistema = self.cfg.sistemas.get(self.c_sistema.currentData())
        banco = sistema.banco if sistema else ""
        if banco == "sqlserver":
            self._guardar_conexao()
            c = self._con_atual
            if c is None:
                return
            nomes = no_banco(self, TITULO, "Listando os bancos…",
                             lambda: caso.bases(sistema, erp.Conexao(
                                 host=c.host, porta=c.porta,
                                 usuario=c.usuario, senha=c.senha)))
            if not nomes:
                if nomes is not None:
                    informar(self, TITULO, "A instância não tem nenhum "
                             "banco de usuário.")
                return
            i = nomes.index(c.base) if c.base in nomes else 0
            nome, ok = Pergunta.getItem(self, TITULO, "Banco:", nomes, i,
                                        False)
            if ok and nome in nomes:
                self.c_base.setText(nome)
            return
        if banco == "dbf":
            p = QFileDialog.getExistingDirectory(self, "Pasta dos DBF")
        else:
            p, _f = QFileDialog.getOpenFileName(
                self, "Arquivo do banco", "",
                "Bancos (*.fdb *.gdb *.db *.sqlite *.sqlite3);;Todos (*.*)")
        if p:
            self.c_base.setText(p)

    def _vincular(self):
        cnpj = dados_do_arquivo(self.doc)[0]
        atuais = [c.strip() for c in self.c_cnpjs.text().split(",")
                  if c.strip()]
        if cnpj and cnpj not in atuais:
            atuais.append(cnpj)
        self.c_cnpjs.setText(", ".join(atuais))

    def _mostrar_conexao(self, linha):
        self._guardar_conexao()
        self._con_atual = None
        if not 0 <= linha < len(self.cfg.conexoes):
            self.form_con.setEnabled(False)
            return
        self.form_con.setEnabled(True)
        c = self.cfg.conexoes[linha]
        self.c_nome.setText(c.nome)
        self._encher_sistemas(c.sistema)
        self.c_host.setText(c.host)
        self.c_porta.setText(c.porta)
        self.c_base.setText(c.base)
        self.c_usuario.setText(c.usuario)
        self.c_senha.setText(c.senha)
        self.c_cod.setCurrentText(c.codificacao)
        self.c_empresa.setText(c.empresa)
        self.c_cnpjs.setText(", ".join(c.cnpjs))
        self._con_atual = c

    def _encher_sistemas(self, atual):
        self.c_sistema.clear()
        for ident in sorted(self.cfg.sistemas,
                            key=lambda k: self.cfg.sistemas[k].nome.lower()):
            s = self.cfg.sistemas[ident]
            self.c_sistema.addItem("%s (%s)" % (s.nome, erp.BANCOS.get(
                s.banco, s.banco)), ident)
        i = self.c_sistema.findData(atual)
        self.c_sistema.setCurrentIndex(max(i, 0))

    def _guardar_conexao(self):
        c = self._con_atual
        if c is None:
            return
        novo = erp.Conexao(
            nome=self.c_nome.text().strip() or c.nome,
            sistema=self.c_sistema.currentData() or "",
            host=self.c_host.text(), porta=self.c_porta.text(),
            base=self.c_base.text(), usuario=self.c_usuario.text(),
            senha=self.c_senha.text(), codificacao=self.c_cod.currentText(),
            empresa=self.c_empresa.text(),
            cnpjs=self.c_cnpjs.text().split(","), ident=c.ident)
        i = self.cfg.conexoes.index(c)
        self.cfg.conexoes[i] = novo
        self._con_atual = novo
        item = self.lst_con.item(i)
        if item is not None:
            item.setText(novo.nome)

    def nova_conexao(self):
        if not self.cfg.sistemas:
            informar(
                self, TITULO, "Cadastre primeiro o sistema (o perfil do "
                "ERP), na aba ao lado.")
            self.abas.setCurrentIndex(1)
            return
        self._guardar_conexao()
        nome = self.cfg.nome_livre("Nova conexão",
                                   [c.nome for c in self.cfg.conexoes])
        cnpjs = [dados_do_arquivo(self.doc)[0]] if self.doc else []
        sistema = self._sis_atual.ident if self._sis_atual else \
            next(iter(self.cfg.sistemas))
        self.cfg.conexoes.append(erp.Conexao(
            nome, sistema, cnpjs=cnpjs,
            ident=self._ident_livre(nome, [c.ident for c in
                                           self.cfg.conexoes])))
        self._listar(con=len(self.cfg.conexoes) - 1)

    def excluir_conexao(self):
        i = self.lst_con.currentRow()
        if not 0 <= i < len(self.cfg.conexoes):
            return
        self._con_atual = None
        del self.cfg.conexoes[i]
        self._listar(con=min(i, len(self.cfg.conexoes) - 1))

    def _conexao_do_formulario(self):
        self._guardar_conexao()
        c = self._con_atual
        if c is None:
            return None
        sistema = self.cfg.sistema_da(c)
        if sistema is None:
            Caixa.warning(self, TITULO, "Escolha o sistema da "
                                "conexão.")
            return None
        return sistema, c

    def testar(self):
        par = self._conexao_do_formulario()
        if par is None:
            return
        versao = no_banco(self, TITULO, "Conectando…",
                          lambda: caso.testar(*par))
        if versao is not None:
            informar(self, TITULO,
                     "Conectou: %s" % versao)

    # ------------------------------------------------------- sistemas
    def _montar_sistemas(self):
        w = QSplitter()
        esq = QWidget()
        le = QVBoxLayout(esq)
        self.lst_sis = QListWidget()
        self.lst_sis.currentRowChanged.connect(self._mostrar_sistema)
        le.addWidget(self.lst_sis, 1)
        bl = QHBoxLayout()
        for rot, fn in (("Novo", self.novo_sistema),
                        ("Duplicar", self.duplicar_sistema),
                        ("Excluir", self.excluir_sistema)):
            b = QPushButton(rot)
            b.clicked.connect(fn)
            bl.addWidget(b)
        le.addLayout(bl)
        w.addWidget(esq)

        dir_ = QWidget()
        ld = QVBoxLayout(dir_)
        f = QFormLayout()
        self.s_nome = QLineEdit()
        self.s_banco = QComboBox()
        for k, rot in erp.BANCOS.items():
            self.s_banco.addItem(rot, k)
        self.s_con = QComboBox()
        b_tab = QPushButton("Carregar tabelas")
        b_tab.clicked.connect(self.carregar_tabelas)
        linha = QHBoxLayout()
        linha.addWidget(self.s_con, 1)
        linha.addWidget(b_tab)
        f.addRow("Nome do sistema", self.s_nome)
        f.addRow("Banco de dados", self.s_banco)
        f.addRow("Ler a estrutura pela conexão", linha)
        ld.addLayout(f)
        self.abas_ent = QTabWidget()
        self.editores = {}
        for chave, ent in erp.ENTIDADES.items():
            ed = EditorEntidade(chave, self)
            self.editores[chave] = ed
            self.abas_ent.addTab(ed, ent.rotulo)
        ld.addWidget(self.abas_ent, 1)
        self.form_sis = dir_
        w.addWidget(dir_)
        w.setStretchFactor(1, 3)
        return w

    def _sistemas_ordenados(self):
        return sorted(self.cfg.sistemas.values(), key=lambda s: s.nome.lower())

    def _mostrar_sistema(self, linha):
        self._guardar_sistema()
        self._sis_atual = None
        lista = self._sistemas_ordenados()
        if not 0 <= linha < len(lista):
            self.form_sis.setEnabled(False)
            return
        self.form_sis.setEnabled(True)
        s = lista[linha]
        self.s_nome.setText(s.nome)
        self.s_banco.setCurrentIndex(max(self.s_banco.findData(s.banco), 0))
        self.s_con.clear()
        for c in self.cfg.conexoes:
            if c.sistema == s.ident:
                self.s_con.addItem(c.nome, c.ident)
        for chave, ed in self.editores.items():
            ed.carregar(s.mapeamento(chave))
        self._sis_atual = s
        self._marcar_abas()

    def _guardar_sistema(self):
        s = self._sis_atual
        if s is None:
            return
        s.nome = self.s_nome.text().strip() or s.nome
        s.banco = self.s_banco.currentData()
        s.entidades = {k: ed.mapeamento() for k, ed in self.editores.items()
                       if not ed.mapeamento().vazio}
        self._marcar_abas()

    def _marcar_abas(self):
        s = self._sis_atual
        for i, chave in enumerate(self.editores):
            rot = erp.ENTIDADES[chave].rotulo
            if s is not None and s.oferece(chave):
                rot = "✔ " + rot
            self.abas_ent.setTabText(i, rot)

    @staticmethod
    def _ident_livre(nome, existentes):
        base = erp.Sistema(nome, "").ident
        ident, n = base, 2
        while ident in existentes:
            ident, n = "%s_%d" % (base, n), n + 1
        return ident

    def novo_sistema(self, _=False, modelo=None):
        self._guardar_sistema()
        nome = self.cfg.nome_livre(
            modelo.nome + " (cópia)" if modelo else "Novo sistema",
            [s.nome for s in self.cfg.sistemas.values()])
        ident = self._ident_livre(nome, self.cfg.sistemas)
        dados = modelo.para_dict() if modelo else {"banco": "firebird"}
        s = erp.Sistema(nome, dados.get("banco", "firebird"),
                        dados.get("entidades"), ident)
        self.cfg.sistemas[ident] = s
        self._listar(sis=self._sistemas_ordenados().index(s))

    def duplicar_sistema(self):
        if self._sis_atual is not None:
            self.novo_sistema(modelo=self._sis_atual)

    def excluir_sistema(self):
        s = self._sis_atual
        if s is None:
            return
        usando = [c.nome for c in self.cfg.conexoes if c.sistema == s.ident]
        if usando:
            Caixa.warning(self, TITULO,
                                "O sistema é usado pelas conexões: %s."
                                % ", ".join(usando))
            return
        self._sis_atual = None
        del self.cfg.sistemas[s.ident]
        self._listar(sis=0)

    def para_ler_estrutura(self):
        """`(sistema, conexão)` para descobrir tabelas e colunas: o sistema
        como está na tela e a conexão escolhida para ler a estrutura."""
        self._guardar_sistema()
        self._guardar_conexao()
        s = self._sis_atual
        ident = self.s_con.currentData()
        c = next((x for x in self.cfg.conexoes if x.ident == ident), None)
        if s is None or c is None:
            informar(
                self, TITULO, "Cadastre uma conexão deste sistema (aba "
                "Conexões) para ler a estrutura do banco.")
            return None
        return s, c

    def carregar_tabelas(self):
        par = self.para_ler_estrutura()
        if par is None:
            return
        tabelas = no_banco(self, TITULO, "Lendo as tabelas…",
                           lambda: caso.tabelas(*par))
        if tabelas is None:
            return
        for ed in self.editores.values():
            ed.definir_tabelas(tabelas)
        self.lbl.setText("%d tabela(s) no banco." % len(tabelas))

    # ---------------------------------------------------------- geral
    def _listar(self, con=0, sis=0):
        self._guardar_conexao()
        self._guardar_sistema()
        self._con_atual = self._sis_atual = None
        self.lst_con.blockSignals(True)
        self.lst_con.clear()
        self.lst_con.addItems([c.nome for c in self.cfg.conexoes])
        self.lst_con.blockSignals(False)
        self.lst_sis.blockSignals(True)
        self.lst_sis.clear()
        self.lst_sis.addItems([s.nome for s in self._sistemas_ordenados()])
        self.lst_sis.blockSignals(False)
        self.lst_con.setCurrentRow(con if self.cfg.conexoes else -1)
        self._mostrar_conexao(self.lst_con.currentRow())
        self.lst_sis.setCurrentRow(sis if self.cfg.sistemas else -1)
        self._mostrar_sistema(self.lst_sis.currentRow())
        self._mostrar_etrade()

    def _serial(self):
        return json.dumps({
            "s": {k: v.para_dict() for k, v in self.cfg.sistemas.items()},
            "c": [vars(c) for c in self.cfg.conexoes]}, sort_keys=True,
            default=str)

    def salvar(self):
        self._guardar_conexao()
        self._guardar_sistema()
        try:
            caso.salvar(self.cfg)
        except Exception as exc:                            # noqa: BLE001
            Caixa.critical(self, TITULO, "Não foi possível salvar:\n%s"
                                 % exc)
            return False
        self._inicial = self._serial()
        self.lbl.setText("Salvo.")
        return True

    def closeEvent(self, ev):
        self._guardar_conexao()
        self._guardar_sistema()
        if self._serial() != self._inicial:
            r = Caixa.question(
                self, TITULO, "Salvar as alterações?",
                Caixa.StandardButton.Yes | Caixa.StandardButton.No
                | Caixa.StandardButton.Cancel)
            if r == Caixa.StandardButton.Cancel:
                ev.ignore()
                return
            if r == Caixa.StandardButton.Yes and not self.salvar():
                ev.ignore()
                return
        super().closeEvent(ev)
