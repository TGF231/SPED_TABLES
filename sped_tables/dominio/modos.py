# -*- coding: utf-8 -*-
"""Os modos de execução do programa.

O modo decide **acesso e escopo**, nunca regra fiscal: quais ações a janela
mostra, qual tela inicial monta e de onde vem a empresa da sessão.

* **Quick Support** — um arquivo, sem cadastro de empresa e sem assistente;
  as ferramentas ficam em botões na própria tela.
* **Companion** — instalado no cliente: uma empresa só, com as fontes de
  XML dela.
* **Full System** — várias empresas, a experiência completa. É o padrão e
  o comportamento de antes dos modos.

Sem Qt e sem disco: quem grava a escolha é `infra.config`.
"""

from dataclasses import dataclass

QUICK = "quick"
COMPANION = "companion"
FULL = "full"
PADRAO = FULL


@dataclass(frozen=True)
class Modo:
    id: str
    rotulo: str
    descricao: str
    empresas: str            # "nenhuma" | "uma" | "varias"
    tem_assistente: bool
    tem_acervo: bool         # lista de empresas e períodos arquivados

    @property
    def tem_cadastro(self):
        """Se o modo guarda empresas (`empresas.json`); o Quick Support
        não guarda: a empresa sai do arquivo aberto."""
        return self.empresas != "nenhuma"

    @property
    def tem_erp(self):
        """Se o modo fala com o banco do ERP (leitura de XMLs, cadastro,
        sistemas). O Quick Support não: vai sem drivers de banco e sem a
        configuração prévia que a ligação pede."""
        return self.empresas != "nenhuma"


MODOS = {
    QUICK: Modo(
        QUICK, "Quick Support",
        "Corrige, confere e apura um arquivo pontual, com as ferramentas em "
        "botões na tela. Sem cadastro de empresa e sem assistente.",
        "nenhuma", False, False),
    COMPANION: Modo(
        COMPANION, "Companion",
        "Acompanha uma empresa só, no computador dela: aponta onde ficam os "
        "XMLs (pastas ou banco) e segue os meses dessa empresa.",
        "uma", True, False),
    FULL: Modo(
        FULL, "Full System",
        "Apuração de várias empresas, com o histórico de todas, o cadastro "
        "completo e o assistente de correção.",
        "varias", True, True),
}


def por_id(id_):
    """O modo de `id_`; id ausente ou desconhecido cai no padrão."""
    return MODOS.get(id_) or MODOS[PADRAO]
