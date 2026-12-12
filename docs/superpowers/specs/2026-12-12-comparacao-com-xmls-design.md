# Comparar o arquivo com os XMLs — desenho

Passo 3 do catálogo de ferramentas (depois dos grupos por assunto,
1.1.0-dev.48). Primeiro de seis projetos, nesta ordem: **(1) unificar os
XMLs**, (2) CST e alíquota de ICMS em lote, (3) comparar o SPED ICMS com o
SPED PIS/COFINS, (4) funções de Notas, (5) plano de contas, (6) CIAP. Cada
um tem o seu desenho; este é só o (1).

## Por quê

Quick e Companion vão para quem não domina o SPED. Hoje o grupo XMLs tem
11 ferramentas, cada uma com a sua tela, e a pessoa precisa saber qual
abrir para qual problema. O pedido: **os XMLs são lidos uma vez**, e o que
sai é **uma comparação geral** com o arquivo, que aponta as diferenças,
diz **de que lado está o erro** (no XML ou no SPED que o ERP gerou) e
confere com o **regime da empresa**. A interface tem de ser a mais simples
possível; a correção, mais inteligente.

## Objetivos

- Uma ferramenta só, **"Comparar o arquivo com os XMLs"**, no grupo XMLs,
  em todos os modos.
- Uma lista única de diferenças, por seção, cada uma com: nota, item,
  campo, valor do XML, valor do arquivo, **lado do erro**, explicação
  curta e a **correção** que cabe.
- Correção em dois níveis: **"Corrigir o que é seguro"** aplica de uma vez,
  com prévia, o que tem uma resposta só; o que depende de decisão fica
  marcado **"precisa de você"**, com a sugestão preenchida, e se aplica
  linha a linha (ou por seleção).
- Depois de corrigir, a comparação se refaz sozinha (sem reler os XMLs) e o
  aviso traz o próximo passo (refazer o C190 / E110 / bloco M), pelo
  `comum.proximo`.
- **O Quick não tem nada de ERP** (pedido da pessoa nesta conversa).

## Não-objetivos

- Reescrever qualquer cálculo ou regra de conferência: a comparação **chama
  as funções que já existem** e só traduz o resultado.
- Comparar ICMS com PIS/COFINS entre os dois SPEDs (projeto 3).
- Mudar a geração do SPED pelos XMLs (só muda de modo, abaixo).

## Anti-objetivos (seria falha mesmo funcionando)

- A comparação acusar diferença que a correção correspondente não conserta,
  ou o contrário — conferir e corrigir têm de ser o mesmo código
  (regra do projeto).
- "Corrigir o que é seguro" mexer em CST, CFOP com mais de uma correlação
  ou origem da mercadoria: isso é decisão, nunca automático.
- Reler os XMLs a cada troca de seção ou de filtro.
- Ferramenta antiga de XML continuar no menu ao lado da nova (dois nomes
  para a mesma coisa).

## Caminho escolhido

Considerados três:

1. **Juntar o que existe sob uma lista única** — um módulo novo do domínio
   roda as conferências de hoje e as verificações de regime e traduz cada
   resultado para um formato comum; a tela mostra a lista; cada correção
   chama a função de correção que já existe. **Escolhido**: nenhuma regra
   fiscal é reescrita, e conferência e correção seguem o mesmo código. Custo:
   uma camada de tradução por conferência.
2. Reescrever a comparação numa passada só — mais rápida e uniforme por
   dentro, mas reescreve cálculos já validados contra o PVA, com risco de
   discordar da correção antiga.
3. As telas atuais como abas de uma janela — barato, mas não unifica (cada
   aba do seu jeito, sem "corrigir o que é seguro" geral).

Em **duas fases**, escolha da pessoa:

- **Fase 1:** a comparação geral (notas, itens, C190, datas, redução de
  base, regime, refazer compras) e o ERP fora do Quick.
- **Fase 2:** a seção da NFC-e.

## Fase 1

### As seções

| Seção | Vem de (já existe) | Corrige com (já existe) | Segura? |
|---|---|---|---|
| Notas | `conferencia.conferir_itens_xml` → `docs_sem_xml`, `docs_sem_c100` | — (aponta; nota faltando se resolve por *refazer esta nota pelo XML*, abaixo) | não |
| Itens | `conferir_itens_xml` (tributo do leiaute aberto, entradas e saídas) → `divergencias`, `sem_c170`, `sem_xml` | `conferencia.corrigir_pelo_xml` | valores, bases, alíquotas e impostos: sim; CFOP: só quando a correlação aponta um; CST: não |
| Resumo de ICMS (C190) — só ICMS/IPI | `conferir_c190_com_xml` | o C190 se refaz pelo *Refazer o resumo de ICMS das notas* (próximo passo), não linha a linha | não (aponta e oferece o próximo passo) |
| Datas | `datas_pelo_xml` | `corrigir_datas_pelo_xml` | sim |
| Redução de base — só ICMS/IPI | `reducao_c190_pelo_xml` | `corrigir_reducao_c190` | sim |
| Regime da empresa | `rotinas.aplicaveis` + `verificar_*` de cada rotina | `rotinas.executar` (o `corrigir_*` da rotina) | não |

- **O lado do erro** sai do tipo de achado, não é adivinhado. Uma tabela
  no módulo novo diz o lado de cada tipo:
  - *no XML*: CSOSN do Simples no CST da compra (rotina de regime
    `verificar_csosn_no_cst`) — o fornecedor mandou o código errado;
  - *no arquivo*: data, valor, base, alíquota e imposto do item ou da nota,
    redução zerada, nota do XML que falta no arquivo — o XML é o documento
    emitido, e o arquivo tem de refleti-lo;
  - *a conferir*: CFOP e CST de entrada divergentes (são escolha de
    escrituração de quem compra, não cópia do XML), item do arquivo sem
    item no XML;
  - *sem XML*: nota do arquivo sem XML no lote (pode ser o lote
    incompleto, não erro).
  (Chamada minha; ver "Deixado ao construtor".)
- **"Segura"** = o que a função de correção de hoje já aplica sem pedir
  decisão. A tabela acima é a fronteira; mudar uma linha dela é decisão da
  pessoa, não do construtor.
- **CSOSN fica na seção Regime**, não em Itens: quem acha e quem sugere o
  CST é a rotina `verificar_csosn_no_cst` / `corrigir_csosn_no_cst` (pelo
  `csosn_cst` e `origem_csosn` da empresa). A seção Itens não repete o
  achado — a conferência de itens já o separa (`cst_csosn_ignorados`).
- **Regime por seleção:** cada `Rotina.corrigir(doc, empresa,
  ocorrencias)` já recebe a lista de ocorrências; a linha selecionada é a
  ocorrência, então "corrigir selecionadas" passa só as escolhidas.
- **Itens, entradas e saídas:** roda `conferir_itens_xml` duas vezes —
  `movimento="entrada"` e `"saida"` —, no tributo do leiaute aberto, com a
  correlação de CFOP da pessoa e `avisar_cfop_sem_regra` no padrão de hoje
  (desligado). Assim a contagem da seção é a soma das duas da ferramenta
  antiga, e é isso que o teste com arquivo real confere.
- **"Corrigir o que é seguro" em ordem fixa:** Datas → Itens → Redução de
  base, refazendo a comparação (em memória, sem reler os XMLs) entre uma
  seção e a outra, porque uma correção muda o que a seguinte encontra. A
  prévia lista tudo antes; nada se grava se a pessoa cancelar. Cada
  correção de hoje já confere os números antes de gravar
  (`_exigir_numeros`); se uma recusar, as anteriores ficam e o aviso diz
  onde parou.
- **Regime**: as rotinas de *Dados da empresa e regime de tributação*
  entram como seção. A ferramenta da empresa continua existindo — ela é a
  **configuração** do regime; a verificação aparece nas duas porque o
  regime vale também sem XMLs. (Chamada minha; ver "Deixado ao construtor".)

### Refazer compras

*Refazer as notas de compra a partir dos XMLs* sai do menu e vira a
correção **"refazer esta nota pelo XML"** nas notas de entrada (seção
Notas e Itens), pelo `regeneracao.planejar`/`aplicar` de hoje, com a
prévia que ela já mostra. Hoje é `pronta=False`: dentro da comparação
continua só em desenvolvimento até cumprir o critério do `docs/ROADMAP.md`
— numa release a ação some da tela, sem quebrar o resto.

### A tela

```
Comparar o arquivo com os XMLs              312 XMLs · 08/2026 · [Trocar XMLs]
 Notas 3 │ Itens 41 │ Resumo C190 6 │ Datas 12 │ Redução 4 │ Regime 9
 ─────────────────────────────────────────────────────────────────────
 Nota 1234 · item 2 · CST_ICMS   XML 101   Arquivo 101    No XML
   CSOSN do fornecedor do Simples — sugerido 0102        precisa de você
 Nota 1240 · DT_DOC              XML 03/08 Arquivo 05/08  No arquivo
                                                          seguro
                     [Corrigir o que é seguro (27)]  [Corrigir selecionadas]  [Exportar]
```

- Seções como abas-pílula com a contagem; seção vazia mostra "nada a
  apontar" (MegUI: não existe tela vazia). Seção que não vale para o
  leiaute aberto não aparece.
- *Trocar XMLs* é o antigo *Escolher os XMLs do período* (`reler=True`).
- Abre por `comum.abrir_janela`; no Quick, cobre a tela como as outras
  ferramentas (já existe desde a 1.1.0-dev.46).
- Diagnóstico e Assistente abrem a comparação **na seção** do achado.
- *Exportar* gera o CSV da lista inteira (latin-1, `infra/exportacao`).

### O que sai do menu

Saem do grupo XMLs (e de `acoes.ACOES`): *Escolher os XMLs do período*,
*Comparar os itens das notas com os XMLs*, *Comparar o resumo de ICMS com
os XMLs (C190)*, *Corrigir datas e notas de outro mês pelos XMLs*,
*Calcular a redução de base das compras pelos XMLs*, *Refazer as notas de
compra a partir dos XMLs*. Os módulos do Diagnóstico e do Assistente que
apontavam para elas passam a apontar para a comparação (abrindo na seção
certa); `tests/test_nomes_unicos.py` continua valendo.

Ficam no grupo XMLs: a comparação, *Gerar o SPED do mês a partir dos
XMLs* (só Companion e Full) e *Organizar os XMLs de compra em pastas* (só
Full). As quatro da NFC-e ficam como estão (`pronta=False`) até a fase 2.

### O ERP fora do Quick

- `Modo` ganha `tem_erp` (Companion e Full). Quem decide pergunta a ele,
  nunca o id do modo.
- No Quick, a leitura dos XMLs pede só a pasta: sem a pergunta "pasta ou
  banco do ERP", e as fontes de ERP da empresa são ignoradas.
- Saem do Quick: *Atualizar produtos pelo ERP (0200)*, *Atualizar clientes
  e fornecedores pelo ERP (0150)*, *Sistemas ERP* (Configurações).
- *Gerar o SPED do mês a partir dos XMLs* passa a ser só Companion e Full
  (depende da memória da empresa e de configuração prévia).

## Fase 2 — NFC-e

Seção **Resumo da NFC-e**: compara o C175 (Contribuições) e o C190
(ICMS/IPI) das NFC-e com a soma dos XMLs dos cupons
(`conferencia`/`validar_c175_65` de hoje). A correção é **"refazer o
resumo da NFC-e pelos XMLs"**, que faz por dentro o que hoje são quatro
ferramentas (itens provisórios → resumo → remover provisórios) — a pessoa
não vê item provisório. As quatro ações saem do menu. Entra numa release
só depois de passar no critério do `docs/ROADMAP.md` com arquivo real.

## Restrições

- Lógica no domínio (`dominio/`), sem Qt; a interface só apresenta.
- XMLs pela sessão (`Sessao.xmls`); leitura por `comum.ler_pasta_xml` /
  `ler_nfes_da_pasta`, que já repartem entre processos.
- Cálculo que grava chama `_exigir_numeros` antes (as funções de correção
  de hoje já fazem).
- Cor só por token/papel (MegUI); um nome só por ferramenta.
- Todo texto em português, para quem não domina o SPED.
- Validar contra os arquivos reais (`tests/test_reais.py`): a contagem de
  cada seção tem de bater com a da ferramenta antiga no mesmo arquivo e
  lote.

## Deixado ao construtor

- Nome do módulo novo e o formato exato da diferença comum (sugestão:
  `dominio/comparacao_xml.py`, uma `Diferenca` com seção, uid do registro,
  nota, item, campo, valor XML, valor arquivo, lado, explicação, sugestão,
  segura, e a referência ao achado original que a função de correção
  consome).
- A ordem das linhas dentro da seção e os filtros (lado, segura).
- **Chamadas minhas:** regime aparece também na comparação, além da
  ferramenta da empresa; "segura" segue exatamente o que a correção de
  hoje faz sem perguntar; a tabela do lado do erro acima; a ordem fixa
  do "corrigir o que é seguro".
- As ações da NFC-e e a geração pelos XMLs continuam pedindo a pasta
  sozinhas (`ler_pasta_xml`/`ler_nfes_da_pasta` sem lote na sessão
  perguntam): tirar *Escolher os XMLs do período* não as afeta.
