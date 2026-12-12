# -*- coding: utf-8 -*-
"""O catálogo das ferramentas: grupos por assunto, nomes claros e a
descrição de cada uma (spec 2026-12-12-catalogo-de-ferramentas)."""

import unittest

from sped_tables.interface import acoes
from sped_tables.interface.acoes import (
    GRUPO_CADASTROS, GRUPO_EMPRESA, GRUPO_ICMS, GRUPO_INVENTARIO,
    GRUPO_NOTAS, GRUPO_PIS_COFINS, GRUPO_XML,
)

# atributo: (grupo, rótulo) — copiado da spec, na ordem dela
CATALOGO = (
    ("act_xmls", GRUPO_XML, "Escolher os XMLs do período…"),
    ("act_conferir_itens", GRUPO_XML,
     "Comparar os itens das notas com os XMLs…"),
    ("act_conferir_c190", GRUPO_XML,
     "Comparar o resumo de ICMS com os XMLs (C190)…"),
    ("act_validar_c175_65", GRUPO_XML,
     "Comparar o resumo da NFC-e com os XMLs (C175)…"),
    ("act_datas_xml", GRUPO_XML,
     "Corrigir datas e notas de outro mês pelos XMLs…"),
    ("act_reducao_xml", GRUPO_XML,
     "Calcular a redução de base das compras pelos XMLs…"),
    ("act_gerar_xml", GRUPO_XML, "Gerar o SPED do mês a partir dos XMLs…"),
    ("act_regenerar_entradas", GRUPO_XML,
     "Refazer as notas de compra a partir dos XMLs…"),
    ("act_c170_ficticios_icms", GRUPO_XML,
     "Criar itens provisórios da NFC-e pelos XMLs…"),
    ("act_remover_ficticios_icms", GRUPO_XML,
     "Remover os itens provisórios da NFC-e"),
    ("act_importar_xml", GRUPO_XML,
     "Montar o resumo da NFC-e pelos XMLs (C175)…"),
    ("act_organizar_xmls", GRUPO_XML, "Organizar os XMLs de compra em pastas"),
    ("act_credito_st", GRUPO_ICMS,
     "Tirar o crédito de ICMS das compras com ST…"),
    ("act_recalc_icms", GRUPO_ICMS, "Recalcular o ICMS de cada item (C170)…"),
    ("act_recalc_c190_massa", GRUPO_ICMS,
     "Refazer o resumo de ICMS das notas (C190)…"),
    ("act_apuracao_icms", GRUPO_ICMS,
     "Refazer a apuração do ICMS do mês (E110)"),
    ("act_verificar_cst", GRUPO_PIS_COFINS,
     "Conferir o CST de PIS/COFINS pelo NCM…"),
    ("act_alterar_pis_cofins", GRUPO_PIS_COFINS,
     "Trocar CST e alíquota de PIS/COFINS em lote…"),
    ("act_regenerar_c175_65", GRUPO_PIS_COFINS,
     "Refazer o resumo da NFC-e a partir dos itens (C175)…"),
    ("act_recalc_m", GRUPO_PIS_COFINS,
     "Refazer a apuração de PIS/COFINS do mês (bloco M)…"),
    ("act_empresa", GRUPO_EMPRESA,
     "Dados da empresa e regime de tributação…"),
    ("act_0200_erp", GRUPO_CADASTROS, "Atualizar produtos pelo ERP (0200)…"),
    ("act_0150_erp", GRUPO_CADASTROS,
     "Atualizar clientes e fornecedores pelo ERP (0150)…"),
    ("act_cod_gen", GRUPO_CADASTROS, "Preencher o gênero do produto pelo NCM…"),
    ("act_cod_cta", GRUPO_CADASTROS, "Preencher a conta contábil que falta…"),
    ("act_itens_sem_ref", GRUPO_CADASTROS,
     "Produtos cadastrados que nenhuma nota usa…"),
    ("act_alterar_datas", GRUPO_NOTAS,
     "Alterar datas de emissão e de entrada/saída…"),
    ("act_fundir_chaves", GRUPO_NOTAS, "Juntar resumos repetidos na mesma nota…"),
    ("act_importar_inventario", GRUPO_INVENTARIO,
     "Importar o inventário de estoque (bloco H)…"),
)


class TestCatalogo(unittest.TestCase):
    def test_catalogo_da_spec(self):
        grupos = dict(acoes.GRUPOS)
        na_tabela = [(a.atributo, a.onde, a.rotulo) for a in acoes.ACOES
                     if a.onde in grupos]
        self.assertEqual(na_tabela, list(CATALOGO))

    def test_grupos_na_ordem(self):
        self.assertEqual([t for _g, t in acoes.GRUPOS],
                         ["XMLs", "ICMS Direto", "PIS/COFINS Direto",
                          "Empresa e regime", "Cadastros", "Notas",
                          "Inventário"])
        self.assertEqual(acoes.MENUS[-1], (acoes.MENU_CONFIG, "Configurações"))

    def test_toda_ferramenta_tem_descricao(self):
        grupos = dict(acoes.GRUPOS)
        for a in acoes.ACOES:
            if a.onde not in grupos:
                continue
            with self.subTest(a.atributo):
                self.assertTrue(a.descricao.endswith("."))
                self.assertGreaterEqual(len(a.descricao), 40)
                self.assertLessEqual(len(a.descricao), 240)
                self.assertNotIn("você", a.descricao.lower())

    def test_dica_e_rich_text_escapado(self):
        a = acoes.Acao("x", "X", "x", descricao="A < B")
        self.assertEqual(acoes.dica(a), "<p>A &lt; B</p>")
        self.assertEqual(acoes.dica(acoes.Acao("x", "X", "x")), "")

    def test_por_atributo_e_nome(self):
        self.assertEqual(acoes.nome(acoes.por_atributo("act_recalc_m")),
                         "Refazer a apuração de PIS/COFINS do mês (bloco M)")
        self.assertEqual(acoes.nome(acoes.por_atributo("act_apuracao_icms")),
                         "Refazer a apuração do ICMS do mês (E110)")


if __name__ == "__main__":
    unittest.main()
