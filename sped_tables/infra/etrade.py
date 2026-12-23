# -*- coding: utf-8 -*-
"""O `ArqID.txt` do E-Trade: o JSON em que o ERP guarda a conexão do banco
deste computador (`DataSource` = servidor\\instância, `User`, `Password`).

É dali que sai a conexão pronta para o SPED Tables ler o cadastro de
produtos, sem a pessoa digitar servidor e senha. O arquivo só é **lido**;
a senha vai para a conexão do programa, que a guarda cifrada (`segredos`).
"""

import json

from sped_tables.infra import config


class ArqIDInvalido(Exception):
    """O arquivo existe e não dá para usar."""


def ler_arqid(caminho=None):
    """`{"servidor", "usuario", "senha"}` do ArqID, ou None se o arquivo não
    existe (o E-Trade não está instalado aqui). `ArqIDInvalido` quando ele
    existe e não serve: JSON quebrado, sem servidor, ou com a senha
    cifrada pelo E-Trade — essa o programa não sabe abrir."""
    caminho = caminho or config.arqid_etrade()
    try:
        with open(caminho, "rb") as fh:
            bruto = fh.read()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise ArqIDInvalido("Não foi possível ler %s: %s" % (caminho, exc))
    texto = None
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            texto = bruto.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    try:
        d = json.loads(texto)
    except ValueError as exc:
        raise ArqIDInvalido("%s não é um ArqID válido (%s)." % (caminho, exc))
    if not isinstance(d, dict) or not str(d.get("DataSource") or "").strip():
        raise ArqIDInvalido("%s não informa o servidor (DataSource)."
                            % caminho)
    if str(d.get("PasswordEncrypted") or "").strip():
        raise ArqIDInvalido(
            "A senha em %s está cifrada pelo E-Trade: informe a senha do "
            "banco à mão na conexão." % caminho)
    return {"servidor": str(d["DataSource"]).strip(),
            "usuario": str(d.get("User") or "").strip(),
            "senha": str(d.get("Password") or "")}
