# Comparar o arquivo com os XMLs (fase 1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Uma ferramenta só, *Comparar o arquivo com os XMLs*, troca as seis
ferramentas de XML de hoje por uma lista única de diferenças, com o lado do
erro e a correção, e o Quick deixa de ter qualquer coisa de ERP.

**Architecture:** Um módulo novo do domínio (`dominio/comparacao_xml.py`)
chama as conferências que já existem (`conferencia.*`, `rotinas.*`) e traduz
cada resultado numa `Diferenca`; corrigir despacha para as funções de
correção que já existem. A interface ganha um diálogo (`dialogos/
comparacao_xml.py`) e uma ação; as ações, métodos e diálogos antigos saem.

**Tech Stack:** Python 3.15, PyQt6, unittest.

**Spec:** `docs/superpowers/specs/2026-12-12-comparacao-com-xmls-design.md`
(só a fase 1).

## Global Constraints

- Todo código, texto e comentário em português do Brasil; textos para quem não domina o SPED.
- Lógica fiscal no domínio (sem Qt); a interface só apresenta.
- Nenhuma regra de conferência ou correção reescrita: a comparação chama as funções que já existem.
- "Segura" = o que a correção de hoje aplica sem pedir decisão; CST, CFOP sem correlação única e origem da mercadoria nunca são automáticos.
- Os XMLs vêm da sessão (`Sessao.xmls`) por `comum.ler_pasta_xml`; nunca reler a cada troca de seção.
- Diálogo por `comum.abrir_janela`; aviso de resultado por `comum.informar` com `comum.proximo`.
- Cor só por token/papel do tema; nenhum `setStyleSheet` local.
- Uma ação é uma linha de `interface/acoes.py`, com `descricao` de 40 a 240 caracteres terminada em ponto.
- Um nome só por ferramenta (`tests/test_nomes_unicos.py`).
- SemVer: esta entrega é a **1.1.0-dev.49**, com entrada no `CHANGELOG.md`.
- Suíte inteira antes de cada commit (`.venv/Scripts/python -m unittest discover -s tests -t .`); a única falha aceita é `test_equivalencia_base…test_mesmas_tabelas`.
- Commits com o trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

- Arquivo de ICMS/IPI e arquivo de Contribuições: a seção que não vale para o leiaute (C190, Redução no Contribuições) não aparece, e a comparação de itens usa o tributo do leiaute.
- Lote vazio ou sem nenhum XML da empresa: a ferramenta avisa e não abre uma lista vazia como se estivesse tudo certo.
- "Corrigir o que é seguro" com uma correção recusada no meio (número inválido no arquivo): as anteriores ficam, o aviso diz onde parou, o programa não fecha.
- Release: a correção "refazer pelo XML" (`pronta=False`) some, e nada na tela a chama.
- Rotina de regime que precisa das tabelas do NCM sem tabela disponível: a seção Regime mostra as outras rotinas e diz qual ficou de fora, sem exceção.

---

### Task 1: O ERP fora do Quick

**Files:**
- Modify: `sped_tables/dominio/modos.py` (propriedade em `Modo`)
- Modify: `sped_tables/interface/acoes.py` (`act_0200_erp`, `act_0150_erp`, `act_sistemas_erp`, `act_gerar_xml`)
- Modify: `sped_tables/interface/comum.py` (`ler_pasta_xml`)
- Test: `tests/test_modos.py`, `tests/test_acoes.py`, `tests/test_leitura_xml.py` (ou o teste que hoje cobre `ler_pasta_xml`)

**Interfaces:**
- Produces: `Modo.tem_erp -> bool` (True em Companion e Full).

- [ ] **Step 1: Testes que falham**

```python
# tests/test_modos.py
def test_so_companion_e_full_tem_erp(self):
    self.assertFalse(modos.MODOS[modos.QUICK].tem_erp)
    self.assertTrue(modos.MODOS[modos.COMPANION].tem_erp)
    self.assertTrue(modos.MODOS[modos.FULL].tem_erp)

# tests/test_acoes.py
def test_quick_sem_erp_e_sem_gerar_pelos_xmls(self):
    quick = {a.atributo for a in acoes.visiveis(modo="quick")}
    for atributo in ("act_0200_erp", "act_0150_erp", "act_sistemas_erp",
                     "act_gerar_xml"):
        self.assertNotIn(atributo, quick)
        self.assertIn(atributo,
                      {a.atributo for a in acoes.visiveis(modo="companion")})
```

E um teste de `ler_pasta_xml` com a janela no modo Quick e uma conexão de
ERP com XMLs cadastrada para o CNPJ do arquivo (mock de
`caso_erp.carregar`/`conexoes_da_empresa`): `escolher_origem_xml` **não** é
chamado e o diálogo de pasta é (`QFileDialog.getExistingDirectory`
patchado devolvendo `""` → resultado `None`).

- [ ] **Step 2: Rodar e ver falhar**

Run: `.venv/Scripts/python -m unittest tests.test_modos tests.test_acoes tests.test_leitura_xml`
Expected: FAIL (`tem_erp` não existe; ações visíveis no Quick; origem perguntada).

- [ ] **Step 3: Implementar**

- `Modo.tem_erp`: propriedade, `self.empresas != "nenhuma"` (o mesmo critério de `tem_cadastro`; o docstring diz por quê: o Quick vai sem drivers de banco e sem configuração prévia).
- As quatro ações: `modos=(_modos.COMPANION, _modos.FULL)`.
- `ler_pasta_xml`: quando `pai.modo.tem_erp` é falso (janela sem `modo` conta como verdadeiro), não carrega `caso_erp`, não consulta fontes de ERP da empresa e vai direto ao diálogo de pasta.

- [ ] **Step 4: Rodar e ver passar** — mesmo comando; Expected: OK.

- [ ] **Step 5: Suíte inteira e commit** — `git commit -m "Quick sem ERP e sem gerar pelos XMLs"`.

---

### Task 2: A comparação no domínio

**Files:**
- Create: `sped_tables/dominio/comparacao_xml.py`
- Test: `tests/test_comparacao_xml.py`

**Interfaces:**
- Consumes: `conferencia.conferir_itens_xml`, `conferir_c190_com_xml`, `datas_pelo_xml`, `reducao_c190_pelo_xml`; `rotinas.aplicaveis`, `rotinas.executar`.
- Produces:
  - Constantes de seção: `NOTAS="notas"`, `ITENS="itens"`, `C190="c190"`, `DATAS="datas"`, `REDUCAO="reducao"`, `REGIME="regime"`; `TITULOS = {NOTAS: "Notas", ITENS: "Itens", C190: "Resumo de ICMS (C190)", DATAS: "Datas", REDUCAO: "Redução de base", REGIME: "Regime da empresa"}`.
  - Lados: `NO_XML="no_xml"`, `NO_ARQUIVO="no_arquivo"`, `A_CONFERIR="a_conferir"`, `SEM_XML="sem_xml"`; `LADOS = {NO_XML: "No XML", NO_ARQUIVO: "No arquivo", A_CONFERIR: "A conferir", SEM_XML: "Sem XML"}`.
  - `secoes_do_leiaute(layout: str) -> tuple[str, ...]` — na ordem acima; `C190` e `REDUCAO` só em `"ICMS"`.
  - `@dataclass Diferenca(secao, nota, item, campo, valor_xml, valor_arquivo, lado, explicacao, sugestao, segura: bool, uid: int|None, origem: object, rotina: str = "")` — `nota` é "modelo série/número" legível, `item` o `NUM_ITEM` (ou ""), `origem` o achado original que a correção consome (Divergencia, dict de datas/redução, `rotinas.Ocorrencia`, nfe, C100), `rotina` o `id` da rotina (só em REGIME).
  - `@dataclass Comparacao(diferencas: list[Diferenca], secoes: tuple, avisos: list[str], xmls: int)` com `def da_secao(self, secao) -> list[Diferenca]` e `def seguras(self) -> list[Diferenca]`.
  - `comparar(doc, nfes, empresa, correlacoes=None, classificador=None) -> Comparacao`.

- [ ] **Step 1: Testes que falham** (`tests/test_comparacao_xml.py`, com `tests.fabrica` — `icms_basico`, `contrib_basico`, `nfe_xml`)

- `test_secoes_por_leiaute`: `secoes_do_leiaute("ICMS") == (NOTAS, ITENS, C190, DATAS, REDUCAO, REGIME)`; `secoes_do_leiaute("CONTRIB") == (NOTAS, ITENS, DATAS, REGIME)`.
- `test_nota_igual_nada_a_apontar`: arquivo e XML iguais → nenhuma diferença em NOTAS, ITENS, C190, DATAS, REDUCAO.
- `test_valor_divergente_e_seguro_e_no_arquivo`: XML com `vICMS` diferente do C170 → uma `Diferenca` em ITENS, `campo == "VL_ICMS"`, `lado == NO_ARQUIVO`, `segura is True`, `sugestao` = o valor do XML no formato SPED, `origem` é a `Divergencia`.
- `test_cst_divergente_precisa_de_decisao`: CST do XML ≠ CST do C170 (não CSOSN) → ITENS, `lado == A_CONFERIR`, `segura is False`.
- `test_nota_sem_c100_e_c100_sem_xml`: XML de outra nota e C100 sem XML → em NOTAS uma `NO_ARQUIVO` (XML sem nota no arquivo) e uma `SEM_XML`, ambas `segura is False`.
- `test_data_divergente_e_segura`: `dhemi` diferente do `DT_DOC` → DATAS, `NO_ARQUIVO`, `segura is True`, `origem` é o dict de `datas_pelo_xml`.
- `test_contagem_igual_a_das_conferencias`: num mesmo arquivo com divergências de entrada **e** de saída, `len(da_secao(ITENS))` = soma de `len(divergencias)+len(sem_c170)+len(sem_xml)` de `conferir_itens_xml` com `movimento="entrada"` e `"saida"` (tributo do leiaute, mesmas correlações), menos as divergências de CST que viram REGIME (ver Step 3); `len(da_secao(DATAS)) == len(datas_pelo_xml(doc, nfes))`.
- `test_csosn_vai_para_regime_e_e_do_xml`: compra com CST `101` e empresa com `converter_csosn=True` → a diferença está em REGIME, `lado == NO_XML`, `rotina == "csosn_cst"`, `segura is False`; nenhuma em ITENS para o mesmo item e campo.
- `test_rotina_sem_tabela_vira_aviso`: rotina com `requer == "tabelas_ncm"` e `classificador=None` → não roda, e `avisos` tem uma linha com o nome dela.
- `test_lote_sem_xml`: `nfes=[]` → `Comparacao.xmls == 0` e `avisos` diz que nenhum XML foi lido (o diálogo usa isso para não mostrar "tudo certo").

- [ ] **Step 2: Rodar e ver falhar**

Run: `.venv/Scripts/python -m unittest tests.test_comparacao_xml`
Expected: FAIL (`ModuleNotFoundError: sped_tables.dominio.comparacao_xml`).

- [ ] **Step 3: Implementar `comparacao_xml.py`**

Tradução, seção a seção (o lado e a segurança vêm de tabela no módulo, não de `if` espalhado):

| Origem | Seção | Lado | Segura |
|---|---|---|---|
| `Divergencia` de item, campo em `COMPARACOES_ICMS`/`COMPARACOES_PIS_COFINS` com `sugestao is not None` | ITENS | NO_ARQUIVO | sim |
| `Divergencia` de item, campo `CFOP` com `sugestao` | ITENS | A_CONFERIR | sim (a correlação aponta um) |
| `Divergencia` de item, CST ou CFOP sem sugestão, ou numérico sem sugestão | ITENS | A_CONFERIR | não |
| `Divergencia` de escopo `documento` (VL_DOC × vNF) | NOTAS | NO_ARQUIVO | não |
| `sem_c170` (item do XML sem C170) | ITENS | NO_ARQUIVO | não |
| `sem_xml` (C170 sem item no XML) | ITENS | A_CONFERIR | não |
| `docs_sem_c100` (XML sem nota) | NOTAS | NO_ARQUIVO | não |
| `docs_sem_xml` (nota sem XML) | NOTAS | SEM_XML | não |
| `conferir_c190_com_xml`: `divergencias`, `grupos_so_c190`, `grupos_so_xml` | C190 | NO_ARQUIVO | não |
| `datas_pelo_xml` (cada dict) | DATAS | NO_ARQUIVO | sim |
| `reducao_c190_pelo_xml` (cada dict) | REDUCAO | NO_ARQUIVO | sim |
| `Ocorrencia` da rotina `csosn_cst` | REGIME | NO_XML | não |
| `Ocorrencia` de outra rotina | REGIME | NO_ARQUIVO | não |

- Itens: `conferir_itens_xml` duas vezes (`movimento="entrada"` e `"saida"`), `tributo = "ICMS" if doc.layout == "ICMS" else "PIS_COFINS"`, `correlacoes_cfop=correlacoes`, `avisar_cfop_sem_regra=False`. NOTAS usa os `docs_*` das duas chamadas sem repetir o mesmo documento.
- A divergência de CST de um item que a rotina `csosn_cst` também aponta (mesmo `uid` e campo) fica só em REGIME.
- Regime: `rotinas.aplicaveis(doc, empresa)`; rotina com `requer == "tabelas_ncm"` sem `classificador` vira aviso `"<nome da rotina>: precisa das tabelas do NCM, ficou de fora."`; as outras por `rotinas.executar(doc, empresa, r, classificador=classificador)`; erro devolvido por `executar` vira aviso. `empresa is None` → nenhuma rotina, com aviso.
- `explicacao`: frase curta para leigo (ex.: CSOSN → "O fornecedor do Simples mandou CSOSN no lugar do CST."; data → "A data do arquivo não é a do XML."); `Divergencia.obs` quando existir.
- `nfes` vazio → `Comparacao([], secoes, ["Nenhum XML foi lido para este arquivo."], 0)`, sem chamar as conferências.

- [ ] **Step 4: Rodar e ver passar** — mesmo comando; Expected: OK.

- [ ] **Step 5: Suíte inteira e commit** — `git commit -m "Comparação geral com os XMLs no domínio"`.

---

### Task 3: Corrigir pela comparação

**Files:**
- Modify: `sped_tables/dominio/comparacao_xml.py`
- Modify: `sped_tables/dominio/regeneracao.py` (filtro por chave)
- Test: `tests/test_comparacao_xml.py`, `tests/test_regeneracao.py`

**Interfaces:**
- Consumes: `Diferenca`, `Comparacao`, `comparar` (Task 2); `conferencia.corrigir_pelo_xml`, `corrigir_datas_pelo_xml`, `corrigir_reducao_c190`; `Rotina.corrigir(doc, empresa, ocorrencias)`; `regeneracao.planejar`, `aplicar`.
- Produces:
  - `ORDEM_SEGURA = (DATAS, ITENS, REDUCAO)`.
  - `@dataclass Correcao(aplicadas: dict[str, int], parou_em: str, erro: str)` — `aplicadas` por seção; `parou_em`/`erro` vazios quando foi tudo.
  - `corrigir(doc, empresa, diferencas) -> Correcao` — aplica as escolhidas, agrupadas por seção na ordem `ORDEM_SEGURA` seguida de REGIME; NOTAS e C190 não têm correção por linha (ignoradas, contadas em nada).
  - `corrigir_seguras(doc, nfes, empresa, correlacoes=None, classificador=None) -> Correcao` — para cada seção de `ORDEM_SEGURA` que vale no leiaute: `comparar` de novo, pega as `segura` daquela seção e corrige; para na primeira exceção de dados (`CamposInvalidos` e afins do `sped_model`), devolvendo `parou_em` e `erro`.
  - `regeneracao.so_das_chaves(plano: Plano, chaves: set[str]) -> Plano` — cópia do plano só com `substituir`/`incluir` cujo C100 (gerado) tem `CHV_NFE` em `chaves`; o resto do plano (cadastro, mudancas, gerado) igual.

- [ ] **Step 1: Testes que falham**

- `test_corrigir_seguras_aplica_e_some`: arquivo com divergência de valor (ITENS), de data (DATAS) e de CST (A_CONFERIR); `corrigir_seguras` → `aplicadas[ITENS] == 1`, `aplicadas[DATAS] == 1`; `comparar` de novo não tem mais as duas, e a de CST continua.
- `test_ordem_fixa_datas_antes_de_itens`: patch de `conferencia.corrigir_datas_pelo_xml` e `corrigir_pelo_xml` registrando a ordem → `["datas", "itens"]`.
- `test_correcao_recusada_para_e_diz_onde`: item com número inválido no C170 que a correção de itens recusa (`_exigir_numeros`) → `parou_em == ITENS`, `erro` não vazio, a correção de DATAS ficou gravada, nenhuma exceção sobe.
- `test_corrigir_regime_so_as_selecionadas`: duas ocorrências da mesma rotina, uma selecionada → a `Rotina.corrigir` recebe só ela.
- `test_so_das_chaves`: plano com duas notas a substituir → `so_das_chaves(plano, {chave_a})` tem uma.

- [ ] **Step 2: Rodar e ver falhar** — `.venv/Scripts/python -m unittest tests.test_comparacao_xml tests.test_regeneracao`; Expected: FAIL (`corrigir_seguras` não existe).

- [ ] **Step 3: Implementar** as funções da Interfaces. A correção de itens passa a lista de `Divergencia` (`origem`) a `corrigir_pelo_xml`; datas e redução passam a lista de dicts; regime agrupa por `rotina` e chama `Rotina.corrigir(doc, empresa, [origens])`.

- [ ] **Step 4: Rodar e ver passar**; Expected: OK.

- [ ] **Step 5: Suíte inteira e commit** — `git commit -m "Corrigir pela comparação: seguras em ordem fixa e por seleção"`.

---

### Task 4: A tela e a troca no menu

**Files:**
- Create: `sped_tables/interface/dialogos/comparacao_xml.py`
- Modify: `sped_tables/interface/acoes.py`, `sped_tables/interface/controladores/gerais.py`, `controladores/icms.py`, `dialogos/conferencia.py`, `dominio/diagnostico.py`, `dominio/regras_guia.py`, `dominio/assistente.py`
- Test: `tests/test_comparacao_xml_tela.py` (novo), e os testes que citam as ações removidas (`grep -rn "act_xmls\|act_conferir_itens\|act_conferir_c190\|act_datas_xml\|act_reducao_xml\|act_regenerar_entradas\|DialogoConferencia\b\|DialogoConfC190" tests`)

**Interfaces:**
- Consumes: `comparacao_xml.comparar`, `corrigir`, `corrigir_seguras`, `TITULOS`, `LADOS`, `Comparacao`, `regeneracao.so_das_chaves`.
- Produces:
  - Ação `Acao("act_comparar_xmls", "Comparar o arquivo com os XMLs…", "comparar_com_xmls", ARQUIVO, GRUPO_XML, descricao="Lê os XMLs do período uma vez e mostra tudo o que o arquivo tem de diferente deles — notas, itens, datas, resumos e regime —, com o que dá para corrigir de uma vez.")`, primeira do grupo XMLs.
  - `ControladorGerais.comparar_com_xmls(self)`.
  - `DialogoComparacaoXml(janela, comparacao, parent=None)` com `secoes` (lista dos títulos mostrados), `abas` (`QTabBar`), `tabela` (`QTableWidget`), `b_seguras`, `b_selecionadas`, `b_refazer` (ausente numa release), `b_trocar`, `b_exportar`, e `atualizar(comparacao)`.

- [ ] **Step 1: Testes que falham** (`tests/test_comparacao_xml_tela.py`, janela pelo `_app()` de `tests.test_interface`, arquivo e XMLs da fábrica, `Sessao.xmls` preenchida para não pedir pasta)

- `test_acao_unica_no_grupo_xml`: no Full, as ações visíveis do `GRUPO_XML` são exatamente `act_comparar_xmls`, `act_gerar_xml`, `act_organizar_xmls` e as quatro da NFC-e (`act_validar_c175_65`, `act_c170_ficticios_icms`, `act_remover_ficticios_icms`, `act_importar_xml`) com `pronta=False`; `act_xmls`, `act_conferir_itens`, `act_conferir_c190`, `act_datas_xml`, `act_reducao_xml`, `act_regenerar_entradas` não existem em `acoes.ACOES`.
- `test_abas_com_contagem_por_leiaute`: arquivo ICMS com uma divergência de item → abas `["Notas 0", "Itens 1", "Resumo de ICMS (C190) …", "Datas 0", "Redução de base 0", "Regime da empresa …"]` (texto = título + espaço + contagem); arquivo Contribuições não tem as abas de C190 e Redução.
- `test_corrigir_seguras_atualiza_e_oferece_proximo`: clicar `b_seguras` (com o `QMessageBox` de prévia patchado para Sim) → a aba Itens volta a 0, e o aviso de resultado (patch de `informar` do módulo) recebe `proximos` contendo `comum.proximo(j, "act_recalc_c190_massa")` no ICMS e `comum.proximo(j, "act_recalc_m")` no Contribuições.
- `test_lote_vazio_avisa`: `Sessao.xmls` vazia ou sem XML da empresa → não abre o diálogo e mostra aviso (patch de `QMessageBox.warning`/`informar`).
- `test_release_sem_refazer`: com `version.e_release` patchado → `b_refazer` não existe/está oculto.
- `test_diagnostico_e_assistente_abrem_a_comparacao`: `diagnostico.MODULOS["data_es"][0] == "Comparar o arquivo com os XMLs"`; `j._acoes_dos_modulos()["Comparar o arquivo com os XMLs"]` existe; a tarefa XMLs do assistente aciona `comparar_com_xmls`.

- [ ] **Step 2: Rodar e ver falhar** — `.venv/Scripts/python -m unittest tests.test_comparacao_xml_tela`; Expected: FAIL.

- [ ] **Step 3: Implementar**

- `comparar_com_xmls`: `ler_pasta_xml` (lote da sessão), `comparacao_xml.comparar(self.doc, lote.nfes, self._empresa_da_sessao(), self.correlacoes_cfop, classificador)` em `em_segundo_plano`; `xmls == 0` → aviso e sai. O classificador vem do mesmo lugar que `DialogoEmpresa._classificador()` (`dialogos/cadastro.py`) usa, sem perguntar nada (sem tabela → `None`).
- Diálogo: título pela ação (`abrir_janela` já faz); cabeçalho "N XMLs · MM/AAAA" e `b_trocar` ("Trocar XMLs…", relê com `reler=True` e refaz); `QTabBar` com uma aba por `comparacao.secoes`, texto "Título N"; seção vazia mostra o rótulo "Nada a apontar nesta parte." (papel `dica`) no lugar da tabela. Colunas: Nota, Item, Campo, XML, Arquivo, Lado, O que fazer (explicação + "sugerido: X" quando houver). Linha segura com o papel/cor `ok`; não segura, `aviso` (cores do `tema.atual()`, refeitas no `alternar_tema` como a grade). Seleção múltipla.
- `b_seguras` ("Corrigir o que é seguro (N)"): prévia (`QMessageBox.question` com as contagens por seção) → `corrigir_seguras` → `_marcar_alterado()` → `atualizar(comparar(...))` → `informar(...)` com `parou_em`/`erro` quando houver e `proximos`: `proximo(j, "act_recalc_c190_massa")` e `proximo(j, "act_apuracao_icms")` no ICMS, `proximo(j, "act_recalc_m")` no Contribuições.
- `b_selecionadas` ("Corrigir selecionadas"): `corrigir(doc, empresa, selecionadas)`, mesmo fluxo; desabilitado sem seleção corrigível (NOTAS/C190 não corrigem por linha).
- `b_refazer` ("Refazer pelo XML as notas de compra selecionadas"): só fora de release (`version.e_release()`); `regeneracao.planejar(doc, lote, memoria, correlacoes)` → `so_das_chaves(plano, chaves das linhas selecionadas)` → a mesma prévia e o mesmo `aplicar` que `regenerar_entradas` usa hoje (mover esse código para cá).
- `b_exportar`: CSV com as colunas da tabela e a seção, por `infra/exportacao` / `comum.exportar_csv`.
- No `acoes.py`: a ação nova; saem `act_xmls`, `act_conferir_itens`, `act_conferir_c190`, `act_datas_xml`, `act_reducao_xml`, `act_regenerar_entradas`.
- Saem os métodos `escolher_xmls`, `conferir_itens_xml`, `datas_pelo_xml`, `regenerar_entradas` (`gerais.py`), `conferir_c190_xml`, `reducao_c190_pelo_xml` (`icms.py`) e os diálogos `DialogoConferencia`, `DialogoConfC190` e o de datas/redução que só eles usavam — confira com `grep` antes de apagar; o que outra ação ainda usa fica. As funções do **domínio** ficam todas (a comparação as chama).
- `diagnostico.MODULOS["data_es"] = ("Comparar o arquivo com os XMLs", "Ferramentas → XMLs → Comparar o arquivo com os XMLs → Datas")`; o módulo de `regras_guia` "Conferir com os XMLs" vira o mesmo nome, `onde="Ferramentas → XMLs → Comparar o arquivo com os XMLs → Notas (a chave certa vem do XML)"`. `_acoes_dos_modulos`: `"Comparar o arquivo com os XMLs": self.comparar_com_xmls` (os dois módulos têm o mesmo nome agora: uma entrada). `assistente.ORDEM_CORRECAO` e a tarefa `xmls` passam a nomear e acionar a comparação ("Comparar o arquivo com os XMLs…"); `_metodos_do_assistente[ass.XMLS] = self.comparar_com_xmls`.
- O diálogo abre na **primeira seção com diferença** (Ruling: os dois módulos do Diagnóstico que apontavam para XMLs viraram um nome só; abrir "na seção do achado" exigiria nomes de módulo diferentes para a mesma ferramenta, contra o "um nome só").

- [ ] **Step 4: Rodar e ver passar** — `.venv/Scripts/python -m unittest tests.test_comparacao_xml_tela tests.test_nomes_unicos tests.test_interface tests.test_assistente tests.test_diagnostico tests.test_regras_guia`; Expected: OK.

- [ ] **Step 5: Capturas** — no tema escuro, janela 1600×1000, arquivo ICMS da fábrica com uma divergência de cada seção: o diálogo no Full e a ferramenta aberta no Quick (tela cheia). Conferir que nada corta e que a aba ativa é a pílula do tema.

- [ ] **Step 6: Suíte inteira e commit** — `git commit -m "Comparar o arquivo com os XMLs: uma ferramenta no lugar de seis"`.

---

### Task 5: Arquivo real, documentação e versão

**Files:**
- Modify: `tests/test_reais.py`
- Modify: `sped_tables/version.py`, `CHANGELOG.md`, `README.md`, `CLAUDE.md`, `docs/DIRETRIZES_INTERFACE.md` (se a tela nova tiver padrão novo)

**Interfaces:**
- Consumes: `comparacao_xml.comparar` (Task 2).

- [ ] **Step 1: Teste com arquivo real (condicional)** — em `tests/test_reais.py`, `test_comparacao_xml_bate_com_as_conferencias`: para cada caso do `gabarito.json` que tenha pasta de XMLs ao lado (pula com `skipTest` quando não há), lê os XMLs por `aplicacao.leitura_xml`, e confere que a contagem de ITENS e de DATAS de `comparar` é a soma das conferências antigas (mesma regra do `test_contagem_igual_a_das_conferencias`). Sem a pasta real o teste pula — não falha.

- [ ] **Step 2: Rodar** — `.venv/Scripts/python -m unittest tests.test_reais`; Expected: OK ou skip (nunca FAIL). Se `SPED_TABLES_ARQUIVOS_REAIS` estiver definido e tiver XMLs, Expected: OK com o caso rodado.

- [ ] **Step 3: Documentação e versão**
- `version.py` → `1.1.0-dev.49`.
- `CHANGELOG.md`: seção `[1.1.0-dev.49] — <data>`: *Alterado* — as seis ferramentas de XML viram *Comparar o arquivo com os XMLs* (seções, lado do erro, corrigir o que é seguro, corrigir selecionadas); o Quick sem ERP e sem gerar pelos XMLs. *Removido* — os nomes antigos.
- `README.md`: a linha **XMLs** da tabela de submenus, a frase "para trocar de pasta" (agora *Trocar XMLs…* dentro da comparação), e todo "Ferramentas → XMLs → <nome antigo>" (`grep -n "Ferramentas → XMLs" README.md`).
- `CLAUDE.md`: em "Janelas soltas, XMLs uma vez só", trocar *XMLs do período…* por *Trocar XMLs…* da comparação; acrescentar um parágrafo curto "A comparação com os XMLs" (domínio traduz, não confere; tabela de lado e segura no módulo; ordem fixa do corrigir seguras; Quick sem ERP via `Modo.tem_erp`).

- [ ] **Step 4: Suíte inteira e commit** — `git commit -m "Comparar o arquivo com os XMLs (1.1.0-dev.49)"`.
