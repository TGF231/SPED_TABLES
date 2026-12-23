# -*- coding: utf-8 -*-
"""Achar sozinho o banco e a filial do E-Trade pelo CNPJ do arquivo, e a
conexão que nasce disso. O servidor é um falso: um dicionário de bancos."""

import unittest
from unittest import mock

from sped_tables.aplicacao import conexao_etrade as caso
from sped_tables.dominio import erp, etrade
from sped_tables.infra import bancos, sistemas_erp
from tests.fabrica import CNPJ_TESTE

OUTRO = "11444777000161"
SENHA = "s3nh4-secreta"
DADOS = {"servidor": "localhost\\sql2019", "usuario": "sa", "senha": SENHA}


def _filial(codigo, cnpj, nome="LOJA"):
    return {"codigo": codigo, "nome": nome, "cnpj": cnpj}


def _mascara(c):
    return "%s.%s.%s/%s-%s" % (c[:2], c[2:5], c[5:8], c[8:12], c[12:])


class _Servidor:
    """`{banco: [filial]}` é um banco do E-Trade; `{banco: None}`, um outro
    qualquer; uma exceção, o banco que recusa a consulta."""

    def __init__(self, conteudo):
        self.conteudo = conteudo

    def __call__(self, sistema, conexao):
        conteudo = self.conteudo

        class Adaptador:
            def bases(self):
                return sorted(conteudo)

            def _conteudo(self):
                c = conteudo[conexao.base]
                if isinstance(c, Exception):
                    raise c
                return c

            def tabelas(self):
                if self._conteudo() is None:
                    return ["Produto", "Filial"]
                return sorted(etrade.TABELAS) + ["Outra"]

            def ler(self, consulta, cancelar=None):
                yield from self._conteudo()

        return Adaptador()


def _procurar(conteudo, cnpj=CNPJ_TESTE):
    with mock.patch.object(bancos, "adaptador", _Servidor(conteudo)):
        return caso.procurar(DADOS, cnpj)


class TestProcurar(unittest.TestCase):

    def test_uma_base_com_o_cnpj(self):
        achados = _procurar({"Bartender": None, "ETrade": [
            _filial(1, _mascara(OUTRO)), _filial(2, _mascara(CNPJ_TESTE))]})
        self.assertEqual([a.base for a in achados], ["ETrade"])
        self.assertEqual(achados[0].filial["codigo"], 2)
        self.assertEqual(len(achados[0].filiais), 2)

    def test_duas_bases_e_so_uma_com_o_cnpj(self):
        achados = _procurar({"Producao": [_filial(1, CNPJ_TESTE)],
                             "Teste": [_filial(1, OUTRO)]})
        self.assertEqual([a.base for a in achados], ["Producao"])

    def test_duas_bases_com_o_cnpj_ficam_para_a_pessoa(self):
        achados = _procurar({"Producao": [_filial(1, CNPJ_TESTE)],
                             "Teste": [_filial(1, CNPJ_TESTE)]})
        self.assertEqual([a.base for a in achados], ["Producao", "Teste"])

    def test_nenhuma_com_o_cnpj_devolve_as_bases_sem_filial(self):
        for cnpj in (CNPJ_TESTE, ""):
            achados = _procurar({"A": [_filial(1, OUTRO)],
                                 "B": [_filial(1, "")]}, cnpj)
            self.assertEqual([(a.base, a.filial) for a in achados],
                             [("A", None), ("B", None)])

    def test_cnpj_em_duas_filiais_da_base_nao_se_escolhe(self):
        achados = _procurar({"A": [_filial(1, CNPJ_TESTE),
                                   _filial(2, CNPJ_TESTE)],
                             "B": [_filial(1, OUTRO)]})
        self.assertEqual([(a.base, a.filial) for a in achados],
                         [("A", None)])

    def test_base_sem_permissao_e_pulada(self):
        achados = _procurar({"A": bancos.ErroDeBanco("sem permissão"),
                             "B": [_filial(1, CNPJ_TESTE)]})
        self.assertEqual([a.base for a in achados], ["B"])
        self.assertEqual(achados[0].recusadas, ["A"])

    def test_banco_sem_filial_tem_motivo_proprio(self):
        with self.assertRaises(bancos.ErroDeBanco) as ctx:
            _procurar({"Vazio": [], "Outro": None})
        self.assertIn("nenhuma filial cadastrada: Vazio", str(ctx.exception))
        self.assertNotIn("permissão", str(ctx.exception))

    def test_nenhuma_base_do_etrade(self):
        for conteudo in ({}, {"Bartender": None}, {"Vazio": []}):
            with self.subTest(conteudo=conteudo):
                with self.assertRaises(bancos.ErroDeBanco) as ctx:
                    _procurar(conteudo)
                self.assertIn("localhost\\sql2019", str(ctx.exception))
                self.assertNotIn(SENHA, str(ctx.exception))

    def test_diz_quais_bases_recusaram(self):
        with self.assertRaises(bancos.ErroDeBanco) as ctx:
            _procurar({"ETrade": bancos.ErroDeBanco("sem permissão"),
                       "Outro": None})
        self.assertIn("ETrade", str(ctx.exception))
        self.assertNotIn("Outro", str(ctx.exception))


class TestLigar(unittest.TestCase):

    def setUp(self):
        self.cfg = sistemas_erp.Configuracao()

    def ligar(self, codigo, cnpj, dados=DADOS, base="ETrade"):
        filial = _filial(codigo, cnpj)
        return caso.ligar(self.cfg, dados,
                          caso.Achado(base, [filial], filial), filial, cnpj)

    def test_cria_com_perfil_filial_e_vinculo(self):
        con = self.ligar(2, CNPJ_TESTE)
        self.assertEqual(self.cfg.conexoes, [con])
        self.assertEqual((con.host, con.base, con.usuario, con.senha,
                          con.empresa, con.cnpjs),
                         ("localhost\\sql2019", "ETrade", "sa", SENHA, "2",
                          [CNPJ_TESTE]))
        sistema = self.cfg.sistema_da(con)
        for entidade in ("produtos", "participantes", "estoque"):
            self.assertTrue(sistema.oferece(entidade))

    def test_ligar_duas_vezes_atualiza_e_nao_duplica(self):
        con = self.ligar(1, CNPJ_TESTE)
        dados = dict(DADOS, senha="nova", servidor="LOCALHOST\\SQL2019")
        self.assertIs(self.ligar(1, CNPJ_TESTE, dados), con)
        self.assertEqual(len(self.cfg.conexoes), 1)
        self.assertEqual(con.senha, "nova")

    def test_duas_empresas_em_filiais_diferentes(self):
        a, b = self.ligar(1, CNPJ_TESTE), self.ligar(2, OUTRO)
        self.assertEqual(len(self.cfg.conexoes), 2)
        self.assertEqual([(c.empresa, c.cnpjs) for c in (a, b)],
                         [("1", [CNPJ_TESTE]), ("2", [OUTRO])])
        self.assertNotEqual(a.nome, b.nome)

    def test_trocar_de_filial_tira_o_vinculo_da_outra(self):
        a = self.ligar(1, CNPJ_TESTE)
        b = self.ligar(2, CNPJ_TESTE)
        self.assertEqual(self.cfg.da_empresa(CNPJ_TESTE), [b])
        self.assertEqual(a.empresa, "1")

    def test_empresa_fica_numa_conexao_so_do_etrade(self):
        self.ligar(1, CNPJ_TESTE, base="Teste")
        self.ligar(1, CNPJ_TESTE, dict(DADOS, servidor="outro"))
        doutro = erp.Conexao("Eagle", "eagle", cnpjs=(CNPJ_TESTE,))
        self.cfg.conexoes.append(doutro)            # outro sistema: não toca
        con = self.ligar(1, CNPJ_TESTE)
        self.assertEqual(self.cfg.da_empresa(CNPJ_TESTE), [doutro, con])

    def test_cnpj_alfanumerico_com_mascara_liga_uma_vez(self):
        con = self.ligar(1, "12.ABC.345/01DE-35")
        self.assertIs(self.ligar(1, "12abc34501de35"), con)
        self.assertEqual(con.cnpjs, ["12ABC34501DE35"])

    def test_outro_banco_e_outra_conexao(self):
        self.ligar(1, CNPJ_TESTE)
        self.ligar(1, OUTRO, base="Teste")
        self.assertEqual([c.base for c in self.cfg.conexoes],
                         ["ETrade", "Teste"])

    def _anterior(self, *cnpjs):
        """A conexão da versão anterior: sem o código da filial."""
        con = erp.Conexao("E-Trade", etrade.IDENT, host=DADOS["servidor"],
                          base="ETrade", cnpjs=cnpjs)
        self.cfg.conexoes.append(con)
        return con

    def test_conexao_da_versao_anterior_ganha_a_filial(self):
        antiga = self._anterior(CNPJ_TESTE)
        self.assertIs(self.ligar(2, CNPJ_TESTE), antiga)
        self.assertEqual(antiga.empresa, "2")

    def test_conexao_anterior_de_varias_empresas_nao_ganha_filial(self):
        # com a filial 2, a outra empresa leria o estoque errado
        antiga = self._anterior(CNPJ_TESTE, OUTRO)
        nova = self.ligar(2, CNPJ_TESTE)
        self.assertIsNot(nova, antiga)
        self.assertEqual((antiga.empresa, antiga.cnpjs), ("", [OUTRO]))

    def test_completa_o_perfil_sem_tocar_no_da_pessoa(self):
        self.cfg.sistemas[etrade.IDENT] = erp.Sistema(
            "E-Trade", "sqlserver", {"produtos": {
                "tabela": "Minha", "colunas": {"cod_item": "X"}}},
            etrade.IDENT)
        sistema = self.cfg.sistema_da(self.ligar(1, CNPJ_TESTE))
        self.assertEqual(sistema.mapeamento("produtos").tabela, "Minha")
        self.assertTrue(sistema.oferece("estoque"))

    def test_sem_arquivo_aberto_nao_vincula(self):
        self.assertEqual(self.ligar(1, "").cnpjs, [])


if __name__ == "__main__":
    unittest.main()
