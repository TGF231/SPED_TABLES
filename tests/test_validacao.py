# -*- coding: utf-8 -*-
"""Validação por domínio de campo (domínios embutidos, sem o PVA)."""

import unittest

from sped_tables.dominio import validacao
from sped_tables.dominio.sped_model import SpedDocument
from tests.fabrica import PastaTemporaria, icms_basico


def _doc(montador):
    with PastaTemporaria() as p:
        return SpedDocument.carregar(montador.gravar(p))


def _com(tipo, **valores):
    """ICMS básico com campos trocados no primeiro registro `tipo`."""
    m = icms_basico()
    nomes = m.tabela[tipo]
    alvo = next(c for c in m.linhas if c[0] == tipo)
    for nome, v in valores.items():
        alvo[nomes.index(nome)] = v
    return _doc(m)


def _achados(doc, campo):
    return [o for o in validacao.validar(doc) if o.campo == campo]


class TestDominios(unittest.TestCase):

    def test_arquivo_limpo_nao_acusa(self):
        self.assertEqual(validacao.validar(_doc(icms_basico())), [])

    def test_ncm_sem_um_digito_tem_sugestao(self):
        (o,) = _achados(_com("0200", COD_NCM="4012010"), "COD_NCM")
        self.assertEqual(o.sugestao, "04012010")

    def test_ncm_sem_dois_digitos_nao_inventa(self):
        (o,) = _achados(_com("0200", COD_NCM="401201"), "COD_NCM")
        self.assertIsNone(o.sugestao)

    def test_null_do_erp_sugere_esvaziar(self):
        (o,) = _achados(_com("0200", COD_NCM="NULL"), "COD_NCM")
        self.assertEqual(o.sugestao, "")

    def test_numero_com_ponto(self):
        (o,) = _achados(_com("C170", VL_ITEM="11.24"), "VL_ITEM")
        self.assertEqual(o.sugestao, "11,24")

    def test_cst_icms_aponta_mas_nao_sugere(self):
        (o,) = _achados(_com("C170", CST_ICMS="999"), "CST_ICMS")
        self.assertIsNone(o.sugestao)

    def test_csosn_de_tres_digitos_e_aceito(self):
        # a tabela única do PVA lista 101/102/201/202/900 como válidos
        self.assertEqual(_achados(_com("C170", CST_ICMS="102"), "CST_ICMS"),
                         [])

    def test_cst_de_combustivel_de_2023_e_aceito(self):
        for cst in ("002", "015", "053", "061"):
            with self.subTest(cst=cst):
                self.assertEqual(
                    _achados(_com("C170", CST_ICMS=cst), "CST_ICMS"), [])

    def test_cfop_e_data(self):
        self.assertTrue(_achados(_com("C170", CFOP="4102"), "CFOP"))
        self.assertTrue(_achados(_com("C100", DT_DOC="31022026"), "DT_DOC"))

    def test_vazio_nao_e_erro_de_dominio(self):
        self.assertEqual(_achados(_com("0200", COD_NCM=""), "COD_NCM"), [])


class TestNumeroComoOPvaLe(unittest.TestCase):
    """O validador de tipo do PVA: só dígitos e vírgula, sem sinal, com no
    máximo as casas decimais do leiaute."""

    def setUp(self):
        self.qtd = validacao.DominioFormato("QTD", "N", "", "3")
        self.valor = validacao.DominioFormato("VL_ITEM", "N", "", "2")

    def test_negativo_e_acusado_e_vira_zero(self):
        for dom, v, zero in ((self.qtd, "-481", "0"),
                             (self.qtd, "-1,23456", "0,000"),
                             (self.valor, "-7,15", "0,00")):
            motivo, sugestao = dom.avaliar(v)
            self.assertIn("negativo", motivo)
            self.assertEqual(sugestao, zero)
        self.assertEqual(validacao._num_sugerido("-7.15"), "0,00")

    def test_zero_com_sinal_perde_o_sinal(self):
        self.assertEqual(self.qtd.avaliar("-0")[1], "0")
        self.assertEqual(self.valor.avaliar("-0,00")[1], "0,00")

    def test_casas_a_mais(self):
        self.assertEqual(self.qtd.avaliar("1,234"), (None, None))
        self.assertEqual(self.qtd.avaliar("1,23400")[1], "1,234")
        motivo, sugestao = self.qtd.avaliar("1,2345")
        self.assertIn("4 casas", motivo)
        self.assertIsNone(sugestao)              # arredondar muda o valor
        self.assertEqual(self.qtd.propor("1,2345"), "1,235")

    def test_sem_leiaute_o_sinal_tambem_e_acusado(self):
        self.assertIsNotNone(
            validacao._dominio_do_campo("VL_ITEM").avaliar("-1,00")[0])


class TestNormalizar(unittest.TestCase):

    def test_grava_so_o_que_tem_conserto(self):
        doc = _com("0200", COD_NCM="4012010", CEST="12")
        achados = validacao.validar(doc)
        r = validacao.normalizar(doc, achados)
        self.assertEqual(r["por_campo"], {"COD_NCM": 1})
        self.assertEqual(validacao.validar(doc)[0].campo, "CEST")

    def test_campo_mudado_depois_da_verificacao_fica(self):
        doc = _com("0200", COD_NCM="4012010")
        achados = validacao.validar(doc)
        reg = next(r for r in doc.registros if r.reg == "0200")
        reg.set_valor(doc._ix("0200", "COD_NCM"), "12345678")
        self.assertEqual(validacao.normalizar(doc, achados)["campos"], 0)
        self.assertEqual(reg.valor(doc._ix("0200", "COD_NCM")), "12345678")


class TestDecisaoFiscal(unittest.TestCase):
    """CST_ICMS e CFOP vindos de tabela do PVA: aponta, nunca sugere."""

    def test_cst_icms_so_de_zeros_nao_vira_esvaziar(self):
        d = validacao.dominio_de_tabela("CST_ICMS", "CST do ICMS",
                                        {"000", "060"}, "t", "1")
        motivo, sugestao = d.avaliar("0")
        self.assertIn("zeros", motivo)
        self.assertIsNone(sugestao)
        # completar o zero seria escolher a origem da mercadoria
        self.assertIsNone(d.avaliar("60")[1])

    def test_cst_icms_sem_zeros_vira_proposta_e_nao_sugestao(self):
        # o ERP gravou o CST como número: 0 é o 000. A pessoa confirma na
        # tela; o normalizar em lote não grava
        d = validacao.dominio_de_tabela("CST_ICMS", "CST do ICMS",
                                        {"000", "060"}, "t", "1")
        self.assertEqual(d.propor("0"), "000")
        self.assertEqual(d.propor("60"), "060")
        self.assertIsNone(d.propor("7"))          # 007 não existe
        self.assertIn("zeros à esquerda", d.avaliar("0")[0])

    def test_proposta_chega_na_ocorrencia_e_normalizar_ignora(self):
        doc = _com("C170", CST_ICMS="0")
        (o,) = _achados(doc, "CST_ICMS")
        self.assertIsNone(o.sugestao)
        self.assertEqual(o.proposta, "000")
        self.assertEqual(validacao.normalizar(doc, [o])["campos"], 0)

    def test_corrigir_grava_o_valor_confirmado(self):
        doc = _com("C170", CST_ICMS="0")
        (o,) = _achados(doc, "CST_ICMS")
        r = validacao.corrigir(doc, [(o, o.proposta)])
        self.assertEqual(r["por_campo"], {"CST_ICMS": 1})
        self.assertEqual(_achados(doc, "CST_ICMS"), [])

    def test_corrigir_respeita_campo_mudado_depois(self):
        doc = _com("C170", CST_ICMS="0")
        (o,) = _achados(doc, "CST_ICMS")
        reg = next(r for r in doc.registros if r.reg == "C170")
        reg.set_valor(o.indice, "060")
        self.assertEqual(validacao.corrigir(doc, [(o, "000")])["campos"], 0)
        self.assertEqual(reg.valor(o.indice), "060")

    def test_cfop_nao_e_sugerido(self):
        d = validacao.dominio_de_tabela("CFOP", "CFOP", {"1102", "5102"})
        self.assertIsNone(d.avaliar("0000")[1])

    def test_outros_campos_continuam_sugerindo(self):
        d = validacao.dominio_de_tabela("CEST", "CEST", {"0100100"})
        self.assertEqual(d.avaliar("0000000")[1], "")
        self.assertEqual(d.avaliar("100100")[1], "0100100")


if __name__ == "__main__":
    unittest.main()
