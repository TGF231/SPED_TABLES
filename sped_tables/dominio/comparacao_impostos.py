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

from sped_tables.dominio.comparacao_sped import _igual
from sped_tables.dominio.sped_model import (EntradaInvalida, _fmt_qtd,
                                           _fmt_val, _to_num)

SECOES = ("notas", "itens", "0200", "0150")
CAMPOS = {
    "notas": ("COD_SIT", "DT_DOC", "DT_E_S", "VL_DOC", "VL_MERC", "VL_DESC"),
    "itens": ("COD_ITEM", "QTD", "UNID", "VL_ITEM", "VL_DESC", "CFOP"),
    "0200": ("DESCR_ITEM", "COD_NCM", "TIPO_ITEM", "UNID_INV"),
    "0150": ("NOME", "IE", "COD_MUN"),
}
# a NFC-e escriturada assim no Contribuições não tem valor por documento
_NFCE_CONSOLIDADA = ("C180", "C181", "C185", "C490", "F500", "F550")
# no documento extemporâneo cada leiaute grava a data do seu jeito (o
# ICMS/IPI a do XML; o Contribuições fica no mês — `datas_pelo_xml`)
_EXTEMPORANEO = ("01", "07")
_DATAS = ("DT_DOC", "DT_E_S")
_ORDEM = SECOES + ("nfce",)


@dataclass
class Fatos:
    layout: str
    cnpj: str
    valores: dict = field(default_factory=dict)    # (secao, chave, campo)
    notas: dict = field(default_factory=dict)      # chave → dados da nota
    registros: dict = field(default_factory=dict)  # (secao, chave) → reg.
    nfce: dict | None = field(default_factory=dict)  # chave → VL_OPR
    ambiguas: set = field(default_factory=set)     # (secao, chave)
    unidades: set = field(default_factory=set)     # UNID dos 0190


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


_CADASTROS = ("0150", "0190", "0200")


def _descendentes(r):
    for f in r.filhos:
        yield f
        yield from _descendentes(f)


def _escopo(doc, cnpj):
    """`(c100s, cadastros, consolidada)` do estabelecimento: os C100, os
    0150/0190/0200 e se a NFC-e dele é escriturada consolidada (sem C175 e
    com C180/C490/F500…), sem valor por documento."""
    if doc.layout != "CONTRIB":
        return ([r for r in doc.registros if r.reg == "C100"],
                [r for r in doc.registros if r.reg in _CADASTROS], False)
    c100s, abaixo = [], []
    for r in doc.registros:
        if r.reg in ("C010", "F010") and _digitos(_v(doc, r, "CNPJ")) == cnpj:
            abaixo += list(_descendentes(r))
            if r.reg == "C010":
                c100s += [f for f in r.filhos if f.reg == "C100"]
    consolidada = not any(r.reg == "C175" for r in abaixo) and any(
        r.reg in _NFCE_CONSOLIDADA for r in abaixo)
    r0140 = [r for r in doc.registros if r.reg == "0140"]
    if r0140:
        cadastros = [f for r in r0140
                     if _digitos(_v(doc, r, "CNPJ")) == cnpj
                     for f in r.filhos if f.reg in _CADASTROS]
    else:
        cadastros = [r for r in doc.registros if r.reg in _CADASTROS]
    return c100s, cadastros, consolidada


def periodo(doc):
    """`(DT_INI, DT_FIN)` do 0000 — o par de arquivos é do mesmo mês."""
    r0 = next((r for r in doc.registros if r.reg == "0000"), None)
    if r0 is None:
        return ("", "")
    return (_v(doc, r0, "DT_INI"), _v(doc, r0, "DT_FIN"))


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
    c100s, cadastros, consolidada = _escopo(doc, cnpj)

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
        elif r.reg == "0190":
            f.unidades.add(_v(doc, r, "UNID"))
        else:
            p200.append((_v(doc, r, "COD_ITEM"), r))
    for secao, pares in (("0150", p150), ("0200", p200)):
        mapa, repetidas = _unicos(pares)
        f.ambiguas |= {(secao, k) for k in repetidas}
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
    f.ambiguas |= {("notas", k) for k in repetidas}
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
        f.ambiguas |= {("itens", k) for k in rep_itens}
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



@dataclass
class Diferenca:
    secao: str
    chave: object
    campo: str          # "" quando a linha inteira falta de um lado
    icms: str
    contrib: str
    tipo: str           # diferenca | so_icms | so_contrib | a_conferir |
                        # esperado | nao_comparavel
    direcao: str | None = None   # "icms→contrib" | "contrib→icms" | None


@dataclass
class Mudanca:
    secao: str
    chave: object
    campo: str
    de: str
    para: str


def _extemporanea(*notas):
    return any((n or {}).get("cod_sit") in _EXTEMPORANEO for n in notas)


def _direcao(fato, corrigidos_icms, corrigidos_contrib):
    a, b = fato in corrigidos_icms, fato in corrigidos_contrib
    if a and not b:
        return "icms→contrib"
    if b and not a:
        return "contrib→icms"
    return None


def comparar(icms, contrib, corrigidos_icms=frozenset(),
             corrigidos_contrib=frozenset()):
    """As diferenças entre os fatos dos dois arquivos (ver `Diferenca`).

    A direção sai do histórico: o lado que corrigiu o campo num salvamento
    (`corrigidos_*`) é o sugerido; sem esse sinal, ou nos dois, a pessoa
    decide. Não são diferença: as datas do documento extemporâneo, os itens
    da saída própria que só o Contribuições traz e o cadastro que só um
    lado tem (é inclusão, que não se leva).
    """
    out = []

    def dif(secao, chave, campo, a, b, tipo="diferenca"):
        out.append(Diferenca(secao, chave, campo, a, b, tipo, _direcao(
            (secao, chave, campo), corrigidos_icms, corrigidos_contrib)
            if tipo == "diferenca" else None))

    def campos(secao, chave, pular=()):
        for campo in CAMPOS[secao]:
            k = (secao, chave, campo)
            if campo in pular or k not in icms.valores \
                    or k not in contrib.valores:
                continue
            a, b = icms.valores[k], contrib.valores[k]
            if not _igual(a, b):
                dif(secao, chave, campo, a, b)

    por_nota_i, por_nota_c = _itens_por_nota(icms), _itens_por_nota(contrib)
    for chave in sorted(set(icms.notas) | set(contrib.notas)):
        ni, nc = icms.notas.get(chave), contrib.notas.get(chave)
        if nc is None:
            tipo = "a_conferir" if ni["ind_oper"] == "0" else "so_icms"
            out.append(Diferenca("notas", chave, "", "", "", tipo))
            continue
        if ni is None:
            out.append(Diferenca("notas", chave, "", "", "", "so_contrib"))
            continue
        campos("notas", chave, _DATAS if _extemporanea(ni, nc) else ())
        itens_i = por_nota_i.get(chave, set())
        itens_c = por_nota_c.get(chave, set())
        for num in sorted(itens_i | itens_c, key=lambda n: (len(n), n)):
            k = (chave, num)
            if num not in itens_c:
                out.append(Diferenca("itens", k, "", "", "", "so_icms"))
            elif num not in itens_i:
                tipo = ("esperado" if not ni["tem_itens"]
                        and nc["ind_oper"] == "1" else "so_contrib")
                out.append(Diferenca("itens", k, "", "", "", tipo))
            else:
                a = icms.valores.get(("itens", k, "COD_ITEM"), "")
                b = contrib.valores.get(("itens", k, "COD_ITEM"), "")
                if a != b:
                    # outro produto na mesma posição: não é a mesma linha
                    dif("itens", k, "COD_ITEM", a, b)
                else:
                    campos("itens", k)

    for secao in ("0200", "0150"):
        chaves = {k for (s, k) in icms.registros if s == secao} & {
            k for (s, k) in contrib.registros if s == secao}
        for chave in sorted(chaves):
            campos(secao, chave)

    if icms.nfce is None or contrib.nfce is None:
        if icms.nfce or contrib.nfce:
            out.append(Diferenca("nfce", "", "", "", "", "nao_comparavel"))
    else:
        for chave in sorted(set(icms.nfce) & set(contrib.nfce)):
            a, b = icms.nfce[chave], contrib.nfce[chave]
            if abs(a - b) > 0.005:
                out.append(Diferenca("nfce", chave, "VL_OPR", _fmt(a),
                                     _fmt(b), "diferenca"))
    out.sort(key=lambda d: (_ORDEM.index(d.secao), str(d.chave), d.campo))
    return out


def _itens_por_nota(f):
    out = {}
    for secao, k in f.registros:
        if secao == "itens":
            out.setdefault(k[0], set()).add(k[1])
    return out


def _fmt(v):
    return ("%.2f" % v).replace(".", ",")


def mudancas(antes, depois):
    """O que mudou nos fatos de uma versão para a outra do mesmo arquivo.

    Só fato presente nas duas (inclusão e remoção não se levam), e nunca a
    data do documento extemporâneo.
    """
    out = []
    for k, para in depois.valores.items():
        if k not in antes.valores:
            continue
        secao, chave, campo = k
        de = antes.valores[k]
        if _igual(de, para):
            continue
        if secao == "notas" and campo in _DATAS and _extemporanea(
                antes.notas.get(chave), depois.notas.get(chave)):
            continue
        out.append(Mudanca(secao, chave, campo, de, para))
    return out


def fatos_alterados(antes, depois):
    """As chaves `(secao, chave, campo)` de `mudancas(antes, depois)`."""
    return frozenset((m.secao, m.chave, m.campo)
                     for m in mudancas(antes, depois))


@dataclass
class Aplicacao:
    aplicadas: list = field(default_factory=list)
    ja_estavam: list = field(default_factory=list)
    conflitos: list = field(default_factory=list)   # (Mudanca, motivo)
    refeito: list = field(default_factory=list)
    avisos: list = field(default_factory=list)


# o que muda o resumo da nota (C190) e a apuração
_CAMPOS_DE_VALOR = ("VL_ITEM", "VL_DESC", "QTD", "CFOP")
# o que muda a base do item sem que o imposto dele seja refeito
_VALORES_DO_ITEM = ("VL_ITEM", "VL_DESC", "QTD")
# a nota cancelada, denegada ou inutilizada leva só a identificação
_CANCELADA = ("02", "03", "04", "05")


def _classificar(doc, alvo, mudancas):
    """`Aplicacao` sem gravar nada (aplicadas = as que vão)."""
    res = Aplicacao()
    cadastro = {k for (s, k) in alvo.registros if s == "0200"}
    unidades = alvo.unidades
    for m in mudancas:
        k = (m.secao, m.chave, m.campo)
        if k not in alvo.valores or (m.secao, m.chave) in alvo.ambiguas or (
                m.secao == "itens" and ("notas", m.chave[0]) in alvo.ambiguas):
            res.conflitos.append((m, "não existe neste arquivo"))
            continue
        atual = alvo.valores[k]
        if _igual(atual, m.para):
            res.ja_estavam.append(m)
        elif not _igual(atual, m.de):
            res.conflitos.append((m, "neste arquivo está %s (gerado em outra "
                                     "data ou corrigido de outro jeito)"
                                     % (atual or "vazio")))
        elif m.campo == "COD_SIT" and (
                (m.de or "").strip() in _CANCELADA
                or (m.para or "").strip() in _CANCELADA):
            res.conflitos.append((m, "cancelar ou reativar a nota não se "
                                     "leva campo a campo (a cancelada leva "
                                     "só a identificação): faça-o neste "
                                     "arquivo"))
        elif m.campo == "COD_ITEM" and m.para not in cadastro or (
                m.campo in ("UNID", "UNID_INV") and m.para not in unidades):
            res.conflitos.append((m, "%s não está no cadastro deste arquivo"
                                     % m.para))
        else:
            res.aplicadas.append(m)
    if any(m.secao == "itens" and m.campo in _VALORES_DO_ITEM
           for m in res.aplicadas):
        res.avisos.append("A base e o valor do imposto dos itens alterados "
                          "não acompanham a mudança de valor: confira-os.")
    if doc.layout == "ICMS" and any(r.reg == "E510" for r in doc.registros) \
            and any(m.secao == "itens" and m.campo in _CAMPOS_DE_VALOR
                    for m in res.aplicadas):
        res.avisos.append("A apuração do IPI (E510/E520) não é refeita: "
                          "confira-a.")
    return res


def previa(doc, cnpj, mudancas):
    """O que `aplicar` faria, sem alterar nada."""
    return _classificar(doc, fatos(doc, cnpj), mudancas)


def _formatar(campo, valor):
    if campo == "QTD":
        return _fmt_qtd(_to_num(valor))
    if campo.startswith("VL_"):
        return _fmt_val(_to_num(valor))
    return valor


def aplicar(doc, cnpj, mudancas, refazer=True):
    """Grava no documento as mudanças cujo valor atual é o de antes.

    Valor que já é o novo fica como está; outro valor, fato que o arquivo
    não tem e código ou unidade fora do cadastro dele são conflito, e nada
    se grava neles. Com `refazer`, refaz o que depende dos itens alterados
    e da situação da nota: C190, totais e E110 no ICMS/IPI; totais e bloco
    M no Contribuições. Tudo o que o refazer lê é conferido antes do
    primeiro campo gravado (`CamposInvalidos` deixa o arquivo intacto).
    """
    alvo = fatos(doc, cnpj)
    res = _classificar(doc, alvo, mudancas)
    if not res.aplicadas:
        return res
    regs = [alvo.registros[(m.secao, m.chave)] for m in res.aplicadas]
    notas = []
    for m, r in zip(res.aplicadas, regs):
        if m.secao == "itens" and m.campo in _CAMPOS_DE_VALOR \
                and r.pai is not None and r.pai not in notas:
            notas.append(r.pai)
    apuracao = refazer and (notas or any(
        m.secao == "notas" and m.campo == "COD_SIT" for m in res.aplicadas))
    lidos = list(regs)
    if apuracao and doc.layout == "CONTRIB":
        lidos += [r for r in doc.registros
                  if r.bloco in ("A", "C", "D", "F", "M")]
    elif apuracao:
        lidos += doc._com_itens(notas) + [
            r for r in doc.registros if r.reg in doc.ANALITICOS_ICMS
            or r.reg in ("E110", "E111")]
    doc._exigir_numeros(lidos)
    with doc.lote():
        for m, r in zip(res.aplicadas, regs):
            r.set_valor(doc._ix(r.reg, m.campo), _formatar(m.campo, m.para))
    if not apuracao:
        return res
    if notas:
        with doc.lote():
            for c100 in notas:
                if doc.layout == "ICMS":
                    doc.consolidar_c190(c100)
                doc.recalcular_totais_c100(c100)
        res.refeito.append("%stotais de %d nota(s)" % (
            "C190 e " if doc.layout == "ICMS" else "", len(notas)))
    if doc.layout == "CONTRIB":
        try:
            resumo = doc.recalcular_bloco_m()
        except EntradaInvalida as e:
            res.avisos.append("O bloco M não foi refeito: %s" % e)
            return res
        if resumo is not None:
            res.refeito.append("apuração do bloco M")
            if resumo.get("creditos_motivo"):
                res.avisos.append("Os créditos do bloco M não foram "
                                  "refeitos: %s" % resumo["creditos_motivo"])
        return res
    if doc.recalcular_e110() is not None:
        res.refeito.append("apuração do ICMS (E110)")
    return res
