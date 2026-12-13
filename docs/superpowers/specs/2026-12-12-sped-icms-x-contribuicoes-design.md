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

## Qual é o "outro arquivo"

O ICMS/IPI é por estabelecimento (CNPJ do 0000); o Contribuições é da
matriz, com um **C010** por estabelecimento. O par é casado pela **raiz do
CNPJ** (8 dígitos) e o período, e do Contribuições só entra o bloco do
C010 com o CNPJ do arquivo do ICMS (os 0150/0200 de lá são filhos do 0140
do mesmo estabelecimento). Matriz com filiais: cada ICMS compara com a sua
parte do Contribuições.

## O que os dois têm em comum (os "fatos")

| Onde | Chave | Campos |
|---|---|---|
| C100 | `CHV_NFE`; sem chave, modelo + série + número + IND_OPER + CNPJ/CPF do participante (pelo 0150, o COD_PART muda entre os arquivos); chave ambígua não casa | COD_SIT, DT_DOC, DT_E_S, VL_DOC, VL_MERC, VL_DESC |
| C170 | nota + NUM_ITEM | COD_ITEM, QTD, UNID, VL_ITEM, VL_DESC, CFOP |
| 0200 | COD_ITEM | DESCR_ITEM, COD_NCM, TIPO_ITEM, UNID_INV |
| 0150 | CNPJ ou CPF | NOME, IE, COD_MUN |
| NFC-e | a nota | VL_OPR somado (C190 no ICMS, C175 no Contribuições) — só compara, não leva |

Números comparados como números; zero e vazio iguais (o `_igual` do
`comparacao_sped`). Exceções que **não são diferença**:

- **DT_DOC/DT_E_S do documento extemporâneo** (COD_SIT 01/07): no
  Contribuições a saída fica no mês, no ICMS/IPI vai com a data do XML — a
  regra é a do `datas_pelo_xml`, pelo leiaute.
- **C170 da NF-e própria de saída** que só o Contribuições tem: o ICMS/IPI
  não o leva.
- **Entrada sem crédito** que falta no Contribuições: "a conferir".
- **Item casado por nota + NUM_ITEM** só vale com o mesmo COD_ITEM (salvo
  quando o próprio COD_ITEM é o campo que mudou).
- **NFC-e:** compara só quando o Contribuições a traz por documento (C175);
  consolidada (C180/C181/C185), por ECF (C490) ou fora do C100 (F500/F550),
  a seção diz "não comparável por esta forma de escrituração". O VL_OPR do
  C190 tira ST e IPI antes de comparar com o do C175.

## Comparar

Tela no grupo *PIS/COFINS Direto* e também no ICMS: *Comparar com o SPED do
outro imposto*. Seções Notas, Itens, Cadastros, NFC-e; cada diferença com o
valor de cada lado e a **direção sugerida pelo histórico**: o lado cuja
versão tem a alteração daquele campo registrada num salvamento (não numa
importação) é o corrigido, e o valor dele é o sugerido. Sem esse sinal, a
linha fica sem direção e a pessoa escolhe — a data de importação não diz
qual é o certo (o ERP pode exportar de novo o arquivo com o erro). Nota só no ICMS: entrada vira "a conferir"
(pode não ter crédito); saída, diferença. Sem o outro arquivo no acervo, a
tela diz que não há como comparar.

- **Companion e Full:** o outro arquivo é a última versão do acervo com o
  mesmo CNPJ e período, no outro leiaute (escolha manual também).
- **Quick:** só a escolha manual do arquivo.

Corrigir pela comparação: as linhas escolhidas, na direção escolhida, pelo
mesmo mecanismo de "levar".

## Levar a correção ao outro arquivo

Cada salvamento já guarda a versão. Depois de salvar (Companion e Full):

1. `mudancas = fatos(base) → fatos(nova)`: os campos em comum que mudaram,
   com `de` e `para`. Os fatos da base são tirados **na abertura** e ficam
   na sessão — não dependem do arquivo da versão, que a limpeza pode ter
   apagado.
2. Havendo mudanças e o outro arquivo no acervo, a prévia mostra o que vai e
   o que fica em conflito; a pessoa confirma. Recusada, ou sem o outro
   arquivo ainda, a mudança fica **pendente** no período (JSON por CNPJ e
   período, como o estado do assistente) e não some no próximo salvamento.
3. **Ao importar o segundo arquivo**, as pendências do primeiro — e as
   alterações de campo comum registradas nas versões dele desde a
   importação — são oferecidas com a mesma prévia. É o caso de "corrigi o
   ICMS antes de o Contribuições chegar".
4. No outro arquivo (última versão), cada mudança: valor atual igual ao
   `de` → troca para o `para`; igual ao `para` → já está; outro → conflito
   (gerado em outra data, ou corrigido de outro jeito). `COD_ITEM` ou
   `UNID` que não existe no 0200/0190 do outro arquivo também é conflito
   (incluir cadastro está fora do escopo).
5. Grava no arquivo de origem do outro SPED **só se ele ainda é a última
   versão** (mesmo SHA-256) e **não está aberto** no programa; senão nada
   muda e o aviso diz por quê. A gravação vira versão nova do outro, com a
   ação "Correções do SPED …", e passa a ser a base dele (não é oferecida
   de volta). A versão anterior fica no acervo: desfazer é restaurá-la em
   *Versões*.
6. No mesmo passo, com a confirmação, refaz o que depende no outro arquivo
   pelas funções que já existem (C190 das notas tocadas; bloco M no
   Contribuições). O que não puder ser refeito ali vira aviso.
7. `Sessao.salvar` passa a conferir o SHA do disco contra a versão de que a
   sessão partiu: se o arquivo mudou por fora (inclusive por esta
   correção), pergunta antes de sobrescrever.

## Restrições

Domínio sem Qt (`dominio/sped_irmao.py`: fatos, comparar, mudanças,
aplicar); acervo e gravação na aplicação (`aplicacao/sped_irmao.py`); tela e
o gancho do salvar na interface. Gravação atômica do `SpedDocument.salvar`.
Números exigidos antes de gravar.

## Ao construtor

Nomes (o módulo segue o rótulo da ação, não "irmão"), ordem das linhas.
0150 com o mesmo CNPJ em dois códigos: conflito, não unificação. D100 fica
fora nesta versão.

## Revisão

Revisado antes de implementar (verificação cruzada): CNPJ da filial (C010),
direção pelo histórico em vez da data, pendência para o arquivo que chega
depois, extemporâneo, C170 da saída própria, formas da NFC-e, referência
quebrada, recálculo no mesmo passo, concorrência, base apagada, chave sem
CHV_NFE.
