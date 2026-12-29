# -*- coding: utf-8 -*-
"""Diagnóstico ao abrir e a pré-checagem antes de mandar ao PVA."""

import importlib.util
import os
import unittest
from unittest import mock

from sped_tables.dominio import (diagnostico, referencias, regras_base,
                                 regras_guia, revisao)
from sped_tables.dominio.empresas import Empresa
from sped_tables.dominio.sped_model import SpedDocument
from tests.fabrica import (CNPJ_TESTE, PastaTemporaria, com_sobra_depois_do_9999,
                           contrib_basico, icms_basico)


def _doc(montador):
    with PastaTemporaria() as p:
        return SpedDocument.carregar(montador.gravar(p))


def _com_cod_gen_errado():
    # o NCM da fábrica é 21069090: o gênero certo é 21
    return icms_basico().alterar("0200", COD_GEN="99")


class TestPrincipais(unittest.TestCase):
    def test_principais_erros_antes_e_por_quantidade(self):
        A = diagnostico.Achado
        a = [A("x", "0200", "", "sem uso", 9, gravidade="aviso"),
             A("x", "0150", "END", "em branco", 1),
             A("x", "C190", "", "soma não confere", 2)]
        self.assertEqual(diagnostico.principais(a, 2), [
            (2, "erro", "C190: soma não confere"),
            (1, "erro", "0150.END: em branco")])

    def test_principais_empate_na_ordem_e_sem_registro(self):
        A = diagnostico.Achado
        a = [A("x", "", "", "linha quebrada"), A("x", "0200", "", "b"),
             A("x", "0200", "", "c", gravidade="aviso")]
        self.assertEqual(diagnostico.principais(a), [
            (1, "erro", "linha quebrada"), (1, "erro", "0200: b"),
            (1, "aviso", "0200: c")])


class TestImpedemImportacao(unittest.TestCase):

    def test_obrigatorio_nao_impede(self):
        A = diagnostico.Achado
        achados = [A("obrigatorio", "C100", "COD_PART", "", 25),
                   A("formato", "0200", "COD_NCM", "", 3),
                   A("nulo", "0200", "CEST", "", 7),
                   A("formato", "C170", "VL_ITEM", "", 2)]
        self.assertEqual(diagnostico.impedem_importacao(achados),
                         [("nulo", 7), ("formato", 5)])

    def test_todo_achado_tem_modulo_ou_cai_na_grade(self):
        grupos = diagnostico.resumo_por_modulo(
            [diagnostico.Achado("tipo_inventado", "X", "", "", 1)])
        self.assertEqual(grupos[0][0], "Correção manual na grade")


class TestVerificar(unittest.TestCase):
    """Roda com ou sem o PVA instalado; o que muda é a fonte dos domínios."""

    def test_roda_nos_dois_leiautes(self):
        for m in (icms_basico(), contrib_basico()):
            with self.subTest(layout=m.layout):
                achados, info = diagnostico.verificar(_doc(m))
                self.assertIsInstance(achados, list)
                self.assertIn("sem_base", info)

    def test_null_aparece_como_nulo(self):
        m = icms_basico()
        linha = next(c for c in m.linhas if c[0] == "0200")
        linha[m.tabela["0200"].index("CEST")] = "NULL"
        achados, _info = diagnostico.verificar(_doc(m))
        self.assertIn("nulo", {a.tipo for a in achados})
        self.assertIn("nulo", dict(diagnostico.impedem_importacao(achados)))

    def test_municipio_zerado_vai_para_o_cadastro_no_erp(self):
        """Participante com CNPJ e município 0000000: o PVA importa e acusa
        na validação. Esvaziar não conserta — o normalizar deixa como está e
        o diagnóstico manda corrigir o cadastro no ERP."""
        from sped_tables.dominio import validacao
        m = icms_basico()
        linha = next(c for c in m.linhas if c[0] == "0150")
        linha[m.tabela["0150"].index("COD_MUN")] = "0000000"
        doc = _doc(m)
        achados, _info = diagnostico.verificar(doc)
        mun = [a for a in achados if a.reg == "0150" and a.campo == "COD_MUN"]
        self.assertEqual([a.tipo for a in mun], ["municipio"])
        self.assertNotIn("municipio",
                         dict(diagnostico.impedem_importacao(achados)))
        validacao.normalizar(doc)
        self.assertEqual(doc.registros[[r.reg for r in doc.registros]
                                       .index("0150")].valor(
            doc._ix("0150", "COD_MUN")), "0000000")

    def test_cancelada_so_leva_a_identificacao(self):
        """NF-e cancelada (COD_SIT 02) no formato do Guia: só identificação.
        Não é "campo obrigatório em branco" — mas a identificação continua
        cobrada."""
        m = icms_basico()
        m.linhas = [c for c in m.linhas if c[0] not in ("C170", "C190")]
        c100 = next(c for c in m.linhas if c[0] == "C100")
        nomes = m.tabela["C100"]
        for i, nome in enumerate(nomes):
            if nome not in diagnostico.IDENTIFICACAO["C100"] | {"REG"}:
                c100[i] = ""
        c100[nomes.index("COD_SIT")] = "02"
        achados, _info = diagnostico.verificar(_doc(m))
        obr = {(a.reg, a.campo) for a in achados if a.tipo == "obrigatorio"}
        self.assertFalse({x for x in obr if x[0] == "C100"}, obr)
        c100[nomes.index("NUM_DOC")] = ""
        achados, _info = diagnostico.verificar(_doc(m))
        self.assertIn(("C100", "NUM_DOC"), {(a.reg, a.campo) for a in achados
                                             if a.tipo == "obrigatorio"})


class TestRodaEmTodoArquivo(unittest.TestCase):
    """Uma verificação que falha não leva as outras, e o arquivo que não dá
    para conferir diz por quê."""

    def test_credito_em_cfop_sem_direito_nao_derruba_o_diagnostico(self):
        # verificar_cfop_sem_credito devolve rotinas.Ocorrencia, que tem
        # `detalhe` e não `descricao`. O 1910 (bonificação) está fora da
        # tabela 4.3.7; o 1556 (uso e consumo) está nela e não serve de caso
        m = contrib_basico()
        m.alterar("C170", CFOP="1910", CST_PIS="50", CST_COFINS="50")
        achados, _ = diagnostico.verificar(_doc(m))
        a = next(a for a in achados if a.tipo == "cfop_credito")
        self.assertEqual(a.quantidade, 2)               # PIS e COFINS
        self.assertEqual(len(a.ocorrencias), 2)
        for _uid, reg, descricao in a.ocorrencias:
            self.assertEqual(reg, "C170")
            self.assertIn("1910", descricao)

    def test_verificacao_com_retorno_estranho_nao_leva_as_outras(self):
        with mock.patch.object(revisao, "verificar_c190_reducao",
                               return_value=[object()]), \
                self.assertLogs("sped_tables", "ERROR") as registro:
            achados, _ = diagnostico.verificar(_doc(_com_cod_gen_errado()))
        self.assertIn("cod_gen", {a.tipo for a in achados})
        self.assertNotIn("red_bc", {a.tipo for a in achados})
        self.assertEqual(len(registro.records), 1)

    def test_retorno_estranho_fora_da_lista_nao_leva_as_outras(self):
        """As verificações montadas à parte (gênero, CST x02, 0900) e as
        regras do guia têm a mesma proteção."""
        regra = mock.Mock(id="inventada", verificar=lambda doc: [object()])
        with mock.patch.object(revisao, "verificar_0900_ausente",
                               return_value=[object()]), \
                mock.patch.object(
                    revisao, "verificar_cst_combustivel_sem_aliquota",
                    return_value=[object()]), \
                mock.patch.object(diagnostico.regras_guia, "regras",
                                  return_value=[regra]), \
                self.assertLogs("sped_tables", "ERROR") as registro:
            achados, _ = diagnostico.verificar(_doc(_com_cod_gen_errado()))
        self.assertIn("cod_gen", {a.tipo for a in achados})
        self.assertEqual(len(registro.records), 3)

    def test_arquivo_assinado_vira_aviso(self):
        doc = SpedDocument.de_texto(
            icms_basico().texto() + "SBRCAAEPDR0\x80lixo\n")
        achados, _ = diagnostico.verificar(doc)
        a = next(a for a in achados if a.tipo == "assinado")
        self.assertEqual((a.gravidade, a.quantidade, a.detalhe),
                         ("aviso", 1, "Arquivo assinado: alterar e salvar "
                                      "remove a assinatura."))
        self.assertNotIn("linha_invalida", {a.tipo for a in achados})
        self.assertNotIn("assinado",
                         dict(diagnostico.impedem_importacao(achados)))
        sem, _ = diagnostico.verificar(_doc(icms_basico()))
        self.assertNotIn("assinado", {a.tipo for a in sem})

    def test_sobra_depois_do_9999_e_o_unico_achado(self):
        doc = SpedDocument.de_texto(com_sobra_depois_do_9999())
        achados, info = diagnostico.verificar(doc)
        (a,) = achados
        self.assertEqual(a.detalhe,
                         "Exporte o arquivo de novo: há 4 registros depois "
                         "do encerramento, sem ligação com as notas")
        self.assertEqual(info["depois_do_9999"], 4)
        self.assertEqual(diagnostico.impedem_importacao(achados),
                         [("depois_do_9999", 1)])
        # duplo-clique leva ao primeiro registro da sobra
        regs = [r.reg for r in doc.registros]
        self.assertEqual(a.uid,
                         doc.registros[regs.index("9999") + 1].uid)


def _regra_falsa(id, gravidade, reg="C170", chave=""):
    """Uma `Regra` que acusa todo registro `reg`, nos dois leiautes."""
    def acusar(doc, regra):
        return [regra.problema(r, "acusado", chave=chave)
                for r in doc.registros if r.reg == reg]
    return regras_base.Regra(id, ("ICMS", "CONTRIB"), "CST_ICMS",
                             "regra " + id, acusar, gravidade=gravidade)


def _com_regras(caso, *regras):
    p = mock.patch.object(regras_guia, "REGRAS", list(regras))
    p.start()
    caso.addCleanup(p.stop)


def _item(doc, n=0, reg="C170"):
    return [r for r in doc.registros if r.reg == reg][n]


class TestEstaCerto(unittest.TestCase):
    """O aviso que a pessoa marcou como certo não volta; o erro, sim."""

    def _acusados(self, doc, empresa, tipo):
        achados, info = diagnostico.verificar(doc, empresa)
        return ([uid for a in achados if a.tipo == tipo
                 for uid, _reg, _d in a.ocorrencias], info)

    def test_aviso_aceito_sai_e_erro_fica(self):
        _com_regras(self, _regra_falsa("t_erro", "erro"),
                    _regra_falsa("t_aviso", "aviso"))
        # um item só, com o gênero certo: nenhum outro aviso no arquivo
        doc = _doc(icms_basico([{"COD_ITEM": "P1"}]).alterar(
            "0200", COD_GEN="21"))
        empresa = Empresa(cnpj=CNPJ_TESTE)
        achados, info = diagnostico.verificar(doc, empresa)
        self.assertEqual(info["aceitos"], 0)
        self.assertEqual({a.tipo for a in achados
                          if a.tipo.startswith("guia_t")},
                         {"guia_t_erro", "guia_t_aviso"})
        empresa.aceitos = [c for a in achados for c in a.chaves.values()]
        # nem com a chave do erro na lista ele some
        empresa.aceitos.append(regras_base.chave_de_aceite(
            doc, "t_erro", _item(doc)))
        depois, info = diagnostico.verificar(doc, empresa)
        self.assertEqual([a.tipo for a in depois
                          if a.tipo.startswith("guia_t")], ["guia_t_erro"])
        self.assertEqual(info["aceitos"], 1)
        # sem empresa (o envio ao PVA) nada fica de fora
        todos, info = diagnostico.verificar(doc)
        self.assertIn("guia_t_aviso", {a.tipo for a in todos})
        self.assertEqual(info["aceitos"], 0)

    def test_aceite_vale_para_o_mesmo_produto_e_tributacao(self):
        _com_regras(self, _regra_falsa("t_aviso", "aviso"))
        m = icms_basico([{"COD_ITEM": "P1"}])
        for n, cst in (("124", "000"), ("125", "020")):
            m.reg("C100", IND_OPER="0", IND_EMIT="1", COD_PART="F1",
                  COD_MOD="55", COD_SIT="00", SER="1", NUM_DOC=n)
            m.reg("C170", NUM_ITEM="1", COD_ITEM="P1", CST_ICMS=cst,
                  CFOP="1102", ALIQ_ICMS="18,00")
        doc = _doc(m)
        empresa = Empresa(cnpj=CNPJ_TESTE)
        acusados, _i = self._acusados(doc, empresa, "guia_t_aviso")
        self.assertEqual(len(acusados), 3)
        empresa.aceitos = [regras_base.chave_de_aceite(doc, "t_aviso",
                                                       _item(doc))]
        acusados, info = self._acusados(doc, empresa, "guia_t_aviso")
        self.assertEqual(acusados, [_item(doc, 2).uid])
        # os do gênero em branco não foram aceitos: só estes dois
        self.assertEqual(info["aceitos"], 2)

    def test_erro_e_aviso_da_mesma_verificacao_ficam_separados(self):
        def acusar(doc, regra):
            itens = [r for r in doc.registros if r.reg == "C170"]
            return [regra.problema(itens[0], "suspeito", "aviso"),
                    regra.problema(itens[1], "errado")]
        _com_regras(self, regras_base.Regra(
            "t_dois", ("ICMS",), "CFOP", "regra t_dois", acusar))
        doc = _doc(icms_basico())
        achados, _i = diagnostico.verificar(doc)
        dois = {a.gravidade: a for a in achados if a.tipo == "guia_t_dois"}
        self.assertEqual({g: a.quantidade for g, a in dois.items()},
                         {"erro": 1, "aviso": 1})
        self.assertEqual(dois["erro"].uid, _item(doc, 1).uid)
        self.assertEqual(list(dois["aviso"].chaves), [_item(doc, 0).uid])

    def test_verificacao_propria_tambem_tem_chave(self):
        doc = _doc(icms_basico())                 # 0200 sem o COD_GEN
        empresa = Empresa(cnpj=CNPJ_TESTE)
        achados, _i = diagnostico.verificar(doc, empresa)
        (a,) = [a for a in achados if a.tipo == "cod_gen"]
        self.assertEqual(sorted(a.chaves.values()),
                         ["cod_gen|reg|0200|P%d" % i for i in (1, 2, 3)])
        empresa.aceitos = ["cod_gen|reg|0200|P2"]
        acusados, info = self._acusados(doc, empresa, "cod_gen")
        self.assertEqual(len(acusados), 2)
        self.assertEqual(info["aceitos"], 1)

    def test_a_chave_que_a_regra_da_vale_no_lugar_da_padrao(self):
        _com_regras(self, _regra_falsa("t_aviso", "aviso", chave="minha"))
        doc = _doc(icms_basico())
        (a,) = [a for a in diagnostico.verificar(doc)[0]
                if a.tipo == "guia_t_aviso"]
        self.assertEqual(set(a.chaves.values()), {"minha"})

    def test_id_de_regra_e_tipo_proprio_nao_se_confundem(self):
        """Os dois viram o começo da chave guardada."""
        self.assertEqual({r.id for r in regras_guia.REGRAS}
                         & set(diagnostico.MODULOS), set())

    def test_niveis_erros_primeiro_e_o_texto_do_cabecalho(self):
        A = diagnostico.Achado
        erro = A("cod_cta", "C170", "COD_CTA", "", 2)
        misto = [A("cod_gen", "0200", "COD_GEN", "", 90, gravidade="aviso"),
                 A("cod_gen", "0200", "COD_GEN", "", 1)]
        aviso = A("credito_ncm", "C170", "CST_PIS", "", 50,
                  gravidade="aviso")
        erros, conferir = diagnostico.por_nivel([aviso, erro, *misto])
        self.assertEqual([g[0] for g in erros],
                         [diagnostico.MODULOS[t][0]
                          for t in ("cod_cta", "cod_gen")])
        self.assertEqual([g[0] for g in conferir],
                         [diagnostico.MODULOS["credito_ncm"][0]])
        texto = diagnostico.texto_dos_niveis
        self.assertEqual(texto([aviso, erro, *misto]),
                         "3 erros em 2 grupos · 1 grupo para conferir")
        self.assertEqual(texto([misto[1]]), "1 erro em 1 grupo")
        self.assertEqual(texto([aviso, misto[0]]), "2 grupos para conferir")
        self.assertEqual(texto([]), "")


class TestChaveDeAceite(unittest.TestCase):

    def _chave(self, doc, reg, n=0):
        return regras_base.chave_de_aceite(doc, "x", _item(doc, n, reg))

    def test_item(self):
        doc = _doc(icms_basico([{"COD_ITEM": "P1", "ALIQ_ICMS": "18,00"}]))
        self.assertEqual(self._chave(doc, "C170"),
                         "x|item|P1|000|1102|18")

    def test_item_do_contribuicoes_usa_o_pis_cofins(self):
        """Ali a tributação que se confere é a do PIS/COFINS; a COFINS só
        aparece quando não acompanha o PIS."""
        m = contrib_basico()
        self.assertRegex(self._chave(_doc(m), "C170"),
                         r"^x\|item\|[^|]+\|50\|1102\|1,65/7,6$")
        m.alterar("C170", CST_COFINS="70")
        self.assertRegex(self._chave(_doc(m), "C170"),
                         r"^x\|item\|[^|]+\|50/70\|1102\|1,65/7,6$")

    def test_nota_pela_chave_ou_pela_identificacao(self):
        m = icms_basico()
        chave = "x|nota|31260811444777000161550010000001231000001238"
        doc = _doc(m)
        self.assertEqual(self._chave(doc, "C100"), chave)
        self.assertEqual(self._chave(doc, "C190"), chave)     # o filho dela
        m.alterar("C100", CHV_NFE="")
        self.assertEqual(self._chave(_doc(m), "C190"), "x|nota|55|1|123|F1")

    def test_fora_de_nota_pela_chave_do_leiaute(self):
        doc = _doc(icms_basico())
        self.assertEqual(self._chave(doc, "0200", 1), "x|reg|0200|P2")

    def test_sem_chave_no_leiaute_vale_o_registro_inteiro(self):
        """O E100 e o 0000 do Contribuições não têm o que os identifique:
        com uma chave constante, o aceite de um mês calaria todos."""
        m = contrib_basico()
        antes = self._chave(_doc(m), "0000")
        self.assertIn("|01082026|", antes)
        m.alterar("0000", DT_INI="01092026")
        self.assertNotEqual(self._chave(_doc(m), "0000"), antes)
        # nem a nota sem número, nem o leiaute fora da base
        m = icms_basico().alterar("C100", CHV_NFE="", NUM_DOC="",
                                  VL_DOC="77,00")
        self.assertIn("|77,00|", self._chave(_doc(m), "C100"))
        anterior = referencias.definir(None)
        self.addCleanup(referencias.definir, anterior)
        self.assertIn("PRODUTO P1", self._chave(_doc(icms_basico()), "0200"))


class TestMedirRegras(unittest.TestCase):
    """O roteiro da medição: um arquivo por conteúdo, só contagens."""

    @classmethod
    def setUpClass(cls):
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        spec = importlib.util.spec_from_file_location(
            "medir_regras", os.path.join(raiz, "ferramentas",
                                         "medir_regras.py"))
        cls.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.mod)

    def test_copia_conta_uma_vez_e_o_que_nao_e_sped_fica_fora(self):
        with PastaTemporaria() as p:
            os.mkdir(os.path.join(p, "sub"))
            icms_basico().gravar(p, "a.txt")
            icms_basico().gravar(os.path.join(p, "sub"), "copia.txt")
            contrib_basico().gravar(p, "b.txt")
            with open(os.path.join(p, "recibo.txt"), "w") as fh:
                fh.write("recibo de entrega")
            caminhos, lidos = self.mod.distintos(p)
        self.assertEqual((len(caminhos), lidos), (2, 3))

    def test_mede_por_tipo_e_conta_a_verificacao_interrompida(self):
        with PastaTemporaria() as p:
            caminho = _com_cod_gen_errado().gravar(p)
            with mock.patch.object(revisao, "verificar_c190_reducao",
                                   return_value=[object()]), \
                    self.assertLogs("sped_tables", "ERROR"):
                leiaute, erro, nomes, achados = self.mod._medir(caminho)
            with mock.patch.object(self.mod.diagnostico, "verificar",
                                   side_effect=ValueError("11222333000181")):
                falhou = self.mod._medir(caminho)
        self.assertEqual((leiaute, erro, nomes), ("ICMS", "",
                                                  ["red_bc VL_RED_BC"]))
        self.assertIn(("cod_gen", "erro", 1), achados)
        self.assertTrue(falhou[1].startswith("ValueError em "))
        self.assertNotIn("11222333000181", falhou[1])   # sem o conteúdo


if __name__ == "__main__":
    unittest.main()
