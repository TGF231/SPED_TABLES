# -*- coding: utf-8 -*-
"""Versões do arquivo: cada conteúdo que passou pelo programa, por período.

    arquivos/
      11222333000181/
        ICMS_202608/
          versoes.json            lista das versões do período
          v0001.txt               cópia byte a byte do arquivo
          v0002.txt
          v0002.alteracoes.json   o que mudou da versão base para esta
      indice.json                 uma entrada por período (ver `arquivos`)

Uma versão nasce quando entra um conteúdo que o período ainda não tem — a
igualdade é pelo SHA-256 dos bytes. Pode ser uma **importação** (arquivo de
fora, como a exportação do ERP), um **salvamento** feito aqui ou uma
**restauração** (salvamento de uma versão anterior trazida de volta).

Por que: toda correção apaga o erro original, e correção sobre correção
forma uma cadeia de perda. As alterações de cada salvamento (campo, de,
para) ficam mesmo depois que a limpeza apaga o arquivo da versão.

Sem dependência de GUI.
"""

import hashlib
import os
import shutil
from datetime import datetime

from sped_tables.dominio import alteracoes as alt
from sped_tables.infra import dados

PASTA = "arquivos"
LISTA = "versoes.json"

ORIGENS = {
    "importacao": "importado",
    "salvamento": "salvo pelo sistema",
    "restauracao": "restauração",
}

SEM_BASE = "versão base sem arquivo (limpeza)"
MIGRADA = "anterior às versões"


def raiz():
    return os.path.join(dados.pasta_dados(), PASTA)


def pasta(cnpj, layout, periodo):
    return os.path.join(raiz(), cnpj, "%s_%s" % (layout or "SPED",
                                                 periodo or "sem_periodo"))


def caminho(cnpj, layout, periodo, numero):
    return os.path.join(pasta(cnpj, layout, periodo), "v%04d.txt" % numero)


def _caminho_alteracoes(cnpj, layout, periodo, numero):
    return os.path.join(pasta(cnpj, layout, periodo),
                        "v%04d.alteracoes.json" % numero)


def _caminho_lista(cnpj, layout, periodo):
    return os.path.join(pasta(cnpj, layout, periodo), LISTA)


def sha256(arquivo):
    h = hashlib.sha256()
    with open(arquivo, "rb") as fh:
        for bloco in iter(lambda: fh.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def _ler(cnpj, layout, periodo):
    return dados.ler_json_do_usuario(_caminho_lista(cnpj, layout, periodo),
                                     list) or []


def _gravar(cnpj, layout, periodo, lista):
    dados.gravar_json(_caminho_lista(cnpj, layout, periodo), lista)


def listar(cnpj, layout, periodo):
    """Versões do período, da mais antiga à mais recente, com `caminho` e
    `existe` (o arquivo da versão ainda está no disco)."""
    saida = []
    for v in _ler(cnpj, layout, periodo):
        v = dict(v)
        v["caminho"] = caminho(cnpj, layout, periodo, v["numero"])
        v["existe"] = os.path.isfile(v["caminho"])
        saida.append(v)
    return saida


def _agora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _nova(numero, origem, arquivo, sha, **extra):
    v = {
        "numero": numero,
        "origem": origem,
        "sha256": sha,
        "tamanho": os.path.getsize(arquivo),
        "registros": 0,
        "criada_em": _agora(),
        "caminho_origem": os.path.abspath(arquivo),
        "base": None,
        "restaurada": None,
        "acoes": [],
        "n_alteracoes": 0,
        "validada_em": None,
        "arquivo_removido": False,
        "observacao": "",
    }
    v.update(extra)
    return v


def registrar(arquivo, cnpj, layout, periodo, origem, registros=0,
              base=None, restaurada=None, acoes=(), observacao=""):
    """Guarda `arquivo` como versão do período. `(versao, nova)`.

    Conteúdo que o período já tem devolve a versão existente sem copiar
    nada. Com `base`, calcula as alterações da versão base para esta; base
    cujo arquivo a limpeza apagou fica sem alterações, com observação.
    """
    if origem not in ORIGENS:
        raise ValueError("origem de versão desconhecida: %s" % origem)
    lista = _ler(cnpj, layout, periodo)
    sha = sha256(arquivo)
    for v in lista:
        if v.get("sha256") == sha:
            return dict(v), False

    numero = max((v["numero"] for v in lista), default=0) + 1
    destino = caminho(cnpj, layout, periodo, numero)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    # origem == destino seria a cópia aberta do histórico; copyfile a
    # truncaria. (Com o hash conferido acima, só chega aqui por engano.)
    if os.path.abspath(arquivo) != os.path.abspath(destino):
        shutil.copyfile(arquivo, destino)

    mudancas = []
    if base is not None:
        cam_base = caminho(cnpj, layout, periodo, base)
        if os.path.isfile(cam_base):
            mudancas = alt.comparar(alt.linhas_de(cam_base),
                                    alt.linhas_de(destino), layout)
        else:
            observacao = observacao or SEM_BASE
    if mudancas:
        dados.gravar_json(_caminho_alteracoes(cnpj, layout, periodo, numero),
                          mudancas)

    v = _nova(numero, origem, arquivo, sha, registros=registros, base=base,
              restaurada=restaurada, acoes=list(acoes),
              n_alteracoes=len(mudancas), observacao=observacao)
    lista.append(v)
    _gravar(cnpj, layout, periodo, lista)
    return dict(v), True


def alteracoes(cnpj, layout, periodo, numero):
    """O que mudou da versão base para a versão `numero` (lista vazia quando
    não há base ou nada mudou)."""
    return dados.ler_json_do_usuario(
        _caminho_alteracoes(cnpj, layout, periodo, numero), list) or []


def migrar(cnpj, layout, periodo, arquivo_antigo, registros=0,
           caminho_origem=""):
    """A cópia do acervo antigo (uma por período) vira a versão 1.

    Copia antes, grava a lista e só então apaga o antigo: falha no meio
    deixa o antigo onde estava, e a migração roda de novo.
    """
    lista = _ler(cnpj, layout, periodo)
    if lista:
        return dict(lista[-1])
    destino = caminho(cnpj, layout, periodo, 1)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    shutil.copyfile(arquivo_antigo, destino)
    v = _nova(1, "importacao", arquivo_antigo, sha256(destino),
              registros=registros, observacao=MIGRADA,
              caminho_origem=caminho_origem or os.path.abspath(arquivo_antigo))
    _gravar(cnpj, layout, periodo, [v])
    os.remove(arquivo_antigo)
    return dict(v)
