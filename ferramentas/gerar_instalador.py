# -*- coding: utf-8 -*-
"""Gera o instalador (`dist/SPED Tables Instalador.exe`) com os três
executáveis de modo fixo dentro.

    python ferramentas/gerar_executavel.py      # os três executáveis
    python ferramentas/gerar_instalador.py

Usa o mesmo ambiente mínimo do gerador dos executáveis (`.venv-exe`).
"""

import os
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "ferramentas"))
import gerar_executavel  # noqa: E402

SAIDA = os.path.join(RAIZ, "dist", "SPED Tables Instalador.exe")

if __name__ == "__main__":
    gerar_executavel.ambiente()
    subprocess.run([gerar_executavel.PYTHON, "-m", "PyInstaller",
                    "--noconfirm", "--clean", "Instalador.spec"],
                   check=True, cwd=RAIZ)
    print("instalador: %.1f MB" % (os.path.getsize(SAIDA) / 1e6))
