# -*- coding: utf-8 -*-
"""Conectar ao E-Trade sem a pessoa saber nada de banco de dados.

`conectar` acha o servidor, o banco e a filial, e grava a conexão. Só
pergunta o que ficou em dúvida: qual banco, qual filial — nunca escolhe
sozinho uma filial de outro CNPJ — e, quando o E-Trade não está neste
computador, os três dados do acesso (`FormularioETrade`).
"""

from PyQt6 import sip
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QVBoxLayout,
)

from sped_tables.aplicacao import conexao_etrade as caso
from sped_tables.aplicacao import erp as caso_erp
from sped_tables.dominio import etrade
from sped_tables.dominio.empresas import formatar_cnpj
from sped_tables.interface import tema_tokens as megui
from sped_tables.interface.aviso_embutido import Caixa, Pergunta, executar
from sped_tables.interface.comum import (campo, informar, janela_de,
                                         marcar_erro)


def vigiar(pai):
    """`continua()`: diz se `pai` ainda existe, na mesma janela e com o
    mesmo arquivo aberto de agora — para conferir depois de cada espera."""
    janela = janela_de(pai)
    doc = getattr(janela, "doc", None)

    def continua():
        return (pai is None or not sip.isdeleted(pai)) \
            and janela_de(pai) is janela \
            and getattr(janela, "doc", None) is doc
    return continua


def tem_etrade():
    """O E-Trade deste computador diz como se entra no banco dele."""
    try:
        caso.dados_etrade()
    except caso.ErroDeBanco:
        return False
    return True


# ======================================================== o formulário
class FormularioETrade(QDialog):
    """Servidor, usuário e senha, para o E-Trade que está noutro
    computador. `inicial` repõe o que já foi digitado (a senha, nunca) e
    `erro` diz por que a tentativa anterior não deu."""

    def __init__(self, inicial=None, erro="", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Conectar ao E-Trade")
        inicial = inicial or {}
        e = megui.ESPACO
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(e["3"])
        texto = QLabel(
            "Confira os dados e tente de novo." if erro else
            "O programa não achou o acesso do E-Trade neste computador. "
            "Informe os três dados abaixo; quem instalou o E-Trade sabe "
            "quais são.")
        texto.setWordWrap(True)
        lay.addWidget(texto)

        self.cb_servidor = QComboBox()
        self.cb_servidor.setEditable(True)
        self.cb_servidor.addItems(caso_erp.instancias())
        self.cb_servidor.setCurrentText(inicial.get("servidor", ""))
        self.cb_servidor.lineEdit().setPlaceholderText(
            "ex.: COMPUTADOR\\SQL2019")
        self.ed_usuario = QLineEdit(inicial.get("usuario", ""))
        self.ed_senha = QLineEdit()
        self.ed_senha.setEchoMode(QLineEdit.EchoMode.Password)
        for rotulo, widget in (("Servidor", self.cb_servidor),
                               ("Usuário", self.ed_usuario),
                               ("Senha", self.ed_senha)):
            lay.addWidget(campo(rotulo, widget))
        self.lbl_erro = QLabel()
        self.lbl_erro.setWordWrap(True)
        self.lbl_erro.setVisible(False)
        lay.addWidget(self.lbl_erro)
        dica = QLabel("O programa só lê os dados do E-Trade, nunca grava "
                      "neles. Não usa o E-Trade? Cancele.")
        dica.setWordWrap(True)
        dica.setProperty("role", "dica")
        lay.addWidget(dica)

        botoes = QHBoxLayout()
        botoes.setSpacing(e["2"])
        botoes.addStretch(1)
        self.b_cancelar = QPushButton("Cancelar")
        self.b_cancelar.clicked.connect(self.reject)
        self.b_conectar = QPushButton("Conectar")
        self.b_conectar.setProperty("role", "primario")
        self.b_conectar.setDefault(True)
        self.b_conectar.clicked.connect(self._conectar)
        botoes.addWidget(self.b_cancelar)
        botoes.addWidget(self.b_conectar)
        lay.addLayout(botoes)

        if erro:
            marcar_erro(self.ed_senha if "a senha" in erro
                        else self.cb_servidor, erro, self.lbl_erro)
        # o véu dá o foco ao diálogo; ele o passa ao campo que falta
        self.setFocusProxy(self.ed_senha if inicial.get("servidor")
                           else self.cb_servidor)

    def dados(self):
        return {"servidor": self.cb_servidor.currentText().strip(),
                "usuario": self.ed_usuario.text().strip(),
                "senha": self.ed_senha.text()}

    def _conectar(self):
        if not self.dados()["servidor"]:
            marcar_erro(self.ed_senha)
            marcar_erro(self.cb_servidor, "Informe o servidor.",
                        self.lbl_erro)
            self.cb_servidor.setFocus()
            return
        self.accept()


def _pedir_dados(pai, inicial, erro):
    dlg = FormularioETrade(inicial, erro)
    if executar(dlg, pai) != QDialog.DialogCode.Accepted:
        return None
    return dlg.dados()


def _explicado(texto, servidor):
    """A recusa do banco em palavras de quem não conhece banco de dados."""
    if "18456" in texto or "28000" in texto:
        return "O servidor %s não aceitou o usuário ou a senha." % servidor
    if any(c in texto for c in ("08001", "HYT00", "HYT01")):
        return ("O servidor %s não respondeu. Confira o nome e se o "
                "computador dele está ligado." % servidor)
    return texto


# ========================================================== a conexão
def _acessos(cfg, cnpj):
    """Os acessos que o programa já conhece, na ordem de tentar: o gravado
    para a empresa num servidor que não é o do E-Trade deste computador, e
    o deste computador, onde a senha está sempre em dia."""
    try:
        daqui = caso.dados_etrade()
    except caso.ErroDeBanco:
        daqui = None
    acessos = [{"servidor": c.host, "usuario": c.usuario, "senha": c.senha}
               for c in cfg.da_empresa(cnpj)
               if c.sistema == etrade.IDENT and c.host and not c.porta
               and (daqui is None
                    or c.host.lower() != daqui["servidor"].lower())]
    return acessos + ([daqui] if daqui else [])


def _nomes_das_filiais(achado):
    filiais = [achado.filial] if achado.filial else achado.filiais
    nomes = ", ".join(str(f["nome"] or "").strip() for f in filiais[:2])
    return "%s — %s%s" % (achado.base, nomes,
                          "…" if len(filiais) > 2 else "")


def _nome_da_filial(f):
    return "%s — %s (%s)" % (f["codigo"], str(f["nome"] or "").strip(),
                             formatar_cnpj(str(f["cnpj"] or "").strip())
                             or "sem CNPJ")


def _nao_lidos(achado):
    return "Bancos que não deu para ler: %s." % ", ".join(achado.recusadas)


def _escolher_item(pai, titulo, rotulo, itens, nome):
    nomes = [nome(i) for i in itens]
    escolhido, ok = Pergunta.getItem(pai, titulo, rotulo, nomes, 0, False)
    return itens[nomes.index(escolhido)] if ok and escolhido in nomes \
        else None


def _escolher_filial(pai, titulo, achado, cnpj):
    iguais = etrade.filiais_do_cnpj(achado.filiais, cnpj)
    if iguais:
        rotulo = ("O E-Trade tem mais de uma filial com o CNPJ do arquivo\n"
                  "(%s). Qual delas usar?" % formatar_cnpj(cnpj))
    elif cnpj:
        rotulo = ("Nenhuma filial do E-Trade tem o CNPJ do arquivo aberto\n"
                  "(%s). Todas são de outro CNPJ: se continuar,\n"
                  "os dados virão da filial escolhida." % formatar_cnpj(cnpj))
    else:
        rotulo = "Não há CNPJ para comparar. Qual filial usar?"
    if achado.recusadas and not iguais:
        rotulo += "\n\n" + _nao_lidos(achado)
    return _escolher_item(pai, titulo, rotulo, iguais or achado.filiais,
                          _nome_da_filial)


def conectar(pai, cfg, cnpj, titulo):
    """Liga a empresa do `cnpj` ao E-Trade e devolve a conexão, já gravada
    no `cfg` e no disco. None se a pessoa cancelou, se não deu (ela já viu
    por quê) ou se o arquivo aberto mudou durante a espera."""
    from sped_tables.interface.dialogos.erp import no_banco
    continua = vigiar(pai)
    acessos, digitado, erro = _acessos(cfg, cnpj), {}, ""
    while True:
        dados = acessos.pop(0) if acessos else \
            _pedir_dados(pai, digitado, erro)
        if dados is None or not continua():
            return None

        def procurar(dados=dados):
            try:
                return caso.procurar(dados, cnpj)
            except caso.ErroDeBanco as exc:
                return exc          # volta para o formulário, sem caixa
        achados = no_banco(pai, titulo, "Conectando ao E-Trade…", procurar)
        if achados is None or not continua():
            return None
        if not isinstance(achados, caso.ErroDeBanco):
            break
        digitado, erro = dados, _explicado(str(achados), dados["servidor"])

    achado = achados[0]
    if len(achados) > 1:
        achado = _escolher_item(
            pai, titulo, "Há mais de um banco do E-Trade em %s.\n"
            "Qual é o desta empresa?" % dados["servidor"], achados,
            _nomes_das_filiais)
        if achado is None or not continua():
            return None
    filial = achado.filial or _escolher_filial(pai, titulo, achado, cnpj)
    if filial is None or not continua():
        return None
    con = caso.ligar(cfg, dados, achado, filial, cnpj)
    try:
        caso_erp.salvar(cfg)
    except Exception as exc:                                # noqa: BLE001
        Caixa.critical(pai, titulo,
                       "Não foi possível guardar a conexão:\n%s" % exc)
        return None
    if achado.recusadas:
        informar(pai, titulo, "Conectado ao banco %s. %s"
                 % (achado.base, _nao_lidos(achado)))
    return con
