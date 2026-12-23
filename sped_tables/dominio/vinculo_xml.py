# -*- coding: utf-8 -*-
"""De qual XML é cada C100.

Modelo, série e número **não** identificam uma nota: a série 1 com número
baixo se repete entre fornecedores, e a venda própria 1/123 convive com a
compra 1/123. Casar só por eles fazia a comparação "corrigir" uma nota com o
XML de outra. Quem identifica é a chave de acesso; onde ela falta (arquivo
sem CHV_NFE, ou o XML que o ERP exporta da entrada sem chave), o emitente
também tem de conferir, e havendo mais de um XML que sirva a nota **não é
casada** — fica como "sem XML", que é a verdade.
"""

import re

from sped_tables.dominio import xml_fiscal as xf


def _documento(v):
    """CNPJ/CPF sem a pontuação. Guarda as letras: o CNPJ alfanumérico as
    tem, e tirá-las igualaria dois contribuintes."""
    return re.sub(r"[^0-9A-Z]", "", str(v or "").upper())


def _doc_de(participante):
    return _documento(participante.documento) if participante else ""


class _Arquivo:
    """O que o arquivo diz de quem emitiu cada C100."""

    def __init__(self, doc):
        self.i = {c: doc._ix("C100", c) for c in (
            "COD_MOD", "SER", "NUM_DOC", "CHV_NFE", "IND_OPER", "IND_EMIT",
            "COD_PART")}
        self.i_c010 = doc._ix("C010", "CNPJ")
        i0 = doc._ix("0000", "CNPJ")
        r0 = next((r for r in doc.registros if r.reg == "0000"), None)
        self.declarante = (_documento(r0.valor(i0))
                           if r0 is not None and i0 is not None else "")
        cod, cnpj, cpf = (doc._ix("0150", c)
                          for c in ("COD_PART", "CNPJ", "CPF"))
        self.participantes = {
            (r.valor(cod) or "").strip():
            _documento(r.valor(cnpj) or r.valor(cpf))
            for r in doc.registros if r.reg == "0150"}

    def campo(self, c100, nome):
        i = self.i[nome]
        return (c100.valor(i) or "").strip() if i is not None else ""

    def numero(self, c100):
        return tuple(xf.norm(self.campo(c100, c))
                     for c in ("COD_MOD", "SER", "NUM_DOC"))

    def estabelecimento(self, c100):
        """O CNPJ de quem escritura a nota: no EFD Contribuições cada
        estabelecimento tem o seu C010."""
        pai = c100.pai
        if pai is not None and pai.reg == "C010" and self.i_c010 is not None:
            return _documento(pai.valor(self.i_c010)) or self.declarante
        return self.declarante

    def serve(self, c100, nfe):
        """O XML pode ser o desta nota, olhando só quem a emitiu? Vale para
        a nota sem chave de um dos lados."""
        proprio = self.estabelecimento(c100)
        emit, dest = _doc_de(nfe.emit), _doc_de(nfe.dest)
        propria = (self.campo(c100, "IND_EMIT") or (
            "0" if self.campo(c100, "IND_OPER") == "1" else "1")) == "0"
        if propria:
            return not proprio or not emit or emit == proprio
        fornecedor = self.participantes.get(self.campo(c100, "COD_PART"), "")
        if (nfe.chave or "").strip():
            if fornecedor and emit:
                return emit == fornecedor
            return not emit or emit != proprio
        # o XML exportado da entrada traz o fornecedor no destinatário
        outros = {d for d in (emit, dest) if d and d != proprio}
        return not fornecedor or not outros or fornecedor in outros


def casar(doc, nfes, c100s=None):
    """`{id(c100): NFe}` das notas de `c100s` (todas, sem ele) que têm XML em
    `nfes`. De dois XMLs com a mesma chave vale o primeiro."""
    arq = _Arquivo(doc)
    por_chave, por_numero = {}, {}
    for n in nfes:
        chave = (n.chave or "").strip()
        if chave:
            if chave in por_chave:
                continue
            por_chave[chave] = n
        por_numero.setdefault(xf.chave_doc(n), []).append(n)
    out = {}
    for c100 in (doc.registros if c100s is None else c100s):
        if c100.reg != "C100":
            continue
        chave = arq.campo(c100, "CHV_NFE")
        nfe = por_chave.get(chave) if chave else None
        if nfe is None:
            # as duas chaves preenchidas e diferentes são duas notas
            servem = [n for n in por_numero.get(arq.numero(c100), ())
                      if not (chave and (n.chave or "").strip())
                      and arq.serve(c100, n)]
            nfe = servem[0] if len(servem) == 1 else None
        if nfe is not None:
            out[id(c100)] = nfe
    return out


def sem_nota(nfes, casados):
    """Os XMLs que nenhuma nota de `casados` (o resultado de `casar`) usa. A
    cópia do mesmo XML não conta como nota a mais."""
    usados = {id(n) for n in casados.values()}
    chaves = {(n.chave or "").strip() for n in casados.values()} - {""}
    return [n for n in nfes if id(n) not in usados
            and (n.chave or "").strip() not in chaves]
