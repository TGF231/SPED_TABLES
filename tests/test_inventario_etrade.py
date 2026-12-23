# -*- coding: utf-8 -*-
"""O inventário lido do sistema: a posição na data, o que entra e o que fica
de fora, a prévia na tela e a gravação no bloco H. O E-Trade é o SQLite de
`test_etrade_perfil`; o de verdade, só quando o ambiente apontar."""

import datetime
import os
import unittest
from unittest import mock

from sped_tables.aplicacao import conexao_etrade
from sped_tables.aplicacao import erp as caso
from sped_tables.dominio import erp, etrade
from sped_tables.dominio.sped_model import (CelulasInvalidas, SpedDocument,
                                            _to_num)
from sped_tables.infra import bancos, sistemas_erp
from tests import test_interface as ti
from tests.fabrica import PastaTemporaria, icms_basico
from tests.test_etrade_perfil import CUSTO1, DIA, VAZIO, _BancoEtrade
from tests.test_interface import TEM_QT, _esperar

DATA = DIA.strftime("%d%m%Y")


def _texto(dia):
    return dia.strftime("%d%m%Y")


def _amanha():
    return datetime.date.today() + datetime.timedelta(days=1)


class _Inventario(_BancoEtrade):
    """Seis itens: P1 com um movimento depois da data, I1 inativo hoje, C1
    sem custo, N1 que fica negativo, Z1 zerado e D1 com preço quebrado."""

    def setUp(self):
        super().setUp()
        for ide, qtde, preco, inativo in (
                ("P1", 8, 2.5, 0), ("I1", 4, 1, 1), ("C1", 5, None, 0),
                ("N1", 1, 3, 0), ("Z1", 0, 3, 1), ("D1", 3, 1.23456789, 0)):
            self.produto(ide, inativo=inativo)
            self.inserir("Estoque_Atual", ide, "g1", 1, qtde, 0)
            if preco is not None:
                self.inserir("ProdutoPreco", ide, CUSTO1, preco, 0)
        for ide, tipo, qtde in (("P1", "S", 2), ("N1", "E", 4)):
            self.inserir("Movimento", "m" + ide, "20260715", 1, 0)
            self.inserir("Movimento_Produto", "x" + ide, "m" + ide, ide,
                         "g1", tipo, qtde, VAZIO, 1, 0, 0)


class TestRegraDasLinhas(unittest.TestCase):
    """Vale para qualquer ERP: só domínio, sem banco."""

    def posicao(self, *linhas):
        return erp.posicao_do_inventario(linhas, DIA)

    def test_so_entra_saldo_maior_que_zero(self):
        p = self.posicao({"cod_item": "A", "qtd": 2, "vl_unit": 1},
                         {"cod_item": "B", "qtd": 0, "vl_unit": 1},
                         {"cod_item": "C", "qtd": -1, "vl_unit": 1})
        self.assertEqual([ln["cod_item"] for ln in p.linhas], ["A"])
        self.assertEqual((p.negativos, p.zerados), (1, 1))

    def test_resto_de_conta_que_o_arquivo_nao_escreve_e_zero(self):
        p = self.posicao({"cod_item": "A", "qtd": 1e-9},
                         {"cod_item": "B", "qtd": -1e-9})
        self.assertEqual((p.linhas, p.negativos, p.zerados), ([], 0, 2))

    def test_quantidade_em_texto_brasileiro(self):
        p = self.posicao({"cod_item": "A", "qtd": "1.234,56"},
                         {"cod_item": "B", "qtd": "-0,5"})
        self.assertEqual((len(p.linhas), p.negativos), (1, 1))

    def test_quantidade_ilegivel_nao_some(self):
        # sair da lista como "zerado" esconderia o erro: ela segue, e a
        # importação a recusa
        p = self.posicao({"cod_item": "P1", "qtd": "abc", "vl_item": 1})
        self.assertEqual(len(p.linhas), 1)
        with self.assertRaises(CelulasInvalidas):
            SpedDocument.de_texto(
                icms_basico().texto()).importar_inventario_h010(
                    p.linhas, DATA)

    def test_item_repetido_soma_o_texto_brasileiro(self):
        # estoque por depósito num ERP que guarda o número como texto
        r = erp.estoque_na_data(
            [{"cod_item": "A", "qtd": "1.234,56", "vl_item": "10,50"},
             {"cod_item": "A", "qtd": 1, "vl_item": None}], DATA)
        self.assertEqual((r[0]["qtd"], r[0]["vl_item"]), (1235.56, 10.5))

    def test_parcela_ilegivel_chega_a_importacao(self):
        for chave in ("qtd", "vl_item"):
            for ordem in (("abc", 2, 3), (2, "abc", 3), (2, 3, "abc")):
                with self.subTest(chave=chave, ordem=ordem):
                    r = erp.estoque_na_data(
                        [dict({"cod_item": "P1", "qtd": 1, "vl_item": 1},
                              **{chave: v}) for v in ordem], DATA)
                    self.assertEqual(r[0][chave], "abc")
                    p = self.posicao(*r)
                    with self.assertRaises(CelulasInvalidas) as ctx:
                        SpedDocument.de_texto(
                            icms_basico().texto()).importar_inventario_h010(
                                p.linhas, DATA)
                    self.assertIn("'abc'", str(ctx.exception))

    def test_contagens_sao_so_do_que_entra(self):
        p = self.posicao(
            {"cod_item": "A", "qtd": 1, "vl_unit": 2, "inativo": 1},
            {"cod_item": "B", "qtd": 1, "vl_item": "3,00", "inativo": "1"},
            {"cod_item": "C", "qtd": 1, "vl_unit": 0, "inativo": 0},
            {"cod_item": "D", "qtd": 0, "vl_unit": 0, "inativo": 1})
        self.assertEqual((p.inativos, p.sem_custo), (2, 1))

    def test_sem_inativos_so_conta_o_que_tinha_saldo(self):
        linhas = ({"cod_item": "A", "qtd": 1, "vl_unit": 2, "inativo": 1},
                  {"cod_item": "B", "qtd": 0, "inativo": 1},
                  {"cod_item": "C", "qtd": 3, "vl_unit": 2, "inativo": 0})
        p = erp.posicao_do_inventario(linhas, DIA, sem_inativos=True)
        self.assertEqual([ln["cod_item"] for ln in p.linhas], ["C"])
        self.assertEqual((p.inativos, p.zerados, p.sem_custo), (1, 1, 0))
        # desmarcar não consulta o banco de novo
        p = erp.posicao_do_inventario(p.registros, p.dia)
        self.assertEqual([ln["cod_item"] for ln in p.linhas], ["A", "C"])

    def test_inativo_nao_segue_para_o_sped(self):
        p = self.posicao({"cod_item": "A", "qtd": 1, "inativo": 1})
        self.assertEqual(p.linhas, [{"cod_item": "A", "qtd": 1}])

    def test_custo_de_hoje_so_no_estoque_recalculado(self):
        hoje = datetime.date.today()
        s = etrade.perfil()
        self.assertTrue(etrade.custo_de_hoje(s, DIA, hoje))
        self.assertFalse(etrade.custo_de_hoje(s, hoje, hoje))
        # outro ERP, ou a consulta que a pessoa escreveu: não se sabe
        s.entidades["estoque"] = erp.Mapeamento(
            tabela="SALDOS", colunas={"cod_item": "C", "qtd": "Q"})
        self.assertFalse(etrade.custo_de_hoje(s, DIA, hoje))


class TestInventarioPeloCaso(_Inventario):

    def test_posicao_do_etrade(self):
        p = caso.inventario(self.cfg, self.con, DATA)
        self.assertEqual({ln["cod_item"]: ln["qtd"] for ln in p.linhas},
                         {"CP1": 10, "CI1": 4, "CC1": 5, "CD1": 3})
        self.assertEqual(
            (p.dia, p.inativos, p.negativos, p.zerados, p.sem_custo,
             p.custo_de_hoje), (DIA, 1, 1, 1, 1, True))
        # o cadastro vem junto, para o 0200 dos itens novos
        self.assertEqual(p.linhas[0]["descr_item"], "NOME P1")

    def test_data_invalida_ou_futura_nao_consulta(self):
        for ruim in ("", "3006", "30/06/26", "31022026", "00000000",
                     _texto(_amanha())):
            for ler in (caso.estoque, caso.inventario):
                with self.subTest(data=ruim, ler=ler.__name__), \
                        mock.patch.object(bancos, "adaptador") as ad:
                    with self.assertRaises(caso.ErroDeBanco) as ctx:
                        ler(self.cfg, self.con, ruim)
                    ad.assert_not_called()
                    self.assertIn("data do inventário",
                                  str(ctx.exception).lower())

    def test_hoje_vale(self):
        p = caso.inventario(self.cfg, self.con,
                            _texto(datetime.date.today()))
        self.assertFalse(p.custo_de_hoje)
        self.assertEqual(p.negativos, 0)

    def test_vl_inv_e_a_soma_dos_h010(self):
        doc = SpedDocument.de_texto(icms_basico().texto())
        p = caso.inventario(self.cfg, self.con, DATA)
        doc.importar_inventario_h010(p.linhas, DATA)
        i_cod, i_vl = doc._ix("H010", "COD_ITEM"), doc._ix("H010", "VL_ITEM")
        valores = {r.valor(i_cod): r.valor(i_vl) for r in doc.registros
                   if r.reg == "H010"}
        self.assertEqual(valores, {"CP1": "25,00", "CI1": "4,00",
                                   "CC1": "0,00", "CD1": "3,70"})
        h005 = next(r for r in doc.registros if r.reg == "H005")
        self.assertEqual(
            _to_num(h005.valor(doc._ix("H005", "VL_INV"))),
            round(sum(_to_num(v) for v in valores.values()), 2))


@unittest.skipUnless(TEM_QT, "PyQt6 não instalado")
class TestInventarioNaTela(_Inventario):
    setUpClass = classmethod(ti.TestJanela.setUpClass.__func__)
    tearDownClass = classmethod(ti.TestJanela.tearDownClass.__func__)
    _falhas = ti.TestJanela._falhas

    def setUp(self):
        super().setUp()
        ti.TestJanela.setUp(self)
        from sped_tables.interface.dialogos import erp as dlg_erp
        pasta = PastaTemporaria()
        p = pasta.__enter__()
        self.addCleanup(pasta.__exit__, None, None, None)
        self.pasta = p
        self.j = self.ed.JanelaPrincipal()
        self.assertTrue(self.j.abrir_caminho(icms_basico().gravar(p)))
        _esperar()
        troca = mock.patch.object(dlg_erp, "escolher_conexao",
                                  return_value=(self.cfg, self.con))
        self.escolher = troca.start()
        self.addCleanup(troca.stop)

    def tearDown(self):
        self.j.alterado = False
        self.j.close()
        ti.TestJanela.tearDown(self)
        self.assertEqual(self.erros, [], self._falhas())

    def tela(self, data=DATA):
        from sped_tables.interface.dialogos.inventario import (
            DialogoImportarInventario)
        return DialogoImportarInventario(self.j.doc, data, self.j)

    def h010(self):
        i = self.j.doc._ix("H010", "COD_ITEM")
        return [r.valor(i) for r in self.j.doc.registros if r.reg == "H010"]

    def test_a_previa_diz_o_que_entra_e_o_que_fica_de_fora(self):
        inv = self.tela()
        self.assertTrue(inv.chk_inativos.isHidden())
        inv._do_erp()
        # como no relatório do E-Trade: o inativo fica de fora, e é dito
        self.assertFalse(inv.chk_inativos.isHidden())
        self.assertTrue(inv.chk_inativos.isChecked())
        self.assertIn("<b>3</b> item(ns) com saldo", inv.lbl.text())
        self.assertIn("1 item(ns) inativos hoje tinham saldo na data e "
                      "ficaram de fora", inv.lbl.text())
        inv.chk_inativos.setChecked(False)
        texto = inv.lbl.text()
        for parte in ("30/06/2026", "<b>4</b> item(ns) com saldo",
                      "custo de hoje, não o da data",
                      "1 item(ns) inativos hoje",
                      "1 com quantidade negativa",
                      "1 item(ns) sem custo"):
            self.assertIn(parte, texto)
        self.assertEqual(self.h010(), [])           # só a prévia
        self.assertNotIn("inativo", inv.combos)
        self.assertNotIn("inativo", inv.cabecalho)
        inv._importar()
        self.assertEqual(sorted(self.h010()), ["CC1", "CD1", "CI1", "CP1"])
        self.assertTrue(self.j.alterado)

    def test_a_previa_cala_o_que_nao_houve(self):
        self.executar("DELETE FROM Produto WHERE Ide <> 'P1'")
        inv = self.tela(_texto(datetime.date.today()))
        inv._do_erp()
        texto = inv.lbl.text()
        self.assertIn("<b>1</b> item(ns) com saldo", texto)
        for parte in ("custo", "inativos", "negativa", "zerad"):
            self.assertNotIn(parte, texto)

    def test_quick_nao_fala_de_sistema(self):
        from PyQt6.QtWidgets import QLabel, QPushButton
        from sped_tables.dominio import modos

        def textos(inv):
            return [t for tipo in (QLabel, QPushButton)
                    for w in inv.findChildren(tipo) if not w.isHidden()
                    for t in (w.text(), w.toolTip())]
        self.assertIn("Ler do sistema…", textos(self.tela()))
        with mock.patch.object(self.j, "modo", modos.MODOS[modos.QUICK]):
            inv = self.tela()
            # item fora do 0200 e sem descrição: a conferência também cala
            inv.cabecalho, inv.linhas_brutas = ["cod", "qtd"], [["X9", 1]]
            for chave, i in (("cod_item", 1), ("qtd", 2)):
                inv.combos[chave].addItems(inv.cabecalho)
                inv.combos[chave].setCurrentIndex(i)
            inv._conferir()
            self.assertIn("sem descrição ou unidade", inv.lbl.text())
            for texto in textos(inv):
                for termo in ("sistema", "ERP", "E-Trade"):
                    self.assertNotIn(termo, texto)

    def test_data_recusada_nem_escolhe_conexao(self):
        from sped_tables.interface.aviso_embutido import Caixa
        for ruim in ("", "31022026", _texto(_amanha())):
            with self.subTest(data=ruim), \
                    mock.patch.object(Caixa, "warning") as aviso:
                self.tela(ruim)._do_erp()
                aviso.assert_called_once()
                self.escolher.assert_not_called()

    def test_mudar_a_data_depois_de_ler_exige_ler_de_novo(self):
        # a quantidade é a da data lida: gravar outra no H005 daria um
        # inventário plausível e errado
        inv = self.tela()
        inv._do_erp()
        previa = inv.lbl.text()
        inv.ed_dt.setText("31072026")
        self.assertFalse(inv.b_imp.isEnabled())
        self.assertIn("30/06/2026", inv.lbl.text())
        inv.ed_dt.setText(DATA)
        self.assertTrue(inv.b_imp.isEnabled())
        self.assertEqual(inv.lbl.text(), previa)
        inv.ed_dt.setText("31072026")
        inv._do_erp()
        self.assertTrue(inv.b_imp.isEnabled())
        self.assertIn("31/07/2026", inv.lbl.text())

    def test_planilha_depois_do_sistema_aceita_qualquer_data(self):
        from PyQt6.QtWidgets import QFileDialog
        planilha = os.path.join(self.pasta, "inv.csv")
        with open(planilha, "w", encoding="utf-8") as fh:
            fh.write("codigo;quantidade;valor total\nP1;2;20,00\n")
        inv = self.tela()
        self.assertFalse(inv.grupo.isHidden())
        inv._do_erp()
        # do sistema não há coluna a mapear: a prévia fica no lugar
        self.assertTrue(inv.grupo.isHidden())
        with mock.patch.object(QFileDialog, "getOpenFileName",
                               staticmethod(lambda *a, **k: (planilha, ""))):
            inv._escolher()
        inv.ed_dt.setText("31072026")
        self.assertTrue(inv.b_imp.isEnabled())
        self.assertIn("Planilha lida", inv.lbl.text())
        self.assertFalse(inv.grupo.isHidden())
        self.assertIn("com os dados lidos", inv.chk_atualizar.text())
        self.assertTrue(inv.chk_inativos.isHidden())

    def test_so_inativos_com_saldo_mostra_como_incluir(self):
        self.executar("DELETE FROM Produto WHERE Ide <> 'I1'")
        inv = self.tela()
        inv._do_erp()
        self.assertFalse(inv.b_imp.isEnabled())
        self.assertIn("desmarque", inv.lbl.text())
        self.assertNotIn("Importar inventário", inv.lbl.text())
        inv.ed_dt.setText("31072026")
        inv.ed_dt.setText(DATA)
        self.assertFalse(inv.b_imp.isEnabled())
        inv.chk_inativos.setChecked(False)
        self.assertTrue(inv.b_imp.isEnabled())
        # com a data trocada, a caixa não libera o que é de outro dia
        inv.ed_dt.setText("31072026")
        inv.chk_inativos.setChecked(True)
        inv.chk_inativos.setChecked(False)
        self.assertFalse(inv.b_imp.isEnabled())
        self.assertIn("A data mudou", inv.lbl.text())
        inv.ed_dt.setText(DATA)
        inv._importar()
        self.assertEqual(self.h010(), ["CI1"])

    def test_nenhum_saldo_na_data_avisa_e_nao_libera(self):
        from sped_tables.interface.dialogos import inventario
        self.executar("DELETE FROM Produto WHERE Ide NOT IN ('N1', 'Z1')")
        inv = self.tela()
        with mock.patch.object(inventario, "informar") as aviso:
            inv._do_erp()
        texto = aviso.call_args.args[2]
        self.assertIn("30/06/2026", texto)
        self.assertIn("1 com quantidade negativa", texto)
        self.assertNotIn("<", texto)
        self.assertFalse(inv.b_imp.isEnabled())


@unittest.skipUnless(os.environ.get("SPED_TABLES_ETRADE_REAL"),
                     "E-Trade de verdade só com SPED_TABLES_ETRADE_REAL=1")
class TestInventarioReal(unittest.TestCase):
    """Contra o E-Trade deste computador, só leitura."""

    @classmethod
    def setUpClass(cls):
        cls.cfg = sistemas_erp.Configuracao()
        dados = conexao_etrade.dados_etrade()
        achado = conexao_etrade.procurar(dados, "")[0]
        cls.con = conexao_etrade.ligar(cls.cfg, dados, achado,
                                       achado.filiais[0], "")

    def test_antes_do_primeiro_movimento_tudo_e_zero(self):
        ad = bancos.adaptador(self.cfg.sistema_da(self.con), self.con)
        _colunas, linhas = ad.amostra(
            {"sql": "SELECT MIN(m.Data) AS primeira FROM Movimento m "
                    "JOIN Movimento_Produto mp ON mp.Movimento__Ide = m.Ide "
                    "WHERE m.Filial__Codigo = %d "
                    "AND mp.Efetivado_Estoque = 1" % int(self.con.empresa)})
        primeira = linhas[0][0]
        self.assertIsNotNone(primeira, "a filial não tem movimento")
        vespera = primeira - datetime.timedelta(days=1)
        p = caso.inventario(self.cfg, self.con, vespera.strftime("%d%m%Y"))
        self.assertEqual((p.linhas, p.negativos), ([], 0))
        self.assertGreater(p.zerados, 0)

    def test_a_posicao_de_hoje_e_o_estoque_atual(self):
        hoje = datetime.date.today()
        p = caso.inventario(self.cfg, self.con, hoje.strftime("%d%m%Y"))
        self.assertFalse(p.custo_de_hoje)
        self.assertTrue(all(ln.get("unid") for ln in p.linhas))


if __name__ == "__main__":
    unittest.main()
