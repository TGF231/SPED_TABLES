# Versões do arquivo — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** guardar toda versão de um arquivo que passou pelo programa (importações e salvamentos), com as alterações de cada salvamento, comparação, restauração e limpeza.

**Architecture:** o domínio calcula as alterações entre dois textos SPED (`dominio/alteracoes.py`). A infraestrutura guarda as versões por período (`infra/versoes.py`), e `infra/arquivos.py` continua como fachada do acervo, com as funções públicas de hoje. A `aplicacao/sessao.py` decide quando nasce uma versão e de qual ela partiu. A interface ganha um diálogo de versões e um de limpeza.

**Tech Stack:** Python 3.15, PyQt6, `difflib`, `hashlib`, unittest.

**Spec:** `docs/superpowers/specs/2026-11-10-versoes-do-arquivo-design.md`

## Global Constraints

- Tudo em pt-BR (código, comentários, mensagens).
- A cópia de cada versão é **byte a byte** o arquivo em disco (`shutil.copyfile`), nunca texto gerado.
- O JSON é gravado por `dados.gravar_json` e lido por `dados.ler_json_do_usuario`.
- Arquivar nunca impede abrir nem salvar: uma falha vira aviso (`Sessao._arquivar`).
- A igualdade de conteúdo é pelo SHA-256 dos bytes.
- A limpeza só toca nos salvamentos (`salvamento`/`restauracao`) de período com versão validada, e preserva a 1ª importação, toda importação, toda validada e a mais recente.
- Testes usam `tests/fabrica.py` (`icms_basico`, `PastaTemporaria`, `CNPJ_TESTE`) e a variável `SPED_TABLES_DADOS`; nada de dado de cliente.
- Antes de cada commit roda a suíte: `.venv\Scripts\python -m unittest discover -s tests -t .`
- Trailer de commit: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`
- SemVer: `1.1.0-dev.21` com entrada no CHANGELOG (última tarefa).

## Review Focus

1. Uma linha incluída no meio do arquivo **não** pode fazer as seguintes aparecerem como alteradas (teste na Tarefa 1).
2. Reabrir pelo histórico a própria cópia de uma versão não cria versão nem trunca o arquivo, porque origem == destino (teste na Tarefa 2).
3. Um acervo antigo (`arquivos/<CNPJ>/<L>_<P>.txt`) continua aparecendo no histórico, na tela inicial e no *Remover* depois da migração (teste na Tarefa 2).
4. Salvar depois de restaurar grava no caminho do arquivo aberto, não por cima da cópia da versão (teste na Tarefa 3).
5. Se a versão base não tem mais arquivo (foi limpa), salvar ainda cria versão, com as alterações vazias e uma observação, sem levantar exceção (teste na Tarefa 3).

---

### Tarefa 1: Cálculo das alterações (domínio)

**Files:**
- Create: `sped_tables/dominio/alteracoes.py`
- Test: `tests/test_alteracoes.py`

**Interfaces:**
- Produces:
  - `comparar(antes: list[str], depois: list[str], layout: str | None) -> list[dict]`. Cada item tem `{"tipo": "campo"|"incluido"|"removido", "reg": str, "linha": int, ...}`. Em `"campo"` vêm também `"campo": str`, `"de": str` e `"para": str`, e `linha` é a linha (1-based) em `depois`. Em `"incluido"`, `linha` está em `depois`; em `"removido"`, está em `antes`; os dois trazem `"conteudo": str` (a linha inteira).
  - `resumir(alteracoes: list[dict]) -> list[tuple[str, str, str, int]]`, com tuplas `(reg, campo_ou_"", tipo, quantidade)` ordenadas por reg e campo.
  - `linhas_de(caminho: str) -> list[str]`: lê em latin-1 (aceita todo byte), sem as quebras de linha e sem linhas vazias.

- [ ] **Step 1: Testes** em `tests/test_alteracoes.py`:
  - `test_iguais_sem_alteracao`: `comparar(L, L, "ICMS") == []`.
  - `test_campo_alterado`: muda o `VL_ITEM` de um `|C170|…|` e espera um item `tipo="campo"` com `reg="C170"`, `campo="VL_ITEM"` e os valores `de`/`para` certos.
  - `test_inclusao_no_meio_nao_desloca`: insere uma linha `|0190|UN|UNIDADE|` no meio e espera **exatamente** um item, `incluido`.
  - `test_remocao`: remove uma linha e espera um item `removido`, com o conteúdo dela.
  - `test_registro_trocado`: troca a linha por outra de reg diferente e espera `removido` + `incluido`.
  - `test_sem_leiaute_usa_campo_nn`: com `layout=None`, o nome é o de `sped_layouts.campos(reg, None, n)[i]`.
  - `test_resumir_agrupa`: dois `VL_ITEM` alterados viram `("C170", "VL_ITEM", "campo", 2)`.
- [ ] **Step 2:** rodar e ver falhar (`ModuleNotFoundError`).
- [ ] **Step 3: Implementar.** `difflib.SequenceMatcher(None, antes, depois, autojunk=False).get_opcodes()`. Em `replace`, casa as linhas por posição dentro do bloco: com o mesmo REG, compara campo a campo (os campos são `linha.split("|")[1:-1]`, índice 0 = REG; o campo a mais de um lado sai como `de=""` ou `para=""`); com REG diferente, ou sem par, vira `removido`/`incluido`. Os nomes vêm de `sped_layouts.campos(reg, layout, n)`, com uma cache por `(reg, n)`.
- [ ] **Step 4:** testes passando.
- [ ] **Step 5:** suíte + commit `Versões: cálculo das alterações entre dois arquivos`.

### Tarefa 2: Guarda das versões e acervo como fachada (infra)

**Files:**
- Create: `sped_tables/infra/versoes.py`
- Modify: `sped_tables/infra/arquivos.py` (`arquivar`, `caminho_copia`, `remover`, `carregar_indice`, docstring)
- Test: `tests/test_versoes.py`; `tests/test_arquivos.py` continua passando sem mudança de asserção

**Estrutura em disco:** `arquivos/<CNPJ>/<LEIAUTE>_<AAAAMM>/` com `versoes.json` (lista de versões) e, por versão, `v0001.txt` e, quando houver, `v0001.alteracoes.json`. O `arquivos/indice.json` continua com uma entrada por período; nela o `"arquivo"` aponta a versão mais recente, e há os campos novos `"versao"` (número da mais recente) e `"versoes"` (quantas são).

**Interfaces:**
- Consumes: `alteracoes.comparar`, `alteracoes.linhas_de`.
- Produces (em `versoes`):
  - `ORIGENS = {"importacao": "importado", "salvamento": "salvo pelo sistema", "restauracao": "restauração"}`
  - `pasta(cnpj, layout, periodo) -> str`
  - `listar(cnpj, layout, periodo) -> list[dict]`. Cada versão traz `numero`, `origem`, `sha256`, `tamanho`, `registros`, `criada_em` (`"%Y-%m-%d %H:%M:%S"`), `caminho_origem`, `base` (int|None), `restaurada` (int|None), `acoes` (list[str]), `n_alteracoes` (int), `validada_em` (str|None), `arquivo_removido` (bool) e `observacao` (str).
  - `caminho(cnpj, layout, periodo, numero) -> str`
  - `registrar(arquivo, cnpj, layout, periodo, origem, registros=0, base=None, restaurada=None, acoes=(), observacao="") -> tuple[dict, bool]`. Calcula o SHA-256 de `arquivo`. Se ele já está no período, devolve `(essa_versao, False)` sem copiar. Senão copia para `v%04d.txt` (sem copiar quando origem == destino) e, havendo `base` com arquivo, calcula as alterações contra ela e grava o `.alteracoes.json`. Base sem arquivo dá alterações vazias e `observacao="versão base sem arquivo (limpeza)"`. Devolve `(nova, True)`.
  - `alteracoes(cnpj, layout, periodo, numero) -> list[dict]`
  - `sha256(arquivo) -> str`
  - `migrar(cnpj, layout, periodo, arquivo_antigo) -> dict`: transforma a cópia antiga na versão 1, `origem="importacao"`, `observacao="anterior às versões"`; move o arquivo (`os.replace`) só depois de gravar o `versoes.json`.
- Produces (em `arquivos`, assinaturas mantidas e ampliadas):
  - `arquivar(doc, caminho_origem=None, motivo="abertura", base=None, restaurada=None, acoes=())`. O `motivo` vira a origem: `abertura → importacao`, `salvamento → salvamento`, e `salvamento` com `restaurada` → `restauracao`. A entrada devolvida ganha `"versao"` e `"nova"`.
  - `caminho_copia(cnpj, layout, periodo)` → caminho da versão mais recente.
  - `remover(...)` apaga a pasta inteira do período (`shutil.rmtree`).
  - `carregar_indice()` migra, uma vez, cada entrada cujo `"arquivo"` termine em `.txt` direto na pasta do CNPJ.

- [ ] **Step 1: Testes** em `tests/test_versoes.py`, com pasta de dados própria como `tests/test_arquivos.py`:
  - `test_abrir_duas_vezes_uma_versao`: dois `arquivar(doc, origem)` → `listar(...)` com 1 item e `nova` False na segunda.
  - `test_exportacao_nova_vira_versao_2`: o mesmo período com outro conteúdo → 2 versões, ambas `importacao`.
  - `test_salvamento_com_base_tem_alteracoes`: arquivo alterado, `motivo="salvamento", base=1` → `n_alteracoes == len(versoes.alteracoes(..., 2)) > 0`.
  - `test_reabrir_a_propria_copia`: `arquivar(SpedDocument.carregar(caminho_copia(...)), caminho_copia(...))` não cria versão e o arquivo mantém o tamanho.
  - `test_migracao_do_acervo_antigo`: monta `arquivos/<CNPJ>/ICMS_202608.txt` + um `indice.json` antigo à mão → `historico()` traz o período com `existe=True`, `listar` traz 1 versão com a observação, e `remover` apaga a pasta.
  - `test_indice_aponta_a_mais_recente`: depois de 2 versões, `historico()[0]["versao"] == 2`.
- [ ] **Step 2:** ver falhar.
- [ ] **Step 3:** implementar `versoes.py` e a fachada em `arquivos.py`. Também a docstring do módulo (uma pasta por período, com as versões).
- [ ] **Step 4:** `tests/test_versoes.py`, `tests/test_arquivos.py` e `tests/test_robustez.py` passando.
- [ ] **Step 5:** suíte + commit `Versões: guarda por período, com migração do acervo`.

### Tarefa 3: Sessão sabe de qual versão partiu; restaurar e comparar (aplicação)

**Files:**
- Modify: `sped_tables/aplicacao/sessao.py`
- Test: `tests/test_sessao.py` (criar a classe `TestVersoes` se o arquivo existir; senão criar o arquivo)

**Interfaces:**
- Consumes: `arquivos.arquivar(..., base=, restaurada=, acoes=)` e `versoes.caminho`/`versoes.listar`/`versoes.alteracoes`; `alteracoes.comparar`/`linhas_de`.
- Produces (em `Sessao`):
  - atributos `versao: int | None` (de qual versão a sessão partiu), `restaurada: int | None` e `acoes: list[str]`;
  - `marcar_alterado(acao: str = "")`, que acrescenta o rótulo (sem repetir) a `acoes`;
  - `abrir` guarda `versao = entrada["versao"]`; `salvar` passa `base=self.versao`, `restaurada` e `acoes`, e depois atualiza `versao`, zera `restaurada` e limpa `acoes`;
  - `chave() -> tuple[str, str, str] | None`, o `(cnpj, layout, periodo)` do doc aberto;
  - `versoes() -> list[dict]`, as versões do período aberto (lista vazia sem chave);
  - `restaurar(numero: int)`: carrega a cópia da versão, põe `doc.caminho = self.caminho`, `alterado = True` e `restaurada = numero`, e mantém `versao` (a base das alterações é a versão que estava aberta). Levanta `FileNotFoundError` com uma mensagem em pt-BR se a limpeza removeu o arquivo.
  - função de módulo `comparar_versoes(cnpj, layout, periodo, a: int, b: int) -> list[dict]`, que levanta `FileNotFoundError` (mensagem em pt-BR) se alguma das duas não tem arquivo.
  - `fechar` zera `versao`, `restaurada` e `acoes`.

- [ ] **Step 1: Testes:** `test_abrir_guarda_versao`; `test_salvar_cria_versao_com_base`, que confere `base == 1` e `n_alteracoes > 0`; `test_salvar_sem_mudanca_nao_cria_versao`; `test_restaurar_e_salvar_grava_no_caminho_aberto`, que confere que o arquivo do usuário recebe o conteúdo da v1, a nova versão tem `origem == "restauracao"` e `restaurada == 1`, e a cópia v1 continua igual; `test_base_limpa_nao_impede_salvar`, que apaga a `v0001.txt`, salva, e espera uma versão nova com a observação; `test_comparar_versoes`; `test_acoes_registradas`.
- [ ] **Step 2:** ver falhar.
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** testes passando.
- [ ] **Step 5:** suíte + commit `Versões: sessão, restaurar e comparar`.

### Tarefa 4: Validada e limpeza (infra)

**Files:**
- Modify: `sped_tables/infra/versoes.py`
- Test: `tests/test_versoes.py`

**Interfaces:**
- Produces:
  - `marcar_validada(cnpj, layout, periodo, numero, validada=True) -> dict`, que grava ou zera `validada_em`.
  - `class Limpeza` com `arquivos: list[tuple[str, str, str, int]]` (`cnpj`, `layout`, `periodo`, `numero`), `periodos: int`, `bytes: int`.
  - `previa_limpeza() -> Limpeza`, que percorre o `indice.json`.
  - `limpar(previa: Limpeza) -> int`: apaga as cópias, marca `arquivo_removido=True`, mantém o `.alteracoes.json` e devolve quantas apagou.

- [ ] **Step 1: Testes:** `test_limpeza_so_em_periodo_validado`; `test_limpeza_preserva_pontas`, com importação, 3 salvamentos, a v3 validada e a v5 mais recente, onde só a v2 e a v4 saem; `test_limpeza_mantem_alteracoes`; `test_previa_conta_bytes`; `test_desmarcar_validada`.
- [ ] **Step 2:** ver falhar.
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** testes passando.
- [ ] **Step 5:** suíte + commit `Versões: marca de validada e limpeza`.

### Tarefa 5: Interface, autoteste e documentação

**Files:**
- Create: `sped_tables/interface/dialogos/versoes.py` (`DialogoVersoes`, `DialogoAlteracoes`)
- Modify: `sped_tables/interface/acoes.py` (duas linhas), o controlador do arquivo (`interface/controladores/arquivo.py`, métodos `versoes_do_arquivo` e `limpar_versoes`), `sped_tables/interface/autoteste.py` (item *versões do arquivo*), `README.md`, `CHANGELOG.md`, `sped_tables/version.py` → `1.1.0-dev.21`, `CLAUDE.md` (a seção do acervo, se houver menção de "uma cópia por período")
- Test: `tests/test_interface.py`, que já dispara toda ação nos dois leiautes; acrescentar um teste que abre o `DialogoVersoes` com 2 versões e confere 2 linhas.

**Ações:**
- `Acao("act_versoes", "Versões do arquivo…", "versoes_do_arquivo", ARQUIVO, MENU_RAIZ)`, no menu de arquivo, junto de salvar.
- `Acao("act_limpar_versoes", "Limpar versões antigas…", "limpar_versoes", SEMPRE, MENU_CONFIG)`.

**DialogoVersoes:** uma tabela com nº, data, origem, registros, tamanho, alterações, validada e observação (cores pelos tokens do tema, nunca literais). Botões:
- *Ver alterações…* abre o `DialogoAlteracoes`: em cima, o resumo de `resumir`; embaixo, o detalhe do grupo escolhido, até 2.000 linhas, com aviso de que há mais.
- *Comparar…* com exatamente 2 linhas selecionadas, abre o `DialogoAlteracoes` com `comparar_versoes`.
- *Restaurar* pergunta (modal) se o arquivo tem alteração pendente e depois chama `sessao.restaurar`.
- *Marcar como validada no PVA* / *Desmarcar*.

Tudo abre por `comum.abrir_janela`, e o resultado é avisado por `comum.informar`.

**Limpeza:** `limpar_versoes` monta a `previa_limpeza()`. Sem nada a apagar, `informar` diz "nada a limpar". Com algo, faz uma pergunta modal: "Apagar N arquivos de P períodos (X MB)? As alterações continuam no histórico." Botões escritos à mão, sem botão padrão.

- [ ] **Step 1:** teste do diálogo e as duas linhas de ação; ver falhar.
- [ ] **Step 2:** implementar diálogos, controlador e autoteste (grava 2 versões numa pasta de dados temporária e confere `listar`).
- [ ] **Step 3:** `tests/test_interface.py` + suíte passando.
- [ ] **Step 4:** README (o que as versões guardam e como a limpeza funciona), CHANGELOG `1.1.0-dev.21`, `version.py`.
- [ ] **Step 5:** commit `Versões do arquivo (1.1.0-dev.21)`.
