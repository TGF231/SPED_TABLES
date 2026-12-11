# Modos de execução (Quick Support / Companion / Full System) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** O programa passa a rodar em três modos — Quick Support (um arquivo, sem cadastro, ferramentas em botões na tela), Companion (uma empresa, fontes de XML configuradas) e Full System (várias empresas, XMLs filtrados pela empresa apurada, lista de SPEDs com status) —, cada um com a sua tela inicial, mais cadastro simplificado por SPED, XML ou consulta pública de CNPJ.

**Architecture:** O modo é um dado do domínio (`dominio/modos.py`) gravado em `configuracao.json`; a janela lê o modo uma vez, ao nascer, e dele decide quais ações aparecem (`Acao.modos`), qual tela inicial monta e de onde vem a empresa da sessão. A leitura de XMLs ganha o conceito de *fonte* (pasta ou banco do ERP) e passa a **sondar o CNPJ do XML antes de lê-lo inteiro**, para não processar documento de outra empresa. Nada de cálculo fiscal muda: os modos mudam *acesso* e *escopo*, não regra.

**Tech Stack:** PyQt6, `urllib` e `sqlite3` da biblioteca padrão (nenhuma dependência nova), pytest-free (`unittest`, como o projeto).

**Spec:** não há documento de desenho: o pedido de 11/12/2026 está transcrito em *Requisitos* abaixo, e as decisões que ele não fecha estão em *Decisões do autor* — a pessoa as confere ao revisar o plano.

## Requisitos (pedido da pessoa, por modo)

- **Quick Support:** sem cadastro de empresa, **sem assistente**. As ferramentas de correção/apuração/conferência viram **botões de acesso rápido direto na tela, sem subjanelas**, para trabalho pontual num arquivo. Função que apura pelos XMLs pede só a origem dos XMLs.
- **Companion** (instalado no cliente): **uma empresa só**; o acompanhamento é todo dessa empresa. Aponta-se **onde os XMLs ficam**: pastas, extração por banco (DB) ou os dois combinados, **sem repetir documentos**.
- **Full System** (apuração multiempresa): experiência completa. Processamento de XMLs **mais esperto**: aceita uma **pasta geral** e vincula cada documento à empresa cadastrada, **sem processar XMLs de outras empresas sem necessidade**. A **lista de SPEDs gerados e validados** passa a entregar mais informação para muitas empresas.
- **Cadastro simplificado:** por API pública gratuita de consulta de CNPJ, ou pelo SPED importado, ou por um XML.

## Global Constraints

- Versão `1.1.0-dev.N` a cada parte (A=34, B=35, C=36, D=37, E=38, F=39), com entrada no `CHANGELOG.md` e `README.md` quando visível (convenção do projeto).
- **Camadas** (`docs/ARQUITETURA.md`): lógica no domínio sem Qt; `infra` só importa domínio; a interface só apresenta. `tests/test_arquitetura.py` reprova violação.
- **Nenhuma dependência nova** (`requirements*.txt` intactos): rede por `urllib`, índice por `sqlite3`.
- **Cor nunca literal** na interface (tokens do tema / `role=`); seções são `QGroupBox` cartão, campo com rótulo em cima (`comum.campo`), um botão `role="primario"` por tela (`docs/DIRETRIZES_INTERFACE.md`).
- **Nada de dado de cliente** no repositório: testes usam `tests/fabrica.py`.
- **Validar na entrada, nunca tolerar em silêncio:** XML cujo CNPJ não se consegue sondar **não é descartado** — cai na leitura completa; o que for ignorado é listado com o motivo.
- **Exceção em slot do Qt derruba o processo:** teste de ação chama a ação, não o diálogo; todo caminho novo de rede/disco devolve erro nomeado, nunca exceção solta.
- **Privacidade:** a consulta de CNPJ só roda por **clique** da pessoa e envia apenas o CNPJ digitado; nunca automática, nunca em segundo plano.
- O executável **exclui `ssl`** hoje (`SPED Tables.spec`, `_EXCLUIR`): a consulta HTTPS exige tirá-lo da lista (Tarefa 15).
- Suíte inteira antes de cada commit: `.venv\Scripts\python -m unittest discover -s tests -t .` (a única falha aceita é `test_equivalencia_base.test_mesmas_tabelas`, anterior a este plano).

## Decisões do autor (a pessoa confere; cada uma é reversível)

1. **O modo vale ao abrir o programa.** Trocar em *Configurações → Modo de execução…* grava e pede para reabrir; não se remonta a janela em voo. Primeira execução pergunta o modo. `--modo quick|companion|full` e `SPED_TABLES_MODO` vencem o gravado (testes e suporte).
2. **Sem modo gravado e sem pergunta possível** (autoteste, suíte): `full`, o comportamento de hoje — nada existente muda de lugar.
3. **Quick Support nunca grava `empresas.json`.** A "empresa" da sessão é montada do arquivo (0000/0110) e some ao fechar; as rotinas por regime usam ela, com o regime editável no diálogo sem botão de gravar.
4. **"Sem subjanelas" = a ferramenta abre num painel dentro da tela inicial do Quick**, e o aviso de resultado também aparece ali. A mudança mora num ponto só, `comum.abrir_janela`/`informar`: os ~25 diálogos existentes **não são reescritos**.
5. **Companion recusa SPED de outro CNPJ** com mensagem clara (não abre). Mais simples e mais seguro que abrir "meio cadastrado"; troca-se a empresa pelo cadastro.
6. **Fontes de XML ficam na `Empresa`** (`fontes_xml`), serializadas junto; cadastro antigo sem o campo continua legível. Dedup é pela **chave de acesso** (já é a regra de `montar_lote`); NF-e **sem chave** (entrada exportada pelo ERP) dedupa por emitente + série + número + valor.
7. **A sonda de CNPJ é por regex nos primeiros bytes** (não por parse), com índice em `sqlite3` (`indice_xml.db`, só cache, pode ser apagado). Evento (cancelamento) de nota de fornecedor segue a nota: entra se a chave dela entrou.
8. **Lista de SPEDs do Full é uma tabela** (empresa × período, filtros e totais), não mais uma ficha por empresa; as fichas ficam no Companion, que tem uma empresa só.
9. **Consulta pública: BrasilAPI** (`https://brasilapi.com.br/api/cnpj/v1/<14 dígitos>`, gratuita e sem chave). Campos confirmados: `razao_social`, `uf`, `cnae_fiscal`; **o campo de optante pelo Simples não foi confirmado** — a Tarefa 10 grava uma resposta real como fixture e só então mapeia o regime; sem ele o regime fica no padrão e a pessoa escolhe.

## Review Focus

1. **XML de formato inesperado** (sem `<emit>` no começo, CT-e longo, UTF-16, nfeProc/NFe soltos): a sonda devolve `None` e o documento é lido por inteiro — nunca descartado sem aparecer em `erros`/`ignorados`. *(Tarefa 5)*
2. **Mesma nota na pasta e no banco do ERP** (e a mesma nota sem chave dos dois lados): conta uma vez; a contagem dos repetidos aparece na origem mostrada à pessoa. *(Tarefa 5)*
3. **Fonte indisponível** (pasta apagada, rede fora, ERP recusando): a outra fonte ainda é lida e o resultado diz, por nome, qual falhou — leitura parcial nunca parece completa. *(Tarefas 5 e 6)*
4. **Quick não deixa rastro:** abrir arquivo, rodar ferramentas e fechar não cria nem altera `empresas.json`, nem pede cadastro, nem agenda assistente. *(Tarefas 2 e 7)*
5. **Consulta de CNPJ sem rede / lenta / com limite de uso / CNPJ de dígito errado:** mensagem em português, formulário continua editável à mão, nada é gravado por resposta inválida. *(Tarefas 10 e 11)*

---

## Parte A — O modo (dev.34)

### Task 1: O modo como dado

**Files:**
- Create: `sped_tables/dominio/modos.py`
- Modify: `sped_tables/infra/config.py` (modo gravado), `sped_tables/interface/app.py` (`--modo`)
- Test: `tests/test_modos.py`

**Interfaces:**
- Produces: `modos.QUICK, COMPANION, FULL` (strs `"quick"|"companion"|"full"`); `@dataclass(frozen=True) Modo(id, rotulo, empresas: "nenhuma"|"uma"|"varias", tem_assistente: bool, tem_acervo: bool)`; `modos.MODOS: dict[str, Modo]`; `modos.por_id(id) -> Modo` (desconhecido → `FULL`); `config.modo() -> str | None` (variável de ambiente `SPED_TABLES_MODO`, depois `configuracao.json["modo"]`, depois `None`); `config.definir_modo(id)` (recusa id fora de `MODOS` com `ValueError`).

- [ ] **Step 1: Write failing tests** em `tests/test_modos.py`: `test_tres_modos_e_o_padrao_e_full`, `test_quick_nao_tem_assistente_nem_empresa` (`por_id("quick").tem_assistente is False`, `.empresas == "nenhuma"`), `test_modo_desconhecido_cai_no_full`, `test_config_grava_e_le_o_modo` (usa `dados` temporário como `tests` já faz), `test_variavel_de_ambiente_vence_o_gravado`, `test_definir_modo_recusa_id_invalido`.
- [ ] **Step 2: Run** `.venv\Scripts\python -m unittest tests.test_modos` → FAIL (módulo inexistente).
- [ ] **Step 3: Implement** as assinaturas acima. `config.modo()` valida contra `MODOS` (valor gravado inválido volta `None`, sem apagar o arquivo). `main()` aceita `--modo X` antes do caminho do arquivo e o põe em `os.environ["SPED_TABLES_MODO"]`.
- [ ] **Step 4: Run** → PASS; `test_arquitetura` e `test_estrutura` continuam verdes.
- [ ] **Step 5: Commit** `Modo de execução como dado (1.1.0-dev.34)` — junto com a Tarefa 2 se o teste de interface depender dela.

### Task 2: Ações, assistente e escolha do modo seguem o modo

**Files:**
- Modify: `sped_tables/interface/acoes.py`, `sped_tables/interface/janela.py`, `sped_tables/interface/controladores/arquivo.py:149`, `sped_tables/interface/controladores/gerais.py` (ação *Modo de execução…*), `sped_tables/interface/app.py` (pergunta na primeira execução)
- Create: `sped_tables/interface/dialogos/modo.py` (`DialogoModo`)
- Test: `tests/test_interface.py`, `tests/test_modos.py`

**Interfaces:**
- Consumes: `modos.por_id`, `config.modo`/`definir_modo` (Tarefa 1).
- Produces: `Acao.modos: tuple = (QUICK, COMPANION, FULL)`; `acoes.visiveis(versao=None, modo=FULL)`; `JanelaPrincipal.modo: Modo` (lido no `__init__`, antes de `_montar_acoes`); ação `act_modo` (*Modo de execução…*, `SEMPRE`, `MENU_CONFIG`, todos os modos).

- [ ] **Step 1: Write failing tests:** `test_quick_esconde_assistente_e_empresas` (com `SPED_TABLES_MODO=quick`, `j.act_assistente` e `j.act_empresas` não aparecem em `visiveis`), `test_quick_nao_agenda_o_assistente_ao_abrir` (abre `contrib_basico`; `j._janelas` sem `PainelAssistente` e aba 0 não é assistente), `test_full_continua_igual` (o conjunto de ações visíveis em `full` é idêntico ao de `acoes.visiveis()` de hoje), `test_acao_modo_grava_e_avisa_reabrir` (aceitar o diálogo chama `config.definir_modo` e mostra o aviso; não troca a janela).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** `Acao.modos`; `act_assistente` e `act_empresas` ficam fora de `QUICK` (a empresa cadastrada só existe em `COMPANION`/`FULL`); `abrir_caminho` só agenda o assistente se `self.modo.tem_assistente`; `DialogoModo` é um diálogo com três cartões (rótulo, uma linha do que cada modo faz, botão); na primeira execução (`config.modo() is None` **e** executável empacotado, como `primeira_instalacao`) o `main()` o mostra modal — pergunta que precisa de resposta — e grava a escolha.
- [ ] **Step 4: Run** `tests.test_interface tests.test_modos` → PASS. **Step 5: Commit.**

### Task 3: Fábrica de tela inicial por modo

**Files:**
- Create: `sped_tables/interface/telas/inicio.py`
- Modify: `sped_tables/interface/janela.py` (`_montar_modo_topo`, `mostrar_editor`)
- Test: `tests/test_interface.py`

**Interfaces:**
- Produces: `inicio.criar(modo: Modo, janela) -> QWidget` (por ora devolve `TelaInicial` para os três; as Partes C, E e F trocam o retorno de cada modo); o widget devolvido expõe `recarregar()`.

- [ ] **Step 1: Test** `test_tela_inicial_vem_da_fabrica_nos_tres_modos` (para cada modo, `JanelaPrincipal` nasce e `j.tela_inicial` tem `recarregar`).
- [ ] **Step 2–4:** Run → FAIL; implementar `criar` e trocar `TelaInicial(self)` por `inicio.criar(self.modo, self)`; run → PASS.
- [ ] **Step 5: Commit + versão 1.1.0-dev.34, CHANGELOG, README (seção *Modos de execução*).**

---

## Parte B — Fontes de XML e leitura esperta (dev.35)

### Task 4: As fontes de XML da empresa

**Files:**
- Create: `sped_tables/dominio/fontes_xml.py`
- Modify: `sped_tables/dominio/empresas.py` (`Empresa.fontes_xml`)
- Test: `tests/test_fontes_xml.py`, `tests/test_empresas_rotinas.py`

**Interfaces:**
- Produces: `@dataclass(frozen=True) FonteXml(tipo: "pasta"|"erp", destino: str)` (`destino` = caminho da pasta ou nome da conexão do ERP); `fontes_xml.de_lista(lista: list[dict]) -> list[FonteXml]` (item inválido levanta `ValueError` com o item); `fontes_xml.para_lista(fontes) -> list[dict]`; `Empresa.fontes_xml: list = field(default_factory=list)` (guardada como lista de dicts; `__post_init__` descarta o que não for dict válido em vez de quebrar o cadastro).

- [ ] **Step 1: Write failing tests:** `test_ida_e_volta_da_lista`, `test_tipo_desconhecido_e_recusado`, `test_pasta_repetida_conta_uma_vez` (mesma pasta com barra final e maiúsculas do Windows = uma fonte), `test_cadastro_antigo_sem_o_campo_carrega` (`de_registro` sem `fontes_xml` → lista vazia), `test_fontes_vao_e_voltam_pelo_cadastro` (`para_registro` → `de_registro`).
- [ ] **Step 2–4:** Run → FAIL; implementar; run → PASS. **Step 5: Commit.**

### Task 5: Leitura combinada, sem repetir e sem ler o que não é da empresa

**Files:**
- Modify: `sped_tables/dominio/xml_fiscal.py`, `sped_tables/aplicacao/leitura_xml.py`, `sped_tables/aplicacao/erp.py`
- Create: `sped_tables/infra/indice_xml.py`
- Test: `tests/test_leitura_xml.py` (novo), `tests/test_xml_fiscal.py`

**Interfaces:**
- Consumes: `FonteXml` (Tarefa 4).
- Produces em `xml_fiscal`: `@dataclass(frozen=True) Sonda(tipo: "nfe"|"cte"|"evento", chave: str, cnpjs: frozenset[str])`; `sondar(bruto: bytes) -> Sonda | None` (regex nos primeiros 16 KB: CNPJ/CPF de `emit`, `dest`, `rem`, `exped`, `receb`, `toma`; `None` quando não conclui); `lidos_da_pasta(pasta, recursivo=True, ler=ler_arquivos) -> list[tuple[str, doc|None, str|None]]` (o miolo que `ler_pasta_fiscal` já tem, exposto — `ler_pasta_fiscal` passa a chamá-lo, **sem mudar o resultado**).
- Produces em `infra/indice_xml.py`: `consultar(caminho: str, tamanho: int, mtime_ns: int) -> frozenset[str] | None` e `guardar(...)` sobre `indice_xml.db` (sqlite3 na pasta de dados; falha de disco devolve `None`/ignora, nunca levanta).
- Produces em `aplicacao/erp.py`: `lidos_do_erp(cfg, conexao, dt_ini, dt_fin, progresso, cancelar, cnpj=None)` (o miolo de `xmls`, que passa a usá-lo).
- Produces em `aplicacao/leitura_xml.py`: `ler_fontes(fontes: list[FonteXml], cnpj: str, periodo: tuple[str, str] | None = None, progresso=None, cancelar=None, erp_cfg=None) -> xml_fiscal.Lote` — junta os `lidos` de todas as fontes **num único `montar_lote`** (a dedup por chave é a de sempre), sondando antes de ler: documento cuja sonda não contém `cnpj` **não é parseado** e não vai ao lote (conta em `Lote.ignorados_por_empresa: int`, atributo novo); evento entra se a chave dele é de nota que entrou ou o emitente da chave (posições 6–20) é `cnpj`; sonda `None` → leitura completa. Fonte que falha entra em `Lote.erros` como `("fonte <destino>", motivo)` e as demais seguem.

- [ ] **Step 1: Write failing tests** (XMLs sintéticos de `tests/fabrica.py`; estender a fábrica com um gerador de NF-e mínima por CNPJ emitente/destinatário):
  - `test_sonda_acha_emitente_e_destinatario_sem_parse_completo`
  - `test_sonda_de_cte_acha_tomador`
  - `test_sonda_devolve_none_em_formato_estranho` (XML truncado, UTF-16) e `test_documento_de_sonda_none_e_lido_inteiro`
  - `test_pasta_geral_so_le_documentos_da_empresa` (pasta com notas de 3 empresas; `ler_fontes` com o CNPJ de uma devolve só as dela e `ignorados_por_empresa == n`; **espiona `ler_documento`** e confere que não foi chamado para as de fora)
  - `test_pasta_e_erp_com_a_mesma_nota_contam_uma_vez` (mesma chave nas duas fontes → 1 em `nfes`, 1 em `repetidos`)
  - `test_nota_sem_chave_nas_duas_fontes_dedupa` (emitente + série + número + valor)
  - `test_evento_de_cancelamento_segue_a_nota` (nota de fornecedor que entrou é marcada `cancelada`; evento de nota de outra empresa é ignorado)
  - `test_fonte_que_falha_nao_derruba_a_outra` (pasta inexistente + pasta boa → lote da boa, `erros` com `fonte …`)
  - `test_indice_evita_resondar_o_mesmo_arquivo` (segunda leitura não chama `sondar` para arquivo de mesmo tamanho/mtime; arquivo alterado é sondado de novo)
  - `test_ler_pasta_fiscal_nao_mudou` (o resultado de `ler_pasta_fiscal` num lote de referência é idêntico ao anterior — protege a refatoração).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** na ordem: `lidos_da_pasta` (refatoração pura, testes antigos continuam verdes) → `sondar` → `indice_xml` → `lidos_do_erp` → `ler_fontes`. A ordem do resultado é a da entrada (regra do projeto para qual de dois repetidos vale): fontes na ordem em que a empresa as lista. A leitura continua repartida entre processos (`paralelo.em_lotes`); a sonda roda **na própria leitura em lote**, dentro da função de módulo que vai para os processos, para não pagar um segundo percurso de disco.
- [ ] **Step 4: Run** `tests.test_leitura_xml tests.test_xml_fiscal` + suíte → PASS. **Step 5: Commit** `Leitura de XMLs por fontes, sondando o CNPJ antes de ler (1.1.0-dev.35)`.

### Task 6: A tela usa as fontes da empresa e filtra sempre pelo CNPJ

**Files:**
- Modify: `sped_tables/interface/comum.py` (`ler_pasta_xml`), `sped_tables/aplicacao/sessao.py` (texto de origem), `sped_tables/interface/dialogos/cadastro.py` (editor das fontes no formulário da empresa)
- Test: `tests/test_interface.py`, `tests/test_leitura_xml.py`

**Interfaces:**
- Consumes: `leitura_xml.ler_fontes`, `Empresa.fontes_xml`.
- Produces: `ler_pasta_xml(pai, titulo, pergunta, reler=False)` mantém a assinatura; com a empresa do arquivo tendo `fontes_xml`, lê **sem perguntar**; sem fontes, pergunta pasta/ERP como hoje — mas **sempre** filtra pelo CNPJ do arquivo. `Sessao.origem_xmls` passa a descrever as fontes e os números (`"2 fontes — 1.204 documentos, 38 repetidos, 5.910 de outras empresas ignorados"`).

- [ ] **Step 1: Tests:** `test_empresa_com_fontes_nao_pergunta_a_pasta` (patch do `QFileDialog` que reprova se chamado), `test_sem_fontes_continua_perguntando`, `test_origem_mostra_repetidos_e_ignorados`, `test_leitura_parcial_diz_qual_fonte_falhou` (a mensagem do `_status`/aviso cita a fonte).
- [ ] **Step 2–4:** Run → FAIL; implementar; run → PASS. O formulário da empresa ganha uma seção *Onde ficam os XMLs* (lista de fontes com adicionar pasta / adicionar conexão do ERP / remover), em `QGroupBox` cartão como as demais.
- [ ] **Step 5: Commit + CHANGELOG/README.**

---

## Parte C — Quick Support (dev.36)

### Task 7: A empresa da sessão não precisa de cadastro

**Files:**
- Modify: `sped_tables/dominio/empresas.py`, `sped_tables/interface/dialogos/cadastro.py:373`, `sped_tables/interface/dialogos/correcao.py:319`, `sped_tables/interface/controladores/gerais.py:59,532`
- Test: `tests/test_empresas_rotinas.py`, `tests/test_interface.py`

**Interfaces:**
- Produces: `empresas.empresa_do_arquivo(doc) -> Empresa` (puro: CNPJ, nome, UF do 0000; regime de PIS/COFINS do 0110 quando existe, senão o regime federal padrão; alíquotas do regime; **nunca grava**); `JanelaPrincipal._empresa_da_sessao() -> Empresa`: `QUICK` → `empresa_do_arquivo`; `COMPANION` → a empresa única (Tarefa 12); `FULL` → comportamento de hoje (`obter_ou_criar` sobre o cadastro). Os quatro pontos acima passam a pedir por ele em vez de ler `carregar_empresas()`. `DialogoEmpresa(doc, parent, gravavel=True)`: com `gravavel=False` esconde a coluna do cadastro e o botão *Gravar cadastro* (as rotinas à direita continuam).

- [ ] **Step 1: Tests:** `test_empresa_do_arquivo_contrib_traz_regime_do_0110`, `test_empresa_do_arquivo_icms_usa_o_padrao`, `test_quick_corrige_sem_cadastro` (em modo `quick`, roda a rotina `aliq_saida` pela ação e confere o arquivo corrigido), **`test_quick_nao_cria_empresas_json`** (arquivo `empresas.json` inexistente antes e depois de abrir, rodar duas ferramentas e fechar), `test_dialogo_rotinas_sem_botao_de_gravar_no_quick`.
- [ ] **Step 2–4:** Run → FAIL; implementar; run → PASS. **Step 5: Commit.**

### Task 8: A ferramenta abre num painel, não numa janela

**Files:**
- Modify: `sped_tables/interface/comum.py` (`abrir_janela`, `informar`)
- Test: `tests/test_interface.py`

**Interfaces:**
- Produces: contrato do anfitrião — `pai.anfitriao_de_ferramentas`, objeto opcional com `recebe(dlg) -> bool`, `mostrar(dlg, chave)` e `resultado(titulo, texto, proximos)`. `abrir_janela`: se o anfitrião existe e `recebe(dlg)`, o diálogo é posto **dentro** dele (`dlg.setParent(area, Qt.WindowType.Widget)`), a referência fica em `pai._janelas[chave]` como hoje, e `accepted`/`rejected` fecham o painel; sem anfitrião, **nada muda** (Full e Companion). `informar` com anfitrião mostra o texto na área de resultado do anfitrião, com os botões de `proximos`.

- [ ] **Step 1: Tests** (com um anfitrião falso de teste): `test_sem_anfitriao_abre_janela_solta_como_antes`, `test_com_anfitriao_o_dialogo_vira_filho_e_nao_janela` (`dlg.isWindow() is False`, `dlg.parent()` é a área), `test_aceitar_chama_ao_aceitar_e_fecha_o_painel`, `test_reabrir_a_mesma_chave_troca_o_painel`, `test_informar_vai_para_a_area_de_resultado`, `test_arquivo_fechado_com_painel_aberto_nao_quebra` (o `ao_aceitar` confere `self.doc is doc`, como já manda o projeto).
- [ ] **Step 2–4:** Run → FAIL; implementar. **Risco conhecido:** o filtro `MolduraDasSubjanelas` (`barra_titulo.py`) reconhece `QDialog` que vai a janela; diálogo filho **não** deve ganhar a barra de diálogo — o teste acima cobre, e o autoteste do executável confere (Tarefa 15).
- [ ] **Step 5: Commit.**

### Task 9: A tela inicial do Quick Support

**Files:**
- Create: `sped_tables/interface/telas/inicio_rapido.py`
- Modify: `sped_tables/interface/telas/inicio.py` (fábrica), `sped_tables/interface/janela.py` (`mostrar_editor` e o anfitrião no Quick)
- Test: `tests/test_interface.py`

**Interfaces:**
- Consumes: `acoes.ACOES`/`acoes.habilitada`/`acoes.aparece` (a mesma tabela única — **os botões saem da tabela, não de uma lista nova**), `comum.abrir_janela` com anfitrião (Tarefa 8).
- Produces: `InicioRapido(janela)` com `recarregar()`: sem arquivo → zona de soltar/abrir (arrasta-e-solta como `TelaInicial`); com arquivo → faixa com leiaute, período, empresa (do 0000), `Salvar`, `Fechar`, `Ver registros` (alterna para a grade e volta), **grade de botões por etapa** (*Conferir*, *Corrigir*, *Recalcular*, *Gerar* — um `QGroupBox` cartão por etapa, botão por ação habilitada, rótulo curto da ação) e, abaixo, a **área do painel** (um `QStackedWidget`: vazio → ferramenta aberta) e a **área de resultado**. No Quick, `mostrar_editor()` mostra esta tela com arquivo aberto (a grade é só via *Ver registros*).

- [ ] **Step 1: Tests:** `test_quick_sem_arquivo_mostra_zona_de_abrir`, `test_quick_com_arquivo_mostra_um_botao_por_acao_habilitada` (o conjunto de botões == ações visíveis habilitadas dos menus Conferir/Corrigir/Recalcular/Gerar para o leiaute aberto, nos dois leiautes), `test_clicar_no_botao_abre_a_ferramenta_na_propria_tela` (clica *Alterar CST e alíquotas de PIS/COFINS*; `j._janelas["DialogoAlterarPisCofins"]` é filho de `InicioRapido`, nenhuma janela de topo nova), `test_ver_registros_alterna_e_volta`, `test_resultado_aparece_na_tela` (executa a ferramenta e o `informar` cai na área de resultado), `test_nenhum_cadastro_e_pedido_no_quick` (nenhuma ação do modo abre `PainelEmpresas`).
- [ ] **Step 2–4:** Run → FAIL; implementar; run → PASS. Captura de tela nos dois temas conferida (`QT_QPA_PLATFORM=windows`) e anexada ao resumo.
- [ ] **Step 5: Commit** `Quick Support: ferramentas em botões na tela (1.1.0-dev.36)` + CHANGELOG/README/`DIRETRIZES_INTERFACE.md`.

---

## Parte D — Cadastro simplificado (dev.37)

### Task 10: Montar a empresa de um SPED, de um XML ou da consulta pública

**Files:**
- Create: `sped_tables/infra/consulta_cnpj.py`, `tests/fixtures_cnpj.py` (resposta real, **sem dado de cliente**: CNPJ de empresa pública conhecida)
- Modify: `sped_tables/dominio/empresas.py`, `sped_tables/dominio/xml_fiscal.py` (ler `CRT` do emitente se faltar)
- Test: `tests/test_empresas_rotinas.py`, `tests/test_consulta_cnpj.py`

**Interfaces:**
- Produces em `empresas`: `cnpj_valido(cnpj: str) -> bool` (dígitos verificadores); `a_partir_do_xml(nfe, cnpj: str) -> Empresa | None` (nome/UF do `emit` ou do `dest` conforme o CNPJ; `crt` 1/2 → `regime_federal="simples"`; `crt` 3 deixa o padrão); `a_partir_da_consulta(dados: dict, cnpj: str) -> Empresa` (`dados` já normalizado por `consulta_cnpj`).
- Produces em `consulta_cnpj`: `class ConsultaFalhou(Exception)` (mensagem já em português: CNPJ inválido, sem conexão, tempo esgotado, limite de uso, CNPJ não encontrado, resposta ilegível); `consultar(cnpj: str, timeout: float = 8.0, abrir=urllib.request.urlopen) -> dict` com chaves `nome`, `uf`, `cnae`, `cnae_descricao` e, **se a resposta real trouxer**, `simples: bool | None`. `abrir` injetável para teste.
- Sem rede nos testes: `abrir` é uma função falsa que devolve a fixture.

- [ ] **Step 1: Tests:** `test_cnpj_valido_e_invalido`; `test_empresa_do_xml_de_emitente_simples`; `test_empresa_do_xml_de_destinatario`; `test_consulta_normaliza_a_resposta_da_fixture`; **`test_consulta_nao_chama_a_rede_com_cnpj_invalido`** (`abrir` não é chamado); `test_consulta_traduz_timeout_404_429_e_json_ruim` (cada um vira `ConsultaFalhou` com texto distinto); `test_consulta_envia_so_o_cnpj` (a URL pedida é exatamente a esperada; sem cabeçalho com dado do usuário — `User-Agent` genérico `SPED-Tables`).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** **Antes de fixar o mapeamento, faça uma consulta real** a um CNPJ público (o do próprio provedor ou de órgão público — nunca de cliente), salve a resposta em `tests/fixtures_cnpj.py` e **confira os nomes dos campos** (`razao_social`, `uf`, `cnae_fiscal` confirmados; a chave do Simples não foi): só mapeie `simples` se existir.
- [ ] **Step 4: Run** → PASS. **Step 5: Commit.**

### Task 11: O cadastro rápido

**Files:**
- Create: `sped_tables/interface/dialogos/cadastro_rapido.py`
- Modify: `sped_tables/interface/telas/empresas.py` (botão *Nova empresa…*), `sped_tables/interface/dialogos/cadastro.py`
- Test: `tests/test_interface.py`

**Interfaces:**
- Produces: `DialogoCadastroRapido(parent, doc=None)` — três atalhos em cartão (*Do SPED aberto/escolhido*, *De um XML*, *Pela consulta do CNPJ*) que **preenchem** os campos do formulário já existente (`FormularioEmpresa`) para a pessoa conferir; só grava no botão primário *Gravar cadastro*. A consulta roda em `comum.em_segundo_plano` (com Cancelar), só no clique, e o resultado falho vira `informar` — o formulário segue editável.

- [ ] **Step 1: Tests:** `test_cadastro_pelo_sped_preenche_cnpj_nome_uf_e_regime`, `test_cadastro_pelo_xml_preenche_nome_e_uf`, `test_consulta_so_roda_no_clique` (nenhuma chamada de rede ao abrir o diálogo; patch de `consulta_cnpj.consultar` conta chamadas), `test_consulta_com_falha_nao_grava_nada`, `test_cadastro_duplicado_atualiza_em_vez_de_criar_outro`.
- [ ] **Step 2–4:** Run → FAIL; implementar; run → PASS. **Step 5: Commit** `Cadastro simplificado: SPED, XML e consulta pública (1.1.0-dev.37)` + CHANGELOG/README.

---

## Parte E — Companion (dev.38)

### Task 12: Uma empresa só

**Files:**
- Modify: `sped_tables/infra/cadastro.py`, `sped_tables/infra/config.py`, `sped_tables/interface/controladores/arquivo.py` (`abrir_caminho`), `sped_tables/interface/janela.py` (`_empresa_da_sessao`)
- Test: `tests/test_cadastro.py` (ou o existente), `tests/test_interface.py`

**Interfaces:**
- Produces: `config` guarda `companion_cnpj`; `cadastro.empresa_unica() -> Empresa | None` (a empresa cujo CNPJ está gravado e existe no cadastro); `cadastro.definir_empresa_unica(empresa)` (grava no cadastro e no `companion_cnpj`; trocar para outro CNPJ pede confirmação **na interface**, não aqui). `abrir_caminho` no Companion: CNPJ do 0000 ≠ `companion_cnpj` → `informar` com o CNPJ do arquivo e o da empresa, e o arquivo **não abre**; sem empresa cadastrada, o arquivo abre e a tela oferece o cadastro rápido (Tarefa 11) com o SPED já escolhido.

- [ ] **Step 1: Tests:** `test_empresa_unica_vazia_no_inicio`, `test_definir_empresa_unica_persiste`, `test_companion_recusa_sped_de_outro_cnpj` (o arquivo não vira `j.doc`), `test_companion_aceita_o_sped_da_empresa`, `test_companion_com_cadastro_apagado_nao_quebra` (`companion_cnpj` apontando para empresa que sumiu → trata como sem empresa).
- [ ] **Step 2–4:** Run → FAIL; implementar; run → PASS. **Step 5: Commit.**

### Task 13: A tela inicial do Companion e o primeiro uso

**Files:**
- Create: `sped_tables/interface/telas/inicio_companion.py`
- Modify: `sped_tables/interface/telas/inicio.py`
- Test: `tests/test_interface.py`

**Interfaces:**
- Consumes: `cadastro.empresa_unica`, `Empresa.fontes_xml`, `arquivos.cobertura`/`versoes` (status por mês), `leitura_xml.ler_fontes`.
- Produces: `InicioCompanion(janela)` com `recarregar()`. **Sem empresa:** passo a passo de primeiro uso — (1) cadastrar a empresa (Tarefa 11), (2) onde ficam os XMLs, (3) pronto. **Com empresa:** cabeçalho (nome, CNPJ, regimes), cartão *XMLs* (cada fonte, estado — acessível ou não —, **contagem de documentos da empresa** por mês quando o índice já tem, botão *Reler*), faixa de meses (ICMS/IPI e Contribuições: arquivado, validado, alterações pendentes), e botões *Abrir último*, *Abrir arquivo…*, *Gerar pelos XMLs…*, *Assistente*. É uma tela de **uma** empresa: nada de lista.

- [ ] **Step 1: Tests:** `test_primeiro_uso_mostra_o_passo_de_cadastro`, `test_com_empresa_mostra_nome_e_cnpj`, `test_fonte_inacessivel_aparece_marcada` (pasta apagada → estado "não encontrada", sem exceção), `test_contagem_de_xml_so_conta_a_empresa` (pasta geral com 3 empresas → número da empresa única), `test_abrir_ultimo_abre_o_mais_recente_do_acervo`.
- [ ] **Step 2–4:** Run → FAIL; implementar; run → PASS. Captura nos dois temas.
- [ ] **Step 5: Commit** `Companion: uma empresa, XMLs por fontes (1.1.0-dev.38)` + CHANGELOG/README/`DIRETRIZES_INTERFACE.md`.

---

## Parte F — Full System: lista de SPEDs e fechamento (dev.39)

### Task 14: A lista de SPEDs gerados e validados

**Files:**
- Create: `sped_tables/dominio/painel_acervo.py`, `sped_tables/interface/telas/acervo.py`
- Modify: `sped_tables/infra/versoes.py` (`resumo_do_acervo`), `sped_tables/interface/telas/inicial.py` (Full usa a tabela no lugar das fichas por empresa), `sped_tables/interface/telas/inicio.py`
- Test: `tests/test_painel_acervo.py`, `tests/test_interface.py`

**Interfaces:**
- Produces em `versoes`: `resumo_do_acervo() -> dict[(cnpj, layout, periodo), {"versoes": int, "validada": bool, "alteracoes": int, "ultima": str}]` — **uma passada** pelo índice (não `listar` por período, que lê um arquivo por vez).
- Produces em `painel_acervo` (puro): `@dataclass(frozen=True) Celula(versao: int, validada: bool, alteracoes: int, atualizado_em: str)`; `@dataclass(frozen=True) Linha(cnpj, nome, periodo, icms: Celula | None, contrib: Celula | None)`; `montar(indice: list[dict], resumo: dict) -> list[Linha]` (uma por empresa × período); `filtrar(linhas, texto="", situacao="", de="", ate="") -> list[Linha]` com `situacao` em `""|"validado"|"nao_validado"|"so_icms"|"so_contrib"|"alterado_depois"`; `totais(linhas) -> {"empresas": n, "periodos": n, "validados": n, "pendentes": n}`.
- Produces: `TelaAcervo` — tabela empresa × período com colunas Empresa, CNPJ, Período, ICMS/IPI, Contribuições (versão, ✔ validada, nº de alterações), Atualizado em; **ordenável**, com busca por nome/CNPJ, filtros de situação e período e cartões de totais acima; duplo clique abre o arquivo. Cadastradas sem arquivo continuam aparecendo (a informação útil da cobertura de hoje).

- [ ] **Step 1: Write failing tests:** `test_montar_uma_linha_por_empresa_e_periodo`; `test_filtrar_por_situacao_validado`; `test_filtrar_busca_nome_ou_cnpj_sem_pontuacao`; `test_totais`; `test_empresa_cadastrada_sem_arquivo_aparece`; **`test_resumo_do_acervo_com_300_empresas_e_12_periodos_e_rapido`** (monta o índice sintético na pasta de dados temporária; `resumo_do_acervo` + `montar` em menos de 2 s — o limite é frouxo de propósito, o teste existe para pegar o custo quadrático); `test_tela_acervo_ordena_e_filtra` (digita na busca e confere as linhas visíveis); `test_duplo_clique_abre_o_arquivo`.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS; captura nos dois temas com ~40 empresas.
- [ ] **Step 5: Commit** `Full System: lista de SPEDs com status e filtros (1.1.0-dev.39)` + CHANGELOG/README.

### Task 15: Executável, autoteste e documentação

**Files:**
- Modify: `SPED Tables.spec` (tirar `ssl`, `_ssl`, `_hashlib` e as DLLs `libssl-`/`libcrypto-` das listas de exclusão; **`_sqlite3` não pode estar excluído**), `sped_tables/interface/autoteste.py`, `docs/ARQUITETURA.md`, `docs/DIRETRIZES_INTERFACE.md`, `docs/ROADMAP.md`, `docs/TESTES.md`, `README.md`, `CHANGELOG.md`, `tests/test_arquitetura.py` (`consulta_cnpj` e `indice_xml` na camada `infra`; `modos` no domínio)
- Test: `tests/test_arquitetura.py`

**Interfaces:**
- Produces: itens novos no `--autoteste`: *HTTPS disponível* (`ssl.create_default_context()` e `import _sqlite3` funcionam no executável — **sem rede**), *modo* (`--modo quick` abre a janela com os botões e **sem** `PainelAssistente`), *painel embutido* (um diálogo aberto no Quick é filho da tela e não ganhou barra própria) e *leitura por fontes* (300 XMLs de duas empresas, filtrados por uma, em processos filhos).

- [ ] **Step 1: Test:** `test_arquitetura` passa a conferir as camadas dos módulos novos (falha antes de registrá-los).
- [ ] **Step 2–3:** Ajustar o `.spec` e conferir o `build/manifesto_executavel.txt` (tamanho do executável sobe por causa do OpenSSL — registrar no CHANGELOG); escrever os itens do autoteste; atualizar a tabela de camadas e as docs (modos, fontes, consulta de CNPJ, lista de SPEDs).
- [ ] **Step 4: Run** a suíte inteira e `python ferramentas/gerar_executavel.py` → `autoteste: passou`.
- [ ] **Step 5: Commit** `Executável com HTTPS e autoteste dos modos (1.1.0-dev.39)`.

---

## Auto-revisão

- **Cobertura:** Quick (T2, T7–T9) · Companion (T12–T13, fontes T4–T6) · Full (T5–T6 sonda, T14) · fontes pasta+DB sem repetir (T4–T5) · vínculo documento→empresa sem processar as outras (T5) · lista melhorada (T14) · cadastro por API/SPED/XML (T10–T11) · "essas homes definem a forma de execução" (T1–T3, T13). Sem lacuna.
- **Consistência de tipos:** `FonteXml` nasce na T4 e é consumida na T5/T6/T13; `Sonda`/`ler_fontes` na T5 (T6, T13); `_empresa_da_sessao` na T7 (T12 completa o ramo `COMPANION`); `anfitriao_de_ferramentas` na T8 (T9); `Modo` na T1 (T2, T3). A T7 deixa o ramo `COMPANION` chamando `cadastro.empresa_unica`, que só existe na T12 — **a T7 cria o stub que devolve `None`** e a T12 o completa.
- **Proporção:** o plano descreve decisões, assinaturas e testes; os corpos ficam com quem implementa.
- **Ordem e entregas:** cada parte fecha com a suíte verde e uma versão `dev.N` que o usuário pode abrir; A e B não mudam o comportamento do Full (teste `test_full_continua_igual` e `test_ler_pasta_fiscal_nao_mudou` protegem).
