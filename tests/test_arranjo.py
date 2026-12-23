# -*- coding: utf-8 -*-
"""O arranjo das caixas da tela das ferramentas: linhas, colunas e tamanho
do cartão, sem Qt."""

import unittest

from sped_tables.interface.arranjo import Caixa, Medidas, arranjar

M = Medidas(12, 8, 24, 48)
T = [(150, 128), (136, 112), (128, 98), (124, 88), (118, 74), (108, 74)]
ICMS = [Caixa(n, 110) for n in (5, 3, 5, 3, 3, 1, 1, 2)]


class TestArranjo(unittest.TestCase):

    def test_ordem_preservada_e_toda_caixa_uma_vez(self):
        a = arranjar(ICMS, 1480, 560, T, M)
        self.assertEqual([i for linha in a.linhas for i in linha],
                         list(range(8)))

    def test_cabe_e_nenhuma_linha_passa_da_largura(self):
        for larg, alt in ((1480, 560), (1144, 500), (968, 440)):
            a = arranjar(ICMS, larg, alt, T, M)
            self.assertTrue(a.cabe)
            self.assertLessEqual(a.altura, alt)
            for linha in a.linhas:
                soma = sum(max(ICMS[i].largura_titulo,
                               a.colunas[i] * a.cartao[0]
                               + (a.colunas[i] - 1) * 8 + 24) for i in linha)
                self.assertLessEqual(soma + 12 * (len(linha) - 1), larg)

    def test_altura_soma_as_linhas(self):
        a = arranjar(ICMS, 1144, 500, T, M)
        total = 0
        for linha in a.linhas:
            fileiras = max(-(-ICMS[i].itens // a.colunas[i]) for i in linha)
            total += 48 + fileiras * a.cartao[1] + (fileiras - 1) * 8
        self.assertEqual(a.altura, total + 12 * (len(a.linhas) - 1))

    def test_maior_cartao_que_cabe(self):
        self.assertEqual(arranjar(ICMS, 3000, 3000, T, M).cartao, (150, 128))

    def test_cartao_de_cada_tamanho_de_janela(self):
        for larg, alt, cartao in ((1480, 560, (150, 128)),
                                  (1144, 500, (128, 98)),
                                  (968, 440, (108, 74))):
            self.assertEqual(arranjar(ICMS, larg, alt, T, M).cartao, cartao)

    def test_sem_espaco_devolve_o_menor_e_avisa(self):
        a = arranjar(ICMS, 400, 200, T, M)
        self.assertFalse(a.cabe)
        self.assertEqual(a.cartao, (108, 74))

    def test_largura_menor_que_um_cartao(self):
        a = arranjar(ICMS, 60, 200, T, M)
        self.assertFalse(a.cabe)
        self.assertTrue(all(c == 1 for c in a.colunas))
        self.assertEqual(a.linhas, tuple((i,) for i in range(8)))

    def test_escolha_entre_arranjos(self):
        """Com o mesmo cartão, vale o que deixa menos vazio (duas linhas
        cheias, não uma de colunas estreitas), dentro de `max_linhas`."""
        caixas = [Caixa(4, 50), Caixa(4, 50)]
        a = arranjar(caixas, 456, 1000, [(100, 80)], M)
        self.assertEqual(a.linhas, ((0,), (1,)))
        self.assertEqual(a.colunas, (4, 4))
        a = arranjar(caixas, 456, 1000, [(100, 80)],
                     Medidas(12, 8, 24, 48, max_linhas=1))
        self.assertEqual(a.linhas, ((0, 1),))
        self.assertEqual(a.colunas, (1, 1))

    def test_arranjos_das_janelas_do_aceite(self):
        """O lugar vazio conta até a fileira mais alta da linha: sem isso o
        EFD Contribuições saía com sete caixas altas numa linha só."""
        casos = (
            ((3, 5, 4, 3, 3, 1, 2), 1472, 618, (150, 128),
             ((0, 1), (2, 3, 4, 5, 6)), (3, 5, 2, 2, 2, 1, 1)),
            ((3, 5, 4, 3, 3, 1, 2), 1136, 500, (128, 98),
             ((0, 1), (2, 3), (4, 5, 6)), (3, 5, 4, 3, 3, 1, 2)),
            ((5, 3, 5, 3, 3, 1, 1, 2), 1480, 560, (150, 128),
             ((0, 1), (2, 3), (4, 5, 6, 7)), (5, 3, 5, 3, 3, 1, 1, 2)),
        )
        for itens, larg, alt, cartao, linhas, colunas in casos:
            with self.subTest(itens=itens, area=(larg, alt)):
                a = arranjar([Caixa(n, 110) for n in itens], larg, alt, T, M)
                self.assertEqual((a.cartao, a.linhas, a.colunas),
                                 (cartao, linhas, colunas))

    def test_vazio(self):
        self.assertEqual(arranjar([], 800, 600, T, M).linhas, ())


if __name__ == "__main__":
    unittest.main()
