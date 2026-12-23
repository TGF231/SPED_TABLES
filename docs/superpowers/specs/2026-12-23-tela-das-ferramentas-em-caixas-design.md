# Tela das ferramentas em caixas, barra com ícones e os dois impostos ativos

Data: 23/12/2026. Continua a spec `2026-12-14-tela-unica-de-ferramentas-design.md`
e muda dela o que está dito abaixo. O desenho aprovado é o mockup v3
(`.superpowers/brainstorm/tela-ferramentas/mockup-v3.html`, fora do git); onde
ele e este texto discordarem, vale este texto.

## Por quê

A pessoa achou a tela confusa. As seções ficam em lista, cada uma com uma
linha só para si, e é preciso rolar até o fim para ver tudo. O banner da
planilha chama atenção demais, e para voltar dela é preciso achar
*Ferramentas na tela* na barra. Os menus de cima, "só por nome", não dizem nada
a quem não conhece o programa.

**O que é dar certo:** quem abre um arquivo vê todas as ferramentas sem rolar,
sabe se o arquivo tem problema e sempre sabe como voltar.

## Decisões da pessoa

1. Cada assunto é uma **caixa em relevo** (fundo em outro tom, sem linha), e as
   caixas ficam lado a lado.
2. O formato de cada caixa é **dinâmico** (1x5, 2x3, 3x2…), conforme a
   quantidade de ferramentas e o espaço.
3. **Setores 1 e 2 são sempre o ICMS e o PIS/COFINS.** O imposto do arquivo
   aberto vem primeiro. O outro **não é desativado**: o EFD ICMS/IPI também tem
   PIS/COFINS, e o PIS/COFINS depende do ICMS (o ICMS sai da base).
4. O **diagnóstico** ganha destaque e detalhe, ao lado do assistente.
5. *Registros do arquivo* perde o destaque.
6. Toda tela tem **botão de voltar**. A barra do mockup foi aprovada.
7. Cálculo que só existe no outro SPED tem a marca **↗** e oferece abri-lo.
8. São **duas entregas**: primeiro a tela, depois o cálculo no arquivo aberto.

## Abordagens consideradas

| | Como é | Por que não (ou sim) |
|---|---|---|
| Só o imposto do arquivo | O outro imposto some, como hoje | Recusada: os dois impostos dependem um do outro |
| Outro imposto apagado | Aparece, mas não clica | Recusada: ocupa espaço sem servir |
| **Os dois ativos** | O do arquivo primeiro; o que não cabe nele leva ao outro SPED | **Escolhida** |
| Contorno em linha | Caixa com fio de 1 px | Recusada em favor do relevo, que segue a regra do MegUI de separar por tom |

## Entrega 1 — a tela

### Faixa da validação

No alto, no lugar dos dois banners:

- **Diagnóstico** (dois terços da largura): quantos **erros que o PVA recusa** e
  quantos **avisos**; os três achados principais, erros primeiro e depois por
  quantidade; e o botão *Ver diagnóstico*.
- **Assistente de correção** (um terço): a etapa atual com o nome dela e o botão
  *Continuar*, a única ação primária da tela.
- No **Quick**, que não tem assistente, o diagnóstico ocupa a faixa toda. Ele
  passa a rodar ao abrir o arquivo também no Quick, sem abrir nada sozinho.
- Os números saem do mesmo diagnóstico que o assistente usa; não há segunda
  conferência. Erro é achado de gravidade `erro`; o resto é aviso.
- Antes do resultado: "Conferindo o arquivo…". Falha na conferência: "Não foi
  possível conferir o arquivo", com o botão para tentar de novo. Sem a base de
  referência, ou com o leiaute fora dela, a faixa diz que a conferência foi
  parcial, com o texto que o diagnóstico já usa. **Nunca** "nenhum problema"
  para o que não rodou.
- Em janela baixa, a faixa mostra só os totais.

### Caixas e cartões

Ordem fixa, da área mais pesada para a mais leve:

1. ICMS **ou** PIS/COFINS, o do arquivo aberto
2. o outro imposto
3. Cadastros
4. Notas
5. XMLs
6. Inventário (só no EFD ICMS/IPI)
7. Empresa
8. Arquivo: *Registros do arquivo* e, no Companion e no Full, *Versões do arquivo*

- Só os grupos de ICMS e PIS/COFINS aparecem nos dois leiautes. As outras
  ferramentas de um leiaute só (COD_GEN, inventário) continuam sumindo no outro.
- Os títulos passam a ser *ICMS*, *PIS/COFINS* e *Empresa*. Como o nome é um só
  no programa, a mudança vale para o Guia, os textos que citam o caminho da
  ferramenta e a documentação.
- **Tons:** painel > caixa > cartão, cada um distinguível do vizinho nos dois
  temas e nos de alto contraste. No claro, o cartão é branco sobre caixa cinza;
  no escuro, o cartão é mais escuro que a caixa. Cor só por token. Se o MegUI
  não tiver o tom da caixa, ele entra em `tema._EXTENSAO`.

### Como as caixas se arrumam

A conta é uma função pura, testável sem janela: recebe a quantidade de
ferramentas por caixa, a largura mínima de cada título e a área disponível, e
devolve as linhas de caixas, as colunas de cada caixa e o tamanho do cartão.

- As caixas **nunca trocam de ordem**; só muda onde a linha quebra.
- Entre os arranjos que cabem, vale o de **maior cartão**; empatando, o que
  deixa menos espaço vazio.
- O cartão vai de cerca de 150 × 128 até cerca de 108 × 74 px. O nome **nunca é
  cortado**: a altura mínima é a que o nome mais comprido pede.
- Só quando nem o menor cartão couber aparece a rolagem, sempre vertical.
- As caixas de uma linha preenchem a largura e têm a mesma altura.
- Refaz ao redimensionar, ao trocar de arquivo e quando a escala da tela muda.

**Aceite:** nos três modos e nos dois leiautes, tudo cabe sem rolar e sem cortar
em 1536 × 830, 1200 × 760 e 1024 × 700.

### Ferramenta do outro imposto (↗)

Na entrega 1, toda ferramenta do outro imposto leva ao outro SPED e tem a marca
**↗** com o nome dele ("↗ EFD Contribuições"; no cartão pequeno, só ↗, com o
nome na dica). Clicar pergunta, num aviso embutido:

> **Recalcular PIS/COFINS (bloco M)** — Este cálculo fica no EFD Contribuições.
> O arquivo de 11/2026 desta empresa foi encontrado. Abrir e continuar nele?
> [Cancelar] [Escolher outro arquivo…] [Abrir e continuar]

- O outro arquivo é achado como na comparação entre os impostos: raiz do CNPJ,
  C010 e período. Com mais de um estabelecimento, a pessoa escolhe qual.
- Não encontrado (sempre, no Quick, que não guarda cópias): o aviso diz isso e
  oferece *Escolher arquivo…*. O escolhido tem de ser do outro leiaute, do mesmo
  mês e da mesma empresa, pelas conferências que a comparação já faz.
- Abre-se o arquivo **de origem**, não a cópia guardada. Se ele sumiu ou mudou
  de lugar, cai em *Escolher arquivo…*.
- A troca passa por `abrir_caminho`: alteração não salva é perguntada, e a regra
  de empresa do Companion continua valendo. Se a abertura for cancelada ou
  recusada, a ferramenta **não** roda.
- Depois de abrir, a ferramenta começa sozinha. Bloco M e E110 calculam sem
  outra pergunta, porque o botão já disse o que faria; nada é salvo sozinho.

### Barra

Cada botão tem ícone, nome e dica:

`Abrir` `Salvar` `Salvar como` | `Abrir no PVA` | `Empresas` (Full) — à direita:
`Ajuda` `Configurações` `Tema` | `Fechar arquivo`

- **Saem** *Ferramentas na tela* e o menu *Ferramentas*. O que só existia nele
  muda de lugar: Diagnóstico e Assistente vão para a faixa, Versões para a caixa
  *Arquivo*, e Configurações vira o botão com a lista.
- **Saem da tela** os botões *Salvar* e *Fechar* e a linha com o nome do arquivo,
  que repetem a barra e o título.
- Em janela estreita, *Ajuda* e *Tema* ficam só com o ícone (nome na dica e para
  o leitor de tela). Nenhum botão é cortado.
- Sem arquivo aberto, *Gerar a partir dos XMLs* só era alcançável no Full pelo
  menu que sai: ganha um botão na tela inicial dele. No Companion ele já existe.
- Os ícones são desenhados pelo programa, como os de hoje (`icones.py`): o
  executável não leva o QtSvg.

### Voltar

- **← Voltar às ferramentas**, no alto à esquerda, na planilha, no assistente e
  em toda ferramenta: mesmo texto, mesmo lugar. Ao lado, o nome da tela.
- Ferramenta aberta sem arquivo mantém **← Voltar**, para a tela de antes.
- Voltar da planilha não descarta nada: as edições já estão no documento. Voltar
  de uma ferramenta continua sendo o Cancelar dela.

## Entrega 2 — o cálculo no arquivo aberto

Tem spec de detalhe e plano próprios, depois da entrega 1. O que já está
decidido:

- Funcionam nos dois leiautes as ferramentas que mexem nos **itens das notas**
  (C170 existe nos dois, com os mesmos campos): *Zerar ICMS normal das compras
  com ST*, *Alterar ICMS em massa*, *Recalcular ICMS dos itens*, *Conferir o CST
  de PIS/COFINS pelo NCM* e *Alterar PIS/COFINS em massa*. Elas perdem o ↗.
- **Continuam com ↗** as que dependem de registro do outro SPED: totalizadores
  (C190), apuração (E110) e bloco M. No Contribuições existe um C190, mas é
  **outro registro** (consolidação de NF-e): nenhuma ferramenta de ICMS pode
  tocá-lo.
- Mudou o ICMS no EFD Contribuições: o programa **oferece** recalcular a base de
  PIS/COFINS (operação menos desconto menos ICMS) e depois o bloco M. Nunca faz
  sozinho.
- No EFD ICMS/IPI, os campos de PIS/COFINS do item são informativos: a
  ferramenta avisa que a apuração sai do EFD Contribuições.
- Vale a regra do projeto: cálculo novo é validado contra arquivos reais e no
  PVA antes de ir para uma versão final.

## Fora do escopo

- Mudar o que cada ferramenta faz, o diagnóstico ou o assistente por dentro.
- As telas sem arquivo aberto, salvo o botão da geração no Full.
- Ajuda dentro de cada ferramenta.

## O que não pode acontecer

- Ferramenta que ficou sem caminho com a saída do menu.
- Cartão invisível ou pouco distinguível em algum tema.
- A tela mudar de cara entre os modos: muda só o que cada um tem.
- Rodar cálculo de um imposto num arquivo em que o registro não existe ou
  significa outra coisa.
- "Nenhum problema" quando a conferência não rodou inteira.

## Decisões minhas, para conferir

- A ordem das caixas 3 a 8.
- O diagnóstico roda ao abrir também no Quick, o que hoje não acontece.
- *Diagnóstico* sai dos cartões, porque já está na faixa.
- *Salvar* e *Fechar* e a linha do nome do arquivo saem da tela.
- "Abrir e continuar" já executa o cálculo no outro arquivo, sem salvar.

## Fica para quem constrói

- Onde mora a função do arranjo e como ela mede os títulos.
- Se a planilha e o assistente recebem o cabeçalho na `pilha` da janela ou viram
  páginas da tela das ferramentas, desde que o botão de voltar seja o mesmo.
- O limite de altura em que a faixa fica só com os totais.
- Testes e autoteste: aceite dos tamanhos nos três modos e dois leiautes; todo
  item de `acoes.ACOES` tem caminho na tela, na faixa, na barra ou em
  Configurações; contraste entre as três camadas em todos os temas; ida ao outro
  arquivo com ele achado, ausente, cancelado e com alteração não salva; e, no
  executável, ícones da barra e caixas sem corte.
- Documentação a acompanhar: `CLAUDE.md` (barra e menu, tudo embutido),
  `docs/DIRETRIZES_INTERFACE.md`, `README.md` e `CHANGELOG.md`.
