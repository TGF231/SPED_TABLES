# -*- coding: utf-8 -*-
"""As caixas em relevo da tela das ferramentas."""

import unittest

from tests.test_interface import TEM_QT, _app


@unittest.skipUnless(TEM_QT, "PyQt6 não instalado")
class TestAreaDeCaixas(unittest.TestCase):

    def setUp(self):
        self.app = _app()
        from sped_tables.interface.area_caixas import AreaDeCaixas
        from sped_tables.interface.cartao_ferramenta import CartaoFerramenta
        self.area = AreaDeCaixas()
        self.addCleanup(self.area.close)
        self.grupos = [
            (titulo, [CartaoFerramenta("%s %d" % (titulo, i))
                      for i in range(quantos)])
            for titulo, quantos in (("ICMS", 5), ("PIS/COFINS", 3),
                                    ("Notas", 2))]
        self.area.definir(self.grupos)
        self.cartoes = [c for _t, lista in self.grupos for c in lista]

    def test_cartoes_dentro_da_caixa_sem_sobrepor(self):
        a = self.area.rearranjar(900, 600)
        self.assertTrue(a.cabe)
        caixas = [lista[0].parentWidget() for _t, lista in self.grupos]
        for caixa, (_t, lista) in zip(caixas, self.grupos):
            for c in lista:
                self.assertIs(c.parentWidget(), caixa)
                self.assertTrue(caixa.rect().contains(c.geometry()))
            for i, c in enumerate(lista):
                for outro in lista[i + 1:]:
                    self.assertFalse(c.geometry().intersects(outro.geometry()))
        for linha in a.linhas:
            geos = [caixas[i].geometry() for i in linha]
            self.assertEqual(len({g.height() for g in geos}), 1)
            # a linha preenche a largura
            self.assertEqual(geos[0].left(), 0)
            self.assertEqual(geos[-1].right(), 899)

    def test_rearranjar_nao_recria_os_cartoes(self):
        self.area.rearranjar(900, 600)
        pais = [c.parentWidget() for c in self.cartoes]
        a = self.area.rearranjar(300, 100)
        self.assertEqual([c.parentWidget() for c in self.cartoes], pais)
        self.assertFalse(a.cabe)
        self.assertEqual(self.area.minimumHeight(), a.altura)
        self.assertIs(self.area.arranjo, a)

    def test_definir_de_novo_tira_as_caixas_antigas(self):
        from sped_tables.interface.cartao_ferramenta import CartaoFerramenta
        self.area.definir([("Uma", [CartaoFerramenta("Só")])])
        self.area.rearranjar(900, 600)
        from PyQt6.QtCore import Qt
        from PyQt6.QtWidgets import QFrame
        caixas = self.area.findChildren(
            QFrame, options=Qt.FindChildOption.FindDirectChildrenOnly)
        self.assertEqual(len(caixas), 1)


if __name__ == "__main__":
    unittest.main()
