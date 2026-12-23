# -*- coding: utf-8 -*-
"""Inventário de uma planilha avulsa — só código, quantidade e valor.

A unidade do H010 sai do 0200 do arquivo quando a planilha não a traz, e
item que nem a planilha nem o 0200 descrevem é recusado antes de mexer no
arquivo: sem descrição e unidade o 0200 nasceria em branco, e o PVA recusa.
"""

import unittest
from unittest import mock

from sped_tables.dominio.sped_model import (ItensSemCadastro, SpedDocument,
                                            ValoresNegativos)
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

    def test_negativo_recusa_sem_mexer(self):
        doc = _doc()
        antes = doc.gerar_texto()
        linhas = [{"cod_item": "P1", "qtd": "-481", "vl_unit": 0, "_linha": 2},
                  {"cod_item": "P2", "qtd": 1, "vl_unit": "-7,15",
                   "_linha": 3}]
        with self.assertRaises(ValoresNegativos) as ctx:
            doc.importar_inventario_h010(linhas, "31082026")
        self.assertEqual(ctx.exception.itens,
                         [(2, "P1", "qtd", "-481"),
                          (3, "P2", "vl_unit", "-7,15")])
        self.assertEqual(doc.gerar_texto(), antes)

    def test_a_tela_pergunta_e_deixa_os_negativos_de_fora(self):
        from tests.test_interface import _app
        from sped_tables.interface.dialogos import inventario
        _app()
        d = inventario.DialogoImportarInventario(_doc(), "31082026")
        linhas = [{"cod_item": "P1", "qtd": -1}, {"cod_item": "P2", "qtd": 1}]
        with mock.patch.object(inventario.Caixa, "question") as pergunta:
            pergunta.return_value = inventario.Caixa.StandardButton.Yes
            self.assertEqual(d._sem_negativos(linhas), linhas[1:])
            pergunta.return_value = inventario.Caixa.StandardButton.No
            self.assertIsNone(d._sem_negativos(linhas))
            pergunta.reset_mock()
            self.assertEqual(d._sem_negativos(linhas[1:]), linhas[1:])
            pergunta.assert_not_called()

    def test_h010_sai_como_o_leiaute_aceita(self):
        # QTD com três casas, e zero sem sinal
        doc = _doc()
        doc.importar_inventario_h010(
            [{"cod_item": "P1", "qtd": 1.23456, "vl_unit": 2},
             {"cod_item": "P2", "qtd": -0.0001, "vl_unit": -0.0}],
            "31082026")
        i = [doc._ix("H010", c) for c in ("QTD", "VL_UNIT", "VL_ITEM")]
        self.assertEqual(
            [[r.valor(k) for k in i] for r in doc.registros
             if r.reg == "H010"],
            [["1,235", "2", "2,47"], ["0", "0", "0,00"]])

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
