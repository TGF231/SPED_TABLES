# -*- coding: utf-8 -*-
"""O que cada executável de modo fixo deixa de fora (Parte G do plano dos
modos). Lido pelo `SPED Tables.spec` como exclusão do PyInstaller, além da
lista comum dele.

O ganho de tamanho é modesto — o grosso é o Qt, comum aos três —, mas o
Quick Support, que não fala com o ERP nem consulta CNPJ, não leva os
drivers dos bancos nem o OpenSSL. As telas do programa vão em todos: a
janela as importa, e tirá-las quebraria o import, não o uso. O autoteste
de cada executável confere que o excluído não importa e que o programa
roda sem ele.
"""

MODOS = ("quick", "companion", "full")

# nome do executável de cada modo
NOMES = {
    "quick": "SPED Tables Quick",
    "companion": "SPED Tables Companion",
    "full": "SPED Tables Full",
}

# módulos do Python fora do executável, por modo
EXCLUIR = {
    "quick": ["firebirdsql", "pyodbc", "pymysql", "ssl", "_ssl",
              "_hashlib"],
    "companion": [],
    "full": [],
}

# DLLs fora do executável, por modo (prefixo do nome do arquivo)
DLLS_FORA = {
    "quick": ["libssl-", "libcrypto-"],
    "companion": [],
    "full": [],
}
