# Tela única de ferramentas e tudo embutido — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Com arquivo aberto, os três modos mostram a mesma tela de ferramentas (banners Assistente e Registros + cartões por grupo), tudo abre dentro dela, e as caixas do Windows viram avisos embutidos; só o Assistente e a planilha podem ir para janela separada.

**Architecture:** A página de cartões do Quick (`InicioRapido`) vira a `TelaFerramentas`, usada pelos três modos como anfitrião de ferramentas (`anfitriao_de_ferramentas`). `comum.perguntar`/`comum.avisar` trocam o `QMessageBox` por um aviso sobreposto ao anfitrião (laço de eventos local: a chamada continua síncrona para quem chama, e o resto da janela segue clicável). A janela separada é um contêiner de nível superior que recebe o widget do Assistente ou da planilha e o devolve ao fechar.

**Tech Stack:** Python 3.15.2, PyQt6, MegUI 2.0 (`tema_tokens.py` gerado), unittest.

**Spec:** `docs/superpowers/specs/2026-12-14-tela-unica-de-ferramentas-design.md` (Partes B e C).

## Global Constraints

- Tudo em pt-BR; sem "você"; caixa de frase.
- Nenhuma cor ou medida literal: tokens de `tema_tokens.py` (`ESPACO`, `RAIOS`, `LAYOUT`, `ELEVACAO`) ou `tema._EXTENSAO`. `tests/test_tema.py` reprova literal.
- Sombra de cartão e banner: `ELEVACAO[tema]["elevada"]` (primeira camada), via `QGraphicsDropShadowEffect`; refeita a cada troca de tema. Hover sobe `ELEVACAO["subida"]` (2 px), só com mouse.
- Banners sem a cor de acento (o acento é só da ação primária).
- Uma ação é uma linha de `acoes.ACOES`; cartões e menu *Ferramentas ▾* saem de `acoes.GRUPOS` com `aparece`/`habilitada`.
- Sem arquivo, cada modo mantém a tela atual (Quick: abrir/soltar; Companion: empresa; Full: acervo/Empresas).
- Diálogo de arquivo (abrir, salvar como, escolher pasta) continua o do Windows.
- Janela separada **só** para Assistente e planilha (Modo Tabela/Relatório).
- Patches direcionados (CRLF preservado); suíte inteira antes de cada commit; SemVer `1.1.0-dev.53` + CHANGELOG no fim; nada de dado de cliente.
- Commits só quando a pessoa pedir (combinado vigente: sem commit por ora). Os passos "Commit" abaixo ficam como pontos de parada.

## Review Focus

1. Arquivo fechado ou trocado com uma pergunta embutida aberta: a pergunta responde "cancelar" sozinha e a ação não grava no arquivo novo.
2. Duas perguntas ao mesmo tempo (uma ferramenta pergunta e o fechar da janela pergunta): cada uma cobre só a sua área e as duas respondem.
3. Janela separada aberta e arquivo fechado/trocado: o widget volta para dentro e reflete o arquivo atual (ou some, sem arquivo).
4. Troca de tema com cartões e banners na tela: a sombra é refeita na cor do tema novo.
5. Fechar o programa com a janela separada aberta: fecha junto, sem exceção no slot.

---

### Task 1: Sombra e elevação do cartão

**Files:**
- Modify: `sped_tables/interface/tema.py`, `sped_tables/interface/cartao_ferramenta.py`
- Test: `tests/test_tema.py`

**Interfaces:**
- Produces: `tema.sombra(widget, tipo="elevada") -> None` (lê `ELEVACAO[atual().nome][tipo]`, primeira camada, como o `tema.sombra` do MaxSync); `CartaoFerramenta` aplica a sombra no `__init__` e em `ao_trocar_tema()`, e sobe `ELEVACAO["subida"]` px no `enterEvent` (só `QEnterEvent` de mouse) e volta no `leaveEvent`.

- [ ] **Step 1: Testes** — `test_sombra_do_cartao_vem_do_token`: `c = CartaoFerramenta("A", "b")`; `ef = c.graphicsEffect()`; `isinstance(ef, QGraphicsDropShadowEffect)`; offset/blur iguais aos números da primeira camada de `ELEVACAO[nome]["elevada"]`. `test_sombra_refeita_ao_trocar_tema`: `definir_escuro(True)`; `c.ao_trocar_tema()`; cor do efeito = a do token escuro. `test_cartao_sobe_no_hover`: posição y após `enterEvent` = y − 2; após `leaveEvent`, igual à original.
- [ ] **Step 2:** `.venv\Scripts\python -m unittest tests.test_tema` → FAIL (`sombra` inexistente).
- [ ] **Step 3:** Implementar `tema.sombra` e o hover; a janela chama `ao_trocar_tema` dos cartões em `alternar_tema()`.
- [ ] **Step 4:** Mesmo comando → OK.

### Task 2: `TelaFerramentas` com os dois banners

**Files:**
- Create: `sped_tables/interface/telas/ferramentas.py`
- Modify: `sped_tables/interface/telas/inicio_rapido.py` (a página "arquivo" passa a ser a `TelaFerramentas`; `_montar_botoes`, `_montar_ferramenta`, toast e `resultado()` migram para ela)
- Test: `tests/test_tela_ferramentas.py`

**Interfaces:**
- Consumes: `tema.sombra` (Task 1); `assistente.contar(achados) -> (erros, avisos)`.
- Produces: `class TelaFerramentas(QWidget)` com `__init__(janela)`, `recarregar()`, `abrir_ferramenta(titulo, widget)`, `voltar()`, `resultado(titulo, texto, proximos)`, `mostrar_assistente()`, `mostrar_registros()`; atributos `banner_assistente`, `banner_registros`, `botoes: dict[atributo, CartaoFerramenta]`, `b_voltar` (texto **"← Ferramentas"**). `BannerAssistente.atualizar(erros: int, etapa: int, total: int)` mostra "N problemas · etapa E de T" (zero: "Nenhum problema que o PVA recuse"). `InicioRapido` continua dono das páginas sem arquivo.

- [ ] **Step 1: Testes** (janela de `tests/test_interface._janela_com(...)` em cada modo):
  - `test_banners_no_alto_e_cartoes_por_grupo`: `t.banner_assistente` e `t.banner_registros` visíveis; `set(t.botoes)` = atributos visíveis de `acoes.GRUPOS` para o leiaute.
  - `test_banner_assistente_conta_so_erros`: com achados 3 erros + 5 avisos → texto contém "3 problemas" e não "8".
  - `test_banner_abre_em_tela_cheia_e_volta`: `t.banner_registros.clicado.emit()` → página atual mostra a planilha e `t.b_voltar.text() == "← Ferramentas"`; `t.b_voltar.click()` → cartões de novo.
  - `test_banner_sem_acento`: `banner.property("role") == "cartaoBanner"` e a folha não liga `accent` a esse papel.
- [ ] **Step 2:** `.venv\Scripts\python -m unittest tests.test_tela_ferramentas` → FAIL (import).
- [ ] **Step 3:** Implementar movendo o código existente do `InicioRapido` (sem duplicar); papel `cartaoBanner` no QSS do `tema.py` com tokens.
- [ ] **Step 4:** Mesmo comando + `tests.test_interface` → OK.

### Task 3: A tela única nos três modos e a barra enxuta

**Files:**
- Modify: `sped_tables/interface/janela.py`, `sped_tables/interface/acoes.py`, `sped_tables/interface/controladores/gerais.py`
- Test: `tests/test_interface.py`, `tests/test_acoes.py`

**Interfaces:**
- Consumes: `TelaFerramentas` (Task 2).
- Produces: `janela.tela_ferramentas`, que é `janela.anfitriao_de_ferramentas` em todos os modos com arquivo aberto; `ver_registros()` e `assistente()` chamam `tela_ferramentas.mostrar_registros()` / `mostrar_assistente()`. `act_assistente` e `act_diagnostico` deixam `BARRA` (ficam `MENU_RAIZ`, chamáveis).

- [ ] **Step 1: Testes**
  - `test_tres_modos_abrem_na_tela_de_ferramentas` (para `quick`, `companion`, `full`): após abrir arquivo, `j.pilha.currentWidget()` contém `j.tela_ferramentas` e `anfitriao_de(j.tela_ferramentas) is j.tela_ferramentas`.
  - `test_sem_arquivo_cada_modo_mantem_sua_tela`: Full sem arquivo → painel do acervo; Companion → empresa; Quick → abrir.
  - `test_ferramenta_abre_dentro_nos_tres_modos`: disparar `act_trocar_aliquota` (ou outra com diálogo) no Companion → nenhuma janela nova em `QApplication.topLevelWidgets()` além da principal; `j._janelas` vazio.
  - `test_botao_assistente_mostra_o_assistente` (o defeito da imagem 2): `j.act_assistente.trigger()` no Companion → o painel do assistente é a página visível.
  - Em `test_acoes`: `act_assistente`/`act_diagnostico` fora de `BARRA`; *Ferramentas ▾* na barra.
- [ ] **Step 2:** `.venv\Scripts\python -m unittest tests.test_interface tests.test_acoes` → FAIL.
- [ ] **Step 3:** Implementar; o diagnóstico continua rodando ao abrir (`assistente(automatico=True)`), só para alimentar o banner — nada abre sozinho.
- [ ] **Step 4:** Mesmo comando → OK; suíte inteira → OK.

### Task 4: `perguntar` e `avisar` embutidos

**Files:**
- Create: `sped_tables/interface/aviso_embutido.py`
- Modify: `sped_tables/interface/comum.py`
- Test: `tests/test_aviso_embutido.py`

**Interfaces:**
- Produces: `comum.perguntar(pai, titulo, texto, botoes=(("Sim","sim"),("Não","nao")), padrao="sim", cancelar="nao") -> str` e `comum.avisar(pai, titulo, texto, gravidade="erro"|"aviso"|"info") -> None`. Ambos cobrem só o anfitrião de `pai` (`anfitriao_de`), ou a janela principal na falta dele, com um `AvisoEmbutido(QFrame, role="avisoEmbutido")` sobre véu semitransparente (token `bg` com alfa em `_EXTENSAO`), e esperam a resposta num `QEventLoop` local. Enter = `padrao`, Esc = `cancelar`. Se a área for destruída ou o arquivo da sessão mudar durante a espera, devolve `cancelar`. Sem `QApplication` visível (suíte), o comportamento é o mesmo — os testes respondem clicando o botão por `QTimer.singleShot(0, ...)`.

- [ ] **Step 1: Testes**
  - `test_pergunta_cobre_so_a_area_de_quem_pergunta`: anfitrião A e widget irmão B; durante `perguntar(A_filho, ...)`, `B.isEnabled()` e B recebe clique; o aviso é filho de A.
  - `test_enter_e_esc`: Enter → "sim"; Esc → "nao".
  - `test_area_destruida_devolve_cancelar` (Review Focus 1).
  - `test_duas_perguntas_em_areas_diferentes` (Review Focus 2): as duas aparecem e cada resposta volta para a sua chamada.
  - `test_texto_longo_nao_corta`: título de 80 caracteres e texto de 10 linhas → `aviso.sizeHint()` cabe e o botão fica dentro do retângulo do aviso.
- [ ] **Step 2:** `.venv\Scripts\python -m unittest tests.test_aviso_embutido` → FAIL.
- [ ] **Step 3:** Implementar; QSS do papel `avisoEmbutido` com `RAIOS`, `ESPACO` e `tema.sombra(aviso, "janela")`.
- [ ] **Step 4:** Mesmo comando → OK.

### Task 5: Trocar as caixas do Windows pelos avisos embutidos

**Files:**
- Modify: os 23 arquivos de `sped_tables/interface` com `QMessageBox` (lista em `grep -rln QMessageBox sped_tables`), inclusive `comum.informar` (sem anfitrião, cai no toast da janela principal), `app.py` só onde já existe janela.
- Test: os 6 arquivos de teste que patcham `QMessageBox` passam a patchar `comum.perguntar`/`comum.avisar`; novo `tests/test_estrutura.py::test_sem_caixa_do_windows`.

**Interfaces:**
- Consumes: `comum.perguntar`, `comum.avisar` (Task 4).

- [ ] **Step 1: Teste** `test_sem_caixa_do_windows`: nenhum `QMessageBox` em `sped_tables/interface/**/*.py`, exceto `app.py` antes de a janela existir (erro de partida e base ilegível) e `barra_titulo.py` (moldura de diálogo, mantida). Lista de exceções nominal no teste.
- [ ] **Step 2:** `.venv\Scripts\python -m unittest tests.test_estrutura` → FAIL (lista os 23 arquivos).
- [ ] **Step 3:** Migrar arquivo a arquivo: `question(...) == Yes` → `perguntar(...) == "sim"`; `warning/critical/information` → `avisar(...)` com a gravidade; caixa de 3 botões (salvar antes de fechar: Salvar/Descartar/Cancelar) → `botoes` com os três e `cancelar="cancelar"`. Ajustar os testes patchados no mesmo arquivo.
- [ ] **Step 4:** `.venv\Scripts\python -m unittest discover -s tests -t .` → OK.

### Task 6: Janela separada do Assistente e da planilha

**Files:**
- Create: `sped_tables/interface/janela_separada.py`
- Modify: `sped_tables/interface/telas/ferramentas.py`, `sped_tables/interface/janela.py`
- Test: `tests/test_janela_separada.py`

**Interfaces:**
- Consumes: `TelaFerramentas.mostrar_assistente/mostrar_registros` (Task 2).
- Produces: `class JanelaSeparada(QWidget)` (`janela_custom` + `BarraTitulo` da principal, mesmo tema) com `__init__(janela, widget, titulo)`, sinal `devolvido(QWidget)`; `TelaFerramentas.separar(qual: "assistente"|"registros")` e o botão **"Abrir em janela separada"** só na página do Assistente e da planilha. Fechar a janela separada devolve o widget à tela; fechar ou trocar o arquivo, e fechar o programa, também (Review Focus 3 e 5).

- [ ] **Step 1: Testes**
  - `test_so_assistente_e_planilha_separam`: o botão existe nessas duas páginas e não na de uma ferramenta.
  - `test_separar_e_fechar_devolve`: `t.separar("registros")` → `j.tabs_topo.window() is not j`; fechar a separada → `j.tabs_topo.window() is j`.
  - `test_fechar_arquivo_devolve_a_separada` e `test_fechar_programa_fecha_a_separada` (com o gancho de exceção da suíte ligado).
  - `test_separada_tem_barra_e_tema`: tem `BarraTitulo`; trocar tema na principal repinta a separada.
- [ ] **Step 2:** `.venv\Scripts\python -m unittest tests.test_janela_separada` → FAIL.
- [ ] **Step 3:** Implementar.
- [ ] **Step 4:** Mesmo comando + suíte inteira → OK.

### Task 7: Documentos, versão e autoteste

**Files:**
- Modify: `sped_tables/version.py` (`1.1.0-dev.53`), `CHANGELOG.md`, `README.md`, `docs/DIRETRIZES_INTERFACE.md`, `CLAUDE.md` (seção "Janelas soltas, XMLs uma vez só": a regra passa a ser "tudo embutido; `abrir_janela` hospeda no anfitrião; perguntas por `comum.perguntar`"), `sped_tables/interface/autoteste.py`.
- Test: `tests/test_autoteste.py` (se existir o padrão) e o autoteste do executável.

- [ ] **Step 1:** Item novo do autoteste *tela única e avisos embutidos*: abre arquivo sintético nos três modos, confere `tela_ferramentas` visível e que `perguntar` responde por Enter sem janela nova.
- [ ] **Step 2:** `.venv\Scripts\python -m unittest discover -s tests -t .` → OK.
- [ ] **Step 3:** `python ferramentas/gerar_executavel.py --modo todos` → autoteste OK nos três; captura da tela única nos temas claro e escuro, a 100 % e 150 %.
