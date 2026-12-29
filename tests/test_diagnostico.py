# -*- coding: utf-8 -*-
"""Diagnóstico ao abrir e a pré-checagem antes de mandar ao PVA."""

import importlib.util
import os
import unittest
from unittest import mock

from sped_tables.dominio import diagnostico, revisao
from sped_tables.dominio.sped_model import SpedDocument
from tests.fabrica import (PastaTemporaria, com_sobra_depois_do_9999,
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
