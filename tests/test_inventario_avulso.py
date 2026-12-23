# -*- coding: utf-8 -*-
"""Inventário de uma planilha avulsa — só código, quantidade e valor.

A unidade do H010 sai do 0200 do arquivo quando a planilha não a traz, e
item que nem a planilha nem o 0200 descrevem é recusado antes de mexer no
arquivo: sem descrição e unidade o 0200 nasceria em branco, e o PVA recusa.
"""

import unittest

from sped_tables.dominio.sped_model import ItensSemCadastro, SpedDocument
from tests.fabrica import PastaTemporaria, icms_basico


def _doc():
    with PastaTemporaria() as p:
        return SpedDocument.carregar(icms_basico().gravar(p))


def _h010(doc):
    i_cod, i_un = doc._ix("H010", "COD_ITEM"), doc._ix("H010", "UNID")
    return {r.valor(i_cod): r.valor(i_un) for r in doc.registros
            if r.reg == "H010"}


class TestInventarioAvulso(unittest.TestCase):

    def test_unidade_vem_do_0200(self):
        doc = _doc()
        res = doc.importar_inventario_h010(
            [{"cod_item": "P1", "qtd": "2", "vl_item": "20,00"},
             {"cod_item": "P2", "qtd": 3, "vl_unit": 4.5}], "31082026")
        self.assertEqual(res["itens"], 2)
        self.assertEqual(_h010(doc), {"P1": "UN", "P2": "UN"})

    def test_unidade_da_planilha_prevalece(self):
        doc = _doc()
        doc.importar_inventario_h010(
            [{"cod_item": "P1", "qtd": "2", "vl_item": "20", "unid": "CX"}],
            "31082026")
        self.assertEqual(_h010(doc), {"P1": "CX"})

    def test_item_sem_cadastro_recusa_sem_mexer(self):
        doc = _doc()
        antes = doc.gerar_texto()
        linhas = [{"cod_item": "P1", "qtd": "1", "vl_item": "1", "_linha": 2},
                  {"cod_item": "X9", "qtd": "1", "vl_item": "1", "_linha": 3},
                  {"cod_item": "X8", "qtd": "1", "vl_item": "1",
                   "descr_item": "SÓ DESCRIÇÃO", "_linha": 4}]
        with self.assertRaises(ItensSemCadastro) as ctx:
            doc.importar_inventario_h010(linhas, "31082026")
        self.assertEqual(ctx.exception.itens,
                         [(3, "X9", ["descrição", "unidade"]),
                          (4, "X8", ["unidade"])])
        self.assertIn("X9", str(ctx.exception))
        self.assertEqual(doc.gerar_texto(), antes)

    def test_item_novo_completo_entra(self):
        doc = _doc()
        res = doc.importar_inventario_h010(
            [{"cod_item": "N1", "qtd": "1", "vl_item": "5",
              "descr_item": "NOVO", "unid": "KG", "cod_ncm": "21069090"}],
            "31082026")
        self.assertEqual((res["novos_0200"], res["novos_0190"]), (1, 1))

    def test_conferencia_aponta_sem_cadastro(self):
        c = _doc().conferir_itens_inventario(
            [{"cod_item": "P1", "qtd": "1"}, {"cod_item": "X9", "qtd": "1"}])
        self.assertEqual(c["novos"], ["X9"])
        self.assertEqual(c["sem_cadastro"], ["X9"])


if __name__ == "__main__":
    unittest.main()
