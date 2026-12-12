# -*- coding: utf-8 -*-
"""Paleta e folha de estilo (QSS) do SPED Tables.

Os valores vêm do tema **MegUI** (`tema_tokens.py`, GERADO pelo gerador do
MegUI a partir do `megui.tokens.json` — não editar à mão): as cores dos dois
temas, a tipografia, a escala de espaço, as densidades, o raio, as medidas
de layout e o movimento. O gerador recusa paleta que reprove em contraste:
cada tinta (`ink`, `ink_2`, `ink_3`) passa 4,5:1 sobre todo fundo,
`accent_linha` passa 3:1 sobre `surface` e `on_accent`, 4,5:1 sobre
`accent`. Valor que falte vai para o JSON do MegUI, não para cá.

O que o MegUI ainda não declara e o programa precisa fica em `_EXTENSAO`,
nominalmente, até entrar no JSON: o limite de campo, o acento como texto, o
texto sobre o erro e o fundo de campo com erro, e o `produto` (nome do
produto no topo das grades C170).

O uso de cada token é um contrato:

* limite de campo é `field_border` (>= 3:1), nunca `border_2`, que é
  decorativo — mas o campo de uma linha só o mostra no hover: em repouso
  ele é um preenchimento (`surface_2`), como no Figma UI3 (1.1.0-dev.25,
  decisão da pessoa, que aceitou perder o contorno em repouso);
* foco, seleção e caixa marcada são marcados com `accent_linha`: no tema
  escuro o `accent` é um preenchimento (botão, caixa marcada) e quase some
  como linha contra o fundo;
* aba ativa é uma pílula: fundo `border` + peso 700, sem linha de acento;
* botão secundário é só contorno; o preenchimento é da ação primária;
* seleção tem **dois** sinais: o fundo `accent_soft` e a linha de acento —
  o fundo sozinho tem contraste ~1,2:1 e não basta;
* acento e erro são dois vermelhos: erro vai sempre com ícone e texto;
* só os pesos 400 e 700; nenhuma animação decorativa.

O que este aplicativo tem de próprio é ser lido em **grades**: a linha
divisória precisa ser discreta para não competir com o número, e visível o
bastante para o olho não pular de coluna.

As cores dos relatórios (divergência, conferido, aviso) vêm daqui — nunca
literais no código da GUI —, senão o tema escuro as deixaria ilegíveis.

O template é um `string.Template` (`$bg`, `$accent`…) em vez de f-string,
para que as chaves do QSS não precisem ser dobradas.
"""

import os
from dataclasses import dataclass
from string import Template

from sped_tables.interface import tema_tokens as megui

# ------------------------------------------------------------------ fontes
# As famílias do MegUI; sem elas instaladas, as do Windows.
FONT_UI = megui.FONT_UI.replace(", sans-serif", ', "Segoe UI", sans-serif')
FONT_MONO = megui.FONT_MONO.replace(
    ", monospace", ', "Cascadia Mono", "Consolas", monospace')


@dataclass(frozen=True)
class Paleta:
    nome: str
    bg: str               # fundo da janela
    surface: str          # painéis, campos e fundo das grades
    surface_2: str        # faixas, cabeçalhos, barra de título e rodapé
    sunken: str           # fundo de listas e campos rebaixados
    linha_alt: str        # linha alternada da grade (decorativo)
    somente_leitura: str  # célula derivada, não editável
    ink: str              # texto principal
    ink_2: str            # texto secundário
    ink_3: str            # desabilitado, placeholder (passa 4,5:1 no MegUI)
    border: str           # linha de grade e divisórias
    border_2: str         # contorno decorativo; NÃO é limite de campo
    field_border: str     # limite de campo/controle (>= 3:1)
    accent: str           # preenchimento: ação primária, caixa marcada
    accent_hover: str     # hover do acento (texto branco por cima)
    accent_linha: str     # marca de acento: foco, aba ativa, seleção (>= 3:1)
    accent_soft: str      # fundo de seleção (sempre com a linha de acento)
    on_accent: str        # texto sobre o acento
    accent_text: str      # acento como texto ou link (>= 4,5:1)
    focus: str            # borda de foco: é a accent_linha
    ok: str               # confere / sem divergência
    warn: str             # atenção / sem regra cadastrada
    bad: str              # divergência / erro
    on_bad: str           # texto sobre bad
    bad_soft: str         # fundo de campo com erro
    info: str             # chave estrutural (coluna REG), links neutros
    inverse_surface: str  # fundo de tooltip
    on_inverse_surface: str
    produto: str          # nome do produto no topo das grades C170
    pulado: str           # etapa pulada do assistente (roxo)


# O que o MegUI ainda não declara (ver o topo): candidatos ao JSON.
_EXTENSAO = {
    "claro": dict(field_border="#748AA0", accent_text="#7D0E0E",
                  on_bad="#FFFFFF", bad_soft="#FCE8E6", produto="#2E7D32", pulado="#6A1B9A"),
    "escuro": dict(field_border="#5F768E", accent_text="#E0716D",
                   on_bad="#1A0505", bad_soft="#3A1414", produto="#86EFAC", pulado="#CE93D8"),
}


def _de_megui(m):
    return Paleta(
        nome=m.nome, bg=m.bg, surface=m.surface, surface_2=m.surface2,
        sunken=m.sunken, linha_alt=m.linha_alt,
        somente_leitura=m.somente_leitura, ink=m.ink, ink_2=m.ink2,
        ink_3=m.ink3, border=m.border, border_2=m.border2,
        accent=m.accent, accent_hover=m.accent_hover,
        accent_linha=m.accent_linha, accent_soft=m.accent_soft,
        on_accent=m.on_accent, focus=m.accent_linha, ok=m.ok, warn=m.warn,
        bad=m.bad, info=m.info, inverse_surface=m.ink,
        on_inverse_surface=m.surface, **_EXTENSAO[m.nome])


# MegUI 2.0: cartão 12, campo 8, marca pequena 6 (`RAIO`) e pílula no que
# se clica (raio = metade da altura, calculado com a densidade)
RAIO_CARTAO = megui.RAIOS["cartao"]
RAIO_CAMPO = megui.RAIOS["campo"]

CLARO = _de_megui(megui.CLARO)
ESCURO = _de_megui(megui.ESCURO)

# ------------------------------------------------------------- densidade
# Numa tela apertada, alguns pixels de padding a menos por célula valem uma
# coluna inteira a mais visível numa grade de SPED. A densidade do MegUI mexe
# no espaçamento (multiplicador) e na altura dos controles; corpo de fonte,
# cor e borda seguem iguais nas duas. Pares (y, x) em chaves da escala de
# espaço.
DENSIDADES = megui.DENSIDADES
_PADDINGS = {"celula": ("meio", "1"), "cabecalho": ("1", "2"),
             "aba": ("1", "3"), "botao": ("1", "3"), "campo": ("1", "2")}
_densidade = "normal"
_ativa = CLARO


def definir_densidade(nome):
    """'normal' ou 'compacta'. Devolve a densidade ativa."""
    global _densidade
    if nome in DENSIDADES:
        _densidade = nome
    return _densidade


def densidade():
    return _densidade


def atual():
    return _ativa


def definir_escuro(escuro):
    """Troca a paleta ativa e devolve a nova."""
    global _ativa
    _ativa = ESCURO if escuro else CLARO
    return _ativa


def e_escuro():
    return _ativa is ESCURO


def _esp(chave, densidade_nome):
    """Valor da escala de espaço do MegUI, pelo multiplicador da densidade."""
    k = DENSIDADES[densidade_nome]["multiplicador"]
    return max(1, round(megui.ESPACO[chave] * k))


def recuo_do_campo():
    """Distância, em px, da borda do campo ao texto: o recuo horizontal do
    QSS mais a borda de 1 px. É o que `estilo.EstiloDoPrograma` repõe no
    campo numérico, onde o Qt ignora o recuo horizontal da folha."""
    return _esp(_PADDINGS["campo"][1], _densidade) + 1


def _pad(yx, menos=0):
    y, x = yx
    return "%dpx %dpx" % (max(y - menos, 0), max(x - menos, 0))


_QSS = Template("""
QWidget {
    background: $bg;
    color: $ink;
    font-family: $font_ui;
    font-size: ${fonte}px;
}
QMainWindow, QDialog { background: $bg; }
/* subjanela com a barra própria: sem a moldura do Windows, a borda é que a
   separa da janela de trás — no limite de campo, visível nos dois temas */
QDialog[emoldurado="true"] { border: 1px solid $field_border; }

/* ------------------------------------------------- barra de título
   A janela continua nativa (ver janela_custom): a faixa só desenha. Os
   botões têm fundo próprio no hover para dar retorno de clique, já que o
   resto da barra é área de arrasto do Windows. */
QWidget#barraTitulo { background: $surface_2; }
/* na janela principal a barra de ações vem logo abaixo, no mesmo fundo, e
   é dela a divisória; na subjanela a faixa fecha em cima do conteúdo */
QWidget#barraTitulo[subjanela="true"] { border-bottom: 1px solid $border; }
QWidget#barraTitulo QLabel { background: transparent; }
QLabel[role="tituloApp"] { color: $ink; font-weight: 700; }
QLabel[role="tituloCtx"] { color: $ink; }
/* período e leiaute: pílulas, como a aba ativa (o seletor repete o da
   barra: sem o id, o "QLabel transparente" de cima ganharia) */
QWidget#barraTitulo QLabel[role="pilula"] {
    background: $border; color: $ink; border-radius: ${raio}px;
    padding: ${esp_meio}px ${esp_2}px; font-size: ${dica}px;
}
QWidget#barraTitulo QLabel[role="pilulaAviso"] {
    background: transparent; color: $warn; border: 1px solid $warn;
    border-radius: ${raio}px; padding: 1px ${esp_2}px;
    font-size: ${dica}px; font-weight: 700;
}
/* o botão ocupa a faixa inteira (alvo de clique); o fundo do hover é uma
   pílula recuada, como nos botões da barra de ações */
QWidget#barraTitulo QToolButton {
    background: transparent; color: $ink_2;
    border: none; border-radius: ${raio}px; padding: 0;
    margin: ${esp_1}px ${esp_meio}px; min-height: 0; font-size: ${corpo}px;
}
/* glifos da fonte de ícones do Windows: mesmo peso e tamanho nos três */
QWidget#barraTitulo QToolButton[iconfont="mdl2"] {
    font-family: "Segoe MDL2 Assets"; font-size: ${dica}px;
}
QWidget#barraTitulo QToolButton:hover { background: $border; color: $ink; }
QWidget#barraTitulo QToolButton#btn_fechar:hover { background: $bad; color: $on_bad; }

/* ------------------------------------------------------ barra de ações */
QToolBar {
    background: $surface_2;
    border: none;
    border-bottom: 1px solid $border;
    padding: ${esp_meio}px ${esp_1}px;
    spacing: ${esp_meio}px;
}
QToolBar::separator { background: $border_2; width: 1px; margin: ${esp_1}px ${esp_2}px; }
QToolButton {
    background: transparent;
    color: $ink_2;
    border: 1px solid transparent;
    border-radius: ${raio_pilula}px;
    padding: $pad_botao;
    min-height: ${min_controle}px;
}
QToolButton:hover { background: $border; color: $ink; }
QToolButton:pressed { background: $border_2; }
QToolButton:focus { border: 2px solid $focus; padding: $pad_botao_foco; }
QToolButton:disabled { color: $ink_3; }
/* botão que abre menu (Ferramentas): a seta é a do tema */
QToolButton[popupMode="2"] { padding-right: ${esp_6}px; }
QToolButton::menu-indicator {
    image: url("$chevron"); width: ${esp_3}px; height: ${esp_3}px;
    subcontrol-origin: padding; subcontrol-position: center right;
    right: ${esp_1}px;
}
QToolButton::menu-indicator:disabled { image: url("$chevron_off"); }
/* interruptor (painel Empresas aberto): estado, não clique que passou */
QToolBar QToolButton:checked {
    background: $accent_soft; color: $ink;
    border: 1px solid $accent_linha; font-weight: 700;
}

QMenu { background: $surface; color: $ink; border: 1px solid $border_2; padding: ${esp_1}px; }
QMenu::item { padding: ${esp_2}px ${esp_6}px ${esp_2}px ${esp_6}px; border-radius: ${raio}px; }
QMenu::indicator { width: ${esp_3}px; height: ${esp_3}px; left: ${esp_2}px; }
QMenu::indicator:checked { image: url("$check_menu"); }
QMenu::right-arrow { image: url("$seta_direita"); width: ${esp_3}px; height: ${esp_3}px; right: ${esp_1}px; }
QMenu::right-arrow:disabled { image: url("$seta_direita_off"); }
QMenu::item:selected { background: $accent_soft; color: $ink; }
QMenu::item:disabled { color: $ink_3; }
QMenu::separator { height: 1px; background: $border; margin: ${esp_1}px ${esp_2}px; }

QStatusBar {
    background: $surface_2; color: $ink_2; border-top: 1px solid $border;
    min-height: ${rodape}px; max-height: ${rodape}px;
}
QStatusBar::item { border: none; }

/* ---------------------------------------------------------------- abas */
/* Aba = rótulo solto; a ativa é uma pílula (fundo + peso 700), sem caixa
   nem linha de acento. O conteúdo começa numa divisória fina. */
QTabWidget::pane {
    background: $surface; border: none; border-top: 1px solid $border;
}
QTabBar::tab {
    background: transparent;
    color: $ink_2;
    border: 1px solid transparent;
    border-radius: ${raio_pilula}px;
    padding: $pad_aba;
    margin: ${esp_meio}px ${esp_meio}px ${esp_meio}px 0;
}
QTabBar::tab:selected { background: $border; color: $ink; font-weight: 700; }
QTabBar::tab:hover:!selected { color: $ink; background: $surface_2; }
QTabBar:focus { outline: none; }
QTabBar::tab:selected:focus { border: 2px solid $focus; padding: $pad_aba_foco; }
/* rolagem das abas que não cabem */
QTabBar::scroller { width: ${esp_6}px; }
QTabBar QToolButton {
    background: $bg; border: none; border-radius: 0; padding: 0;
    margin: 0; min-height: 0;
}
QTabBar QToolButton:hover { background: $border; }
QTabBar QToolButton::left-arrow { image: url("$seta_esquerda"); width: ${esp_3}px; height: ${esp_3}px; }
QTabBar QToolButton::right-arrow { image: url("$seta_direita"); width: ${esp_3}px; height: ${esp_3}px; }
QTabBar QToolButton::left-arrow:disabled { image: url("$seta_esquerda_off"); }
QTabBar QToolButton::right-arrow:disabled { image: url("$seta_direita_off"); }

/* -------------------------------------------------------------- grades
   Seleção = fundo suave + linha de acento em cima e embaixo da célula; numa
   linha inteira selecionada, as linhas se juntam num contorno. O texto é
   preservado em vez de fundo sólido: o valor não pode sumir. */
QTableWidget, QTableView {
    background: $surface;
    alternate-background-color: $linha_alt;
    color: $ink;
    gridline-color: $border;
    border: 1px solid $border_2;
    border-radius: ${raio}px;
    selection-background-color: $accent_soft;
    selection-color: $ink;
    outline: none;
}
QTableWidget:focus, QTableView:focus { border: 1px solid $focus; }
QTableWidget::item, QTableView::item { padding: $pad_celula; }
QTableWidget::item:selected, QTableView::item:selected {
    background: $accent_soft;
    color: $ink;
    border-top: 1px solid $accent_linha;
    border-bottom: 1px solid $accent_linha;
}
QTableWidget::item:focus, QTableView::item:focus { border: 1px solid $focus; }
QTableWidget QLineEdit, QTableView QLineEdit {
    background: $surface; border: 2px solid $focus; border-radius: 0;
    padding: 0 2px;
}

QHeaderView::section {
    background: $surface_2;
    color: $ink_2;
    border: none;
    border-right: 1px solid $border;
    border-bottom: 1px solid $border_2;
    padding: $pad_cabecalho;
    font-weight: 700;
}
QHeaderView::section:hover { background: $border; color: $ink; }
/* seta da coluna ordenada */
QHeaderView::up-arrow, QHeaderView::down-arrow {
    width: ${esp_3}px; height: ${esp_3}px;
    subcontrol-origin: padding; subcontrol-position: center right;
    right: ${esp_1}px;
}
QHeaderView::up-arrow { image: url("$seta_cima"); }
QHeaderView::down-arrow { image: url("$seta_baixo"); }
QHeaderView::section:vertical { border-right: 1px solid $border_2; font-weight: 400; }
QTableCornerButton::section {
    background: $surface_2; border: none; border-bottom: 1px solid $border_2;
}

QTreeWidget, QTreeView, QListWidget, QListView {
    background: $sunken;
    color: $ink;
    border: 1px solid $border_2;
    border-radius: ${raio}px;
    outline: none;
}
QTreeWidget:focus, QTreeView:focus, QListWidget:focus, QListView:focus {
    border: 1px solid $focus;
}
QTreeView::branch:has-children:closed { image: url("$seta_direita"); }
QTreeView::branch:has-children:open { image: url("$seta_baixo"); }
QTreeWidget::item:selected, QTreeView::item:selected,
QListWidget::item:selected, QListView::item:selected {
    background: $accent_soft; color: $ink;
    border-left: 3px solid $accent_linha;
}

/* ------------------------------------------------------------- rótulos
   Papel visual = propriedade dinâmica `role`. Trocá-la depois que o widget
   apareceu exige unpolish/polish: use comum.definir_papel. */
QLabel { background: transparent; color: $ink; }
QLabel[role="secao"] { font-weight: 700; letter-spacing: 1px; }
QLabel[role="info"] { color: $ink_2; }
QLabel[role="dica"] { color: $ink_2; }
QLabel[role="desabilitado"] { color: $ink_3; }
QLabel[role="mono"] { font-family: $font_mono; color: $ink_2; }
QLabel[role="link"] { color: $accent_text; text-decoration: underline; }
QLabel[role="ok"] { color: $ok; font-weight: bold; }
QLabel[role="aviso"] { color: $warn; font-weight: bold; }
QLabel[role="erro"] { color: $bad; font-weight: bold; }
QLabel[role="pulado"] { color: $pulado; font-weight: bold; }
QFrame[role="cartao"] {
    background: $surface; border: 1px solid $border;
    border-radius: ${raio_cartao}px;
}
/* o cabeçalho do cartão do megstation.com: número em mono, nome, texto */
QLabel[role="cartaoNum"] {
    background: transparent; color: $accent_linha;
    font-family: $font_mono; font-size: ${dica}px;
}
QLabel[role="cartaoNome"] {
    background: transparent; color: $ink;
    font-weight: 700; font-size: ${titulo}px;
}
QLabel[role="cartaoTexto"] { background: transparent; color: $ink_2; }
/* a ferramenta do Quick em cartão: o cartão que se clica; o contorno
   responde ao hover e ao foco, o nome fica no corpo em 600 */
QFrame[role="cartaoFerramenta"] {
    background: $surface; border: 1px solid $border;
    border-radius: ${raio_cartao}px;
}
QFrame[role="cartaoFerramenta"]:hover { border-color: $field_border; }
QFrame[role="cartaoFerramenta"]:focus { border: 1px solid $accent_linha; }
QFrame[role="cartaoFerramenta"] QLabel {
    font-size: ${corpo}px; font-weight: 600;
}
/* o estado vai no rótulo: pseudoestado no ancestral o Qt aplica sempre */
QFrame[role="cartaoFerramenta"] QLabel:disabled { color: $ink_3; }
/* o resultado de uma ferramenta (Quick): contorno de 2 px na cor de
   informação para não passar despercebido embaixo da tela */
QFrame[role="resultado"] {
    background: $surface_2; border: 2px solid $info;
    border-radius: ${raio_cartao}px;
}
QFrame[role="resultado"] QLabel { background: transparent; }
QLabel[role="resultadoMarca"] {
    color: $info; font-family: $font_mono; font-size: ${dica}px;
    font-weight: 700;
}
/* o QWidget pinta o fundo da janela: a caixa do campo (comum.campo) fica
   transparente para não abrir uma faixa escura no cartão */
QWidget[role="campo"] { background: transparent; }
/* rótulo em cima do campo (comum.campo): menor e mais apagado que o valor */
QLabel[role="rotuloCampo"] { color: $ink_2; font-size: ${dica}px; font-weight: 700; }
QLabel[role="subtitulo"] { color: $ink; font-size: ${titulo}px; font-weight: 700; }
QLabel[role="tituloInicial"] { color: $ink; font-size: ${destaque}px; font-weight: 700; }
QLabel[role="solte"] {
    color: $ink_2; border: 2px dashed $field_border; border-radius: ${raio}px; padding: ${esp_3}px;
}
QLabel[role="produto"] { color: $produto; font-weight: bold; padding: 0 ${esp_2}px; }

/* ------------------------------------------------------------- botões
   Botão se identifica pelo texto; a borda é decorativa (border_2). O
   secundário é só contorno: o preenchimento fica para a ação primária. */
QPushButton {
    background: transparent;
    color: $ink;
    border: 1px solid $border_2;
    border-radius: ${raio_pilula}px;
    padding: $pad_botao;
    min-height: ${min_controle}px;
}
QPushButton:hover { background: $surface_2; }
QPushButton:pressed { background: $border; }
QPushButton:focus { border: 2px solid $focus; padding: $pad_botao_foco; }
QPushButton:disabled { background: transparent; color: $ink_3; border-color: $border; }
QPushButton[role="accent"] {
    background: $accent; color: $on_accent;
    border: 1px solid $accent; font-weight: 700;
}
QPushButton[role="accent"]:hover { background: $accent_hover; border-color: $accent_hover; }
QPushButton[role="accent"]:focus { border: 2px solid $focus; }
QPushButton[role="accent"]:disabled {
    background: $border_2; border-color: $border_2; color: $ink_2;
}
/* a ação principal da tela: cheia, larga e mais alta que as outras */
QPushButton[role="primario"] {
    background: $accent; color: $on_accent; border: 1px solid $accent;
    font-weight: 700; font-size: ${titulo}px;
    border-radius: ${raio_pilula_grande}px; padding: ${esp_3}px ${esp_6}px;
}
QPushButton[role="primario"]:hover { background: $accent_hover; border-color: $accent_hover; }
QPushButton[role="primario"]:focus { border: 2px solid $focus; padding: ${esp_3_foco}px ${esp_6}px; }
QPushButton[role="primario"]:disabled {
    background: $border_2; border-color: $border_2; color: $ink_2;
}
QPushButton[role="perigo"] { background: transparent; color: $bad; border: 1px solid $bad; }
QPushButton[role="perigo"]:hover { background: $bad; color: $on_bad; }
/* mês do acervo, na tela inicial: uma ficha por período. O estado vai na
   cor, na marca do texto e na dica */
QPushButton[role="mes"] {
    padding: ${esp_meio}px ${esp_2}px; min-height: 0; font-size: ${dica}px;
    border: 1px solid $border; color: $ink_3;
}
QPushButton[role="mes"][estado="completo"] { color: $ok; border-color: $ok; font-weight: 700; }
QPushButton[role="mes"][estado="icms"] { color: $info; border-color: $info; font-weight: 700; }
QPushButton[role="mes"][estado="contrib"] { color: $warn; border-color: $warn; font-weight: 700; }
QPushButton[role="mes"]:hover { background: $surface_2; }
/* botão dentro de célula (setCellWidget): cabe na altura da linha, com
   folga em volta, em vez de ocupar a célula inteira com o padding normal */
QAbstractItemView QPushButton {
    padding: 0 ${esp_2}px; margin: ${esp_meio}px ${esp_1}px; min-height: 0;
    border-radius: ${raio}px; font-size: ${fonte_celula}px;
}
QAbstractItemView QPushButton:focus { padding: 0 ${esp_2_foco}px; }

/* ------------------------------------------------------------- campos
   Campo de uma linha = preenchimento (surface_2), sem contorno em repouso;
   o contorno field_border (>= 3:1) aparece no hover e o de foco, no foco.
   Desabilitado é o inverso: sem preenchimento, só um contorno fraco.
   O campo de várias linhas e a caixa de marcar mantêm o contorno: sem ele
   não se vê onde começam. Campo com erro: propriedade erro="true" +
   mensagem com ícone ao lado (comum.marcar_erro), nunca só a cor. */
QLineEdit, QSpinBox, QDoubleSpinBox, QDateEdit, QDateTimeEdit,
QPlainTextEdit, QTextEdit {
    background: $surface_2;
    color: $ink;
    border: 1px solid transparent;
    border-radius: ${raio_campo}px;
    padding: $pad_campo;
    min-height: ${min_controle}px;
    selection-background-color: $accent_soft;
    selection-color: $ink;
}
QPlainTextEdit, QTextEdit { background: $sunken; border-color: $field_border; }
QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QDateEdit:hover,
QDateTimeEdit:hover, QComboBox:hover { border-color: $field_border; }
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus,
QDateTimeEdit:focus, QPlainTextEdit:focus, QTextEdit:focus {
    border: 2px solid $focus; padding: $pad_campo_foco;
}
QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QDateEdit:disabled {
    background: transparent; color: $ink_3; border-color: $border;
}
QLineEdit[mono="true"] { font-family: $font_mono; }
/* setas do campo numérico e de data: dois botões sem moldura, à direita */
QSpinBox::up-button, QDoubleSpinBox::up-button, QDateEdit::up-button,
QDateTimeEdit::up-button {
    subcontrol-origin: border; subcontrol-position: top right;
    width: ${esp_6}px; border: none; background: transparent;
    border-top-right-radius: ${raio_campo}px;
}
QSpinBox::down-button, QDoubleSpinBox::down-button, QDateEdit::down-button,
QDateTimeEdit::down-button {
    subcontrol-origin: border; subcontrol-position: bottom right;
    width: ${esp_6}px; border: none; background: transparent;
    border-bottom-right-radius: ${raio_campo}px;
}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QDateEdit::up-button:hover, QDateTimeEdit::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover,
QDateEdit::down-button:hover, QDateTimeEdit::down-button:hover {
    background: $border;
}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow, QDateEdit::up-arrow,
QDateTimeEdit::up-arrow {
    image: url("$seta_cima"); width: ${esp_2}px; height: ${esp_2}px;
}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow, QDateEdit::down-arrow,
QDateTimeEdit::down-arrow {
    image: url("$seta_baixo"); width: ${esp_2}px; height: ${esp_2}px;
}
QSpinBox::up-arrow:disabled, QSpinBox::up-arrow:off,
QDoubleSpinBox::up-arrow:disabled, QDoubleSpinBox::up-arrow:off,
QDateEdit::up-arrow:disabled, QDateEdit::up-arrow:off {
    image: url("$seta_cima_off");
}
QSpinBox::down-arrow:disabled, QSpinBox::down-arrow:off,
QDoubleSpinBox::down-arrow:disabled, QDoubleSpinBox::down-arrow:off,
QDateEdit::down-arrow:disabled, QDateEdit::down-arrow:off {
    image: url("$seta_baixo_off");
}
QLineEdit[erro="true"], QSpinBox[erro="true"], QDoubleSpinBox[erro="true"],
QDateEdit[erro="true"], QComboBox[erro="true"], QPlainTextEdit[erro="true"] {
    border: 2px solid $bad; background: $bad_soft; padding: $pad_campo_foco;
}

QComboBox {
    background: $surface_2;
    color: $ink;
    border: 1px solid transparent;
    border-radius: ${raio_campo}px;
    padding: $pad_campo;
    min-height: ${min_controle}px;
}
QComboBox:focus { border: 2px solid $focus; padding: $pad_campo_foco; }
QComboBox:disabled { background: transparent; color: $ink_3; border-color: $border; }
/* o QLineEdit soma 2 px próprios ao recuo; a lista de escolha, não: sem
   repô-los o texto dela começa 2 px antes do texto do campo ao lado */
QComboBox { padding-left: ${recuo_combo}px; }
QComboBox:focus { padding-left: ${recuo_combo_foco}px; }
QComboBox::drop-down, QDateEdit::drop-down, QDateTimeEdit::drop-down {
    border: none; width: ${esp_6}px;
}
QComboBox::down-arrow { image: url("$chevron"); width: ${esp_3}px; height: ${esp_3}px; }
QComboBox::down-arrow:disabled { image: url("$chevron_off"); }
QComboBox QAbstractItemView {
    background: $surface; color: $ink; border: 1px solid $border_2;
    selection-background-color: $accent_soft; selection-color: $ink;
    outline: none; padding: ${esp_meio}px;
}

QCheckBox, QRadioButton { background: transparent; color: $ink; spacing: ${esp_2}px; }
QCheckBox:disabled, QRadioButton:disabled { color: $ink_3; }
/* a mesma caixa no QCheckBox, no item marcável de grade ou lista e no
   QGroupBox marcável; o botão de opção é a caixa redonda */
QCheckBox::indicator, QAbstractItemView::indicator, QGroupBox::indicator,
QRadioButton::indicator {
    width: ${caixa}px; height: ${caixa}px;
    border: 1px solid $field_border;
    border-radius: ${raio}px;
    background: $surface;
}
QRadioButton::indicator { border-radius: ${raio_opcao}px; }
QCheckBox::indicator:hover, QAbstractItemView::indicator:hover,
QGroupBox::indicator:hover, QRadioButton::indicator:hover {
    border-color: $accent_linha;
}
QCheckBox::indicator:focus, QRadioButton::indicator:focus {
    border: 2px solid $focus; width: ${caixa_foco}px; height: ${caixa_foco}px;
}
QCheckBox::indicator:checked, QAbstractItemView::indicator:checked,
QGroupBox::indicator:checked {
    background: $accent; border-color: $accent_linha; image: url("$check");
}
QRadioButton::indicator:checked {
    background: $accent; border-color: $accent_linha; image: url("$ponto");
}
/* parte marcada (o "Selecionar tudo" do filtro): nem vazia, nem cheia */
QCheckBox::indicator:indeterminate, QAbstractItemView::indicator:indeterminate {
    background: $accent_soft; border: 2px solid $accent_linha;
    width: ${caixa_foco}px; height: ${caixa_foco}px;
}
QListView::item { padding: ${esp_meio}px ${esp_1}px; }
QCheckBox::indicator:checked:focus, QRadioButton::indicator:checked:focus {
    border: 2px solid $focus;
}
QCheckBox::indicator:disabled, QAbstractItemView::indicator:disabled,
QGroupBox::indicator:disabled, QRadioButton::indicator:disabled {
    background: $bg; border-color: $border;
}

/* seção = cartão: fundo um tom acima da janela, cantos do cartão e o
   título por dentro, no alto à esquerda (antes ele cortava a borda) */
QGroupBox {
    background: $surface; border: 1px solid $border;
    border-radius: ${raio_cartao}px; margin-top: 0; font-weight: 700;
    padding: ${esp_8}px ${esp_2}px ${esp_2}px ${esp_2}px;
}
QGroupBox::title {
    subcontrol-origin: padding; subcontrol-position: top left;
    left: ${esp_4}px; top: ${esp_3}px; padding: 0;
    color: $ink; font-weight: 700;
}

/* -------------------------------------------------------------- barras */
QProgressBar {
    background: $surface_2; border: 1px solid $border;
    border-radius: ${raio}px; min-height: ${esp_4}px; text-align: center; color: $ink;
}
QProgressBar::chunk { background: $accent; border-radius: ${raio}px; }

QScrollBar:vertical { background: $bg; width: ${esp_3}px; margin: 0; }
QScrollBar::handle:vertical { background: $border_2; border-radius: ${raio}px; min-height: ${esp_6}px; }
QScrollBar::handle:vertical:hover { background: $ink_3; }
QScrollBar:horizontal { background: $bg; height: ${esp_3}px; margin: 0; }
QScrollBar::handle:horizontal { background: $border_2; border-radius: ${raio}px; min-width: ${esp_6}px; }
QScrollBar::handle:horizontal:hover { background: $ink_3; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

QSplitter::handle { background: $border; }
QSplitter::handle:hover { background: $accent_linha; }

QDockWidget { color: $ink; }
QDockWidget::title {
    background: $surface_2; padding: ${esp_1}px ${esp_2}px; border-bottom: 1px solid $border;
}

/* ------------------------------------------------------------ diversos */
QFrame[role="divisor"] { background: $border; max-height: 1px; border: none; }
QToolTip {
    background: $inverse_surface; color: $on_inverse_surface;
    border: none; padding: ${esp_1}px ${esp_2}px;
}
QMessageBox { background: $bg; }
QMessageBox QLabel { color: $ink; }
""")


def valores(paleta=None, densidade_nome=None):
    """Dicionário de substituição do template (útil para testes)."""
    from sped_tables.interface import icones
    p = paleta or _ativa
    nome = densidade_nome or _densidade
    tipo = megui.ESCALA_TIPO
    v = {k: getattr(p, k) for k in p.__dataclass_fields__ if k != "nome"}
    v.update(icones.caminhos(p))
    pads = {k: (_esp(y, nome), _esp(x, nome))
            for k, (y, x) in _PADDINGS.items()}
    # altura do controle (botão, campo) = conteúdo + padding + 1 px de borda
    # em cima e embaixo; o foco troca 1 px de padding por 1 px de borda
    controle = DENSIDADES[nome]["alturaControle"]
    v.update({"esp_" + k: _esp(k, nome) for k in megui.ESPACO})
    v.update(
        font_ui=FONT_UI, font_mono=FONT_MONO, fonte=tipo["corpo"]["px"],
        corpo=tipo["corpo"]["px"], dica=tipo["dica"]["px"],
        destaque=tipo["destaque"]["px"], titulo=tipo["titulo"]["px"],
        raio=megui.RAIO, raio_cartao=RAIO_CARTAO, raio_campo=RAIO_CAMPO,
        # pílula: metade da altura (o Qt não aceita 999 px como o CSS)
        raio_pilula=controle // 2,
        raio_pilula_grande=(round(tipo["titulo"]["px"] * tipo["titulo"]
                                  ["altura"]) + 2 * _esp("3", nome) + 2) // 2,
        esp_3_foco=_esp("3", nome) - 1,
        fonte_celula=tipo["dica"]["px"],
        min_controle=controle - 2 * pads["botao"][0] - 2,
        rodape=megui.LAYOUT["rodape"],
        caixa=_esp("4", "normal"), caixa_foco=_esp("4", "normal") - 2,
        # raio do botão de opção: metade da caixa com a borda de 1 px
        raio_opcao=(_esp("4", "normal") + 2) // 2,
        esp_2_foco=_esp("2", nome) - 1,
        pad_celula=_pad(pads["celula"]), pad_aba=_pad(pads["aba"]),
        pad_aba_foco=_pad(pads["aba"], 1),
        pad_cabecalho=_pad(pads["cabecalho"]),
        pad_botao=_pad(pads["botao"]), pad_botao_foco=_pad(pads["botao"], 1),
        pad_campo=_pad(pads["campo"]), pad_campo_foco=_pad(pads["campo"], 1),
        recuo_combo=pads["campo"][1] + megui.ESPACO["meio"],
        recuo_combo_foco=pads["campo"][1] + megui.ESPACO["meio"] - 1,
    )
    return v


FONTES = ("Inter-Variable-latin.ttf", "JetBrainsMono-Variable-latin.ttf")


def carregar_fontes():
    """Registra no Qt as fontes do MegUI que viajam com o programa
    (`recursos/fontes`). Chame depois do QApplication e antes da folha de
    estilo. Devolve as famílias carregadas; arquivo que falta ou o Qt não
    lê fica de fora, e vale a reserva da folha (Segoe UI, Consolas)."""
    from PyQt6.QtGui import QFontDatabase
    from sped_tables.infra import dados
    familias = []
    for nome in FONTES:
        caminho = dados.recurso(os.path.join("recursos", "fontes", nome))
        ident = QFontDatabase.addApplicationFont(caminho)
        if ident >= 0:
            familias += QFontDatabase.applicationFontFamilies(ident)
    return familias


def folha_estilo():
    """Folha de estilo completa, com os ícones desenhados em runtime."""
    return _QSS.substitute(valores())
