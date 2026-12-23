# -*- coding: utf-8 -*-
"""Ações de *Comparar (SPED ICMS ↔ SPED PIS/COFINS)* e os dois ganchos que
levam correções entre o SPED ICMS/IPI e o SPED PIS/COFINS do mesmo mês:
depois de salvar (para o outro arquivo, no disco) e depois de importar
(do outro arquivo para o aberto).

Tudo o que decide está no domínio (`dominio/comparacao_impostos.py`) e na
aplicação (`aplicacao/comparacao_impostos.py`); aqui só se pergunta e
mostra. Só o Companion e o Full têm o acervo onde o outro arquivo mora.

Os ganchos só valem quando a ação está na versão (`act_comparar_impostos`
existe): numa release ela sai enquanto não estiver pronta, e os ganchos
saem com ela. Falha neles vira aviso — o salvamento já aconteceu, e
exceção num slot do Qt derruba o programa.
"""

import os

from PyQt6.QtWidgets import QFileDialog

from sped_tables.aplicacao import comparacao_impostos as app
from sped_tables.dominio import comparacao_impostos as ci
from sped_tables.dominio import empresas as emp_mod
from sped_tables.dominio.sped_model import EntradaInvalida, SpedDocument
from sped_tables.infra import falhas
from sped_tables.interface.aviso_embutido import Pergunta
from sped_tables.interface.comum import (
    abrir_janela, em_segundo_plano, informar,
)
from sped_tables.interface.dialogos.comparacao_impostos import (
    TITULO, DialogoComparacaoImpostos, DialogoLevarCorrecoes, linha_mudanca,
)

NOMES = app.NOMES


def _nome(layout):
    return "SPED %s" % NOMES.get(layout, layout)


def _resumo(res, destino):
    partes = ["%d correção(ões) gravada(s) no %s." % (len(res.aplicadas),
                                                     destino)]
    if res.ja_estavam:
        partes.append("%d já estavam assim." % len(res.ja_estavam))
    if res.conflitos:
        partes.append("%d ficaram de fora por conflito:" % len(res.conflitos))
        partes += ["  %s — %s" % (linha_mudanca(m), motivo)
                   for m, motivo in res.conflitos]
    if res.refeito:
        partes.append("Refeito: %s." % ", ".join(res.refeito))
    partes += res.avisos
    return "\n".join(partes)


class ControladorComparacaoImpostos:

    #: correções que não entraram (arquivo recusado ou que não se gravou);
    #: quem espera a resposta de uma oferta compara com o que era antes
    _correcoes_falhas = 0
    #: `(título, resumo)` das correções levadas, para mostrar de novo depois
    #: de uma troca de arquivo
    _resumos_levados = ()

    # ------------------------------------------------------------ apoio
    def _com_acervo(self):
        return self.sessao.arquivar and self.sessao.chave() is not None

    def _ganchos_ligados(self):
        return getattr(self, "act_comparar_impostos", None) is not None \
            and self.doc is not None and self._com_acervo()

    def _sem_derrubar(
            self, funcao, *args, titulo=TITULO,
            falha="Não foi possível conferir o SPED do outro imposto"):
        """Roda `funcao`; exceção vira aviso em vez de subir ao slot."""
        try:
            funcao(*args)
        except Exception as e:                              # noqa: BLE001
            falhas.log.exception("comparação com o outro imposto")
            informar(self, titulo, "%s: %s" % (falha, e))

    def _em_fundo(self, texto, funcao):
        """Leitura de arquivo e comparação fora da thread da interface."""
        return em_segundo_plano(self, TITULO, texto,
                                lambda _progresso, _cancelar: funcao())

    def _outros_do_aberto(self):
        """`[Outro]` do arquivo aberto, só dos estabelecimentos dele."""
        if not self._com_acervo():
            return []
        cnpj, layout, periodo = self.sessao.chave()
        estabs = set(ci.estabelecimentos(self.doc))
        return [o for o in app.outros(cnpj, layout, periodo)
                if o.estab in estabs]

    # ------------------------------------------------------------ ação
    def comparar_impostos(self):
        self._sem_derrubar(self._comparar_impostos)

    def _comparar_impostos(self):
        if not self.doc:
            return
        outros = self._outros_do_aberto()
        if not outros:
            if self._com_acervo():
                informar(self, TITULO,
                         "O SPED do outro imposto deste mês não está no "
                         "programa: importe-o para comparar, ou escolha o "
                         "arquivo.",
                         proximos=(("Escolher arquivo…",
                                    self._comparar_com_arquivo),))
            else:
                self._comparar_com_arquivo()
            return
        outro = outros[0]
        if len(outros) > 1:
            rotulos = ["%s (%s)" % (emp_mod.formatar_cnpj(o.estab),
                                    os.path.basename(o.caminho_origem))
                       for o in outros]
            escolha, ok = Pergunta.getItem(
                self, TITULO, "Estabelecimento a comparar:", rotulos, 0,
                False)
            if not ok:
                return
            outro = outros[rotulos.index(escolha)]
        self._mostrar(self._em_fundo(
            "Lendo o %s…" % _nome(outro.layout),
            lambda: SpedDocument.carregar(outro.caminho_versao)),
            outro.estab, outro)

    def _comparar_com_arquivo(self):
        if not self.doc:
            return
        escolha = self._escolher_outro(TITULO)
        if escolha is not None:
            _caminho, outro_doc, estab = escolha
            self._mostrar(outro_doc, estab, None)

    def _escolher_outro(self, titulo):
        """Pede o arquivo do SPED do outro imposto e confere o par:
        `(caminho, documento, estabelecimento)`, ou None (desistência ou
        arquivo recusado, já avisado)."""
        caminho, _ = QFileDialog.getOpenFileName(
            self, "SPED do outro imposto", os.path.dirname(self.caminho or ""),
            "Arquivos SPED (*.txt);;Todos os arquivos (*)")
        if not caminho:
            return None
        try:
            outro_doc = self._em_fundo("Lendo o arquivo…",
                                       lambda: SpedDocument.carregar(caminho))
        except Exception as e:                              # noqa: BLE001
            informar(self, titulo, "Não foi possível ler o arquivo:\n%s" % e)
            return None
        if outro_doc.layout == self.doc.layout or outro_doc.layout not in \
                NOMES or ci.periodo(outro_doc) != ci.periodo(self.doc):
            informar(self, titulo, "Escolha o %s do mesmo mês."
                     % _nome("CONTRIB" if self.doc.layout == "ICMS"
                             else "ICMS"))
            return None
        icms = self.doc if self.doc.layout == "ICMS" else outro_doc
        estab = (ci.estabelecimentos(icms) or [""])[0]
        contrib = outro_doc if icms is self.doc else self.doc
        if estab not in ci.estabelecimentos(contrib):
            informar(self, titulo,
                     "O SPED PIS/COFINS escolhido não tem o estabelecimento "
                     "%s (C010)." % emp_mod.formatar_cnpj(estab))
            return None
        return caminho, outro_doc, estab

    def _mostrar(self, outro_doc, estab, outro):
        """A tela de comparação; `outro` (do acervo) permite gravar o
        outro arquivo e dá a direção pelo histórico."""
        doc = self.doc
        chave = self.sessao.chave()

        def calcular():
            aberto = ci.fatos(doc, estab)
            do_outro = ci.fatos(outro_doc, estab)
            corr_aberto = corr_outro = frozenset()
            if outro is not None:
                corr_aberto = app.corrigidos(*chave, estab)
                corr_outro = app.corrigidos(outro.cnpj, outro.layout,
                                            outro.periodo, estab)
            if doc.layout == "ICMS":
                return ci.comparar(aberto, do_outro, corr_aberto, corr_outro)
            return ci.comparar(do_outro, aberto, corr_outro, corr_aberto)
        difs = self._em_fundo("Comparando…", calcular)
        nome_outro = "o %s %s" % (_nome(outro_doc.layout), os.path.basename(
            outro.caminho_origem if outro else outro_doc.caminho or ""))
        dlg = DialogoComparacaoImpostos(self, doc.layout, difs, nome_outro,
                                        outro is not None)

        def aplicar():
            if self.doc is not doc:
                return
            escolhidas = dlg.escolhidas()
            avisos = []
            no_aberto = [m for m, d in escolhidas if d == "aberto"]
            no_outro = [m for m, d in escolhidas if d == "outro"]
            if no_aberto:
                avisos.append(self._aplicar_no_aberto(estab, no_aberto,
                                                      outro_doc.layout)[1])
            if no_outro and outro is not None:
                avisos.append(self._levar(outro, no_outro)[1])
            if avisos:
                informar(self, TITULO, "\n\n".join(a for a in avisos if a))
        abrir_janela(self, dlg, ao_aceitar=aplicar)

    def _aplicar_no_aberto(self, estab, mudancas, layout_origem):
        """`(entrou, resumo)`."""
        try:
            res = ci.aplicar(self.doc, estab, mudancas)
        except EntradaInvalida as e:
            self._correcoes_falhas += 1
            return False, "Nada foi alterado no arquivo aberto: %s" % e
        if res.aplicadas:
            self.sessao.marcar_alterado(app.rotulo(layout_origem))
            self._marcar_alterado()
            self._montar_abas()
        return True, _resumo(res, "arquivo aberto") + (
            "\nSalve para guardar." if res.aplicadas else "")

    def _levar(self, outro, mudancas):
        """`(entrou, resumo)`."""
        try:
            res = app.levar(outro, outro.estab, mudancas,
                            self.sessao.caminho, app.rotulo(self.doc.layout))
        except app.OutroIndisponivel as e:
            self._correcoes_falhas += 1
            return False, str(e)
        except Exception as e:                              # noqa: BLE001
            falhas.log.exception("levar ao outro imposto")
            self._correcoes_falhas += 1
            return False, "Nada foi gravado no %s: %s" % (
                _nome(outro.layout), e)
        texto = _resumo(res, _nome(outro.layout))
        if res.aplicadas:
            texto += ("\nA versão anterior do outro arquivo continua em "
                      "Versões: desfazer é restaurá-la.")
        return True, texto

    def _levar_da_oferta(self, outro, mudancas):
        titulo = "Levar as correções ao %s" % _nome(outro.layout)
        entrou, texto = self._levar(outro, mudancas)
        if entrou:
            self._resumos_levados = [*self._resumos_levados, (titulo, texto)]
        informar(self, titulo, texto)

    # ----------------------------------------------------------- ganchos
    def _levar_depois_de_salvar(self):
        """Depois de salvar: oferece levar ao outro arquivo as correções de
        campo em comum feitas neste salvamento."""
        if self._ganchos_ligados():
            self._sem_derrubar(self._oferecer_levar)

    def _oferecer_levar(self):
        mudancas = self.sessao.mudancas_do_salvamento
        for outro in self._outros_do_aberto():
            muds = mudancas.get(outro.estab) or []
            if not muds:
                continue
            try:
                prev = self._em_fundo(
                    "Conferindo o %s…" % _nome(outro.layout),
                    lambda o=outro, m=muds: ci.previa(
                        SpedDocument.carregar(o.caminho_versao), o.estab, m))
            except Exception:                               # noqa: BLE001
                falhas.log.exception("prévia do outro imposto")
                continue
            if not (prev.aplicadas or prev.conflitos):
                continue
            nome = _nome(outro.layout)
            dlg = DialogoLevarCorrecoes(
                self, prev, nome,
                "Este salvamento mudou %d campo(s) que o %s do mesmo mês "
                "também tem. Levar a correção para lá?" % (len(muds), nome))
            abrir_janela(self, dlg, chave="levar:%s:%s" % (outro.layout,
                                                           outro.estab),
                         ao_aceitar=lambda o=outro, m=muds:
                             self._levar_da_oferta(o, m))

    def _oferecer_ao_importar(self, resultado):
        """Depois de importar o arquivo pela primeira vez: oferece aplicar
        nele o que o outro arquivo já corrigiu desde a importação dele."""
        entrada = resultado.entrada or {}
        if self._ganchos_ligados() and entrada.get("nova") \
                and entrada.get("motivo") == "abertura":
            self._sem_derrubar(self._oferecer_trazer)

    def _oferecer_trazer(self):
        doc = self.doc
        for outro in self._outros_do_aberto():
            def conferir(o=outro):
                m = app.mudancas_desde_importacao(o, o.estab)
                return m, (ci.previa(doc, o.estab, m) if m else None)
            try:
                muds, prev = self._em_fundo(
                    "Conferindo o %s…" % _nome(outro.layout), conferir)
            except Exception:                               # noqa: BLE001
                falhas.log.exception("correções do outro imposto")
                continue
            if prev is None or not prev.aplicadas:
                continue
            nome = _nome(outro.layout)

            def aplicar(o=outro, m=muds):
                if self.doc is not doc:
                    return
                informar(self, "Correções do %s" % _nome(o.layout),
                         self._aplicar_no_aberto(o.estab, m, o.layout)[1])
            dlg = DialogoLevarCorrecoes(
                self, prev, "arquivo aberto",
                "O %s do mesmo mês foi corrigido no programa depois de "
                "importado. Aplicar as mesmas correções neste arquivo?"
                % nome)
            abrir_janela(self, dlg, chave="trazer:%s" % outro.estab,
                         ao_aceitar=aplicar)
