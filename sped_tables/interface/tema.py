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
nominalmente, até entrar no JSON: o texto sobre o erro e o fundo de campo
com erro, o `produto` (nome do produto no topo das grades C170), o roxo da
etapa pulada, o véu do aviso embutido e os dois tons da tela das
ferramentas (a caixa e o cartão dentro dela).

O uso de cada token é um contrato (MegUI 3, 1.1.0-dev.53):

* camadas por tom, sem linha de 1 px entre elas: moldura (`bg`: barra de
  título, barra de ações, faixa de abas, rodapé), painel (`surface`),
  cartão (`surface_2`: cartão, seção, grade, lista) e campo (`sunken`);
* dois raios: 8 px nos controles (botão, aba, campo) e 12 px nos cartões,
  painéis, menus e diálogos; marca pequena (caixa de marcar, etiqueta) 6 px.
  Sem pílula;
* botão é preenchido pelo texto a 14% (`tom`), sem contorno, peso 600; a
  cor cheia é só da ação primária — o único acento da tela;
* foco, seleção e caixa marcada usam `accent_linha`: no tema escuro o
  `accent` é um preenchimento e some como linha contra o fundo;
* campo é preenchimento (`sunken`) sem contorno em repouso; `border_2` no
  hover e o anel de 1 px no foco;
* aba da janela é aba de navegador (a ativa tem o tom do painel e se funde
  a ele); aba interna é aba de planilha (a ativa é uma marca de fundo);
* seleção é `accent_soft` com o texto preservado;
* acento e erro se separam por luminosidade: erro vai sempre com texto;
* três pesos (400, 600, 700); movimento só responde a uma ação — nada se
  move no hover.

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
    bg: str               # moldura: janela, barras, faixa de abas, rodapé
    surface: str          # painel: o conteúdo, a aba ativa, o diálogo
    surface_2: str        # cartão: cartão, seção, grade, lista
    sunken: str           # campo: campo, busca, lista de escolha
    linha_alt: str        # linha alternada da grade
    somente_leitura: str  # célula derivada, não editável
    ink: str              # texto principal
    ink_2: str            # texto secundário (tinta mínima para dado)
    ink_3: str            # dica, rótulo, desabilitado
    border: str           # linha de grade e divisórias
    border_2: str         # hover de campo, contorno de caixa de marcar
    accent: str           # preenchimento: só a ação primária
    accent_hover: str     # hover do acento (texto branco por cima)
    accent_linha: str     # acento como linha ou marca: foco, seleção (>= 3:1)
    accent_soft: str      # fundo de seleção
    on_accent: str        # texto sobre o acento
    ok: str               # confere / sem divergência
    warn: str             # atenção / sem regra cadastrada
    bad: str              # divergência / erro
    on_bad: str           # texto sobre bad
    bad_soft: str         # fundo de campo com erro
    info: str             # chave estrutural (coluna REG), links
    produto: str          # nome do produto no topo das grades C170
    pulado: str           # etapa pulada do assistente (roxo)
    veu: str              # fundo translúcido do aviso embutido
    caixa: str            # caixa em relevo da tela das ferramentas
    cartao_caixa: str     # cartão dentro da caixa
    bad_texto: str        # `bad`, `warn` e `ok` para texto pequeno sobre
    warn_texto: str       # `surface_2` (a faixa da validação): no claro, um
    ok_texto: str         # passo mais escuros, para 4,5 de contraste


# O que o MegUI ainda não declara (ver o topo): candidatos ao JSON.
_EXTENSAO = {
    "claro": dict(on_bad="#FFFFFF", bad_soft="#FCE8E6", produto="#2E7D32",
                  pulado="#6A1B9A", veu="rgba(30, 31, 33, 0.32)",
                  caixa="#DFE3EA", cartao_caixa="#FFFFFF",
                  bad_texto="#C3281D", warn_texto="#915806",
                  ok_texto="#137337"),
    "escuro": dict(on_bad="#1A0505", bad_soft="#3A1414", produto="#86EFAC",
                   pulado="#CE93D8", veu="rgba(1, 4, 4, 0.55)",
                   caixa="#393A40", cartao_caixa="#1D1E22",
                   bad_texto="#FF8A8A", warn_texto="#FBBF24",
                   ok_texto="#4ADE80"),
}


def _de_megui(m):
    return Paleta(
        nome=m.nome, bg=m.bg, surface=m.surface, surface_2=m.surface2,
        sunken=m.sunken, linha_alt=m.linha_alt,
        somente_leitura=m.somente_leitura, ink=m.ink, ink_2=m.ink2,
        ink_3=m.ink3, border=m.border, border_2=m.border2,
        accent=m.accent, accent_hover=m.accent_hover,
        accent_linha=m.accent_linha, accent_soft=m.accent_soft,
        on_accent=m.on_accent, ok=m.ok, warn=m.warn, bad=m.bad, info=m.info,
        **_EXTENSAO[m.nome])


# MegUI 3: 8 nos controles (`RAIO`), 12 nos cartões; a marca pequena (caixa
# de marcar, etiqueta) usa 6 — a metade do cartão, o piso dos cantos
# concêntricos
RAIO = megui.RAIO
RAIO_CARTAO = megui.RAIOS["cartao"]
RAIO_CAMPO = megui.RAIOS["campo"]
RAIO_MARCA = RAIO_CARTAO // 2
# porcentagem do texto no fundo do botão e da etiqueta (MegUI: `tomBotao`);
# hover e pressionado sobem 8 pontos, desabilitado fica em 6
TOM_BOTAO = megui.ELEVACAO["tomBotao"]


def tom(hexa, pct):
    """`hexa` com `pct`% de opacidade, em rgba() para o QSS: o fundo de
    botão e etiqueta por tom, que acompanha qualquer camada."""
    h = hexa.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "rgba(%d, %d, %d, %.2f)" % (r, g, b, pct / 100)


def mistura(fundo, tinta, pct):
    """`tinta` a `pct`% sobre `fundo`, já misturada, em hex: o tom de hover
    de um quadro (o QSS não sobrepõe rgba ao fundo do próprio widget)."""
    a = [int(fundo.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(tinta.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return "#%02X%02X%02X" % tuple(
        round(x + (y - x) * pct / 100) for x, y in zip(a, b))

CLARO = _de_megui(megui.CLARO)
ESCURO = _de_megui(megui.ESCURO)

# ------------------------------------------------------------- densidade
# Numa tela apertada, alguns pixels de padding a menos por célula valem uma
# coluna inteira a mais visível numa grade de SPED. A densidade do MegUI mexe
# no espaçamento (multiplicador) e na altura dos controles; corpo de fonte,
# cor e borda seguem iguais nas duas. Pares (y, x) em chaves da escala de
# espaço.
DENSIDADES = megui.DENSIDADES
# recuo horizontal do campo, na escala de espaço
_RECUO_CAMPO = "3"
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
    return _esp(_RECUO_CAMPO, _densidade) + 1


_QSS = Template("""
/* sem fundo na regra geral: com ele o Qt pinta todo QWidget de contêiner
   (WA_StyledBackground) e a moldura aparece por cima do painel. Quem é
   camada declara a sua: a janela, a barra, o painel, o cartão, o campo */
QWidget {
    color: $ink;
    font-family: $font_ui;
    font-size: ${fonte}px;
}
QMainWindow, QDialog, QMessageBox { background: $bg; }
/* quadro sem papel (contêiner, pilha, divisória de layout) não é camada:
   deixa ver a de baixo. Grade, lista e cartão declaram a sua adiante */
QFrame { background: transparent; }
/* ferramenta embutida (comum.abrir_janela): o diálogo vira parte do
   painel e não pinta a moldura por cima dele */
QDialog[embutido="true"] { background: transparent; }
/* subjanela com a barra própria: sem a moldura do Windows, um contorno de
   1 px a separa da janela de trás (é o que flutua) */
QDialog[emoldurado="true"] { border: 1px solid $border_2; }

/* ------------------------------------------------- barra de título
   Moldura (bg), sem divisória: o painel começa logo abaixo. A janela
   continua nativa (ver janela_custom): a faixa só desenha. */
QWidget#barraTitulo { background: $bg; }
QWidget#barraTitulo QLabel { background: transparent; }
QLabel[role="tituloApp"] { color: $ink; font-weight: 700; }
QLabel[role="tituloCtx"] { color: $ink_2; }
/* período e leiaute: etiquetas preenchidas pelo texto a 14%, em mono (o
   seletor repete o da barra: sem o id, o "QLabel transparente" ganharia) */
QWidget#barraTitulo QLabel[role="marca"] {
    background: $tom_botao; color: $ink; border: none;
    border-radius: ${raio_marca}px; padding: 0 ${esp_2}px;
    font-family: $font_mono; font-size: ${dica}px;
}
/* alteração pendente: etiqueta em warn, com texto */
QWidget#barraTitulo QLabel[role="marcaAviso"] {
    background: $tom_aviso; color: $warn; border: none;
    border-radius: ${raio_marca}px; padding: 0 ${esp_2}px;
    font-size: ${dica}px; font-weight: 700;
}
/* botões de janela: o alvo é a faixa inteira; o tom do hover fica recuado */
QWidget#barraTitulo QToolButton {
    background: transparent; color: $ink_2;
    border: none; border-radius: ${raio_marca}px; padding: 0;
    margin: ${esp_1}px ${esp_meio}px; min-height: 0; font-size: ${corpo}px;
    font-weight: 400;
}
/* glifos da fonte de ícones do Windows: mesmo peso e tamanho nos três */
QWidget#barraTitulo QToolButton[iconfont="mdl2"] {
    font-family: "Segoe MDL2 Assets"; font-size: ${dica}px;
}
QWidget#barraTitulo QToolButton:hover { background: $surface_2; color: $ink; }
QWidget#barraTitulo QToolButton#btn_fechar:hover { background: $bad; color: $on_bad; }

/* ------------------------------------------------------ barra de ações */
QToolBar {
    background: $bg; border: none;
    padding: ${esp_1}px ${esp_2}px; spacing: ${esp_meio}px;
}
QToolBar::separator { background: $border; width: 1px; margin: ${esp_2}px ${esp_1}px; }
/* na barra de ações o recuo é menor: os nomes cabem a 1024 px */
QToolBar QToolButton { padding: 0 ${esp_2}px; }
QToolButton {
    background: transparent; color: $ink;
    border: 1px solid transparent; border-radius: ${raio}px;
    padding: 0 ${esp_3}px; min-height: ${min_controle}px;
    font-weight: 600;
}
QToolButton:hover { background: $tom_botao; }
QToolButton:pressed { background: $tom_hover; }
QToolButton:focus { border-color: $accent_linha; }
QToolButton:disabled { color: $ink_3; }
/* interruptor (painel Empresas aberto): estado, não clique que passou */
QToolButton:checked { background: $accent_soft; border-color: $accent_linha; }
/* botão que abre menu (Configurações): a seta é a do tema */
QToolButton[popupMode="1"], QToolButton[popupMode="2"] { padding-right: ${esp_6}px; }
QToolButton::menu-button { border: none; width: ${menu_botao}px; }
QToolButton::menu-indicator, QToolButton::menu-arrow {
    image: url("$chevron"); width: ${seta}px; height: ${seta}px;
    subcontrol-origin: padding; subcontrol-position: center right;
    right: ${esp_2}px;
}
QToolButton::menu-indicator:disabled, QToolButton::menu-arrow:disabled { image: url("$chevron_off"); }

/* menu: flutua, cantos de cartão; o item é concêntrico (12 - 4 de folga) */
QMenu {
    background: $surface; color: $ink; border: 1px solid $border;
    border-radius: ${raio_cartao}px; padding: ${esp_1}px;
}
QMenu::item { padding: ${esp_2}px ${esp_6}px; border-radius: ${raio}px; }
QMenu::indicator { width: ${seta}px; height: ${seta}px; left: ${esp_2}px; }
QMenu::indicator:checked { image: url("$check_menu"); }
QMenu::right-arrow { image: url("$seta_direita"); width: ${seta}px; height: ${seta}px; right: ${esp_2}px; }
QMenu::right-arrow:disabled { image: url("$seta_direita_off"); }
QMenu::item:selected { background: $accent_soft; color: $ink; }
QMenu::item:disabled { color: $ink_3; }
QMenu::separator { height: 1px; background: $border; margin: ${esp_1}px ${esp_2}px; }
/* o que flutua como menu (o filtro da coluna da grade) tem a forma dele */
QFrame[role="popup"] {
    background: $surface; border: 1px solid $border;
    border-radius: ${raio_cartao}px;
}

/* rodapé: moldura, informação (nunca ação); altura mínima, nunca fixa */
QStatusBar {
    background: $bg; color: $ink_2; border: none;
    font-size: ${dica}px; min-height: ${rodape}px;
}
QStatusBar QLabel { color: $ink_2; font-size: ${dica}px; }
QStatusBar::item { border: none; }

/* ------------------------------------------------------------- painel
   Camadas por tom, sem linha: moldura (bg) > painel (surface) > cartão
   (surface_2) > campo (sunken). Cada página da pilha da janela é um
   painel; a do editor é o painel da faixa de abas. */
QStackedWidget#pilha { background: transparent; }
QStackedWidget#pilha > QWidget {
    background: $surface; border-radius: ${raio_cartao}px;
}
/* a página dos registros não é painel: o cabeçalho e a faixa de abas ficam
   na moldura, e o painel é o da aba ativa */
QStackedWidget#pilha > QWidget#pagRegistros {
    background: transparent; border-radius: 0;
}
/* a área com rolagem não é camada: a vista e o conteúdo (que o Qt pinta
   com a paleta) ficam transparentes */
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget#qt_scrollarea_viewport,
QScrollArea > QWidget > QWidget { background: transparent; }

/* ---------------------------------------------------------------- abas
   Interna (blocos, registros, abas de diálogo): aba de planilha — rótulo
   solto, a ativa é uma marca de fundo (border + peso 700). */
QTabWidget::pane { background: transparent; border: none; }
QTabBar { background: transparent; qproperty-drawBase: 0; }
QTabBar::tab {
    background: transparent; color: $ink_2;
    border: 1px solid transparent; border-radius: ${raio_marca}px;
    padding: ${esp_1}px ${esp_3}px;
    margin: ${esp_meio}px ${esp_1}px ${esp_meio}px 0;
    font-weight: 600;
}
QTabBar::tab:selected { background: $border; color: $ink; font-weight: 700; }
QTabBar::tab:hover:!selected { color: $ink; background: $tom_botao; }
QTabBar:focus { outline: none; }
QTabBar::tab:focus { border-color: $accent_linha; }
QTabBar::tab:disabled { color: $ink_3; }
/* faixa de abas da janela (role="faixaAbas"): aba de navegador na
   moldura; a ativa tem o tom do painel e se funde a ele, que tem o canto
   superior esquerdo reto */
QTabWidget[role="faixaAbas"]::pane {
    background: $surface; border: none;
    border-radius: ${raio_cartao}px; border-top-left-radius: 0;
}
QTabWidget[role="faixaAbas"] > QTabBar { background: $bg; }
QTabWidget[role="faixaAbas"] > QTabBar::tab {
    background: transparent; color: $ink_2;
    border: 1px solid transparent; border-bottom: none;
    border-top-left-radius: ${raio}px; border-top-right-radius: ${raio}px;
    border-bottom-left-radius: 0; border-bottom-right-radius: 0;
    min-height: ${aba_faixa}px; padding: 0 ${esp_4}px;
    margin: 0 ${esp_1}px 0 0; font-weight: 600;
}
QTabWidget[role="faixaAbas"] > QTabBar::tab:selected {
    background: $surface; color: $ink; font-weight: 700;
}
QTabWidget[role="faixaAbas"] > QTabBar::tab:hover:!selected {
    color: $ink; background: $tom_botao;
}
QTabWidget[role="faixaAbas"] > QTabBar::tab:focus { border-color: $accent_linha; }
/* rolagem das abas que não cabem */
QTabBar::scroller { width: ${esp_6}px; }
QTabBar QToolButton {
    background: transparent; border: none; border-radius: ${raio_marca}px;
    padding: 0; margin: 0; min-height: 0;
}
QTabBar QToolButton:hover { background: $tom_botao; }
QTabBar QToolButton::left-arrow { image: url("$seta_esquerda"); width: ${seta}px; height: ${seta}px; }
QTabBar QToolButton::right-arrow { image: url("$seta_direita"); width: ${seta}px; height: ${seta}px; }
QTabBar QToolButton::left-arrow:disabled { image: url("$seta_esquerda_off"); }
QTabBar QToolButton::right-arrow:disabled { image: url("$seta_direita_off"); }

/* -------------------------------------------------------------- grades
   A grade é a camada do cartão (surface_2), sem contorno. Seleção é o
   fundo suave com o texto preservado: o valor não pode sumir. */
QTableWidget, QTableView {
    background: $surface_2;
    alternate-background-color: $linha_alt;
    color: $ink;
    gridline-color: $border;
    border: none;
    border-radius: ${raio_cartao}px;
    selection-background-color: $accent_soft;
    selection-color: $ink;
    outline: none;
}
QTableWidget::item, QTableView::item { padding: 0 ${esp_2}px; }
QTableWidget::item:selected, QTableView::item:selected {
    background: $accent_soft; color: $ink;
}
QTableWidget::item:focus, QTableView::item:focus { border: 1px solid $accent_linha; }
QTableWidget QLineEdit, QTableView QLineEdit {
    background: $sunken; border: 1px solid $accent_linha; border-radius: 0;
    padding: 0 ${esp_2}px; min-height: 0;
}

QHeaderView { background: transparent; border: none; }
QHeaderView::section {
    background: transparent;
    color: $ink_2;
    border: none;
    border-bottom: 1px solid $border;
    /* a seta de ordenação fica sobre o recuo da direita: o Qt não soma a
       seta posicionada pelo QSS na medida da seção */
    padding: ${esp_1}px ${pad_cab_dir}px ${esp_1}px ${esp_2}px;
    font-weight: 700;
}
QHeaderView::section:hover { color: $ink; }
/* seta da coluna ordenada */
QHeaderView::up-arrow, QHeaderView::down-arrow {
    width: ${seta}px; height: ${seta}px;
    subcontrol-origin: padding; subcontrol-position: center right;
    right: ${esp_2}px;
}
QHeaderView::up-arrow { image: url("$seta_cima"); }
QHeaderView::down-arrow { image: url("$seta_baixo"); }
QHeaderView::section:vertical {
    border-bottom: none; border-right: 1px solid $border;
    padding: 0 ${esp_2}px; font-weight: 400;
}
QTableCornerButton::section { background: transparent; border: none; }

QTreeWidget, QTreeView, QListWidget, QListView {
    background: $surface_2;
    color: $ink;
    border: none;
    border-radius: ${raio_cartao}px;
    outline: none;
}
QTreeView::branch { background: transparent; }
QTreeView::branch:has-children:closed { image: url("$seta_direita"); }
QTreeView::branch:has-children:open { image: url("$seta_baixo"); }
QListView::item { padding: ${esp_meio}px ${esp_2}px; }
QTreeView::item:hover, QListView::item:hover { background: $tom_leve; }
QTreeWidget::item:selected, QTreeView::item:selected,
QListWidget::item:selected, QListView::item:selected {
    background: $accent_soft; color: $ink;
}
QTreeView::item:focus, QListView::item:focus { border: 1px solid $accent_linha; }

/* ------------------------------------------------------------- rótulos
   Papel visual = propriedade dinâmica `role`. Trocá-la depois que o widget
   apareceu exige unpolish/polish: use comum.definir_papel. */
QLabel { background: transparent; color: $ink; }
QLabel[role="secao"] { font-size: ${dica}px; font-weight: 700; letter-spacing: 1px; color: $ink_2; }
QLabel[role="info"] { color: $ink_2; }
QLabel[role="dica"] { color: $ink_3; }
/* o achado da faixa da validação: só a quantidade leva a cor */
QLabel[role="achado"] { color: $ink_2; font-size: ${dica}px; }
QLabel[role="achadoErro"] { color: $bad; font-size: ${dica}px; font-weight: 700; }
QLabel[role="achadoAviso"] { color: $warn; font-size: ${dica}px; font-weight: 700; }
QLabel[role="desabilitado"] { color: $ink_3; }
QLabel[role="mono"] { font-family: $font_mono; color: $ink; }
QLabel[role="link"] { color: $info; text-decoration: underline; }
QLabel[role="ok"] { color: $ok; font-weight: 700; }
QLabel[role="aviso"] { color: $warn; font-weight: 700; }
QLabel[role="erro"] { color: $bad; font-weight: 700; }
QLabel[role="pulado"] { color: $pulado; font-weight: 700; }
QWidget#faixaValidacao QLabel[role="erro"] { color: $bad_texto; }
QWidget#faixaValidacao QLabel[role="achadoErro"] { color: $bad_texto; }
QWidget#faixaValidacao QLabel[role="aviso"] { color: $warn_texto; }
QWidget#faixaValidacao QLabel[role="achadoAviso"] { color: $warn_texto; }
QWidget#faixaValidacao QLabel[role="ok"] { color: $ok_texto; }
/* cartão: a camada um tom acima do painel, sem contorno nem sombra */
QFrame[role="cartao"] {
    background: $surface_2; border: none;
    border-radius: ${raio_cartao}px;
}
QFrame[role="cartao"] QAbstractItemView { border: none; border-radius: 0; }
/* o cabeçalho do cartão: número em mono, nome, texto */
QLabel[role="cartaoNum"] {
    background: transparent; color: $ink_3;
    font-family: $font_mono; font-size: ${dica}px;
}
QLabel[role="cartaoNome"] {
    background: transparent; color: $ink;
    font-weight: 700; font-size: ${titulo}px;
}
QLabel[role="cartaoTexto"] { background: transparent; color: $ink_2; }
/* o cartão que se clica: o hover só troca o tom, o
   foco ganha o anel; nada se move */
QFrame[role="cartaoFerramenta"] {
    background: $surface_2; border: 1px solid transparent;
    border-radius: ${raio_cartao}px;
}
QFrame[role="cartaoFerramenta"]:hover { background: $cartao_hover; }
QFrame[role="cartaoFerramenta"]:focus { border-color: $accent_linha; }
QFrame[role="cartaoFerramenta"] QLabel {
    font-size: ${corpo}px; font-weight: 600;
}
QFrame[role="cartaoFerramenta"] QLabel[role="cartaoNomeCompacto"] {
    font-size: ${dica}px;
}
QFrame[role="cartaoFerramenta"] QLabel[role="destino"] {
    color: $ink_2; font-size: ${dica}px; font-weight: 400;
}
/* a caixa em relevo de um assunto: outro tom, sem linha; o cartão dentro
   dela tem o seu, e o foco continua sendo o anel da regra acima */
QFrame[role="caixaFerramentas"] {
    background: $fundo_caixa; border: none; border-radius: ${raio_cartao}px;
}
QFrame[role="caixaFerramentas"] QLabel[role="cartaoNum"] { color: $ink_2; }
QFrame[role="caixaFerramentas"] QFrame[role="cartaoFerramenta"] {
    background: $cartao_caixa;
}
QFrame[role="caixaFerramentas"] QFrame[role="cartaoFerramenta"]:hover {
    background: $cartao_caixa_hover;
}
/* o estado vai no rótulo: pseudoestado no ancestral o Qt aplica sempre */
QFrame[role="cartaoFerramenta"] QLabel:disabled { color: $ink_3; }
/* o aviso embutido (aviso_embutido.Caixa): o véu sobre a área de quem
   perguntou e o cartão no meio, no lugar da caixa do Windows */
QWidget#veuAviso { background: $veu; }
QFrame[role="avisoEmbutido"] {
    background: $surface; border: none;
    border-radius: ${raio_cartao}px;
}
QFrame[role="avisoEmbutido"] QLabel { background: transparent; }
/* o resultado de uma ferramenta: um tom de informação sobre o cartão, com
   a marca em texto — cor nunca sozinha */
QFrame[role="resultado"] {
    background: $resultado; border: none;
    border-radius: ${raio_cartao}px;
}
QFrame[role="resultado"] QLabel { background: transparent; }
QLabel[role="resultadoMarca"] {
    color: $info; font-family: $font_mono; font-size: ${dica}px;
    font-weight: 700;
}
/* a caixa do campo (comum.campo) é transparente: não abre faixa no cartão */
QWidget[role="campo"] { background: transparent; }
/* rótulo em cima do campo (comum.campo): menor e mais apagado que o valor */
QLabel[role="rotuloCampo"] { color: $ink_2; font-size: ${dica}px; font-weight: 700; }
QLabel[role="subtitulo"] { color: $ink; font-size: ${titulo}px; font-weight: 700; }
QLabel[role="tituloInicial"] { color: $ink; font-size: ${destaque}px; font-weight: 700; }
QLabel[role="solte"] {
    color: $ink_3; border: 1px dashed $border_2;
    border-radius: ${raio_campo}px; padding: ${esp_4}px;
}
QLabel[role="produto"] { color: $produto; font-weight: 700; padding: 0 ${esp_2}px; }

/* ------------------------------------------------------------- botões
   Botão é preenchido pelo texto a 14%, sem contorno, em peso 600; a cor
   cheia é só da ação primária. */
QPushButton {
    background: $tom_botao;
    color: $ink;
    border: 1px solid transparent;
    border-radius: ${raio}px;
    padding: 0 ${esp_3}px;
    min-height: ${min_controle}px;
    font-weight: 600;
}
QPushButton:hover, QPushButton:pressed { background: $tom_hover; }
QPushButton:checked { background: $accent_soft; border-color: $accent_linha; }
QPushButton:focus { border-color: $accent_linha; }
QPushButton:disabled { background: $tom_off; color: $ink_3; }
QPushButton::menu-indicator {
    image: url("$chevron"); width: ${seta}px; height: ${seta}px;
    subcontrol-origin: padding; subcontrol-position: center right; right: ${esp_3}px;
}
/* a ação primária (o botão padrão e o principal da tela): o único acento */
QPushButton[role="accent"], QPushButton[role="primario"] {
    background: $accent; color: $on_accent;
    padding: 0 ${esp_4}px;
}
QPushButton[role="accent"]:hover, QPushButton[role="accent"]:pressed,
QPushButton[role="primario"]:hover, QPushButton[role="primario"]:pressed {
    background: $accent_hover;
}
QPushButton[role="accent"]:disabled, QPushButton[role="primario"]:disabled {
    background: $tom_off; color: $ink_3;
}
QPushButton[role="perigo"] { background: transparent; color: $bad; border-color: $bad; }
QPushButton[role="perigo"]:hover, QPushButton[role="perigo"]:pressed {
    background: $bad; color: $on_bad;
}
QPushButton[role="perigo"]:disabled { color: $ink_3; border-color: transparent; }
/* mês do acervo, na tela inicial: uma etiqueta por período. O estado vai
   na cor, na marca do texto e na dica */
QPushButton[role="mes"] {
    padding: ${esp_meio}px ${esp_2}px; min-height: 0; font-size: ${dica}px;
    border-radius: ${raio_marca}px; color: $ink_3; font-weight: 400;
}
QPushButton[role="mes"][estado="completo"] { color: $ok; font-weight: 700; }
QPushButton[role="mes"][estado="icms"] { color: $info; font-weight: 700; }
QPushButton[role="mes"][estado="contrib"] { color: $warn; font-weight: 700; }
/* botão dentro de célula (setCellWidget): cabe na altura da linha */
QAbstractItemView QPushButton {
    padding: 0 ${esp_2}px; margin: ${esp_meio}px ${esp_1}px; min-height: 0;
    border-radius: ${raio_marca}px; font-size: ${dica}px;
}

/* ------------------------------------------------------------- campos
   Campo = preenchimento (sunken), sem contorno em repouso; border_2 no
   hover e o anel de 1 px em accent_linha no foco. Desabilitado perde o
   preenchimento e fica com um contorno fraco. Campo com erro: erro="true"
   + mensagem com ícone ao lado (comum.marcar_erro), nunca só a cor. */
QLineEdit, QComboBox, QAbstractSpinBox {
    background: $sunken;
    color: $ink;
    border: 1px solid transparent;
    border-radius: ${raio_campo}px;
    padding: 0 ${pad_campo_x}px;
    min-height: ${min_controle}px;
    selection-background-color: $accent_soft;
    selection-color: $ink;
}
QLineEdit[mono="true"], QAbstractSpinBox[mono="true"] { font-family: $font_mono; }
QLineEdit:hover, QComboBox:hover, QAbstractSpinBox:hover { border-color: $border_2; }
QLineEdit:focus, QComboBox:focus, QAbstractSpinBox:focus { border-color: $accent_linha; }
QLineEdit:disabled, QComboBox:disabled, QAbstractSpinBox:disabled {
    background: transparent; color: $ink_3; border-color: $border;
}
QLineEdit:read-only { background: $somente_leitura; }
QPlainTextEdit, QTextEdit {
    background: $sunken; color: $ink;
    border: 1px solid $border_2; border-radius: ${raio_campo}px;
    padding: ${esp_1}px ${esp_2}px;
    selection-background-color: $accent_soft; selection-color: $ink;
}
QPlainTextEdit:focus, QTextEdit:focus { border-color: $accent_linha; }
QPlainTextEdit:disabled, QTextEdit:disabled {
    background: transparent; color: $ink_3; border-color: $border;
}
QLineEdit[erro="true"], QComboBox[erro="true"], QAbstractSpinBox[erro="true"],
QPlainTextEdit[erro="true"] {
    border-color: $bad; background: $bad_soft;
}
/* subcontrole fica DENTRO do campo: recuado meio passo da borda, com raio
   concêntrico (campo - 1 - recuo); na origem `border` o hover vazava pelo
   canto arredondado */
QAbstractSpinBox { padding-right: ${pad_passo}px; }
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {
    subcontrol-origin: padding; width: ${esp_6}px; height: ${passo_alt}px;
    border: none; background: transparent; border-radius: ${passo_raio}px;
}
QAbstractSpinBox::up-button {
    subcontrol-position: top right; position: relative;
    top: ${esp_meio}px; right: ${esp_meio}px;
}
QAbstractSpinBox::down-button {
    subcontrol-position: bottom right; position: relative;
    top: -${esp_meio}px; right: ${esp_meio}px;
}
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover { background: $border; }
QAbstractSpinBox::up-arrow {
    image: url("$seta_cima"); width: ${seta_passo}px; height: ${seta_passo}px;
}
QAbstractSpinBox::down-arrow {
    image: url("$seta_baixo"); width: ${seta_passo}px; height: ${seta_passo}px;
}
QAbstractSpinBox::up-arrow:disabled, QAbstractSpinBox::up-arrow:off { image: url("$seta_cima_off"); }
QAbstractSpinBox::down-arrow:disabled, QAbstractSpinBox::down-arrow:off { image: url("$seta_baixo_off"); }
/* o QLineEdit soma 2 px próprios ao recuo; a lista de escolha, não: sem
   repô-los o texto dela começa 2 px antes do texto do campo ao lado */
QComboBox { padding-left: ${recuo_combo}px; padding-right: ${esp_8}px; }
QComboBox::drop-down, QDateEdit::drop-down, QDateTimeEdit::drop-down {
    subcontrol-origin: padding; subcontrol-position: center right;
    width: ${esp_6}px; height: ${passo_lista}px; right: ${esp_meio}px;
    border: none; border-radius: ${passo_raio}px; background: transparent;
}
QComboBox::drop-down:hover, QDateEdit::drop-down:hover,
QDateTimeEdit::drop-down:hover { background: $border; }
QComboBox::down-arrow, QDateEdit::down-arrow, QDateTimeEdit::down-arrow {
    image: url("$chevron"); width: ${seta}px; height: ${seta}px;
}
QComboBox::down-arrow:disabled, QDateEdit::down-arrow:disabled { image: url("$chevron_off"); }
QComboBox QAbstractItemView {
    background: $surface; color: $ink; border: 1px solid $border;
    border-radius: ${raio}px; padding: ${esp_1}px; outline: none;
    selection-background-color: $accent_soft; selection-color: $ink;
}

QCheckBox, QRadioButton { background: transparent; color: $ink; spacing: ${esp_2}px; }
QCheckBox:disabled, QRadioButton:disabled { color: $ink_3; }
/* a mesma caixa no QCheckBox, no item marcável de grade ou lista e no
   QGroupBox marcável; o botão de opção é a caixa redonda. Marcada, ela é
   marca (accent_linha), não ação primária */
QCheckBox::indicator, QAbstractItemView::indicator, QGroupBox::indicator,
QRadioButton::indicator {
    width: ${caixa}px; height: ${caixa}px;
    border: 1px solid $border_2;
    border-radius: ${raio_marca}px;
    background: $surface;
}
QRadioButton::indicator { border-radius: ${raio_opcao}px; }
QCheckBox::indicator:hover, QCheckBox::indicator:focus,
QAbstractItemView::indicator:hover, QGroupBox::indicator:hover,
QRadioButton::indicator:hover, QRadioButton::indicator:focus {
    border-color: $accent_linha;
}
QCheckBox::indicator:checked, QAbstractItemView::indicator:checked,
QGroupBox::indicator:checked {
    background: $accent_linha; border-color: $accent_linha; image: url("$check");
}
QRadioButton::indicator:checked {
    background: $accent_linha; border-color: $accent_linha; image: url("$ponto");
}
/* parte marcada (o "Selecionar tudo" do filtro): nem vazia, nem cheia */
QCheckBox::indicator:indeterminate, QAbstractItemView::indicator:indeterminate {
    background: $accent_soft; border-color: $accent_linha;
}
QCheckBox::indicator:disabled, QAbstractItemView::indicator:disabled,
QGroupBox::indicator:disabled, QRadioButton::indicator:disabled {
    background: transparent; border-color: $border;
}
QCheckBox::indicator:checked:disabled, QRadioButton::indicator:checked:disabled {
    background: $border_2; border-color: $border_2;
}

/* seção = cartão: a camada um tom acima, sem contorno, e o título por
   dentro, no alto à esquerda */
QGroupBox {
    background: $surface_2; border: none;
    border-radius: ${raio_cartao}px; margin-top: 0; font-weight: 700;
    padding: ${grupo_topo}px ${esp_4}px ${esp_4}px ${esp_4}px;
}
QGroupBox::title {
    subcontrol-origin: padding; subcontrol-position: top left;
    left: ${esp_4}px; top: ${esp_4}px; padding: 0;
    color: $ink; font-weight: 700; background: transparent;
}
QGroupBox QLabel, QGroupBox QCheckBox, QGroupBox QRadioButton { font-weight: 400; }

/* -------------------------------------------------------------- barras */
QProgressBar {
    background: $surface_2; border: none; border-radius: ${esp_1}px;
    min-height: ${esp_2}px; max-height: ${esp_2}px;
    text-align: center; color: transparent;
}
QProgressBar::chunk { background: $ink_2; border-radius: ${esp_1}px; }

QScrollBar:vertical { background: transparent; width: ${esp_3}px; margin: 0; }
QScrollBar::handle:vertical {
    background: $border_2; border-radius: ${esp_1}px;
    min-height: ${esp_6}px; margin: ${esp_meio}px;
}
QScrollBar:horizontal { background: transparent; height: ${esp_3}px; margin: 0; }
QScrollBar::handle:horizontal {
    background: $border_2; border-radius: ${esp_1}px;
    min-width: ${esp_6}px; margin: ${esp_meio}px;
}
QScrollBar::handle:hover { background: $ink_3; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QAbstractScrollArea::corner { background: transparent; }

QSplitter::handle { background: $border; }
QSplitter::handle:hover { background: $accent_linha; }
QSplitter::handle:horizontal { width: 1px; }
QSplitter::handle:vertical { height: 1px; }

QDockWidget { color: $ink; }
QDockWidget::title { background: $bg; padding: ${esp_1}px ${esp_2}px; }

/* ------------------------------------------------------------ diversos */
QFrame[role="divisor"] { background: $border; max-height: 1px; min-height: 1px; border: none; }
QFrame[role="divisorVertical"] { background: $border_2; max-width: 1px; min-width: 1px; border: none; }
QToolTip {
    background: $ink; color: $bg; border: none;
    border-radius: ${raio}px; padding: ${esp_1}px ${esp_2}px; font-size: ${dica}px;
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
    # altura do controle (botão, campo) = min-height + 1 px de borda em cima
    # e embaixo; o foco só troca a cor da borda, nunca a medida
    controle = DENSIDADES[nome]["alturaControle"]
    v.update({"esp_" + k: _esp(k, nome) for k in megui.ESPACO})
    seta = tipo["dica"]["px"]          # setas e marcas na altura da dica
    recuo = megui.ESPACO["meio"]       # subcontrole recuado da borda
    campo_x = _esp(_RECUO_CAMPO, nome)
    escuro = p.nome == "escuro"
    v.update(
        font_ui=FONT_UI, font_mono=FONT_MONO, fonte=tipo["corpo"]["px"],
        corpo=tipo["corpo"]["px"], dica=tipo["dica"]["px"],
        destaque=tipo["destaque"]["px"], titulo=tipo["titulo"]["px"],
        raio=RAIO, raio_cartao=RAIO_CARTAO, raio_campo=RAIO_CAMPO,
        raio_marca=RAIO_MARCA,
        tom_botao=tom(p.ink, TOM_BOTAO), tom_hover=tom(p.ink, TOM_BOTAO + 8),
        tom_off=tom(p.ink, 6), tom_leve=tom(p.ink, 8),
        tom_aviso=tom(p.warn, TOM_BOTAO),
        # hover do cartão que se clica: um passo na escala — escurece no
        # claro, clareia no escuro
        cartao_hover=mistura(p.surface_2, p.ink, 6 if escuro else 4),
        # `$caixa`, na folha, é o lado da caixa de marcar
        fundo_caixa=p.caixa,
        cartao_caixa_hover=mistura(p.cartao_caixa, p.ink,
                                   6 if escuro else 4),
        resultado=mistura(p.surface_2, p.info, 12),
        seta=seta, seta_passo=seta - 2,
        min_controle=controle - 2,
        aba_faixa=megui.LAYOUT["faixaAbas"] - 2 * _esp("1", nome),
        menu_botao=_esp("6", nome) - _esp("1", nome),
        pad_cab_dir=_esp("2", nome) + seta + _esp("1", nome),
        pad_campo_x=campo_x,
        pad_passo=_esp("6", nome) + _esp("2", nome),
        # passos do campo numérico: metade da altura útil, raio concêntrico
        passo_alt=(controle - 2 - 2 * recuo) // 2,
        passo_lista=controle - 2 - 2 * recuo,
        passo_raio=RAIO_CAMPO - 1 - recuo,
        rodape=megui.LAYOUT["rodape"],
        caixa=_esp("4", "normal"),
        # raio do botão de opção: metade da caixa com a borda de 1 px
        raio_opcao=(_esp("4", "normal") + 2) // 2,
        grupo_topo=_esp("8", nome) + _esp("2", nome),
        recuo_combo=campo_x + megui.ESPACO["meio"],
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
