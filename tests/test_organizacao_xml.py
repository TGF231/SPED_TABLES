# -*- coding: utf-8 -*-
"""Organização dos XMLs no Full System: para onde vai cada XML da pasta
de entrada (domínio) e a execução segura — copiar, conferir, só então
apagar — com a retenção (aplicação)."""

import datetime
import os
import unittest

from sped_tables.dominio import organizacao_xml as org_mod
from sped_tables.dominio.organizacao_xml import Organizacao
from sped_tables.dominio.xml_fiscal import Sonda

A = "11222333000181"
B = "11444777000161"
C = "99888777000166"
CH = "31260811444777000161550010000001231000001238"


def sonda(*cnpjs, tipo="nfe", chave=CH):
    return Sonda(tipo, chave, frozenset(cnpjs))


def org(estrategia="appdata", entrada=os.path.join("E", "entrada"),
        raiz=os.path.join("D", "xmls"), meses=60):
    return Organizacao(estrategia, entrada, raiz, meses)


class TestPlano(unittest.TestCase):
    def test_destino_por_cnpj_e_mes(self):
        o = org()
        origem = os.path.join(o.pasta_entrada, "solto.xml")
        movs, fora = org_mod.planejar([(origem, sonda(A, B), "2026-08")],
                                      {A}, o)
        self.assertEqual(fora, [])
        self.assertEqual(movs, [org_mod.Movimento(
            origem, (os.path.join(o.raiz, A, "2026-08", CH + ".xml"),),
            "empresa")])

    def test_documento_de_duas_empresas_vai_para_as_duas(self):
        o = org()
        movs, _f = org_mod.planejar(
            [(os.path.join(o.pasta_entrada, "x.xml"), sonda(A, B),
              "2026-08")], {A, B}, o)
        self.assertEqual(movs[0].destinos, (
            os.path.join(o.raiz, A, "2026-08", CH + ".xml"),
            os.path.join(o.raiz, B, "2026-08", CH + ".xml")))

    def test_sem_empresa_cadastrada_vai_para_sem_empresa(self):
        o = org()
        movs, _f = org_mod.planejar(
            [(os.path.join(o.pasta_entrada, "x.xml"), sonda(B, C),
              "2026-08")], {A}, o)
        self.assertEqual(movs[0].destinos, (os.path.join(
            o.raiz, org_mod.SEM_EMPRESA, "2026-08", CH + ".xml"),))
        self.assertEqual(movs[0].motivo, "sem empresa")

    def test_evento_guarda_o_nome_do_arquivo(self):
        o = org()
        movs, _f = org_mod.planejar(
            [(os.path.join(o.pasta_entrada, "canc.xml"),
              sonda(B, tipo="evento"), "2026-08")], {B}, o)
        self.assertEqual(movs[0].destinos, (
            os.path.join(o.raiz, B, "2026-08", "canc.xml"),))

    def test_ilegivel_nao_move_e_lista(self):
        o = org()
        origem = os.path.join(o.pasta_entrada, "estranho.xml")
        movs, fora = org_mod.planejar([(origem, None, "")], {A}, o)
        self.assertEqual(movs, [])
        self.assertEqual(fora[0][0], origem)
        self.assertIn("não reconhecido", fora[0][1])

    def test_na_entrada_organiza_dentro_da_propria_pasta(self):
        entrada = os.path.join("E", "entrada")
        o = org("na_entrada", entrada, entrada)
        ja = os.path.join(entrada, A, "2026-08", CH + ".xml")
        sem = os.path.join(entrada, org_mod.SEM_EMPRESA, "2026-08", "y.xml")
        solto = os.path.join(entrada, "sub", "z.xml")
        movs, fora = org_mod.planejar(
            [(ja, sonda(A), "2026-08"), (sem, sonda(C), "2026-08"),
             (solto, sonda(A), "2026-08")], {A}, o)
        self.assertEqual([m.origem for m in movs], [solto])
        self.assertTrue(movs[0].destinos[0].startswith(entrada))
        self.assertEqual(fora, [])

    def test_mes_desconhecido(self):
        o = org()
        movs, _f = org_mod.planejar(
            [(os.path.join(o.pasta_entrada, "x.xml"), sonda(A), "")], {A}, o)
        self.assertIn(org_mod.SEM_DATA, movs[0].destinos[0])

    def test_vencidos_pelo_mes_de_emissao(self):
        hoje = datetime.date(2026, 12, 11)
        arquivos = [("a", "2021-11"), ("b", "2021-12"), ("c", "2026-12"),
                    ("d", org_mod.SEM_DATA)]
        self.assertEqual(org_mod.vencidos(arquivos, hoje, 60), ["a"])

    def test_retencao_none_nunca_vence(self):
        self.assertEqual(org_mod.vencidos([("a", "1990-01")],
                                          datetime.date(2026, 12, 1), None),
                         [])

    def test_aviso_abaixo_de_5_anos(self):
        self.assertIsNone(org_mod.aviso_de_retencao(60))
        self.assertIsNone(org_mod.aviso_de_retencao(None))
        self.assertIn("5 anos", org_mod.aviso_de_retencao(24))

    def test_mes_pela_chave(self):
        self.assertEqual(org_mod.mes_da_chave(CH), "2026-08")
        self.assertEqual(org_mod.mes_da_chave("123"), "")


if __name__ == "__main__":
    unittest.main()
