# -*- coding: utf-8 -*-
"""O catálogo das ferramentas: grupos por assunto, nomes claros e a
descrição de cada uma (spec 2026-12-12-catalogo-de-ferramentas)."""

import unittest

from sped_tables.interface import acoes
from sped_tables.interface.acoes import (
    GRUPO_ARQUIVO, GRUPO_CADASTROS, GRUPO_EMPRESA, GRUPO_ICMS,
    GRUPO_INVENTARIO, GRUPO_NOTAS, GRUPO_PIS_COFINS, GRUPO_XML,
)

# atributo: (grupo, rótulo) — na ordem da tela das ferramentas
CATALOGO = (
    ("act_credito_st", GRUPO_ICMS,
     "Zerar ICMS normal das compras com ST…"),
    ("act_alterar_icms", GRUPO_ICMS, "Alterar ICMS em massa…"),
    ("act_recalc_icms", GRUPO_ICMS, "Recalcular ICMS dos itens (C170)…"),
    ("act_recalc_c190_massa", GRUPO_ICMS,
     "Recalcular totalizadores (C190)…"),
    ("act_apuracao_icms", GRUPO_ICMS,
     "Recalcular crédito e débito ICMS(E110)"),
    ("act_verificar_cst", GRUPO_PIS_COFINS,
     "Conferir o CST de PIS/COFINS pelo NCM…"),
    ("act_alterar_pis_cofins", GRUPO_PIS_COFINS,
     "Alterar PIS/COFINS em massa…"),
    ("act_recalc_m", GRUPO_PIS_COFINS,
     "Recalcular PIS/COFINS (bloco M)…"),
    ("act_0200_erp", GRUPO_CADASTROS, "Obter produtos do sistema* (0200)…"),
    ("act_0150_erp", GRUPO_CADASTROS,
     "Obter pessoas do sistema* (0150)…"),
    ("act_cod_gen", GRUPO_CADASTROS, "Preencher (COD_GEN) pelo NCM (0200)…"),
    ("act_cod_cta", GRUPO_CADASTROS, "Preencher conta contábil…"),
    ("act_itens_sem_ref", GRUPO_CADASTROS,
     "Remover produtos não vinculados (0200)…"),
    ("act_alterar_datas", GRUPO_NOTAS,
     "Alterar datas (emissão/entrada/saída)…"),
    ("act_fundir_chaves", GRUPO_NOTAS, "Juntar resumos repetidos na mesma nota…"),
    ("act_comparar_impostos", GRUPO_NOTAS,
     "Comparar (SPED ICMS ↔ SPED PIS/COFINS)…"),
    ("act_comparar_xmls", GRUPO_XML, "Importar XMLs…"),
    ("act_gerar_xml", GRUPO_XML, "Gerar a partir dos XMLs…"),
    ("act_organizar_xmls", GRUPO_XML, "Organizar os XMLs importados…"),
    ("act_importar_inventario", GRUPO_INVENTARIO,
     "Importar o inventário (bloco H)…"),
    ("act_empresa", GRUPO_EMPRESA,
     "Empresa/Regime…"),
    ("act_registros", GRUPO_ARQUIVO, "Registros do arquivo"),
    ("act_versoes", GRUPO_ARQUIVO, "Versões do arquivo…"),
)


class TestCatalogo(unittest.TestCase):
    def test_catalogo_da_spec(self):
        grupos = dict(acoes.GRUPOS)
        na_tabela = [(a.atributo, a.onde, a.rotulo) for a in acoes.ACOES
                     if a.onde in grupos]
        self.assertEqual(na_tabela, list(CATALOGO))

    def test_grupos_na_ordem(self):
        self.assertEqual([t for _g, t in acoes.GRUPOS],
                         ["ICMS", "PIS/COFINS", "Cadastros", "Notas",
                          "XMLs", "Inventário", "Empresa", "Arquivo"])

    def test_imposto_do_arquivo_vem_primeiro(self):
        for layout, dois in (("ICMS", ["ICMS", "PIS/COFINS"]),
                             ("CONTRIB", ["PIS/COFINS", "ICMS"])):
            titulos = [t for _c, t, _a in
                       acoes.grupos_da_tela(layout, "full")]
            resto = ["Cadastros", "Notas", "XMLs"] + \
                (["Inventário"] if layout == "ICMS" else []) + \
                ["Empresa", "Arquivo"]
            self.assertEqual(titulos, dois + resto)

    def test_os_dois_impostos_inteiros_nos_dois_leiautes(self):
        for layout in ("ICMS", "CONTRIB"):
            g = {c: [a.atributo for a in l]
                 for c, _t, l in acoes.grupos_da_tela(
                     layout, "quick", versao="0.1.0-dev")}
            self.assertEqual(len(g[acoes.GRUPO_ICMS]), 5)
            self.assertEqual(len(g[acoes.GRUPO_PIS_COFINS]), 3)

    def test_mora_no_outro_so_para_imposto(self):
        pa = acoes.por_atributo
        self.assertTrue(acoes.mora_no_outro(pa("act_recalc_m"), "ICMS"))
        self.assertTrue(acoes.mora_no_outro(pa("act_recalc_icms"), "CONTRIB"))
        self.assertFalse(acoes.mora_no_outro(pa("act_recalc_m"), "CONTRIB"))
        self.assertFalse(acoes.mora_no_outro(pa("act_cod_gen"), "CONTRIB"))
        self.assertFalse(acoes.mora_no_outro(pa("act_recalc_m"), None))

    def test_arquivo_por_modo(self):
        def arq(modo):
            return [a.atributo
                    for c, _t, l in acoes.grupos_da_tela("ICMS", modo)
                    if c == acoes.GRUPO_ARQUIVO for a in l]
        self.assertEqual(arq("quick"), ["act_registros"])
        self.assertEqual(arq("full"), ["act_registros", "act_versoes"])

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
                         "Recalcular PIS/COFINS (bloco M)")
        self.assertEqual(acoes.nome(acoes.por_atributo("act_apuracao_icms")),
                         "Recalcular crédito e débito ICMS(E110)")


if __name__ == "__main__":
    unittest.main()
