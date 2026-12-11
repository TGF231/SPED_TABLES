# -*- coding: utf-8 -*-
"""A tela inicial de cada modo de execução.

`criar` é o único ponto em que a janela escolhe a tela: cada modo tem a sua
(Quick Support, Companion, Full System) e todas respondem a `recarregar()`.
Enquanto uma tela de modo não existe, o modo usa a do Full System — a de
antes dos modos. A do Quick Support é também o anfitrião de ferramentas da
janela (`comum.abrir_janela`)."""

from sped_tables.dominio import modos
from sped_tables.interface.telas.inicial import TelaInicial
from sped_tables.interface.telas.inicio_companion import InicioCompanion
from sped_tables.interface.telas.inicio_rapido import InicioRapido

CLASSES = {
    modos.QUICK: InicioRapido,
    modos.COMPANION: InicioCompanion,
    modos.FULL: TelaInicial,
}


def criar(modo, janela):
    """A tela inicial do `modo` (um `modos.Modo`), para a `janela`."""
    return CLASSES.get(modo.id, TelaInicial)(janela)
