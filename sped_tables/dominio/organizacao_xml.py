# -*- coding: utf-8 -*-
"""Organização dos XMLs no Full System: para onde vai cada XML.

Quem apura muitas empresas recebe os XMLs soltos numa **pasta de
entrada**. A organização os põe em `<raiz>/<CNPJ>/<AAAA-MM>/`, pelo mês da
emissão; `raiz` é a própria pasta de entrada (estratégia `na_entrada`) ou
a pasta `xmls` dos dados do programa (`appdata`, que recorta a entrada).

* **Documento de duas empresas cadastradas** (uma vendeu para a outra) vai
  para as duas.
* **De nenhuma empresa cadastrada**, para `_sem_empresa/<AAAA-MM>/`: não se
  apaga o que pode ser de um cliente que ainda vai ser cadastrado.
* **XML que a sonda não reconhece fica onde está** e é listado: mover às
  cegas seria esconder o arquivo.
* O que já está organizado não é replanejado.

Aqui só se decide; quem copia, confere e apaga é
`aplicacao.organizacao_xml`. A retenção (`vencidos`) conta pelo mês da
emissão e nunca toca na pasta de entrada.
"""

import ntpath
import os
import re
from dataclasses import dataclass

NA_ENTRADA = "na_entrada"
APPDATA = "appdata"
ESTRATEGIAS = (NA_ENTRADA, APPDATA)
SEM_EMPRESA = "_sem_empresa"
SEM_DATA = "sem-data"
PRAZO_LEGAL = 60          # meses: o prazo de guarda dos documentos fiscais

_MES = re.compile(r"^\d{4}-\d{2}$")
_CNPJ = re.compile(r"^\d{14}$")


@dataclass(frozen=True)
class Organizacao:
    estrategia: str        # NA_ENTRADA | APPDATA
    pasta_entrada: str
    raiz: str              # onde fica o organizado
    retencao_meses: int | None = PRAZO_LEGAL     # None: nunca apagar


@dataclass(frozen=True)
class Movimento:
    origem: str
    destinos: tuple
    motivo: str            # "empresa" | "sem empresa"


def mes_da_chave(chave):
    """`AAAA-MM` da emissão pela chave de acesso (posições 3–6: AAMM), ''
    se a chave não tem 44 dígitos."""
    if not re.fullmatch(r"\d{44}", chave or ""):
        return ""
    return "20%s-%s" % (chave[2:4], chave[4:6])


def ja_organizado(caminho, raiz):
    """Se o caminho já está em `<raiz>/<CNPJ ou _sem_empresa>/…`."""
    try:
        rel = os.path.relpath(caminho, raiz)
    except ValueError:                       # outro disco
        return False
    partes = ntpath.normpath(rel).replace("/", "\\").split("\\")
    if partes[0] in ("..", ".") or len(partes) < 2:
        return False
    return bool(_CNPJ.match(partes[0])) or partes[0] == SEM_EMPRESA


def planejar(arquivos, cnpjs_cadastrados, org):
    """`(movimentos, nao_movidos)` de `[(caminho, Sonda ou None, mês)]`.

    `nao_movidos` é `[(caminho, motivo)]`. O evento vai para as empresas
    do documento a que se refere — as partes da nota que veio no mesmo lote
    e a emitente, que a chave diz —, além das que ele mesmo cita: o
    cancelamento da nota do fornecedor é da empresa que a recebeu."""
    partes = {}
    for _c, sonda, _m in arquivos:
        if sonda is not None and sonda.tipo != "evento" and sonda.chave:
            partes.setdefault(sonda.chave, set()).update(sonda.cnpjs)
    movimentos, fora = [], []
    for caminho, sonda, mes in arquivos:
        if ja_organizado(caminho, org.raiz):
            continue
        if sonda is None:
            fora.append((caminho, "XML não reconhecido: fica na pasta de "
                                  "entrada para conferência"))
            continue
        mes = mes if _MES.match(mes or "") else SEM_DATA
        if sonda.tipo != "evento" and sonda.chave:
            nome = sonda.chave + ".xml"
        else:
            nome = os.path.basename(caminho)
        cnpjs = set(sonda.cnpjs)
        if sonda.tipo == "evento" and sonda.chave:
            cnpjs |= partes.get(sonda.chave, set())
            cnpjs.add(sonda.chave[6:20])
        donos = sorted(c for c in cnpjs if c in cnpjs_cadastrados)
        if donos:
            destinos = tuple(os.path.join(org.raiz, c, mes, nome)
                             for c in donos)
            motivo = "empresa"
        else:
            destinos = (os.path.join(org.raiz, SEM_EMPRESA, mes, nome),)
            motivo = "sem empresa"
        movimentos.append(Movimento(caminho, destinos, motivo))
    return movimentos, fora


def vencidos(arquivos_organizados, hoje, retencao_meses):
    """Os caminhos de `[(caminho, mês)]` cujo mês de emissão passou do
    prazo: mais de `retencao_meses` meses antes do mês de `hoje`. Mês
    desconhecido nunca vence; prazo None, nada vence."""
    if retencao_meses is None:
        return []
    atual = hoje.year * 12 + hoje.month
    saida = []
    for caminho, mes in arquivos_organizados:
        if not _MES.match(mes or ""):
            continue
        ano, m = int(mes[:4]), int(mes[5:])
        if atual - (ano * 12 + m) > retencao_meses:
            saida.append(caminho)
    return saida


def aviso_de_retencao(meses):
    """Texto de alerta quando o prazo escolhido é menor que o legal."""
    if meses is None or meses >= PRAZO_LEGAL:
        return None
    return ("Atenção: o prazo de guarda dos documentos fiscais é de 5 anos. "
            "Com %d meses, XMLs que a fiscalização ainda pode pedir serão "
            "apagados." % meses)
