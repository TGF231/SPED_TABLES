# -*- coding: utf-8 -*-
"""Painel do assistente de correção: a primeira aba do arquivo aberto.

É um painel, não uma grade: a **linha de passos** no topo (um círculo por
etapa, ligados por um trilho), os números do arquivo em cartões, as tarefas
da etapa — cada uma com o botão que a resolve — e, no rodapé, a **linha de
contexto**, sempre à vista: o que foi pulado, com o motivo, e o que falta.

Etapa adiante fica bloqueada até a anterior estar concluída ou **pulada com
motivo**: ninguém passa por cima de uma etapa sem dizer que está passando.

O painel só apresenta. Quem decide as etapas é `dominio/assistente.py`; quem
diagnostica, executa e guarda o pulo é a janela, por três funções recebidas:
`montar(rediagnosticar)`, `acionar(acao)` e `pular(etapa, motivo)`.
"""

from html import escape

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

from sped_tables.dominio import assistente as ass
from sped_tables.interface import tema, tema_tokens as megui
from sped_tables.interface.comum import definir_papel

E = megui.ESPACO

# o estado vai no sinal e no texto, não só na cor ("" = o número da etapa)
SINAL_ETAPA = {ass.CONCLUIDO: "✓", ass.PARCIAL: "", ass.NAO_FEITO: "",
               ass.PULADO: "»"}
NOME_ESTADO = {ass.CONCLUIDO: "concluída", ass.PARCIAL: "parcial",
               ass.NAO_FEITO: "não feita", ass.PULADO: "pulada"}
PAPEL_ESTADO = {ass.CONCLUIDO: "ok", ass.PARCIAL: "aviso",
                ass.NAO_FEITO: "dica", ass.PULADO: "pulado"}
SINAL_TAREFA = {ass.FEITA: ("✔", "ok"), ass.PENDENTE: ("●", "erro"),
                ass.OPCIONAL: ("○", "dica"), ass.AVISO: ("⚠", "pulado")}


class LinhaDePassos(QWidget):
    """Os passos como círculos ligados por um trilho: verde concluído,
    laranja parcial, roxo pulado, vazio não feito; o passo da vez leva um
    anel, e os bloqueados ficam apagados."""

    escolhida = pyqtSignal(int)
    # medidas na escala de espaço do MegUI
    DIAMETRO = E["8"] + E["1"]
    TRILHO = E["1"]                 # espessura do trilho entre os passos
    FOLGA = E["2"]                  # do trilho ao círculo
    ANEL = E["1"]                   # do círculo ao anel do passo atual
    TOPO = E["3"] + E["meio"]       # da borda ao alto do círculo
    LINHA_TEXTO = E["4"] + E["1"]   # cada linha de texto embaixo

    def __init__(self, pai=None):
        super().__init__(pai)
        self.etapas, self.atual, self.limite = [], 0, 0
        self.setMinimumHeight(2 * E["12"] + E["4"])
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("Etapas do assistente")

    def definir(self, etapas, atual, limite):
        self.etapas, self.atual, self.limite = etapas, atual, limite
        self.update()

    def _centros(self):
        largura = self.width() / max(1, len(self.etapas))
        y = self.TOPO + self.DIAMETRO / 2
        return [QPointF(largura * (i + 0.5), y)
                for i in range(len(self.etapas))], largura

    def paintEvent(self, _evento):
        if not self.etapas:
            return
        pal = tema.atual()
        cores = {ass.CONCLUIDO: pal.ok, ass.PARCIAL: pal.warn,
                 ass.PULADO: pal.pulado}
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        centros, largura = self._centros()
        raio = self.DIAMETRO / 2
        for i in range(len(centros) - 1):
            estado = self.etapas[i].estado
            cor = cores[estado] if estado in ass.RESOLVIDAS else pal.border
            p.setPen(QPen(QColor(cor), self.TRILHO,
                          cap=Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(centros[i].x() + raio + self.FOLGA,
                               centros[i].y()),
                       QPointF(centros[i + 1].x() - raio - self.FOLGA,
                               centros[i].y()))
        normal = QFont(self.font())
        negrito = QFont(self.font())
        negrito.setBold(True)
        for i, (c, e) in enumerate(zip(centros, self.etapas)):
            cor = cores.get(e.estado)
            bloqueada = i > self.limite
            apagado = pal.ink_3 if bloqueada else pal.ink
            if cor:
                p.setBrush(QColor(cor))
                p.setPen(QPen(QColor(cor), E["meio"]))
            else:
                p.setBrush(QColor(pal.surface))
                p.setPen(QPen(QColor(pal.ink_3 if bloqueada else pal.ink_2),
                              E["meio"]))
            p.drawEllipse(c, raio, raio)
            if i == self.atual:
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(pal.accent_linha), E["meio"]))
                p.drawEllipse(c, raio + self.ANEL, raio + self.ANEL)
            p.setFont(negrito)
            p.setPen(QColor(pal.surface if cor else apagado))
            p.drawText(QRectF(c.x() - raio, c.y() - raio, self.DIAMETRO,
                              self.DIAMETRO), Qt.AlignmentFlag.AlignCenter,
                       SINAL_ETAPA[e.estado] or str(i + 1))
            topo = c.y() + raio + self.FOLGA + E["meio"]
            p.setFont(negrito if i == self.atual else normal)
            p.setPen(QColor(apagado))
            p.drawText(QRectF(c.x() - largura / 2, topo, largura,
                              self.LINHA_TEXTO),
                       Qt.AlignmentFlag.AlignHCenter
                       | Qt.AlignmentFlag.AlignTop, e.nome)
            p.setFont(normal)
            p.setPen(QColor(pal.ink_3 if bloqueada else cor or pal.ink_2))
            p.drawText(QRectF(c.x() - largura / 2, topo + self.LINHA_TEXTO,
                              largura, self.LINHA_TEXTO),
                       Qt.AlignmentFlag.AlignHCenter
                       | Qt.AlignmentFlag.AlignTop,
                       "bloqueada" if bloqueada else NOME_ESTADO[e.estado])
        p.end()

    def mousePressEvent(self, evento):
        if self.etapas:
            _centros, largura = self._centros()
            self.escolhida.emit(int(evento.position().x() // largura))

    def keyPressEvent(self, evento):
        passo = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1}.get(evento.key())
        if passo is None:
            return super().keyPressEvent(evento)
        self.escolhida.emit(self.atual + passo)


class DialogoPular(QDialog):
    """Pular etapa é decisão: pede o motivo e não tem botão padrão — Enter
    não pula nada."""

    def __init__(self, etapa, pai=None):
        super().__init__(pai)
        self.setWindowTitle("Pular a etapa %s" % etapa.nome)
        lay = QVBoxLayout(self)
        texto = QLabel(
            "<b>Você vai pular a etapa %s.</b><br><br>%d tarefa(s) "
            "pendente(s) dela ficam sem fazer, e o arquivo será gerado sem "
            "elas. O motivo fica registrado e aparece na linha de contexto "
            "e na geração do arquivo. O pulo pode ser desfeito depois."
            % (escape(etapa.nome), len(etapa.pendentes)))
        texto.setWordWrap(True)
        lay.addWidget(texto)
        lay.addWidget(QLabel("Motivo:"))
        self.motivo = QLineEdit()
        self.motivo.setPlaceholderText(
            "Ex.: o cliente não enviou os XMLs do período")
        lay.addWidget(self.motivo)
        botoes = QHBoxLayout()
        botoes.addStretch(1)
        self.b_pular = QPushButton("Pular etapa")
        cancelar = QPushButton("Cancelar")
        for b in (self.b_pular, cancelar):
            b.setAutoDefault(False)
            b.setDefault(False)
            botoes.addWidget(b)
        lay.addLayout(botoes)
        self.b_pular.setEnabled(False)
        self.motivo.textChanged.connect(
            lambda t: self.b_pular.setEnabled(bool(t.strip())))
        self.b_pular.clicked.connect(self.accept)
        cancelar.clicked.connect(self.reject)
        self.resize(480, self.sizeHint().height())


def _cartao():
    quadro = QFrame()
    quadro.setProperty("role", "cartao")
    return quadro


class PainelAssistente(QWidget):
    CARTOES = (("problemas", "problemas no arquivo"),
               ("pendentes", "tarefas pendentes"),
               ("etapas", "etapas resolvidas"),
               ("versao", "versão do arquivo"))

    def __init__(self, montar, acionar, pular, pai=None):
        super().__init__(pai)
        # quem mais mostra o estado (a faixa da tela das ferramentas)
        self.ao_atualizar = None
        self._montar, self._acionar, self._pular = montar, acionar, pular
        self.etapas, self.resumo = [], {}
        self.atual = 0
        self.botoes = {}              # ação da tarefa -> botão (etapa à vista)
        self._avisos_abertos = False  # "Conferir (opcional)" começa recolhido
        self.b_avisos = self.cx_avisos = None
        self._rediagnosticar = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(E["4"], E["4"], E["4"], E["3"])
        lay.setSpacing(E["3"])

        self.cabecalho = QLabel("Conferindo o arquivo…")
        definir_papel(self.cabecalho, "tituloInicial")
        lay.addWidget(self.cabecalho)

        self.linha = LinhaDePassos()
        self.linha.escolhida.connect(self.ir)
        lay.addWidget(self.linha)
        self.aviso = QLabel("")
        self.aviso.setWordWrap(True)
        definir_papel(self.aviso, "aviso")
        self.aviso.hide()
        lay.addWidget(self.aviso)

        faixa = QHBoxLayout()
        faixa.setSpacing(E["3"])
        self.cartoes = {}
        for chave, legenda in self.CARTOES:
            quadro = _cartao()
            interno = QVBoxLayout(quadro)
            numero = QLabel("—")
            definir_papel(numero, "tituloInicial")
            texto = QLabel(legenda)
            definir_papel(texto, "dica")
            interno.addWidget(numero)
            interno.addWidget(texto)
            self.cartoes[chave] = (numero, texto)
            faixa.addWidget(quadro, 1)
        lay.addLayout(faixa)

        self.titulo = QLabel("")
        self.titulo.setWordWrap(True)
        lay.addWidget(self.titulo)

        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setFrameShape(QFrame.Shape.NoFrame)
        lay.addWidget(self.area, 1)

        # a linha de contexto: sempre à vista, em qualquer etapa
        self.contexto = QLabel("")
        self.contexto.setWordWrap(True)
        lay.addWidget(self.contexto)

        rodape = QHBoxLayout()
        self.b_verificar = QPushButton("Verificar novamente")
        self.b_verificar.clicked.connect(
            lambda _c=False: self.agendar(rediagnosticar=True))
        self.b_pular = QPushButton("Pular etapa…")
        self.b_pular.clicked.connect(lambda _c=False: self._pedir_pulo())
        self.b_voltar = QPushButton("◀ Etapa anterior")
        self.b_voltar.clicked.connect(lambda _c=False: self.ir(self.atual - 1))
        self.b_avancar = QPushButton("Avançar ▶")
        self.b_avancar.setProperty("role", "accent")
        self.b_avancar.clicked.connect(
            lambda _c=False: self.ir(self.atual + 1))
        rodape.addWidget(self.b_verificar)
        rodape.addStretch(1)
        for b in (self.b_pular, self.b_voltar, self.b_avancar):
            rodape.addWidget(b)
        lay.addLayout(rodape)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(300)
        self._timer.timeout.connect(self._atualizar_agendado)

    # ------------------------------------------------------------ dados
    def agendar(self, rediagnosticar=False):
        """Atualiza daqui a pouco: várias alterações seguidas viram uma
        atualização só, e nunca no meio do clique que a pediu."""
        self._rediagnosticar = self._rediagnosticar or rediagnosticar
        self._timer.start()

    def cancelar_agenda(self):
        """Desmarca a atualização agendada e a devolve, para o painel que
        entra no lugar deste fazê-la: None (não havia) ou se rediagnostica."""
        if not self._timer.isActive():
            return None
        self._timer.stop()
        return self._rediagnosticar

    def _atualizar_agendado(self):
        re, self._rediagnosticar = self._rediagnosticar, False
        self.atualizar(rediagnosticar=re)

    def atualizar(self, rediagnosticar=False):
        try:
            resposta = self._montar(rediagnosticar)
        except Exception as exc:                            # noqa: BLE001
            # dentro de um slot do Qt a exceção derrubaria o processo
            self.contexto.setText("Falha ao verificar o arquivo: %s" % exc)
            definir_papel(self.contexto, "erro")
            return
        if resposta is None:          # ainda não conferido, ou sem arquivo
            return
        primeira = not self.etapas
        self.etapas, self.resumo = resposta
        if self.ao_atualizar is not None:
            self.ao_atualizar(self.etapas, self.resumo)
        limite = ass.limite(self.etapas)
        # a etapa em que a pessoa estava pode ter voltado a bloquear (o
        # arquivo mudou, um pulo foi desfeito): volta para a que segura
        self.atual = limite if primeira else min(self.atual, limite)
        self._mostrar()

    # ----------------------------------------------------------- etapas
    def ir(self, indice):
        """Abre a etapa, se ela não estiver bloqueada. Devolve se abriu."""
        if not self.etapas or not 0 <= indice < len(self.etapas):
            return False
        limite = ass.limite(self.etapas)
        if indice > limite:
            self.aviso.setText(
                "Etapa bloqueada: conclua as tarefas de %s ou pule a etapa "
                "(Pular etapa…), dizendo o motivo."
                % self.etapas[limite].nome)
            self.aviso.show()
            return False
        self.aviso.hide()
        self.atual = indice
        self._mostrar()
        return True

    def pular(self, motivo):
        """Pula a etapa à vista com o motivo dado (vazio desfaz o pulo) e,
        pulando, segue para a próxima."""
        motivo = (motivo or "").strip()
        self._pular(self.etapas[self.atual].id, motivo)
        self.atualizar()
        if motivo:
            self.ir(self.atual + 1)

    def _pedir_pulo(self):
        etapa = self.etapas[self.atual]
        if etapa.estado == ass.PULADO:
            self.pular("")
            return
        dlg = DialogoPular(etapa, self)
        from sped_tables.interface.aviso_embutido import executar
        if executar(dlg, self) == QDialog.DialogCode.Accepted:
            self.pular(dlg.motivo.text())

    def _mostrar(self):
        etapas, etapa = self.etapas, self.etapas[self.atual]
        limite = ass.limite(etapas)
        self.linha.definir(etapas, self.atual, limite)
        r = self.resumo
        self.cabecalho.setText("  ·  ".join(
            t for t in (r.get("nome"), r.get("periodo"), r.get("leiaute"))
            if t) or "Assistente de correção")
        resolvidas = sum(1 for e in etapas if e.estado in ass.RESOLVIDAS)
        if r.get("alterado"):
            situacao = "alterações não salvas"
        elif r.get("validada"):
            situacao = "validada no PVA"
        else:
            situacao = "salva, ainda não validada"
        valores = {
            "problemas": ("%d" % r.get("problemas", 0), "problemas no arquivo"),
            "pendentes": ("%d" % sum(len(e.pendentes) for e in etapas),
                          "tarefas pendentes"),
            "etapas": ("%d de %d" % (resolvidas, len(etapas)),
                       "etapas resolvidas"),
            "versao": ("v%s" % r["versao"] if r.get("versao") else "—",
                       situacao),
        }
        for chave, (numero, legenda) in valores.items():
            self.cartoes[chave][0].setText(numero)
            self.cartoes[chave][1].setText(legenda)

        estado = NOME_ESTADO[etapa.estado]
        if etapa.estado == ass.PULADO:
            estado += " — " + escape(etapa.motivo)
        self.titulo.setText("<b>Etapa %d de %d — %s</b>  ·  %s" % (
            self.atual + 1, len(etapas), escape(etapa.nome), estado))

        corpo = QWidget()
        lay = QVBoxLayout(corpo)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(E["2"])
        self.botoes = {}
        if not etapa.tarefas:
            vazio = QLabel("Nada a corrigir: o diagnóstico não acusou "
                           "problema nesta etapa.")
            definir_papel(vazio, "ok")
            lay.addWidget(vazio)
        cobradas = [t for t in etapa.tarefas if t.grupo != ass.GRUPO_AVISOS]
        avisos = [t for t in etapa.tarefas if t.grupo == ass.GRUPO_AVISOS]
        for t in cobradas:
            lay.addWidget(self._cartao_da_tarefa(t))
        self.b_avisos = self.cx_avisos = None
        if avisos:
            # o que o PVA não recusa: oferecido, recolhido, sem prender a
            # etapa (pedido da pessoa: o COD_GEN não é obrigatório)
            self.b_avisos = QPushButton()
            self.b_avisos.setCheckable(True)
            self.b_avisos.setChecked(self._avisos_abertos)
            self.cx_avisos = QWidget()
            lv = QVBoxLayout(self.cx_avisos)
            lv.setContentsMargins(0, 0, 0, 0)
            lv.setSpacing(lay.spacing())
            for t in avisos:
                lv.addWidget(self._cartao_da_tarefa(t))

            def alternar(aberto, b=self.b_avisos, cx=self.cx_avisos,
                         n=len(avisos)):
                self._avisos_abertos = aberto
                b.setText("%s Conferir (opcional) — %d" % (
                    "▾" if aberto else "▸", n))
                cx.setVisible(aberto)
            self.b_avisos.toggled.connect(alternar)
            alternar(self._avisos_abertos)
            linha = QHBoxLayout()
            linha.addWidget(self.b_avisos)
            linha.addStretch(1)
            lay.addLayout(linha)
            lay.addWidget(self.cx_avisos)
        lay.addStretch(1)
        self.area.setWidget(corpo)    # a área apaga o corpo anterior

        self.b_voltar.setEnabled(self.atual > 0)
        self.b_avancar.setEnabled(self.atual < limite)
        self.b_avancar.setToolTip(
            "" if self.atual < limite or self.atual == len(etapas) - 1 else
            "Conclua as tarefas desta etapa ou pule-a, dizendo o motivo.")
        if etapa.estado == ass.PULADO:
            self.b_pular.setText("Desfazer o pulo")
            self.b_pular.show()
        else:
            self.b_pular.setText("Pular etapa…")
            self.b_pular.setVisible(ass.pode_pular(etapas, self.atual))

        self.contexto.setText(ass.linha_de_contexto(etapas))
        definir_papel(self.contexto,
                      "pulado" if ass.puladas(etapas) else
                      "aviso" if ass.faltam(etapas) else "ok")

    def _cartao_da_tarefa(self, t):
        quadro = _cartao()
        linha = QHBoxLayout(quadro)
        sinal, papel = SINAL_TAREFA[t.estado]
        marca = QLabel(sinal)
        definir_papel(marca, papel)
        linha.addWidget(marca)
        textos = QVBoxLayout()
        textos.addWidget(QLabel("<b>%s</b>" % escape(t.titulo)))
        detalhe = QLabel(t.detalhe)
        detalhe.setWordWrap(True)
        definir_papel(detalhe, "dica")
        textos.addWidget(detalhe)
        linha.addLayout(textos, 1)
        if t.acao:
            b = QPushButton(t.botao)
            if t.estado == ass.PENDENTE:
                b.setProperty("role", "accent")
            b.clicked.connect(lambda _c=False, a=t.acao: self._clicar(a))
            linha.addWidget(b)
            self.botoes[t.acao] = b
        return quadro

    def _clicar(self, acao):
        self._acionar(acao)
        self.agendar()

    def showEvent(self, evento):
        # voltou a ser a aba da vez: XMLs e versão validada podem ter
        # mudado por fora (sem refazer o diagnóstico, que é o que pesa)
        if self.etapas:
            self.agendar()
        super().showEvent(evento)
