# Validação própria, etapa 1 (documentos e cadastros) — plano de construção

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** o Diagnóstico acusa os erros gerais dos documentos do ICMS/IPI (alíquota, CST, CFOP, totais, notas repetidas, cadastros) e cada um tem correção em lote.

**Architecture:** as regras novas são objetos `Regra` num módulo novo do domínio, somadas à lista `REGRAS` que o Diagnóstico, a revisão e o assistente já leem. A correção que o arquivo decide sozinho vira passo de *Corrigir o que é seguro*; a que depende da pessoa vira uma `Decisao`, mostrada por um diálogo único. A prévia é a própria correção aplicada numa cópia do documento.

**Tech Stack:** Python 3.15.2, PyQt6, unittest.

**Spec:** `docs/superpowers/specs/2026-12-29-validacao-propria-design.md` (seções 4, 6 e 9) e `docs/adr/0003-regras-em-python-junto-da-correcao.md`.

## Global Constraints

- Código, comentários, testes, telas e commits em português do Brasil.
- Rodar tudo com `.venv\Scripts\python`; nada se instala fora do `.venv`.
- Lógica fiscal no domínio; `sped_tables` nunca importa `consolidador`.
- Campo sempre por nome (`doc._ix(reg, nome)`); cálculo que grava chama `_exigir_numeros` antes do primeiro `set_valor`; muitos registros, `with doc.lote():`.
- Gravidade interna continua `"erro"` ou `"aviso"`; na tela, `"aviso"` se chama **Conferir**. Só `"erro"` impede a etapa de validação.
- Nenhum nome, CNPJ, caminho ou conteúdo de cliente em código, teste, commit ou documento. Saída de roteiro sobre arquivo real: só contagens.
- A pasta dos arquivos reais é só leitura. Nada é gravado nela, nem o `gabarito.json`.
- Nada de `QMessageBox`, `QInputDialog`, `exec()` direto ou cor literal na interface: `comum.abrir_janela`, `Caixa`, `informar`, papéis do tema.
- Ação nova na tabela de `acoes.py` nasce com `pronta=False`, com `descricao`. O módulo de cada regra nova é o próprio rótulo dela (uma linha por regra no Diagnóstico), e a ação do módulo abre a ferramenta só com os casos daquela regra.
- Cada tarefa termina com a suíte inteira verde (`.venv\Scripts\python ferramentas/rodar_suite.py`), entrada no `CHANGELOG.md`, versão dev seguinte em `version.py` e um commit local. Sem push.

## Review Focus

- Nota cujo C100 não tem C190 nem C170 (cancelada, extemporânea sem itens): nenhuma regra nova levanta exceção nem acusa total. → Tarefa 5
- Participante sem município ou do exterior: a regra de UF se abstém. → Tarefa 4
- Arquivo do Contribuições com dois estabelecimentos (dois C010): nota igual em estabelecimentos diferentes não é "repetida". → Tarefa 5
- Correção aceita com o arquivo alterado depois da prévia: aplica só ao que ainda está como foi mostrado. → Tarefa 3
- Arquivo de 45 mil linhas: o Diagnóstico não passa de 1,3 vez o tempo de hoje. → Tarefa 8

## Arquivos

| Arquivo | Papel |
|---|---|
| `sped_tables/dominio/regras_base.py` (novo) | `Regra`, tolerâncias e os utilitários privados hoje no começo de `regras_guia.py` (`_texto` a `_nfe_propria`) |
| `sped_tables/dominio/regras_documentos.py` (novo) | As regras novas desta etapa, lista `REGRAS` |
| `sped_tables/dominio/decisoes.py` (novo) | `Decisao` e `DECISOES`: as perguntas para o lote |
| `sped_tables/dominio/correcao_segura.py` (novo) | Os passos automáticos, a prévia e a execução |
| `sped_tables/dominio/regras_guia.py` | Reexporta de `regras_base`; `REGRAS` soma as de `regras_documentos` |
| `sped_tables/dominio/sped_model.py` | Assinatura, sobra depois do 9999, seleção por `uids`, troca de CFOP, totais, E116 |
| `sped_tables/dominio/diagnostico.py` | Chave de *Está certo*, filtro pela empresa, módulos |
| `sped_tables/dominio/empresas.py` | `aliquotas_internas`, `aceitos` |
| `sped_tables/interface/dialogos/decisao_lote.py` (novo) | `DialogoDecisaoLote` |
| `sped_tables/interface/dialogos/correcao.py` | `DialogoTrocarCfop`; `DialogoAlterarIcms` com casos escolhidos |
| `sped_tables/interface/dialogos/verificacao.py` | Diagnóstico em dois níveis, *Está certo* |
| `ferramentas/medir_regras.py` (novo) | Contagem anônima por regra numa pasta de arquivos reais |

---

### Tarefa 1: o Diagnóstico roda em todo arquivo real

**Files:**
- Modify: `sped_tables/dominio/diagnostico.py` (`_dos_problemas`, `_achados_proprios`, `verificar`, `MODULOS`, `TIPOS_QUE_IMPEDEM_IMPORTACAO`), `sped_tables/dominio/sped_model.py` (`_montar`, `chaves_repetidas`), `sped_tables/interface/controladores/gerais.py` (`diagnosticar`)
- Create: `ferramentas/medir_regras.py`
- Test: `tests/test_diagnostico.py`, `tests/test_documento.py`, `tests/test_interface.py`

**Interfaces:**
- Produces: `SpedDocument.assinatura: str` (vazia sem assinatura); `SpedDocument.depois_do_9999: int` (registros lidos depois do 9999); `python ferramentas/medir_regras.py PASTA [--json saida]`, que imprime `leiaute, tipo do achado, gravidade, casos, arquivos`.

- [ ] **Passo 1: testes que falham**

```python
# test_diagnostico.py — causa: verificar_cfop_sem_credito devolve
# rotinas.Ocorrencia, que tem `detalhe` e não `descricao`
def test_credito_em_cfop_sem_direito_nao_derruba_o_diagnostico(self):
    m = contrib_basico()
    m.alterar("C170", CFOP="1556", CST_PIS="50", CST_COFINS="50")
    achados, _ = diagnostico.verificar(_doc(m))
    a = next(a for a in achados if a.tipo == "cfop_credito")
    self.assertTrue(a.ocorrencias[0][2])            # descrição não vazia

def test_verificacao_com_retorno_estranho_nao_leva_as_outras(self):
    with mock.patch.object(revisao, "verificar_c190_reducao",
                           return_value=[object()]):
        achados, _ = diagnostico.verificar(_doc(_com_cod_gen_errado()))
    self.assertIn("cod_gen", {a.tipo for a in achados})

# test_documento.py
def test_assinatura_depois_do_9999_nao_e_linha_invalida(self):
    texto = icms_basico().texto() + "SBRCAAEPDR0\x80\x06\t*lixo|\n\x13mais\n"
    doc = SpedDocument.de_texto(texto)
    self.assertEqual(doc.linhas_invalidas, [])
    self.assertTrue(doc.assinatura.startswith("SBRCAAEPDR0"))
    self.assertNotIn("SBRCAAEPDR0", doc.gerar_texto())

def test_linha_solta_antes_do_9999_continua_invalida(self):
    linhas = icms_basico().texto().split("\r\n")
    linhas.insert(3, "lixo")
    self.assertEqual(
        len(SpedDocument.de_texto("\r\n".join(linhas)).linhas_invalidas), 1)

def test_registros_depois_do_9999(self):
    # o arquivo inteiro e, depois do 9999, C100, C100, C190, C190 agrupados
    # por tipo: os C190 perderam a nota de origem e caem todos na última
    doc = SpedDocument.de_texto(_com_sobra_depois_do_9999())
    self.assertEqual(doc.depois_do_9999, 4)
    self.assertEqual(doc.chaves_repetidas(), [])       # nada a fundir
    achados, _ = diagnostico.verificar(doc)
    self.assertEqual([(a.tipo, a.gravidade) for a in achados],
                     [("depois_do_9999", "erro")])
```

- [ ] **Passo 2:** rodar os dois módulos. Esperado: falham com `AttributeError: 'Ocorrencia' object has no attribute 'descricao'` e atributos inexistentes.
- [ ] **Passo 3: implementar.** `_dos_problemas` usa `descricao` ou, na falta, `detalhe`. Em `_achados_proprios`, a montagem do `Achado` entra no mesmo `try` da verificação. Em `_montar`, a primeira linha depois do `|9999|` que começa por `SBRCAAEPDR0` guarda o resto do arquivo em `assinatura` e encerra a leitura. Com `depois_do_9999` maior que zero, `verificar` devolve só esse achado, com a orientação "Exporte o arquivo de novo: há N registros depois do encerramento, sem ligação com as notas"; as outras verificações acusariam milhares de casos falsos. O tipo entra em `TIPOS_QUE_IMPEDEM_IMPORTACAO`.
- [ ] **Passo 4:** com `assinatura`, o Diagnóstico mostra o achado `assinado` (aviso): "Arquivo assinado: alterar e salvar remove a assinatura." Teste: `test_arquivo_assinado_vira_aviso`.
- [ ] **Passo 5:** `diagnosticar(automatico=True)` que falhar mostra na barra de status "O diagnóstico não rodou: <motivo>" em vez de sair calado. Teste em `test_interface.py` com `diagnostico.verificar` levantando `RuntimeError`.
- [ ] **Passo 6:** `medir_regras.py`: arquivos distintos por SHA-256, 8 processos, sem nome nem CNPJ na saída. Rodar na pasta dos reais. Esperado: 66 arquivos, 0 erro, nenhum `linha_invalida` no arquivo assinado e um único achado no arquivo com sobra. Guardar a saída fora do repositório: é a **linha de base** das tarefas seguintes.
- [ ] **Passo 7:** suíte, CHANGELOG, versão, commit `corrige: diagnóstico que não rodava em parte dos Contribuições`.

### Tarefa 2: Erro e Conferir, e *Está certo*

**Files:**
- Create: `sped_tables/dominio/regras_base.py`
- Modify: `regras_guia.py`, `revisao.py` (`Problema`), `diagnostico.py`, `empresas.py`, `dialogos/verificacao.py`, `controladores/gerais.py`, `docs/DIRETRIZES_INTERFACE.md`
- Test: `tests/test_diagnostico.py`, `tests/test_empresas_rotinas.py`, `tests/test_ocorrencias.py`, `tests/test_interface.py`

**Interfaces:**
- Produces:
  - `Problema(uid, reg, bloco, regra, descricao, gravidade="erro", chave="")`
  - `regras_base.chave_de_aceite(doc, regra_id: str, r: Registro) -> str`: no C170, `id|item|COD_ITEM|CST|CFOP|ALIQ`; nos demais, `id|nota|` + chave de acesso, ou modelo, série, número e participante; fora de nota, `id|reg|` + a chave do registro no leiaute.
  - `Regra.problema(r, descricao, gravidade=None, chave="")`
  - `Achado.chaves: dict[uid, str]`
  - `diagnostico.verificar(doc, empresa=None)`: com empresa, omite os **avisos** cuja chave esteja em `empresa.aceitos`; erro nunca é omitido. `info["aceitos"]` diz quantos ficaram de fora.
  - `Empresa.aceitos: list[str]`, `Empresa.aliquotas_internas: list[str]`
  - `janela.aceitar_ocorrencias(chaves: Iterable[str])`, que grava na empresa da sessão, salva o cadastro quando o modo tem um e refaz o Diagnóstico.

- [ ] **Passo 1:** mover para `regras_base.py` e reexportar em `regras_guia.py`, sem mudar comportamento. Rodar `tests.test_regras_guia tests.test_revisao tests.test_diagnostico tests.test_arquitetura`: verdes.
- [ ] **Passo 2: testes que falham**

```python
def test_aviso_aceito_sai_e_erro_fica(self):
    doc = _doc(_com_regra_falsa())      # uma Regra de teste por gravidade,
    empresa = Empresa(cnpj=CNPJ_TESTE)  # ligada por mock em regras_guia.REGRAS
    achados, _ = diagnostico.verificar(doc, empresa)
    empresa.aceitos = [c for a in achados for c in a.chaves.values()]
    depois, info = diagnostico.verificar(doc, empresa)
    self.assertEqual([a.tipo for a in depois if a.tipo.startswith("guia_t")],
                     ["guia_t_erro"])
    self.assertEqual(info["aceitos"], 1)

def test_aceite_vale_para_o_mesmo_produto_e_tributacao(self):
    # mesmo COD_ITEM e CST em outra nota: aceito; CST diferente: acusado
    ...
def test_empresas_json_antigo_abre_sem_os_campos_novos(self):
    e = de_registro(CNPJ_TESTE, {"nome": "X", "aceitos": "lixo"})
    self.assertEqual((e.aceitos, e.aliquotas_internas), ([], []))
```

O segundo teste monta duas notas com `icms_basico` mais um C100, com os itens `P1/000`, `P1/000` e `P1/020`; aceita a chave do primeiro e espera só a terceira ocorrência.

- [ ] **Passo 3:** implementar o domínio e ver verde. `diagnosticar` e `_conferir_achados` passam `_empresa_da_sessao()`; `envio_pva` não passa empresa, porque só olha erros.
- [ ] **Passo 4: tela.** Cabeçalho "N erros em X grupos · Y grupos para conferir". O resumo mostra os grupos com erro primeiro (● `bad`), depois os só de aviso (○ `warn`), sob os títulos **Erros** e **Conferir**. O detalhe passa a ter a coluna Nível. Duplo-clique num achado com várias ocorrências abre `DialogoOcorrencias`, que aceita seleção múltipla e ganha **Está certo** quando há aviso selecionado. Com aceitos, a nota do Diagnóstico diz "N caso(s) marcados como certos" com o botão **Mostrar de novo**, que limpa os aceitos daquela empresa após confirmação.
- [ ] **Passo 5:** testes de tela: aceitar pelo botão tira a linha, grava no cadastro no modo Full e, no Quick, não cria arquivo e some ao fechar o SPED.
- [ ] **Passo 6:** suíte, medição igual à linha de base, documentos, commit.

### Tarefa 3: alíquota e tributação

**Files:**
- Create: `regras_documentos.py`, `decisoes.py`, `dialogos/decisao_lote.py`
- Modify: `sped_model.py` (`alvos_icms`, `alterar_icms`), `diagnostico.py` (alíquota interna), `dialogos/correcao.py`, `dialogos/cadastro.py` (campo *Alíquotas internas de ICMS*), `controladores/gerais.py`, `controladores/icms.py`
- Test: `tests/test_regras_documentos.py` (novo), `tests/test_decisoes.py` (novo), `tests/test_icms_lote.py`

**Interfaces:**
- Consumes: `Regra`, `chave_de_aceite`, `Empresa.aliquotas_internas`.
- Produces:
  - `alvos_icms(..., uids=None)` e `alterar_icms(..., uids=None)`: com `uids`, só aqueles registros; uid de C190 em nota com itens vale pelos C170 da mesma `chave_c190`.
  - `SpedDocument.acertar_icms(uids, muda: str) -> dict`, `muda` em `"valor"` (base × alíquota), `"aliquota"` (valor ÷ base, 2 casas) ou `"base"` (valor ÷ alíquota); refaz C190 e totais das notas tocadas como `alterar_icms`.
  - `Decisao(id, pergunta, opcoes: list[tuple[str, str]], aplicar: Callable[[SpedDocument, str, list[int]], dict])`; `DECISOES: dict[str, Decisao]`, por id da regra.
  - `DialogoDecisaoLote(decisao, casos: list[Problema], parent)` com `.valores() -> tuple[str, list[int]]`; casos com caixa de marcar, todos marcados; nenhuma opção vem escolhida e *Aplicar* só habilita depois de escolher.
  - `janela.decidir_lote(regra_id: str)`, ligada em `_acoes_dos_modulos` a toda regra de `DECISOES`.

**Regras** (`regras_documentos.REGRAS`; todas `ICMS`):

| id | Condição exata | Gravidade | Correção |
|---|---|---|---|
| `icms_item` | C170, nota regular ou extemporânea, CST fora de x51/x90/x02/x15/x53/x61, `\|VL_ICMS − base × alíq\| > 0,05` | erro | `acertar_icms` |
| `icms_resumo` | C190, C590, D190 ou D590 sem item no documento, mesmos CST, diferença > 0,50 | aviso | `acertar_icms` |
| `saida_sem_icms` | Saída, CST x00/x10/x20/x70, base **ou** alíquota zero, CFOP fora de x9xx | erro | *Alterar ICMS em massa* |
| `isento_com_icms` | CST x30/x40/x41/x50/x60 com base ou ICMS maior que zero; erro na saída, aviso na entrada | ambas | zerar o ICMS, ou *Alterar ICMS em massa* |
| `reducao_incoerente` | C170 com x20/x70 e base ≥ 98% do líquido, ou x00 com base < 98% | aviso | *Alterar ICMS em massa* |
| `aliq_interestadual` | CFOP 2xxx/6xxx com alíquota diferente de zero, 4, 7 e 12 | aviso | *Alterar ICMS em massa* |
| `aliq_interna` | CFOP 1xxx/5xxx, alíquota maior que zero fora de `empresa.aliquotas_internas` | aviso | *Alterar ICMS em massa* |
| `produto_divergente` | Mesmo COD_ITEM, CFOP e UF do participante com mais de um par CST/alíquota; acusa os pares menos usados e diz o mais usado | aviso | *Alterar ICMS em massa* |

`saida_sem_icms` exclui x9xx porque 5 dos 6 casos reais são remessa (6915); a devolução (5202) continua acusada.
`aliq_interna` com a lista vazia não acusa itens: gera um único aviso "Confirme as alíquotas internas da empresa", com as do arquivo já listadas, que abre *Empresa/Regime*.

- [ ] **Passo 1: testes que falham**, um por linha da tabela com os três casos (acusa, no limite não acusa, corrigido some). Os que decidem comportamento:

```python
def test_folga_do_item(self):
    self.assertEqual(_acusa("icms_item", VL_ICMS="1,85"), 0)     # 0,05
    self.assertEqual(_acusa("icms_item", VL_ICMS="1,86"), 1)
    self.assertEqual(_acusa("icms_item", CST_ICMS="051", VL_ICMS="1,20"), 0)

def test_entrada_sem_icms_nao_e_acusada(self):
    self.assertEqual(_acusa("saida_sem_icms", CST_ICMS="010", CFOP="1403",
                            VL_BC_ICMS="0", ALIQ_ICMS="0", VL_ICMS="0"), 0)

def test_acertar_icms_pelos_tres_lados(self):
    # base 1.000,00, alíquota 18, valor 120,00
    self.assertEqual(_acertado("valor"), ("1000,00", "18", "180,00"))
    self.assertEqual(_acertado("aliquota"), ("1000,00", "12", "120,00"))
    self.assertEqual(_acertado("base"), ("666,67", "18", "120,00"))

def test_uids_nao_pegam_a_nota_de_mesmo_numero(self):
    # duas notas 123, de F1 e F2; só o item da de F1 em uids
    doc.alterar_icms(uids=[item_f1.uid], aliq_para=12)
    self.assertEqual(_aliquota(item_f2), "18")

def test_caso_alterado_depois_da_previa_fica_de_fora(self):
    casos = _casos(doc, "icms_item")
    item.set_valor(doc._ix("C170", "VL_ICMS"), "1,80")     # já certo
    res = DECISOES["icms_item"].aplicar(doc, "aliquota", [item.uid])
    self.assertEqual(res["alterados"], 0)
```

- [ ] **Passo 2:** rodar `tests.test_regras_documentos tests.test_decisoes tests.test_icms_lote`: falham por módulo inexistente.
- [ ] **Passo 3:** implementar domínio. Toda `Decisao.aplicar` roda a regra de novo e mexe só nos uids que ela ainda acusa.
- [ ] **Passo 4:** interface: `DialogoDecisaoLote`, `DialogoAlterarIcms(doc, parent, uids=None)` (com casos, os filtros dão lugar à linha "N casos do Diagnóstico") e o campo da empresa. Testes: *Corrigir…* do Diagnóstico abre com os casos; aplicar atualiza o Diagnóstico aberto e marca o arquivo como alterado.
- [ ] **Passo 5:** `medir_regras.py` nos reais. Esperado: `icms_item` 11, `icms_resumo` 0, `saida_sem_icms` 1, `isento_com_icms` 1 (aviso), `aliq_interestadual` 0. Diferença daqui é investigada e explicada no CHANGELOG, não ajustada no teste.
- [ ] **Passo 6:** suíte, CHANGELOG, versão, commit.

### Tarefa 4: operação e *Trocar CFOP em massa*

**Files:**
- Modify: `regras_documentos.py`, `decisoes.py`, `sped_model.py`, `dialogos/correcao.py`, `interface/acoes.py` (`act_trocar_cfop`, `GRUPO_NOTAS`, condição `ARQUIVO`), `controladores/gerais.py`
- Test: `tests/test_troca_cfop.py` (novo), `tests/test_regras_documentos.py`, `tests/test_interface.py`

**Interfaces:**
- Consumes: `DialogoDecisaoLote`, `DECISOES`, `uids` da Tarefa 3.
- Produces:
  - `SpedDocument.alvos_cfop(escopo="todos", modelos=None, cfop=None, uids=None) -> list[Registro]`: C170; sem itens, C190/C175; e C590, D190, D590.
  - `SpedDocument.trocar_cfop(trocas: dict[str, dict], escopo="todos", modelos=None, uids=None) -> dict`, com `trocas = {"5102": {"cfop": "1102", "cst": None, "aliq": None}}`; devolve `{"itens", "resumos", "notas"}`.
  - `rotinas.sugerir_cfop(cfop: str, entrada: bool, fora_da_uf: bool, validos: set[str], correlacoes: dict) -> str | None`.
  - `regras_base.uf_da_contraparte(doc, nota) -> str` (código IBGE de 2 dígitos, ou "").

**Regras:**

| id | Condição exata | Gravidade | Correção |
|---|---|---|---|
| `cfop_operacao` (existe) | — | erro | *Trocar CFOP em massa* |
| `cfop_uf` (ICMS e Contribuições) | Modelo diferente de 65 e `uf_da_contraparte` conhecida: CFOP 1/5 com UF diferente da do 0000, ou 2/6 com a mesma UF | aviso | *Trocar CFOP em massa* |
| `nfce_operacao` | Modelo 65 com IND_OPER 0 ou IND_EMIT 1 | erro | Decisão: saída própria **só** para chave com o CNPJ da empresa; ou remover a nota |
| `emitente_chave` | NF-e fora das séries 890–899, IND_EMIT × CNPJ da chave | erro | Decisão: trocar o IND_EMIT; os casos em que IND_OPER também contraria ficam na grade |
| `cancelada_com_valor` | COD_SIT 02 a 05 com VL_DOC maior que zero ou com filhos | erro | Decisão: foi cancelada (deixa `IDENTIFICACAO` e tira os filhos) ou não foi (COD_SIT 00) |

`uf_da_contraparte`: na nota de terceiro com chave de 44 dígitos, os 2 primeiros; senão, os 2 primeiros do COD_MUN do participante brasileiro; senão, "". `emitente_chave` substitui o que `ind_emit` e `guia_chave_nfe` já dizem do mesmo registro: um caso, um achado.

- [ ] **Passo 1: testes que falham**

```python
VALIDOS = {"1102", "2102", "5102", "6102", "5405", "6404", "1403"}
def test_sugestao(self):
    s = lambda *a, **k: sugerir_cfop(*a, validos=VALIDOS, correlacoes=k)
    self.assertEqual(s("5102", False, True), "6102")
    self.assertIsNone(s("5405", False, True))          # 6405 não existe
    self.assertEqual(s("5102", True, False), "1102")   # troca só o dígito
    self.assertEqual(sugerir_cfop("5405", True, False, VALIDOS,
                                  {"5405": ["1403"]}), "1403")
    self.assertIsNone(sugerir_cfop("5405", True, False, VALIDOS,
                                   {"5405": ["1403", "1102"]}))  # ambíguo

def test_uf_sai_da_chave_e_nao_do_cadastro(self):
    # participante de MG no 0150, chave começando por 35, CFOP 2102
    self.assertEqual(_acusa("cfop_uf"), 0)
def test_sem_municipio_ou_do_exterior_se_abstem(self): ...
def test_troca_refaz_o_resumo_e_funde_o_repetido(self):
    # NFC-e com C190 000/5102/18 e 000/5405/18; trocar 5405 por 5102
    self.assertEqual(_valores(doc, "C190", "VL_OPR"), ["50,00"])
def test_troca_no_contribuicoes_muda_c170_e_c175(self): ...
def test_nfce_de_outro_emitente_nao_vira_venda(self):
    res = DECISOES["nfce_operacao"].aplicar(doc, "propria", [nota.uid])
    self.assertEqual(res["alterados"], 0)
def test_nota_cancelada_guarda_so_a_identificacao(self): ...
```

Os três com `...`: o primeiro monta o 0150 com COD_MUN vazio e depois com COD_PAIS `1600`, sem chave, e espera 0; o segundo usa `contrib_basico` com um C175 a mais e confere os dois registros; o terceiro confere que os campos preenchidos do C100 são exatamente os de `IDENTIFICACAO["C100"]` e que não sobra filho.

- [ ] **Passo 2:** implementar domínio até verde. `trocar_cfop` na nota com itens refaz C190 por `consolidar_c190` e, no Contribuições, não recalcula o bloco M.
- [ ] **Passo 3:** `DialogoTrocarCfop`: uma linha por CFOP atual (casos, sugestão editável, novo CST, nova alíquota); CFOP fora da tabela bloqueia *Aplicar* com `comum.marcar_erro`. O aviso final oferece *Recalcular crédito e débito ICMS(E110)* ou *Recalcular PIS/COFINS (bloco M)*.
- [ ] **Passo 4:** medição. Esperado: `cfop_operacao` 12, todos D190; `cfop_uf` 117 itens em cada leiaute; `emitente_chave` 3; `nfce_operacao` e `cancelada_com_valor` 0.
- [ ] **Passo 5:** suíte, CHANGELOG, versão, commit.

### Tarefa 5: totalizadores, notas repetidas e E116

**Files:**
- Modify: `sped_model.py` (`consolidar_c190`, totais, E116), `regras_guia.py` (`SOMAS_DO_ANALITICO`, `RECALCULAR_TOTAIS`), `regras_documentos.py`, `decisoes.py`, `diagnostico.py`, `acoes.py` (`act_totais_notas`, "Recalcular totais das notas…", `GRUPO_ICMS`), `controladores/icms.py`
- Test: `tests/test_calculos.py`, `tests/test_regras_documentos.py`, `tests/test_correcoes.py`

**Interfaces:**
- Produces:
  - `consolidar_c190` preserva `COD_OBS` quando os C190 antigos da mesma `chave_c190` têm um único valor; com mais de um, mantém o primeiro.
  - `SpedDocument.acertar_totais_das_notas(uids=None) -> dict`: base, ICMS, ST e IPI pelos analíticos em C100/C190, D100/D190, C500/C590 e D500/D590; VL_MERC do C100 só quando está **abaixo** da soma dos itens. VL_DOC, VL_PIS e VL_COFINS nunca mudam. Devolve `{"notas", "campos"}`.
  - `SpedDocument.repetidos(tipos: tuple[str, ...]) -> list[GrupoRepetidos]`, `GrupoRepetidos(registros, identicos: bool, difere: list[str])`, dentro do mesmo pai. Notas: chave de acesso de 44 dígitos ou, sem ela, a chave do leiaute. Cadastros (Tarefa 7): o código. Idêntico conta os filhos.
  - `NOTAS = ("C100", "C500", "D100", "D500")`.
  - `SpedDocument.ajustar_e116() -> dict | None`: grava VL_OR = VL_ICMS_RECOLHER + DEB_ESP só com um E110 e um E116; nos demais casos, `None`.
- Regra `nota_repetida` (ICMS e Contribuições, erro). Decisão: manter a primeira, manter a última. Os registros dela saem de `chave_manual`.

- [ ] **Passo 1: testes que falham**

```python
def test_consolidar_preserva_a_observacao(self): ...      # COD_OBS "OBS1"
def test_totais_nao_tocam_vl_doc_nem_pis(self):
    # VL_DOC 930,00 com mercadoria 1.000,00 (desoneração), VL_PIS 5,00
    doc.acertar_totais_das_notas()
    self.assertEqual((_c100("VL_DOC"), _c100("VL_PIS")), ("930,00", "5,00"))
def test_totais_do_c500_e_do_d500(self): ...
def test_nota_sem_itens_nem_resumo_nao_muda(self): ...
def test_repetida_com_situacao_diferente(self):
    g, = doc.repetidos(NOTAS)
    self.assertEqual((g.identicos, g.difere), (False, ["COD_SIT"]))
def test_mesma_nota_em_estabelecimentos_diferentes_nao_repete(self): ...
def test_e116_com_duas_guias_nao_e_ajustado(self):
    self.assertIsNone(doc.ajustar_e116())
def test_nota_repetida_nao_conta_em_chave_manual(self): ...
```

Cada `...` segue o nome: o arquivo sintético tem só o que o nome diz e a asserção é o valor antes e depois.

- [ ] **Passo 2:** implementar até verde; ligar `RECALCULAR_TOTAIS` à ação nova e trocar o nome do módulo pelo dela, inclusive nas listas de `assistente.py`.
- [ ] **Passo 3:** medição. Esperado: 50 diferenças de total e zero depois de `acertar_totais_das_notas`; `nota_repetida` 2, ambas idênticas.
- [ ] **Passo 4:** suíte, CHANGELOG, versão, commit.

### Tarefa 6: *Corrigir o que é seguro*

**Files:**
- Create: `correcao_segura.py`
- Modify: `dialogos/verificacao.py`, `controladores/gerais.py`, `acoes.py` (`act_corrigir_seguro`, `FAIXA`, `ARQUIVO`)
- Test: `tests/test_correcao_segura.py` (novo), `tests/test_interface.py`

**Interfaces:**
- Consumes: tudo das tarefas 1 e 5.
- Produces: `Passo(id, rotulo, layouts, aplicar: Callable[[SpedDocument], int])`; `PASSOS`, nesta ordem: `campos` (normalizar), `cod_gen`, `chaves` (fundir), `resumos` (C190), `notas_identicas`, `totais`, `e110`, `e116`; `previa(doc, com=None) -> list[tuple[Passo, int]]`, que roda numa cópia; `aplicar(doc, ids: set[str]) -> Resultado(feitos: dict[str, int], parou_em: str | None, erro: str)`.

- [ ] **Passo 1: testes que falham**

```python
def test_previa_nao_toca_no_documento(self):
    antes = doc.gerar_texto(); previa(doc)
    self.assertEqual(doc.gerar_texto(), antes)
def test_segunda_rodada_nao_muda_nada(self):
    aplicar(doc, TODOS); texto = doc.gerar_texto()
    self.assertEqual(sum(aplicar(doc, TODOS).feitos.values()), 0)
    self.assertEqual(doc.gerar_texto(), texto)
def test_recusa_diz_o_passo_e_guarda_o_que_fez(self):
    # VL_ICMS "abc" num C170: parou_em == "resumos", campos já corrigidos
def test_arquivo_com_sobra_depois_do_9999_e_recusado(self):
    # parou_em == "campos", nada alterado, erro com a orientação do achado
def test_passo_desmarcado_nao_roda(self): ...
def test_nao_cria_erro_novo(self):
    # tipos de erro depois ⊆ tipos de erro antes
def test_contribuicoes_so_roda_os_passos_dele(self): ...
```

- [ ] **Passo 2:** implementar. Nada de decisão entra aqui; com XMLs carregados na sessão, a tela oferece antes *Importar XMLs*, que já tem o próprio *Corrigir o que é seguro*.
- [ ] **Passo 3:** tela: botão no Diagnóstico com o número de grupos; prévia por `comum.em_segundo_plano`, com uma caixa por passo; resultado por `informar`; `_marcar_alterado` e abas refeitas.
- [ ] **Passo 4:** rodar `previa` e `aplicar` nos 66 reais por `medir_regras.py --corrigir` (em memória, sem gravar). Esperado: nenhum tipo de erro novo em arquivo nenhum, e a segunda rodada com zero.
- [ ] **Passo 5:** suíte, CHANGELOG, versão, commit.

### Tarefa 7: cadastros

**Files:**
- Modify: `diagnostico.py`, `referencias.py` (`cadastros_citados`), `sped_model.py`, `regras_documentos.py`, `decisoes.py`, `acoes.py` (`act_cadastros_sem_uso`, "Remover cadastros sem uso…", `GRUPO_CADASTROS`)
- Test: `tests/test_regras_documentos.py`, `tests/test_correcoes.py`

**Interfaces:**
- Consumes: `SpedDocument.repetidos` (Tarefa 5).
- Produces: `referencias.cadastros_citados(estrutura) -> dict[tuple[str, str], tuple[str, str]]`, que é `do_descritor` mais os campos com `datasource` `COD_PART_0150_SV`, `UNID_0190_SV` e equivalentes do 0200, 0400, 0450 e 0460; `SpedDocument.cadastros_sem_uso() -> dict[str, list[Registro]]` (0150, 0190, 0400, 0450, 0460); `SpedDocument.remover_cadastros(uids) -> dict[str, int]`.
- O achado "sem uso" passa a usar `cadastros_citados` e ganha ocorrências. O 0200 continua na ferramenta dele.
- Regra `cadastro_repetido` (ICMS e Contribuições, erro): 0150, 0190 ou 0200 com o mesmo código, por `repetidos`. Decisão: manter o primeiro, manter o último. Os registros dela saem de `chave_manual`.

- [ ] **Passo 1: testes que falham**

```python
def test_participante_citado_so_no_k200_nao_e_removido(self):
    # 0150 F2, citado só em K200.COD_PART
    self.assertNotIn("F2", [_cod(r) for r in doc.cadastros_sem_uso()["0150"]])
def test_todo_campo_do_leiaute_que_cita_cadastro_esta_no_mapa(self):
    # base 020 e 006: nenhum datasource *_0150_*/_0190_*/... fora do mapa
def test_remover_nao_deixa_referencia_quebrada(self):
    # depois de remover: nenhum achado ref_ausente novo
def test_produto_repetido(self):
    # 0200 P1 duas vezes, NCM diferente; mantido o último
    res = DECISOES["cadastro_repetido"].aplicar(doc, "ultimo", uids)
    self.assertEqual((res["alterados"], _ncm("P1")), (1, ["22021000"]))
```

- [ ] **Passo 2:** implementar até verde.
- [ ] **Passo 3:** medição e a remoção em memória nos 66 reais. Esperado: zero referência quebrada depois dela e `cadastro_repetido` 10.
- [ ] **Passo 4:** suíte, CHANGELOG, versão, commit.

### Tarefa 8: fechamento da etapa

**Files:** `README.md`, `CHANGELOG.md`, `CLAUDE.md`, `CONTEXT.md`, `docs/ROADMAP.md`, `docs/ROADMAP_REGRAS_PVA.md`, `docs/COBERTURA.md`, `docs/TESTES.md`, `docs/DIRETRIZES_INTERFACE.md`, `tests/test_correcao_segura.py`

- [ ] **Passo 1:** teste `test_arquivo_com_um_erro_de_cada_tipo_fica_sem_erros`: SPED sintético com um caso de cada regra de gravidade erro; *Corrigir o que é seguro* mais uma resposta por decisão deixam zero erros, sem `set_valor` no teste.
- [ ] **Passo 2:** medir o tempo de `diagnostico.verificar` nos 5 maiores arquivos, três vezes, contra o commit `9f4afe9`. Passou de 1,3 vez: reduzir as varreduras, com um índice por registro partilhado pelas regras.
- [ ] **Passo 3:** comparar os **erros** novos com o que o PVA gravou, nos arquivos que têm banco na máquina (`consolidador/banco_pva.py`, só leitura). Erro nosso que o PVA não acusou é explicado ou rebaixado para aviso.
- [ ] **Passo 4:** documentos. O `CLAUDE.md` ganha a seção "Regras de documentos e decisões em lote" e perde a frase de que o bytecode do PVA não traz condições; o comentário igual em `diagnostico.py` sai junto. O `ROADMAP_REGRAS_PVA.md` aponta para este plano e troca o motor SQL pelo ADR 0003.
- [ ] **Passo 5:** `git add` dos documentos do desenho, commit, `gerar_executavel.py --modo todos`, `gerar_instalador.py` (nesta ordem) e o autoteste dos três modos.
- [ ] **Passo 6: com a pessoa.** Combinar um horário com a máquina livre: corrigir uma cópia de um arquivo real, importar e validar no PVA de ensaio. Só depois as ações novas passam a `pronta=True`.
