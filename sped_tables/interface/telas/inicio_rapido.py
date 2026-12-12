# -*- coding: utf-8 -*-
"""A tela do Quick Support: as ferramentas em botões, sem subjanelas.

Sem arquivo, um convite a abrir (ou soltar) um SPED. Com arquivo, uma faixa
com o que está aberto, um cartão por etapa do trabalho (*Conferir*,
*Corrigir*, *Recalcular*, *Gerar*) com um botão por ferramenta e, ao lado,
o **painel** onde a ferramenta abre e a **área de resultado**.

Os botões saem da tabela única de ações (`acoes.ACOES`): a mesma ação, o
mesmo método, a mesma regra de habilitação do menu — nada de lista à
parte. A tela é o **anfitrião de ferramentas** da janela
(`comum.abrir_janela`/`informar`): o diálogo de cada ferramenta vira um
painel aqui dentro, e o aviso de resultado vai para a área de resultado.
"""

from PyQt6.QtCore import (QEasingCurve, QEvent, QPoint, QPropertyAnimation,
                          QRect, Qt, QTimer)
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
)

from sped_tables.interface import acoes
from sped_tables.interface.fluxo import LeiauteFluxo
from sped_tables.interface import tema_tokens as megui
from sped_tables.interface.comum import cartao_com_titulo
from sped_tables.interface.telas.inicial import TelaInicial
from sped_tables.version import APP_NAME

E = megui.ESPACO
TOAST_MS = 8000     # o toast só de informação some depois disto
ETAPAS = ((acoes.MENU_CONFERIR, "Conferir"),
          (acoes.MENU_CORRIGIR, "Corrigir"),
          (acoes.MENU_RECALCULAR, "Recalcular"),
          (acoes.MENU_GERAR, "Gerar"))


def _esvaziar(leiaute):
    while leiaute.count():
        item = leiaute.takeAt(0)
        filho = item.widget()
        if filho is not None:
            filho.setParent(None)
            filho.deleteLater()
        elif item.layout() is not None:
            _esvaziar(item.layout())


class InicioRapido(QWidget):
    def __init__(self, janela, parent=None):
        super().__init__(parent)
        self.janela = janela
        self.botoes = {}
        self._proximos = []
        self.setAcceptDrops(True)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(E["6"], E["4"], E["6"], E["4"])
        raiz.setSpacing(E["3"])
        self.paginas = QStackedWidget()
        raiz.addWidget(self.paginas, 1)
        self.pag_abrir = self._montar_abrir()
        self.paginas.addWidget(self.pag_abrir)
        self.pag_arquivo = self._montar_arquivo()
        self.paginas.addWidget(self.pag_arquivo)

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
    def _montar_abrir(self):
        pag = QWidget()
        v = QVBoxLayout(pag)
        v.addStretch(1)
        titulo = QLabel(APP_NAME + " — Quick Support")
        titulo.setProperty("role", "tituloInicial")
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(titulo)
        texto = QLabel("Solte aqui um arquivo SPED (.txt) para corrigir, "
                       "conferir ou recalcular — sem cadastro de empresa.")
        texto.setProperty("role", "dica")
        texto.setAlignment(Qt.AlignmentFlag.AlignCenter)
        texto.setWordWrap(True)
        v.addWidget(texto)
        linha = QHBoxLayout()
        linha.addStretch(1)
        b = QPushButton("Abrir arquivo…")
        b.setProperty("role", "accent")
        b.clicked.connect(lambda: self.janela.abrir())
        linha.addWidget(b)
        linha.addStretch(1)
        v.addLayout(linha)
        v.addStretch(2)
        return pag

    def _montar_arquivo(self):
        pag = QWidget()
        v = QVBoxLayout(pag)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(E["3"])

        faixa = QHBoxLayout()
        self.lbl_arquivo = QLabel("")
        self.lbl_arquivo.setProperty("role", "subtitulo")
        self.lbl_arquivo.setWordWrap(True)
        faixa.addWidget(self.lbl_arquivo, 1)
        for texto, slot in (
                ("Salvar", lambda: self.janela.salvar()),
                ("Fechar", lambda: self.janela.fechar_arquivo())):
            b = QPushButton(texto)
            b.clicked.connect(slot)
            faixa.addWidget(b)
        self.b_registros = QPushButton("Ver registros")
        self.b_registros.clicked.connect(lambda: self.janela.ver_registros())
        faixa.addWidget(self.b_registros)
        v.addLayout(faixa)

        corpo = QHBoxLayout()
        corpo.setSpacing(E["4"])
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        # os botões refluem (LeiauteFluxo): a rolagem é só vertical
        rolagem.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolagem.setMinimumWidth(420)
        self.rolagem_etapas = rolagem
        conteudo = QWidget()
        rolagem.setWidget(conteudo)
        self.coluna_etapas = QVBoxLayout(conteudo)
        # folga à direita: sem ela a barra de rolagem encosta nos cartões e
        # cobre a borda deles
        self.coluna_etapas.setContentsMargins(0, 0, E["3"], 0)
        self.coluna_etapas.setSpacing(E["3"])
        corpo.addWidget(rolagem, 2)

        lado = QVBoxLayout()
        self.lbl_painel = QLabel("")
        self.lbl_painel.setProperty("role", "subtitulo")
        lado.addWidget(self.lbl_painel)
        self.area_painel = QStackedWidget()
        # não existe tela vazia (MegUI): sem ferramenta aberta, o lado
        # direito diz o que vai aparecer nele e em que ordem trabalhar
        self.painel_vazio = QWidget()
        lv = QVBoxLayout(self.painel_vazio)
        lv.setContentsMargins(0, 0, 0, 0)
        guia, interno = cartao_com_titulo(
            "—", "Nenhuma ferramenta aberta",
            "Escolha uma ferramenta à esquerda: ela abre aqui, ao lado do "
            "arquivo, e o resultado aparece embaixo.")
        for passo in (
                "1. Conferir: compara o arquivo com os XMLs e o cadastro.",
                "2. Corrigir: cada correção mostra a prévia antes de gravar.",
                "3. Recalcular: refaz totais e apurações depois das "
                "correções.",
                "4. Salvar e abrir no PVA para validar."):
            lbl = QLabel(passo)
            lbl.setProperty("role", "cartaoTexto")
            lbl.setWordWrap(True)
            interno.addWidget(lbl)
        lv.addWidget(guia)
        lv.addStretch(1)
        self.area_painel.addWidget(self.painel_vazio)
        self.area_painel.currentChanged.connect(self._painel_mudou)
        lado.addWidget(self.area_painel, 1)
        corpo.addLayout(lado, 3)
        v.addLayout(corpo, 1)
        return pag

    def _montar_botoes(self, layout):
        _esvaziar(self.coluna_etapas)
        self.botoes = {}
        modo = self.janela.modo.id
        cartoes = []
        for onde, titulo in ETAPAS:
            lista = [a for a in acoes.visiveis(modo=modo)
                     if a.onde == onde and acoes.aparece(a, layout)
                     and acoes.habilitada(a, layout)]
            if not lista:
                continue
            caixa, interno = cartao_com_titulo("%02d" % (len(cartoes) + 1),
                                               titulo)
            cartoes.append(caixa)
            grade = LeiauteFluxo(espaco=E["2"])
            interno.addLayout(grade)
            for a in lista:
                b = QPushButton(a.rotulo.rstrip("…").rstrip("."))
                b.setToolTip(a.rotulo)
                b.clicked.connect(
                    lambda _m=False, at=a.atributo:
                    getattr(self.janela, at).trigger())
                grade.addWidget(b)
                self.botoes[a.atributo] = b
            self.coluna_etapas.addWidget(caixa)
        self.coluna_etapas.addStretch(1)
        # a coluna nunca fica mais estreita que o maior botão: abaixo disso
        # o fluxo teria de cortar o rótulo (o "Zerar ICMS…" saía sem o Z)
        if self.botoes:
            maior = max(b.sizeHint().width() for b in self.botoes.values())
            borda = (2 * (E["6"] + E["3"]) + E["4"] + E["3"]
                     + self.rolagem_etapas.verticalScrollBar()
                     .sizeHint().width())
            self.rolagem_etapas.setMinimumWidth(max(420, maior + borda))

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
            self.fechar_paineis()
            self.limpar_resultado()
            self.paginas.setCurrentWidget(self.pag_abrir)
            return
        ident = self.janela.sessao.identificacao()
        self.lbl_arquivo.setText(" · ".join(
            x for x in (ident.get("leiaute"), ident.get("periodo"),
                        ident.get("nome"), ident.get("arquivo")) if x))
        self._montar_botoes(doc.layout)
        self.paginas.setCurrentWidget(self.pag_arquivo)

    # -------------------------------------------- anfitrião de ferramentas
    def recebe(self, dlg):
        """Só há onde pôr a ferramenta com um arquivo aberto."""
        return self.janela.doc is not None

    def mostrar(self, dlg, chave):
        dlg.setParent(self.area_painel, Qt.WindowType.Widget)
        self.area_painel.addWidget(dlg)
        self.area_painel.setCurrentWidget(dlg)
        dlg.finished.connect(lambda _c=0, d=dlg: self._tirar(d))
        self.janela.mostrar_ferramentas()

    def _tirar(self, dlg):
        if self.area_painel.indexOf(dlg) >= 0:
            self.area_painel.removeWidget(dlg)
            dlg.deleteLater()
        self._painel_mudou()

    def _painel_mudou(self, *_):
        atual = self.area_painel.currentWidget()
        if atual is None or atual is self.painel_vazio:
            self.lbl_painel.setText("")
        else:
            self.lbl_painel.setText(atual.windowTitle())

    def fechar_paineis(self):
        """Recusa as ferramentas abertas (o arquivo foi fechado)."""
        for i in reversed(range(self.area_painel.count())):
            w = self.area_painel.widget(i)
            if w is not self.painel_vazio:
                w.reject()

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
        self.linha_proximos.addStretch(1)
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
        if not self.cx_resultado.isHidden():
            self._subida.stop()
            self.cx_resultado.setGeometry(self._geometria_do_toast())

    def eventFilter(self, obj, evento):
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

    # ---------------------------------------------------- arrastar e soltar
    def dragEnterEvent(self, evento):
        if TelaInicial._caminho_do_evento(evento):
            evento.acceptProposedAction()

    def dropEvent(self, evento):
        caminho = TelaInicial._caminho_do_evento(evento)
        if caminho:
            evento.acceptProposedAction()
            self.janela.abrir_caminho(caminho)
