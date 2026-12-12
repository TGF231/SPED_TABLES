# -*- coding: utf-8 -*-
"""A lista de SPEDs do Full System: empresa × período, com status."""

import json
import os
import time
import unittest
from unittest import mock

from sped_tables.dominio import painel_acervo as pa
from sped_tables.infra import versoes
from tests.fabrica import PastaTemporaria

A, B = "11222333000181", "00000000000191"
INDICE = [
    {"cnpj": A, "nome": "ALFA LTDA", "layout": "ICMS", "periodo": "202608"},
    {"cnpj": A, "nome": "ALFA LTDA", "layout": "CONTRIB",
     "periodo": "202608"},
    {"cnpj": A, "nome": "ALFA LTDA", "layout": "ICMS", "periodo": "202607"},
    {"cnpj": B, "nome": "BETA SA", "layout": "CONTRIB", "periodo": "202608"},
]
RESUMO = {
    (A, "ICMS", "202608"): {"versoes": 3, "validada": True, "alteracoes": 4,
                            "ultima": "2026-09-10 10:00:00",
                            "alterado_depois": False},
    (A, "CONTRIB", "202608"): {"versoes": 2, "validada": False,
                               "alteracoes": 1,
                               "ultima": "2026-09-12 10:00:00",
                               "alterado_depois": True},
    (A, "ICMS", "202607"): {"versoes": 1, "validada": False, "alteracoes": 0,
                            "ultima": "2026-08-05 10:00:00",
                            "alterado_depois": False},
    (B, "CONTRIB", "202608"): {"versoes": 1, "validada": True,
                               "alteracoes": 0,
                               "ultima": "2026-09-01 10:00:00",
                               "alterado_depois": False},
}


class TestPainelAcervo(unittest.TestCase):
    def test_montar_uma_linha_por_empresa_e_periodo(self):
        linhas = pa.montar(INDICE, RESUMO)
        self.assertEqual([(l.cnpj, l.periodo) for l in linhas],
                         [(A, "202608"), (A, "202607"), (B, "202608")])
        l = linhas[0]
        self.assertEqual(l.icms, pa.Celula(3, True, 4, "2026-09-10 10:00:00"))
        self.assertTrue(l.contrib.alterado_depois)
        self.assertIsNone(linhas[1].contrib)
        self.assertEqual(l.atualizado_em, "2026-09-12 10:00:00")

    def test_filtrar_por_situacao_validado(self):
        linhas = pa.montar(INDICE, RESUMO)
        self.assertEqual([(l.cnpj, l.periodo) for l in
                          pa.filtrar(linhas, situacao="validado")],
                         [(B, "202608")])
        self.assertEqual(len(pa.filtrar(linhas, situacao="nao_validado")), 2)
        self.assertEqual([l.periodo for l in
                          pa.filtrar(linhas, situacao="so_icms")], ["202607"])
        self.assertEqual([l.cnpj for l in
                          pa.filtrar(linhas, situacao="so_contrib")], [B])
        self.assertEqual([l.periodo for l in pa.filtrar(
            linhas, situacao="alterado_depois")], ["202608"])
        self.assertEqual(len(pa.filtrar(linhas, de="202608",
                                        ate="202608")), 2)

    def test_filtrar_busca_nome_ou_cnpj_sem_pontuacao(self):
        linhas = pa.montar(INDICE, RESUMO)
        self.assertEqual({l.cnpj for l in pa.filtrar(linhas, "beta")}, {B})
        self.assertEqual({l.cnpj for l in pa.filtrar(
            linhas, "11.222.333/0001")}, {A})
        self.assertEqual({l.cnpj for l in pa.filtrar(linhas, "112223")}, {A})

    def test_totais(self):
        t = pa.totais(pa.montar(INDICE, RESUMO))
        self.assertEqual(t, {"empresas": 2, "periodos": 3, "validados": 1,
                             "pendentes": 2})

    def test_empresa_cadastrada_sem_arquivo_aparece(self):
        linhas = pa.montar(INDICE, RESUMO,
                           cadastradas={"22333444000172": "GAMA ME", A: "X"})
        gama = [l for l in linhas if l.cnpj == "22333444000172"]
        self.assertEqual(len(gama), 1)
        self.assertEqual((gama[0].nome, gama[0].periodo,
                          gama[0].icms, gama[0].contrib),
                         ("GAMA ME", "", None, None))
        self.assertEqual(len([l for l in linhas if l.cnpj == A]), 2)
        self.assertEqual(pa.totais(linhas)["empresas"], 3)


class TestResumoDoAcervo(unittest.TestCase):
    def setUp(self):
        self._tmp = PastaTemporaria()
        self.p = self._tmp.__enter__()
        self._amb = mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": self.p})
        self._amb.start()

    def tearDown(self):
        self._amb.stop()
        self._tmp.__exit__(None, None, None)

    def _arquivo(self, texto):
        cam = os.path.join(self.p, "x.txt")
        with open(cam, "w", encoding="latin-1") as fh:
            fh.write(texto)
        return cam

    def test_resumo_segue_registro_e_validacao(self):
        versoes.registrar(self._arquivo("a"), A, "ICMS", "202608",
                          "importacao")
        v2, _ = versoes.registrar(self._arquivo("b"), A, "ICMS", "202608",
                                  "salvamento", base=1)
        versoes.marcar_validada(A, "ICMS", "202608", 1)
        r = versoes.resumo_do_acervo()[(A, "ICMS", "202608")]
        self.assertEqual((r["versoes"], r["validada"], r["alterado_depois"]),
                         (2, False, True))
        versoes.marcar_validada(A, "ICMS", "202608", v2["numero"])
        r = versoes.resumo_do_acervo()[(A, "ICMS", "202608")]
        self.assertEqual((r["validada"], r["alterado_depois"]), (True, False))

    def test_remover_o_periodo_tira_do_resumo(self):
        from sped_tables.infra import arquivos
        versoes.registrar(self._arquivo("a"), A, "ICMS", "202608",
                          "importacao")
        self.assertIn((A, "ICMS", "202608"), versoes.resumo_do_acervo())
        arquivos.remover(A, "ICMS", "202608")
        self.assertNotIn((A, "ICMS", "202608"), versoes.resumo_do_acervo())

    def test_resumo_corrompido_nao_vira_resumo_parcial(self):
        versoes.registrar(self._arquivo("a"), A, "ICMS", "202607",
                          "importacao")
        versoes.marcar_validada(A, "ICMS", "202607", 1)
        versoes.resumo_do_acervo()
        with open(os.path.join(versoes.raiz(), versoes.RESUMO), "w") as fh:
            fh.write("{quebrado")
        with mock.patch.object(versoes.dados,
                               "preservar_corrompido") as guardar:
            versoes.registrar(self._arquivo("b"), A, "ICMS", "202608",
                              "importacao")
            resumo = versoes.resumo_do_acervo()
        # é um cache: refaz em silêncio, sem guardar cópia nem avisar
        guardar.assert_not_called()
        self.assertTrue(resumo[(A, "ICMS", "202607")]["validada"])
        self.assertIn((A, "ICMS", "202608"), resumo)

    def test_resumo_do_acervo_com_300_empresas_e_12_periodos_e_rapido(self):
        indice = []
        for n in range(300):
            cnpj = "%014d" % (10 ** 12 + n)
            for m in range(1, 13):
                periodo = "2026%02d" % m
                pasta = versoes.pasta(cnpj, "ICMS", periodo)
                os.makedirs(pasta)
                with open(os.path.join(pasta, versoes.LISTA), "w") as fh:
                    json.dump([{"numero": 1, "criada_em": "2026-01-01",
                                "n_alteracoes": 0, "validada_em": None}], fh)
                indice.append({"cnpj": cnpj, "nome": "E%d" % n,
                               "layout": "ICMS", "periodo": periodo})
        inicio = time.perf_counter()
        resumo = versoes.resumo_do_acervo()          # monta o resumo
        linhas = pa.montar(indice, resumo)
        self.assertEqual(len(linhas), 3600)
        primeira = time.perf_counter() - inicio
        inicio = time.perf_counter()
        pa.montar(indice, versoes.resumo_do_acervo())  # já montado
        self.assertLess(time.perf_counter() - inicio, 2.0)
        self.assertLess(primeira, 10.0)


if __name__ == "__main__":
    unittest.main()
