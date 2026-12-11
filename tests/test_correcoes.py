# -*- coding: utf-8 -*-
"""As correções que **gravam** no arquivo, uma a uma.

Cada teste confere três coisas: o conserto acontece, a segunda passada não
mexe em mais nada (idempotência) e o arquivo continua bem formado — mesma
largura de registro e bloco 9 fechando depois de salvar e reabrir.
"""

import datetime
import os
import unittest

from sped_tables.dominio import referencias, revisao, validacao
from sped_tables.dominio.sped_layouts import CAMPOS_CONTRIB
from sped_tables.dominio.sped_model import CamposInvalidos, SpedDocument
from tests.fabrica import PastaTemporaria, contrib_basico, icms_basico


def _doc(montador):
    with PastaTemporaria() as p:
        return SpedDocument.carregar(montador.gravar(p))


def _alterar(m, tipo, **valores):
    nomes = m.tabela[tipo]
    alvo = next(c for c in m.linhas if c[0] == tipo)
    for nome, v in valores.items():
        alvo[nomes.index(nome)] = v
    return m


class Base(unittest.TestCase):

    def assertBemFormado(self, doc):
        """Largura estável por tipo e ida-e-volta sem perda."""
        larguras = {}
        for r in doc.registros:
            larguras.setdefault(r.reg, set()).add(len(r.campos))
        variaveis = {t: l for t, l in larguras.items() if len(l) > 1}
        self.assertEqual(variaveis, {})
        with PastaTemporaria() as p:
            cam = os.path.join(p, "saida.txt")
            doc.salvar(cam)
            relido = SpedDocument.carregar(cam)
        self.assertEqual(relido.gerar_texto(), doc.gerar_texto())


class TestNulos(Base):
    """O "vazio" por extenso é erro de leiaute em qualquer campo, e quem
    corrige é o normalizar — desde a 0.56.0 não há ação à parte."""

    def _nulos(self, doc):
        return sorted((o.reg, o.campo) for o in validacao.validar(doc)
                      if o.sugestao == "" and "vazio" in o.motivo)

    def test_validacao_acusa_e_normalizar_esvazia(self):
        m = _alterar(icms_basico(), "0200", CEST="NULL", COD_GEN="#N/A",
                     DESCR_ITEM="NULL")
        doc = _doc(m)
        # a descrição é texto livre: o domínio dela aceitaria "NULL"
        self.assertEqual(self._nulos(doc), [("0200", "CEST"),
                                            ("0200", "COD_GEN"),
                                            ("0200", "DESCR_ITEM")])
        validacao.normalizar(doc)
        self.assertEqual(self._nulos(doc), [])
        self.assertBemFormado(doc)


class TestCodGen(Base):

    def test_genero_vem_do_ncm_normalizado(self):
        m = _alterar(icms_basico(), "0200", COD_NCM="4012010", COD_GEN="40")
        doc = _doc(m)
        ocs = doc.divergencias_cod_gen()
        oc = next(o for o in ocs if o[1] == "P1")
        self.assertEqual(oc[4], "04")                   # não "40"
        # os outros itens (sem gênero) recebem o capítulo 21
        self.assertEqual({o[4] for o in ocs if o[1] != "P1"}, {"21"})
        doc.preencher_cod_gen(ocs)
        self.assertEqual(doc.divergencias_cod_gen(), [])
        self.assertBemFormado(doc)


class TestCodCta(Base):

    def test_preenche_so_o_vazio_e_cria_o_0500(self):
        doc = _doc(icms_basico())
        sem = doc.registros_sem_cod_cta("C170")
        self.assertEqual(len(sem), 3)
        doc.preencher_cod_cta("C170", "1.1.03.01", nome_cta="ESTOQUE")
        self.assertEqual(doc.registros_sem_cod_cta("C170"), [])
        contas = [r for r in doc.registros if r.reg == "0500"]
        self.assertEqual(len(contas), 1)
        # na posição do leiaute: depois do 0200, antes do 0990
        tipos = [l.split("|")[1] for l in doc.gerar_texto().splitlines()
                 if l.startswith("|0")]
        self.assertLess(tipos.index("0200"), tipos.index("0500"))
        self.assertLess(tipos.index("0500"), tipos.index("0990"))
        # segunda passada: nada a fazer, nenhum 0500 duplicado
        doc.preencher_cod_cta("C170", "1.1.03.01", nome_cta="ESTOQUE")
        self.assertEqual(len([r for r in doc.registros if r.reg == "0500"]),
                         1)
        self.assertBemFormado(doc)


class TestItensSemReferencia(Base):

    def test_remove_so_o_orfao(self):
        m = icms_basico()
        m.linhas.insert(4, ["0200", "ORFAO", "SEM USO", "", "", "UN", "00",
                            "21069090", "", "", "", "", ""])
        doc = _doc(m)
        orfaos = doc.itens_0200_nao_utilizados()
        self.assertEqual([o[1] for o in orfaos], ["ORFAO"])
        doc.remover_itens_0200([o[0] for o in orfaos])
        self.assertEqual(doc.itens_0200_nao_utilizados(), [])
        self.assertEqual(len([r for r in doc.registros if r.reg == "0200"]),
                         3)
        self.assertBemFormado(doc)


class TestRecalcularIcms(Base):

    def test_valor_sai_da_base_e_da_aliquota(self):
        doc = _doc(icms_basico(itens=[
            {"COD_ITEM": "P1", "VL_ICMS": "9,99"},          # errado
            {"COD_ITEM": "P2"}, {"COD_ITEM": "P3"}]))
        doc.recalcular_icms_itens()
        i = doc._ix("C170", "VL_ICMS")
        self.assertEqual({r.valor(i) for r in doc.registros
                          if r.reg == "C170"}, {"1,80"})
        antes = doc.gerar_texto()
        doc.recalcular_icms_itens()
        self.assertEqual(doc.gerar_texto(), antes)
        self.assertBemFormado(doc)

    def test_icms_st_nao_e_tocado(self):
        doc = _doc(icms_basico(itens=[
            {"COD_ITEM": "P1", "VL_BC_ICMS_ST": "12,00",
             "VL_ICMS_ST": "0,50"}]))
        doc.recalcular_icms_itens()
        r = next(r for r in doc.registros if r.reg == "C170")
        self.assertEqual(r.valor(doc._ix("C170", "VL_ICMS_ST")), "0,50")


class TestC190EmMassa(Base):

    def test_so_os_documentos_com_reducao_zerada(self):
        m = icms_basico(itens=[{"COD_ITEM": "P1", "CST_ICMS": "020",
                                "VL_BC_ICMS": "6,00", "VL_ICMS": "1,08"}])
        _alterar(m, "C190", CST_ICMS="020", VL_OPR="10,00",
                 VL_BC_ICMS="6,00", VL_ICMS="1,08", VL_RED_BC="0")
        doc = _doc(m)
        self.assertEqual(len(doc.documentos_c190_com_reducao_zerada()), 1)
        doc.consolidar_c190_em_massa()
        self.assertEqual(doc.documentos_c190_com_reducao_zerada(), [])
        c190 = next(r for r in doc.registros if r.reg == "C190")
        self.assertEqual(c190.valor(doc._ix("C190", "VL_RED_BC")), "4,00")
        self.assertBemFormado(doc)

    def test_duplicado_sem_c170_e_fundido_e_c100_acerta(self):
        """A NFC-e não tem C170: até a 1.1.0-dev.12 o recálculo pulava o
        documento, e os C190 de mesma chave ficavam (10 num arquivo real).
        Agora são fundidos, e o C100 passa a ter a base e o ICMS do C190 —
        com ST e IPI vazios continuando vazios (`MSG_NFE_CONSUMIDOR`)."""
        m = icms_basico()
        m.linhas[:] = [c for c in m.linhas if c[0] != "C170"]
        i = next(n for n, c in enumerate(m.linhas) if c[0] == "C190")
        m.linhas.insert(i + 1, list(m.linhas[i]))
        _alterar(m, "C100", VL_ICMS="999,00", VL_BC_ICMS_ST="",
                 VL_ICMS_ST="")
        doc = _doc(m)
        c190 = [r for r in doc.registros if r.reg == "C190"]
        self.assertEqual(len(c190), 2)
        n = doc._ix("C190", "VL_ICMS")
        icms = sum(float(r.valor(n).replace(",", ".")) for r in c190)
        opr = c190[0].valor(doc._ix("C190", "VL_OPR"))
        self.assertEqual(len(doc.documentos_c190_duplicados()), 1)

        res = doc.consolidar_c190_em_massa()
        self.assertEqual((res["fundidos"], res["c100"]), (1, 1))
        self.assertEqual(doc.documentos_c190_duplicados(), [])
        c190 = [r for r in doc.registros if r.reg == "C190"]
        self.assertEqual(len(c190), 1)
        self.assertEqual(
            float(c190[0].valor(doc._ix("C190", "VL_OPR")).replace(",", ".")),
            2 * float(opr.replace(",", ".")))
        c100 = next(r for r in doc.registros if r.reg == "C100")
        self.assertEqual(c100.valor(doc._ix("C100", "VL_ICMS")),
                         ("%.2f" % icms).replace(".", ","))
        self.assertEqual(c100.valor(doc._ix("C100", "VL_ICMS_ST")), "")
        self.assertBemFormado(doc)
        # a segunda passada não acha mais nada
        antes = doc.gerar_texto()
        doc.consolidar_c190_em_massa()
        self.assertEqual(doc.gerar_texto(), antes)

    def test_com_c170_o_c100_segue_o_c190_refeito(self):
        m = icms_basico()
        _alterar(m, "C100", VL_ICMS="999,00")
        i = next(n for n, c in enumerate(m.linhas) if c[0] == "C190")
        m.linhas.insert(i + 1, list(m.linhas[i]))
        doc = _doc(m)
        doc.consolidar_c190_em_massa()
        self.assertEqual(doc.documentos_c190_duplicados(), [])
        c100 = next(r for r in doc.registros if r.reg == "C100")
        c190 = next(r for r in doc.registros if r.reg == "C190")
        self.assertEqual(c100.valor(doc._ix("C100", "VL_ICMS")),
                         c190.valor(doc._ix("C190", "VL_ICMS")))
        self.assertBemFormado(doc)


class TestAlterarDatas(Base):

    def test_data_fixa_so_no_filtro(self):
        doc = _doc(icms_basico())
        doc.alterar_datas_c100(
            campo_filtro="DT_E_S", data_ini=datetime.date(2026, 8, 1),
            data_fim=datetime.date(2026, 8, 31),
            campos_alterar=("DT_E_S",), modo="especifica",
            valor=datetime.date(2026, 8, 10))
        c100 = next(r for r in doc.registros if r.reg == "C100")
        self.assertEqual(c100.valor(doc._ix("C100", "DT_E_S")), "10082026")
        self.assertEqual(c100.valor(doc._ix("C100", "DT_DOC")), "05082026")
        self.assertBemFormado(doc)

    def test_fora_do_intervalo_nao_muda(self):
        doc = _doc(icms_basico())
        doc.alterar_datas_c100(
            campo_filtro="DT_E_S", data_ini=datetime.date(2026, 9, 1),
            data_fim=datetime.date(2026, 9, 30),
            campos_alterar=("DT_E_S",), modo="dias", valor=3)
        c100 = next(r for r in doc.registros if r.reg == "C100")
        self.assertEqual(c100.valor(doc._ix("C100", "DT_E_S")), "06082026")

    def test_replicar_nos_dois_sentidos(self):
        doc = _doc(icms_basico())
        c100 = next(r for r in doc.registros if r.reg == "C100")
        i_doc, i_es = doc._ix("C100", "DT_DOC"), doc._ix("C100", "DT_E_S")
        res = doc.alterar_datas_c100(campos_alterar=("DT_E_S",),
                                     modo="replicar")
        self.assertEqual(res["c100"], 1)
        self.assertEqual(c100.valor(i_es), "05082026")
        c100.set_valor(i_es, "07082026")
        doc.alterar_datas_c100(campos_alterar=("DT_DOC",), modo="replicar")
        self.assertEqual(c100.valor(i_doc), "07082026")
        self.assertBemFormado(doc)

    def test_replicar_exige_uma_data_e_origem_valida(self):
        doc = _doc(icms_basico())
        with self.assertRaises(ValueError):
            doc.alterar_datas_c100(campos_alterar=("DT_DOC", "DT_E_S"),
                                   modo="replicar")
        c100 = next(r for r in doc.registros if r.reg == "C100")
        c100.set_valor(doc._ix("C100", "DT_DOC"), "")
        res = doc.alterar_datas_c100(campos_alterar=("DT_E_S",),
                                     modo="replicar", campo_filtro="DT_E_S")
        self.assertEqual(res["c100"], 0)
        self.assertEqual(c100.valor(doc._ix("C100", "DT_E_S")), "06082026")


class TestAlterarPisCofins(unittest.TestCase):
    """CST, alíquota e base de PIS/COFINS com filtros (contrib_basico: nota 1
    de entrada R$ 100 CST 50; nota 2 de saída R$ 300 CST 01; modelo 55)."""

    def _doc(self):
        return _doc(contrib_basico())

    def _item(self, doc, num):
        i = doc._ix("C100", "NUM_DOC")
        c100 = next(r for r in doc.registros
                    if r.reg == "C100" and r.valor(i) == num)
        return c100, next(f for f in c100.filhos if f.reg == "C170")

    def _campos(self, doc, r, *nomes):
        return tuple(r.valor(doc._ix(r.reg, n)) for n in nomes)

    def test_filtra_pela_nota_e_troca_cst_e_aliquota(self):
        doc = self._doc()
        res = doc.alterar_pis_cofins(
            escopo="todos", notas=["0002"], modelos=["55"], para_cst="06",
            aliq={"PIS": (None, 0.0), "COFINS": (None, 0.0)})
        self.assertEqual((res["itens"], res["c100"]), (1, 1))
        c100, saida = self._item(doc, "2")
        self.assertEqual(self._campos(doc, saida, "CST_PIS", "ALIQ_PIS",
                                      "VL_PIS", "CST_COFINS", "VL_COFINS"),
                         ("06", "0", "0,00", "06", "0,00"))
        self.assertEqual(c100.valor(doc._ix("C100", "VL_PIS")), "0,00")
        _c, entrada = self._item(doc, "1")          # fora do filtro
        self.assertEqual(self._campos(doc, entrada, "CST_PIS"), ("50",))

    def test_gerar_base_pela_operacao(self):
        doc = self._doc()
        _c, entrada = self._item(doc, "1")
        entrada.set_valor(doc._ix("C170", "VL_BC_PIS"), "0,00")
        entrada.set_valor(doc._ix("C170", "VL_DESC"), "10,00")
        entrada.set_valor(doc._ix("C170", "VL_ICMS"), "18,00")
        doc.alterar_pis_cofins(escopo="entradas", cst="50", base="gerar")
        # VL_ITEM 100,00 − VL_DESC 10,00 − VL_ICMS 18,00
        self.assertEqual(self._campos(doc, entrada, "VL_BC_PIS", "VL_PIS",
                                      "VL_BC_COFINS", "VL_COFINS"),
                         ("72,00", "1,19", "72,00", "5,47"))

    def test_zerar_base_tira_a_aliquota(self):
        doc = self._doc()
        doc.alterar_pis_cofins(escopo="entradas", para_cst="70",
                               base="zerar")
        _c, entrada = self._item(doc, "1")
        self.assertEqual(self._campos(doc, entrada, "CST_PIS", "VL_BC_PIS",
                                      "ALIQ_PIS", "VL_PIS"),
                         ("70", "0,00", "", "0,00"))

    def test_filtro_de_cst_e_aliquota_atual(self):
        doc = self._doc()
        self.assertEqual(doc.alvos_pis_cofins("todos", cst="99"), [])
        alvos = doc.alvos_pis_cofins(
            "todos", aliq={"PIS": (1.65, None), "COFINS": (9.0, None)})
        self.assertEqual({t for _r, ts in alvos for t in ts}, {"PIS"})
        self.assertTrue(doc.alterar_pis_cofins(
            escopo="saidas", notas=["999"], para_cst="06")["sem_alvo"])

    def test_trocar_aliquotas_continua_igual(self):
        doc = self._doc()
        res = doc.trocar_aliquotas_pis_cofins(aliq_pis=0.65,
                                              aliq_cofins=3.0)
        self.assertEqual(res["itens"], 1)
        _c, saida = self._item(doc, "2")
        self.assertEqual(self._campos(doc, saida, "ALIQ_PIS", "VL_PIS"),
                         ("0,65", "1,95"))


class TestCadeiaIcms(Base):
    """O recálculo de ICMS refaz C190 e totais **só** de quem mudou."""

    def test_so_o_documento_alterado(self):
        m = icms_basico(itens=[{"COD_ITEM": "P1", "VL_ICMS": "9,99"},
                               {"COD_ITEM": "P2"}, {"COD_ITEM": "P3"}])
        # segundo documento, correto, com C190 propositalmente diferente
        # do que o recálculo produziria (VL_RED_BC "0" em vez de "0,00")
        nomes = m.tabela
        c100 = next(c for c in m.linhas if c[0] == "C100")
        idx = max(i for i, c in enumerate(m.linhas) if c[0] == "C190")
        novo_c100 = list(c100)
        novo_c100[nomes["C100"].index("NUM_DOC")] = "124"
        # o item correto (P2), não o P1 com o ICMS errado
        c170 = [c for c in m.linhas if c[0] == "C170"][1]
        c190 = next(c for c in m.linhas if c[0] == "C190")
        c190_b = list(c190)
        c190_b[nomes["C190"].index("VL_OPR")] = "10,00"
        c190_b[nomes["C190"].index("VL_BC_ICMS")] = "10,00"
        c190_b[nomes["C190"].index("VL_ICMS")] = "1,80"
        m.linhas[idx + 1:idx + 1] = [novo_c100, list(c170), c190_b]
        doc = _doc(m)
        segundo = [r for r in doc.registros if r.reg == "C100"][1]
        antes = [f.linha_sped() for f in segundo.filhos]
        r = doc.recalcular_icms_itens(refazer_c190=True)
        self.assertEqual(r["c190_refeitos"], 1)
        self.assertEqual([f.linha_sped() for f in segundo.filhos], antes)
        primeiro = [r for r in doc.registros if r.reg == "C100"][0]
        (c190_1,) = [f for f in primeiro.filhos if f.reg == "C190"]
        self.assertEqual(c190_1.valor(doc._ix("C190", "VL_ICMS")), "5,40")
        self.assertBemFormado(doc)


class TestPlanilhaDeInventario(Base):
    """Célula numérica que não é número recusa a importação inteira, antes
    de mexer no arquivo — até a 0.56.0 virava zero e o item entrava com
    quantidade zerada."""

    def test_numero_de_celula(self):
        from sped_tables.dominio.sped_model import num_planilha_estrito
        for v, esperado in ((None, 0.0), ("", 0.0), (3, 3.0), (2.5, 2.5),
                            ("12,5", 12.5), ("1.234,56", 1234.56),
                            ("12.5", 12.5), (" -3 ", -3.0)):
            self.assertEqual(num_planilha_estrito(v), esperado, v)
        for v in ("abc", "1.2.3", "NULL", "12,5,1", "1,234.56", True,
                  float("nan")):
            with self.assertRaises(ValueError, msg=repr(v)):
                num_planilha_estrito(v)

    def test_importacao_recusa_e_nao_mexe(self):
        from sped_tables.dominio.sped_model import CelulasInvalidas
        doc = _doc(icms_basico())
        antes = doc.gerar_texto()
        linhas = [{"cod_item": "P1", "qtd": "10", "vl_item": "100,00",
                   "_linha": 2},
                  {"cod_item": "P2", "qtd": "abc", "vl_item": "5",
                   "_linha": 3},
                  {"cod_item": "P3", "qtd": "1", "vl_item": "1",
                   "aliq_icms": "NULL", "_linha": 7}]
        with self.assertRaises(CelulasInvalidas) as ctx:
            doc.importar_inventario_h010(linhas, "31122025")
        self.assertEqual(ctx.exception.celulas,
                         [(3, "qtd", "abc"), (7, "aliq_icms", "NULL")])
        self.assertIn("linha 3, qtd = 'abc'", str(ctx.exception))
        self.assertEqual(doc.gerar_texto(), antes)
        # corrigida a planilha, importa
        linhas[1]["qtd"], linhas[2]["aliq_icms"] = "2", "18"
        res = doc.importar_inventario_h010(linhas, "31122025")
        self.assertEqual(res["itens"], 3)
        self.assertBemFormado(doc)


class TestNumerosInvalidos(Base):
    """Cálculo que grava recusa campo numérico que não é número do SPED —
    antes de mexer em qualquer coisa. Até a 0.55.0 o `NULL` num VL_ITEM era
    lido como zero e o total gravado saía errado, com cara de certo."""

    def _recusa_sem_mexer(self, doc, calculo):
        antes = doc.gerar_texto()
        with self.assertRaises(CamposInvalidos) as ctx:
            calculo()
        self.assertEqual(doc.gerar_texto(), antes)
        return ctx.exception

    def test_icms_recusa_nos_calculos_que_gravam(self):
        doc = _doc(_alterar(icms_basico(), "C170", VL_ITEM="NULL"))
        c100 = next(r for r in doc.registros if r.reg == "C100")
        exc = self._recusa_sem_mexer(doc, lambda: doc.consolidar_c190(c100))
        self.assertEqual([(r.reg, n, v) for r, n, v in exc.campos],
                         [("C170", "VL_ITEM", "NULL")])
        self.assertIn("C170 VL_ITEM = 'NULL'", str(exc))
        for calculo in (lambda: doc.consolidar_c190_em_massa([c100]),
                        lambda: doc.recalcular_totais_c100(c100),
                        doc.recalcular_totais_todos_c100,
                        lambda: doc.recalcular_icms_itens(refazer_c190=True)):
            self._recusa_sem_mexer(doc, calculo)

    def test_icms_dos_itens_confere_o_documento_inteiro(self):
        """Com `refazer_c190`, o C190 e os totais leem todos os itens do
        documento — inclusive os que não foram escolhidos."""
        doc = _doc(_alterar(icms_basico(), "C100", VL_FRT="1.5.0"))
        c170 = next(r for r in doc.registros if r.reg == "C170")
        self._recusa_sem_mexer(doc, lambda: doc.recalcular_icms_itens(
            uids={c170.uid}, refazer_c190=True))
        # sem refazer o C190, o C100 não é lido: segue
        doc.recalcular_icms_itens(uids={c170.uid})

    def test_contribuicoes_recusa(self):
        doc = _doc(_alterar(contrib_basico(), "C170", VL_BC_PIS="12a"))
        self._recusa_sem_mexer(doc, doc.recalcular_bloco_m)
        self._recusa_sem_mexer(doc, lambda: doc.trocar_aliquotas_pis_cofins(
            aliq_pis=1.65, escopo="ambos"))

    def test_numero_valido_e_vazio_passam(self):
        doc = _doc(icms_basico())
        self.assertEqual(doc.numeros_invalidos(doc.registros), [])
        c100 = next(r for r in doc.registros if r.reg == "C100")
        self.assertIsNotNone(doc.consolidar_c190(c100))


class FonteComChaves(referencias.Referencias):
    """Leiaute de referência só com a chave do C175 e do C170, como o
    descritor do Contribuições declara — o teste não depende de PVA."""

    CHAVES = {"C175": "CFOP,CST_PIS,ALIQ_PIS,CST_COFINS,ALIQ_COFINS,"
                      "ALIQ_PIS_QUANT,ALIQ_COFINS_QUANT,COD_CTA",
              "C170": "NUM_ITEM"}

    def estrutura(self, layout, versao=None):
        if layout != "CONTRIB":
            return {}, {"descritor": None}
        numerico = ("VL_", "ALIQ_", "QUANT_", "QTD", "NUM_ITEM")
        return {reg: {"chave": chave, "campos": {
            n: {"n": pos, "tipo": "N" if n.startswith(numerico) else "C",
                "tamanho": "", "decimais": "", "obrigatorio": "0",
                "valores": None, "datasource": None, "referencia": None}
            for pos, n in enumerate(CAMPOS_CONTRIB[reg], 1)}}
            for reg, chave in self.CHAVES.items()}, {"descritor": "teste"}


def _nfce_com_c175(*c175):
    """Contribuições com uma NFC-e cujos C175 são os dados (cada um um
    dicionário que completa o padrão)."""
    m = contrib_basico(bloco_m=False)
    m.reg("C100", IND_OPER="1", IND_EMIT="0", COD_MOD="65", COD_SIT="00",
          SER="1", NUM_DOC="9", DT_DOC="05082026", VL_DOC="15,00",
          IND_PGTO="0", VL_MERC="15,00", IND_FRT="9")
    for valores in c175:
        m.reg("C175", **dict(dict(
            CFOP="5102", VL_OPR="10,00", CST_PIS="01", VL_BC_PIS="10,00",
            ALIQ_PIS="1,65", VL_PIS="0,17", CST_COFINS="01",
            VL_BC_COFINS="10,00", ALIQ_COFINS="7,6", VL_COFINS="0,76"),
            **valores))
    return m


class TestChavesRepetidas(Base):
    """Registros de totais com a mesma chave no mesmo documento — o PVA
    recusa (`MSG_CHAVE_EXISTE_NO_REGISTRO_ITEM`). Até a 1.1.0-dev.14 só o
    C190 tinha conserto; o C175 do Contribuições ficava na grade."""

    def setUp(self):
        self._antes = referencias.definir(FonteComChaves())
        self.addCleanup(referencias.definir, self._antes)

    def _c175(self, doc):
        return [r for r in doc.registros if r.reg == "C175"]

    def _val(self, doc, r, campo):
        return r.valor(doc._ix(r.reg, campo))

    def test_c175_repetido_e_fundido(self):
        # a alíquota escrita de outro jeito é a mesma chave
        doc = _doc(_nfce_com_c175(
            {}, {"VL_OPR": "5,00", "VL_BC_PIS": "5,00", "VL_PIS": "0,08",
                 "VL_BC_COFINS": "5,00", "VL_COFINS": "0,38",
                 "ALIQ_PIS": "1,6500", "INFO_COMPL": "OBS"}))
        grupos = doc.chaves_repetidas()
        self.assertEqual([(g.reg, len(g.registros), g.motivo)
                          for g in grupos], [("C175", 2, None)])
        self.assertEqual(len(revisao.verificar_chave_duplicada(doc)), 1)

        self.assertEqual(doc.fundir_chaves_repetidas(), 1)
        (c175,) = self._c175(doc)
        self.assertEqual(
            [self._val(doc, c175, c) for c in (
                "VL_OPR", "VL_BC_PIS", "VL_PIS", "VL_BC_COFINS", "VL_COFINS",
                "ALIQ_PIS", "VL_DESC", "INFO_COMPL")],
            ["15,00", "15,00", "0,25", "15,00", "1,14", "1,65", "", "OBS"])
        self.assertEqual(doc.chaves_repetidas(), [])
        self.assertEqual(revisao.verificar_chave_duplicada(doc), [])
        self.assertBemFormado(doc)
        antes = doc.gerar_texto()
        self.assertEqual(doc.fundir_chaves_repetidas(), 0)
        self.assertEqual(doc.gerar_texto(), antes)

    def test_texto_diferente_nao_funde(self):
        doc = _doc(_nfce_com_c175({"INFO_COMPL": "A"}, {"INFO_COMPL": "B"}))
        (g,) = doc.chaves_repetidas()
        self.assertIn("INFO_COMPL", g.motivo)
        self.assertEqual(doc.fundir_chaves_repetidas(), 0)
        self.assertEqual(len(self._c175(doc)), 2)
        (p,) = revisao.verificar_chave_duplicada(doc)
        self.assertIn("não dá para fundir", p.descricao)

    def test_registro_que_nao_e_de_totais_nao_funde(self):
        """Dois C170 com o mesmo NUM_ITEM são itens diferentes mal
        numerados, não metades de um total: somar seria inventar."""
        m = contrib_basico(bloco_m=False)
        i = next(n for n, c in enumerate(m.linhas) if c[0] == "C170")
        m.linhas.insert(i + 1, list(m.linhas[i]))
        doc = _doc(m)
        (g,) = doc.chaves_repetidas()
        self.assertEqual(g.reg, "C170")
        self.assertIn("não é registro de totais", g.motivo)
        antes = doc.gerar_texto()
        self.assertEqual(doc.fundir_chaves_repetidas(), 0)
        self.assertEqual(doc.gerar_texto(), antes)

    def test_valor_invalido_recusa_sem_mexer(self):
        doc = _doc(_nfce_com_c175({}, {"QUANT_BC_PIS": "1.5"}))
        antes = doc.gerar_texto()
        with self.assertRaises(CamposInvalidos):
            doc.fundir_chaves_repetidas()
        self.assertEqual(doc.gerar_texto(), antes)

    def test_documentos_diferentes_nao_sao_repetidos(self):
        m = _nfce_com_c175({})
        m.reg("C100", IND_OPER="1", IND_EMIT="0", COD_MOD="65",
              COD_SIT="00", SER="1", NUM_DOC="10", DT_DOC="05082026",
              VL_DOC="10,00", IND_PGTO="0", VL_MERC="10,00", IND_FRT="9")
        m.linhas.append(list(next(c for c in m.linhas if c[0] == "C175")))
        self.assertEqual(_doc(m).chaves_repetidas(), [])

    def test_sem_leiaute_de_referencia_se_abstem(self):
        referencias.definir(None)
        doc = _doc(_nfce_com_c175({}, {}))
        self.assertEqual(doc.chaves_repetidas(), [])
        self.assertEqual(doc.fundir_chaves_repetidas(), 0)

    def test_diagnostico_aponta_a_fusao(self):
        from sped_tables.dominio import diagnostico
        achados, _info = diagnostico.verificar(
            _doc(_nfce_com_c175({}, {})))
        (a,) = [a for a in achados if a.tipo.startswith("chave")]
        self.assertEqual((a.tipo, a.quantidade), ("chave", 1))
        self.assertEqual(diagnostico.MODULOS["chave"],
                         diagnostico.FUNDIR_CHAVES)


if __name__ == "__main__":
    unittest.main()
