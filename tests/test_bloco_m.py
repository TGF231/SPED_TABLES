# -*- coding: utf-8 -*-
"""Apuração e crédito do bloco M (EFD Contribuições)."""

import unittest

from sped_tables.dominio.sped_model import ApuracaoRecusada, SpedDocument
from tests.fabrica import PastaTemporaria, contrib_basico

# o pedaço da tabela 4.3.7 do PVA que os arquivos de teste usam
NATUREZAS = {"1102": "01"}


def _doc(**kw):
    with PastaTemporaria() as p:
        return SpedDocument.carregar(contrib_basico(**kw).gravar(p))


def _linhas(doc, prefixo):
    return [l for l in doc.gerar_texto().splitlines()
            if l.startswith("|" + prefixo)]


class TestApuracao(unittest.TestCase):

    def test_debito_sai_das_saidas(self):
        doc = _doc()
        r = doc.recalcular_bloco_m(naturezas=NATUREZAS)
        self.assertEqual(r["PIS"]["apurado"], 4.95)
        self.assertEqual(r["COFINS"]["apurado"], 22.80)
        (m210,) = _linhas(doc, "M210|")
        self.assertTrue(m210.startswith("|M210|01|300,00|300,00|"))

    def test_ordem_do_leiaute(self):
        doc = _doc()
        doc.recalcular_bloco_m(naturezas=NATUREZAS)
        tipos = [l.split("|")[1] for l in _linhas(doc, "M")]
        self.assertEqual(tipos, ["M001", "M100", "M105", "M200", "M210",
                                 "M500", "M505", "M600", "M610", "M990"])

    def test_recalculo_e_idempotente(self):
        doc = _doc()
        doc.recalcular_bloco_m(naturezas=NATUREZAS)
        antes = doc.gerar_texto()
        doc.recalcular_bloco_m(naturezas=NATUREZAS)
        self.assertEqual(doc.gerar_texto(), antes)

    def test_conferencia_concorda_com_a_geracao(self):
        doc = _doc()
        doc.recalcular_bloco_m(naturezas=NATUREZAS)
        conf = doc.conferir_apuracao_m()
        for tributo in ("PIS", "COFINS"):
            self.assertFalse(conf[tributo]["difere_rec"])
            self.assertFalse(conf[tributo]["difere_bc"])
        self.assertEqual(doc.conferir_creditos_m(), [])


class TestCredito(unittest.TestCase):

    def test_credito_refeito_das_entradas(self):
        doc = _doc()
        r = doc.recalcular_bloco_m(naturezas=NATUREZAS)
        self.assertEqual(r["creditos"]["PIS"]["descontado"], 1.65)
        self.assertEqual(r["PIS"]["a_recolher"], 3.30)
        (m100,) = _linhas(doc, "M100|")
        # COD_CRED = tipo (1 = alíquota básica) + vinculação (01)
        self.assertTrue(m100.startswith("|M100|101|0|100,00|1,65|"))
        (m105,) = _linhas(doc, "M105|")
        self.assertTrue(m105.startswith("|M105|01|50|100,00|"))

    def test_sem_refazer_mantem_o_credito(self):
        doc = _doc()
        r = doc.recalcular_bloco_m(refazer_creditos=False,
                                   naturezas=NATUREZAS)
        self.assertNotIn("creditos", r)
        (m100,) = _linhas(doc, "M100|")
        self.assertIn("|90,00|", m100)

    def test_cumulativo_nao_gera_credito(self):
        doc = _doc(cod_inc_trib="2")
        r = doc.recalcular_bloco_m(naturezas=NATUREZAS)
        self.assertNotIn("creditos", r)
        self.assertEqual(r["regime"], "cumulativo")
        (m200,) = _linhas(doc, "M200|")
        # contribuição nos campos cumulativos, nada no não-cumulativo
        campos = m200.split("|")
        self.assertEqual(campos[2], "0")
        self.assertEqual(campos[9], "4,95")

    def _montado(self, **m200):
        m = contrib_basico()
        for reg in ("M200", "M600"):
            m.alterar(reg, **m200)
        return m

    def test_credito_de_periodo_anterior_e_descontado(self):
        """4,95 de contribuição, 2,00 de crédito anterior e 1,65 do período:
        o anterior ficava no campo, mas fora da conta."""
        doc = SpedDocument.de_texto(
            self._montado(VL_TOT_CRED_DESC_ANT="2,00").texto())
        r = doc.recalcular_bloco_m(naturezas=NATUREZAS)
        self.assertEqual(r["PIS"]["a_recolher"], 1.30)
        (m200,) = _linhas(doc, "M200|")
        self.assertTrue(m200.startswith("|M200|4,95|1,65|2,00|1,30|"))

    def test_os_dois_creditos_nao_passam_da_contribuicao(self):
        doc = SpedDocument.de_texto(
            self._montado(VL_TOT_CRED_DESC_ANT="4,00").texto())
        r = doc.recalcular_bloco_m(naturezas=NATUREZAS)
        self.assertEqual(r["creditos"]["PIS"]["descontado"], 0.95)
        self.assertEqual(r["PIS"]["a_recolher"], 0.0)
        i = doc._ix("M100", "SLD_CRED")
        m100 = next(x for x in doc.registros if x.reg == "M100")
        self.assertEqual(m100.valor(i), "0,70")

    def test_desconto_maior_que_a_contribuicao_e_avisado(self):
        doc = SpedDocument.de_texto(
            self._montado(VL_TOT_CRED_DESC_ANT="9,00").texto())
        r = doc.recalcular_bloco_m(naturezas=NATUREZAS)
        self.assertTrue(any("PIS" in a for a in r["avisos"]))

    def test_sem_entrada_com_credito_o_m100_velho_sai(self):
        m = contrib_basico()
        m.alterar("C170", CST_PIS="70", VL_BC_PIS="0", ALIQ_PIS="0",
                  VL_PIS="0", CST_COFINS="70", VL_BC_COFINS="0",
                  ALIQ_COFINS="0", VL_COFINS="0")
        doc = SpedDocument.de_texto(m.texto())
        r = doc.recalcular_bloco_m(naturezas=NATUREZAS)
        self.assertEqual([x.reg for x in doc.registros
                          if x.reg in ("M100", "M105", "M500", "M505")], [])
        self.assertEqual(r["PIS"]["a_recolher"], 4.95)
        self.assertEqual(doc.conferir_creditos_m(), [])


class TestRecusa(unittest.TestCase):
    """O que não sai das notas do C100 é recusado, sem mexer no arquivo:
    antes o recálculo gravava uma apuração parcial."""

    def _recusa(self, m, trecho):
        doc = SpedDocument.de_texto(m.texto())
        antes = doc.gerar_texto()
        with self.assertRaises(ApuracaoRecusada) as cm:
            doc.recalcular_bloco_m(naturezas=NATUREZAS)
        self.assertIn(trecho, str(cm.exception))
        self.assertEqual(doc.gerar_texto(), antes)

    @staticmethod
    def _com_a170(oper, **valores):
        m = contrib_basico()
        m.reg("A010", CNPJ="11222333000181")
        m.reg("A100", IND_OPER=oper, IND_EMIT="0", COD_SIT="00",
              NUM_DOC="9", DT_DOC="05082026", VL_DOC="1000,00")
        base = dict(NUM_ITEM="1", COD_ITEM="P1", VL_ITEM="1000,00",
                    CST_PIS="01", VL_BC_PIS="1000,00", ALIQ_PIS="1,65",
                    VL_PIS="16,50", CST_COFINS="01",
                    VL_BC_COFINS="1000,00", ALIQ_COFINS="7,6",
                    VL_COFINS="76,00")
        base.update(valores)
        m.reg("A170", **base)
        return m

    def test_regime_misto(self):
        self._recusa(contrib_basico(cod_inc_trib="3"), "dois regimes")

    def test_receita_de_servico(self):
        self._recusa(self._com_a170("1"), "A170")

    def test_servico_tomado_e_receita_sem_contribuicao_nao_impedem(self):
        zero = {"CST_PIS": "06", "VL_BC_PIS": "0", "ALIQ_PIS": "0",
                "VL_PIS": "0", "CST_COFINS": "06", "VL_BC_COFINS": "0",
                "ALIQ_COFINS": "0", "VL_COFINS": "0"}
        for m in (self._com_a170("0"), self._com_a170("1", **zero)):
            doc = SpedDocument.de_texto(m.texto())
            self.assertEqual(doc.motivo_para_nao_apurar_m(), "")

    def test_ajuste_de_base(self):
        m = contrib_basico()
        n = next(i for i, c in enumerate(m.linhas) if c[0] == "M210")
        m.reg("M215", IND_AJ_BC="0", VL_AJ_BC="54,00", COD_AJ_BC="01")
        m.linhas.insert(n + 1, m.linhas.pop())
        self._recusa(m, "M215")

    def test_ajuste_so_no_campo(self):
        m = contrib_basico()
        m.alterar("M610", VL_AJUS_REDUC="3,00")
        self._recusa(m, "VL_AJUS_REDUC de M610")


if __name__ == "__main__":
    unittest.main()
