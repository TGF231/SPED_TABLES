# -*- coding: utf-8 -*-
"""Tela da validação de campos: corrigir o valor na própria lista."""

import tempfile
import unittest
from unittest import mock

from tests import fabrica
from tests.test_interface import _app
from sped_tables.dominio import validacao


class TestDialogoValidacao(unittest.TestCase):
    def setUp(self):
        _app()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        from sped_tables.dominio.sped_model import SpedDocument
        m = fabrica.icms_basico()
        alvo = next(c for c in m.linhas if c[0] == "C170")
        alvo[m.tabela["C170"].index("CST_ICMS")] = "0"
        self.doc = SpedDocument.carregar(m.gravar(self.tmp.name))
        self.c170 = next(r for r in self.doc.registros if r.reg == "C170")
        self.ix = self.doc._ix("C170", "CST_ICMS")

    def _dialogo(self):
        from sped_tables.interface.dialogos.verificacao import \
            DialogoValidacao
        dom, _i = validacao.dominios_do_documento(self.doc)
        achados = validacao.validar(self.doc, dominios_pva=dom)
        return DialogoValidacao(self.doc, achados, None)

    def _linha_cst(self, dlg):
        return next(i for i in range(dlg.tab.rowCount())
                    if dlg.tab.item(i, 2).text() == "CST_ICMS")

    def test_proposta_vem_preenchida_e_grava(self):
        dlg = self._dialogo()
        linha = self._linha_cst(dlg)
        self.assertEqual(dlg.tab.item(linha, dlg.COL_CORRIGIR).text(), "000")
        self.assertTrue(dlg.b_gravar.isEnabled())
        self.assertEqual(dlg.b_norm.text(),
                         "Normalizar 0 campo(s) desta lista")
        with mock.patch("sped_tables.interface.dialogos.verificacao."
                        "informar"):
            dlg.b_gravar.click()
        self.assertEqual(self.c170.valor(self.ix), "000")
        self.assertFalse(any(o.campo == "CST_ICMS" for o in dlg.achados))

    def test_valor_digitado_substitui_a_proposta(self):
        dlg = self._dialogo()
        linha = self._linha_cst(dlg)
        dlg.tab.item(linha, dlg.COL_CORRIGIR).setText("060")
        with mock.patch("sped_tables.interface.dialogos.verificacao."
                        "informar"):
            dlg.b_gravar.click()
        self.assertEqual(self.c170.valor(self.ix), "060")

    def test_so_a_coluna_corrigir_e_editavel(self):
        from PyQt6.QtCore import Qt
        dlg = self._dialogo()
        linha = self._linha_cst(dlg)
        editavel = Qt.ItemFlag.ItemIsEditable
        self.assertTrue(dlg.tab.item(linha, dlg.COL_CORRIGIR).flags()
                        & editavel)
        self.assertFalse(dlg.tab.item(linha, 3).flags() & editavel)

    def test_coluna_vazia_nao_grava(self):
        dlg = self._dialogo()
        linha = self._linha_cst(dlg)
        dlg.tab.item(linha, dlg.COL_CORRIGIR).setText("")
        self.assertFalse(dlg.b_gravar.isEnabled())


if __name__ == "__main__":
    unittest.main()
