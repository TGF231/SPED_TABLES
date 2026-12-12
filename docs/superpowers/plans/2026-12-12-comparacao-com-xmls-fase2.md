# Comparação com os XMLs — fase 2 (NFC-e) — plano

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans.

**Goal:** seção *Resumo da NFC-e* na comparação com os XMLs, nos dois
leiautes, e a correção "refazer o resumo da NFC-e pelos XMLs" no lugar das
cinco ações de itens provisórios.

**Architecture:** a comparação roda a **mesma correção** numa cópia do
arquivo (`SpedDocument.de_texto(doc.gerar_texto())`) e compara o resumo
refeito com o do arquivo. Assim o que a seção acusa é exatamente o que a
correção grava. A pessoa não vê item provisório.

**Spec:** `docs/superpowers/specs/2026-12-12-comparacao-com-xmls-design.md`
(seção "Fase 2 — NFC-e").

## Global Constraints

- Lógica no domínio, sem Qt; cor só por token; um nome só por ferramenta.
- Correção que grava confere os números antes (`_exigir_numeros`) e nunca
  deixa item provisório no arquivo, nem quando falha.
- A comparação não altera o arquivo.
- O que grava no arquivo e não passou no PVA entra com `pronta=False`
  (critério 3 do `docs/ROADMAP.md`).

## Review Focus

- NFC-e sem XML no lote: não aparece na seção (vai para "sem XML" em Notas).
- Correção recusada no meio (número inválido): nenhum C170 provisório fica.
- C190 da seção Resumo de ICMS não repete a NFC-e (que agora tem seção
  própria) nem acusa nota sem item (C100 sem C170).
- Arquivo grande (9.000 NFC-e): a cópia e a refação cabem em segundo plano.
- Release: a seção aparece; o botão de refazer não.

---

### Task 1: domínio — seção e correção

**Files:** `sped_tables/dominio/comparacao_xml.py`,
`tests/test_comparacao_xml.py`.

- Constante `NFCE = "nfce"`, título "Resumo da NFC-e", nas duas listas de
  `secoes_do_leiaute` (depois de `C190`/`ITENS`).
- `refazer_resumo_nfce(doc, nfes, notas=None) -> dict`: com os XMLs modelo
  65 (só os das `notas` `(mod, série, número)` se dadas) cria os provisórios
  (`gerar_c170_ficticios_65`), refaz (CONTRIB: `regenerar_c175_de_c170_65`;
  ICMS: `consolidar_c190_em_massa(documentos=...)` e
  `remover_c170_ficticios_65`), e em qualquer exceção remove os provisórios
  e relança. Devolve `{"documentos": n}`.
- `_nfce(doc, nfes)`: refaz numa cópia e compara, por C100 modelo 65 casado,
  os grupos do resumo (C175 por CFOP/CST/alíquota de PIS e COFINS; C190 por
  CST/CFOP/alíquota) campo a campo, com o grupo que só um lado tem.
  `Diferenca(NFCE, nota, grupo, campo, valor_xml=novo, valor_arquivo=atual,
  NO_ARQUIVO, …, segura=False, uid do C100 original, origem=(mod, ser,
  num))`.
- Seção C190: deixa de fora a NFC-e e o C100 sem C170.
- `corrigir` não trata NFCE (não é segura nem linha a linha).

Testes: NFC-e igual = seção vazia; VL_PIS diferente no C175 aparece com o
valor do XML; ICMS: C190 da NFC-e diferente aparece em NFCE e não em C190;
`refazer_resumo_nfce` deixa a seção vazia e nenhum C170 em modelo 65;
recusa no meio não deixa C170.

### Task 2: tela e ações

**Files:** `interface/dialogos/comparacao_xml.py`, `interface/acoes.py`,
controladores `contribuicoes.py`/`icms.py`, `dialogos/conferencia.py`,
testes de ações/tela/interface/nomes.

- Botão "Refazer o resumo da NFC-e pelos XMLs" (só fora de release),
  habilitado com linhas da seção NFCE selecionadas; pergunta antes, com a
  contagem de notas e o aviso de que o XML pode estar errado; depois
  `_depois_de_corrigir`.
- Saem: `act_validar_c175_65`, `act_c170_ficticios_icms`,
  `act_remover_ficticios_icms`, `act_importar_xml`, `act_regenerar_c175_65`,
  seus métodos e o `DialogoDiscrepanciasC175`.

### Task 3: arquivo real, documentação, versão 1.1.0-dev.50

- `test_reais`: a seção NFCE roda sem exceção e, depois de
  `refazer_resumo_nfce`, fica vazia e sem C170 em modelo 65.
- CHANGELOG, README (grupo XMLs), CLAUDE.md (NFC-e na comparação).
