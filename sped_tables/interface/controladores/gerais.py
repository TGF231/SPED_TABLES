# -*- coding: utf-8 -*-
"""Ações do menu: ferramentas que valem para os dois leiautes"""

import functools
import os
import subprocess

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QFileDialog

from sped_tables.dominio import assistente as ass
from sped_tables.dominio import diagnostico
from sped_tables.dominio import referencias
from sped_tables.dominio import empresas as emp_mod
from sped_tables.dominio import modos
from sped_tables.dominio import regeneracao
from sped_tables.dominio import regras_guia
from sped_tables.dominio import revisao as rev
from sped_tables.dominio import validacao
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
    DialogoCorrelacoesCFOP)
from sped_tables.interface.dialogos.correcao import (
    DialogoAlterarDatas, DialogoChavesRepetidas)
from sped_tables.interface.dialogos.regeneracao import (
    DialogoRegenerarEntradas)
from sped_tables.interface.dialogos.geracao import DialogoGerarDeXml
from sped_tables.interface.telas.assistente import PainelAssistente
from sped_tables.interface.dialogos.verificacao import (
    DialogoDiagnostico, DialogoOcorrencias, DialogoRevisao, DialogoValidacao,
)
from sped_tables.interface import aviso_embutido
from sped_tables.interface.aviso_embutido import Caixa

# a mesma espera do painel do assistente
ESPERA_CONFERENCIA_MS = 300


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

    def comparar_com_xmls(self):
        """Compara o arquivo aberto com os XMLs do período: notas, itens,
        resumo de ICMS, datas, redução de base e regime, numa lista só
        (`dominio/comparacao_xml.py`). Até a 1.1.0-dev.48 eram seis
        ferramentas, cada uma com a sua tela."""
        if not self.doc:
            return
        from sped_tables.interface.dialogos import comparacao_xml as tela
        lote = ler_pasta_xml(self, tela.TITULO, "Pasta dos XMLs do período "
                                                "(as subpastas entram)")
        if lote is None:
            return
        comparacao = em_segundo_plano(
            self, tela.TITULO, "Comparando com os XMLs…",
            lambda _p, _c: tela.comparar(self))
        if not comparacao.xmls:
            informar(self, tela.TITULO,
                     "Nenhum XML deste arquivo foi lido (CNPJ e período). "
                     "Use outra pasta: nada foi comparado.")
            return
        abrir_janela(self, tela.DialogoComparacaoXml(self, comparacao))

    def refazer_compras_pelo_xml(self, chaves, depois=None):
        """Refaz pelos XMLs as notas de entrada de `chaves`, com a
        escrituração de cada produto aprendida do próprio arquivo, depois da
        prévia (`dominio/regeneracao.py`). `depois()` roda ao aplicar."""
        if not self.doc or self.sessao.xmls is None:
            return
        titulo = "Refazer as notas de compra pelos XMLs"
        doc, lote = self.doc, self.sessao.xmls
        memoria = memoria_infra.carregar(dados_do_arquivo(doc)[0])
        try:
            plano = em_segundo_plano(
                self, titulo, "Montando as entradas…",
                lambda _p, _c: regeneracao.planejar(
                    doc, lote, memoria, self.correlacoes_cfop))
        except (ValueError, KeyError) as exc:
            Caixa.warning(self, titulo, str(exc))
            return
        plano = regeneracao.so_das_chaves(plano, set(chaves))
        if plano.vazio:
            informar(self, titulo, "Nenhuma das notas escolhidas é uma "
                     "compra deste arquivo com XML no lote.")
            return

        def aplicar():
            if self.doc is not doc:         # o arquivo mudou nesse meio-tempo
                return
            ok, res = calcular(self, titulo, regeneracao.aplicar, doc, plano)
            if not ok:
                return
            self._marcar_alterado()
            self._montar_abas()
            if depois is not None:
                depois()
            passo = proximo(self, "act_apuracao_icms"
                            if doc.layout == "ICMS" else "act_recalc_m")
            informar(
                self, titulo,
                "Notas refeitas: %d substituída(s), %d incluída(s), %d "
                "cadastro(s) novo(s).\n\nA apuração ainda é a de antes: "
                "recalcule e confira com o Diagnóstico."
                % (res["substituidos"], res["incluidos"], res["cadastro"]),
                proximos=(passo, ("Diagnóstico", self.diagnosticar)))
        abrir_janela(self, DialogoRegenerarEntradas(doc, plano, self),
                     ao_aceitar=aplicar)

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
        gravada, com o que já se marcou como certo neste arquivo)."""
        if self.doc is None:
            return None
        if not self.modo.tem_cadastro:
            guardada = getattr(self, "_empresa_quick", None)
            if guardada is None or guardada[0] is not self.doc:
                self._empresa_quick = (
                    self.doc, emp_mod.empresa_do_arquivo(self.doc))
            return self._empresa_quick[1]
        emp = cadastro.empresa_unica() \
            if self.modo.id == modos.COMPANION else None
        if emp is None:
            emp, _ja = emp_mod.obter_ou_criar(cadastro.carregar_empresas(),
                                              self.doc)
        if emp is not None:
            self.juntar_respostas_da_sessao({emp.cnpj: emp})
        return emp

    def juntar_respostas_da_sessao(self, mapa):
        """Soma à empresa do arquivo aberto, se ela está em `mapa`, o que se
        marcou como certo enquanto ela não estava no cadastro."""
        doc, cnpj, aceitos = getattr(self, "_aceitos_sem_cadastro",
                                     (None, "", ()))
        emp = mapa.get(cnpj) if doc is self.doc else None
        if emp is not None:
            emp.aceitos = list(dict.fromkeys([*emp.aceitos, *aceitos]))

    def aceitar_ocorrencias(self, chaves):
        """*Está certo*: guarda na empresa da sessão as chaves dos casos de
        *Conferir* (`Achado.chaves`) e refaz o Diagnóstico sem eles. Devolve
        se guardou."""
        empresa = self._empresa_da_sessao()
        if empresa is None:
            informar(self, "Está certo", "O arquivo não traz CNPJ no "
                     "registro 0000: não há empresa em que guardar a "
                     "resposta.")
            return False
        return self._guardar_aceitos(empresa, dict.fromkeys(
            [*empresa.aceitos, *(c for c in chaves if c)]))

    def mostrar_aceitos(self):
        """Desfaz os *Está certo* da empresa, depois de confirmar."""
        empresa = self._empresa_da_sessao()
        if empresa is None or not empresa.aceitos:
            return
        if Caixa.question(
                self, "Mostrar de novo",
                "Os casos marcados como certos voltam à lista, em todos os "
                "arquivos desta empresa (%d resposta(s) guardada(s)).\n\n"
                "Continuar?" % len(empresa.aceitos),
                Caixa.StandardButton.Yes | Caixa.StandardButton.No,
                Caixa.StandardButton.No) == Caixa.StandardButton.Yes:
            self._guardar_aceitos(empresa, ())

    def _guardar_aceitos(self, empresa, aceitos):
        """Troca as respostas da empresa: na sessão (Quick Support, ou
        empresa fora do cadastro) ou no cadastro."""
        aceitos = list(aceitos)
        na_sessao = not self.modo.tem_cadastro
        if na_sessao:
            empresa.aceitos = aceitos
        else:
            mapa = cadastro.carregar_empresas()
            cadastrada = mapa.get(empresa.cnpj)
            # cadastrar aqui gravaria um regime que a pessoa não conferiu
            na_sessao = cadastrada is None
            if not na_sessao:
                cadastrada.aceitos = aceitos
                try:
                    cadastro.salvar_empresas(mapa)
                except Exception as exc:                    # noqa: BLE001
                    Caixa.critical(self, "Cadastro", str(exc))
                    return False
            self._aceitos_sem_cadastro = (
                (self.doc, empresa.cnpj, aceitos) if na_sessao
                else (None, "", ()))
        # módulo que some por ter sido aceito não foi "corrigido"
        est = self._estado_do_assistente()
        so_conferir = {g[0] for g in
                       diagnostico.por_nivel(est["achados"] or ())[1]}
        est["vistos"] = [m for m in est["vistos"] if m not in so_conferir]
        self._reconferir()
        if aceitos and na_sessao and self.modo.tem_cadastro:
            informar(self, "Está certo", "A empresa deste arquivo não está "
                     "no cadastro: a resposta vale enquanto ele estiver "
                     "aberto. Ao cadastrar a empresa, ela fica guardada.",
                     proximos=(proximo(self, "act_empresa"),))
        return True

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
            resp = Caixa.question(
                self, titulo,
                "%d XML(s) passaram do prazo de guarda (%d meses):\n\n%s%s"
                "\n\nApagar esses arquivos? Não há como desfazer."
                % (len(vencidos), org.retencao_meses, exemplos, mais),
                Caixa.StandardButton.Yes | Caixa.StandardButton.No,
                Caixa.StandardButton.No)
            if resp == Caixa.StandardButton.Yes:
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
            Caixa.warning(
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
            diagnostico.MODULOS["data_es"][0]: self.comparar_com_xmls,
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
        if not self.doc or self._avisar_sobra("Revisar ocorrências"):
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
            "E110 com débitos ou créditos diferentes dos analíticos":
                proximo(self, "act_apuracao_icms"),
            "CST 02 (monofásico) sem alíquota (C170)":
                proximo(self, "act_empresa"),
            "Natureza da receita fora da tabela do CST (M410/M810)":
                proximo(self, "act_empresa"),
            "Crédito em NCM monofásico ou de alíquota zero":
                proximo(self, "act_empresa"),
            "Data de entrada/saída antes da emissão (C100)":
                proximo(self, "act_comparar_xmls"),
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

    def _avisar_sobra(self, titulo):
        """Com registros depois do 9999, diz o que fazer e devolve True: as
        ferramentas que olham nota a nota diriam "nada a corrigir" ou
        listariam milhares de casos que não existem."""
        orientacao = self.doc.orientacao_da_sobra()
        if orientacao:
            informar(self, titulo, orientacao + ".")
        return bool(orientacao)

    def itens_sem_referencia(self):
        """Itens do 0200 que nenhum outro registro cita. O Guia Prático manda
        não informar item sem referência; a remoção fica com o usuário, depois
        de ver a lista e de onde vieram as referências."""
        if not self.doc:
            return
        refs = self.doc.referencias_de_itens()
        nao_usados = self.doc.itens_0200_nao_utilizados(refs)
        if not nao_usados:
            informar(self, "Remover produtos não vinculados (0200)",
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
        if self._avisar_sobra(titulo):
            return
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
            achados, info = diagnostico.verificar(self.doc,
                                                  self._empresa_da_sessao())
        except Exception as exc:                            # noqa: BLE001
            if automatico:
                self._dizer_que_nao_rodou(exc)
            else:
                Caixa.critical(self, "Diagnóstico",
                                     "Falha ao diagnosticar:\n%s" % exc)
            return
        total = sum(a.quantidade for a in achados)
        if automatico and not total:
            self.statusBar().showMessage(
                "Diagnóstico: " + self._texto_sem_achados(info), 8000)
            return
        self._dlg_diag = abrir_janela(self, DialogoDiagnostico(
            achados, info, self._acoes_dos_modulos(), self.ir_para_registro,
            self, ao_revisar=self.revisar_erros,
            ao_ver=self.ocorrencias_do_achado,
            ao_mostrar_aceitos=self.mostrar_aceitos))
        self.statusBar().showMessage(
            "Diagnóstico: %s." % diagnostico.texto_dos_niveis(achados)
            if total else
            "Diagnóstico: " + self._texto_sem_achados(info), 10000)

    def _dizer_que_nao_rodou(self, exc):
        self.statusBar().showMessage(
            "O diagnóstico não rodou: %s" % (str(exc) or type(exc).__name__))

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
            # o painel mora na planilha: sem trocar para ela, o botão
            # não mostrava nada (Companion, imagem 2 do retorno)
            self.ver_registros()
            self.tabs_bloco.setCurrentWidget(painel)
        painel.atualizar(rediagnosticar=True)
        est = self._estado_do_assistente()
        if automatico and est["achados"] is not None:
            total = ass.contar(est["achados"])[0]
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
        tela = getattr(self, "tela_ferramentas", None)
        if tela is not None:
            painel.ao_atualizar = tela.mostrar_estado_assistente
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
                "pulados": {}, "falha": False}
        return est

    def _conferir_achados(self):
        """Roda o diagnóstico do arquivo aberto, guarda o resultado (ou a
        falha, dita também na barra de status) e atualiza a faixa da
        validação. A exceção segue: quem chama a trata."""
        est = self._estado_do_assistente()
        try:
            est["achados"], est["info"] = diagnostico.verificar(
                self.doc, self._empresa_da_sessao())
        except Exception as exc:
            est["achados"], est["falha"] = None, True
            self._atualizar_faixa()
            self._dizer_que_nao_rodou(exc)
            raise
        est["falha"] = False
        for mod in ass.modulos_de_correcao(est["achados"]):
            if mod not in est["vistos"]:
                est["vistos"].append(mod)
        self._atualizar_faixa()
        self._atualizar_verificacoes()

    def _atualizar_verificacoes(self):
        """O Diagnóstico e a Revisão abertos passam a mostrar o arquivo de
        agora. Com pergunta ou andamento na tela, espera: a correção que os
        abriu pode ter partido de um botão deles, que seria refeito."""
        abertas = getattr(self, "_janelas", {})
        diag = abertas.get("DialogoDiagnostico")
        revisao = abertas.get("DialogoRevisao")
        est = self._estado_do_assistente()
        if not self.doc or est["achados"] is None \
                or (diag is None and revisao is None):
            return
        if aviso_embutido.esperando():
            relogio = getattr(self, "_relogio_verificacoes", None)
            if relogio is None:
                relogio = self._relogio_verificacoes = QTimer(self)
                relogio.setSingleShot(True)
                relogio.setInterval(ESPERA_CONFERENCIA_MS)
                relogio.timeout.connect(self._atualizar_verificacoes)
            relogio.start()
            return
        try:
            if diag is not None:
                diag.atualizar(est["achados"], est["info"])
            if revisao is not None:
                revisao.atualizar(rev.revisar_por_regra(self.doc))
        except Exception:                                   # noqa: BLE001
            # dentro de um slot do Qt a exceção derrubaria o processo
            falhas.log.exception("atualização do diagnóstico aberto")

    def _atualizar_faixa(self):
        tela = getattr(self, "tela_ferramentas", None)
        if tela is not None:
            tela.atualizar_faixa()

    def _agendar_conferencia(self):
        """Sem assistente não há painel que confira: a faixa confere daqui a
        pouco, uma vez só para várias alterações seguidas."""
        relogio = getattr(self, "_relogio_conferencia", None)
        if relogio is None:
            relogio = self._relogio_conferencia = QTimer(self)
            relogio.setSingleShot(True)
            relogio.setInterval(ESPERA_CONFERENCIA_MS)
            relogio.timeout.connect(self._conferencia_agendada)
        self._doc_a_conferir = self.doc
        relogio.start()

    def _conferencia_agendada(self):
        doc, self._doc_a_conferir = self._doc_a_conferir, None
        if doc is self.doc:         # fechado ou trocado no meio-tempo
            self._reconferir()

    def _reconferir(self):
        """Confere de novo: pelo painel do assistente, quando há, para os
        dois ficarem iguais."""
        if not self.doc:
            return
        painel = self._painel_assistente()
        if painel is not None:
            painel.atualizar(rediagnosticar=True)
            return
        try:
            self._conferir_achados()
        except Exception:                                   # noqa: BLE001
            # dentro de um slot do Qt a exceção derrubaria o processo
            falhas.log.exception("conferência do arquivo")

    def _etapas_do_assistente(self, rediagnosticar=False):
        """`(etapas, resumo)` para o painel; None enquanto o arquivo não foi
        conferido (ou não há arquivo)."""
        if not self.doc:
            return None
        est = self._estado_do_assistente()
        if rediagnosticar:
            self._conferir_achados()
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
            "problemas": ass.contar(est["achados"])[0],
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
            ass.XMLS: self.comparar_com_xmls,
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
        self._listar_ocorrencias(modulo, diagnostico.ocorrencias_do_modulo(
            est["achados"], modulo), "ocorrencias_modulo")

    def ocorrencias_do_achado(self, achado):
        """Os casos de uma linha do detalhe do Diagnóstico, um a um."""
        self._listar_ocorrencias(
            achado.detalhe, diagnostico.ocorrencias_do_achado(achado),
            "ocorrencias_achado")

    def _listar_ocorrencias(self, titulo, problemas, chave):
        abrir_janela(self, DialogoOcorrencias(
            titulo, problemas, self.ir_para_registro, self, doc=self.doc,
            ao_alterar=self._marcar_alterado,
            ao_aceitar=self.aceitar_ocorrencias), chave=chave)

    def _validada_pelo_assistente(self):
        chave = self.sessao.chave()
        if self.alterado or not chave or not self.sessao.versao:
            informar(self, "Assistente de correção",
                     "Salve o arquivo antes: a marca de validada vale para "
                     "a versão salva.")
            return
        versoes.marcar_validada(*chave, self.sessao.versao, validada=True)

    def _assistente_alterou(self):
        """O arquivo mudou: correção pede recálculo, e o painel (ou, sem
        assistente, a faixa) confere de novo."""
        if not self.modo.tem_assistente:
            self._agendar_conferencia()
            return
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
    def _ressalva(info):
        """Por que a conferência foi parcial; vazio quando foi inteira. Sem a
        base (ou com a versão do arquivo fora dela) só as regras embutidas
        rodaram; com registros depois do 9999, só a leitura."""
        if info.get("depois_do_9999"):
            return ("há registros depois do encerramento, e as outras "
                    "verificações não rodaram.")
        if info.get("fora_da_base") and info.get("mais_nova_que_a_base"):
            return ("a versão %s do leiaute é mais nova que a base de "
                    "referência%s — importe uma base mais nova em "
                    "Configurações → Base de referência…."
                    % (info["fora_da_base"],
                       " %s" % info["base"] if info.get("base") else ""))
        if info.get("fora_da_base"):
            return ("a versão %s do leiaute não está na base de referência."
                    % info["fora_da_base"])
        if info.get("sem_base"):
            return "base de referência indisponível."
        return ""

    def _texto_sem_achados(self, info):
        """O que dizer quando nada foi acusado: "nenhum problema nas
        verificações automáticas" aprovaria o que não foi conferido."""
        ressalva = self._ressalva(info)
        if ressalva:
            return "nenhum problema nas regras embutidas; " + ressalva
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
