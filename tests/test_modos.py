# -*- coding: utf-8 -*-
"""Os três modos de execução: o dado, a configuração gravada e o que a
janela mostra em cada um."""

import os
import unittest

from sped_tables.dominio import modos
from sped_tables.infra import config
from tests.fabrica import PastaTemporaria


class _ModoLimpo(unittest.TestCase):
    """Dados em pasta temporária e sem variável de modo herdada."""

    def setUp(self):
        self._pasta = PastaTemporaria()
        self._anterior = {k: os.environ.get(k)
                          for k in ("SPED_TABLES_DADOS", "SPED_TABLES_MODO")}
        os.environ["SPED_TABLES_DADOS"] = self._pasta.__enter__()
        os.environ.pop("SPED_TABLES_MODO", None)

    def tearDown(self):
        for k, v in self._anterior.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self._pasta.__exit__(None, None, None)


class TestModoComoDado(unittest.TestCase):
    def test_tres_modos_e_o_padrao_e_full(self):
        self.assertEqual(set(modos.MODOS),
                         {modos.QUICK, modos.COMPANION, modos.FULL})
        self.assertEqual(modos.PADRAO, modos.FULL)

    def test_quick_nao_tem_assistente_nem_empresa(self):
        q = modos.por_id("quick")
        self.assertFalse(q.tem_assistente)
        self.assertEqual(q.empresas, "nenhuma")
        self.assertFalse(q.tem_acervo)

    def test_companion_e_full(self):
        self.assertEqual(modos.por_id("companion").empresas, "uma")
        self.assertEqual(modos.por_id("full").empresas, "varias")
        self.assertTrue(modos.por_id("full").tem_assistente)

    def test_modo_desconhecido_cai_no_full(self):
        self.assertEqual(modos.por_id("xyz").id, modos.FULL)
        self.assertEqual(modos.por_id(None).id, modos.FULL)


class TestModoGravado(_ModoLimpo):
    def test_sem_nada_gravado_e_none(self):
        self.assertIsNone(config.modo())

    def test_config_grava_e_le_o_modo(self):
        config.definir_modo("companion")
        self.assertEqual(config.modo(), "companion")

    def test_variavel_de_ambiente_vence_o_gravado(self):
        config.definir_modo("companion")
        os.environ["SPED_TABLES_MODO"] = "quick"
        self.assertEqual(config.modo(), "quick")

    def test_definir_modo_recusa_id_invalido(self):
        with self.assertRaises(ValueError):
            config.definir_modo("xyz")
        self.assertIsNone(config.modo())

    def test_valor_gravado_invalido_vira_none_sem_apagar_o_arquivo(self):
        config.gravar(modo="lixo", raiz_pva="X")
        self.assertIsNone(config.modo())
        self.assertEqual(config.ler().get("raiz_pva"), "X")


if __name__ == "__main__":
    unittest.main()
