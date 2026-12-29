# Diretrizes de tema e layout — SPED Tables

O que está **aplicado** na interface do programa na 1.1.0-dev.55: o tema, a
forma dos controles, a estrutura da janela e a tela de passo a passo (o
assistente de correção). É a referência para escrever uma tela nova sem
abrir o código das existentes. O porquê de cada regra está no `CLAUDE.md`
("Ao mexer em cores ou estilo", "Ao mexer na barra de título", "O
assistente de correção"); os valores vêm do design system **MegUI 3.0**,
seguido à risca.

## 1. De onde vem cada coisa

| O quê | Onde | Regra |
|---|---|---|
| Cores, tipo, espaço, raio, densidade, tom do botão, medidas de layout | `interface/tema_tokens.py` | **Gerado** pelo gerador do MegUI. Não se edita à mão. |
| O que o MegUI ainda não declara | `tema._EXTENSAO` | `on_bad`, `bad_soft`, `produto`, `pulado`, `veu`, `caixa`, `cartao_caixa`. |
| Folha de estilo (QSS) | `interface/tema.py` | Um `string.Template`; **o único** `setStyleSheet` do programa é o global, no `main()`. |
| Setas e marcas | `interface/icones.py` | Desenhadas em runtime, uma versão por tema. |
| O que o QSS não alcança | `interface/estilo.py` | `QProxyStyle` sobre o Fusion, instalado antes da folha de estilo. |
| Barra de título | `interface/barra_titulo.py`, `janela_custom.py` | Faixa própria sobre janela nativa. |

Proibições que os testes cobram (`tests/test_tema.py`,
`tests/test_cartao_ferramenta.py`):

- **nenhuma cor literal** fora do tema — nem em HTML de `QLabel`, nem em
  `QColor("#…")`. Use `tema.atual().<token>` ou a propriedade `role`;
- **nenhum `setStyleSheet` local**: variação visual é um papel novo no QSS;
- **nenhuma medida literal no QSS** (só larguras de borda), e nenhum raio
  acima do de cartão;
- **acento cheio só na ação primária**;
- **sem sombra** (`QGraphicsDropShadowEffect`) e sem nada que se mova no
  hover.

## 2. Cor

Camadas por **tom**, não por linha: moldura `bg` > painel `surface` >
cartão `surface_2` > campo `sunken`. Acento índigo no claro, vinho no
escuro; cores de estado separadas do acento.

| Token | Claro | Escuro | Uso |
|---|---|---|---|
| `bg` | `#D6DAE1` | `#111214` | **Moldura**: barra de título, barra de ações, faixa de abas, rodapé. |
| `surface` | `#FFFFFF` | `#2B2C31` | **Painel**: cada página da janela, menu, aba ativa da faixa de cima. |
| `surface_2` | `#E9ECF1` | `#1D1E22` | **Cartão**, grade, lista, seção. |
| `sunken` | `#DFE3EA` | `#151618` | **Campo** (uma ou várias linhas, lista de escolha). |
| `caixa` | `#DFE3EA` | `#393A40` | **Caixa** de um assunto, na tela das ferramentas. |
| `cartao_caixa` | `#FFFFFF` | `#1D1E22` | Cartão dentro da caixa. |
| `linha_alt` | `#F6F7F9` | `#2F3036` | Linha alternada da grade. |
| `somente_leitura` | `#EEF0F4` | `#25262A` | Célula derivada, não editável. |
| `ink` | `#1D1F23` | `#E8E9EC` | Texto principal; base do tom do botão. |
| `ink_2` | `#454850` | `#B2B4B9` | Texto secundário, aba em repouso, setas, barra de andamento. |
| `ink_3` | `#585B63` | `#9DA0A6` | Desabilitado, dica, seta apagada, número do cartão. |
| `border` | `#E1E4E9` | `#3A3B41` | Linha de grade, divisória, **marca da aba de planilha**. |
| `border_2` | `#B7B9BE` | `#4B4D52` | Hover do campo, contorno da caixa de marcar, borda da subjanela. |
| `accent` | `#483BBA` | `#B3202A` | Preenchimento **só da ação primária**. |
| `accent_hover` | `#3823A2` | `#C9303A` | Hover da ação primária. |
| `accent_linha` | `#483BBA` | `#E0645E` | Acento como linha: anel de foco (1 px), caixa marcada, passo atual. |
| `accent_soft` | `#EEEFFF` | `#3A1A1E` | Fundo de seleção (sozinho, sem linha). |
| `on_accent` | `#FFFFFF` | `#FFFFFF` | Texto sobre o acento. |
| `ok` | `#15803D` | `#4ADE80` | Confere, concluído. |
| `warn` | `#A16207` | `#FBBF24` | Atenção, parcial, alteração não salva. |
| `bad` | `#D92D20` | `#FF8A8A` | Erro, divergência, pendência. |
| `info` | `#1565C0` | `#60A5FA` | Chave estrutural (coluna REG), link. |
| `pulado` | `#6A1B9A` | `#CE93D8` | Etapa pulada do assistente. |
| `produto` | `#2E7D32` | `#86EFAC` | Nome do produto no topo das grades C170. |

Contrato de uso:

- **cartão, painel, grade e lista não têm contorno** — separam-se pelo
  tom; quem flutua por cima (menu, filtro da coluna, subjanela) leva a
  borda de 1 px;
- o **acento preenche só a ação primária** (`accent`/`primario`); o
  resto do programa é neutro;
- **seleção é só `accent_soft`**, sem linha de acento;
- **cor nunca sozinha**: estado leva também sinal e texto (ver §8);
- tons derivados saem de `tema.tom(cor, pct)` (rgba) e
  `tema.mistura(fundo, tinta, pct)` (hex): o botão (tinta a 14%), o hover
  do cartão, o fundo do toast de resultado.

Papéis de rótulo (`comum.definir_papel(lbl, papel)`): `secao`, `info`,
`dica`, `desabilitado`, `mono`, `link`, `ok`, `aviso`, `erro`, `pulado`,
`produto`, `tituloInicial`, `subtitulo`, `rotuloCampo`, `solte`, `marca`,
`marcaAviso`. Botão: `accent`, `primario`, `perigo`, `mes`. Quadro:
`cartao`, `cartaoFerramenta`, `popup`, `divisor`. Abas:
`faixaAbas`. Campo com erro: `comum.marcar_erro`.

Cor gravada em item de grade (`QTableWidgetItem`) não segue a folha de
estilo: é decidida em Python, e `alternar_tema()` remonta as abas.

## 3. Tipografia

- **Inter** na interface (recuo: Segoe UI; os `.ttf` vão em
  `recursos/fontes`, carregados por `tema.carregar_fontes()`) e
  **JetBrains Mono** em código e numeral de papel `mono` (recuo: Cascadia
  Mono, Consolas).
- Quatro corpos: dica 12 px, corpo 13 px, título 18 px, destaque 24 px.
- **Três pesos**: 400 (texto), 600 (botão), 700 (título, aba ativa).
  Hierarquia por peso e cor antes de tamanho.
- **Cartão** (`comum.cartao_com_titulo`): número em mono no alto (`01`,
  papel `cartaoNum`, `ink_3`), nome em negrito (`cartaoNome`), texto curto
  (`cartaoTexto`). Botões em grupo dentro de área com rolagem usam
  `fluxo.LeiauteFluxo` — nunca rolagem horizontal.
- Sem itálico, sem emoji; `letter-spacing` só no papel `secao`.

## 4. Espaço, densidade e raio

- Escala: `meio` 2, `1` 4, `2` 8, `3` 12, `4` 16, `6` 24, `8` 32, `12` 48.
  Por tela, três valores bastam: **junto 8**, **padrão 12**, **seção 24**.
  Cartão: 16 dentro, 12 entre cartões. Margem do código também sai da
  escala (`megui.ESPACO[...]`), nunca número solto.
- **Densidade** é multiplicador sobre a escala: normal ×1 (controle 32 px,
  linha de grade 36 px) e compacta ×0,75 (controle 28 px, linha 28 px).
  Cor, raio e corpo de fonte não mudam.
- **Dois raios**: **8 px** em controle (botão, campo, aba, item de menu) e
  **12 px** em cartão, painel, menu e diálogo; marca pequena **6 px**
  (`tema.RAIO_MARCA`). Subcontrole dentro do campo: recuo de 2 px, raio
  concêntrico. **Não existe pílula**; a única peça redonda é o botão de
  opção (e os passos do assistente, §8).
- **Sem sombra**, sem acrílico, sem desfoque, sem gradiente; nada se mexe
  no hover (só o tom muda).

## 5. Forma dos controles

| Controle | Repouso | Hover / pressionado | Foco | Desabilitado |
|---|---|---|---|---|
| Campo de uma linha, numérico, data, lista de escolha | Fundo `sunken`, **sem contorno** | Contorno `border_2` | Anel 1 px `accent_linha` | Fundo transparente, texto `ink_3` |
| Campo de várias linhas | Fundo `sunken`, sem contorno | Contorno `border_2` | Anel 1 px `accent_linha` | — |
| Botão | **Tom**: `ink` a 14%, sem contorno, peso 600 | `ink` a 22% | Anel 1 px `accent_linha` | `ink` a 6%, texto `ink_3` |
| Ação primária (`accent`/`primario`) | Fundo `accent`, texto `on_accent` | `accent_hover` | Anel 1 px `accent_linha` | Tom desabilitado |
| Botão de perigo (`perigo`) | Tom de `bad`, texto `bad` | Fundo `bad`, texto `on_bad` | — | — |
| Botão da barra de ações | Transparente, texto `ink` | Tom de `ink` | Anel 1 px | Texto `ink_3` |
| Aba da faixa de cima (`faixaAbas`) | Texto `ink_2`, sem fundo | Tom de `ink` | Anel 1 px | — |
| Aba ativa da faixa de cima | **De navegador**: fundo `surface`, raio 8 só em cima, funde ao painel | — | — | — |
| Aba de planilha (blocos, registros) | Texto `ink_2` | Tom de `ink` | Anel 1 px | — |
| Aba de planilha ativa | **Marca**: fundo `border`, peso 700, raio 6 | — | — | — |
| Caixa de marcar, botão de opção | Fundo `sunken`, contorno `border_2` | Contorno `accent_linha` | Anel 1 px | Fundo transparente |
| Caixa marcada | Preenchimento `accent_linha` + marca | — | — | — |
| Barra de andamento | 8 px, sem texto, trilho `sunken`, parte feita `ink_2` | — | — | — |
| Dica (*tooltip*) | Fundo `ink`, texto `bg` | — | — | — |

Regras que acompanham a tabela:

- campo com erro: contorno `bad`, fundo `bad_soft` **e** mensagem com
  ícone ao lado;
- **todo campo tem o mesmo recuo**: no numérico e no de data o Qt ignora o
  recuo horizontal do QSS, e `estilo.EstiloDoPrograma` o repõe; na lista de
  escolha o texto leva 2 px a mais para alinhar com o campo de texto;
- a mesma caixa vale no `QCheckBox`, no item marcável de grade ou lista e
  no `QGroupBox` marcável.

### Setas e marcas

Nenhuma fica com o desenho nativo do Qt, que é preto nos dois temas. São
desenhadas em `ink_2` (repouso) e `ink_3` (desabilitado):

- setas do campo numérico e de data — dois botões dentro do campo,
  recuados 2 px, com raio concêntrico;
- seta da lista de escolha e do botão que abre menu (*Configurações*);
- seta da coluna ordenada da grade;
- seta de submenu e marca do item de menu marcado;
- setas de rolagem das abas que não cabem;
- miolo do botão de opção e marca da caixa (em `on_accent`).

Controle novo com seta ou marca entra em `icones.py` e no QSS; confere-se
com uma captura no tema escuro.

## 6. Estrutura da janela principal

De cima para baixo:

1. **Moldura** (`bg`) — a barra de título (32 px, altura mínima) e a barra
   de ações, sem divisória: o painel abaixo se separa pelo tom.
2. **Faixa de abas** (`role="faixaAbas"`, 40 px) — *Modo Tabela* e *Modo
   Relatório*, abas de navegador: a ativa tem o tom do painel e se funde a
   ele, cujo canto de cima à esquerda fica reto.
3. **Painel** (`surface`, raio 12, 8 px de margem nos lados e embaixo) —
   cada página da `pilha` (tela inicial, tela das ferramentas, registros).
4. Dentro do painel, as **abas do arquivo** — *Assistente* (a primeira),
   *Resumo* e uma por bloco do SPED (`0`, `C`, `E`…) — e as **abas de
   registro** do bloco, com a contagem (`9900 (18)`); filho não vira aba,
   aparece no detalhe do pai. As duas são marcas de planilha.
5. **Grade** mestre-detalhe, com a faixa de contagem, busca e *Adicionar* /
   *Remover linha* acima dela.
6. **Rodapé** (`bg`, 24 px) — estado e mensagens; nunca ação.

### Barra de título

- Ícone, **nome do programa** em peso 700, **empresa** por extenso,
  **período** e **leiaute** em marcas (papel `marca`: fundo `border`, raio
  6, mono), nome do arquivo em `dica`.
- *Alterações não salvas*: marca `marcaAviso` (contorno `warn`), com
  texto; some quando não há o que salvar.
- Minimizar, maximizar e fechar ocupam a faixa inteira (alvo de clique) e
  ganham no hover um fundo de tom; fechar usa `bad`.
- A janela continua nativa: arrastar, Aero Snap, redimensionar pelas
  bordas, duplo clique e menu de sistema funcionam.

### Barra de ações e menus

- Uma ação é uma linha de `interface/acoes.py`; a barra, o menu de
  *Configurações*, a faixa e os cartões saem dela.
- Barra: ícone de 16 px (desenhado em `icones.py`, `ink`, `ink_3`
  desabilitado), nome e dica. Abrir, Salvar, Salvar como | Abrir no PVA |
  Empresas; à direita Ajuda, Configurações, Tema | Fechar arquivo. Não
  cabendo, Ajuda e Tema ficam só com o ícone; depois, todos. O recuo
  horizontal dos botões da barra é `esp_2` (nos demais, `esp_3`): com o
  maior, a barra deixava de caber com texto a 1024 px.
- As ferramentas são **grupos por assunto**, não etapas nem leiautes.
- Menu: fundo `surface`, raio 12, borda `border`; item com raio 8,
  selecionado em `accent_soft`; coluna à esquerda reservada à marca.

### Grade

- Fundo `surface_2`, sem contorno, raio 12; linha alternada `linha_alt`,
  linha de grade `border`.
- Cabeçalho transparente, peso 700, alinhado à esquerda, com uma linha
  embaixo; coluna `REG` em `info`.
- Seleção: só `accent_soft` — o texto continua legível; célula em edição
  com anel `accent_linha`.
- Grade de uma linha só seleciona-se sozinha quando o registro tem filhos.
- **É o único lugar com cara de planilha, e ali tem de ser planilha.** Cada
  coluna tem no cabeçalho um botão de filtro (`CabecalhoFiltro`): abre a
  lista dos valores com caixas de marcar, pesquisa e as duas ordenações
  (`PopupFiltro`, papel `popup`). Coluna filtrada ou ordenada fica com o
  botão em `accent_soft`; a seta aponta para cima na ordem crescente.
  Filtro e ordem valem só para o que a grade mostra.
- Atalhos do Excel: `Ctrl+Espaço`, `Shift+Espaço`, `Ctrl+seta`,
  `Ctrl+Shift+seta`, `Delete`, `Alt+↓`, `Ctrl+Shift+L`, `Ctrl+F`,
  `Ctrl++`, `Ctrl+-`, além de `Ctrl+C`, `Ctrl+V`, `Ctrl+D` e `F2`.

### Telas que não são planilha

Tela inicial, Resumo e assistente são **painéis**: fora da edição dos
registros não se usa tabela para o que não é tabular.

- Bloco básico: `comum.cartao()` (`QFrame[role="cartao"]`, `surface_2`,
  sem contorno) e `comum.cartao_de_numero(legenda)` — número em destaque
  e legenda em `dica`. Título de seção: `QLabel[role="subtitulo"]` (18 px,
  peso 700).
- **Tela inicial**: faixa de quatro cartões de número (empresas, períodos
  arquivados, tamanho do acervo, pendências); *Continuar de onde parou*,
  com um cartão por arquivo recente e a área de soltar arquivo; *SPEDs por
  empresa e período*, com filtros e a lista.
- **Resumo**: nome da empresa em destaque, linha de identificação, cartões
  com os números do período e quadros para a apuração e os registros por
  bloco. Tabela só no detalhamento por CST/CFOP.

### Seções e formulários

- **Seção é cartão.** Todo `QGroupBox` tem o fundo `surface_2`, sem
  contorno, raio de cartão e o título **por dentro**, em cima à esquerda,
  peso 700. Nada a fazer na tela: vale para todo `QGroupBox`.
- **Rótulo em cima do campo**: `comum.campo(rótulo, widget)`
  (`QLabel[role="rotuloCampo"]`, 12 px, peso 700, `ink_2`, quebra linha).
  Num formulário de mais de meia dúzia de campos, nada de `QFormLayout`:
  o rótulo mais comprido decidia a coluna, e os campos iam para a direita.
  Os campos ficam numa grade de 4 colunas iguais por seção, agrupados pelo
  assunto (ex.: Empresa · PIS/COFINS · ICMS).
- **Nada que alargue a janela por conta do texto**: lista de escolha com
  descrição longa leva `AdjustToMinimumContentsLengthWithIcon`; caixa de
  marcar tem texto curto e o resto na dica.
- **Coluna mais alta que a tela vai em `comum.rolavel`.** Sem isso o Qt
  espreme o leiaute abaixo do mínimo e os campos se sobrepõem. Diálogo com
  formulário e resultado é de **duas colunas**: o formulário rolável, de
  largura fixa, à esquerda; o resultado com o resto.
- **Ação primária** da tela: `QPushButton[role="primario"]` (ou
  `accent`) — a única coisa com acento à vista. Um por tela.

### Tamanho inicial

Tela com 1600 × 960 px livres ou mais: abre com 88% da tela (até
1600 × 960), centralizada, densidade normal. Abaixo disso: abre
**maximizada** em densidade **compacta**.

## 7. Tudo embutido (sem subjanelas)

- **Nenhuma janela separada** (spec 2026-12-14, Parte C). Toda
  ferramenta abre por `comum.abrir_janela` **dentro da tela das
  ferramentas** (`TelaFerramentas`, a tela principal dos três modos com
  arquivo aberto: a faixa da validação e as caixas de cartões), com ou sem
  arquivo, uma por tipo; a de dentro
  de outra empilha. Aviso de resultado é `comum.informar` (o toast; sem
  arquivo, um aviso embutido). Pergunta, andamento e diálogo pequeno
  aparecem num **véu sobre a área de quem pediu**
  (`interface/aviso_embutido.py`: `Caixa`, `Progresso`, `executar`,
  `Pergunta`): cartão sem sombra (raio 12, sobre o `veu`), título, texto que rola quando
  não cabe e os botões à direita, o padrão com acento. Enquanto ele
  espera, só ele recebe entrada (Esc cancela, Enter aceita). Só o
  seletor de arquivo do Windows continua janela.
- O que segue sobre a barra de título vale para a caixa do Windows na
  partida do programa e para o seletor de arquivos.
- Todas têm a **mesma barra de título** da janela principal: ícone, título
  e os botões que a janela tem (caixa de mensagem só fecha; a de tamanho
  fixo não tem bordas de redimensionar). A faixa fecha em cima do conteúdo
  com uma divisória.
- **Borda de 1 px** em `border_2` (`QDialog[emoldurado="true"]`, posta
  pela `BarraDialogo` com margem de 1 px): sem a moldura do Windows, a
  subjanela se confundia com a janela de trás.
- Fica com a moldura do Windows: o seletor de arquivos.
- **A tela das ferramentas** (`telas/ferramentas.py`; o Quick a tem como
  tela inicial, `InicioRapido`) é o *anfitrião de ferramentas* da janela.
  - **Faixa da validação** (`telas/faixa_validacao.py`), no alto, baixa e
    horizontal: o diagnóstico (dois terços: totais, três achados, *Ver
    diagnóstico*) e o assistente (um terço: etapa e *Continuar*, o único
    acento da tela). No Quick o diagnóstico ocupa tudo. Com a tela mais
    baixa que 600 px, só os totais. Os números em erro, aviso e *ok* usam
    `bad_texto`, `warn_texto` e `ok_texto` (4,5 de contraste no cartão). Em janela estreita o assistente fica
    embaixo do diagnóstico, e a janela continua encolhendo até cerca de
    730 px de largura. Conferência parcial é dita; nunca
    "nenhum problema" para o que não rodou.
  - **Caixas** (`area_caixas.AreaDeCaixas`, papel `caixaFerramentas`, raio
    12, sem linha): uma por assunto, número e título no alto, lado a lado, o
    imposto do arquivo primeiro. Quem decide linhas, colunas e o tamanho do
    cartão é `arranjo.arranjar`: o maior cartão que põe tudo sem rolar; só
    abaixo do menor aparece a rolagem, vertical. Três camadas por tom:
    painel > caixa > cartão.
  - **Cartões** `CartaoFerramenta` (papel `cartaoFerramenta`), de 150 × 128
    a 108 × 74 px, sem sombra; o hover só muda o tom e o foco é o anel. O
    nome nunca é cortado. Medidas aprovadas no mockup: margem interna de
    12 px (`esp_3`) e, no cartão com menos de 96 px de altura, margem de
    8 px e letra `dica` (12 px). A descrição vai na dica.
  - **↗** (papel `destino`): a ferramenta que mora no outro SPED, com o nome
    dele quando cabe; no cartão pequeno, só a seta, e o nome fica na dica e
    no nome acessível.
  - **Cabeçalho de tela** (`cabecalho_tela.CabecalhoTela`): *← Voltar às
    ferramentas* no alto, à esquerda, com o nome da tela ao lado, no mesmo
    lugar na planilha, no assistente e em toda ferramenta; sem arquivo,
    *← Voltar*.
  - **Ícones** (`icones.icone`): desenhados pelo programa, traço 1,6 numa
    grade de 24, em `ink` (`ink_3` desabilitado), a 1x, 1,5x e 2x; refeitos
    ao trocar o tema.
  `abrir_janela` põe o diálogo na página da ferramenta. `informar` vira o
  toast de resultado, com os botões da etapa seguinte.
- **Companion:** a tela inicial é de **uma** empresa (`InicioCompanion`):
  primeiro uso em passos, depois cabeçalho, cartão dos XMLs e meses —
  nada de lista de empresas.
- Painel de resultado é **sumário**: uma linha por verificação, com
  quantos casos e o botão que corrige; a lista detalhada fica atrás de *Ver
  ocorrências*.
- **Dois níveis no Diagnóstico**, cada um sob o seu título na mesma tabela:
  **Erros** (`●` em `bad`) e **Conferir** (`○` em `warn`), nesta ordem; o
  título vazio não aparece e a linha dele não se escolhe. Grupo com os dois
  fica em *Erros*, com o resto por extenso ("3 (+2 a conferir)"). Na tela, a
  gravidade `"aviso"` se chama *Conferir* — também na faixa ("9 a conferir")
  e no assistente. O cabeçalho sai de
  `diagnostico.texto_dos_niveis`.
- **Está certo** só existe na lista de ocorrências, vale para os casos a
  conferir da seleção e fica desabilitado sem nenhum. Resposta guardada tem
  sempre volta à vista: *Mostrar de novo*, ao lado de quantos casos ficaram
  de fora, com confirmação. Tela que mostra também os aceitos (a Revisão)
  diz isso na dica.

## 8. Tela de passo a passo (assistente de correção)

É a **primeira aba** do arquivo e abre junto com ele. Tem cara de painel,
não de planilha: conduz o trabalho em seis etapas e, em cada uma, mostra
as tarefas com o botão que as resolve — ninguém procura a ferramenta na tela.

Etapas, na ordem: **Configuração → Conferência → Correção → Recálculo →
Geração → Validação**.

### Composição (de cima para baixo)

Margens do painel: 16 px nas laterais e em cima, 12 px embaixo; 12 px
entre os blocos. Toda medida sai da escala de espaço.

1. **Título** (papel `tituloInicial`, 24 px, peso 700): empresa · período · leiaute.
2. **Linha de passos** — um círculo por etapa, ligados por um trilho.
3. **Aviso** (papel `aviso`), só quando a pessoa tenta abrir uma etapa
   bloqueada: diz qual etapa segura o avanço.
4. **Quatro cartões** de mesma largura, 12 px entre eles, cada um com o
   número em destaque (24 px) e a legenda em `dica`: problemas no arquivo,
   tarefas pendentes, etapas resolvidas (`3 de 6`), versão do arquivo
   (`v2`, com a situação: alterações não salvas, salva ainda não validada,
   validada no PVA).
5. **Título da etapa**: *Etapa 3 de 6 — Correção · parcial*.
6. **Tarefas da etapa**, numa área rolável, um cartão por tarefa, 8 px
   entre eles.
7. **Linha de contexto** — sempre à vista, em qualquer etapa.
8. **Rodapé de botões**: *Verificar novamente* à esquerda; à direita
   *Pular etapa…* (ou *Desfazer o pulo*), *◀ Etapa anterior* e *Avançar ▶* — este
   o único botão primário do painel.

### Linha de passos

Pintada à mão (`LinhaDePassos`), com as cores do tema:

- círculo de **36 px** de diâmetro; trilho de 4 px entre os círculos, com
  8 px de folga de cada lado; altura mínima do bloco, 112 px; traço de
  2 px;
- embaixo de cada círculo, o nome da etapa e o estado por extenso;
- o **passo atual** leva um anel de 2 px em `accent_linha`, 4 px para fora
  do círculo, e o nome em peso 700;
- o trilho depois de uma etapa resolvida toma a cor dela; senão é `border`.

| Estado | Círculo | Dentro | Texto embaixo |
|---|---|---|---|
| Concluída | Preenchido `ok` | `✓` | concluída |
| Parcial | Preenchido `warn` | número da etapa | parcial |
| Pulada | Preenchido `pulado` | `»` | pulada |
| Não feita | Vazio, contorno `ink_2` | número da etapa | não feita |
| Bloqueada | Vazio, contorno `ink_3`, tudo apagado | número da etapa | bloqueada |

O estado nunca vai só na cor: há o sinal dentro do círculo e a palavra
embaixo. A linha aceita clique e as setas ← → do teclado.

### Cartão de tarefa

`QFrame[role="cartao"]`: fundo `surface`, contorno `border`, raio 4 px. Da
esquerda para a direita: sinal do estado, título em peso 700 com o detalhe
em `dica` embaixo, e o botão da ação.

| Estado da tarefa | Sinal | Papel | Botão |
|---|---|---|---|
| Pendente | `●` | `erro` | **Primário** (acento) |
| Feita | `✔` | `ok` | Secundário |
| Opcional | `○` | `dica` | Secundário |
| Aviso (etapas puladas antes desta) | `⚠` | `pulado` | — |

Etapa sem tarefas mostra, em `ok`: *Nada a corrigir: o diagnóstico não
acusou problema nesta etapa.* Tarefa sem correção automática diz no
detalhe **onde** resolver e oferece *Ver ocorrências…*.

### Regras de navegação

- **Etapa adiante fica bloqueada** até a anterior estar concluída ou
  pulada. *Avançar* fica desabilitado, com a dica do que falta.
- **Pular é decisão explícita**: *Pular etapa…* abre um diálogo que exige o
  **motivo**, sem botão padrão (Enter não pula nada) e com *Pular etapa*
  desabilitado enquanto o motivo está vazio. O pulo pode ser desfeito.
- A **validação não se pula**.
- O pulo fica guardado por empresa, leiaute e período; o resto do estado
  sai do próprio arquivo.
- Quando o arquivo muda, o painel se atualiza sozinho (espera de 300 ms) e
  volta para a etapa que segura o avanço.

### Linha de contexto

Uma frase no rodapé do painel, sempre visível, com as etapas puladas (e o
motivo) e o que falta:

> Etapas puladas: Recálculo — cliente pediu · Falta: Geração (1); Validação (2)

Papel pela situação: `pulado` se há etapa pulada, `aviso` se ainda falta
algo, `ok` quando tudo está concluído. Nas etapas de geração e de
validação, as etapas puladas aparecem também como a primeira tarefa, antes
dos botões: ninguém gera o arquivo sem ver o que deixou de fazer.

### O que o painel não tem

Cálculo ou correção próprios: cada tarefa é um módulo do diagnóstico, e o
botão é a ação que já existe em `acoes.py`. Verificação nova com módulo e ação
aparece no painel sozinha.

## 9. Texto

- Português do Brasil; caixa de frase (*Validar escrituração*).
- Rótulo de ação é verbo no infinitivo; estado é fato (*salva, ainda não
  validada*).
- Número sempre com o substantivo (*18 registros*); valor no formato
  brasileiro.
- Erro diz o quê e onde; nunca só cor.
- Reticências no rótulo da ação que abre janela (*Pular etapa…*).
- Em diálogo crítico, o rótulo do botão é escrito à mão (a tradução do Qt
  pode faltar no executável).

## 10. O que ainda destoa

Registrado para não ser copiado numa tela nova:

- o **ícone das caixas de mensagem** (interrogação, alerta) é o do
  sistema;
- a **ação primária fica na barra de ações** da moldura, não dentro do
  painel (o MegUI 3 a quer no painel); mudar exige reorganizar a barra;
- a altura da lista de escolha fica 1 px acima da dos outros campos.

## 11. Antes de entregar uma tela

1. Nenhuma cor, medida de QSS ou `setStyleSheet` local; papéis por `role`;
   margem e espaço do código pela escala (`megui.ESPACO`).
2. Um único botão primário à vista — o único acento da tela.
   Nada de sombra, emoji ou movimento no hover.
3. Estado com cor **e** sinal ou texto.
4. Captura nos **dois temas** e na densidade compacta; setas e marcas
   visíveis no escuro.
5. Só teclado: Tab, setas, Enter — o foco aparece sempre.
6. Diálogo aberto por `comum.abrir_janela`; resultado por `comum.informar`.
7. Suíte (`python -m unittest discover -s tests -t .`) e, no executável, o
   `--autoteste`.
