# -*- coding: utf-8 -*-
"""Cadastro de empresas e as rotinas de conferência por regime."""

import os
import unittest

from sped_tables.infra import cadastro
from sped_tables.dominio import empresas as emp_mod
from sped_tables.dominio import referencias, rotinas
from sped_tables.dominio.sped_model import SpedDocument
from tests.fabrica import CNPJ_TESTE, PastaTemporaria, contrib_basico


def _doc(montador):
    with PastaTemporaria() as p:
        return SpedDocument.carregar(montador.gravar(p))


class TestAliquotaDoCadastro(unittest.TestCase):
    """O cadastro é texto livre e acaba gravado no arquivo fiscal."""

    def test_normaliza_para_o_formato_do_sped(self):
        for entrada, saida in (("1.65", "1,65"), ("7.6", "7,6"), ("3", "3"),
                               ("3,00", "3"), ("0,65", "0,65"), ("", ""),
                               ("abc", "abc")):
            with self.subTest(entrada=entrada):
                self.assertEqual(emp_mod.normalizar_aliquota(entrada), saida)

    def test_empresa_nasce_normalizada(self):
        e = emp_mod.Empresa(cnpj=CNPJ_TESTE, aliq_pis_saida="1.65",
                            aliq_cofins_saida="7.60")
        self.assertEqual((e.aliq_pis_saida, e.aliq_cofins_saida),
                         ("1,65", "7,6"))

    def test_salvar_e_carregar(self):
        with PastaTemporaria() as p:
            cam = os.path.join(p, "empresas.json")
            e = emp_mod.Empresa(cnpj=CNPJ_TESTE, nome="TESTE",
                                regime_pis_cofins="nao_cumulativo")
            cadastro.salvar_empresas({CNPJ_TESTE: e}, cam)
            lido = cadastro.carregar_empresas(cam)
        self.assertEqual(lido[CNPJ_TESTE].nome, "TESTE")
        self.assertTrue(lido[CNPJ_TESTE].nao_cumulativo)

    def test_empresas_json_antigo_abre_sem_os_campos_novos(self):
        e = emp_mod.de_registro(CNPJ_TESTE, {"nome": "X", "aceitos": "lixo"})
        self.assertEqual((e.aceitos, e.aliquotas_internas), ([], []))
        e = emp_mod.de_registro(CNPJ_TESTE, {"nome": "X"})
        self.assertEqual((e.nome, e.aceitos, e.aliquotas_internas),
                         ("X", [], []))

    def test_aceitos_e_aliquotas_internas_vao_e_voltam(self):
        e = emp_mod.Empresa(
            cnpj=CNPJ_TESTE, aceitos=["r|item|P1|000|1102|18", "", None,
                                      "r|item|P1|000|1102|18"],
            aliquotas_internas=["18.00", "7", 12, "18", ""])
        self.assertEqual(e.aceitos, ["r|item|P1|000|1102|18"])
        self.assertEqual(e.aliquotas_internas, ["18", "7", "12"])
        with PastaTemporaria() as p:
            cam = os.path.join(p, "empresas.json")
            cadastro.salvar_empresas({CNPJ_TESTE: e}, cam)
            lida = cadastro.carregar_empresas(cam)[CNPJ_TESTE]
        self.assertEqual(lida, e)

    def test_cadastro_corrompido_vira_vazio(self):
        with PastaTemporaria() as p:
            cam = os.path.join(p, "empresas.json")
            with open(cam, "w", encoding="utf-8") as fh:
                fh.write("{isto não é json")
            self.assertEqual(cadastro.carregar_empresas(cam), {})

    def test_cadastro_ilegivel_e_guardado_e_nao_sobrescrito(self):
        """Até a 0.55.0: ilegível virava vazio e cadastrar uma empresa
        gravava por cima do cadastro inteiro."""
        from sped_tables.infra import dados
        avisos = []
        dados.ao_avisar(lambda _t: None)    # descarta pendentes de outros
        dados.ao_avisar(avisos.append)
        try:
            with PastaTemporaria() as p:
                cam = os.path.join(p, "empresas.json")
                with open(cam, "w", encoding="utf-8") as fh:
                    fh.write('{"11222333000181": {"nome": "A",}')  # vírgula
                self.assertEqual(cadastro.carregar_empresas(cam), {})
                guardados = [n for n in os.listdir(p)
                             if n.startswith("empresas.json.corrompido-")]
                self.assertEqual(len(guardados), 1)
                e = emp_mod.Empresa(cnpj=CNPJ_TESTE, nome="NOVA")
                cadastro.salvar_empresas({CNPJ_TESTE: e}, cam)
                with open(os.path.join(p, guardados[0]),
                          encoding="utf-8") as fh:
                    self.assertIn('"nome": "A",', fh.read())   # intacto
                # o segundo no mesmo segundo não apaga o primeiro
                with open(cam, "w", encoding="utf-8") as fh:
                    fh.write("[]")
                cadastro.carregar_empresas(cam)
                self.assertEqual(len([n for n in os.listdir(p)
                                      if ".corrompido-" in n]), 2)
        finally:
            dados.ao_avisar(None)
        self.assertEqual(len(avisos), 2)
        self.assertIn("guardado como empresas.json.corrompido-", avisos[0])

    def test_correlacoes_no_formato_errado_viram_a_padrao(self):
        """JSON válido mas no formato errado derrubava a janela principal
        na criação — o programa não abria (achado no autoteste do pacote)."""
        from sped_tables.dominio import conferencia
        padrao = conferencia.normalizar_correlacoes(
            conferencia.CORRELACOES_CFOP_PADRAO)
        with PastaTemporaria() as p:
            cam = os.path.join(p, "correlacoes_cfop.json")
            for conteudo in ('[{"saida": "5102"}]', '"5102"', "{isto não"):
                with open(cam, "w", encoding="utf-8") as fh:
                    fh.write(conteudo)
                self.assertEqual(cadastro.carregar_correlacoes(cam), padrao)
            # valor que não é lista de CFOP é ignorado, o resto vale
            with open(cam, "w", encoding="utf-8") as fh:
                fh.write('{"5102": ["1102"], "5405": 7}')
            self.assertEqual(cadastro.carregar_correlacoes(cam),
                             {"5102": {"1102"}})


class TestEmpresaDoArquivo(unittest.TestCase):
    """A empresa da sessão do Quick Support: montada do arquivo, nunca
    gravada."""

    def _doc(self, montador):
        with PastaTemporaria() as p:
            return SpedDocument.carregar(montador.gravar(p))

    def test_empresa_do_arquivo_contrib_traz_regime_do_0110(self):
        emp = emp_mod.empresa_do_arquivo(
            self._doc(contrib_basico(cod_inc_trib="2")))
        self.assertEqual((emp.cnpj, emp.nome, emp.uf),
                         (CNPJ_TESTE, "EMPRESA TESTE LTDA", "MG"))
        self.assertEqual(emp.regime_pis_cofins, "cumulativo")
        self.assertEqual((emp.aliq_pis_saida, emp.aliq_cofins_saida),
                         ("0,65", "3"))

    def test_empresa_do_arquivo_icms_usa_o_padrao(self):
        from tests.fabrica import icms_basico
        emp = emp_mod.empresa_do_arquivo(self._doc(icms_basico()))
        self.assertEqual(emp.cnpj, CNPJ_TESTE)
        self.assertEqual(emp.regime_pis_cofins,
                         emp_mod.Empresa(cnpj="").regime_pis_cofins)

    def test_empresa_do_arquivo_nao_le_nem_grava_o_cadastro(self):
        from unittest import mock
        with mock.patch.object(cadastro, "carregar_empresas",
                               side_effect=AssertionError("leu")), \
                mock.patch.object(cadastro, "salvar_empresas",
                                  side_effect=AssertionError("gravou")):
            emp_mod.empresa_do_arquivo(self._doc(contrib_basico()))


class TestCadastroSimplificado(unittest.TestCase):
    def test_cnpj_valido_e_invalido(self):
        self.assertTrue(emp_mod.cnpj_valido(CNPJ_TESTE))
        self.assertTrue(emp_mod.cnpj_valido("00.000.000/0001-91"))
        for ruim in ("11222333000182", "11111111111111", "123", ""):
            self.assertFalse(emp_mod.cnpj_valido(ruim), ruim)

    def _nfe(self, crt="1"):
        from sped_tables.dominio import xml_fiscal as xf
        from tests.fabrica import nfe_xml
        texto = nfe_xml(emit=("11444777000161", "FORNECEDOR TESTE"))
        texto = texto.replace("</xNome><enderEmit>",
                              "</xNome><enderEmit>", 1).replace(
            "</enderEmit></emit>", "</enderEmit><CRT>%s</CRT></emit>" % crt)
        return xf.documento_de_bytes(texto.encode("utf-8"), "n.xml")

    def test_empresa_do_xml_de_emitente_simples(self):
        emp = emp_mod.a_partir_do_xml(self._nfe("1"), "11444777000161")
        self.assertEqual((emp.cnpj, emp.nome, emp.uf, emp.regime_federal),
                         ("11444777000161", "FORNECEDOR TESTE", "MG",
                          "simples"))
        self.assertEqual(emp.regime_pis_cofins, "cumulativo")

    def test_empresa_do_xml_de_regime_normal_deixa_o_padrao(self):
        emp = emp_mod.a_partir_do_xml(self._nfe("3"), "11444777000161")
        self.assertEqual(emp.regime_federal,
                         emp_mod.Empresa(cnpj="").regime_federal)

    def test_empresa_do_xml_de_destinatario(self):
        emp = emp_mod.a_partir_do_xml(self._nfe("1"), CNPJ_TESTE)
        self.assertEqual((emp.cnpj, emp.nome, emp.uf),
                         (CNPJ_TESTE, "EMPRESA TESTE LTDA", "MG"))
        # o CRT é do emitente: não diz nada do destinatário
        self.assertEqual(emp.regime_federal,
                         emp_mod.Empresa(cnpj="").regime_federal)

    def test_xml_de_outra_empresa_nao_serve(self):
        self.assertIsNone(emp_mod.a_partir_do_xml(self._nfe(),
                                                  "99888777000166"))

    def test_empresa_da_consulta(self):
        emp = emp_mod.a_partir_da_consulta(
            {"nome": "X SA", "uf": "DF", "cnae": "6422100",
             "cnae_descricao": "", "simples": False, "regime": "real"},
            "00000000000191")
        self.assertEqual((emp.nome, emp.uf, emp.regime_federal,
                          emp.regime_pis_cofins),
                         ("X SA", "DF", "real", "nao_cumulativo"))
        self.assertEqual(emp.aliq_pis_saida, "1,65")
        sem = emp_mod.a_partir_da_consulta(
            {"nome": "Y", "uf": "SP", "regime": None}, "00000000000191")
        self.assertEqual(sem.regime_federal,
                         emp_mod.Empresa(cnpj="").regime_federal)


class TestRotinas(unittest.TestCase):

    def _empresa(self, regime):
        return emp_mod.Empresa(cnpj=CNPJ_TESTE,
                               regime_pis_cofins=regime) \
            .aplicar_aliquotas_do_regime()

    def test_cumulativo_nao_toma_credito(self):
        doc = _doc(contrib_basico("2"))
        emp = self._empresa("cumulativo")
        oc = rotinas.verificar_credito_indevido(doc, emp)
        self.assertEqual({o.tributo for o in oc}, {"PIS", "COFINS"})
        rotinas.corrigir_credito_indevido(doc, emp, oc)
        self.assertEqual(rotinas.verificar_credito_indevido(doc, emp), [])
        c170 = next(r for r in doc.registros if r.reg == "C170")
        self.assertEqual(c170.valor(doc._ix("C170", "CST_PIS")), "70")
        self.assertEqual(c170.valor(doc._ix("C170", "VL_PIS")), "0,00")

    def test_aliquota_de_saida_do_regime(self):
        doc = _doc(contrib_basico("2"))
        emp = self._empresa("cumulativo")
        oc = rotinas.verificar_aliquota_saida(doc, emp)
        self.assertEqual(sorted(o.esperado for o in oc), ["0,65", "3"])
        rotinas.corrigir_aliquota(doc, emp, oc)
        saida = [r for r in doc.registros if r.reg == "C170"][1]
        self.assertEqual(saida.valor(doc._ix("C170", "ALIQ_PIS")), "0,65")
        self.assertEqual(saida.valor(doc._ix("C170", "VL_PIS")), "1,95")

    def test_regime_ambos_se_abstem(self):
        doc = _doc(contrib_basico("3"))
        self.assertEqual(
            rotinas.verificar_aliquota_saida(doc, self._empresa("ambos")), [])

    def test_executar_nao_propaga_excecao(self):
        def quebrada(doc, empresa):
            raise TypeError("defeito dentro da verificação")
        rot = rotinas.Rotina(id="x", nome="x", descricao="", layouts=(),
                             verificar=quebrada)
        achados, erro = rotinas.executar(_doc(contrib_basico()), None, rot,
                                         classificador=object())
        self.assertEqual(achados, [])
        self.assertIn("defeito", erro)


class _Fonte(referencias.Referencias):
    """CFOP com crédito e classificação de NCM inventados."""

    nome = "teste"

    def __init__(self, cfops=(), mono=False):
        self._cfops, self._mono = set(cfops), mono

    def cfops_com_credito(self, data_ref=None):
        return set(self._cfops), "teste"

    def classificador_ncm(self):
        mono = self._mono

        class _Clf:
            def classificar(self, ncm, data=None, ex_ipi=""):
                return {"monofasico": mono, "aliquota_zero": False}
        return _Clf()


class TestCstPisVazio(unittest.TestCase):
    """Entrada sem CST de PIS/COFINS: o PVA acusa campo obrigatório."""

    def setUp(self):
        self._anterior = referencias.definir(None)

    def tearDown(self):
        referencias.definir(self._anterior)

    def _doc(self):
        m = contrib_basico()
        entrada = next(c for c in m.linhas if c[0] == "C170")
        nomes = m.tabela["C170"]
        for campo in ("CST_PIS", "CST_COFINS"):
            entrada[nomes.index(campo)] = ""
        entrada[nomes.index("VL_DESC")] = "10,00"
        entrada[nomes.index("VL_ICMS")] = "18,00"
        return _doc(m)

    def _entrada(self, doc):
        return next(r for r in doc.registros if r.reg == "C170")

    def _campos(self, doc, *nomes):
        r = self._entrada(doc)
        return tuple(r.valor(doc._ix("C170", n)) for n in nomes)

    def _empresa(self, regime):
        return emp_mod.Empresa(cnpj=CNPJ_TESTE, regime_pis_cofins=regime) \
            .aplicar_aliquotas_do_regime()

    def _corrigir(self, doc, emp):
        oc = rotinas.verificar_cst_pis_vazio(doc, emp)
        rotinas.corrigir_cst_pis_vazio(doc, emp, oc)
        return oc

    def test_cumulativo_sem_credito(self):
        doc = self._doc()
        oc = self._corrigir(doc, self._empresa("cumulativo"))
        self.assertEqual({(o.tributo, o.esperado) for o in oc},
                         {("PIS", "70"), ("COFINS", "70")})
        self.assertEqual(self._campos(doc, "CST_PIS", "VL_BC_PIS", "ALIQ_PIS",
                                      "VL_PIS", "CST_COFINS"),
                         ("70", "0,00", "", "0,00", "70"))
        self.assertEqual(rotinas.verificar_cst_pis_vazio(
            doc, self._empresa("cumulativo")), [])

    def test_nao_cumulativo_cfop_com_credito(self):
        referencias.definir(_Fonte(cfops={"1102"}))
        doc = self._doc()
        self._corrigir(doc, self._empresa("nao_cumulativo"))
        # base = VL_ITEM 100,00 − VL_DESC 10,00 − VL_ICMS 18,00
        self.assertEqual(self._campos(doc, "CST_PIS", "VL_BC_PIS", "ALIQ_PIS",
                                      "VL_PIS", "CST_COFINS", "VL_COFINS"),
                         ("50", "72,00", "1,65", "1,19", "50", "5,47"))

    def test_nao_cumulativo_cfop_sem_credito(self):
        referencias.definir(_Fonte(cfops={"1403"}))
        doc = self._doc()
        self._corrigir(doc, self._empresa("nao_cumulativo"))
        self.assertEqual(self._campos(doc, "CST_PIS", "VL_PIS"),
                         ("70", "0,00"))

    def test_nao_cumulativo_ncm_monofasico(self):
        referencias.definir(_Fonte(cfops={"1102"}, mono=True))
        doc = self._doc()
        self._corrigir(doc, self._empresa("nao_cumulativo"))
        self.assertEqual(self._campos(doc, "CST_PIS", "VL_PIS"),
                         ("73", "0,00"))

    def test_sem_tabela_de_cfop_so_aponta(self):
        doc = self._doc()
        oc = self._corrigir(doc, self._empresa("nao_cumulativo"))
        self.assertEqual({o.esperado for o in oc}, {""})
        self.assertEqual(self._campos(doc, "CST_PIS"), ("",))

    def test_ambos_regimes_so_aponta(self):
        doc = self._doc()
        oc = self._corrigir(doc, self._empresa("ambos"))
        self.assertEqual(len(oc), 2)
        self.assertEqual(self._campos(doc, "CST_PIS"), ("",))

    def test_diagnostico_manda_para_a_rotina(self):
        from sped_tables.dominio import diagnostico
        referencias.definir(self._anterior)       # a base: o descritor
        achados, _info = diagnostico.verificar(self._doc())
        tipos = {(a.tipo, a.campo) for a in achados if a.reg == "C170"}
        self.assertIn(("cst_pis_vazio", "CST_PIS"), tipos)
        self.assertNotIn(("obrigatorio", "CST_PIS"), tipos)
        self.assertEqual(diagnostico.MODULOS["cst_pis_vazio"][0],
                         "Empresa/Regime")


if __name__ == "__main__":
    unittest.main()
