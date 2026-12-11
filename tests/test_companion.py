# -*- coding: utf-8 -*-
"""Companion: uma empresa só, gravada no cadastro e no `companion_cnpj`."""

import os
import unittest
from unittest import mock

from sped_tables.aplicacao import sessao
from sped_tables.dominio import empresas as emp_mod
from sped_tables.infra import cadastro, config
from tests.fabrica import (CNPJ_TESTE, PastaTemporaria, contrib_basico,
                           icms_basico)


class TestEmpresaUnica(unittest.TestCase):
    def setUp(self):
        self._tmp = PastaTemporaria()
        self.p = self._tmp.__enter__()
        self._amb = mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": self.p})
        self._amb.start()

    def tearDown(self):
        self._amb.stop()
        self._tmp.__exit__(None, None, None)

    def test_empresa_unica_vazia_no_inicio(self):
        self.assertIsNone(cadastro.empresa_unica())

    def test_definir_empresa_unica_persiste(self):
        cadastro.definir_empresa_unica(emp_mod.Empresa(cnpj=CNPJ_TESTE,
                                                       nome="X"))
        self.assertEqual(config.ler()["companion_cnpj"], CNPJ_TESTE)
        self.assertEqual(cadastro.empresa_unica().nome, "X")

    def test_companion_com_cadastro_apagado_nao_quebra(self):
        config.gravar(companion_cnpj=CNPJ_TESTE)
        self.assertIsNone(cadastro.empresa_unica())

    def test_cnpj_do_caminho_nos_dois_leiautes(self):
        for montador in (icms_basico(), contrib_basico()):
            with self.subTest(leiaute=montador.layout):
                self.assertEqual(
                    sessao.cnpj_do_caminho(montador.gravar(self.p)),
                    CNPJ_TESTE)
        com_bom = os.path.join(self.p, "bom.txt")
        with open(icms_basico().gravar(self.p), "rb") as fh:
            bruto = fh.read()
        with open(com_bom, "wb") as fh:
            fh.write(b"\xef\xbb\xbf" + bruto)
        self.assertEqual(sessao.cnpj_do_caminho(com_bom), CNPJ_TESTE)
        vazio = os.path.join(self.p, "vazio.txt")
        open(vazio, "w").close()
        self.assertEqual(sessao.cnpj_do_caminho(vazio), "")


if __name__ == "__main__":
    unittest.main()
