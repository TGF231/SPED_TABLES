# -*- coding: utf-8 -*-
"""Comparação entre o SPED ICMS/IPI e o SPED PIS/COFINS do mesmo mês."""

import unittest

from sped_tables.dominio import comparacao_impostos as ci
from sped_tables.dominio.sped_model import SpedDocument
from tests import fabrica
from tests.fabrica import CNPJ_TESTE

CHV = "31260811444777000161550010000001231000001238"
FILIAL = "11222333000262"          # mesma raiz do CNPJ_TESTE


def _doc(m):
    return SpedDocument.de_texto(m.texto())


def _contrib_dois_estabelecimentos():
    m = fabrica.Montador("CONTRIB")
    m.reg("0000", COD_VER="006", TIPO_ESCRIT="0", DT_INI="01082026",
          DT_FIN="31082026", NOME="EMPRESA TESTE LTDA", CNPJ=CNPJ_TESTE,
          UF="MG", COD_MUN="3106200", IND_NAT_PJ="00", IND_ATIV="2")
    m.reg("0110", COD_INC_TRIB="1", IND_APRO_CRED="1", COD_TIPO_CONT="1")
    for cnpj in (CNPJ_TESTE, FILIAL):
        m.reg("0140", COD_EST=cnpj[-6:], NOME="EMPRESA", CNPJ=cnpj, UF="MG",
              COD_MUN="3106200")
        m.reg("0150", COD_PART="F1", NOME="FORN " + cnpj[-4:],
              COD_PAIS="1058", CNPJ="11444777000161", COD_MUN="3106200")
    for cnpj, num in ((CNPJ_TESTE, "1"), (FILIAL, "2")):
        m.reg("C010", CNPJ=cnpj, IND_ESCRI="2")
        m.reg("C100", IND_OPER="1", IND_EMIT="0", COD_MOD="55",
              COD_SIT="00", SER="1", NUM_DOC=num, CHV_NFE="3126%040d" % int(num),
              DT_DOC="05082026", VL_DOC="10,00", VL_MERC="10,00")
    return _doc(m)


class TestFatos(unittest.TestCase):

    def test_icms_basico(self):
        f = ci.fatos(_doc(fabrica.icms_basico()), CNPJ_TESTE)
        self.assertEqual(f.layout, "ICMS")
        self.assertEqual(f.valores[("notas", CHV, "VL_DOC")], "30,00")
        self.assertEqual(f.valores[("itens", (CHV, "1"), "CFOP")], "1102")
        self.assertEqual(f.valores[("0200", "P1", "COD_NCM")], "21069090")
        self.assertEqual(f.valores[("0150", "11444777000161", "NOME")],
                         "FORNECEDOR TESTE")
        self.assertEqual(f.notas[CHV]["ind_oper"], "0")
        self.assertTrue(f.notas[CHV]["tem_itens"])
        self.assertIn(("itens", (CHV, "1")), f.registros)

    def test_contrib_so_o_bloco_do_estabelecimento(self):
        doc = _contrib_dois_estabelecimentos()
        self.assertEqual(ci.estabelecimentos(doc), [CNPJ_TESTE, FILIAL])
        f = ci.fatos(doc, CNPJ_TESTE)
        self.assertEqual(sorted(f.notas), ["3126%040d" % 1])
        self.assertEqual(f.valores[("0150", "11444777000161", "NOME")],
                         "FORN " + CNPJ_TESTE[-4:])
        g = ci.fatos(doc, FILIAL)
        self.assertEqual(sorted(g.notas), ["3126%040d" % 2])

    def test_estabelecimento_do_icms(self):
        doc = _doc(fabrica.icms_basico())
        self.assertEqual(ci.estabelecimentos(doc), [CNPJ_TESTE])

    def test_chave_sem_chv_usa_participante(self):
        m = fabrica.icms_basico()
        m.alterar("C100", CHV_NFE="")
        m.reg("0150", COD_PART="F2", NOME="OUTRO", COD_PAIS="1058",
              CNPJ="11444777000242", COD_MUN="3106200")
        m.reg("C100", IND_OPER="0", IND_EMIT="1", COD_PART="F2",
              COD_MOD="55", COD_SIT="00", SER="1", NUM_DOC="123",
              DT_DOC="05082026", VL_DOC="5,00", VL_MERC="5,00")
        f = ci.fatos(_doc(m), CNPJ_TESTE)
        self.assertEqual(sorted(f.notas),
                         ["55|1|123|0|11444777000161",
                          "55|1|123|0|11444777000242"])
        self.assertFalse(f.ambiguas)

    def test_chave_repetida_e_ambigua(self):
        m = fabrica.icms_basico()
        m.alterar("C100", CHV_NFE="")
        m.reg("C100", IND_OPER="0", IND_EMIT="1", COD_PART="F1",
              COD_MOD="55", COD_SIT="00", SER="1", NUM_DOC="123",
              DT_DOC="05082026", VL_DOC="5,00", VL_MERC="5,00")
        f = ci.fatos(_doc(m), CNPJ_TESTE)
        chave = "55|1|123|0|11444777000161"
        self.assertIn(chave, f.ambiguas)
        self.assertNotIn(("notas", chave, "VL_DOC"), f.valores)

    def test_nfce(self):
        m = fabrica.icms_basico()
        m.reg("C100", IND_OPER="1", IND_EMIT="0", COD_MOD="65",
              COD_SIT="00", SER="1", NUM_DOC="9", CHV_NFE="3126%040d" % 9,
              DT_DOC="05082026", VL_DOC="12,00", VL_MERC="12,00")
        m.reg("C190", CST_ICMS="000", CFOP="5102", ALIQ_ICMS="18",
              VL_OPR="12,00", VL_BC_ICMS="10,00", VL_ICMS="1,80",
              VL_ICMS_ST="1,00", VL_IPI="1,00")
        f = ci.fatos(_doc(m), CNPJ_TESTE)
        self.assertAlmostEqual(f.nfce["3126%040d" % 9], 10.0)
        self.assertNotIn(CHV, f.nfce)

    def test_nfce_consolidada_nao_comparavel(self):
        m = fabrica.contrib_basico(bloco_m=False)
        m.reg("C180", COD_MOD="65", DT_DOC_INI="01082026",
              DT_DOC_FIN="31082026", COD_ITEM="P1", VL_TOT_ITEM="10,00")
        self.assertIsNone(ci.fatos(_doc(m), CNPJ_TESTE).nfce)

    def test_nfce_no_contrib_pelo_c175(self):
        m = fabrica.contrib_basico(bloco_m=False)
        m.reg("C100", IND_OPER="1", IND_EMIT="0", COD_MOD="65",
              COD_SIT="00", SER="1", NUM_DOC="9", CHV_NFE="3126%040d" % 9,
              DT_DOC="05082026", VL_DOC="10,00", VL_MERC="10,00")
        m.reg("C175", CFOP="5102", VL_OPR="10,00", CST_PIS="01")
        f = ci.fatos(_doc(m), CNPJ_TESTE)
        self.assertAlmostEqual(f.nfce["3126%040d" % 9], 10.0)


if __name__ == "__main__":
    unittest.main()
