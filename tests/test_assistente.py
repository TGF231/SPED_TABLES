# -*- coding: utf-8 -*-
"""Assistente de correção: as etapas e as tarefas saem do diagnóstico e do
estado da sessão, sem Qt e sem arquivo."""

import os
import unittest

from sped_tables.dominio import assistente as ass
from sped_tables.dominio import regras_guia
from sped_tables.dominio.diagnostico import Achado

CAMPOS = "Corrigir campos pelo leiaute"
C190 = regras_guia.RECALCULAR_C190[0]
E110 = regras_guia.RECALCULAR_E110[0]


def _ctx(**mudancas):
    ctx = {"empresa": True, "xmls": None, "origem_xmls": "",
           "alterado": False, "corrigido": False, "recalculados": set(),
           "validada": False, "vistos": [],
           "com_acao": {CAMPOS, "Empresa/Regime",
                        C190, E110, ass.RECALCULAR_M}}
    ctx.update(mudancas)
    return ctx


def _etapas(achados=(), layout="ICMS", info=None, **ctx):
    etapas = ass.montar(layout, list(achados), info or {}, _ctx(**ctx))
    return {e.id: e for e in etapas}, etapas


class TestAssistente(unittest.TestCase):
    def test_seis_etapas_na_ordem(self):
        _por_id, etapas = _etapas()
        self.assertEqual([e.nome for e in etapas],
                         ["Configuração", "Conferência", "Correção",
                          "Recálculo", "Geração", "Validação"])

    def test_empresa_sem_cadastro_e_a_primeira_pendencia(self):
        por_id, etapas = _etapas(empresa=False)
        t = por_id["configuracao"].tarefas[0]
        self.assertEqual((t.estado, t.acao), (ass.PENDENTE, ass.EMPRESA))
        self.assertEqual(ass.proxima(etapas), 0)

    def test_correcao_automatica_vem_antes_e_tem_o_botao(self):
        por_id, _e = _etapas([
            Achado("obrigatorio", "C100", "COD_PART", "", 5),
            Achado("nulo", "0200", "COD_GEN", "", 2)])
        t = por_id["correcao"].tarefas
        self.assertEqual([x.acao for x in t],
                         [CAMPOS, ass.revisar("Correção manual na grade")])
        self.assertEqual(t[0].botao, "Corrigir…")
        self.assertEqual(t[0].quantidade, 2)
        # sem correção automática: o caminho está no texto
        self.assertIn("campo obrigatório em branco", t[1].detalhe)
        self.assertEqual(por_id["correcao"].estado, ass.NAO_FEITO)

    def test_grupo_so_de_avisos_nao_prende_a_etapa(self):
        # o COD_GEN em branco o PVA não cobra: a tarefa fica em "Avisos
        # (opcional)", com o botão de corrigir, e a etapa conclui sem ela
        gen = "Preencher (COD_GEN) pelo NCM (0200)"
        por_id, _e = _etapas([Achado("cod_gen", "0200", "COD_GEN", "", 130,
                                     gravidade="aviso")],
                             com_acao={gen})
        t = por_id["correcao"].tarefas
        self.assertEqual([(x.estado, x.grupo, x.acao) for x in t],
                         [(ass.OPCIONAL, ass.GRUPO_AVISOS, gen)])
        self.assertEqual(por_id["correcao"].estado, ass.CONCLUIDO)
        self.assertEqual(por_id["correcao"].pendentes, [])

    def test_aviso_nao_conta_como_problema(self):
        achados = [Achado("obrigatorio", "C100", "COD_PART", "", 2),
                   Achado("cod_gen", "0200", "COD_GEN", "", 130,
                          gravidade="aviso")]
        self.assertEqual(ass.contar(achados), (2, 130))
        por_id, _e = _etapas(achados)
        diag = por_id["conferencia"].tarefas[0]
        self.assertEqual(diag.quantidade, 2)
        self.assertIn("2 problemas e 130 casos a conferir", diag.detalhe)

    def test_grupo_com_erro_continua_cobrado(self):
        por_id, _e = _etapas([
            Achado("obrigatorio", "C100", "COD_PART", "", 1),
            Achado("obrigatorio", "C100", "COD_PART", "", 1,
                   gravidade="aviso")])
        t = por_id["correcao"].tarefas
        self.assertEqual([(x.estado, x.grupo) for x in t],
                         [(ass.PENDENTE, "")])

    def test_recalculo_nao_e_tarefa_de_correcao(self):
        por_id, _e = _etapas([Achado("red_bc", "C190", "VL_RED_BC", "", 3)])
        self.assertEqual(por_id["correcao"].tarefas, [])
        self.assertEqual(por_id["correcao"].estado, ass.CONCLUIDO)
        estados = {t.id: t.estado for t in por_id["recalculo"].tarefas}
        self.assertEqual(estados, {C190: ass.PENDENTE, E110: ass.FEITA})
        self.assertEqual(por_id["recalculo"].estado, ass.PARCIAL)

    def test_o_que_foi_corrigido_fica_marcado(self):
        por_id, _e = _etapas(
            [Achado("obrigatorio", "C100", "COD_PART", "", 1)],
            vistos=[CAMPOS, "Correção manual na grade"])
        estados = [(t.id, t.estado) for t in por_id["correcao"].tarefas]
        self.assertEqual(estados, [("Correção manual na grade", ass.PENDENTE),
                                   (CAMPOS, ass.FEITA)])
        self.assertEqual(por_id["correcao"].estado, ass.PARCIAL)
        por_id, _e = _etapas(vistos=[CAMPOS])
        self.assertEqual(por_id["correcao"].estado, ass.CONCLUIDO)

    def test_correcao_pede_recalculo_ate_recalcular(self):
        por_id, _e = _etapas(corrigido=True)
        self.assertEqual(por_id["recalculo"].estado, ass.NAO_FEITO)
        por_id, _e = _etapas(corrigido=True, recalculados={C190})
        estados = {t.id: t.estado for t in por_id["recalculo"].tarefas}
        self.assertEqual(estados, {C190: ass.FEITA, E110: ass.PENDENTE})

    def test_contribuicoes_recalcula_o_bloco_m(self):
        por_id, _e = _etapas(layout="CONTRIB", corrigido=True)
        self.assertEqual([t.acao for t in por_id["recalculo"].tarefas],
                         [ass.RECALCULAR_M])

    def test_sem_a_base_a_conferencia_nao_se_da_por_feita(self):
        por_id, _e = _etapas(info={"sem_base": True})
        self.assertEqual(por_id["conferencia"].tarefas[0].estado,
                         ass.PENDENTE)
        self.assertNotEqual(por_id["conferencia"].estado, ass.CONCLUIDO)
        por_id, _e = _etapas(info={"fora_da_base": "021",
                                   "mais_nova_que_a_base": True})
        self.assertIn("importe uma base mais nova",
                      por_id["conferencia"].tarefas[0].detalhe)

    def test_com_sobra_depois_do_9999_nada_mais_se_da_por_conferido(self):
        """Só a leitura foi conferida: o assistente para na Conferência, com
        a orientação, e o recálculo não diz que os totais fecham."""
        a = Achado("depois_do_9999", "", "", "Exporte o arquivo de novo: x")
        por_id, etapas = _etapas([a], info={"depois_do_9999": 4})
        t = por_id["conferencia"].tarefas[0]
        self.assertEqual(t.estado, ass.PENDENTE)
        self.assertIn("Exporte o arquivo de novo: x", t.detalhe)
        self.assertIn("não rodaram", t.detalhe)
        self.assertEqual(ass.proxima(etapas), 1)
        for t in por_id["recalculo"].tarefas:
            self.assertEqual((t.estado, t.acao), (ass.PENDENTE, None))
            self.assertNotIn("fecham", t.detalhe)

    def test_xmls_sao_opcionais(self):
        por_id, _e = _etapas()
        self.assertEqual(por_id["conferencia"].tarefas[1].estado, ass.OPCIONAL)
        self.assertEqual(por_id["conferencia"].estado, ass.CONCLUIDO)
        por_id, _e = _etapas(xmls=3, origem_xmls="pasta X")
        t = por_id["conferencia"].tarefas[1]
        self.assertEqual(t.estado, ass.FEITA)
        self.assertIn("3 documentos (pasta X)", t.detalhe)

    def test_alteracao_pendente_prende_a_geracao(self):
        por_id, etapas = _etapas(alterado=True)
        self.assertEqual(por_id["geracao"].estado, ass.NAO_FEITO)
        self.assertEqual(por_id["geracao"].tarefas[0].acao, ass.SALVAR)
        self.assertEqual(ass.proxima(etapas), 4)
        self.assertIn("Salve antes", por_id["validacao"].tarefas[0].detalhe)

    def test_conclusao_so_com_a_validacao(self):
        _por_id, etapas = _etapas()
        self.assertEqual(ass.faltam(etapas), [("Validação", 2)])
        self.assertEqual(ass.proxima(etapas), 5)
        _por_id, etapas = _etapas(validada=True)
        self.assertEqual(ass.faltam(etapas), [])
        self.assertTrue(all(e.estado == ass.CONCLUIDO for e in etapas))

    def test_etapa_adiante_so_abre_com_a_anterior_resolvida(self):
        _por_id, etapas = _etapas(empresa=False, alterado=True)
        self.assertEqual(ass.limite(etapas), 0)
        self.assertTrue(ass.pode_pular(etapas, 0))
        _por_id, etapas = _etapas(empresa=False, alterado=True,
                                  pulados={"configuracao": "sem cadastro"})
        self.assertEqual(etapas[0].estado, ass.PULADO)
        self.assertEqual(ass.limite(etapas), 4)
        # a validação não se pula: a conclusão só existe com ela
        self.assertFalse(ass.pode_pular(etapas, 5))

    def test_pulo_fica_escrito_na_linha_de_contexto_e_na_geracao(self):
        por_id, etapas = _etapas(corrigido=True, alterado=True,
                                 pulados={"recalculo": "cliente pediu"})
        self.assertEqual(ass.puladas(etapas), [("Recálculo", "cliente pediu")])
        linha = ass.linha_de_contexto(etapas)
        self.assertIn("Etapas puladas: Recálculo — cliente pediu", linha)
        self.assertIn("Falta: Geração (1); Validação (2)", linha)
        aviso = por_id["geracao"].tarefas[0]
        self.assertEqual(aviso.estado, ass.AVISO)
        self.assertIn("Recálculo — cliente pediu", aviso.detalhe)
        self.assertEqual(por_id["validacao"].tarefas[0].estado, ass.AVISO)
        # o aviso não conta como tarefa: salvar ainda é o que falta
        self.assertEqual(por_id["geracao"].estado, ass.NAO_FEITO)

    def test_etapa_pulada_e_depois_feita_esta_concluida(self):
        por_id, etapas = _etapas(pulados={"recalculo": "cliente pediu"})
        self.assertEqual(por_id["recalculo"].estado, ass.CONCLUIDO)
        self.assertEqual(ass.puladas(etapas), [])
        self.assertIn("Falta: Validação (2)", ass.linha_de_contexto(etapas))

    def test_conclusao_na_linha_de_contexto(self):
        _por_id, etapas = _etapas(validada=True)
        self.assertIn("Todas as etapas concluídas",
                      ass.linha_de_contexto(etapas))


class TestEstadoDoAssistente(unittest.TestCase):
    CHAVE = ("99999999000199", "ICMS", "209901")

    def test_pulo_vai_e_volta_do_disco(self):
        from sped_tables.infra import assistente_estado as estado
        self.addCleanup(lambda: os.path.exists(estado.caminho(*self.CHAVE))
                        and os.remove(estado.caminho(*self.CHAVE)))
        self.assertEqual(estado.pulados(*self.CHAVE), {})
        estado.pular(*self.CHAVE, "correcao", "  sem os XMLs  ")
        estado.pular(*self.CHAVE, "recalculo", "cliente pediu")
        self.assertEqual(estado.pulados(*self.CHAVE),
                         {"correcao": "sem os XMLs",
                          "recalculo": "cliente pediu"})
        estado.pular(*self.CHAVE, "correcao", "")
        self.assertEqual(estado.pulados(*self.CHAVE),
                         {"recalculo": "cliente pediu"})


if __name__ == "__main__":
    unittest.main()
