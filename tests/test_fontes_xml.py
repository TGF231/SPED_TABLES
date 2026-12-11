# -*- coding: utf-8 -*-
"""As fontes de XML de uma empresa: pastas e conexões do ERP."""

import unittest

from sped_tables.dominio import empresas, fontes_xml
from sped_tables.dominio.fontes_xml import FonteXml


class TestFontes(unittest.TestCase):
    def test_ida_e_volta_da_lista(self):
        fontes = [FonteXml("pasta", r"C:\XML\entrada"),
                  FonteXml("erp", "Loja 1")]
        self.assertEqual(fontes_xml.de_lista(fontes_xml.para_lista(fontes)),
                         fontes)

    def test_tipo_desconhecido_e_recusado(self):
        with self.assertRaises(ValueError) as cm:
            fontes_xml.de_lista([{"tipo": "ftp", "destino": "x"}])
        self.assertIn("ftp", str(cm.exception))

    def test_destino_vazio_e_recusado(self):
        with self.assertRaises(ValueError):
            fontes_xml.de_lista([{"tipo": "pasta", "destino": "  "}])

    def test_pasta_repetida_conta_uma_vez(self):
        fontes = fontes_xml.de_lista([
            {"tipo": "pasta", "destino": r"C:\XML\Entrada"},
            {"tipo": "pasta", "destino": "c:\\xml\\entrada\\"},
            {"tipo": "erp", "destino": "Loja 1"},
            {"tipo": "erp", "destino": "Loja 1"},
        ])
        self.assertEqual([f.tipo for f in fontes], ["pasta", "erp"])
        self.assertEqual(fontes[0].destino, r"C:\XML\Entrada")

    def test_descricao(self):
        self.assertEqual(FonteXml("pasta", r"C:\X").descricao(),
                         r"pasta C:\X")
        self.assertEqual(FonteXml("erp", "Loja").descricao(),
                         "banco do ERP (Loja)")


class TestFontesNaEmpresa(unittest.TestCase):
    def test_cadastro_antigo_sem_o_campo_carrega(self):
        emp = empresas.de_registro("11222333000181", {"nome": "X"})
        self.assertEqual(emp.fontes_xml, [])

    def test_fontes_vao_e_voltam_pelo_cadastro(self):
        emp = empresas.Empresa(cnpj="11222333000181", fontes_xml=[
            {"tipo": "pasta", "destino": r"C:\XML"}])
        volta = empresas.de_registro(emp.cnpj, empresas.para_registro(emp))
        self.assertEqual(fontes_xml.de_lista(volta.fontes_xml),
                         [FonteXml("pasta", r"C:\XML")])

    def test_lixo_no_campo_nao_quebra_o_cadastro(self):
        emp = empresas.de_registro("11222333000181", {
            "fontes_xml": [{"tipo": "ftp", "destino": "x"}, "lixo",
                           {"tipo": "pasta", "destino": r"C:\XML"}]})
        self.assertEqual(emp.fontes_xml,
                         [{"tipo": "pasta", "destino": r"C:\XML"}])
        self.assertEqual(empresas.de_registro(
            "11222333000181", {"fontes_xml": "lixo"}).fontes_xml, [])


if __name__ == "__main__":
    unittest.main()
