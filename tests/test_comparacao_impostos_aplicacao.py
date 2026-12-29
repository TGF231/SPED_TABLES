# -*- coding: utf-8 -*-
"""O outro SPED do mês: achar no acervo, histórico e gravação."""

import os
import unittest
from unittest import mock

from sped_tables.aplicacao import comparacao_impostos as app
from sped_tables.aplicacao.sessao import ArquivoMudouPorFora, Sessao
from sped_tables.dominio import comparacao_impostos as ci
from sped_tables.dominio.sped_model import SobraDepoisDoFim, SpedDocument
from sped_tables.infra import arquivos, versoes
from tests import fabrica
from tests.fabrica import CNPJ_TESTE, PastaTemporaria
from tests.test_comparacao_impostos import CHV, _cfop, _contrib_par

MUD = ci.Mudanca("itens", (CHV, "1"), "CFOP", "1102", "1403")
ROTULO = "Correções do SPED ICMS/IPI"


def _ler(caminho):
    with open(caminho, "rb") as fh:
        return fh.read()


class Base(unittest.TestCase):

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

    def importar(self, montador, nome):
        """Grava e abre (importa) pela sessão, como a janela faz."""
        caminho = montador.gravar(self.pasta, nome)
        s = Sessao()
        s.abrir(caminho)
        return s, caminho

    def par(self):
        si, ci_ = self.importar(fabrica.icms_basico(), "icms.txt")
        sc, cc = self.importar(_contrib_par(), "contrib.txt")
        return (si, ci_), (sc, cc)


class TestOutros(Base):

    def test_outros_casa_pela_raiz_e_pelo_c010(self):
        self.par()
        o, = app.outros(CNPJ_TESTE, "ICMS", "202608")
        self.assertEqual((o.layout, o.estab), ("CONTRIB", CNPJ_TESTE))
        o, = app.outros(CNPJ_TESTE, "CONTRIB", "202608")
        self.assertEqual((o.layout, o.estab), ("ICMS", CNPJ_TESTE))
        self.assertEqual(app.outros("99888777000100", "ICMS", "202608"), [])
        self.assertEqual(app.outros(CNPJ_TESTE, "ICMS", "202609"), [])

    def test_filial_sem_c010_no_contrib_nao_casa(self):
        self.par()
        self.assertEqual(app.outros("11222333000262", "ICMS", "202608"), [])


class TestLevar(Base):

    def test_levar_grava_e_vira_versao(self):
        _, (_sc, cc) = self.par()
        o, = app.outros(CNPJ_TESTE, "ICMS", "202608")
        res = app.levar(o, o.estab, [MUD], "", ROTULO)
        self.assertEqual(res.aplicadas, [MUD])
        self.assertEqual(_cfop(SpedDocument.carregar(cc)), "1403")
        lista = versoes.listar(CNPJ_TESTE, "CONTRIB", "202608")
        self.assertEqual(len(lista), 2)
        self.assertEqual(lista[-1]["acoes"], [ROTULO])
        # a gravação é a nova última versão: levar de novo não recusa
        o2, = app.outros(CNPJ_TESTE, "ICMS", "202608")
        self.assertEqual(o2.numero, 2)
        self.assertEqual(app.levar(o2, o2.estab, [MUD], "", ROTULO)
                         .ja_estavam, [MUD])

    def test_levar_recusa_se_mudou_por_fora(self):
        _, (_sc, cc) = self.par()
        o, = app.outros(CNPJ_TESTE, "ICMS", "202608")
        with open(cc, "ab") as fh:
            fh.write(b"\r\n")
        antes = _ler(cc)
        with self.assertRaises(app.OutroIndisponivel):
            app.levar(o, o.estab, [MUD], "", ROTULO)
        self.assertEqual(_ler(cc), antes)

    def test_levar_recusa_se_aberto(self):
        _, (_sc, cc) = self.par()
        o, = app.outros(CNPJ_TESTE, "ICMS", "202608")
        with self.assertRaises(app.OutroIndisponivel):
            app.levar(o, o.estab, [MUD], cc, ROTULO)

    def test_levar_recusa_outro_com_sobra_depois_do_9999(self):
        cc = _contrib_par().gravar(self.pasta, "contrib.txt")
        with open(cc, encoding="latin-1", newline="") as fh:
            c100 = next(l for l in fh if l.startswith("|C100|"))
        with open(cc, "ab") as fh:
            fh.write(c100.encode("latin-1"))
        Sessao().abrir(cc)
        antes = _ler(cc)
        o, = app.outros(CNPJ_TESTE, "ICMS", "202608")
        with self.assertRaises(SobraDepoisDoFim):
            app.levar(o, o.estab, [MUD], "", ROTULO)
        self.assertEqual(_ler(cc), antes)

    def test_sem_aplicadas_nao_grava(self):
        _, (_sc, cc) = self.par()
        o, = app.outros(CNPJ_TESTE, "ICMS", "202608")
        conflito = ci.Mudanca("itens", (CHV, "1"), "CFOP", "2102", "1403")
        res = app.levar(o, o.estab, [conflito], "", ROTULO)
        self.assertEqual(len(res.conflitos), 1)
        self.assertEqual(len(versoes.listar(CNPJ_TESTE, "CONTRIB",
                                            "202608")), 1)


class TestHistorico(Base):

    def test_corrigidos_pelo_historico(self):
        (si, _ci), _ = self.par()
        self.assertEqual(app.corrigidos(CNPJ_TESTE, "ICMS", "202608",
                                        CNPJ_TESTE), frozenset())
        c170 = next(r for r in si.doc.registros if r.reg == "C170")
        c170.set_valor(si.doc._ix("C170", "CFOP"), "1403")
        si.salvar()
        self.assertIn(("itens", (CHV, "1"), "CFOP"),
                      app.corrigidos(CNPJ_TESTE, "ICMS", "202608",
                                     CNPJ_TESTE))
        o, = app.outros(CNPJ_TESTE, "CONTRIB", "202608")
        self.assertEqual(app.mudancas_desde_importacao(o, CNPJ_TESTE), [MUD])


class TestReexportado(Base):
    """O ERP exporta de novo o arquivo da importação: o conteúdo volta ao de
    uma versão antiga, e é ela a atual (não a última da lista)."""

    def test_volta_ao_conteudo_da_importacao(self):
        _, (sc, cc) = self.par()
        original = _ler(cc)
        c170 = next(r for r in sc.doc.registros if r.reg == "C170")
        c170.set_valor(sc.doc._ix("C170", "CFOP"), "1403")
        sc.salvar()
        with open(cc, "wb") as fh:
            fh.write(original)
        o, = app.outros(CNPJ_TESTE, "ICMS", "202608")
        self.assertEqual(o.numero, 1)
        self.assertEqual(_cfop(SpedDocument.carregar(o.caminho_versao)),
                         "1102")
        self.assertEqual(app.corrigidos(CNPJ_TESTE, "CONTRIB", "202608",
                                        CNPJ_TESTE), frozenset())
        self.assertEqual(app.mudancas_desde_importacao(o, CNPJ_TESTE), [])
        self.assertEqual(app.levar(o, o.estab, [MUD], "", ROTULO).aplicadas,
                         [MUD])


class TestSessao(Base):

    def test_arquivamento_falhando_nao_acusa_mudanca_no_disco(self):
        s, _ = self.importar(fabrica.icms_basico(), "icms.txt")
        with mock.patch.object(arquivos, "arquivar",
                               side_effect=OSError("disco cheio")):
            c170 = next(r for r in s.doc.registros if r.reg == "C170")
            c170.set_valor(s.doc._ix("C170", "CFOP"), "1403")
            s.salvar()
            c170.set_valor(s.doc._ix("C170", "CFOP"), "1102")
            s.salvar()                  # não levanta ArquivoMudouPorFora
        self.assertFalse(s.alterado)

    def test_salvar_confere_o_disco(self):
        s, caminho = self.importar(fabrica.icms_basico(), "icms.txt")
        with open(caminho, "ab") as fh:
            fh.write(b"\r\n")
        with self.assertRaises(ArquivoMudouPorFora):
            s.salvar()
        s.salvar(sobrescrever=True)
        self.assertFalse(s.alterado)

    def test_mudancas_do_salvamento(self):
        s, _ = self.importar(fabrica.icms_basico(), "icms.txt")
        c170 = next(r for r in s.doc.registros if r.reg == "C170")
        c170.set_valor(s.doc._ix("C170", "CFOP"), "1403")
        s.salvar()
        self.assertEqual(s.mudancas_do_salvamento, {CNPJ_TESTE: [MUD]})
        s.salvar()
        self.assertEqual(s.mudancas_do_salvamento, {CNPJ_TESTE: []})

    def test_restaurar_e_salvar_oferece_levar_a_diferenca(self):
        s, _ = self.importar(fabrica.icms_basico(), "icms.txt")
        c170 = next(r for r in s.doc.registros if r.reg == "C170")
        c170.set_valor(s.doc._ix("C170", "CFOP"), "1403")
        s.salvar()
        s.restaurar(1)
        s.salvar()
        volta = ci.Mudanca("itens", (CHV, "1"), "CFOP", "1403", "1102")
        self.assertEqual(s.mudancas_do_salvamento, {CNPJ_TESTE: [volta]})

    def test_quick_nao_tira_os_fatos(self):
        caminho = fabrica.icms_basico().gravar(self.pasta, "q.txt")
        s = Sessao(arquivar=False)
        with mock.patch.object(ci, "fatos") as fatos:
            s.abrir(caminho)
            s.salvar()
        fatos.assert_not_called()

    def test_quick_sem_acervo_nao_confere(self):
        caminho = fabrica.icms_basico().gravar(self.pasta, "q.txt")
        s = Sessao(arquivar=False)
        s.abrir(caminho)
        with open(caminho, "ab") as fh:
            fh.write(b"\r\n")
        s.salvar()                      # sem versão de partida: não confere
        self.assertEqual(arquivos.carregar_indice(), [])


if __name__ == "__main__":
    unittest.main()
