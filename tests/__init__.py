# -*- coding: utf-8 -*-
"""Suíte de testes do SPED Tables.

Rodar da raiz do projeto, com o interpretador que tem o PyQt6:

    python -m unittest discover -s tests -t .

(ou `python -m pytest tests`, se o pytest estiver instalado — os testes são
`unittest` puro e o pytest os roda sem adaptação.)

Nada aqui depende de arquivo de cliente: os SPED de teste são montados pela
`fabrica`. Os testes contra arquivos reais ficam em `test_reais.py` e só rodam
quando `SPED_TABLES_ARQUIVOS_REAIS` aponta para uma pasta com eles — e essa
pasta nunca entra no git.
"""

import atexit
import faulthandler
import os
import shutil
import sys
import tempfile

# queda nativa (Qt, ctypes) sai com rastro em vez de um "exit 127" mudo
faulthandler.enable()

# a interface roda sem tela; precisa estar definido antes de o Qt carregar
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# cadastro de empresas e cópias de SPED que os testes gerarem vão para uma
# pasta temporária, nunca para a pasta de dados de verdade
# as pastas temporárias que ESTE processo criou somem quando ele termina:
# sem isso cada rodada da suíte deixava duas em %TEMP% (eram mais de mil)
_TEMPORARIAS = []


def _temporaria(prefixo):
    pasta = tempfile.mkdtemp(prefix=prefixo)
    _TEMPORARIAS.append(pasta)
    return pasta


@atexit.register
def _apagar_temporarias():
    for pasta in _TEMPORARIAS:
        shutil.rmtree(pasta, ignore_errors=True)


if not os.environ.get("SPED_TABLES_DADOS"):
    os.environ["SPED_TABLES_DADOS"] = _temporaria("sped_dados_")

# a suíte roda como o programa na máquina de quem não tem PVA: a pasta do
# PVA aponta para um diretório vazio e tudo vem da base de referência. A
# instalação de verdade fica guardada em PVA_REAL para o teste de
# equivalência, que confere que a base reproduz o PVA desta máquina.
from sped_tables.infra import config  # noqa: E402

_raiz = config.raiz_pva()
PVA_REAL = _raiz if any(os.path.isdir(config.pasta_pva(_l, _raiz))
                        for _l in config.PVAS) else None
os.environ[config.VARIAVEL] = _temporaria("sped_sem_pva_")
config.esquecer()

# as regras fiscais consultam as tabelas oficiais pela porta
# `dominio.referencias`; a suíte liga a mesma fonte que o programa: a base
# de referência compilada de `base/`. Teste que precisa de tabela própria
# troca a fonte e restaura.
from sped_tables.aplicacao import montagem  # noqa: E402

montagem.configurar()

# a saída dos testes tem acento; o console do Windows não é UTF-8 por padrão
for _fluxo in (sys.stdout, sys.stderr):
    try:
        _fluxo.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
