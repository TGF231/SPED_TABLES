# -*- coding: utf-8 -*-
"""As fontes de XML de uma empresa: onde os XMLs dela ficam.

Uma fonte é uma **pasta** (as subpastas entram) ou uma **conexão do banco
do ERP** (pelo nome, a mesma de `sistemas_erp.json`). A empresa pode ter
várias e combinar os dois tipos; quem lê (`aplicacao.leitura_xml`) junta
tudo num lote só, sem repetir documento.

Sem disco: aqui só se decide o que é uma fonte válida e quando duas são a
mesma — a pasta vale pelo caminho normalizado do Windows (maiúsculas e
barra final não contam).
"""

import ntpath
from dataclasses import dataclass

TIPOS = ("pasta", "erp")


@dataclass(frozen=True)
class FonteXml:
    tipo: str          # "pasta" | "erp"
    destino: str       # caminho da pasta ou nome da conexão do ERP

    def chave(self):
        """O que decide que duas fontes são a mesma."""
        if self.tipo == "pasta":
            return (self.tipo,
                    ntpath.normcase(ntpath.normpath(self.destino)))
        return (self.tipo, self.destino.strip().casefold())

    def descricao(self):
        if self.tipo == "pasta":
            return "pasta %s" % self.destino
        return "banco do ERP (%s)" % self.destino


def de_item(item):
    """A `FonteXml` de um item gravado; `ValueError` com o item se não
    servir."""
    if isinstance(item, FonteXml):
        return item
    if not isinstance(item, dict):
        raise ValueError("Fonte de XML inválida: %r" % (item,))
    tipo = str(item.get("tipo") or "").strip()
    destino = str(item.get("destino") or "").strip()
    if tipo not in TIPOS:
        raise ValueError("Tipo de fonte de XML desconhecido: %r" % (tipo,))
    if not destino:
        raise ValueError("Fonte de XML sem pasta nem conexão: %r" % (item,))
    return FonteXml(tipo, destino)


def de_lista(lista):
    """As fontes da lista, na ordem e sem repetidas. Item inválido levanta
    `ValueError` (quem grava não pode guardar fonte que não serve)."""
    saida, vistas = [], set()
    for item in lista or ():
        fonte = de_item(item)
        if fonte.chave() in vistas:
            continue
        vistas.add(fonte.chave())
        saida.append(fonte)
    return saida


def para_lista(fontes):
    """O que se grava no cadastro: `[{"tipo", "destino"}]`."""
    return [{"tipo": f.tipo, "destino": f.destino} for f in de_lista(fontes)]


def validas(lista):
    """As fontes aproveitáveis de um cadastro lido do disco: o que não
    servir fica de fora em vez de derrubar o cadastro inteiro."""
    if not isinstance(lista, (list, tuple)):
        return []
    boas = []
    for item in lista:
        try:
            boas.append(de_item(item))
        except ValueError:
            continue
    return para_lista(boas)
