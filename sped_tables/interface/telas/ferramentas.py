# -*- coding: utf-8 -*-
"""A tela das ferramentas, com um arquivo aberto (spec 2026-12-14).

No alto, a faixa da validação (`faixa_validacao.FaixaValidacao`): o
resultado do diagnóstico e a etapa do assistente. Embaixo, as ferramentas em
cartões (`CartaoFerramenta`) dentro de caixas por assunto, lado a lado
(`area_caixas.AreaDeCaixas`), o imposto do arquivo primeiro
(`acoes.grupos_da_tela`) e com a descrição de cada uma na dica. A do outro
imposto leva ↗ e abre o outro SPED. A ferramenta aberta cobre a tela inteira, com
*← Voltar às ferramentas* no alto — que a fecha, como o Cancelar dela. Ferramenta
aberta de dentro de outra (o botão da etapa seguinte do resultado) fica por
cima; voltar mostra a de baixo.

Os cartões saem da tabela única de ações (`acoes.ACOES`): a mesma ação, o
mesmo método, a mesma regra de habilitação do menu — nada de lista à
parte. A tela é o **anfitrião de ferramentas** da janela
(`comum.abrir_janela`/`informar`): o diálogo de cada ferramenta vira a
página da ferramenta aqui dentro, e o aviso de resultado vira o toast.
O Quick Support (`InicioRapido`) é esta tela mais a página sem arquivo.
"""

from PyQt6.QtCore import (QEasingCurve, QEvent, QPoint, QPropertyAnimation,
                          QRect, Qt, QTimer)
from PyQt6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
)

from sped_tables.dominio import assistente, diagnostico
from sped_tables.infra import falhas
from sped_tables.interface import acoes
from sped_tables.interface.area_caixas import AreaDeCaixas
from sped_tables.interface.cabecalho_tela import (
    MARGEM_LADO, MARGEM_TOPO, VOLTAR, VOLTAR_AS_FERRAMENTAS, CabecalhoTela,
)
from sped_tables.interface.cartao_ferramenta import CartaoFerramenta
from sped_tables.interface.telas.faixa_validacao import FaixaValidacao
from sped_tables.interface.telas.inicial import LEIAUTES
from sped_tables.interface import tema_tokens as megui

E = megui.ESPACO
TOAST_MS = 8000     # o toast só de informação some depois disto
# com a tela mais baixa que isto, a faixa da validação fica só com os totais:
# com os achados, a ressalva comprida já fazia as caixas rolarem em 1024 × 700
ALTURA_FAIXA_COMPLETA = 600


def _esvaziar(leiaute):
    while leiaute.count():
        item = leiaute.takeAt(0)
        filho = item.widget()
        if filho is not None:
            filho.setParent(None)
            filho.deleteLater()
        elif item.layout() is not None:
            _esvaziar(item.layout())


class TelaFerramentas(QWidget):
    def __init__(self, janela, parent=None):
        super().__init__(parent)
        self.janela = janela
        self.botoes = {}
        self.secoes = []        # títulos dos grupos mostrados, na ordem
        self._proximos = []
        # de onde a ferramenta foi pedida (o cartão ou o botão da faixa):
        # é para lá que o foco volta quando ela fecha
        self._origem = None
        self._retorno = None
        self.ultima_origem = None

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(MARGEM_LADO, MARGEM_TOPO,
                                MARGEM_LADO, E["4"])
        raiz.setSpacing(E["3"])
        self.paginas = QStackedWidget()
        raiz.addWidget(self.paginas, 1)
        self.pag_abrir = self._montar_sem_arquivo()
        if self.pag_abrir is not None:
            self.paginas.addWidget(self.pag_abrir)
        self.pag_arquivo = self._montar_arquivo()
        self.paginas.addWidget(self.pag_arquivo)
        self.pag_ferramenta = self._montar_ferramenta()
        self.paginas.addWidget(self.pag_ferramenta)

        # resultado: o aviso das ferramentas, um toast que flutua no centro,
        # embaixo, por cima do conteúdo (fora do leiaute: não empurra a
        # tela). Contorno de 2 px na cor de informação, a marca "Resultado ·
        # hora" e o título no corpo de título — antes, como faixa no pé da
        # tela, passava despercebido. Só informação some sozinho em
        # TOAST_MS (o mouse em cima segura); com botão da etapa seguinte,
        # fica até a pessoa agir.
        self.cx_resultado = QFrame(self)
        self.cx_resultado.setProperty("role", "resultado")
        vr = QVBoxLayout(self.cx_resultado)
        vr.setContentsMargins(E["6"], E["4"], E["6"], E["4"])
        vr.setSpacing(E["2"])
        topo = QHBoxLayout()
        cabeca = QVBoxLayout()
        cabeca.setSpacing(E["1"])
        self.lbl_marca_resultado = QLabel("")
        self.lbl_marca_resultado.setProperty("role", "resultadoMarca")
        cabeca.addWidget(self.lbl_marca_resultado)
        self.lbl_titulo_resultado = QLabel("")
        self.lbl_titulo_resultado.setProperty("role", "cartaoNome")
        self.lbl_titulo_resultado.setWordWrap(True)
        cabeca.addWidget(self.lbl_titulo_resultado)
        topo.addLayout(cabeca, 1)
        b_fechar = QPushButton("Dispensar")
        b_fechar.clicked.connect(self.limpar_resultado)
        topo.addWidget(b_fechar)
        vr.addLayout(topo)
        self.lbl_resultado = QLabel("")
        self.lbl_resultado.setWordWrap(True)
        self.lbl_resultado.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse)
        vr.addWidget(self.lbl_resultado)
        self.linha_proximos = QHBoxLayout()
        vr.addLayout(self.linha_proximos)
        self.cx_resultado.hide()
        self.cx_resultado.installEventFilter(self)
        self._relogio_toast = QTimer(self)
        self._relogio_toast.setSingleShot(True)
        self._relogio_toast.setInterval(TOAST_MS)
        self._relogio_toast.timeout.connect(self.limpar_resultado)
        self._subida = QPropertyAnimation(self.cx_resultado, b"pos", self)
        self._subida.setDuration(megui.MOVIMENTO["painel"])
        self._subida.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.recarregar()

    # ------------------------------------------------------------ montagem
    def _montar_sem_arquivo(self):
        """A página sem arquivo aberto; None quando o modo tem a sua fora
        desta tela (o Companion e o Full)."""
        return None

    def _montar_arquivo(self):
        pag = QWidget()
        v = QVBoxLayout(pag)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(E["3"])

        self.faixa = FaixaValidacao(self.janela.modo.tem_assistente)
        self.faixa.ver_diagnostico.connect(lambda: self._de(
            "diagnostico", self.janela.diagnosticar))
        self.faixa.tentar_de_novo.connect(lambda: self.janela._reconferir())
        self.faixa.continuar.connect(lambda: self._de(
            "continuar", self.janela.assistente))
        v.addWidget(self.faixa)

        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        # as caixas se arrumam na largura: a rolagem é só vertical
        rolagem.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.rolagem = rolagem
        self.caixas = AreaDeCaixas()
        rolagem.setWidget(self.caixas)
        # a área das caixas é a do visor, não a altura que ela mesma pede
        rolagem.viewport().installEventFilter(self)
        v.addWidget(rolagem, 1)
        return pag

    def _montar_ferramenta(self):
        """A página da ferramenta aberta: cobre a tela inteira."""
        pag = QWidget()
        v = QVBoxLayout(pag)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(E["3"])
        cabecalho = CabecalhoTela()
        cabecalho.voltar.connect(self.voltar)
        self.cabecalho = cabecalho
        self.b_voltar = cabecalho.b_voltar
        self.b_voltar.setToolTip("Fecha a ferramenta sem aplicar (Esc)")
        self.lbl_ferramenta = cabecalho.lbl_titulo
        v.addWidget(cabecalho)
        self.area_painel = QStackedWidget()
        v.addWidget(self.area_painel, 1)
        return pag

    def _montar_botoes(self, layout):
        # refazer os cartões não pode mandar o foco para a barra
        foco = self.janela.focusWidget()
        focado = next((a for a, c in self.botoes.items() if c is foco), None)
        self.botoes = {}
        self.secoes = []
        caixas = []
        for _onde, titulo, lista in acoes.grupos_da_tela(
                layout, self.janela.modo.id):
            cartoes = []
            for a in lista:
                c = self._cartao(a, layout)
                cartoes.append(c)
                self.botoes[a.atributo] = c
            caixas.append((titulo, cartoes))
            self.secoes.append(titulo)
        self.caixas.definir(caixas)
        self._rearranjar()
        if focado is not None:
            self.focar(focado)

    def _cartao(self, a, layout):
        outro = acoes.mora_no_outro(a, layout)
        destino = ""
        if outro:
            destino = next(n for lay, n in LEIAUTES.items() if lay != layout)
        c = CartaoFerramenta(acoes.nome(a), acoes.dica(a), destino)
        if outro:
            c.clicado.connect(lambda at=a.atributo: self._de(
                at, lambda: self.janela.abrir_no_outro_sped(at)))
        else:
            c.clicado.connect(lambda at=a.atributo: self._de(
                at, getattr(self.janela, at).trigger))
        return c

    def _de(self, origem, acao):
        """Roda `acao` lembrando de onde veio: a ferramenta que ela abrir
        devolve o foco para lá."""
        self._origem = self.ultima_origem = origem
        try:
            acao()
        finally:
            self._origem = None

    def focar(self, chave):
        """O foco no cartão de `chave` (o atributo da ação: os cartões são
        refeitos) ou no botão da faixa. Sem destino, na janela: solto, o Qt
        o punha no primeiro botão da barra."""
        alvo = {"diagnostico": self.faixa.b_diagnostico,
                "continuar": self.faixa.b_continuar}.get(
                    chave, self.botoes.get(chave))
        if alvo is None or not alvo.isVisibleTo(self):
            self.janela.setFocus()
        else:
            alvo.setFocus(Qt.FocusReason.OtherFocusReason)

    def _rearranjar(self):
        try:
            # a área sem a barra: a do visor já a desconta quando ela está à
            # vista, e o arranjo dependeria do tamanho anterior da janela
            area = self.rolagem.maximumViewportSize()
            self.caixas.rearranjar(
                area.width(), area.height(),
                self.rolagem.verticalScrollBar().sizeHint().width())
        except Exception:
            falhas.log.exception("rearranjar as caixas das ferramentas")

    # --------------------------------------------------------------- dados
    def recarregar(self):
        doc = self.janela.doc
        mostrado = self.janela.caminho if doc is not None else None
        if mostrado != getattr(self, "_mostrado", None):
            # outro arquivo (pelo caminho: uma ferramenta pode trocar o
            # documento do mesmo arquivo): o painel e o resultado eram do
            # anterior
            self._mostrado = mostrado
            self.fechar_paineis()
            self.limpar_resultado()
        if doc is None:
            # sem arquivo, a ferramenta aberta (as configurações, o
            # cadastro) continua por cima
            if self.pag_abrir is not None and not self.area_painel.count():
                self.paginas.setCurrentWidget(self.pag_abrir)
            return
        self._montar_botoes(doc.layout)
        self.atualizar_faixa()
        # com ferramenta aberta, ela continua por cima dos cartões
        if not self.area_painel.count():
            self.paginas.setCurrentWidget(self.pag_arquivo)

    # -------------------------------------------------------------- faixa
    def atualizar_faixa(self):
        """Os números do diagnóstico que o painel do assistente usa, sem
        refazê-lo: ele roda ao abrir e a cada alteração. A etapa chega pelo
        painel (`mostrar_estado_assistente`)."""
        janela = self.janela
        if janela.doc is None:
            return
        est = janela._estado_do_assistente()
        if est["falha"]:
            self.faixa.falhou()
            return
        if est["achados"] is None:
            self.faixa.conferindo()
            return
        erros, avisos = assistente.contar(est["achados"])
        self.faixa.mostrar(erros, avisos,
                           diagnostico.principais(est["achados"]),
                           janela._ressalva(est["info"]))

    def mostrar_estado_assistente(self, etapas, _resumo):
        i = assistente.proxima(etapas)
        self.faixa.etapa(i + 1, len(etapas), etapas[i].nome)

    # -------------------------------------------- anfitrião de ferramentas
    def recebe(self, dlg):
        """Toda ferramenta abre aqui, com ou sem arquivo (as configurações,
        o cadastro de empresas). O aviso de resultado (`dlg` None) só vira o
        toast desta tela com arquivo aberto: sem ele, no Companion e no
        Full, a tela à vista é outra."""
        return dlg is not None or self.janela.doc is not None

    def mostrar(self, dlg, chave):
        # embutido, o diálogo é parte do painel: não pinta a moldura
        dlg.setProperty("embutido", True)
        dlg.setParent(self.area_painel, Qt.WindowType.Widget)
        if not self.area_painel.count():
            self._retorno = self._origem
        self.area_painel.addWidget(dlg)
        self.area_painel.setCurrentWidget(dlg)
        dlg.finished.connect(lambda _c=0, d=dlg: self._tirar(d))
        self.cabecalho.definir(
            dlg.windowTitle(), VOLTAR_AS_FERRAMENTAS
            if self.janela.doc is not None else VOLTAR)
        self.paginas.setCurrentWidget(self.pag_ferramenta)
        pilha = getattr(self.janela, "pilha", None)
        if self.janela.doc is not None:
            self.janela.mostrar_ferramentas()
        elif pilha is not None and pilha.currentWidget() is not self:
            # sem arquivo: guarda de onde veio (a tela inicial, o painel
            # de empresas) para voltar ao fechar
            self._voltar_para = pilha.currentWidget()
            pilha.setCurrentWidget(self)
        # o foco entra na ferramenta (aberta pelo menu ou pela barra ele
        # ficaria fora, e o Esc não voltaria)
        foco = QApplication.focusWidget()
        if foco is None or not dlg.isAncestorOf(foco):
            w = dlg.nextInFocusChain()
            while w is not dlg and not (
                    dlg.isAncestorOf(w) and w.isVisible() and w.isEnabled()
                    and w.focusPolicy() & Qt.FocusPolicy.TabFocus):
                w = w.nextInFocusChain()
            w.setFocus(Qt.FocusReason.OtherFocusReason)

    def _tirar(self, dlg):
        if self.area_painel.indexOf(dlg) >= 0:
            self.area_painel.removeWidget(dlg)
            dlg.deleteLater()
        if self.area_painel.count():
            # a de baixo volta à frente (a de cima saiu da pilha)
            de_cima = self.area_painel.widget(self.area_painel.count() - 1)
            self.area_painel.setCurrentWidget(de_cima)
            self.lbl_ferramenta.setText(de_cima.windowTitle())
        else:
            self.lbl_ferramenta.setText("")
            self.paginas.setCurrentWidget(
                self.pag_arquivo if self.janela.doc is not None
                or self.pag_abrir is None else self.pag_abrir)
            voltar = getattr(self, "_voltar_para", None)
            self._voltar_para = None
            pilha = getattr(self.janela, "pilha", None)
            if self.janela.doc is None and pilha is not None \
                    and pilha.currentWidget() is self:
                if voltar is None or pilha.indexOf(voltar) < 0:
                    voltar = pilha.widget(0)
                pilha.setCurrentWidget(voltar)
            elif self.janela.doc is not None:
                self.focar(self._retorno)

    def voltar(self):
        """Fecha a ferramenta de cima sem aplicar, como o Cancelar dela."""
        atual = self.area_painel.currentWidget()
        if atual is not None:
            atual.reject()

    def fechar_paineis(self):
        """Recusa as ferramentas abertas (o arquivo foi fechado)."""
        for i in reversed(range(self.area_painel.count())):
            self.area_painel.widget(i).reject()

    def resultado(self, titulo, texto, proximos=()):
        from datetime import datetime
        self.lbl_marca_resultado.setText(
            "Resultado · %s" % datetime.now().strftime("%H:%M"))
        self.lbl_titulo_resultado.setText(titulo)
        self.lbl_resultado.setText(texto)
        _esvaziar(self.linha_proximos)
        for rotulo, funcao in proximos:
            b = QPushButton(rotulo)
            b.clicked.connect(lambda _m=False, f=funcao: f())
            self.linha_proximos.addWidget(b)
            # filho novo de caixa à vista nasce oculto até a volta ao laço de
            # eventos, e a altura era medida sem ele, cortando o texto
            b.show()
        self.linha_proximos.addStretch(1)
        self.cx_resultado.layout().activate()
        self._relogio_toast.stop()
        if not proximos:
            self._relogio_toast.start()
        destino = self._geometria_do_toast()
        self.cx_resultado.setGeometry(destino)
        self.cx_resultado.show()
        self.cx_resultado.raise_()
        # movimento só confirma: sobe 8 px, uma vez
        self._subida.stop()
        self._subida.setStartValue(destino.topLeft() + QPoint(0, E["2"]))
        self._subida.setEndValue(destino.topLeft())
        self._subida.start()

    def _geometria_do_toast(self):
        """Centralizado, embaixo, com a largura entre 480 px e 2/3 da
        tela; a altura é a que o conteúdo pede nessa largura."""
        larg = min(max(480, self.width() * 2 // 3), self.width() - 2 * E["6"])
        self.cx_resultado.setFixedWidth(larg)
        alt = self.cx_resultado.layout().heightForWidth(larg)
        if alt <= 0:
            alt = self.cx_resultado.sizeHint().height()
        return QRect((self.width() - larg) // 2,
                     self.height() - alt - E["6"], larg, alt)

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        # pela altura da tela, não pela que sobra para as caixas: a faixa
        # compacta muda essa sobra, e a decisão oscilaria
        self.faixa.definir_compacta(self.height() < ALTURA_FAIXA_COMPLETA)
        if not self.cx_resultado.isHidden():
            self._subida.stop()
            self.cx_resultado.setGeometry(self._geometria_do_toast())

    def eventFilter(self, obj, evento):
        if evento.type() == QEvent.Type.Resize and \
                obj is self.rolagem.viewport():
            self._rearranjar()
        # o mouse em cima segura o toast; ao sair, volta a contar
        if obj is getattr(self, "cx_resultado", None) and \
                self.botoes_resultado() == []:
            if evento.type() == QEvent.Type.Enter:
                self._relogio_toast.stop()
            elif evento.type() == QEvent.Type.Leave \
                    and not self.cx_resultado.isHidden():
                self._relogio_toast.start()
        return super().eventFilter(obj, evento)

    def botoes_resultado(self):
        return [self.linha_proximos.itemAt(i).widget()
                for i in range(self.linha_proximos.count())
                if self.linha_proximos.itemAt(i).widget() is not None]

    def limpar_resultado(self):
        self._relogio_toast.stop()
        self.cx_resultado.hide()
        _esvaziar(self.linha_proximos)
