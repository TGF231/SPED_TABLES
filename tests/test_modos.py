# -*- coding: utf-8 -*-
"""Os três modos de execução: o dado, a configuração gravada e o que a
janela mostra em cada um."""

import os
import unittest

from sped_tables.dominio import modos
from sped_tables.infra import config
from tests.fabrica import PastaTemporaria


class _ModoLimpo(unittest.TestCase):
    """Dados em pasta temporária e sem variável de modo herdada."""

    def setUp(self):
        self._pasta = PastaTemporaria()
        self._anterior = {k: os.environ.get(k)
                          for k in ("SPED_TABLES_DADOS", "SPED_TABLES_MODO")}
        os.environ["SPED_TABLES_DADOS"] = self._pasta.__enter__()
        os.environ.pop("SPED_TABLES_MODO", None)

    def tearDown(self):
        for k, v in self._anterior.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self._pasta.__exit__(None, None, None)


class TestModoComoDado(unittest.TestCase):
    def test_tres_modos_e_o_padrao_e_full(self):
        self.assertEqual(set(modos.MODOS),
                         {modos.QUICK, modos.COMPANION, modos.FULL})
        self.assertEqual(modos.PADRAO, modos.FULL)

    def test_quick_nao_tem_assistente_nem_empresa(self):
        q = modos.por_id("quick")
        self.assertFalse(q.tem_assistente)
        self.assertEqual(q.empresas, "nenhuma")
        self.assertFalse(q.tem_acervo)

    def test_quick_nao_mostra_versoes(self):
        """O Quick não guarda cópia do arquivo: as ações de versões não
        teriam o que mostrar."""
        from sped_tables.interface import acoes
        quick = {a.atributo for a in acoes.visiveis("1.0.0-dev",
                                                    modo=modos.QUICK)}
        full = {a.atributo for a in acoes.visiveis("1.0.0-dev",
                                                   modo=modos.FULL)}
        for nome in ("act_versoes", "act_limpar_versoes"):
            self.assertNotIn(nome, quick)
            self.assertIn(nome, full)

    def test_so_companion_e_full_tem_erp(self):
        self.assertFalse(modos.MODOS[modos.QUICK].tem_erp)
        self.assertTrue(modos.MODOS[modos.COMPANION].tem_erp)
        self.assertTrue(modos.MODOS[modos.FULL].tem_erp)

    def test_quick_sem_erp_e_sem_gerar_pelos_xmls(self):
        """O Quick vai sem drivers de banco e sem configuração prévia: nada
        de ERP, nem a geração pelos XMLs (que depende da memória da
        empresa)."""
        from sped_tables.interface import acoes
        quick = {a.atributo for a in acoes.visiveis("1.0.0-dev",
                                                    modo=modos.QUICK)}
        comp = {a.atributo for a in acoes.visiveis("1.0.0-dev",
                                                   modo=modos.COMPANION)}
        for nome in ("act_0200_erp", "act_0150_erp", "act_sistemas_erp",
                     "act_gerar_xml"):
            self.assertNotIn(nome, quick)
            self.assertIn(nome, comp)

    def test_companion_e_full(self):
        self.assertEqual(modos.por_id("companion").empresas, "uma")
        self.assertEqual(modos.por_id("full").empresas, "varias")
        self.assertTrue(modos.por_id("full").tem_assistente)

    def test_modo_desconhecido_cai_no_full(self):
        self.assertEqual(modos.por_id("xyz").id, modos.FULL)
        self.assertEqual(modos.por_id(None).id, modos.FULL)


class TestModoGravado(_ModoLimpo):
    def test_sem_nada_gravado_e_none(self):
        self.assertIsNone(config.modo())

    def test_config_grava_e_le_o_modo(self):
        config.definir_modo("companion")
        self.assertEqual(config.modo(), "companion")

    def test_variavel_de_ambiente_vence_o_gravado(self):
        config.definir_modo("companion")
        os.environ["SPED_TABLES_MODO"] = "quick"
        self.assertEqual(config.modo(), "quick")

    def test_definir_modo_recusa_id_invalido(self):
        with self.assertRaises(ValueError):
            config.definir_modo("xyz")
        self.assertIsNone(config.modo())

    def test_valor_gravado_invalido_vira_none_sem_apagar_o_arquivo(self):
        config.gravar(modo="lixo", raiz_pva="X")
        self.assertIsNone(config.modo())
        self.assertEqual(config.ler().get("raiz_pva"), "X")



class TestQuickLeXmlsSoDaPasta(_ModoLimpo):
    def test_nao_pergunta_pelo_erp(self):
        """Com conexão de ERP cadastrada para o CNPJ do arquivo, o Quick
        vai direto à pasta: não oferece o banco."""
        from unittest import mock
        from PyQt6.QtWidgets import QFileDialog
        from sped_tables.interface import comum
        from tests.fabrica import icms_basico
        from tests.test_interface import _app
        _app()
        os.environ["SPED_TABLES_MODO"] = modos.QUICK
        from sped_tables.interface.janela import JanelaPrincipal
        j = JanelaPrincipal()
        j.abrir_caminho(icms_basico().gravar(os.environ["SPED_TABLES_DADOS"]))
        perguntou = []
        with mock.patch.object(comum.caso_erp, "carregar",
                               lambda *a: object()), \
                mock.patch.object(comum.caso_erp, "conexoes_da_empresa",
                                  lambda *a: [object()]), \
                mock.patch.object(comum, "escolher_origem_xml",
                                  lambda *a: perguntou.append(1)), \
                mock.patch.object(QFileDialog, "getExistingDirectory",
                                  lambda *a, **k: ""):
            self.assertIsNone(comum.ler_pasta_xml(j, "Teste", "Pasta"))
        self.assertEqual(perguntou, [])
        j.sessao.alterado = False
        j.close()


if __name__ == "__main__":
    unittest.main()


class TestDistribuicao(_ModoLimpo):
    """Executável de modo fixo, portátil ou instalado (Parte G)."""

    def setUp(self):
        super().setUp()
        from unittest import mock
        from sped_tables.infra import dados
        self.raiz = os.environ.pop("SPED_TABLES_DADOS")
        self.exe_dir = os.path.join(self.raiz, "programa")
        os.makedirs(self.exe_dir)
        self.appdata = os.path.join(self.raiz, "appdata")
        os.makedirs(self.appdata)
        dados.limpar_cache()
        self._p = [
            mock.patch.object(dados, "empacotado", lambda: True),
            mock.patch("sys.executable",
                       os.path.join(self.exe_dir, "SPED Tables Full.exe")),
            mock.patch.dict(os.environ, {"APPDATA": self.appdata}),
        ]
        for p in self._p:
            p.start()
        self.addCleanup(dados.limpar_cache)

    def tearDown(self):
        for p in reversed(self._p):
            p.stop()
        os.environ["SPED_TABLES_DADOS"] = self.raiz
        super().tearDown()

    def _instalacao(self, **valores):
        import json
        with open(os.path.join(self.exe_dir, "instalacao.json"), "w",
                  encoding="utf-8") as fh:
            json.dump(valores, fh)

    def test_modo_embutido_vence_o_gravado_e_perde_para_a_variavel(self):
        import json
        import sys
        from unittest import mock
        meipass = os.path.join(self.raiz, "meipass")
        os.makedirs(os.path.join(meipass, "recursos"))
        with open(os.path.join(meipass, "recursos", "modo.json"), "w") as fh:
            json.dump({"modo": "quick"}, fh)
        with mock.patch.object(sys, "_MEIPASS", meipass, create=True):
            config.definir_modo("full")
            self.assertEqual(config.modo(), "quick")
            os.environ["SPED_TABLES_MODO"] = "companion"
            self.assertEqual(config.modo(), "companion")

    def test_portatil_grava_ao_lado_do_executavel(self):
        from sped_tables.infra import dados
        self.assertTrue(dados.portatil())
        self.assertEqual(dados.pasta_dados(),
                         os.path.join(self.exe_dir, "dados"))
        self.assertTrue(os.path.isdir(os.path.join(self.exe_dir, "dados")))

    def test_portatil_sem_permissao_cai_no_appdata_e_avisa(self):
        from unittest import mock
        from sped_tables.infra import dados
        avisos = []
        with mock.patch.object(dados, "_pode_gravar", lambda pasta: False), \
                mock.patch.object(dados, "avisar", avisos.append):
            pasta = dados.pasta_dados()
            dados.pasta_dados()
        self.assertEqual(pasta, os.path.join(self.appdata, "SPED Tables"))
        self.assertEqual(len(avisos), 1)
        self.assertIn(self.exe_dir, avisos[0])

    def test_portatil_continua_no_appdata_de_quem_ja_usava(self):
        from sped_tables.infra import dados
        antiga = os.path.join(self.appdata, "SPED Tables")
        os.makedirs(antiga)
        open(os.path.join(antiga, dados.MARCA_INSTALACAO), "w").close()
        self.assertEqual(dados.pasta_dados(), antiga)

    def test_instalado_usa_a_pasta_da_instalacao(self):
        from sped_tables.infra import dados
        destino = os.path.join(self.raiz, "dados_instalados")
        self._instalacao(modo="full", pasta_dados=destino,
                         instalador=os.path.join(self.exe_dir, "inst.exe"))
        self.assertFalse(dados.portatil())
        self.assertEqual(dados.instalacao()["modo"], "full")
        self.assertEqual(dados.pasta_dados(), destino)

    def test_acao_modo_some_no_portatil(self):
        from sped_tables.interface import acoes
        ids = {a.atributo for a in acoes.visiveis(modo=modos.FULL)}
        self.assertNotIn("act_modo", ids)
        self._instalacao(modo="full", pasta_dados=self.appdata,
                         instalador="inst.exe")
        from sped_tables.infra import dados
        dados.limpar_cache()
        ids = {a.atributo for a in acoes.visiveis(modo=modos.FULL)}
        self.assertIn("act_modo", ids)


class TestDriversSobDemanda(unittest.TestCase):
    def test_drivers_de_erp_so_importam_ao_conectar(self):
        import subprocess
        import sys
        codigo = ("import sys, sped_tables.interface.janela; "
                  "print(','.join(m for m in ('firebirdsql', 'pyodbc', "
                  "'pymysql', 'ssl') if m in sys.modules))")
        amb = dict(os.environ, QT_QPA_PLATFORM="offscreen")
        saida = subprocess.run([sys.executable, "-c", codigo], env=amb,
                               capture_output=True, text=True, timeout=120,
                               cwd=os.path.dirname(os.path.dirname(
                                   os.path.abspath(__file__))))
        self.assertEqual(saida.returncode, 0, saida.stderr)
        self.assertEqual(saida.stdout.strip(), "")
