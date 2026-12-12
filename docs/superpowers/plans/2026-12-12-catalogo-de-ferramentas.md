# Catálogo das ferramentas — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Cada ferramenta ganha um nome claro, um grupo por assunto e uma
descrição, iguais em todos os modos e em todo lugar onde aparece, e a barra
ganha o *Guia das ferramentas*.

**Architecture:** Tudo sai da tabela única `interface/acoes.py`: `onde`
passa a guardar o **grupo** (sete constantes no lugar das quatro etapas) e
a `Acao` ganha `descricao`. Menu, cartões do Quick e guia leem a tabela. O
título da ferramenta aberta vem do rótulo da ação em curso
(`janela._acao_em_curso`, que já existe) aplicado em `comum.abrir_janela`.
Os nomes de módulo do domínio (Diagnóstico, Assistente, regras do guia)
são renomeados para os nomes novos, e um teste os amarra à tabela.

**Tech Stack:** PyQt6, MegUI 2.0 (`tema.py`, `tema_tokens.py`).

**Spec:** `docs/superpowers/specs/2026-12-12-catalogo-de-ferramentas-design.md`
— **a tabela de nomes e descrições da spec é copiada literalmente**.

## Global Constraints

- Português do Brasil; rótulos sem "você/nós", caixa de frase; "…" quando
  abre janela (o cartão mostra sem).
- Nenhuma cor/medida literal; papel por `role`; só o `setStyleSheet` global.
- Grupo sem ação visível não aparece (menu e cartões) — nada de "em breve".
- O domínio não importa a interface.
- Suíte inteira antes de cada commit
  (`.venv\Scripts\python -m unittest discover -s tests -t .`; falha aceita:
  só `test_equivalencia_base…test_mesmas_tabelas`).
- Versão `1.1.0-dev.48`, CHANGELOG, README, `docs/DIRETRIZES_INTERFACE.md`
  e a seção "Ao mexer na barra ou no menu" do `CLAUDE.md`.
- Trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

- Dica comprida no menu/cartão: tem de quebrar linha, não virar uma faixa
  da largura da tela (dica em rich text `<p>…</p>`, Task 1).
- Diálogo aberto **sem** passar pela ação (botão de próximo passo, botão do
  Diagnóstico/Assistente): o título tem de ser o nome novo — por isso os
  dois caminhos disparam a `QAction` (Task 2).
- Texto "Ferramentas → Grupo → Nome" do domínio apontando para grupo ou
  nome que não existe mais (teste-guarda, Task 2).
- Arquivo do outro leiaute: grupo inteiro some (PIS/COFINS Direto num
  ICMS/IPI), sem submenu vazio nem cabeçalho de seção vazio no Quick.
- Release (`version.e_release`): ações `pronta=False` somem também do Guia.

---

### Task 1: A tabela — grupos, nomes e descrições, no menu e nos cartões

**Files:**
- Modify: `sped_tables/interface/acoes.py`, `sped_tables/interface/janela.py`
  (`_montar_acoes`, `_montar_barra_ferramentas`),
  `sped_tables/interface/telas/inicio_rapido.py` (`ETAPAS`, `_montar_botoes`)
- Test: `tests/test_acoes.py` (novo), `tests/test_interface.py`
  (`_botoes_esperados`, l. ~547)

**Interfaces:**
- Produces em `acoes`:
  - `GRUPO_XML = "xml"`, `GRUPO_ICMS = "icms"`, `GRUPO_PIS_COFINS =
    "pis_cofins"`, `GRUPO_EMPRESA = "empresa"`, `GRUPO_CADASTROS =
    "cadastros"`, `GRUPO_NOTAS = "notas"`, `GRUPO_INVENTARIO = "inventario"`
    (somem `MENU_CONFERIR/CORRIGIR/RECALCULAR/GERAR`);
  - `GRUPOS = ((GRUPO_XML, "XMLs"), (GRUPO_ICMS, "ICMS Direto"),
    (GRUPO_PIS_COFINS, "PIS/COFINS Direto"), (GRUPO_EMPRESA, "Empresa e
    regime"), (GRUPO_CADASTROS, "Cadastros"), (GRUPO_NOTAS, "Notas"),
    (GRUPO_INVENTARIO, "Inventário"))`; `MENUS = GRUPOS + ((MENU_CONFIG,
    "Configurações"),)`;
  - `Acao.descricao: str = ""` (campo novo, último);
  - `nome(acao) -> str` — o rótulo sem "…" nem espaço final;
  - `dica(acao) -> str` — `"<p>%s</p>" % html.escape(acao.descricao)`, ou
    `""` sem descrição;
  - `por_atributo(atributo) -> Acao`.
- `act_xmls` sai de `MENU_RAIZ` para `GRUPO_XML` (primeiro do grupo);
  `act_organizar_xmls` vai para `GRUPO_XML` (último).

- [ ] **Step 1: Testes em `tests/test_acoes.py`**

```python
CATALOGO = {  # atributo: (grupo, rótulo) — copiado da spec
    "act_xmls": (GRUPO_XML, "Escolher os XMLs do período…"),
    # … todas as 29 linhas das tabelas da spec, na ordem da spec
}
def test_catalogo_da_spec(self):   # rótulo, grupo e ordem dentro do grupo
def test_toda_ferramenta_tem_descricao(self):
    # toda ação com onde em dict(GRUPOS): descricao não vazia, termina em
    # ".", 40 ≤ len ≤ 240, sem "você"
def test_dica_e_rich_text_escapado(self):
    # dica(Acao(..., descricao="A < B")) == "<p>A &lt; B</p>"
def test_por_atributo_e_nome(self):
    # nome(por_atributo("act_recalc_m")) ==
    #   "Refazer a apuração de PIS/COFINS do mês (bloco M)"
```
Em `tests/test_interface.py`, novos: `test_menu_tem_os_grupos_e_as_dicas`
(arquivo `icms_basico()`, modo full: títulos visíveis dos submenus de
`j.menu_ferramentas` == `["XMLs", "ICMS Direto", "Empresa e regime",
"Cadastros", "Notas", "Inventário", "Configurações"]` — sem *PIS/COFINS
Direto*; `j.act_recalc_icms.toolTip() == acoes.dica(...)`; todo submenu
`toolTipsVisible()`), e `test_quick_secoes_e_dicas_dos_cartoes` (Quick,
`contrib_basico()`: os títulos de seção na ordem dos `GRUPOS` presentes;
`tela.botoes["act_recalc_m"].toolTip() == acoes.dica(...)`;
`lbl_nome.text() == acoes.nome(...)`). `_botoes_esperados` passa a usar
`dict(acoes.GRUPOS)`.

- [ ] **Step 2: Rodar e ver falhar** —
`.venv\Scripts\python -m unittest tests.test_acoes tests.test_interface`.
Expected: ImportError/AttributeError (`GRUPO_XML`, `descricao`).

- [ ] **Step 3: Implementar**
  - `acoes.py`: constantes, `GRUPOS`, `MENUS`, campo `descricao`,
    `nome`, `dica`, `por_atributo`; reescrever as linhas das ferramentas
    **na ordem da spec**, com rótulo e descrição literais dela;
    `separador=False` em todas as ferramentas (o grupo já separa); comentário
    do topo trocando "etapas do trabalho" por "grupos por assunto".
  - `janela._montar_acoes`: `acao.setToolTip(acoes.dica(a))` e
    `acao.setStatusTip(a.descricao)` quando houver descrição;
    `_montar_barra_ferramentas`: `setToolTipsVisible(True)` no menu e em
    cada submenu.
  - `inicio_rapido.py`: `ETAPAS` → `acoes.GRUPOS`; cartão com
    `CartaoFerramenta(acoes.nome(a), acoes.dica(a))`.
  - Atualizar quem citava `MENU_CONFERIR…` (só `inicio_rapido.py` e o teste).

- [ ] **Step 4: Rodar e ver passar** — o mesmo comando + `tests.test_tema`.
Expected: OK.

- [ ] **Step 5: Commit** — `Ferramentas em grupos por assunto, com nomes
claros e descrição na dica`.

### Task 2: Um nome só — títulos, próximos passos e o domínio

**Files:**
- Modify: `sped_tables/interface/comum.py` (`abrir_janela`),
  `sped_tables/interface/controladores/gerais.py` (`_acoes_dos_modulos`,
  mapa de atalhos da revisão l. ~445-470, próximos l. ~114-121),
  `controladores/contribuicoes.py:294`, `controladores/icms.py` (l. ~204,
  ~298), `dialogos/conferencia.py` (`_proximos`), `dialogos/cadastro.py`,
  `dialogos/correcao.py` (títulos fixos),
  `sped_tables/dominio/diagnostico.py` (`MODULOS`, `FUNDIR_CHAVES`),
  `dominio/regras_guia.py` (`RECALCULAR_C190`, `RECALCULAR_E110`,
  `ALTERAR_DATAS`), `dominio/assistente.py` (l. 51, 63-69, 124, 130),
  `dominio/sped_model.py:3071`, `dominio/revisao.py` (docstrings 404, 457)
- Test: `tests/test_nomes_unicos.py` (novo); ajustar
  `tests/test_assistente.py:21`, `test_empresas_rotinas.py:344`,
  `test_interface.py:641`, `test_regras_guia.py:276`

**Interfaces:**
- Consumes: `acoes.nome`, `acoes.por_atributo`, `acoes.GRUPOS` (Task 1).
- Produces:
  - `comum.abrir_janela`: com `getattr(pai, "_acao_em_curso", "")` não
    vazio, `dlg.setWindowTitle(pai._acao_em_curso)` antes de mostrar;
  - `comum.proximo(janela, atributo) -> (str, callable)` =
    `(acoes.por_atributo(atributo).rotulo, getattr(janela, atributo).trigger)`
    — todo botão de próximo passo passa a ser montado por ela;
  - `ControladorGerais._acoes_dos_modulos()` passa a devolver
    `{modulo: atributo_da_acao | método}`: módulo que é ferramenta da tabela
    mapeia para o **atributo**, e quem chama dispara `getattr(self,
    atributo).trigger()`; os que não são ação (`Corrigir campos pelo
    leiaute`) continuam método.

- [ ] **Step 1: Testes em `tests/test_nomes_unicos.py`**

```python
def test_modulo_que_e_ferramenta_tem_o_nome_dela(self):
    # para cada (modulo, alvo) de j._acoes_dos_modulos() com alvo str:
    #   modulo == acoes.nome(acoes.por_atributo(alvo))
def test_caminhos_citados_existem(self):
    # todo "Ferramentas → G → N" em diagnostico.MODULOS (2º elemento),
    # FUNDIR_CHAVES, regras_guia (RECALCULAR_*, ALTERAR_DATAS, Regra.onde):
    # G in títulos de GRUPOS e N começa por algum acoes.nome(a) desse grupo
def test_titulo_da_ferramenta_e_o_nome(self):
    # Quick, contrib_basico: j.act_alterar_pis_cofins.trigger() →
    #   tela.lbl_ferramenta.text() == "Trocar CST e alíquota de PIS/COFINS em lote"
def test_proximo_passo_usa_o_nome_e_a_acao(self):
    # o fluxo de test_resultado_aparece_na_tela: o botão do resultado tem o
    # texto "Refazer a apuração de PIS/COFINS do mês (bloco M)…"; clicá-lo
    # abre a ferramenta com esse título
```

- [ ] **Step 2: Rodar e ver falhar** —
`.venv\Scripts\python -m unittest tests.test_nomes_unicos`. Expected: FAIL.

- [ ] **Step 3: Implementar** — renomear os módulos e os caminhos do
domínio para os nomes e grupos da spec (ex.: `"Empresa e rotinas"` →
`"Dados da empresa e regime de tributação"`, `"Ferramentas → Corrigir →
Empresa e rotinas → …"` → `"Ferramentas → Empresa e regime → Dados da
empresa e regime de tributação → …"`); `assistente.RECALCULAR_M` e as
listas de módulos seguem; `comum.proximo` em todos os `proximos=`;
`abrir_janela` com o título; títulos fixos de diálogo que repetem o nome
antigo saem (passam a vir da ação). Ajustar os testes antigos que citam os
nomes velhos.

- [ ] **Step 4: Rodar e ver passar** — `tests.test_nomes_unicos
tests.test_interface tests.test_assistente tests.test_regras_guia
tests.test_empresas_rotinas tests.test_diagnostico tests.test_ocorrencias`.
Expected: OK.

- [ ] **Step 5: Commit** — `Um nome só por ferramenta: títulos, próximos
passos, Diagnóstico e Assistente`.

### Task 3: Guia das ferramentas, documentação e versão

**Files:**
- Create: `sped_tables/interface/dialogos/guia_ferramentas.py`
- Modify: `acoes.py` (ação + `EM_CONSTRUCAO`), `controladores/gerais.py`
  (`guia_das_ferramentas`), `version.py`, `CHANGELOG.md`, `README.md`,
  `docs/DIRETRIZES_INTERFACE.md`, `CLAUDE.md`
- Test: `tests/test_guia_ferramentas.py`

**Interfaces:**
- Consumes: `acoes.GRUPOS`, `nome`, `visiveis`, `Acao.descricao` (Task 1).
- Produces:
  - `Acao("act_guia", "Guia das ferramentas", "guia_das_ferramentas",
    SEMPRE, BARRA, descricao="O que cada ferramenta faz, por assunto.")`,
    e `"act_guia"` em `DEPOIS_DO_MENU`, **antes** de `"act_abrir_pva"`;
  - `EM_CONSTRUCAO: tuple[tuple[str, str], ...]` — (título do grupo, texto),
    os seis itens da seção "Em construção" da spec, literais;
  - `DialogoGuiaFerramentas(modo: str, layout: str | None, parent=None)`:
    `QDialog` com rolagem vertical; um cartão (`role="cartao"`) por grupo
    com ação visível no modo (`acoes.visiveis(modo=modo)`, **sem** filtrar
    por leiaute); em cada um, por ação: `nome` (role `cartaoNome`), selo
    "Só EFD ICMS/IPI" / "Só EFD Contribuições" (role `dica`) quando
    `quando` é `ICMS`/`CONTRIB`, e a descrição (role `cartaoTexto`,
    `wordWrap`); no fim, o cartão *Em construção* com `EM_CONSTRUCAO`.
    Atributo `secoes: list[str]` com os títulos na ordem mostrada.
  - `ControladorGerais.guia_das_ferramentas()` — `abrir_janela(self,
    DialogoGuiaFerramentas(self.modo.id, layout, self))`.

- [ ] **Step 1: Testes em `tests/test_guia_ferramentas.py`**

```python
def test_secoes_na_ordem_e_em_construcao_no_fim(self):
    # modo full: secoes == [títulos de GRUPOS com ação] + ["Em construção"]
def test_quick_nao_mostra_o_que_e_so_do_full(self):
    # modo quick: "Organizar os XMLs de compra em pastas" não está no texto
def test_release_some_o_que_nao_esta_pronto(self):
    # mock version.e_release → True: nome de act_gerar_xml ausente
def test_selo_do_leiaute(self):
    # "Só EFD Contribuições" junto de "Refazer a apuração de PIS/COFINS…"
def test_acao_na_barra_abre_o_guia(self):
    # j.act_guia.trigger() sem arquivo → "DialogoGuiaFerramentas" in j._janelas
```

- [ ] **Step 2: Rodar e ver falhar** —
`.venv\Scripts\python -m unittest tests.test_guia_ferramentas`.

- [ ] **Step 3: Implementar** o diálogo, a ação e o método.

- [ ] **Step 4: Rodar e ver passar**; conferir na tela: capturar o Quick
(tema escuro, 1600 px e 640 px) com os grupos novos, um menu aberto com a
dica e o Guia — script de captura no scratchpad, como no plano anterior.

- [ ] **Step 5: Documentação e versão** — `version.py` →
`1.1.0-dev.48`; CHANGELOG *Alterado* (grupos e nomes, descrição na dica, um
nome só) e *Adicionado* (Guia das ferramentas); README: a lista de
ferramentas e os caminhos "Ferramentas → …"; DIRETRIZES (o item do Quick:
seções = grupos); `CLAUDE.md`, "Ao mexer na barra ou no menu": os `onde`
novos (`GRUPO_*`), a `descricao` obrigatória e "os submenus são os grupos
por assunto, não as etapas" (trocar o parágrafo da 1.1.0-dev.12).

- [ ] **Step 6: Suíte inteira e commit** — `Guia das ferramentas e catálogo
por assunto (1.1.0-dev.48)`.
