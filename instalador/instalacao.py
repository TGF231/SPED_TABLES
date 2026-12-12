# -*- coding: utf-8 -*-
"""Instalar, trocar de modo e preparar os dados — sem Qt.

Por usuário, sem administrador: `%LOCALAPPDATA%\\Programs\\SPED Tables`,
atalho na área de trabalho e entrada de desinstalação no `HKCU`. Na pasta
ficam só o executável do modo, o `instalacao.json` (que o programa lê:
`sped_tables.infra.dados.instalacao`) e uma cópia do instalador — é ela
que *Modo de execução…* reabre.

**Nunca pela metade.** Tudo é copiado primeiro para `<destino>\\.novo`; só
então cada arquivo troca de lugar (`os.replace`), o executável antes e o
`instalacao.json` por último. Falhou a cópia, o destino não foi tocado;
falhou a troca do executável (o programa aberto), o `instalacao.json`
continua apontando o modo antigo, cujo executável ainda está lá. Os dados
ficam na pasta de dados e nenhuma operação daqui os apaga.
"""

import json
import os
import shutil
import sys
import time
from dataclasses import dataclass, field

NOMES = {
    "quick": "SPED Tables Quick.exe",
    "companion": "SPED Tables Companion.exe",
    "full": "SPED Tables Full.exe",
}
INSTALACAO = "instalacao.json"
INSTALADOR = "instalador.exe"
ATALHO = "SPED Tables"
CHAVE_DESINSTALACAO = (r"Software\Microsoft\Windows\CurrentVersion"
                       r"\Uninstall\SPED Tables")


class InstalacaoFalhou(Exception):
    """A mensagem já é para a pessoa."""


@dataclass
class Resultado:
    destino: str
    executavel: str
    modo: str
    pasta_dados: str
    # o executável do modo anterior que não saiu (estava aberto)
    sobrou: list = field(default_factory=list)


def destino_padrao():
    raiz = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(raiz, "Programs", "SPED Tables")


def dados_padrao():
    raiz = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(raiz, "SPED Tables")


# tudo o que o instalador põe na pasta — e só isso a desinstalação apaga
ARQUIVOS_DA_INSTALACAO = (*NOMES.values(), INSTALACAO, INSTALADOR, ".novo")


def ler(destino):
    """O `instalacao.json` da pasta, ou None."""
    try:
        with open(os.path.join(destino, INSTALACAO), encoding="utf-8") as fh:
            bruto = json.load(fh)
    except (OSError, ValueError):
        return None
    return bruto if isinstance(bruto, dict) else None


def _trocar(origem, destino):
    os.replace(origem, destino)


def _trocar_esperando(origem, destino, esperar):
    """O programa recém-fechado pode segurar o executável por um instante
    (trocar de modo pelo próprio programa)."""
    limite = time.monotonic() + esperar
    while True:
        try:
            _trocar(origem, destino)
            return
        except PermissionError:
            if time.monotonic() >= limite:
                raise
            time.sleep(0.5)


def _mesmo_arquivo(a, b):
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def instalar(modo, destino, payload, atalho=True, pasta_dados=None,
             instalador=None, criar_atalho=None, registrar=None,
             esperar=15.0, versao=""):
    """Instala (ou atualiza, ou troca para) o executável do `modo` em
    `destino`. `payload` = `{modo: caminho do executável}`; `instalador`
    = o executável do instalador a copiar junto (o que está rodando, se
    None)."""
    if modo not in NOMES:
        raise InstalacaoFalhou("Modo desconhecido: %s" % modo)
    if (os.path.isdir(destino) and ler(destino) is None
            and set(os.listdir(destino)) - set(ARQUIVOS_DA_INSTALACAO)):
        raise InstalacaoFalhou(
            "A pasta %s já tem outros arquivos. Escolha uma pasta vazia (ou "
            "uma pasta \"SPED Tables\" nova)." % destino)
    pasta_dados = pasta_dados or dados_padrao()
    instalador = instalador or sys.executable
    novo = os.path.join(destino, ".novo")
    arquivos = [(payload[modo], NOMES[modo])]
    # o instalador que roda de dentro da pasta (trocar de modo) já está lá
    if not _mesmo_arquivo(instalador, os.path.join(destino, INSTALADOR)):
        arquivos.append((instalador, INSTALADOR))
    try:
        shutil.rmtree(novo, ignore_errors=True)
        os.makedirs(novo)
        for origem, nome in arquivos:
            shutil.copyfile(origem, os.path.join(novo, nome))
        with open(os.path.join(novo, INSTALACAO), "w",
                  encoding="utf-8") as fh:
            json.dump({"modo": modo, "pasta_dados": pasta_dados,
                       "instalador": INSTALADOR}, fh, ensure_ascii=False,
                      indent=2)
    except OSError as exc:
        shutil.rmtree(novo, ignore_errors=True)
        raise InstalacaoFalhou("Não foi possível copiar os arquivos: %s"
                               % exc) from None
    try:
        for _origem, nome in arquivos:
            _trocar_esperando(os.path.join(novo, nome),
                              os.path.join(destino, nome), esperar)
        _trocar(os.path.join(novo, INSTALACAO),
                os.path.join(destino, INSTALACAO))
    except OSError as exc:
        raise InstalacaoFalhou(
            "Não foi possível trocar os arquivos (o programa está aberto?): "
            "%s" % exc) from None
    finally:
        shutil.rmtree(novo, ignore_errors=True)
    sobrou = []
    for outro in NOMES.values():                # o executável de outro modo
        caminho = os.path.join(destino, outro)
        if outro != NOMES[modo] and os.path.lexists(caminho):
            try:
                os.remove(caminho)
            except OSError:
                sobrou.append(caminho)
    exe = os.path.join(destino, NOMES[modo])
    if atalho:
        (criar_atalho or _criar_atalho)(exe, ATALHO)
    desinstalar = '"%s" --desinstalar' % os.path.join(destino, INSTALADOR)
    (registrar or _registrar)({
        "DisplayName": "SPED Tables",
        "DisplayVersion": versao,
        "Publisher": "SPED Tables",
        "InstallLocation": destino,
        "DisplayIcon": exe,
        "UninstallString": desinstalar,
        "NoModify": 1,
        "NoRepair": 1,
    })
    return Resultado(destino, exe, modo, pasta_dados, sobrou)


def local_registrado():
    """A pasta da instalação que o registro do usuário conhece
    (`InstallLocation`), ou None: quem instalou numa pasta própria é
    atualizado lá, não ganha uma segunda instalação na pasta padrão."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            CHAVE_DESINSTALACAO) as chave:
            valor, _tipo = winreg.QueryValueEx(chave, "InstallLocation")
    except (ImportError, OSError):
        return None
    return str(valor) if valor else None


def trocar_modo(novo, destino, payload, **k):
    """Troca o executável instalado pelo do modo `novo`, mantendo a pasta
    de dados da instalação."""
    atual = ler(destino) or {}
    k.setdefault("pasta_dados", atual.get("pasta_dados"))
    return instalar(novo, destino, payload, **k)


def preparar_dados(pasta_dados, modo, empresa=None, organizacao=None):
    """Grava, antes do primeiro uso, o que a pessoa respondeu nas páginas:
    a empresa do Companion (com as fontes de XML) e a organização dos XMLs
    do Full. O que ficou para depois não é gravado — o programa oferece ao
    abrir."""
    from sped_tables.infra import cadastro, config
    anterior = os.environ.get("SPED_TABLES_DADOS")
    os.environ["SPED_TABLES_DADOS"] = pasta_dados
    try:
        os.makedirs(pasta_dados, exist_ok=True)
        if empresa is not None and modo == "companion":
            cadastro.definir_empresa_unica(empresa)
        if organizacao is not None and modo == "full":
            config.definir_organizacao_xml(organizacao)
    finally:
        if anterior is None:
            os.environ.pop("SPED_TABLES_DADOS", None)
        else:
            os.environ["SPED_TABLES_DADOS"] = anterior


# --------------------------------------------------- o que toca o Windows
def pasta_area_de_trabalho():
    return os.path.join(os.environ.get("USERPROFILE")
                        or os.path.expanduser("~"), "Desktop")


def _criar_atalho(alvo, nome):
    """Atalho `.lnk` na área de trabalho, pelo `WScript.Shell`."""
    import subprocess
    lnk = os.path.join(pasta_area_de_trabalho(), nome + ".lnk")
    script = ("$s = (New-Object -ComObject WScript.Shell).CreateShortcut("
              "$env:SPED_LNK); $s.TargetPath = $env:SPED_ALVO; "
              "$s.WorkingDirectory = $env:SPED_PASTA; $s.Save()")
    subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
        env=dict(os.environ, SPED_LNK=lnk, SPED_ALVO=alvo,
                 SPED_PASTA=os.path.dirname(alvo)),
        check=False, timeout=60, creationflags=0x08000000)


def _registrar(valores):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                          CHAVE_DESINSTALACAO) as chave:
        for nome, valor in valores.items():
            tipo = winreg.REG_DWORD if isinstance(valor, int) \
                else winreg.REG_SZ
            winreg.SetValueEx(chave, nome, 0, tipo, valor)
