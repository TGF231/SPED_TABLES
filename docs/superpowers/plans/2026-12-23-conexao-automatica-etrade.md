# Conexão automática com o E-Trade — plano

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** conectar ao E-Trade sozinho e trazer produtos, pessoas e o inventário de uma data.

**Architecture:** o domínio ganha `dominio/etrade.py` (perfil, consultas, escolha da filial); a aplicação, `aplicacao/conexao_etrade.py` (descobrir banco e filial); a interface, um diálogo pequeno e o *Avançado*. Leitura, prévia e gravação no SPED são as que já existem.

**Tech Stack:** Python 3.15, PyQt6, pyodbc, unittest.

**Spec:** docs/superpowers/specs/2026-12-23-conexao-automatica-etrade-design.md

## Global Constraints

- Só começa depois do commit da 1.1.0-dev.55; versão 1.1.0-dev.56.
- O banco do ERP só é lido: um SELECT, aceito por `erp.sql_so_leitura`. O adaptador põe a consulta própria em `(...) q`: nada de `WITH`, `ORDER BY` nem `DECLARE`.
- Senha nunca em tela, aviso, log, teste ou commit. Nenhum dado de cliente no repositório.
- Domínio sem Qt; cor e medida só por token; tudo embutido (`Caixa`, `informar`, `abrir_janela`); banco sempre por `no_banco`.
- Textos em português do Brasil.

## Review Focus

- CNPJ do arquivo sem filial igual: pergunta, nunca liga sozinho a outra empresa.
- Data do inventário posterior a hoje ou inválida: recusa com mensagem, sem consultar.
- Dois bancos do E-Trade na instância (produção e teste): escolhe pela filial, ou pergunta.
- Banco sem permissão numa das bases da instância: pula a base, não aborta.
- Perfil `etrade` antigo ou alterado à mão: completa o que falta, não sobrescreve.

---

### Task 1: perfil completo no domínio

**Files:**
- Create: `sped_tables/dominio/etrade.py`, `tests/test_etrade_perfil.py`
- Modify: `sped_tables/dominio/erp.py` (saem `ETRADE`, `_SQL_ETRADE_PRODUTOS`, `perfil_etrade`; `consulta` preenche a origem), `sped_tables/aplicacao/erp.py`, `sped_tables/interface/dialogos/erp.py`, `tests/test_etrade.py` (trocam o import)

**Interfaces — Produces:**
- `etrade.IDENT = "etrade"`, `etrade.TABELAS` (frozenset dos seis nomes da spec)
- `etrade.perfil() -> erp.Sistema` com `produtos`, `participantes`, `estoque`
- `etrade.completar(sistema) -> bool`: põe as entidades vazias e troca a de produtos se for a consulta antiga; True se mudou
- `etrade.filial_do_cnpj(filiais, cnpj) -> dict | None`, com `filiais = [{"codigo", "nome", "cnpj"}]`
- `erp.preencher(sql, empresa="", data=None) -> str`: troca `:empresa` por `int(empresa)` (vazio: 1) e `:dia_seguinte` por `'AAAAMMDD'` de `data + 1 dia` (sem data: amanhã). Empresa não numérica: `ValueError`
- Colunas do estoque: `cod_item, qtd, vl_unit, vl_item, unid, ind_prop, inativo`; `inativo` é `erp.Informacao` nova e opcional da entidade

- [ ] **Step 1: testes que falham**

```python
def test_consultas_sao_um_select_sem_with(self):
    for ent, m in etrade.perfil().entidades.items():
        self.assertTrue(erp.sql_so_leitura(m.sql), ent)
        self.assertTrue(m.sql.startswith("SELECT "), ent)
        self.assertNotIn("ORDER BY", m.sql)

def test_preencher(self):
    s = erp.preencher("f = :empresa AND d >= :dia_seguinte", "2",
                      datetime.date(2026, 12, 31))
    self.assertEqual(s, "f = 2 AND d >= '20270101'")
    with self.assertRaises(ValueError):
        erp.preencher(":empresa", "1; DROP")

def test_filial_pelo_cnpj_so_digitos(self):
    f = [{"codigo": 1, "nome": "A", "cnpj": "11.222.333/0001-81"},
         {"codigo": 2, "nome": "B", "cnpj": ""}]
    self.assertEqual(etrade.filial_do_cnpj(f, "11222333000181")["codigo"], 1)
    self.assertIsNone(etrade.filial_do_cnpj(f, "99999999000191"))
    self.assertIsNone(etrade.filial_do_cnpj(f, ""))

def test_completar_nao_toca_no_que_a_pessoa_mudou(self):
    s = etrade.perfil()
    s.entidades = {"produtos": erp.Mapeamento(tabela="MinhaTabela",
                                              colunas={"cod_item": "X"})}
    self.assertTrue(etrade.completar(s))
    self.assertEqual(s.mapeamento("produtos").tabela, "MinhaTabela")
    self.assertTrue(s.oferece("participantes") and s.oferece("estoque"))
    self.assertFalse(etrade.completar(s))
```

E um teste que roda a consulta do estoque **num SQLite em memória** com as tabelas mínimas, cobrindo cada linha da regra: S, B, E, P, A, I sem relacionado, I de composição 1 e 0, movimento não efetivado, desefetivado, de outra filial, no próprio dia D (não desfaz) e em D+1 (desfaz), duas grades somadas, item inativo presente, custo ausente com valor 0. Só funções comuns aos dois bancos (`COALESCE`, `CASE`, `SUM`, `CAST`); a alíquota sai de subconsulta com `MIN`/`EXISTS`, não de `TOP`/`OUTER APPLY`.

- [ ] **Step 2:** `python -m unittest tests.test_etrade_perfil` → FAIL (módulo não existe)
- [ ] **Step 3:** implementar. A posição é `Estoque_Atual` LEFT JOIN o agregado dos movimentos por produto e grade, dentro de um SELECT que soma por produto.
- [ ] **Step 4:** `python -m unittest tests.test_etrade_perfil tests.test_etrade tests.test_erp tests.test_arquitetura` → OK

### Task 2: descobrir banco e filial

**Files:**
- Create: `sped_tables/aplicacao/conexao_etrade.py`, `tests/test_conexao_etrade.py`
- Modify: `sped_tables/aplicacao/erp.py` (saem `dados_etrade`, `conexao_etrade`, `base_provavel`)

**Interfaces — Produces:**
- `Achado(base, filiais, filial)`; `filial` é None quando nenhuma tem o CNPJ
- `procurar(dados, cnpj) -> [Achado]`: as bases com `etrade.TABELAS`; base que recusa a consulta é pulada; se alguma tem a filial do CNPJ, só essas; `ErroDeBanco` se não sobrar nenhuma
- `ligar(cfg, dados, achado, filial, cnpj) -> Conexao`: cria ou atualiza a do mesmo servidor e banco, `empresa = str(filial["codigo"])`, CNPJ vinculado, perfil completado; não grava
- `dados_etrade(caminho=None)`: o de hoje, movido

- [ ] **Step 1: testes que falham** (com `bancos.adaptador` trocado por um falso): uma base com o CNPJ; duas bases e só uma com o CNPJ; nenhuma com o CNPJ devolve as bases com `filial=None`; base sem permissão pulada; nenhuma base do E-Trade levanta com o nome do servidor e sem a senha no texto; ligar duas vezes não duplica; duas empresas em filiais diferentes do mesmo banco geram duas conexões, cada uma com o seu código.
- [ ] **Step 2:** rodar → FAIL. **Step 3:** implementar. **Step 4:** rodar → OK

### Task 3: conectar sozinho na interface

**Files:**
- Create: `sped_tables/interface/dialogos/conexao_etrade.py`
- Modify: `sped_tables/interface/dialogos/erp.py` (`escolher_conexao`, `ligar_etrade`, topo e *Avançado*), `tests/test_interface.py` se cobrir o diálogo
- Test: `tests/test_conexao_etrade_tela.py`

**Interfaces — Consumes:** `procurar`, `ligar`, `dados_etrade`. **Produces:** `conectar(pai, cfg, cnpj, titulo) -> Conexao | None`, já gravada.

- [ ] **Step 1: testes que falham:** com uma base e a filial do CNPJ, `escolher_conexao` devolve a conexão sem nenhuma `Caixa` nem `Pergunta`; sem filial igual, `Pergunta.getItem` lista "1 — Nome (CNPJ)" e o texto diz que o CNPJ é outro, e cancelar devolve None sem gravar; sem ArqID, abre o formulário de três campos; conexão já vinculada não procura de novo; no diálogo, o *Avançado* nasce fechado, e aberto quando já há sistema que não é o E-Trade.
- [ ] **Step 2:** rodar → FAIL. **Step 3:** implementar. **Step 4:** rodar com `tests.test_aviso_embutido tests.test_tema tests.test_acoes` → OK

### Task 4: inventário, documentação e servidor real

**Files:**
- Modify: `sped_tables/interface/dialogos/inventario.py` (`_do_erp`), `sped_tables/aplicacao/erp.py` (`estoque`), `README.md`, `CHANGELOG.md`, `CLAUDE.md`, `docs/TESTES.md`, `sped_tables/version.py`
- Test: `tests/test_inventario_etrade.py`

- [ ] **Step 1: testes que falham:** a prévia diz a data, "custo de hoje, não o da data", quantos itens estão inativos hoje, quantos negativos ficaram de fora e quantos sem custo; negativo e zero não viram H010; data futura ou inválida não consulta; `VL_INV` do H005 é a soma dos H010 gravados.
- [ ] **Step 2:** rodar → FAIL. **Step 3:** implementar. **Step 4:** rodar → OK
- [ ] **Step 5:** teste contra o servidor apontado por variável de ambiente (padrão de `docs/TESTES.md`): em D anterior ao primeiro movimento, toda quantidade é zero.
- [ ] **Step 6:** `python ferramentas/rodar_suite.py` → OK; commit.
