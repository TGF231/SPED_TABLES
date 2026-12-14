# -*- coding: utf-8 -*-
"""Comparação entre o SPED ICMS/IPI e o SPED PIS/COFINS do mesmo mês."""

import unittest
from unittest import mock

from sped_tables.dominio import comparacao_impostos as ci
from sped_tables.dominio.sped_model import CamposInvalidos, SpedDocument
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
        self.assertIn(("notas", chave), f.ambiguas)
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


def _contrib_par(itens=("P1", "P2", "P3"), cfop="1102"):
    """O Contribuições do mesmo mês do `icms_basico`: a mesma entrada."""
    m = fabrica.Montador("CONTRIB")
    m.reg("0000", COD_VER="006", TIPO_ESCRIT="0", DT_INI="01082026",
          DT_FIN="31082026", NOME="EMPRESA TESTE LTDA", CNPJ=CNPJ_TESTE,
          UF="MG", COD_MUN="3106200", IND_NAT_PJ="00", IND_ATIV="2")
    m.reg("0110", COD_INC_TRIB="1", IND_APRO_CRED="1", COD_TIPO_CONT="1")
    m.reg("0140", COD_EST="1", NOME="EMPRESA", CNPJ=CNPJ_TESTE, UF="MG",
          COD_MUN="3106200")
    m.reg("0150", COD_PART="F1", NOME="FORNECEDOR TESTE", COD_PAIS="1058",
          CNPJ="11444777000161", COD_MUN="3106200")
    m.reg("0190", UNID="UN", DESCR="UNIDADE")
    for cod in itens:
        m.reg("0200", COD_ITEM=cod, DESCR_ITEM="PRODUTO %s" % cod,
              UNID_INV="UN", TIPO_ITEM="00", COD_NCM="21069090")
    m.reg("C010", CNPJ=CNPJ_TESTE, IND_ESCRI="2")
    m.reg("C100", IND_OPER="0", IND_EMIT="1", COD_PART="F1", COD_MOD="55",
          COD_SIT="00", SER="1", NUM_DOC="123", CHV_NFE=CHV,
          DT_DOC="05082026", DT_E_S="06082026", VL_DOC="30,00",
          IND_PGTO="0", VL_MERC="30,00", IND_FRT="9")
    for n, cod in enumerate(itens, 1):
        m.reg("C170", NUM_ITEM=str(n), COD_ITEM=cod, QTD="1", UNID="UN",
              VL_ITEM="10,00", VL_DESC="0", IND_MOV="0", CST_ICMS="000",
              CFOP=cfop, CST_PIS="50", VL_BC_PIS="10,00", ALIQ_PIS="1,65",
              VL_PIS="0,17", CST_COFINS="50", VL_BC_COFINS="10,00",
              ALIQ_COFINS="7,6", VL_COFINS="0,76")
    return m


def _par(icms=None, contrib=None):
    return (ci.fatos(_doc(icms or fabrica.icms_basico()), CNPJ_TESTE),
            ci.fatos(_doc(contrib or _contrib_par()), CNPJ_TESTE))


class TestEscopoDoEstabelecimento(unittest.TestCase):

    def test_ambigua_e_por_secao(self):
        # 0150 repetido com o mesmo CNPJ de um código de produto só de
        # dígitos: o produto não fica ambíguo
        cod = "11444777000161"
        m = fabrica.icms_basico([{"COD_ITEM": cod}])
        m.reg("0150", COD_PART="F9", NOME="DE NOVO", COD_PAIS="1058",
              CNPJ=cod, COD_MUN="3106200")
        doc = _doc(m)
        mud = ci.Mudanca("0200", cod, "DESCR_ITEM", "PRODUTO %s" % cod, "X")
        self.assertEqual(ci.previa(doc, CNPJ_TESTE, [mud]).aplicadas, [mud])

    def test_unidade_do_0140_do_estabelecimento(self):
        m = _contrib_par()
        m.reg("0140", COD_EST="2", NOME="FILIAL", CNPJ=FILIAL, UF="MG",
              COD_MUN="3106200")
        m.reg("0190", UNID="CX", DESCR="CAIXA")
        doc = _doc(m)
        mud = ci.Mudanca("itens", (CHV, "1"), "UNID", "UN", "CX")
        res = ci.previa(doc, CNPJ_TESTE, [mud])
        self.assertEqual(res.aplicadas, [])
        self.assertIn("cadastro", res.conflitos[0][1])

    def test_nfce_consolidada_e_por_estabelecimento(self):
        m = fabrica.Montador("CONTRIB")
        m.reg("0000", COD_VER="006", TIPO_ESCRIT="0", DT_INI="01082026",
              DT_FIN="31082026", NOME="EMPRESA TESTE LTDA", CNPJ=CNPJ_TESTE,
              UF="MG", COD_MUN="3106200", IND_NAT_PJ="00", IND_ATIV="2")
        m.reg("0110", COD_INC_TRIB="1", IND_APRO_CRED="1", COD_TIPO_CONT="1")
        m.reg("C010", CNPJ=CNPJ_TESTE, IND_ESCRI="2")
        m.reg("C100", IND_OPER="1", IND_EMIT="0", COD_MOD="65",
              COD_SIT="00", SER="1", NUM_DOC="9", CHV_NFE="3126%040d" % 9,
              DT_DOC="05082026", VL_DOC="10,00", VL_MERC="10,00")
        m.reg("C175", CFOP="5102", VL_OPR="10,00", CST_PIS="01")
        m.reg("C010", CNPJ=FILIAL, IND_ESCRI="2")
        m.reg("C180", COD_MOD="65", DT_DOC_INI="01082026",
              DT_DOC_FIN="31082026", VL_TOT_ITEM="5,00")
        doc = _doc(m)
        self.assertIsNotNone(ci.fatos(doc, CNPJ_TESTE).nfce)
        self.assertIsNone(ci.fatos(doc, FILIAL).nfce)


class TestComparar(unittest.TestCase):

    def test_par_igual_sem_diferencas(self):
        self.assertEqual(ci.comparar(*_par()), [])

    def test_cfop_diferente(self):
        icms = fabrica.icms_basico([{"COD_ITEM": "P1", "CFOP": "1403"},
                                    {"COD_ITEM": "P2"}, {"COD_ITEM": "P3"}])
        difs = ci.comparar(*_par(icms))
        self.assertEqual(difs, [ci.Diferenca(
            "itens", (CHV, "1"), "CFOP", "1403", "1102", "diferenca", None)])

    def test_direcao_pelo_historico(self):
        icms = fabrica.icms_basico([{"COD_ITEM": "P1", "CFOP": "1403"},
                                    {"COD_ITEM": "P2"}, {"COD_ITEM": "P3"}])
        fato = ("itens", (CHV, "1"), "CFOP")
        d, = ci.comparar(*_par(icms), corrigidos_icms={fato})
        self.assertEqual(d.direcao, "icms→contrib")
        d, = ci.comparar(*_par(icms), corrigidos_contrib={fato})
        self.assertEqual(d.direcao, "contrib→icms")
        d, = ci.comparar(*_par(icms), corrigidos_icms={fato},
                         corrigidos_contrib={fato})
        self.assertIsNone(d.direcao)

    def test_entrada_so_no_icms_a_conferir(self):
        contrib = _contrib_par()
        contrib.linhas = [c for c in contrib.linhas
                          if c[0] not in ("C100", "C170")]
        difs = ci.comparar(*_par(contrib=contrib))
        self.assertEqual([(d.secao, d.chave, d.tipo) for d in difs],
                         [("notas", CHV, "a_conferir")])

    def test_saida_so_no_icms_e_diferenca(self):
        icms = fabrica.icms_basico()
        icms.alterar("C100", IND_OPER="1")
        contrib = _contrib_par()
        contrib.linhas = [c for c in contrib.linhas
                          if c[0] not in ("C100", "C170")]
        d, = ci.comparar(*_par(icms, contrib))
        self.assertEqual(d.tipo, "so_icms")

    def test_extemporaneo_sem_diferenca_de_data(self):
        icms = fabrica.icms_basico()
        icms.alterar("C100", COD_SIT="01", DT_DOC="28072026")
        contrib = _contrib_par()
        contrib.alterar("C100", COD_SIT="01")
        self.assertEqual(ci.comparar(*_par(icms, contrib)), [])

    def test_itens_da_saida_propria_so_no_contrib_esperado(self):
        icms = fabrica.icms_basico()
        icms.alterar("C100", IND_OPER="1", IND_EMIT="0")
        icms.linhas = [c for c in icms.linhas if c[0] != "C170"]
        contrib = _contrib_par()
        contrib.alterar("C100", IND_OPER="1", IND_EMIT="0")
        difs = ci.comparar(*_par(icms, contrib))
        self.assertEqual({d.tipo for d in difs}, {"esperado"})
        self.assertEqual(len(difs), 3)

    def test_cod_item_diferente_nao_compara_o_resto(self):
        icms = fabrica.icms_basico([{"COD_ITEM": "P9", "VL_ITEM": "11,00"},
                                    {"COD_ITEM": "P2"}, {"COD_ITEM": "P3"}])
        difs = [d for d in ci.comparar(*_par(icms)) if d.secao == "itens"]
        self.assertEqual([(d.campo, d.icms, d.contrib) for d in difs],
                         [("COD_ITEM", "P9", "P1")])

    def test_cadastro_diferente(self):
        contrib = _contrib_par()
        contrib.alterar("0200", 0, COD_NCM="22021000")
        d, = ci.comparar(*_par(contrib=contrib))
        self.assertEqual((d.secao, d.chave, d.campo), ("0200", "P1",
                                                       "COD_NCM"))

    def test_nfce_nao_comparavel(self):
        contrib = _contrib_par()
        contrib.reg("C180", COD_MOD="65", DT_DOC_INI="01082026",
                    DT_DOC_FIN="31082026", COD_ITEM="P1", VL_TOT_ITEM="1,00")
        icms = fabrica.icms_basico()
        icms.reg("C100", IND_OPER="1", IND_EMIT="0", COD_MOD="65",
                 COD_SIT="00", SER="1", NUM_DOC="9", CHV_NFE="3126%040d" % 9,
                 DT_DOC="05082026", VL_DOC="1,00", VL_MERC="1,00")
        icms.reg("C190", CST_ICMS="000", CFOP="5102", ALIQ_ICMS="18",
                 VL_OPR="1,00")
        difs = ci.comparar(*_par(icms, contrib))
        self.assertIn("nao_comparavel", [d.tipo for d in difs if
                                         d.secao == "nfce"])


class TestMudancas(unittest.TestCase):

    def test_mudancas_entre_versoes(self):
        antes = ci.fatos(_doc(fabrica.icms_basico()), CNPJ_TESTE)
        m = fabrica.icms_basico([{"COD_ITEM": "P1", "CFOP": "1403"},
                                 {"COD_ITEM": "P2"}, {"COD_ITEM": "P3"}])
        m.alterar("C100", VL_DOC="31,00")
        depois = ci.fatos(_doc(m), CNPJ_TESTE)
        self.assertEqual(sorted(ci.mudancas(antes, depois), key=repr), sorted([
            ci.Mudanca("itens", (CHV, "1"), "CFOP", "1102", "1403"),
            ci.Mudanca("notas", CHV, "VL_DOC", "30,00", "31,00")], key=repr))
        self.assertEqual(ci.fatos_alterados(antes, depois), frozenset({
            ("itens", (CHV, "1"), "CFOP"), ("notas", CHV, "VL_DOC")}))

    def test_numero_igual_nao_e_mudanca(self):
        antes = ci.fatos(_doc(fabrica.icms_basico()), CNPJ_TESTE)
        m = fabrica.icms_basico()
        m.alterar("C100", VL_DOC="30,0")
        self.assertEqual(ci.mudancas(antes, ci.fatos(_doc(m), CNPJ_TESTE)),
                         [])

    def test_data_do_extemporaneo_nao_e_levada(self):
        m = fabrica.icms_basico()
        m.alterar("C100", COD_SIT="01")
        antes = ci.fatos(_doc(m), CNPJ_TESTE)
        m.alterar("C100", DT_DOC="28072026")
        self.assertEqual(ci.mudancas(antes, ci.fatos(_doc(m), CNPJ_TESTE)),
                         [])


def _cfop(doc, n=0):
    c170 = [r for r in doc.registros if r.reg == "C170"][n]
    return c170.valor(doc._ix("C170", "CFOP"))


class TestAplicar(unittest.TestCase):
    MUD = ci.Mudanca("itens", (CHV, "1"), "CFOP", "1102", "1403")

    def test_aplica_quando_o_valor_e_o_de_antes(self):
        doc = _doc(fabrica.icms_basico())
        res = ci.aplicar(doc, CNPJ_TESTE, [self.MUD])
        self.assertEqual(res.aplicadas, [self.MUD])
        self.assertEqual(_cfop(doc), "1403")
        cfops = sorted(r.valor(doc._ix("C190", "CFOP"))
                       for r in doc.registros if r.reg == "C190")
        self.assertEqual(cfops, ["1102", "1403"])
        self.assertTrue(res.refeito)

    def test_ja_esta(self):
        m = fabrica.icms_basico([{"COD_ITEM": "P1", "CFOP": "1403"},
                                 {"COD_ITEM": "P2"}, {"COD_ITEM": "P3"}])
        doc = _doc(m)
        antes = doc.gerar_texto()
        res = ci.aplicar(doc, CNPJ_TESTE, [self.MUD])
        self.assertEqual(res.ja_estavam, [self.MUD])
        self.assertEqual(doc.gerar_texto(), antes)

    def test_conflito_valor_diferente(self):
        m = fabrica.icms_basico([{"COD_ITEM": "P1", "CFOP": "2102"},
                                 {"COD_ITEM": "P2"}, {"COD_ITEM": "P3"}])
        doc = _doc(m)
        res = ci.aplicar(doc, CNPJ_TESTE, [self.MUD])
        self.assertEqual([m_ for m_, _ in res.conflitos], [self.MUD])
        self.assertIn("2102", res.conflitos[0][1])
        self.assertEqual(_cfop(doc), "2102")

    def test_fato_ausente_e_conflito(self):
        doc = _doc(fabrica.icms_basico())
        mud = ci.Mudanca("itens", (CHV, "9"), "CFOP", "1102", "1403")
        res = ci.aplicar(doc, CNPJ_TESTE, [mud])
        self.assertEqual(len(res.conflitos), 1)

    def test_cod_item_sem_cadastro_e_conflito(self):
        doc = _doc(fabrica.icms_basico())
        mud = ci.Mudanca("itens", (CHV, "1"), "COD_ITEM", "P1", "P9")
        res = ci.aplicar(doc, CNPJ_TESTE, [mud])
        self.assertEqual(len(res.conflitos), 1)
        self.assertIn("cadastro", res.conflitos[0][1])

    def test_valor_vai_no_formato_do_sped(self):
        doc = _doc(fabrica.icms_basico())
        mud = ci.Mudanca("notas", CHV, "VL_DOC", "30,00", "31,5")
        ci.aplicar(doc, CNPJ_TESTE, [mud])
        c100 = next(r for r in doc.registros if r.reg == "C100")
        self.assertEqual(c100.valor(doc._ix("C100", "VL_DOC")), "31,50")

    def test_previa_nao_altera(self):
        doc = _doc(fabrica.icms_basico())
        antes = doc.gerar_texto()
        res = ci.previa(doc, CNPJ_TESTE, [self.MUD])
        self.assertEqual(res.aplicadas, [self.MUD])
        self.assertEqual(doc.gerar_texto(), antes)

    def test_contrib_refaz_bloco_m(self):
        doc = _doc(_contrib_par())
        mud = ci.Mudanca("itens", (CHV, "1"), "VL_ITEM", "10,00", "12,00")
        res = ci.aplicar(doc, CNPJ_TESTE, [mud])
        self.assertEqual(len(res.aplicadas), 1)
        self.assertTrue(res.refeito or res.avisos)

    def test_lixo_no_que_o_recalculo_le_nao_altera_nada(self):
        m = fabrica.icms_basico()
        m.reg("E110", VL_TOT_DEBITOS="abc")
        doc = _doc(m)
        antes = doc.gerar_texto()
        with self.assertRaises(CamposInvalidos):
            ci.aplicar(doc, CNPJ_TESTE, [self.MUD])
        self.assertEqual(doc.gerar_texto(), antes)

    def test_cancelamento_nao_se_leva_campo_a_campo(self):
        for de, para in (("00", "02"), ("02", "00")):
            m = fabrica.icms_basico()
            m.alterar("C100", COD_SIT=de)
            doc = _doc(m)
            mud = ci.Mudanca("notas", CHV, "COD_SIT", de, para)
            res = ci.previa(doc, CNPJ_TESTE, [mud])
            self.assertEqual(res.aplicadas, [])
            self.assertIn("cancel", res.conflitos[0][1])

    def test_cod_sit_refaz_a_apuracao(self):
        m = fabrica.icms_basico()
        m.reg("E110", VL_TOT_DEBITOS="0")
        doc = _doc(m)
        mud = ci.Mudanca("notas", CHV, "COD_SIT", "00", "01")
        res = ci.aplicar(doc, CNPJ_TESTE, [mud])
        self.assertEqual(res.aplicadas, [mud])
        self.assertIn("apuração do ICMS (E110)", res.refeito)

    def test_credito_nao_refeito_vira_aviso(self):
        doc = _doc(_contrib_par())
        mud = ci.Mudanca("itens", (CHV, "1"), "CFOP", "1102", "1403")
        with mock.patch.object(doc, "recalcular_bloco_m",
                               return_value={"creditos_motivo": "há M110"}):
            res = ci.aplicar(doc, CNPJ_TESTE, [mud])
        self.assertTrue(any("há M110" in a for a in res.avisos))

    def test_previa_avisa_que_o_imposto_do_item_nao_acompanha(self):
        doc = _doc(fabrica.icms_basico())
        mud = ci.Mudanca("itens", (CHV, "1"), "VL_ITEM", "10,00", "12,00")
        res = ci.previa(doc, CNPJ_TESTE, [mud])
        self.assertTrue(any("imposto" in a for a in res.avisos))


if __name__ == "__main__":
    unittest.main()
