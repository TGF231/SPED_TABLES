# -*- coding: utf-8 -*-
"""A consulta pública de CNPJ (BrasilAPI, com a Minha Receita de reserva):
sem rede nos testes — `abrir` é uma função falsa."""

import io
import json
import socket
import unittest
import urllib.error

from sped_tables.infra import consulta_cnpj as cc
from tests.fixtures_cnpj import CNPJ_PUBLICO, RESPOSTA


class _Resposta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def _ok(dados=RESPOSTA):
    return _Resposta(json.dumps(dados).encode("utf-8"))


def _http(codigo, url="https://x"):
    return urllib.error.HTTPError(url, codigo, "erro", {}, None)


class _Abrir:
    """Devolve (ou levanta) cada item de `respostas`, na ordem, e guarda os
    pedidos."""

    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.pedidos = []

    def __call__(self, pedido, timeout=None):
        self.pedidos.append(pedido)
        r = self.respostas.pop(0)
        if isinstance(r, BaseException):
            raise r
        return r


class TestConsulta(unittest.TestCase):
    def test_consulta_normaliza_a_resposta_da_fixture(self):
        dados = cc.consultar(CNPJ_PUBLICO, abrir=_Abrir(_ok()))
        self.assertEqual(dados, {
            "nome": "BANCO DO BRASIL SA", "uf": "DF", "cnae": "6422100",
            "cnae_descricao": "Bancos múltiplos, com carteira comercial",
            "simples": False, "regime": "real", "fonte": "BrasilAPI"})

    def test_consulta_nao_chama_a_rede_com_cnpj_invalido(self):
        abrir = _Abrir()
        with self.assertRaises(cc.ConsultaFalhou) as ctx:
            cc.consultar("11222333000182", abrir=abrir)
        self.assertIn("inválido", str(ctx.exception))
        self.assertEqual(abrir.pedidos, [])

    def test_resposta_incompleta_tenta_a_reserva(self):
        import http.client
        dados = cc.consultar(CNPJ_PUBLICO, abrir=_Abrir(
            http.client.IncompleteRead(b"{"), _ok()))
        self.assertEqual(dados["fonte"], "Minha Receita")

    def test_consulta_envia_so_o_cnpj(self):
        abrir = _Abrir(_ok())
        cc.consultar("00.000.000/0001-91", abrir=abrir)
        pedido = abrir.pedidos[0]
        self.assertEqual(pedido.full_url,
                         "https://brasilapi.com.br/api/cnpj/v1/00000000000191")
        self.assertEqual(dict(pedido.header_items()),
                         {"User-agent": "SPED-Tables",
                          "Accept": "application/json"})
        self.assertIsNone(pedido.data)

    def test_reserva_quando_a_primeira_falha(self):
        for falha in (_http(429), _http(503), socket.timeout("lento"),
                      urllib.error.URLError("sem rede"),
                      _Resposta(b"<html>")):
            with self.subTest(falha=repr(falha)):
                abrir = _Abrir(falha, _ok())
                dados = cc.consultar(CNPJ_PUBLICO, abrir=abrir)
                self.assertEqual(dados["fonte"], "Minha Receita")
                self.assertEqual(abrir.pedidos[1].full_url,
                                 "https://minhareceita.org/00000000000191")

    def test_cancelar_nao_pergunta_a_reserva(self):
        from sped_tables.infra.paralelo import Cancelado
        abrir = _Abrir(socket.timeout("lento"), _ok())
        with self.assertRaises(Cancelado):
            cc.consultar(CNPJ_PUBLICO, abrir=abrir,
                         cancelar=lambda: len(abrir.pedidos) > 0)
        self.assertEqual(len(abrir.pedidos), 1)

    def test_nao_encontrado_nao_pergunta_a_reserva(self):
        abrir = _Abrir(_http(404))
        with self.assertRaises(cc.ConsultaFalhou) as ctx:
            cc.consultar(CNPJ_PUBLICO, abrir=abrir)
        self.assertIn("não encontrado", str(ctx.exception))
        self.assertEqual(len(abrir.pedidos), 1)

    def test_consulta_traduz_timeout_429_e_json_ruim(self):
        textos = set()
        for falha in (socket.timeout("lento"), _http(429),
                      _Resposta(b"nao e json"),
                      urllib.error.URLError("sem rede")):
            with self.subTest(falha=repr(falha)):
                with self.assertRaises(cc.ConsultaFalhou) as ctx:
                    cc.consultar(CNPJ_PUBLICO, abrir=_Abrir(falha, falha
                                 if isinstance(falha, BaseException)
                                 else _Resposta(b"nao e json")))
                textos.add(str(ctx.exception))
        self.assertEqual(len(textos), 4)

    def test_simples_e_presumido(self):
        simples = dict(RESPOSTA, opcao_pelo_simples=True)
        self.assertEqual(cc.normalizar(simples)["regime"], "simples")
        presumido = dict(RESPOSTA, regime_tributario=[
            {"ano": 2016, "forma_de_tributacao": "LUCRO REAL"},
            {"ano": 2019, "forma_de_tributacao": "LUCRO PRESUMIDO"}])
        self.assertEqual(cc.normalizar(presumido)["regime"], "presumido")
        sem = dict(RESPOSTA, regime_tributario=None,
                   opcao_pelo_simples=None)
        self.assertIsNone(cc.normalizar(sem)["regime"])
        self.assertIsNone(cc.normalizar(sem)["simples"])


if __name__ == "__main__":
    unittest.main()
