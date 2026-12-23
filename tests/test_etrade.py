# -*- coding: utf-8 -*-
"""A conexão pronta com o E-Trade: o `ArqID.txt` dá servidor, usuário e
senha; o perfil traz o cadastro de produtos; e o inventário de uma planilha
avulsa se completa com ele. Sem servidor: o banco é o SQLite de
`test_erp`; o E-Trade de verdade só no teste que o ambiente apontar. O
perfil está em `test_etrade_perfil`; a escolha do banco e da filial, em
`test_conexao_etrade`."""

import json
import os
import unittest
from unittest import mock

from sped_tables.aplicacao import conexao_etrade
from sped_tables.aplicacao import erp as caso
from sped_tables.dominio import erp
from sped_tables.dominio.sped_model import SpedDocument
from sped_tables.infra import config, etrade, sistemas_erp
from tests.fabrica import PastaTemporaria, icms_basico
from tests.test_erp import _banco_sqlite, _sistema_sqlite


def _arqid(pasta, **valores):
    d = {"DataSource": "localhost\\sql2019", "AttachFile": "", "User": "sa",
         "Password": "segredo", "Timeout": 30, "PasswordEncrypted": ""}
    d.update(valores)
    caminho = os.path.join(pasta, "ArqID.txt")
    with open(caminho, "w", encoding="utf-8-sig") as fh:
        json.dump(d, fh)
    return caminho


class TestArqID(unittest.TestCase):

    def setUp(self):
        self._p = PastaTemporaria()
        self.pasta = self._p.__enter__()
        self.addCleanup(self._p.__exit__, None, None, None)

    def test_le_servidor_usuario_e_senha(self):
        d = etrade.ler_arqid(_arqid(self.pasta))
        self.assertEqual(d, {"servidor": "localhost\\sql2019",
                             "usuario": "sa", "senha": "segredo"})

    def test_sem_arquivo_e_none(self):
        self.assertIsNone(etrade.ler_arqid(os.path.join(self.pasta, "x.txt")))
        with self.assertRaises(caso.ErroDeBanco) as ctx:
            conexao_etrade.dados_etrade(os.path.join(self.pasta, "x.txt"))
        self.assertIn("não está instalado", str(ctx.exception))

    def test_recusa_o_que_nao_serve(self):
        for valores in ({"PasswordEncrypted": "QUJD"}, {"DataSource": ""}):
            with self.subTest(valores=valores):
                with self.assertRaises(etrade.ArqIDInvalido):
                    etrade.ler_arqid(_arqid(self.pasta, **valores))
        quebrado = os.path.join(self.pasta, "q.txt")
        with open(quebrado, "w", encoding="utf-8") as fh:
            fh.write("{não é json")
        with self.assertRaises(caso.ErroDeBanco):
            conexao_etrade.dados_etrade(quebrado)

    def test_caminho_vem_do_config(self):
        caminho = _arqid(self.pasta)
        with mock.patch.dict(os.environ, {config.VARIAVEL_ETRADE: caminho}):
            self.assertEqual(config.arqid_etrade(), caminho)
            self.assertEqual(conexao_etrade.dados_etrade()["usuario"], "sa")


class TestCompletarInventario(unittest.TestCase):

    def setUp(self):
        self._p = PastaTemporaria()
        p = self._p.__enter__()
        self.addCleanup(self._p.__exit__, None, None, None)
        banco = os.path.join(p, "erp.db")
        _banco_sqlite(banco)
        self.cfg = sistemas_erp.Configuracao(
            {"erp_sql": _sistema_sqlite()},
            [erp.Conexao("Matriz", "erp_sql", base=banco)])
        self.doc = SpedDocument.de_texto(icms_basico().texto())

    def test_so_o_item_novo_e_completado_e_a_planilha_prevalece(self):
        # P1 está no 0200 do arquivo: fica como veio; P2 e P3 viram novos
        # num arquivo que só tem P1
        doc = SpedDocument.de_texto(icms_basico(
            itens=[{"COD_ITEM": "P1"}]).texto())
        linhas = [{"cod_item": "P1", "qtd": "1", "vl_item": "1"},
                  {"cod_item": "P2", "qtd": "2", "vl_item": "4",
                   "descr_item": "NOME DA PLANILHA", "_linha": 3},
                  {"cod_item": "P3", "qtd": "1", "vl_item": "1"}]
        saida = caso.completar_inventario(
            self.cfg, self.cfg.conexoes[0], linhas,
            doc.codigos_0200())
        self.assertIs(saida[0], linhas[0])
        self.assertEqual(saida[1]["descr_item"], "NOME DA PLANILHA")
        self.assertEqual(saida[1]["cod_ncm"], "21069090")
        self.assertEqual(saida[1]["_linha"], 3)
        self.assertEqual(saida[2]["descr_item"], "PRODUTO TRES")

    def test_nada_a_completar_nem_consulta(self):
        linhas = [{"cod_item": "P1", "qtd": "1"}]
        with mock.patch.object(caso, "produtos") as p:
            self.assertEqual(caso.completar_inventario(
                self.cfg, self.cfg.conexoes[0], linhas,
                self.doc.codigos_0200()), linhas)
        p.assert_not_called()


@unittest.skipUnless(os.environ.get("SPED_TABLES_ETRADE_REAL"),
                     "E-Trade de verdade só com SPED_TABLES_ETRADE_REAL=1")
class TestEtradeReal(unittest.TestCase):
    """Contra o E-Trade deste computador, pelo ArqID: conecta, acha o banco
    e lê o cadastro de produtos com a unidade preenchida."""

    def test_le_os_produtos(self):
        cfg = sistemas_erp.Configuracao()
        dados = conexao_etrade.dados_etrade()
        achado = conexao_etrade.procurar(dados, "")[0]
        con = conexao_etrade.ligar(cfg, dados, achado, achado.filiais[0], "")
        produtos = caso.produtos(cfg, con)
        self.assertTrue(produtos)
        self.assertTrue(all(p.get("unid") for p in produtos))


if __name__ == "__main__":
    unittest.main()
