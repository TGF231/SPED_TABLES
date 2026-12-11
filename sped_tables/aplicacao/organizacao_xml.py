# -*- coding: utf-8 -*-
"""Organizar os XMLs da pasta de entrada e aplicar a retenção (Full System).

Quem decide para onde vai cada XML é `dominio.organizacao_xml`; aqui ele é
**movido com segurança**: copia para um `.tmp` ao lado do destino, confere
tamanho e SHA-256, troca pelo nome final e **só então** apaga a origem.
Qualquer falha no meio (disco cheio, rede, permissão) deixa a origem
intacta e o arquivo na lista dos não movidos.

* Destino que já existe com o **mesmo conteúdo**: a origem é uma cópia
  repetida e sai.
* Com **conteúdo diferente**: os dois ficam (o novo ganha ` (2)` no nome)
  e o caso é apontado em `conflitos`.

A retenção é em dois passos — `previa_retencao` lista, a pessoa confirma,
`aplicar_retencao` apaga **só o que a prévia listou** e só dentro da parte
organizada.
"""

import datetime
import hashlib
import os
import shutil
from dataclasses import dataclass, field

from sped_tables.dominio import organizacao_xml as org_mod
from sped_tables.dominio import xml_fiscal as xf
from sped_tables.infra import dados, paralelo


@dataclass
class Relatorio:
    movidos: int = 0
    repetidos: int = 0
    conflitos: list = field(default_factory=list)
    sem_empresa: int = 0
    nao_movidos: list = field(default_factory=list)

    def texto(self):
        partes = ["%d XML(s) organizado(s)" % self.movidos]
        if self.sem_empresa:
            partes.append("%d de empresa não cadastrada (em %s)"
                          % (self.sem_empresa, org_mod.SEM_EMPRESA))
        if self.repetidos:
            partes.append("%d cópia(s) repetida(s) removida(s) da entrada"
                          % self.repetidos)
        linhas = [", ".join(partes) + "."]
        if self.conflitos:
            linhas.append("\nMesmo nome com conteúdo diferente — os dois "
                          "foram guardados, confira:")
            linhas += ["• %s" % c for c in self.conflitos[:20]]
        if self.nao_movidos:
            linhas.append("\nFicaram na pasta de entrada:")
            linhas += ["• %s: %s" % (os.path.basename(c), m)
                       for c, m in self.nao_movidos[:20]]
            if len(self.nao_movidos) > 20:
                linhas.append("• … e mais %d" % (len(self.nao_movidos) - 20))
        return "\n".join(linhas)


def raiz_appdata():
    """A pasta organizada da estratégia `appdata`: `xmls` nos dados."""
    return dados.caminho("xmls")


def _soltos(org):
    """Os XMLs da pasta de entrada que ainda não estão organizados. Na
    estratégia `na_entrada` as pastas já organizadas nem são percorridas."""
    if not os.path.isdir(org.pasta_entrada):
        raise FileNotFoundError("a pasta de entrada não existe ou não está "
                                "acessível: %s" % org.pasta_entrada)
    saida = []
    for raiz, pastas, nomes in os.walk(org.pasta_entrada):
        pastas[:] = sorted(
            d for d in pastas
            if not org_mod.ja_organizado(os.path.join(raiz, d, "x"),
                                         org.raiz))
        saida += [os.path.join(raiz, n) for n in sorted(nomes)
                  if n.lower().endswith(".xml")]
    return saida


def esperando(org):
    """Quantos XMLs esperam na pasta de entrada (0 se ela não existe)."""
    try:
        return len(_soltos(org))
    except FileNotFoundError:
        return 0


def organizar(org, cnpjs, progresso=None, cancelar=None):
    """Organiza a pasta de entrada para as empresas `cnpjs` e devolve o
    `Relatorio`."""
    caminhos = _soltos(org)
    sondas = paralelo.em_lotes(xf.sondar_arquivos, caminhos,
                               cancelar=cancelar)
    movs, fora = org_mod.planejar(
        [(c, s, m) for c, (s, m) in zip(caminhos, sondas)], set(cnpjs), org)
    rel = Relatorio(nao_movidos=list(fora))
    for n, mov in enumerate(movs, 1):
        if cancelar is not None and cancelar():
            raise paralelo.Cancelado()
        _mover(mov, rel)
        if progresso is not None:
            progresso(n, len(movs))
    return rel


def _sha(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as fh:
        for bloco in iter(lambda: fh.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def _livre(destino):
    base, ext = os.path.splitext(destino)
    n = 2
    while os.path.exists("%s (%d)%s" % (base, n, ext)):
        n += 1
    return "%s (%d)%s" % (base, n, ext)


def _copiar_conferido(origem, destino, tamanho, sha):
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    tmp = destino + ".tmp"
    try:
        shutil.copyfile(origem, tmp)
        if os.path.getsize(tmp) != tamanho or _sha(tmp) != sha:
            raise OSError("a cópia não confere com o original")
        os.replace(tmp, destino)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def _mover(mov, rel):
    try:
        tamanho, sha = os.path.getsize(mov.origem), _sha(mov.origem)
        copiou = False
        for destino in mov.destinos:
            if os.path.exists(destino):
                if _sha(destino) == sha:
                    continue
                destino = _livre(destino)
                rel.conflitos.append(destino)
            _copiar_conferido(mov.origem, destino, tamanho, sha)
            copiou = True
        os.remove(mov.origem)
    except OSError as exc:
        rel.nao_movidos.append((mov.origem, str(exc)))
        return
    if not copiou:
        rel.repetidos += 1
        return
    rel.movidos += 1
    if mov.motivo == "sem empresa":
        rel.sem_empresa += 1


def organizados(org):
    """`[(caminho, mês)]` de tudo o que está na parte organizada."""
    saida = []
    if not os.path.isdir(org.raiz):
        return saida
    for dono in sorted(os.listdir(org.raiz)):
        pasta_dono = os.path.join(org.raiz, dono)
        if not os.path.isdir(pasta_dono) or not org_mod.ja_organizado(
                os.path.join(pasta_dono, "x"), org.raiz):
            continue
        for mes in sorted(os.listdir(pasta_dono)):
            pasta_mes = os.path.join(pasta_dono, mes)
            if not os.path.isdir(pasta_mes):
                continue
            for raiz, _p, nomes in os.walk(pasta_mes):
                saida += [(os.path.join(raiz, n), mes) for n in sorted(nomes)
                          if n.lower().endswith(".xml")]
    return saida


def previa_retencao(org, hoje=None):
    """Os XMLs organizados que já passaram do prazo de guarda."""
    return org_mod.vencidos(organizados(org), hoje or datetime.date.today(),
                            org.retencao_meses)


def aplicar_retencao(org, caminhos):
    """Apaga os `caminhos` (a prévia que a pessoa confirmou) e devolve
    quantos saíram. Só apaga o que está na parte organizada — um caminho
    de fora, mesmo listado, fica."""
    apagados = 0
    for caminho in caminhos:
        if not org_mod.ja_organizado(caminho, org.raiz) \
                or not os.path.isfile(caminho):
            continue
        try:
            os.remove(caminho)
            apagados += 1
        except OSError:
            pass
    return apagados
