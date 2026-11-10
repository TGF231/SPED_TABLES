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
