# Tela das ferramentas em caixas (Entrega 1) — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Com um arquivo aberto, a pessoa vê todas as ferramentas em caixas lado a lado, sem rolar, com o diagnóstico em destaque, os dois impostos ativos, uma barra com ícones e um botão de voltar em toda tela.

**Architecture:** A tabela única (`interface/acoes.py`) passa a dizer a ordem dos grupos conforme o arquivo e quais ferramentas moram no outro SPED. Uma função pura (`interface/arranjo.py`) decide linhas, colunas e tamanho do cartão; o widget `AreaDeCaixas` a aplica a cada mudança de tamanho. A faixa do alto lê o mesmo diagnóstico do assistente, e o controlador novo `outro_sped` abre o SPED do outro imposto e dispara a ferramenta lá.

**Tech Stack:** Python 3.15.2, PyQt6, MegUI 3 (`tema_tokens.py` gerado), unittest.

**Spec:** `docs/superpowers/specs/2026-12-23-tela-das-ferramentas-em-caixas-design.md` (só a Entrega 1). Mockup: `.superpowers/brainstorm/tela-ferramentas/mockup-v3.html`.

## Global Constraints

- Tudo em pt-BR, sem "você", caixa de frase, sem emoji.
- Nenhuma cor ou medida literal na interface: tokens de `tema_tokens.py` ou `tema._EXTENSAO` (`tests/test_tema.py` reprova). Largura e altura de cartão são múltiplos de token ou constantes nomeadas num lugar só.
- Um só acento por tela: o botão *Continuar* do assistente.
- Nada de janela separada: pergunta é `Caixa`, resultado é `informar`. Só `QFileDialog` é do Windows.
- Exceção num slot do Qt derruba o programa: o que roda em `QTimer` ou clique trata a sua.
- Uma ação é uma linha de `acoes.ACOES`; o nome é um só em cartão, Guia, título, textos do domínio e documentação (`tests/test_nomes_unicos.py`).
- Ícone desenhado em `icones.py`; nada de QtSvg.
- O programa só usa os temas `claro` e `escuro` (as paletas de alto contraste existem no gerado, mas não são ligadas): o teste de contraste cobre os dois.
- Nenhum cálculo fiscal muda. Nenhum dado de cliente em código, teste ou documentação.
- Patches direcionados, no checkout principal. **Sem commit até a pessoa pedir**: cada tarefa termina com os testes dela e a suíte verdes.
- Rodar: `.venv/Scripts/python -m unittest tests.test_X -v`. Suíte: os módulos de `tests/` divididos em 4 processos em paralelo; todos têm de rodar.

## Review Focus

1. O outro SPED é aberto pela primeira vez e o programa oferece trazer correções: a ferramenta pedida só roda **depois** da resposta, senão o bloco M sai calculado sobre dados velhos (Task 3).
2. Arquivo fechado ou trocado com a conferência do Quick agendada: a faixa mostra o arquivo atual, e nada estoura (Task 4).
3. Janela menor que a do aceite (800 × 600): aparece rolagem vertical, e nenhum nome é cortado (Task 5).
4. Redimensionar com o foco num cartão: o foco continua nele, e o Tab segue a ordem de leitura das caixas (Task 5).
5. Trocar o tema com a tela aberta: ícones, caixas e faixa mudam juntos (Task 7).

---

### Task 1: A tabela de ações na ordem nova

**Files:**
- Modify: `sped_tables/interface/acoes.py`, `sped_tables/dominio/diagnostico.py`, `sped_tables/dominio/regras_guia.py`, `sped_tables/interface/dialogos/erp.py`
- Test: `tests/test_acoes.py`, `tests/test_interface.py`, `tests/test_guia_ferramentas.py`

**Interfaces:**
- Produces:
  - `acoes.GRUPO_ARQUIVO = "arquivo"`
  - `acoes.GRUPOS`, na ordem e com os títulos: ICMS, PIS/COFINS, Cadastros, Notas, XMLs, Inventário, Empresa, Arquivo
  - `acoes.mora_no_outro(acao, layout) -> bool`
  - `acoes.grupos_da_tela(layout, modo, versao=None) -> list[tuple[str, str, list[Acao]]]` (chave, título, ações), sem grupo vazio
  - `act_registros` (rótulo *Registros do arquivo*, método `ver_registros`, `ARQUIVO`, `GRUPO_ARQUIVO`, três modos)

- [ ] **Step 1: Escrever os testes que falham** em `tests/test_acoes.py`

```python
def test_imposto_do_arquivo_vem_primeiro(self):
    for layout, dois in (("ICMS", ["ICMS", "PIS/COFINS"]),
                         ("CONTRIB", ["PIS/COFINS", "ICMS"])):
        titulos = [t for _c, t, _a in acoes.grupos_da_tela(layout, "full")]
        resto = ["Cadastros", "Notas", "XMLs"] + \
            (["Inventário"] if layout == "ICMS" else []) + ["Empresa", "Arquivo"]
        self.assertEqual(titulos, dois + resto)

def test_os_dois_impostos_inteiros_nos_dois_leiautes(self):
    for layout in ("ICMS", "CONTRIB"):
        g = {c: [a.atributo for a in l]
             for c, _t, l in acoes.grupos_da_tela(layout, "quick")}
        self.assertEqual(len(g[acoes.GRUPO_ICMS]), 5)
        self.assertEqual(len(g[acoes.GRUPO_PIS_COFINS]), 3)

def test_mora_no_outro_so_para_imposto(self):
    pa = acoes.por_atributo
    self.assertTrue(acoes.mora_no_outro(pa("act_recalc_m"), "ICMS"))
    self.assertTrue(acoes.mora_no_outro(pa("act_recalc_icms"), "CONTRIB"))
    self.assertFalse(acoes.mora_no_outro(pa("act_recalc_m"), "CONTRIB"))
    self.assertFalse(acoes.mora_no_outro(pa("act_cod_gen"), "CONTRIB"))
    self.assertFalse(acoes.mora_no_outro(pa("act_recalc_m"), None))

def test_arquivo_por_modo(self):
    def arq(modo):
        return [a.atributo for c, _t, l in acoes.grupos_da_tela("ICMS", modo)
                if c == acoes.GRUPO_ARQUIVO for a in l]
    self.assertEqual(arq("quick"), ["act_registros"])
    self.assertEqual(arq("full"), ["act_registros", "act_versoes"])
```

- [ ] **Step 2: Rodar e ver falhar** — `tests.test_acoes`: `AttributeError: ... 'grupos_da_tela'`.
- [ ] **Step 3: Implementar em `acoes.py`.** Reordenar os blocos de `ACOES` na ordem de `GRUPOS`; `act_versoes` sai de `MENU_RAIZ` para `GRUPO_ARQUIVO`. `mora_no_outro` vale só para `GRUPO_ICMS` e `GRUPO_PIS_COFINS`. `grupos_da_tela` usa `visiveis`; ação entra se `mora_no_outro` ou (`aparece` e `habilitada`). `aparece` e `habilitada` não mudam. Descrições: *Registros do arquivo* — "Abre a planilha com todos os registros do arquivo, para ver, filtrar e editar campo a campo."; *Versões do arquivo* — "Mostra as cópias guardadas deste arquivo a cada importação e gravação, com o que mudou, e permite voltar a uma delas."
- [ ] **Step 4: Trocar os nomes velhos** (`ICMS Direto` → `ICMS`, `PIS/COFINS Direto` → `PIS/COFINS`, `Empresa e regime` → `Empresa`) em `diagnostico.py`, `regras_guia.py`, nos testes e no `README.md`. Em `erp.py`, o caminho vira "Configurações → Conexões com sistemas". Atualizar `CATALOGO` e `test_grupos_na_ordem`.
- [ ] **Step 5: Verificar** — `tests.test_acoes tests.test_nomes_unicos tests.test_guia_ferramentas tests.test_interface tests.test_modos`: OK. `grep -rn "ICMS Direto\|Empresa e regime" sped_tables README.md`: vazio.

### Task 2: O arranjo das caixas

**Files:**
- Create: `sped_tables/interface/arranjo.py` (sem Qt), `tests/test_arranjo.py`

**Interfaces:**
- Produces:

```python
@dataclass(frozen=True)
class Caixa:
    itens: int           # quantidade de cartões
    largura_titulo: int  # o que o título pede, já com a margem da caixa

@dataclass(frozen=True)
class Medidas:
    entre_caixas: int; entre_cartoes: int
    margem: int          # soma das margens laterais da caixa
    cabeca: int          # título + margens verticais da caixa
    max_linhas: int = 4

@dataclass(frozen=True)
class Arranjo:
    linhas: tuple        # ((indice_da_caixa, ...), ...)
    colunas: tuple       # colunas de cada caixa, pelo índice
    cartao: tuple        # (largura mínima, altura)
    altura: int          # altura total
    cabe: bool

def arranjar(caixas, largura, altura, tamanhos, medidas) -> Arranjo
```

`tamanhos` é a lista `(largura, altura)` do maior para o menor; a altura já vem com o que o nome mais comprido pede.

- [ ] **Step 1: Escrever os testes que falham.** Base: `M = Medidas(12, 8, 24, 48)`, `T = [(150,128),(136,112),(128,98),(124,88),(118,74),(108,74)]`, `ICMS = [Caixa(n, 110) for n in (5,3,5,3,3,1,1,2)]`.

```python
def test_ordem_preservada_e_toda_caixa_uma_vez(self):
    a = arranjar(ICMS, 1480, 560, T, M)
    self.assertEqual([i for l in a.linhas for i in l], list(range(8)))

def test_cabe_e_nenhuma_linha_passa_da_largura(self):
    for larg, alt in ((1480, 560), (1144, 500), (968, 440)):
        a = arranjar(ICMS, larg, alt, T, M)
        self.assertTrue(a.cabe); self.assertLessEqual(a.altura, alt)
        for linha in a.linhas:
            soma = sum(max(ICMS[i].largura_titulo, a.colunas[i] * a.cartao[0]
                           + (a.colunas[i] - 1) * 8 + 24) for i in linha)
            self.assertLessEqual(soma + 12 * (len(linha) - 1), larg)

def test_maior_cartao_que_cabe(self):
    self.assertEqual(arranjar(ICMS, 3000, 3000, T, M).cartao, (150, 128))

def test_sem_espaco_devolve_o_menor_e_avisa(self):
    a = arranjar(ICMS, 400, 200, T, M)
    self.assertFalse(a.cabe); self.assertEqual(a.cartao, (108, 74))

def test_largura_menor_que_um_cartao(self):
    a = arranjar(ICMS, 60, 200, T, M)
    self.assertFalse(a.cabe); self.assertTrue(all(c == 1 for c in a.colunas))

def test_vazio(self):
    self.assertEqual(arranjar([], 800, 600, T, M).linhas, ())
```

- [ ] **Step 2: Rodar e ver falhar** — `ModuleNotFoundError`.
- [ ] **Step 3: Implementar `arranjar`.** Para cada tamanho, do maior para o menor, testar toda partição contígua das caixas em linhas. Em cada linha, começar com 1 fileira de cartões por caixa e subir até a linha caber na largura: colunas = `ceil(itens / fileiras)`. A altura da linha é a da caixa com mais fileiras. O primeiro tamanho com algum arranjo que caiba na altura (até `max_linhas` linhas) vence; no empate, a menor soma de `(sobra da linha / largura)²` mais 0,04 por lugar vazio na caixa. Nenhum tamanho cabe: o menor cartão, o arranjo de menor altura, sem limite de linhas, `cabe=False`. Largura menor que uma caixa: uma por linha, uma coluna.
- [ ] **Step 4: Verificar** — `tests.test_arranjo`: OK, em menos de 1 s.

### Task 3: Abrir o outro SPED e continuar nele

**Files:**
- Create: `sped_tables/interface/controladores/outro_sped.py`, `tests/test_outro_sped.py`
- Modify: `sped_tables/interface/controladores/comparacao_impostos.py`, `controladores/arquivo.py`, `janela.py` (o mixin)

**Interfaces:**
- Consumes: `acoes.mora_no_outro`, `acoes.nome`; `_outros_do_aberto()`; `abrir_caminho(caminho) -> bool`.
- Produces:
  - `ControladorOutroSped.abrir_no_outro_sped(atributo: str) -> None`
  - `ControladorComparacaoImpostos._escolher_outro(titulo) -> tuple[str, SpedDocument, str] | None` (caminho, documento, estabelecimento), extraído de `_comparar_com_arquivo`, que passa a usá-lo
  - `ControladorOutroSped._depois_de_carregar(resultado) -> None`, chamado pelo `_carregado` no lugar de `_oferecer_ao_importar`

- [ ] **Step 1: Escrever os testes que falham.** Montar o par com `tests/fabrica.py` como em `tests/test_comparacao_impostos_tela.py`; `Caixa`, `Pergunta` e `QFileDialog` com `mock.patch` no módulo do controlador.

```python
def test_abre_o_outro_e_roda_a_ferramenta(self):
    # ICMS aberto, Contribuições no acervo, resposta "Abrir e continuar"
    j.abrir_no_outro_sped("act_alterar_pis_cofins"); _esperar(500)
    self.assertEqual(j.doc.layout, "CONTRIB")
    self.assertEqual(j.caminho, caminho_contrib)          # o original, não a cópia
    self.assertIn("DialogoAlterarPisCofins", j._janelas)

def test_cancelar_nao_muda_nada(self): ...        # doc é o mesmo; nada em _janelas
def test_alteracao_nao_salva_cancelada_nao_roda(self): ...
    # sessao.alterado = True e a pergunta de salvar respondida com Cancelar:
    # o documento é o mesmo e a ferramenta não foi acionada
def test_sem_acervo_pede_o_arquivo(self): ...     # Quick: sem "Abrir e continuar"
def test_original_sumiu_pede_o_arquivo(self): ... # os.remove(caminho_origem)
def test_arquivo_de_outro_mes_e_recusado(self): ...
    # informar com "do mesmo mês"; documento não muda
def test_dois_estabelecimentos_pergunta_qual(self): ...

def test_ferramenta_espera_a_oferta_de_correcoes(self):
    # Review Focus 1: outro arquivo nunca importado, com correções a trazer
    j.abrir_no_outro_sped("act_recalc_m"); _esperar(500)
    self.assertFalse(rodou)                       # recalcular_bloco_m patchado
    dlg_trazer.accept(); _esperar(100)
    self.assertTrue(rodou)                        # e depois de aplicar
```

- [ ] **Step 2: Rodar e ver falhar** — `AttributeError: abrir_no_outro_sped`.
- [ ] **Step 3: Implementar.** Texto da pergunta, título = `acoes.nome(acao)`:
  - achado: "Este cálculo fica no **EFD Contribuições**. O arquivo de MM/AAAA desta empresa foi encontrado. Abrir e continuar nele?" — `Cancelar`, `Escolher outro arquivo…`, `Abrir e continuar` (primário);
  - não achado: "Este cálculo fica no **EFD Contribuições**. O arquivo de MM/AAAA desta empresa não está no programa." — `Cancelar`, `Escolher arquivo…` (primário).

  "Achado" exige `os.path.isfile(outro.caminho_origem)`. No outro sentido, "EFD ICMS/IPI". `_escolher_outro` passa a dar as mensagens pelo `titulo` recebido.
- [ ] **Step 4: A ordem depois de abrir.** Guardar `(doc, atributo)` como pendente só quando `abrir_caminho` devolve `True`. `_depois_de_carregar` roda `_oferecer_ao_importar`; havendo diálogos `trazer:*` em `_janelas`, dispara o pendente no `finished` do último, por `QTimer.singleShot(0, …)`; não havendo, na hora. Disparar é `getattr(self, atributo).trigger()`, só se `self.doc is doc`; o pendente é consumido uma vez.
- [ ] **Step 5: Verificar** — `tests.test_outro_sped tests.test_comparacao_impostos_tela tests.test_companion`: OK.

### Task 4: A faixa da validação

**Files:**
- Create: `sped_tables/interface/telas/faixa_validacao.py`, `tests/test_faixa_validacao.py`
- Modify: `sped_tables/dominio/diagnostico.py`, `controladores/gerais.py`, `controladores/arquivo.py`, `telas/ferramentas.py`
- Test: `tests/test_diagnostico.py`, `tests/test_tela_ferramentas.py`, `tests/test_interface.py`

**Interfaces:**
- Produces:
  - `diagnostico.principais(achados, n=3) -> list[tuple[int, str, str]]`: (quantidade, gravidade, texto); erros primeiro, depois maior quantidade, no empate a ordem do diagnóstico. Texto: `"0150.END: campo obrigatório em branco"`; sem campo, `"C190: …"`; sem registro, só o detalhe.
  - `FaixaValidacao(com_assistente: bool)` com `conferindo()`, `mostrar(erros, avisos, principais, ressalva="")`, `falhou()`, `etapa(numero, total, nome)`, `definir_compacta(bool)`; sinais `ver_diagnostico`, `tentar_de_novo`, `continuar`
  - `ControladorGerais._conferir_achados()`: roda o diagnóstico e guarda `achados`, `info` e `falha` em `_estado_do_assistente()`; `ControladorGerais._ressalva(info) -> str`
  - `TelaFerramentas.faixa` e `TelaFerramentas.atualizar_faixa()`

- [ ] **Step 1: Escrever os testes que falham**

```python
def test_principais_erros_antes_e_por_quantidade(self):
    A = diagnostico.Achado
    a = [A("x", "0200", "", "sem uso", 9, gravidade="aviso"),
         A("x", "0150", "END", "em branco", 1),
         A("x", "C190", "", "soma não confere", 2)]
    self.assertEqual(diagnostico.principais(a, 2), [
        (2, "erro", "C190: soma não confere"), (1, "erro", "0150.END: em branco")])

def test_textos_da_faixa(self):
    f = FaixaValidacao(True); f.mostrar(3, 9, [(2, "erro", "C190: x")])
    self.assertEqual(f.lbl_totais.text(), "3 erros que o PVA recusa · 9 avisos")
    f.mostrar(1, 1, []); self.assertEqual(
        f.lbl_totais.text(), "1 erro que o PVA recusa · 1 aviso")
    f.mostrar(0, 0, []); self.assertEqual(
        f.lbl_totais.text(), "Nenhum problema nas verificações automáticas")
    f.etapa(3, 6, "Correção"); self.assertEqual(
        f.lbl_etapa.text(), "Etapa 3 de 6: Correção")

def test_ressalva_nunca_vira_aprovacao(self):
    f.mostrar(0, 0, [], "a versão 021 do leiaute não está na base de referência")
    self.assertNotIn("Nenhum problema nas verificações", f.lbl_totais.text())
    self.assertIn("Conferência parcial", f.lbl_totais.text())

def test_falha_oferece_tentar_de_novo(self):
    f.falhou()
    self.assertEqual(f.lbl_totais.text(), "Não foi possível conferir o arquivo")
    f.b_diagnostico.click()          # rótulo "Tentar de novo"; emite tentar_de_novo

def test_compacta_esconde_a_lista(self): ...   # totais e botões continuam

# em test_tela_ferramentas, com o arquivo aberto:
def test_faixa_nos_tres_modos(self): ...
    # quick: sem painel do assistente e com totais preenchidos ao abrir,
    # nenhuma ferramenta aberta sozinha; companion e full: os dois painéis
def test_quick_reconfere_depois_de_alterar(self): ...
def test_fechar_com_conferencia_agendada(self): ...   # Review Focus 2
    # altera, fecha e abre outro antes dos 300 ms: a faixa é do novo; erros == []
def test_diagnostico_que_levanta(self): ...
    # mock de diagnostico.verificar levantando: faixa em "Não foi possível…"
```

- [ ] **Step 2: Rodar e ver falhar.**
- [ ] **Step 3: Implementar a faixa.** Dois `cartao()` na proporção 2:1 (sozinho no Quick, ocupa tudo). Diagnóstico: título, totais (erros com papel `erro`, avisos com `aviso`), os três principais numa linha cada, cortados com reticências e o texto inteiro na dica, e *Ver diagnóstico*. Assistente: título, etapa e *Continuar* (`role="accent"`). Com ressalva, os totais viram "Conferência parcial: <ressalva>", seguidos das contagens quando houver.
- [ ] **Step 4: Ligar o estado.** `_etapas_do_assistente(rediagnosticar=True)` passa a chamar `_conferir_achados()`, que registra a falha, atualiza a faixa e deixa a exceção seguir (o painel já a trata). Sem assistente, `_carregado` e `_assistente_alterou` agendam a conferência num `QTimer` único de 300 ms, que trata exceção e confere que o documento ainda é o mesmo. `_texto_sem_achados` passa a usar `_ressalva`.
- [ ] **Step 5: Tirar da tela** `Banner`, `BannerAssistente`, os papéis `cartaoBanner` do tema, os botões *Salvar*/*Fechar* e `lbl_arquivo`. Os testes dos banners passam para a faixa, e o caminho para a planilha vira `botoes["act_registros"]`.
- [ ] **Step 6: Verificar** — `tests.test_faixa_validacao tests.test_diagnostico tests.test_assistente tests.test_tela_ferramentas tests.test_interface tests.test_tema`: OK.

### Task 5: As caixas em relevo

**Files:**
- Create: `sped_tables/interface/area_caixas.py`, `tests/test_area_caixas.py`
- Modify: `sped_tables/interface/tema.py`, `cartao_ferramenta.py`, `telas/ferramentas.py`
- Test: `tests/test_tema.py`, `tests/test_cartao_ferramenta.py`, `tests/test_tela_ferramentas.py`

**Interfaces:**
- Consumes: `arranjar`, `Caixa`, `Medidas`; `acoes.grupos_da_tela`, `acoes.mora_no_outro`; `janela.abrir_no_outro_sped`; `faixa.definir_compacta`.
- Produces:
  - `tema.Paleta.caixa` e `tema.Paleta.cartao_caixa`, em `_EXTENSAO`: claro `#DFE3EA` e `#FFFFFF`; escuro `#393A40` e `#1D1E22`
  - `CartaoFerramenta(rotulo, dica="", destino="", parent=None)`; `altura_para(largura) -> int`; `definir_tamanho(largura_minima, altura)`
  - `AreaDeCaixas(QWidget)`: `definir(grupos: list[tuple[str, list[CartaoFerramenta]]])`, `rearranjar(largura, altura) -> Arranjo`, `arranjo`
  - `TelaFerramentas.botoes` e `.secoes` continuam existindo

- [ ] **Step 1: Escrever os testes que falham**

```python
# test_tema: contraste entre camadas vizinhas, nos dois temas
def test_camadas_da_tela_se_distinguem(self):
    for p in (tema.CLARO, tema.ESCURO):
        self.assertGreaterEqual(contraste(p.surface, p.caixa), 1.2)
        self.assertGreaterEqual(contraste(p.caixa, p.cartao_caixa), 1.2)
        for fundo in (p.caixa, p.cartao_caixa):
            self.assertGreaterEqual(contraste(p.ink, fundo), 4.5)
            self.assertGreaterEqual(contraste(p.ink_2, fundo), 4.5)

# test_tela_ferramentas: o aceite da spec
def test_tudo_cabe_sem_rolar(self):
    for modo in ("quick", "companion", "full"):
        for montador in (icms_basico, contrib_basico):
            for larg, alt in ((1536, 830), (1200, 760), (1024, 700)):
                # janela mostrada nesse tamanho, ferramentas abertas fechadas
                self.assertTrue(t.caixas.arranjo.cabe)
                self.assertEqual(t.rolagem.verticalScrollBar().maximum(), 0)
                for c in t.botoes.values():
                    self.assertGreaterEqual(
                        c.lbl_nome.height(),
                        c.lbl_nome.heightForWidth(c.lbl_nome.width()))

def test_janela_minuscula_rola_sem_cortar(self): ...   # Review Focus 3: 800 × 600
def test_foco_e_tab_depois_de_redimensionar(self): ... # Review Focus 4
    # foco em act_recalc_m, resize: mesmo widget com foco; nextInFocusChain
    # percorre os cartões na ordem de grupos_da_tela

def test_cartao_do_outro_imposto(self):
    # ICMS aberto; janela.abrir_no_outro_sped patchado
    c = t.botoes["act_recalc_m"]
    self.assertEqual(c.lbl_destino.text(), "↗ EFD Contribuições")
    c.click(); chamado.assert_called_once_with("act_recalc_m")
    self.assertTrue(t.botoes["act_recalc_icms"].lbl_destino.isHidden())
```

- [ ] **Step 2: Rodar e ver falhar.**
- [ ] **Step 3: Tema e cartão.** Papel `caixaFerramentas` (fundo `caixa`, raio 12); dentro dela o cartão usa `cartao_caixa` e, no hover, `mistura(cartao_caixa, ink, 6 escuro / 4 claro)`. Sem contorno nem sombra; o foco mantém o anel. Abaixo de 96 px de altura o cartão usa margem `ESPACO["2"]` e mostra só `↗`; a dica e o nome acessível levam "Abre o EFD Contribuições". O nome pode quebrar depois de `/`: espaço de largura zero só no texto exibido; `acoes.nome` não muda.
- [ ] **Step 4: `AreaDeCaixas`.** Posiciona os widgets sem recriá-los (o foco fica). Os `tamanhos` são os seis da Task 2, com a altura = `max(altura, maior altura_para(largura))`. Na linha, a sobra é repartida em proporção à largura pedida por caixa; todas as caixas da linha têm a mesma altura, e os cartões esticam na largura. Caixa: número da posição (`cartaoNum`) e título (`cartaoNome`). Ordem do Tab = ordem dos grupos.
- [ ] **Step 5: `TelaFerramentas`.** `_montar_botoes` usa `grupos_da_tela`; o cartão com `mora_no_outro` chama `janela.abrir_no_outro_sped`, os outros a `QAction`. Refaz no `resizeEvent`, em `recarregar` e na troca de fonte ou escala (`changeEvent`). A faixa fica compacta com a página abaixo de 680 px de altura (constante `ALTURA_FAIXA_COMPLETA`). `LeiauteFluxo` continua no projeto: a tela de verificação o usa.
- [ ] **Step 6: Verificar** — `tests.test_area_caixas tests.test_tema tests.test_cartao_ferramenta tests.test_tela_ferramentas tests.test_interface tests.test_outro_sped`: OK. Capturar a janela nos três tamanhos, nos dois temas e leiautes, e comparar com o mockup.

### Task 6: Voltar, no mesmo lugar em toda tela

**Files:**
- Create: `sped_tables/interface/cabecalho_tela.py`
- Modify: `sped_tables/interface/janela.py`, `telas/ferramentas.py`, `tema.py`
- Test: `tests/test_tela_ferramentas.py`, `tests/test_interface.py`

**Interfaces:**
- Produces:
  - `CabecalhoTela(QWidget)`: `b_voltar`, `lbl_titulo`, `definir(titulo, texto_voltar)`, sinal `voltar`
  - `janela.pag_registros` (página 1 da `pilha`: cabeçalho + `tabs_topo`)
  - `TelaFerramentas.b_voltar` e `.lbl_ferramenta` continuam, apontando para os do cabeçalho

- [ ] **Step 1: Escrever os testes que falham**

```python
def test_voltar_igual_em_toda_tela(self):
    t.botoes["act_registros"].click()
    self.assertIs(j.pilha.currentWidget(), j.pag_registros)
    cab = j.cabecalho_registros
    self.assertEqual(cab.b_voltar.text(), "← Voltar às ferramentas")
    self.assertEqual(cab.lbl_titulo.text(), "Registros do arquivo")
    cab.b_voltar.click()
    self.assertIs(j.pilha.currentWidget(), t)
    j.act_assistente.trigger()                       # companion
    self.assertEqual(cab.lbl_titulo.text(), "Assistente de correção")
    j.act_empresa.trigger()
    self.assertEqual(t.b_voltar.text(), "← Voltar às ferramentas")

def test_mesma_posicao(self): ...
    # mapTo(janela) dos dois b_voltar iguais, com a janela mostrada
def test_voltar_da_planilha_guarda_a_edicao(self): ...
    # set_valor pela grade, voltar, reabrir: valor lá e alterado == True
def test_sem_arquivo_continua_voltar(self): ...      # "← Voltar"
```

- [ ] **Step 2: Rodar e ver falhar.**
- [ ] **Step 3: Implementar.** `tabs_topo` entra em `pag_registros`, página 1 da `pilha`; a página fica transparente no QSS, para a faixa de abas continuar na moldura. O título acompanha a aba corrente (`PainelAssistente` → "Assistente de correção"). Trocar nos testes `currentWidget() is tabs_topo` por `pag_registros`.
- [ ] **Step 4: Verificar** — `tests.test_tela_ferramentas tests.test_interface tests.test_assistente tests.test_grade_planilha`: OK.

### Task 7: A barra com ícones

**Files:**
- Modify: `sped_tables/interface/acoes.py`, `icones.py`, `janela.py`, `tema.py`, `telas/inicial.py`, `dialogos/guia_ferramentas.py`
- Test: `tests/test_acoes.py`, `tests/test_interface.py`, `tests/test_tela_ferramentas.py`, `tests/test_guia_ferramentas.py`; create `tests/test_barra.py`

**Interfaces:**
- Produces:
  - `Acao.icone: str = ""`; `acoes.BARRA_DIREITA`, `acoes.FAIXA` (Diagnóstico e Assistente); saem `MENU_RAIZ`, `MENUS`, `DEPOIS_DO_MENU` e `act_ferramentas`
  - `icones.ICONES` e `icones.icone(nome, paleta) -> QIcon` (normal `ink`, desabilitado `ink_3`, 16 px em 1x, 1,5x e 2x)
  - `janela.b_config` (`QToolButton` com o menu dos itens `MENU_CONFIG`); `janela._ajustar_barra()`

- [ ] **Step 1: Escrever os testes que falham**

```python
def test_ordem_da_barra(self):       # full; quick sem "Empresas"
    self.assertEqual(rotulos(j), ["Abrir", "Salvar", "Salvar como",
        "Abrir no PVA", "Empresas", "Ajuda", "Configurações",
        "Tema escuro", "Fechar arquivo"])

def test_todo_botao_tem_icone_nome_e_dica(self): ...
    # icon não nulo; accessibleName ou texto; toolTip não vazia

def test_toda_acao_tem_caminho(self):
    # cada ação visível, nos três modos: na barra, na faixa, num cartão de
    # algum leiaute ou no menu de Configurações
    self.assertEqual(sem_caminho, [])

def test_barra_estreita_nao_corta(self):
    for larg in (1536, 1200, 1024, 800):
        j.resize(larg, 700); _esperar(50)
        for b in botoes(j):
            self.assertGreaterEqual(b.width(), b.sizeHint().width())
            self.assertLessEqual(b.mapTo(j, b.rect().topRight()).x(), j.width())
    # a 1024, só Ajuda e Tema sem texto, e com accessibleName

def test_trocar_tema_troca_tudo(self): ...   # Review Focus 5
    # cacheKey do ícone de Abrir muda; a cor de um pixel da caixa e do
    # cartão, por grab(), é a do tema novo

def test_full_sem_arquivo_gera_pelos_xmls(self): ...
    # botão "Gerar a partir dos XMLs…" na tela inicial chama gerar_de_xml;
    # ausente numa release (ação com pronta=False)
```

- [ ] **Step 2: Rodar e ver falhar.**
- [ ] **Step 3: Ícones.** Traço de 1,6 numa grade de 24, pontas redondas, pintados com `QPainterPath`: `abrir`, `salvar`, `salvar_como`, `pva`, `empresas`, `ajuda`, `config`, `sol`, `lua`, `fechar`, `diagnostico`, `assistente` (os dois últimos vão na faixa). Formas: as do mockup (constante `I` do HTML).
- [ ] **Step 4: Barra.** À esquerda: Abrir, Salvar, Salvar como | Abrir no PVA | Empresas; um espaçador; à direita: Ajuda, Configurações, Tema | Fechar arquivo. `act_guia` passa a se chamar *Ajuda*, também no título do diálogo. Escrever `descricao` curta para as ações da barra e das configurações. `_ajustar_barra`, no `resizeEvent` e na troca de tema: tudo com texto; não cabendo, Ajuda e Tema só com ícone; ainda não cabendo, todos só com ícone. O `alternar_tema` refaz os ícones.
- [ ] **Step 5: Tela inicial do Full.** Em *Atalhos*, o botão com o rótulo da ação, só se `act_gerar_xml` existir na janela.
- [ ] **Step 6: Tirar o menu.** Remover o botão *Ferramentas*, `menu_ferramentas` e `_menus`; `_habilitar_acoes` fica só com `setEnabled`/`setVisible`. `test_menu_tem_os_grupos_e_as_dicas` vira o teste do menu de Configurações.
- [ ] **Step 7: Verificar** — `tests.test_barra tests.test_acoes tests.test_interface tests.test_tela_ferramentas tests.test_guia_ferramentas tests.test_modos tests.test_tema`: OK.

### Task 8: Prova no programa de verdade, versão e documentação

**Files:**
- Modify: `sped_tables/interface/autoteste.py`, `sped_tables/version.py`, `CHANGELOG.md`, `README.md`, `CLAUDE.md`, `docs/DIRETRIZES_INTERFACE.md`

- [ ] **Step 1: Autoteste.** Itens novos: *ícones da barra* (nenhum nulo) e *caixas das ferramentas* (com o arquivo do autoteste, a 1200 × 760: `arranjo.cabe` e nenhum nome cortado, com as fontes reais).
- [ ] **Step 2: Rodar do código-fonte** — `python sped_editor.py --autoteste` nos três modos (`SPED_TABLES_MODO`), com `SPED_TABLES_DADOS` numa pasta temporária: todos os itens OK.
- [ ] **Step 3: Conferir na tela, com cópias dos arquivos reais.** Nos dois leiautes e temas: abrir, ver a faixa, ir e voltar da planilha e do assistente, ir ao outro SPED pelo ↗ e redimensionar. Comparar com o mockup. Nenhum original é tocado, e nada vai ao PVA.
- [ ] **Step 4: Documentar.** Versão `1.1.0-dev.55` e CHANGELOG. `CLAUDE.md`: "Ao mexer na barra ou no menu", "Tudo embutido" e a tabela de camadas (`arranjo`, `area_caixas`, `faixa_validacao`, `cabecalho_tela`, `outro_sped`). `DIRETRIZES_INTERFACE.md`: caixas, tons novos, ícones, faixa e cabeçalho. `README.md`: barra, grupos e ↗. Nenhuma menção a "menu Ferramentas" ou "Ferramentas na tela" fora do CHANGELOG.
- [ ] **Step 5: Suíte inteira**, com os arquivos reais: OK, e `git diff --stat` só com os arquivos do plano.
