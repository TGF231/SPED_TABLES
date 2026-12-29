"""Lista de ocorrências: corrigir o registro ali mesmo e ir até ele."""

import os
import tempfile
import unittest
from unittest import mock

from tests import fabrica
from tests.test_interface import _app, _esperar
from sped_tables.dominio import revisao


class TestDialogoOcorrencias(unittest.TestCase):
    def setUp(self):
        _app()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        from sped_tables.dominio.sped_model import SpedDocument
        self.doc = SpedDocument.carregar(
            fabrica.icms_basico().gravar(self.tmp.name))
        self.c170 = next(r for r in self.doc.registros if r.reg == "C170")
        self.ix = self.doc._ix("C170", "CFOP")
        self.prob = revisao.Problema(
            self.c170.uid, "C170", "C",
            "CFOP", "CFOP %s em documento de entrada: deve começar com 1, 2, 3"
            % self.c170.valor(self.ix))

    def _dialogo(self, **kw):
        from sped_tables.interface.dialogos.verificacao import \
            DialogoOcorrencias
        return DialogoOcorrencias("CFOP", [self.prob], kw.pop("ir", None),
                                  **kw)

    def test_texto_nao_fala_de_duplo_clique_e_tem_botao(self):
        dlg = self._dialogo(doc=self.doc)
        from PyQt6.QtWidgets import QLabel
        textos = " ".join(l.text() for l in dlg.findChildren(QLabel))
        self.assertNotIn("Duplo", textos)
        self.assertEqual(dlg.b_ir.text(), "Ir ao registro")
        self.assertTrue(dlg.b_ir.isEnabled())

    def test_campos_do_registro_sem_caixa_em_volta(self):
        """Os campos ficam no fundo do cartão e a área tem a altura deles:
        a área de rolagem pintava o fundo da janela dentro do cartão (a
        faixa escura) e tinha altura fixa, com um vão vazio ou um corte."""
        dlg = self._dialogo(doc=self.doc)
        dlg.resize(1000, 800)
        dlg.show()
        _app().processEvents()
        self.assertEqual(dlg.rolagem.property("role"), "campo")
        corpo = dlg.rolagem.widget()
        alt = corpo.layout().heightForWidth(dlg.rolagem.viewport().width())
        self.assertEqual(dlg.rolagem.height(),
                         min(alt, dlg.ALTURA_MAX_CAMPOS))
        dlg.close()

    def test_ir_ao_registro_chama_a_navegacao(self):
        idas = []
        dlg = self._dialogo(ir=idas.append, doc=self.doc)
        dlg.b_ir.click()
        self.assertEqual(idas, [self.c170.uid])

    def test_corrige_o_campo_e_avisa_a_janela(self):
        alterou = []
        dlg = self._dialogo(doc=self.doc, ao_alterar=lambda: alterou.append(1))
        edt = dict(dlg._editores)[self.ix]
        self.assertEqual(edt.property("erro"), "true")   # o campo acusado
        edt.setText("2102")
        dlg.gravar()
        self.assertEqual(self.c170.valor(self.ix), "2102")
        self.assertEqual(alterou, [1])
        self.assertIn("Corrigido", dlg.tab.item(0, 2).text())

    def test_sem_doc_nao_mostra_o_editor(self):
        dlg = self._dialogo()
        self.assertTrue(dlg.cx_registro.isHidden())
        self.assertTrue(dlg.b_gravar.isHidden())


class TestEstaCerto(unittest.TestCase):
    """O botão só vale para os casos a conferir da seleção."""

    def setUp(self):
        _app()
        from sped_tables.dominio.sped_model import SpedDocument
        self.doc = SpedDocument.de_texto(fabrica.icms_basico().texto())
        self.itens = [r for r in self.doc.registros if r.reg == "C170"]
        self.aceitas = []

    def _dialogo(self, *casos, **kw):
        """`casos`: a chave de cada item; None é erro."""
        from sped_tables.interface.dialogos.verificacao import \
            DialogoOcorrencias
        problemas = [revisao.Problema(
            r.uid, "C170", "C", "x", "caso %d" % i,
            "aviso" if chave else "erro", chave or "")
            for i, (r, chave) in enumerate(zip(self.itens, casos))]

        def aceitar(chaves):
            self.aceitas.append(set(chaves))
            return True
        kw.setdefault("ao_aceitar", aceitar)
        return DialogoOcorrencias("x", problemas, None, doc=self.doc, **kw)

    def _textos(self, dlg):
        return [dlg.tab.item(i, 2).text() for i in
                range(dlg.tab.rowCount())]

    def test_so_aparece_com_caso_a_conferir_e_quem_guarde(self):
        self.assertTrue(self._dialogo(None, None).b_certo.isHidden())
        self.assertTrue(self._dialogo(
            "a", ao_aceitar=None).b_certo.isHidden())
        self.assertFalse(self._dialogo(None, "a").b_certo.isHidden())

    def test_erro_na_selecao_fica(self):
        dlg = self._dialogo(None, "a", "b")
        self.assertFalse(dlg.b_certo.isEnabled())     # o erro escolhido
        dlg.tab.selectAll()
        self.assertTrue(dlg.b_certo.isEnabled())
        dlg.b_certo.click()
        self.assertEqual(self.aceitas, [{"a", "b"}])
        self.assertEqual(self._textos(dlg), ["caso 0"])
        self.assertFalse(dlg.b_certo.isEnabled())

    def test_a_mesma_chave_sai_junto(self):
        dlg = self._dialogo("a", "b", "a")
        dlg.b_certo.click()
        self.assertEqual(self.aceitas, [{"a"}])
        self.assertEqual(self._textos(dlg), ["caso 1"])
        # o registro mostrado é o da linha que ficou
        self.assertIs(dlg._registro, self.itens[1])

    def test_registro_corrigido_nao_se_aceita_mais(self):
        dlg = self._dialogo("a", "b")
        dict(dlg._editores)[self.doc._ix("C170", "CST_ICMS")].setText("020")
        dlg.gravar()
        self.assertFalse(dlg.b_certo.isEnabled())

    def test_aceitar_outro_caso_nao_apaga_o_corrigido(self):
        dlg = self._dialogo("a", "b", "c")
        dict(dlg._editores)[self.doc._ix("C170", "CST_ICMS")].setText("020")
        dlg.gravar()
        dlg.tab.selectRow(1)
        dlg.b_certo.click()
        self.assertEqual(self._textos(dlg), [
            "Corrigido (1 campo(s)). Era: caso 0", "caso 2"])


class TestDicaDaRevisao(unittest.TestCase):
    def test_diz_que_mostra_tambem_o_aceito(self):
        _app()
        from PyQt6.QtWidgets import QLabel
        from sped_tables.interface.dialogos.verificacao import DialogoRevisao
        dlg = DialogoRevisao([], None)
        dicas = [w.text() for w in dlg.findChildren(QLabel)
                 if w.property("role") == "dica"]
        self.assertTrue(any("Está certo" in t for t in dicas), dicas)


class TestIrAoRegistroNoQuick(unittest.TestCase):
    def test_quick_troca_para_a_grade(self):
        _app()
        with tempfile.TemporaryDirectory() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "quick"}):
            from sped_tables.interface.janela import JanelaPrincipal
            j = JanelaPrincipal()
            j.abrir_caminho(fabrica.icms_basico().gravar(p))
            _esperar()
            self.assertIs(j.pilha.currentWidget(), j.tela_inicial)
            c170 = next(r for r in j.doc.registros if r.reg == "C170")
            j.ir_para_registro(c170.uid)
            self.assertIsNot(j.pilha.currentWidget(), j.tela_inicial)
            j.sessao.alterado = False
            j.close()



class TestVerOcorrenciasDoAssistente(unittest.TestCase):
    """O *Ver ocorrências…* do cartão abre as ocorrências **dele**, uma a
    uma — antes abria o resumo da revisão, com outras verificações."""

    def test_abre_a_lista_do_modulo(self):
        _app()
        with tempfile.TemporaryDirectory() as p, mock.patch.dict(
                os.environ, {"SPED_TABLES_DADOS": p,
                             "SPED_TABLES_MODO": "full"}):
            from sped_tables.dominio import assistente as ass
            from sped_tables.interface.janela import JanelaPrincipal
            m = fabrica.icms_basico()
            alvo = next(c for c in m.linhas if c[0] == "C170")
            alvo[m.tabela["C170"].index("COD_ITEM")] = "NAO_EXISTE"
            j = JanelaPrincipal()
            j.abrir_caminho(m.gravar(p))
            _esperar()
            j._etapas_do_assistente(rediagnosticar=True)
            j._acionar_do_assistente(ass.revisar("Correção manual na grade"))
            dlg = j._janelas["ocorrencias_modulo"]
            c170 = next(r for r in j.doc.registros if r.reg == "C170")
            self.assertIn(c170.uid, [x.uid for x in dlg.problemas])
            self.assertTrue(any("NAO_EXISTE" in x.descricao
                                for x in dlg.problemas))
            dlg.close()
            j.sessao.alterado = False
            j.close()


if __name__ == "__main__":
    unittest.main()
