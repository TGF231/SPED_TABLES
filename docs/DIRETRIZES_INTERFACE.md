# Diretrizes de tema e layout — SPED Tables

O que está **aplicado** na interface do programa na 1.1.0-dev.27: o tema, a
forma dos controles, a estrutura da janela e a tela de passo a passo (o
assistente de correção). É a referência para escrever uma tela nova sem
abrir o código das existentes. O porquê de cada regra está no `CLAUDE.md`
("Ao mexer em cores ou estilo", "Ao mexer na barra de título", "O
assistente de correção"); os valores vêm do design system **MegUI**.

## 1. De onde vem cada coisa

| O quê | Onde | Regra |
|---|---|---|
| Cores, tipo, espaço, raio, densidade, medidas de layout | `interface/tema_tokens.py` | **Gerado** pelo gerador do MegUI. Não se edita à mão. |
| O que o MegUI ainda não declara | `tema._EXTENSAO` | `field_border`, `accent_text`, `on_bad`, `bad_soft`, `produto`, `pulado`. |
| Folha de estilo (QSS) | `interface/tema.py` | Um `string.Template`; **o único** `setStyleSheet` do programa é o global, no `main()`. |
| Setas e marcas | `interface/icones.py` | Desenhadas em runtime, uma versão por tema. |
| O que o QSS não alcança | `interface/estilo.py` | `QProxyStyle` instalado antes da folha de estilo. |
| Barra de título | `interface/barra_titulo.py`, `janela_custom.py` | Faixa própria sobre janela nativa. |

Três proibições que os testes cobram (`tests/test_tema.py`):

- **nenhuma cor literal** fora do tema — nem em HTML de `QLabel`, nem em
  `QColor("#…")`. Use `tema.atual().<token>` ou a propriedade `role`;
- **nenhum `setStyleSheet` local**: variação visual é um papel novo no QSS;
- **nenhuma medida literal no QSS** (só larguras de borda): tudo sai da
  escala de espaço.

## 2. Cor

Acento vermelho-escuro, fixo nos dois temas; neutros de viés azulado; cores
de estado separadas do acento.

| Token | Claro | Escuro | Uso |
|---|---|---|---|
| `bg` | `#F4F6F8` | `#0F1620` | Fundo da janela e das faixas de abas. |
| `surface` | `#FFFFFF` | `#18212C` | Painéis, grades, cartões. |
| `surface_2` | `#E9EDF1` | `#212C39` | Cabeçalho (título + ações), rodapé, cabeçalho de grade, **preenchimento de campo**. |
| `sunken` | `#FBFCFD` | `#131C25` | Listas e campo de várias linhas. |
| `linha_alt` | `#F7F9FB` | `#1C2632` | Linha alternada da grade. |
| `somente_leitura` | `#EFF2F5` | `#222C38` | Célula derivada, não editável. |
| `ink` | `#16202A` | `#E3E9EF` | Texto principal. |
| `ink_2` | `#4A5A6A` | `#94A4B5` | Texto secundário, aba em repouso, setas. |
| `ink_3` | `#5B6974` | `#8796A9` | Desabilitado, dica, seta apagada. |
| `border` | `#D2DAE2` | `#2B3745` | Linha de grade, divisória, **fundo da aba ativa e do hover**. |
| `border_2` | `#BAC5D0` | `#3A4857` | Contorno decorativo (botão, grade). |
| `field_border` | `#748AA0` | `#5F768E` | Limite de campo (≥ 3:1): hover do campo, várias linhas, caixa de marcar. |
| `accent` | `#7D0E0E` | `#7D0E0E` | Preenchimento: ação primária, caixa marcada. |
| `accent_hover` | `#5C0A0A` | `#9B1616` | Hover do acento. |
| `accent_linha` | `#7D0E0E` | `#DC4A42` | Acento como **linha**: foco, seleção, anel do passo atual. |
| `accent_soft` | `#F3E8E3` | `#2E1A16` | Fundo de seleção (sempre com a linha de acento). |
| `on_accent` | `#FFFFFF` | `#FFFFFF` | Texto sobre o acento. |
| `ok` | `#15803D` | `#4ADE80` | Confere, concluído. |
| `warn` | `#A16207` | `#FBBF24` | Atenção, parcial, alteração não salva. |
| `bad` | `#D92D20` | `#FF8A8A` | Erro, divergência, pendência. |
| `info` | `#1565C0` | `#60A5FA` | Chave estrutural (coluna REG). |
| `pulado` | `#6A1B9A` | `#CE93D8` | Etapa pulada do assistente. |
| `produto` | `#2E7D32` | `#86EFAC` | Nome do produto no topo das grades C170. |

Contrato de uso:

- o **acento preenche só a ação primária**; onde vira linha de 1–2 px usa-se
  `accent_linha` (no escuro o `accent` some como linha);
- **seleção tem dois sinais**: fundo `accent_soft` e linha de acento;
- **cor nunca sozinha**: estado leva também sinal e texto (ver §8);
- acento e erro são dois vermelhos, separados por luminosidade — erro vai
  sempre com texto.

Papéis de rótulo (`comum.definir_papel(lbl, papel)`): `secao`, `info`,
`dica`, `desabilitado`, `mono`, `link`, `ok`, `aviso`, `erro`, `pulado`,
`produto`, `tituloInicial`, `solte`. Botão: `accent`, `perigo`. Quadro:
`cartao`, `divisor`. Campo com erro: `comum.marcar_erro`.

Cor gravada em item de grade (`QTableWidgetItem`) não segue a folha de
estilo: é decidida em Python, e `alternar_tema()` remonta as abas.

## 3. Tipografia

- **Inter** na interface (recuo: Segoe UI; os `.ttf` vão em
  `recursos/fontes`, carregados por `tema.carregar_fontes()`) e **JetBrains Mono** em código e numeral de
  papel `mono` (recuo: Cascadia Mono, Consolas). MegUI 2.0, 1.1.0-dev.42.
- Quatro corpos: dica 12 px, corpo 14 px, título 18 px, destaque 24 px.
- **Cartão** (`comum.cartao_com_titulo`, o modelo do megstation.com): número
  em mono no alto (`01`, papel `cartaoNum`), nome em negrito
  (`cartaoNome`), texto curto (`cartaoTexto`); raio 12. Botões em grupo
  dentro de área com rolagem usam `fluxo.LeiauteFluxo` — nunca rolagem
  horizontal.
- **Dois pesos só**: 400 e 700. Hierarquia por peso e cor antes de tamanho.
- Sem itálico; `letter-spacing` só no papel `secao`.

## 4. Espaço, densidade e raio

- Escala de 4 px: `meio` 2, `1` 4, `2` 8, `3` 12, `4` 16, `6` 24, `8` 32,
  `12` 48.
- Recuos (vertical × horizontal, densidade normal): célula 2 × 4, cabeçalho
  de grade 4 × 8, aba 4 × 12, botão 4 × 12, campo 4 × 8.
- **Densidade** é multiplicador sobre a escala: normal ×1 (controle 28 px,
  linha de grade 24 px) e compacta ×0,75 (controle 24 px, linha 20 px).
  Cor, borda, raio e corpo de fonte não mudam.
- **Raio 4 px** nos controles; **8 px** (`tema.RAIO_CARTAO`, até entrar
  no MegUI) no cartão, na seção e no botão principal. A única peça redonda
  é o botão de opção (e os passos do assistente, §8).
- Sem sombra, sem gradiente, sem transparência, sem animação decorativa.

## 5. Forma dos controles

Aproximada do Figma UI3, com os tokens acima (1.1.0-dev.25).

| Controle | Repouso | Hover | Foco | Desabilitado |
|---|---|---|---|---|
| Campo de uma linha, numérico, data, lista de escolha | Preenchimento `surface_2`, **sem contorno** | Contorno `field_border` | Contorno 2 px `accent_linha` | Sem preenchimento, contorno `border`, texto `ink_3` |
| Campo de várias linhas | Fundo `sunken`, contorno `field_border` | — | Contorno 2 px `accent_linha` | — |
| Botão secundário | **Só contorno** `border_2`, fundo transparente | Fundo `surface_2` | Contorno 2 px `accent_linha` | Contorno `border`, texto `ink_3` |
| Botão primário (`accent`) | Preenchimento `accent`, texto `on_accent`, peso 700 | `accent_hover` | Contorno 2 px `accent_linha` | Fundo `border_2` |
| Botão de perigo (`perigo`) | Contorno e texto `bad` | Preenchimento `bad` | — | — |
| Botão da barra de ações | Transparente, texto `ink_2` | Fundo `border`, **sem contorno** | Contorno 2 px `accent_linha` | Texto `ink_3` |
| Interruptor ligado (barra) | Fundo `accent_soft`, contorno `accent_linha`, peso 700 | — | — | — |
| Aba | Rótulo solto, texto `ink_2` | Texto `ink`, fundo `surface_2` | Contorno 2 px `accent_linha` | — |
| Aba ativa | **Pílula**: fundo `border`, texto `ink`, peso 700 | — | — | — |
| Caixa de marcar, botão de opção | Fundo `surface`, contorno `field_border` | Contorno `accent_linha` | Contorno 2 px | Fundo `bg` |
| Caixa marcada | Preenchimento `accent` + marca | — | — | — |

Regras que acompanham a tabela:

- o campo em repouso **não tem** o limite de contraste 3:1: lê-se pelo
  preenchimento e pelo rótulo ao lado (custo assumido na 1.1.0-dev.25);
- campo com erro: contorno 2 px `bad`, fundo `bad_soft` **e** mensagem com
  ícone ao lado;
- **todo campo tem o mesmo recuo**: no numérico e no de data o Qt ignora o
  recuo horizontal do QSS, e `estilo.EstiloDoPrograma` o repõe; na lista de
  escolha o texto leva 2 px a mais para alinhar com o campo de texto;
- a mesma caixa vale no `QCheckBox`, no item marcável de grade ou lista e
  no `QGroupBox` marcável.

### Setas e marcas

Nenhuma fica com o desenho nativo do Qt, que é preto nos dois temas. São
desenhadas em `ink_2` (repouso) e `ink_3` (desabilitado):

- setas do campo numérico e de data — dois botões sem moldura, à direita;
- seta da lista de escolha e do botão que abre menu (*Ferramentas*);
- seta da coluna ordenada da grade;
- seta de submenu e marca do item de menu marcado;
- setas de rolagem das abas que não cabem;
- miolo do botão de opção e marca da caixa (em `on_accent`).

Controle novo com seta ou marca entra em `icones.py` e no QSS; confere-se
com uma captura no tema escuro.

## 6. Estrutura da janela principal

De cima para baixo:

1. **Cabeçalho único** — a barra de título (32 px) e a barra de ações, no
   mesmo fundo `surface_2`, sem linha entre elas; a divisória fica embaixo
   da barra de ações.
2. **Abas de modo** — *Modo Tabela* e *Modo Relatório*.
3. **Abas do arquivo** — *Assistente* (a primeira), *Resumo* e uma por
   bloco do SPED (`0`, `C`, `E`…).
4. **Abas de registro** — os registros principais do bloco, com a contagem
   (`9900 (18)`); filho não vira aba, aparece no detalhe do pai.
5. **Grade** mestre-detalhe, com a faixa de contagem, busca e *Adicionar* /
   *Remover linha* acima dela.
6. **Rodapé** (24 px) — estado e mensagens; nunca ação.

Os três níveis de aba usam a mesma forma (pílula na ativa) e cada faixa
termina numa divisória fina; não há caixa em volta do conteúdo.

### Barra de título

- Ícone, **nome do programa** em peso 700, **empresa** por extenso,
  **período** e **leiaute** em pílulas (fundo `border`, corpo 11 px), nome
  do arquivo em `dica`.
- *Alterações não salvas*: pílula de contorno `warn`, com texto; some
  quando não há o que salvar.
- Minimizar, maximizar e fechar ocupam a faixa inteira (alvo de clique) e
  ganham no hover um fundo recuado e arredondado; fechar usa `bad`.
- A janela continua nativa: arrastar, Aero Snap, redimensionar pelas
  bordas, duplo clique e menu de sistema funcionam.

### Barra de ações e menus

- Uma ação é uma linha de `interface/acoes.py`; a barra e os menus saem
  dela.
- Os submenus de *Ferramentas* são as **etapas do trabalho** (conferir,
  corrigir, recalcular, gerar), não os leiautes. A ação de um leiaute some
  quando o arquivo aberto é do outro.
- Menu: fundo `surface`, contorno `border_2`, item selecionado em
  `accent_soft`, coluna à esquerda reservada à marca.

### Grade

- Fundo `surface`, linha alternada `linha_alt`, linha de grade `border`.
- Cabeçalho em `surface_2`, peso 700; coluna `REG` em `info`.
- Seleção: `accent_soft` com linha de acento em cima e embaixo — o texto
  continua legível; célula em edição com contorno 2 px `accent_linha`.
- Grade de uma linha só seleciona-se sozinha quando o registro tem filhos.
- **É o único lugar com cara de planilha, e ali tem de ser planilha.** Cada
  coluna tem no cabeçalho um botão de filtro (`CabecalhoFiltro`): abre a
  lista dos valores com caixas de marcar, pesquisa e as duas ordenações
  (`PopupFiltro`). Coluna filtrada ou ordenada fica com o botão em
  `accent_soft` e contorno `accent_linha`; a seta aponta para cima na
  ordem crescente. Filtro e ordem valem só para o que a grade mostra.
- Atalhos do Excel: `Ctrl+Espaço`, `Shift+Espaço`, `Ctrl+seta`,
  `Ctrl+Shift+seta`, `Delete`, `Alt+↓`, `Ctrl+Shift+L`, `Ctrl+F`,
  `Ctrl++`, `Ctrl+-`, além de `Ctrl+C`, `Ctrl+V`, `Ctrl+D` e `F2`.

### Telas que não são planilha

Tela inicial, Resumo e assistente são **painéis**: fora da edição dos
registros não se usa tabela para o que não é tabular.

- Bloco básico: `comum.cartao()` (`QFrame[role="cartao"]`) e
  `comum.cartao_de_numero(legenda)` — número em destaque (22 px) e legenda
  em `dica`. Título de seção: `QLabel[role="subtitulo"]` (17 px, peso 700).
- **Tela inicial**: faixa de quatro cartões de número (empresas, períodos
  arquivados, tamanho do acervo, pendências); *Continuar de onde parou*,
  com um cartão por arquivo recente (nome, período · leiaute, botão
  *Abrir*) e a área de soltar arquivo; *Períodos por empresa*, um cartão
  por empresa com uma ficha por mês (`QPushButton[role="mes"]`, estado na
  cor, na marca `●●`/`●`/`—` e na dica); pendências e atalhos em quadros.
- **Resumo**: nome da empresa em destaque, linha de identificação, cartões
  com os números do período e quadros para a apuração e os registros por
  bloco. Tabela só no detalhamento por CST/CFOP.

### Seções e formulários

Organização inspirada nos painéis do ScrcpyGUI (1.1.0-dev.31, pedido da
pessoa: a forma, não as cores).

- **Seção é cartão.** Todo `QGroupBox` tem o fundo `surface`, a borda
  `border`, raio de cartão e o título **por dentro**, em cima à esquerda,
  peso 700 (antes ele cortava a borda). Nada a fazer na tela: vale para
  todo `QGroupBox`.
- **Rótulo em cima do campo**: `comum.campo(rótulo, widget)`
  (`QLabel[role="rotuloCampo"]`, 11 px, peso 700, `ink_2`, quebra linha).
  Num formulário de mais de meia dúzia de campos, nada de `QFormLayout`:
  o rótulo mais comprido decidia a coluna, e os campos iam para a direita.
  Os campos ficam numa grade de 4 colunas iguais por seção, agrupados pelo
  assunto (ex.: Empresa · PIS/COFINS · ICMS).
- **Nada que alargue a janela por conta do texto**: lista de escolha com
  descrição longa leva `AdjustToMinimumContentsLengthWithIcon`; caixa de
  marcar tem texto curto e o resto na dica.
- **Coluna mais alta que a tela vai em `comum.rolavel`.** Sem isso o Qt
  espreme o leiaute abaixo do mínimo e os campos se sobrepõem (era o
  diálogo da empresa). Diálogo com formulário e resultado é de **duas
  colunas**: o formulário rolável, de largura fixa, à esquerda; o
  resultado com o resto.
- **Botão principal** da tela: `QPushButton[role="primario"]` — cheio de
  acento, 17 px, peso 700, raio de cartão, largura da coluna. Um por tela;
  os outros continuam `accent` ou secundários.

### Tamanho inicial

Tela com 1600 × 960 px livres ou mais: abre com 88% da tela (até
1600 × 960), centralizada, densidade normal. Abaixo disso: abre
**maximizada** em densidade **compacta**.

## 7. Subjanelas

- Toda ferramenta abre por `comum.abrir_janela`: **não-modal**, com
  minimizar e maximizar, uma por tipo. Aviso de resultado é
  `comum.informar`, que não espera o OK e pode trazer o botão da etapa
  seguinte. Modal só a pergunta que precisa de resposta na hora.
- Todas têm a **mesma barra de título** da janela principal: ícone, título
  e os botões que a janela tem (caixa de mensagem só fecha; a de tamanho
  fixo não tem bordas de redimensionar). A faixa fecha em cima do conteúdo
  com uma divisória.
- **Borda de 1 px** em `field_border` (`QDialog[emoldurado="true"]`, posta
  pela `BarraDialogo` com margem de 1 px): sem a moldura do Windows, a
  subjanela se confundia com a janela de trás.
- Ficam com a moldura do Windows: a espera com *Cancelar*
  (`QProgressDialog`) e os seletores de arquivo.
- **No Quick Support não há subjanela de ferramenta.** A tela
  (`telas/inicio_rapido.py`, `InicioRapido`) é o *anfitrião de
  ferramentas* da janela. A home é só a grade de ferramentas em cartões
  (`CartaoFerramenta`, papel `cartaoFerramenta`: 280 px de largura,
  agrupados pelos grupos por assunto de `acoes.GRUPOS`, com a descrição
  da ferramenta na dica, saídos
  da tabela de ações), ocupando a tela inteira. `abrir_janela` põe o
  diálogo na página da ferramenta, que cobre a tela inteira, com *Voltar
  às ferramentas* (fecha a ferramenta, como o Cancelar) e o título; a
  ferramenta aberta de dentro de outra empilha. `informar` vira o toast
  de resultado, com os botões da etapa seguinte. Nenhum diálogo muda para
  isso; pergunta modal continua modal.
- **Companion:** a tela inicial é de **uma** empresa (`InicioCompanion`):
  primeiro uso em passos, depois cabeçalho, cartão dos XMLs e meses —
  nada de lista de empresas.
- Painel de resultado é **sumário**: uma linha por verificação, com
  quantos casos e o botão que corrige; a lista detalhada fica atrás de *Ver
  ocorrências*.

## 8. Tela de passo a passo (assistente de correção)

É a **primeira aba** do arquivo e abre junto com ele. Tem cara de painel,
não de planilha: conduz o trabalho em seis etapas e, em cada uma, mostra
as tarefas com o botão que as resolve — ninguém procura a função no menu.

Etapas, na ordem: **Configuração → Conferência → Correção → Recálculo →
Geração → Validação**.

### Composição (de cima para baixo)

Margens do painel: 20 px nas laterais, 16 px em cima, 12 px embaixo;
12 px entre os blocos.

1. **Título** (22 px, peso 700): empresa · período · leiaute.
2. **Linha de passos** — um círculo por etapa, ligados por um trilho.
3. **Aviso** (papel `aviso`), só quando a pessoa tenta abrir uma etapa
   bloqueada: diz qual etapa segura o avanço.
4. **Quatro cartões** de mesma largura, 12 px entre eles, cada um com o
   número em destaque (22 px) e a legenda em `dica`: problemas no arquivo,
   tarefas pendentes, etapas resolvidas (`3 de 6`), versão do arquivo
   (`v2`, com a situação: alterações não salvas, salva ainda não validada,
   validada no PVA).
5. **Título da etapa**: *Etapa 3 de 6 — Correção · parcial*.
6. **Tarefas da etapa**, numa área rolável, um cartão por tarefa, 8 px
   entre eles.
7. **Linha de contexto** — sempre à vista, em qualquer etapa.
8. **Rodapé de botões**: *Verificar novamente* à esquerda; à direita
   *Pular etapa…* (ou *Desfazer o pulo*), *◀ Voltar* e *Avançar ▶* — este
   o único botão primário do painel.

### Linha de passos

Pintada à mão (`LinhaDePassos`), com as cores do tema:

- círculo de **38 px** de diâmetro; trilho de 4 px entre os círculos, com
  8 px de folga de cada lado; altura mínima do bloco, 112 px;
- embaixo de cada círculo, o nome da etapa e o estado por extenso;
- o **passo atual** leva um anel de 2 px em `accent_linha`, 5 px para fora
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
botão é a ação que já existe no menu. Verificação nova com módulo e ação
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

- **emoji** nos rótulos das abas *Assistente* e *Resumo*, dos modos e dos
  botões da grade — o MegUI proíbe; o caminho é ícone desenhado com a
  tinta do tema;
- o **ícone das caixas de mensagem** (interrogação, alerta) é o do
  sistema;
- as medidas do painel do assistente (margens 20/16/12, círculo de 38 px,
  trilho de 4 px) estão **literais no código**, fora da escala de espaço;
- o cartão é um quadro com contorno, que o MegUI evita ("não existe card
  flutuante"); foi adotado no assistente a pedido, para o painel não
  parecer planilha;
- a altura da lista de escolha fica 1 px acima da dos outros campos.

## 11. Antes de entregar uma tela

1. Nenhuma cor, medida de QSS ou `setStyleSheet` local; papéis por `role`.
2. Um único botão primário à vista.
3. Estado com cor **e** sinal ou texto.
4. Captura nos **dois temas** e na densidade compacta; setas e marcas
   visíveis no escuro.
5. Só teclado: Tab, setas, Enter — o foco aparece sempre.
6. Diálogo aberto por `comum.abrir_janela`; resultado por `comum.informar`.
7. Suíte (`python -m unittest discover -s tests -t .`) e, no executável, o
   `--autoteste`.
