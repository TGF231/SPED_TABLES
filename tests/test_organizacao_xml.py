# -*- coding: utf-8 -*-
"""Organização dos XMLs no Full System: para onde vai cada XML da pasta
de entrada (domínio) e a execução segura — copiar, conferir, só então
apagar — com a retenção (aplicação)."""

import datetime
import os
import unittest
from unittest import mock

from sped_tables.dominio import organizacao_xml as org_mod
from sped_tables.dominio.organizacao_xml import Organizacao
from sped_tables.aplicacao import leitura_xml
from sped_tables.aplicacao import organizacao_xml as caso
from sped_tables.dominio import xml_fiscal as xf
from sped_tables.dominio.xml_fiscal import Sonda
from tests.fabrica import PastaTemporaria, nfe_xml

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

    def test_evento_vai_tambem_para_a_destinataria_da_nota(self):
        """Cancelamento da nota do fornecedor: a empresa que recebeu a
        nota precisa do evento, senão a entrada cancelada vale."""
        o = org()
        movs, _f = org_mod.planejar([
            (os.path.join(o.pasta_entrada, "nota.xml"), sonda(B, A),
             "2026-08"),
            (os.path.join(o.pasta_entrada, "canc.xml"),
             sonda(B, tipo="evento"), "2026-08")], {A}, o)
        self.assertEqual(movs[1].destinos, (
            os.path.join(o.raiz, A, "2026-08", "canc.xml"),))

    def test_evento_sem_cnpj_vai_para_a_emitente_pela_chave(self):
        o = org()
        movs, _f = org_mod.planejar(
            [(os.path.join(o.pasta_entrada, "canc.xml"),
              sonda(tipo="evento"), "2026-08")], {B}, o)
        self.assertEqual(movs[0].destinos, (
            os.path.join(o.raiz, B, "2026-08", "canc.xml"),))

    def test_sonda_do_evento_le_o_cnpj_do_destinatario(self):
        from sped_tables.dominio import xml_fiscal as xf
        texto = ("<procEventoNFe><evento><infEvento><CNPJ>%s</CNPJ>"
                 "<chNFe>%s</chNFe><tpEvento>110111</tpEvento></infEvento>"
                 "</evento><retEvento><infEvento><cStat>135</cStat>"
                 "<CNPJDest>%s</CNPJDest></infEvento></retEvento>"
                 "</procEventoNFe>" % (B, CH, A))
        self.assertEqual(xf.sondar(texto.encode()).cnpjs, frozenset({A, B}))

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


def chave(emit, n, aamm="2608"):
    return "31%s%s55001%09d1%08d8" % (aamm, emit, n, n)


def nota(emit, dest, n, aamm="2608"):
    return nfe_xml(chave=chave(emit, n, aamm), nnf=str(n),
                   emit=(emit, "EMIT"), dest=(dest, "DEST"))


def gravar(caminho, texto):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as fh:
        fh.write(texto)
    return caminho


def ler(caminho):
    with open(caminho, encoding="utf-8") as fh:
        return fh.read()


class TestExecucao(unittest.TestCase):
    def setUp(self):
        self._tmp = PastaTemporaria()
        p = self._tmp.__enter__()
        self.entrada = os.path.join(p, "entrada")
        self.raiz = os.path.join(p, "dados", "xmls")
        os.makedirs(self.entrada)
        self.org = Organizacao(org_mod.APPDATA, self.entrada, self.raiz, 60)

    def tearDown(self):
        self._tmp.__exit__(None, None, None)

    def destino(self, cnpj, emit, n, mes="2026-08"):
        return os.path.join(self.raiz, cnpj, mes, chave(emit, n) + ".xml")

    def test_recortar_copia_confere_e_so_depois_apaga(self):
        origem = gravar(os.path.join(self.entrada, "1.xml"), nota(B, A, 1))
        with mock.patch.object(caso.shutil, "copyfile",
                               side_effect=OSError("disco cheio")):
            rel = caso.organizar(self.org, {A})
        self.assertTrue(os.path.exists(origem))
        self.assertFalse(os.path.exists(self.destino(A, B, 1)))
        self.assertEqual(rel.movidos, 0)
        self.assertIn("disco cheio", rel.nao_movidos[0][1])
        rel = caso.organizar(self.org, {A})
        self.assertFalse(os.path.exists(origem))
        self.assertEqual(ler(self.destino(A, B, 1)), nota(B, A, 1))
        self.assertEqual(rel.movidos, 1)

    def test_copia_que_nao_confere_nao_apaga(self):
        origem = gravar(os.path.join(self.entrada, "1.xml"), nota(B, A, 1))

        def estraga(de, para):
            with open(para, "w") as fh:
                fh.write("pela metade")
        with mock.patch.object(caso.shutil, "copyfile", estraga):
            rel = caso.organizar(self.org, {A})
        self.assertTrue(os.path.exists(origem))
        self.assertFalse(os.path.exists(self.destino(A, B, 1)))
        self.assertEqual(len(rel.nao_movidos), 1)

    def test_duas_empresas_e_sem_empresa(self):
        gravar(os.path.join(self.entrada, "a.xml"), nota(B, A, 1))
        gravar(os.path.join(self.entrada, "c.xml"), nota(C, "22333444000172", 2))
        rel = caso.organizar(self.org, {A, B})
        self.assertTrue(os.path.exists(self.destino(A, B, 1)))
        self.assertTrue(os.path.exists(self.destino(B, B, 1)))
        self.assertTrue(os.path.exists(os.path.join(
            self.raiz, org_mod.SEM_EMPRESA, "2026-08", chave(C, 2) + ".xml")))
        self.assertEqual((rel.movidos, rel.sem_empresa), (2, 1))
        self.assertEqual(os.listdir(self.entrada), [])

    def test_conteudo_igual_apaga_a_repetida(self):
        gravar(self.destino(A, B, 1), nota(B, A, 1))
        origem = gravar(os.path.join(self.entrada, "1.xml"), nota(B, A, 1))
        rel = caso.organizar(self.org, {A})
        self.assertFalse(os.path.exists(origem))
        self.assertEqual((rel.movidos, rel.repetidos), (0, 1))

    def test_conteudo_diferente_guarda_os_dois_e_aponta(self):
        gravar(self.destino(A, B, 1), "<antigo/>")
        origem = gravar(os.path.join(self.entrada, "1.xml"), nota(B, A, 1))
        rel = caso.organizar(self.org, {A})
        self.assertFalse(os.path.exists(origem))
        self.assertEqual(ler(self.destino(A, B, 1)), "<antigo/>")
        self.assertEqual(len(rel.conflitos), 1)
        self.assertEqual(ler(rel.conflitos[0]), nota(B, A, 1))

    def test_ilegivel_fica_na_entrada(self):
        origem = gravar(os.path.join(self.entrada, "x.xml"), "lixo")
        rel = caso.organizar(self.org, {A})
        self.assertTrue(os.path.exists(origem))
        self.assertEqual(rel.nao_movidos[0][0], origem)
        self.assertEqual(caso.esperando(self.org), 1)

    def test_na_entrada_organiza_e_conta_so_os_soltos(self):
        o = Organizacao(org_mod.NA_ENTRADA, self.entrada, self.entrada, 60)
        gravar(os.path.join(self.entrada, "sub", "1.xml"), nota(B, A, 1))
        gravar(os.path.join(self.entrada, "2.xml"), nota(B, A, 2))
        self.assertEqual(caso.esperando(o), 2)
        caso.organizar(o, {A})
        self.assertEqual(caso.esperando(o), 0)
        self.assertTrue(os.path.exists(os.path.join(
            self.entrada, A, "2026-08", chave(B, 2) + ".xml")))

    def test_retencao_so_apaga_o_que_a_previa_listou(self):
        velho = gravar(os.path.join(self.raiz, A, "2020-01", "v.xml"), "x")
        novo = gravar(os.path.join(self.raiz, A, "2026-08", "n.xml"), "x")
        hoje = datetime.date(2026, 12, 11)
        previa = caso.previa_retencao(self.org, hoje)
        self.assertEqual(previa, [velho])
        tarde = gravar(os.path.join(self.raiz, B, "2019-01", "t.xml"), "x")
        fora = gravar(os.path.join(self.entrada, "2019-01.xml"), "x")
        self.assertEqual(caso.aplicar_retencao(self.org, previa + [fora]), 1)
        self.assertFalse(os.path.exists(velho))
        for resta in (novo, tarde, fora):
            self.assertTrue(os.path.exists(resta))

    def test_retencao_nunca(self):
        gravar(os.path.join(self.raiz, A, "1990-01", "v.xml"), "x")
        o = Organizacao(org_mod.APPDATA, self.entrada, self.raiz, None)
        self.assertEqual(caso.previa_retencao(o, datetime.date.today()), [])

    def test_full_le_so_a_pasta_do_cnpj(self):
        for cnpj, emit in ((A, B), (B, C), (C, B)):
            for n in range(1, 4):
                gravar(self.destino(cnpj, emit, n), nota(emit, cnpj, n))
        lidos = []
        original = xf.ler_arquivos_da_empresa

        def espiao(itens):
            lidos.extend(os.path.relpath(c, self.raiz).split(os.sep)[0]
                         for c, _cnpj, _d in itens)
            return original(itens)
        with mock.patch.object(xf, "ler_arquivos_da_empresa", espiao):
            lote = leitura_xml.ler_fontes(
                leitura_xml.fontes_organizadas(self.org, A), A)
        self.assertEqual(set(lidos), {A})
        self.assertEqual(len(lote.nfes), 3)

    def test_sem_pasta_organizada_nao_ha_fonte(self):
        self.assertEqual(leitura_xml.fontes_organizadas(self.org, A), [])
        self.assertEqual(leitura_xml.fontes_organizadas(None, A), [])


if __name__ == "__main__":
    unittest.main()
