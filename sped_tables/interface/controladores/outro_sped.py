# -*- coding: utf-8 -*-
"""A ferramenta que mora no SPED do outro imposto: pergunta, abre o
arquivo do mesmo mês e a dispara lá.

A ordem importa: aberto pela primeira vez, o outro arquivo pode receber a
oferta de correções (`_oferecer_ao_importar`), e a ferramenta só roda
depois da resposta — senão o cálculo sairia sobre os dados velhos. Antes
de abrir, o mesmo vale para a oferta de *levar*: salvar o arquivo aberto a
deixa na tela, e abrir outro por cima a recusaria sem resposta.
"""

import os
from functools import partial

from PyQt6.QtCore import QTimer, Qt

from sped_tables.dominio import comparacao_impostos as ci
from sped_tables.dominio import empresas as emp_mod
from sped_tables.interface import acoes
from sped_tables.interface.aviso_embutido import Caixa, Pergunta
from sped_tables.interface.comum import informar

_EFD = {"ICMS": "EFD ICMS/IPI", "CONTRIB": "EFD Contribuições"}


def _mes(doc):
    ini = ci.periodo(doc)[0]
    return "%s/%s" % (ini[2:4], ini[4:8])


class ControladorOutroSped:

    #: `(doc, atributo, período, estabelecimento)` à espera do fim da carga
    _ferramenta_pendente = None
    #: nome da ferramenta pedida, para o aviso de falha
    _titulo_outro = ""

    def abrir_no_outro_sped(self, atributo):
        self._titulo_outro = acoes.nome(acoes.por_atributo(atributo))
        self._resumos_levados = []
        self._protegido(self._abrir_no_outro_sped, atributo)

    def _protegido(self, funcao, *args):
        self._sem_derrubar(
            funcao, *args, titulo=self._titulo_outro,
            falha="Não foi possível continuar no outro SPED")

    def _abrir_no_outro_sped(self, atributo):
        acao = acoes.por_atributo(atributo)
        if not self.doc or not acoes.mora_no_outro(acao, self.doc.layout):
            return
        titulo = acoes.nome(acao)
        periodo = ci.periodo(self.doc)
        achados = [o for o in self._outros_do_aberto()
                   if os.path.isfile(o.caminho_origem)]
        outro = achados[0] if achados else None
        if len(achados) > 1:
            rotulos = ["%s (%s)" % (emp_mod.formatar_cnpj(o.estab),
                                    os.path.basename(o.caminho_origem))
                       for o in achados]
            escolha, ok = Pergunta.getItem(
                self, titulo, "Estabelecimento:", rotulos, 0, False)
            if not ok:
                return
            outro = achados[rotulos.index(escolha)]
        resposta = self._perguntar_outro(titulo, outro is not None)
        if resposta == "abrir":
            caminho, estab = outro.caminho_origem, outro.estab
        elif resposta == "escolher":
            escolhido = self._escolher_outro(titulo)
            if escolhido is None:
                return
            caminho, _doc, estab = escolhido
        else:
            return
        self._salvar_e_abrir(caminho, atributo, periodo, estab)

    def _salvar_e_abrir(self, caminho, atributo, periodo, estab):
        """Abre `caminho`, depois de respondidas as ofertas de levar e
        resolvidas as alterações pendentes."""
        self._depois_das_respostas("levar:", self.doc, partial(
            self._resolver_e_abrir, caminho, atributo, periodo, estab))

    def _resolver_e_abrir(self, caminho, atributo, periodo, estab):
        # a pergunta vem sem espera entre ela e a abertura: o "Descartar"
        # não pode valer para o que for editado depois dele
        estava_alterado = self.alterado
        nome = os.path.basename(self.caminho or "") or "o arquivo aberto"
        if not self._resolver_alteracoes(
                "Abrir arquivo",
                "As alterações em <b>%s</b> ainda não foram salvas.<br><br>"
                "Deseja salvar antes de abrir outro arquivo?" % nome):
            return
        if estava_alterado and not self.alterado:
            # salvou, e o salvamento pode ter deixado uma oferta de levar:
            # espera por ela e volta a perguntar do que for editado até lá
            self._salvar_e_abrir(caminho, atributo, periodo, estab)
            return
        self._abrir_e_guardar(caminho, atributo, periodo, estab)

    def _abrir_e_guardar(self, caminho, atributo, periodo, estab):
        # ainda alterado aqui é descarte: o `abrir_caminho` não pergunta de
        # novo, e a marca volta se o outro arquivo não abrir
        doc, descartadas = self.doc, self.alterado
        if descartadas:
            self.sessao.alterado = False
        if self.abrir_caminho(caminho):
            self._ferramenta_pendente = (self.doc, atributo, periodo, estab)
            self._mostrar_resumos_levados()
        elif descartadas and self.doc is doc:
            self.sessao.alterado = True

    def _mostrar_resumos_levados(self):
        """A troca de arquivo limpa o resultado, e a ferramenta pedida põe o
        dela por cima: o que foi levado fica numa caixa até o OK."""
        levados, self._resumos_levados = self._resumos_levados, []
        if levados:
            Caixa(Caixa.Icon.Information, levados[-1][0],
                  "\n\n".join(t for _titulo, t in levados),
                  Caixa.StandardButton.Ok, self).mostrar()

    def _perguntar_outro(self, titulo, achado):
        """"abrir", "escolher" ou None (cancelou)."""
        efd = _EFD["CONTRIB" if self.doc.layout == "ICMS" else "ICMS"]
        caixa = Caixa(self)
        caixa.setWindowTitle(titulo)
        caixa.setTextFormat(Qt.TextFormat.RichText)
        caixa.setIcon(Caixa.Icon.Question)
        caixa.setText(
            "Este cálculo fica no <b>%s</b>. O arquivo de %s desta empresa %s"
            % (efd, _mes(self.doc),
               "foi encontrado. Abrir e continuar nele?" if achado
               else "não está no programa."))
        caixa.addButton("Cancelar", Caixa.ButtonRole.RejectRole)
        b_escolher = caixa.addButton(
            "Escolher outro arquivo…" if achado else "Escolher arquivo…",
            Caixa.ButtonRole.ActionRole if achado
            else Caixa.ButtonRole.AcceptRole)
        b_abrir = caixa.addButton(
            "Abrir e continuar",
            Caixa.ButtonRole.AcceptRole) if achado else None
        caixa.setDefaultButton(b_abrir or b_escolher)
        caixa.exec()
        clicado = caixa.clickedButton()
        if clicado is b_escolher:
            return "escolher"
        return "abrir" if achado and clicado is b_abrir else None

    # ------------------------------------------------- depois de abrir
    def _depois_de_carregar(self, resultado):
        """Fim da carga de um arquivo: a oferta de correções do outro
        imposto e, respondida ela, a ferramenta pendente."""
        pendente, self._ferramenta_pendente = self._ferramenta_pendente, None
        self._oferecer_ao_importar(resultado)
        if pendente is not None:
            self._protegido(self._continuar, *pendente)

    def _continuar(self, doc, atributo, periodo, estab):
        if self.doc is not doc:
            return
        acao = acoes.por_atributo(atributo)
        # o ERP pode ter regravado o arquivo de origem com outro mês ou com
        # o SPED do outro imposto
        if acoes.mora_no_outro(acao, doc.layout) \
                or ci.periodo(doc) != periodo \
                or estab not in ci.estabelecimentos(doc):
            informar(self, acoes.nome(acao),
                     "O arquivo aberto não é o de %s/%s desta empresa: a "
                     "ferramenta não foi executada."
                     % (periodo[0][2:4], periodo[0][4:8]))
            return
        self._depois_das_respostas(
            "trazer:", doc, getattr(self, atributo).trigger)

    def _depois_das_respostas(self, prefixo, doc, seguir, falhas=None):
        """Chama `seguir` quando não sobra oferta `prefixo` sem resposta, se
        o arquivo aberto ainda for `doc`. Correção aceita que não entrou
        para tudo: a ferramenta rodaria sobre o dado velho."""
        if falhas is None:
            falhas = self._correcoes_falhas
        if self.doc is not doc or self._correcoes_falhas != falhas:
            return
        ofertas = [d for chave, d in getattr(self, "_janelas", {}).items()
                   if chave.startswith(prefixo)]
        if not ofertas:
            seguir()
            return
        # a de cima é respondida primeiro; a cada resposta, olha de novo
        ofertas[-1].finished.connect(lambda _codigo: QTimer.singleShot(
            0, lambda: self._protegido(
                self._depois_das_respostas, prefixo, doc, seguir, falhas)))
