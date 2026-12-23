# -*- coding: utf-8 -*-
"""O E-Trade (SQL Server): o perfil pronto, para a pessoa não mapear tabela
por tabela — produtos, pessoas e o estoque numa data — e a escolha da filial
pelo CNPJ do arquivo.

São consultas próprias, um SELECT cada. O adaptador as põe dentro de
`SELECT … FROM (consulta) q`: não cabem `WITH`, `ORDER BY` nem `DECLARE`. A
filial e a data entram pelos marcadores `:empresa` e `:dia_seguinte`
(`erp.preencher`). Só funções comuns ao SQL Server e ao SQLite, onde os
testes as rodam.

`Status` -1 é o registro excluído. Ele sai dos cadastros e dos preços, mas
não da unidade, do CEST e do país que um registro válido ainda aponta, nem
dos movimentos: ali quem diz se o estoque foi mexido é o par
`Efetivado_Estoque`/`Desefetivado_Estoque`.
"""

from sped_tables.dominio import erp

IDENT = "etrade"
# o que um banco precisa ter para ser o do E-Trade
TABELAS = frozenset(("Produto", "Cli_For", "Filial", "Estoque_Atual",
                     "Movimento", "Movimento_Produto"))

_VAZIO = "00000000-0000-0000-0000-000000000000"
_CUSTO1 = "1D05193A-5045-4592-AA17-E2C1EA4D9260"    # a tabela "Custo1"
_VENDA = 500                                        # a operação do ICMS

# ------------------------------------------------------------ produtos
# A alíquota é a da classe de imposto na venda. A regra da UF da filial
# ganha da genérica (a sem UF nenhuma) mesmo quando não dá alíquota: cair na
# genérica gravaria 18% num item de ST. Só os CST de final 00 e 20 têm
# alíquota de débito próprio; regras que discordam entre si e alíquota zero
# ficam em branco. O TIPO_ITEM é o `TipoMercadoria`, gravado como número (0 é o
# 00); o `Tipo` do produto é outra coisa.
_REGRA = ("FROM ClasseImpostoOperacao o "
          "WHERE o.ClasseImposto__Ide = p.ClasseImposto__Ide "
          "AND o.Operacao__Codigo = %d AND o.Status <> -1 AND " % _VENDA)
_DA_UF = ("EXISTS (SELECT 1 FROM ClasseImpostoOperacaoUf x "
          "JOIN Filial f ON f.UF = x.Uf "
          "WHERE x.ClasseImpostoOperacao__Ide = o.Ide AND x.Status <> -1 "
          "AND f.Codigo = :empresa)")
_GENERICA = ("NOT EXISTS (SELECT 1 FROM ClasseImpostoOperacaoUf x "
             "WHERE x.ClasseImpostoOperacao__Ide = o.Ide "
             "AND x.Status <> -1)")
_ALIQUOTA = ("(SELECT MIN(o.IcmsPerc) " + _REGRA + "%s "
             "AND (o.IcmsCst LIKE '%%00' OR o.IcmsCst LIKE '%%20') "
             "AND o.IcmsPerc > 0 "
             "HAVING MIN(o.IcmsPerc) = MAX(o.IcmsPerc))")
_TIPO_ITEM = "p.TipoMercadoria AS tipo_item, "
_PRODUTOS = (
    "SELECT p.Codigo AS cod_item, p.Nome AS descr_item, u.Codigo AS unid, "
    "p.NCM AS cod_ncm, c.Codigo AS cest, p.Codigo_EAN AS cod_barra, "
    "p.ExTipi AS ex_ipi, " + _TIPO_ITEM +
    "CASE WHEN EXISTS (SELECT 1 " + _REGRA + _DA_UF + ") "
    "THEN " + _ALIQUOTA % _DA_UF + " "
    "ELSE " + _ALIQUOTA % _GENERICA + " END AS aliq_icms "
    "FROM Produto p "
    "LEFT JOIN UnidadeMedida u ON u.Ide = p.Unidade_Venda__Ide "
    "LEFT JOIN Cest c ON c.Ide = p.CEST "
    "WHERE p.Status <> -1")

# as consultas que as versões anteriores gravavam (a da 1.1.0-dev.53 e a da
# dev.56 à dev.58, sem o tipo do item): são trocadas pela de cima
_COLUNAS_ANTIGAS = ("cod_item", "descr_item", "unid", "cod_ncm", "cest",
                    "cod_barra", "ex_ipi")
_PRODUTOS_ANTIGA = (
    "SELECT p.Codigo AS cod_item, p.Nome AS descr_item, u.Codigo AS unid, "
    "p.NCM AS cod_ncm, c.Codigo AS cest, p.Codigo_EAN AS cod_barra, "
    "p.ExTipi AS ex_ipi "
    "FROM Produto p "
    "LEFT JOIN UnidadeMedida u ON u.Ide = p.Unidade_Venda__Ide "
    "LEFT JOIN Cest c ON c.Ide = p.CEST")
_PRODUTOS_SEM_TIPO = _PRODUTOS.replace(_TIPO_ITEM, "")

# ------------------------------------------------------------- pessoas
# Na pessoa física `Inscricao` guarda o RG; a inscrição de produtor fica em
# `InscricaoEstadualPf`. Onze dígitos, com ou sem máscara, é CPF.
_PESSOAS = (
    "SELECT f.Codigo AS cod_part, f.Nome AS nome, f.CNPJ AS cnpj, "
    "CASE WHEN REPLACE(REPLACE(REPLACE(f.CNPJ, '.', ''), '-', ''), '/', '') "
    "LIKE '___________' THEN f.InscricaoEstadualPf "
    "ELSE f.Inscricao END AS ie, "
    "(SELECT MIN(m.Cod_Cidade) FROM Cidades m WHERE m.Cidade = f.Cidade "
    "AND m.UF = f.UF AND m.Status <> -1) AS cod_mun, "
    "f.Suframa AS suframa, f.Endereco AS endereco, f.Numero AS num, "
    "f.Complemento AS compl, f.Bairro AS bairro, "
    "b.Codigo__Pais AS cod_pais "
    "FROM Cli_For f LEFT JOIN Pais b ON b.Ide = f.Pais__Ide "
    "WHERE f.Status <> -1")

# ------------------------------------------------------------- estoque
# A posição no fim do dia D: a de hoje com os movimentos de D+1 em diante
# desfeitos. Desfazer inverte: a saída volta a somar, a entrada subtrai. O
# item de composição (I com relacionado) soma a quantidade
# (`TipoBaixaComposicao` 1) ou a quantidade vezes a do kit vendido (0). A
# composição vem agrupada: com mais de uma linha por produto, a junção
# multiplicaria o movimento. Vale a ativa; sem ela, a excluída, porque o kit
# pode ter sido desfeito depois da venda e a baixa dos itens continua lá.
_REVERTIDO = (
    "SELECT mp.Produto__Ide, mp.ProdutoGrade__Ide, SUM(CASE "
    "WHEN mp.Tipo IN ('S', 'B') THEN mp.Qtde "
    "WHEN mp.Tipo IN ('E', 'P', 'A') THEN -mp.Qtde "
    "WHEN mp.Tipo = 'I' AND COALESCE(mp.Relacionado__Ide, '{v}') = '{v}' "
    "THEN -mp.Qtde "
    "WHEN mp.Tipo = 'I' AND pc.baixa = 1 THEN mp.Qtde "
    "WHEN mp.Tipo = 'I' AND pc.baixa = 0 THEN mp.Qtde * mr.Qtde "
    "ELSE 0 END) AS qtde "
    "FROM Movimento_Produto mp "
    "JOIN Movimento m ON m.Ide = mp.Movimento__Ide "
    "LEFT JOIN Movimento_Produto mr ON mr.Ide = mp.Relacionado__Ide "
    "AND mp.Relacionado__Ide <> '{v}' "
    "LEFT JOIN (SELECT Produto__Ide, COALESCE(MIN(CASE WHEN Status <> -1 "
    "THEN TipoBaixaComposicao END), MIN(TipoBaixaComposicao)) AS baixa "
    "FROM ProdutoComposicao GROUP BY Produto__Ide) pc "
    "ON pc.Produto__Ide = mr.Produto__Ide "
    "WHERE m.Data >= :dia_seguinte AND m.Filial__Codigo = :empresa "
    "AND mp.Efetivado_Estoque = 1 AND mp.Desefetivado_Estoque = 0 "
    "GROUP BY mp.Produto__Ide, mp.ProdutoGrade__Ide").format(v=_VAZIO)
_POSICAO = (
    "SELECT ea.Produto__Ide, SUM(ea.Qtde + COALESCE(r.qtde, 0)) AS qtde "
    "FROM Estoque_Atual ea LEFT JOIN (" + _REVERTIDO + ") r "
    "ON r.Produto__Ide = ea.Produto__Ide "
    "AND r.ProdutoGrade__Ide = ea.ProdutoGrade__Ide "
    "WHERE ea.Filial = :empresa AND ea.Status <> -1 "
    "GROUP BY ea.Produto__Ide")
# O valor é o custo de hoje; item sem custo vale zero. O E-Trade não impede
# dois preços `Custo1` no mesmo produto: vale o maior, por escolha — a junção
# direta repetiria o item, e nada no banco diz qual deles é o certo.
_ESTOQUE = (
    "SELECT p.Codigo AS cod_item, e.qtde AS qtd, "
    "COALESCE(k.preco, 0) AS vl_unit, "
    "e.qtde * COALESCE(k.preco, 0) AS vl_item, "
    "u.Codigo AS unid, '0' AS ind_prop, p.Inativo AS inativo "
    "FROM (" + _POSICAO + ") e "
    "JOIN Produto p ON p.Ide = e.Produto__Ide AND p.Status <> -1 "
    "LEFT JOIN UnidadeMedida u ON u.Ide = p.Unidade_Venda__Ide "
    "LEFT JOIN (SELECT Produto__Ide, MAX(Preco) AS preco FROM ProdutoPreco "
    "WHERE TabelaPreco__Ide = '" + _CUSTO1 + "' AND Status <> -1 "
    "GROUP BY Produto__Ide) k ON k.Produto__Ide = p.Ide")


def _iguais(*chaves):
    return {k: k for k in chaves}


def perfil():
    """O perfil do E-Trade: produtos, pessoas e o estoque numa data."""
    return erp.Sistema("E-Trade", "sqlserver", {
        "produtos": {"sql": _PRODUTOS,
                     "colunas": _iguais(*_COLUNAS_ANTIGAS, "tipo_item",
                                        "aliq_icms")},
        "participantes": {"sql": _PESSOAS, "colunas": dict(
            _iguais("cod_part", "nome", "cnpj", "ie", "cod_mun", "suframa",
                    "num", "compl", "bairro", "cod_pais"), end="endereco")},
        "estoque": {"sql": _ESTOQUE, "colunas": _iguais(
            "cod_item", "qtd", "vl_unit", "vl_item", "unid", "ind_prop",
            "inativo")}}, IDENT)


def completar(sistema):
    """Põe no perfil gravado as entidades que faltam e troca a consulta de
    produtos da versão anterior pela atual. O que a pessoa mudou, ainda que
    uma coluna só, fica. True se mudou alguma coisa."""
    mudou = atualizar(sistema)
    for entidade, novo in perfil().entidades.items():
        if sistema.mapeamento(entidade).vazio:
            sistema.entidades[entidade] = novo
            mudou = True
    return mudou


def _tabela_crua(sistema, m):
    """O mapeamento lê direto uma tabela do E-Trade por uma coluna que só
    aponta para outra (`Unidade_Venda__Ide`, o `CEST` do produto): o que
    volta é o GUID, não a sigla nem o código."""
    if m.sql or m.tabela.split(".")[-1] not in TABELAS:
        return False
    return (any(c.endswith("__Ide") for c in m.colunas.values())
            or (sistema.ident == IDENT and m.colunas.get("cest") == "CEST"))


def _de_versao_anterior(m):
    """A consulta pronta de uma versão anterior, sem mudança da pessoa."""
    return m.para_dict() in [
        erp.Mapeamento(sql=sql, colunas=_iguais(*colunas)).para_dict()
        for sql, colunas in (
            (_PRODUTOS_ANTIGA, _COLUNAS_ANTIGAS),
            (_PRODUTOS_SEM_TIPO, (*_COLUNAS_ANTIGAS, "aliq_icms")))]


def atualizar(sistema):
    """Troca pela consulta pronta de hoje a de versão anterior e o mapeamento
    que lê a tabela crua do E-Trade — o que *Sugerir pelo nome* montava —, em
    qualquer perfil de SQL Server. True se mudou alguma coisa."""
    if sistema.banco != "sqlserver":
        return False
    prontas = perfil().entidades
    trocar = [e for e, m in sistema.entidades.items() if e in prontas
              and (_tabela_crua(sistema, m) or _de_versao_anterior(m))]
    for entidade in trocar:
        sistema.entidades[entidade] = prontas[entidade]
    return bool(trocar)


def precisa_de_filial(sistema):
    """O perfil usa uma das consultas prontas que leem uma filial só."""
    return any(m.sql in (_PRODUTOS, _ESTOQUE)
               for m in sistema.entidades.values())


def custo_de_hoje(sistema, dia, hoje):
    """O valor do estoque é o custo atual, e não o do `dia`: só quando a
    posição de um dia passado foi recalculada pela consulta deste perfil. Da
    consulta de outro ERP, ou da que a pessoa escreveu, não se sabe."""
    return dia < hoje and sistema.mapeamento("estoque").sql == _ESTOQUE


# ------------------------------------------------------------- filiais
def consulta_filiais():
    """A `Consulta` das filiais do banco: código, nome e CNPJ."""
    return erp.Consulta(
        {"sql": "SELECT Codigo AS codigo, Nome AS nome, CNPJ AS cnpj "
                "FROM Filial WHERE Status <> -1"},
        _iguais("codigo", "nome", "cnpj"))


def filiais_do_cnpj(filiais, cnpj):
    """As filiais (`{"codigo", "nome", "cnpj"}`) com o CNPJ, comparado sem
    a pontuação."""
    alvo = erp.cnpj_limpo(cnpj)
    return [f for f in filiais if alvo and erp.cnpj_limpo(f["cnpj"]) == alvo]


def filial_do_cnpj(filiais, cnpj):
    """A filial do CNPJ, ou None — também quando duas o dividem (loja e
    depósito): qual delas é o estoque do arquivo, só a pessoa sabe."""
    iguais = filiais_do_cnpj(filiais, cnpj)
    return iguais[0] if len(iguais) == 1 else None
