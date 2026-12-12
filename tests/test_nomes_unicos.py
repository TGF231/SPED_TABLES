# -*- coding: utf-8 -*-
"""Um nome só por ferramenta: o módulo do Diagnóstico e do Assistente, o
caminho "Ferramentas → Grupo → Nome", o título da ferramenta aberta e o
botão de próximo passo usam o nome da tabela de ações."""

import os
import re
import unittest
from unittest import mock

from sped_tables.dominio import diagnostico, regras_guia
from sped_tables.interface import acoes
from tests.fabrica import PastaTemporaria, contrib_basico
from tests.test_interface import _app, _esperar

CAMINHO = re.compile(r"Ferramentas → ([^→]+?) → ([^→(]+)")


def _textos_do_dominio():
    textos = [onde for _m, onde in diagnostico.MODULOS.values()]
    textos.append(diagnostico.FUNDIR_CHAVES[1])
    textos += [regras_guia.RECALCULAR_C190[1], regras_guia.RECALCULAR_E110[1],
               regras_guia.ALTERAR_DATAS[1]]
    textos += [r.onde for r in regras_guia.REGRAS if r.onde]
    return textos


class TestNomesUnicos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def _janela(self, p, modo="quick"):
        from sped_tables.interface.janela import JanelaPrincipal
        with mock.patch.dict(os.environ, {"SPED_TABLES_DADOS": p,
                                          "SPED_TABLES_MODO": modo}):
            j = JanelaPrincipal()
            self.assertTrue(j.abrir_caminho(contrib_basico().gravar(p)))
            _esperar()
        return j

    def test_modulo_que_e_ferramenta_tem_o_nome_dela(self):
        metodo_de = {a.metodo: a for a in acoes.ACOES}
        with PastaTemporaria() as p:
            j = self._janela(p, "full")
            for modulo, fn in j._acoes_dos_modulos().items():
                a = metodo_de.get(getattr(fn, "__name__", ""))
                if a is not None:
                    self.assertEqual(modulo, acoes.nome(a))
            j.sessao.alterado = False
            j.close()

    def test_caminhos_citados_existem(self):
        titulos = dict((t, g) for g, t in acoes.GRUPOS)
        achados = 0
        for texto in _textos_do_dominio():
            for grupo, nome in CAMINHO.findall(texto):
                achados += 1
                with self.subTest(texto=texto):
                    self.assertIn(grupo.strip(), titulos)
                    nomes = [acoes.nome(a) for a in acoes.ACOES
                             if a.onde == titulos[grupo.strip()]]
                    self.assertTrue(
                        any(nome.strip().startswith(n) or
                            n.startswith(nome.strip()) for n in nomes),
                        nome)
        self.assertGreater(achados, 10)

    def test_titulo_da_ferramenta_e_o_nome(self):
        with PastaTemporaria() as p:
            j = self._janela(p)
            j.act_alterar_pis_cofins.trigger()
            self.assertEqual(j.tela_inicial.lbl_ferramenta.text(),
                             "Trocar CST e alíquota de PIS/COFINS em lote")
            j.sessao.alterado = False
            j.close()

    def test_proximo_passo_usa_o_nome_e_a_acao(self):
        with PastaTemporaria() as p:
            j = self._janela(p)
            j.act_alterar_pis_cofins.trigger()
            dlg = j._janelas["DialogoAlterarPisCofins"]
            dlg.cb_tipo.setCurrentIndex(1)
            dlg.ed_notas.setText("1")
            dlg.ed_cst_para.setText("70")
            dlg.rb_base[2].setChecked(True)
            dlg.accept()
            tela = j.tela_inicial
            nome_m = "Refazer a apuração de PIS/COFINS do mês (bloco M)…"
            botoes = {b.text(): b for b in tela.botoes_resultado()}
            self.assertIn(nome_m, botoes)
            # o botão dispara a própria ação (o bloco M recalcula direto,
            # sem janela)
            disparos = []
            j.act_recalc_m.triggered.connect(lambda *_: disparos.append(1))
            botoes[nome_m].click()
            _esperar()
            self.assertEqual(disparos, [1])
            j.sessao.alterado = False
            j.close()

    def test_proximo_de_acao_ausente_nao_quebra(self):
        # numa release a ação pronta=False não é criada: o botão de próximo
        # passo dela some, em vez de levantar AttributeError no slot
        from sped_tables.interface import comum

        class Janela:
            pass
        self.assertIsNone(comum.proximo(Janela(), "act_remover_ficticios_icms"))
        with PastaTemporaria() as p:
            j = self._janela(p)
            comum.informar(j, "Teste", "texto",
                           proximos=(None, comum.proximo(j, "act_recalc_m")))
            self.assertEqual(
                [b.text() for b in j.tela_inicial.botoes_resultado()],
                [acoes.por_atributo("act_recalc_m").rotulo])
            j.sessao.alterado = False
            j.close()

    def test_botao_do_diagnostico_abre_com_o_nome_da_ferramenta(self):
        with PastaTemporaria() as p:
            j = self._janela(p)
            modulo = diagnostico.MODULOS["nat_rec"][0]
            j._acoes_dos_modulos()[modulo]()
            self.assertEqual(j.tela_inicial.lbl_ferramenta.text(), modulo)
            j.sessao.alterado = False
            j.close()


if __name__ == "__main__":
    unittest.main()
