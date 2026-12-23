# -*- coding: utf-8 -*-
"""Casos de uso da integração com o ERP: testar a conexão, descobrir
tabelas e colunas para o mapeamento, e trazer cada entidade já nas chaves
do SPED Tables — produtos e estoque como a planilha entrega, participantes
para o 0150 e os XMLs como o `Lote` da leitura de pasta.

O perfil (`erp.Sistema`) diz de onde vem cada informação; o adaptador
(`infra/bancos.py`) fala com o banco; aqui só se junta uma coisa à outra.
"""

import datetime

from sped_tables.dominio import erp
from sped_tables.dominio import xml_fiscal as xf
from sped_tables.dominio.empresas import dados_do_arquivo
from sped_tables.infra import bancos, config, etrade, paralelo, sistemas_erp
from sped_tables.infra.bancos import ErroDeBanco

__all__ = ["ErroDeBanco"]


def carregar():
    return sistemas_erp.carregar()


def salvar(cfg):
    return sistemas_erp.salvar(cfg)


def _par(cfg, conexao):
    sistema = cfg.sistema_da(conexao)
    if sistema is None:
        raise ErroDeBanco("A conexão \"%s\" aponta para um sistema que não "
                          "existe mais." % conexao.nome)
    return sistema, bancos.adaptador(sistema, conexao)


# ------------------------------------------------- para montar o perfil
def testar(sistema, conexao):
    """Texto com a versão do servidor; `ErroDeBanco` se não conectar."""
    return bancos.adaptador(sistema, conexao).testar()


def tabelas(sistema, conexao):
    return bancos.adaptador(sistema, conexao).tabelas()


def colunas(sistema, conexao, origem):
    return bancos.adaptador(sistema, conexao).colunas(origem)


def amostra(sistema, conexao, origem, n=bancos.AMOSTRA):
    return bancos.adaptador(sistema, conexao).amostra(origem, n)


def previa(sistema, conexao, entidade, n=bancos.AMOSTRA):
    """As primeiras `n` linhas da entidade como o programa vai recebê-las
    — é o "funciona?" do mapeamento."""
    ad = bancos.adaptador(sistema, conexao)
    q = erp.consulta(sistema, entidade, conexao.empresa)
    saida = []
    linhas = ad.ler(q)
    try:
        for reg in linhas:
            saida.append(reg)
            if len(saida) >= n:
                break
    finally:
        linhas.close()          # devolve a conexão já, sem esperar o coletor
    return erp.linhas(entidade, saida)


def instancias():
    """As instâncias do SQL Server deste computador."""
    return bancos.instancias_sqlserver()


def bases(sistema, conexao):
    """Os bancos da instância da conexão (só SQL Server)."""
    ad = bancos.adaptador(sistema, conexao)
    if not hasattr(ad, "bases"):
        raise ErroDeBanco("Listar os bancos só vale para o SQL Server.")
    return ad.bases()


# ------------------------------------------------------- E-Trade
def dados_etrade(caminho=None):
    """O servidor, o usuário e a senha do `ArqID.txt` do E-Trade, ou
    `ErroDeBanco` dizendo por que não deu."""
    try:
        d = etrade.ler_arqid(caminho)
    except etrade.ArqIDInvalido as exc:
        raise ErroDeBanco(str(exc)) from exc
    if d is None:
        raise ErroDeBanco(
            "O E-Trade não está instalado neste computador: não há %s."
            % (caminho or config.arqid_etrade()))
    return d


def conexao_etrade(cfg, dados, base="", cnpj=""):
    """A conexão do E-Trade com os dados do ArqID, já com o perfil pronto
    no `cfg`: a que já existe para o mesmo servidor é atualizada (senha
    trocada no E-Trade chega aqui), senão nasce uma. O CNPJ, quando dado,
    é vinculado. Não grava: quem chama decide (`salvar`)."""
    if erp.ETRADE not in cfg.sistemas:
        cfg.sistemas[erp.ETRADE] = erp.perfil_etrade()
    servidor = dados["servidor"]
    con = next((c for c in cfg.conexoes if c.sistema == erp.ETRADE
                and c.host.lower() == servidor.lower()), None)
    if con is None:
        nome = cfg.nome_livre("E-Trade (%s)" % servidor,
                              [c.nome for c in cfg.conexoes])
        con = erp.Conexao(nome=nome, sistema=erp.ETRADE, host=servidor)
        cfg.conexoes.append(con)
    con.usuario, con.senha = dados["usuario"], dados["senha"]
    if base:
        con.base = base
    if cnpj and not con.atende(cnpj):
        con.cnpjs = sorted(set(con.cnpjs) | {cnpj})
    return con


def base_provavel(nomes):
    """Entre os bancos da instância, o do E-Trade: o único, ou o que se
    chama "ETrade"; None quando a pessoa tem de escolher."""
    if len(nomes) == 1:
        return nomes[0]
    iguais = [n for n in nomes if n.replace("-", "").lower() == "etrade"]
    return iguais[0] if len(iguais) == 1 else None


# --------------------------------------------------- as entidades
def ler(cfg, conexao, entidade, data_ini=None, data_fim=None, cancelar=None):
    """Linhas da entidade nas chaves canônicas."""
    sistema, ad = _par(cfg, conexao)
    q = erp.consulta(sistema, entidade, conexao.empresa, data_ini, data_fim)
    return erp.linhas(entidade, ad.ler(q, cancelar))


def produtos(cfg, conexao, cancelar=None):
    return ler(cfg, conexao, "produtos", cancelar=cancelar)


def participantes(cfg, conexao, cancelar=None):
    return ler(cfg, conexao, "participantes", cancelar=cancelar)


def estoque(cfg, conexao, dt_inv, cancelar=None):
    """O estoque de cada item na data do inventário (DDMMAAAA), completado
    com o cadastro de produtos quando o sistema o tiver mapeado — é dali que
    saem descrição e NCM dos itens que o 0200 ainda não tem."""
    sistema, _ad = _par(cfg, conexao)
    fim = _data(dt_inv)
    linhas = erp.estoque_na_data(
        ler(cfg, conexao, "estoque", data_fim=fim, cancelar=cancelar), dt_inv)
    if sistema.oferece("produtos"):
        linhas = erp.com_cadastro(linhas, produtos(cfg, conexao, cancelar))
    return linhas


def completar_inventario(cfg, conexao, linhas, codigos_0200,
                         cancelar=None):
    """As linhas de uma planilha de inventário completadas com o cadastro
    de produtos do ERP — descrição, unidade, NCM… — **só nos itens que o
    0200 do arquivo ainda não tem** (os outros já têm cadastro, e a unidade
    sai dele). O que a planilha trouxe prevalece."""
    pos = [i for i, ln in enumerate(linhas)
           if str(ln.get("cod_item") or "").strip() not in codigos_0200]
    saida = list(linhas)
    if not pos:
        return saida
    completas = erp.com_cadastro([linhas[i] for i in pos],
                                 produtos(cfg, conexao, cancelar))
    for i, ln in zip(pos, completas):
        saida[i] = ln
    return saida


def xmls(cfg, conexao, dt_ini, dt_fin, progresso=None, cancelar=None):
    """O `xml_fiscal.Lote` dos XMLs guardados no banco entre `dt_ini` e
    `dt_fin` (DDMMAAAA) — o mesmo que a leitura de uma pasta devolve, lido
    em paralelo. O conteúdo pode vir como texto, bytes, gzip, zlib ou
    base64."""
    return xf.montar_lote(lidos_do_erp(cfg, conexao, dt_ini, dt_fin,
                                       progresso, cancelar))


def lidos_do_erp(cfg, conexao, dt_ini, dt_fin, progresso=None,
                 cancelar=None, cnpj=None, contagem=None):
    """`[(nome, documento, erro)]` dos XMLs do banco no período — o que
    `xml_fiscal.montar_lote` recebe. Com `cnpj`, o XML de outra empresa
    nem é lido: sai da lista e conta em `contagem["fora"]`."""
    linhas = ler(cfg, conexao, "xmls", _data(dt_ini), _data(dt_fin),
                 cancelar)
    nomes = [_nome(ln, n) for n, ln in enumerate(linhas, 1)]
    if cnpj is None:
        itens = [(nome, ln.get("xml")) for nome, ln in zip(nomes, linhas)]
        lidos = paralelo.em_lotes(erp.ler_xmls, itens, progresso=progresso,
                                  cancelar=cancelar)
        return [(nome, doc, erro)
                for nome, (doc, erro) in zip(nomes, lidos)]
    itens = [(nome, ln.get("xml"), cnpj) for nome, ln in zip(nomes, linhas)]
    lidos = paralelo.em_lotes(erp.ler_xmls_da_empresa, itens,
                              progresso=progresso, cancelar=cancelar)
    saida = []
    for nome, (doc, erro, _tipo, _cnpjs, fora) in zip(nomes, lidos):
        if fora:
            if contagem is not None:
                contagem["fora"] = contagem.get("fora", 0) + 1
            continue
        saida.append((nome, doc, erro))
    return saida


def _nome(ln, n):
    chave = str(ln.get("chave") or "").strip()
    return "%s.xml" % chave if chave else "registro %d do banco" % n


def _data(ddmmaaaa):
    s = str(ddmmaaaa or "")
    if len(s) != 8 or not s.isdigit():
        return None
    return datetime.date(int(s[4:]), int(s[2:4]), int(s[:2]))


def cnpj(doc):
    """CNPJ do 0000 do arquivo aberto."""
    return dados_do_arquivo(doc)[0]


def periodo(doc):
    """`(DT_INI, DT_FIN)` do 0000, DDMMAAAA."""
    i = doc._ix("0000", "DT_INI")
    r0 = next((r for r in doc.registros if r.reg == "0000"), None)
    ini = (r0.valor(i) or "").strip() if r0 is not None and i is not None \
        else ""
    return ini, doc.data_final()


def conexoes_da_empresa(cfg, cnpj, entidade):
    """As conexões vinculadas ao CNPJ cujo sistema oferece a entidade."""
    return [c for c in cfg.da_empresa(cnpj)
            if cfg.sistema_da(c) is not None
            and cfg.sistema_da(c).oferece(entidade)]
