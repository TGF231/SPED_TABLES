# -*- coding: utf-8 -*-
"""Ações do menu: ferramentas que valem para os dois leiautes"""

import functools
import os
import subprocess
from collections import Counter

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFileDialog, QMessageBox

from sped_tables.dominio import assistente as ass
from sped_tables.dominio import conferencia as cf
from sped_tables.dominio import diagnostico
from sped_tables.dominio import referencias
from sped_tables.dominio import empresas as emp_mod
from sped_tables.dominio import modos
from sped_tables.dominio import regeneracao
from sped_tables.dominio import regras_guia
from sped_tables.dominio import revisao as rev
from sped_tables.dominio import validacao
from sped_tables.dominio import xml_fiscal as xf
from sped_tables.aplicacao import montagem
from sped_tables.aplicacao import organizacao_xml as org_xml
from sped_tables.dominio.empresas import dados_do_arquivo
from sped_tables.infra import (assistente_estado, cadastro, config, dados,
                               falhas)
from sped_tables.infra import versoes
from sped_tables.infra.paralelo import Cancelado
from sped_tables.infra import memoria as memoria_infra
from sped_tables.interface import acoes as acoes_tab
from sped_tables.interface.comum import (abrir_janela, calcular,
                                         em_segundo_plano, informar, proximo,
                                         ler_nfes_da_pasta,
                                         lista_de_mudancas,
                                         ler_pasta_xml)
from sped_tables.interface.dialogos.modo import DialogoModo
from sped_tables.interface.dialogos.organizacao_xml import (
    DialogoOrganizacao)
from sped_tables.interface.dialogos.base_referencia import (
    DialogoBaseReferencia)
from sped_tables.interface.dialogos.cadastro import (
    DialogoCodCta, DialogoItensNaoUsados,
)
from sped_tables.interface.dialogos.conferencia import (
    DialogoConferencia, DialogoCorrelacoesCFOP,
)
from sped_tables.interface.dialogos.correcao import (
    DialogoAlterarDatas, DialogoChavesRepetidas)
from sped_tables.interface.dialogos.regeneracao import (
    DialogoRegenerarEntradas)
from sped_tables.interface.dialogos.geracao import DialogoGerarDeXml
from sped_tables.interface.telas.assistente import PainelAssistente
from sped_tables.interface.dialogos.verificacao import (
    DialogoDiagnostico, DialogoOcorrencias, DialogoRevisao, DialogoValidacao,
)


class ControladorGerais:
    """Ferramentas que valem para os dois leiautes.

    Mixin da `JanelaPrincipal`: usa `self.doc`, `self.statusBar()` e os
    demais membros da janela.
    """

    def gerar_de_xml(self):
        """Gera o SPED de um período só com os XMLs e a memória da empresa
        (`aplicacao/geracao_xml.py`). Gravado o arquivo, a pessoa pode
        abri-lo aqui para conferir e mandar ao PVA."""
        dlg = DialogoGerarDeXml(self, empresas=(
            cadastro.carregar_empresas() if self.modo.tem_cadastro else {}),
                                correlacoes=self.correlacoes_cfop)

        def ao_fechar(_codigo=0):
            if dlg.abrir_depois:
                self.abrir_caminho(dlg.abrir_depois)
        dlg.finished.connect(ao_fechar)
        abrir_janela(self, dlg)

    def regenerar_entradas(self):
        """Refaz as notas de entrada (C100/C170/C190) pelos XMLs, com a
        escrituração de cada produto aprendida do próprio arquivo, depois
        de mostrar a prévia (`dominio/regeneracao.py`)."""
        if not self.doc:
            return
        titulo = "Regenerar entradas pelos XMLs"
        lote = ler_pasta_xml(self, titulo, "Pasta dos XMLs de entrada do "
                                           "período (as subpastas entram)")
        if lote is None:
            return
        doc = self.doc
        memoria = memoria_infra.carregar(dados_do_arquivo(doc)[0])
        try:
            plano = em_segundo_plano(
                self, titulo, "Montando as entradas…",
                lambda _p, _c: regeneracao.planejar(
                    doc, lote, memoria, self.correlacoes_cfop))
        except (ValueError, KeyError) as exc:
            QMessageBox.warning(self, titulo, str(exc))
            return
        if plano.vazio and not plano.bloqueados:
            informar(
                self, titulo, "Nenhuma nota de entrada da pasta é deste "
                "arquivo (CNPJ de destinatário e período).")
            return

        def aplicar():
            if self.doc is not doc:         # o arquivo mudou nesse meio-tempo
                return
            res = regeneracao.aplicar(doc, plano)
            self._marcar_alterado()
            self._montar_abas()
            passo = proximo(self, "act_apuracao_icms"
                            if doc.layout == "ICMS" else "act_recalc_m")
            informar(
                self, titulo,
                "Entradas regeneradas: %d substituída(s), %d incluída(s), %d "
                "cadastro(s) novo(s).\n\nA apuração ainda é a de antes: "
                "recalcule e confira com o Diagnóstico."
                % (res["substituidos"], res["incluidos"], res["cadastro"]),
                proximos=(passo, ("Diagnóstico", self.diagnosticar)))
        abrir_janela(self, DialogoRegenerarEntradas(doc, plano, self),
                     ao_aceitar=aplicar)

    def escolher_xmls(self):
        """Escolhe (ou relê) os XMLs do período. As funções que usam XMLs
        pegam o lote guardado na sessão; esta é a única que pergunta de novo
        — para trocar de pasta ou ler o que chegou depois."""
        if not self.doc:
            return
        ler_pasta_xml(self, "XMLs do período",
                      "Pasta dos XMLs do período (as subpastas entram)",
                      reler=True)

    def conferir_itens_xml(self, tributo=None):
        """Confere os itens dos XMLs contra os C170 — no tributo do leiaute
        aberto (ICMS/IPI ou PIS/COFINS), salvo `tributo` explícito.

        O movimento (entradas/saídas) é escolhido dentro do diálogo, que
        refaz a comparação sem pedir a pasta de novo — reler dezenas de XMLs a
        cada troca seria desperdício. Até a 1.1.0-dev.11 havia também
        *Conferir entradas (NF-e 55)*: a mesma conferência, só de entradas e
        sem o botão de corrigir.
        """
        if not self.doc:
            return
        tributo = tributo or ("ICMS" if self.doc.layout == "ICMS"
                              else "PIS_COFINS")
        lidos = ler_nfes_da_pasta(
            self, "Conferir itens",
            "Selecione a pasta com os XMLs das NF-e (modelo 55)")
        if lidos is None:
            return
        nfes, _erros = lidos
        if not any(xf.norm(n.mod) == "55" for n in nfes):
            QMessageBox.warning(
                self, "Conferir itens",
                "Nenhum XML de NF-e modelo 55 foi encontrado na pasta.")
            return
        self._dlg_conferencia = abrir_janela(self, DialogoConferencia(
            None, self, doc=self.doc, nfes=nfes, tributo=tributo,
            correlacoes=self.correlacoes_cfop))

    def escolher_modo(self):
        """O modo de execução (Quick Support, Companion ou Full System).
        A escolha fica gravada e vale na próxima abertura do programa: a
        janela não é remontada em voo.

        No executável instalado, quem troca é o instalador: ele troca o
        executável e mantém os dados; o programa o abre e se fecha."""
        inst = dados.instalacao()
        if inst is not None:
            instalador = inst.get("instalador") or ""
            if not os.path.isfile(instalador):
                informar(self, "Modo de execução",
                         "Não foi possível abrir o instalador: %s não "
                         "existe." % (instalador or "o caminho"))
                return
            # fecha antes: com alterações, a pessoa pode desistir — e o
            # instalador não pode ficar esperando um programa aberto
            if not self.close():
                return
            try:
                subprocess.Popen([instalador, "--trocar-modo"])
            except OSError as exc:
                falhas.log.warning("instalador: %s", exc)
            return
        dlg = DialogoModo(atual=self.modo.id, parent=self)

        def aplicar():
            novo = dlg.escolhido
            if not novo or novo == self.modo.id and config.modo() == novo:
                return
            try:
                config.definir_modo(novo)
            except (OSError, ValueError) as exc:
                informar(self, "Modo de execução",
                         "Não foi possível gravar o modo: %s" % exc)
                return
            informar(self, "Modo de execução",
                     "O modo %s foi gravado. Feche e abra o programa para "
                     "ele valer." % modos.por_id(novo).rotulo)
        abrir_janela(self, dlg, ao_aceitar=aplicar)

    def _empresa_da_sessao(self):
        """A empresa que as ferramentas usam. Sem cadastro (Quick
        Support), a do arquivo, guardada enquanto ele está aberto — o
        regime ajustado no diálogo vale para as ferramentas seguintes;
        com cadastro, a cadastrada (ou a sugestão do arquivo, ainda não
        gravada)."""
        if self.doc is None:
            return None
        if not self.modo.tem_cadastro:
            guardada = getattr(self, "_empresa_quick", None)
            if guardada is None or guardada[0] is not self.doc:
                self._empresa_quick = (
                    self.doc, emp_mod.empresa_do_arquivo(self.doc))
            return self._empresa_quick[1]
        if self.modo.id == modos.COMPANION:
            unica = cadastro.empresa_unica()
            if unica is not None:
                return unica
        emp, _ja = emp_mod.obter_ou_criar(cadastro.carregar_empresas(),
                                          self.doc)
        return emp

    def configurar_organizacao_xml(self):
        """Pasta de entrada, estratégia e prazo da organização dos XMLs
        (Full System)."""
        dlg = DialogoOrganizacao(config.organizacao_xml(), self)

        def aplicar():
            try:
                config.definir_organizacao_xml(dlg.painel.organizacao())
            except OSError as exc:
                informar(self, "Organização dos XMLs",
                         "Não foi possível gravar: %s" % exc)
                return
            self._recarregar_inicial()
            informar(self, "Organização dos XMLs", "Organização gravada.",
                     proximos=(("Organizar agora", self.organizar_xmls),))
        abrir_janela(self, dlg, ao_aceitar=aplicar)

    def organizar_xmls(self):
        """Organiza a pasta de entrada por CNPJ e mês e, havendo XMLs além
        do prazo de guarda, mostra a lista e pede confirmação para apagar."""
        org = config.organizacao_xml()
        if org is None:
            self.configurar_organizacao_xml()
            return
        cnpjs = set(cadastro.carregar_empresas())
        titulo = "Organizar XMLs"
        try:
            rel = em_segundo_plano(
                self, titulo, "Organizando os XMLs…",
                lambda prog, canc: org_xml.organizar(org, cnpjs, prog, canc))
        except Cancelado:
            self._recarregar_inicial()
            return
        except OSError as exc:
            informar(self, titulo, "Não foi possível organizar: %s" % exc)
            return
        texto = rel.texto()
        vencidos = org_xml.previa_retencao(org)
        if vencidos:
            exemplos = "\n".join("• " + os.path.relpath(c, org.raiz)
                                  for c in vencidos[:10])
            mais = ("\n• … e mais %d" % (len(vencidos) - 10)
                    if len(vencidos) > 10 else "")
            resp = QMessageBox.question(
                self, titulo,
                "%d XML(s) passaram do prazo de guarda (%d meses):\n\n%s%s"
                "\n\nApagar esses arquivos? Não há como desfazer."
                % (len(vencidos), org.retencao_meses, exemplos, mais),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if resp == QMessageBox.StandardButton.Yes:
                texto += "\n\n%d XML(s) fora do prazo apagado(s)." % (
                    org_xml.aplicar_retencao(org, vencidos))
        self._recarregar_inicial()
        informar(self, titulo, texto)

    def _recarregar_inicial(self):
        tela = getattr(self, "tela_inicial", None)
        if tela is not None:
            tela.recarregar()

    def mostrar_base_referencia(self):
        """A base de referência em uso (versão, data, origem, impressão
        digital) e a importação de uma mais nova."""
        self._dlg_base = abrir_janela(self, DialogoBaseReferencia(
            self, ao_importar=montagem.configurar))

    def escolher_pasta_pva(self):
        """Aponta onde os PVAs estão instalados (`config.definir_raiz_pva`).

        A pasta só serve ao *Abrir no PVA* — as tabelas e o leiaute vêm da
        base de referência. A detecção automática cobre a pasta padrão da
        RFB e as de Arquivos de Programas; instalação noutro lugar impedia
        abrir o arquivo no PVA. Pasta vazia volta à detecção.
        """
        atual = config.raiz_pva()
        pasta = QFileDialog.getExistingDirectory(
            self, "Pasta que contém Fiscal e EFD-Contribuicoes", atual)
        if not pasta:
            return
        pasta = os.path.normpath(pasta)
        achados = [nome for nome, cfg in config.PVAS.items()
                   if os.path.isdir(os.path.join(pasta, cfg["pasta"]))]
        if not achados:
            QMessageBox.warning(
                self, "Pasta dos PVAs",
                "Não encontrei nenhum PVA em:\n%s\n\nA pasta certa é a que "
                "contém as pastas \"Fiscal\" e/ou \"EFD-Contribuicoes\"."
                % pasta)
            return
        config.definir_raiz_pva(pasta)
        self._habilitar_acoes()
        self.statusBar().showMessage(
            "PVAs em %s (%s)." % (pasta, ", ".join(sorted(achados))), 10000)

    def editar_correlacoes_cfop(self):
        """Abre o editor da tabela de correlações de CFOP (saída -> entrada)."""
        def aplicar(novo_mapa):
            self.correlacoes_cfop = novo_mapa
            self.statusBar().showMessage(
                "Correlações de CFOP atualizadas (%d CFOP de saída)."
                % len(novo_mapa))
        abrir_janela(self, DialogoCorrelacoesCFOP(
            self.correlacoes_cfop, self._caminho_correl, aplicar, self))

    def datas_pelo_xml(self):
        """Acerta as datas do C100 pelo XML e passa à situação extemporânea
        (01/07) o documento emitido antes do período — o caso da NFC-e em
        contingência autorizada no mês seguinte. No ICMS/IPI a apuração
        acompanha: o ICMS dessas saídas é débito especial (E110)."""
        if not self.doc:
            return
        titulo = "Datas pelo XML"
        lote = ler_pasta_xml(self, titulo,
                             "Pasta dos XMLs do período (as subpastas entram)")
        if lote is None:
            return
        achados = cf.datas_pelo_xml(self.doc, lote.nfes)
        if not achados:
            informar(self, titulo, "As datas de todos os %d documento(s) com "
                     "XML conferem." % len(lote.nfes))
            return
        por_campo = Counter(a["campo"] for a in achados)
        docs = len({id(a["c100"]) for a in achados})
        texto = ("<b>%d</b> documento(s) com data diferente do XML:<br><br>"
                 % docs)
        rotulos = {"DT_DOC": "data de emissão (DT_DOC)",
                   "DT_E_S": "data de saída (DT_E_S)",
                   "COD_SIT": "<b>situação 01/07 — extemporâneo</b> "
                              "(emitido antes do período)"}
        for campo in ("DT_DOC", "DT_E_S", "COD_SIT"):
            if campo in por_campo:
                texto += "• %s: %d<br>" % (rotulos[campo], por_campo[campo])
        if "COD_SIT" in por_campo and self.doc.layout == "ICMS":
            texto += ("<br>O ICMS das saídas extemporâneas passa a ser "
                      "<b>débito especial</b> no E110 (extra-apuração), e a "
                      "apuração é recalculada.")
        caixa = QMessageBox(self)
        caixa.setWindowTitle(titulo)
        caixa.setTextFormat(Qt.TextFormat.RichText)
        caixa.setIcon(QMessageBox.Icon.Question)
        caixa.setText(texto + "<br><br>Aplicar?")
        b_ok = caixa.addButton("Aplicar", QMessageBox.ButtonRole.AcceptRole)
        caixa.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        caixa.setDefaultButton(b_ok)
        caixa.exec()
        if caixa.clickedButton() is not b_ok:
            return
        n, ndocs = cf.corrigir_datas_pelo_xml(self.doc, achados)
        msg = "%d campo(s) alterado(s) em %d documento(s)." % (n, ndocs)
        if self.doc.layout == "ICMS" and "COD_SIT" in por_campo:
            ok, mudou = calcular(self, titulo, self.doc.recalcular_e110)
            if ok and mudou:
                msg += "\n\nApuração (E110):\n" + lista_de_mudancas(mudou)
        self._marcar_alterado()
        self._montar_abas()
        informar(self, titulo, msg)

    def alterar_datas(self):
        """Altera datas de emissão/saída dos C100 conforme filtro de data."""
        if not self.doc:
            return
        doc = self.doc
        dlg = DialogoAlterarDatas(doc, self)

        def aplicar():
            p = dlg.valores()
            if p is None or self.doc is not doc:
                return
            res = doc.alterar_datas_c100(**p)
            self._marcar_alterado()
            self._montar_abas()
            campos = " e ".join(p["campos_alterar"])
            self.statusBar().showMessage(
                "Datas alteradas em %d documento(s) C100 (%s)."
                % (res["c100"], campos))
            informar(
                self, "Alterar datas",
                "%d documento(s) no filtro; %d alterado(s) (%s).%s"
                % (res["no_filtro"], res["c100"], campos,
                   ("\n%d sem data válida no campo de filtro."
                    % res["sem_data"]) if res["sem_data"] else ""))
        abrir_janela(self, dlg, ao_aceitar=aplicar)

    def _acoes_dos_modulos(self):
        """Módulo de correção (o rótulo de `diagnostico.MODULOS` e de
        `Regra.modulo`) → método da janela. O diagnóstico e a revisão montam
        os botões daqui: um mapa por tela deixava módulo sem botão numa
        delas (o das datas pelos XMLs, no diagnóstico)."""
        mapa = {
            "Corrigir campos pelo leiaute": self.validar_campos,
            diagnostico.MODULOS["item_orfao"][0]: self.itens_sem_referencia,
            diagnostico.MODULOS["cod_cta"][0]: self.preencher_cod_cta,
            diagnostico.MODULOS["cod_gen"][0]: self.preencher_cod_gen,
            regras_guia.RECALCULAR_C190[0]: self.recalcular_c190_massa,
            diagnostico.FUNDIR_CHAVES[0]: self.fundir_chaves_repetidas,
            regras_guia.ALTERAR_DATAS[0]: self.alterar_datas,
            diagnostico.MODULOS["data_es"][0]: self.datas_pelo_xml,
            diagnostico.RECALCULAR_M[0]: self.recalcular_bloco_m,
            diagnostico.MODULOS["nat_rec"][0]: self.configurar_empresa,
            regras_guia.RECALCULAR_E110[0]: self.recalcular_apuracao_icms,
        }
        # pelo módulo, como pela ação: o nome dele (o da ferramenta) vira o
        # título da janela e o rótulo da próxima versão — o botão do
        # Diagnóstico e da revisão abria com o título fixo do diálogo
        return {mod: self._pelo_modulo(mod, fn) for mod, fn in mapa.items()}

    def _pelo_modulo(self, modulo, metodo):
        @functools.wraps(metodo)
        def acionar(*args):
            return self._acionar(modulo, metodo, *args)
        return acionar

    def revisar_erros(self):
        """As verificações uma a uma, com a lista de ocorrências de cada —
        para a correção manual. Abre pelo botão *Revisar ocorrências* do
        Diagnóstico, que já mostra todas estas verificações agrupadas pelo
        módulo que corrige (até a 1.1.0-dev.11 era um item de menu à parte,
        ao lado do Diagnóstico)."""
        if not self.doc:
            return
        por_regra = rev.revisar_por_regra(self.doc)
        # cada verificação aponta para a função que a corrige; sem isso o
        # painel vira uma lista de reclamações sem saída
        acoes = {
            "C190 CST x20/x70 com VL_RED_BC zerado":
                (acoes_tab.por_atributo("act_recalc_c190_massa").rotulo,
                 self._corrigir_c190_da_revisao),
            "Chave duplicada no mesmo registro-pai":
                proximo(self, "act_fundir_chaves"),
            "Data de saída fora do período":
                proximo(self, "act_alterar_datas"),
            "COD_GEN incoerente com o NCM (0200)":
                proximo(self, "act_cod_gen"),
            "0200 não utilizados / duplicados":
                proximo(self, "act_itens_sem_ref"),
            "TIPO_ITEM fora da tabela (0200)":
                ("Corrigir campos…", self.validar_campos),
            "M210/M610 com receita bruta divergente":
                proximo(self, "act_recalc_m"),
            "M210/M610 com base de cálculo divergente":
                proximo(self, "act_recalc_m"),
            "M105/M505 fora da base de crédito dos documentos":
                proximo(self, "act_recalc_m"),
            "E110 com débitos diferentes dos analíticos":
                proximo(self, "act_apuracao_icms"),
            "CST 02 (monofásico) sem alíquota (C170)":
                proximo(self, "act_empresa"),
            "Natureza da receita fora da tabela do CST (M410/M810)":
                proximo(self, "act_empresa"),
            "Crédito em NCM monofásico ou de alíquota zero":
                proximo(self, "act_empresa"),
            "Data de entrada/saída antes da emissão (C100)":
                proximo(self, "act_datas_xml"),
        }
        # as regras do guia: o botão sai do módulo da regra, pelo mesmo mapa
        # do diagnóstico (o C190 daqui reabre a revisão depois de corrigir)
        modulos = self._acoes_dos_modulos()
        modulos[regras_guia.RECALCULAR_C190[0]] = \
            self._corrigir_c190_da_revisao
        for regra in regras_guia.REGRAS:
            fn = modulos.get(regra.modulo)
            if fn is not None:
                acoes.setdefault(regra.rotulo, (regra.modulo + "…", fn))
        self._dlg_revisao = abrir_janela(self, DialogoRevisao(
            por_regra, self.ir_para_registro, self, acoes=acoes,
            doc=self.doc, ao_alterar=self._marcar_alterado))
        total = sum(len(ps) for _r, ps in por_regra)
        self.statusBar().showMessage("Revisão: %d ocorrência(s)." % total)

    def itens_sem_referencia(self):
        """Itens do 0200 que nenhum outro registro cita. O Guia Prático manda
        não informar item sem referência; a remoção fica com o usuário, depois
        de ver a lista e de onde vieram as referências."""
        if not self.doc:
            return
        refs = self.doc.referencias_de_itens()
        nao_usados = self.doc.itens_0200_nao_utilizados(refs)
        if not nao_usados:
            informar(self, "Produtos cadastrados que nenhuma nota usa",
                     "Todos os %d item(ns) do cadastro são referenciados em "
                     "algum registro do arquivo." % len(refs["codigos"]))
            return
        self._dlg_itens = abrir_janela(self, DialogoItensNaoUsados(
            self.doc, refs, nao_usados, self.ir_para_registro, self))
        self.statusBar().showMessage(
            "%d de %d item(ns) do 0200 sem referência no arquivo."
            % (len(nao_usados), len(refs["codigos"])), 8000)

    def fundir_chaves_repetidas(self):
        """Registros com a mesma chave no mesmo documento: mostra cada grupo
        e o que acontece com ele, e funde os de totais (C175, C181, C190,
        D190…). O que não é registro de totais fica para a grade, com o
        motivo na prévia."""
        if not self.doc:
            return
        titulo = "Juntar resumos repetidos na mesma nota"
        grupos = self.doc.chaves_repetidas()
        if not grupos:
            estrutura, _i = referencias.atual().estrutura(
                self.doc.layout, referencias.versao_do_leiaute(self.doc))
            informar(self, titulo,
                     "Nenhum registro com a chave repetida no mesmo "
                     "documento." if estrutura else
                     "Sem o leiaute de referência a chave de cada registro "
                     "não é conhecida: nada foi verificado.")
            return
        doc = self.doc

        def aplicar():
            # a janela é solta: o arquivo pode ter mudado no meio-tempo, e
            # a fusão refaz os grupos na hora
            if self.doc is not doc:
                return
            ok, n = calcular(self, titulo, doc.fundir_chaves_repetidas)
            if not ok:
                return
            if n:
                self._marcar_alterado()
                self._montar_abas()
            restam = sum(len(g.registros) - 1 for g in doc.chaves_repetidas())
            texto = "%d registro(s) somado(s) ao primeiro da mesma chave." % n
            if restam:
                texto += ("\n\n%d continuam repetidos: precisam de correção "
                          "manual na grade." % restam)
            informar(self, titulo, texto)

        self._dlg_chaves = abrir_janela(self, DialogoChavesRepetidas(
            doc, grupos, self.ir_para_registro, self), ao_aceitar=aplicar)

    def preencher_cod_cta(self):
        """Conta contábil dos registros que estão sem ela. Obrigatória nos
        perfis A e B — é o erro clássico do H010, cujo item não tem conta de
        estoque vinculada no ERP."""
        if not self.doc:
            return
        faltantes = self.doc.registros_sem_cod_cta()
        if not faltantes:
            informar(self, "Conta contábil",
                     "Todos os registros que têm o campo COD_CTA já estão "
                     "preenchidos.")
            return
        self._dlg_cod_cta = abrir_janela(self, DialogoCodCta(self.doc, self))
        resumo = ", ".join("%s (%d)" % (t, len(v))
                           for t, v in sorted(faltantes.items(),
                                              key=lambda x: -len(x[1])))
        self.statusBar().showMessage("Sem conta contábil: %s." % resumo, 8000)

    def diagnosticar(self, automatico=False):
        """Passa o arquivo pelas camadas de verificação do PVA e mostra, por
        grupo, qual módulo corrige. Roda sozinho ao abrir — daí o
        `automatico`, que evita interromper quem abriu um arquivo limpo."""
        if not self.doc:
            return
        try:
            achados, info = diagnostico.verificar(self.doc)
        except Exception as exc:                            # noqa: BLE001
            if not automatico:
                QMessageBox.critical(self, "Diagnóstico",
                                     "Falha ao diagnosticar:\n%s" % exc)
            return
        total = sum(a.quantidade for a in achados)
        if automatico and not total:
            self.statusBar().showMessage(
                "Diagnóstico: " + self._texto_sem_achados(info), 8000)
            return
        self._dlg_diag = abrir_janela(self, DialogoDiagnostico(
            achados, info, self._acoes_dos_modulos(), self.ir_para_registro,
            self, ao_revisar=self.revisar_erros))
        self.statusBar().showMessage(
            "Diagnóstico: %d problema(s) em %d verificação(ões)."
            % (total, len(achados)), 10000)

    # ------------------------------------------------------- assistente
    def assistente(self, automatico=False):
        """Confere o arquivo e mostra o painel do assistente — a primeira
        aba do arquivo: as seis etapas do trabalho, cada tarefa com o botão
        que a resolve, ou o caminho quando não há correção automática. Roda
        sozinho ao abrir o arquivo; pela ação, traz a aba para a frente."""
        if not self.doc:
            return
        painel = self._painel_assistente()
        if painel is None:
            return
        if not automatico:
            self.tabs_bloco.setCurrentWidget(painel)
        painel.atualizar(rediagnosticar=True)
        est = self._estado_do_assistente()
        if automatico and est["achados"] is not None:
            total = sum(a.quantidade for a in est["achados"])
            self.statusBar().showMessage(
                "Diagnóstico: %d problema(s) em %d verificação(ões)."
                % (total, len(est["achados"])) if total else
                "Diagnóstico: " + self._texto_sem_achados(est["info"]),
                10000 if total else 8000)

    def _novo_painel_assistente(self):
        """O painel da primeira aba; a janela o cria ao montar as abas."""
        painel = PainelAssistente(self._etapas_do_assistente,
                                  self._acionar_do_assistente,
                                  self._pular_no_assistente)
        est = getattr(self, "_assist", None)
        if est is not None and est["doc"] is self.doc \
                and est["achados"] is not None:
            painel.atualizar()        # abas remontadas (troca de tema)
        return painel

    def _painel_assistente(self):
        abas = getattr(self, "tabs_bloco", None)
        if abas is None:
            return None
        for i in range(abas.count()):
            if isinstance(abas.widget(i), PainelAssistente):
                return abas.widget(i)
        return None

    def _estado_do_assistente(self):
        """O que o assistente lembra do arquivo aberto (só na sessão): o
        último diagnóstico, os módulos já acusados e se houve correção
        depois do último recálculo. Outro arquivo começa do zero. As etapas
        puladas ficam em disco, por empresa, leiaute e período."""
        est = getattr(self, "_assist", None)
        if est is None or est["doc"] is not self.doc:
            est = self._assist = {
                "doc": self.doc, "achados": None, "info": {}, "vistos": [],
                "corrigido": False, "recalculados": set(), "ultima": None,
                "pulados": {}}
        return est

    def _etapas_do_assistente(self, rediagnosticar=False):
        """`(etapas, resumo)` para o painel; None enquanto o arquivo não foi
        conferido (ou não há arquivo)."""
        if not self.doc:
            return None
        est = self._estado_do_assistente()
        if rediagnosticar:
            est["achados"], est["info"] = diagnostico.verificar(self.doc)
            for mod in ass.modulos_de_correcao(est["achados"]):
                if mod not in est["vistos"]:
                    est["vistos"].append(mod)
        if est["achados"] is None:
            return None
        lote = self.sessao.xmls
        chave = self.sessao.chave()
        lista = self.sessao.versoes()
        validada = (not self.alterado) and any(
            v["numero"] == self.sessao.versao and v.get("validada_em")
            for v in lista)
        ctx = {
            "empresa": dados_do_arquivo(self.doc)[0]
            in cadastro.carregar_empresas(),
            "xmls": None if lote is None else len(getattr(lote, "nfes", ())),
            "origem_xmls": self.sessao.origem_xmls,
            "alterado": self.alterado,
            "corrigido": est["corrigido"],
            "recalculados": est["recalculados"],
            "validada": validada,
            "vistos": est["vistos"],
            "com_acao": set(self._acoes_dos_modulos()),
            # sem CNPJ no arquivo não há chave: o pulo vale só na sessão
            "pulados": assistente_estado.pulados(*chave) if chave
            else est["pulados"],
        }
        etapas = ass.montar(self.doc.layout, est["achados"], est["info"], ctx)
        ident = self.sessao.identificacao()
        resumo = {
            "nome": ident.get("nome", ""), "periodo": ident.get("periodo", ""),
            "leiaute": ident.get("leiaute", ""),
            "problemas": sum(a.quantidade for a in est["achados"]),
            "versao": self.sessao.versao, "validada": validada,
            "alterado": self.alterado,
        }
        return etapas, resumo

    def _pular_no_assistente(self, etapa, motivo):
        """Guarda o pulo da etapa com o motivo (vazio desfaz)."""
        if not self.doc:
            return
        chave = self.sessao.chave()
        if chave:
            assistente_estado.pular(*chave, etapa, motivo)
        elif motivo:
            self._estado_do_assistente()["pulados"][etapa] = motivo
        else:
            self._estado_do_assistente()["pulados"].pop(etapa, None)

    def _metodos_do_assistente(self):
        """Ação da tarefa → método da janela: os módulos de correção do
        diagnóstico mais o que é só do assistente."""
        metodos = dict(self._acoes_dos_modulos())
        metodos.update({
            ass.EMPRESA: self.configurar_empresa,
            ass.XMLS: self.escolher_xmls,
            ass.SALVAR: self.salvar,
            ass.VERSOES: self.versoes_do_arquivo,
            ass.PVA: self.abrir_no_pva,
            ass.VALIDADA: self._validada_pelo_assistente,
        })
        # *Ver ocorrências…* de cada módulo que o diagnóstico conhece
        for mod in {m for m, _o in diagnostico.MODULOS.values()} | {
                diagnostico.MODULO_MANUAL}:
            metodos[ass.revisar(mod)] = \
                lambda m=mod: self.ocorrencias_do_modulo(m)
        return metodos

    def _acionar_do_assistente(self, acao):
        if not self.doc:
            return
        est = self._estado_do_assistente()
        est["ultima"] = acao
        if acao in ass.TODOS_RECALCULOS:
            est["recalculados"].add(acao)
        metodo = self._metodos_do_assistente().get(acao)
        if metodo is None:
            return
        if acao.startswith("assistente:"):
            metodo()
        else:
            # o rótulo do módulo entra no registro da próxima versão
            self._acionar(acao, metodo)

    def guia_das_ferramentas(self):
        """O catálogo das ferramentas por grupo, com o que cada uma faz."""
        from sped_tables.interface.dialogos.guia_ferramentas import (
            DialogoGuiaFerramentas)
        abrir_janela(self, DialogoGuiaFerramentas(self.modo.id, self))

    def ocorrencias_do_modulo(self, modulo):
        """*Ver ocorrências…* do assistente: a lista das ocorrências que o
        módulo acusou, uma a uma, com o registro para corrigir ali mesmo —
        sem passar pelo resumo da revisão, que mostrava outras
        verificações e não as do cartão."""
        est = self._estado_do_assistente()
        if not self.doc or est["achados"] is None:
            return
        problemas = [rev.Problema(uid, reg, reg[:1], verificacao, desc,
                                  grav)
                     for uid, reg, verificacao, desc, grav in
                     diagnostico.ocorrencias_do_modulo(est["achados"],
                                                       modulo)]
        abrir_janela(self, DialogoOcorrencias(
            modulo, problemas, self.ir_para_registro, self, doc=self.doc,
            ao_alterar=self._marcar_alterado), chave="ocorrencias_modulo")

    def _validada_pelo_assistente(self):
        chave = self.sessao.chave()
        if self.alterado or not chave or not self.sessao.versao:
            informar(self, "Assistente de correção",
                     "Salve o arquivo antes: a marca de validada vale para "
                     "a versão salva.")
            return
        versoes.marcar_validada(*chave, self.sessao.versao, validada=True)

    def _assistente_alterou(self):
        """O arquivo mudou: correção pede recálculo, e o painel confere de
        novo."""
        est = getattr(self, "_assist", None)
        if est is None or est["doc"] is not self.doc:
            return
        if est["ultima"] not in ass.TODOS_RECALCULOS:
            est["corrigido"] = True
            est["recalculados"].clear()
        painel = self._painel_assistente()
        if painel is not None:
            painel.agendar(rediagnosticar=True)

    @staticmethod
    def _texto_sem_achados(info):
        """O que dizer quando nada foi acusado. Sem a base (ou com a versão
        do arquivo fora dela) só as regras embutidas rodaram: "nenhum
        problema nas verificações automáticas" aprovaria o que não foi
        conferido."""
        if info.get("fora_da_base") and info.get("mais_nova_que_a_base"):
            return ("nenhum problema nas regras embutidas; a versão %s "
                    "do leiaute é mais nova que a base de referência%s "
                    "— importe uma base mais nova em Configurações → "
                    "Base de referência…."
                    % (info["fora_da_base"],
                       " %s" % info["base"] if info.get("base") else ""))
        if info.get("fora_da_base"):
            return ("nenhum problema nas regras embutidas; a versão %s "
                    "do leiaute não está na base de referência."
                    % info["fora_da_base"])
        if info.get("sem_base"):
            return ("nenhum problema nas regras embutidas; base de "
                    "referência indisponível.")
        return "nenhum problema nas verificações automáticas."

    def validar_campos(self):
        """Confere todo o arquivo contra o domínio de cada campo do leiaute.
        Não altera nada: quem grava é o botão de normalizar, dentro do
        diálogo, e só sobre o que tem conserto mecânico."""
        if not self.doc:
            return
        # as tabelas da base de referência mandam: a lista de códigos válidos
        # acompanha a atualização do validador oficial sem mexer no código
        # daqui
        dominios, info = validacao.dominios_do_documento(self.doc)
        achados = validacao.validar(self.doc, dominios_pva=dominios)
        if not achados:
            informar(self, "Validar campos pelo leiaute",
                     "Nenhum campo preenchido está fora do domínio do "
                     "leiaute.\n\n%s" % self._resumo_tabelas(dominios, info))
            return
        self._dlg_validacao = abrir_janela(self, DialogoValidacao(
            self.doc, achados, self.ir_para_registro, self,
            info_tabelas=self._resumo_tabelas(dominios, info)))
        auto = sum(1 for o in achados if o.sugestao is not None)
        self.statusBar().showMessage(
            "Validação: %d campo(s) fora do domínio, %d com conserto "
            "automático." % (len(achados), auto), 8000)

    @staticmethod
    def _resumo_tabelas(dominios, info):
        """Diz de onde veio a validação. Sem isso o usuário não sabe se o
        resultado saiu das tabelas oficiais ou das regras embutidas.

        A chave de `dominios` é **(registro, campo)** desde que a validação
        passou a ter a granularidade do descritor do PVA. Tratá-la como nome
        de campo fazia `", ".join` estourar com `TypeError` — e exceção dentro
        de um slot do Qt derruba o processo, então a ação inteira ficou
        inutilizável. Aqui as duas formas são aceitas.
        """
        if not dominios:
            return ("Base de referência sem o leiaute deste arquivo — a "
                    "verificação usou apenas as regras embutidas, que "
                    "cobrem menos que o validador oficial.")
        # a lista dos nomes não informa nada (são 724 num arquivo real, em
        # ordem alfabética); o que responde "de onde veio isto" é a origem
        nomes = {k[1] if isinstance(k, tuple) else k for k in dominios}
        txt = ("Validação feita pelo leiaute da versão %s (%s): %d par(es) "
               "registro/campo, em %d campo(s) distintos."
               % (info.get("versao") or "?",
                  referencias.atual().descricao(),
                  len(dominios), len(nomes)))
        fontes = [(info.get("por_enum"), "enumeração do descritor"),
                  (info.get("por_tabela"), "tabela externa"),
                  (info.get("por_formato"), "tipo/tamanho do descritor")]
        detalhe = ", ".join("%d por %s" % (n, rot)
                            for n, rot in fontes if n)
        if detalhe:
            txt += "\nOrigem: %s." % detalhe
        if info.get("faltando"):
            txt += ("\nTabelas não encontradas: %s."
                    % ", ".join(info["faltando"]))
        return txt
