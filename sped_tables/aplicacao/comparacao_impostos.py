# -*- coding: utf-8 -*-
"""Caso de uso: o SPED do outro imposto do mesmo mês.

O ICMS/IPI e o Contribuições do mesmo estabelecimento e período são
casados no acervo pela **raiz do CNPJ** e pelo **C010** do Contribuições
(o ICMS/IPI é do estabelecimento, o Contribuições é da matriz).

O que foi corrigido em cada lado sai do **histórico de versões**: os fatos
da primeira versão importada contra os da **atual** — a versão cujo
conteúdo é o do arquivo no disco hoje, que nem sempre é a última da lista
(o ERP pode exportar de novo o arquivo da importação). Não há estado à parte —
a correção recusada continua aparecendo na comparação, e a já levada volta
como "já está".

O outro arquivo só é gravado se continua sendo a versão comparada
(mesmo SHA-256) e não está aberto: arquivo mudado por fora não é tocado.
"""

import os
from dataclasses import dataclass

from sped_tables.dominio import comparacao_impostos as ci
from sped_tables.dominio.sped_model import SpedDocument
from sped_tables.infra import arquivos, versoes

NOMES = {"ICMS": "ICMS/IPI", "CONTRIB": "PIS/COFINS"}


class OutroIndisponivel(Exception):
    """O outro arquivo não pode ser gravado agora (a mensagem diz por quê)."""


@dataclass
class Outro:
    cnpj: str             # do 0000 do outro arquivo
    layout: str
    periodo: str
    numero: int           # versão atual (a do conteúdo no disco)
    caminho_versao: str
    caminho_origem: str
    sha: str              # da versão atual
    estab: str            # CNPJ do estabelecimento comparado


def rotulo(layout_origem):
    """Ação registrada na versão do outro arquivo."""
    return "Correções do SPED %s" % NOMES.get(layout_origem, layout_origem)


def _c010s(caminho):
    """CNPJ dos C010 do arquivo, lidos das linhas, sem montar o documento."""
    out = []
    with open(caminho, "r", encoding="latin-1", newline="") as fh:
        for linha in fh:
            if linha.startswith("|C010|"):
                out.append(linha.split("|")[2].strip())
    return out


def _versoes_e_atual(cnpj, layout, periodo):
    """`(lista, atual)`: as versões com arquivo e a do conteúdo que o
    arquivo de origem tem hoje — a última quando ele mudou para algo que o
    histórico não tem (ou sumiu), e `levar` recusa por isso."""
    lista = [v for v in versoes.listar(cnpj, layout, periodo) if v["existe"]]
    if not lista:
        return lista, None
    origem = lista[-1].get("caminho_origem") or ""
    try:
        sha = versoes.sha256(origem) if os.path.isfile(origem) else ""
    except OSError:
        sha = ""
    atual = next((v for v in reversed(lista) if sha and
                  v.get("sha256") == sha), lista[-1])
    return lista, atual


def outros(cnpj, layout, periodo):
    """O SPED do outro imposto do mesmo período no acervo (`[Outro]`).

    Do ICMS/IPI: o Contribuições de mesma raiz que tem C010 deste CNPJ.
    Do Contribuições: cada ICMS/IPI de mesma raiz (um por estabelecimento).
    """
    if not cnpj or layout not in NOMES:
        return []
    alvo = "CONTRIB" if layout == "ICMS" else "ICMS"
    out = []
    for e in arquivos.carregar_indice():
        if (e.get("layout"), e.get("periodo")) != (alvo, periodo) \
                or (e.get("cnpj") or "")[:8] != cnpj[:8]:
            continue
        _lista, v = _versoes_e_atual(e["cnpj"], alvo, periodo)
        if v is None:
            continue
        if alvo == "CONTRIB":
            if cnpj not in _c010s(v["caminho"]):
                continue
            estab = cnpj
        else:
            estab = e["cnpj"]
        out.append(Outro(e["cnpj"], alvo, periodo, v["numero"],
                         v["caminho"], v.get("caminho_origem") or "",
                         v.get("sha256") or "", estab))
    return out


def _primeira_e_ultima(cnpj, layout, periodo):
    lista, atual = _versoes_e_atual(cnpj, layout, periodo)
    if len(lista) < 2:
        return None
    primeira = next((v for v in lista if v.get("origem") == "importacao"),
                    lista[0])
    if primeira["numero"] == atual["numero"]:
        return None
    return (SpedDocument.carregar(primeira["caminho"]),
            SpedDocument.carregar(atual["caminho"]))


def corrigidos(cnpj, layout, periodo, cnpj_estab):
    """Fatos alterados desde a importação (`frozenset` de
    `(secao, chave, campo)`), pela primeira versão importada que ainda tem
    arquivo contra a atual."""
    par = _primeira_e_ultima(cnpj, layout, periodo)
    if par is None:
        return frozenset()
    return ci.fatos_alterados(*(ci.fatos(d, cnpj_estab) for d in par))


def mudancas_desde_importacao(outro, cnpj_estab):
    """As correções do `outro` desde a importação dele, como `Mudanca`."""
    par = _primeira_e_ultima(outro.cnpj, outro.layout, outro.periodo)
    if par is None:
        return []
    return ci.mudancas(*(ci.fatos(d, cnpj_estab) for d in par))


def _mesmo(a, b):
    return bool(a and b) and os.path.normcase(os.path.abspath(a)) == \
        os.path.normcase(os.path.abspath(b))


def levar(outro, cnpj_estab, mudancas, caminho_aberto, rotulo_acao):
    """Aplica as mudanças no arquivo de origem do `outro` e o guarda como
    versão nova. Devolve a `Aplicacao`; sem nada a aplicar, não grava.

    Levanta `OutroIndisponivel` quando o arquivo sumiu, está aberto no
    programa ou mudou desde a versão comparada.
    """
    nome = "SPED %s" % NOMES.get(outro.layout, outro.layout)
    origem = outro.caminho_origem
    if not origem or not os.path.isfile(origem):
        raise OutroIndisponivel(
            "O %s não está mais em %s: abra-o no programa para levar as "
            "correções." % (nome, origem or "lugar nenhum"))
    if _mesmo(origem, caminho_aberto):
        raise OutroIndisponivel(
            "O %s está aberto no programa: as correções vão para ele "
            "quando for salvo e reaberto, ou pela comparação." % nome)
    if versoes.sha256(origem) != outro.sha:
        raise OutroIndisponivel(
            "O %s mudou desde a versão comparada (foi alterado fora "
            "do programa ou em outra janela). Nada foi gravado nele: abra-o "
            "no programa e compare." % nome)
    doc = SpedDocument.carregar(origem)
    res = ci.aplicar(doc, cnpj_estab, mudancas)
    if res.aplicadas:
        doc.salvar(origem)
        arquivos.arquivar(doc, origem, motivo="salvamento",
                          base=outro.numero, acoes=[rotulo_acao])
    return res
