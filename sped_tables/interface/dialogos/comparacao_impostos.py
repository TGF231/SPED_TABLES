# -*- coding: utf-8 -*-
"""As telas de *Comparar (SPED ICMS ↔ SPED PIS/COFINS)*: as diferenças entre
o SPED ICMS/IPI e o SPED PIS/COFINS do mesmo mês, com a direção de cada
correção, e a prévia do que vai para o outro arquivo
(`dominio/comparacao_impostos.py`). A tela só apresenta.
"""

from PyQt6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout,
)

from sped_tables.dominio import comparacao_impostos as ci
from sped_tables.interface.comum import definir_papel

TITULO = "Comparar (SPED ICMS ↔ SPED PIS/COFINS)"
NOMES = {"ICMS": "ICMS/IPI", "CONTRIB": "PIS/COFINS"}
SECOES = (("Notas", ("notas",)), ("Itens", ("itens",)),
          ("Cadastros", ("0200", "0150")), ("NFC-e", ("nfce",)))
SITUACAO = {
    "diferenca": "Diferente",
    "so_icms": "Só no SPED ICMS/IPI",
    "so_contrib": "Só no SPED PIS/COFINS",
    "a_conferir": "Entrada só no ICMS/IPI: a conferir (pode não ter "
                  "crédito)",
    "esperado": "Esperado: o ICMS/IPI não leva os itens da saída própria",
    "nao_comparavel": "Não comparável: o PIS/COFINS traz a NFC-e "
                      "consolidada",
}
NAO = "Não corrigir"
PARA_CONTRIB = "ICMS/IPI → PIS/COFINS"
PARA_ICMS = "PIS/COFINS → ICMS/IPI"
CAMPO_CADASTRO = {"0200": "Produto", "0150": "Participante"}


def _texto_chave(d):
    if d.secao == "itens":
        return d.chave[0], d.chave[1]
    if d.secao in CAMPO_CADASTRO:
        return "%s %s" % (CAMPO_CADASTRO[d.secao], d.chave), ""
    return str(d.chave), ""


class DialogoComparacaoImpostos(QDialog):
    """As diferenças por seção. `pode_levar` diz se o outro arquivo pode ser
    gravado (está no acervo); sem isso só se corrige o arquivo aberto."""

    def __init__(self, pai, layout_aberto, diferencas, nome_outro,
                 pode_levar):
        super().__init__(pai)
        self.setWindowTitle(TITULO)
        self.resize(1100, 600)
        self.layout_aberto = layout_aberto
        self.diferencas = diferencas
        self._combos = []                   # (Diferenca, QComboBox)
        lay = QVBoxLayout(self)
        topo = QLabel(
            "Comparado com %s. A direção sugerida sai do histórico: o lado "
            "que corrigiu o campo num salvamento. Sem esse sinal, escolha."
            % nome_outro)
        topo.setWordWrap(True)
        definir_papel(topo, "dica")
        lay.addWidget(topo)
        self.abas = QTabWidget()
        lay.addWidget(self.abas)
        for rotulo, secoes in SECOES:
            linhas = [d for d in diferencas if d.secao in secoes]
            self.abas.addTab(self._tabela(linhas, pode_levar),
                             "%s (%d)" % (rotulo, len(linhas)))
        if not diferencas:
            vazio = QLabel("Os dois arquivos concordam em tudo o que têm em "
                           "comum.")
            definir_papel(vazio, "ok")
            lay.addWidget(vazio)
        botoes = QHBoxLayout()
        botoes.addStretch()
        self.b_ok = QPushButton("Corrigir as linhas escolhidas")
        self.b_ok.setProperty("role", "accent")
        self.b_ok.clicked.connect(self.accept)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.reject)
        botoes.addWidget(fechar)
        botoes.addWidget(self.b_ok)
        lay.addLayout(botoes)
        self.b_ok.setEnabled(any(d.tipo == "diferenca" and d.secao != "nfce"
                                 for d in diferencas))

    def _opcoes(self, pode_levar):
        """As direções possíveis: sem poder gravar o outro arquivo, só a
        que corrige o aberto."""
        para_aberto = PARA_ICMS if self.layout_aberto == "ICMS" \
            else PARA_CONTRIB
        if not pode_levar:
            return [NAO, para_aberto]
        return [NAO, PARA_CONTRIB, PARA_ICMS]

    def _tabela(self, linhas, pode_levar):
        t = QTableWidget(len(linhas), 7)
        t.setHorizontalHeaderLabels(["Nota / cadastro", "Item", "Campo",
                                     "SPED ICMS/IPI", "SPED PIS/COFINS",
                                     "Situação", "Corrigir"])
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.verticalHeader().setVisible(False)
        opcoes = self._opcoes(pode_levar)
        for i, d in enumerate(linhas):
            chave, item = _texto_chave(d)
            for col, v in enumerate((chave, item, d.campo, d.icms, d.contrib,
                                     SITUACAO[d.tipo])):
                t.setItem(i, col, QTableWidgetItem(v))
            if d.tipo != "diferenca" or d.secao == "nfce":
                continue
            cb = QComboBox()
            cb.addItems(opcoes)
            sugerida = {"icms→contrib": PARA_CONTRIB,
                        "contrib→icms": PARA_ICMS}.get(d.direcao)
            if sugerida in opcoes:
                cb.setCurrentText(sugerida)
            t.setCellWidget(i, 6, cb)
            self._combos.append((d, cb))
        t.resizeColumnsToContents()
        return t

    def escolhidas(self):
        """`[(Mudanca, destino)]`, destino "aberto" ou "outro"."""
        out = []
        for d, cb in self._combos:
            escolha = cb.currentText()
            if escolha == NAO:
                continue
            para_contrib = escolha == PARA_CONTRIB
            de, para = (d.contrib, d.icms) if para_contrib \
                else (d.icms, d.contrib)
            destino_layout = "CONTRIB" if para_contrib else "ICMS"
            destino = "aberto" if destino_layout == self.layout_aberto \
                else "outro"
            out.append((ci.Mudanca(d.secao, d.chave, d.campo, de, para),
                        destino))
        return out


def linha_mudanca(m):
    chave = "%s item %s" % m.chave if m.secao == "itens" else str(m.chave)
    return "%s — %s: %s → %s" % (chave, m.campo, m.de or "vazio",
                                 m.para or "vazio")


class DialogoLevarCorrecoes(QDialog):
    """A prévia do que vai para `nome_destino`: o que muda, o que já está e
    os conflitos, cada um com o motivo."""

    def __init__(self, pai, aplicacao, nome_destino, explicacao):
        super().__init__(pai)
        self.setWindowTitle("Levar as correções ao %s" % nome_destino)
        self.resize(820, 480)
        lay = QVBoxLayout(self)
        topo = QLabel(explicacao)
        topo.setWordWrap(True)
        lay.addWidget(topo)
        texto = []
        if aplicacao.aplicadas:
            texto.append("Vão para o %s (%d):" % (nome_destino,
                                                  len(aplicacao.aplicadas)))
            texto += ["  " + linha_mudanca(m) for m in aplicacao.aplicadas]
        if aplicacao.ja_estavam:
            texto.append("Já estão assim (%d):" % len(aplicacao.ja_estavam))
            texto += ["  " + linha_mudanca(m) for m in aplicacao.ja_estavam]
        if aplicacao.conflitos:
            texto.append("Ficam de fora — conflito (%d):"
                         % len(aplicacao.conflitos))
            texto += ["  %s — %s" % (linha_mudanca(m), motivo)
                      for m, motivo in aplicacao.conflitos]
        self.lista = QLabel("\n".join(texto))
        self.lista.setWordWrap(True)
        definir_papel(self.lista, "mono")
        lay.addWidget(self.lista, 1)
        botoes = QHBoxLayout()
        botoes.addStretch()
        nao = QPushButton("Agora não")
        nao.clicked.connect(self.reject)
        self.b_ok = QPushButton("Levar ao %s" % nome_destino)
        self.b_ok.setProperty("role", "accent")
        self.b_ok.clicked.connect(self.accept)
        self.b_ok.setEnabled(bool(aplicacao.aplicadas))
        botoes.addWidget(nao)
        botoes.addWidget(self.b_ok)
        lay.addLayout(botoes)
