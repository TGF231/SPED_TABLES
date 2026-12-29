# -*- coding: utf-8 -*-
"""
regras_base.py
--------------
A base comum das regras de validação: a `Regra`, as tolerâncias do PVA (ver
o cabeçalho de `regras_guia`), a leitura de campo pelo nome e a chave com que
a pessoa marca um caso de *Conferir* como certo.

Fica à parte para as listas de regras (`regras_guia` e as que vierem) usarem
as mesmas peças sem importar uma à outra.
"""

from sped_tables.dominio import referencias
from sped_tables.dominio.revisao import Problema
from sped_tables.dominio.sped_model import (_fmt_aliq, _fmt_val, _to_num,
                                           data_aaaammdd)

# tolerâncias do PVA
TOLERANCIA_ICMS = 0.5
TOLERANCIA_PIS_COFINS = 0.99
# comparação "exata" de valores de duas casas: meio centavo absorve o
# resíduo de ponto flutuante
TOLERANCIA_CENTAVO = 0.005

# documento regular ou extemporâneo: o único em que o PVA confere CFOP e as
# combinações do analítico
SITUACOES_CONFERIDAS = ("00", "01")


class Regra:
    """Uma validação do guia. `fn(doc, regra) -> [Problema]`."""

    __slots__ = ("id", "layouts", "campo", "rotulo", "fn", "pva",
                 "gravidade", "modulo", "onde")

    def __init__(self, id, layouts, campo, rotulo, fn, pva=(),
                 gravidade="erro", modulo="Correção manual na grade",
                 onde=""):
        self.id = id
        self.layouts = layouts
        self.campo = campo
        self.rotulo = rotulo
        self.fn = fn
        self.pva = tuple(pva)
        self.gravidade = gravidade
        self.modulo = modulo
        self.onde = onde

    def verificar(self, doc):
        if doc.layout not in self.layouts:
            return []
        return self.fn(doc, self)

    def problema(self, r, descricao, gravidade=None, chave="", valores=()):
        """Regra que compara o declarado com o calculado passa os dois em
        `valores` (com o nome do campo): o *Está certo* vale só para eles
        (`chave_de_valor`). `chave` é para quando nem essa nem a padrão
        (`chave_de_aceite`) servem."""
        return Problema(r.uid, r.reg, r.bloco, self.rotulo, descricao,
                        gravidade or self.gravidade, chave, valores)


# ------------------------------------------------------------- utilitários
def _texto(doc, r, nome):
    """Valor do campo, sem espaços; "" sem registro ou sem o campo."""
    i = doc._ix(r.reg, nome) if r is not None else None
    return (r.valor(i) or "").strip() if i is not None else ""


def _num(doc, r, nome):
    return _to_num(_texto(doc, r, nome))


def _tem(doc, r, nome):
    i = doc._ix(r.reg, nome)
    return i is not None and i < len(r.campos)


def _de(doc, *regs):
    alvo = set(regs)
    return [r for r in doc.registros if r.reg in alvo]


def _filhos(r, reg):
    return [f for f in r.filhos if f.reg == reg]


def _difere(a, b, tolerancia=TOLERANCIA_CENTAVO):
    return abs(a - b) > tolerancia + 1e-9


def _abertura(doc):
    return next((r for r in doc.registros if r.reg == "0000"), None)


def _periodo(doc):
    r = _abertura(doc)
    return (data_aaaammdd(_texto(doc, r, "DT_INI")),
            data_aaaammdd(_texto(doc, r, "DT_FIN")))


def _conferido(doc, r):
    return _texto(doc, r, "COD_SIT") in SITUACOES_CONFERIDAS


def _nfe_propria(doc, c100):
    return (_texto(doc, c100, "COD_MOD") == "55"
            and _texto(doc, c100, "IND_EMIT") == "0")


# ----------------------------------------------------- chave do *Está certo*
# a chave eletrônica do documento, no nome que cada registro lhe dá
CHAVES_ELETRONICAS = ("CHV_NFE", "CHV_CTE", "CHV_DOCE", "CHV_DOC_E",
                      "CHV_NFSE", "CHV_CFE")


# os itens de nota com o produto e a tributação dele
ITENS = ("C170", "A170")


def _tributacao(doc, item):
    """`(CST, alíquota)` do item: a do ICMS, ou no Contribuições a do PIS —
    seguida da COFINS quando ela é outra."""
    tributos = ("PIS", "COFINS") if doc.layout == "CONTRIB" else ("ICMS",)
    csts = [_texto(doc, item, "CST_" + t) for t in tributos]
    # `18` e `18,00` são a mesma alíquota; vazia não é zero
    aliqs = [v and _fmt_aliq(_to_num(v)) for v in
             (_texto(doc, item, "ALIQ_" + t) for t in tributos)]
    return tuple("/".join(dict.fromkeys(v)) for v in (csts, aliqs))


def _nota_de(doc, r):
    """O documento de `r`: ele mesmo ou o pai mais alto que seja um; None
    fora de nota."""
    if r.reg[0] not in "ACD":
        return None
    nota = None
    while r is not None:
        if _tem(doc, r, "NUM_DOC") or _tem(doc, r, "CHV_CFE"):
            nota = r
        r = r.pai
    return nota


def _identidade_da_nota(doc, nota):
    """O que identifica a nota: a chave de acesso ou, sem ela, emitente,
    modelo, série, número e participante, com os pais (o estabelecimento, a
    máquina e o dia do cupom). Vazia na nota sem número, que nada
    identifica."""
    chave = next(filter(None, (_texto(doc, nota, c)
                               for c in CHAVES_ELETRONICAS)), "")
    if chave:
        return [chave]
    if not _texto(doc, nota, "NUM_DOC"):
        return []
    return _pais(doc, nota) + [_texto(doc, nota, c) for c in (
        "IND_EMIT", "COD_MOD", "SER", "SUB", "NUM_DOC", "COD_PART")]


def _identidade(doc, r):
    """O registro e o que o distingue dos irmãos: a chave do leiaute (no
    item, também o produto). O que não tem chave (o E110) vai pelo conteúdo
    inteiro: com uma chave que não muda, a resposta de um mês calaria os
    outros."""
    estrutura, _info = referencias.atual().estrutura(
        doc.layout, referencias.versao_do_leiaute(doc))
    nomes = [n.strip() for n in (((estrutura or {}).get(r.reg) or {})
                                 .get("chave") or "").split(",")]
    if r.reg in ITENS:
        nomes.append("COD_ITEM")
    valores = [_texto(doc, r, n) for n in nomes if n]
    if not any(valores) or (_tem(doc, r, "NUM_DOC")
                            and not _texto(doc, r, "NUM_DOC")):
        valores = [c.strip() for c in r.campos[1:]]
    return [r.reg] + valores


def _pais(doc, r, ate=None):
    """A identidade dos pais de `r`, de cima para baixo, desde a abertura do
    bloco (ou de `ate`, que não entra)."""
    partes, p = [], r.pai
    while p is not None and p is not ate and p.reg[1:] not in ("000", "001"):
        partes = _identidade(doc, p) + partes
        p = p.pai
    return partes


def _lugar(doc, r):
    """Onde o caso está. `(na nota?, partes)`: a nota e, no filho dela, o
    caminho até ele; fora de nota, os pais e o registro."""
    nota = _nota_de(doc, r)
    identidade = _identidade_da_nota(doc, nota) if nota is not None else []
    if not identidade:
        return False, _pais(doc, r) + _identidade(doc, r)
    if r is not nota:
        identidade = identidade + _pais(doc, r, nota) + _identidade(doc, r)
    return True, identidade


def chave_de_aceite(doc, regra_id, r):
    """O que o *Está certo* guarda numa regra de tributação ou de cadastro:
    o mesmo produto com a mesma tributação, em qualquer nota e mês; sem
    produto, a mesma nota (e o mesmo filho dela) ou o mesmo registro, com os
    pais. Regra que compara valores usa `chave_de_valor`.

    Fica gravada no cadastro da empresa: mudar o formato desfaz as respostas
    já dadas."""
    if r.reg in ITENS and _texto(doc, r, "COD_ITEM"):
        cst, aliq = _tributacao(doc, r)
        return "|".join((regra_id, "item", _texto(doc, r, "COD_ITEM"), cst,
                         _texto(doc, r, "CFOP"), aliq))
    na_nota, lugar = _lugar(doc, r)
    return "|".join([regra_id, "nota" if na_nota else "reg"] + lugar)


def chave_de_valor(doc, regra_id, r, *valores):
    """O que o *Está certo* guarda numa regra que compara o declarado com o
    calculado: só aquele número, naquele lugar — a nota e o item, ou o
    período e o registro. `valores`: o que a regra acusa, nomes de campo e
    números."""
    na_nota, lugar = _lugar(doc, r)
    if na_nota:
        lugar = ["nota"] + lugar
    else:
        abertura = _abertura(doc)
        lugar = [_texto(doc, abertura, c)
                 for c in ("DT_INI", "DT_FIN")] + lugar
    return "|".join([regra_id, "valor"] + lugar + [
        v if isinstance(v, str) else _fmt_val(v) for v in valores])
