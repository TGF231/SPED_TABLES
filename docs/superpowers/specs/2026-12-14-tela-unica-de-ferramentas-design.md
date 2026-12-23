# Tela única de ferramentas nos três modos — e as correções que vieram junto

Data: 14/12/2026. Pedido da pessoa, em conversa (transcrito no fim).

## Por quê

Quem usa o Quick e o Companion não domina o SPED e "não gosta de procurar
funções fora do centro de foco da operação". Hoje cada modo tem uma cara: o
Quick abre o arquivo numa tela de cartões de ferramentas; o Companion e o
Full abrem direto na planilha (Modo Tabela), com as ferramentas num menu
suspenso. A pessoa quer **uma tela só**, igual nos três modos — "nenhuma
versão deve parecer diferente da versão menor; todas consistentes, apenas
mudando o caso de uso" —, com as ferramentas no centro e o menu de cima
como segunda escolha.

## Escopo

Duas partes, entregues nesta ordem. Os itens 3 (janela única ×
multijanelas, tema na barra) e 4 (ajuda dentro de cada ferramenta, estilo
chat) da mesma conversa são projetos à parte, depois deste.

### Parte A — correções

1. **O assistente só cobra o que o PVA recusa.** Hoje
   `dominio/assistente.py::_correcao` transforma todo grupo de achados em
   tarefa pendente, inclusive grupo só de avisos (o COD_GEN em branco, que
   o PVA não cobra, aparece com ponto vermelho e "130 problemas
   (avisos)"). Regra nova: grupo em que **todo** achado tem
   `gravidade != "erro"` vira tarefa no estado `AVISO` (que já existe e
   não prende a etapa), reunida numa linha **"Avisos (opcional)"**
   recolhida por padrão no painel, com o botão de correção dentro. Não
   conta em "problemas no arquivo" nem em "tarefas pendentes"; a etapa
   pode ficar concluída com avisos.
2. **Texto cortado e margens erradas quando a escala da tela muda**
   (imagens 1 e 3: acesso remoto que troca o DPI; caixa de mensagem com o
   texto e o botão OK cortados; rótulos de campo sobrepostos no formulário
   da *Correção manual na grade*). A causa não está identificada: o
   construtor reproduz trocando a escala do Windows com a janela aberta
   (ou movendo entre monitores de escala diferente) e corrige na raiz —
   suspeitos, nesta ordem: a moldura própria das subjanelas
   (`barra_titulo.MolduraDasSubjanelas`, `janela_custom.tratar` com o
   `WM_GETMINMAXINFO`/`WM_DPICHANGED`), tamanho fixado no primeiro
   `show`, medidas calculadas uma vez a partir da fonte. Vale para a
   janela principal, para as subjanelas e para a caixa de mensagem.
3. **O botão Assistente "não faz nada"**: hoje ele só traz a aba
   Assistente para a frente, e quem já está nela não vê efeito. Resolvido
   pela Parte B (o assistente vira banner); não há correção à parte.

### Parte B — a tela única

Com arquivo aberto, **nos três modos**, a tela principal é a das
ferramentas:

```
┌ barra de título (empresa · período · leiaute · arquivo)               ┐
│ Abrir  Salvar  Fechar  ···  Ferramentas ▾  Abrir no PVA   (discretos) │
├──────────────────────────────────────────────────────────────────────┤
│ ┌──────────────────────────────┐  ┌──────────────────────────────┐   │
│ │ Assistente de correção        │  │ Registros do arquivo          │   │
│ │ 137 problemas · etapa 3 de 6  │  │ Ver e editar na planilha      │   │
│ └──────────────────────────────┘  └──────────────────────────────┘   │
│ XMLs                                                                  │
│ ┌────────┐ ┌────────┐ ┌────────┐                                      │
│ │ cartão │ │ cartão │ │ cartão │   …um grupo por assunto              │
└──────────────────────────────────────────────────────────────────────┘
```

- **Dois banners no alto**, lado a lado, maiores que os cartões:
  *Assistente de correção* (número de problemas que o PVA recusa e a
  etapa em curso, saídos do mesmo estado que o painel usa) e *Registros do
  arquivo* (a planilha). Clicar abre em tela cheia, no lugar dos cartões,
  com **"← Ferramentas"** no alto para voltar — o mesmo mecanismo da
  ferramenta aberta no Quick. São atalhos, não obrigação: nada abre
  sozinho ao abrir o arquivo (o diagnóstico continua rodando ao abrir, só
  para preencher o banner).
- **Os cartões das ferramentas** por grupo, como no Quick hoje (`acoes.
  GRUPOS`, a mesma tabela, as mesmas regras de `aparece`/`habilitada`).
- **As ferramentas abrem dentro da tela** nos três modos (o anfitrião de
  ferramentas de hoje, `comum.anfitriao_de`), em tela cheia, com "←
  Ferramentas". A escolha de abrir em janela solta é o item 3, depois.
- **Menu de cima como segunda escolha.** O botão *Ferramentas ▾* continua,
  com o mesmo conteúdo dos cartões, mas discreto. Saem da barra: o
  *Assistente* e o *Diagnóstico* (viram o banner — o Diagnóstico mora no
  assistente), e o *Guia/Ajuda (?)* fica como está até o item 4. Ficam:
  Abrir, Salvar, Salvar como, Fechar arquivo, Ferramentas, Abrir no PVA,
  tema.
- **Contraste dos cartões e banners.** Hoje o cartão é `surface` com
  borda `border` sobre o fundo: some. Passa a ter a **sombra elevada do
  MegUI** (a única que o sistema permite em cartão) e a borda; no hover,
  sobe 2 px (só com mouse, a curva única do MegUI). Os banners são o mesmo
  cartão, maior, **sem a cor de acento** (o acento é só da ação primária).
  Qt não tem `box-shadow` no QSS: a sombra é um `QGraphicsDropShadowEffect`
  com cor, desfoque e deslocamento lidos dos tokens. Se o `tema_tokens.py`
  gerado não trouxer a sombra, ela entra em `tema._EXTENSAO` (como as
  outras extensões) — nunca literal.

**Sem arquivo**, cada modo mantém a tela que já tem — é o caso de uso que
muda: o Quick, o convite a abrir ou soltar um SPED; o Companion, a
empresa dele; o Full, o painel do acervo. O botão *Empresas* do Full
continua como está.

### Parte C — tudo dentro da janela (decidido em 14/12, depois da Parte A)

A pessoa: "não deveria ter subjanelas, tudo embutido"; "tudo que faz parte
de uma ferramenta abre dentro dela"; "caso eu queira ver mais de uma
ferramenta ao mesmo tempo, aí sim o sistema tem a opção de uma janela
separada, mas esse caso só vale para o assistente e modo tabela/relatório".

- **Nenhuma subjanela por padrão.** Ferramenta, aviso de resultado,
  pergunta e erro aparecem **dentro** da área de quem os pediu:
  - o resultado é o aviso que sobe embaixo (o toast do Quick, nos três
    modos);
  - a pergunta que precisa de resposta (salvar antes de fechar, confirmar a
    gravação, erro) é um aviso embutido que cobre **só a ferramenta ou a
    tela que perguntou** e espera a resposta — o resto da janela continua
    clicável. Substitui as caixas do Windows (`QMessageBox`, 72 chamadas),
    por funções do programa no lugar delas (`comum.perguntar`/`avisar`,
    no espírito do `avisar`/`perguntar` do MaxSync, mas embutidas);
  - diálogo de arquivo (abrir, salvar como, escolher pasta) continua o do
    Windows: é do sistema, não do programa.
- **Janela separada só para o Assistente e a planilha** (Modo
  Tabela/Relatório): um botão "abrir em janela separada" nos dois, para
  ver um ao lado do outro ou ao lado de uma ferramenta. Qualquer outra
  ferramenta abre só embutida. A janela separada tem a mesma barra e o
  mesmo tema da principal e volta para dentro ao ser fechada.
- A correção da Parte A na caixa de mensagem fica valendo enquanto alguma
  caixa sobrar; o título cortado some junto com as caixas.

## Fora do escopo

- Tema claro/escuro na barra da janela (item 3).
- Ajuda por ferramenta (item 4).
- Mudar o que cada ferramenta faz, o assistente por dentro (salvo a regra
  dos avisos), o Modo Relatório.

## O que não pode acontecer

- Uma tela diferente por modo com o arquivo aberto.
- Cartão ou banner com cor literal, medida literal ou acento.
- Avisos contando como problema "que impede" no banner ou no painel.
- Ferramenta que só existia no menu e ficou sem cartão, ou o contrário: o
  cartão e o item de menu saem da mesma linha de `acoes.ACOES`.

## Calls do construtor

- Onde o banner do assistente busca os números (reaproveitar
  `_estado_do_assistente`), quando os refaz (o mesmo gatilho do painel, com
  a espera de 300 ms).
- Se a página da planilha e a do assistente são páginas do `paginas` do
  anfitrião ou continuam na `pilha` da janela, desde que "← Ferramentas"
  volte para os cartões.
- Como o `TelaInicial`/`InicioCompanion` sem arquivo e o anfitrião com
  arquivo convivem na `pilha`.
- Testes e autoteste: a tela com arquivo é a dos cartões nos três modos;
  os dois banners abrem e voltam; o menu e os cartões têm as mesmas ações;
  grupo só de avisos não prende a etapa; e um item do autoteste para a
  troca de escala, se der para provocar no executável.

## O pedido, transcrito

> img 2: Botão assistente não faz nada no modo companion, a tela principal
> de todos os modos deve ser a tela de ferramentas e não se deve ter menu
> suspenso com essas mesmas ferramentas, no modo companion e full ao abrir
> um arquivo deve-se ter um banner com o assistente, mas não deve ser
> obrigatório.

> A tela de planilha deve ficar como um segundo banner ao lado do
> assistente, ou seja os dois botões maiores/banners são do
> assistente/tabela. Os cartões estão pouco contrastados do fundo […]. Os
> menus superiores devem ser apenas uma segunda escolha, o usuário não
> gosta de procurar funções fora do centro de foco da operação.

> Sugestão 3. mesmo mudando o modo para ter mais funções, nenhuma versão
> deve parecer diferente da versão menor/ menos completa.

> O assistente ainda aponta pra erros que não são de validação direta do
> PVA, o COD_GEN não é obrigatório.
