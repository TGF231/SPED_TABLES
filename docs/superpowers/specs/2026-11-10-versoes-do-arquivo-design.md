# Versões do arquivo — desenho (fila do assistente, item 1)

Data: 10/11/2026. Vocabulário em `CONTEXT.md`. O assistente de correção
(`2026-10-26-assistente-de-correcao-design.md`) depende deste desenho: o
comparativo original × final do passo 5 dele sai das versões.

## Por que

Toda correção apaga o erro original. Se ela causar outro erro, hoje não há
como saber o que estava no arquivo antes nem como voltar: o acervo
(`infra/arquivos.py`) guarda **uma** cópia por empresa + leiaute + período e
a troca a cada abertura e a cada salvamento. Correção sobre correção forma
uma cadeia de perda de informação, e isso é perigoso num arquivo fiscal.

As versões guardam essa cadeia: o que veio do ERP, cada salvamento feito
aqui e o que mudou em cada passo.

## Objetivos

1. Toda versão de um arquivo que passou pelo programa fica guardada e pode
   ser **restaurada**: as exportações do ERP e qualquer salvamento.
2. Cada salvamento registra **o que mudou**: registro, linha, campo, valor
   de antes e de depois.
3. Duas versões quaisquer do mesmo período podem ser **comparadas**.
4. Uma **limpeza** libera espaço sem perder a rastreabilidade.

## Fora do escopo

- Desfazer dentro da edição (Ctrl+Z). Isso vale para a sessão aberta; as
  versões valem para o que foi gravado.
- Compressão ou armazenamento por diferença: cada versão é uma cópia
  inteira do arquivo. Se o espaço virar problema, a limpeza resolve.
- O assistente de correção, o retorno do PVA (item 3 da fila) e a leitura
  automática do resultado do PVA.

## Decisões da pessoa

- **A primeira importação** de cada empresa + leiaute + período é guardada
  para sempre. Só sai se a pessoa remover o período (o *Remover* que já
  existe no histórico).
- **Cada nova exportação do ERP** do mesmo período vira uma versão nova,
  reconhecida pelo **conteúdo** do arquivo (e pela data, só para mostrar).
- **Todo salvamento** feito no SPED Tables vira uma versão restaurável.
- **Cada correção aplicada fica registrada** (campo, de/para).
- **Comparação entre duas versões quaisquer.**
- **Limpeza:** nos meses já validados, os salvamentos intermediários perdem
  o arquivo, e a lista de alterações deles fica. O arquivo pesar com o tempo
  é aceitável; o próprio PVA fica pesado, e quem usa entende.

## Decisões do autor (confirmadas pela pessoa no resumo de 10/11)

- **A versão validada e a primeira importação nunca perdem o arquivo:** são
  as pontas da comparação original × final. As exportações do ERP também
  ficam; a limpeza só toca nos salvamentos.
- **Conteúdo igual não vira versão.** Salvar sem mudar nada, ou reabrir o
  mesmo arquivo, não acrescenta nada. A igualdade é pelo SHA-256 dos bytes
  gravados.
- **As versões substituem o acervo.** O histórico de hoje passa a ser a
  versão mais recente de cada período, e as telas que o leem (inicial,
  empresas, autoteste) continuam funcionando.
- **A limpeza não roda sozinha:** a pessoa a pede e vê antes quantos
  arquivos e quantos MB vai liberar.

## Como funciona

### O que é uma versão

Uma cópia, byte a byte, do arquivo em disco: nunca um texto gerado na
memória (a mesma regra do acervo atual, pelo latin-1 e pelas quebras de
linha originais). Cada versão tem:

- número sequencial dentro do período (1, 2, 3…);
- **origem:** `importacao` (arquivo de fora, como uma exportação do ERP) ou
  `salvamento` (gravado pelo programa); `restauracao` quando o salvamento
  veio de restaurar uma versão anterior, com o número dela;
- SHA-256, tamanho, número de registros, data e hora, caminho de origem;
- para salvamentos: a **versão de que partiu** (a que estava aberta) e as
  **alterações** em relação a ela;
- marca de **validada**, com a data;
- marca de **arquivo removido pela limpeza**.

### Quando nasce uma versão

- **Ao abrir:** se o SHA-256 do arquivo não bate com nenhuma versão do
  período, ele é uma importação nova. Se bate, a sessão passa a saber de
  qual versão partiu, e nada se grava.
- **Ao salvar:** se o conteúdo gravado difere da versão de que a sessão
  partiu, nasce uma versão `salvamento` com as alterações. A versão de que
  partiu passa a ser a nova.
- **Abrir pelo histórico** abre a cópia guardada, como hoje.

Arquivar continua sendo conveniência e nunca impede abrir nem salvar: falha
vira aviso (`Sessao._arquivar` já faz assim).

### As alterações

Calculadas ao salvar, comparando o arquivo de que a sessão partiu com o
arquivo gravado. Não dependem de qual ferramenta mexeu: qualquer mudança
(correção, recálculo, edição na grade, importação de planilha) entra. Cada
alteração diz:

- registro e linha;
- tipo: campo alterado, registro incluído ou registro removido;
- para campo alterado: o nome do campo pelo leiaute da versão do arquivo
  (sem leiaute, `Campo NN`), o valor de antes e o de depois.

Quando possível, a versão guarda também os **rótulos das ações** executadas
desde o salvamento anterior (*Recalcular C190*, *Normalizar*…). É um
complemento para quem lê: as alterações valem sozinhas.

Num arquivo de 10 MB, um recálculo pode mudar dezenas de milhares de
campos. A lista é guardada inteira, num arquivo à parte da versão (não no
índice), e a tela a mostra agrupada por registro e campo, com contagem, e
abre o detalhe sob demanda.

### Restaurar

*Restaurar* abre a versão escolhida no editor como alteração pendente do
arquivo atual. Salvar grava no caminho de sempre e cria uma versão
`restauracao` que aponta para a versão restaurada. Nada se perde: a versão
que estava antes continua guardada.

### Comparar

A pessoa escolhe duas versões do mesmo período. A tela mostra o que mudou,
agrupado por registro e campo (quantos campos mudaram, quantos registros
entraram e saíram) e, por grupo, a lista com linha, valor de antes e valor
de depois. Isso usa o mesmo cálculo das alterações do salvamento: quem gera
o registro e quem compara são o mesmo código.

Comparar uma versão cujo arquivo a limpeza removeu não é possível, e a tela
diz isso. As alterações dela continuam legíveis.

### Validada

Até o assistente existir, a marca de validada é manual: no histórico de
versões, *Marcar como validada no PVA* e *Desmarcar*. O assistente vai usar
a mesma marca.

### Limpeza

*Limpar versões antigas…* (menu de configurações). Num período que tem
versão validada, apaga o arquivo dos salvamentos que não são:

- a primeira importação;
- uma importação (exportação do ERP);
- uma versão validada;
- a versão mais recente.

As alterações das versões apagadas ficam. Antes de apagar, a tela mostra
quantos arquivos, de quantos períodos, e quantos MB serão liberados, e pede
confirmação. Período sem versão validada não é tocado.

### Migração do acervo atual

Na primeira execução, cada cópia de `arquivos/<CNPJ>/<LEIAUTE>_<AAAAMM>.txt`
vira a versão 1 do período, com origem `importacao` e a observação "anterior
às versões" (não se sabe se veio do ERP ou de um salvamento). O índice
antigo não é apagado até a migração terminar sem erro.

## Princípios herdados

- **Gravação atômica** (`dados.gravar_json`; cópia em `.tmp` e troca).
- **JSON ilegível** vai para `.corrompido-<data>` com aviso
  (`dados.ler_json_do_usuario`), e as cópias continuam no disco.
- **Janelas soltas** por `comum.abrir_janela`; a confirmação da limpeza é
  modal.
- **Nenhum dado de cliente** no repositório; testes com `tests/fabrica.py`.
- **Camadas:** o cálculo das alterações é domínio (sem disco, sem Qt); a
  guarda das versões é infraestrutura; decidir quando nasce uma versão é da
  `aplicacao/sessao.py`.

## O que fica para quem constrói

- A estrutura de pastas e o formato do índice (por período ou global),
  desde que a migração e as telas existentes continuem funcionando.
- O algoritmo do cálculo das alterações. Registros inseridos e removidos
  deslocam as linhas; casar só pela posição acusaria tudo como mudado. O
  `dominio/comparacao_sped.py` existe, mas compara só os campos fiscais
  escolhidos de cada registro, para julgar o gerado contra o entregue; as
  versões precisam de todos os campos de todos os registros.
- Onde a tela de versões aparece: o histórico do painel de empresas já
  lista os períodos e é o lugar natural.

## Testes (sem PVA, sem dado de cliente)

- **Domínio:** alterações entre dois arquivos sintéticos (campo mudado,
  registro incluído, registro removido no meio, que não pode acusar o resto
  como mudado); arquivo igual dá lista vazia.
- **Infraestrutura:** abrir o mesmo arquivo duas vezes dá uma versão;
  exportação nova do mesmo período dá a segunda; salvar sem mudança não cria
  versão; limpeza apaga só os salvamentos intermediários de período
  validado e mantém as alterações; migração do acervo antigo; índice
  corrompido.
- **Aplicação:** a sessão sabe de qual versão partiu; restaurar e salvar
  cria `restauracao`; falha ao arquivar vira aviso e não impede o
  salvamento.
- **Interface:** as ações novas existem na tabela de ações e disparam nos
  dois leiautes (`tests/test_interface.py`).
- **Arquivos reais:** `tests/test_reais.py` sem mudança de gabarito; abrir,
  corrigir e salvar um arquivo real em cópia gera as versões e as
  alterações esperadas.

## Aceite (seção 3 do `ROADMAP.md`)

Suíte; fluxo de abrir, corrigir, salvar, comparar e restaurar num arquivo
real **em cópia**; executável com item de autoteste (versões gravadas e
lidas na pasta de dados); README com o que as versões guardam e como a
limpeza funciona.

## Riscos

- **Espaço em disco:** cópias inteiras de arquivos grandes. A limpeza é a
  resposta, e a tela inicial mostra o total do acervo (como já faz).
- **Lentidão ao salvar:** calcular as alterações de um arquivo grande. Se
  passar de alguns segundos, o cálculo vai para segundo plano
  (`comum.em_segundo_plano`) sem atrasar a gravação do arquivo.
- **Versão errada como base das alterações:** se a sessão não souber de
  qual versão partiu (arquivo aberto de fora, com conteúdo novo), a base é a
  importação recém-criada.
