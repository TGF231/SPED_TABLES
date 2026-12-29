# -*- coding: utf-8 -*-
"""A faixa da validação, no alto da tela das ferramentas (spec 2026-12-23)."""

import unittest

from tests.test_interface import TEM_QT, _app


@unittest.skipUnless(TEM_QT, "PyQt6 não instalado")
class TestFaixaValidacao(unittest.TestCase):
    def setUp(self):
        _app()
        from sped_tables.interface.telas.faixa_validacao import FaixaValidacao
        self.Faixa = FaixaValidacao
        self.f = FaixaValidacao(True)

    def _linhas(self):
        return [x for x in self.f.linhas if x.isVisibleTo(self.f)]

    def test_compacta_com_ressalva_mostra_a_ressalva_inteira(self):
        f = self.f
        f.mostrar(3, 9, [(2, "erro", "C190: x")],
                  "a base de referência não cobre a versão deste arquivo, "
                  "e o leiaute não foi conferido")
        f.definir_compacta(True)
        f.resize(900, 200)
        f.show()
        self.addCleanup(f.close)
        _app().processEvents()
        self.assertEqual(self._linhas(), [])
        self.assertFalse(f.linhas[0].parentWidget().isVisibleTo(f))
        frase = f.lbl_totais.partes()[0]
        self.assertTrue(frase.isVisibleTo(f))
        self.assertGreaterEqual(frase.height(),
                                frase.heightForWidth(frase.width()))
        self.assertTrue(f.cartao_diagnostico.rect().contains(
            frase.rect().translated(
                frase.mapTo(f.cartao_diagnostico, frase.rect().topLeft()))))
        f.definir_compacta(False)
        self.assertTrue(f.linhas[0].parentWidget().isVisibleTo(f))

    def test_tem_nome_para_a_folha(self):
        self.assertEqual(self.f.objectName(), "faixaValidacao")

    def test_textos_da_faixa(self):
        f = self.f
        f.mostrar(3, 9, [(2, "erro", "C190: x")])
        self.assertEqual(f.lbl_totais.text(),
                         "3 erros que o PVA recusa · 9 a conferir")
        f.mostrar(1, 1, [])
        self.assertEqual(f.lbl_totais.text(),
                         "1 erro que o PVA recusa · 1 a conferir")
        f.mostrar(0, 0, [])
        self.assertEqual(f.lbl_totais.text(),
                         "Nenhum problema nas verificações automáticas")
        f.etapa(3, 6, "Correção")
        self.assertEqual(f.lbl_etapa.text(), "Etapa 3 de 6: Correção")

    def test_cada_total_com_o_seu_papel(self):
        self.f.mostrar(3, 9, [])
        self.assertEqual(
            [x.property("role") for x in self.f.lbl_totais.partes()],
            ["erro", "aviso"])

    def test_principais_uma_linha_cada_com_dica(self):
        self.f.mostrar(3, 1, [(2, "erro", "C190: x"), (1, "aviso", "0200: y")])
        linhas = self._linhas()
        self.assertEqual([x.toolTip() for x in linhas],
                         ["C190: x", "0200: y"])
        self.assertEqual([x.property("role") for x in linhas],
                         ["achado", "achado"])
        # só a quantidade leva a cor da gravidade
        self.assertEqual([x.text() for x in self.f.quantidades[:2]],
                         ["2", "1"])
        self.assertEqual(
            [x.property("role") for x in self.f.quantidades[:2]],
            ["achadoErro", "achadoAviso"])

    def test_linha_comprida_cortada_com_reticencias(self):
        self.f.mostrar(1, 0, [(1, "erro", "texto comprido " * 40)])
        linha = self.f.linhas[0]
        linha.resize(200, linha.sizeHint().height())
        linha.cortar()
        self.assertTrue(linha.text().endswith("…"))
        self.assertIn("texto comprido " * 40, linha.toolTip())

    def test_ressalva_nunca_vira_aprovacao(self):
        f = self.f
        f.mostrar(0, 0, [], "a versão 021 do leiaute não está na base de "
                            "referência.")
        self.assertNotIn("Nenhum problema nas verificações",
                         f.lbl_totais.text())
        self.assertEqual(
            f.lbl_totais.text(), "Conferência parcial: a versão 021 do "
            "leiaute não está na base de referência")
        f.mostrar(2, 0, [], "base de referência indisponível.")
        self.assertEqual(
            f.lbl_totais.text(), "Conferência parcial: base de referência "
            "indisponível · 2 erros que o PVA recusa · 0 a conferir")

    def test_falha_oferece_tentar_de_novo(self):
        f = self.f
        chamados = []
        f.tentar_de_novo.connect(lambda: chamados.append("tentar"))
        f.ver_diagnostico.connect(lambda: chamados.append("ver"))
        f.mostrar(1, 0, [(1, "erro", "x")])
        f.falhou()
        self.assertEqual(f.lbl_totais.text(),
                         "Não foi possível conferir o arquivo")
        self.assertEqual(f.b_diagnostico.text(), "Tentar de novo")
        self.assertEqual(self._linhas(), [])
        f.b_diagnostico.click()
        f.mostrar(0, 0, [])
        f.b_diagnostico.click()
        self.assertEqual(chamados, ["tentar", "ver"])

    def test_conferindo_apaga_o_resultado_anterior(self):
        f = self.f
        f.mostrar(1, 0, [(1, "erro", "x")])
        f.etapa(2, 6, "Validação")
        f.conferindo()
        self.assertEqual(f.lbl_totais.text(), "Conferindo o arquivo…")
        self.assertEqual(f.lbl_etapa.text(), "")
        self.assertEqual(self._linhas(), [])

    def test_compacta_esconde_a_lista(self):
        f = self.f
        f.mostrar(1, 0, [(1, "erro", "x")])
        f.definir_compacta(True)
        self.assertEqual(self._linhas(), [])
        f.mostrar(1, 0, [(1, "erro", "x")])
        self.assertEqual(self._linhas(), [])
        for w in (f.lbl_totais, f.b_diagnostico, f.b_continuar):
            self.assertTrue(w.isVisibleTo(f))
        f.definir_compacta(False)
        self.assertEqual(len(self._linhas()), 1)

    def test_um_so_acento_e_sem_assistente(self):
        self.assertEqual(self.f.b_continuar.property("role"), "accent")
        self.assertIsNone(self.f.b_diagnostico.property("role"))
        sozinho = self.Faixa(False)
        self.assertFalse(sozinho.cartao_assistente.isVisibleTo(sozinho))

    # ------------------------------------------------- medidas na janela
    TRES = [(2, "erro", "C190: soma não confere com os itens"),
            (1, "erro", "0150: município do participante inválido"),
            (9, "aviso", "0200: produto não aparece em nenhuma nota")]
    RESSALVA = ("a versão 021 do leiaute é mais nova que a base de "
                "referência 2026.12.1 — importe uma base mais nova em "
                "Configurações → Base de referência….")

    def _na_janela(self, largura):
        """A faixa com a fonte e a folha do programa, na largura que sobra
        numa janela de `largura` (8 px de moldura e 24 da tela, por lado)."""
        from PyQt6.QtWidgets import QApplication, QVBoxLayout, QWidget
        from sped_tables.interface import tema
        tema.carregar_fontes()
        pai = QWidget()
        pai.setStyleSheet(tema.folha_estilo())
        lay = QVBoxLayout(pai)
        lay.setContentsMargins(0, 0, 0, 0)
        f = self.Faixa(True)
        lay.addWidget(f)
        lay.addStretch(1)
        f.etapa(3, 6, "Correção")
        pai.resize(largura - 64, 700)
        pai.show()
        self.addCleanup(pai.close)
        QApplication.processEvents()
        return pai, f

    def test_faixa_baixa_e_horizontal(self):
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtTest import QTest
        _pai, f = self._na_janela(1536)
        f.mostrar(3, 9, self.TRES)
        QApplication.processEvents()
        self.assertLessEqual(f.height(), 100)
        cartao = f.cartao_diagnostico
        botao = f.b_diagnostico.geometry()
        for linha in f.linhas:
            fim = linha.mapTo(cartao, linha.rect().topRight()).x()
            self.assertGreater(botao.left(), fim)
        self.assertLessEqual(
            abs(botao.center().y() - cartao.rect().center().y()), 1)
        ass = f.b_continuar.geometry()
        self.assertGreater(ass.left(), f.lbl_etapa.geometry().right())
        self.assertLessEqual(
            abs(ass.center().y() - f.cartao_assistente.rect().center().y()),
            1)
        f.definir_compacta(True)
        QTest.qWait(100)      # o leiaute encolhe em mais de um ciclo
        self.assertLessEqual(f.height(), 64)

    def test_ressalva_longa_quebra_linha(self):
        from PyQt6.QtWidgets import QApplication
        pai, f = self._na_janela(1024)
        f.mostrar(2, 1, self.TRES, self.RESSALVA)
        QApplication.processEvents()
        self.assertLessEqual(f.minimumSizeHint().width(), 1024 - 64)
        self.assertLessEqual(f.width(), pai.width())
        ressalva = f.lbl_totais.partes()[0]
        # quebrada, e com a altura que o texto quebrado pede
        self.assertGreaterEqual(ressalva.height(),
                                ressalva.heightForWidth(ressalva.width()))
        self.assertGreater(ressalva.height(),
                           2 * ressalva.fontMetrics().height() - 1)


if __name__ == "__main__":
    unittest.main()
