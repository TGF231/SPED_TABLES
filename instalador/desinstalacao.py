# -*- coding: utf-8 -*-
"""Desinstalar: tira a pasta instalada, o atalho e a entrada do registro.
Os dados ficam, a menos que a pessoa peça o contrário."""

import os
import shutil

from instalador import instalacao


def desinstalar(destino, manter_dados=True, remover_atalho=None,
                desregistrar=None):
    """Devolve a lista do que não saiu (arquivo em uso)."""
    info = instalacao.ler(destino) or {}
    pasta_dados = info.get("pasta_dados")
    (remover_atalho or _remover_atalho)(instalacao.ATALHO)
    (desregistrar or _desregistrar)()
    sobrou = []

    def anotar(_funcao, caminho, _exc):
        sobrou.append(caminho)
    shutil.rmtree(destino, onexc=anotar)
    if not manter_dados and pasta_dados:
        shutil.rmtree(pasta_dados, onexc=anotar)
    return sobrou


def _remover_atalho(nome):
    try:
        os.remove(os.path.join(instalacao.pasta_area_de_trabalho(),
                               nome + ".lnk"))
    except OSError:
        pass


def _desregistrar():
    import winreg
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER,
                         instalacao.CHAVE_DESINSTALACAO)
    except OSError:
        pass
