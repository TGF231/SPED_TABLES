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
from sped_tables.dominio.sped_model import _fmt_aliq, _to_num, data_aaaammdd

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

    def problema(self, r, descricao, gravidade=None, chave=""):
        """`chave`: a do *Está certo*, quando a padrão (`chave_de_aceite`)
        não serve para o caso."""
        return Problema(r.uid, r.reg, r.bloco, self.rotulo, descricao,
                        gravidade or self.gravidade, chave)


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


def _tributacao(doc, item):
    """`(CST, alíquota)` do C170: a do ICMS, ou no Contribuições a do PIS —
    seguida da COFINS quando ela é outra."""
    tributos = ("PIS", "COFINS") if doc.layout == "CONTRIB" else ("ICMS",)
    csts = [_texto(doc, item, "CST_" + t) for t in tributos]
    # `18` e `18,00` são a mesma alíquota; vazia não é zero
    aliqs = [v and _fmt_aliq(_to_num(v)) for v in
             (_texto(doc, item, "ALIQ_" + t) for t in tributos)]
    return tuple("/".join(dict.fromkeys(v)) for v in (csts, aliqs))


def _identidade_da_nota(doc, r):
    """O que identifica a nota de `r` (ele mesmo ou o pai mais alto que seja
    um documento): a chave de acesso ou, sem ela, modelo, série, número e
    participante. Vazio fora de nota; None na nota sem número, que nada
    identifica."""
    if r.reg[0] not in "ACD":
        return ""
    nota = None
    while r is not None:
        if _tem(doc, r, "NUM_DOC") or _tem(doc, r, "CHV_CFE"):
            nota = r
        r = r.pai
    if nota is None:
        return ""
    chave = next(filter(None, (_texto(doc, nota, c)
                               for c in CHAVES_ELETRONICAS)), "")
    if chave:
        return chave
    if not _texto(doc, nota, "NUM_DOC"):
        return None
    return "|".join(_texto(doc, nota, c)
                    for c in ("COD_MOD", "SER", "NUM_DOC", "COD_PART"))


def chave_de_aceite(doc, regra_id, r):
    """O que o *Está certo* guarda de um caso: a mesma regra no mesmo
    produto com a mesma tributação, na mesma nota ou, fora de nota, no mesmo
    registro pela chave do leiaute. Registro sem chave (o E110) e nota sem
    número valem pelo conteúdo inteiro: com uma chave que não muda, a
    resposta de um mês calaria os outros."""
    if r.reg == "C170":
        cst, aliq = _tributacao(doc, r)
        partes = ("item", _texto(doc, r, "COD_ITEM"), cst,
                  _texto(doc, r, "CFOP"), aliq)
        return "|".join((regra_id,) + partes)
    nota = _identidade_da_nota(doc, r)
    if nota:
        return "|".join((regra_id, "nota", nota))
    estrutura, _info = referencias.atual().estrutura(
        doc.layout, referencias.versao_do_leiaute(doc))
    nomes = ((estrutura or {}).get(r.reg) or {}).get("chave") or ""
    valores = [_texto(doc, r, n.strip()) for n in nomes.split(",")
               if n.strip()]
    if nota is None or not any(valores):
        valores = [c.strip() for c in r.campos[1:]]
    return "|".join([regra_id, "reg", r.reg] + valores)
