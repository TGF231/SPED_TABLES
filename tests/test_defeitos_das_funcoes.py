# -*- coding: utf-8 -*-
"""Defeitos achados exercitando todas as funções nos dois leiautes contra
SPEDs reais (1.1.0-dev.63), cada um com o seu caso sintético."""

import unittest
from types import SimpleNamespace

from sped_tables.dominio import geracao, regras_guia, revisao
from sped_tables.dominio.sped_model import SpedDocument, _to_num
from tests.fabrica import contrib_basico, icms_basico

E110_ZERADO = dict.fromkeys((
    "VL_TOT_DEBITOS", "VL_AJ_DEBITOS", "VL_TOT_AJ_DEBITOS",
    "VL_ESTORNOS_CRED", "VL_TOT_CREDITOS", "VL_AJ_CREDITOS",
    "VL_TOT_AJ_CREDITOS", "VL_ESTORNOS_DEB", "VL_SLD_CREDOR_ANT",
    "VL_SLD_APURADO", "VL_TOT_DED", "VL_ICMS_RECOLHER",
    "VL_SLD_CREDOR_TRANSPORTAR", "DEB_ESP"), "0")


def _doc(m):
    return SpedDocument.de_texto(m.texto())


def _um(doc, reg):
    return next(r for r in doc.registros if r.reg == reg)


def _valor(doc, r, campo):
    return r.valor(doc._ix(r.reg, campo))


class TestCreditosDoE110(unittest.TestCase):

    def _doc(self, **campos):
        m = icms_basico()
        m.reg("E110", **dict(E110_ZERADO, **campos))
        return _doc(m)

    def test_recalculo_refaz_os_creditos_pelas_entradas(self):
        doc = self._doc()
        doc.recalcular_e110()
        e = _um(doc, "E110")
        self.assertEqual(_valor(doc, e, "VL_TOT_CREDITOS"), "5,40")
        self.assertEqual(_valor(doc, e, "VL_SLD_CREDOR_TRANSPORTAR"), "5,40")

    def test_diagnostico_acusa_credito_diferente(self):
        doc = self._doc()
        achados = revisao.verificar_e110_debitos(doc)
        self.assertEqual(len(achados), 1)
        self.assertIn("VL_TOT_CREDITOS", achados[0].descricao)
        doc.recalcular_e110()
        self.assertEqual(revisao.verificar_e110_debitos(doc), [])

    def test_credito_dentro_da_tolerancia_do_pva_nao_e_acusado(self):
        doc = self._doc(VL_TOT_CREDITOS="5,80")
        self.assertEqual(revisao.verificar_e110_debitos(doc), [])

    def test_transferencia_de_saldo_troca_de_lado(self):
        # 1605 é débito e 5605 é crédito (guia, E110 campos 02 e 06)
        for cfop, credito, debito in (("1605", 0.0, 5.4), ("5605", 5.4, 0.0)):
            with self.subTest(cfop=cfop):
                doc = self._doc()
                for r in doc.registros:
                    if r.reg == "C190":
                        r.set_valor(doc._ix("C190", "CFOP"), cfop)
                doc.recalcular_e110()
                e = _um(doc, "E110")
                self.assertEqual(
                    _to_num(_valor(doc, e, "VL_TOT_CREDITOS")), credito)
                self.assertEqual(
                    _to_num(_valor(doc, e, "VL_TOT_DEBITOS")), debito)

    def test_entrada_extemporanea_e_credito_do_primeiro_periodo(self):
        doc = self._doc()
        c100 = _um(doc, "C100")
        c100.set_valor(doc._ix("C100", "COD_SIT"), "01")
        self.assertEqual(doc.creditos_icms(("20260801", "20260831")), 5.4)
        self.assertEqual(
            doc.creditos_icms(("20260801", "20260831"), primeiro=False), 0.0)


class TestTotaisDoC100(unittest.TestCase):

    def _nota(self, **campos):
        m = icms_basico()
        m.alterar("C100", **campos)
        doc = _doc(m)
        return doc, _um(doc, "C100")

    def test_compra_mantem_o_valor_da_nota_do_fornecedor(self):
        """O IPI/ST sem crédito está no VL_DOC da nota, não nos campos."""
        doc, c100 = self._nota(IND_EMIT="1", VL_DOC="43,55")
        tot = doc.recalcular_totais_c100(c100)
        self.assertEqual(_valor(doc, c100, "VL_DOC"), "43,55")
        self.assertEqual(tot["VL_DOC"], 43.55)

    def test_compra_sem_valor_e_nota_propria_sao_recompostas(self):
        for emit, antes in (("1", ""), ("0", "43,55")):
            with self.subTest(emit=emit):
                doc, c100 = self._nota(IND_EMIT=emit, VL_DOC=antes)
                doc.recalcular_totais_c100(c100)
                self.assertEqual(_valor(doc, c100, "VL_DOC"), "30,00")

    def test_total_certo_nao_e_reescrito(self):
        doc, c100 = self._nota(VL_MERC="30", VL_DESC="0", VL_IPI="")
        doc.recalcular_totais_c100(c100)
        self.assertEqual(_valor(doc, c100, "VL_MERC"), "30")
        self.assertEqual(_valor(doc, c100, "VL_DESC"), "0")
        self.assertEqual(_valor(doc, c100, "VL_IPI"), "")


class TestContagemEmMemoria(unittest.TestCase):

    def test_tipo_que_sumiu_zera_o_9900(self):
        doc = _doc(contrib_basico())
        doc = SpedDocument.de_texto(doc.gerar_texto())
        doc.remover_registros([r for r in doc.registros if r.reg == "C170"])
        r9900 = next(r for r in doc.registros
                     if r.reg == "9900" and r.valor(1) == "C170")
        self.assertEqual(r9900.valor(2), "0")
        regra = next(r for r in regras_guia.REGRAS if r.id == "bloco9")
        self.assertEqual(regra.verificar(doc), [])


class TestUnidades(unittest.TestCase):

    def test_unidade_criada_na_importacao_tem_descricao_propria(self):
        doc = _doc(icms_basico())
        doc.importar_inventario_h010(
            [{"cod_item": "NOVO", "descr_item": "PRODUTO", "unid": "BD",
              "qtd": 1, "vl_unit": 2, "vl_item": 2}], "31082026")
        novo = next(r for r in doc.registros if r.reg == "0190"
                    and _valor(doc, r, "UNID") == "BD")
        self.assertEqual(_valor(doc, novo, "DESCR"), "Unidade BD")

    def test_unidade_da_geracao_tem_descricao_propria(self):
        self.assertEqual(geracao.descricao_unidade("BD", "BD"), "Unidade BD")
        self.assertEqual(geracao.descricao_unidade("BD", ""), "Unidade BD")
        self.assertEqual(geracao.descricao_unidade("KG", "QUILO"), "QUILO")

    def test_unidade_so_do_item_removido_sai_junto(self):
        m = icms_basico()
        m.reg("0190", UNID="BD", DESCR="BALDE")
        m.reg("0190", UNID="FR", DESCR="FRASCO")
        m.reg("0200", COD_ITEM="SEMUSO", DESCR_ITEM="X", UNID_INV="BD",
              TIPO_ITEM="00")
        doc = _doc(m)
        alvo = [r for r, cod, _d in doc.itens_0200_nao_utilizados()
                if cod == "SEMUSO"]
        res = doc.remover_itens_0200(alvo)
        self.assertEqual((res["itens"], res["unidades"]), (1, 1))
        unids = {_valor(doc, r, "UNID") for r in doc.registros
                 if r.reg == "0190"}
        self.assertNotIn("BD", unids)
        # a FR já estava sem uso antes: não é desta remoção
        self.assertIn("FR", unids)
        self.assertIn("UN", unids)


class TestNotaAvulsa(unittest.TestCase):

    def _sit(self, **k):
        base = dict(situacao="", fin="1", chave="C", serie="890", mod="55")
        return geracao._cod_sit(SimpleNamespace(**dict(base, **k)))

    def test_series_890_a_899_sao_situacao_08(self):
        self.assertEqual(self._sit(), "08")
        self.assertEqual(self._sit(serie="899"), "08")
        self.assertEqual(self._sit(serie="900"), "00")
        self.assertEqual(self._sit(serie="1"), "00")
        self.assertEqual(self._sit(situacao="cancelada"), "02")


if __name__ == "__main__":
    unittest.main()
