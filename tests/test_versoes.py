# -*- coding: utf-8 -*-
"""Versões do arquivo: guarda por período, migração, validada e limpeza."""

import json
import os
import shutil
import unittest

from sped_tables.dominio.sped_model import SpedDocument
from sped_tables.infra import arquivos, versoes
from tests.fabrica import CNPJ_TESTE, PastaTemporaria, icms_basico, ler

CHAVE = (CNPJ_TESTE, "ICMS", "202608")


class BaseVersoes(unittest.TestCase):

    def setUp(self):
        self._dados = PastaTemporaria()
        self._anterior = os.environ.get("SPED_TABLES_DADOS")
        os.environ["SPED_TABLES_DADOS"] = self._dados.__enter__()
        self._trab = PastaTemporaria()
        self.pasta = self._trab.__enter__()

    def tearDown(self):
        os.environ["SPED_TABLES_DADOS"] = self._anterior or ""
        self._dados.__exit__(None, None, None)
        self._trab.__exit__(None, None, None)

    def gravar(self, vl_item="10,00", nome="sped.txt"):
        m = icms_basico(itens=[{"COD_ITEM": "P1", "VL_ITEM": vl_item}])
        return m.gravar(self.pasta, nome)

    def arquivar(self, caminho, **kw):
        return arquivos.arquivar(SpedDocument.carregar(caminho), caminho, **kw)


class TestGuarda(BaseVersoes):

    def test_abrir_duas_vezes_uma_versao(self):
        origem = self.gravar()
        self.assertTrue(self.arquivar(origem)["nova"])
        e = self.arquivar(origem)
        self.assertFalse(e["nova"])
        self.assertEqual(e["versao"], 1)
        self.assertEqual(len(versoes.listar(*CHAVE)), 1)

    def test_exportacao_nova_vira_versao_2(self):
        self.arquivar(self.gravar())
        self.arquivar(self.gravar("12,00"))
        lista = versoes.listar(*CHAVE)
        self.assertEqual([v["origem"] for v in lista],
                         ["importacao", "importacao"])

    def test_salvamento_com_base_tem_alteracoes(self):
        self.arquivar(self.gravar())
        e = self.arquivar(self.gravar("12,00"), motivo="salvamento", base=1)
        v = versoes.listar(*CHAVE)[-1]
        self.assertEqual((e["versao"], v["origem"], v["base"]),
                         (2, "salvamento", 1))
        mud = versoes.alteracoes(*CHAVE, 2)
        self.assertGreater(v["n_alteracoes"], 0)
        self.assertEqual(v["n_alteracoes"], len(mud))
        self.assertIn(("C170", "VL_ITEM", "10,00", "12,00"),
                      [(a["reg"], a.get("campo"), a.get("de"), a.get("para"))
                       for a in mud])

    def test_reabrir_a_propria_copia(self):
        self.arquivar(self.gravar())
        copia = arquivos.caminho_copia(*CHAVE)
        conteudo = ler(copia)
        e = self.arquivar(copia)
        self.assertFalse(e["nova"])
        self.assertEqual(ler(copia), conteudo)

    def test_indice_aponta_a_mais_recente(self):
        self.arquivar(self.gravar())
        self.arquivar(self.gravar("12,00"))
        h = arquivos.historico(CNPJ_TESTE)
        self.assertEqual(len(h), 1)
        self.assertEqual((h[0]["ultima"], h[0]["versoes"]), (2, 2))
        self.assertTrue(h[0]["existe"])
        self.assertEqual(ler(h[0]["caminho"]), ler(self.gravar("12,00", "x")))

    def test_migracao_do_acervo_antigo(self):
        origem = self.gravar()
        base = os.path.join(os.environ["SPED_TABLES_DADOS"], "arquivos")
        os.makedirs(os.path.join(base, CNPJ_TESTE))
        shutil.copyfile(origem, os.path.join(base, CNPJ_TESTE,
                                             "ICMS_202608.txt"))
        with open(os.path.join(base, "indice.json"), "w",
                  encoding="utf-8") as fh:
            json.dump([{"cnpj": CNPJ_TESTE, "nome": "X", "layout": "ICMS",
                        "periodo": "202608",
                        "arquivo": CNPJ_TESTE + "/ICMS_202608.txt",
                        "origem": origem, "registros": 9}], fh)
        h = arquivos.historico()
        self.assertEqual(len(h), 1)
        self.assertTrue(h[0]["existe"])
        self.assertEqual(ler(h[0]["caminho"]), ler(origem))
        lista = versoes.listar(*CHAVE)
        self.assertEqual(len(lista), 1)
        self.assertEqual((lista[0]["observacao"], lista[0]["registros"]),
                         (versoes.MIGRADA, 9))
        self.assertFalse(os.path.exists(
            os.path.join(base, CNPJ_TESTE, "ICMS_202608.txt")))
        # o mesmo conteúdo, reaberto, não vira versão nova
        self.assertFalse(self.arquivar(origem)["nova"])
        self.assertEqual(arquivos.remover(*CHAVE), 1)
        self.assertFalse(os.path.exists(versoes.pasta(*CHAVE)))


if __name__ == "__main__":
    unittest.main()


class TestSessao(BaseVersoes):

    def abrir(self):
        from sped_tables.aplicacao.sessao import Sessao
        s = Sessao()
        self.origem = self.gravar()
        s.abrir(self.origem)
        return s

    def mudar_item(self, s, valor):
        doc = s.doc
        i = doc._ix("C170", "VL_ITEM")
        for r in doc.registros:
            if r.reg == "C170":
                r.set_valor(i, valor)
        s.marcar_alterado("Editar na grade")

    def test_abrir_guarda_versao(self):
        self.assertEqual(self.abrir().versao, 1)

    def test_salvar_cria_versao_com_base(self):
        s = self.abrir()
        self.mudar_item(s, "12,00")
        s.salvar()
        v = versoes.listar(*CHAVE)[-1]
        self.assertEqual((s.versao, v["base"], v["acoes"]),
                         (2, 1, ["Editar na grade"]))
        self.assertGreater(v["n_alteracoes"], 0)
        self.assertEqual(s.acoes, [])

    def test_salvar_sem_mudanca_nao_cria_versao(self):
        s = self.abrir()
        s.salvar()
        self.assertEqual(len(versoes.listar(*CHAVE)), 1)
        self.assertEqual(s.versao, 1)

    def test_restaurar_e_salvar_grava_no_caminho_aberto(self):
        s = self.abrir()
        v1 = ler(versoes.caminho(*CHAVE, 1))
        self.mudar_item(s, "12,00")
        s.salvar()
        s.restaurar(1)
        self.assertTrue(s.alterado)
        s.salvar()
        self.assertEqual(ler(self.origem), v1)
        self.assertEqual(ler(versoes.caminho(*CHAVE, 1)), v1)
        # conteúdo igual ao da v1: não nasce versão, a sessão volta à v1
        self.assertEqual(s.versao, 1)
        self.assertEqual(len(versoes.listar(*CHAVE)), 2)

    def test_restaurar_e_editar_vira_restauracao(self):
        s = self.abrir()
        self.mudar_item(s, "12,00")
        s.salvar()
        s.restaurar(1)
        self.mudar_item(s, "13,00")
        s.salvar()
        v = versoes.listar(*CHAVE)[-1]
        self.assertEqual((v["origem"], v["restaurada"], v["base"]),
                         ("restauracao", 1, 2))
        self.assertEqual(os.path.abspath(s.caminho),
                         os.path.abspath(self.origem))

    def test_base_limpa_nao_impede_salvar(self):
        s = self.abrir()
        os.remove(versoes.caminho(*CHAVE, 1))
        self.mudar_item(s, "12,00")
        r = s.salvar()
        self.assertEqual(r.aviso, "")
        v = versoes.listar(*CHAVE)[-1]
        self.assertEqual((v["numero"], v["observacao"], v["n_alteracoes"]),
                         (2, versoes.SEM_BASE, 0))

    def test_restaurar_versao_limpa_avisa(self):
        s = self.abrir()
        os.remove(versoes.caminho(*CHAVE, 1))
        with self.assertRaises(FileNotFoundError):
            s.restaurar(1)

    def test_comparar_versoes(self):
        from sped_tables.aplicacao.sessao import comparar_versoes
        s = self.abrir()
        self.mudar_item(s, "12,00")
        s.salvar()
        mud = comparar_versoes(*CHAVE, 1, 2)
        self.assertEqual(mud, versoes.alteracoes(*CHAVE, 2))

    def test_fechar_esquece_versao(self):
        s = self.abrir()
        s.fechar()
        self.assertIsNone(s.versao)


class TestLimpeza(BaseVersoes):

    def montar(self, validar=3):
        """importação + 4 salvamentos (v1..v5), com a v`validar` validada."""
        self.arquivar(self.gravar())
        for n, valor in enumerate(("11,00", "12,00", "13,00", "14,00"), 2):
            self.arquivar(self.gravar(valor), motivo="salvamento", base=n - 1)
        if validar:
            versoes.marcar_validada(*CHAVE, validar)

    def test_limpeza_so_em_periodo_validado(self):
        self.montar(validar=None)
        self.assertEqual(versoes.previa_limpeza().arquivos, [])

    def test_limpeza_preserva_pontas(self):
        self.montar()
        previa = versoes.previa_limpeza()
        self.assertEqual([a[3] for a in previa.arquivos], [2, 4])
        self.assertEqual(previa.periodos, 1)
        self.assertEqual(versoes.limpar(previa), 2)
        existe = {v["numero"]: v["existe"] for v in versoes.listar(*CHAVE)}
        self.assertEqual(existe, {1: True, 2: False, 3: True, 4: False,
                                  5: True})
        self.assertEqual(versoes.previa_limpeza().arquivos, [])

    def test_limpeza_mantem_alteracoes(self):
        self.montar()
        antes = versoes.alteracoes(*CHAVE, 2)
        versoes.limpar(versoes.previa_limpeza())
        self.assertTrue(antes)
        self.assertEqual(versoes.alteracoes(*CHAVE, 2), antes)
        v2 = versoes.listar(*CHAVE)[1]
        self.assertTrue(v2["arquivo_removido"])

    def test_previa_conta_bytes(self):
        self.montar()
        previa = versoes.previa_limpeza()
        esperado = sum(os.path.getsize(versoes.caminho(*CHAVE, n))
                       for n in (2, 4))
        self.assertEqual(previa.bytes, esperado)

    def test_desmarcar_validada(self):
        self.montar()
        versoes.marcar_validada(*CHAVE, 3, validada=False)
        self.assertIsNone(versoes.listar(*CHAVE)[2]["validada_em"])
        self.assertEqual(versoes.previa_limpeza().arquivos, [])
