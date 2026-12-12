# -*- coding: utf-8 -*-
"""Consulta pública de CNPJ para o cadastro rápido de empresa.

A **BrasilAPI** responde primeiro e a **Minha Receita** fica de reserva: as
duas servem a base pública da Receita Federal no mesmo formato (conferido
em 11/12/2026 com o mesmo CNPJ), gratuitas e sem chave — não há conta nem
plano que possa gerar cobrança. Nenhuma das duas promete disponibilidade,
e por isso a reserva: tempo esgotado, falta de rede, limite de uso (429),
erro do servidor ou resposta ilegível na primeira fazem perguntar à
segunda. CNPJ **não encontrado** (404) não pergunta de novo — a base é a
mesma.

Privacidade: a consulta só roda no clique da pessoa e envia **só o CNPJ**,
na URL, com um `User-Agent` genérico. Os dados chegam alguns dias depois de
a Receita publicar a base: o formulário continua editável para conferir.
"""

import http.client
import json
import socket
import urllib.error
import urllib.request

from sped_tables.dominio import empresas

PROVEDORES = (
    ("BrasilAPI", "https://brasilapi.com.br/api/cnpj/v1/%s"),
    ("Minha Receita", "https://minhareceita.org/%s"),
)
AGENTE = "SPED-Tables"

_REGIMES = {"LUCRO REAL": "real", "LUCRO PRESUMIDO": "presumido"}


class ConsultaFalhou(Exception):
    """A consulta não deu resultado; a mensagem já é para a pessoa."""


class _Tentar(Exception):
    """Falha que a reserva pode resolver."""


def normalizar(bruto):
    """O que o cadastro usa, da resposta da BrasilAPI ou da Minha Receita:
    `nome`, `uf`, `cnae`, `cnae_descricao`, `simples` (True/False/None) e
    `regime` federal sugerido (`simples`, `real`, `presumido` ou None)."""
    simples = bruto.get("opcao_pelo_simples")
    simples = simples if isinstance(simples, bool) else None
    regime = "simples" if simples else None
    if regime is None:
        anos = [r for r in (bruto.get("regime_tributario") or [])
                if isinstance(r, dict) and r.get("forma_de_tributacao")]
        if anos:
            ultimo = max(anos, key=lambda r: r.get("ano") or 0)
            regime = _REGIMES.get(
                str(ultimo["forma_de_tributacao"]).strip().upper())
    cnae = bruto.get("cnae_fiscal")
    return {
        "nome": str(bruto.get("razao_social") or "").strip(),
        "uf": str(bruto.get("uf") or "").strip().upper(),
        "cnae": str(cnae) if cnae not in (None, "") else "",
        "cnae_descricao": str(bruto.get("cnae_fiscal_descricao") or ""),
        "simples": simples,
        "regime": regime,
    }


def consultar(cnpj, timeout=8.0, abrir=None, cancelar=None):
    """Os dados do CNPJ (`normalizar`, mais a `fonte`), ou `ConsultaFalhou`
    com o motivo. CNPJ com dígito verificador errado nem sai da máquina.
    `cancelar()` verdadeiro entre um provedor e outro levanta `Cancelado`
    (o pedido em curso não se interrompe: espera no máximo `timeout`)."""
    from sped_tables.infra.paralelo import Cancelado
    cnpj = "".join(c for c in str(cnpj or "") if c.isdigit())
    if not empresas.cnpj_valido(cnpj):
        raise ConsultaFalhou("CNPJ inválido: confira os dígitos.")
    if abrir is None:
        try:
            import ssl                                   # noqa: F401
        except ImportError:
            raise ConsultaFalhou(
                "A consulta de CNPJ não está disponível nesta versão do "
                "programa. Preencha o cadastro à mão.") from None
        abrir = urllib.request.urlopen
    motivo = ""
    for nome, url in PROVEDORES:
        if cancelar is not None and cancelar():
            raise Cancelado()
        pedido = urllib.request.Request(
            url % cnpj, headers={"User-Agent": AGENTE,
                                 "Accept": "application/json"})
        try:
            dados = _pedir(abrir, pedido, timeout)
        except _Tentar as exc:
            motivo = str(exc)
            continue
        dados = normalizar(dados)
        if not dados["nome"]:
            motivo = "a resposta veio sem a razão social"
            continue
        dados["fonte"] = nome
        return dados
    raise ConsultaFalhou("Não foi possível consultar o CNPJ (BrasilAPI e "
                         "Minha Receita): %s. Preencha à mão ou tente mais "
                         "tarde." % motivo)


def _pedir(abrir, pedido, timeout):
    try:
        with abrir(pedido, timeout=timeout) as resposta:
            corpo = resposta.read()
    except urllib.error.HTTPError as exc:
        exc.close()                         # a resposta de erro tem conexão
        if exc.code == 404:
            raise ConsultaFalhou(
                "CNPJ não encontrado na base pública da Receita Federal."
            ) from None
        if exc.code == 429:
            raise _Tentar("limite de consultas atingido") from None
        raise _Tentar("o serviço respondeu com erro %d" % exc.code) from None
    except (socket.timeout, TimeoutError):
        raise _Tentar("tempo esgotado") from None
    except (urllib.error.URLError, OSError):
        raise _Tentar("sem conexão com a internet") from None
    except http.client.HTTPException:
        raise _Tentar("a resposta veio incompleta") from None
    try:
        dados = json.loads(corpo.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise _Tentar("resposta ilegível") from None
    if not isinstance(dados, dict):
        raise _Tentar("resposta ilegível")
    return dados
