# Validação própria com correção rápida — plano de produção e desenho da etapa 1

Data: 29/12/2026. Situação: **aprovado em 29/12/2026**. A seção 9,
posterior à aprovação, traz a medição nos arquivos reais e o que ela mudou.

Substitui o rascunho de 28/12/2026, que começava por trazer o resultado do PVA
para dentro do programa. O que está marcado **(decisão minha)** foi preenchido
por quem escreveu e é o que mais vale conferir na leitura.

## 1. Intenção

Nas palavras da pessoa: uma validação "composta por regras próprias", que
abranja "pelo menos as regras gerais mais fortes", e "poder corrigir
rapidamente todo tipo de erro que afete esses casos de uso, como documentos com
alíquotas erradas, totalizadores errados, operação incorreta".

### Para quem

- Empresas do **Regime Normal**, sem casos específicos. Vale para lucro real e
  presumido, ou seja, PIS/COFINS não cumulativo e cumulativo **(decisão minha)**.
- Ramos: supermercado, autopeças, madeireira, fábrica de tijolos de cerâmica,
  agropecuária e veterinária rural.
- Blocos principais: 0, C, D, E, M e K. O bloco G (CIAP) é raro e fica por
  último. O bloco H entra junto do K: o inventário já tem ferramentas e usa o
  mesmo cadastro de itens **(decisão minha)**.

### Fora do plano

- Regra de tributação muito condicional: Zona Franca e SUFRAMA, cisão,
  atividade imobiliária, regime especial, ressarcimento de ST, transporte de
  passageiros, energia e comunicação como atividade da empresa.
- Reproduzir o PVA inteiro. Ele continua sendo o juiz final, pelo *Abrir no
  PVA*, que não muda.
- Trazer o resultado do PVA para a tela. Pode voltar depois, se fizer falta.

### O que seria fracasso, mesmo funcionando

- Chamar de erro o que está certo: a pessoa deixa de confiar na lista.
- Mostrar o erro e não oferecer como corrigir em lote.
- Corrigir em silêncio, ou inventar o valor de uma decisão fiscal.
- Dizer "sem erros" sobre o que não foi conferido.

## 2. Onde estamos

Contagem das regras compostas do PVA por registro, no leiaute 020 (ICMS/IPI) e
006 (Contribuições), contra as que o programa já reproduz. Serve de mapa dos
buracos, não de meta.

| Assunto | Conferido hoje | Correção em lote hoje |
|---|---|---|
| Itens e resumo da nota (C100, C170, C190) | Totais e par C170 × C190; **não** confere base × alíquota do ICMS nem CST × valores | Alterar ICMS, recalcular itens e C190 |
| Operação (CFOP, entrada/saída) | CFOP × entrada/saída | **Nenhuma** |
| Nota repetida | Pela chave do leiaute; escapa a mesma chave de acesso com situação ou participante diferente | Nenhuma |
| Frete, energia e telefone (D100, C500, D500) | Parte dos totais | Nenhuma |
| ICMS próprio (E110) | 11 de 16 | Recalcular E110 |
| ST, DIFAL e IPI (E210, E310, E520) | **0 de 43** | Nenhuma |
| PIS/COFINS dos documentos | Parte (C170: 9 de 62) | Alterar PIS/COFINS, Empresa/Regime |
| Totais do bloco M (M200, M600) | 0 de 23 em cada, pelos nomes do PVA | Recalcular bloco M |
| Inventário (H) | 6 de 23 | Importar, remover zerados |
| Produção e estoque (K) | 19 de 121, só referências de cadastro | **Nenhuma** |
| CIAP (G) | 7 de 59, nenhuma no G110 e no G125 | Nenhuma |

Material para testar, nas escriturações de ICMS/IPI validadas nesta máquina (11):
E210 em 10, E310 em 9, D100 em 5, E520 em 4, H010 em 3, G125 em 1 e **bloco K em
nenhuma**. A presença do registro não garante que ele tenha valores.

## 3. Caminhos considerados

| Caminho | A favor | Contra |
|---|---|---|
| Trazer o resultado do PVA | Mensagens oficiais | Depende do PVA e de validar a cada rodada; não corrige nada |
| Reproduzir o PVA regra a regra | Cobertura máxima | Mais de mil regras, a maioria de casos que estes clientes não têm |
| **Regras próprias, por assunto, cada uma com a sua correção** | Vale ao abrir, sem PVA; resolve o erro no mesmo lugar | Erro raro continua aparecendo só no PVA |

**Escolhido pela pessoa: regras próprias.** O estudo do PVA continua servindo
para acertar condição e tolerância, na máquina de desenvolvimento; código e
texto dele não são copiados.

## 4. Como toda regra funciona

### Dois níveis, sempre separados na tela

| Nível | Quando | Exemplo |
|---|---|---|
| **Erro** | O próprio arquivo prova a contradição, ou a condição foi confirmada no PVA | Débito do E210 diferente da soma das notas |
| **Conferir** | Suspeita forte, mas existe caso legítimo | Venda a 7% numa empresa que só usa 17% |

Regra na dúvida nasce como *conferir*. Só *erro* conta como impedimento na
validação do assistente **(decisão minha)**.

### Três tipos de correção

1. **Automática:** o arquivo, os XMLs, as tabelas ou o cadastro da empresa
   decidem sozinhos. Entra no *Corrigir o que é seguro*.
2. **Uma pergunta para o lote:** os casos iguais viram um grupo, com uma
   resposta só ("CFOP 5102 em 38 entradas: trocar por…").
3. **Na grade:** só quando cada caso é único. O duplo-clique leva ao campo.

Regra sem correção do tipo 1 ou 2 só entra com a justificativa escrita. Toda
correção mostra a prévia, grava depois do aceite, refaz os totais que dependem
dela e atualiza o Diagnóstico.

## 5. Plano de produção

Cada etapa entrega a conferência **e** a correção do seu assunto, e pode ser
usada sem esperar as outras.

| Etapa | Assunto | O que passa a corrigir |
|---|---|---|
| **1. Documentos e cadastros** (0, C, D no ICMS/IPI) | Alíquota, CST, CFOP, totais, notas repetidas | Seção 6 |
| **2. Apurações** (E) | E110, ST (E200/E210), DIFAL (E300/E310), IPI (E500/E520) e guias E116, E250, E316 | Recalcular cada apuração pelos documentos, mantendo ajustes e saldo anterior |
| **3. PIS/COFINS** (C, D, M) | CST × CFOP × alíquota, totais das notas, créditos, M100 a M810 | Alterações em lote e recálculo do bloco M completo |
| **4. Estoque e produção** (K, H) | Saldos, ordens de produção, insumos, item sem cadastro, K200 × H010 | Datas, tipo de item, quantidades vindas do ERP ou de planilha |
| **5. CIAP** (G) | Parcelas, saldo, índice de saídas tributadas | Recalcular G110/G125 |

- A etapa 2 vem logo depois da 1 porque hoje não existe nada próprio em ST,
  DIFAL e IPI, e os totais dela dependem dos documentos já corrigidos.
- A etapa 4 precisa de um arquivo real com bloco K, da fábrica de tijolos, por
  exemplo. Sem ele, as regras saem no nível *conferir*.
- Etapas 2 a 5 ganham desenho próprio, curto, quando chegar a vez.

## 6. Etapa 1 — Documentos e cadastros

### 6.1 O que a pessoa vê

O Diagnóstico de hoje, com o nível em destaque e dois botões novos:

```
Diagnóstico      14 erros em 5 grupos  ·  3 grupos para conferir

 ERROS                                    Casos
 ●  ICMS diferente de base × alíquota       212   [Corrigir…]
 ●  CFOP de saída em nota de entrada         38   [Corrigir…]
 ●  Total da nota diferente dos itens        12   [Corrigir…]
 ●  Nota lançada duas vezes                   2   [Corrigir…]

 CONFERIR
 ○  Mesmo produto com alíquotas diferentes    9   [Ver e corrigir…]

              [Corrigir o que é seguro (3 grupos)]   [Revisar ocorrências…]
```

*Corrigir…* abre a ferramenta daquele grupo **já filtrada nos casos acusados**.
Algumas já abrem assim (C190, produtos sem uso, campos pelo leiaute); as
alterações em massa, não: elas filtram por número de nota, CST e CFOP, e o mesmo
número pode ser de outro fornecedor. A seleção passa a aceitar a lista de
registros acusados.

Cada caso de *conferir* tem **Está certo**, que o tira da lista. A resposta vale
para aquela regra com o mesmo produto, CST, CFOP e alíquota (ou a mesma nota,
quando não há produto), e fica no cadastro da empresa. No Quick Support, que não
guarda empresas, vale enquanto o arquivo estiver aberto. **(decisão minha)**

**Alterado na revisão da tarefa 2 (R9), e prevalece sobre o parágrafo acima.**
*Está certo* vale para o caso que a pessoa viu e para os que são iguais naquilo
que a regra acusa:

- regra de tributação (CST, CFOP, alíquota): produto e tributação, como acima;
- regra de valor (declarado × calculado): a chave leva também a nota e o item,
  ou o registro com o período, e os valores; nunca vale para outro valor.

Registro filho leva a chave dos pais. Vale para todas as regras desta etapa.

### 6.2 Corrigir o que é seguro

Uma prévia única lista o que será mudado, por grupo, com caixa para desmarcar.
Depois do aceite, aplica nesta ordem, conferindo de novo entre um passo e outro:

campos e cadastros → itens → resumos (C190, D190, C590) → totais das notas →
E110 → E116, quando há uma guia só

Para na primeira recusa e diz o que já foi feito. Grupo que depende de decisão
nunca entra. Rodar duas vezes seguidas não muda nada na segunda.

### 6.3 Regras e correções

"Existe" = já está no programa. O nível é o ponto de partida: a rodada nos
arquivos reais pode rebaixar *erro* para *conferir*. As correções abaixo só são
automáticas quando uma fonte decide sozinha; na dúvida, viram pergunta para o
lote.

**Alíquota e tributação**

| Regra | Nível | Correção |
|---|---|---|
| Item (C170) com VL_ICMS diferente de base × alíquota | Erro | Com XML que decida: automática. Sem ele, pergunta para o lote: o certo é a alíquota, a base ou o valor? |
| O mesmo no C190, C590, D190 e D590 sem itens | Conferir, com folga para a soma de valores arredondados | A mesma pergunta |
| **Saída** com CST tributado (x00, x10, x20, x70) sem base ou sem alíquota | Erro, se confirmado no PVA | *Alterar ICMS em massa* (existe) |
| **Saída** com CST isento, não tributado ou ST com ICMS próprio lançado | Erro, se confirmado no PVA | Pergunta: zerar o ICMS ou trocar o CST |
| As duas anteriores na **entrada** | Só a segunda, como conferir | A mesma pergunta |
| CST com redução e base cheia, ou o contrário | Conferir | Pergunta para o lote |
| Alíquota interestadual fora de 4, 7 e 12% | Conferir | XML, ou pergunta para o lote |
| Alíquota interna fora das que a empresa usa | Conferir | Pergunta para o lote |
| Mesmo produto, mesmo CFOP e UF, com CST ou alíquota diferentes | Conferir | Pergunta por produto, com a combinação mais usada como sugestão |

- Diferimento (x51), outras (x90) e monofásicos de combustível (x02, x15, x53,
  x61) ficam fora das três primeiras: neles o valor diferente ou zerado pode
  estar certo.
- As alíquotas internas da empresa nascem de uma pergunta única, com as que
  aparecem no arquivo para marcar. Até a resposta, a regra não acusa nada.

**Operação**

| Regra | Nível | Correção |
|---|---|---|
| CFOP de entrada em saída e o contrário (existe) | Erro | **Novo:** *Trocar CFOP em massa* |
| CFOP estadual × interestadual pela UF do participante | Conferir | *Trocar CFOP em massa* |
| NFC-e lançada como entrada ou de terceiro | Erro | Chave com o CNPJ da empresa: automática. De outro emitente: pergunta se a nota sai do arquivo, porque NFC-e não se escritura na entrada |
| Emitente × chave de acesso | Erro | Automática só quando a chave é da empresa e apenas o IND_EMIT diverge. Nos demais, pergunta |
| Nota cancelada com valores | Erro | Pergunta: a nota foi mesmo cancelada? Se foi, fica só a identificação; se não, troca-se a situação |

*Trocar CFOP em massa* vale nos dois SPEDs e pergunta CFOP, CST e alíquota
juntos, porque trocar só o CFOP pode criar outro erro. O par estadual ×
interestadual é sugerido só se existir na tabela de CFOP: 5102 tem 6102, mas
5405 não tem 6405.

**Totalizadores e documentos**

| Regra | Nível | Correção |
|---|---|---|
| C190 × itens (existe) | Erro | Automática (existe) |
| Base, ICMS, ST e IPI da nota × resumos (existe no C100 e no D100; novo no C500 e no D500) | Erro | Automática |
| Mercadorias abaixo da soma dos itens (existe) | Erro | Automática, só esse campo |
| ICMS maior que o valor da nota | Conferir | Na grade, com o XML quando houver |
| Nota lançada duas vezes | Erro | Cópias idênticas, com todos os filhos: remove a segunda, com prévia. Diferentes: a pessoa escolhe qual fica |

- O VL_DOC não é conferido nem refeito nestas regras: desoneração, IPI e ST sem
  crédito tornam legítimo um total diferente da soma dos campos.
- *Nota lançada duas vezes* sai do achado genérico de chave repetida, para não
  contar em dobro, e passa a pegar a mesma chave de acesso com situação ou
  participante diferente.
- **Antes de entrar no lote automático**, o recálculo do C190 passa a preservar o
  código de observação (COD_OBS), que hoje ele deixa em branco.

**Cadastros**

| Regra | Nível | Correção |
|---|---|---|
| Participante, unidade ou natureza sem uso | Conferir | Automática: remover |
| Código citado sem cadastro (existe) | Erro | Completar pelo XML ou ERP; sem eles, um formulário para o lote |
| NCM inexistente ou vazio em mercadoria | Conferir | XML, ERP ou pergunta por produto |
| Código de barras com dígito errado | Conferir | XML, ERP ou esvaziar |
| Unidade da nota diferente da do produto, sem conversão (0220) | Conferir | Pergunta do fator, por produto |

"Sem uso" precisa olhar todo campo que cita o cadastro. O K200, por exemplo,
cita o participante sem declarar a referência na base, só a tabela de origem;
sem isso, a remoção apagaria o dono do estoque em poder de terceiros.

### 6.4 Onde fica cada peça

| Peça | Lugar |
|---|---|
| Regras | `dominio/regras_guia.py`, lista `REGRAS`, com o nível em `gravidade` |
| Troca de CFOP, totais de C500 e D500, remoção de nota repetida | `SpedDocument`, ao lado de `alterar_icms` e `recalcular_totais_c100` |
| Ordem e execução do *Corrigir o que é seguro* | Domínio, módulo novo, sem Qt |
| Alíquotas internas e respostas *Está certo* | Campos novos em `Empresa` |
| Seleção pelos registros acusados | `alvos_icms`, `alvos_pis_cofins` e a troca de CFOP |
| Tela | `DialogoDiagnostico`; ferramentas novas em `acoes.py`; o assistente usa as mesmas |

- Conferência e correção chamam **o mesmo cálculo**
  (`docs/adr/0003-regras-em-python-junto-da-correcao.md`, que substitui o
  0002).
- Todo cálculo que grava confere os números antes, como já é regra do projeto.
- As correlações de CFOP continuam valendo só para comparar com o XML do
  fornecedor. A troca em massa não as altera.

### 6.5 Ordem de construção

1. Níveis no Diagnóstico, *Está certo* e ferramentas abertas já filtradas.
2. Alíquota e tributação.
3. Operação, com *Trocar CFOP em massa*.
4. Totalizadores (COD_OBS primeiro), nota repetida e E116.
5. *Corrigir o que é seguro*, com o que já existir.
6. Cadastros.

Cada item é uma versão dev utilizável.

### 6.6 Pronta quando

1. Cada regra tem um caso que acusa, um no limite que **não** acusa e, havendo
   correção em lote, o teste de que corrigir faz a acusação sumir sem criar
   outra.
2. Nos arquivos reais, cada *erro* novo é conferido com o que o PVA disse do
   mesmo arquivo. O que o PVA aceitou e não se explica vira *conferir* ou sai.
3. Um arquivo com um erro de cada tipo fica sem erros usando só os botões, sem
   editar a grade, salvo os casos marcados "na grade".
4. O arquivo corrigido importa e valida no PVA. Essa rodada precisa da máquina
   livre; o horário é combinado antes.
5. Suíte, executáveis nos três modos e autoteste.
6. README, CHANGELOG, `ROADMAP.md`, `ROADMAP_REGRAS_PVA.md` e `CLAUDE.md`
   apontando para este plano. O `CLAUDE.md` também é corrigido onde diz que o
   bytecode do PVA não traz as condições.

## 7. Riscos

| Risco | Tratamento |
|---|---|
| Lista cheia de *conferir* sem utilidade | *Está certo* guardado por empresa; regra que só gera ruído nos arquivos reais sai |
| Correção automática errar em série | Prévia, desmarcar por grupo, versão anterior do arquivo guardada |
| Nenhum arquivo real com bloco K | A pasta recebida em 29/12 não tem; a etapa 4 depende de um |
| Alíquota correta por benefício do estado | Por isso alíquota "estranha" nunca é *erro* |

## 8. Fica para quem constrói

Nomes de funções, textos das mensagens, tolerâncias (a do PVA quando conhecida)
e a disposição fina das telas dentro das diretrizes do projeto.

## 9. Medição nos arquivos reais (29/12/2026)

66 arquivos distintos, de 6 empresas de MG: 33 de ICMS/IPI (leiaute 020) e 33 do
Contribuições (006). Um protótipo descartável contou quantas vezes cada regra
nova dispararia. Os números deixam de fora um ICMS/IPI danificado (abaixo).

| Regra | Casos | Conclusão |
|---|---:|---|
| Saída com CST tributado sem base ou alíquota | 6 | Mantida; 5 são remessa (x9xx) e saem da regra |
| A mesma condição na entrada | 7.904 itens | Confirma: não acusar a entrada |
| Item com ICMS diferente de base × alíquota, acima de R$ 0,05 | 11 | Mantida, com essa folga |
| Resumo sem itens, a mesma conta | 1.185, todos até R$ 0,05 | Só arredondamento: folga de R$ 0,50 |
| CFOP incompatível com a operação | 12, todos em CT-e | *Trocar CFOP em massa* inclui o D190 |
| CFOP estadual em compra de outro estado, pela chave | 117 itens em cada SPED | Mantida |
| CFOP interestadual com participante de MG e chave de fora | 601 itens no Contribuições | **Falso positivo** se valesse o cadastro: a UF sai da chave, e o cadastro só decide sem ela |
| Mesmo produto com tributação diferente | 241 | Conferir, como previsto |
| Base, ICMS ou IPI da nota × resumos | 50 | Mantida |
| Nota repetida | 2 CT-e idênticos | Mantida |
| Produto (0200) repetido | 10 | **Incluída** nos cadastros |
| Saída própria com chave de outro emitente | 3 | Mantida |
| NFC-e fora de saída própria, nota cancelada com valores | 0 | Mantidas: a condição é inequívoca |
| ICMS maior que a nota, NCM vazio, unidade sem conversão | 0 | **Adiadas**: sem caso para testar |
| Código de barras com dígito errado | 0 | **Adiada**: os 5.139 fora do padrão são texto ou código interno |
| Código sem cadastro | 5 | O formulário em lote fica **adiado**; a grade resolve |

Mais dois ajustes: a troca do emitente é sempre pergunta, porque os 3 casos têm
chave de outra empresa; e a remoção de cadastros sem uso fica num botão próprio,
fora do *Corrigir o que é seguro*, porque apaga registros.

O ensaio achou três defeitos no programa atual, que abrem a construção:

1. O Diagnóstico **não roda** em 5 dos 33 arquivos do Contribuições: a regra de
   crédito em CFOP sem direito derruba a verificação inteira. Ao abrir o
   arquivo, isso acontece sem nenhum aviso.
2. Arquivo já **assinado** tem a assinatura acusada como linha inválida.
3. Um arquivo tem 1.500 registros **depois do encerramento** (9999), agrupados
   por tipo e sem ligação com as notas. O programa acusa mais de mil erros
   falsos e oferece somar 404 resumos de notas diferentes. Passa a acusar só a
   causa e a não oferecer correção.
