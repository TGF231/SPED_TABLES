# -*- coding: utf-8 -*-
"""O arranjo das caixas da tela das ferramentas, sem Qt.

Decide quais caixas vão em cada linha, quantas colunas de cartões cada uma
tem e o tamanho do cartão: o maior que põe tudo na área sem rolar. A ordem
das caixas é a da entrada. A tela chama `arranjar` a cada redimensionamento.
"""

from dataclasses import dataclass
from itertools import combinations

# quanto pesa, no desempate, cada lugar vazio na grade de uma caixa
PESO_DO_LUGAR_VAZIO = 0.04


@dataclass(frozen=True)
class Caixa:
    itens: int           # quantidade de cartões
    largura_titulo: int  # o que o título pede, já com a margem da caixa


@dataclass(frozen=True)
class Medidas:
    entre_caixas: int
    entre_cartoes: int
    margem: int          # soma das margens laterais da caixa
    cabeca: int          # título + margens verticais da caixa
    max_linhas: int = 4


@dataclass(frozen=True)
class Arranjo:
    linhas: tuple        # ((indice_da_caixa, ...), ...)
    colunas: tuple       # colunas de cada caixa, pelo índice
    cartao: tuple        # (largura mínima, altura)
    altura: int          # altura total
    cabe: bool


@dataclass(frozen=True)
class _Linha:
    indices: tuple
    colunas: tuple       # na ordem de `indices`
    altura: int
    penalidade: float


def _largura_da_caixa(caixa, colunas, cartao, medidas):
    return max(caixa.largura_titulo,
               colunas * cartao + (colunas - 1) * medidas.entre_cartoes
               + medidas.margem)


def _linha(caixas, indices, largura, tamanho, medidas):
    """A linha com o menor número de fileiras de cartões que cabe na
    largura, ou None se nem com uma coluna por caixa ela couber."""
    for limite in range(1, max(1, *(caixas[i].itens for i in indices)) + 1):
        colunas = tuple(max(1, -(-caixas[i].itens // limite))
                        for i in indices)
        pedida = sum(_largura_da_caixa(caixas[i], c, tamanho[0], medidas)
                     for i, c in zip(indices, colunas))
        pedida += medidas.entre_caixas * (len(indices) - 1)
        if pedida <= largura:
            break
    else:
        return None
    fileiras = [-(-caixas[i].itens // c) for i, c in zip(indices, colunas)]
    mais_alta = max(fileiras)
    # as caixas da linha têm a altura da mais alta: o vazio vai até ela
    vazios = sum(c * mais_alta - caixas[i].itens
                 for i, c in zip(indices, colunas))
    return _Linha(
        indices, colunas,
        medidas.cabeca + mais_alta * tamanho[1]
        + (mais_alta - 1) * medidas.entre_cartoes,
        ((largura - pedida) / largura) ** 2 + PESO_DO_LUGAR_VAZIO * vazios)


def _particoes(total, max_linhas):
    """Toda divisão de `range(total)` em até `max_linhas` trechos contíguos."""
    for quantas in range(1, min(total, max_linhas) + 1):
        for cortes in combinations(range(1, total), quantas - 1):
            limites = (0,) + cortes + (total,)
            yield [tuple(range(a, b)) for a, b in zip(limites, limites[1:])]


def _altura(linhas, medidas):
    return (sum(linha.altura for linha in linhas)
            + medidas.entre_caixas * (len(linhas) - 1))


def _arranjo(linhas, tamanho, medidas, cabe):
    return Arranjo(tuple(linha.indices for linha in linhas),
                   tuple(c for linha in linhas for c in linha.colunas),
                   tamanho, _altura(linhas, medidas), cabe)


def _possiveis(caixas, largura, tamanho, medidas, max_linhas):
    """Os arranjos em que toda linha cabe na largura."""
    prontas = {}
    for particao in _particoes(len(caixas), max_linhas):
        for indices in particao:
            if indices not in prontas:
                prontas[indices] = _linha(caixas, indices, largura, tamanho,
                                          medidas)
        linhas = [prontas[indices] for indices in particao]
        if None not in linhas:
            yield linhas


def arranjar(caixas, largura, altura, tamanhos, medidas) -> Arranjo:
    """O arranjo das `caixas` na área `largura` × `altura`.

    `tamanhos` são os cartões `(largura, altura)`, do maior para o menor.
    Sem tamanho que caiba na altura, volta o menor cartão no arranjo mais
    baixo, com `cabe=False` (a tela rola)."""
    menor = tamanhos[-1]
    if not caixas:
        return Arranjo((), (), tamanhos[0], 0, True)
    if any(_largura_da_caixa(c, 1, menor[0], medidas) > largura
           for c in caixas):
        linhas = [_Linha((i,), (1,),
                         medidas.cabeca + max(1, c.itens) * menor[1]
                         + (max(1, c.itens) - 1) * medidas.entre_cartoes, 0.0)
                  for i, c in enumerate(caixas)]
        return _arranjo(linhas, menor, medidas, False)
    for tamanho in tamanhos:
        cabem = [linhas for linhas in _possiveis(
            caixas, largura, tamanho, medidas, medidas.max_linhas)
            if _altura(linhas, medidas) <= altura]
        if cabem:
            melhor = min(cabem, key=lambda ls: sum(
                linha.penalidade for linha in ls))
            return _arranjo(melhor, tamanho, medidas, True)
    mais_baixo = min(
        _possiveis(caixas, largura, menor, medidas, len(caixas)),
        key=lambda ls: (_altura(ls, medidas),
                        sum(linha.penalidade for linha in ls)))
    return _arranjo(mais_baixo, menor, medidas, False)
