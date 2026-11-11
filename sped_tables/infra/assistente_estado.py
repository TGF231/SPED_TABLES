# -*- coding: utf-8 -*-
"""O que o assistente lembra de cada empresa, leiaute e período.

O estado das etapas sai do próprio arquivo (o diagnóstico, as alterações
pendentes, a versão validada). O que não sai de lugar nenhum é a **decisão
da pessoa**: a etapa que ela pulou e o motivo. Isso fica em
`assistente/<CNPJ>_<LEIAUTE>_<AAAAMM>.json`, na pasta de dados, e vale para
qualquer arquivo da mesma chave — reabrir o programa não esquece o pulo.
"""

import os
import time

from sped_tables.infra import dados


def caminho(cnpj, layout, periodo):
    return os.path.join(dados.pasta_dados(), "assistente",
                        "%s_%s_%s.json" % (cnpj, layout, periodo))


def _ler(cnpj, layout, periodo):
    # ilegível vai para `.corrompido-<data>` com aviso, como todo JSON do
    # usuário, e o assistente recomeça sem pulos
    return dados.ler_json_do_usuario(caminho(cnpj, layout, periodo),
                                     dict) or {}


def pulados(cnpj, layout, periodo):
    """`{etapa: motivo}` das etapas puladas desta chave."""
    bruto = _ler(cnpj, layout, periodo).get("pulados")
    if not isinstance(bruto, dict):
        return {}
    return {etapa: v["motivo"] for etapa, v in bruto.items()
            if isinstance(v, dict) and v.get("motivo")}


def pular(cnpj, layout, periodo, etapa, motivo):
    """Registra o pulo da etapa com o motivo e a data; motivo vazio desfaz
    o pulo."""
    estado = _ler(cnpj, layout, periodo)
    marcados = estado.get("pulados")
    if not isinstance(marcados, dict):
        marcados = estado["pulados"] = {}
    motivo = (motivo or "").strip()
    if motivo:
        marcados[etapa] = {"motivo": motivo,
                           "em": time.strftime("%Y-%m-%d %H:%M:%S")}
    else:
        marcados.pop(etapa, None)
    destino = caminho(cnpj, layout, periodo)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    dados.gravar_json(destino, estado)
