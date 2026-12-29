# -*- coding: utf-8 -*-
"""Carregar, gravar e editar a estrutura do documento."""

import os
import unittest
from unittest import mock

from sped_tables.dominio.sped_model import SpedDocument
from tests.fabrica import (PastaTemporaria, com_sobra_depois_do_9999,
                           contrib_basico, icms_basico, ler)


class TestIdaEVolta(unittest.TestCase):
    """Abrir e salvar sem mexer em nada devolve o mesmo arquivo."""

    def test_icms_e_contrib_voltam_identicos(self):
        for montador in (icms_basico(), contrib_basico()):
            with self.subTest(layout=montador.layout), PastaTemporaria() as p:
                caminho = montador.gravar(p)
                original = ler(caminho)
                doc = SpedDocument.carregar(caminho)
                self.assertEqual(doc.layout, montador.layout)
                doc.salvar(caminho)
                self.assertEqual(ler(caminho), original)

    def test_ordem_dos_9900_do_arquivo_e_mantida(self):
        """Cada ERP ordena os 9900 do seu jeito; nos arquivos reais do
        cliente A, abrir e salvar reordenava 31 e 39 linhas."""
        with PastaTemporaria() as p:
            caminho = icms_basico().gravar(p)
            linhas = ler(caminho).split(b"\r\n")
            ix = [i for i, l in enumerate(linhas) if l.startswith(b"|9900|")]
            linhas[ix[0]:ix[-1] + 1] = linhas[ix[0]:ix[-1] + 1][::-1]
            with open(caminho, "wb") as fh:
                fh.write(b"\r\n".join(linhas))
            original = ler(caminho)
            doc = SpedDocument.carregar(caminho)
            doc.salvar(caminho)
            self.assertEqual(ler(caminho), original)
            # tipo que some sai da lista; os demais não mudam de lugar
            for c190 in [r for r in doc.registros if r.reg == "C190"]:
                doc.remover_registro(c190)
            tipos = [l.split("|")[2] for l in doc.gerar_texto().splitlines()
                     if l.startswith("|9900|")]
            antes = [l.split(b"|")[2].decode() for l in original.split(b"\r\n")
                     if l.startswith(b"|9900|")]
            self.assertEqual(tipos, [t for t in antes if t != "C190"])

    def test_hierarquia_pai_filho(self):
        with PastaTemporaria() as p:
            doc = SpedDocument.carregar(icms_basico().gravar(p))
        c100 = next(r for r in doc.registros if r.reg == "C100")
        self.assertEqual([f.reg for f in c100.filhos],
                         ["C170", "C170", "C170", "C190"])
        self.assertIn("C100", doc.tipos_raiz_do_bloco("C"))
        self.assertNotIn("C170", doc.tipos_raiz_do_bloco("C"))


class TestEncoding(unittest.TestCase):
    TEXTO = "AÇÚCAR REFINADO UNIÃO"

    def _com_descricao(self, pasta, encoding):
        m = icms_basico()
        for campos in m.linhas:
            if campos[0] == "0200":
                campos[2] = self.TEXTO
                break
        return m.gravar(pasta, encoding=encoding)

    def test_utf8_e_lido_como_utf8_e_gravado_em_latin1(self):
        with PastaTemporaria() as p:
            caminho = self._com_descricao(p, "utf-8")
            doc = SpedDocument.carregar(caminho)
            self.assertTrue(doc.encoding_lido.startswith("utf-8"))
            descr = next(r.valor(2) for r in doc.registros if r.reg == "0200")
            self.assertEqual(descr, self.TEXTO)
            doc.salvar(caminho)
            self.assertIn(self.TEXTO,
                          ler(caminho).decode("latin-1"))

    def test_latin1_continua_latin1(self):
        with PastaTemporaria() as p:
            doc = SpedDocument.carregar(self._com_descricao(p, "latin-1"))
        self.assertEqual(doc.encoding_lido, "latin-1")
        self.assertEqual(doc.encoding, "latin-1")


class TestGravacaoSegura(unittest.TestCase):
    """Falha na gravação não pode destruir o arquivo de destino."""

    def test_caractere_fora_do_latin1_recusa_e_preserva_o_arquivo(self):
        with PastaTemporaria() as p:
            caminho = icms_basico().gravar(p)
            original = ler(caminho)
            doc = SpedDocument.carregar(caminho)
            reg = next(r for r in doc.registros if r.reg == "0200")
            reg.set_valor(2, "PRODUTO — COM TRAVESSÃO")
            with self.assertRaises(ValueError) as ctx:
                doc.salvar(caminho)
            self.assertIn("linha", str(ctx.exception))
            self.assertEqual(ler(caminho), original)
            self.assertFalse(os.path.exists(caminho + ".tmp"))

    def test_bloco_9_e_recontado(self):
        with PastaTemporaria() as p:
            doc = SpedDocument.carregar(icms_basico().gravar(p))
        c100 = next(r for r in doc.registros if r.reg == "C100")
        doc.remover_registro(c100.filhos[0])
        linhas = doc.gerar_texto().splitlines()
        self.assertIn("|9900|C170|2|", linhas)
        self.assertEqual(linhas[-1], "|9999|%d|" % len(linhas))
        c990 = next(l for l in linhas if l.startswith("|C990|"))
        n_c = sum(1 for l in linhas if l.startswith("|C"))
        self.assertEqual(c990, "|C990|%d|" % n_c)


class TestNovoRegistro(unittest.TestCase):
    """Registro criado nasce com a largura do leiaute (não `|C170|`)."""

    def test_largura_vem_do_arquivo(self):
        with PastaTemporaria() as p:
            doc = SpedDocument.carregar(icms_basico().gravar(p))
        c100 = next(r for r in doc.registros if r.reg == "C100")
        largura = len(c100.filhos[0].campos)
        novo = doc.novo_registro("C170", pai=c100, depois=c100.filhos[2])
        self.assertEqual(len(novo.campos), largura)
        self.assertEqual(novo.campos[0], "C170")

    def test_primeiro_do_tipo_usa_o_leiaute(self):
        with PastaTemporaria() as p:
            doc = SpedDocument.carregar(icms_basico().gravar(p))
        novo = doc.novo_registro("0500")
        self.assertGreater(len(novo.campos), 1)
        self.assertNotIn("Campo", "".join(novo.campos))


class TestLinhasMalformadas(unittest.TestCase):
    """Nada do arquivo some sem aviso (até a 0.55.0: a linha sem o | final
    perdia o último campo; a sem o | inicial sumia ao salvar)."""

    def _arquivo(self, pasta, mexer):
        caminho = icms_basico().gravar(pasta)
        linhas = ler(caminho).decode("latin-1").split("\r\n")
        mexer(linhas)
        with open(caminho, "wb") as fh:
            fh.write("\r\n".join(linhas).encode("latin-1"))
        return caminho

    def test_sem_pipe_final_le_o_ultimo_campo_e_acusa(self):
        from sped_tables.dominio import diagnostico

        def tirar_pipe(linhas):
            i = next(k for k, l in enumerate(linhas)
                     if l.startswith("|0200|"))
            linhas[i] = linhas[i].rstrip("|")
        with PastaTemporaria() as p:
            doc = SpedDocument.carregar(self._arquivo(p, tirar_pipe))
            r = next(r for r in doc.registros if r.reg == "0200")
            self.assertEqual(r.valor(doc._ix("0200", "COD_NCM")), "21069090")
            self.assertEqual([reg for _n, reg in doc.sem_pipe_final],
                             ["0200"])
            achados, _i = diagnostico.verificar(doc)
            self.assertIn(("sem_pipe_final", 1),
                          diagnostico.impedem_importacao(achados))
            # salvar grava a linha com o pipe, sem perder o campo
            doc.salvar(os.path.join(p, "saida.txt"))
            texto = ler(os.path.join(p, "saida.txt")).decode("latin-1")
            self.assertIn("|21069090|", texto)

    def test_linha_sem_pipe_inicial_exige_decisao_ao_salvar(self):
        from sped_tables.aplicacao.sessao import Sessao
        from sped_tables.dominio import diagnostico
        from sped_tables.dominio.sped_model import LinhasInvalidas
        with PastaTemporaria() as p:
            caminho = self._arquivo(
                p, lambda linhas: linhas.insert(3, "lixo sem pipe"))
            original = ler(caminho)
            s = Sessao()
            s.abrir(caminho)
            self.assertEqual(s.doc.linhas_invalidas, [(4, "lixo sem pipe")])
            achados, _i = diagnostico.verificar(s.doc)
            self.assertIn(("linha_invalida", 1),
                          diagnostico.impedem_importacao(achados))
            with self.assertRaises(LinhasInvalidas) as ctx:
                s.salvar()
            self.assertIn("linha 4: lixo sem pipe", str(ctx.exception))
            self.assertEqual(ler(caminho), original)     # nada gravado
            s.salvar(descartar_invalidas=True)
            self.assertNotIn(b"lixo", ler(caminho))
            self.assertEqual(s.doc.linhas_invalidas, [])


class TestDepoisDoEncerramento(unittest.TestCase):
    """O que vem depois do 9999: a assinatura do PVA e a sobra de um arquivo
    exportado errado."""

    def test_assinatura_depois_do_9999_nao_e_linha_invalida(self):
        texto = icms_basico().texto() + "SBRCAAEPDR0\x80\x06\t*lixo|\n\x13mais\n"
        doc = SpedDocument.de_texto(texto)
        self.assertEqual(doc.linhas_invalidas, [])
        self.assertEqual(doc.sem_pipe_final, [])
        self.assertEqual(doc.assinatura,
                         "SBRCAAEPDR0\x80\x06\t*lixo|\n\x13mais")
        self.assertEqual(doc.depois_do_9999, 0)
        self.assertEqual(doc.gerar_texto(), icms_basico().texto())

    def test_linha_com_pipe_dentro_da_assinatura_nao_e_registro(self):
        doc = SpedDocument.de_texto(
            icms_basico().texto() + "SBRCAAEPDR0\x80\n|C100|lixo|\n")
        self.assertEqual(doc.depois_do_9999, 0)
        self.assertEqual(doc.registros[-1].reg, "9999")

    def test_sem_assinatura_os_atributos_ficam_vazios(self):
        doc = SpedDocument.de_texto(icms_basico().texto())
        self.assertEqual((doc.assinatura, doc.depois_do_9999), ("", 0))

    def test_salvar_remove_a_assinatura_e_deixa_de_avisar(self):
        with PastaTemporaria() as p:
            caminho = os.path.join(p, "assinado.txt")
            with open(caminho, "wb") as fh:
                fh.write((icms_basico().texto()
                          + "SBRCAAEPDR0\x80\x06lixo").encode("latin-1"))
            doc = SpedDocument.carregar(caminho)
            self.assertTrue(doc.assinatura)
            doc.salvar(caminho)                 # sem `descartar_invalidas`
            self.assertEqual(ler(caminho),
                             icms_basico().texto().encode("latin-1"))
            self.assertEqual(doc.assinatura, "")

    def test_linha_solta_antes_do_9999_continua_invalida(self):
        for solta in ("lixo", "SBRCAAEPDR0lixo"):
            with self.subTest(solta=solta):
                linhas = icms_basico().texto().split("\r\n")
                linhas.insert(3, solta)
                doc = SpedDocument.de_texto("\r\n".join(linhas))
                self.assertEqual(doc.linhas_invalidas, [(4, solta)])
                self.assertEqual(doc.assinatura, "")

    def test_linha_solta_depois_do_9999_que_nao_e_assinatura(self):
        doc = SpedDocument.de_texto(icms_basico().texto() + "lixo\r\n")
        self.assertEqual([t for _n, t in doc.linhas_invalidas], ["lixo"])

    def test_registros_depois_do_9999(self):
        # o arquivo inteiro e, depois do 9999, C100, C100, C190, C190
        # agrupados por tipo: os C190 perderam a nota de origem e caem todos
        # na última
        from sped_tables.dominio import diagnostico
        doc = SpedDocument.de_texto(com_sobra_depois_do_9999())
        self.assertEqual(doc.depois_do_9999, 4)
        ultima = [r for r in doc.registros if r.reg == "C100"][-1]
        self.assertEqual([f.reg for f in ultima.filhos], ["C190", "C190"])
        self.assertEqual(doc.chaves_repetidas(), [])       # nada a fundir
        self.assertEqual(doc.documentos_c190_duplicados(), [])
        achados, _ = diagnostico.verificar(doc)
        self.assertEqual([(a.tipo, a.gravidade) for a in achados],
                         [("depois_do_9999", "erro")])

    def test_com_sobra_nenhum_calculo_soma_os_resumos(self):
        """Os C190 da sobra são de notas diferentes: nenhum caminho da fusão
        nem do recálculo pode somá-los — nem pondo a soma no C100 ou no
        E110."""
        from sped_tables.dominio.sped_model import SobraDepoisDoFim
        doc = SpedDocument.de_texto(com_sobra_depois_do_9999(
            icms_basico().reg("E110")))
        antes = [list(r.campos) for r in doc.registros]
        ultima = [r for r in doc.registros if r.reg == "C100"][-1]
        self.assertEqual(doc.fundir_chaves_repetidas(), 0)
        for nome, args in (("fundir_c190_duplicados", (ultima,)),
                           ("refazer_c190", (ultima,)),
                           ("consolidar_c190_em_massa", ()),
                           ("consolidar_c190_em_massa", ([ultima],)),
                           ("recalcular_e110", ()),
                           ("alterar_icms", ())):
            with self.subTest(nome=nome, args=len(args)):
                with self.assertRaises(SobraDepoisDoFim) as ctx:
                    kw = {"aliq_para": 12} if nome == "alterar_icms" else {}
                    getattr(doc, nome)(*args, **kw)
                self.assertIn("há 4 registros depois do encerramento",
                              str(ctx.exception))
                self.assertEqual([list(r.campos) for r in doc.registros],
                                 antes)

    def test_refazer_c190_sem_repetido_tambem_recusa(self):
        """Um C190 só na última nota: não há o que fundir, mas ele também
        não é dela, e o C100 receberia os totais de outra nota."""
        from sped_tables.dominio.sped_model import SobraDepoisDoFim
        linhas = com_sobra_depois_do_9999().split("\r\n")
        doc = SpedDocument.de_texto("\r\n".join(linhas[:-2]))
        self.assertEqual(doc.depois_do_9999, 3)
        ultima = [r for r in doc.registros if r.reg == "C100"][-1]
        ultima.set_valor(doc._ix("C100", "VL_ICMS"), "0")
        with self.assertRaises(SobraDepoisDoFim):
            doc.refazer_c190(ultima)
        self.assertEqual(ultima.valor(doc._ix("C100", "VL_ICMS")), "0")

    def test_com_sobra_nada_cria_registro(self):
        """O registro novo se ancora no último do tipo, que é da sobra:
        ficaria depois do 9999 sem a marca, e sobreviveria ao apagar dela.
        Quem remove ou preenche antes de criar recusa antes de mexer."""
        from tests.test_conferencia import _contrib_nfce
        from sped_tables.dominio.sped_model import SobraDepoisDoFim

        def ultimo(d, reg):
            return [r for r in d.registros if r.reg == reg][-1]
        item = mock.Mock(cfop="5102", vprod=10.0, vdesc=0.0, pis_cst="01",
                         pis_aliq="1.65", cofins_cst="01", cofins_aliq="7.6",
                         pis_vbc=10.0, pis_vpis=0.17, cofins_vbc=10.0,
                         cofins_vcofins=0.76)
        inventario = [{"cod_item": "P1", "qtd": "2", "vl_item": "20,00"}]
        for nome, montador, criar in (
                ("solto", icms_basico, lambda d: d.novo_registro(
                    "C100", pai=ultimo(d, "C100").pai,
                    depois=ultimo(d, "C100"))),
                ("sem âncora", icms_basico, lambda d: d.novo_registro(
                    "H001")),
                ("0190", icms_basico, lambda d: d.novo_registro(
                    "0190", pai=ultimo(d, "0001"),
                    depois=ultimo(d, "0190"))),
                ("0500", icms_basico, lambda d: d.criar_conta_0500(
                    "1.1", "ESTOQUE")),
                ("cod_cta", icms_basico, lambda d: d.preencher_cod_cta(
                    "C170", "1.1")),
                ("inventário", icms_basico, lambda d:
                    d.importar_inventario_h010(inventario, "31082026")),
                ("c175", _contrib_nfce, lambda d:
                    d.consolidar_c175_de_itens(
                        next(r for r in d.registros if r.reg == "C175").pai,
                        [item])),
                ("fictícios", icms_basico, lambda d:
                    d.gerar_c170_ficticios_65([]))):
            with self.subTest(nome):
                m = montador()
                texto = com_sobra_depois_do_9999(m) if montador is \
                    icms_basico else m.texto() + "|C100|0|\r\n"
                doc = SpedDocument.de_texto(texto)
                antes = [(r.uid, list(r.campos)) for r in doc.registros]
                with self.assertRaises(SobraDepoisDoFim) as ctx:
                    criar(doc)
                self.assertIn("Exporte o arquivo de novo",
                              str(ctx.exception))
                self.assertEqual([(r.uid, r.campos) for r in doc.registros],
                                 antes)

    def test_com_sobra_a_conta_sem_0500_ainda_se_preenche(self):
        """Sem cadastrar a conta, só campos vazios são preenchidos: não cria
        registro, e nada impede."""
        doc = SpedDocument.de_texto(com_sobra_depois_do_9999())
        res = doc.preencher_cod_cta("C170", "1.1", criar_0500=False)
        self.assertGreater(res["registros"], 0)

    def test_com_sobra_salvar_recusa_antes_de_tocar_em_disco(self):
        """Gravada, a sobra entraria antes do bloco 9 e o arquivo reaberto
        pareceria inteiro."""
        from sped_tables.dominio.sped_model import SobraDepoisDoFim
        with PastaTemporaria() as p:
            caminho = os.path.join(p, "sobra.txt")
            with open(caminho, "wb") as fh:
                fh.write(com_sobra_depois_do_9999().encode("latin-1"))
            antes = ler(caminho)
            doc = SpedDocument.carregar(caminho)
            outro = os.path.join(p, "outro.txt")
            for destino in (None, outro):
                with self.subTest(destino=bool(destino)), \
                        self.assertRaises(SobraDepoisDoFim) as ctx:
                    doc.salvar(destino, descartar_invalidas=True)
                self.assertIn("O arquivo não foi gravado",
                              str(ctx.exception))
                self.assertIn("Exporte o arquivo de novo",
                              str(ctx.exception))
            self.assertEqual(ler(caminho), antes)
            self.assertEqual(os.listdir(p), ["sobra.txt"])
            self.assertEqual(doc.caminho, caminho)

    def test_apagada_a_sobra_tudo_volta(self):
        """Conta o que ainda está no documento: apagados os registros
        soltos, um a um ou em lote, os cálculos, o Diagnóstico e o salvar
        voltam na mesma sessão."""
        from sped_tables.dominio import diagnostico

        def um_a_um(doc, soltos):
            for i, r in enumerate(soltos):
                doc.remover_registro(r)
                self.assertEqual(doc.depois_do_9999, 3 - i)

        def no_lote(doc, soltos):
            with doc.lote():
                for r in soltos:
                    doc.remover_registro(r)
            doc.remover_registros(soltos)       # já fora: não desconta

        for nome, apagar in (
                ("um a um", um_a_um), ("no lote", no_lote),
                ("juntos", lambda d, s: d.remover_registros(s)),
                # os C190 vão com a nota em que a leitura os pendurou
                ("só as notas", lambda d, s: d.remover_registros(
                    [r for r in s if r.reg == "C100"]))):
            with self.subTest(nome), PastaTemporaria() as p:
                doc = SpedDocument.de_texto(com_sobra_depois_do_9999())
                soltos = doc.registros[-4:]
                apagar(doc, soltos if nome != "um a um" else soltos[::-1])
                self.assertEqual(doc.depois_do_9999, 0)
                self.assertEqual(doc.orientacao_da_sobra(), "")
                doc.consolidar_c190_em_massa()
                achados, info = diagnostico.verificar(doc)
                self.assertNotIn("depois_do_9999", [a.tipo for a in achados])
                self.assertFalse(info["depois_do_9999"])
                caminho = doc.salvar(os.path.join(p, "limpo.txt"))
                self.assertEqual(SpedDocument.carregar(caminho)
                                 .depois_do_9999, 0)

    def test_registro_da_nota_apagado_nao_libera(self):
        doc = SpedDocument.de_texto(com_sobra_depois_do_9999())
        nota = next(r for r in doc.registros if r.reg == "C100")
        doc.remover_registro(nota)
        self.assertEqual(doc.depois_do_9999, 4)

    def test_sobra_com_o_9999_apagado_continua_acusada(self):
        from sped_tables.dominio import diagnostico
        doc = SpedDocument.de_texto(com_sobra_depois_do_9999())
        solto = doc.registros[-4]
        doc.remover_registro(next(r for r in doc.registros
                                  if r.reg == "9999"))
        achados, _ = diagnostico.verificar(doc)
        self.assertEqual([(a.tipo, a.uid) for a in achados],
                         [("depois_do_9999", solto.uid)])

    def test_texto_com_a_sobra_no_fim_guarda_a_marca(self):
        """A cópia de trabalho e a de emergência não podem esconder a
        sobra; o texto comum continua levando tudo para antes do bloco 9."""
        texto = com_sobra_depois_do_9999()
        doc = SpedDocument.de_texto(texto)
        self.assertEqual(doc.gerar_texto(sobra_no_fim=True), texto)
        self.assertEqual(SpedDocument.de_texto(doc.gerar_texto())
                         .depois_do_9999, 0)
        limpo = SpedDocument.de_texto(icms_basico().texto())
        self.assertEqual(limpo.gerar_texto(sobra_no_fim=True),
                         limpo.gerar_texto())


if __name__ == "__main__":
    unittest.main()
