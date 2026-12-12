# -*- coding: utf-8 -*-
"""Desinstalar: tira a pasta instalada, o atalho e a entrada do registro.
Os dados ficam, a menos que a pessoa peça o contrário."""

import os
import shutil

from instalador import instalacao


def desinstalar(destino, manter_dados=True, remover_atalho=None,
                desregistrar=None):
    """Devolve a lista do que não saiu (arquivo em uso).

    Só apaga o que o instalador pôs na pasta — os executáveis, o
    `instalacao.json`, o `instalador.exe` e a área `.novo` — e a pasta,
    se ficar vazia: a pessoa pode ter instalado numa pasta própria, com
    outros arquivos. Pasta sem `instalacao.json` não é desinstalada."""
    info = instalacao.ler(destino)
    if info is None:
        raise instalacao.InstalacaoFalhou(
            "%s não tem uma instalação do SPED Tables." % destino)
    pasta_dados = info.get("pasta_dados")
    sobrou = []

    def anotar(_funcao, caminho, _exc):
        sobrou.append(caminho)
    # o instalacao.json por último, e só se o resto saiu: é ele que deixa
    # desinstalar de novo o que ficou em uso
    nomes = [n for n in instalacao.ARQUIVOS_DA_INSTALACAO
             if n != instalacao.INSTALACAO]
    for nome in nomes + [instalacao.INSTALACAO]:
        if nome == instalacao.INSTALACAO and sobrou:
            break
        caminho = os.path.join(destino, nome)
        try:
            if os.path.isdir(caminho):
                shutil.rmtree(caminho, onexc=anotar)
            elif os.path.lexists(caminho):
                os.remove(caminho)
        except OSError:
            sobrou.append(caminho)
    try:
        os.rmdir(destino)                       # só se ficou vazia
    except OSError:
        pass
    if not sobrou:
        # com arquivo em uso, a entrada fica: dá para desinstalar de novo
        (remover_atalho or _remover_atalho)(instalacao.ATALHO)
        (desregistrar or _desregistrar)()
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
