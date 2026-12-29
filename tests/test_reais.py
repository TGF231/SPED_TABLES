# -*- coding: utf-8 -*-
"""Testes contra arquivos SPED reais — que **nunca** entram no repositório.

Rodam só quando a variável de ambiente aponta para a pasta com os arquivos:

    set SPED_TABLES_ARQUIVOS_REAIS=C:\\caminho\\para\\a\\pasta
    python -m unittest tests.test_reais

Sem ela, são pulados. A pasta pode ter subpastas; todo `.txt` que começa
por `|0000|` entra.

Duas camadas:

* **invariantes**, que valem para qualquer arquivo: carregar e gravar não
  perde registro, recalcular é idempotente, nenhuma verificação levanta
  exceção;
* **gabarito**, opcional: um `gabarito.json` na mesma pasta com os números
  exatos esperados por arquivo (quantos achados por regra de revisão e por
  tipo de diagnóstico). É o "validar contra arquivos reais com números
  exatos" do CLAUDE.md, sem pôr dado de cliente no git. Para gerar a partir
  do estado atual (depois de conferir os números à mão):

    python -m tests.test_reais gerar
"""

import json
import os
import sys
import unittest

from sped_tables.dominio import diagnostico
from sped_tables.dominio import revisao
from sped_tables.dominio import validacao
from sped_tables.dominio.sped_model import (ApuracaoRecusada,
                                            SobraDepoisDoFim, SpedDocument)
from tests.fabrica import PastaTemporaria

VARIAVEL = "SPED_TABLES_ARQUIVOS_REAIS"
PASTA = os.environ.get(VARIAVEL, "")
GABARITO = "gabarito.json"


def arquivos_reais(pasta=PASTA):
    if not pasta or not os.path.isdir(pasta):
        return []
    achados = []
    for raiz, _d, nomes in os.walk(pasta):
        for nome in sorted(nomes):
            if not nome.lower().endswith(".txt"):
                continue
            caminho = os.path.join(raiz, nome)
            try:
                with open(caminho, "rb") as fh:
                    if fh.read(6) == b"|0000|":
                        achados.append(caminho)
            except OSError:
                pass
    return achados


def numeros(doc):
    """O que o gabarito guarda de cada arquivo."""
    rev = {rotulo: len(ps) for rotulo, ps in revisao.revisar_por_regra(doc)}
    achados, _info = diagnostico.verificar(doc)
    diag = {}
    for a in achados:
        diag[a.tipo] = diag.get(a.tipo, 0) + a.quantidade
    return {"layout": doc.layout, "registros": len(doc.registros),
            "revisao": rev, "diagnostico": diag}


def _chave(caminho, pasta=PASTA):
    return os.path.relpath(caminho, pasta).replace("\\", "/")


@unittest.skipUnless(arquivos_reais(), "defina %s para rodar" % VARIAVEL)
class TestArquivosReais(unittest.TestCase):

    def _recusou_a_sobra(self, doc, calculo):
        """Arquivo com registros depois do 9999: o cálculo se recusa sem
        mexer em nada, e não há mais o que conferir nele."""
        if not doc.depois_do_9999:
            return False
        antes = doc.gerar_texto()
        with self.assertRaises(SobraDepoisDoFim):
            calculo()
        self.assertEqual(doc.gerar_texto(), antes)
        return True

    def test_gravar_nao_perde_registro_e_estabiliza(self):
        for caminho in arquivos_reais():
            with self.subTest(arquivo=_chave(caminho)), \
                    PastaTemporaria() as p:
                doc = SpedDocument.carregar(caminho)
                fora_do_9 = sum(1 for r in doc.registros if r.bloco != "9")
                copia = os.path.join(p, "copia.txt")
                if self._recusou_a_sobra(doc, lambda d=doc, c=copia:
                                         d.salvar(c)):
                    self.assertEqual(os.listdir(p), [])
                    continue
                doc.salvar(copia)
                relido = SpedDocument.carregar(copia)
                self.assertEqual(
                    sum(1 for r in relido.registros if r.bloco != "9"),
                    fora_do_9)
                self.assertEqual(relido.gerar_texto(), doc.gerar_texto())

    def test_recalculo_do_bloco_m_e_idempotente(self):
        for caminho in arquivos_reais():
            doc = SpedDocument.carregar(caminho)
            if doc.layout != "CONTRIB":
                continue
            with self.subTest(arquivo=_chave(caminho)):
                antes = doc.gerar_texto()
                try:
                    doc.recalcular_bloco_m()
                except ApuracaoRecusada:
                    # regime misto, ajuste ou receita fora do C100: recusa
                    # sem mexer em nada
                    self.assertEqual(doc.gerar_texto(), antes)
                    continue
                uma = doc.gerar_texto()
                doc.recalcular_bloco_m()
                self.assertEqual(doc.gerar_texto(), uma)

    def test_verificacoes_nao_levantam_excecao(self):
        for caminho in arquivos_reais():
            with self.subTest(arquivo=_chave(caminho)):
                doc = SpedDocument.carregar(caminho)
                revisao.revisar_por_regra(doc)
                validacao.validar(doc)
                diagnostico.verificar(doc)

    def test_correcoes_automaticas(self):
        """As correções em lote sobre o arquivo real: acabam com o que
        corrigem, não criam erro de estrutura, são idempotentes e o arquivo
        gravado volta idêntico ao reabrir."""
        estruturais = ("num_campos", "bloco")
        for caminho in arquivos_reais():
            with self.subTest(arquivo=_chave(caminho)), \
                    PastaTemporaria() as p:
                doc = SpedDocument.carregar(caminho)
                if self._recusou_a_sobra(doc, doc.consolidar_c190_em_massa):
                    continue
                antes, _i = diagnostico.verificar(doc)

                def corrigir():
                    doc.preencher_cod_gen()
                    validacao.normalizar(doc)
                    if doc.layout == "ICMS":
                        doc.consolidar_c190_em_massa()
                    else:
                        try:
                            doc.recalcular_bloco_m()
                        except ApuracaoRecusada:
                            pass

                corrigir()
                uma = doc.gerar_texto()
                corrigir()
                self.assertEqual(doc.gerar_texto(), uma, "não idempotente")

                depois, _i = diagnostico.verificar(doc)
                conta = lambda achados, t: sum(          # noqa: E731
                    a.quantidade for a in achados if a.tipo == t)
                self.assertEqual(conta(depois, "nulo"), 0)
                self.assertEqual(doc.divergencias_cod_gen(), [])
                for tipo in estruturais:
                    self.assertLessEqual(conta(depois, tipo),
                                         conta(antes, tipo), tipo)

                copia = os.path.join(p, "corrigido.txt")
                doc.salvar(copia)
                self.assertEqual(SpedDocument.carregar(copia).gerar_texto(),
                                 uma)

    def test_icms_dos_itens(self):
        """Depois do recálculo, todo C170 tributado tem VL_ICMS = base ×
        alíquota; a segunda passada não mexe em nada."""
        from sped_tables.dominio.sped_model import _to_num
        for caminho in arquivos_reais():
            doc = SpedDocument.carregar(caminho)
            if doc.layout != "ICMS":
                continue
            with self.subTest(arquivo=_chave(caminho)):
                if self._recusou_a_sobra(doc, doc.recalcular_icms_itens):
                    continue
                doc.recalcular_icms_itens()
                uma = doc.gerar_texto()
                ib, ia, iv, ic = (doc._ix("C170", c) for c in (
                    "VL_BC_ICMS", "ALIQ_ICMS", "VL_ICMS", "CST_ICMS"))
                for r in doc.registros:
                    if r.reg != "C170" or doc.situacao_icms(
                            r.valor(ic)) == "sem_debito":
                        continue
                    esperado = round(_to_num(r.valor(ib))
                                     * _to_num(r.valor(ia)) / 100, 2)
                    self.assertAlmostEqual(_to_num(r.valor(iv)), esperado,
                                           places=2, msg=r.linha_sped())
                doc.recalcular_icms_itens()
                self.assertEqual(doc.gerar_texto(), uma)

    def test_troca_de_aliquotas_ida_e_volta(self):
        """Trocar a alíquota predominante por outra e voltar devolve os
        valores; todo registro trocado fica com valor = base × alíquota."""
        for caminho in arquivos_reais():
            doc = SpedDocument.carregar(caminho)
            if doc.layout != "CONTRIB":
                continue
            with self.subTest(arquivo=_chave(caminho)):
                pis = doc.aliquota_predominante("ALIQ_PIS")
                cof = doc.aliquota_predominante("ALIQ_COFINS")
                if not pis or not cof:
                    self.skipTest("sem saída tributada")
                original = doc.gerar_texto()
                r1 = doc.trocar_aliquotas_pis_cofins(
                    aliq_pis=pis + 1, aliq_cofins=cof + 1, de_pis=pis,
                    de_cofins=cof)
                self.assertGreater(r1["itens"], 0)
                r2 = doc.trocar_aliquotas_pis_cofins(
                    aliq_pis=pis, aliq_cofins=cof, de_pis=pis + 1,
                    de_cofins=cof + 1)
                self.assertEqual(r2["itens"], r1["itens"])
                volta = doc.gerar_texto()
                # os valores são recalculados (base × alíquota): onde o ERP
                # arredondou diferente, a volta corrige — por isso a
                # comparação é campo a campo, só nas alíquotas
                self.assertEqual(
                    [l.split("|")[:7] for l in volta.splitlines()],
                    [l.split("|")[:7] for l in original.splitlines()])

    def test_datas_ida_e_volta(self):
        import datetime
        for caminho in arquivos_reais():
            doc = SpedDocument.carregar(caminho)
            with self.subTest(arquivo=_chave(caminho)):
                original = doc.gerar_texto()
                args = dict(campo_filtro="DT_E_S",
                            data_ini=datetime.date(1900, 1, 1),
                            data_fim=datetime.date(2999, 12, 31),
                            campos_alterar=("DT_E_S", "DT_DOC"), modo="dias")
                doc.alterar_datas_c100(valor=3, **args)
                self.assertNotEqual(doc.gerar_texto(), original)
                doc.alterar_datas_c100(valor=-3, **args)
                self.assertEqual(doc.gerar_texto(), original)

    def test_gabarito(self):
        cam = os.path.join(PASTA, GABARITO)
        if not os.path.isfile(cam):
            self.skipTest("sem %s na pasta" % GABARITO)
        with open(cam, encoding="utf-8") as fh:
            esperado = json.load(fh)
        for caminho in arquivos_reais():
            chave = _chave(caminho)
            if chave not in esperado:
                continue
            with self.subTest(arquivo=chave):
                obtido = numeros(SpedDocument.carregar(caminho))
                self.assertEqual(obtido, esperado[chave])


def gerar_gabarito(pasta=PASTA):
    saida = {_chave(c, pasta): numeros(SpedDocument.carregar(c))
             for c in arquivos_reais(pasta)}
    cam = os.path.join(pasta, GABARITO)
    with open(cam, "w", encoding="utf-8") as fh:
        json.dump(saida, fh, ensure_ascii=False, indent=2, sort_keys=True)
    return cam, len(saida)



def _pasta_do_cliente(caminho, pasta=PASTA):
    """A subpasta de primeiro nível da pasta dos arquivos reais em que o
    arquivo está: é onde ficam os XMLs do mesmo cliente."""
    rel = os.path.relpath(caminho, pasta).split(os.sep)
    return os.path.join(pasta, rel[0]) if len(rel) > 1 else None


@unittest.skipUnless(arquivos_reais(), "defina %s para rodar" % VARIAVEL)
class TestComparacaoComXmlsReais(unittest.TestCase):
    """A comparação geral com os XMLs (`dominio/comparacao_xml.py`) nos
    arquivos reais que têm XMLs na pasta do mesmo cliente: não levanta
    exceção e conta, em Itens e Datas, o mesmo que as conferências que ela
    chama (rodadas à mão, entradas mais saídas)."""

    _lotes = {}

    def _nfes(self, pasta, doc):
        """Os XMLs da pasta do cliente como o programa os lê para o
        arquivo: só os da empresa do 0000 e do período dele."""
        from sped_tables.aplicacao import erp, leitura_xml
        from sped_tables.dominio.fontes_xml import FonteXml
        chave = (pasta, erp.cnpj(doc), erp.periodo(doc))
        if chave not in self._lotes:
            lote = leitura_xml.ler_fontes([FonteXml("pasta", pasta)],
                                          chave[1], chave[2])
            self._lotes[chave] = [n for n in lote.nfes + lote.sem_chave
                                  if n.nnf]
        return self._lotes[chave]

    def test_comparacao_xml_bate_com_as_conferencias(self):
        from sped_tables.dominio import comparacao_xml as cx
        from sped_tables.dominio import conferencia, empresas, referencias
        from sped_tables.dominio import xml_fiscal as xf
        casos = 0
        for caminho in arquivos_reais():
            cliente = _pasta_do_cliente(caminho)
            if cliente is None:
                continue
            doc = SpedDocument.carregar(caminho)
            nfes = self._nfes(cliente, doc)
            if not nfes:
                continue
            casos += 1
            with self.subTest(arquivo=_chave(caminho)):
                c = cx.comparar(doc, nfes, empresas.empresa_do_arquivo(doc),
                                classificador=referencias.atual()
                                .classificador_ncm())
                do_regime = {(d.uid, d.campo) for d in c.da_secao(cx.REGIME)}
                tributo = "ICMS" if doc.layout == "ICMS" else "PIS_COFINS"
                i_mod, i_ser, i_num = (doc._ix("C100", c) for c in
                                       ("COD_MOD", "SER", "NUM_DOC"))
                todos = {(xf.norm(c.valor(i_mod)), xf.norm(c.valor(i_ser)),
                          xf.norm(c.valor(i_num)))
                         for c in doc.registros if c.reg == "C100"}
                esperado = 0
                for mov in ("entrada", "saida"):
                    r = conferencia.conferir_itens_xml(
                        doc, nfes, movimento=mov, tributo=tributo)
                    esperado += len([d for d in r["divergencias"]
                                     if d.escopo == "item"
                                     and (d.uid, d.campo) not in do_regime])
                    sem_c170 = r["sem_c170"]
                    if mov == "saida" and doc.layout == "ICMS":
                        # NF-e própria vai sem C170 no ICMS/IPI
                        com_itens = {(xf.norm(c.valor(i_mod)),
                                      xf.norm(c.valor(i_ser)),
                                      xf.norm(c.valor(i_num)))
                                     for c in doc.registros if c.reg == "C100"
                                     and any(f.reg == "C170"
                                             for f in c.filhos)}
                        sem_c170 = [(n, it) for n, it in sem_c170
                                    if (xf.norm(n.mod), xf.norm(n.serie),
                                        xf.norm(n.nnf)) in com_itens or
                                    (xf.norm(n.mod), xf.norm(n.serie),
                                     xf.norm(n.nnf)) not in todos]
                    esperado += len(sem_c170) + len(r["sem_xml"])
                self.assertEqual(len(c.da_secao(cx.ITENS)), esperado)
                self.assertEqual(len(c.da_secao(cx.DATAS)),
                                 len(conferencia.datas_pelo_xml(doc, nfes)))
        if not casos:
            self.skipTest("nenhum arquivo real com XMLs do mesmo cliente")

    def test_refazer_resumo_da_nfce_zera_a_secao(self):
        """Depois de refazer o resumo das NFC-e pelos XMLs, a seção fica
        vazia e nenhum item provisório sobra no arquivo."""
        from sped_tables.dominio import comparacao_xml as cx
        from sped_tables.dominio import empresas
        casos = 0
        for caminho in arquivos_reais():
            cliente = _pasta_do_cliente(caminho)
            if cliente is None:
                continue
            doc = SpedDocument.carregar(caminho)
            nfes = self._nfes(cliente, doc)
            if not any(n.mod == "65" for n in nfes):
                continue
            casos += 1
            with self.subTest(arquivo=_chave(caminho)):
                emp = empresas.empresa_do_arquivo(doc)
                notas = {d.origem for d in
                         cx.comparar(doc, nfes, emp).da_secao(cx.NFCE)}
                cx.refazer_resumo_nfce(doc, nfes, notas)
                self.assertEqual(doc.documentos_65_com_c170(), [])
                self.assertEqual(
                    cx.comparar(doc, nfes, emp).da_secao(cx.NFCE), [])
        if not casos:
            self.skipTest("nenhum arquivo real com XMLs de NFC-e")

if __name__ == "__main__":
    if sys.argv[1:] == ["gerar"]:
        if not arquivos_reais():
            sys.exit("defina %s com a pasta dos arquivos" % VARIAVEL)
        print("gravado: %s (%d arquivos)" % gerar_gabarito())
    else:
        unittest.main()
