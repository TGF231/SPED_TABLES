# -*- coding: utf-8 -*-
"""A tela de *Comparar (SPED ICMS ↔ SPED PIS/COFINS)* e os dois ganchos:
depois de salvar e depois de importar."""

import os
import unittest
from unittest import mock


from sped_tables.dominio import comparacao_impostos as ci
from sped_tables.dominio.sped_model import SpedDocument
from sped_tables.interface.controladores import comparacao_impostos as ctl
from sped_tables.interface.dialogos import comparacao_impostos as tela
from tests import fabrica
from tests.fabrica import CNPJ_TESTE, PastaTemporaria
from tests.test_comparacao_impostos import _cfop, _contrib_par
from tests.test_interface import _app, _esperar
from sped_tables.interface.aviso_embutido import Caixa

ICMS_1403 = [{"COD_ITEM": "P1", "CFOP": "1403"}, {"COD_ITEM": "P2"},
             {"COD_ITEM": "P3"}]


class BaseTela(unittest.TestCase):
    MODO = "full"

    def setUp(self):
        _app()
        self._tmp = PastaTemporaria()
        self.p = self._tmp.__enter__()
        self._env = mock.patch.dict(os.environ, {
            "SPED_TABLES_DADOS": os.path.join(self.p, "dados"),
            "SPED_TABLES_MODO": self.MODO})
        self._env.start()
        self.avisos = []
        self._inf = mock.patch.object(
            ctl, "informar", lambda *a, **k: self.avisos.append(a))
        self._inf.start()
        self._exec = mock.patch.object(Caixa, "exec", return_value=0)
        self._exec.start()
        from sped_tables.interface.janela import JanelaPrincipal
        self.j = JanelaPrincipal()

    def tearDown(self):
        self.j.sessao.alterado = False
        self.j.close()
        self._exec.stop()
        self._inf.stop()
        self._env.stop()
        self._tmp.__exit__(None, None, None)

    def gravar(self, m, nome):
        pasta = os.path.join(self.p, nome)
        os.makedirs(pasta, exist_ok=True)
        return m.gravar(pasta)

    def abrir(self, caminho):
        self.assertTrue(self.j.abrir_caminho(caminho))
        _esperar(400)


class TestTela(BaseTela):

    def test_acao_compara_e_leva_ao_outro(self):
        contrib = self.gravar(_contrib_par(), "contrib")
        self.abrir(contrib)
        self.abrir(self.gravar(fabrica.icms_basico(ICMS_1403), "icms"))
        self.j.act_comparar_impostos.trigger()
        dlg = self.j._janelas["DialogoComparacaoImpostos"]
        (d, cb), = dlg._combos
        self.assertEqual((d.campo, d.icms, d.contrib),
                         ("CFOP", "1403", "1102"))
        cb.setCurrentText(tela.PARA_CONTRIB)
        dlg.accept()
        self.assertEqual(_cfop(SpedDocument.carregar(contrib)), "1403")
        self.assertIn("1 correção(ões) gravada(s)", self.avisos[-1][2])

    def test_corrigir_o_aberto(self):
        self.abrir(self.gravar(_contrib_par(), "contrib"))
        self.abrir(self.gravar(fabrica.icms_basico(ICMS_1403), "icms"))
        self.j.act_comparar_impostos.trigger()
        dlg = self.j._janelas["DialogoComparacaoImpostos"]
        dlg._combos[0][1].setCurrentText(tela.PARA_ICMS)
        dlg.accept()
        self.assertEqual(_cfop(self.j.doc), "1102")
        self.assertTrue(self.j.alterado)

    def test_sem_o_outro_avisa(self):
        self.abrir(self.gravar(fabrica.icms_basico(), "icms"))
        self.j.act_comparar_impostos.trigger()
        self.assertIn("não está no programa", self.avisos[-1][2])

    def test_salvar_oferece_levar(self):
        contrib = self.gravar(_contrib_par(), "contrib")
        self.abrir(contrib)
        icms = self.gravar(fabrica.icms_basico(), "icms")
        self.abrir(icms)
        doc = self.j.doc
        c170 = next(r for r in doc.registros if r.reg == "C170")
        c170.set_valor(doc._ix("C170", "CFOP"), "1403")
        self.j._marcar_alterado()
        self.j._gravar(icms)
        dlg = self.j._janelas["levar:CONTRIB:%s" % CNPJ_TESTE]
        self.assertTrue(dlg.b_ok.isEnabled())
        dlg.accept()
        self.assertEqual(_cfop(SpedDocument.carregar(contrib)), "1403")

    def test_salvar_por_cima_do_que_mudou_pergunta(self):
        icms = self.gravar(fabrica.icms_basico(), "icms")
        self.abrir(icms)
        with open(icms, "ab") as fh:
            fh.write(b"\r\n")
        antes = os.path.getsize(icms)
        self.j._marcar_alterado()
        self.j._gravar(icms)            # exec devolve 0: "Cancelar"
        self.assertEqual(os.path.getsize(icms), antes)

    def test_importar_oferece_o_que_o_outro_corrigiu(self):
        icms = self.gravar(fabrica.icms_basico(), "icms")
        self.abrir(icms)
        doc = self.j.doc
        c170 = next(r for r in doc.registros if r.reg == "C170")
        c170.set_valor(doc._ix("C170", "CFOP"), "1403")
        self.j._marcar_alterado()
        self.j._gravar(icms)
        self.abrir(self.gravar(_contrib_par(), "contrib"))
        dlg = self.j._janelas["trazer:%s" % CNPJ_TESTE]
        dlg.accept()
        self.assertEqual(_cfop(self.j.doc), "1403")
        self.assertTrue(self.j.alterado)


    def test_escolher_arquivo_de_outro_mes_recusa(self):
        self.abrir(self.gravar(fabrica.icms_basico(), "icms"))
        m = _contrib_par()
        m.alterar("0000", DT_INI="01092026", DT_FIN="30092026")
        outro = self.gravar(m, "contrib")
        with mock.patch.object(ctl.QFileDialog, "getOpenFileName",
                               return_value=(outro, "")):
            self.j._comparar_com_arquivo()
        self.assertIn("mesmo mês", self.avisos[-1][2])
        self.assertNotIn("DialogoComparacaoImpostos",
                         getattr(self.j, "_janelas", {}))

    def test_resumo_diz_o_motivo_do_conflito(self):
        res = ci.Aplicacao(conflitos=[(ci.Mudanca(
            "itens", ("X", "1"), "CFOP", "1102", "1403"),
            "neste arquivo está 2102")])
        self.assertIn("neste arquivo está 2102", ctl._resumo(res, "outro"))

    def _salvar_com_cfop(self):
        self.gravar(_contrib_par(), "contrib")
        self.abrir(os.path.join(self.p, "contrib", os.listdir(
            os.path.join(self.p, "contrib"))[0]))
        icms = self.gravar(fabrica.icms_basico(), "icms")
        self.abrir(icms)
        doc = self.j.doc
        c170 = next(r for r in doc.registros if r.reg == "C170")
        c170.set_valor(doc._ix("C170", "CFOP"), "1403")
        self.j._marcar_alterado()
        return icms

    def test_ganchos_desligados_quando_a_acao_nao_esta_na_versao(self):
        icms = self._salvar_com_cfop()
        del self.j.act_comparar_impostos      # numa release, pronta=False
        self.j._gravar(icms)
        self.assertNotIn("levar:CONTRIB:%s" % CNPJ_TESTE,
                         getattr(self.j, "_janelas", {}))

    def test_falha_no_gancho_nao_derruba_o_salvar(self):
        icms = self._salvar_com_cfop()
        with mock.patch.object(ctl.app, "outros",
                               side_effect=RuntimeError("índice ruim")):
            self.j._gravar(icms)
        self.assertFalse(self.j.alterado)
        self.assertIn("índice ruim", self.avisos[-1][2])


class TestCompanion(BaseTela):
    MODO = "companion"

    def test_companion_abre_contrib_da_matriz(self):
        from sped_tables.dominio import empresas as emp_mod
        from sped_tables.infra import cadastro
        filial = "11222333000262"
        cadastro.definir_empresa_unica(emp_mod.Empresa(cnpj=filial,
                                                       nome="FILIAL"))
        m = _contrib_par()
        m.reg("C010", CNPJ=filial, IND_ESCRI="2")
        self.assertTrue(self.j.abrir_caminho(self.gravar(m, "contrib")))
        self.assertEqual(self.j.doc.layout, "CONTRIB")
        self.assertFalse(self.j.abrir_caminho(
            self.gravar(fabrica.icms_basico(), "icms")))

    def test_companion_da_filial_ve_o_contrib_da_matriz_no_inicio(self):
        from sped_tables.dominio import empresas as emp_mod
        from sped_tables.infra import cadastro
        filial = "11222333000262"
        cadastro.definir_empresa_unica(emp_mod.Empresa(cnpj=filial,
                                                       nome="FILIAL"))
        m = _contrib_par()
        m.reg("C010", CNPJ=filial, IND_ESCRI="2")
        self.assertTrue(self.j.abrir_caminho(self.gravar(m, "contrib")))
        self.j.sessao.alterado = False
        self.j.fechar_arquivo()
        tela = self.j.tela_inicial
        tela.recarregar()
        self.assertTrue(tela.b_ultimo.isEnabled())
        textos = [tela.grade_meses.itemAt(i).widget().text()
                  for i in range(tela.grade_meses.count())]
        self.assertTrue(any("Contribuições" in t for t in textos), textos)


if __name__ == "__main__":
    unittest.main()
