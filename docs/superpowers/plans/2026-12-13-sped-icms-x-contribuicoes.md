# SPED ICMS × SPED PIS/COFINS — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** comparar o EFD ICMS/IPI e o EFD Contribuições do mesmo estabelecimento e mês, e levar ao outro arquivo — com prévia — as correções de campo em comum feitas em qualquer um deles.

**Architecture:** o domínio extrai de cada arquivo os **fatos em comum** (um dicionário `(seção, chave, campo) → valor`), compara, deriva mudanças entre duas versões e as aplica num documento. A aplicação acha o outro arquivo no acervo, deriva do histórico de versões o que foi corrigido e grava o outro arquivo. A interface tem uma tela de comparação e dois ganchos: depois de salvar e depois de importar.

**Tech Stack:** Python 3.15, PyQt6, unittest (`python -m unittest`).

**Spec:** `docs/superpowers/specs/2026-12-12-sped-icms-x-contribuicoes-design.md`

## Global Constraints

- Tudo em pt-BR; nomes de módulo seguem o rótulo da ação: `comparacao_impostos` (nunca "irmão").
- Camadas: `dominio/comparacao_impostos.py` sem Qt nem disco; `aplicacao/comparacao_impostos.py` com acervo e gravação; interface só apresenta (`tests/test_arquitetura.py`).
- Impostos nunca comparados nem levados; inclusão e remoção de nota/item nunca levadas.
- Números comparados por `comparacao_sped._igual` e chaves por `comparacao_sped._norm_chave` (reaproveitar, não reescrever).
- Cálculo que grava chama `_exigir_numeros` antes do primeiro `set_valor`; muitos registros em `with doc.lote():`.
- Gravação pelo `SpedDocument.salvar` (atômica); JSON pelo `dados.gravar_json`.
- Ação com `pronta=False` (grava em arquivo fiscal sem ensaio no PVA).
- Janela solta por `comum.abrir_janela`; aviso por `comum.informar`; slot nunca deixa exceção escapar.
- Sem dado de cliente em código, teste, commit ou doc; testes com `tests/fabrica.py`.
- Versão `1.1.0-dev.52`, CHANGELOG, README e ROADMAP na última tarefa; suíte inteira antes de cada commit (falha esperada só `test_mesmas_tabelas`).

## Decisão do plano sobre a spec (para a pessoa conferir)

A spec pede, no passo 2 de "Levar", um JSON de **pendências**. O plano não cria esse estado: a pendência é **derivada do histórico** — `corrigidos(...)` compara a primeira versão importada com a última de cada arquivo. Uma correção recusada continua aparecendo (na comparação, com a direção sugerida, e na oferta ao importar o outro arquivo), e o que já foi levado volta como "já está" e some da prévia. Um estado a menos para ficar fora de sincronia; o custo é não guardar o "não, nunca" de quem recusou de propósito (a linha continua na comparação).

## Review Focus

1. Matriz com filiais: um Contribuições com dois C010 e dois arquivos ICMS — cada ICMS só vê e só recebe o bloco do seu CNPJ (Tarefa 1 e 4).
2. Outro arquivo alterado depois da última versão (editado fora, ou aberto em outra instância): nada é gravado e o aviso diz por quê (Tarefa 4).
3. Item casado por nota + NUM_ITEM com COD_ITEM diferente nos dois arquivos: não é a mesma linha — conflito, nunca troca (Tarefa 2/3).
4. Companion de filial abrindo o Contribuições da matriz: hoje é recusado por CNPJ diferente; tem de abrir quando a raiz bate (Tarefa 5).
5. Arquivo sem CNPJ no 0000 ou sem versão no acervo (Quick, ou acervo desligado): a comparação manual funciona e o levar não é oferecido, sem exceção (Tarefa 4/5).

---

### Task 1: Fatos em comum

**Files:**
- Create: `sped_tables/dominio/comparacao_impostos.py`
- Test: `tests/test_comparacao_impostos.py`

**Interfaces:**
- Produces:
  - `SECOES = ("notas", "itens", "0200", "0150")`; `CAMPOS = {"notas": ("COD_SIT","DT_DOC","DT_E_S","VL_DOC","VL_MERC","VL_DESC"), "itens": ("COD_ITEM","QTD","UNID","VL_ITEM","VL_DESC","CFOP"), "0200": ("DESCR_ITEM","COD_NCM","TIPO_ITEM","UNID_INV"), "0150": ("NOME","IE","COD_MUN")}`
  - `estabelecimentos(doc) -> list[str]`: ICMS → `[CNPJ do 0000]`; CONTRIB → CNPJ de cada C010, na ordem.
  - `@dataclass Fatos`: `layout: str`, `cnpj: str`, `valores: dict[tuple(secao, chave, campo), str]`, `notas: dict[chave, dict]` (`ind_oper`, `cod_sit`, `modelo`, `tem_itens`), `registros: dict[tuple(secao, chave), Registro]`, `nfce: dict[chave, float] | None` (None = não comparável), `ambiguas: set[chave]`.
  - `fatos(doc, cnpj) -> Fatos`.
- Chaves: nota = `CHV_NFE` normalizada; sem chave, `"mod|ser|num|ind_oper|cnpj_ou_cpf_do_participante"` (participante pelo 0150 do mesmo bloco); chave repetida vai para `ambiguas` e sai de `valores`. Item = `(chave_nota, NUM_ITEM normalizado)`. 0200 = `COD_ITEM`. 0150 = CNPJ, senão CPF; o mesmo documento em dois códigos → `ambiguas`.
- No CONTRIB só entram os C100 filhos do C010 com `CNPJ == cnpj` e os 0150/0200 filhos do 0140 com esse CNPJ (se não houver 0140, os do bloco 0).
- `nfce`: ICMS — por C100 modelo 65, Σ (VL_OPR − VL_ICMS_ST − VL_IPI) do C190; CONTRIB — Σ VL_OPR do C175 por C100 modelo 65; CONTRIB com C180/C181/C185/C490 ou F500/F550 e nenhum C175 → `None`.

- [ ] **Step 1: testes que falham** (`TestFatos`)
  - `test_icms_basico`: com `fabrica.icms_basico()`, `f.valores[("notas", CHV, "VL_DOC")] == "30,00"`, `("itens", (CHV, "1"), "CFOP") → "1102"`, `("0200", "P1", "COD_NCM") → "21069090"`, `("0150", "11444777000161", "NOME") → "FORNECEDOR TESTE"`.
  - `test_contrib_so_o_bloco_do_estabelecimento`: Contribuições com dois C010 (CNPJ_TESTE e outro CNPJ da mesma raiz, cada um com uma nota de chave própria); `fatos(doc, CNPJ_TESTE)` traz só a nota do primeiro; `estabelecimentos(doc)` devolve os dois.
  - `test_chave_sem_chv_usa_participante`: duas notas sem `CHV_NFE`, mesmo modelo/série/número, participantes de CNPJ diferentes → duas chaves distintas; mesmo participante repetido → a chave cai em `ambiguas`.
  - `test_nfce_consolidada_nao_comparavel`: Contribuições com C180 e sem C175 → `nfce is None`.
- [ ] **Step 2:** `.venv/Scripts/python -m unittest tests.test_comparacao_impostos -v` → FAIL (módulo inexistente).
- [ ] **Step 3:** implementar `estabelecimentos`, `Fatos`, `fatos` em `sped_tables/dominio/comparacao_impostos.py` (índices sempre por `doc._ix`).
- [ ] **Step 4:** o mesmo comando → PASS.
- [ ] **Step 5:** suíte inteira; commit `Comparação ICMS × PIS/COFINS: fatos em comum`.

### Task 2: Comparar e derivar mudanças

**Files:**
- Modify: `sped_tables/dominio/comparacao_impostos.py`
- Test: `tests/test_comparacao_impostos.py`

**Interfaces:**
- Consumes: `Fatos`, `fatos`, `CAMPOS` (Task 1).
- Produces:
  - `@dataclass Diferenca`: `secao`, `chave`, `campo` (`""` quando a linha inteira falta), `icms`, `contrib`, `tipo` ∈ `"diferenca" | "so_icms" | "so_contrib" | "a_conferir" | "esperado" | "nao_comparavel"`, `direcao` ∈ `"icms→contrib" | "contrib→icms" | None`.
  - `comparar(icms: Fatos, contrib: Fatos, corrigidos_icms=frozenset(), corrigidos_contrib=frozenset()) -> list[Diferenca]` — ordenada por seção (`SECOES` + `"nfce"`) e chave.
  - `@dataclass Mudanca`: `secao`, `chave`, `campo`, `de`, `para`.
  - `mudancas(antes: Fatos, depois: Fatos) -> list[Mudanca]` — só fatos presentes nos dois com valor diferente (`_igual` falso).
  - `fatos_alterados(antes: Fatos, depois: Fatos) -> frozenset[tuple(secao, chave, campo)]` — as chaves de `mudancas`.
- Regras de `comparar`:
  - nota só no ICMS: entrada (`ind_oper "0"`) → `a_conferir`; saída → `so_icms`. Nota só no Contribuições → `so_contrib`.
  - item só no Contribuições de nota de saída de emissão própria sem itens no ICMS (`tem_itens` falso no ICMS) → `esperado`.
  - DT_DOC/DT_E_S com `cod_sit` 01 ou 07 em qualquer lado → não é diferença (fora da lista).
  - item com COD_ITEM diferente → uma `Diferenca` de campo `COD_ITEM` e **nenhuma** dos outros campos do item.
  - `nfce`: com os dois `nfce` não-None, diferença > 0,005 por nota → `diferenca` na seção `"nfce"`, campo `"VL_OPR"`; com algum None → uma linha `nao_comparavel`.
  - `direcao`: chave do fato em `corrigidos_icms` e não em `corrigidos_contrib` → `"icms→contrib"`; o inverso → `"contrib→icms"`; nos dois ou em nenhum → None. Seção `"nfce"` sempre None.

- [ ] **Step 1: testes que falham** (`TestComparar`, com um par `_par()` montado no teste: o ICMS de `icms_basico()` e um Contribuições com a mesma nota/chave e itens)
  - `test_par_igual_sem_diferencas`: `comparar(...) == []`.
  - `test_cfop_diferente`: CFOP do item 1 trocado no ICMS → uma `Diferenca("itens", (CHV,"1"), "CFOP", "1403", "1102", "diferenca", None)`.
  - `test_direcao_pelo_historico`: o mesmo, com `corrigidos_icms={("itens",(CHV,"1"),"CFOP")}` → `direcao == "icms→contrib"`.
  - `test_entrada_so_no_icms_a_conferir` e `test_extemporaneo_sem_diferenca_de_data` (COD_SIT 01, DT_DOC diferente → nada).
  - `test_cod_item_diferente_nao_compara_o_resto`: COD_ITEM e VL_ITEM diferentes no item 1 → só a linha do COD_ITEM.
  - `test_mudancas_entre_versoes`: `mudancas(fatos(antes), fatos(depois))` com CFOP e VL_DOC alterados → as duas `Mudanca`, com `de`/`para`.
- [ ] **Step 2:** `.venv/Scripts/python -m unittest tests.test_comparacao_impostos -v` → FAIL nos novos.
- [ ] **Step 3:** implementar `Diferenca`, `comparar`, `Mudanca`, `mudancas`, `fatos_alterados`.
- [ ] **Step 4:** o mesmo comando → PASS.
- [ ] **Step 5:** suíte inteira; commit `Comparação ICMS × PIS/COFINS: comparar e mudanças`.

### Task 3: Aplicar mudanças num documento

**Files:**
- Modify: `sped_tables/dominio/comparacao_impostos.py`
- Test: `tests/test_comparacao_impostos.py`

**Interfaces:**
- Consumes: `fatos`, `Mudanca` (Tasks 1–2); `SpedDocument._exigir_numeros`, `lote`, `set_valor`, `consolidar_c190`, `recalcular_totais_c100`, `recalcular_e110`, `recalcular_bloco_m`.
- Produces:
  - `@dataclass Aplicacao`: `aplicadas: list[Mudanca]`, `ja_estavam: list[Mudanca]`, `conflitos: list[tuple[Mudanca, str]]` (motivo legível), `refeito: list[str]`, `avisos: list[str]`.
  - `previa(doc, cnpj, mudancas) -> Aplicacao` — classifica sem alterar nada.
  - `aplicar(doc, cnpj, mudancas, refazer=True) -> Aplicacao` — mesma classificação, grava as `aplicadas`.
- Classificação de cada mudança no documento-alvo: fato ausente ou chave em `ambiguas` → conflito "não existe neste arquivo"; valor atual `_igual` ao `para` → `ja_estavam`; `_igual` ao `de` → aplica; outro → conflito "neste arquivo está X (gerado em outra data ou corrigido de outro jeito)". `COD_ITEM` novo sem 0200 no alvo, ou `UNID` sem 0190 → conflito "não está no cadastro deste arquivo".
- Valores gravados como vieram (`para` já está no formato SPED do outro arquivo; número passa por `_fmt_val`/`_fmt_qtd` conforme o campo).
- Com `refazer`: no ICMS, para cada nota com item alterado em VL_ITEM/VL_DESC/QTD/CFOP → `consolidar_c190` + `recalcular_totais_c100`, e `recalcular_e110()` uma vez se alguma nota foi refeita (`refeito` diz o quê). No CONTRIB, com item alterado → `recalcular_bloco_m()`; recusa dele vira `avisos` (a gravação dos fatos continua).

- [ ] **Step 1: testes que falham** (`TestAplicar`)
  - `test_aplica_quando_o_valor_e_o_de_antes`: mudança CFOP 1102→1403 num ICMS com 1102 → `aplicadas` 1, item com 1403 e C190 refeito com CFOP 1403.
  - `test_ja_esta`: alvo já com 1403 → `ja_estavam` 1, nada muda (`gerar_texto()` igual).
  - `test_conflito_valor_diferente`: alvo com 2102 → conflito, item continua 2102.
  - `test_cod_item_sem_cadastro_e_conflito`: COD_ITEM P1→P9 sem 0200 P9 → conflito.
  - `test_previa_nao_altera`: `previa` com mudança aplicável → texto do documento igual antes e depois.
- [ ] **Step 2:** `.venv/Scripts/python -m unittest tests.test_comparacao_impostos -v` → FAIL nos novos.
- [ ] **Step 3:** implementar `Aplicacao`, `previa`, `aplicar`.
- [ ] **Step 4:** o mesmo comando → PASS.
- [ ] **Step 5:** suíte inteira; commit `Comparação ICMS × PIS/COFINS: aplicar no outro arquivo`.

### Task 4: Outro arquivo, histórico e gravação (aplicação + sessão)

**Files:**
- Create: `sped_tables/aplicacao/comparacao_impostos.py`
- Modify: `sped_tables/aplicacao/sessao.py` (`abrir`, `salvar`)
- Test: `tests/test_comparacao_impostos_aplicacao.py`

**Interfaces:**
- Consumes: Tasks 1–3; `arquivos.carregar_indice`, `arquivos.identificar`, `arquivos.arquivar`, `versoes.listar`, `versoes.sha256`, `SpedDocument.carregar`.
- Produces:
  - `@dataclass Outro`: `cnpj`, `layout`, `periodo`, `numero` (última versão), `caminho_versao`, `caminho_origem`, `sha` (da última versão).
  - `outros(cnpj, layout, periodo) -> list[Outro]` — entradas do acervo do outro leiaute, mesmo período e mesma raiz (8 dígitos). Do ICMS: o Contribuições cujo `estabelecimentos` contém o `cnpj`. Do CONTRIB: um ICMS por estabelecimento achado.
  - `corrigidos(cnpj, layout, periodo, cnpj_estab) -> frozenset` — `fatos_alterados` entre a primeira versão existente de origem `"importacao"` e a última (vazio se só há uma, ou se nenhuma tem arquivo).
  - `mudancas_desde_importacao(outro: Outro, cnpj_estab) -> list[Mudanca]` — o mesmo par de versões, como `Mudanca`.
  - `class OutroIndisponivel(Exception)` — mensagem pronta para a pessoa.
  - `levar(outro: Outro, cnpj_estab, mudancas, caminho_aberto, rotulo) -> Aplicacao`: recusa (`OutroIndisponivel`) se `caminho_origem` não existe, se é o `caminho_aberto`, ou se `versoes.sha256(caminho_origem) != outro.sha`; senão carrega, `aplicar`, `salvar(caminho_origem)` e `arquivar(doc, caminho_origem, motivo="salvamento", base=outro.numero, acoes=[rotulo])`. Com nenhuma `aplicadas`, não grava.
  - Na `Sessao`: `self.fatos_base: dict[str, Fatos]` (por estabelecimento), preenchido em `abrir` (e em `restaurar`, do documento restaurado); `class ArquivoMudouPorFora(Exception)`; `salvar(caminho=None, descartar_invalidas=False, sobrescrever=False)` levanta `ArquivoMudouPorFora` quando grava no próprio `self.caminho`, ele existe, há versão de partida com `sha256` e o disco não bate — antes de gravar qualquer coisa. Depois de salvar, `fatos_base` passa a ser o do documento salvo (é a nova base).
  - Na `Sessao`: `mudancas_do_salvamento: dict[str, list[Mudanca]]` — `mudancas(base, atual)` por estabelecimento, calculado em `salvar` **antes** de trocar a base.
- O rótulo da ação levado é `"Correções do SPED %s" % ("ICMS/IPI" | "PIS/COFINS")` (do leiaute de origem).

- [ ] **Step 1: testes que falham** (pasta de dados temporária como nos testes de `versoes`; `PastaTemporaria`)
  - `test_outros_casa_pela_raiz_e_pelo_c010`: ICMS de CNPJ_TESTE e Contribuições da matriz (mesma raiz, C010 com CNPJ_TESTE) arquivados → `outros(...)` do ICMS devolve o Contribuições; de um ICMS de outra raiz, `[]`.
  - `test_levar_grava_e_vira_versao`: levar CFOP para o Contribuições arquivado → arquivo de origem com o CFOP novo e `versoes.listar` com uma versão a mais, `acoes == ["Correções do SPED ICMS/IPI"]`.
  - `test_levar_recusa_se_mudou_por_fora`: arquivo de origem editado depois do arquivamento → `OutroIndisponivel`, arquivo intacto.
  - `test_levar_recusa_se_aberto`: `caminho_aberto == caminho_origem` → `OutroIndisponivel`.
  - `test_corrigidos_pelo_historico`: importar, salvar com CFOP trocado → `corrigidos(...)` contém `("itens",(CHV,"1"),"CFOP")`.
  - `test_salvar_confere_o_disco`: abrir pela `Sessao`, alterar o arquivo no disco por fora, `salvar()` → `ArquivoMudouPorFora`; `salvar(sobrescrever=True)` grava.
  - `test_mudancas_do_salvamento`: abrir, trocar CFOP, salvar → `sessao.mudancas_do_salvamento[CNPJ_TESTE]` com a mudança; salvar de novo sem mudar → vazio.
- [ ] **Step 2:** `.venv/Scripts/python -m unittest tests.test_comparacao_impostos_aplicacao -v` → FAIL.
- [ ] **Step 3:** implementar o módulo da aplicação e as mudanças da `Sessao`.
- [ ] **Step 4:** o mesmo comando e `tests.test_sessao` (ou o arquivo de testes da sessão existente) → PASS.
- [ ] **Step 5:** suíte inteira; commit `Comparação ICMS × PIS/COFINS: outro arquivo e gravação`.

### Task 5: Tela, ganchos e documentação

**Files:**
- Create: `sped_tables/interface/dialogos/comparacao_impostos.py`
- Modify: `sped_tables/interface/acoes.py`, `sped_tables/interface/controladores/gerais.py` (ação e ganchos), `sped_tables/interface/controladores/arquivo.py` (`_gravar`, `_carregado`, verificação do Companion), `tests/test_acoes.py`, `sped_tables/version.py`, `CHANGELOG.md`, `README.md`, `docs/ROADMAP.md`, `CLAUDE.md` (seção curta "SPED ICMS × SPED PIS/COFINS")
- Test: `tests/test_comparacao_impostos_tela.py`

**Interfaces:**
- Consumes: Tasks 1–4.
- Produces:
  - `Acao("act_comparar_impostos", "Comparar com o SPED do outro imposto…", "comparar_impostos", ARQUIVO, GRUPO_NOTAS, pronta=False, descricao="Compara as notas, itens e cadastros com o SPED do outro imposto do mesmo mês e leva as correções de um para o outro.")`.
  - `DialogoComparacaoImpostos(pai, doc, outro_doc, diferencas, pode_levar: bool)`: seções Notas, Itens, Cadastros (0200 e 0150), NFC-e, cada linha com o valor de cada lado e a direção (combo `ICMS → PIS/COFINS`, `PIS/COFINS → ICMS`, `Não corrigir`, padrão = `direcao` ou `Não corrigir`); `a_conferir`/`esperado`/`nao_comparavel` sem combo. Botão *Corrigir as linhas escolhidas*. `escolhidas() -> list[tuple[Mudanca, str]]` (mudança e destino `"aberto"`/`"outro"`).
  - `DialogoLevarCorrecoes(pai, aplicacao: Aplicacao, nome_outro)`: lista o que vai, o que já está e os conflitos com o motivo; botões *Levar ao SPED …* (aceita) e *Agora não*.
- Comportamento:
  - `comparar_impostos`: Companion/Full (`modo.tem_cadastro`) → `outros(...)`; vários (aberto o CONTRIB) → a pessoa escolhe o estabelecimento; nenhum → `informar` "O SPED do outro imposto deste mês não está no programa: importe-o para comparar." com botão *Escolher arquivo…*. Quick → sempre *Escolher arquivo…*, `pode_levar=False`, direção sempre `Não corrigir` ou para o arquivo aberto.
  - Correção para o arquivo **aberto**: `aplicar` no `self.doc` + `_marcar_alterado("Correções do SPED …")`; para o **outro**: `levar(...)`; `OutroIndisponivel` vira aviso com a mensagem.
  - `_gravar` depois de salvar com sucesso (Companion/Full): para cada estabelecimento com `mudancas_do_salvamento` e `outros(...)` → `previa` do outro e `DialogoLevarCorrecoes`; aceito → `levar`; resultado em `informar` com `refeito`/`avisos` e a frase "A versão anterior do outro arquivo continua em Versões: desfazer é restaurá-la." `ArquivoMudouPorFora` no `_gravar` → pergunta modal "O arquivo mudou no disco desde que foi aberto (…). Gravar por cima?" e repete com `sobrescrever=True`.
  - `_carregado` depois de importar (versão nova de importação) com o outro no acervo: `mudancas_desde_importacao(outro, cnpj)` → `previa(self.doc, ...)`; havendo o que aplicar, `DialogoLevarCorrecoes` aplica no documento aberto (fica como alteração pendente, a pessoa salva).
  - Companion: aceita arquivo com o mesmo CNPJ **ou** do leiaute CONTRIB com a mesma raiz (8 dígitos) da empresa.
- Docs: version `1.1.0-dev.52`; CHANGELOG "Adicionado" (o quê, a direção pelo histórico, o que não é diferença, a regra do outro arquivo intacto, `Sessao.salvar` conferindo o disco); README seção "### Comparar com o SPED do outro imposto"; ROADMAP linha com PVA pendente; CLAUDE.md seção com as quatro regras: par pela raiz + C010, direção pelo histórico (não pela data), outro arquivo só se intacto e fechado, exceções que não são diferença.

- [ ] **Step 1: testes que falham** (`_app()` de `tests/test_interface.py`, pasta de dados temporária)
  - `test_acao_existe_e_abre_a_tela`: com o par arquivado e o ICMS aberto, disparar `act_comparar_impostos` → `j._janelas["DialogoComparacaoImpostos"]` existe e tem a linha do CFOP diferente.
  - `test_corrigir_leva_ao_outro`: escolher `ICMS → PIS/COFINS` e aceitar → o Contribuições de origem com o CFOP do ICMS.
  - `test_salvar_oferece_levar`: abrir o ICMS, trocar CFOP, `salvar` (com o `informar` do módulo patchado) → `DialogoLevarCorrecoes` aberto; aceito → o outro arquivo alterado.
  - `test_importar_oferece_o_que_o_outro_corrigiu`: Contribuições importado e corrigido antes; importar o ICMS → oferta com a mudança; aceitar → documento aberto alterado e marcado como alterado.
  - `test_companion_abre_contrib_da_matriz`: empresa única de CNPJ filial e Contribuições da matriz de mesma raiz → abre.
  - Em `tests/test_acoes.py`, a linha do CATÁLOGO `("act_comparar_impostos", GRUPO_NOTAS, "Comparar com o SPED do outro imposto…")`.
- [ ] **Step 2:** `.venv/Scripts/python -m unittest tests.test_comparacao_impostos_tela tests.test_acoes -v` → FAIL.
- [ ] **Step 3:** implementar ação, diálogos, ganchos e a regra do Companion; docs e versão.
- [ ] **Step 4:** o mesmo comando → PASS; `tests.test_interface` e `tests.test_nomes_unicos` → PASS.
- [ ] **Step 5:** conferir em arquivos reais (cópias de `SPED_TABLES_ARQUIVOS_REAIS`, sem gravar nada lá): para cada par ICMS × Contribuições do mesmo CNPJ e mês, `comparar` sem exceção e com contagem por tipo anotada no ledger; sem números de cliente em lugar nenhum do repositório.
- [ ] **Step 6:** suíte inteira; commit `Comparar com o SPED do outro imposto (1.1.0-dev.52)`.
