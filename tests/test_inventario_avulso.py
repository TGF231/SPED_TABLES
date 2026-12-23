# -*- coding: utf-8 -*-
"""Inventário de uma planilha avulsa — só código, quantidade e valor.

A unidade do H010 sai do 0200 do arquivo quando a planilha não a traz, e
item que nem a planilha nem o 0200 descrevem é recusado antes de mexer no
arquivo: sem descrição e unidade o 0200 nasceria em branco, e o PVA recusa.
"""

import unittest
from unittest import mock

from sped_tables.dominio import validacao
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

    def _codigos(self, doc, tipo):
        i = doc._ix(tipo, "COD_ITEM")
        return [r.valor(i) for r in doc.registros if r.reg == tipo]

    def test_sem_saldo_nao_entra_e_o_0200_sem_uso_sai(self):
        doc = _doc()                    # P1 a P3 têm C170 no período
        doc.importar_inventario_h010(
            [{"cod_item": c, "qtd": 1, "vl_item": 1, "unid": "UN",
              "descr_item": c} for c in ("P1", "N1", "N2", "N3")], "31082026")
        res = doc.importar_inventario_h010(
            [{"cod_item": "P1", "qtd": "-481", "vl_item": 9},
             {"cod_item": "N1", "qtd": 0},
             {"cod_item": "N2", "qtd": 0},
             {"cod_item": "N2", "qtd": 2, "vl_item": 5},
             {"cod_item": "X9", "qtd": -1}], "31082026")
        self.assertEqual(self._codigos(doc, "H010"), ["N2"])
        # P1 fica: tem movimento. N1 (zerado) e N3 (saiu da lista) não
        self.assertEqual(sorted(self._codigos(doc, "0200")),
                         ["N2", "P1", "P2", "P3"])
        self.assertEqual((res["itens"], res["zerados"],
                          res["removidos_0200"], res["vl_inv"]),
                         (1, 3, 2, 5.0))
        c = doc.comparar_inventario_h010(
            [{"cod_item": "P1", "qtd": "-481"}, {"cod_item": "N2", "qtd": 2}])
        self.assertEqual((c["iguais"], c["divergentes"], c["so_planilha"]),
                         (1, [], []))

    def test_valor_negativo_com_saldo_entra_como_zero(self):
        doc = _doc()
        res = doc.importar_inventario_h010(
            [{"cod_item": "P2", "qtd": 1, "vl_unit": 3, "vl_item": "-7,15"}],
            "31082026")
        i = [doc._ix("H010", c) for c in ("QTD", "VL_UNIT", "VL_ITEM")]
        self.assertEqual(
            [[r.valor(k) for k in i] for r in doc.registros
             if r.reg == "H010"], [["1", "3", "0,00"]])
        self.assertEqual((res["negativos"], res["zerados"]), (1, 0))

    def test_normalizar_tira_os_zerados_e_refaz_o_total(self):
        doc = _doc()
        doc.importar_inventario_h010(
            [{"cod_item": c, "qtd": 1, "vl_item": v, "unid": "UN",
              "descr_item": c}
             for c, v in (("P1", 10), ("P2", 5), ("N1", 4), ("N2", 3))],
            "31082026")
        h010 = {r.valor(doc._ix("H010", "COD_ITEM")): r
                for r in doc.registros if r.reg == "H010"}
        i_qtd, i_item = doc._ix("H010", "QTD"), doc._ix("H010", "VL_ITEM")
        h005 = h010["P1"].pai
        doc.alterar_campo(h010["P2"], i_qtd, "-1")
        doc.alterar_campo(h010["P2"], i_item, "-7,15")
        doc.alterar_campo(h010["N1"], i_qtd, "0")       # zero com valor
        doc.alterar_campo(h010["N2"], i_qtd, "abc")     # ilegível não é zero
        res = validacao.normalizar(doc)
        self.assertEqual(res["inventario"], {"itens": 2, "cadastros": 1})
        self.assertEqual(self._codigos(doc, "H010"), ["P1", "N2"])
        self.assertEqual(sorted(self._codigos(doc, "0200")),
                         ["N2", "P1", "P2", "P3"])
        self.assertEqual(h005.valor(doc._ix("H005", "VL_INV")), "13,00")

    def test_h010_sai_como_o_leiaute_aceita(self):
        # QTD com três casas, e zero sem sinal
        doc = _doc()
        doc.importar_inventario_h010(
            [{"cod_item": "P1", "qtd": 1.23456, "vl_unit": 2},
             {"cod_item": "P2", "qtd": 1, "vl_unit": -0.0}],
            "31082026")
        i = [doc._ix("H010", c) for c in ("QTD", "VL_UNIT", "VL_ITEM")]
        self.assertEqual(
            [[r.valor(k) for k in i] for r in doc.registros
             if r.reg == "H010"],
            [["1,235", "2", "2,47"], ["1", "0", "0,00"]])

    def test_unidades_novas_ficam_antes_dos_itens(self):
        m = icms_basico()
        m.linhas = [c for c in m.linhas if c[0] not in ("0190", "0200")]
        with PastaTemporaria() as p:
            doc = SpedDocument.carregar(m.gravar(p))
        doc.importar_inventario_h010(
            [{"cod_item": "N%d" % n, "qtd": 1, "vl_item": 2,
              "descr_item": "ITEM", "unid": un}
             for n, un in enumerate(("KG", "CX", "KG", "PT"))], "31082026")
        i = doc._ix("0190", "UNID")
        self.assertEqual(
            [r.valor(i) if r.reg == "0190" else r.reg for r in doc.registros
             if r.reg in ("0150", "0190", "0200")][-7:],
            ["KG", "CX", "PT"] + ["0200"] * 4)

    def test_inventario_grande_nao_trava_a_tela(self):
        # renumerar a árvore a cada item parava o programa por minutos num
        # arquivo de dezenas de milhares de registros ("não respondendo")
        doc = _doc()
        linhas = [{"cod_item": "N%03d" % n, "qtd": 1, "vl_item": 2,
                   "descr_item": "ITEM %d" % n, "unid": "UN"}
                  for n in range(200)]
        with mock.patch.object(doc, "_reordenar",
                               wraps=doc._reordenar) as reordenar:
            res = doc.importar_inventario_h010(linhas, "31082026")
        self.assertEqual((res["itens"], res["novos_0200"]), (200, 200))
        self.assertLessEqual(reordenar.call_count, 2)
        i_cod = doc._ix("H010", "COD_ITEM")
        self.assertEqual(
            [r.valor(i_cod) for r in doc.registros if r.reg == "H010"],
            [ln["cod_item"] for ln in linhas])

    def test_valor_que_o_0200_nao_aceita_recusa_sem_mexer(self):
        from sped_tables.dominio.sped_model import CadastroInvalido
        doc = SpedDocument.de_texto(icms_basico().texto())
        antes = doc.gerar_texto()
        base = {"cod_item": "NOVO", "descr_item": "X", "unid": "UN",
                "qtd": "1", "vl_item": "1"}
        for campo, valor in (("unid", "A808C649-C097-489E"),
                             ("tipo_item", "N"), ("cest", "9A7C9BA2-6478")):
            with self.subTest(campo=campo):
                with self.assertRaises(CadastroInvalido) as ctx:
                    doc.importar_inventario_h010(
                        [dict(base, **{campo: valor})], "30112026")
                self.assertIn(valor, str(ctx.exception))
                self.assertEqual(doc.gerar_texto(), antes)

    def test_irmaos_ficam_na_ordem_sem_reordenar_tudo(self):
        doc = SpedDocument.de_texto(icms_basico().texto())
        doc.importar_inventario_h010(
            [{"cod_item": "N%d" % i, "descr_item": "X", "unid": "UN",
              "qtd": "1", "vl_item": "1"} for i in range(300)], "30112026")
        for r in doc.registros:
            ordens = [f.ordem for f in r.filhos]
            self.assertEqual(ordens, sorted(ordens))
        self.assertEqual([r.campos[1] for r in doc.registros
                          if r.reg == "H010"],
                         ["N%d" % i for i in range(300)])

    def test_conferencia_aponta_sem_cadastro(self):
        c = _doc().conferir_itens_inventario(
            [{"cod_item": "P1", "qtd": "1"}, {"cod_item": "X9", "qtd": "1"}])
        self.assertEqual(c["novos"], ["X9"])
        self.assertEqual(c["sem_cadastro"], ["X9"])


if __name__ == "__main__":
    unittest.main()
