# -*- coding: utf-8 -*-
"""Leitura de XMLs por fontes (pastas e banco do ERP) filtrada pela
empresa: sonda o CNPJ antes de ler, junta as fontes sem repetir documento
e não deixa uma fonte que falha derrubar a outra."""

import os
import unittest
from unittest import mock

from sped_tables.aplicacao import leitura_xml
from sped_tables.dominio import xml_fiscal as xf
from sped_tables.dominio.erp import Conexao
from sped_tables.dominio.fontes_xml import FonteXml
from sped_tables.infra import indice_xml
from tests.fabrica import (CNPJ_TESTE, PastaTemporaria, cte_xml,
                           evento_cancelamento_xml, nfe_xml)

A = CNPJ_TESTE                 # a empresa apurada
B = "11444777000161"           # fornecedor
C = "99888777000166"           # outra empresa da pasta geral


def chave(emit, n):
    return "312608%s55001%09d1%08d8" % (emit, n, n)


def gravar(pasta, nome, texto, codificacao="utf-8"):
    caminho = os.path.join(pasta, nome)
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding=codificacao) as fh:
        fh.write(texto)
    return caminho


def nota(emit, dest, n, **k):
    return nfe_xml(chave=chave(emit, n), nnf=str(n), emit=(emit, "EMIT"),
                   dest=(dest, "DEST") if dest else None, **k)


class _Pasta(unittest.TestCase):
    def setUp(self):
        self._tmp = PastaTemporaria()
        self.pasta = self._tmp.__enter__()

    def tearDown(self):
        self._tmp.__exit__(None, None, None)

    def ler(self, fontes, **k):
        return leitura_xml.ler_fontes(fontes, A, **k)


class TestSonda(unittest.TestCase):
    def test_sonda_acha_emitente_e_destinatario_sem_parse_completo(self):
        s = xf.sondar(nota(B, A, 1).encode("utf-8"))
        self.assertEqual((s.tipo, s.chave, s.cnpjs),
                         ("nfe", chave(B, 1), frozenset({A, B})))

    def test_sonda_de_nfce_sem_destinatario(self):
        s = xf.sondar(nota(A, None, 2, mod="65").encode("utf-8"))
        self.assertEqual(s.cnpjs, frozenset({A}))

    def test_sonda_de_cte_acha_tomador(self):
        s = xf.sondar(cte_xml(emit=(C, "TRANSP"), rem=(B, "R"),
                              dest=("22333444000172", "D"),
                              toma4=(A, "TOMADOR")).encode("utf-8"))
        self.assertEqual(s.tipo, "cte")
        self.assertIn(A, s.cnpjs)
        self.assertIn(C, s.cnpjs)

    def test_sonda_de_evento(self):
        s = xf.sondar(evento_cancelamento_xml(chave(B, 3)).encode("utf-8"))
        self.assertEqual((s.tipo, s.chave), ("evento", chave(B, 3)))

    def test_sonda_devolve_none_em_formato_estranho(self):
        texto = nota(B, A, 4)
        truncado = texto[:texto.index("</emit>")].encode("utf-8")
        self.assertIsNone(xf.sondar(truncado))
        self.assertIsNone(xf.sondar(texto.encode("utf-16")))
        self.assertIsNone(xf.sondar(b"isto nao e xml"))


class TestLoteSemChave(unittest.TestCase):
    def _doc(self, texto, nome):
        return (nome, xf.documento_de_bytes(texto.encode(), nome), None)

    def test_entrada_sem_chave_do_erp_e_a_mesma_da_pasta(self):
        """O ERP exporta a entrada sem chave; a pasta tem o XML autorizado:
        é uma nota só."""
        lote = xf.montar_lote([
            self._doc(nota(B, A, 1), "pasta.xml"),
            self._doc(nfe_xml(chave="", nnf="0001", emit=(B, "F"),
                              dest=(A, "E")), "erp.xml")])
        self.assertEqual(len(lote.nfes), 1)
        self.assertEqual(lote.sem_chave, [])
        self.assertEqual(len(lote.repetidos), 1)

    def test_erp_com_o_fornecedor_no_destinatario_tambem_casa(self):
        lote = xf.montar_lote([
            self._doc(nota(B, A, 1), "pasta.xml"),
            self._doc(nfe_xml(chave="", nnf="1", emit=(A, "E"),
                              dest=(B, "F")), "erp.xml")])
        self.assertEqual(lote.sem_chave, [])

    def test_sem_chave_nao_casa_com_venda_da_propria_empresa(self):
        """A venda 1/1 de A para B e a compra 1/1 de B para A, mesmo valor:
        notas diferentes."""
        lote = xf.montar_lote([
            self._doc(nota(A, B, 1), "venda.xml"),
            self._doc(nfe_xml(chave="", nnf="1", emit=(B, "F"),
                              dest=(A, "E")), "erp.xml")], empresa=A)
        self.assertEqual(len(lote.sem_chave), 1)
        lote = xf.montar_lote([
            self._doc(nota(A, C, 1), "venda.xml"),
            self._doc(nfe_xml(chave="", nnf="1", emit=(B, "F"),
                              dest=(A, "E")), "erp.xml")])
        self.assertEqual(len(lote.sem_chave), 1)

    def test_sem_chave_de_fornecedores_diferentes_nao_se_fundem(self):
        lote = xf.montar_lote([
            self._doc(nfe_xml(chave="", nnf="1", emit=(A, "E"),
                              dest=(B, "F")), "1.xml"),
            self._doc(nfe_xml(chave="", nnf="1", emit=(A, "E"),
                              dest=(C, "G")), "2.xml")])
        self.assertEqual(len(lote.sem_chave), 2)


class TestLerFontes(_Pasta):
    def _pasta_geral(self):
        for n in range(1, 4):
            gravar(self.pasta, "a/%d.xml" % n, nota(B, A, n))        # de A
        for n in range(4, 8):
            gravar(self.pasta, "c/%d.xml" % n, nota(C, B, n))        # outras
        gravar(self.pasta, "a/saida.xml", nota(A, None, 9, mod="65"))

    def test_pasta_geral_so_le_documentos_da_empresa(self):
        self._pasta_geral()
        lidos = []
        original = xf._documento

        def espiao(root, caminho):
            lidos.append(os.path.basename(caminho))
            return original(root, caminho)
        with mock.patch.object(xf, "_documento", espiao):
            lote = self.ler([FonteXml("pasta", self.pasta)])
        self.assertEqual(len(lote.nfes), 4)
        self.assertEqual(lote.ignorados_por_empresa, 4)
        self.assertEqual(sorted(lidos),
                         ["1.xml", "2.xml", "3.xml", "saida.xml"])

    def test_documento_de_sonda_none_e_lido_inteiro(self):
        self._pasta_geral()
        with mock.patch.object(xf, "sondar", lambda bruto: None):
            lote = self.ler([FonteXml("pasta", self.pasta)])
        # lido inteiro e filtrado depois: nada some, nada de outra empresa
        self.assertEqual(len(lote.nfes), 4)
        self.assertEqual(lote.ignorados_por_empresa, 4)

    def test_subpasta_inacessivel_deixa_a_fonte_incompleta(self):
        """Subpasta sem permissão (ou rede que cai no meio da varredura) não
        pode sumir em silêncio: a leitura parcial não parece completa."""
        self._pasta_geral()
        walk = os.walk

        def walk_com_falha(pasta, onerror=None, **k):
            if onerror is not None:
                onerror(PermissionError(13, "Acesso negado",
                                        os.path.join(pasta, "trancada")))
            return walk(pasta, onerror=onerror, **k)
        with mock.patch.object(xf.os, "walk", walk_com_falha):
            lote = self.ler([FonteXml("pasta", self.pasta)])
            soltos = xf.lidos_da_pasta(self.pasta)
        self.assertEqual(len(lote.nfes), 4)
        falhas = leitura_xml.falhas_de_fonte(lote)
        self.assertEqual(len(falhas), 1)
        self.assertIn("trancada", falhas[0][1])
        self.assertTrue(any(nome == "trancada" and "inacessível" in erro
                            for nome, _d, erro in soltos))

    def test_pasta_e_erp_com_a_mesma_nota_contam_uma_vez(self):
        gravar(self.pasta, "1.xml", nota(B, A, 1))
        repetida = xf.documento_de_bytes(nota(B, A, 1).encode(), "1.xml")
        nova = xf.documento_de_bytes(nota(B, A, 2).encode(), "2.xml")
        cfg = mock.Mock(conexoes=[Conexao(nome="Loja")])
        with mock.patch("sped_tables.aplicacao.erp.lidos_do_erp",
                        lambda *a, **k: [("1.xml", repetida, None),
                                         ("2.xml", nova, None)]):
            lote = self.ler([FonteXml("pasta", self.pasta),
                             FonteXml("erp", "Loja")], erp_cfg=cfg,
                            periodo=("01082026", "31082026"))
        self.assertEqual(sorted(n.nnf for n in lote.nfes), ["1", "2"])
        self.assertEqual(len(lote.repetidos), 1)

    def test_nota_sem_chave_nas_duas_fontes_dedupa(self):
        sem = nfe_xml(chave="", nnf="77", emit=(B, "F"), dest=(A, "E"))
        gravar(self.pasta, "x/77.xml", sem)
        gravar(self.pasta, "y/77.xml", sem)
        lote = self.ler([FonteXml("pasta", self.pasta)])
        self.assertEqual(len(lote.sem_chave), 1)
        self.assertEqual(len(lote.repetidos), 1)

    def test_evento_de_cancelamento_segue_a_nota(self):
        gravar(self.pasta, "1.xml", nota(B, A, 1))
        gravar(self.pasta, "1-canc.xml", evento_cancelamento_xml(chave(B, 1)))
        gravar(self.pasta, "5.xml", nota(C, B, 5))
        gravar(self.pasta, "5-canc.xml", evento_cancelamento_xml(chave(C, 5)))
        lote = self.ler([FonteXml("pasta", self.pasta)])
        self.assertTrue(lote.nfes[0].cancelada)
        self.assertEqual([e.chave for e in lote.eventos], [chave(B, 1)])

    def test_fonte_que_falha_nao_derruba_a_outra(self):
        gravar(self.pasta, "1.xml", nota(B, A, 1))
        sumida = os.path.join(self.pasta, "nao-existe")
        lote = self.ler([FonteXml("pasta", sumida),
                         FonteXml("pasta", self.pasta),
                         FonteXml("erp", "Sem cadastro")])
        self.assertEqual(len(lote.nfes), 1)
        motivos = dict(lote.erros)
        self.assertIn("fonte pasta %s" % sumida, motivos)
        self.assertIn("fonte banco do ERP (Sem cadastro)", motivos)

    def test_indice_evita_resondar_o_mesmo_arquivo(self):
        self._pasta_geral()
        fonte = [FonteXml("pasta", self.pasta)]
        self.ler(fonte)
        chamadas = []
        original = xf.sondar

        def conta(bruto):
            chamadas.append(1)
            return original(bruto)
        with mock.patch.object(xf, "sondar", conta):
            lote = self.ler(fonte)
            self.assertEqual(chamadas, [])
            self.assertEqual(lote.ignorados_por_empresa, 4)
            self.assertEqual(len(lote.nfes), 4)
            # arquivo trocado é sondado de novo
            gravar(self.pasta, "c/4.xml", nota(C, A, 4, cfop="5405"))
            lote = self.ler(fonte)
        self.assertEqual(len(chamadas), 1)
        self.assertEqual(len(lote.nfes), 5)

    def test_indice_ilegivel_nao_impede_a_leitura(self):
        self._pasta_geral()
        with mock.patch.object(indice_xml, "caminho",
                               lambda: os.path.join(self.pasta, "a")):
            lote = self.ler([FonteXml("pasta", self.pasta)])
        self.assertEqual(len(lote.nfes), 4)

    def test_muitos_arquivos_em_processos(self):
        """Acima de `paralelo.MINIMO_PROCESSOS` a leitura vai para
        processos filhos: a unidade de trabalho tem de atravessar."""
        for n in range(1, 141):
            gravar(self.pasta, "a/%d.xml" % n, nota(B, A, n))
            gravar(self.pasta, "c/%d.xml" % n, nota(C, B, 1000 + n))
        lote = self.ler([FonteXml("pasta", self.pasta)])
        self.assertEqual(len(lote.nfes), 140)
        self.assertEqual(lote.ignorados_por_empresa, 140)

    def test_descricao_diz_fontes_repetidos_e_ignorados(self):
        self._pasta_geral()
        gravar(self.pasta, "copia/1.xml", nota(B, A, 1))
        fontes = [FonteXml("pasta", self.pasta)]
        lote = self.ler(fontes)
        self.assertEqual(
            leitura_xml.descrever(fontes, lote),
            "pasta %s — 4 documento(s), 1 repetido(s), 4 de outras "
            "empresas ignorado(s)" % self.pasta)
        lote.erros.append(("fonte pasta X", "sumiu"))
        self.assertEqual(
            leitura_xml.descrever(fontes + [FonteXml("pasta", "X")], lote),
            "2 fontes — 4 documento(s), 1 repetido(s), 4 de outras "
            "empresas ignorado(s); 1 fonte(s) com falha")

    def test_ler_pasta_fiscal_continua_lendo_tudo(self):
        self._pasta_geral()
        lote = xf.ler_pasta_fiscal(self.pasta)
        self.assertEqual(len(lote.nfes), 8)
        self.assertEqual(getattr(lote, "ignorados_por_empresa", 0), 0)


if __name__ == "__main__":
    unittest.main()
