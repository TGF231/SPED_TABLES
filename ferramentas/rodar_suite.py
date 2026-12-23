# -*- coding: utf-8 -*-
"""A suíte repartida em processos, para a rodada do dia a dia.

    python ferramentas/rodar_suite.py                      # a suíte inteira
    python ferramentas/rodar_suite.py tests.test_arranjo   # só esses módulos

Num processo só (`python -m unittest discover`) a suíte leva uns 2 minutos e
meio; repartida, pouco mais de 1.
O `test_interface`, o módulo mais lento, é repartido teste a teste; os demais
vão inteiros. Sai com 1 se algum processo falhar, mostrando o fim da saída
dele.
"""

import glob
import os
import re
import subprocess
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LENTO = "tests.test_interface"
PARTES_DO_LENTO = 5
PARTES_DOS_DEMAIS = 3


def _ids(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _ids(item)
        else:
            yield item.id()


def _modulos():
    """Os módulos de `tests/`, do menor ao maior: o revezamento entre os
    processos deixa as partes parecidas."""
    arquivos = sorted(glob.glob(os.path.join(RAIZ, "tests", "test_*.py")),
                      key=os.path.getsize)
    return ["tests." + os.path.basename(a)[:-3] for a in arquivos]


def _partes(modulos):
    grupos = []
    if LENTO in modulos:
        ids = list(_ids(unittest.defaultTestLoader.loadTestsFromName(LENTO)))
        grupos += [ids[k::PARTES_DO_LENTO] for k in range(PARTES_DO_LENTO)]
    demais = [m for m in modulos if m != LENTO]
    grupos += [demais[k::PARTES_DOS_DEMAIS] for k in range(PARTES_DOS_DEMAIS)]
    return [g for g in grupos if g]


def _rodar(grupo):
    return subprocess.run(
        [sys.executable, "-m", "unittest", *grupo], cwd=RAIZ,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        encoding="utf-8", errors="replace")


def main(argumentos):
    os.chdir(RAIZ)
    sys.path.insert(0, RAIZ)
    inicio = time.time()
    grupos = _partes(argumentos or _modulos())
    with ThreadPoolExecutor(len(grupos)) as fila:
        resultados = list(fila.map(_rodar, grupos))
    total = pulados = 0
    for r in resultados:
        rodados = re.search(r"^Ran (\d+) test", r.stdout, re.M)
        total += int(rodados.group(1)) if rodados else 0
        pulo = re.search(r"skipped=(\d+)", r.stdout)
        pulados += int(pulo.group(1)) if pulo else 0
    falhas = [r for r in resultados if r.returncode]
    for r in falhas:
        print("=" * 70)
        print(r.stdout[-6000:])
    print("%d testes, %d pulados, %.0f s: %s"
          % (total, pulados, time.time() - inicio,
             "FALHOU" if falhas else "OK"))
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
