# -*- coding: utf-8 -*-
"""A lista de SPEDs do Full System: uma linha por empresa × período, com
a situação de cada leiaute — versão, validada no PVA, alterações.

Puro: recebe o índice do acervo (`infra.arquivos.carregar_indice`) e o
resumo das versões (`infra.versoes.resumo_do_acervo`) e devolve linhas para
a tela filtrar e ordenar. "Não arquivado" quer dizer que o arquivo nunca
passou pelo programa — não que não foi entregue.
"""

from dataclasses import dataclass

from sped_tables.dominio.empresas import so_digitos

SITUACOES = (
    ("", "Todas"),
    ("validado", "Validadas"),
    ("nao_validado", "Não validadas"),
    ("alterado_depois", "Alteradas depois de validar"),
    ("so_icms", "Só ICMS/IPI"),
    ("so_contrib", "Só Contribuições"),
)


@dataclass(frozen=True)
class Celula:
    versao: int
    validada: bool
    alteracoes: int
    atualizado_em: str
    alterado_depois: bool = False


@dataclass(frozen=True)
class Linha:
    cnpj: str
    nome: str
    periodo: str
    icms: "Celula | None"
    contrib: "Celula | None"

    @property
    def celulas(self):
        return [c for c in (self.icms, self.contrib) if c is not None]

    @property
    def atualizado_em(self):
        return max((c.atualizado_em for c in self.celulas), default="")


def _celula(situacao):
    if not situacao:
        return None
    return Celula(int(situacao.get("versoes") or 0),
                  bool(situacao.get("validada")),
                  int(situacao.get("alteracoes") or 0),
                  situacao.get("ultima") or "",
                  bool(situacao.get("alterado_depois")))


def montar(indice, resumo, cadastradas=None):
    """Linhas por empresa (nome) e período (mais recente primeiro). Uma
    empresa de `cadastradas` (`{cnpj: nome}`) sem nada arquivado aparece
    numa linha sem período."""
    nomes = dict(cadastradas or {})
    grupos = {}
    for e in indice:
        cnpj, periodo = e.get("cnpj"), e.get("periodo", "")
        if not cnpj:
            continue
        if e.get("nome"):
            nomes[cnpj] = e["nome"]
        nomes.setdefault(cnpj, "")
        celula = _celula(resumo.get((cnpj, e.get("layout", ""), periodo)))
        if celula is None:
            celula = Celula(int(e.get("versoes") or 1), False, 0,
                            e.get("atualizado_em") or "")
        grupos.setdefault((cnpj, periodo), {})[e.get("layout")] = celula
    com_arquivo = {c for c, _p in grupos}
    for cnpj in nomes:
        if cnpj not in com_arquivo:
            grupos[(cnpj, "")] = {}
    ordem = sorted(grupos, key=lambda k: k[1], reverse=True)
    ordem.sort(key=lambda k: ((nomes.get(k[0]) or "").upper(), k[0]))
    return [Linha(cnpj, nomes.get(cnpj, ""), periodo,
                  grupos[(cnpj, periodo)].get("ICMS"),
                  grupos[(cnpj, periodo)].get("CONTRIB"))
            for cnpj, periodo in ordem]


def _situacao_bate(linha, situacao):
    cels = linha.celulas
    if situacao == "validado":
        return bool(cels) and all(c.validada for c in cels)
    if situacao == "nao_validado":
        return any(not c.validada for c in cels)
    if situacao == "alterado_depois":
        return any(c.alterado_depois for c in cels)
    if situacao == "so_icms":
        return linha.icms is not None and linha.contrib is None
    if situacao == "so_contrib":
        return linha.contrib is not None and linha.icms is None
    return True


def filtrar(linhas, texto="", situacao="", de="", ate=""):
    """Busca por nome ou CNPJ (com ou sem pontuação), situação e período
    `AAAAMM` de `de` a `ate` (inclusive; vazio = sem limite). Com período,
    linhas sem arquivo saem."""
    texto = (texto or "").strip().upper()
    digitos = so_digitos(texto)
    saida = []
    for l in linhas:
        if texto and texto not in l.nome.upper() and not (
                digitos and digitos in l.cnpj):
            continue
        if (de or ate) and not l.periodo:
            continue
        if de and l.periodo < de or ate and l.periodo > ate:
            continue
        if situacao and not _situacao_bate(l, situacao):
            continue
        saida.append(l)
    return saida


def totais(linhas):
    """Empresas, períodos com arquivo, validados (todos os leiautes do
    período validados) e pendentes (algum não validado)."""
    com_arquivo = [l for l in linhas if l.celulas]
    return {
        "empresas": len({l.cnpj for l in linhas}),
        "periodos": len(com_arquivo),
        "validados": sum(1 for l in com_arquivo
                         if all(c.validada for c in l.celulas)),
        "pendentes": sum(1 for l in com_arquivo
                         if any(not c.validada for c in l.celulas)),
    }
