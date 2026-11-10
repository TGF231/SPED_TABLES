# -*- coding: utf-8 -*-
"""O que mudou entre duas versões de um arquivo SPED.

Serve às versões do arquivo: cada salvamento guarda a lista do que mudou em
relação à versão de que partiu, e a comparação entre duas versões quaisquer
usa a mesma função — quem registra e quem compara são o mesmo código.

Compara **todos os campos de todos os registros**, linha a linha. Não é o
`comparacao_sped`, que casa documentos pela chave e olha só os campos
fiscais escolhidos para julgar o gerado contra o entregue.

As linhas são casadas pelo `difflib`: uma linha incluída no meio não faz
as seguintes parecerem alteradas. Dentro de um trecho trocado, linhas do
mesmo registro na mesma posição são comparadas campo a campo; o resto vira
inclusão e remoção.

Sem Qt e sem disco, salvo `linhas_de`, que só lê o texto.
"""

import difflib
from collections import Counter

from sped_tables.dominio.sped_layouts import campos


def linhas_de(caminho):
    """As linhas do arquivo, sem quebra de linha e sem linhas vazias.

    latin-1 aceita qualquer byte: aqui o que importa é comparar o que está
    gravado, não interpretar a acentuação.
    """
    with open(caminho, "r", encoding="latin-1", newline="") as fh:
        return [l for l in fh.read().splitlines() if l.strip()]


def _partes(linha):
    p = linha.split("|")
    return p[1:-1] if len(p) >= 2 else p


class _Nomes:
    """Nome de cada campo pelo leiaute, com cache por (registro, largura)."""

    def __init__(self, layout):
        self.layout = layout
        self._cache = {}

    def __call__(self, reg, n, i):
        nomes = self._cache.get((reg, n))
        if nomes is None:
            nomes = self._cache[(reg, n)] = campos(reg, self.layout, n)
        return nomes[i] if i < len(nomes) else "Campo %02d" % (i + 1)


def _campos_alterados(antes, depois, linha, nomes):
    a, d = _partes(antes), _partes(depois)
    reg = d[0] if d else ""
    n = max(len(a), len(d))
    saida = []
    for i in range(1, n):
        de = a[i] if i < len(a) else ""
        para = d[i] if i < len(d) else ""
        if de != para:
            saida.append({"tipo": "campo", "reg": reg, "linha": linha,
                          "campo": nomes(reg, n, i), "de": de, "para": para})
    return saida


def _reg(linha):
    p = _partes(linha)
    return p[0] if p else ""


def comparar(antes, depois, layout):
    """Lista do que mudou de `antes` para `depois` (listas de linhas).

    Cada item tem `tipo` ("campo", "incluido" ou "removido"), `reg` e
    `linha` (1-based; em `depois`, salvo no "removido", que é em `antes`).
    "campo" traz `campo`, `de` e `para`; os outros, `conteudo`.
    """
    nomes = _Nomes(layout)
    saida = []

    def incluido(j):
        saida.append({"tipo": "incluido", "reg": _reg(depois[j]),
                      "linha": j + 1, "conteudo": depois[j]})

    def removido(i):
        saida.append({"tipo": "removido", "reg": _reg(antes[i]),
                      "linha": i + 1, "conteudo": antes[i]})

    casador = difflib.SequenceMatcher(None, antes, depois, autojunk=False)
    for op, i1, i2, j1, j2 in casador.get_opcodes():
        if op == "equal":
            continue
        if op == "insert":
            for j in range(j1, j2):
                incluido(j)
            continue
        if op == "delete":
            for i in range(i1, i2):
                removido(i)
            continue
        # replace: mesma posição e mesmo registro → campo a campo
        for k in range(max(i2 - i1, j2 - j1)):
            i, j = i1 + k, j1 + k
            tem_a, tem_d = i < i2, j < j2
            if tem_a and tem_d and _reg(antes[i]) == _reg(depois[j]):
                saida.extend(_campos_alterados(antes[i], depois[j], j + 1,
                                               nomes))
            else:
                if tem_a:
                    removido(i)
                if tem_d:
                    incluido(j)
    return saida


def resumir(alteracoes):
    """`[(reg, campo, tipo, quantidade)]`, ordenado por registro e campo.

    Inclusões e remoções têm o campo vazio.
    """
    contagem = Counter((a.get("reg", ""), a.get("campo", ""), a["tipo"])
                       for a in alteracoes)
    return sorted((reg, campo, tipo, n)
                  for (reg, campo, tipo), n in contagem.items())
