# -*- coding: utf-8 -*-
"""Respostas reais das consultas públicas de CNPJ, para os testes não
usarem a rede. Empresa pública (Banco do Brasil, CNPJ 00.000.000/0001-91),
consultada em 11/12/2026 na BrasilAPI e na Minha Receita — as duas
devolveram os mesmos campos. Só os campos que o programa lê e alguns
vizinhos: sem quadro de sócios, e-mail nem telefone."""

CNPJ_PUBLICO = "00000000000191"

RESPOSTA = {
    "cnpj": "00000000000191",
    "razao_social": "BANCO DO BRASIL SA",
    "nome_fantasia": "DIRECAO GERAL",
    "uf": "DF",
    "municipio": "BRASILIA",
    "codigo_municipio_ibge": 5300108,
    "cnae_fiscal": 6422100,
    "cnae_fiscal_descricao": "Bancos múltiplos, com carteira comercial",
    "descricao_situacao_cadastral": "ATIVA",
    "opcao_pelo_simples": False,
    "opcao_pelo_mei": False,
    "regime_tributario": [
        {"ano": 2016, "cnpj_da_scp": None,
         "forma_de_tributacao": "LUCRO REAL",
         "quantidade_de_escrituracoes": 1},
        {"ano": 2017, "cnpj_da_scp": None,
         "forma_de_tributacao": "LUCRO REAL",
         "quantidade_de_escrituracoes": 1},
    ],
}
