# -*- coding: utf-8 -*-
"""O Guia das ferramentas: o catálogo por grupo, com a descrição, e o que
está em construção."""

import os
import unittest
from unittest import mock

from PyQt6.QtWidgets import QLabel

from sped_tables.interface import acoes
from tests.fabrica import PastaTemporaria
from tests.test_interface import _app


def _textos(dlg):
    return [l.text() for l in dlg.findChildren(QLabel)]


class TestGuiaFerramentas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def _guia(self, modo="full", release=False):
        from sped_tables.interface.dialogos.guia_ferramentas import (
            DialogoGuiaFerramentas)
        with mock.patch("sped_tables.version.e_release",
                        lambda *_a, **_k: release):
            return DialogoGuiaFerramentas(modo, None)

    def test_secoes_na_ordem_e_em_construcao_no_fim(self):
        dlg = self._guia()
        com_acao = {a.onde for a in acoes.visiveis(modo="full")}
        esperadas = [t for g, t in acoes.GRUPOS if g in com_acao]
        self.assertEqual(dlg.secoes, esperadas + ["Em construção"])
        textos = " ".join(_textos(dlg))
        for _grupo, texto in acoes.EM_CONSTRUCAO:
            self.assertIn(texto, textos)
        self.assertIn(acoes.por_atributo("act_recalc_m").descricao, textos)

    def test_quick_nao_mostra_o_que_e_so_do_full(self):
        textos = _textos(self._guia("quick"))
        self.assertNotIn("Organizar os XMLs de compra em pastas", textos)
        self.assertIn("Dados da empresa e regime de tributação", textos)

    def test_release_some_o_que_nao_esta_pronto(self):
        textos = _textos(self._guia(release=True))
        self.assertNotIn("Gerar o SPED do mês a partir dos XMLs", textos)

    def test_selo_do_leiaute(self):
        dlg = self._guia()
        textos = _textos(dlg)
        i = textos.index("Refazer a apuração de PIS/COFINS do mês (bloco M)")
        self.assertIn("Só EFD Contribuições", textos[i:i + 3])
        i = textos.index("Refazer a apuração do ICMS do mês (E110)")
        self.assertIn("Só EFD ICMS/IPI", textos[i:i + 3])

    def test_acao_na_barra_abre_o_guia(self):
        from sped_tables.interface.janela import JanelaPrincipal
        a = acoes.por_atributo("act_guia")
        self.assertEqual(a.onde, acoes.BARRA)
        self.assertLess(acoes.DEPOIS_DO_MENU.index("act_guia"),
                        acoes.DEPOIS_DO_MENU.index("act_abrir_pva"))
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "full"}):
            j = JanelaPrincipal()
            self.assertTrue(j.act_guia.isEnabled())
            j.act_guia.trigger()
            self.assertIn("DialogoGuiaFerramentas", j._janelas)
            j.close()


if __name__ == "__main__":
    unittest.main()
