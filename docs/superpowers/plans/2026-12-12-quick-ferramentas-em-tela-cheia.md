# Quick: ferramentas em cartões e em tela cheia — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A tela do Quick Support passa a ser só a grade de ferramentas,
em cartões, ocupando a tela inteira; a ferramenta aberta cobre a tela
inteira e tem um botão para voltar às ferramentas.

**Architecture:** Muda só `interface/telas/inicio_rapido.py` (o anfitrião
de ferramentas do Quick) e ganha um widget novo, `CartaoFerramenta`, com o
seu papel no QSS. O `QStackedWidget` `paginas` da tela, que hoje tem *abrir*
e *arquivo*, ganha a terceira página, *ferramenta*: o diálogo embutido vai
para ela, e a página dos cartões some enquanto ele estiver aberto. Os
cartões continuam saindo da tabela única de ações (`acoes.visiveis`,
`aparece`, `habilitada`), agrupados pelas mesmas quatro etapas.

**Tech Stack:** PyQt6, QSS do MegUI 2.0 (`interface/tema.py`,
`tema_tokens.py`), `LeiauteFluxo` (`interface/fluxo.py`).

**Spec:** o pedido da pessoa (12/12/2026), transcrito:

> Ao invés de manter os botões sempre visíveis na esquerda, e a tela da
> ferramenta sempre "reservada" na direita, manter só os botões das
> ferramentas ocupando toda a tela e mudar os formatos para parecer cards
> ao invés de pills. Quando abrir a ferramenta ela vai preencher toda a
> tela sobrepondo a home e deverá conter um botão para voltar ao menu
> principal.

## Global Constraints

- Todo texto, código, comentário e documentação em português do Brasil.
- Nenhuma cor, medida ou raio literal: tudo dos tokens (`megui.ESPACO`,
  `megui.LAYOUT`, `megui.DENSIDADES`, `tema.RAIO_CARTAO`; QSS por
  `$token`/`${valor}`). Só existe um `setStyleSheet`, o global
  (`tests/test_tema.py` reprova literal).
- Papel visual por propriedade dinâmica `role`, nunca `objectName`.
- Acento (`accent`) só na ação primária; linha de foco/seleção em
  `accent_linha`.
- Nenhuma rolagem horizontal (pedido anterior da pessoa).
- Patches direcionados; suíte inteira antes de cada commit
  (`.venv\Scripts\python -m unittest discover -s tests -t .`; a única
  falha aceita é a já existente `test_equivalencia_base…test_mesmas_tabelas`).
- SemVer: `sped_tables/version.py` → `1.1.0-dev.46`, entrada no
  `CHANGELOG.md`, `docs/DIRETRIZES_INTERFACE.md` atualizado (seção do
  Quick, hoje na linha ~274).
- Commit com o trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Decisões tomadas aqui (a pessoa revisa)

1. **"Voltar às ferramentas" fecha a ferramenta** (`reject()`), como o
   Cancelar dela. Toda ferramenta grava só no aplicar, com prévia; deixar
   ferramentas abertas "escondidas" atrás da home obrigaria uma lista de
   abertas, que ninguém pediu.
2. **Ferramenta aberta de dentro de outra** (botão de etapa seguinte do
   resultado): empilha; voltar fecha a de cima e mostra a de baixo; a home
   volta quando não sobra nenhuma.
3. **O cartão mostra só o nome da ferramenta** (o rótulo da ação, sem
   reticências), com o rótulo inteiro na dica. A tabela de ações não tem
   descrição, e escrever ~40 descrições não foi pedido.
4. **Medidas do cartão:** largura `megui.LAYOUT["painelContexto"]["min"]`
   (280), altura mínima `2 × DENSIDADES["normal"]["alturaControle"]` (72);
   o nome quebra linha dentro do cartão.
5. **A faixa do arquivo** (identificação + *Salvar*, *Fechar*, *Ver
   registros*) fica só na home; a página da ferramenta tem a sua faixa:
   *Voltar às ferramentas* + o título da ferramenta.
6. O toast de resultado continua flutuando por cima de qualquer página.

## Review Focus

- Ferramenta que se fecha sozinha ao aplicar (`accept`) → a tela volta para
  os cartões, não fica numa página vazia.
- Fechar ou trocar de arquivo com ferramenta aberta → volta para *abrir* /
  cartões, sem página de ferramenta órfã (hoje coberto por
  `test_arquivo_fechado_com_painel_aberto_nao_quebra` e
  `test_abrir_outro_arquivo_limpa_painel_e_resultado`, que mudam de
  asserção).
- Teclado: Tab chega aos cartões, Enter/Espaço abre a ferramenta; Esc na
  ferramenta volta (o `QDialog` embutido já rejeita no Esc — conferir).
- Janela estreita (≈ 600 px): os cartões refluem em uma coluna, sem barra
  horizontal e sem nome cortado.
- Tema claro e escuro: o contorno do cartão no hover e no foco aparece nos
  dois (`field_border` / `accent_linha`).

---

### Task 1: `CartaoFerramenta` e o papel no QSS

**Files:**
- Create: `sped_tables/interface/cartao_ferramenta.py`
- Modify: `sped_tables/interface/tema.py` (bloco do `QFrame[role="cartao"]`, ~l. 392)
- Test: `tests/test_cartao_ferramenta.py`

**Interfaces:**
- Produces: `class CartaoFerramenta(QFrame)` com
  `__init__(self, rotulo: str, dica: str = "", parent=None)`, sinal
  `clicado = pyqtSignal()`, atributo `lbl_nome: QLabel`, constantes de
  classe `LARGURA` (= `megui.LAYOUT["painelContexto"]["min"]`) e `ALTURA`
  (= `2 * megui.DENSIDADES["normal"]["alturaControle"]`).

- [ ] **Step 1: Escrever os testes**

```python
class TestCartaoFerramenta(unittest.TestCase):
    def setUp(self): _app()   # de tests.test_interface

    def test_papel_e_medidas(self):
        c = CartaoFerramenta("Alterar PIS/COFINS", "Alterar PIS/COFINS…")
        self.assertEqual(c.property("role"), "cartaoFerramenta")
        self.assertEqual(c.width(), CartaoFerramenta.LARGURA)
        self.assertGreaterEqual(c.minimumHeight(), CartaoFerramenta.ALTURA)
        self.assertTrue(c.lbl_nome.wordWrap())
        self.assertEqual(c.toolTip(), "Alterar PIS/COFINS…")
        self.assertEqual(c.focusPolicy(), Qt.FocusPolicy.StrongFocus)

    def test_clique_emite(self):   # QTest.mouseClick(c, LeftButton) → 1 emissão
    def test_enter_e_espaco_emitem(self):   # QTest.keyClick Return, Enter, Space → 3
    def test_desabilitado_nao_emite(self):  # setEnabled(False) + clique → 0
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `.venv\Scripts\python -m unittest tests.test_cartao_ferramenta`
Expected: ERROR, `ModuleNotFoundError: sped_tables.interface.cartao_ferramenta`

- [ ] **Step 3: Implementar `CartaoFerramenta`**

`QFrame` com `role="cartaoFerramenta"`, `setFixedWidth(LARGURA)`,
`setMinimumHeight(ALTURA)`, cursor de mão, `StrongFocus`, leiaute com as
margens do cartão (`E["4"]` em volta) e o `lbl_nome` (`role="cartaoNome"`,
`wordWrap`). `mouseReleaseEvent` com botão esquerdo dentro do `rect()` e
`keyPressEvent` com Return/Enter/Space emitem `clicado` (só se
`isEnabled()`); o resto vai para o `super()`.

QSS em `tema.py`, junto do cartão:
- `QFrame[role="cartaoFerramenta"]`: o mesmo fundo, borda e
  `${raio_cartao}` do `QFrame[role="cartao"]`;
- `:hover` → `border-color: $field_border`; `:focus` →
  `border: 1px solid $accent_linha`; `:disabled` → texto `$ink_3`.
- `QFrame[role="cartaoFerramenta"] QLabel { font-size: ${corpo}px;
  font-weight: 600; }` — nome em corpo/600, não no título de 18 px.

- [ ] **Step 4: Rodar e ver passar** — o mesmo comando; também
`tests.test_tema` (nenhum literal). Expected: OK.

- [ ] **Step 5: Commit** — `git add` dos três arquivos; mensagem
`Cartão de ferramenta do Quick (CartaoFerramenta)`.

### Task 2: A tela do Quick — cartões em tela cheia e a ferramenta por cima

**Files:**
- Modify: `sped_tables/interface/telas/inicio_rapido.py`
- Modify: `tests/test_interface.py` (~l. 584-680), `tests/test_fluxo.py`
  (`test_barra_de_rolagem_nao_cobre_os_cartoes`)
- Modify: `docs/DIRETRIZES_INTERFACE.md`, `CHANGELOG.md`, `sped_tables/version.py`, docstring do módulo
- Test: `tests/test_interface.py`

**Interfaces:**
- Consumes: `CartaoFerramenta` (Task 1).
- Produces, em `InicioRapido`:
  - `pag_ferramenta: QWidget` — terceira página de `paginas`;
  - `area_painel: QStackedWidget` — agora dentro de `pag_ferramenta`, **sem**
    `painel_vazio` (removido, e com ele `lbl_painel` e `_painel_mudou`);
  - `lbl_ferramenta: QLabel` — título da ferramenta de cima;
  - `b_voltar: QPushButton` — texto `"Voltar às ferramentas"`;
  - `botoes: dict[str, CartaoFerramenta]` — mesmo nome e chaves de hoje
    (atributo da ação); quem clicava `botoes[x].click()` passa a emitir
    `botoes[x].clicado.emit()`;
  - `voltar()` — rejeita a ferramenta de cima;
  - mantidos: `mostrar(dlg, chave)`, `recebe(dlg)`, `fechar_paineis()`,
    `resultado(...)`, `limpar_resultado()`, `rolagem_etapas`,
    `coluna_etapas`.

- [ ] **Step 1: Atualizar e escrever os testes (em `tests/test_interface.py`, classe do Quick)**

- `test_clicar_no_botao_abre_a_ferramenta_na_propria_tela`: clicar via
  `tela.botoes["act_alterar_pis_cofins"].clicado.emit()`; afirmar
  `tela.paginas.currentWidget() is tela.pag_ferramenta`,
  `dlg.parent() is tela.area_painel`, `"PIS/COFINS" in
  tela.lbl_ferramenta.text()`, nenhuma janela de topo nova; depois
  `dlg.reject()` → `tela.paginas.currentWidget() is tela.pag_arquivo`.
- novo `test_voltar_fecha_a_ferramenta_e_mostra_os_cartoes`:
  `tela.b_voltar.click()` → `"DialogoAlterarPisCofins" not in j._janelas`,
  `tela.area_painel.count() == 0`, página = `pag_arquivo`.
- novo `test_aplicar_volta_aos_cartoes`: o fluxo do
  `test_resultado_aparece_na_tela` (aplica com `dlg.accept()`) e afirma
  página = `pag_arquivo` e toast visível.
- novo `test_ferramenta_sobre_ferramenta_volta_para_a_de_baixo`: abrir
  `act_alterar_pis_cofins`, depois outra ferramenta qualquer que o modo
  Quick mostre no leiaute do `contrib_basico()` (pegar de `tela.botoes`,
  uma chave diferente); `b_voltar` → `lbl_ferramenta` volta a ser a
  primeira e a página continua `pag_ferramenta`; `b_voltar` de novo →
  `pag_arquivo`.
- novo `test_cartoes_ocupam_a_tela_sem_painel_reservado`: com arquivo
  aberto e sem ferramenta, `tela.paginas.currentWidget() is
  tela.pag_arquivo`, `not hasattr(tela, "painel_vazio")`, e todo valor de
  `tela.botoes` é `CartaoFerramenta`.
- `test_abrir_outro_arquivo_limpa_painel_e_resultado` e
  `test_arquivo_fechado_com_painel_aberto_nao_quebra`: trocar a asserção do
  `painel_vazio` por `tela.area_painel.count() == 0` e a página esperada
  (`pag_arquivo` / `pag_abrir`).
- `test_fluxo.test_barra_de_rolagem_nao_cobre_os_cartoes`: continua valendo
  (folga à direita da `coluna_etapas`).

- [ ] **Step 2: Rodar e ver falhar**

Run: `.venv\Scripts\python -m unittest tests.test_interface tests.test_fluxo`
Expected: FAIL/ERROR nos testes acima (`pag_ferramenta`, `clicado`,
`b_voltar` inexistentes).

- [ ] **Step 3: Implementar em `inicio_rapido.py`**

- `_montar_arquivo`: a faixa do arquivo como hoje e, embaixo, só a
  `rolagem_etapas` ocupando tudo (sem o `lado`/`area_painel`). Remover
  `setMinimumWidth` da rolagem e o cálculo do "maior botão" em
  `_montar_botoes` — o cartão tem largura fixa menor que a menor janela.
- `_montar_botoes`: por etapa, um cabeçalho de seção (o número `"%02d"`
  com `role="cartaoNum"` e o título com `role="cartaoNome"`, sem quadro
  em volta) e um `LeiauteFluxo(espaco=E["3"])` de `CartaoFerramenta`
  (`rotulo` sem `…`/`.`, `dica` = rótulo inteiro), cada um ligado a
  `getattr(self.janela, atributo).trigger()`. Espaço entre seções
  `E["6"]`.
- `_montar_ferramenta()` → `pag_ferramenta`: faixa com `b_voltar` (à
  esquerda, ligado a `voltar`) e `lbl_ferramenta` (`role="subtitulo"`),
  e a `area_painel` ocupando o resto; adicionada a `paginas` no
  `__init__`.
- `mostrar`: como hoje (diálogo vira widget dentro de `area_painel`), mais
  `lbl_ferramenta` com o `windowTitle()` e
  `paginas.setCurrentWidget(pag_ferramenta)`.
- `_tirar(dlg)`: remove; se `area_painel` ficou vazia, volta para
  `pag_arquivo` (ou `pag_abrir` sem documento); senão mostra a de cima e
  atualiza `lbl_ferramenta`.
- `voltar()`: `area_painel.currentWidget().reject()` se houver.
- `fechar_paineis`: rejeita todas (sem a exceção do `painel_vazio`).
- `recarregar`: com ferramenta aberta (`area_painel.count()`), não troca a
  página para `pag_arquivo` — só remonta os cartões.
- Docstring do módulo: descrever a home de cartões e a ferramenta em
  tela cheia.

- [ ] **Step 4: Rodar e ver passar**

Run: `.venv\Scripts\python -m unittest tests.test_interface tests.test_fluxo tests.test_cartao_ferramenta tests.test_tema`
Expected: OK.

- [ ] **Step 5: Conferir na tela**

Run: `.venv\Scripts\python .superpowers/ui-megui2/capturar.py 1600 920`
e `… capturar.py 640 820`; abrir `cap/quick_arquivo_*.png`.
Expected: cartões em grade ocupando a largura, sem barra horizontal, sem
nome cortado; nos 640 px, uma coluna. Capturar também uma ferramenta
aberta (acionar `act_alterar_pis_cofins` antes do `grab`) e conferir o
*Voltar às ferramentas* no alto.

- [ ] **Step 6: Documentação e versão**

`version.py` → `1.1.0-dev.46`; `CHANGELOG.md` `## [1.1.0-dev.46] —
2026-12-12`, *Alterado*: a tela do Quick (cartões em tela cheia, a
ferramenta por cima com *Voltar às ferramentas*, que fecha a ferramenta);
`docs/DIRETRIZES_INTERFACE.md`, item "No Quick Support não há subjanela
de ferramenta": trocar "painel à direita dos botões" pela página da
ferramenta em tela cheia e "botões" por cartões (`CartaoFerramenta`).

- [ ] **Step 7: Suíte inteira e commit**

Run: `.venv\Scripts\python -m unittest discover -s tests -t .`
Expected: só `test_mesmas_tabelas` falha.
Commit: `Quick: ferramentas em cartões e em tela cheia (1.1.0-dev.46)`.
