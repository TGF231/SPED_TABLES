# -*- coding: utf-8 -*-
"""A comparação geral do arquivo com os XMLs: uma lista de diferenças por
seção, com o lado do erro e se a correção é segura (spec
2026-12-12-comparacao-com-xmls-design)."""

import os
import unittest
from unittest import mock

from sped_tables.dominio import comparacao_xml as cx
from sped_tables.dominio import conferencia, empresas, rotinas, xml_fiscal
from sped_tables.dominio.sped_model import EntradaInvalida, SpedDocument
from tests.fabrica import (CNPJ_TESTE, PastaTemporaria, contrib_basico,
                           icms_basico, nfe_xml)


def _doc(m):
    with PastaTemporaria() as p:
        return SpedDocument.carregar(m.gravar(p))


def _nfes(*textos):
    with PastaTemporaria() as p:
        for i, t in enumerate(textos):
            with open(os.path.join(p, "n%d.xml" % i), "w",
                      encoding="utf-8") as fh:
                fh.write(t)
        nfes, _erros = xml_fiscal.ler_pasta(p)
    return nfes


def _comparar(doc, *xmls, empresa=None, **k):
    emp = empresa if empresa is not None else empresas.empresa_do_arquivo(doc)
    return cx.comparar(doc, _nfes(*xmls), emp, **k)


SEM_REGIME = (cx.NOTAS, cx.ITENS, cx.C190, cx.DATAS, cx.REDUCAO)


class TestSecoes(unittest.TestCase):
    def test_secoes_por_leiaute(self):
        self.assertEqual(cx.secoes_do_leiaute("ICMS"),
                         (cx.NOTAS, cx.ITENS, cx.C190, cx.NFCE, cx.DATAS,
                          cx.REDUCAO, cx.REGIME))
        self.assertEqual(cx.secoes_do_leiaute("CONTRIB"),
                         (cx.NOTAS, cx.ITENS, cx.NFCE, cx.DATAS, cx.REGIME))

    def test_titulos_e_lados(self):
        self.assertEqual(cx.TITULOS[cx.C190], "Resumo de ICMS (C190)")
        self.assertEqual(cx.LADOS[cx.NO_XML], "No XML")


class TestComparar(unittest.TestCase):
    def test_nota_igual_nada_a_apontar(self):
        c = _comparar(_doc(icms_basico()), nfe_xml())
        for s in SEM_REGIME:
            self.assertEqual(c.da_secao(s), [], s)
        self.assertEqual(c.xmls, 1)

    def test_valor_divergente_e_seguro_e_no_arquivo(self):
        c = _comparar(_doc(icms_basico()),
                      nfe_xml(itens=[{}, {"vICMS": "2.00"}, {}]))
        (d,) = [d for d in c.da_secao(cx.ITENS) if d.campo == "VL_ICMS"]
        self.assertEqual(d.item, "2")
        self.assertEqual(d.lado, cx.NO_ARQUIVO)
        self.assertTrue(d.segura)
        self.assertEqual(d.sugestao, "2,00")
        self.assertIsInstance(d.origem, conferencia.Divergencia)
        self.assertIn(d, c.seguras())

    def _itens_da_compra(self, item, xml, correlacoes=None):
        doc = _doc(icms_basico(itens=[dict(item, COD_ITEM="P1")]))
        c = _comparar(doc, nfe_xml(itens=[xml]), correlacoes=correlacoes)
        return {d.campo: d for d in c.da_secao(cx.ITENS)}

    def test_imposto_de_compra_sem_credito_nao_e_seguro(self):
        """Uso e consumo e ST entram sem base: o ICMS do fornecedor não é
        crédito da empresa."""
        for cst, cfop in (("090", "1556"), ("060", "1403"), ("000", "1556")):
            difs = self._itens_da_compra(
                {"CST_ICMS": cst, "CFOP": cfop, "VL_BC_ICMS": "0",
                 "ALIQ_ICMS": "0", "VL_ICMS": "0"}, {})
            for campo in ("VL_BC_ICMS", "VL_ICMS"):
                self.assertFalse(difs[campo].segura, (cst, campo))
                self.assertEqual(difs[campo].lado, cx.A_CONFERIR)

    def test_credito_sem_destaque_no_xml_nao_e_zerado(self):
        difs = self._itens_da_compra({}, {"vBC": "0.00", "vICMS": "0.00"})
        self.assertFalse(difs["VL_ICMS"].segura)

    def test_cfop_de_entrada_nunca_e_seguro(self):
        difs = self._itens_da_compra(
            {"CFOP": "1407"}, {"CFOP": "5405"}, {"5405": ["1403"]})
        self.assertEqual(difs["CFOP"].sugestao, "1403")
        self.assertFalse(difs["CFOP"].segura)

    def test_pis_cofins_da_compra_fica_no_regime_da_empresa(self):
        """Fornecedor do presumido (0,65/3) e comprador do real (1,65/7,6):
        o botão trocava o crédito certo pela alíquota do fornecedor."""
        m = contrib_basico()
        m.alterar("C100", 0, NUM_DOC="123")
        doc = _doc(m)
        antes = doc.gerar_texto()
        nfes = _nfes(nfe_xml(itens=[{
            "vProd": "100.00", "pis": ("01", "100.00", "0.65", "0.65"),
            "cofins": ("01", "100.00", "3.00", "3.00")}]))
        emp = empresas.empresa_do_arquivo(doc)
        campos = {d.campo for d in cx.comparar(doc, nfes, emp)
                  .da_secao(cx.ITENS)}
        self.assertIn("ALIQ_PIS", campos)
        cx.corrigir_seguras(doc, nfes, emp)
        self.assertEqual(doc.gerar_texto(), antes)

    def test_cst_divergente_precisa_de_decisao(self):
        c = _comparar(_doc(icms_basico()),
                      nfe_xml(itens=[{"CST": "20"}, {}, {}]))
        (d,) = [d for d in c.da_secao(cx.ITENS) if d.campo.startswith("CST")]
        self.assertEqual(d.lado, cx.A_CONFERIR)
        self.assertFalse(d.segura)

    def test_nota_sem_c100_e_c100_sem_xml(self):
        c = _comparar(_doc(icms_basico()), nfe_xml(
            nnf="999",
            chave="31260811444777000161550010000009991000009990"))
        lados = sorted(d.lado for d in c.da_secao(cx.NOTAS))
        self.assertEqual(lados, sorted([cx.NO_ARQUIVO, cx.SEM_XML]))
        self.assertFalse(any(d.segura for d in c.da_secao(cx.NOTAS)))

    def test_saida_propria_sem_c170_nao_cobra_os_itens(self):
        """No ICMS/IPI a NF-e de emissão própria vai sem C170: os itens do
        XML de saída não são "falta no arquivo"."""
        doc = _doc(icms_basico())
        c100 = next(r for r in doc.registros if r.reg == "C100")
        c100.set_valor(doc._ix("C100", "IND_OPER"), "1")
        c100.set_valor(doc._ix("C100", "IND_EMIT"), "0")
        for r in [r for r in doc.registros if r.reg == "C170"]:
            doc.remover_registro(r)
        c = _comparar(doc, nfe_xml(
            emit=(CNPJ_TESTE, "EMPRESA TESTE LTDA"),
            dest=("11444777000161", "FORNECEDOR TESTE")))
        self.assertEqual(c.da_secao(cx.ITENS), [])

    def test_xml_de_outro_mes_sem_nota_fica_de_fora(self):
        """Pasta com o ano inteiro: o XML sem nota emitido fora do período
        não é "falta no arquivo"; o aviso conta quantos ficaram de fora."""
        c = _comparar(_doc(icms_basico()), nfe_xml(), nfe_xml(
            nnf="999", dhemi="2026-05-10T10:00:00-03:00",
            chave="31260511444777000161550010000009991000009990"))
        self.assertEqual(c.da_secao(cx.NOTAS), [])
        self.assertEqual(c.xmls, 1)
        self.assertTrue(any("fora do período" in a for a in c.avisos))

    def test_lote_sem_nfe_modelo_55_avisa(self):
        c = _comparar(_doc(icms_basico()), nfe_xml(
            mod="65", dest=None,
            chave="31260811444777000161650010000001231000001238"))
        self.assertTrue(any("modelo 55" in a for a in c.avisos))

    def test_data_divergente_e_segura(self):
        c = _comparar(_doc(icms_basico()),
                      nfe_xml(dhemi="2026-08-03T10:00:00-03:00"))
        (d,) = c.da_secao(cx.DATAS)
        self.assertEqual(d.campo, "DT_DOC")
        self.assertEqual((d.valor_xml, d.valor_arquivo),
                         ("03082026", "05082026"))
        self.assertEqual(d.lado, cx.NO_ARQUIVO)
        self.assertTrue(d.segura)
        self.assertIsInstance(d.origem, dict)

    def test_contagem_igual_a_das_conferencias(self):
        m = icms_basico()
        # uma saída sem XML: entra pela conferência de saídas
        m.reg("C100", IND_OPER="1", IND_EMIT="0", COD_PART="F1",
              COD_MOD="55", COD_SIT="00", SER="1", NUM_DOC="777",
              CHV_NFE="31260800000000000000550010000007771000007770",
              DT_DOC="10082026", DT_E_S="10082026", VL_DOC="10,00")
        doc = _doc(m)
        xml = nfe_xml(itens=[{"vICMS": "2.00"}, {"vProd": "11.00"}, {}],
                      dhemi="2026-08-03T10:00:00-03:00")
        c = _comparar(doc, xml)
        nfes = _nfes(xml)
        esperado = 0
        for mov in ("entrada", "saida"):
            r = conferencia.conferir_itens_xml(doc, nfes, movimento=mov,
                                               tributo="ICMS")
            esperado += (len([d for d in r["divergencias"]
                              if d.escopo == "item"])
                         + len(r["sem_c170"]) + len(r["sem_xml"]))
        self.assertEqual(len(c.da_secao(cx.ITENS)), esperado)
        self.assertEqual(len(c.da_secao(cx.DATAS)),
                         len(conferencia.datas_pelo_xml(doc, nfes)))
        self.assertTrue(any(d.lado == cx.SEM_XML and d.nota.endswith("777")
                            for d in c.da_secao(cx.NOTAS)))

    def test_contribuicoes_sem_c190_e_sem_reducao(self):
        doc = _doc(contrib_basico())
        c = _comparar(doc, nfe_xml())
        self.assertNotIn(cx.C190, c.secoes)
        self.assertNotIn(cx.REDUCAO, c.secoes)

    def test_csosn_vai_para_regime_e_e_do_xml(self):
        doc = _doc(icms_basico(itens=[
            {"COD_ITEM": "P1", "CST_ICMS": "101", "ALIQ_ICMS": "0",
             "VL_BC_ICMS": "0", "VL_ICMS": "0"},
            {"COD_ITEM": "P2"}, {"COD_ITEM": "P3"}]))
        c = _comparar(doc, nfe_xml(itens=[{"CSOSN": "101"}, {}, {}]))
        regime = [d for d in c.da_secao(cx.REGIME) if d.rotina == "csosn_cst"]
        self.assertTrue(regime)
        for d in regime:
            self.assertEqual(d.lado, cx.NO_XML)
            self.assertFalse(d.segura)
            self.assertIsInstance(d.origem, rotinas.Ocorrencia)
        uids = {d.uid for d in regime}
        self.assertFalse([d for d in c.da_secao(cx.ITENS)
                          if d.uid in uids and d.campo == "CST_ICMS"])

    def test_rotina_sem_tabela_vira_aviso(self):
        falsa = rotinas.Rotina(
            id="falsa", nome="Rotina que pede tabela", descricao="",
            layouts=("ICMS", "CONTRIB"),
            verificar=lambda doc, empresa, classificador=None: [],
            requer="tabelas_ncm")
        with mock.patch.object(rotinas, "aplicaveis",
                               lambda doc, emp: [falsa]):
            c = _comparar(_doc(icms_basico()), nfe_xml())
        self.assertTrue(any("Rotina que pede tabela" in a for a in c.avisos))

    def test_lote_sem_xml(self):
        doc = _doc(icms_basico())
        c = cx.comparar(doc, [], empresas.empresa_do_arquivo(doc))
        self.assertEqual(c.xmls, 0)
        self.assertEqual(c.diferencas, [])
        self.assertTrue(c.avisos)



class TestCorrigir(unittest.TestCase):
    def _doc_e_xml(self):
        doc = _doc(icms_basico())
        xml = nfe_xml(itens=[{"vICMS": "2.00"}, {"CST": "20"}, {}],
                      dhemi="2026-08-03T10:00:00-03:00")
        return doc, xml, empresas.empresa_do_arquivo(doc)

    def test_corrigir_seguras_aplica_e_some(self):
        doc, xml, emp = self._doc_e_xml()
        res = cx.corrigir_seguras(doc, _nfes(xml), emp)
        self.assertEqual(res.aplicadas[cx.ITENS], 1)
        self.assertEqual(res.aplicadas[cx.DATAS], 1)
        self.assertEqual((res.parou_em, res.erro), ("", ""))
        c = cx.comparar(doc, _nfes(xml), emp)
        self.assertEqual(c.seguras(), [])
        self.assertTrue([d for d in c.da_secao(cx.ITENS)
                         if d.campo.startswith("CST")])

    def test_ordem_fixa_datas_antes_de_itens(self):
        doc, xml, emp = self._doc_e_xml()
        ordem = []
        datas = conferencia.corrigir_datas_pelo_xml
        itens = conferencia.corrigir_pelo_xml
        with mock.patch.object(conferencia, "corrigir_datas_pelo_xml",
                               lambda *a: ordem.append("datas") or datas(*a)), \
                mock.patch.object(conferencia, "corrigir_pelo_xml",
                                  lambda *a: ordem.append("itens") or itens(*a)):
            cx.corrigir_seguras(doc, _nfes(xml), emp)
        self.assertEqual(ordem, ["datas", "itens"])

    def test_correcao_recusada_para_e_diz_onde(self):
        from sped_tables.dominio.sped_model import CamposInvalidos
        doc, xml, emp = self._doc_e_xml()

        def recusa(*_a):
            raise CamposInvalidos([])
        with mock.patch.object(conferencia, "corrigir_pelo_xml", recusa):
            res = cx.corrigir_seguras(doc, _nfes(xml), emp)
        self.assertEqual(res.parou_em, cx.ITENS)
        self.assertTrue(res.erro)
        self.assertEqual(res.aplicadas[cx.DATAS], 1)
        self.assertEqual(cx.comparar(doc, _nfes(xml), emp).da_secao(cx.DATAS),
                         [])

    def test_corrigir_regime_so_as_selecionadas(self):
        recebidas = []
        falsa = rotinas.Rotina(
            id="falsa", nome="Falsa", descricao="", layouts=("ICMS",),
            verificar=lambda doc, emp: [],
            corrigir=lambda doc, emp, oc: recebidas.extend(oc))
        doc = _doc(icms_basico())
        o1, o2 = object(), object()
        difs = [cx.Diferenca(cx.REGIME, "", "", "", "", "", cx.NO_ARQUIVO,
                             "", "", False, None, o, "falsa")
                for o in (o1, o2)]
        with mock.patch.object(rotinas, "ROTINAS", [falsa]):
            res = cx.corrigir(doc, empresas.empresa_do_arquivo(doc),
                              difs[:1])
        self.assertEqual(recebidas, [o1])
        self.assertEqual(res.aplicadas[cx.REGIME], 1)

    def test_regime_conta_o_que_a_rotina_gravou(self):
        falsa = rotinas.Rotina(
            id="falsa", nome="Falsa", descricao="", layouts=("ICMS",),
            verificar=lambda doc, emp: [],
            corrigir=lambda doc, emp, oc: 0)
        doc = _doc(icms_basico())
        difs = [cx.Diferenca(cx.REGIME, "", "", "", "", "", cx.NO_ARQUIVO,
                             "", "", False, None, object(), "falsa")]
        with mock.patch.object(rotinas, "ROTINAS", [falsa]):
            res = cx.corrigir(doc, empresas.empresa_do_arquivo(doc), difs)
        self.assertEqual(res.aplicadas[cx.REGIME], 0)


def _xml_nfce_pis():
    """NFC-e com três itens de R$ 10,00, PIS 1,65% e COFINS 7,6%."""
    item = {"CFOP": "5102", "pis": ("01", "10.00", "1.65", "0.17"),
            "cofins": ("01", "10.00", "7.60", "0.76")}
    return nfe_xml(mod="65", dest=None, itens=[dict(item) for _ in range(3)],
                   emit=(CNPJ_TESTE, "EMPRESA TESTE LTDA"),
                   chave="31260811444777000161650010000001231000001238")


class TestNfce(unittest.TestCase):
    """Fase 2: o resumo da NFC-e (C175 / C190) contra os XMLs dos cupons,
    sem item provisório à vista."""

    def test_secao_nos_dois_leiautes(self):
        self.assertIn(cx.NFCE, cx.secoes_do_leiaute("ICMS"))
        self.assertIn(cx.NFCE, cx.secoes_do_leiaute("CONTRIB"))
        self.assertEqual(cx.TITULOS[cx.NFCE], "Resumo da NFC-e")

    def test_c175_diferente_aparece_com_o_valor_do_xml(self):
        from tests.test_conferencia import _contrib_nfce
        doc = _doc(_contrib_nfce())
        antes = doc.gerar_texto()
        c = _comparar(doc, _xml_nfce_pis())
        difs = {d.campo: d for d in c.da_secao(cx.NFCE)}
        self.assertEqual((difs["VL_PIS"].valor_xml,
                          difs["VL_PIS"].valor_arquivo), ("0,51", "0,50"))
        self.assertFalse(difs["VL_PIS"].segura)
        self.assertEqual(doc.gerar_texto(), antes)      # não altera nada

    def test_refazer_deixa_a_secao_vazia_e_sem_provisorios(self):
        from tests.test_conferencia import _contrib_nfce
        doc = _doc(_contrib_nfce())
        nfes = _nfes(_xml_nfce_pis())
        res = cx.refazer_resumo_nfce(doc, nfes)
        self.assertEqual(res["documentos"], 1)
        self.assertEqual(doc.documentos_65_com_c170(), [])
        emp = empresas.empresa_do_arquivo(doc)
        self.assertEqual(cx.comparar(doc, nfes, emp).da_secao(cx.NFCE), [])

    def test_icms_c190_da_nfce_vai_para_a_secao_propria(self):
        from tests.test_conferencia import icms_nfce, xml_nfce_st
        doc = _doc(icms_nfce())
        c = _comparar(doc, xml_nfce_st())
        self.assertEqual(c.da_secao(cx.C190), [])
        (d,) = c.da_secao(cx.NFCE)
        self.assertEqual((d.campo, d.valor_xml, d.valor_arquivo),
                         ("VL_RED_BC", "6,00", "0,00"))
        cx.refazer_resumo_nfce(doc, _nfes(xml_nfce_st()))
        self.assertEqual(doc.documentos_65_com_c170(), [])
        self.assertEqual(_comparar(doc, xml_nfce_st()).da_secao(cx.NFCE), [])

    def test_recusa_no_meio_nao_deixa_provisorio(self):
        from tests.test_conferencia import _contrib_nfce
        doc = _doc(_contrib_nfce())
        with mock.patch.object(type(doc), "regenerar_c175_de_c170_65",
                               side_effect=EntradaInvalida("x")):
            with self.assertRaises(EntradaInvalida):
                cx.refazer_resumo_nfce(doc, _nfes(_xml_nfce_pis()))
        self.assertEqual(doc.documentos_65_com_c170(), [])

    def test_so_as_notas_escolhidas(self):
        from tests.test_conferencia import _contrib_nfce
        doc = _doc(_contrib_nfce())
        res = cx.refazer_resumo_nfce(doc, _nfes(_xml_nfce_pis()),
                                     notas={("65", "1", "999", "")})
        self.assertEqual(res["documentos"], 0)

    def test_com_sobra_depois_do_9999_a_copia_tambem_recusa(self):
        from tests.fabrica import com_sobra_depois_do_9999
        from tests.test_conferencia import icms_nfce, xml_nfce_st
        doc = SpedDocument.de_texto(com_sobra_depois_do_9999(icms_nfce()))
        c = _comparar(doc, xml_nfce_st())
        self.assertEqual(c.da_secao(cx.NFCE), [])
        self.assertTrue([a for a in c.avisos
                         if "Resumo da NFC-e não conferido" in a
                         and "depois do encerramento" in a], c.avisos)

    def test_com_sobra_refazer_a_nfce_nao_apaga_item(self):
        """A recusa vem antes do `finally` que tira os itens provisórios:
        ele levaria os C170 soltos que a leitura pendurou na NFC-e."""
        from tests.fabrica import com_sobra_depois_do_9999
        from tests.test_conferencia import icms_nfce, xml_nfce_st
        texto = com_sobra_depois_do_9999(icms_nfce()) + "|C170|1|P1|\r\n"
        doc = SpedDocument.de_texto(texto)
        self.assertTrue(doc.documentos_65_com_c170())
        with self.assertRaises(EntradaInvalida):
            cx.refazer_resumo_nfce(doc, _nfes(xml_nfce_st()))
        self.assertEqual(doc.depois_do_9999, 5)


if __name__ == "__main__":
    unittest.main()
