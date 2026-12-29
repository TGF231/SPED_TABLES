# -*- coding: utf-8 -*-
"""Ações do menu: abrir, salvar, fechar e mandar ao PVA.

A regra de cada operação está nos casos de uso (`aplicacao.sessao`,
`aplicacao.envio_pva`); aqui ficam só as perguntas, as caixas e a espera.
"""

import os
import threading

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import (
    QApplication, QFileDialog,
)

from sped_tables.aplicacao import envio_pva
from sped_tables.aplicacao import sessao as sessao_mod
from sped_tables.dominio import empresas as emp_mod
from sped_tables.dominio import modos
from sped_tables.infra import cadastro
from sped_tables.dominio.sped_model import LinhasInvalidas
from sped_tables.version import APP_NAME
from sped_tables.version import __version__
from sped_tables.interface.comum import informar
from sped_tables.interface.aviso_embutido import Caixa, Progresso


class ControladorArquivo:
    """Abrir, salvar, fechar e mandar ao PVA.

    Mixin da `JanelaPrincipal`: usa `self.sessao`, `self.statusBar()` e os
    demais membros da janela.
    """

    # ------------------------------------------------- fechar arquivo
    def _resolver_alteracoes(self, titulo, texto):
        """Pergunta o que fazer com as alterações pendentes.

        Devolve True quando é seguro prosseguir (salvou ou descartou) e False
        quando o usuário desistiu. Um "Salvar" que acabe cancelado — o diálogo
        de *Salvar como* fechado no X, por exemplo — também devolve False: a
        intenção era guardar, e seguir em frente perderia o trabalho.

        Arquivo com registros depois do 9999 não se grava: a pergunta diz o
        que fazer e só oferece descartar ou ficar.
        """
        if not self.alterado or self.doc is None:
            return True
        orientacao = self.doc.orientacao_da_sobra()
        if orientacao:
            return self._perguntar_salvar(
                titulo, "O arquivo não pode ser gravado. %s.<br><br>"
                "Descartar as alterações e continuar?" % orientacao,
                pode_salvar=False) == "descartar"
        escolha = self._perguntar_salvar(titulo, texto)
        if escolha == "cancelar":
            return False
        if escolha == "salvar":
            self.salvar()
            return not self.alterado
        return True

    def _perguntar_salvar(self, titulo, texto, pode_salvar=True):
        """Mostra a pergunta e devolve 'salvar', 'descartar' ou 'cancelar'.
        Com `pode_salvar=False` o botão *Salvar* não aparece.

        Os rótulos são escritos à mão em vez de usar os botões padrão do Qt:
        a tradução pt-BR vem de arquivos .qm que podem não ser empacotados no
        executável, e esta é a pergunta em que sair em inglês seria pior — é a
        que decide se o trabalho do usuário é gravado ou perdido.

        Separar a pergunta da decisão também deixa o fluxo testável sem
        depender de diálogo modal.
        """
        caixa = Caixa(self)
        caixa.setWindowTitle(titulo)
        caixa.setTextFormat(Qt.TextFormat.RichText)
        caixa.setText(texto)
        caixa.setIcon(Caixa.Icon.Question)
        b_salvar = None
        if pode_salvar:
            b_salvar = caixa.addButton("Salvar",
                                       Caixa.ButtonRole.AcceptRole)
        b_descartar = caixa.addButton("Descartar",
                                      Caixa.ButtonRole.DestructiveRole)
        b_cancelar = caixa.addButton("Cancelar", Caixa.ButtonRole.RejectRole)
        caixa.setDefaultButton(b_salvar or b_cancelar)
        caixa.exec()
        clicado = caixa.clickedButton()
        if b_salvar is not None and clicado is b_salvar:
            return "salvar"
        if clicado is b_descartar:
            return "descartar"
        return "cancelar"

    def fechar_arquivo(self):
        """Fecha a escrituração aberta e volta para a tela inicial."""
        if self.doc is None:
            return False
        nome = os.path.basename(self.caminho or "") or "o arquivo aberto"
        if not self._resolver_alteracoes(
                "Fechar arquivo",
                "As alterações em <b>%s</b> ainda não foram salvas.<br><br>"
                "Deseja salvar antes de fechar?" % nome):
            return False

        self.sessao.fechar()
        self._esvaziar_abas()
        self._conferencia_pendente = None      # era do arquivo que fechou
        self._habilitar_acoes()
        self.setWindowTitle("%s v%s" % (APP_NAME, __version__))
        self.mostrar_editor()          # sem doc, cai na tela inicial
        self.sincronizar_barra()
        self.statusBar().showMessage("Arquivo fechado.", 4000)
        return True

    # ------------------------------------------------------------ abrir
    def abrir(self):
        caminho, _ = QFileDialog.getOpenFileName(
            self, "Abrir arquivo SPED", "",
            "Arquivos SPED (*.txt);;Todos os arquivos (*)")
        if caminho:
            self.abrir_caminho(caminho)

    def abrir_caminho(self, caminho):
        """Abre um arquivo pelo caminho (menu, histórico, linha de comando,
        arrastar e soltar).

        Com o arquivo aberto alterado, pergunta antes: abrir outro por cima
        descartava as alterações sem aviso.

        No Companion, SPED de outra empresa **não abre** (o aviso diz os
        dois CNPJ); sem empresa cadastrada, abre e oferece o cadastro
        rápido já com ele."""
        unica = None
        if self.modo.id == modos.COMPANION:
            unica = cadastro.empresa_unica()
            cnpj = sessao_mod.cnpj_do_caminho(caminho)
            if unica is not None and cnpj and cnpj != unica.cnpj and not (
                    sessao_mod.layout_do_caminho(caminho) == "CONTRIB"
                    and cnpj[:8] == unica.cnpj[:8]):
                # o Contribuições é da matriz: o da filial vem com o CNPJ
                # dela no 0000 e o da empresa num C010
                informar(self, "Abrir arquivo",
                         "Este arquivo é do CNPJ %s, e o programa acompanha "
                         "a empresa %s (%s). Ele não foi aberto.\n\nPara "
                         "trocar de empresa, reabra o instalador."
                         % (emp_mod.formatar_cnpj(cnpj), unica.nome,
                            emp_mod.formatar_cnpj(unica.cnpj)))
                return False
        nome = os.path.basename(self.caminho or "") or "o arquivo aberto"
        if not self._resolver_alteracoes(
                "Abrir arquivo",
                "As alterações em <b>%s</b> ainda não foram salvas.<br><br>"
                "Deseja salvar antes de abrir outro arquivo?" % nome):
            return False
        try:
            resultado = self.sessao.abrir(caminho)
        except Exception as e:  # noqa: BLE001
            Caixa.critical(self, "Erro ao abrir",
                                 "Não foi possível ler o arquivo:\n%s" % e)
            return False
        self._carregado(resultado)
        if self.modo.id == modos.COMPANION and unica is not None and not cnpj:
            informar(self, "Abrir arquivo",
                     "O registro 0000 deste arquivo não traz CNPJ: não foi "
                     "possível conferir que ele é da empresa %s (%s)."
                     % (unica.nome, emp_mod.formatar_cnpj(unica.cnpj)))
        if self.modo.id == modos.COMPANION and unica is None:
            self._oferecer_cadastro_companion()
        return True

    def _oferecer_cadastro_companion(self):
        """Companion sem empresa: o cadastro rápido com o SPED aberto; o
        que for gravado vira a empresa do programa."""
        from sped_tables.interface.comum import abrir_janela
        from sped_tables.interface.dialogos.cadastro_rapido import (
            DialogoCadastroRapido)
        dlg = DialogoCadastroRapido(self, doc=self.doc)

        def aplicar():
            if dlg.empresa is not None:
                cadastro.definir_empresa_unica(dlg.empresa)
                tela = getattr(self, "tela_inicial", None)
                if tela is not None:
                    tela.recarregar()
        abrir_janela(self, dlg, ao_aceitar=aplicar)

    def _carregado(self, resultado):
        """Depois de abrir: abas, ações, título e o diagnóstico automático."""
        doc = self.doc
        self._montar_abas()
        self.mostrar_editor()
        self._habilitar_acoes()
        nome = os.path.basename(resultado.caminho)
        tipo = "EFD Contribuições" if doc.layout == "CONTRIB" \
            else "EFD ICMS/IPI"
        self.setWindowTitle("%s v%s — %s  [%s]"
                            % (APP_NAME, __version__, nome, tipo))
        self.statusBar().showMessage(
            resultado.aviso or "%s carregado: %d registros, layout %s."
            % (nome, len(doc.registros), tipo), 8000 if resultado.aviso else 0)
        self.sincronizar_barra()
        # o assistente abre sozinho: saber o que falta — e ter à mão o
        # botão que resolve — antes de começar a trabalhar vale mais do
        # que descobrir depois de transmitir. Roda depois da janela
        # assentar, para o arquivo aparecer primeiro.
        if self.modo.tem_assistente:
            QTimer.singleShot(150, lambda: self.assistente(automatico=True))
        else:
            # sem assistente, só a faixa: nada se abre sozinho
            self._agendar_conferencia()
        # o SPED do outro imposto já corrigido no programa: oferece o mesmo
        # aqui (só na importação, e só com o acervo)
        # depois, a ferramenta pedida no outro SPED, se houver
        QTimer.singleShot(200, lambda: self._depois_de_carregar(resultado))

    # ------------------------------------------------------------ salvar
    def _nao_se_grava(self):
        """Com registros depois do 9999, diz o que fazer e devolve True —
        antes de perguntar nome ou o que quer que seja."""
        orientacao = self.doc.orientacao_da_sobra()
        if orientacao:
            Caixa.warning(self, "Salvar",
                          "O arquivo não foi gravado. %s." % orientacao)
        return bool(orientacao)

    def salvar(self):
        if not self.doc:
            return
        if not self.doc.caminho:
            return self.salvar_como()
        if not self._nao_se_grava():
            self._gravar(self.doc.caminho)

    def salvar_como(self):
        if not self.doc or self._nao_se_grava():
            return
        caminho, _ = QFileDialog.getSaveFileName(
            self, "Salvar arquivo SPED",
            self.doc.caminho or "", "Arquivos SPED (*.txt)")
        if not caminho:
            return
        self._gravar(caminho)

    def _ficticios_antes_de_gravar(self):
        """NFC-e com C170 — o andaime dos fictícios — é estrutura inválida
        nos dois leiautes. Pergunta antes de gravar; no ICMS/IPI oferece
        removê-los (o C190 já foi refeito), no Contribuições lembra do
        *Regenerar C175*, que é quem aproveita a correção."""
        docs = self.doc.documentos_65_com_c170()
        if not docs:
            return True
        icms = self.doc.layout == "ICMS"
        cx = Caixa(
            Caixa.Icon.Warning, "C170 em NFC-e",
            "%d NFC-e (modelo 65) ainda têm C170 fictícios. NFC-e com C170 é "
            "estrutura inválida: o PVA recusa o arquivo." % len(docs),
            parent=self)
        cx.setInformativeText(
            "Remova os fictícios antes de gravar." if icms else
            "Rode \"Refazer o resumo da NFC-e a partir dos itens (C175)\" "
            "antes de gravar.")
        b_rem = None
        if icms:
            b_rem = cx.addButton("Remover e gravar",
                                 Caixa.ButtonRole.AcceptRole)
        b_assim = cx.addButton("Gravar assim",
                               Caixa.ButtonRole.DestructiveRole)
        b_canc = cx.addButton("Cancelar", Caixa.ButtonRole.RejectRole)
        cx.setDefaultButton(b_rem or b_canc)
        cx.exec()
        if b_rem is not None and cx.clickedButton() is b_rem:
            self.doc.remover_c170_ficticios_65()
            self._montar_abas()
            return True
        return cx.clickedButton() is b_assim

    def _salvar_sessao(self, caminho, sobrescrever):
        """Grava pela sessão; com linhas fora do formato, pergunta antes de
        gravar sem elas. None quando a pessoa cancela."""
        try:
            return self.sessao.salvar(caminho, sobrescrever=sobrescrever)
        except LinhasInvalidas as inv:
            # nada some sem a pessoa decidir: são linhas que a leitura
            # não reconheceu como registro e que não têm como ir adiante
            cx = Caixa(Caixa.Icon.Warning,
                             "Linhas fora do formato", str(inv),
                             parent=self)
            cx.setInformativeText(
                "Gravar sem essas linhas? O arquivo original continua "
                "como está até você escolher gravar por cima dele.")
            b_sim = cx.addButton("Gravar sem elas",
                                 Caixa.ButtonRole.AcceptRole)
            cx.addButton("Cancelar", Caixa.ButtonRole.RejectRole)
            cx.setDefaultButton(b_sim)
            cx.exec()
            if cx.clickedButton() is not b_sim:
                return None
            return self.sessao.salvar(caminho, descartar_invalidas=True,
                                      sobrescrever=sobrescrever)

    def _gravar(self, caminho):
        if not self._ficticios_antes_de_gravar():
            return
        # o que a leitura estranhou e a gravação deixa para trás
        fica_para_tras = bool(self.doc.assinatura
                              or self.doc.linhas_invalidas)
        sobrescrever = False
        while True:
            try:
                resultado = self._salvar_sessao(caminho, sobrescrever)
                break
            except sessao_mod.ArquivoMudouPorFora as e:
                cx = Caixa(Caixa.Icon.Warning, "Arquivo mudou no "
                                 "disco", str(e), parent=self)
                cx.setInformativeText(
                    "Gravar por cima apaga o que mudou lá. Para comparar "
                    "antes, cancele e reabra o arquivo.")
                b_sim = cx.addButton("Gravar por cima",
                                     Caixa.ButtonRole.AcceptRole)
                cx.addButton("Cancelar", Caixa.ButtonRole.RejectRole)
                cx.exec()
                if cx.clickedButton() is not b_sim:
                    return
                sobrescrever = True
            except Exception as e:  # noqa: BLE001
                Caixa.critical(self, "Erro ao salvar",
                                     "Não foi possível gravar:\n%s" % e)
                return
        if resultado is None:
            return
        nome = os.path.basename(caminho)
        self.setWindowTitle(self.windowTitle().removesuffix(" *"))
        self.statusBar().showMessage(resultado.aviso or "Salvo em %s." % nome)
        self.sincronizar_barra()
        if fica_para_tras:
            self._agendar_conferencia()      # o aviso dela some da tela
        # correções de campo em comum: oferece levá-las ao SPED do outro
        # imposto do mesmo mês (janela solta, ao lado do aviso de salvo)
        self._levar_depois_de_salvar()
        msg = "Arquivo salvo com sucesso em\n%s" % caminho
        if resultado.entrada:
            msg += ("\n\nA cópia interna do período %s foi atualizada."
                    % self.sessao.identificacao().get("periodo", ""))
        msg += ("\n\nValide este arquivo no PVA. Se o PVA corrigir ou "
                "regravar alguma coisa, **reabra aqui a versão validada** "
                "para que a cópia interna passe a refletir o arquivo "
                "definitivo do período.")
        cx = Caixa(Caixa.Icon.Information, "Salvo", msg,
                         parent=self)
        b_ok = cx.addButton("Fechar", Caixa.ButtonRole.RejectRole)
        b_pva = None
        if envio_pva.instalacao(self.doc.layout) is not None:
            b_pva = cx.addButton("Importar e validar no PVA",
                                 Caixa.ButtonRole.AcceptRole)
            cx.setDefaultButton(b_pva)
        else:
            cx.setDefaultButton(b_ok)
        cx.exec()
        if b_pva is not None and cx.clickedButton() is b_pva:
            self.abrir_no_pva(caminho)

    # --------------------------------------------------------- PVA
    def abrir_no_pva(self, caminho=None):
        """Abre o PVA do leiaute e leva o arquivo salvo até a importação.

        O PVA não recebe arquivo por linha de comando; o que `pva.abrir` faz é
        usar o acelerador **Ctrl+I** que ele declara no próprio menu e colar o
        caminho no seletor. Cada tecla só é enviada depois de conferir que a
        janela em primeiro plano é do processo do PVA — não dando certo, o
        caminho fica na área de transferência e a mensagem diz o que falta.

        Vai até o fim: confirma a importação e, terminada ela, a **validação**
        — importar sem validar não fecha o ciclo, porque o que interessa é o
        relatório de erros do PVA.

        A espera roda **fora da thread da interface**: PVA frio sobe um MySQL
        junto e pode levar mais de um minuto, tempo em que a janela apareceria
        travada.
        """
        if not self.doc:
            return
        alvo = caminho or self.caminho or self.doc.caminho
        problema = envio_pva.problema_do_arquivo(alvo)
        if problema:
            Caixa.warning(self, "Abrir no PVA", problema)
            return
        if self.alterado:
            r = Caixa.question(
                self, "Abrir no PVA",
                "Há alterações não salvas — o PVA vai importar a versão "
                "gravada em disco.\n\nContinuar mesmo assim?",
                Caixa.StandardButton.Yes | Caixa.StandardButton.No)
            if r != Caixa.StandardButton.Yes:
                return

        inst = envio_pva.instalacao(self.doc.layout)
        if inst is None:
            Caixa.warning(self, "Abrir no PVA",
                                "Não encontrei o PVA do leiaute %s em:\n%s"
                                % (self.doc.layout, envio_pva.onde_procurei()))
            return

        impedem, aviso = envio_pva.pre_checagem_com_aviso(self.doc)
        if ((impedem or aviso)
                and not self._mandar_mesmo_assim(impedem, aviso)):
            return

        # com botão de cancelar: a espera pode chegar a 15 minutos quando o
        # PVA abre um diálogo próprio e ninguém responde, e sem saída a janela
        # inteira ficava presa
        espera = Progresso("Abrindo o %s…" % inst["nome"], "Cancelar",
                           0, 0, self)
        espera.setWindowTitle("Abrir no PVA")
        espera.setWindowModality(Qt.WindowModality.ApplicationModal)
        espera.show()
        QApplication.processEvents()

        resultado = {}
        andamento = {"texto": ""}
        layout = self.doc.layout

        def trabalho():
            resultado.update(envio_pva.enviar(
                alvo, layout,
                progresso=lambda t: andamento.__setitem__("texto", t),
                cancelar=espera.wasCanceled))

        th = threading.Thread(target=trabalho, daemon=True)
        th.start()
        ultimo = ""
        # a espera segura a entrada da janela: sai até no erro
        try:
            while th.is_alive():
                if andamento["texto"] != ultimo:
                    ultimo = andamento["texto"]
                    espera.setLabelText(ultimo)
                QApplication.processEvents()
                th.join(0.05)
        finally:
            if th.is_alive():
                espera.cancelar()
            espera.close()

        # deu certo (ou o usuário cancelou): a barra de status basta, e uma
        # caixa modal só atrapalharia quem já está olhando o PVA
        forma, msg = envio_pva.desfecho(resultado)
        self.statusBar().showMessage(msg, 15000)
        if forma == envio_pva.INFORMAR:
            informar(self, "Abrir no PVA", msg)
        elif forma == envio_pva.ALERTAR:
            Caixa.warning(self, "Abrir no PVA", msg)

    def _mandar_mesmo_assim(self, impedem, aviso=""):
        """O arquivo tem o que o PVA recusa na importação — ou a conferência
        prévia não rodou (`aviso`: sem o leiaute do arquivo na base): pergunta
        antes. O aviso sozinho não impede nada, o PVA valida de qualquer
        jeito; a pergunta só deixa de ser aprovação em silêncio."""
        partes = []
        if impedem:
            total = sum(q for _t, q in impedem)
            detalhe = "\n".join("• %s: %d" % (t, q) for t, q in impedem)
            partes.append("Este arquivo tem %d campo(s) que o PVA recusa "
                          "já na importação:\n\n%s\n\nEle vai responder "
                          "\"Importação não realizada — erros na estrutura "
                          "do arquivo\". Corrija antes pelo Diagnóstico."
                          % (total, detalhe))
        if aviso:
            partes.append(aviso + ("" if impedem else
                                   " O PVA valida o arquivo de qualquer "
                                   "jeito."))
        cx = Caixa(Caixa.Icon.Warning, "Abrir no PVA",
                         "\n\n".join(partes), parent=self)
        b_diag = cx.addButton("Ver diagnóstico",
                              Caixa.ButtonRole.AcceptRole)
        b_ass = cx.addButton(
            "Mandar assim mesmo" if impedem else "Abrir o PVA",
            Caixa.ButtonRole.DestructiveRole)
        cx.addButton("Cancelar", Caixa.ButtonRole.RejectRole)
        cx.setDefaultButton(b_diag)
        cx.exec()
        if cx.clickedButton() is b_diag:
            self.diagnosticar()
            return False
        return cx.clickedButton() is b_ass

    # ------------------------------------------------------------ versões
    def versoes_do_arquivo(self):
        """As versões do período aberto (importações e salvamentos)."""
        from sped_tables.interface.comum import abrir_janela
        from sped_tables.interface.dialogos.versoes import DialogoVersoes
        chave = self.sessao.chave()
        if chave is None:
            informar(self, "Versões do arquivo",
                     "Arquivo sem CNPJ no 0000: não há versões guardadas.")
            return None
        dlg = DialogoVersoes(chave, pai=self)
        dlg.restaurar.connect(lambda n: self._restaurar_versao(n, dlg))
        return abrir_janela(self, dlg)

    def _restaurar_versao(self, numero, dlg=None):
        if not self._resolver_alteracoes(
                "Restaurar versão",
                "As alterações do arquivo aberto ainda não foram salvas."
                "<br><br>Deseja salvar antes de restaurar a v%d?" % numero):
            return False
        try:
            self.sessao.restaurar(numero)
        except (OSError, ValueError) as e:
            Caixa.warning(self, "Restaurar versão", str(e))
            return False
        self._montar_abas()
        self.mostrar_editor()
        self._habilitar_acoes()
        self.sincronizar_barra()
        # documento novo no editor: os números da faixa eram do anterior
        self._agendar_conferencia()
        informar(self, "Restaurar versão",
                 "A v%d está no editor. Salve para gravá-la no arquivo; a "
                 "versão de agora continua guardada." % numero)
        if dlg is not None:
            dlg.recarregar()
        return True

    def limpar_versoes(self):
        """Apaga o arquivo dos salvamentos intermediários de períodos já
        validados; as alterações deles ficam."""
        from sped_tables.infra import versoes
        previa = versoes.previa_limpeza()
        if not previa.arquivos:
            informar(self, "Limpar versões antigas",
                     "Nada a limpar: só entram períodos com uma versão "
                     "validada no PVA, e neles os salvamentos "
                     "intermediários.")
            return 0
        if not self._confirmar_limpeza(previa):
            return 0
        n = versoes.limpar(previa)
        informar(self, "Limpar versões antigas",
                 "%d arquivo(s) apagado(s). As alterações continuam no "
                 "histórico de versões." % n)
        return n

    def _confirmar_limpeza(self, previa):
        """Pergunta modal, com rótulos escritos à mão e sem botão padrão:
        apagar não pode sair num Enter distraído."""
        caixa = Caixa(self)
        caixa.setWindowTitle("Limpar versões antigas")
        caixa.setIcon(Caixa.Icon.Question)
        caixa.setText(
            "Apagar %d arquivo(s) de %d período(s) (%.1f MB)?\n\n"
            "São salvamentos intermediários de períodos validados. A "
            "primeira importação, as exportações do ERP, as versões "
            "validadas e a mais recente ficam; as alterações de todas "
            "continuam no histórico."
            % (len(previa.arquivos), previa.periodos,
               previa.bytes / 1048576))
        b_apagar = caixa.addButton("Apagar",
                                   Caixa.ButtonRole.DestructiveRole)
        caixa.addButton("Cancelar", Caixa.ButtonRole.RejectRole)
        caixa.setDefaultButton(None)
        caixa.exec()
        return caixa.clickedButton() is b_apagar

    def copia_de_emergencia(self):
        """Chamada pelo fallback de exceções (`infra.falhas`)."""
        return self.sessao.copia_de_emergencia()
