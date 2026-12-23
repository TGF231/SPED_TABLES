# -*- coding: utf-8 -*-
"""Abrir o SPED do outro imposto e continuar nele com a ferramenta pedida."""

import os
import shutil
import unittest
from unittest import mock

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QLabel, QPushButton

from sped_tables.dominio import comparacao_impostos as ci
from sped_tables.dominio.sped_model import EntradaInvalida
from sped_tables.interface.aviso_embutido import Caixa, Pergunta
from sped_tables.interface.controladores import comparacao_impostos as ctl
from sped_tables.interface.controladores import outro_sped
from tests import fabrica
from tests.fabrica import CNPJ_TESTE
from tests.test_comparacao_impostos import _contrib_par
from tests.test_comparacao_impostos_tela import BaseTela
from tests.test_interface import _esperar

FILIAL = "11222333000262"
ALTERAR = "act_alterar_pis_cofins"
DIALOGO = "DialogoAlterarPisCofins"


class Base(BaseTela):

    def setUp(self):
        super().setUp()
        #: rótulo do botão que a pessoa clica em cada pergunta, na ordem;
        #: sem resposta, a caixa fecha sem botão (cancelada)
        self.respostas = []
        #: `(texto, rótulos dos botões)` de cada pergunta feita
        self.perguntas = []

        def responder(caixa):
            rotulos = [b.text() for b in caixa.buttons()]
            self.perguntas.append((caixa.text(), rotulos))
            caixa._clicado = caixa.buttons()[rotulos.index(
                self.respostas.pop(0))] if self.respostas else None
            return 0

        # no lugar da resposta fixa da base (é o `tearDown` dela que
        # desfaz): dois remendos empilhados sairiam na ordem errada
        self._exec.stop()
        self._exec = mock.patch.object(Caixa, "exec", responder)
        self._exec.start()
        p = mock.patch.object(outro_sped, "informar",
                              lambda *a, **k: self.avisos.append(a))
        p.start()
        self.addCleanup(p.stop)

    def par(self):
        """ICMS aberto, com o Contribuições do mesmo mês no acervo."""
        contrib = self.gravar(_contrib_par(), "contrib")
        self.abrir(contrib)
        icms = self.gravar(fabrica.icms_basico(), "icms")
        self.abrir(icms)
        return icms, contrib

    def abertas(self):
        return getattr(self.j, "_janelas", {})

    def chamar(self, atributo=ALTERAR):
        self.j.abrir_no_outro_sped(atributo)
        _esperar(500)

    def corrigir_cfop(self, caminho):
        """O CFOP do primeiro C170 do aberto passa a 1403, sem salvar."""
        doc = self.j.doc
        c170 = next(r for r in doc.registros if r.reg == "C170")
        c170.set_valor(doc._ix("C170", "CFOP"), "1403")
        self.j._marcar_alterado()

    def observar_recalculo(self):
        """O CFOP que o bloco M viu a cada vez que a ação foi disparada."""
        cfops = []

        def rodou(*_a):
            d = self.j.doc
            item = next(r for r in d.registros if r.reg == "C170")
            cfops.append(item.campos[d._ix("C170", "CFOP")])
        # o sinal da ação: aplicar a correção também refaz o bloco M
        self.j.act_recalc_m.triggered.connect(rodou)
        return cfops

    def escolhendo(self, caminho):
        return mock.patch.object(ctl.QFileDialog, "getOpenFileName",
                                 return_value=(caminho, ""))


class TestOutroSped(Base):

    def test_abre_o_outro_e_roda_a_ferramenta(self):
        _icms, contrib = self.par()
        self.respostas = ["Abrir e continuar"]
        self.chamar()
        self.assertEqual(self.j.doc.layout, "CONTRIB")
        self.assertEqual(self.j.caminho, contrib)      # o original
        self.assertIn(DIALOGO, self.abertas())
        texto, botoes = self.perguntas[0]
        self.assertIn("fica no <b>EFD Contribuições</b>. O arquivo de "
                      "08/2026 desta empresa foi encontrado", texto)
        self.assertEqual(botoes, ["Cancelar", "Escolher outro arquivo…",
                                  "Abrir e continuar"])

    def test_no_outro_sentido_fala_do_icms(self):
        self.abrir(self.gravar(fabrica.icms_basico(), "icms"))
        self.abrir(self.gravar(_contrib_par(), "contrib"))
        self.chamar("act_recalc_icms")
        self.assertIn("<b>EFD ICMS/IPI</b>", self.perguntas[0][0])

    def test_cancelar_nao_muda_nada(self):
        self.par()
        doc = self.j.doc
        self.respostas = ["Cancelar"]
        self.chamar()
        self.assertIs(self.j.doc, doc)
        self.assertNotIn(DIALOGO, self.abertas())

    def test_alteracao_nao_salva_cancelada_nao_roda(self):
        self.par()
        doc = self.j.doc
        self.j.sessao.alterado = True
        self.respostas = ["Abrir e continuar", "Cancelar"]
        self.chamar()
        self.assertEqual(len(self.perguntas), 2)
        self.assertIs(self.j.doc, doc)
        self.assertNotIn(DIALOGO, self.abertas())

    def test_ferramenta_do_proprio_arquivo_nao_faz_nada(self):
        self.par()
        self.chamar("act_recalc_icms")
        self.assertEqual(self.perguntas, [])

    def test_sem_arquivo_aberto_nao_faz_nada(self):
        self.chamar()
        self.assertEqual(self.perguntas, [])

    def test_original_sumiu_pede_o_arquivo(self):
        _icms, contrib = self.par()
        novo = self.gravar(_contrib_par(), "outra")
        os.remove(contrib)
        self.respostas = ["Escolher arquivo…"]
        with self.escolhendo(novo):
            self.chamar()
        texto, botoes = self.perguntas[0]
        self.assertIn("não está no programa", texto)
        self.assertEqual(botoes, ["Cancelar", "Escolher arquivo…"])
        self.assertEqual(self.j.caminho, novo)
        self.assertIn(DIALOGO, self.abertas())

    def test_arquivo_de_outro_mes_e_recusado(self):
        self.abrir(self.gravar(fabrica.icms_basico(), "icms"))
        doc = self.j.doc
        m = _contrib_par()
        m.alterar("0000", DT_INI="01092026", DT_FIN="30092026")
        self.respostas = ["Escolher arquivo…"]
        with self.escolhendo(self.gravar(m, "contrib")):
            self.chamar()
        self.assertIn("do mesmo mês", self.avisos[-1][2])
        self.assertIs(self.j.doc, doc)
        self.assertNotIn(DIALOGO, self.abertas())

    def test_original_regravado_com_outro_mes_nao_roda(self):
        _icms, contrib = self.par()
        m = _contrib_par()
        m.alterar("0000", DT_INI="01092026", DT_FIN="30092026")
        self.assertEqual(self.gravar(m, "contrib"), contrib)
        self.respostas = ["Abrir e continuar"]
        self.chamar()
        self.assertNotIn(DIALOGO, self.abertas())
        self.assertIn("não é o de 08/2026", self.avisos[-1][2])

    def test_dois_estabelecimentos_pergunta_qual(self):
        for cnpj, pasta in ((CNPJ_TESTE, "matriz"), (FILIAL, "filial")):
            m = fabrica.icms_basico()
            m.alterar("0000", CNPJ=cnpj)
            self.abrir(self.gravar(m, pasta))
        m = _contrib_par()
        m.reg("C010", CNPJ=FILIAL, IND_ESCRI="2")
        self.abrir(self.gravar(m, "contrib"))
        self.respostas = ["Abrir e continuar"]

        def a_filial(_pai, _titulo, _texto, rotulos, *_a):
            self.assertEqual(len(rotulos), 2)
            return next(r for r in rotulos if "0002-62" in r), True
        with mock.patch.object(Pergunta, "getItem", a_filial):
            self.chamar("act_recalc_icms")
        self.assertEqual(ci.estabelecimentos(self.j.doc), [FILIAL])

    def oferta_de_trazer(self):
        """ICMS corrigido e salvo; o Contribuições, nunca importado, é
        escolhido para o cálculo: `(oferta, cfops vistos pela ação)`."""
        icms = self.gravar(fabrica.icms_basico(), "icms")
        self.abrir(icms)
        self.corrigir_cfop(icms)
        self.j._gravar(icms)
        contrib = self.gravar(_contrib_par(), "contrib")
        cfops = self.observar_recalculo()
        self.respostas = ["Escolher arquivo…"]
        with self.escolhendo(contrib):
            self.chamar("act_recalc_m")
        return self.abertas()["trazer:%s" % CNPJ_TESTE], cfops

    def test_ferramenta_espera_a_oferta_de_correcoes(self):
        # o outro arquivo nunca foi importado e há correções a levar para
        # ele: o cálculo só roda depois da resposta
        dlg, cfops = self.oferta_de_trazer()
        self.assertEqual(cfops, [])
        dlg.accept()
        _esperar(100)
        self.assertEqual(cfops, ["1403"])     # e depois de aplicar

    def test_oferta_de_trazer_recusada_roda_a_ferramenta(self):
        dlg, cfops = self.oferta_de_trazer()
        dlg.reject()
        _esperar(100)
        self.assertEqual(cfops, ["1102"])

    def test_espera_as_duas_ofertas_de_trazer(self):
        for cnpj, pasta in ((FILIAL, "filial"), (CNPJ_TESTE, "matriz")):
            m = fabrica.icms_basico()
            m.alterar("0000", CNPJ=cnpj)
            icms = self.gravar(m, pasta)
            self.abrir(icms)
            self.corrigir_cfop(icms)
            self.j._gravar(icms)
        m = _contrib_par()
        do_estab = [c for c in m.linhas if c[0] in ("C100", "C170")]
        m.reg("C010", CNPJ=FILIAL, IND_ESCRI="2")
        m.linhas += [list(c) for c in do_estab]
        contrib = self.gravar(m, "contrib")
        cfops = self.observar_recalculo()
        self.respostas = ["Escolher arquivo…"]
        with self.escolhendo(contrib):
            self.chamar("act_recalc_m")
        matriz = self.abertas()["trazer:%s" % CNPJ_TESTE]
        filial = self.abertas()["trazer:%s" % FILIAL]
        matriz.accept()
        _esperar(100)
        self.assertEqual(cfops, [])
        filial.accept()
        _esperar(100)
        self.assertEqual(len(cfops), 1)

    def salvar_antes_de_abrir(self):
        """ICMS alterado, o Contribuições no acervo, resposta "Salvar": a
        oferta de levar fica na tela."""
        icms, contrib = self.par()
        self.corrigir_cfop(icms)
        cfops = self.observar_recalculo()
        self.respostas = ["Abrir e continuar", "Salvar"]
        self.chamar("act_recalc_m")
        self.assertEqual(self.j.doc.layout, "ICMS")     # ainda não abriu
        self.assertEqual(cfops, [])
        return self.abertas()["levar:CONTRIB:%s" % CNPJ_TESTE], cfops

    def test_salvar_e_levar_a_ferramenta_ve_a_correcao(self):
        dlg, cfops = self.salvar_antes_de_abrir()
        dlg.accept()
        _esperar(500)
        self.assertEqual(self.j.doc.layout, "CONTRIB")
        self.assertEqual(cfops, ["1403"])

    def test_salvar_e_recusar_o_levar_abre_e_roda(self):
        dlg, cfops = self.salvar_antes_de_abrir()
        dlg.reject()
        _esperar(500)
        self.assertEqual(self.j.doc.layout, "CONTRIB")
        self.assertEqual(cfops, ["1102"])

    def test_fechar_o_arquivo_com_a_oferta_na_tela_nao_abre_nada(self):
        _dlg, cfops = self.salvar_antes_de_abrir()
        self.assertTrue(self.j.fechar_arquivo())
        _esperar(500)
        self.assertIsNone(self.j.doc)
        self.assertEqual(cfops, [])

    def test_descartar_pergunta_uma_vez_so(self):
        icms, contrib = self.par()
        self.corrigir_cfop(icms)
        self.respostas = ["Abrir e continuar", "Descartar"]
        self.chamar()
        self.assertEqual(len(self.perguntas), 2)
        self.assertEqual(self.j.caminho, contrib)
        self.assertIn(DIALOGO, self.abertas())

    def test_descartar_sem_conseguir_abrir_continua_alterado(self):
        icms, _contrib = self.par()
        self.corrigir_cfop(icms)
        self.respostas = ["Abrir e continuar", "Descartar"]
        with mock.patch.object(self.j.sessao, "abrir",
                               side_effect=OSError("sem acesso")):
            self.chamar()
        self.assertTrue(self.j.alterado)

    def conferir_parou(self, pendentes):
        """A abertura parou: o ICMS segue aberto e alterado, sem ferramenta."""
        self.assertEqual(self.j.doc.layout, "ICMS")
        self.assertTrue(self.j.alterado)
        self.assertIsNone(self.j._ferramenta_pendente)
        self.assertNotIn(DIALOGO, self.abertas())
        self.assertEqual(pendentes, [])

    def test_edicao_depois_de_descartar_volta_a_ser_perguntada(self):
        # oferta de levar antiga na tela: nada do que for editado enquanto
        # ela espera resposta pode sair pelo "Descartar" dado antes
        icms, _contrib = self.par()
        self.corrigir_cfop(icms)
        self.j._gravar(icms)
        dlg = self.abertas()["levar:CONTRIB:%s" % CNPJ_TESTE]
        cfops = self.observar_recalculo()
        self.corrigir_cfop(icms)
        self.respostas = ["Abrir e continuar", "Descartar"]
        self.chamar("act_recalc_m")
        self.corrigir_cfop(icms)
        self.respostas = ["Cancelar"]
        dlg.reject()
        _esperar(500)
        self.conferir_parou(cfops)
        self.assertEqual(self.respostas, [])          # foi perguntada

    def test_edicao_depois_de_salvar_volta_a_ser_perguntada(self):
        dlg, cfops = self.salvar_antes_de_abrir()
        self.corrigir_cfop(self.j.caminho)
        self.respostas = ["Cancelar"]
        dlg.accept()
        _esperar(500)
        self.conferir_parou(cfops)
        self.assertEqual(self.respostas, [])

    def conferir_nao_abriu(self, aviso, cfops):
        self.assertEqual(cfops, [])
        self.assertIsNone(self.j._ferramenta_pendente)
        self.assertNotIn(DIALOGO, self.abertas())
        self.assertIn(aviso, self.avisos[-1][2])

    def test_levar_que_falha_nao_abre_nem_roda(self):
        dlg, cfops = self.salvar_antes_de_abrir()
        with mock.patch.object(ctl.app, "levar",
                               side_effect=OSError("só leitura")):
            dlg.accept()
            _esperar(500)
        self.assertEqual(self.j.doc.layout, "ICMS")
        self.conferir_nao_abriu("Nada foi gravado", cfops)

    def test_oferta_antiga_que_falha_nao_pergunta_nem_abre(self):
        icms, _contrib = self.par()
        self.corrigir_cfop(icms)
        self.j._gravar(icms)
        dlg = self.abertas()["levar:CONTRIB:%s" % CNPJ_TESTE]
        cfops = self.observar_recalculo()
        self.respostas = ["Abrir e continuar"]
        antes = len(self.perguntas)        # o "Salvo" do `_gravar`
        self.chamar("act_recalc_m")
        with mock.patch.object(ctl.app, "levar",
                               side_effect=OSError("só leitura")):
            dlg.accept()
            _esperar(500)
        self.assertEqual(self.j.doc.layout, "ICMS")
        self.assertEqual(len(self.perguntas), antes + 1)
        self.conferir_nao_abriu("Nada foi gravado", cfops)

    def test_trazer_que_falha_nao_roda_a_ferramenta(self):
        dlg, cfops = self.oferta_de_trazer()
        with mock.patch.object(ctl.ci, "aplicar",
                               side_effect=EntradaInvalida("campo ruim")):
            dlg.accept()
            _esperar(500)
        self.conferir_nao_abriu("Nada foi alterado", cfops)

    def test_resumo_do_levar_fica_a_vista_depois_de_abrir(self):
        dlg, _cfops = self.salvar_antes_de_abrir()
        dlg.accept()
        _esperar(500)
        self.assertEqual(self.j.doc.layout, "CONTRIB")
        vistos = [r.text() for r in self.j.findChildren(QLabel)
                  if r.isVisibleTo(self.j)]
        self.assertTrue(any("gravada(s) no SPED PIS/COFINS" in t
                            for t in vistos), vistos)

    def test_botoes_de_verdade_da_pergunta(self):
        _icms, contrib = self.par()
        self._exec.stop()                   # a `Caixa.exec` de verdade

        def clicando(rotulo):
            def clicar():
                botao = [b for b in self.j.findChildren(QPushButton)
                         if b.text() == rotulo and b.isVisibleTo(self.j)]
                botao[0].click()
            QTimer.singleShot(100, clicar)
            self.chamar()

        try:
            doc = self.j.doc
            clicando("Cancelar")
            self.assertIs(self.j.doc, doc)
            with self.escolhendo("") as seletor:
                clicando("Escolher outro arquivo…")
            seletor.assert_called_once()
            self.assertIs(self.j.doc, doc)
            clicando("Abrir e continuar")
            self.assertEqual(self.j.caminho, contrib)
            self.assertIn(DIALOGO, self.abertas())
        finally:
            self._exec.start()              # o `tearDown` a desfaz

    def test_original_regravado_com_outro_leiaute_avisa(self):
        icms, contrib = self.par()
        shutil.copyfile(icms, contrib)
        self.respostas = ["Abrir e continuar"]
        self.chamar()
        self.assertNotIn(DIALOGO, self.abertas())
        self.assertIn("não é o de 08/2026", self.avisos[-1][2])


class TestRestaurar(Base):

    def faixa(self):
        _esperar(1200)
        return self.j.tela_ferramentas.faixa.lbl_totais.text()

    def test_restaurar_confere_a_versao_restaurada(self):
        icms = self.gravar(fabrica.icms_basico(), "icms")
        self.abrir(icms)
        antes = self.faixa()
        doc = self.j.doc
        c170 = next(r for r in doc.registros if r.reg == "C170")
        c170.set_valor(doc._ix("C170", "COD_ITEM"), "NAOEXISTE")
        self.j._marcar_alterado()
        self.j._gravar(icms)
        self.assertNotEqual(self.faixa(), antes)
        self.assertTrue(self.j._restaurar_versao(1))
        self.assertEqual(self.faixa(), antes)


class TestRestaurarCompanion(TestRestaurar):
    MODO = "companion"


class TestQuick(Base):
    MODO = "quick"

    def test_sem_acervo_pede_o_arquivo(self):
        self.abrir(self.gravar(fabrica.icms_basico(), "icms"))
        contrib = self.gravar(_contrib_par(), "contrib")
        self.respostas = ["Escolher arquivo…"]
        with self.escolhendo(contrib):
            self.chamar()
        self.assertEqual(self.perguntas[0][1],
                         ["Cancelar", "Escolher arquivo…"])
        self.assertEqual(self.j.caminho, contrib)
        self.assertIn(DIALOGO, self.abertas())


if __name__ == "__main__":
    unittest.main()
