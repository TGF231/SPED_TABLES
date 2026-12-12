# -*- coding: utf-8 -*-
"""O instalador: copia o executável do modo, grava `instalacao.json`, cria
o atalho e a entrada de desinstalação — numa pasta temporária, com o
atalho e o registro injetados (nunca o %LOCALAPPDATA% nem o registro de
verdade)."""

import json
import os
import unittest
from unittest import mock

from instalador import desinstalacao, instalacao
from sped_tables.dominio import empresas as emp_mod
from sped_tables.dominio import organizacao_xml as org_mod
from tests.fabrica import CNPJ_TESTE, PastaTemporaria


def _ler(caminho):
    with open(caminho, "rb") as fh:
        return fh.read()


class _Base(unittest.TestCase):
    def setUp(self):
        self._tmp = PastaTemporaria()
        self.p = self._tmp.__enter__()
        self.addCleanup(self._tmp.__exit__, None, None, None)
        self.pacote = os.path.join(self.p, "pacote")
        os.makedirs(self.pacote)
        self.payload = {}
        for modo, nome in instalacao.NOMES.items():
            cam = os.path.join(self.pacote, nome)
            with open(cam, "wb") as fh:
                fh.write(("executável %s" % modo).encode())
            self.payload[modo] = cam
        self.inst = os.path.join(self.pacote, "instalador.exe")
        with open(self.inst, "wb") as fh:
            fh.write(b"instalador")
        self.destino = os.path.join(self.p, "Programs", "SPED Tables")
        self.dados = os.path.join(self.p, "AppData", "SPED Tables")
        self.atalhos, self.registros = [], []

    def _instalar(self, modo, **k):
        return instalacao.instalar(
            modo, self.destino, self.payload, atalho=True,
            pasta_dados=self.dados, instalador=self.inst,
            criar_atalho=lambda alvo, nome: self.atalhos.append((alvo, nome)),
            registrar=lambda valores: self.registros.append(valores), **k)

    def _json(self):
        with open(os.path.join(self.destino, instalacao.INSTALACAO),
                  encoding="utf-8") as fh:
            return json.load(fh)


class TestInstalar(_Base):
    def test_quick_instala_so_o_executavel_e_o_atalho(self):
        r = self._instalar("quick")
        self.assertEqual(sorted(os.listdir(self.destino)), sorted([
            "SPED Tables Quick.exe", "instalacao.json", "instalador.exe"]))
        self.assertEqual(self._json(), {
            "modo": "quick", "pasta_dados": self.dados,
            "instalador": "instalador.exe"})
        self.assertEqual(self.atalhos, [(r.executavel, "SPED Tables")])
        self.assertIn("--desinstalar", self.registros[0]["UninstallString"])

    def test_trocar_modo_mantem_os_dados(self):
        self._instalar("quick")
        os.makedirs(self.dados)
        with open(os.path.join(self.dados, "empresas.json"), "w") as fh:
            fh.write("{}")
        instalacao.trocar_modo("full", self.destino, self.payload,
                               instalador=self.inst,
                               criar_atalho=lambda a, n: None,
                               registrar=lambda v: None)
        self.assertEqual(sorted(os.listdir(self.destino)), sorted([
            "SPED Tables Full.exe", "instalacao.json", "instalador.exe"]))
        self.assertEqual(self._json()["modo"], "full")
        self.assertEqual(self._json()["pasta_dados"], self.dados)
        self.assertTrue(os.path.isfile(os.path.join(self.dados,
                                                    "empresas.json")))

    def test_instalar_de_novo_por_cima_atualiza_sem_perder_dados(self):
        self._instalar("full")
        os.makedirs(self.dados)
        marca = os.path.join(self.dados, "configuracao.json")
        with open(marca, "w") as fh:
            fh.write('{"modo": "full"}')
        with open(self.payload["full"], "wb") as fh:
            fh.write(b"versao nova")
        self._instalar("full")
        with open(os.path.join(self.destino, "SPED Tables Full.exe"),
                  "rb") as fh:
            self.assertEqual(fh.read(), b"versao nova")
        self.assertTrue(os.path.isfile(marca))

    def test_executavel_antigo_em_uso_e_apontado(self):
        self._instalar("quick")
        remove = os.remove

        def em_uso(caminho):
            if caminho.endswith(instalacao.NOMES["quick"]):
                raise PermissionError(32, "em uso", caminho)
            remove(caminho)
        with mock.patch.object(instalacao.os, "remove", em_uso):
            r = self._instalar("full")
        self.assertEqual([os.path.basename(c) for c in r.sobrou],
                         [instalacao.NOMES["quick"]])

    def test_instalacao_em_pasta_propria_e_achada_pelo_registro(self):
        class Chave:
            def __enter__(s):
                return s

            def __exit__(s, *a):
                return False
        winreg = mock.Mock(HKEY_CURRENT_USER=1,
                           OpenKey=lambda *a: Chave(),
                           QueryValueEx=lambda c, n: (r"D:\SPED", 1))
        with mock.patch.dict("sys.modules", {"winreg": winreg}):
            self.assertEqual(instalacao.local_registrado(), r"D:\SPED")
        winreg.OpenKey = mock.Mock(side_effect=OSError)
        with mock.patch.dict("sys.modules", {"winreg": winreg}):
            self.assertIsNone(instalacao.local_registrado())

    def test_falha_no_meio_nao_deixa_instalacao_pela_metade(self):
        self._instalar("quick")
        antes = {n: _ler(os.path.join(self.destino, n))
                 for n in os.listdir(self.destino)}
        original = instalacao._trocar

        def falha(origem, destino):
            if destino.endswith(".exe") and "Full" in destino:
                raise PermissionError("arquivo em uso")
            original(origem, destino)
        with mock.patch.object(instalacao, "_trocar", falha), \
                self.assertRaises(instalacao.InstalacaoFalhou):
            instalacao.trocar_modo("full", self.destino, self.payload,
                                   instalador=self.inst,
                                   criar_atalho=lambda a, n: None,
                                   registrar=lambda v: None, esperar=0)
        depois = {n: _ler(os.path.join(self.destino, n))
                  for n in os.listdir(self.destino)}
        self.assertEqual(depois, antes)

    def test_falha_na_copia_nao_toca_no_destino(self):
        self._instalar("quick")
        antes = sorted(os.listdir(self.destino))
        with mock.patch.object(instalacao.shutil, "copyfile",
                               side_effect=OSError("disco cheio")), \
                self.assertRaises(instalacao.InstalacaoFalhou):
            self._instalar("full")
        self.assertEqual(sorted(os.listdir(self.destino)), antes)
        self.assertEqual(self._json()["modo"], "quick")


class TestDadosAntesDoPrimeiroUso(_Base):
    def test_companion_agora_grava_empresa_e_fontes_antes_do_primeiro_uso(
            self):
        emp = emp_mod.Empresa(cnpj=CNPJ_TESTE, nome="UNICA")
        emp.fontes_xml = [{"tipo": "pasta", "destino": r"C:\XML"}]
        instalacao.preparar_dados(self.dados, "companion", empresa=emp)
        with open(os.path.join(self.dados, "configuracao.json"),
                  encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["companion_cnpj"], CNPJ_TESTE)
        with open(os.path.join(self.dados, "empresas.json"),
                  encoding="utf-8") as fh:
            gravada = json.load(fh)
        self.assertIn(CNPJ_TESTE, json.dumps(gravada))
        self.assertIn("C:\\\\XML", json.dumps(gravada))

    def test_companion_depois_deixa_pendente(self):
        instalacao.preparar_dados(self.dados, "companion")
        self.assertFalse(os.path.exists(os.path.join(self.dados,
                                                     "empresas.json")))

    def test_full_grava_a_organizacao(self):
        org = org_mod.Organizacao(org_mod.APPDATA, r"C:\Entrada",
                                  os.path.join(self.dados, "xmls"), 60)
        instalacao.preparar_dados(self.dados, "full", organizacao=org)
        with open(os.path.join(self.dados, "configuracao.json"),
                  encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["organizacao_xml"]["pasta_entrada"],
                             r"C:\Entrada")

    def test_preparar_nao_vaza_a_pasta_de_dados(self):
        antes = os.environ.get("SPED_TABLES_DADOS")
        instalacao.preparar_dados(self.dados, "full")
        self.assertEqual(os.environ.get("SPED_TABLES_DADOS"), antes)


class TestDesinstalar(_Base):
    def test_desinstalar_mantem_os_dados_por_padrao(self):
        self._instalar("companion")
        os.makedirs(self.dados)
        open(os.path.join(self.dados, "empresas.json"), "w").close()
        removidos = []
        desinstalacao.desinstalar(
            self.destino, remover_atalho=lambda nome: removidos.append(nome),
            desregistrar=lambda: removidos.append("registro"))
        self.assertFalse(os.path.exists(self.destino))
        self.assertTrue(os.path.isfile(os.path.join(self.dados,
                                                    "empresas.json")))
        self.assertEqual(removidos, ["SPED Tables", "registro"])

    def test_desinstalar_sem_manter_apaga_os_dados(self):
        self._instalar("companion")
        os.makedirs(self.dados)
        desinstalacao.desinstalar(self.destino, manter_dados=False,
                                  remover_atalho=lambda n: None,
                                  desregistrar=lambda: None)
        self.assertFalse(os.path.exists(self.dados))

    def test_desinstalar_so_apaga_o_que_e_do_programa(self):
        """Pasta escolhida à mão (`D:\\Programas`) com outros arquivos: só
        os do programa saem."""
        os.makedirs(self.destino)
        alheio = os.path.join(self.destino, "planilha.xlsx")
        open(alheio, "w").close()
        os.makedirs(os.path.join(self.destino, "outro programa"))
        with self.assertRaises(instalacao.InstalacaoFalhou):
            self._instalar("quick")        # pasta não vazia e sem instalacao
        os.remove(alheio)
        os.rmdir(os.path.join(self.destino, "outro programa"))
        self._instalar("quick")
        open(alheio, "w").close()          # entrou depois da instalação
        desinstalacao.desinstalar(self.destino, remover_atalho=lambda n: None,
                                  desregistrar=lambda: None)
        self.assertEqual(os.listdir(self.destino), ["planilha.xlsx"])

    def test_arquivo_em_uso_mantem_a_entrada_de_desinstalacao(self):
        self._instalar("full")
        remove = os.remove

        def em_uso(caminho):
            if caminho.endswith(instalacao.NOMES["full"]):
                raise PermissionError(32, "em uso", caminho)
            remove(caminho)
        removidos = []
        with mock.patch.object(desinstalacao.os, "remove", em_uso):
            sobrou = desinstalacao.desinstalar(
                self.destino, remover_atalho=removidos.append,
                desregistrar=lambda: removidos.append("registro"))
        self.assertEqual(len(sobrou), 1)
        self.assertEqual(removidos, [])
        # e a pasta continua reconhecida como instalação, para a 2ª vez
        self.assertIsNotNone(instalacao.ler(self.destino))

    def test_desinstalar_recusa_pasta_sem_instalacao(self):
        os.makedirs(self.destino)
        alheio = os.path.join(self.destino, "documento.txt")
        open(alheio, "w").close()
        removidos = []
        with self.assertRaises(instalacao.InstalacaoFalhou):
            desinstalacao.desinstalar(
                self.destino, remover_atalho=removidos.append,
                desregistrar=lambda: removidos.append("registro"))
        self.assertTrue(os.path.isfile(alheio))
        self.assertEqual(removidos, [])


if __name__ == "__main__":
    unittest.main()


class TestAssistente(_Base):
    """As páginas, de ponta a ponta, sem tocar no Windows."""

    @classmethod
    def setUpClass(cls):
        from tests.test_interface import _app
        cls.app = _app()

    def _assistente(self, modo):
        from instalador.paginas import Assistente
        self._p = [mock.patch.object(instalacao, "_criar_atalho",
                                     lambda a, n: self.atalhos.append(a)),
                   mock.patch.object(instalacao, "_registrar",
                                     self.registros.append),
                   mock.patch.object(instalacao, "dados_padrao",
                                     lambda: self.dados),
                   mock.patch.dict(os.environ,
                                   {"SPED_TABLES_DADOS": self.dados})]
        for p in self._p:
            p.start()
            self.addCleanup(p.stop)
        a = Assistente(self.payload, self.destino)
        self.addCleanup(a.deleteLater)
        a.pagina_modo.botoes[modo].setChecked(True)
        a.show()
        return a

    def test_quick_vai_da_pasta_ao_resumo_e_instala(self):
        a = self._assistente("quick")
        a.next()
        a.next()
        self.assertEqual(a.currentId(), 5)
        with mock.patch.object(instalacao.sys, "executable", self.inst):
            a.next()
        self.assertEqual(a.currentId(), 6)
        self.assertIn("SPED Tables Quick.exe", os.listdir(self.destino))
        a.page(6).ck_abrir.setChecked(False)
        a.accept()

    def test_empresa_depois_pula_a_pagina_dos_xmls(self):
        """Sem empresa não há onde guardar as fontes: a página não aparece,
        em vez de descartar o que a pessoa apontasse."""
        a = self._assistente("companion")
        a.next()
        a.next()
        self.assertEqual(a.currentId(), 2)
        a.pagina_empresa.escolha.rb_depois.setChecked(True)
        a.next()
        self.assertEqual(a.currentId(), 5)
        a.reject()

    def test_companion_agora_grava_a_empresa_ao_instalar(self):
        from PyQt6.QtWidgets import QFileDialog
        from tests.fabrica import contrib_basico
        a = self._assistente("companion")
        a.next()
        a.next()
        self.assertEqual(a.currentId(), 2)
        sped = contrib_basico().gravar(self.p)
        pag = a.pagina_empresa
        pag.escolha.rb_agora.setChecked(True)
        with mock.patch.object(QFileDialog, "getOpenFileName",
                               staticmethod(lambda *x, **k: (sped, ""))):
            pag.cadastro.do_sped()
        a.next()
        a.pagina_xmls.escolha.rb_agora.setChecked(True)
        a.pagina_xmls.editor.mostrar(
            [__import__("sped_tables.dominio.fontes_xml",
                        fromlist=["FonteXml"]).FonteXml("pasta", r"C:\XML")])
        a.next()
        with mock.patch.object(instalacao.sys, "executable", self.inst):
            a.next()
        self.assertEqual(a.currentId(), 6)
        with open(os.path.join(self.dados, "configuracao.json"),
                  encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["companion_cnpj"], CNPJ_TESTE)
        with open(os.path.join(self.dados, "empresas.json"),
                  encoding="utf-8") as fh:
            self.assertIn("C:\\\\XML", fh.read())
        a.page(6).ck_abrir.setChecked(False)
        a.accept()
