# -*- coding: utf-8 -*-
"""Trocar CST e alíquota de ICMS em lote (projeto 2): itens (C170) e o
resumo das notas sem itens (C190 da NFC-e), com o C190 e os totais das
notas tocadas refeitos."""

import unittest

from sped_tables.dominio.sped_model import CamposInvalidos, SpedDocument
from tests.fabrica import PastaTemporaria, icms_basico


def _doc(m):
    with PastaTemporaria() as p:
        return SpedDocument.carregar(m.gravar(p))


def _icms_com_nfce():
    """A entrada de `icms_basico` mais uma NFC-e de saída sem itens, com
    dois grupos no C190 (CST 000 a 18% e CST 060, mesmo CFOP)."""
    m = icms_basico()
    m.linhas = [c for c in m.linhas if c[0] != "E100"]
    m.reg("C100", IND_OPER="1", IND_EMIT="0", COD_MOD="65", COD_SIT="00",
          SER="1", NUM_DOC="900", DT_DOC="10082026", VL_DOC="50,00",
          IND_PGTO="0", VL_MERC="50,00", IND_FRT="9", VL_BC_ICMS="30,00",
          VL_ICMS="5,40")
    m.reg("C190", CST_ICMS="000", CFOP="5102", ALIQ_ICMS="18",
          VL_OPR="30,00", VL_BC_ICMS="30,00", VL_ICMS="5,40",
          VL_BC_ICMS_ST="0", VL_ICMS_ST="0", VL_RED_BC="0", VL_IPI="0")
    m.reg("C190", CST_ICMS="060", CFOP="5102", ALIQ_ICMS="0",
          VL_OPR="20,00", VL_BC_ICMS="0", VL_ICMS="0", VL_BC_ICMS_ST="0",
          VL_ICMS_ST="0", VL_RED_BC="0", VL_IPI="0")
    m.reg("E100", DT_INI="01082026", DT_FIN="31082026")
    return m


def _valores(doc, reg, campo):
    i = doc._ix(reg, campo)
    return [r.valor(i) for r in doc.registros if r.reg == reg]


class TestAlvos(unittest.TestCase):
    def test_itens_e_resumo_das_notas_sem_itens(self):
        doc = _doc(_icms_com_nfce())
        alvos = doc.alvos_icms()
        self.assertEqual(sorted(r.reg for r in alvos),
                         ["C170"] * 3 + ["C190"] * 2)

    def test_filtros(self):
        doc = _doc(_icms_com_nfce())
        self.assertEqual([r.reg for r in doc.alvos_icms(escopo="saidas")],
                         ["C190", "C190"])
        self.assertEqual(len(doc.alvos_icms(escopo="entradas")), 3)
        self.assertEqual(len(doc.alvos_icms(cst="60")), 1)     # 060
        self.assertEqual(len(doc.alvos_icms(cfop="5102")), 2)
        self.assertEqual(len(doc.alvos_icms(cfop="1102")), 3)
        self.assertEqual(len(doc.alvos_icms(aliq_de=18)), 4)
        self.assertEqual(len(doc.alvos_icms(notas=["123"])), 3)
        self.assertEqual(len(doc.alvos_icms(modelos=["65"])), 2)


class TestAlterar(unittest.TestCase):
    def test_troca_aliquota_nos_itens_e_refaz_o_resumo(self):
        doc = _doc(icms_basico())
        res = doc.alterar_icms(aliq_de=18, aliq_para=12)
        self.assertEqual(res["itens"], 3)
        self.assertEqual(_valores(doc, "C170", "VL_ICMS"), ["1,20"] * 3)
        self.assertEqual(_valores(doc, "C190", "ALIQ_ICMS"), ["12,00"])
        self.assertEqual(_valores(doc, "C190", "VL_ICMS"), ["3,60"])
        self.assertEqual(_valores(doc, "C100", "VL_ICMS"), ["3,60"])
        self.assertEqual(res["delta_icms"], -1.8)

    def test_cst_sem_debito_zera_base_aliquota_e_valor(self):
        doc = _doc(icms_basico())
        doc.alterar_icms(notas=["123"], para_cst="060")
        self.assertEqual(_valores(doc, "C170", "CST_ICMS"), ["060"] * 3)
        self.assertEqual(_valores(doc, "C170", "VL_BC_ICMS"), ["0,00"] * 3)
        self.assertEqual(_valores(doc, "C170", "ALIQ_ICMS"), [""] * 3)
        self.assertEqual(_valores(doc, "C190", "VL_ICMS"), ["0,00"])

    def test_nfce_troca_no_resumo_e_funde_o_grupo_repetido(self):
        """CST 060 vira 000 a 18% num grupo que já existe na nota: os dois
        C190 viram um só, com a soma, e o C100 acompanha."""
        doc = _doc(_icms_com_nfce())
        res = doc.alterar_icms(modelos=["65"], cst="060", para_cst="000",
                               aliq_para=18, base="gerar")
        self.assertEqual(res["resumos"], 1)
        nfce = [r for r in doc.registros if r.reg == "C100"][1]
        c190 = [f for f in nfce.filhos if f.reg == "C190"]
        self.assertEqual(len(c190), 1)
        ix = doc._ix
        self.assertEqual(c190[0].valor(ix("C190", "VL_OPR")), "50,00")
        self.assertEqual(c190[0].valor(ix("C190", "VL_BC_ICMS")), "50,00")
        self.assertEqual(c190[0].valor(ix("C190", "VL_ICMS")), "9,00")
        self.assertEqual(nfce.valor(ix("C100", "VL_ICMS")), "9,00")

    def test_icms_st_nao_e_tocado(self):
        doc = _doc(icms_basico(itens=[{"COD_ITEM": "P1",
                                       "VL_BC_ICMS_ST": "12,00",
                                       "VL_ICMS_ST": "2,16"}]))
        doc.alterar_icms(aliq_para=12)
        self.assertEqual(_valores(doc, "C170", "VL_ICMS_ST"), ["2,16"])

    def test_sem_alvo_nao_mexe(self):
        doc = _doc(icms_basico())
        antes = doc.gerar_texto()
        res = doc.alterar_icms(cfop="9999", aliq_para=12)
        self.assertTrue(res.get("sem_alvo"))
        self.assertEqual(doc.gerar_texto(), antes)

    def test_numero_invalido_recusa_sem_mexer(self):
        m = icms_basico()
        m.alterar("C170", 1, VL_BC_ICMS="abc")
        doc = _doc(m)
        antes = doc.gerar_texto()
        with self.assertRaises(CamposInvalidos):
            doc.alterar_icms(aliq_para=12)
        self.assertEqual(doc.gerar_texto(), antes)


class TestNaTela(unittest.TestCase):
    """A ação do menu abre o diálogo, a prévia conta e o aplicar grava."""

    def test_pela_acao_do_menu(self):
        import os
        from unittest import mock
        from tests.test_interface import _app, _esperar
        from sped_tables.interface.controladores import icms as ctl
        _app()
        with PastaTemporaria() as p, mock.patch.dict(os.environ, {
                "SPED_TABLES_DADOS": os.path.join(p, "dados")}):
            from sped_tables.interface.janela import JanelaPrincipal
            j = JanelaPrincipal()
            self.assertTrue(j.abrir_caminho(_icms_com_nfce().gravar(p)))
            _esperar()
            j.act_alterar_icms.trigger()
            dlg = j._janelas["DialogoAlterarIcms"]
            self.assertFalse(dlg.b_ok.isEnabled())
            dlg.cb_tipo.setCurrentIndex(2)          # entradas e saídas
            dlg.ed_aliq_de.setText("18")
            dlg.ed_aliq_para.setText("12")
            self.assertIn("3 item(ns) e 1 resumo", dlg.lbl_previa.text())
            avisos = []
            with mock.patch.object(ctl, "informar",
                                   lambda *a, **k: avisos.append(a)):
                dlg.accept()
            self.assertTrue(j.alterado)
            self.assertEqual(_valores(j.doc, "C170", "VL_ICMS"),
                             ["1,20"] * 3)
            self.assertTrue(avisos)
            j.sessao.alterado = False
            j.close()


if __name__ == "__main__":
    unittest.main()
