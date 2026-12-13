# SPED ICMS × SPED PIS/COFINS do mesmo mês — design

## Por quê

O SPED ICMS/IPI e o EFD Contribuições do mesmo mês descrevem as mesmas
notas, itens e cadastros. Quando um é corrigido e o outro não, os dois
divergem — e o fisco cruza. A pessoa pediu (opção **D**): comparar os dois
quando os dois estiverem no programa e, quando uma correção for aplicada em
qualquer um deles, levá-la ao outro. Lembrando que: só dá para saber se os
dois foram importados, e os dois podem ter sido gerados em datas diferentes.

## Objetivos

- Comparar os dois arquivos do mesmo CNPJ e período quando os dois estão no
  acervo do programa.
- Ao salvar um deles, oferecer — com prévia — levar ao outro as correções
  que tocam o que os dois têm em comum.
- Nunca aplicar no escuro: valor do outro arquivo que não é o "de antes"
  vira conflito, não troca.

## Não-objetivos

- Comparar ou copiar impostos (ICMS de um lado, PIS/COFINS do outro).
- Levar inclusões e remoções de notas ou itens (só troca de campo).
- Qualquer coisa no Quick além da comparação manual.

## Anti-objetivos

- Mexer no arquivo do outro SPED que mudou fora do programa.
- Acusar como erro a entrada sem crédito que falta no Contribuições
  (escriturá-la lá é opcional).

## O que os dois têm em comum (os "fatos")

| Onde | Chave | Campos |
|---|---|---|
| C100 | `CHV_NFE`; sem chave, modelo + série + número + IND_OPER | COD_SIT, DT_DOC, DT_E_S, VL_DOC, VL_MERC, VL_DESC |
| C170 | nota + NUM_ITEM | COD_ITEM, QTD, UNID, VL_ITEM, VL_DESC, CFOP |
| 0200 | COD_ITEM | DESCR_ITEM, COD_NCM, TIPO_ITEM, UNID_INV |
| 0150 | CNPJ ou CPF | NOME, IE, COD_MUN |
| NFC-e | a nota | VL_OPR somado (C190 no ICMS, C175 no Contribuições) — só compara, não leva |

Números comparados como números; zero e vazio iguais (o `_igual` do
`comparacao_sped`).

## Comparar

Tela no grupo *PIS/COFINS Direto* e também no ICMS: *Comparar com o SPED do
outro imposto*. Seções Notas, Itens, Cadastros, NFC-e; cada diferença com o
valor de cada lado, a data de importação de cada arquivo e a sugestão do
valor do arquivo **mais novo**. Nota só no ICMS: entrada vira "a conferir"
(pode não ter crédito); saída, diferença. Sem o outro arquivo no acervo, a
tela diz que não há como comparar.

- **Companion e Full:** o outro arquivo é a última versão do acervo com o
  mesmo CNPJ e período, no outro leiaute (escolha manual também).
- **Quick:** só a escolha manual do arquivo.

Corrigir pela comparação: as linhas escolhidas, na direção escolhida (o
padrão é do mais novo para o mais antigo), pelo mesmo mecanismo de "levar".

## Levar a correção ao outro arquivo

Cada salvamento já guarda a versão. Depois de salvar (Companion e Full):

1. `mudancas = fatos(versão base) → fatos(nova)`: os campos em comum que
   mudaram, com `de` e `para`.
2. Havendo mudanças e o outro arquivo no acervo, a prévia mostra o que vai e
   o que fica em conflito; a pessoa confirma.
3. No outro arquivo (última versão), cada mudança: valor atual igual ao
   `de` → troca para o `para`; igual ao `para` → já está; outro → conflito
   (gerado em outra data, ou corrigido de outro jeito).
4. Grava no arquivo de origem do outro SPED **só se ele ainda é a última
   versão** (mesmo SHA-256); senão nada muda e o aviso manda abri-lo. A
   gravação vira versão nova do outro, com a ação "Correções do SPED …".
5. O aviso traz os próximos passos do outro leiaute (recalcular o que
   depende: C190/E110 ou bloco M).

## Restrições

Domínio sem Qt (`dominio/sped_irmao.py`: fatos, comparar, mudanças,
aplicar); acervo e gravação na aplicação (`aplicacao/sped_irmao.py`); tela e
o gancho do salvar na interface. Gravação atômica do `SpedDocument.salvar`.
Números exigidos antes de gravar.

## Ao construtor

Nomes, ordem das linhas, como a data de geração é mostrada. Chave sem
`CHV_NFE` em outros modelos (D100 fica fora nesta versão).
