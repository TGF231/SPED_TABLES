# -*- coding: utf-8 -*-
"""Ligar a empresa do arquivo ao E-Trade sem perguntar o que o programa pode
descobrir: o servidor sai do ArqID, o banco é o da instância que tem as
tabelas do E-Trade, e a filial, a de mesmo CNPJ. O que ficar em dúvida volta
para a pessoa escolher; nada aqui decide por uma filial de outro CNPJ."""

from sped_tables.dominio import erp
from sped_tables.dominio import etrade
from sped_tables.infra import bancos, config
from sped_tables.infra import etrade as arqid
from sped_tables.infra.bancos import ErroDeBanco

__all__ = ["Achado", "ErroDeBanco", "dados_etrade", "ligar", "procurar"]


class Achado:
    """Um banco do E-Trade: as `filiais` dele (`{"codigo", "nome",
    "cnpj"}`) e a `filial` do CNPJ procurado — None se nenhuma o tem, ou se
    mais de uma o tem. `recusadas` são os outros bancos do servidor que não
    deixaram ler: o da empresa pode ser um deles, e a tela avisa."""

    def __init__(self, base, filiais, filial, recusadas=()):
        self.base, self.filiais, self.filial = base, filiais, filial
        self.recusadas = list(recusadas)


def dados_etrade(caminho=None):
    """O servidor, o usuário e a senha do `ArqID.txt` do E-Trade, ou
    `ErroDeBanco` dizendo por que não deu."""
    try:
        d = arqid.ler_arqid(caminho)
    except arqid.ArqIDInvalido as exc:
        raise ErroDeBanco(str(exc)) from exc
    if d is None:
        raise ErroDeBanco(
            "O E-Trade não está instalado neste computador: não há %s."
            % (caminho or config.arqid_etrade()))
    return d


def procurar(dados, cnpj):
    """`[Achado]` dos bancos do E-Trade no servidor de `dados`; se algum tem
    filial com o CNPJ, só esses. Banco que recusa a consulta (sem permissão,
    fora do ar) é pulado. `ErroDeBanco` se o servidor não responde ou não
    sobra banco nenhum."""
    sistema = etrade.perfil()

    def adaptador(base=""):
        return bancos.adaptador(sistema, erp.Conexao(
            host=dados["servidor"], usuario=dados["usuario"],
            senha=dados["senha"], base=base))

    achados, recusadas, sem_filial = [], [], []
    for base in adaptador().bases():
        ad = adaptador(base)
        try:
            if not etrade.TABELAS <= set(ad.tabelas()):
                continue
            filiais = list(ad.ler(etrade.consulta_filiais()))
        except ErroDeBanco:
            recusadas.append(base)
            continue
        if not filiais:
            sem_filial.append(base)
            continue
        achados.append(Achado(base, filiais,
                              etrade.filial_do_cnpj(filiais, cnpj)))
    if not achados:
        texto = ("Nenhum banco do E-Trade encontrado em %s."
                 % dados["servidor"])
        if recusadas:
            texto += (" Não foi possível ler: %s. Confira a permissão do "
                      "usuário." % ", ".join(recusadas))
        if sem_filial:
            texto += (" Com as tabelas do E-Trade e nenhuma filial "
                      "cadastrada: %s." % ", ".join(sem_filial))
        raise ErroDeBanco(texto)
    for a in achados:
        a.recusadas = list(recusadas)
    return [a for a in achados
            if etrade.filiais_do_cnpj(a.filiais, cnpj)] or achados


def ligar(cfg, dados, achado, filial, cnpj):
    """A conexão da `filial` no banco do `achado`, com o CNPJ vinculado e o
    perfil completo no `cfg`: a que já existe é atualizada (senha trocada no
    E-Trade chega aqui), senão nasce uma. Cada filial tem a sua, porque o
    código dela é da conexão; e cada empresa fica numa só do E-Trade, senão
    o programa perguntaria qual usar a cada leitura. Não grava: quem chama
    decide."""
    cnpj = erp.cnpj_limpo(cnpj)
    etrade.completar(cfg.sistemas.setdefault(etrade.IDENT, etrade.perfil()))
    codigo = str(filial["codigo"])
    do_banco = [c for c in cfg.conexoes if c.sistema == etrade.IDENT
                and c.host.lower() == dados["servidor"].lower()
                and c.base.lower() == achado.base.lower()]
    con = next((c for c in do_banco if c.empresa == codigo), None)
    if con is None:
        # a da versão anterior não tem filial. Se também é de outra empresa,
        # não ganha esta: a outra passaria a ler o estoque errado
        con = next((c for c in do_banco if not c.empresa
                    and all(x == cnpj for x in c.cnpjs)), None)
    if con is None:
        con = erp.Conexao(
            nome=cfg.nome_livre("E-Trade (%s, filial %s)"
                                % (achado.base, codigo),
                                [c.nome for c in cfg.conexoes]),
            sistema=etrade.IDENT, host=dados["servidor"], base=achado.base)
        cfg.conexoes.append(con)
    con.empresa = codigo
    con.usuario, con.senha = dados["usuario"], dados["senha"]
    if cnpj:
        for outra in cfg.conexoes:
            if outra.sistema == etrade.IDENT:
                outra.cnpjs = [c for c in outra.cnpjs if c != cnpj]
        con.cnpjs = sorted({*con.cnpjs, cnpj})
    return con
