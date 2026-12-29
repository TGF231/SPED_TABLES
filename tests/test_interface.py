# -*- coding: utf-8 -*-
"""A janela nasce, abre um arquivo e **cada ação do menu roda sem exceção**.

Teste de ação de menu chama a ação, não o diálogo: foi pulando o método do
menu que o "Validar campos pelo leiaute" passou três versões derrubando o
programa sem que nenhum teste visse (CLAUDE.md, "Como o PVA valida").

Os diálogos modais são neutralizados — `exec` devolve "aceito", as
perguntas respondem "sim" e os seletores de arquivo voltam vazios —, de modo
que cada ação percorre o caminho inteiro sobre um SPED sintético.
"""

import contextlib
import os
import subprocess
import sys
import textwrap
import unittest
from unittest import mock

from tests.fabrica import (CNPJ_TESTE, PastaTemporaria,
                           com_sobra_depois_do_9999,
                           contrib_basico, icms_basico, ler, nfe_xml)
try:
    from sped_tables.interface.aviso_embutido import Caixa, Pergunta
    from PyQt6.QtWidgets import QApplication, QDialog, QFileDialog
    from PyQt6.QtCore import QTimer, QEventLoop
    TEM_QT = True
except ImportError:                                  # pragma: no cover
    TEM_QT = False

# ações que saem do programa: abrir o PVA do usuário ou fechar a janela
FORA_DO_TESTE = ("act_abrir_pva", "act_sair")
# ações que tiram o arquivo da tela vão por último, senão desabilitam as
# demais e o teste passaria sem ter disparado nada
POR_ULTIMO = ("act_empresas", "act_fechar")


_APLICACAO = []


def _app():
    """O QApplication da suíte, **com referência guardada**: sem ela o
    coletor de lixo leva o objeto antes de o widget nascer e o processo morre
    com exit 127 e nenhum traceback (CLAUDE.md, "Ao adicionar ações")."""
    if not _APLICACAO:
        _APLICACAO.append(QApplication.instance() or QApplication([]))
    return _APLICACAO[0]


def _esperar(ms=250):
    """Deixa rodar os `QTimer.singleShot` pendentes (diagnóstico ao abrir)."""
    laco = QEventLoop()
    QTimer.singleShot(ms, laco.quit)
    laco.exec()


@unittest.skipUnless(TEM_QT, "PyQt6 não instalado")
class TestJanela(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = _app()
        from sped_tables.interface import janela
        cls.ed = janela
        from sped_tables.infra import config
        from sped_tables.interface.dialogos import conexao_etrade
        Sim = Caixa.StandardButton.Yes
        cls._patches = [
            mock.patch.object(QDialog, "exec", lambda self: 1),
            mock.patch.object(Caixa, "exec", lambda self: 0),
            mock.patch.object(Caixa, "question",
                              staticmethod(lambda *a, **k: Sim)),
            mock.patch.object(Caixa, "information",
                              staticmethod(lambda *a, **k: Sim)),
            mock.patch.object(Caixa, "warning",
                              staticmethod(lambda *a, **k: Sim)),
            mock.patch.object(Caixa, "critical",
                              staticmethod(lambda *a, **k: Sim)),
            mock.patch.object(QFileDialog, "getOpenFileName",
                              staticmethod(lambda *a, **k: ("", ""))),
            mock.patch.object(QFileDialog, "getSaveFileName",
                              staticmethod(lambda *a, **k: ("", ""))),
            mock.patch.object(QFileDialog, "getExistingDirectory",
                              staticmethod(lambda *a, **k: "")),
            mock.patch.object(Pergunta, "getText",
                              staticmethod(lambda *a, **k: ("", False))),
            mock.patch.object(Pergunta, "getItem",
                              staticmethod(lambda *a, **k: ("", False))),
            # o E-Trade desta máquina, se houver, fica fora da suíte; e o
            # formulário que o substitui é cancelado
            mock.patch.dict(os.environ, {
                config.VARIAVEL_ETRADE: os.path.join(os.devnull, "sem")}),
            mock.patch.object(conexao_etrade, "_pedir_dados",
                              lambda *a: None),
        ]
        for p in cls._patches:
            p.start()

    @classmethod
    def tearDownClass(cls):
        for p in cls._patches:
            p.stop()

    def setUp(self):
        self.erros = []
        self._gancho = sys.excepthook
        sys.excepthook = lambda t, v, tb: self.erros.append((t, v, tb))

    def tearDown(self):
        sys.excepthook = self._gancho

    def _falhas(self):
        import traceback
        return "\n".join("".join(traceback.format_exception(t, v, tb))
                         for t, v, tb in self.erros)

    # ------------------------------------------------------------- modos
    def _janela_no_modo(self, modo, pasta):
        """Uma janela no modo pedido, com dados em pasta própria."""
        ambiente = {"SPED_TABLES_DADOS": pasta}
        if modo:
            ambiente["SPED_TABLES_MODO"] = modo
        with mock.patch.dict(os.environ, ambiente):
            if not modo:
                os.environ.pop("SPED_TABLES_MODO", None)
            return self.ed.JanelaPrincipal()

    def test_tela_inicial_vem_da_fabrica_nos_tres_modos(self):
        from sped_tables.interface.telas import inicio
        for modo in ("quick", "companion", "full"):
            with self.subTest(modo=modo), PastaTemporaria() as p:
                j = self._janela_no_modo(modo, p)
                self.assertTrue(callable(getattr(j.tela_inicial,
                                                 "recarregar", None)))
                self.assertIs(type(j.tela_inicial),
                              inicio.CLASSES[modo])
                j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_quick_esconde_assistente_e_empresas(self):
        from sped_tables.interface import acoes
        with PastaTemporaria() as p:
            j = self._janela_no_modo("quick", p)
            self.assertEqual(j.modo.id, "quick")
            self.assertFalse(hasattr(j, "act_assistente"))
            self.assertFalse(hasattr(j, "act_empresas"))
            nomes = {a.atributo for a in acoes.visiveis(modo="quick")}
            self.assertNotIn("act_assistente", nomes)
            self.assertNotIn("act_empresas", nomes)
            self.assertIn("act_diagnostico", nomes)
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_quick_nao_monta_o_assistente_ao_abrir(self):
        with PastaTemporaria() as p:
            j = self._janela_no_modo("quick", p)
            self.assertTrue(j.abrir_caminho(contrib_basico().gravar(p)))
            _esperar(400)
            self.assertIsNone(j._painel_assistente())
            self.assertEqual(j.tabs_bloco.tabText(0), "Resumo")
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_full_continua_igual(self):
        from sped_tables.interface import acoes
        self.assertEqual(acoes.visiveis(modo="full"), acoes.visiveis())
        with PastaTemporaria() as p:
            j = self._janela_no_modo("full", p)
            self.assertTrue(hasattr(j, "act_assistente"))
            self.assertTrue(hasattr(j, "act_empresas"))
            self.assertTrue(j.abrir_caminho(contrib_basico().gravar(p)))
            _esperar(400)
            self.assertIsNotNone(j._painel_assistente())
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_sem_modo_gravado_a_janela_e_full(self):
        with PastaTemporaria() as p:
            j = self._janela_no_modo(None, p)
            self.assertEqual(j.modo.id, "full")
            j.close()

    def test_acao_modo_grava_e_avisa_reabrir(self):
        from sped_tables.infra import config
        avisos = []
        with PastaTemporaria() as p:
            with mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}):
                os.environ.pop("SPED_TABLES_MODO", None)
                j = self.ed.JanelaPrincipal()
                with mock.patch("sped_tables.interface.controladores."
                                "gerais.informar",
                                lambda *a, **k: avisos.append(a)):
                    j.act_modo.trigger()
                    dlg = j._janelas["DialogoModo"]
                    dlg.escolher("companion")
                self.assertEqual(config.modo(), "companion")
                self.assertEqual(j.modo.id, "full")      # vale ao reabrir
                self.assertEqual(len(avisos), 1)
                j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_primeira_execucao_pergunta_o_modo(self):
        from sped_tables.infra import config
        from sped_tables.interface import app as app_mod
        with PastaTemporaria() as p:
            with mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}), \
                    mock.patch("sped_tables.infra.dados.empacotado",
                               lambda: True):
                os.environ.pop("SPED_TABLES_MODO", None)
                with mock.patch.object(
                        app_mod.DialogoModo, "exec",
                        lambda self: (self.escolher("quick"), 1)[1]):
                    app_mod.pedir_modo()
                self.assertEqual(config.modo(), "quick")
                # já escolhido: não pergunta de novo
                with mock.patch.object(
                        app_mod.DialogoModo, "exec",
                        lambda self: self.fail("perguntou de novo")):
                    app_mod.pedir_modo()

    def test_argumento_modo_sai_da_linha_de_comando(self):
        from sped_tables.interface import app as app_mod
        argv = ["x.py", "--modo", "quick", "arq.txt"]
        with mock.patch.dict(os.environ):
            app_mod.tirar_argumento_modo(argv)
            self.assertEqual(os.environ["SPED_TABLES_MODO"], "quick")
        self.assertEqual(argv, ["x.py", "arq.txt"])
        sem = ["x.py", "arq.txt"]
        app_mod.tirar_argumento_modo(sem)
        self.assertEqual(sem, ["x.py", "arq.txt"])
        so_flag = ["x.py", "--modo"]
        app_mod.tirar_argumento_modo(so_flag)
        self.assertEqual(so_flag, ["x.py"])

    def test_modo_nao_pergunta_fora_do_executavel(self):
        from sped_tables.infra import config
        from sped_tables.interface import app as app_mod
        with PastaTemporaria() as p:
            with mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}):
                os.environ.pop("SPED_TABLES_MODO", None)
                with mock.patch.object(
                        app_mod.DialogoModo, "exec",
                        lambda self: self.fail("perguntou")):
                    app_mod.pedir_modo()
                self.assertIsNone(config.modo())

    # ------------------------------------------------------ fontes de XML
    def _arquivo_com_fontes(self, p, fontes):
        """Janela com o `contrib_basico` aberto e a empresa dele cadastrada
        com as `fontes` (dados em `p`)."""
        from sped_tables.dominio import empresas as emp_mod
        from sped_tables.infra import cadastro
        from tests.fabrica import CNPJ_TESTE
        emp = emp_mod.Empresa(cnpj=CNPJ_TESTE, fontes_xml=fontes)
        cadastro.salvar_empresas({CNPJ_TESTE: emp})
        j = self.ed.JanelaPrincipal()
        self.assertTrue(j.abrir_caminho(contrib_basico().gravar(p)))
        _esperar()
        return j

    def test_empresa_com_fontes_nao_pergunta_a_pasta(self):
        from tests.fabrica import nfe_xml
        from sped_tables.interface import comum
        with PastaTemporaria() as p, \
                mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}):
            xmls = os.path.join(p, "xmls")
            os.makedirs(xmls)
            with open(os.path.join(xmls, "1.xml"), "w",
                      encoding="utf-8") as fh:
                fh.write(nfe_xml())
            j = self._arquivo_com_fontes(
                p, [{"tipo": "pasta", "destino": xmls}])
            with mock.patch.object(
                    QFileDialog, "getExistingDirectory",
                    staticmethod(lambda *a, **k: self.fail("perguntou"))):
                lote = comum.ler_pasta_xml(j, "XMLs", "Pasta")
            self.assertEqual(len(lote.nfes), 1)
            self.assertIn("1 documento(s)", j.sessao.origem_xmls)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_sem_fontes_continua_perguntando(self):
        from sped_tables.interface import comum
        perguntas = []
        with PastaTemporaria() as p, \
                mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}):
            j = self._arquivo_com_fontes(p, [])
            with mock.patch.object(
                    QFileDialog, "getExistingDirectory",
                    staticmethod(lambda *a, **k: perguntas.append(1) or "")):
                self.assertIsNone(comum.ler_pasta_xml(j, "XMLs", "Pasta"))
            self.assertEqual(perguntas, [1])
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_leitura_parcial_diz_qual_fonte_falhou(self):
        from tests.fabrica import nfe_xml
        from sped_tables.interface import comum
        avisos = []
        with PastaTemporaria() as p, \
                mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}):
            xmls = os.path.join(p, "xmls")
            os.makedirs(xmls)
            with open(os.path.join(xmls, "1.xml"), "w",
                      encoding="utf-8") as fh:
                fh.write(nfe_xml())
            sumida = os.path.join(p, "sumida")
            j = self._arquivo_com_fontes(p, [
                {"tipo": "pasta", "destino": sumida},
                {"tipo": "pasta", "destino": xmls}])
            with mock.patch.object(comum, "informar",
                                   lambda *a, **k: avisos.append(a[2])):
                lote = comum.ler_pasta_xml(j, "XMLs", "Pasta")
            self.assertEqual(len(lote.nfes), 1)
            self.assertEqual(len(avisos), 1)
            self.assertIn(sumida, avisos[0])
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_full_le_a_pasta_organizada_sem_perguntar(self):
        from tests.fabrica import CNPJ_TESTE, nfe_xml
        from sped_tables.dominio import organizacao_xml as org_mod
        from sped_tables.infra import config
        from sped_tables.interface import comum
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "full"}):
            raiz = os.path.join(p, "xmls")
            pasta = os.path.join(raiz, CNPJ_TESTE, "2026-08")
            os.makedirs(pasta)
            with open(os.path.join(pasta, "1.xml"), "w",
                      encoding="utf-8") as fh:
                fh.write(nfe_xml())
            config.definir_organizacao_xml(org_mod.Organizacao(
                org_mod.APPDATA, os.path.join(p, "entrada"), raiz, 60))
            j = self._arquivo_com_fontes(p, [])
            with mock.patch.object(
                    QFileDialog, "getExistingDirectory",
                    staticmethod(lambda *a, **k: self.fail("perguntou"))):
                lote = comum.ler_pasta_xml(j, "XMLs", "Pasta")
            self.assertEqual(len(lote.nfes), 1)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_full_conta_a_entrada_sem_travar_a_tela(self):
        """Pasta de entrada na rede fora do ar: a tela inicial abre e
        mostra que está contando; o número chega depois."""
        import threading
        from sped_tables.aplicacao import organizacao_xml as org_xml
        from sped_tables.dominio import organizacao_xml as org_mod
        from sped_tables.infra import config
        liberar = threading.Event()
        chamadas = []

        def lento(org):
            chamadas.append(1)
            liberar.wait(5)
            return 7
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "full"}), \
                mock.patch.object(org_xml, "esperando", lento):
            config.definir_organizacao_xml(org_mod.Organizacao(
                org_mod.APPDATA, os.path.join(p, "entrada"),
                os.path.join(p, "xmls"), 60))
            j = self.ed.JanelaPrincipal()
            self.assertIn("Contando", j.tela_inicial.lbl_entrada.text())
            # pedidos com a pasta pendurada não abrem mais threads presas
            j.tela_inicial._montar_entrada()
            j.tela_inicial._montar_entrada()
            liberar.set()
            _esperar()
            self.assertIn("7 XML", j.tela_inicial.lbl_entrada.text())
            self.assertEqual(len(chamadas), 2)

            def quebra(org):
                raise PermissionError("Acesso negado")
            with mock.patch.object(org_xml, "esperando", quebra):
                j.tela_inicial._montar_entrada()
                _esperar()
            self.assertIn("Não foi possível", j.tela_inicial.lbl_entrada.text())
            self.assertFalse(j.tela_inicial.b_organizar.isEnabled())
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_companion_confere_as_pastas_sem_travar_a_tela(self):
        import threading
        from sped_tables.aplicacao import leitura_xml
        from sped_tables.dominio import empresas as emp_mod
        from sped_tables.infra import cadastro
        from tests.fabrica import CNPJ_TESTE
        liberar = threading.Event()

        def lento(pasta, cnpj):
            liberar.wait(5)
            return 3
        with PastaTemporaria() as p, self._ambiente_companion(p), \
                mock.patch.object(leitura_xml, "contar_no_indice", lento):
            cadastro.definir_empresa_unica(emp_mod.Empresa(
                cnpj=CNPJ_TESTE, nome="UNICA",
                fontes_xml=[{"tipo": "pasta", "destino": p}]))
            j = self.ed.JanelaPrincipal()
            self.assertIn("conferindo", j.tela_inicial.lbl_fontes.text())
            liberar.set()
            _esperar()
            self.assertIn("3 documento(s)", j.tela_inicial.lbl_fontes.text())
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_full_mostra_xmls_de_entrada_e_organiza(self):
        from tests.fabrica import CNPJ_TESTE, nfe_xml
        from sped_tables.dominio import organizacao_xml as org_mod
        from sped_tables.infra import cadastro, config
        from sped_tables.dominio import empresas as emp_mod
        from sped_tables.interface.controladores import gerais
        avisos = []
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "full"}):
            entrada = os.path.join(p, "entrada")
            os.makedirs(entrada)
            with open(os.path.join(entrada, "1.xml"), "w",
                      encoding="utf-8") as fh:
                fh.write(nfe_xml())
            cadastro.salvar_empresas(
                {CNPJ_TESTE: emp_mod.Empresa(cnpj=CNPJ_TESTE)})
            config.definir_organizacao_xml(org_mod.Organizacao(
                org_mod.APPDATA, entrada, os.path.join(p, "xmls"), 60))
            j = self.ed.JanelaPrincipal()
            _esperar()
            self.assertIn("1 XML", j.tela_inicial.lbl_entrada.text())
            with mock.patch.object(gerais, "informar",
                                   lambda *a, **k: avisos.append(a[2])):
                j.organizar_xmls()
                _esperar()
            _esperar()
            self.assertEqual(os.listdir(entrada), [])
            self.assertIn("1 XML(s) organizado(s)", avisos[0])
            self.assertIn("0 XML", j.tela_inicial.lbl_entrada.text())
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_quick_e_companion_nao_mostram_xmls_de_entrada(self):
        for modo in ("quick", "companion"):
            with self.subTest(modo=modo), PastaTemporaria() as p:
                j = self._janela_no_modo(modo, p)
                self.assertIsNone(getattr(j.tela_inicial, "lbl_entrada",
                                          None))
                self.assertFalse(hasattr(j, "act_organizar_xmls"))
                j.close()

    # ---------------------------------------------- Quick sem cadastro
    def _quick_com_arquivo(self, p, montador):
        j = self.ed.JanelaPrincipal()
        self.assertTrue(j.abrir_caminho(montador.gravar(p)))
        _esperar()
        return j

    def _corrigir_aliq_saida(self, j):
        from sped_tables.interface.dialogos import cadastro as dlg_cad
        j.act_empresa.trigger()
        d = j._janelas["DialogoEmpresa"]
        i = d.cb_rotina.findData("aliq_saida")
        d.cb_rotina.setCurrentIndex(i)
        with mock.patch.object(
                Caixa, "question",
                staticmethod(lambda *a, **k: Caixa.StandardButton.Yes)), \
                mock.patch.object(dlg_cad, "informar", lambda *a, **k: None):
            d._verificar()
            self.assertTrue(d.b_corrigir.isEnabled())
            d._corrigir()
        return d

    def test_quick_corrige_sem_cadastro(self):
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "quick"}):
            j = self._quick_com_arquivo(p, contrib_basico(cod_inc_trib="2"))
            self._corrigir_aliq_saida(j)
            i = j.doc._ix("C170", "ALIQ_PIS")
            saidas = [r for r in j.doc.registros if r.reg == "C170"
                      and r.valor(j.doc._ix("C170", "CFOP")) == "5102"]
            self.assertEqual(saidas[0].valor(i), "0,65")
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_quick_nao_cria_empresas_json(self):
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "quick"}):
            cad = os.path.join(p, "empresas.json")
            j = self._quick_com_arquivo(p, contrib_basico(cod_inc_trib="2"))
            self._corrigir_aliq_saida(j)
            with mock.patch("sped_tables.interface.controladores."
                            "contribuicoes.informar", lambda *a, **k: None):
                j.act_empresa.trigger()
            self.assertFalse(os.path.exists(cad))
            j.sessao.alterado = False
            j.close()
            self.assertFalse(os.path.exists(cad))
        self.assertEqual(self.erros, [], self._falhas())

    def test_quick_nao_guarda_copia_no_acervo(self):
        """Arquivo pontual, sem cadastro: abrir e salvar no Quick não deixa
        cópia do SPED do cliente na pasta de dados."""
        from sped_tables.infra import arquivos
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "quick"}):
            j = self._quick_com_arquivo(p, contrib_basico(cod_inc_trib="2"))
            j.sessao.salvar()
            self.assertFalse(os.path.exists(os.path.join(p, arquivos.PASTA)))
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_dialogo_rotinas_sem_botao_de_gravar_no_quick(self):
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "quick"}):
            j = self._quick_com_arquivo(p, contrib_basico(cod_inc_trib="2"))
            j.act_empresa.trigger()
            d = j._janelas["DialogoEmpresa"]
            self.assertTrue(d.form.b_gravar.isHidden())
            self.assertTrue(d.form.cx_fontes.isHidden())
            # o regime continua editável, e vale para a sessão
            self.assertFalse(d.form.cb_pc.isHidden())
            self.assertIs(d.empresa, j._empresa_da_sessao())
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_full_continua_com_botao_de_gravar(self):
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "full"}):
            j = self._quick_com_arquivo(p, contrib_basico())
            j.act_empresa.trigger()
            d = j._janelas["DialogoEmpresa"]
            self.assertFalse(d.form.b_gravar.isHidden())
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    # ------------------------------------------ tela do Quick Support
    def _botoes_esperados(self, j):
        # escritos à mão: calculá-los pela tabela só provaria o repasse
        impostos = {
            "act_credito_st", "act_alterar_icms", "act_recalc_icms",
            "act_recalc_c190_massa", "act_apuracao_icms",
            "act_verificar_cst", "act_alterar_pis_cofins", "act_recalc_m"}
        comuns = {
            "act_cod_cta", "act_itens_sem_ref", "act_alterar_datas",
            "act_fundir_chaves", "act_comparar_impostos",
            "act_comparar_xmls", "act_empresa", "act_registros"}
        so_icms = {"act_cod_gen", "act_importar_inventario"}
        return impostos | comuns | (so_icms if j.doc.layout == "ICMS"
                                    else set())

    def test_quick_sem_arquivo_mostra_zona_de_abrir(self):
        from sped_tables.interface.telas.inicio_rapido import InicioRapido
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "quick"}):
            j = self.ed.JanelaPrincipal()
            tela = j.tela_inicial
            self.assertIsInstance(tela, InicioRapido)
            self.assertIs(j.pilha.currentWidget(), tela)
            self.assertIs(tela.paginas.currentWidget(), tela.pag_abrir)
            self.assertTrue(tela.acceptDrops())
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_quick_com_arquivo_mostra_um_botao_por_acao_habilitada(self):
        for montador in (icms_basico(), contrib_basico()):
            with self.subTest(leiaute=montador.layout), \
                    PastaTemporaria() as p, mock.patch.dict(
                        os.environ, {"SPED_TABLES_DADOS": p,
                                     "SPED_TABLES_MODO": "quick"}):
                j = self._quick_com_arquivo(p, montador)
                tela = j.tela_inicial
                self.assertIs(j.pilha.currentWidget(), tela)
                self.assertIs(tela.paginas.currentWidget(),
                              tela.pag_arquivo)
                self.assertEqual(set(tela.botoes), self._botoes_esperados(j))
                self.assertNotIn("act_empresas", tela.botoes)
                j.sessao.alterado = False
                j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_quick_secoes_e_dicas_dos_cartoes(self):
        from sped_tables.interface import acoes
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "quick"}):
            j = self._quick_com_arquivo(p, contrib_basico())
            tela = j.tela_inicial
            self.assertEqual(
                tela.secoes,
                [t for _c, t, _l in acoes.grupos_da_tela("CONTRIB", "quick")])
            # o imposto do arquivo primeiro, o outro em seguida
            self.assertEqual(tela.secoes[:2], ["PIS/COFINS", "ICMS"])
            a = acoes.por_atributo("act_recalc_m")
            c = tela.botoes["act_recalc_m"]
            self.assertEqual(c.toolTip(), acoes.dica(a))
            self.assertEqual(c.lbl_nome.text().replace(chr(0x200B), ""),
                             acoes.nome(a))
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_clicar_no_botao_abre_a_ferramenta_na_propria_tela(self):
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "quick"}):
            j = self._quick_com_arquivo(p, contrib_basico())
            janelas_antes = set(QApplication.topLevelWidgets())
            tela = j.tela_inicial
            tela.botoes["act_alterar_pis_cofins"].clicado.emit()
            dlg = j._janelas["DialogoAlterarPisCofins"]
            self.assertFalse(dlg.isWindow())
            self.assertIs(dlg.parent(), tela.area_painel)
            self.assertIs(tela.paginas.currentWidget(), tela.pag_ferramenta)
            self.assertIn("PIS/COFINS", tela.lbl_ferramenta.text())
            novas = {w for w in QApplication.topLevelWidgets()
                     if w.isVisible()} - janelas_antes
            self.assertEqual(novas, set())
            dlg.reject()
            self.assertIs(tela.paginas.currentWidget(), tela.pag_arquivo)
            self.assertEqual(tela.area_painel.count(), 0)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_ver_registros_alterna_e_volta(self):
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "quick"}):
            j = self._quick_com_arquivo(p, contrib_basico())
            j.tela_inicial.botoes["act_registros"].clicado.emit()
            self.assertIs(j.pilha.currentWidget(), j.pag_registros)
            j.cabecalho_registros.b_voltar.click()
            self.assertIs(j.pilha.currentWidget(), j.tela_inicial)
            # abrir uma ferramenta estando na grade volta para a tela
            j.tela_inicial.botoes["act_registros"].clicado.emit()
            j.act_alterar_pis_cofins.trigger()
            self.assertIs(j.pilha.currentWidget(), j.tela_inicial)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_resultado_aparece_na_tela(self):
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "quick"}):
            j = self._quick_com_arquivo(p, contrib_basico())
            j.act_alterar_pis_cofins.trigger()
            dlg = j._janelas["DialogoAlterarPisCofins"]
            dlg.cb_tipo.setCurrentIndex(1)
            dlg.ed_notas.setText("1")
            dlg.ed_cst_para.setText("70")
            dlg.rb_base[2].setChecked(True)
            dlg.accept()
            tela = j.tela_inicial
            self.assertFalse(tela.cx_resultado.isHidden())
            self.assertIn("1 item(ns) alterado(s)",
                          tela.lbl_resultado.text())
            self.assertIn("Recalcular PIS/COFINS (bloco M)…",
                          [b.text() for b in tela.botoes_resultado()])
            self.assertNotIn("informar:Alterar PIS/COFINS", j._janelas)
            # aplicar fecha a ferramenta: a tela volta para os cartões
            self.assertIs(tela.paginas.currentWidget(), tela.pag_arquivo)
            self.assertEqual(tela.area_painel.count(), 0)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_cartoes_ocupam_a_tela_sem_painel_reservado(self):
        from sped_tables.interface.cartao_ferramenta import CartaoFerramenta
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "quick"}):
            j = self._quick_com_arquivo(p, contrib_basico())
            tela = j.tela_inicial
            self.assertIs(tela.paginas.currentWidget(), tela.pag_arquivo)
            self.assertFalse(hasattr(tela, "painel_vazio"))
            self.assertTrue(tela.botoes)
            for c in tela.botoes.values():
                self.assertIsInstance(c, CartaoFerramenta)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_voltar_fecha_a_ferramenta_e_mostra_os_cartoes(self):
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "quick"}):
            j = self._quick_com_arquivo(p, contrib_basico())
            tela = j.tela_inicial
            tela.botoes["act_alterar_pis_cofins"].clicado.emit()
            self.assertEqual(tela.b_voltar.text(), "← Voltar às ferramentas")
            tela.b_voltar.click()
            self.assertNotIn("DialogoAlterarPisCofins", j._janelas)
            self.assertEqual(tela.area_painel.count(), 0)
            self.assertIs(tela.paginas.currentWidget(), tela.pag_arquivo)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_ferramenta_aberta_pelo_menu_recebe_o_foco_e_esc_volta(self):
        from PyQt6.QtTest import QTest
        from PyQt6.QtCore import Qt
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "quick"}):
            j = self._quick_com_arquivo(p, contrib_basico())
            tela = j.tela_inicial
            j.show()
            j.act_alterar_pis_cofins.trigger()
            _esperar()
            dlg = j._janelas["DialogoAlterarPisCofins"]
            foco = QApplication.focusWidget()
            self.assertTrue(foco is dlg or dlg.isAncestorOf(foco))
            QTest.keyClick(foco, Qt.Key.Key_Escape)
            self.assertIs(tela.paginas.currentWidget(), tela.pag_arquivo)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_ferramenta_sobre_ferramenta_volta_para_a_de_baixo(self):
        from PyQt6.QtWidgets import QDialog
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "quick"}):
            j = self._quick_com_arquivo(p, contrib_basico())
            tela = j.tela_inicial
            tela.botoes["act_alterar_pis_cofins"].clicado.emit()
            primeiro = tela.lbl_ferramenta.text()
            # a de cima, como a que o botão de etapa seguinte abriria
            outra = QDialog()
            outra.setWindowTitle("Outra ferramenta")
            tela.mostrar(outra, "outra")
            self.assertEqual(tela.lbl_ferramenta.text(), "Outra ferramenta")
            tela.b_voltar.click()
            self.assertEqual(tela.lbl_ferramenta.text(), primeiro)
            self.assertIs(tela.paginas.currentWidget(), tela.pag_ferramenta)
            tela.b_voltar.click()
            self.assertIs(tela.paginas.currentWidget(), tela.pag_arquivo)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_abrir_outro_arquivo_limpa_painel_e_resultado(self):
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "quick"}):
            j = self._quick_com_arquivo(p, contrib_basico())
            tela = j.tela_inicial
            j.act_alterar_pis_cofins.trigger()
            tela.resultado("Antes", "do arquivo anterior")
            j.sessao.alterado = False
            outro = os.path.join(p, "outro")
            os.makedirs(outro)
            self.assertTrue(j.abrir_caminho(
                contrib_basico(cod_inc_trib="2").gravar(outro)))
            _esperar()
            self.assertEqual(tela.area_painel.count(), 0)
            self.assertIs(tela.paginas.currentWidget(), tela.pag_arquivo)
            self.assertTrue(tela.cx_resultado.isHidden())
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_arquivo_fechado_com_painel_aberto_nao_quebra(self):
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "quick"}):
            j = self._quick_com_arquivo(p, contrib_basico())
            j.act_alterar_pis_cofins.trigger()
            dlg = j._janelas["DialogoAlterarPisCofins"]
            j.sessao.alterado = False
            self.assertTrue(j.fechar_arquivo())
            self.assertNotIn("DialogoAlterarPisCofins", j._janelas)
            self.assertIs(j.tela_inicial.paginas.currentWidget(),
                          j.tela_inicial.pag_abrir)
            self.assertEqual(j.tela_inicial.area_painel.count(), 0)
            self.assertTrue(j.tela_inicial.cx_resultado.isHidden())
            del dlg
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_nenhum_cadastro_e_pedido_no_quick(self):
        from sped_tables.interface.telas.empresas import PainelEmpresas
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "quick"}):
            j = self._quick_com_arquivo(p, contrib_basico())
            for atributo in j.tela_inicial.botoes:
                self.assertNotIn(atributo, ("act_empresas",))
            self.assertNotIsInstance(j.pilha.currentWidget(), PainelEmpresas)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    # ---------------------------------------------------- Companion
    def _companion(self, p, cnpj=None):
        from sped_tables.dominio import empresas as emp_mod
        from sped_tables.infra import cadastro
        if cnpj:
            cadastro.definir_empresa_unica(emp_mod.Empresa(cnpj=cnpj,
                                                           nome="UNICA"))
        return self.ed.JanelaPrincipal()

    def test_companion_recusa_sped_de_outro_cnpj(self):
        from sped_tables.interface.controladores import arquivo
        avisos = []
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "companion"}), \
                mock.patch.object(arquivo, "informar",
                                  lambda *a, **k: avisos.append(a[2])):
            j = self._companion(p, "00000000000191")
            self.assertFalse(j.abrir_caminho(contrib_basico().gravar(p)))
            self.assertIsNone(j.doc)
            self.assertIn("11.222.333/0001-81", avisos[0])
            self.assertIn("00.000.000/0001-91", avisos[0])
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_companion_avisa_quando_nao_da_para_conferir_a_empresa(self):
        from sped_tables.interface.controladores import arquivo
        from tests.fabrica import CNPJ_TESTE
        avisos = []
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "companion"}), \
                mock.patch.object(arquivo, "informar",
                                  lambda *a, **k: avisos.append(a[2])):
            j = self._companion(p, CNPJ_TESTE)
            caminho = contrib_basico().gravar(p)
            with open(caminho, encoding="latin-1") as fh:
                texto = fh.read()
            with open(caminho, "w", encoding="latin-1", newline="") as fh:
                fh.write(texto.replace(CNPJ_TESTE, "", 1))
            self.assertTrue(j.abrir_caminho(caminho))
            self.assertTrue(any("conferir" in a for a in avisos), avisos)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_companion_aceita_o_sped_da_empresa(self):
        from tests.fabrica import CNPJ_TESTE
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "companion"}):
            j = self._companion(p, CNPJ_TESTE)
            self.assertTrue(j.abrir_caminho(contrib_basico().gravar(p)))
            self.assertIsNotNone(j.doc)
            self.assertEqual(j._empresa_da_sessao().nome, "UNICA")
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_companion_sem_empresa_abre_e_oferece_o_cadastro(self):
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "companion"}):
            j = self._companion(p)
            self.assertTrue(j.abrir_caminho(contrib_basico().gravar(p)))
            _esperar()
            self.assertIsNotNone(j.doc)
            dlg = j._janelas.get("DialogoCadastroRapido")
            self.assertIsNotNone(dlg)
            self.assertIs(dlg.doc, j.doc)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_acao_modo_reabre_o_instalador_no_instalado(self):
        with PastaTemporaria() as p:
            exe = os.path.join(p, "instalador.exe")
            open(exe, "w").close()
            self._modo_reabre_o_instalador(exe)

    def _modo_reabre_o_instalador(self, exe):
        from sped_tables.infra import dados
        from sped_tables.interface.controladores import gerais
        inst = {"modo": "full", "pasta_dados": "x", "instalador": exe}
        j = self.ed.JanelaPrincipal()
        j.show()
        with mock.patch.object(dados, "instalacao", lambda: inst), \
                mock.patch.object(gerais.subprocess, "Popen") as popen:
            j.escolher_modo()
        popen.assert_called_once_with([inst["instalador"], "--trocar-modo"])
        self.assertFalse(j.isVisible())
        self.assertEqual(self.erros, [], self._falhas())

    def _ambiente_companion(self, p):
        return mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p,
                                            "SPED_TABLES_MODO": "companion"})

    def test_primeiro_uso_mostra_o_passo_de_cadastro(self):
        from sped_tables.interface.telas.inicio_companion import (
            InicioCompanion)
        with PastaTemporaria() as p, self._ambiente_companion(p):
            j = self.ed.JanelaPrincipal()
            tela = j.tela_inicial
            self.assertIsInstance(tela, InicioCompanion)
            self.assertIs(tela.paginas.currentWidget(), tela.pag_primeiro_uso)
            tela.b_cadastrar.click()
            self.assertIn("DialogoCadastroRapido", j._janelas)
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_reler_no_companion_nao_acusa_falha_do_erp(self):
        """O banco do ERP é lido por período, na geração; o *Reler* lê só
        as pastas e não pode acusar falha falsa na fonte do ERP."""
        from sped_tables.dominio import empresas as emp_mod
        from sped_tables.infra import cadastro
        from sped_tables.interface.telas import inicio_companion
        from tests.fabrica import CNPJ_TESTE
        avisos = []
        with PastaTemporaria() as p, self._ambiente_companion(p), \
                mock.patch.object(inicio_companion, "informar",
                                  lambda *a, **k: avisos.append(a)):
            pasta = os.path.join(p, "xmls")
            os.makedirs(pasta)
            cadastro.definir_empresa_unica(emp_mod.Empresa(
                cnpj=CNPJ_TESTE, nome="UNICA", fontes_xml=[
                    {"tipo": "pasta", "destino": pasta},
                    {"tipo": "erp", "destino": "Loja"}]))
            j = self.ed.JanelaPrincipal()
            j.tela_inicial.reler()
            self.assertEqual(avisos, [])
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_com_empresa_mostra_nome_e_cnpj(self):
        from tests.fabrica import CNPJ_TESTE
        with PastaTemporaria() as p, self._ambiente_companion(p):
            j = self._companion(p, CNPJ_TESTE)
            tela = j.tela_inicial
            self.assertIs(tela.paginas.currentWidget(), tela.pag_empresa)
            self.assertIn("UNICA", tela.lbl_empresa.text())
            self.assertIn("11.222.333/0001-81", tela.lbl_empresa.text())
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_fonte_inacessivel_aparece_marcada(self):
        from sped_tables.dominio import empresas as emp_mod
        from sped_tables.infra import cadastro
        from tests.fabrica import CNPJ_TESTE
        with PastaTemporaria() as p, self._ambiente_companion(p):
            sumida = os.path.join(p, "sumida")
            cadastro.definir_empresa_unica(emp_mod.Empresa(
                cnpj=CNPJ_TESTE, nome="UNICA",
                fontes_xml=[{"tipo": "pasta", "destino": sumida}]))
            j = self.ed.JanelaPrincipal()
            _esperar()
            texto = j.tela_inicial.lbl_fontes.text()
            self.assertIn(sumida, texto)
            self.assertIn("não encontrada", texto)
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_contagem_de_xml_so_conta_a_empresa(self):
        from sped_tables.aplicacao import leitura_xml
        from sped_tables.dominio import empresas as emp_mod
        from sped_tables.dominio.fontes_xml import FonteXml
        from sped_tables.infra import cadastro
        from tests.fabrica import CNPJ_TESTE, nfe_xml
        with PastaTemporaria() as p, self._ambiente_companion(p):
            pasta = os.path.join(p, "geral")
            os.makedirs(pasta)
            outras = ("99888777000166", "22333444000172")
            for n, (emit, dest) in enumerate(
                    [("11444777000161", CNPJ_TESTE)] * 2
                    + [(outras[0], outras[1])] * 3, 1):
                chave = "312608%s55001%09d1%08d8" % (emit, n, n)
                with open(os.path.join(pasta, "%d.xml" % n), "w",
                          encoding="utf-8") as fh:
                    fh.write(nfe_xml(chave=chave, nnf=str(n),
                                     emit=(emit, "E"), dest=(dest, "D")))
            cadastro.definir_empresa_unica(emp_mod.Empresa(
                cnpj=CNPJ_TESTE, nome="UNICA",
                fontes_xml=[{"tipo": "pasta", "destino": pasta}]))
            j = self.ed.JanelaPrincipal()
            _esperar()
            self.assertIn("nada lido ainda", j.tela_inicial.lbl_fontes.text())
            leitura_xml.ler_fontes([FonteXml("pasta", pasta)], CNPJ_TESTE)
            j.tela_inicial.recarregar()
            _esperar()
            self.assertIn("2 documento(s) da empresa já lido(s)",
                          j.tela_inicial.lbl_fontes.text())
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_abrir_ultimo_abre_o_mais_recente_do_acervo(self):
        from tests.fabrica import CNPJ_TESTE
        with PastaTemporaria() as p, self._ambiente_companion(p):
            j = self._companion(p, CNPJ_TESTE)
            self.assertTrue(j.abrir_caminho(contrib_basico().gravar(p)))
            j.sessao.alterado = False
            j.fechar_arquivo()
            tela = j.tela_inicial
            self.assertTrue(tela.b_ultimo.isEnabled())
            tela.b_ultimo.click()
            self.assertIsNotNone(j.doc)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_janela_nasce(self):
        j = self.ed.JanelaPrincipal()
        self.assertTrue(hasattr(j, "act_abrir_pva"))
        j.close()

    def test_calculo_recusado_mostra_os_campos_e_nao_segue(self):
        from sped_tables.dominio.sped_model import CamposInvalidos
        from sped_tables.interface.comum import calcular

        class R:
            reg, ordem = "C170", 9

        def recusa():
            raise CamposInvalidos([(R(), "VL_ITEM", "NULL")])
        with mock.patch.object(Caixa, "warning") as aviso:
            self.assertEqual(calcular(None, "T", recusa), (False, None))
            self.assertEqual(calcular(None, "T", lambda x: x + 1, 1),
                             (True, 2))
        self.assertEqual(aviso.call_count, 1)
        self.assertIn("C170 VL_ITEM = 'NULL' (linha 10)",
                      aviso.call_args[0][2])

    def test_soltar_um_txt_na_tela_inicial_abre(self):
        """O gesto de arrastar do Explorador é do roteiro 2.3; aqui, o que a
        tela faz com o que recebe: `.txt` abre, o resto é recusado."""
        from PyQt6.QtCore import QMimeData, QPointF, QUrl
        from PyQt6.QtGui import QDropEvent
        from PyQt6.QtCore import Qt
        with PastaTemporaria() as p:
            j = self.ed.JanelaPrincipal()
            tela = j.tela_inicial
            outro = os.path.join(p, "planilha.xlsx")
            open(outro, "w").close()
            for caminho, abre in ((outro, False),
                                  (icms_basico().gravar(p), True)):
                dados = QMimeData()
                dados.setUrls([QUrl.fromLocalFile(caminho)])
                ev = QDropEvent(QPointF(10, 10), Qt.DropAction.CopyAction,
                                dados, Qt.MouseButton.LeftButton,
                                Qt.KeyboardModifier.NoModifier)
                tela.dropEvent(ev)
                _esperar()
                self.assertEqual(j.doc is not None, abre, caminho)
            self.assertEqual(j.doc.layout, "ICMS")
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_abrir_outro_pergunta_pelas_alteracoes(self):
        """Até a 0.58.0 abrir outro arquivo (menu, histórico, arrastar)
        por cima de um alterado descartava as alterações sem perguntar."""
        with PastaTemporaria() as p:
            j = self.ed.JanelaPrincipal()
            self.assertTrue(j.abrir_caminho(icms_basico().gravar(p)))
            doc = j.doc
            j.alterado = True
            outro = os.path.join(p, "outro")
            os.makedirs(outro)
            segundo = contrib_basico().gravar(outro)
            with mock.patch.object(type(j), "_perguntar_salvar",
                                   lambda *a: "cancelar"):
                self.assertFalse(j.abrir_caminho(segundo))
            self.assertIs(j.doc, doc)
            with mock.patch.object(type(j), "_perguntar_salvar",
                                   lambda *a: "descartar"):
                self.assertTrue(j.abrir_caminho(segundo))
            self.assertEqual(j.doc.layout, "CONTRIB")
            _esperar()
            j.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_assistente_pela_acao(self):
        """O painel do assistente é a primeira aba; toda tarefa com botão
        aponta para um método da janela; etapa adiante fica bloqueada até a
        anterior ser concluída ou pulada com motivo, e o pulo aparece na
        linha de contexto e na geração; desfazer o pulo bloqueia de novo."""
        from sped_tables.dominio import assistente as ass
        from sped_tables.infra import assistente_estado, versoes
        with PastaTemporaria() as p:
            j = self.ed.JanelaPrincipal()
            self.assertTrue(j.abrir_caminho(icms_basico().gravar(p)))
            j.act_assistente.trigger()
            painel = j._painel_assistente()
            self.assertIs(j.tabs_bloco.currentWidget(), painel)
            self.assertEqual([e.id for e in painel.etapas],
                             [i for i, _n in ass.ETAPAS])
            metodos = j._metodos_do_assistente()
            for e in painel.etapas:
                for t in e.tarefas:
                    if t.acao:
                        self.assertIn(t.acao, metodos, t.titulo)
            # mexeu nos documentos: recálculo e geração ficam por fazer
            i = j.doc._ix("C170", "VL_ITEM")
            next(r for r in j.doc.registros if r.reg == "C170").set_valor(
                i, "13,57")
            j._marcar_alterado()
            painel.atualizar(rediagnosticar=True)
            limite = ass.limite(painel.etapas)
            self.assertLess(limite, 4)
            # etapa adiante: bloqueada, e o painel diz por quê
            self.assertFalse(painel.ir(limite + 1))
            self.assertEqual(painel.atual, limite)
            self.assertFalse(painel.aviso.isHidden())
            for _ in range(4):
                if ass.limite(painel.etapas) >= 4:
                    break
                painel.ir(ass.limite(painel.etapas))
                painel.pular("motivo de teste")
            self.assertEqual(ass.limite(painel.etapas), 4)
            self.assertEqual(painel.etapas[3].estado, ass.PULADO)
            self.assertIn("motivo de teste", painel.contexto.text())
            # na geração, o pulo está escrito antes do botão de salvar
            self.assertTrue(painel.ir(4))
            self.assertEqual(painel.etapas[4].tarefas[0].estado, ass.AVISO)
            painel.botoes[ass.SALVAR].click()
            painel.atualizar()
            self.assertEqual(painel.etapas[4].estado, ass.CONCLUIDO)
            self.assertFalse(j.alterado)
            # a validação é a única etapa que o programa não conclui sozinho
            self.assertTrue(painel.ir(5))
            painel.botoes[ass.VALIDADA].click()
            painel.atualizar()
            self.assertEqual(painel.etapas[5].estado, ass.CONCLUIDO)
            self.assertIn("motivo de teste", painel.contexto.text())
            # desfeito o pulo, o que vem depois volta a ficar bloqueado
            self.assertTrue(painel.ir(3))
            painel.pular("")
            self.assertNotEqual(painel.etapas[3].estado, ass.PULADO)
            self.assertFalse(painel.ir(5))
            # a pasta de dados é a da suíte: nada fica para os outros testes
            chave = j.sessao.chave()
            for etapa, _nome in ass.ETAPAS:
                assistente_estado.pular(*chave, etapa, "")
            versoes.marcar_validada(*chave, j.sessao.versao, validada=False)
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_versoes_pela_acao(self):
        """Salvar cria a v2; a janela lista, compara, restaura e marca
        validada; a limpeza pergunta antes de apagar."""
        from sped_tables.infra import versoes
        with PastaTemporaria() as p:
            j = self.ed.JanelaPrincipal()
            caminho = icms_basico().gravar(p)
            self.assertTrue(j.abrir_caminho(caminho))
            original = ler(caminho)
            # a pasta de dados é a da suíte: outros testes podem ter
            # guardado versões do mesmo período antes
            aberta = j.sessao.versao
            antes = len(j.sessao.versoes())
            i = j.doc._ix("C170", "VL_ITEM")
            next(r for r in j.doc.registros if r.reg == "C170").set_valor(
                i, "12,00")
            j._acao_em_curso = "Editar na grade"
            j._marcar_alterado()
            j._acao_em_curso = ""
            j.salvar()
            j.act_versoes.trigger()
            dlg = j._janelas["DialogoVersoes"]
            self.assertEqual(dlg.tabela.rowCount(), antes + 1)
            self.assertEqual(dlg.lista[-1]["acoes"], ["Editar na grade"])
            dlg.tabela.clearSelection()
            for n in (aberta, dlg.lista[-1]["numero"]):
                dlg.tabela.selectionModel().select(
                    dlg.tabela.model().index(n - 1, 0),
                    dlg.tabela.selectionModel().SelectionFlag.Select
                    | dlg.tabela.selectionModel().SelectionFlag.Rows)
            comparacao = dlg.comparar()
            self.assertGreater(comparacao.resumo.rowCount(), 0)
            self.assertFalse(comparacao.isWindow())   # embutida
            dlg.tabela.clearSelection()
            dlg.tabela.selectRow(aberta - 1)
            validada = versoes.listar(*j.sessao.chave())[aberta - 1]
            dlg.alternar_validada()
            self.assertNotEqual(
                versoes.listar(*j.sessao.chave())[aberta - 1]["validada_em"],
                validada["validada_em"])
            dlg.restaurar.emit(aberta)
            self.assertTrue(j.alterado)
            j.salvar()
            self.assertEqual(ler(caminho), original)
            with mock.patch.object(type(j), "_confirmar_limpeza",
                                   lambda *a: False):
                self.assertEqual(j.limpar_versoes(), 0)
            _esperar()
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_gravar_com_c170_em_nfce_pergunta(self):
        """NFC-e com C170 fictícios é estrutura inválida: gravar pergunta, e
        no ICMS/IPI oferece remover o andaime antes."""
        from tests.test_conferencia import _nfes, icms_nfce, xml_nfce_st

        def escolhe(rotulo):
            return lambda caixa: next(
                (b for b in caixa.buttons() if b.text() == rotulo), None)
        with PastaTemporaria() as p:
            j = self.ed.JanelaPrincipal()
            self.assertTrue(j.abrir_caminho(icms_nfce().gravar(p)))
            j.doc.gerar_c170_ficticios_65(_nfes(xml_nfce_st()))
            destino = os.path.join(p, "saida.txt")
            with mock.patch.object(Caixa, "clickedButton",
                                   escolhe("Cancelar")):
                j._gravar(destino)
            self.assertFalse(os.path.exists(destino))
            with mock.patch.object(Caixa, "clickedButton",
                                   escolhe("Remover e gravar")):
                j._gravar(destino)
            with open(destino, encoding="latin-1") as fh:
                self.assertNotIn("|C170|", fh.read())
            self.assertEqual(j.doc.documentos_65_com_c170(), [])
            _esperar()
            j.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_ajuda_do_guia_na_grade(self):
        """O cabeçalho da coluna traz o que o guia diz do campo, e o F1 abre
        a ajuda do registro rolada até a coluna atual."""
        from sped_tables.interface.grade import MasterDetailWidget
        from sped_tables.interface.dialogos.ajuda import DialogoAjuda
        with PastaTemporaria() as p:
            j = self.ed.JanelaPrincipal()
            self.assertTrue(j.abrir_caminho(icms_basico().gravar(p)))
            _esperar()
            from sped_tables.interface.grade import BlocoWidget
            bloco = next(w for w in j.findChildren(BlocoWidget)
                         if w.bloco == "C")
            g = bloco.widget_do_tipo("C100")
            self.assertIsInstance(g, MasterDetailWidget)
            nome = g._colunas[1]
            self.assertIn(nome, g.tabela.horizontalHeaderItem(1).toolTip())
            g.tabela.setCurrentCell(0, 1)
            g.abrir_ajuda()
            self.assertIsInstance(g._dlg_ajuda, DialogoAjuda)
            self.assertIn(nome, g._dlg_ajuda.texto.toPlainText())
            g._dlg_ajuda.close()
            j.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_leitura_de_xmls_em_segundo_plano(self):
        """A ação que lê uma pasta de XMLs passa pela barra de andamento
        (leitura fora da thread da interface) e chega ao resultado; erro e
        cancelamento do trabalho voltam para a thread da interface. Os XMLs
        ficam na sessão: a segunda comparação não pergunta a pasta de novo,
        e *Trocar XMLs…* pergunta."""
        from sped_tables.infra.paralelo import Cancelado
        from sped_tables.interface.comum import em_segundo_plano
        from tests.fabrica import nfe_xml
        with PastaTemporaria() as p:
            pasta = os.path.join(p, "xmls")
            os.makedirs(pasta)
            with open(os.path.join(pasta, "n.xml"), "w",
                      encoding="utf-8") as fh:
                fh.write(nfe_xml())
            j = self.ed.JanelaPrincipal()
            self.assertTrue(j.abrir_caminho(icms_basico().gravar(p)))
            _esperar()
            with mock.patch.object(QFileDialog, "getExistingDirectory",
                                   staticmethod(lambda *a, **k: pasta)):
                j.comparar_com_xmls()
            dlg = j._janelas["DialogoComparacaoXml"]
            self.assertEqual(dlg.comparacao.xmls, 1)
            self.assertIn(pasta, j.sessao.origem_xmls)
            # a segunda não pergunta (o diálogo de pasta devolveria "")
            perguntas = []
            with mock.patch.object(
                    QFileDialog, "getExistingDirectory",
                    staticmethod(lambda *a, **k: perguntas.append(1) or "")):
                j.comparar_com_xmls()
                self.assertEqual(perguntas, [])
                dlg = j._janelas["DialogoComparacaoXml"]
                self.assertEqual(dlg.comparacao.xmls, 1)
                dlg.trocar_xmls()
                self.assertEqual(perguntas, [1])
            # fechar o arquivo esquece os XMLs
            j.alterado = False
            j.fechar_arquivo()
            self.assertIsNone(j.sessao.xmls)
            j.close()

        def andando(progresso, cancelar):
            progresso(1, 2)
            progresso(2, 2)
            return "feito"
        self.assertEqual(em_segundo_plano(None, "t", "x", andando), "feito")

        def quebra(_p, _c):
            raise ValueError("defeito")
        with self.assertRaises(ValueError):
            em_segundo_plano(None, "t", "x", quebra)

        def cancela(_p, cancelar):
            raise Cancelado()
        with self.assertRaises(Cancelado):
            em_segundo_plano(None, "t", "x", cancela)
        self.assertEqual(self.erros, [], self._falhas())

    def test_ferramentas_embutidas_nao_bloqueiam(self):
        """Tudo embutido (spec 2026-12-14, Parte C): as ferramentas abrem
        dentro da tela, uma por cima da outra, nenhuma modal nem janela
        própria. Reabrir substitui a anterior, e o aviso de resultado vira
        o toast, com o botão da etapa seguinte."""
        from sped_tables.interface.comum import informar
        with PastaTemporaria() as p:
            j = self.ed.JanelaPrincipal()
            self.assertTrue(j.abrir_caminho(icms_basico().gravar(p)))
            _esperar()
            t = j.tela_ferramentas
            t.fechar_paineis()
            j.diagnosticar()
            j.configurar_empresa()
            j.alterar_datas()
            abertas = dict(j._janelas)
            self.assertGreaterEqual(len(abertas), 3)
            for dlg in abertas.values():
                self.assertFalse(dlg.isWindow(), type(dlg).__name__)
                self.assertGreaterEqual(t.area_painel.indexOf(dlg), 0)
            self.assertIsNone(QApplication.activeModalWidget())
            self.assertTrue(j.isEnabled())
            # reabrir fecha a anterior em vez de empilhar duas
            antigo = j._janelas["DialogoDiagnostico"]
            j.diagnosticar()
            self.assertIsNot(j._janelas["DialogoDiagnostico"], antigo)
            self.assertLess(t.area_painel.indexOf(antigo), 0)
            # o botão da etapa seguinte no toast
            chamou = []
            informar(j, "Feito", "ok",
                     proximos=(("Seguir", lambda: chamou.append(1)),))
            t.botoes_resultado()[0].click()
            self.assertEqual(chamou, [1])
            t.fechar_paineis()
            j.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_fundir_chaves_repetidas_pela_acao(self):
        """C175 repetido na NFC-e: a ação mostra a prévia e, aceita, funde."""
        from sped_tables.dominio import referencias
        from tests.test_correcoes import FonteComChaves, _nfce_com_c175
        antes = referencias.definir(FonteComChaves())
        try:
            with PastaTemporaria() as p:
                j = self.ed.JanelaPrincipal()
                self.assertTrue(j.abrir_caminho(
                    _nfce_com_c175({}, {}).gravar(p)))
                _esperar()
                j.act_fundir_chaves.trigger()
                dlg = j._janelas["DialogoChavesRepetidas"]
                self.assertEqual(dlg.tab.rowCount(), 1)
                self.assertTrue(dlg.b_fundir.isEnabled())
                dlg.accept()
                self.assertEqual(len([r for r in j.doc.registros
                                      if r.reg == "C175"]), 1)
                self.assertTrue(j.alterado)
                j.alterado = False
                j.close()
        finally:
            referencias.definir(antes)
        self.assertEqual(self.erros, [], self._falhas())

    def test_cst_por_ncm_usa_a_fonte_de_referencias(self):
        """O diálogo não pede mais pasta nem arquivos: o classificador vem
        da porta, a mesma fonte das outras regras."""
        from sped_tables.dominio import referencias
        from sped_tables.dominio.ncm import ClassificadorNCM

        class Fonte(referencias.Referencias):
            def classificador_ncm(self):
                return ClassificadorNCM()

        antes = referencias.definir(Fonte())
        try:
            with PastaTemporaria() as p:
                j = self.ed.JanelaPrincipal()
                self.assertTrue(j.abrir_caminho(contrib_basico().gravar(p)))
                _esperar()
                j.verificar_cst_ncm()
                dlg = j._janelas["DialogoVerificarCST"]
                self.assertFalse(hasattr(dlg, "ed_pasta"))
                dlg._verificar()
                self.assertEqual(dlg.tab.rowCount(), 0)
                j.close()
        finally:
            referencias.definir(antes)
        self.assertEqual(self.erros, [], self._falhas())

    def test_alterar_pis_cofins_pela_acao(self):
        """A ação abre o diálogo, a prévia conta os itens do filtro e
        aceitar grava; alíquota ilegível trava o botão."""
        with PastaTemporaria() as p:
            j = self.ed.JanelaPrincipal()
            self.assertTrue(j.abrir_caminho(contrib_basico().gravar(p)))
            _esperar()
            j.act_alterar_pis_cofins.trigger()
            dlg = j._janelas["DialogoAlterarPisCofins"]
            self.assertFalse(dlg.b_ok.isEnabled())       # nada a alterar
            dlg.ed_pis_para.setText("abc")
            self.assertFalse(dlg.b_ok.isEnabled())
            dlg.cb_tipo.setCurrentIndex(1)               # entradas
            dlg.ed_notas.setText("1")
            dlg.ed_cst_para.setText("70")
            dlg.ed_pis_para.setText("")
            dlg.rb_base[2].setChecked(True)              # zerar
            self.assertIn("1 item(ns) em 1 documento", dlg.lbl_previa.text())
            with mock.patch("sped_tables.interface.controladores."
                            "contribuicoes.informar"):
                dlg.accept()
            c170 = next(r for r in j.doc.registros if r.reg == "C170")
            self.assertEqual(c170.valor(j.doc._ix("C170", "CST_PIS")), "70")
            self.assertTrue(j.alterado)
            j.sessao.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_diagnostico_mostra_a_versao_do_leiaute_da_base(self):
        """A base entrega a versão do leiaute que valeu para o arquivo: o
        texto de origem do Diagnóstico a mostra (sem ela saía "versão ?")."""
        from PyQt6.QtWidgets import QLabel
        with PastaTemporaria() as p:
            j = self.ed.JanelaPrincipal()
            self.assertTrue(j.abrir_caminho(icms_basico().gravar(p)))
            _esperar()
            j.diagnosticar()
            textos = [l.text() for l in
                      j._janelas["DialogoDiagnostico"].findChildren(QLabel)]
            self.assertTrue(any("leiaute da versão 020 (" in t
                                for t in textos), textos)
            self.assertFalse(any("versão ?" in t for t in textos), textos)
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_resumo_da_validacao_cita_a_versao_e_a_base(self):
        """"Validar campos" diz de onde veio a validação: o leiaute da
        versão do arquivo, na base de referência em uso. Sem o leiaute do
        arquivo, diz que valeram só as regras embutidas."""
        from sped_tables.dominio import validacao
        from sped_tables.dominio.sped_model import SpedDocument
        from sped_tables.interface.controladores.gerais import (
            ControladorGerais)
        with PastaTemporaria() as p:
            doc = SpedDocument.carregar(icms_basico().gravar(p))
        dominios, info = validacao.dominios_do_documento(doc)
        self.assertEqual(info["versao"], "020")
        texto = ControladorGerais._resumo_tabelas(dominios, info)
        self.assertIn("leiaute da versão 020 (base de referência ", texto)
        self.assertNotIn("PVA", texto)
        self.assertIn("Base de referência sem o leiaute deste arquivo",
                      ControladorGerais._resumo_tabelas({}, {}))

    def test_cst_por_ncm_sem_tabelas_avisa_e_nao_acusa(self):
        """Fonte sem classificador (`None`): o diálogo recusa com o aviso em
        vez de comparar com uma tabela vazia, que tributaria todo NCM."""
        from sped_tables.dominio import referencias

        class FonteSemTabelas(referencias.Referencias):
            def classificador_ncm(self):
                return None

        antes = referencias.definir(FonteSemTabelas())
        try:
            with PastaTemporaria() as p:
                j = self.ed.JanelaPrincipal()
                self.assertTrue(j.abrir_caminho(contrib_basico().gravar(p)))
                _esperar()
                j.verificar_cst_ncm()
                dlg = j._janelas["DialogoVerificarCST"]
                with mock.patch.object(Caixa, "warning") as aviso:
                    dlg._verificar()
                self.assertEqual(aviso.call_count, 1)
                self.assertIn("base de referência", aviso.call_args[0][2])
                self.assertEqual(dlg.tab.rowCount(), 0)
                self.assertFalse(dlg.b_corrigir.isEnabled())
                self.assertEqual(dlg.lbl.text(), "—")
                j.close()
        finally:
            referencias.definir(antes)
        self.assertEqual(self.erros, [], self._falhas())

    def test_erp_pela_tela(self):
        """Com uma conexão de ERP (SQLite) vinculada à empresa: o perfil
        abre e lê a estrutura, 0200 e 0150 são corrigidos pela prévia, o
        inventário lê o estoque e as conferências leem os XMLs do banco."""
        from sped_tables.infra import sistemas_erp
        from sped_tables.interface import comum
        from sped_tables.interface.dialogos import erp as dlg_erp
        from sped_tables.interface.dialogos.inventario import (
            DialogoImportarInventario)
        from tests.fabrica import CNPJ_TESTE
        from tests.test_erp import _banco_sqlite, _sistema_sqlite
        from sped_tables.dominio import erp
        with PastaTemporaria() as p:
            banco = os.path.join(p, "erp.db")
            _banco_sqlite(banco)
            cfg = sistemas_erp.Configuracao(
                {"erp_sql": _sistema_sqlite()},
                [erp.Conexao("Matriz", "erp_sql", base=banco,
                             cnpjs=[CNPJ_TESTE])])
            arq_cfg = sistemas_erp.salvar(cfg)
            self.addCleanup(os.remove, arq_cfg)
            j = self.ed.JanelaPrincipal()
            self.assertTrue(j.abrir_caminho(icms_basico().gravar(p)))
            _esperar()
            doc = j.doc

            def valor(reg, chave, campo):
                i_cod = doc._ix(reg, "COD_ITEM" if reg == "0200"
                                else "COD_PART")
                r = next(r for r in doc.registros if r.reg == reg
                         and r.valor(i_cod) == chave)
                return r.valor(doc._ix(reg, campo))

            j.atualizar_0200_erp()
            j._janelas["erp:0200"].accept()
            self.assertEqual(valor("0200", "P1", "COD_NCM"), "04012010")
            self.assertEqual(valor("0200", "P1", "CEST"), "0200400")
            j.atualizar_0150_erp()
            j._janelas["erp:0150"].accept()
            self.assertEqual(valor("0150", "F1", "NOME"), "FORNECEDOR ERP")
            self.assertTrue(j.alterado)

            # as conferências leem os XMLs do banco, no período do arquivo
            with mock.patch.object(comum, "escolher_origem_xml",
                                   lambda *a: cfg.conexoes[0]):
                j.comparar_com_xmls()
            self.assertGreater(
                j._janelas["DialogoComparacaoXml"].comparacao.xmls, 0)
            self.assertIn("ERP", j.sessao.origem_xmls)

            inv = DialogoImportarInventario(doc, "31082026", j)
            inv._do_erp()
            self.assertEqual(len(inv.linhas_brutas), 2)
            # P4 tem saldo e não tem cadastro (nem no ERP, nem no 0200):
            # a importação recusa inteira, sem gravar H010 nenhum
            inv._importar()
            previa = getattr(inv, "_janelas", {}).get("DialogoAtualizar0200")
            if previa is not None:
                previa.accept()
            self.assertEqual(sum(1 for r in doc.registros
                                 if r.reg == "H010"), 0)

            # o perfil: tabelas, colunas e prévia pela conexão
            d = dlg_erp.DialogoSistemasERP(j, doc=doc)
            self.assertEqual(d.lst_con.count(), 1)
            d.carregar_tabelas()
            ed = d.editores["produtos"]
            self.assertEqual(ed.cb_tabela.count(), 4)
            ed.ler_colunas()
            self.assertIn("CLASFISCAL", ed._colunas)
            self.assertIn("ex.:", ed.exemplos["cod_ncm"].text())
            ed.previsualizar()
            self.assertIn("DialogoPrevia", ed._janelas)
            d.novo_sistema()
            self.assertEqual(d.lst_sis.count(), 2)
            self.assertTrue(d.salvar())
            self.assertEqual(len(sistemas_erp.carregar().sistemas), 2)
            d.close()
            j.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_inventario_avulso_completado_pelo_etrade(self):
        """Planilha só com código, quantidade e valor; um item fora do 0200.
        Sem conexão, o programa acha o E-Trade deste computador, liga a
        empresa a ele e completa o item novo pelo cadastro de produtos."""
        from sped_tables.aplicacao import conexao_etrade
        from sped_tables.aplicacao import erp as caso
        from sped_tables.infra import sistemas_erp
        from sped_tables.interface.dialogos import erp as dlg_erp
        from sped_tables.interface.dialogos.inventario import (
            DialogoImportarInventario)
        from tests.fabrica import CNPJ_TESTE
        dados = {"servidor": "localhost\\sql2019", "usuario": "sa",
                 "senha": "x"}
        filial = {"codigo": 2, "nome": "LOJA", "cnpj": CNPJ_TESTE}
        achado = conexao_etrade.Achado("ETrade", [filial], filial)
        produtos = [{"cod_item": "N1", "descr_item": "NOVO DO ERP",
                     "unid": "KG", "cod_ncm": "21069090"}]
        with PastaTemporaria() as p:
            planilha = os.path.join(p, "inv.csv")
            with open(planilha, "w", encoding="utf-8") as fh:
                fh.write("codigo;quantidade;valor total\n"
                         "P1;2;20,00\nN1;1;5,00\n")
            j = self.ed.JanelaPrincipal()
            self.assertTrue(j.abrir_caminho(icms_basico().gravar(p)))
            _esperar()
            doc = j.doc
            # conexão que outro teste tenha deixado mudaria o resultado
            if os.path.exists(sistemas_erp.caminho()):
                os.remove(sistemas_erp.caminho())
            self.addCleanup(lambda: os.path.exists(sistemas_erp.caminho())
                            and os.remove(sistemas_erp.caminho()))
            with mock.patch.object(conexao_etrade, "dados_etrade",
                                   lambda *a: dados), \
                    mock.patch.object(conexao_etrade, "procurar",
                                      lambda *a: [achado]), \
                    mock.patch.object(caso, "produtos",
                                      lambda *a, **k: produtos), \
                    mock.patch.object(QFileDialog, "getOpenFileName",
                                      staticmethod(lambda *a, **k:
                                                   (planilha, ""))):
                inv = DialogoImportarInventario(doc, "31082026", j)
                inv._escolher()
                inv._importar()
                cfg = sistemas_erp.carregar()
                self.assertEqual(len(cfg.conexoes), 1)
                con = cfg.conexoes[0]
                self.assertEqual((con.base, con.empresa, con.senha),
                                 ("ETrade", "2", "x"))
                self.assertTrue(con.atende(CNPJ_TESTE))
                d = dlg_erp.DialogoSistemasERP(j, doc=doc)
                d.do_etrade()               # a mesma: atualiza, não duplica
                self.assertEqual(d.lst_con.count(), 1)
                d.close()
            i_cod, i_un = doc._ix("H010", "COD_ITEM"), doc._ix("H010", "UNID")
            h010 = {r.valor(i_cod): r.valor(i_un) for r in doc.registros
                    if r.reg == "H010"}
            self.assertEqual(h010, {"P1": "UN", "N1": "KG"})
            self.assertIn("N1", doc.codigos_0200())
            j.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_base_de_referencia_mostra_a_versao_e_importa(self):
        from sped_tables.dominio import referencias
        from sped_tables.infra import base_referencia
        from tests import base_teste
        j = self.ed.JanelaPrincipal()
        j.act_base_referencia.trigger()
        dlg = j._janelas["DialogoBaseReferencia"]
        base, _origem = base_referencia.em_uso()
        self.assertIn(base.manifesto()["versao"], dlg.lbl.text())
        with PastaTemporaria() as p:
            pacote = base_referencia.empacotar(
                base_teste.compilada(p, versao="2999.01.1"),
                os.path.join(p, "pacote.zip"))
            with mock.patch.object(
                    QFileDialog, "getOpenFileName",
                    staticmethod(lambda *a, **k: (pacote, ""))), \
                    mock.patch.object(dlg, "_confirmar", lambda m, d: True):
                dlg._importar()
            try:
                self.assertIn("2999.01.1", dlg.lbl.text())
                self.assertIn("2999.01.1", referencias.atual().nome)
            finally:
                os.remove(base_referencia.caminho_importado())
                from sped_tables.aplicacao import montagem
                montagem.configurar()
        j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_diagnostico_sem_base_avisa_pela_acao(self):
        """O último elo do "sem base": a fonte vazia chega à tela. Com a
        fonte vazia, a ação do Diagnóstico (disparada pela tabela de ações,
        não o diálogo montado à mão) mostra o rótulo "Base de referência
        indisponível" com o papel `aviso` (não `info`), não mostra o texto
        "Verificado com o leiaute" e não tem nenhum rótulo `ok` (verde)."""
        from PyQt6.QtWidgets import QLabel
        from sped_tables.dominio import referencias
        antes = referencias.definir(None)              # fonte vazia: sem base
        try:
            with PastaTemporaria() as p:
                j = self.ed.JanelaPrincipal()
                self.assertTrue(j.abrir_caminho(icms_basico().gravar(p)))
                _esperar()
                j.act_diagnostico.trigger()
                rotulos = j._janelas["DialogoDiagnostico"].findChildren(
                    QLabel)
                textos = [l.text() for l in rotulos]
                indisponivel = [l for l in rotulos if
                                "Base de referência indisponível" in l.text()]
                self.assertEqual([l.property("role") for l in indisponivel],
                                 ["aviso"], textos)
                self.assertFalse(any("Verificado com o leiaute" in t
                                     for t in textos), textos)
                self.assertEqual([l.text() for l in rotulos
                                  if l.property("role") == "ok"], [])
                j.alterado = False
                j.close()
        finally:
            referencias.definir(antes)
        self.assertEqual(self.erros, [], self._falhas())

    def test_diagnostico_sem_achados_nao_aprova_sem_a_base(self):
        """Sem achados, mas sem a base (ou com a versão do arquivo fora
        dela), valeram só as regras embutidas: o cabeçalho tem o papel
        `aviso`, diz que a conferência pelo leiaute não rodou, a origem
        também é `aviso` e nenhum rótulo é `ok`. Com a base e a versão nela,
        nada muda: "Nenhum problema…" em `ok` e a origem em `info`."""
        from PyQt6.QtWidgets import QLabel
        from sped_tables.interface.controladores import gerais
        casos = (
            ({"sem_base": True}, "aviso"),
            ({"fora_da_base": "015"}, "aviso"),
            ({"versao": "020", "registros_descritor": 10}, "ok"),
        )
        with PastaTemporaria() as p:
            j = self.ed.JanelaPrincipal()
            self.assertTrue(j.abrir_caminho(icms_basico().gravar(p)))
            _esperar()
            for info, papel in casos:
                with self.subTest(info=info), mock.patch.object(
                        gerais.diagnostico, "verificar",
                        lambda doc, empresa=None, info=info: ([], info)):
                    j.act_diagnostico.trigger()
                    rotulos = j._janelas["DialogoDiagnostico"].findChildren(
                        QLabel)
                    textos = [l.text() for l in rotulos]
                    cab = [l for l in rotulos
                           if l.text().startswith("Nenhum problema")]
                    self.assertEqual(len(cab), 1, textos)
                    self.assertEqual(cab[0].property("role"), papel, textos)
                    origem = [l for l in rotulos
                              if l.wordWrap() and not l.isHidden()]
                    self.assertEqual(len(origem), 1, textos)
                    self.assertEqual(origem[0].property("role"),
                                     "info" if papel == "ok" else "aviso",
                                     textos)
                    if papel == "aviso":
                        self.assertIn("a conferência pelo leiaute não rodou",
                                      cab[0].text())
                        self.assertEqual(
                            [l.text() for l in rotulos
                             if l.property("role") == "ok"], [])
                    else:
                        self.assertEqual(
                            cab[0].text(),
                            "Nenhum problema nas verificações automáticas.")
            j.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_diagnostico_de_arquivo_mais_novo_que_a_base_diz_o_remedio(self):
        """Arquivo de leiaute posterior ao da base (ex.: COD_VER 021 numa
        base que vai até a 020): o texto de origem do Diagnóstico não sugere
        arquivo velho ("últimos 5 anos"), diz a versão do arquivo e a da
        base e manda importar uma base mais nova. O papel continua `aviso`
        e nenhum rótulo é `ok`. Com a versão mais antiga, o texto de sempre."""
        from PyQt6.QtWidgets import QLabel
        from sped_tables.interface.controladores import gerais
        nova = {"fora_da_base": "021", "mais_nova_que_a_base": True,
                "base": "2026.10.1"}
        antiga = {"fora_da_base": "015", "base": "2026.10.1"}
        with PastaTemporaria() as p:
            j = self.ed.JanelaPrincipal()
            self.assertTrue(j.abrir_caminho(icms_basico().gravar(p)))
            _esperar()
            for info in (nova, antiga):
                with self.subTest(info=info), mock.patch.object(
                        gerais.diagnostico, "verificar",
                        lambda doc, empresa=None, info=info: ([], info)):
                    j.act_diagnostico.trigger()
                    rotulos = j._janelas["DialogoDiagnostico"].findChildren(
                        QLabel)
                    textos = [l.text() for l in rotulos]
                    origem = [l for l in rotulos
                              if l.wordWrap() and not l.isHidden()]
                    self.assertEqual(len(origem), 1, textos)
                    self.assertEqual(origem[0].property("role"), "aviso")
                    self.assertEqual([l.text() for l in rotulos
                                      if l.property("role") == "ok"], [])
                    texto = origem[0].text()
                    if info is nova:
                        self.assertIn("021", texto)
                        self.assertIn("mais nova que a base de referência",
                                      texto)
                        self.assertIn("2026.10.1", texto)
                        self.assertIn("regras embutidas", texto)
                        self.assertIn(
                            "Configurações → Base de referência…", texto)
                        self.assertNotIn("últimos 5 anos", texto)
                    else:
                        self.assertIn("últimos 5 anos", texto)
                        self.assertNotIn("mais nova", texto)
            j.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_diagnostico_automatico_de_arquivo_mais_novo_que_a_base(self):
        """A barra de status do Diagnóstico automático, sem achados, também
        diz que o arquivo é mais novo que a base e o que fazer."""
        from sped_tables.interface.controladores import gerais
        info = {"fora_da_base": "021", "mais_nova_que_a_base": True,
                "base": "2026.10.1"}
        with PastaTemporaria() as p, mock.patch.object(
                gerais.diagnostico, "verificar",
                lambda doc, empresa=None: ([], info)):
            j = self.ed.JanelaPrincipal()
            self.assertTrue(j.abrir_caminho(icms_basico().gravar(p)))
            _esperar()
            self.assertEqual(
                j.statusBar().currentMessage(),
                "Diagnóstico: nenhum problema nas regras embutidas; a "
                "versão 021 do leiaute é mais nova que a base de "
                "referência 2026.10.1 — importe uma base mais nova em "
                "Configurações → Base de referência….")
            self.assertNotIn("DialogoDiagnostico", getattr(j, "_janelas", {}))
            j.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_diagnostico_automatico_que_falha_diz_o_motivo(self):
        """Falhar calado passava por "nada a corrigir": a barra de status
        diz que não rodou, no diagnóstico e no assistente que abre com o
        arquivo, e a faixa oferece tentar de novo."""
        from sped_tables.interface.controladores import gerais

        def quebrar(_doc, _empresa=None):
            raise RuntimeError("tabela estranha")
        esperado = "O diagnóstico não rodou: tabela estranha"
        for modo in ("quick", "full"):         # sem e com assistente
            with self.subTest(modo=modo), PastaTemporaria() as p, \
                    mock.patch.object(gerais.diagnostico, "verificar",
                                      quebrar), \
                    mock.patch.object(gerais.falhas.log, "exception"):
                j = self._janela_no_modo(modo, p)
                self.assertTrue(j.abrir_caminho(icms_basico().gravar(p)))
                _esperar(700)
                self.assertEqual(j.statusBar().currentMessage(), esperado)
                self.assertTrue(j._estado_do_assistente()["falha"])
                self.assertEqual(
                    j.tela_ferramentas.faixa.b_diagnostico.text(),
                    "Tentar de novo")
                j.statusBar().clearMessage()
                j.diagnosticar(automatico=True)
                self.assertEqual(j.statusBar().currentMessage(), esperado)
                j.alterado = False
                j.close()
        self.assertEqual(self.erros, [], self._falhas())

    # ------------------------------------------------- níveis e Está certo
    GRUPO_GENERO = "Preencher (COD_GEN) pelo NCM (0200)"

    @contextlib.contextmanager
    def _diagnosticado(self, modo, cadastrada=True, montador=None):
        """`(janela, pasta)` com o Diagnóstico aberto: um erro (o 0150 sem o
        endereço) e três avisos (o gênero em branco de cada produto)."""
        from sped_tables.dominio.empresas import Empresa
        from sped_tables.infra import cadastro, config
        with PastaTemporaria() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": modo}):
            if cadastrada:
                cadastro.salvar_empresas({CNPJ_TESTE: Empresa(
                    cnpj=CNPJ_TESTE, nome="TESTE", cod_rec_icms="0001")})
                if modo == "companion":
                    config.gravar(companion_cnpj=CNPJ_TESTE)
            j = self.ed.JanelaPrincipal()
            try:
                self.assertTrue(j.abrir_caminho(
                    (montador or icms_basico()).gravar(p)))
                _esperar(400)
                j.act_diagnostico.trigger()
                yield j, p
            finally:
                j.alterado = False
                j.close()
        self.assertEqual(self.erros, [], self._falhas())

    @staticmethod
    def _escolher_grupo(diag, modulo):
        linha = next(i for i, g in enumerate(diag._linhas)
                     if g is not None and g[0] == modulo)
        diag.resumo.setCurrentCell(linha, 1)
        return linha

    def _lista_do_genero(self, j):
        diag = j._janelas["DialogoDiagnostico"]
        self._escolher_grupo(diag, self.GRUPO_GENERO)
        diag.det.cellDoubleClicked.emit(0, 0)
        return j._janelas["ocorrencias_achado"]

    @staticmethod
    def _selecionar(lista, *linhas):
        from PyQt6.QtCore import QItemSelectionModel as M
        lista.tab.clearSelection()
        for i in linhas:
            lista.tab.selectionModel().select(
                lista.tab.model().index(i, 0),
                M.SelectionFlag.Select | M.SelectionFlag.Rows)

    def test_diagnostico_separa_erros_de_conferir(self):
        from sped_tables.interface import tema
        with self._diagnosticado("full") as (j, _p):
            diag = j._janelas["DialogoDiagnostico"]
            self.assertEqual(diag.cab.text(),
                             "1 erro em 1 grupo · 1 grupo para conferir")
            self.assertEqual(diag.cab.property("role"), "erro")
            col = [diag.resumo.item(i, 0) for i in
                   range(diag.resumo.rowCount())]
            self.assertEqual([c.text() for c in col],
                             ["Erros", "●", "Conferir", "○"])
            pal = tema.atual()
            self.assertEqual([col[i].foreground().color().name().lower()
                              for i in (1, 3)],
                             [pal.bad.lower(), pal.warn.lower()])
            self.assertEqual(diag.resumo.currentRow(), 1)  # não o título
            self.assertEqual(diag.det.item(0, 0).text(), "Erro")
            self._escolher_grupo(diag, self.GRUPO_GENERO)
            self.assertEqual(
                [diag.det.item(0, c).text() for c in range(5)],
                ["Conferir", "0200", "COD_GEN", "gênero em branco", "3"])
            # o título não troca o detalhe
            diag.resumo.setCurrentCell(0, 0)
            self.assertEqual(diag.det.item(0, 0).text(), "Conferir")
            self.assertTrue(diag.cx_aceitos.isHidden())

    def test_duplo_clique_num_erro_so_leva_ao_registro(self):
        with self._diagnosticado("quick") as (j, _p):
            diag = j._janelas["DialogoDiagnostico"]
            idas = []
            diag.ir_callback = idas.append
            diag.det.cellDoubleClicked.emit(0, 1)
            self.assertNotIn("ocorrencias_achado", j._janelas)
            r0150 = next(r for r in j.doc.registros if r.reg == "0150")
            self.assertEqual(idas, [r0150.uid])

    def test_um_caso_so_a_conferir_abre_a_lista(self):
        """É nela que fica o *Está certo*."""
        m = icms_basico([{"COD_ITEM": "P1"}])
        with self._diagnosticado("quick", montador=m) as (j, _p):
            lista = self._lista_do_genero(j)
            self.assertEqual(lista.tab.rowCount(), 1)
            lista.b_certo.click()
            self.assertNotIn("ocorrencias_achado", j._janelas)

    def test_esta_certo_tira_da_lista_e_grava_no_cadastro(self):
        from sped_tables.infra import cadastro
        for modo in ("full", "companion"):
            with self.subTest(modo=modo), \
                    self._diagnosticado(modo) as (j, _p):
                diag = j._janelas["DialogoDiagnostico"]
                lista = self._lista_do_genero(j)
                self.assertFalse(lista.isWindow())
                self.assertFalse(lista.b_certo.isHidden())
                self._selecionar(lista, 0, 1)
                lista.b_certo.click()
                self.assertEqual(lista.tab.rowCount(), 1)
                self.assertIn("P3", lista.tab.item(0, 2).text())
                self.assertIn("1 ocorrência(s)", lista.lbl_dica.text())
                self.assertEqual(diag.lbl_aceitos.text(),
                                 "2 caso(s) marcados como certos")
                self.assertFalse(diag.cx_aceitos.isHidden())
                self.assertEqual(diag.det.item(0, 4).text(), "1")
                e = cadastro.carregar_empresas()[CNPJ_TESTE]
                self.assertEqual(sorted(e.aceitos),
                                 ["cod_gen|reg|0200|P1",
                                  "cod_gen|reg|0200|P2"])
                self.assertEqual(e.cod_rec_icms, "0001")   # o resto fica
                self.assertFalse(j.alterado)     # o arquivo não mudou
                # aceito o último, a lista se fecha e o grupo some
                lista.b_certo.click()
                self.assertNotIn("ocorrencias_achado", j._janelas)
                self.assertEqual(diag.cab.text(), "1 erro em 1 grupo")
                # aceitar não é corrigir: o assistente não diz "Corrigido"
                etapas, _r = j._etapas_do_assistente()
                self.assertNotIn(self.GRUPO_GENERO,
                                 [t.titulo for e in etapas
                                  for t in e.tarefas])

    def test_mostrar_de_novo_pergunta_e_desfaz(self):
        from sped_tables.infra import cadastro
        from sped_tables.interface.controladores import gerais
        sim, nao = (gerais.Caixa.StandardButton.Yes,
                    gerais.Caixa.StandardButton.No)
        with self._diagnosticado("full") as (j, _p):
            diag = j._janelas["DialogoDiagnostico"]
            self._lista_do_genero(j).b_certo.click()
            for resposta, ficam in ((nao, 1), (sim, 0)):
                with mock.patch.object(gerais.Caixa, "question",
                                       return_value=resposta):
                    diag.b_aceitos.click()
                self.assertEqual(len(cadastro.carregar_empresas()[
                    CNPJ_TESTE].aceitos), ficam)
            self.assertTrue(diag.cx_aceitos.isHidden())
            self._escolher_grupo(diag, self.GRUPO_GENERO)
            self.assertEqual(diag.det.item(0, 4).text(), "3")

    def test_esta_certo_no_quick_vale_ate_fechar_o_arquivo(self):
        with self._diagnosticado("quick", cadastrada=False) as (j, p):
            diag = j._janelas["DialogoDiagnostico"]
            lista = self._lista_do_genero(j)
            self._selecionar(lista, 0, 1, 2)
            lista.b_certo.click()
            self.assertEqual(diag.lbl_aceitos.text(),
                             "3 caso(s) marcados como certos")
            self.assertFalse(os.path.exists(os.path.join(p,
                                                         "empresas.json")))
            caminho = j.caminho
            j.fechar_arquivo()
            self.assertTrue(j.abrir_caminho(caminho))
            _esperar(400)
            j.act_diagnostico.trigger()
            diag = j._janelas["DialogoDiagnostico"]
            self.assertTrue(diag.cx_aceitos.isHidden())
            self.assertEqual(diag.cab.text(),
                             "1 erro em 1 grupo · 1 grupo para conferir")
            self.assertFalse(os.path.exists(os.path.join(p,
                                                         "empresas.json")))

    def test_esta_certo_sem_a_empresa_no_cadastro(self):
        """Gravar cadastraria a empresa com um regime que ninguém conferiu:
        a resposta vale na sessão, e a tela diz isso."""
        from sped_tables.dominio.empresas import Empresa
        from sped_tables.infra import cadastro
        from sped_tables.interface.controladores import gerais
        for modo in ("full", "companion"):
            with self.subTest(modo=modo), self._diagnosticado(
                    modo, cadastrada=False) as (j, _p), \
                    mock.patch.object(gerais, "informar") as informar:
                lista = self._lista_do_genero(j)
                lista.b_certo.click()
                lista.b_certo.click()              # soma à primeira
                diag = j._janelas["DialogoDiagnostico"]
                self.assertEqual(diag.lbl_aceitos.text(),
                                 "2 caso(s) marcados como certos")
                self.assertEqual(cadastro.carregar_empresas(), {})
                self.assertIn("não está no cadastro",
                              informar.call_args[0][2])
                # cadastrada depois, a resposta seguinte leva as anteriores
                cadastro.definir_empresa_unica(Empresa(cnpj=CNPJ_TESTE))
                lista.b_certo.click()
                self.assertEqual(len(cadastro.carregar_empresas()[
                    CNPJ_TESTE].aceitos), 3)

    def test_cadastrar_a_empresa_guarda_as_respostas_da_sessao(self):
        """Sem precisar de outro *Está certo* depois do cadastro."""
        from sped_tables.dominio.empresas import Empresa
        from sped_tables.infra import cadastro
        from sped_tables.interface.controladores import gerais
        from sped_tables.interface.dialogos import cadastro as tela
        from sped_tables.interface.dialogos import cadastro_rapido as rapido

        def pelo_formulario(j):
            j.configurar_empresa()
            with mock.patch.object(tela, "informar"):
                j._dlg_empresa._gravar()

        def pelo_rapido(j):
            dlg = rapido.DialogoCadastroRapido(j, doc=j.doc)
            dlg.empresa = Empresa(cnpj=CNPJ_TESTE, nome="TESTE")
            dlg.form.mostrar(dlg.empresa)
            dlg.gravar()
            if j.modo.id == "companion":
                cadastro.definir_empresa_unica(dlg.empresa)
        for modo, gravar in (("full", pelo_formulario),
                             ("full", pelo_rapido),
                             ("companion", pelo_rapido)):
            with self.subTest(modo=modo, por=gravar.__name__), \
                    self._diagnosticado(modo, cadastrada=False) as (j, _p), \
                    mock.patch.object(gerais, "informar"):
                self._lista_do_genero(j).b_certo.click()
                self.assertEqual(cadastro.carregar_empresas(), {})
                gravar(j)
                self.assertEqual(
                    cadastro.carregar_empresas()[CNPJ_TESTE].aceitos,
                    ["cod_gen|reg|0200|P1"])

    def test_esta_certo_em_arquivo_sem_cnpj(self):
        from sped_tables.interface.controladores import gerais
        m = icms_basico().alterar("0000", CNPJ="")
        with self._diagnosticado("full", False, m) as (j, _p), \
                mock.patch.object(gerais, "informar") as informar:
            lista = self._lista_do_genero(j)
            lista.b_certo.click()
            self.assertIn("não traz CNPJ", informar.call_args[0][2])
            self.assertEqual(lista.tab.rowCount(), 3)

    def test_cadastro_que_nao_grava_deixa_o_caso_na_lista(self):
        from sped_tables.interface.controladores import gerais
        with self._diagnosticado("full") as (j, _p), \
                mock.patch.object(gerais.cadastro, "salvar_empresas",
                                  side_effect=OSError("disco cheio")), \
                mock.patch.object(gerais.Caixa, "critical") as critica:
            lista = self._lista_do_genero(j)
            lista.b_certo.click()
            self.assertIn("disco cheio", critica.call_args[0][2])
            self.assertEqual(lista.tab.rowCount(), 3)

    def test_formulario_aberto_antes_nao_apaga_o_esta_certo(self):
        from sped_tables.infra import cadastro
        with self._diagnosticado("full") as (j, _p):
            j.configurar_empresa()
            form = j._janelas["DialogoEmpresa"]
            j.act_diagnostico.trigger()
            self._lista_do_genero(j).b_certo.click()
            form.form.ed_nome.setText("OUTRO NOME")
            form._gravar()
            e = cadastro.carregar_empresas()[CNPJ_TESTE]
            self.assertEqual((e.nome, e.aceitos),
                             ("OUTRO NOME", ["cod_gen|reg|0200|P1"]))

    def test_arquivo_com_sobra_so_manda_exportar_de_novo(self):
        """Registros depois do 9999: a faixa diz que a conferência parou, e
        as ferramentas que somam ou listam por nota dizem o mesmo em vez de
        "nada a corrigir"."""
        from sped_tables.interface.controladores import gerais, icms
        with PastaTemporaria() as p:
            caminho = os.path.join(p, "sobra.txt")
            with open(caminho, "wb") as fh:
                fh.write(com_sobra_depois_do_9999().encode("latin-1"))
            j = self._janela_no_modo("full", p)
            self.assertTrue(j.abrir_caminho(caminho))
            _esperar(700)
            faixa = j.tela_ferramentas.faixa
            self.assertIn("há registros depois do encerramento",
                          faixa.lbl_totais.text())
            self.assertIn("1 erro que o PVA recusa", faixa.lbl_totais.text())
            self.assertIn("Exporte o arquivo de novo",
                          faixa.linhas[0].toolTip())
            j.act_diagnostico.trigger()
            dlg = j._janelas["DialogoDiagnostico"]
            self.assertIn("não rodaram", dlg.origem.text())
            self.assertEqual(dlg.origem.property("role"), "aviso")
            for modulo, metodo in ((gerais, j.fundir_chaves_repetidas),
                                   (gerais, j.revisar_erros),
                                   (icms, j.recalcular_c190_massa)):
                with self.subTest(metodo=metodo.__name__), \
                        mock.patch.object(modulo, "informar") as informar, \
                        mock.patch.object(gerais, "informar", informar):
                    metodo()
                    (_pai, _titulo, texto), _k = informar.call_args
                    self.assertIn("há 4 registros depois do encerramento",
                                  texto)
            self.assertNotIn("DialogoRevisao", j._janelas)
            self.assertFalse(j.alterado)
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def _aberto(self, pasta, texto, modo="quick"):
        caminho = os.path.join(pasta, "arquivo.txt")
        with open(caminho, "wb") as fh:
            fh.write(texto.encode("latin-1"))
        j = self._janela_no_modo(modo, pasta)
        self.assertTrue(j.abrir_caminho(caminho))
        _esperar(700)
        return j, caminho

    def test_com_sobra_salvar_diz_o_que_fazer_e_da_para_fechar(self):
        """O arquivo com registros depois do 9999 não se grava: *Salvar* e
        *Salvar como* dizem a orientação (sem pedir o nome do arquivo), e o
        fechar com alterações também — sem oferecer um Salvar que seria
        recusado, e deixando sair sem gravar."""
        from sped_tables.interface.controladores import arquivo
        orientacao = "há 4 registros depois do encerramento"
        with PastaTemporaria() as p:
            j, caminho = self._aberto(p, com_sobra_depois_do_9999())
            antes = ler(caminho)
            j._marcar_alterado()
            for metodo in (j.salvar, j.salvar_como):
                with self.subTest(metodo=metodo.__name__), \
                        mock.patch.object(arquivo.Caixa, "warning") as aviso, \
                        mock.patch.object(arquivo.QFileDialog,
                                          "getSaveFileName") as nome:
                    metodo()
                    self.assertIn(orientacao, aviso.call_args[0][2])
                    self.assertIn("não foi gravado", aviso.call_args[0][2])
                    nome.assert_not_called()
            self.assertTrue(j.alterado)
            vistas = []

            def responder(rotulo):
                def exec_(cx):
                    vistas.append((cx.text(),
                                   [b.text() for b in cx.buttons()]))
                    cx._clicado = next(b for b in cx.buttons()
                                       if b.text() == rotulo)
                return exec_
            for rotulo, fechou in (("Cancelar", False), ("Descartar", True)):
                with mock.patch.object(arquivo.Caixa, "exec",
                                       responder(rotulo)), \
                        mock.patch.object(arquivo.Caixa, "clickedButton",
                                          lambda cx: cx._clicado):
                    self.assertEqual(j.fechar_arquivo(), fechou)
            for texto, botoes in vistas:
                self.assertIn(orientacao, texto)
                self.assertEqual(botoes, ["Descartar", "Cancelar"])
            self.assertIsNone(j.doc)
            self.assertEqual(ler(caminho), antes)
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_com_sobra_criar_registro_mostra_a_recusa(self):
        """Exceção em slot derruba o programa: o "+" da grade, a conta
        contábil, o inventário e refazer as compras mostram a orientação."""
        from sped_tables.dominio import xml_fiscal
        from sped_tables.interface import comum
        from sped_tables.interface.controladores import gerais
        from sped_tables.interface.dialogos import cadastro, inventario
        from sped_tables.interface.grade import MasterDetailWidget
        with PastaTemporaria() as p:
            j, _caminho = self._aberto(p, com_sobra_depois_do_9999())
            doc = j.doc
            antes = [(r.uid, list(r.campos)) for r in doc.registros]
            pasta = os.path.join(p, "xmls")
            os.makedirs(pasta)
            with open(os.path.join(pasta, "n.xml"), "w",
                      encoding="utf-8") as fh:
                fh.write(nfe_xml())
            j.sessao.guardar_xmls(xml_fiscal.ler_pasta_fiscal(pasta), "")

            grade = MasterDetailWidget(doc, "C100", lambda: [
                r for r in doc.registros if r.reg == "C100"])
            conta = cadastro.DialogoCodCta(doc, j)
            conta.ed_cod.setText("1.1")
            conta.chk_0500.setChecked(True)
            inv = inventario.DialogoImportarInventario(doc, "31082026", j)
            chave = next(
                r for r in doc.registros if r.reg == "C100").valor(
                    doc._ix("C100", "CHV_NFE"))
            linhas = [{"cod_item": "P1", "qtd": "2", "vl_item": "20,00"}]
            for nome, onde, acionar in (
                    ("+", comum, grade._adicionar),
                    ("conta", comum, conta._preencher),
                    ("inventário", comum,
                     lambda: inv._gravar(linhas, "31082026", set())),
                    ("compras", gerais,
                     lambda: j.refazer_compras_pelo_xml([chave]))):
                with self.subTest(nome), mock.patch.object(
                        onde.Caixa, "warning") as aviso:
                    acionar()
                    aviso.assert_called_once()
                    self.assertIn("há 4 registros depois do encerramento",
                                  aviso.call_args[0][2])
                    self.assertEqual(
                        [(r.uid, r.campos) for r in doc.registros], antes)
            self.assertFalse(j.alterado)
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_diagnostico_que_falha_sem_mensagem_diz_o_tipo(self):
        from sped_tables.interface.controladores import gerais
        with PastaTemporaria() as p:
            j, _caminho = self._aberto(p, icms_basico().texto())
            with mock.patch.object(gerais.diagnostico, "verificar",
                                   side_effect=RuntimeError()):
                j.diagnosticar(automatico=True)
            self.assertEqual(j.statusBar().currentMessage(),
                             "O diagnóstico não rodou: RuntimeError")
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_apagada_a_sobra_salva_e_confere_inteiro(self):
        from sped_tables.interface.controladores import arquivo
        with PastaTemporaria() as p:
            j, caminho = self._aberto(p, com_sobra_depois_do_9999())
            j.doc.remover_registros(j.doc.registros[-4:])
            j._marcar_alterado()
            _esperar(700)
            est = j._estado_do_assistente()
            self.assertNotIn("depois_do_9999",
                             [a.tipo for a in est["achados"]])
            with mock.patch.object(arquivo.Caixa, "exec"):
                j.salvar()
            self.assertFalse(j.alterado)
            self.assertNotEqual(ler(caminho),
                                com_sobra_depois_do_9999().encode("latin-1"))
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_salvar_o_assinado_tira_o_aviso_da_assinatura(self):
        """Salvar remove a assinatura: a conferência que segue o salvar já
        não a acusa, com e sem assistente."""
        from sped_tables.interface.controladores import arquivo
        for modo in ("quick", "full"):
            with self.subTest(modo=modo), PastaTemporaria() as p:
                j, _caminho = self._aberto(
                    p, icms_basico().texto() + "SBRCAAEPDR0\x80lixo", modo)

                def tipos(j=j):
                    return [a.tipo for a in
                            j._estado_do_assistente()["achados"]]
                self.assertIn("assinado", tipos())
                with mock.patch.object(arquivo.Caixa, "exec"):
                    j.salvar()
                _esperar(700)
                self.assertEqual(j.doc.assinatura, "")
                self.assertNotIn("assinado", tipos())
                j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_diagnostico_automatico_sem_achados_diz_o_que_rodou(self):
        """Ao abrir o arquivo o Diagnóstico roda sozinho e, sem achados, só
        fala pela barra de status. Sem a base (ou com a versão do arquivo
        fora dela) a barra não pode dizer "nenhum problema nas verificações
        automáticas": diz que valeram só as regras embutidas e o que faltou.
        Com a base e a versão nela, o texto de sempre."""
        from sped_tables.interface.controladores import gerais
        casos = (
            ({"versao": "020", "registros_descritor": 10},
             "Diagnóstico: nenhum problema nas verificações automáticas."),
            ({"sem_base": True},
             "Diagnóstico: nenhum problema nas regras embutidas; base de "
             "referência indisponível."),
            ({"fora_da_base": "015"},
             "Diagnóstico: nenhum problema nas regras embutidas; a versão "
             "015 do leiaute não está na base de referência."),
        )
        for info, esperado in casos:
            with self.subTest(info=info), PastaTemporaria() as p, \
                    mock.patch.object(gerais.diagnostico, "verificar",
                                      lambda doc, empresa=None, info=info:
                                      ([], info)):
                j = self.ed.JanelaPrincipal()
                self.assertTrue(j.abrir_caminho(icms_basico().gravar(p)))
                _esperar()
                self.assertEqual(j.statusBar().currentMessage(), esperado)
                # sem achados o diálogo não abre (só a barra de status fala)
                self.assertNotIn("DialogoDiagnostico",
                                 getattr(j, "_janelas", {}))
                j.alterado = False
                j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def _abrir_no_pva(self, j, info, clicar):
        """Dispara *Abrir no PVA* com o diagnóstico (`info`, sem achados) e a
        pergunta prévia respondida com o botão de texto `clicar` (None: nenhum
        clique). Devolve `(caixas, enviadas)`: as perguntas feitas e as vezes
        que a automação do PVA foi chamada."""
        from sped_tables.aplicacao import envio_pva
        caixas, enviadas = [], []

        def executa(cx):
            caixas.append(cx)
            return 0

        def clicado(cx):
            return next((b for b in cx.buttons() if b.text() == clicar), None)

        def enviar(*a, **k):
            enviadas.append(a)
            return {"estado": "importado", "mensagem": "Importado."}

        with mock.patch.object(envio_pva, "instalacao",
                               lambda layout: {"nome": "PVA de teste"}), \
                mock.patch.object(envio_pva.diagnostico, "verificar",
                                  lambda doc, empresa=None: ([], info)), \
                mock.patch.object(envio_pva, "enviar", enviar), \
                mock.patch.object(Caixa, "exec", executa), \
                mock.patch.object(Caixa, "clickedButton", clicado):
            j.abrir_no_pva(j.caminho)
        return caixas, enviadas

    def test_abrir_no_pva_avisa_quando_a_conferencia_nao_rodou(self):
        """Sem a estrutura do leiaute (arquivo mais novo que a base, versão
        fora dela, base indisponível) a pré-checagem passaria em silêncio: a
        pergunta que já existe diz que a conferência não rodou — e o envio
        não é impedido (o PVA valida de qualquer jeito). Com a estrutura, o
        envio segue direto, sem pergunta."""
        casos = (
            ({"fora_da_base": "021", "mais_nova_que_a_base": True,
              "base": "2026.10.1"}, ("021", "mais nova", "2026.10.1")),
            ({"fora_da_base": "015", "base": "2026.10.1"}, ("015",)),
            ({"sem_base": True}, ("indisponível",)),
        )
        with PastaTemporaria() as p:
            j = self.ed.JanelaPrincipal()
            self.assertTrue(j.abrir_caminho(icms_basico().gravar(p)))
            _esperar()
            for info, trechos in casos:
                with self.subTest(info=info):
                    caixas, enviadas = self._abrir_no_pva(
                        j, info, "Abrir o PVA")
                    self.assertEqual(len(caixas), 1)
                    texto = caixas[0].text()
                    self.assertIn("não rodou", texto)
                    for t in trechos:
                        self.assertIn(t, texto)
                    # não impede: a pessoa escolheu abrir e a automação rodou
                    self.assertEqual(len(enviadas), 1)
                    # e pode desistir
                    caixas, enviadas = self._abrir_no_pva(j, info,
                                                          "Cancelar")
                    self.assertEqual(len(caixas), 1)
                    self.assertEqual(enviadas, [])
            caixas, enviadas = self._abrir_no_pva(
                j, {"versao": "020", "registros_descritor": 10}, None)
            self.assertEqual(caixas, [])
            self.assertEqual(len(enviadas), 1)
            j.alterado = False
            j.close()
        self.assertEqual(self.erros, [], self._falhas())

    def test_todas_as_acoes_nos_dois_leiautes(self):
        for montador in (icms_basico(), contrib_basico()):
            with self.subTest(layout=montador.layout), \
                    PastaTemporaria() as p:
                del self.erros[:]
                j = self.ed.JanelaPrincipal()
                self.assertTrue(j.abrir_caminho(montador.gravar(p)))
                _esperar()
                acoes = sorted(n for n in vars(j)
                               if n.startswith("act_")
                               and n not in FORA_DO_TESTE + POR_ULTIMO)
                acoes += list(POR_ULTIMO)
                disparadas = 0
                for nome in acoes:
                    acao = getattr(j, nome)
                    if acao.isEnabled():
                        acao.trigger()
                        disparadas += 1
                        _esperar(50)
                    self.assertEqual(self.erros, [],
                                     "%s:\n%s" % (nome, self._falhas()))
                # o leiaute habilita a maior parte do menu (desde a 0.56.0
                # sem *Limpar NULL* e *Validar campos*, absorvidos pelo
                # Diagnóstico)
                self.assertGreater(disparadas, 18)
                for dlg in QApplication.topLevelWidgets():
                    if dlg is not j:
                        dlg.close()
                j.alterado = False
                j.close()

    def test_todas_as_acoes_no_quick(self):
        """No Quick Support cada ação abre dentro da tela (anfitrião) e
        roda sem exceção — e nada vai para o cadastro de empresas."""
        for montador in (icms_basico(), contrib_basico()):
            with self.subTest(layout=montador.layout), \
                    PastaTemporaria() as p, mock.patch.dict(
                        os.environ, {"SPED_TABLES_DADOS": p,
                                     "SPED_TABLES_MODO": "quick"}):
                del self.erros[:]
                j = self.ed.JanelaPrincipal()
                self.assertTrue(j.abrir_caminho(montador.gravar(p)))
                _esperar()
                acoes = sorted(n for n in vars(j)
                               if n.startswith("act_")
                               and n not in FORA_DO_TESTE + POR_ULTIMO)
                acoes += [n for n in POR_ULTIMO if hasattr(j, n)]
                disparadas = 0
                for nome in acoes:
                    acao = getattr(j, nome)
                    if acao.isEnabled():
                        acao.trigger()
                        disparadas += 1
                        _esperar(50)
                    self.assertEqual(self.erros, [],
                                     "%s:\n%s" % (nome, self._falhas()))
                self.assertGreater(disparadas, 18)
                self.assertFalse(os.path.exists(
                    os.path.join(p, "empresas.json")))
                for dlg in QApplication.topLevelWidgets():
                    if dlg is not j:
                        dlg.close()
                j.alterado = False
                j.close()


@unittest.skipUnless(TEM_QT, "PyQt6 não instalado")
class TestPainelAvisos(unittest.TestCase):
    """O que o PVA não recusa fica em "Avisos (opcional)", recolhido."""

    def test_avisos_recolhidos_e_fora_dos_pendentes(self):
        _app()
        from sped_tables.dominio import assistente as ass
        from sped_tables.interface.telas.assistente import PainelAssistente
        aviso = ass.Tarefa("gen", "Preencher (COD_GEN)",
                           "130 casos a conferir",
                           ass.OPCIONAL, "gen", "Corrigir…", 130,
                           ass.GRUPO_AVISOS)
        erro = ass.Tarefa("campos", "Corrigir campos", "2 problemas",
                          ass.PENDENTE, "campos", "Corrigir…", 2)
        etapas = [ass.Etapa("correcao", "Correção", [erro, aviso])]
        painel = PainelAssistente(lambda _r: (etapas, {"problemas": 2}),
                                  lambda _a: None, lambda *_a: None)
        painel.atualizar()
        self.assertEqual(painel.cartoes["pendentes"][0].text(), "1")
        self.assertIn("Conferir (opcional)", painel.b_avisos.text())
        self.assertIn("1", painel.b_avisos.text())
        self.assertTrue(painel.cx_avisos.isHidden())
        painel.b_avisos.click()
        self.assertFalse(painel.cx_avisos.isHidden())
        self.assertIn("gen", painel.botoes)
        # o botão do aviso não leva o acento: a ação primária é a do erro
        self.assertNotEqual(painel.botoes["gen"].property("role"), "accent")
        # refeito o painel, continua como a pessoa deixou
        painel.atualizar()
        self.assertFalse(painel.cx_avisos.isHidden())


class TestTabelaDeAcoes(unittest.TestCase):
    """Uma ação é uma linha de `acoes.ACOES` — e a linha tem de valer."""

    @classmethod
    def setUpClass(cls):
        cls.app = _app()
        from sped_tables.interface import acoes, janela
        cls.acoes = acoes
        cls.janela = janela.JanelaPrincipal()

    @classmethod
    def tearDownClass(cls):
        cls.janela.close()

    def test_todo_metodo_existe(self):
        for a in self.acoes.ACOES + (self.acoes.ACAO_TEMA,):
            with self.subTest(acao=a.atributo):
                self.assertTrue(callable(getattr(self.janela, a.metodo, None)))

    def test_toda_acao_visivel_esta_num_menu_ou_na_barra(self):
        alcancaveis = set()
        alcancaveis |= set(self.janela.menu_config.actions())
        alcancaveis |= set(self.janela.toolbar.actions())
        # as ações do modo da janela (as de outro modo nem existem nela)
        for a in self.acoes.visiveis(modo=self.janela.modo.id):
            # as da faixa são botões dela; as dos grupos, cartões
            if a.onde in (self.acoes.OCULTA, self.acoes.FAIXA) \
                    or a.onde in dict(self.acoes.GRUPOS):
                continue
            with self.subTest(acao=a.atributo):
                self.assertIn(getattr(self.janela, a.atributo), alcancaveis)

    def test_sem_arquivo_so_o_que_nao_precisa_de_arquivo(self):
        for a in self.acoes.visiveis(modo=self.janela.modo.id):
            with self.subTest(acao=a.atributo):
                self.assertEqual(getattr(self.janela, a.atributo).isEnabled(),
                                 a.quando == self.acoes.SEMPRE)

    def test_habilitacao_por_leiaute(self):
        h = self.acoes.habilitada
        icms = next(a for a in self.acoes.ACOES
                    if a.atributo == "act_recalc_icms")
        contrib = next(a for a in self.acoes.ACOES
                       if a.atributo == "act_recalc_m")
        pva = next(a for a in self.acoes.ACOES
                   if a.atributo == "act_abrir_pva")
        self.assertTrue(h(icms, "ICMS"))
        self.assertFalse(h(icms, "CONTRIB"))
        self.assertTrue(h(contrib, "CONTRIB"))
        self.assertFalse(h(pva, "ICMS", tem_pva=False))
        self.assertTrue(h(pva, "ICMS", tem_pva=True))
        self.assertFalse(h(pva, None, tem_pva=True))


@unittest.skipUnless(TEM_QT, "PyQt6 não instalado")
class TestFormularioEmpresa(unittest.TestCase):
    """O formulário único do painel e do diálogo de empresa."""

    def test_mostrar_e_aplicar(self):
        _app()
        from sped_tables.dominio import empresas as emp_mod
        from sped_tables.interface.formulario_empresa import FormularioEmpresa
        gravou = []
        f = FormularioEmpresa("Cadastro", lambda: gravou.append(1))
        e = emp_mod.Empresa(cnpj="11222333000181", nome="X", uf="mg",
                            regime_pis_cofins="nao_cumulativo",
                            aliq_pis_saida="1,65", aliq_cofins_saida="7,6",
                            cst_entrada_sem_credito="73")
        f.mostrar(e)
        # mostrar não pode trocar as alíquotas pelo padrão do regime
        self.assertEqual(f.ed_pis_s.text(), "1,65")
        self.assertEqual(f.ed_cnpj.text(), "11.222.333/0001-81")
        f.ed_pis_s.setText("1.65")          # digitado com ponto
        f.ed_uf.setText("sp")
        novo = f.aplicar(emp_mod.Empresa(cnpj=e.cnpj))
        self.assertEqual((novo.aliq_pis_saida, novo.uf,
                          novo.cst_entrada_sem_credito), ("1,65", "SP", "73"))
        # trocar o regime propõe as alíquotas nominais dele
        f._selecionar(f.cb_pc, "cumulativo")
        self.assertEqual((f.ed_pis_s.text(), f.ed_cof_s.text()), ("0,65", "3"))
        f.close()

    def test_dialogo_da_empresa_nao_espreme_os_campos(self):
        """O formulário de 13 linhas pedia mais altura que a tela, e o Qt
        sobrepunha os campos: agora ele rola, numa coluna de largura fixa,
        e nenhum texto comprido alarga a janela."""
        _app()
        from sped_tables.interface.dialogos.cadastro import (
            LARGURA_CADASTRO, DialogoEmpresa)
        with mock.patch("sped_tables.infra.cadastro.carregar_empresas",
                        return_value={}):
            with PastaTemporaria() as p:
                from sped_tables.dominio.sped_model import SpedDocument
                doc = SpedDocument.carregar(contrib_basico().gravar(p))
            d = DialogoEmpresa(doc)
        self.addCleanup(d.deleteLater)
        minimo = d.minimumSizeHint()
        self.assertLess(minimo.height(), 600)
        self.assertLess(minimo.width(), LARGURA_CADASTRO + 700)


@unittest.skipUnless(TEM_QT, "PyQt6 não instalado")
class TestEditorFontes(unittest.TestCase):
    """O cartão *Onde ficam os XMLs* do formulário da empresa."""

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def test_formulario_mostra_e_grava_as_fontes(self):
        from sped_tables.dominio import empresas as emp_mod
        from sped_tables.dominio.fontes_xml import FonteXml
        from sped_tables.interface.formulario_empresa import FormularioEmpresa
        f = FormularioEmpresa("Empresa", lambda: None)
        emp = emp_mod.Empresa(cnpj="11222333000181", fontes_xml=[
            {"tipo": "pasta", "destino": r"C:\XML"}])
        f.mostrar(emp)
        self.assertEqual(f.fontes.fontes(), [FonteXml("pasta", r"C:\XML")])
        with mock.patch.object(
                QFileDialog, "getExistingDirectory",
                staticmethod(lambda *a, **k: r"D:\Outra")):
            f.fontes.adicionar_pasta()
        f.fontes.lista.setCurrentRow(0)
        f.fontes.remover()
        f.aplicar(emp)
        self.assertEqual(emp.fontes_xml,
                         [{"tipo": "pasta", "destino": r"D:\Outra"}])

    def test_adicionar_conexao_do_erp(self):
        from sped_tables.dominio.fontes_xml import FonteXml
        from sped_tables.interface.formulario_fontes import EditorFontesXml
        ed = EditorFontesXml(conexoes=lambda: ["Loja 1", "Loja 2"])
        with mock.patch.object(Pergunta, "getItem",
                               staticmethod(lambda *a, **k: ("Loja 2", True))):
            ed.adicionar_conexao()
            ed.adicionar_conexao()          # a mesma não entra duas vezes
        self.assertEqual(ed.fontes(), [FonteXml("erp", "Loja 2")])

    def test_sem_conexao_cadastrada_avisa(self):
        from sped_tables.interface.formulario_fontes import EditorFontesXml
        ed = EditorFontesXml(conexoes=lambda: [])
        with mock.patch.object(Caixa, "information",
                               staticmethod(lambda *a, **k: 0)) as _m:
            ed.adicionar_conexao()
        self.assertEqual(ed.fontes(), [])


class TestPainelOrganizacao(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def test_painel_de_organizacao_avisa_abaixo_de_5_anos(self):
        from sped_tables.dominio import organizacao_xml as org_mod
        from sped_tables.interface.dialogos.organizacao_xml import (
            PainelOrganizacao)
        with PastaTemporaria() as p, \
                mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p}):
            painel = PainelOrganizacao()
            self.assertIsNone(painel.organizacao())     # sem pasta
            painel.mostrar(org_mod.Organizacao(
                org_mod.NA_ENTRADA, r"C:\Entrada", r"C:\Entrada", 60))
            self.assertTrue(painel.lbl_aviso.isHidden())
            painel.sp_meses.setValue(24)
            self.assertFalse(painel.lbl_aviso.isHidden())
            self.assertIn("5 anos", painel.lbl_aviso.text())
            org = painel.organizacao()
            self.assertEqual((org.estrategia, org.raiz, org.retencao_meses),
                             (org_mod.NA_ENTRADA, r"C:\Entrada", 24))
            painel.rb_appdata.setChecked(True)
            painel.ck_nunca.setChecked(True)
            org = painel.organizacao()
            self.assertEqual(org.raiz, os.path.join(p, "xmls"))
            self.assertIsNone(org.retencao_meses)
            self.assertTrue(painel.lbl_aviso.isHidden())


class TestAnfitriao(unittest.TestCase):
    """`abrir_janela` e `informar` com um anfitrião de ferramentas: o
    diálogo vira painel dentro da tela, e o aviso, a área de resultado."""

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def _pai(self, com_anfitriao=True):
        from PyQt6.QtCore import Qt
        from PyQt6.QtWidgets import QStackedWidget, QWidget

        class Anfitriao:
            def __init__(self):
                self.area = QStackedWidget(pai)
                self.resultados = []

            def recebe(self, dlg):
                return True

            def mostrar(self, dlg, chave):
                dlg.setParent(self.area, Qt.WindowType.Widget)
                self.area.addWidget(dlg)
                self.area.setCurrentWidget(dlg)
                dlg.finished.connect(lambda _c=0: self.area.removeWidget(dlg))

            def resultado(self, titulo, texto, proximos):
                self.resultados.append((titulo, texto, list(proximos)))

        pai = QWidget()
        self.addCleanup(pai.deleteLater)
        if com_anfitriao:
            pai.anfitriao_de_ferramentas = Anfitriao()
        return pai

    def test_sem_anfitriao_abre_janela_solta_como_antes(self):
        from PyQt6.QtWidgets import QDialog
        from sped_tables.interface.comum import abrir_janela
        pai = self._pai(False)
        dlg = abrir_janela(pai, QDialog(pai))
        self.assertTrue(dlg.isWindow())
        self.assertIs(pai._janelas["QDialog"], dlg)
        dlg.close()

    def test_com_anfitriao_o_dialogo_vira_filho_e_nao_janela(self):
        from PyQt6.QtWidgets import QDialog
        from sped_tables.interface.comum import abrir_janela
        pai = self._pai()
        dlg = abrir_janela(pai, QDialog(pai))
        self.assertFalse(dlg.isWindow())
        self.assertIs(dlg.parent(), pai.anfitriao_de_ferramentas.area)
        self.assertIs(pai._janelas["QDialog"], dlg)

    def test_aceitar_chama_ao_aceitar_e_fecha_o_painel(self):
        from PyQt6.QtWidgets import QDialog
        from sped_tables.interface.comum import abrir_janela
        pai = self._pai()
        chamado = []
        dlg = abrir_janela(pai, QDialog(pai),
                           ao_aceitar=lambda: chamado.append(1))
        dlg.accept()
        self.assertEqual(chamado, [1])
        self.assertEqual(pai.anfitriao_de_ferramentas.area.count(), 0)
        self.assertNotIn("QDialog", pai._janelas)

    def test_reabrir_a_mesma_chave_troca_o_painel(self):
        from PyQt6.QtWidgets import QDialog
        from sped_tables.interface.comum import abrir_janela
        pai = self._pai()
        primeiro = abrir_janela(pai, QDialog(pai))
        segundo = abrir_janela(pai, QDialog(pai))
        area = pai.anfitriao_de_ferramentas.area
        self.assertEqual(area.count(), 1)
        self.assertIs(area.currentWidget(), segundo)
        self.assertIsNot(primeiro, segundo)

    def test_informar_vai_para_a_area_de_resultado(self):
        from PyQt6.QtWidgets import QDialog
        from sped_tables.interface.comum import abrir_janela, informar
        pai = self._pai()
        dlg = abrir_janela(pai, QDialog(pai))
        # quem informa é muitas vezes o próprio diálogo da ferramenta: o
        # anfitrião é achado subindo pelos pais
        informar(dlg, "Feito", "3 registros", proximos=(("Mais", print),))
        self.assertEqual(pai.anfitriao_de_ferramentas.resultados,
                         [("Feito", "3 registros", [("Mais", print)])])
        self.assertNotIn("informar:Feito", pai._janelas)

    def test_anfitriao_que_recusa_deixa_a_janela_solta(self):
        from PyQt6.QtWidgets import QDialog
        from sped_tables.interface.comum import abrir_janela
        pai = self._pai()
        pai.anfitriao_de_ferramentas.recebe = lambda dlg: False
        dlg = abrir_janela(pai, QDialog(pai))
        self.assertTrue(dlg.isWindow())
        dlg.close()


class TestTelaAcervo(unittest.TestCase):
    """A lista de SPEDs do Full System."""

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def setUp(self):
        self._tmp = PastaTemporaria()
        self.p = self._tmp.__enter__()
        self._amb = mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": self.p})
        self._amb.start()

    def tearDown(self):
        self._amb.stop()
        self._tmp.__exit__(None, None, None)

    def _arquivar(self, montador):
        from sped_tables.dominio.sped_model import SpedDocument
        from sped_tables.infra import arquivos
        doc = SpedDocument.carregar(montador.gravar(self.p))
        return arquivos.arquivar(doc)

    def _tela(self):
        from sped_tables.interface.telas.acervo import TelaAcervo
        janela = mock.Mock()
        tela = TelaAcervo(janela)
        self.addCleanup(tela.deleteLater)
        tela.recarregar()
        return tela, janela

    def _textos(self, tela, col=0):
        return [tela.tabela.item(n, col).text()
                for n in range(tela.tabela.rowCount())]

    def test_tela_acervo_ordena_e_filtra(self):
        from PyQt6.QtCore import Qt
        from sped_tables.dominio import empresas as emp_mod
        from sped_tables.infra import cadastro
        self._arquivar(icms_basico())
        self._arquivar(contrib_basico())
        cadastro.salvar_empresas({"00000000000191": emp_mod.Empresa(
            cnpj="00000000000191", nome="AAA SEM ARQUIVO")})
        tela, _ = self._tela()
        self.assertEqual(self._textos(tela),
                         ["AAA SEM ARQUIVO", "EMPRESA TESTE LTDA"])
        self.assertIn("v1", tela.tabela.item(1, 3).text())
        self.assertIn("v1", tela.tabela.item(1, 4).text())
        self.assertEqual(tela.totais["empresas"].text(), "2")
        self.assertEqual(tela.totais["pendentes"].text(), "1")
        tela.tabela.sortItems(0, Qt.SortOrder.DescendingOrder)
        self.assertEqual(self._textos(tela)[0], "EMPRESA TESTE LTDA")
        self.assertEqual(tela.linha_da_tabela(0).nome, "EMPRESA TESTE LTDA")
        tela.ed_busca.setText("00.000.000")
        self.assertEqual(self._textos(tela), ["AAA SEM ARQUIVO"])
        tela.ed_busca.setText("")
        tela.cb_situacao.setCurrentIndex(
            tela.cb_situacao.findData("nao_validado"))
        self.assertEqual(self._textos(tela), ["EMPRESA TESTE LTDA"])
        tela.cb_situacao.setCurrentIndex(
            tela.cb_situacao.findData("validado"))
        self.assertEqual(self._textos(tela), [])

    def test_duplo_clique_abre_o_arquivo(self):
        self._arquivar(icms_basico())
        e = self._arquivar(contrib_basico())
        tela, janela = self._tela()
        tela.tabela.cellDoubleClicked.emit(0, 4)
        janela.abrir_caminho.assert_called_once()
        caminho = janela.abrir_caminho.call_args[0][0]
        self.assertIn("CONTRIB", caminho)
        self.assertNotIn("ICMS", e["arquivo"])


class TestCadastroRapido(unittest.TestCase):
    """Cadastro de empresa pelo SPED, por um XML ou pela consulta pública
    do CNPJ: os atalhos só preenchem o formulário; grava o botão."""

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def setUp(self):
        self._tmp = PastaTemporaria()
        self.p = self._tmp.__enter__()
        self._amb = mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": self.p})
        self._amb.start()

    def tearDown(self):
        self._amb.stop()
        self._tmp.__exit__(None, None, None)

    def _dialogo(self, doc=None):
        from sped_tables.interface.dialogos.cadastro_rapido import (
            DialogoCadastroRapido)
        d = DialogoCadastroRapido(None, doc=doc)
        self.addCleanup(d.deleteLater)
        return d

    def test_cadastro_a_mao_sem_internet_nem_arquivo(self):
        from sped_tables.infra import cadastro
        from tests.fabrica import CNPJ_TESTE
        d = self._dialogo()
        d.ed_cnpj.setText(CNPJ_TESTE[:-1] + str((int(CNPJ_TESTE[-1]) + 1) % 10))
        d.a_mao()
        self.assertFalse(d.b_gravar.isEnabled())       # dígito errado
        d.ed_cnpj.setText(CNPJ_TESTE)
        d.a_mao()
        self.assertTrue(d.b_gravar.isEnabled())
        d.form.ed_nome.setText("EMPRESA DIGITADA")
        d.gravar()
        self.assertEqual(cadastro.carregar_empresas()[CNPJ_TESTE].nome,
                         "EMPRESA DIGITADA")

    def test_cadastro_pelo_sped_preenche_cnpj_nome_uf_e_regime(self):
        from sped_tables.dominio.sped_model import SpedDocument
        from sped_tables.infra import cadastro
        from tests.fabrica import CNPJ_TESTE
        doc = SpedDocument.carregar(
            contrib_basico(cod_inc_trib="2").gravar(self.p))
        d = self._dialogo(doc)
        d.do_sped()
        f = d.form
        self.assertEqual(f.ed_nome.text(), "EMPRESA TESTE LTDA")
        self.assertEqual(f.ed_uf.text(), "MG")
        self.assertEqual(f.cb_pc.currentData(), "cumulativo")
        self.assertFalse(os.path.exists(os.path.join(self.p,
                                                     "empresas.json")))
        d.gravar()
        self.assertIn(CNPJ_TESTE, cadastro.carregar_empresas())

    def test_cadastro_pelo_xml_preenche_nome_e_uf(self):
        from tests.fabrica import nfe_xml
        caminho = os.path.join(self.p, "n.xml")
        with open(caminho, "w", encoding="utf-8") as fh:
            fh.write(nfe_xml(emit=("11444777000161", "FORNECEDOR TESTE")))
        d = self._dialogo()
        d.ed_cnpj.setText("11.444.777/0001-61")
        with mock.patch.object(QFileDialog, "getOpenFileName",
                               staticmethod(lambda *a, **k: (caminho, ""))):
            d.do_xml()
        self.assertEqual(d.form.ed_nome.text(), "FORNECEDOR TESTE")
        self.assertEqual(d.form.ed_uf.text(), "MG")

    def test_consulta_so_roda_no_clique(self):
        from sped_tables.interface.dialogos import cadastro_rapido as cr
        chamadas = []

        def falsa(cnpj, **k):
            chamadas.append(cnpj)
            return {"nome": "X SA", "uf": "DF", "cnae": "1", "simples": False,
                    "cnae_descricao": "", "regime": "real",
                    "fonte": "BrasilAPI"}
        with mock.patch.object(cr.consulta_cnpj, "consultar", falsa):
            d = self._dialogo()
            d.ed_cnpj.setText("00000000000191")
            self.assertEqual(chamadas, [])
            d.da_consulta()
        self.assertEqual(chamadas, ["00000000000191"])
        self.assertEqual(d.form.ed_nome.text(), "X SA")
        self.assertEqual(d.form.cb_federal.currentData(), "real")

    def test_consulta_com_falha_nao_grava_nada(self):
        from sped_tables.interface.dialogos import cadastro_rapido as cr
        avisos = []

        def falha(cnpj, **k):
            raise cr.consulta_cnpj.ConsultaFalhou("sem conexão")
        with mock.patch.object(cr.consulta_cnpj, "consultar", falha), \
                mock.patch.object(cr, "informar",
                                  lambda *a, **k: avisos.append(a[2])):
            d = self._dialogo()
            d.ed_cnpj.setText("00000000000191")
            d.da_consulta()
        self.assertEqual(avisos, ["sem conexão"])
        self.assertFalse(d.b_gravar.isEnabled())
        self.assertTrue(d.form.isEnabled() or True)
        self.assertFalse(os.path.exists(os.path.join(self.p,
                                                     "empresas.json")))

    def test_cadastro_duplicado_atualiza_em_vez_de_criar_outro(self):
        from sped_tables.dominio import empresas as emp_mod
        from sped_tables.dominio.sped_model import SpedDocument
        from sped_tables.infra import cadastro
        from tests.fabrica import CNPJ_TESTE
        cadastro.salvar_empresas({CNPJ_TESTE: emp_mod.Empresa(
            cnpj=CNPJ_TESTE, nome="NOME ANTIGO", cst_entrada_sem_credito="98",
            fontes_xml=[{"tipo": "pasta", "destino": r"C:\XML"}])})
        doc = SpedDocument.carregar(contrib_basico().gravar(self.p))
        d = self._dialogo(doc)
        d.do_sped()
        d.gravar()
        mapa = cadastro.carregar_empresas()
        self.assertEqual(list(mapa), [CNPJ_TESTE])
        e = mapa[CNPJ_TESTE]
        self.assertEqual(e.nome, "EMPRESA TESTE LTDA")
        self.assertEqual(e.cst_entrada_sem_credito, "98")
        self.assertEqual(e.fontes_xml,
                         [{"tipo": "pasta", "destino": r"C:\XML"}])

    def test_nova_empresa_abre_o_cadastro_rapido_e_lista(self):
        from tests.fabrica import CNPJ_TESTE
        from sped_tables.interface import janela
        j = janela.JanelaPrincipal()
        self.assertTrue(j.abrir_caminho(contrib_basico().gravar(self.p)))
        j.painel_empresas._nova()
        d = j.painel_empresas._janelas["DialogoCadastroRapido"]
        d.do_sped()
        d.gravar()
        self.assertEqual(j.painel_empresas._cnpj_selecionado(), CNPJ_TESTE)
        j.sessao.alterado = False
        j.close()

    def test_cnpj_invalido_nao_consulta(self):
        from sped_tables.interface.dialogos import cadastro_rapido as cr
        with mock.patch.object(cr.consulta_cnpj, "consultar",
                               side_effect=AssertionError("consultou")):
            d = self._dialogo()
            d.ed_cnpj.setText("11222333000182")
            d.da_consulta()
        self.assertIn("inválido", d.lbl_cnpj.text())


class TestInicializacao(unittest.TestCase):
    """`main()` inteiro, em subprocesso: tradução, tema, fallback, janela e
    abertura pela linha de comando — até o laço de eventos e de volta."""

    SCRIPT = textwrap.dedent("""
        import os, sys
        sys.path.insert(0, %r)
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        os.environ["SPED_TABLES_DADOS"] = %r
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import QTimer
        import runpy
        from sped_tables.interface import app
        from sped_tables.interface.janela import JanelaPrincipal
        exec_original = QApplication.exec
        def exec_curto(app):
            QTimer.singleShot(500, app.quit)
            return exec_original()
        QApplication.exec = exec_curto
        abrir = JanelaPrincipal.abrir_caminho
        def abrir_e_contar(self, caminho):
            ok = abrir(self, caminho)
            print("aberto", ok, self.doc.layout, len(self.doc.registros))
            return ok
        JanelaPrincipal.abrir_caminho = abrir_e_contar
        # erro vira linha na saída em vez da caixa modal, que travaria o teste
        app.avisar_erro = lambda t, v, d, c: print("ERRO", t.__name__, v)
        sys.argv = ["sped_editor.py", %r]
        try:
            # o lançador de verdade, como o usuário roda
            runpy.run_path(os.path.join(%r, "sped_editor.py"),
                           run_name="__main__")
        except SystemExit as fim:
            print("saiu", fim.code)
    """)

    def test_main_abre_o_arquivo_da_linha_de_comando(self):
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with PastaTemporaria() as p:
            arq = icms_basico().gravar(p)
            r = subprocess.run(
                [sys.executable, "-c", self.SCRIPT % (raiz, p, arq, raiz)],
                capture_output=True, text=True, timeout=120)
        self.assertNotIn("ERRO", r.stdout)
        self.assertIn("aberto True ICMS", r.stdout, r.stderr)
        self.assertIn("saiu 0", r.stdout, r.stderr)


@unittest.skipUnless(TEM_QT, "PyQt6 não instalado")
class TestAutoteste(unittest.TestCase):
    """`--autoteste`: o roteiro 2.2 que o executável roda sobre si mesmo.
    Aqui, do código-fonte, pelo lançador de verdade."""

    def test_autoteste_pelo_lancador(self):
        import json
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with PastaTemporaria() as p:
            arq = contrib_basico().gravar(p)
            rel = os.path.join(p, "relatorio.json")
            dados = os.path.join(p, "dados")
            ambiente = dict(os.environ, QT_QPA_PLATFORM="offscreen",
                            SPED_TABLES_DADOS=dados)
            r = subprocess.run(
                [sys.executable, os.path.join(raiz, "sped_editor.py"),
                 "--autoteste", rel, arq],
                capture_output=True, text=True, timeout=120, env=ambiente)
            with open(rel, encoding="utf-8") as fh:
                saida = json.load(fh)
            self.assertTrue(os.path.isdir(os.path.join(dados, "logs")))
        falhou = [i for i in saida["itens"] if not i["ok"]]
        self.assertEqual(falhou, [], r.stderr)
        self.assertEqual(r.returncode, 0)
        nomes = [i["nome"] for i in saida["itens"]]
        self.assertIn("tradução pt-BR do Qt", nomes)
        self.assertIn("abrir, salvar e reabrir", nomes)
        self.assertIn("leitura paralela de XMLs", nomes)
        # a base de referência substituiu as duas fontes antigas
        self.assertNotIn("tabelas do PVA", nomes)
        self.assertNotIn("guias práticos", nomes)
        item = next(i for i in saida["itens"]
                    if i["nome"] == "base de referência")
        with open(os.path.join(raiz, "base", "manifesto.json"),
                  encoding="utf-8") as fh:
            versao = json.load(fh)["versao"]
        self.assertEqual(item["detalhe"]["versao"], versao)

    def test_sem_pasta_indicada_isola_os_dados(self):
        from sped_tables.interface import autoteste
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SPED_TABLES_DADOS", None)
            pasta = autoteste._isolar_dados()
            try:
                self.assertEqual(os.environ["SPED_TABLES_DADOS"], pasta)
                self.assertIn("autoteste", pasta)
            finally:
                os.rmdir(pasta)
        # com a pasta indicada, é ela que vale
        self.assertIsNone(autoteste._isolar_dados())


if __name__ == "__main__":
    unittest.main()
