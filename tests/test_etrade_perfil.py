# -*- coding: utf-8 -*-
"""O perfil pronto do E-Trade: as consultas de produtos, pessoas e da
posição do estoque numa data. Elas rodam de verdade, num SQLite com as
tabelas mínimas do E-Trade, pela mesma camada que fala com o SQL Server."""

import contextlib
import datetime
import os
import sqlite3
import unittest

from sped_tables.aplicacao import erp as caso
from sped_tables.dominio import erp, etrade
from sped_tables.infra import bancos, sistemas_erp
from sped_tables.dominio.sped_model import SpedDocument
from tests.fabrica import PastaTemporaria, icms_basico

VAZIO = "00000000-0000-0000-0000-000000000000"
CUSTO1 = "1D05193A-5045-4592-AA17-E2C1EA4D9260"

_TABELAS = """
CREATE TABLE Produto (Ide, Codigo, Nome, NCM, ExTipi, Codigo_EAN, CEST,
    Unidade_Venda__Ide, ClasseImposto__Ide, Tipo, Status, Inativo,
    TipoMercadoria);
CREATE TABLE UnidadeMedida (Ide, Codigo, Status);
CREATE TABLE Cest (Ide, Codigo, Status);
CREATE TABLE Estoque_Atual (Produto__Ide, ProdutoGrade__Ide, Filial, Qtde,
    Status);
CREATE TABLE Movimento (Ide, Data, Filial__Codigo, Status);
CREATE TABLE Movimento_Produto (Ide, Movimento__Ide, Produto__Ide,
    ProdutoGrade__Ide, Tipo, Qtde, Relacionado__Ide, Efetivado_Estoque,
    Desefetivado_Estoque, Status);
CREATE TABLE ProdutoComposicao (Produto__Ide, TipoBaixaComposicao, Status);
CREATE TABLE ProdutoPreco (Produto__Ide, TabelaPreco__Ide, Preco, Status);
CREATE TABLE ClasseImpostoOperacao (Ide, ClasseImposto__Ide,
    Operacao__Codigo, IcmsCst, IcmsPerc, Status);
CREATE TABLE ClasseImpostoOperacaoUf (ClasseImpostoOperacao__Ide, Uf,
    Status);
CREATE TABLE Filial (Codigo, Nome, CNPJ, UF, Status);
CREATE TABLE Cli_For (Codigo, Nome, CNPJ, Inscricao, InscricaoEstadualPf,
    Suframa, Endereco, Numero, Complemento, Bairro, Cidade, UF, Pais__Ide,
    Status);
CREATE TABLE Cidades (Cidade, UF, Cod_Cidade, Status);
CREATE TABLE Pais (Ide, Codigo__Pais, Status);
INSERT INTO Filial VALUES (1, 'LOJA', '', 'MG', 0);
INSERT INTO Filial VALUES (2, 'OUTRA', '', 'SP', 0);
INSERT INTO UnidadeMedida VALUES ('un', 'UN', 0);
"""
DIA = datetime.date(2026, 6, 30)        # o dia do inventário


class _BancoEtrade(unittest.TestCase):

    def setUp(self):
        pasta = PastaTemporaria()
        self.base = os.path.join(pasta.__enter__(), "etrade.db")
        self.addCleanup(pasta.__exit__, None, None, None)
        self.executar(_TABELAS)
        sistema = etrade.perfil()
        sistema.banco = "sqlite"
        self.cfg = sistemas_erp.Configuracao({etrade.IDENT: sistema})
        self.con = erp.Conexao("Loja", etrade.IDENT, base=self.base,
                               empresa="1")

    def executar(self, sql):
        with contextlib.closing(sqlite3.connect(self.base)) as con:
            con.executescript(sql)

    def inserir(self, tabela, *valores):
        with contextlib.closing(sqlite3.connect(self.base)) as con:
            con.execute("INSERT INTO %s VALUES (%s)"
                        % (tabela, ", ".join("?" * len(valores))), valores)
            con.commit()

    def produto(self, ide, inativo=0, status=0, classe=VAZIO, cest=VAZIO,
                unidade="un", tipo=0):
        self.inserir("Produto", ide, "C" + ide, "NOME " + ide, "21069090",
                     "", "", cest, unidade, classe, "P", status, inativo,
                     tipo)

    def ler(self, entidade, dia=DIA, empresa="1"):
        self.con.empresa = empresa
        chave = {"participantes": "cod_part"}.get(entidade, "cod_item")
        linhas = caso.ler(self.cfg, self.con, entidade, data_fim=dia)
        por_codigo = {ln[chave]: ln for ln in linhas}
        self.assertEqual(len(por_codigo), len(linhas), "linha repetida")
        return por_codigo


class TestPerfil(unittest.TestCase):

    def test_consultas_sao_um_select_sem_with(self):
        for ent, m in etrade.perfil().entidades.items():
            with self.subTest(entidade=ent):
                self.assertTrue(erp.sql_so_leitura(m.sql))
                self.assertTrue(m.sql.startswith("SELECT "))
                self.assertNotIn("ORDER BY", m.sql)
                # o `?` viraria marcador de parâmetro no driver
                self.assertNotIn("?", m.sql)

    def test_oferece_as_tres_entidades(self):
        s = etrade.perfil()
        self.assertEqual((s.ident, s.banco), ("etrade", "sqlserver"))
        self.assertEqual(sorted(s.entidades),
                         ["estoque", "participantes", "produtos"])
        for ent in s.entidades:
            self.assertEqual(erp.problemas(s, ent), [])
        self.assertEqual(
            list(s.mapeamento("estoque").colunas),
            ["cod_item", "qtd", "vl_unit", "vl_item", "unid", "ind_prop",
             "inativo"])
        self.assertIn("tipo_item", s.mapeamento("produtos").colunas)

    def test_monta_o_sql_do_sql_server(self):
        q = erp.consulta(etrade.perfil(), "produtos", "2")
        sql, params, chaves = bancos.SqlServer(erp.Conexao()).montar(q)
        self.assertTrue(sql.startswith("SELECT [cod_item], [descr_item]"))
        self.assertIn("FROM Produto p LEFT JOIN UnidadeMedida u", sql)
        self.assertIn("aliq_icms", chaves)
        self.assertEqual(params, [])

    def test_ida_e_volta_no_json(self):
        s = etrade.perfil()
        self.assertEqual(erp.Sistema.de_dict(s.para_dict()).para_dict(),
                         s.para_dict())

    def test_filial_pelo_cnpj_so_digitos(self):
        f = [{"codigo": 1, "nome": "A", "cnpj": "11.222.333/0001-81"},
             {"codigo": 2, "nome": "B", "cnpj": ""},
             {"codigo": 3, "nome": "C", "cnpj": None}]
        self.assertEqual(etrade.filial_do_cnpj(f, "11222333000181")["codigo"],
                         1)
        self.assertIsNone(etrade.filial_do_cnpj(f, "99999999000191"))
        self.assertIsNone(etrade.filial_do_cnpj(f, ""))

    def test_cnpj_alfanumerico_nao_perde_as_letras(self):
        f = [{"codigo": 1, "nome": "A", "cnpj": "12.ABC.345/01DE-35"},
             {"codigo": 2, "nome": "B", "cnpj": "12.XYZ.345/01WK-35"}]
        self.assertEqual(etrade.filial_do_cnpj(f, "12abc34501de35")["codigo"],
                         1)
        self.assertEqual(etrade.filial_do_cnpj(f, "12XYZ34501WK35")["codigo"],
                         2)
        self.assertIsNone(etrade.filial_do_cnpj(f, "12345013500000"))

    def test_conexao_guarda_o_cnpj_alfanumerico(self):
        c = erp.Conexao(cnpjs=("12.ABC.345/01DE-35", "11.222.333/0001-81",
                               "", "CNPJ 11444777000161"))
        self.assertEqual(c.cnpjs, ["11222333000181", "11444777000161",
                                   "12ABC34501DE35"])
        self.assertTrue(c.atende("12.abc.345/01de-35"))
        self.assertTrue(c.atende("11.222.333/0001-81"))
        self.assertFalse(c.atende("12XYZ34501WK35"))
        self.assertFalse(c.atende(""))

    def test_duas_filiais_com_o_mesmo_cnpj_nao_se_escolhe(self):
        f = [{"codigo": 1, "nome": "LOJA", "cnpj": "11222333000181"},
             {"codigo": 2, "nome": "DEPÓSITO", "cnpj": "11222333000181"}]
        self.assertIsNone(etrade.filial_do_cnpj(f, "11222333000181"))
        self.assertEqual(len(etrade.filiais_do_cnpj(f, "11222333000181")), 2)


class TestCompletar(unittest.TestCase):

    ANTIGO = {
        "sql": "SELECT p.Codigo AS cod_item, p.Nome AS descr_item, "
               "u.Codigo AS unid, p.NCM AS cod_ncm, c.Codigo AS cest, "
               "p.Codigo_EAN AS cod_barra, p.ExTipi AS ex_ipi "
               "FROM Produto p "
               "LEFT JOIN UnidadeMedida u ON u.Ide = p.Unidade_Venda__Ide "
               "LEFT JOIN Cest c ON c.Ide = p.CEST",
        "colunas": {k: k for k in ("cod_item", "descr_item", "unid",
                                   "cod_ncm", "cest", "cod_barra",
                                   "ex_ipi")}}

    def test_nao_toca_no_que_a_pessoa_mudou(self):
        s = etrade.perfil()
        s.entidades = {"produtos": erp.Mapeamento(tabela="MinhaTabela",
                                                  colunas={"cod_item": "X"})}
        self.assertTrue(etrade.completar(s))
        self.assertEqual(s.mapeamento("produtos").tabela, "MinhaTabela")
        self.assertTrue(s.oferece("participantes") and s.oferece("estoque"))
        self.assertFalse(etrade.completar(s))

    def test_perfil_de_versao_anterior_ganha_o_que_falta(self):
        s = erp.Sistema("E-Trade", "sqlserver", {"produtos": self.ANTIGO},
                        etrade.IDENT)
        self.assertTrue(etrade.completar(s))
        self.assertEqual(s.para_dict(), etrade.perfil().para_dict())
        self.assertFalse(etrade.completar(s))

    def test_consulta_sem_o_tipo_do_item_e_atualizada(self):
        sql = etrade._PRODUTOS_SEM_TIPO
        self.assertNotIn("TipoMercadoria", sql)
        s = erp.Sistema("E-Trade", "sqlserver", {"produtos": {
            "sql": sql, "colunas": {k: k for k in (
                *self.ANTIGO["colunas"], "aliq_icms")}}}, etrade.IDENT)
        self.assertTrue(etrade.atualizar(s))
        self.assertIn("tipo_item", s.mapeamento("produtos").colunas)
        self.assertFalse(etrade.atualizar(s))

    def test_consulta_antiga_com_coluna_tirada_e_da_pessoa(self):
        colunas = dict(self.ANTIGO["colunas"])
        del colunas["ex_ipi"]
        s = erp.Sistema("E-Trade", "sqlserver", {
            "produtos": dict(self.ANTIGO, colunas=colunas)}, etrade.IDENT)
        etrade.completar(s)
        self.assertEqual(s.mapeamento("produtos").sql, self.ANTIGO["sql"])


class TestTabelaCrua(unittest.TestCase):
    """O *Sugerir pelo nome* casava a unidade com `Unidade_Venda__Ide` e o
    CEST com a coluna que só aponta para a tabela dele: o 0200 recebia o
    GUID, e o TIPO_ITEM, o `N` da coluna `Tipo`."""

    COLUNAS = ("Codigo", "Nome", "Unidade_Venda__Ide", "NCM", "CEST",
               "Codigo_EAN", "Tipo")

    def _sistema(self, ident, tabela="Produto", banco="sqlserver"):
        return erp.Sistema("X", banco, {"produtos": erp.Mapeamento(
            tabela=tabela, colunas=erp.sugerir("produtos", self.COLUNAS))},
            ident)

    def test_vira_a_consulta_pronta_em_qualquer_perfil(self):
        for ident in (etrade.IDENT, "feito_a_mao"):
            for tabela in ("Produto", "dbo.Produto"):
                with self.subTest(ident=ident, tabela=tabela):
                    s = self._sistema(ident, tabela)
                    self.assertEqual(s.mapeamento("produtos").colunas["unid"],
                                     "Unidade_Venda__Ide")
                    self.assertTrue(etrade.atualizar(s))
                    self.assertEqual(
                        s.mapeamento("produtos").para_dict(),
                        etrade.perfil().mapeamento("produtos").para_dict())
                    self.assertTrue(etrade.precisa_de_filial(s))
                    self.assertFalse(etrade.atualizar(s))

    def test_outro_banco_ou_tabela_fica(self):
        for s in (self._sistema("x", "PRODUTOS"),
                  self._sistema("x", banco="mysql")):
            self.assertFalse(etrade.atualizar(s))

    def test_guid_nunca_passa_por_valor(self):
        guid = "A808C649-C097-489E-AEC3-BD2B181E68FB"
        with self.assertRaises(ValueError) as ctx:
            erp.linhas("produtos", [{"cod_item": "1", "unid": guid}])
        self.assertIn("Unidade", str(ctx.exception))
        # o código do item pode ser o que o ERP quiser
        self.assertEqual(len(erp.linhas("produtos", [{"cod_item": guid}])), 1)


class TestPreencher(unittest.TestCase):

    def test_preencher(self):
        s = erp.preencher("f = :empresa AND d >= :dia_seguinte", "2",
                          datetime.date(2026, 12, 31))
        self.assertEqual(s, "f = 2 AND d >= '20270101'")
        with self.assertRaises(ValueError):
            erp.preencher(":empresa", "1; DROP")

    def test_sem_data_e_amanha(self):
        depois = datetime.date.today() + datetime.timedelta(days=1)
        self.assertEqual(erp.preencher(":dia_seguinte"),
                         depois.strftime("'%Y%m%d'"))

    def test_sem_filial_pede_a_filial(self):
        for vazio in ("", None, "  "):
            with self.assertRaises(ValueError) as ctx:
                erp.preencher("f = :empresa", vazio)
            self.assertIn("filial", str(ctx.exception))

    def test_consulta_sem_marcador_aceita_empresa_que_nao_e_numero(self):
        # outro ERP, em que o código da empresa é texto
        sql = "SELECT A FROM T"
        self.assertEqual(erp.preencher(sql, "MATRIZ"), sql)

    def test_consulta_do_perfil_sai_preenchida(self):
        s = etrade.perfil()
        sql = erp.consulta(s, "estoque", "2", data_fim=DIA).origem["sql"]
        self.assertIn("'20260701'", sql)
        self.assertNotIn(":", sql)
        self.assertIn(":empresa", s.mapeamento("estoque").sql)

    def test_tabela_nao_tem_o_que_preencher(self):
        s = erp.Sistema("X", "firebird", {"produtos": {
            "tabela": "PRODUTOS", "colunas": {"cod_item": "CODIGO"}}})
        self.assertEqual(erp.consulta(s, "produtos", "A1").origem,
                         {"tabela": "PRODUTOS"})


class TestEstoqueNaData(_BancoEtrade):

    def movimento(self, ide, produto, tipo, qtde, data="20260715",
                  relacionado=VAZIO, efetivado=1, desefetivado=0, filial=1,
                  grade="g1"):
        self.inserir("Movimento", "m" + ide, data, filial, 0)
        self.inserir("Movimento_Produto", ide, "m" + ide, produto, grade,
                     tipo, qtde, relacionado, efetivado, desefetivado, 0)

    def item(self, ide, qtde=10, preco=2, **produto):
        self.produto(ide, **produto)
        self.inserir("Estoque_Atual", ide, "g1", 1, qtde, 0)
        if preco is not None:
            self.inserir("ProdutoPreco", ide, CUSTO1, preco, 0)

    def quantidades(self, **ler):
        return {cod: ln["qtd"]
                for cod, ln in self.ler("estoque", **ler).items()}

    def test_cada_tipo_de_movimento(self):
        for tipo, esperado in (("S", 13), ("B", 13), ("E", 7), ("P", 7),
                               ("A", 7), ("I", 7), ("C", 10)):
            with self.subTest(tipo=tipo):
                self.item("p" + tipo)
                self.movimento("x" + tipo, "p" + tipo, tipo, 3)
                self.assertEqual(self.quantidades()["Cp" + tipo], esperado)

    def test_composicao(self):
        for ide in ("um", "zero", "sem", "kit1", "kit0", "kitx"):
            self.item(ide)
        self.inserir("ProdutoComposicao", "kit1", 1, 0)
        self.inserir("ProdutoComposicao", "kit0", 0, 0)
        for ide in ("1", "0", "x"):         # o kit vendido: 4 unidades
            self.movimento("k" + ide, "kit" + ide, "S", 4)
        self.movimento("i1", "um", "I", 3, relacionado="k1")
        self.movimento("i0", "zero", "I", 3, relacionado="k0")
        self.movimento("ix", "sem", "I", 3, relacionado="kx")
        q = self.quantidades()
        self.assertEqual(q["Cum"], 13)          # a quantidade
        self.assertEqual(q["Czero"], 22)        # × a do relacionado
        self.assertEqual(q["Csem"], 10)         # não é composição: nada

    def test_composicao_repetida_nao_multiplica_o_movimento(self):
        self.item("comp")
        self.item("kit")
        for _ in range(3):
            self.inserir("ProdutoComposicao", "kit", 1, 0)
        self.inserir("ProdutoComposicao", "kit", 0, -1)     # excluída
        self.movimento("k", "kit", "S", 2)
        self.movimento("i", "comp", "I", 3, relacionado="k")
        self.assertEqual(self.quantidades(), {"Ccomp": 13, "Ckit": 12})

    def test_composicao_excluida_depois_da_venda_ainda_se_desfaz(self):
        for ide in ("a", "b", "kit", "kit2"):
            self.item(ide)
        self.inserir("ProdutoComposicao", "kit", 0, -1)     # só a excluída
        self.inserir("ProdutoComposicao", "kit2", 0, -1)    # a ativa vale
        self.inserir("ProdutoComposicao", "kit2", 1, 0)
        self.movimento("k", "kit", "S", 4)
        self.movimento("k2", "kit2", "S", 4)
        self.movimento("i", "a", "I", 3, relacionado="k")
        self.movimento("j", "b", "I", 3, relacionado="k2")
        q = self.quantidades()
        self.assertEqual((q["Ca"], q["Cb"]), (22, 13))

    def test_relacionado_nulo_e_sem_relacionado(self):
        self.item("p")
        self.movimento("a", "p", "I", 3, relacionado=None)
        self.assertEqual(self.quantidades(), {"Cp": 7})

    def test_conexao_antiga_sem_filial_recusa_a_segunda_empresa(self):
        """Duas empresas na conexão da versão anterior: ler a filial 1 pela
        segunda empresa daria o estoque de outra."""
        self.item("p")
        antiga = erp.Conexao("Antiga", etrade.IDENT, base=self.base,
                             cnpjs=("11222333000181", "11444777000161"))
        self.cfg.conexoes.append(antiga)
        con = self.cfg.da_empresa("11444777000161")[0]
        for entidade in ("estoque", "produtos"):
            with self.assertRaises(ValueError):
                caso.ler(self.cfg, con, entidade, data_fim=DIA)

    def test_so_o_efetivado_e_nao_desefetivado_da_filial(self):
        self.item("p")
        self.movimento("a", "p", "S", 1, efetivado=0)
        self.movimento("b", "p", "S", 2, desefetivado=1)
        self.movimento("c", "p", "S", 4, filial=2)
        self.assertEqual(self.quantidades(), {"Cp": 10})

    def test_o_proprio_dia_fica_e_o_seguinte_se_desfaz(self):
        self.item("p")
        self.movimento("a", "p", "S", 1, data="20260630 23:59")
        self.movimento("b", "p", "S", 2, data="20260701 00:00")
        self.assertEqual(self.quantidades(), {"Cp": 12})
        self.assertEqual(self.quantidades(dia=datetime.date(2026, 7, 1)),
                         {"Cp": 10})

    def test_grades_do_mesmo_produto_se_somam(self):
        self.item("p")
        self.inserir("Estoque_Atual", "p", "g2", 1, 5, 0)
        self.movimento("a", "p", "S", 1)
        self.movimento("b", "p", "E", 2, grade="g2")
        self.assertEqual(self.quantidades(), {"Cp": 14})

    def test_estoque_e_da_filial_da_conexao(self):
        self.item("p")
        self.inserir("Estoque_Atual", "p", "g1", 2, 70, 0)
        self.movimento("a", "p", "S", 4, filial=2)
        self.assertEqual(self.quantidades(), {"Cp": 10})
        self.assertEqual(self.quantidades(empresa="2"), {"Cp": 74})

    def test_excluidos_ficam_de_fora_e_o_inativo_entra(self):
        self.item("p", inativo=1)
        self.item("q", status=-1)
        self.item("r")
        self.inserir("Estoque_Atual", "r", "g2", 1, 99, -1)
        linhas = self.ler("estoque")
        self.assertEqual({c: (ln["qtd"], ln["inativo"])
                          for c, ln in linhas.items()},
                         {"Cp": (10, 1), "Cr": (10, 0)})

    def test_valor_pelo_custo_e_sem_custo_vale_zero(self):
        self.item("p", preco=2.5)
        self.item("s", preco=None)
        self.item("o", preco=None)
        self.inserir("ProdutoPreco", "s", "outra tabela", 9, 0)
        self.inserir("ProdutoPreco", "o", CUSTO1, 9, -1)
        self.movimento("a", "p", "S", 2)
        linhas = self.ler("estoque")
        self.assertEqual((linhas["Cp"]["vl_unit"], linhas["Cp"]["vl_item"]),
                         (2.5, 30))
        for cod in ("Cs", "Co"):
            self.assertEqual((linhas[cod]["vl_unit"],
                              linhas[cod]["vl_item"]), (0, 0))
        self.assertEqual((linhas["Cp"]["unid"], linhas["Cp"]["ind_prop"]),
                         ("UN", "0"))

    def test_negativo_e_zero_voltam_para_a_previa_contar(self):
        self.item("n", qtde=1)
        self.item("z", qtde=3)
        self.movimento("a", "n", "E", 3)
        self.movimento("b", "z", "E", 3)
        self.assertEqual(self.quantidades(), {"Cn": -2, "Cz": 0})

    def test_custo_repetido_nao_repete_o_item(self):
        self.item("p")
        self.inserir("ProdutoPreco", "p", CUSTO1, 2, 0)
        self.assertEqual(self.quantidades(), {"Cp": 10})

    def test_a_tela_do_perfil_le_as_colunas_com_os_marcadores(self):
        self.item("p")
        sistema = self.cfg.sistema_da(self.con)
        origem = sistema.mapeamento("estoque").origem
        self.assertIn("inativo", caso.colunas(sistema, self.con, origem))
        nomes, linhas = caso.amostra(sistema, self.con, origem, 1)
        self.assertEqual(dict(zip(nomes, linhas[0]))["cod_item"], "Cp")


class TestProdutos(_BancoEtrade):

    def regra(self, ide, classe, cst, aliq, ufs=(), operacao=500, status=0):
        self.inserir("ClasseImpostoOperacao", ide, classe, operacao, cst,
                     aliq, status)
        for uf in ufs:
            self.inserir("ClasseImpostoOperacaoUf", ide, uf, 0)

    def aliquota(self, classe, empresa="1"):
        self.produto("p" + classe, classe=classe)
        return self.ler("produtos", empresa=empresa)["Cp" + classe][
            "aliq_icms"]

    def test_cadastro(self):
        self.inserir("Cest", "c", "0200420", 0)
        self.produto("a", cest="c", inativo=1)
        self.produto("b", unidade=VAZIO)
        self.produto("x", status=-1)
        linhas = self.ler("produtos")
        self.assertEqual(sorted(linhas), ["Ca", "Cb"])
        self.assertEqual(
            {k: linhas["Ca"][k] for k in ("descr_item", "unid", "cest",
                                          "cod_ncm", "aliq_icms")},
            {"descr_item": "NOME a", "unid": "UN", "cest": "0200420",
             "cod_ncm": "21069090", "aliq_icms": None})
        self.assertIsNone(linhas["Cb"]["unid"])

    def test_tipo_da_mercadoria_vira_o_tipo_item_do_0200(self):
        for ide, tipo in (("a", 0), ("b", 7), ("c", 10), ("d", 99)):
            self.produto(ide, tipo=tipo)
        doc = SpedDocument.de_texto(icms_basico().texto())
        linhas = caso.completar_inventario(
            self.cfg, self.con,
            [{"cod_item": "C" + i, "qtd": 1, "vl_item": 1} for i in "abcd"],
            doc.codigos_0200())
        doc.importar_inventario_h010(linhas, "30112026")
        i_cod, i_tipo = (doc._ix("0200", c) for c in ("COD_ITEM",
                                                      "TIPO_ITEM"))
        tipos = {r.valor(i_cod): r.valor(i_tipo) for r in doc.registros
                 if r.reg == "0200"}
        self.assertEqual([tipos["C" + i] for i in "abcd"],
                         ["00", "07", "10", "99"])

    def test_a_regra_da_uf_ganha_da_generica(self):
        self.regra("g", "k", "000", 18)
        self.regra("u", "k", "020", 12, ufs=("MG", "RJ"))
        self.assertEqual(self.aliquota("k"), 12)
        # a filial 2 é de SP: só a genérica serve
        self.assertEqual(self.ler("produtos", empresa="2")["Cpk"][
            "aliq_icms"], 18)

    def test_regra_da_uf_sem_debito_nao_cai_na_generica(self):
        self.regra("g", "k", "000", 18)
        self.regra("u", "k", "060", 0, ufs=("MG",))
        self.assertIsNone(self.aliquota("k"))

    def test_sem_regra_fica_vazia_nunca_zero(self):
        self.regra("a", "st", "060", 18)            # CST sem débito próprio
        self.regra("b", "op", "000", 18, operacao=100)
        self.regra("c", "uf", "000", 18, ufs=("SP",))
        self.regra("d", "zero", "000", 0)
        self.regra("e", "exc", "000", 18, status=-1)
        for classe in ("st", "op", "uf", "zero", "exc", "nada"):
            with self.subTest(classe=classe):
                self.assertIsNone(self.aliquota(classe))

    def test_regras_que_discordam_nao_se_adivinha(self):
        self.regra("a", "k", "000", 18)
        self.regra("b", "k", "000", 12)
        self.assertIsNone(self.aliquota("k"))


class TestPessoas(_BancoEtrade):

    def pessoa(self, codigo, cnpj, ie="", ie_pf="", cidade="Uberaba",
               uf="MG", status=0):
        self.inserir("Cli_For", codigo, "PESSOA", cnpj, ie, ie_pf, "",
                     "RUA A", "10", "", "CENTRO", cidade, uf, "br", status)

    def test_documento_inscricao_e_municipio(self):
        self.inserir("Pais", "br", "1058", 0)
        for cidade, uf, cod in (("Uberaba", "MG", 3170107),
                                ("Bonito", "MS", 5002209),
                                ("Bonito", "PE", 2602308)):
            self.inserir("Cidades", cidade, uf, cod, 0)
        self.pessoa(1, "11.222.333/0001-81", ie="0621234560099")
        # na pessoa física, `Inscricao` guarda o RG: a IE é a de produtor
        self.pessoa(2, "529.982.247-25", ie="MG123", ie_pf="0011223344556")
        self.pessoa(3, "52998224725", ie="MG123")
        self.pessoa(4, "", cidade="Bonito", uf="PE")
        self.pessoa(5, "", cidade="Lugar nenhum")
        self.pessoa(6, "", status=-1)
        linhas = self.ler("participantes")
        self.assertEqual(sorted(linhas), [1, 2, 3, 4, 5])
        self.assertEqual({c: (ln["ie"], ln["cod_mun"])
                          for c, ln in linhas.items()},
                         {1: ("0621234560099", 3170107),
                          2: ("0011223344556", 3170107), 3: ("", 3170107),
                          4: ("", 2602308), 5: ("", None)})
        self.assertEqual((linhas[1]["cnpj"], linhas[1]["cod_pais"],
                          linhas[1]["end"], linhas[1]["num"]),
                         ("11.222.333/0001-81", "1058", "RUA A", "10"))


if __name__ == "__main__":
    unittest.main()
