# -*- coding: utf-8 -*-
"""Mede o Diagnóstico sobre uma pasta de arquivos reais: quantos casos cada
verificação acusa, e em quantos arquivos.

    python ferramentas/medir_regras.py PASTA [--json saida.json]

Serve para comparar antes e depois de mexer numa regra. Lê cada `.txt` de SPED
da pasta (e das subpastas) uma vez por conteúdo — cópias do mesmo arquivo
contam uma vez só —, em 8 processos, e não grava nada na pasta.

A saída só tem contagens: nenhum nome de arquivo, CNPJ ou conteúdo. O arquivo
em que o diagnóstico falhou aparece pelo tipo da exceção e pelo ponto do
código, e a verificação interrompida, pelo nome. Sai com 1 quando houve
qualquer um dos dois.
"""

import argparse
import hashlib
import json
import logging
import os
import sys
import traceback
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from sped_tables.aplicacao import montagem  # noqa: E402
from sped_tables.dominio import diagnostico  # noqa: E402
from sped_tables.dominio.sped_model import SpedDocument  # noqa: E402

PROCESSOS = 8


class _Interrompidas(logging.Handler):
    """O diagnóstico registra a verificação que falhou e segue com as outras;
    aqui o nome dela é contado, em vez de sumir no log."""

    def __init__(self):
        super().__init__(logging.ERROR)
        self.nomes = []

    def emit(self, registro):
        self.nomes.append(str(registro.args[0]) if registro.args else "?")


def _preparar():
    """Roda uma vez em cada processo."""
    montagem.configurar()
    logging.getLogger("sped_tables").propagate = False


def _onde(exc):
    """`Tipo em arquivo.py:linha`, sem a mensagem — que pode citar o
    conteúdo do arquivo."""
    q = traceback.extract_tb(exc.__traceback__)[-1]
    return "%s em %s:%d" % (type(exc).__name__, os.path.basename(q.filename),
                            q.lineno)


def _medir(caminho):
    """`(leiaute, erro, interrompidas, [(tipo, gravidade, casos)])`."""
    log = logging.getLogger("sped_tables")
    interrompidas = _Interrompidas()
    log.addHandler(interrompidas)
    leiaute = "?"
    try:
        doc = SpedDocument.carregar(caminho)
        leiaute = doc.layout
        achados, _info = diagnostico.verificar(doc)
    except Exception as exc:                                # noqa: BLE001
        return leiaute, _onde(exc), interrompidas.nomes, []
    finally:
        log.removeHandler(interrompidas)
    casos = Counter()
    for a in achados:
        casos[(a.tipo, a.gravidade)] += a.quantidade
    return leiaute, "", interrompidas.nomes, [
        (tipo, grav, n) for (tipo, grav), n in casos.items()]


def distintos(pasta):
    """`(caminhos, lidos)`: um caminho por conteúdo (SHA-256) dos SPEDs da
    pasta, e quantos havia ao todo."""
    por_sha, lidos = {}, 0
    for raiz, _pastas, nomes in os.walk(pasta):
        for nome in sorted(nomes):
            if not nome.lower().endswith(".txt"):
                continue
            caminho = os.path.join(raiz, nome)
            with open(caminho, "rb") as fh:
                dados = fh.read()
            if not dados.removeprefix(b"\xef\xbb\xbf").startswith(b"|0000|"):
                continue
            lidos += 1
            por_sha.setdefault(hashlib.sha256(dados).hexdigest(), caminho)
    return [por_sha[k] for k in sorted(por_sha)], lidos


def medir(pasta):
    caminhos, lidos = distintos(pasta)
    with ProcessPoolExecutor(PROCESSOS, initializer=_preparar) as processos:
        respostas = list(processos.map(_medir, caminhos))
    casos, arquivos = Counter(), Counter()
    erros, interrompidas = Counter(), Counter()
    for leiaute, erro, nomes, achados in respostas:
        if erro:
            erros[(leiaute, erro)] += 1
        interrompidas.update((leiaute, n) for n in nomes)
        for tipo, gravidade, n in achados:
            casos[(leiaute, tipo, gravidade)] += n
            arquivos[(leiaute, tipo, gravidade)] += 1
    return {
        "lidos": lidos,
        "arquivos": dict(sorted(Counter(r[0] for r in respostas).items())),
        "erros": [[*k, n] for k, n in sorted(erros.items())],
        "interrompidas": [[*k, n] for k, n in sorted(interrompidas.items())],
        "achados": [[*k, n, arquivos[k]] for k, n in sorted(casos.items())],
    }


def imprimir(res):
    por_leiaute = res["arquivos"]
    print("%d arquivo(s) distinto(s) em %d lido(s): %s"
          % (sum(por_leiaute.values()), res["lidos"],
             ", ".join("%s %d" % par for par in por_leiaute.items())))
    print("%d arquivo(s) em que o diagnóstico falhou"
          % sum(e[-1] for e in res["erros"]))
    for leiaute, erro, n in res["erros"]:
        print("  %s  %s: %d" % (leiaute, erro, n))
    print("%d verificação(ões) interrompida(s)"
          % sum(i[-1] for i in res["interrompidas"]))
    for leiaute, nome, n in res["interrompidas"]:
        print("  %s  %s: %d" % (leiaute, nome, n))
    linha = "%-8s %-36s %-9s %9s %9s"
    print("\n" + linha % ("leiaute", "tipo do achado", "gravidade", "casos",
                          "arquivos"))
    for achado in res["achados"]:
        print(linha % tuple(achado))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("pasta")
    ap.add_argument("--json", metavar="SAIDA",
                    help="grava as contagens também em JSON")
    args = ap.parse_args()
    if not os.path.isdir(args.pasta):
        ap.error("a pasta não existe")
    res = medir(args.pasta)
    if not res["lidos"]:
        ap.error("nenhum SPED na pasta")
    imprimir(res)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
    return 1 if res["erros"] or res["interrompidas"] else 0


if __name__ == "__main__":
    sys.exit(main())
