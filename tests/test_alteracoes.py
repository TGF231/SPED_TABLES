# -*- coding: utf-8 -*-
"""Alterações entre duas versões de um arquivo SPED."""

import unittest

from sped_tables.dominio import alteracoes
from sped_tables.dominio.sped_layouts import campos

BASE = [
    "|0000|017|0|01082026|31082026|EMPRESA TESTE|11222333000181|",
    "|0190|UN|UNIDADE|",
    "|C100|0|1|P1|55|00|1|123|chave|01082026|01082026|10,00|",
    "|C170|1|P1||1|UN|10,00|0|",
    "|C170|2|P2||1|UN|20,00|0|",
    "|9999|6|",
]


class TestComparar(unittest.TestCase):

    def test_iguais_sem_alteracao(self):
        self.assertEqual(alteracoes.comparar(BASE, list(BASE), "ICMS"), [])

    def test_campo_alterado(self):
        depois = list(BASE)
        depois[3] = "|C170|1|P1||1|UN|15,00|0|"
        r = alteracoes.comparar(BASE, depois, "ICMS")
        self.assertEqual(len(r), 1)
        a = r[0]
        self.assertEqual((a["tipo"], a["reg"], a["campo"], a["de"], a["para"],
                          a["linha"]),
                         ("campo", "C170", "VL_ITEM", "10,00", "15,00", 4))

    def test_inclusao_no_meio_nao_desloca(self):
        depois = BASE[:2] + ["|0190|KG|QUILO|"] + BASE[2:]
        r = alteracoes.comparar(BASE, depois, "ICMS")
        self.assertEqual(len(r), 1)
        self.assertEqual((r[0]["tipo"], r[0]["reg"], r[0]["linha"],
                          r[0]["conteudo"]),
                         ("incluido", "0190", 3, "|0190|KG|QUILO|"))

    def test_remocao(self):
        depois = BASE[:4] + BASE[5:]
        r = alteracoes.comparar(BASE, depois, "ICMS")
        self.assertEqual(len(r), 1)
        self.assertEqual((r[0]["tipo"], r[0]["linha"], r[0]["conteudo"]),
                         ("removido", 5, BASE[4]))

    def test_registro_trocado(self):
        depois = list(BASE)
        depois[1] = "|0150|P1|FORNECEDOR|"
        tipos = sorted(a["tipo"] for a in
                       alteracoes.comparar(BASE, depois, "ICMS"))
        self.assertEqual(tipos, ["incluido", "removido"])

    def test_campo_a_mais(self):
        depois = list(BASE)
        depois[1] = "|0190|UN|UNIDADE|X|"
        r = alteracoes.comparar(BASE, depois, "ICMS")
        self.assertEqual(len(r), 1)
        self.assertEqual((r[0]["de"], r[0]["para"]), ("", "X"))

    def test_sem_leiaute_usa_campo_nn(self):
        depois = list(BASE)
        depois[1] = "|0190|UN|UNIDADES|"
        r = alteracoes.comparar(BASE, depois, None)
        self.assertEqual(r[0]["campo"], campos("0190", None, 3)[2])

    def test_resumir_agrupa(self):
        depois = list(BASE)
        depois[3] = "|C170|1|P1||1|UN|15,00|0|"
        depois[4] = "|C170|2|P2||1|UN|25,00|0|"
        self.assertEqual(
            alteracoes.resumir(alteracoes.comparar(BASE, depois, "ICMS")),
            [("C170", "VL_ITEM", "campo", 2)])


if __name__ == "__main__":
    unittest.main()
