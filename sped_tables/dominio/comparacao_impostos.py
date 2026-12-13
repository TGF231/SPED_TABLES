# -*- coding: utf-8 -*-
"""SPED ICMS/IPI × SPED PIS/COFINS do mesmo estabelecimento e mês.

Os dois arquivos descrevem as mesmas notas, itens e cadastros — os
**fatos em comum** (`fatos`). Impostos ficam de fora: ICMS de um lado,
PIS/COFINS do outro.

O ICMS/IPI é por estabelecimento (CNPJ do 0000); o Contribuições é da
matriz, com um **C010** por estabelecimento e os cadastros (0150/0200)
dentro do **0140** de cada um. Por isso os fatos são sempre tirados para
um CNPJ de estabelecimento.

Sem Qt e sem disco.
"""

from collections import Counter
from dataclasses import dataclass, field

from sped_tables.dominio.sped_model import _to_num

SECOES = ("notas", "itens", "0200", "0150")
CAMPOS = {
    "notas": ("COD_SIT", "DT_DOC", "DT_E_S", "VL_DOC", "VL_MERC", "VL_DESC"),
    "itens": ("COD_ITEM", "QTD", "UNID", "VL_ITEM", "VL_DESC", "CFOP"),
    "0200": ("DESCR_ITEM", "COD_NCM", "TIPO_ITEM", "UNID_INV"),
    "0150": ("NOME", "IE", "COD_MUN"),
}
# a NFC-e escriturada assim no Contribuições não tem valor por documento
_NFCE_CONSOLIDADA = ("C180", "C181", "C185", "C490", "F500", "F550")


@dataclass
class Fatos:
    layout: str
    cnpj: str
    valores: dict = field(default_factory=dict)    # (secao, chave, campo)
    notas: dict = field(default_factory=dict)      # chave → dados da nota
    registros: dict = field(default_factory=dict)  # (secao, chave) → reg.
    nfce: dict | None = field(default_factory=dict)  # chave → VL_OPR
    ambiguas: set = field(default_factory=set)


def _digitos(v):
    return "".join(c for c in (v or "") if c.isdigit())


def _v(doc, r, campo):
    i = doc._ix(r.reg, campo)
    return (r.valor(i) or "").strip() if i is not None else ""


def estabelecimentos(doc):
    """CNPJ de cada estabelecimento do arquivo: o do 0000 no ICMS/IPI, o de
    cada C010 no Contribuições (na ordem do arquivo)."""
    if doc.layout == "CONTRIB":
        return [_digitos(_v(doc, r, "CNPJ")) for r in doc.registros
                if r.reg == "C010"]
    r0 = next((r for r in doc.registros if r.reg == "0000"), None)
    return [_digitos(_v(doc, r0, "CNPJ"))] if r0 is not None else []


def _escopo(doc, cnpj):
    """`(c100s, cadastros)` do estabelecimento."""
    if doc.layout != "CONTRIB":
        return ([r for r in doc.registros if r.reg == "C100"],
                [r for r in doc.registros if r.reg in ("0150", "0200")])
    c100s = []
    for c010 in doc.registros:
        if c010.reg == "C010" and _digitos(_v(doc, c010, "CNPJ")) == cnpj:
            c100s += [f for f in c010.filhos if f.reg == "C100"]
    r0140 = [r for r in doc.registros if r.reg == "0140"]
    if r0140:
        cadastros = [f for r in r0140
                     if _digitos(_v(doc, r, "CNPJ")) == cnpj
                     for f in r.filhos if f.reg in ("0150", "0200")]
    else:
        cadastros = [r for r in doc.registros if r.reg in ("0150", "0200")]
    return c100s, cadastros


def _num_item(v):
    v = (v or "").strip()
    return str(int(v)) if v.isdigit() else v


def _unicos(pares):
    """`(dict chave → registro, chaves repetidas)`."""
    conta = Counter(k for k, _r in pares)
    repetidas = {k for k, n in conta.items() if n > 1}
    return {k: r for k, r in pares if k not in repetidas}, repetidas


def fatos(doc, cnpj):
    """Os fatos em comum do estabelecimento `cnpj` (ver `Fatos`)."""
    f = Fatos(doc.layout, cnpj)
    c100s, cadastros = _escopo(doc, cnpj)

    def guardar(secao, chave, r):
        f.registros[(secao, chave)] = r
        for campo in CAMPOS[secao]:
            if doc._ix(r.reg, campo) is not None:
                f.valores[(secao, chave, campo)] = _v(doc, r, campo)

    participantes = {}
    p150 = []
    p200 = []
    for r in cadastros:
        if r.reg == "0150":
            documento = _digitos(_v(doc, r, "CNPJ")) or _digitos(
                _v(doc, r, "CPF"))
            participantes[_v(doc, r, "COD_PART")] = documento
            if documento:
                p150.append((documento, r))
        else:
            p200.append((_v(doc, r, "COD_ITEM"), r))
    for secao, pares in (("0150", p150), ("0200", p200)):
        mapa, repetidas = _unicos(pares)
        f.ambiguas |= repetidas
        for chave, r in mapa.items():
            guardar(secao, chave, r)

    def chave_nota(r):
        chv = _digitos(_v(doc, r, "CHV_NFE"))
        if chv:
            return chv
        return "|".join((_v(doc, r, "COD_MOD"), _v(doc, r, "SER"),
                         _v(doc, r, "NUM_DOC"), _v(doc, r, "IND_OPER"),
                         participantes.get(_v(doc, r, "COD_PART"), "")))

    notas, repetidas = _unicos([(chave_nota(r), r) for r in c100s])
    f.ambiguas |= repetidas
    consolidada = doc.layout == "CONTRIB" and not any(
        r.reg == "C175" for r in doc.registros) and any(
        r.reg in _NFCE_CONSOLIDADA for r in doc.registros)
    f.nfce = None if consolidada else {}
    for chave, r in notas.items():
        guardar("notas", chave, r)
        itens = [x for x in r.filhos if x.reg == "C170"]
        f.notas[chave] = {"ind_oper": _v(doc, r, "IND_OPER"),
                          "cod_sit": _v(doc, r, "COD_SIT"),
                          "modelo": _v(doc, r, "COD_MOD"),
                          "tem_itens": bool(itens)}
        por_item, rep_itens = _unicos(
            [((chave, _num_item(_v(doc, x, "NUM_ITEM"))), x) for x in itens])
        f.ambiguas |= rep_itens
        for k, x in por_item.items():
            guardar("itens", k, x)
        if f.nfce is not None and f.notas[chave]["modelo"] == "65":
            total = _nfce(doc, r)
            if total is not None:
                f.nfce[chave] = total
    return f


def _nfce(doc, c100):
    """Valor da operação da NFC-e pelo resumo (None sem resumo)."""
    if doc.layout == "CONTRIB":
        resumos = [x for x in c100.filhos if x.reg == "C175"]
        if not resumos:
            return None
        return round(sum(_to_num(_v(doc, x, "VL_OPR")) for x in resumos), 2)
    resumos = [x for x in c100.filhos if x.reg == "C190"]
    if not resumos:
        return None
    # o C175 não traz ST nem IPI no valor da operação
    return round(sum(_to_num(_v(doc, x, "VL_OPR"))
                     - _to_num(_v(doc, x, "VL_ICMS_ST"))
                     - _to_num(_v(doc, x, "VL_IPI")) for x in resumos), 2)

