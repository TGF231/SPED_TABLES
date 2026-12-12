# -*- coding: utf-8 -*-
"""A comparação geral do arquivo com os XMLs do período.

**Não confere nada por conta própria.** Chama as conferências que já
existem (`conferencia.*` e as rotinas de regime de `rotinas`) e traduz cada
achado numa `Diferenca` — seção, nota, item, campo, os dois valores, **de
que lado está o erro** e se a correção é **segura**. Quem corrige é a mesma
função de correção de cada conferência: conferir e corrigir continuam sendo
o mesmo código (regra do projeto).

O lado e a segurança saem das tabelas deste módulo, não de adivinhação:

* **no XML** — o CSOSN do fornecedor do Simples no CST da compra;
* **no arquivo** — valor, base, alíquota, imposto, data, redução zerada e
  nota do XML que falta no arquivo: o XML é o documento emitido, e o
  arquivo tem de refleti-lo;
* **a conferir** — CFOP e CST de entrada divergentes (escolha de quem
  escritura, não cópia do XML) e item do arquivo sem item no XML;
* **sem XML** — nota do arquivo sem XML no lote (pode ser o lote
  incompleto, não erro).

"Segura" é exatamente o que a correção de hoje aplica sem pedir decisão:
valores, bases, alíquotas e impostos do item, o CFOP quando a correlação
aponta um só, as datas e a redução de base. CST nunca.
"""

from dataclasses import dataclass, field

from sped_tables.dominio import conferencia
from sped_tables.dominio import rotinas
from sped_tables.dominio import xml_fiscal as xf
from sped_tables.dominio.sped_model import (EntradaInvalida, SpedDocument,
                                           _fmt_aliq, _fmt_val, _to_num)

NOTAS = "notas"
ITENS = "itens"
C190 = "c190"
NFCE = "nfce"
DATAS = "datas"
REDUCAO = "reducao"
REGIME = "regime"

TITULOS = {
    NOTAS: "Notas",
    ITENS: "Itens",
    C190: "Resumo de ICMS (C190)",
    NFCE: "Resumo da NFC-e",
    DATAS: "Datas",
    REDUCAO: "Redução de base",
    REGIME: "Regime da empresa",
}
_ORDEM = (NOTAS, ITENS, C190, NFCE, DATAS, REDUCAO, REGIME)
_SO_ICMS = (C190, REDUCAO)

NO_XML = "no_xml"
NO_ARQUIVO = "no_arquivo"
A_CONFERIR = "a_conferir"
SEM_XML = "sem_xml"

LADOS = {
    NO_XML: "No XML",
    NO_ARQUIVO: "No arquivo",
    A_CONFERIR: "A conferir",
    SEM_XML: "Sem XML",
}

# a rotina de regime cujo achado é erro do fornecedor, não do arquivo
_ROTINAS_DO_XML = {"csosn_cst": NO_XML}


def secoes_do_leiaute(layout):
    """As seções que valem para o leiaute, na ordem da tela. O resumo de
    ICMS (C190) e a redução de base só existem no EFD ICMS/IPI."""
    return tuple(s for s in _ORDEM if layout == "ICMS" or s not in _SO_ICMS)


@dataclass
class Diferenca:
    secao: str
    nota: str
    item: str
    campo: str
    valor_xml: str
    valor_arquivo: str
    lado: str
    explicacao: str
    sugestao: str
    segura: bool
    uid: object
    origem: object          # o achado que a função de correção consome
    rotina: str = ""        # id da rotina (só no regime)


@dataclass
class Comparacao:
    diferencas: list
    secoes: tuple
    avisos: list = field(default_factory=list)
    xmls: int = 0

    def da_secao(self, secao):
        return [d for d in self.diferencas if d.secao == secao]

    def seguras(self):
        return [d for d in self.diferencas if d.segura]


# ------------------------------------------------------------ utilidades

def _txt(v):
    return "" if v is None else conferencia._fmt(v)


def _nota(mod, serie, num):
    mod, serie, num = (str(x or "").strip() for x in (mod, serie, num))
    return ("%s %s/%s" % (mod, serie, num)).strip()


def _nota_c100(doc, c100):
    return _nota(*(c100.valor(doc._ix("C100", c)) for c in
                   ("COD_MOD", "SER", "NUM_DOC")))


def _sugestao_item(d):
    if d.sugestao is None or d.sugestao == "":
        return ""
    if d.campo == "CFOP":
        return str(d.sugestao)
    if d.campo.startswith("ALIQ_"):
        return _fmt_aliq(d.sugestao)
    return _fmt_val(d.sugestao)


# ------------------------------------------------------------ as seções

def _aaaammdd(ddmmaaaa):
    d = (ddmmaaaa or "").strip()
    return d[4:] + d[2:4] + d[:2] if len(d) == 8 else ""


def _no_periodo(doc, nfe):
    """O XML foi emitido dentro do período do 0000? Sem data legível,
    conta como dentro (melhor apontar do que esconder)."""
    r0 = next((r for r in doc.registros if r.reg == "0000"), None)
    if r0 is None:
        return True
    ini = _aaaammdd(r0.valor(doc._ix("0000", "DT_INI")))
    fim = _aaaammdd(r0.valor(doc._ix("0000", "DT_FIN")))
    emissao = (getattr(nfe, "dhemi", "") or "")[:10].replace("-", "")
    if len(emissao) != 8 or not ini or not fim:
        return True
    return ini <= emissao <= fim


def _itens(doc, nfes, correlacoes):
    """Notas e itens: a conferência de itens nas entradas e nas saídas, no
    tributo do leiaute aberto. Devolve `(notas, itens)`."""
    tributo = "ICMS" if doc.layout == "ICMS" else "PIS_COFINS"
    numericos = {rot for rot, _f, _c, _t in
                 conferencia.COMPARACOES_POR_TRIBUTO[tributo]}
    notas, itens = [], []
    vistos_c100 = set()
    # a divergência de documento não traz o C100: casa pelo número
    ix = [doc._ix("C100", c) for c in ("COD_MOD", "SER", "NUM_DOC")]
    c100_por_num = {tuple(xf.norm(r.valor(i)) for i in ix): r
                    for r in doc.registros if r.reg == "C100"}
    # o XML sem nota é o que nenhuma das duas conferências casou: cada uma
    # só procura no seu movimento, e a compra é "sem C100" nas saídas
    sem_c100 = None
    for mov in ("entrada", "saida"):
        r = conferencia.conferir_itens_xml(
            doc, nfes, movimento=mov, tributo=tributo,
            correlacoes_cfop=correlacoes, avisar_cfop_sem_regra=False)
        for d in r["divergencias"]:
            nota = _nota(d.mod, d.serie, d.nnf)
            if d.escopo != "item":
                c100 = c100_por_num.get(tuple(xf.norm(x) for x in
                                              (d.mod, d.serie, d.nnf)))
                notas.append(Diferenca(
                    NOTAS, nota, "", d.campo, _txt(d.valor_xml),
                    _txt(d.valor_sped), NO_ARQUIVO,
                    d.obs or "O total da nota no arquivo não é o do XML.",
                    "", False, d.uid if d.uid is not None else
                    (c100.uid if c100 is not None else None), d))
                continue
            sugestao = _sugestao_item(d)
            if d.campo in numericos and sugestao:
                lado, segura = NO_ARQUIVO, True
                expl = "O valor do arquivo não é o do XML."
            elif d.campo == "CFOP" and sugestao:
                lado, segura = A_CONFERIR, True
                expl = "A correlação de CFOP aponta um só CFOP de entrada."
            else:
                lado, segura = A_CONFERIR, False
                expl = ("CST e CFOP de entrada são escolha de quem "
                        "escritura: confira." if d.campo not in numericos
                        else "O XML não traz esse valor.")
            if d.obs:
                expl = "%s %s" % (expl, d.obs)
            itens.append(Diferenca(
                ITENS, nota, str(d.nitem or ""), d.campo, _txt(d.valor_xml),
                _txt(d.valor_sped), lado, expl, sugestao, segura, d.uid, d))
        for nfe, it in r["sem_c170"]:
            if mov == "saida" and doc.layout == "ICMS":
                c100 = c100_por_num.get(tuple(xf.norm(x) for x in
                                              (nfe.mod, nfe.serie, nfe.nnf)))
                if c100 is not None and not any(
                        f.reg == "C170" for f in c100.filhos):
                    continue    # NF-e própria vai sem C170 no ICMS/IPI
            itens.append(Diferenca(
                ITENS, _nota(nfe.mod, nfe.serie, nfe.nnf),
                str(getattr(it, "nitem", "") or ""), "", "item no XML", "",
                NO_ARQUIVO, "O item está no XML e falta no arquivo.", "",
                False, None, (nfe, it)))
        for c170 in r["sem_xml"]:
            item = c170.valor(doc._ix("C170", "NUM_ITEM")) or ""
            nota = _nota_c100(doc, c170.pai) if c170.pai is not None else ""
            itens.append(Diferenca(
                ITENS, nota, item, "", "", "item no arquivo", A_CONFERIR,
                "O item está no arquivo e não no XML.", "", False,
                c170.uid, c170))
        ids = {id(n): n for n in r["docs_sem_c100"]}
        sem_c100 = ids if sem_c100 is None else {
            k: n for k, n in sem_c100.items() if k in ids}
        for c100 in r["docs_sem_xml"]:
            if c100.uid in vistos_c100:
                continue
            vistos_c100.add(c100.uid)
            notas.append(Diferenca(
                NOTAS, _nota_c100(doc, c100), "", "", "", "nota no arquivo",
                SEM_XML, "Não há XML desta nota no lote (pode faltar no "
                "lote, não é necessariamente erro).", "", False, c100.uid,
                c100))
    for nfe in (sem_c100 or {}).values():
        if not _no_periodo(doc, nfe):
            continue            # a pasta traz os outros meses: não é falta
        notas.append(Diferenca(
            NOTAS, _nota(nfe.mod, nfe.serie, nfe.nnf), "", "", "nota no XML",
            "", NO_ARQUIVO, "A nota está no XML e falta no arquivo.", "",
            False, None, nfe))
    return notas, itens


def _c190(doc, nfes):
    # a NFC-e tem seção própria, e a nota sem item (C100 sem C170) não tem
    # de onde o resumo pelos itens do XML sair
    i_mod = doc._ix("C100", "COD_MOD")
    fora = {id(c) for c in doc.registros if c.reg == "C100" and (
        xf.norm(c.valor(i_mod)) == "65"
        or not any(f.reg == "C170" for f in c.filhos))}
    r = conferencia.conferir_c190_com_xml(doc, nfes, ignorar=fora)
    out = []
    for d in r["divergencias"]:
        out.append(Diferenca(
            C190, _nota(d.mod, d.serie, d.nnf), str(d.nitem or ""), d.campo,
            _txt(d.valor_xml), _txt(d.valor_sped), NO_ARQUIVO,
            "O resumo do arquivo não é a soma dos itens do XML: refaça o "
            "resumo de ICMS das notas.", "", False, d.uid, d))
    for mod, num, grupo in r["grupos_so_c190"]:
        out.append(Diferenca(
            C190, _nota(mod, "", num), grupo, "", "", "grupo no arquivo",
            NO_ARQUIVO, "O grupo do resumo não tem itens no XML.", "",
            False, None, (mod, num, grupo)))
    for mod, num, grupo in r["grupos_so_xml"]:
        out.append(Diferenca(
            C190, _nota(mod, "", num), grupo, "", "grupo no XML", "",
            NO_ARQUIVO, "Os itens do XML formam um grupo que falta no "
            "resumo.", "", False, None, (mod, num, grupo)))
    return out


# o resumo da NFC-e, por leiaute: o registro, os campos da chave do grupo
# (a alíquota comparada como número) e os valores conferidos
_RESUMO_NFCE = {
    "CONTRIB": ("C175", ("CFOP", "CST_PIS", "ALIQ_PIS", "CST_COFINS",
                         "ALIQ_COFINS"),
                ("VL_OPR", "VL_BC_PIS", "VL_PIS", "VL_BC_COFINS",
                 "VL_COFINS")),
    "ICMS": ("C190", ("CST_ICMS", "CFOP", "ALIQ_ICMS"),
             ("VL_OPR", "VL_BC_ICMS", "VL_ICMS", "VL_BC_ICMS_ST",
              "VL_ICMS_ST", "VL_RED_BC")),
}


def _numero_c100(doc, c100):
    return tuple(xf.norm(c100.valor(doc._ix("C100", c)))
                 for c in ("COD_MOD", "SER", "NUM_DOC"))


def refazer_resumo_nfce(doc, nfes, notas=None):
    """Refaz o resumo das NFC-e (C175 no Contribuições, C190 no ICMS/IPI)
    pelos itens dos XMLs: cria os itens provisórios, refaz o resumo com o
    mesmo cálculo dos botões e tira os provisórios — **também quando
    falha**, porque NFC-e com C170 é estrutura inválida. `notas` limita a
    `{(modelo, série, número)}`. Devolve `{"documentos", "notas"}`."""
    nfce = [n for n in nfes if xf.norm(n.mod) == "65" and (
        notas is None or (xf.norm(n.mod), xf.norm(n.serie), xf.norm(n.nnf))
        in notas)]
    if not nfce or doc.layout not in _RESUMO_NFCE:
        return {"documentos": 0, "notas": []}
    try:
        res = doc.gerar_c170_ficticios_65(nfce)
        alvos = doc.documentos_65_com_c170()
        if doc.layout == "CONTRIB":
            doc.regenerar_c175_de_c170_65()
        else:
            doc.consolidar_c190_em_massa(documentos=alvos)
    finally:
        if doc.documentos_65_com_c170():
            doc.remover_c170_ficticios_65()
    return {"documentos": res["docs"],
            "notas": [_numero_c100(doc, c) for c in alvos]}


def _grupos_resumo(doc, c100, reg, chave, valores):
    def k(r):
        return tuple("%.4f" % _to_num(r.valor(doc._ix(reg, c)))
                     if c.startswith("ALIQ") else
                     (r.valor(doc._ix(reg, c)) or "").strip() for c in chave)
    return {k(r): r for r in c100.filhos if r.reg == reg}


def _nfce(doc, nfes):
    """O resumo de cada NFC-e casada contra o que a correção gravaria: a
    correção roda numa **cópia** do arquivo, e a diferença é o que ela
    mudaria. Devolve `(diferenças, avisos)`."""
    if doc.layout not in _RESUMO_NFCE or not any(
            xf.norm(n.mod) == "65" for n in nfes):
        return [], []
    copia = SpedDocument.de_texto(doc.gerar_texto())
    try:
        res = refazer_resumo_nfce(copia, nfes)
    except EntradaInvalida as exc:
        return [], ["Resumo da NFC-e não conferido: %s" % exc]
    reg, chave, valores = _RESUMO_NFCE[doc.layout]
    originais = {_numero_c100(doc, c): c for c in doc.registros
                 if c.reg == "C100"}
    refeitos = {_numero_c100(copia, c): c for c in copia.registros
                if c.reg == "C100"}
    out = []
    for numero in res["notas"]:
        atual, novo = originais.get(numero), refeitos.get(numero)
        if atual is None or novo is None:
            continue
        nota = _nota_c100(doc, atual)
        ga = _grupos_resumo(doc, atual, reg, chave, valores)
        gn = _grupos_resumo(copia, novo, reg, chave, valores)
        for k in sorted(set(ga) | set(gn)):
            grupo = " · ".join(v.rstrip("0").rstrip(".") if "." in v else v
                               for v in k)
            ra, rn = ga.get(k), gn.get(k)
            if ra is None or rn is None:
                out.append(Diferenca(
                    NFCE, nota, grupo, reg, "grupo no XML" if rn else "",
                    "grupo no arquivo" if ra else "", NO_ARQUIVO,
                    "Os itens do XML formam um grupo que falta no resumo."
                    if rn else "O grupo do resumo não tem itens no XML.",
                    "", False, atual.uid, numero))
                continue
            for campo in valores:
                va = _to_num(ra.valor(doc._ix(reg, campo)))
                vn = _to_num(rn.valor(copia._ix(reg, campo)))
                if abs(round(va, 2) - round(vn, 2)) > 0.005:
                    out.append(Diferenca(
                        NFCE, nota, grupo, campo, _fmt_val(vn), _fmt_val(va),
                        NO_ARQUIVO, "O resumo da NFC-e não é a soma dos "
                        "itens do XML: refaça o resumo pelos XMLs (confira "
                        "antes: o XML do caixa também erra).", _fmt_val(vn),
                        False, atual.uid, numero))
    return out, []


def _datas(doc, nfes):
    out = []
    for a in conferencia.datas_pelo_xml(doc, nfes):
        out.append(Diferenca(
            DATAS, _nota_c100(doc, a["c100"]), "", a["campo"], a["esperado"],
            a["atual"], NO_ARQUIVO,
            "A situação do documento passa a extemporânea." if
            a["campo"] == "COD_SIT" else "A data do arquivo não é a do XML.",
            a["esperado"], True, a["c100"].uid, a))
    return out


def _reducao(doc, nfes):
    out = []
    for a in conferencia.reducao_c190_pelo_xml(doc, nfes):
        c190 = a["c190"]
        nota = _nota_c100(doc, c190.pai) if c190.pai is not None else ""
        out.append(Diferenca(
            REDUCAO, nota, "", "VL_RED_BC", a["esperado"], a["atual"],
            NO_ARQUIVO, "A redução de base está zerada; o XML da compra "
            "diz quanto foi reduzido.", a["esperado"], True, c190.uid, a))
    return out


def _regime(doc, empresa, classificador):
    """As rotinas de regime da empresa. Devolve `(diferencas, avisos)`."""
    if empresa is None:
        return [], ["Sem empresa: o regime não foi conferido."]
    out, avisos = [], []
    for r in rotinas.aplicaveis(doc, empresa):
        if r.requer == "tabelas_ncm" and classificador is None:
            avisos.append("%s: precisa das tabelas do NCM, ficou de fora."
                          % r.nome)
            continue
        ocorrencias, erro = rotinas.executar(doc, empresa, r,
                                             classificador=classificador)
        if erro:
            avisos.append("%s: %s" % (r.nome, erro))
            continue
        lado = _ROTINAS_DO_XML.get(r.id, NO_ARQUIVO)
        for o in ocorrencias:
            expl = o.detalhe or r.nome
            if r.id == "csosn_cst":
                expl = ("O fornecedor do Simples mandou CSOSN no lugar do "
                        "CST. %s" % (o.detalhe or "")).strip()
            out.append(Diferenca(
                REGIME, o.doc, o.item, o.campo, "", o.atual, lado, expl,
                o.esperado, False, o.uid, o, r.id))
    return out, avisos


def comparar(doc, nfes, empresa, correlacoes=None, classificador=None):
    """Compara o arquivo aberto com os XMLs do lote. **Não altera nada.**"""
    secoes = secoes_do_leiaute(doc.layout)
    if not nfes:
        return Comparacao([], secoes,
                          ["Nenhum XML foi lido para este arquivo."], 0)
    notas, itens = _itens(doc, nfes, correlacoes)
    regime, avisos = _regime(doc, empresa, classificador)
    # o XML de outro mês que nenhuma nota do arquivo usa não conta: a pasta
    # da empresa costuma trazer o ano inteiro
    ix = [doc._ix("C100", c) for c in ("COD_MOD", "SER", "NUM_DOC")]
    numeros = {tuple(xf.norm(r.valor(i)) for i in ix)
               for r in doc.registros if r.reg == "C100"}
    fora = [n for n in nfes if not _no_periodo(doc, n) and
            (xf.norm(n.mod), xf.norm(n.serie), xf.norm(n.nnf))
            not in numeros]
    if fora:
        avisos = list(avisos) + [
            "%d XML(s) emitido(s) fora do período e sem nota no arquivo "
            "ficaram de fora." % len(fora)]
    if not any(xf.norm(n.mod) == "55" for n in nfes):
        avisos = list(avisos) + [
            "Nenhum XML de NF-e modelo 55 no lote: notas e itens não "
            "foram comparados."]
    # o CSOSN que a rotina aponta não aparece de novo como CST do item
    do_regime = {(d.uid, d.campo) for d in regime}
    itens = [d for d in itens if (d.uid, d.campo) not in do_regime]
    diferencas = notas + itens
    if C190 in secoes:
        diferencas += _c190(doc, nfes)
    nfce, avisos_nfce = _nfce(doc, nfes)
    diferencas += nfce
    avisos = list(avisos) + avisos_nfce
    diferencas += _datas(doc, nfes)
    if REDUCAO in secoes:
        diferencas += _reducao(doc, nfes)
    diferencas += regime
    return Comparacao(diferencas, secoes, avisos, len(nfes) - len(fora))


# ------------------------------------------------------------ correção

# a ordem do "corrigir o que é seguro": a data muda a situação do documento
# (extemporâneo) antes de o item ser tocado, e a redução depende do C190 que
# os itens corrigidos não alteram
ORDEM_SEGURA = (DATAS, ITENS, REDUCAO)


@dataclass
class Correcao:
    aplicadas: dict = field(default_factory=dict)
    parou_em: str = ""
    erro: str = ""


def _aplicar_secao(doc, empresa, secao, difs):
    """Aplica as diferenças de uma seção pela função de correção da
    conferência que as achou. Devolve quantas foram gravadas."""
    origens = [d.origem for d in difs]
    if secao == ITENS:
        res = conferencia.corrigir_pelo_xml(doc, origens)
        return sum(res["campos"].values())
    if secao == DATAS:
        n, _docs = conferencia.corrigir_datas_pelo_xml(doc, origens)
        return n
    if secao == REDUCAO:
        return conferencia.corrigir_reducao_c190(doc, origens) or 0
    if secao == REGIME:
        por_id = {r.id: r for r in rotinas.ROTINAS}
        n = 0
        for rid in dict.fromkeys(d.rotina for d in difs):
            r = por_id.get(rid)
            if r is None or r.corrigir is None:
                continue
            escolhidas = [d.origem for d in difs if d.rotina == rid]
            gravadas = r.corrigir(doc, empresa, escolhidas)
            # a rotina diz quantas mudou; a que não diz, conta as escolhidas
            n += gravadas if isinstance(gravadas, int) and \
                not isinstance(gravadas, bool) else len(escolhidas)
        return n
    return 0        # notas e C190 não se corrigem linha a linha


def corrigir(doc, empresa, diferencas):
    """Aplica as diferenças escolhidas, seção a seção, na ordem segura e o
    regime por último. Notas e C190 não têm correção por linha."""
    res = Correcao()
    for secao in ORDEM_SEGURA + (REGIME,):
        difs = [d for d in diferencas if d.secao == secao]
        if not difs:
            continue
        try:
            res.aplicadas[secao] = _aplicar_secao(doc, empresa, secao, difs)
        except EntradaInvalida as exc:
            res.parou_em, res.erro = secao, str(exc)
            break
    return res


def corrigir_seguras(doc, nfes, empresa, correlacoes=None,
                     classificador=None):
    """O "corrigir o que é seguro": em `ORDEM_SEGURA`, compara de novo (o
    que a seção anterior gravou muda o que a seguinte encontra) e aplica
    as seguras daquela seção. Para na primeira correção recusada; o que já
    foi gravado fica, e `parou_em`/`erro` dizem onde parou."""
    res = Correcao()
    for secao in ORDEM_SEGURA:
        if secao not in secoes_do_leiaute(doc.layout):
            continue
        c = comparar(doc, nfes, empresa, correlacoes, classificador)
        difs = [d for d in c.da_secao(secao) if d.segura]
        if not difs:
            continue
        try:
            res.aplicadas[secao] = _aplicar_secao(doc, empresa, secao, difs)
        except EntradaInvalida as exc:
            res.parou_em, res.erro = secao, str(exc)
            break
    return res
