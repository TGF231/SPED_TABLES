# SPED Tables (EFD ICMS/IPI e EFD Contribuições)

> A versão corrente está em [`sped_tables/version.py`](sped_tables/version.py);
> o histórico, em [CHANGELOG.md](CHANGELOG.md); os próximos passos, em
> [docs/ROADMAP.md](docs/ROADMAP.md).

Editor visual para arquivos **SPED Fiscal**, em estilo planilha, com a mesma
navegação **mestre-detalhe** do *Validador do SPED*: cada **bloco** é uma aba,
cada **registro** é uma sub-aba, e os registros-filho (ex.: itens C170,
analítico C190, complemento C110) aparecem em sub-abas **dentro** do registro
pai (C100).

Suporta os dois leiautes e detecta automaticamente qual é o arquivo:
- **EFD ICMS/IPI** — 270 registros mapeados
- **EFD Contribuições (PIS/COFINS)** — 203 registros mapeados

O leiaute é **completo**: todos os registros dos dois SPEDs, com os nomes de
todos os campos e o nível hierárquico de cada um, extraídos dos guias
práticos. Nenhuma coluna aparece como "Campo NN".

---

## 1. Instalação

Há um executável por modo de execução — **`SPED Tables Quick.exe`**,
**`SPED Tables Companion.exe`** e **`SPED Tables Full.exe`** — e duas
formas de usar:

- **Portátil:** copie o executável do modo para uma pasta e abra. Os dados
  ficam na pasta `dados` ao lado dele (se a pasta não aceitar gravação, ou
  se você já usava o programa, em `%APPDATA%\SPED Tables`).
- **Instalado:** rode o **`SPED Tables Instalador.exe`**. Ele pergunta o
  modo, instala só para você (sem administrador) em
  `%LOCALAPPDATA%\Programs\SPED Tables`, cria o atalho e já faz as
  perguntas do primeiro uso — no Companion, a empresa e onde ficam os XMLs;
  no Full, a organização dos XMLs (cada uma pode ficar para depois).
  *Configurações → Modo de execução…* reabre o instalador para trocar de
  modo, sem perder os dados; a desinstalação (em *Aplicativos* do Windows)
  pergunta se apaga os dados — o padrão é manter.

Para gerar: `python ferramentas/gerar_executavel.py` (os três) e
`python ferramentas/gerar_instalador.py`.

Para rodar do código-fonte, o projeto usa o Python fixado no
`.python-version` (hoje 3.15.2), instalado pelo **pyenv** (pyenv-win), e um
ambiente próprio em `.venv` — nada vai para o Python global:

```bash
pyenv install 3.15.2
pyenv exec python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

- **PyQt6** — interface gráfica (obrigatório);
- **openpyxl** — leitura de planilhas **XLSX** (importação do inventário do
  bloco H; o consolidador também o usa para a planilha de NCM vigente do
  Siscomex). Sem ele o programa abre normalmente; apenas as funções de XLSX
  ficam indisponíveis (CSV continua funcionando).

> **Antes de usar em produção:** trabalhe sempre sobre uma **cópia** do arquivo
> SPED e valide o resultado no **PVA** antes de transmitir. A `1.0.0-rc.1` é a
> candidata à primeira release: congelada, só recebe correção. Funções ainda
> em desenvolvimento (NFC-e 65 por XML e *Gerar SPED a partir dos XMLs*)
> aparecem nela, mas **não** na 1.0.0 — ver [docs/ROADMAP.md](docs/ROADMAP.md).

## 2. Como executar

```bash
python sped_editor.py
```

Ou abrindo um arquivo direto pela linha de comando:

```bash
python sped_editor.py  caminho/para/SPED_ICMS_IPI_xxxx.txt
```

Depois, use o botão **Abrir** da barra de ferramentas (ou **Ctrl+O**) para
escolher o `.txt` do SPED. O programa não tem barra de menus: a barra de
ferramentas segue o caminho do arquivo — **Abrir**, **Salvar**, **Salvar
como**, **Abrir no PVA** e **Empresas** — e, à direita, **Ajuda**,
**Configurações**, o tema e **Fechar arquivo**. O Diagnóstico e o Assistente
ficam na faixa da tela das ferramentas, que as agrupa em caixas pelo assunto
(a *Ajuda*, na barra, diz o que cada uma faz):

| Caixa | O que tem |
|---|---|
| **ICMS** | crédito das compras com ST, ICMS dos itens, resumo de ICMS (C190), apuração (E110) |
| **PIS/COFINS** | CST e alíquota em lote, CST pelo NCM, apuração (bloco M) |
| **Cadastros** | produtos e participantes pelo ERP, gênero do produto, conta contábil, produtos sem uso |
| **Notas** | datas, resumos repetidos na mesma nota |
| **XMLs** | comparar o arquivo com os XMLs (notas, itens, resumo de ICMS e da NFC-e, datas, redução de base e regime, com correção do que é seguro e refazer as compras); gerar o SPED pelos XMLs (Companion e Full) |
| **Inventário** | importar o inventário de estoque (EFD ICMS/IPI) |
| **Empresa** | dados da empresa e regime de tributação |
| **Arquivo** | registros do arquivo (a planilha) e as versões guardadas (Companion e Full) |

O botão **Configurações**, na barra, tem as correlações de CFOP, as conexões
com sistemas, a base de referência e a pasta dos PVAs (só para o *Abrir no
PVA*). Neste texto, *Ferramentas → Caixa → Nome* é o cartão *Nome* na caixa
*Caixa* da tela das ferramentas.

As caixas ficam lado a lado e, a partir de 1024 × 700, cabem sem rolar. As de
**ICMS** e **PIS/COFINS** aparecem nos dois leiautes, a do arquivo aberto
primeiro: a ferramenta que só existe no outro SPED leva a marca **↗** e, ao
clicar, oferece abrir o arquivo do mesmo mês e da mesma empresa (ou escolher
outro) e roda lá. As demais, quando não valem para o leiaute aberto, **somem**
da tela, em vez de ficar cinza. Na planilha, no assistente e em toda
ferramenta, **← Voltar às ferramentas** fica no alto, à esquerda. Os **XMLs são lidos uma vez por arquivo**: a primeira função que precisa
deles pergunta de onde vêm, e as seguintes reaproveitam o mesmo lote — para
trocar de pasta, *Trocar XMLs…* na tela da comparação com os XMLs.

### Importar XMLs

*Ferramentas → XMLs → Importar XMLs* lê os XMLs do
período uma vez e mostra, em seções (Notas, Itens, Resumo de ICMS, Datas, Redução de base, Regime da empresa), tudo o
que o arquivo tem de diferente deles: de que lado está o erro e o que fazer.
*Corrigir o que é seguro* aplica, nesta ordem, datas, valores dos itens e
redução de base — o que o XML decide sozinho. CST e CFOP de entrada, o
PIS/COFINS das compras e o ICMS de compra sem crédito dependem de quem
escritura e ficam para *Corrigir selecionadas*, e
*Refazer pelo XML* refaz as notas de compra escolhidas. Ela substitui as
seis ferramentas de XML anteriores; as seções abaixo descrevem o que cada
parte confere. No Quick não há ERP: os XMLs vêm só de pasta.

**Tudo abre dentro da janela.** Conferências, prévias, diagnóstico e rotinas
ocupam a tela das ferramentas; perguntas e avisos aparecem num cartão sobre
ela. Só o seletor de arquivos é janela do Windows. O aviso
de resultado traz o botão da **etapa seguinte** — *Recalcular PIS/COFINS (bloco M)* depois de
trocar alíquotas, *Recalcular totalizadores (C190)* depois de
corrigir pelo XML —, sem procurar o
cartão.

### Modos de execução

O programa trabalha em um de três modos, que decidem o que a janela mostra e
como ele funciona — nunca a regra fiscal. Na primeira vez que o executável
abre ele pergunta o modo; depois, **Configurações → Modo de execução…** troca
(vale ao reabrir). Para um teste avulso: `--modo quick|companion|full`.

| Modo | Para quê | Cadastro | Assistente |
|---|---|---|---|
| **Quick Support** | corrigir, conferir e apurar um arquivo pontual | nenhum | não |
| **Companion** | instalado no cliente, acompanha uma empresa só | uma empresa | sim |
| **Full System** | apuração de várias empresas (o padrão e o comportamento de sempre) | várias | sim |

No **Quick Support** a tela é feita das ferramentas: abra (ou solte) o
SPED e cada ferramenta que vale para ele aparece num cartão, agrupado pelo
assunto — ICMS, PIS/COFINS, Cadastros, Notas, XMLs, Inventário, Empresa,
Arquivo —, com o que ela faz ao passar o mouse. O
*Ajuda*, na barra, traz o catálogo inteiro e o que ainda
está em construção. A ferramenta abre ali mesmo,
cobrindo a tela, com *← Voltar às ferramentas* no alto, e o resultado aparece
embaixo; o cartão *Registros do arquivo* mostra a grade. Nada é cadastrado: a empresa sai do próprio arquivo, e o regime
ajustado em *Empresa/Regime* vale só enquanto ele está aberto. As telas
próprias do Companion e do Full System chegam nas versões seguintes
(`docs/superpowers/plans/`).

### Onde ficam os XMLs

No cadastro da empresa, o cartão **Onde ficam os XMLs** guarda as pastas e
as conexões do banco do ERP de onde vêm os XMLs dela. Preenchido, o
programa não pergunta mais: lê todas as fontes juntas, conta uma vez a nota
que aparece em duas, e — com o arquivo aberto — **só lê os XMLs da empresa
do arquivo**, então uma pasta geral com os XMLs de todos os clientes serve.
Uma fonte que não pôde ser lida não impede as outras; o aviso diz qual.

No **Full System**, a tela inicial lista os SPEDs de todas as empresas
por período, com a versão, se está validada no PVA e se foi alterada
depois; dá para ordenar, buscar por nome ou CNPJ e filtrar por situação e
período. Duplo clique abre o arquivo.

No **Companion** o programa acompanha uma empresa só: a tela inicial guia
o primeiro uso (cadastrar a empresa, dizer onde ficam os XMLs) e depois
mostra a empresa, as fontes de XML com quantos documentos dela cada uma
tem e os meses arquivados. SPED de outra empresa não abre.

**Cadastro rápido:** *Empresas → Nova empresa…* preenche o cadastro pelo
SPED (aberto ou escolhido), por um XML de nota da empresa ou pela consulta
pública do CNPJ (BrasilAPI, com a Minha Receita de reserva — gratuitas,
sem chave; a consulta só roda no clique e envia só o CNPJ). Os dados vêm
para conferir: nada é gravado antes do botão *Gravar cadastro*.

No **Full System**, *Configurações → Organização dos XMLs…* aponta a pasta
onde os XMLs de todos os clientes chegam soltos. *Organizar XMLs de
entrada* (ou o cartão **XMLs de entrada** da tela inicial) os separa por
CNPJ e mês da emissão — na própria pasta ou na pasta de dados do programa —
e, ao abrir o SPED de uma empresa, só a pasta dela é lida. O prazo de
guarda é livre (com aviso abaixo de 5 anos), e nada é apagado sem a lista
e a confirmação.

## 3. Como usar

O topo da janela tem dois modos: **📋 Modo Tabela** (edição mestre-detalhe por
bloco) e **📊 Modo Relatório** (visão achatada dos itens para comparação com o
banco). O Modo Tabela funciona assim:

- **Abas superiores** = blocos (0, A, C, D, E, …, 9).
- Dentro de cada bloco, **sub-abas** = registros principais (ex.: C001, C100, C990).
- **Reordenar abas**: arraste as abas (de bloco ou de tipo) para a ordem que
  preferir. A ordem escolhida vale **durante a sessão** — ao fechar e reabrir o
  programa, tudo volta ao padrão.
- **Fixar / fechar sub-abas**: no painel de detalhe (registros-filho), clique com
  o **botão direito** numa sub-aba para *fixá-la* (passa a ser exibida primeiro
  ao trocar de registro pai), *fechá-la* (fica oculta até resetar) ou *resetar as
  abas*. Sem aba fixada, o detalhe sempre abre na primeira aba da ordem atual.
- **Soma da seleção**: ao selecionar várias células numéricas numa grade, a
  barra de status mostra **Soma, Média e Contagem** (como no Excel).
- **Quem é o código da linha**: ao selecionar uma linha, o topo da grade mostra
  o cadastro por trás do código — o **produto** (0200) nas grades com
  `COD_ITEM`, como o C170, e o **participante** (0150) nas grades com
  `COD_PART`, como o C100 e o D100. Parar o mouse sobre a célula `COD_PART`
  abre a ficha completa: nome, CNPJ/CPF pontuado, IE, endereço, bairro e
  município. Participante que não existe no 0150 aparece em cor de aviso — o
  PVA recusa esse caso, e ver na grade poupa uma ida ao validador.
- Clique numa linha da grade. Se o registro tiver filhos, aparecem **sub-abas
  de detalhe** logo abaixo (ex.: `C110 (1)`, `C170 (4)`, `C190 (1)`,
  `C195 (4)`), cada uma com sua própria grade editável — e isso é **recursivo**.
- **Editar**: dê duplo-clique numa célula e digite. A coluna **REG** (azul) é
  fixa, pois define a hierarquia.
- **➕ Adicionar linha / ➖ Remover linha**: inserem/excluem registros no nível
  da grade atual. Remover um registro remove também toda a subárvore dele.
- **Salvar / Salvar como** (Ctrl+S): grava o arquivo no formato SPED, sempre
  em latin-1 (arquivo aberto em UTF-8 é convertido), recalculando automaticamente os
  registros de totalização: **X990** (total por bloco), **9900** (um por tipo
  de registro), **9990** e **9999**.

### Assistente de correção

Ao abrir um arquivo, a primeira aba é o **Assistente**: um painel com a linha
de passos do trabalho, os números do arquivo e as tarefas da etapa da vez.

| Etapa | O que mostra |
|---|---|
| 1. Configuração | se a empresa do arquivo está no cadastro (regime e rotinas) |
| 2. Conferência | quantos problemas o arquivo tem; os XMLs do período (opcionais) |
| 3. Correção | uma tarefa por tipo de problema, na ordem certa de corrigir |
| 4. Recálculo | C190 e E110 (ICMS/IPI) ou bloco M (Contribuições) |
| 5. Geração | salvar o arquivo corrigido; ver o que mudou |
| 6. Validação | abrir no PVA e marcar a versão como validada |

Cada tarefa pendente tem **o botão que a resolve** — não é preciso procurar a
ferramenta na tela. *Corrigir…* abre a correção com a prévia do que muda. Quando
não existe correção automática (campo obrigatório em branco, cadastro errado
no ERP), a tarefa diz onde se resolve e *Ver ocorrências…* lista os registros.

**A linha de passos** mostra o estado de cada etapa pelo círculo e pelo texto
embaixo: verde com ✓ = concluída, laranja = parcial, roxo com » = pulada,
vazio = não feita; o passo da vez leva um anel. O estado sai do próprio
arquivo: a tarefa some quando o problema deixa de existir e fica marcada como
corrigida; corrigir documentos volta a pedir o recálculo; alteração não salva
prende a geração.

**Não dá para passar por cima de uma etapa sem dizer.** A etapa seguinte fica
bloqueada até a anterior estar concluída. Para seguir sem concluir, use
*Pular etapa…*: o programa pede o motivo, e ele fica guardado para a empresa
e o período. O pulo pode ser desfeito (*Desfazer o pulo*); a validação não se
pula.

**A linha de contexto**, no rodapé do painel, está sempre à vista: lista as
etapas puladas, com o motivo, e o que falta. Na geração e na validação o pulo
aparece escrito antes dos botões. Só fala em conclusão com tudo feito e a
versão marcada como validada no PVA.

Os cartões mostram os problemas do arquivo, as tarefas pendentes, as etapas
resolvidas e a versão (salva, validada ou com alteração pendente).
*Verificar novamente* refaz a conferência. O *Ver diagnóstico*, na faixa da
tela das ferramentas, fica para quem quer a visão por verificação, e as grades continuam nas abas dos
blocos.

**Limites desta versão:** ainda não pergunta o regime nem as alíquotas, e as
conferências pelos XMLs ainda não são tarefas do assistente.

### Pesquisa e filtro por modelo (aba C100)

Nas grades de documento (que têm `NUM_DOC`/`COD_MOD`, como **C100**):

- **🔎 Nº do documento**: caixa de pesquisa que filtra as linhas pelo número do
  documento conforme você digita.
- **Modelo:**: seletor que filtra por **COD_MOD** (ex.: `55` = NF-e, `65` =
  NFC-e), preenchido com os modelos presentes no arquivo.

Os filtros se combinam entre si e com o seletor **Operação** (entradas/saídas);
o rótulo mostra "X de Y" quando há filtro ativo.

### Edição estilo planilha (Excel-like)

- **Digite para editar**: basta começar a digitar na célula selecionada — não
  precisa de duplo-clique nem F2.
- **Setas ↑/↓ e Enter durante a edição** confirmam o valor e já abrem a edição
  na célula vizinha, para você preencher uma coluna inteira sem tocar no mouse.
- **Seleção múltipla** com **Ctrl** e **Shift** (clique ou setas), como no Excel.
- **Preencher várias células com um valor**: selecione as células e use o botão
  direito → *Preencher seleção com um valor…*, ou **cole** (Ctrl+V) um valor
  único — ele é aplicado a toda a seleção.
- **Ctrl+C / Ctrl+V**: copia/cola blocos de células (formato tabulado,
  compatível com Excel). **Ctrl+D**: preenche para baixo o valor da célula do
  topo da seleção.
- **Filtro e ordenação por coluna**: o botão no cabeçalho de cada coluna abre
  a lista dos valores dela, com caixas de marcar, pesquisa e ordenação
  crescente ou decrescente — como o filtro automático do Excel. Vale só para
  o que a grade mostra; o arquivo não é reordenado.
- **Atalhos da planilha**: **Ctrl+Espaço** seleciona a coluna, **Shift+Espaço**
  a linha, **Ctrl+seta** salta até a borda dos dados (**com Shift**, estende a
  seleção), **Delete** limpa as células, **Alt+↓** abre o filtro da coluna,
  **Ctrl+Shift+L** tira filtros e ordenação, **Ctrl+F** vai para a pesquisa,
  **Ctrl++** e **Ctrl+-** adicionam e removem linha.

A coluna **REG** é sempre protegida e nunca é sobrescrita por colar/preencher.

### Filtro de operação (Entradas × Saídas)

Em qualquer grade de documento que tenha o campo **IND_OPER** (ex.: **C100**,
**D100**), aparece no canto superior direito um seletor **Operação:** com as
opções **Todas / Entradas (0) / Saídas (1)**. Ele filtra as linhas exibidas
pelo `IND_OPER` (`0` = entrada, `1` = saída) e o rótulo mostra "X de Y". Com um
filtro ativo, ao **Adicionar linha** o novo registro já nasce com o `IND_OPER`
correspondente.

### Gerar SPED a partir dos XMLs

> **Em desenvolvimento.** Falta o ensaio no PVA do arquivo gerado pela tela
> e um mês real com CT-e — ver ROADMAP 4.4.

**Ferramentas → XMLs → Gerar a partir dos XMLs…** gera o **EFD
ICMS/IPI** e o **EFD Contribuições** de um período só com os XMLs de
entradas e saídas (NF-e 55, NFC-e 65, CT-e 57 e eventos de cancelamento).
Funciona sem arquivo aberto.

O XML diz o que aconteceu; **como a empresa escritura** vem de uma memória
por empresa, gravada na pasta de dados (`memoria/<CNPJ>.json`):

- **Aprender com SPED entregue…** casa o SPED de um mês com os XMLs do
  mesmo mês (chave da nota + número do item). A memória guarda o código
  próprio de cada produto do fornecedor, a escrituração dele por CFOP e CST
  de origem, a conversão de unidade, os participantes, o cadastro 0200 e os
  registros que não saem dos XMLs (cabeçalho, contabilista, E116, 0110…).
  Quanto mais meses aprendidos, menos revisão.
- **Gerar** mostra os documentos do período (desmarque a nota que a empresa
  não escritura), o que ficou fora e a **revisão**: tudo o que o gerador
  decidiu sem saber, com o motivo.
- **Bloqueio** é o ponto que deixaria o arquivo inválido — um CFOP de
  entrada que ninguém sabe, um CST de PIS que falta. Com bloqueio o leiaute
  não é gravado. **Duplo clique** no produto e informe o que falta: a
  decisão fica na memória e vale para os meses seguintes.
- Gravado o arquivo, *Abrir no editor* leva direto ao diagnóstico e ao PVA.

Limites: os textos complementares (C110/C195) não são montados; o saldo
credor anterior do ICMS vem da memória ou do campo da tela.

### ICMS próprio nas compras com ST

*Ferramentas → ICMS → Zerar ICMS normal das compras com ST* trata as entradas com
CFOP 1403/2403 e CST x10/x70 que trazem base, alíquota ou valor de ICMS: o
ICMS dessa mercadoria já foi retido por substituição tributária, e crédito
não cabe. A função mostra quantos itens e quanto de crédito; confirmado,
zera os três campos, refaz o C190 das notas, os totais de ICMS do C100 e o
crédito do E110.

### Conferir itens com XMLs e corrigir

*Conferir itens com XMLs* (ICMS/IPI ou PIS/COFINS) compara cada C170 com o
item da nota pelo número do item. O *Valor XML* do VL_ITEM segue o jeito
como o ERP escriturou a nota: com ou sem despesas acessórias, IPI, ICMS-ST
(com o FCP-ST) e desconto — o programa reconhece a composição nota a nota.
O botão **Corrigir pelo XML** grava no C170 o valor do XML das linhas
selecionadas (ou de todas): valores, bases, alíquotas, impostos e o CFOP
quando a correlação aponta um só. CST não é corrigido. O aviso do
resultado traz os botões *Recalcular totalizadores (C190)…* e
*Diagnóstico*, para refazer
o analítico e conferir o que a soma não fechar.

### Regenerar entradas pelos XMLs

*Refazer pelo XML*, na comparação com os XMLs, refaz as notas de entrada do arquivo
aberto (C100, C170 e C190) a partir dos XMLs, de uma pasta ou do banco do
ERP. Quantidades, valores e impostos vêm do XML; **como** a empresa
escritura cada produto (código próprio, CFOP de entrada, CST, crédito,
PIS/COFINS) vem do próprio arquivo. Antes de gravar, a prévia mostra quantos
valores mudam em cada campo, o que precisa de revisão (produto novo, sem
código próprio) e o que ficou de fora:

- nota **sem XML** na pasta continua como está;
- nota que o arquivo **não tinha** é incluída, com o cadastro necessário;
- nota cujo item ficaria inválido (CFOP de entrada desconhecido) **não** é
  regenerada.

Depois, refaça a apuração (*Recalcular crédito e débito ICMS(E110)* ou
*Recalcular PIS/COFINS (bloco M)*) e rode o Diagnóstico. CT-e e saídas não entram.

### Integração com o ERP (Firebird, SQL Server, MySQL, DBF)

*Configurações → Conexões com sistemas* liga o SPED Tables ao banco do sistema de gestão
da empresa, **só para leitura**.

**E-Trade: não há o que configurar.** *Conectar ao E-Trade* acha o banco e a
filial de mesmo CNPJ do arquivo aberto, e *Obter produtos*, *Obter pessoas* e
*Importar o inventário* conectam sozinhos na primeira vez. O programa só
pergunta o que não dá para descobrir: qual filial, se nenhuma tem o CNPJ do
arquivo, ou servidor, usuário e senha, se o E-Trade está noutro computador.

**Os outros sistemas** se configuram em *Avançado*, em duas partes:

1. **Sistema (perfil do ERP):** escolha o tipo de banco e, em cada aba
   (Produtos, Participantes, XMLs, Estoque), a tabela e a coluna de cada
   informação. Escolha a conexão e clique em *Carregar tabelas*; na aba,
   *Ler colunas* traz as colunas com um exemplo do conteúdo, e
   *Sugerir pelo nome* preenche as óbvias. *Pré-visualizar* mostra as
   primeiras linhas como o programa vai recebê-las. Se a informação estiver
   espalhada em várias tabelas, use a *consulta própria* (um único
   `SELECT`). O perfil vale para todos os clientes que usam o mesmo ERP.
2. **Conexão:** o banco de um cliente. No Firebird, servidor e caminho do
   `.fdb` (2.5 a 5); no SQL Server, `servidor\instância` e o nome do
   banco, e sem usuário entra com a conta do Windows; no DBF, a pasta dos
   arquivos. Vincule o CNPJ da empresa (*Vincular ao arquivo aberto*): ao
   abrir o SPED dela, o programa já sabe de onde buscar.

Com a conexão pronta:

- *Ferramentas → Cadastros → Obter produtos do sistema (0200)* e *Obter
  pessoas do sistema (0150)* mostram o que mudaria, campo a campo, antes de
  gravar;
- *Importar inventário* lê o estoque na data com *Ler do sistema…*;
- toda função que lê XMLs pergunta se eles vêm de uma pasta ou do banco
  do ERP (no período do arquivo).

A senha fica guardada cifrada pelo Windows, legível só para o mesmo usuário
na mesma máquina. Mesmo o programa só lendo, use no banco um usuário com
permissão apenas de leitura. MySQL precisa do pacote `pymysql`.

### Leitura de XMLs em paralelo

Toda função que pede uma pasta de XMLs lê os arquivos em vários processos ao
mesmo tempo, com barra de andamento e botão **Cancelar**. Num processador de
16 núcleos, 5.000 NFC-e levam cerca de 4 s na primeira leitura (eram 25 s) e
menos de 1 s quando o Windows já tem os arquivos em cache. O número de
processos é automático (um a menos que os núcleos, até 16); para fixar outro,
use `"trabalhadores": N` no `configuracao.json` da pasta de dados.

### Resumo da NFC-e pelos XMLs

> **Em desenvolvimento** a correção: nenhum arquivo gravado por ela passou
> ainda pelo PVA, e o botão não aparece numa release. A conferência aparece.

A NFC-e (modelo 65) é escriturada resumida — C175 no EFD Contribuições, C190
no EFD ICMS/IPI —, sem itens. A seção **Resumo da NFC-e** da comparação com
os XMLs refaz esse resumo pelos itens dos XMLs dos cupons numa cópia do
arquivo e mostra, por cupom e grupo, o que mudaria: valor da operação,
bases e impostos (e, no ICMS/IPI, a redução de base do CST x70, que só sai
da base de PIS/COFINS do XML). *Refazer pelos XMLs o resumo das NFC-e
selecionadas* grava esse resumo — com o mesmo cálculo da conferência — e
nunca deixa item provisório no arquivo, nem quando falha. Confira antes: o
XML do caixa também erra (já se viu PDV emitindo com a alíquota de outro
regime).

### Comparar (SPED ICMS ↔ SPED PIS/COFINS)

> **Em desenvolvimento:** falta o ensaio no PVA, então não aparece numa
> release — ver ROADMAP.

**Ferramentas → Notas → Comparar (SPED ICMS ↔ SPED PIS/COFINS)…** põe lado a
lado o SPED ICMS/IPI e o SPED PIS/COFINS do mesmo estabelecimento e mês:
notas (situação, datas, valores), itens (código, quantidade, unidade,
valor, desconto, CFOP), cadastros de produtos e participantes e o total de
cada NFC-e. Impostos não entram — ICMS de um lado, PIS/COFINS do outro.
Cada diferença traz a direção sugerida pelo histórico (o lado que corrigiu
o campo num salvamento) e a pessoa escolhe o que corrigir e para onde.

No Companion e no Full o outro arquivo vem do programa (o Contribuições da
matriz serve a cada filial pelo C010) e as correções também andam
sozinhas, com prévia: **depois de salvar**, o que mudou em campo comum é
oferecido para o outro arquivo; **ao importar**, o que o outro já corrigiu
é oferecido para este. Só se troca onde o outro ainda tem o valor de
antes; o resto aparece como conflito, com o motivo. O outro arquivo não é
tocado se mudou fora do programa ou está aberto, e a versão anterior dele
fica em *Versões*. No Quick a pessoa escolhe o arquivo e só o aberto é
corrigido.

### Alterar ICMS em massa

> **Em desenvolvimento:** falta o ensaio no PVA, então não aparece numa
> release — ver ROADMAP.

**Ferramentas → ICMS → Alterar ICMS em massa…**
filtra por entradas ou saídas, modelo, notas, CST, CFOP e alíquota atuais
e troca o CST e/ou a alíquota, com a base mantida, gerada pela operação
(valor do item − desconto, reduzida pelo percentual informado nos CST x20
e x70) ou zerada. Age nos itens (C170) e, nas notas **sem itens** — a
NFC-e —, no resumo (C190), onde o CST e a alíquota moram. O ICMS é
refeito (base × alíquota), e o resumo e os totais das notas alteradas
também: na nota com itens o C190 sai dos itens; na NFC-e os grupos que
ficaram com o mesmo CST, CFOP e alíquota são fundidos. CST sem ICMS
próprio (x30, x40, x41, x50, x60) zera base, alíquota e valor. O ICMS-ST
não muda. A prévia conta itens e resumos antes de gravar; depois, o aviso
oferece *Recalcular crédito e débito ICMS(E110)*.

### Alterar CST e alíquotas de PIS/COFINS

**Ferramentas → PIS/COFINS → Alterar PIS/COFINS em massa…** (EFD
Contribuições) troca o CST e as alíquotas de PIS/COFINS dos itens (C170 e, nas
saídas, C175), decide a base de cálculo e recalcula **VL_PIS**, **VL_COFINS** e
os totais dos **C100**. Substitui o antigo *Trocar alíquotas*.

- **Filtros:** tipo do documento (saídas, entradas ou os dois), notas
  (`NUM_DOC`, separadas por vírgula — `0123` e `123` são a mesma), modelo
  (ex.: `55`), CST atual e alíquota atual de PIS/COFINS. Campo em branco não
  filtra.
- **Alterações:** novo CST (vale para PIS e COFINS), nova alíquota de PIS e de
  COFINS. Campo em branco não muda.
- **Base de cálculo:** manter; gerar pela operação (`VL_ITEM − VL_DESC −
  VL_ICMS` no C170 — o ICMS não compõe a base —, `VL_OPR − VL_DESC` no C175,
  que não traz o ICMS); ou zerar (base e valor zerados e a
  alíquota em branco, salvo se uma nova for informada) — para CST sem
  contribuição ou sem crédito.

A janela mostra antes quantos itens e documentos serão alterados. Depois,
o aviso oferece *Recalcular PIS/COFINS (bloco M)*, porque a apuração continua a de antes.

### Datas e extemporâneos pelos XMLs

A seção *Datas* da comparação com os XMLs confere a
`DT_DOC` (e, na saída, a `DT_E_S`) de cada C100 com o XML de mesma chave —
a pasta escolhida entra com as subpastas. A NFC-e emitida em contingência e
autorizada no mês seguinte é o caso típico: o ERP a escritura no mês da
autorização com a **data trocada**. A correção grava a data do XML e, se a
emissão é anterior ao período, a situação de **documento extemporâneo**
(COD_SIT 01, ou 07 no complementar).

**No EFD Contribuições é diferente:** o PVA recusa a saída com data de
outro mês mesmo como extemporânea. Ali o documento emitido antes do
período fica no mês — a emissão do arquivo é mantida e a saída passa a ser
ela.

No EFD ICMS/IPI a apuração acompanha: o ICMS da saída extemporânea **não é
débito do período** — vai para o **débito especial** (`DEB_ESP`, extra-
apuração) do E110, que é refeito na hora (*Recalcular apuração do ICMS
(E110)*, também na caixa ICMS). O total a recolher não muda; muda o
que é apuração e o que é extra-apuração — confira o E116.

### Alterar datas de emissão/saída (C100)

**Ferramentas → Notas → Alterar datas (emissão/entrada/saída)…** seleciona documentos por
um **intervalo de datas** (avaliado sobre a data de entrada/saída *DT_E_S* ou a
de emissão *DT_DOC*), podendo restringir por **tipo de movimento** (entrada/saída)
e por **modelo** (campo *Somente modelos*, ex.: `55, 65`; em branco, todos). Nos
documentos filtrados, altera a **DT_DOC**, a **DT_E_S** ou **ambas**, para uma
**data específica** (DDMMAAAA), **deslocando N dias** (aceita negativos, ex.:
`-3`) ou **replicando a outra data do documento**: escolhendo a DT_E_S, ela
recebe a data de emissão; escolhendo a DT_DOC, recebe a de entrada/saída
(documento com a data de origem vazia fica como está). As datas seguem o
formato do arquivo (DDMMAAAA).

### Conferir itens (NF-e modelo 55) com os XMLs

A seção *Itens* da comparação com os XMLs compara cada item dos
XMLs de compra com o **C170** correspondente do SPED, usando o mesmo motor de
vínculo (`xml_fiscal.vincular`) — aqui no nível de item, pela chave
**mod + série + nNF + nItem**.

A ordem do item (nItem) é a chave porque, da saída do fornecedor para a entrada
do comprador, **o código do produto muda** (cProd ≠ COD_ITEM) e **o CFOP muda**
(5xxx → 1xxx/2xxx). Por isso esses campos não entram como chave nem são
conferidos por igualdade; o que se confere por padrão é o **valor do item**
(VL_ITEM × vProd + vOutro + vFrete + vSeg) e o **desconto** (VL_DESC × vDesc),
além do **total do documento** (VL_DOC × vNF). As comparações são
parametrizáveis em `conferencia.COMPARACOES_PADRAO`.

> **Por que somar as despesas acessórias:** o C170 não tem campo para elas por
> item — o leiaute só prevê VL_OUT_DA, VL_FRT e VL_SEG no C100, por documento.
> O que a NF-e traz em `det/prod/vOutro`, `det/prod/vFrete` e `det/prod/vSeg` é,
> portanto, escriturado dentro do próprio VL_ITEM, e comparar só com o `vProd`
> acusaria uma divergência do tamanho exato dessas despesas. Os três campos
> somados estão na constante `conferencia.ACESSORIOS_ITEM`: se a sua
> escrituração lançar frete e seguro no C100 em vez de dentro do item, deixe
> apenas `"voutro"` na lista.

O resultado é uma lista de divergências, navegável e **exportável em CSV**.
Além de VL_ITEM e VL_DESC, a conferência verifica o **CST de ICMS** e os **valores de ICMS** (base e imposto) de cada
item — que não podem divergir entre o XML e o SPED. Um **duplo clique** numa
divergência leva ao registro C170 correspondente no editor. Itens presentes no
XML mas ausentes no SPED — e vice-versa — são identificados individualmente.

#### Correlação de CFOP (saída do fornecedor → entrada do comprador)

Numa compra, o XML do fornecedor traz o CFOP de **saída** (5xxx mesma UF, 6xxx
outra UF) e o C170 do comprador traz o CFOP de **entrada** (1xxx/2xxx). A
conferência verifica se esse par é coerente: o CFOP de saída deve corresponder a
um CFOP de entrada **válido**, preservando a natureza da operação (comercializar,
industrializar, ST, ativo, uso/consumo). Por exemplo, um item com **5403** na
compra lançado como **1102** é apontado, indicando que o correto seria **1401**
ou **1403**.

A lista de correlações válidas é **editável na interface** em **Configurações →
Correlações de CFOP (entradas)…**: uma tabela *CFOP de saída → CFOPs de entrada
válidos* (separados por vírgula), com botões para adicionar, remover, restaurar o
padrão e salvar. As correlações ficam em **`correlacoes_cfop.json`**, na pasta
de dados (ver 3A); o aplicativo já vem com um conjunto inicial que cobre os casos mais
comuns e pode ser ajustado à realidade da empresa.

### Conferir C190 (ICMS) com os XMLs

A seção *Resumo de ICMS* da comparação com os XMLs compara o
analítico **C190** com os XMLs, tanto nas entradas quanto nas saídas.

O ponto delicado é o agrupamento: numa compra, o CFOP do XML é o de **saída do
fornecedor** e não corresponde ao CFOP de entrada escriturado. Por isso os itens
do XML são agrupados pela **classificação do C170** (CST + CFOP + alíquota de
ICMS), casada item a item por **nItem** — assim, quando o XML traz um único CFOP
5102 e o SPED separa os itens em 1101 e 1102, os grupos do C190 são
reconstruídos corretamente. A comparação cobre **VL_OPR, VL_BC_ICMS e VL_ICMS**
por grupo, com o mesmo rateio de despesas acessórias do recálculo do C190, e é
exportável em CSV.

Recomenda-se **recalcular o C190 antes**, para comparar contra um analítico
consistente. Documentos sem C170 (NFC-e modelo 65) não entram na comparação:
aparecem no resumo como "itens sem C170".

### Recalcular totais do C100 a partir dos itens C170

Na grade **C100**, ao lado de *Adicionar/Remover linha*, o botão **🔄 Recalcular
totais** recompõe os totais do documento selecionado somando os itens **C170**:
valor das mercadorias (VL_MERC), desconto, base e valor de ICMS, ICMS-ST, IPI e —
no EFD Contribuições — PIS/COFINS. Em seguida recalcula o **VL_DOC**
(`VL_MERC − VL_DESC − VL_ABAT_NT + VL_FRT + VL_SEG + VL_OUT_DA + VL_IPI +
VL_ICMS_ST`), mantendo frete, seguro e outras despesas do próprio C100. Útil
depois de editar itens C170, quando as bases de cálculo do documento mudam. Se
nenhum C100 estiver selecionado, o programa oferece recalcular **todos** os
documentos com itens.

### Recalcular ICMS dos itens (C170)

**Ferramentas → ICMS → Recalcular ICMS dos itens (C170)…** fecha o fluxo de
correção pelo **Modo Relatório**: você corrige alíquota, base ou CST direto na
grade — que já grava no registro — e pede o recálculo para os campos derivados
voltarem a bater.

- **VL_ICMS = base × alíquota** é sempre refeito;
- opcionalmente a **base** é refeita a partir de `VL_ITEM − VL_DESC`, com o
  percentual de **redução** aplicado nos CST **x20** e **x70**. Sem essa opção,
  a base informada é respeitada — inclusive uma base reduzida digitada à mão;
- nos CST **sem débito próprio** (x30, x40, x41, x50, x60), base, alíquota e
  valor são zerados: um CST desses com valor lançado é erro de escrituração;
- ao final, o **C190** e os **totais do C100** dos documentos afetados são
  refeitos.

O escopo padrão são **os itens do Modo Relatório**, isto é, o conjunto que você
acabou de revisar; sem relatório gerado, vale para todos os C170.

> O **ICMS-ST não é tocado**: tem base e alíquota próprias, frequentemente com
> MVA, e recalculá-lo junto produziria número errado em silêncio.

### Recalcular C190 (analítico) a partir dos itens C170

Na grade **C190** de um documento C100 (EFD ICMS/IPI), ao lado de *Adicionar/
Remover linha* há o botão **🔄 Recalcular C190**. Ele reconstrói os registros
C190 a partir dos itens **C170**, agrupando por **CST_ICMS + CFOP + ALIQ_ICMS**
e somando os valores — substituindo os C190 anteriores e mantendo a sequência
correta dentro do C100 (entre os itens e os C195).

- **VL_BC_ICMS, VL_ICMS, VL_BC_ICMS_ST, VL_ICMS_ST, VL_IPI**: soma exata dos
  itens do grupo (conferido contra arquivos reais: ~100%).
- **VL_OPR**: `Σ(VL_ITEM − VL_DESC) + VL_IPI + VL_ICMS_ST`, mais o **rateio** de
  frete, seguro e outras despesas do C100 (proporcional ao VL_ITEM). O rateio usa
  **diferença de acumulados arredondados**, de modo que a soma dos quinhões fecha
  **exatamente** com o total das despesas — arredondar item a item deixava sobra
  de centavos (ex.: 1,50 de VL_OUT_DA distribuído como 1,52).
- **VL_RED_BC**: nos grupos com CST de ICMS terminado em **20** ou **70**
  (redução de base), é calculado como `VL_OPR − VL_BC_ICMS` (nunca negativo);
  nos demais CST fica zerado.

Assim, depois de alterar qualquer C170, basta um clique para deixar o C190
coerente, sem somar grupo por grupo na mão.

### Fundir registros de chave repetida (C175, C181, C190, D190…)

Dois registros de totais com a mesma chave no mesmo documento — dois C175
da mesma NFC-e com o mesmo CFOP, CST e alíquotas, por exemplo — o PVA
recusa. **Ferramentas → Notas → Juntar resumos repetidos na mesma nota…**
mostra cada grupo e funde os que podem ser fundidos: o primeiro fica com a
soma dos valores e das quantidades, os outros saem, e os totais do
documento e da apuração não mudam. A chave é a que o leiaute declara para
cada registro; alíquota escrita de outro jeito (`1,65` e `1,6500`) conta
como a mesma.

Não é fundido, e a prévia diz por quê: registro que não é de totais (dois
C170 com o mesmo `NUM_ITEM` são itens mal numerados — corrija na grade),
registro com filhos e repetidos com texto complementar diferente
(`INFO_COMPL`). O *Diagnóstico* aponta para esta função.

### Contagens / totais (C990, 9900, 9990, 9999)

As contagens são **sempre reconstruídas ao salvar**: **X990** (ex.: `C990` = nº
de linhas do bloco), **9900** (um por tipo de registro, ex.: `9900|C190|<qtd>`),
**9990** (linhas do bloco 9) e **9999** (total do arquivo). Não é preciso
recalcular manualmente — basta salvar.

### Nome do produto no topo (grades C170)

Nas grades que têm **COD_ITEM** (ex.: **C170**), ao **selecionar uma linha** o
nome do produto aparece **centralizado no topo do widget** (ao lado do contador
`C170 — N registro(s)`), em destaque verde, no formato `📦 1021 — PESC PANGA
FILE...`. A descrição é buscada no cadastro **0200** (`COD_ITEM → DESCR_ITEM`).
Se o código não estiver cadastrado, o rótulo avisa; se você editar o `COD_ITEM`
da linha, o nome é atualizado na hora. A busca é indexada e se refaz sozinha
quando um registro 0200 é editado, criado ou removido.

### Página inicial (Resumo)

A aba **📋 Resumo** reúne, no topo, os dados do registro 0000 (razão social,
CNPJ, IE, UF, período e layout) e os metadados do arquivo. Em seguida vem a
**apuração do período** e uma **lista dos registros** (agrupada por bloco, com a
quantidade de cada tipo).

A apuração depende do layout:

- **EFD ICMS/IPI:** consolidação das **entradas** e das **saídas** por
  CST/CFOP/alíquota (apenas os totais, sem listar documentos individuais) e a
  **apuração do ICMS de operações próprias (E110)** — débitos, créditos, saldo
  credor anterior, ICMS a recolher e saldo credor a transportar.
- **EFD Contribuições:** **consolidação por CST** de PIS/COFINS, separando
  receitas/saídas, aquisições/custos/despesas e outras operações, com valor do
  item e bases de PIS e COFINS.

Funciona nos dois leiautes: os campos do 0000 são localizados **pelo nome**, já
que a posição muda entre o EFD ICMS/IPI e o EFD Contribuições.

### Pesquisa em qualquer bloco

O campo de busca aparece em **qualquer grade com registros** — não só nas de
documento. Em grades com **NUM_DOC** (ex.: C100) a busca foca o número do
documento; nas demais (ex.: **0200**, **H010**) pesquisa em **todas as colunas**,
útil para localizar um item, um produto ou um saldo entre milhares de linhas.

### Revisão de erros
O botão **Revisar ocorrências…** do Diagnóstico abre um **painel de resumo**,
que mostra também os casos marcados como *Está certo*: uma linha por
verificação, com quantos erros ela achou e o **atalho para a função que
corrige**. Verificação sem correção automática traz *Ver ocorrências*, que
abre a lista item a item para corrigir na grade.

As regras implementadas hoje:

1. **Número de campos divergente** — registros cujo número de campos destoa dos
   demais do **mesmo tipo** no próprio arquivo (detecta uma linha editada com um
   `|` a mais ou a menos). A referência é a maioria dos registros daquele tipo,
   não um leiaute fixo, o que evita falsos positivos por diferença de versão.
2. **C190 com CST x20/x70 e VL_RED_BC zerado** — registros C190 cujo CST indica
   redução de base de cálculo, mas com o valor da redução em branco/zero.
3. **C170 sem C190 compatível** — itens cuja combinação de CST_ICMS, CFOP e
   alíquota de ICMS não aparece em nenhum C190 do mesmo documento, ou seja, que
   ficaram de fora do analítico.
4. **0200 não utilizados / duplicados** — produtos cadastrados que nenhum outro
   registro referencia (as referências são coletadas de qualquer registro com
   COD_ITEM, não só C170/H010) e códigos de item repetidos no cadastro.
5. **TIPO_ITEM fora da tabela (0200)** — o campo só aceita 00 a 10 e 99. Num
   arquivo real vinha ali um "N" de nacional em 10.312 itens, e o PVA recusou
   a importação inteira.
6. **COD_GEN incoerente com o NCM (0200)** — o gênero são os dois primeiros
   dígitos do NCM; a regra aponta tanto o campo vazio quanto o que não bate
   com o capítulo.
7. **Chave duplicada no mesmo registro-pai** — dois registros irmãos com a
   mesma chave declarada no leiaute (no C190, CST + CFOP + alíquota). O PVA
   recusa; refazer o analítico do documento resolve.
8. **Data de saída fora do período** — C100 de saída cuja `DT_E_S` não está
   entre `DT_INI` e `DT_FIN` do arquivo. Só as saídas são cobradas: na
   entrada, documento anterior ao período é escrituração extemporânea
   legítima.
9. **CST 02 sem alíquota (C170, ICMS)** — desde 01/04/2023 o CST terminado
   em 02 é tributação monofásica de combustível e exige alíquota. Na prática
   quase sempre é o **CSOSN 102/202 do fornecedor do Simples** copiado na
   entrada; o PVA acusa do mesmo jeito.
10. **IND_EMIT de terceiro em documento de saída** — saída é documento
    próprio. Quando há chave de NF-e, o CNPJ dentro dela diz qual campo está
    errado: se a chave é do próprio contribuinte, o `IND_EMIT`; se é de
    outro, o documento é de entrada e o errado é o `IND_OPER`.
11. **M210/M610 com receita bruta divergente** — o `VL_REC_BRT` declarado na
    apuração tem de sair do somatório dos documentos. Corrige com *Recalcular
    bloco M*.
12. **M210/M610 com base de cálculo divergente** — idem para o `VL_BC_CONT`.
13. **M400/M800 sem lastro nos documentos** — receita isenta declarada num
    CST que nenhum documento usa. Para o PVA, o registro não deveria existir.
14. **Registro 0900 ausente fora do prazo** — escrituração sem o 0900 cujo
    prazo de entrega, na tabela da base de referência, já venceu.

A revisão **não substitui o PVA** — é uma triagem rápida antes dele.

Dê **duplo-clique** numa linha do relatório (ou use **Ir para o registro**) e o
editor abre o bloco, a sub-aba e a linha exata do registro com problema —
inclusive descendo até registros-filho como o C190 (dentro do C100). O
relatório fica aberto enquanto você navega. As regras estão centralizadas em
`sped_tables/dominio/revisao.py` (lista `REGRAS`) e novas verificações podem ser acrescentadas com
poucas linhas.

### Verificar CST por NCM — as duas tabelas de monofásico

O PVA distribui **duas** listas de produtos monofásicos, e a base de
referência guarda as duas:

| Tabela na base | Tabela do guia | O que traz |
|---|---|---|
| `PROD_MONO_ALIQ_UNID` | 4.3.11 | combustíveis, bebidas frias (alíquota por unidade) |
| `PROD_MONO_ALIQ_DIFER` | 4.3.10 | perfumaria, higiene pessoal, medicamentos, veículos, autopeças (Lei 10.147/2000) |

Não há pasta nem arquivo para apontar: as tabelas vêm da **base de
referência** (ver *Base de referência*, adiante): o consolidador as extrai
das pastas dos PVAs para `base/`, e o programa leva a base já compilada. Sem
as tabelas na base, a verificação diz que não
tem com o que comparar — sem a 4.3.10, produtos como o sabonete (NCM
`34011190`) passariam despercebidos enquanto o PVA os acusa.

### Corrigir CST de entrada pelo NCM (EFD Contribuições)

No diálogo **Ferramentas → PIS/COFINS → Conferir o CST de
PIS/COFINS pelo NCM…**, o botão **Corrigir entradas sem crédito** retira o crédito dos itens
de **entrada** cujo NCM não o admite — monofásicos e alíquota zero não geram
crédito na revenda.

A correção troca o CST pelo sugerido pela classificação do NCM e **zera base,
alíquota e valor**. Ela só age onde o crédito está de fato sendo tomado (CST
50-56 / 60-66): item que já está num CST sem crédito não é tocado, porque 70,
73 e 98 se distinguem pelo motivo da vedação e trocar um pelo outro sem saber
o motivo seria palpite.

**Saídas não são alteradas.** Lá o CST depende de o produto ser revenda ou
produção própria, e alíquota diferenciada (02/03) é legítima — corrigir em
massa erraria.

A mesma correção está disponível na rotina *CST incoerente com o NCM* do painel
de rotinas por regime, com a mesma implementação.

### Recalcular C190 com redução de base zerada (em massa)

**Ferramentas → ICMS → Recalcular totalizadores (C190)…**
refaz o analítico dos documentos em que algum C190 tem CST terminado em **20**
ou **70** e o `VL_RED_BC` em branco — erro que o PVA acusa. Só esses documentos
são tocados: refazer o analítico que já está certo seria substituir registro
sem motivo.

Nos CST terminados em **70** o ICMS foi cobrado por substituição tributária e
**não existe base de ICMS própria** de onde tirar a diferença. Quando o item
tem **base de PIS/COFINS**, ela é usada no lugar para achar a parcela reduzida
— o `VL_BC_ICMS` do C190 continua zero, como deve ser. Quando não há nenhuma
das duas bases, a redução fica em zero e o caso é apontado para conferência
manual, em vez de chutado.

O mesmo conserto é oferecido como botão dentro do **Diagnóstico**, junto do
grupo que o apontou.

### Redução de base do C190 pelos XMLs de compra

Na **entrada com CST 070** o ICMS veio por substituição e a empresa não
escritura base própria: a redução de base não sai do arquivo, e o
recálculo em massa a deixa zerada (o PVA acusa `MSG_CST_ICMS_RED_BC`).
A seção *Redução de base* da comparação com os XMLs lê os XMLs das compras, casa cada C170 com o item do XML pelo
número (conferindo o valor) e grava no C190 o que não foi tributado: a
operação menos a **base reduzida** do XML ou, quando a base vem zerada, a
operação × o **percentual de redução** (`pRedBC`). Serve o XML autorizado
do fornecedor (casado pela chave) e também o que o ERP exporta da entrada,
sem chave — casado pelo CNPJ do fornecedor e o valor do documento, só
quando um único C100 serve.

### Itens do 0200 sem referência

**Ferramentas → Cadastros → Remover produtos não vinculados (0200)…** aplica a regra do Guia
Prático: *"Não informar item, se não referenciado em pelo menos um dos demais
blocos."* Varre o arquivo inteiro atrás de cada código do cadastro, lista os que
ninguém cita e remove sob confirmação.

A varredura usa **duas estratégias**, conforme o registro:

- registro com leiaute mapeado é lido pelo **nome** do campo (`COD_ITEM`);
- registro que o programa ainda não mapeia — o **bloco K** inteiro, por
  exemplo — é varrido **por valor**: qualquer campo cujo conteúdo seja um
  código do 0200 conta como referência.

A segunda erra para mais, nunca para menos: preserva item que talvez não
precisasse ficar, mas jamais apaga item que está sendo usado. O painel mostra
de onde vieram as referências e quais registros caíram no modo conservador.

A lista traz código, descrição e quantos registros-filho o item tem;
**duplo-clique leva até o registro** e há exportação em CSV. A remoção apaga o
0200 e toda a sua subárvore (0205, 0206, 0220…), e **não há desfazer** — se
errar, feche o arquivo sem salvar.

### Preencher conta contábil (COD_CTA)

**Ferramentas → Cadastros → Preencher conta contábil…** resolve o erro
*"O campo é obrigatório para EFD ICMS/IPI com Perfil igual a 'A' ou 'B'"* no
**H010** — e em qualquer outro registro que tenha o campo.

O diálogo lista os tipos de registro que estão sem conta (ex.: `H010 — 9929 sem
conta`, `C170 — 2486 sem conta`) e preenche **um tipo por vez**, porque cada um
leva uma conta diferente: estoque no H010, custo no C170. A natureza da conta
(`COD_NAT_CC`) já vem sugerida conforme o registro — ativo para o inventário,
resultado para o item de nota.

Registros que **já têm** conta não são tocados.

Marcando *Cadastrar a conta no plano de contas*, o registro **0500** é criado
junto, na posição correta do bloco 0, com data de alteração igual ao início do
período. Isso importa: informar uma conta que não existe no plano de contas é
o próximo erro a aparecer. Se o arquivo já tiver 0500, as contas existentes
aparecem num seletor.

### Recalcular o bloco M (EFD Contribuições)

**Ferramentas → PIS/COFINS → Recalcular PIS/COFINS (bloco M)…** refaz a
apuração a partir dos documentos: as contribuições (M200/M210 e
M600/M610) pelas receitas tributadas de saída, e os **créditos** (M100/M105 e
M500/M505) pelas entradas — um grupo por alíquota, com a natureza da base
vinda do CFOP pela tabela 4.3.7 do PVA. O desconto vai até o limite do débito
do período; o que sobra fica como saldo.

Refazer o crédito importa porque corrigir CST ou alíquota das entradas muda a
base: o PVA confere os dois lados e recusa o M105 que não corresponda aos
documentos. Num arquivo real eram 8 erros, todos resolvidos pelo recálculo.

Quando a divisão do crédito não sai dos documentos, ele **não mexe** e diz o
motivo: incidência não exclusivamente não-cumulativa, ajustes de crédito
(M110/M115/M510/M515), crédito fora do bloco C (D101, F100…) ou tabela da base
ausente.

O crédito de **períodos anteriores** que o arquivo já desconta é mantido e
entra na conta antes do crédito do período.

O recálculo é **recusado, sem alterar nada**, quando a contribuição não sai só
das notas do C100: empresa nos dois regimes (COD_INC_TRIB 3), receita
tributada em outros registros (serviços no A170, transporte no D201, F100…)
ou ajustes no M210/M610. A mensagem diz qual foi o motivo.

O **regime** vem do **0110 (COD_INC_TRIB)**: no **cumulativo** a contribuição
vai para os campos *CUM* (COD_CONT 51) e não há crédito — M100/M105/M500/M505
não são usados nem criados; no **não-cumulativo** vai para os campos *NC*
(COD_CONT 01), com o crédito descontado até o limite do débito.

### Abrir no PVA depois de salvar

Ao salvar, a janela de confirmação oferece **Abrir no PVA e importar**: o
programa abre o PVA do leiaute (ou traz para a frente o que já estiver
aberto), manda o Ctrl+I que abre a importação e cola ali o caminho do arquivo
recém-salvo. Também está no botão **Abrir no PVA** da barra.

O PVA não recebe arquivo por linha de comando — o caminho usado é o acelerador
que ele mesmo declara no menu. Se alguma coisa sair do lugar (o PVA demorando
a abrir, outra janela roubando o foco, um diálogo aberto esperando resposta),
**nada é teclado às cegas**: o caminho fica na área de transferência e a
mensagem diz o que falta, que é Ctrl+I, Ctrl+V, Enter.

O programa espera o PVA **terminar de carregar** antes de mandar o atalho: a
janela principal aparece bem antes de aceitar teclas, e nesse intervalo o
atalho é simplesmente ignorado. Numa partida a frio medida aqui, a janela
apareceu em 4 s e o atalho só passou a valer aos 12 s — com a espera, a
importação abre na primeira tentativa, 14 s depois do clique.

Antes de abrir o PVA, o programa confere se o arquivo tem erro de estrutura
— o PVA recusa a importação inteira nesse caso, e o diagnóstico daqui já
conhece esses campos. Se tiver, ele avisa e oferece o diagnóstico em vez de
mandar um arquivo que voltaria com "Importação não realizada".

Se o PVA estiver com uma escrituração aberta, o *Importar* fica desabilitado:
o programa fecha a escrituração (Ctrl+F) e repete o atalho. Telas do próprio
PVA no meio do caminho — atualizar tabelas, transferência, mensagens — são
**esperadas**, não respondidas: o andamento diz o que ele está pedindo.

O ciclo vai até o fim: o programa confirma a importação — o PVA só pergunta
quando já tem a escrituração daquele CNPJ e período, que será
**substituída**; sendo nova, ele importa direto — e, terminada ela, a
**validação** — é o relatório de erros do PVA que interessa. Cada confirmação
é conferida pelo efeito (a tela de progresso correspondente tem de aparecer);
não aparecendo, a automação para e avisa o que falta fazer.

Medido aqui, do clique ao validador rodando: **19 segundos**.

### Nada é descartado nem lido como zero em silêncio

- **Linha fora do formato.** Linha sem o `|` inicial não é registro. Ela
  aparece no Diagnóstico, e salvar pergunta antes de gravar sem ela: até a
  0.55.0 ela sumia ao salvar. Linha sem o `|` final é lida inteira (antes,
  perdia o último campo; num 0200, o NCM) e também é apontada.
- **Depois do 9999.** A assinatura do arquivo já assinado é reconhecida; ela
  não vale para o arquivo alterado, e salvar a remove (o Diagnóstico avisa).
  Registros depois do encerramento perderam a nota de origem: o Diagnóstico
  manda exportar o arquivo de novo, e os cálculos que gravam, o que cria
  registro (linha nova, inventário, compras pelos XMLs) e o salvar se
  recusam (gravado, o arquivo pareceria inteiro ao reabrir). Apagados esses
  registros na grade, tudo volta.
- **Número inválido nos cálculos.** Recalcular C190, totais do C100, ICMS dos
  itens, bloco M, alíquotas de PIS/COFINS e C175 da NFC-e **recusam** quando
  algum campo de valor que eles leem não é número do SPED (`NULL`, `12a`,
  `1.234,5.6`). A mensagem diz o registro, o campo, o valor e a linha. Nada é
  alterado: antes, o lixo era lido como zero e o total saía gravado errado,
  com cara de certo.
- **Cadastro, acervo ou configuração ilegíveis.** O arquivo é guardado como
  `nome.corrompido-<data>` e você é avisado. Antes ele virava "vazio", e
  cadastrar uma empresa gravava por cima do cadastro inteiro.

### Segurança ao salvar

O arquivo só é substituído quando a gravação inteira deu certo: o conteúdo é
codificado na memória, escrito num temporário ao lado e renomeado por cima.
Falta de espaço em disco ou um caractere que não existe no padrão do SPED não
deixam mais o arquivo pela metade.

Caractere impossível de gravar (travessão, aspas curvas — normalmente texto
colado de outro programa) **não é trocado por outro em silêncio**: a gravação
é recusada dizendo a linha e o caractere, para você corrigir o campo.

### Diagnóstico (automático ao abrir)

Ao abrir um SPED, o programa passa o arquivo pelas camadas de verificação do
PVA e resume o resultado na faixa da tela das ferramentas: quantos erros o PVA
recusa, quantos casos há a conferir e os três achados principais. *Ver diagnóstico* mostra
os problemas **agrupados pelo módulo que os corrige** — cada linha tem o botão
que abre a função certa — e separados em dois níveis:

```
24405 erros em 3 grupos · 2 grupos para conferir

Erros
● Corrigir campos pelo leiaute             24313   [Abrir]
● Recalcular totalizadores (C190)             66   [Abrir]
● Correção manual na grade                    26   campo obrigatório em branco
Conferir
○ Preencher (COD_GEN) pelo NCM (0200)      12478   [Abrir]
○ Remover produtos não vinculados (0200)   10312   [Abrir]
```

**Erro** é o que o arquivo prova que está errado. **Conferir** é a suspeita que
pode estar certa: não impede a validação.

Abaixo, o detalhe por registro e campo, com o nível de cada linha. Duplo-clique
leva ao registro; quando há vários casos, ou o caso é a conferir, abre a lista
deles. Nela, escolha uma ou mais linhas e use **Está certo**: os casos a
conferir saem do Diagnóstico, junto dos iguais a eles. Em tributação, iguais
são os do mesmo produto com o mesmo CST, CFOP e alíquota, em qualquer nota e
mês. Em diferença de valor (o declarado contra o calculado), a resposta vale só
para aquele valor, naquela nota e item ou naquele registro e período. A
resposta fica no cadastro da empresa. No Quick Support, vale enquanto o arquivo
estiver aberto; com a empresa ainda fora do cadastro também, e cadastrá-la com
o arquivo aberto guarda as respostas. **Mostrar de novo**, embaixo no
Diagnóstico, desfaz as respostas da empresa. Erro não se aceita. Se o
arquivo estiver limpo, a faixa diz que as verificações automáticas não acharam
nada; se a conferência não rodou inteira (sem a base de referência, ou com o
leiaute fora dela), ela diz que foi parcial.

**O que ele verifica com fidelidade:** tudo o que o PVA declara no descritor —
quantidade de campos do registro, obrigatoriedade de campo, tipo, tamanho,
casas decimais, enumerações, tabelas externas, referências entre registros
(`COD_ITEM` → 0200, `COD_PART` → 0150, `UNID` → 0190, `COD_CTA` → 0500) e
bloco aberto sem encerramento. Tudo isso pela estrutura da **versão do
leiaute que o próprio arquivo declara** (`COD_VER` do 0000), não pela mais
recente: um arquivo de 2025 é conferido com o leiaute de 2025. Arquivo de
versão que a base não guarda recebe um **aviso** ("versão fora da base de
referência") e não é cobrado por estrutura de outra versão.

**As regras do guia prático, com as condições do PVA:** CFOP × operação,
combinação CST/CFOP/alíquota entre C170 e C190, somas do C190 e do C100
(e do D190/D100), VL_MERC, datas até o fim do período, CNPJ/CPF e chave da
NF-e (dígito e coerência com o documento), contagens do bloco 9, apuração do
E110/E116, inventário, VL_PIS/VL_COFINS e outras — ver *Regras do guia
prático* abaixo.

**O que ele ainda não reproduz:** o restante das regras compostas do PVA. O
painel diz **quantas** se aplicam ao arquivo e cita alguns nomes, para deixar
claro que validar no PVA continua necessário — o diagnóstico adianta
trabalho, não substitui o validador oficial. A conta, registro a registro,
está em [`docs/COBERTURA.md`](docs/COBERTURA.md).

### Regras do guia prático

Cada regra é o que o guia escreve por extenso ("a soma dos valores do campo
VL_ICMS dos registros analíticos (C190) deve ser igual ao valor informado
neste campo") **com a condição e a tolerância que o PVA aplica** — e que o
guia nem sempre diz:

| Regra | Condição do PVA que o guia não diz |
|---|---|
| Somas do ICMS/IPI (C190 × C170, C100 × C190, D100 × D190, E111, E116, H005) | tolerância de **R$ 0,50** |
| VL_MERC do C100 | só quando fica **abaixo** da soma dos itens; NF-e de emissão própria fora |
| Combinação C190 × C170 | só documento regular/extemporâneo; NF-e de emissão própria fora; NFC-e fora no sentido C190 → C170 |
| CFOP × entrada/saída | só documento regular/extemporâneo (COD_SIT 00/01) |
| VL_PIS/VL_COFINS = base × alíquota | tolerância de **R$ 0,99**, e é só advertência |

As condições saem das consultas SQL que o próprio PVA usa e as tolerâncias,
das constantes das classes dele. Cada regra foi passada nos arquivos reais
que o PVA validou: nenhuma acusa o que o PVA aceita. Estão na **Revisão de
erros** e no **Diagnóstico**, com o atalho para a função que corrige.

### Ajuda do guia prático (F1)

Passe o mouse no **cabeçalho de uma coluna**: a dica mostra o que o guia e o
PVA dizem daquele campo — descrição, tipo e tamanho, se é obrigatório, os
valores válidos com o significado de cada um, como preencher e como o
validador confere. **F1** na grade (ou *📖 Ajuda do registro* no menu de
contexto) abre a página do registro inteiro, rolada até a coluna em que
você está.

Os textos são dos guias oficiais — *Guia Prático EFD ICMS/IPI 3.2.4* e *EFD
Contribuições 1.35* —, extraídos para `base/guias/` e compilados na base de
referência. Saiu guia novo: `python -m consolidador guia ICMS|CONTRIB arquivo.pdf`
— que registra o guia no manifesto e **avança a versão da base**, como o
`extrair` — e gere o executável de novo (ou publique o pacote da base, ver
*Base de referência*).

### Crédito em CFOP que não dá direito (EFD Contribuições)

Entre as rotinas de conferência de PIS/COFINS há uma que usa a tabela 4.3.7
(`CFOP_CREDITO`, 89 CFOP de entrada que geram crédito): CST de
creditamento num CFOP fora dela é crédito indevido. Num arquivo real de
supermercado eram 20 ocorrências, todas em CFOP 1910 (bonificação, doação ou
brinde) e 1949 (outra entrada não especificada) — mercadoria que entrou sem
custo não gera crédito. A correção troca o CST e zera base, alíquota e valor.

### Como a validação acompanha o PVA

Cada PVA embarca um **descritor de validação** — um XML, dentro do próprio
`.jar`, com tipo, tamanho, casas decimais, obrigatoriedade, enumerações e
referências entre registros, por versão de leiaute. O consolidador extrai esse
descritor para a **base de referência** (só os fatos, em texto), e o programa
valida **na mesma granularidade**: por registro e campo, não por nome de
campo. Quem usa o programa **não precisa ter o PVA instalado** — e um PVA
antigo na máquina não muda o resultado.

Isso corrige um excesso e uma falta:

- **excesso** — o `CST_ICMS` do EFD Contribuições deixou de ser cobrado, porque
  aquele PVA não o valida (era falso positivo);
- **falta** — tipo e tamanho passaram a ser conferidos em todos os campos
  declarados (1.612 no ICMS/IPI, 1.191 no Contribuições), no lugar da
  heurística por prefixo `VL_`/`ALIQ_`.

As regras compostas do PVA (`REGRA_CST_ICMS_CAMPOS_ICMS_C170` e afins) são
implementadas em Java. O programa reproduz as que o guia escreve por extenso
e cuja condição o PVA deixa legível (as consultas SQL do descritor); as
outras ele reconhece que existem e lista, sem adivinhar o conteúdo —
adivinhar produziria divergência silenciosa com o validador oficial.

Os nomes de campo do descritor nem sempre são os do guia (`ENDERECO` no
lugar de `END`, `VL_OPER` no de `VL_OPR`): o programa os alinha **pela
posição** no registro, e um teste confere que o leiaute dele tem a mesma
estrutura do descritor da base.

### Validação contra as tabelas oficiais

O **Diagnóstico** (e a tela *Corrigir campos pelo leiaute*, aberta por ele) usa
**as mesmas tabelas que o fisco aplica** — as dos programas validadores do EFD
ICMS/IPI e do EFD Contribuições, guardadas na base de referência. Assim a
lista de códigos válidos acompanha a atualização do PVA quando se importa uma
base mais nova, sem depender de o programa ser atualizado.

Campos cobertos hoje: `CFOP`, `CST_ICMS`, `CST_IPI`, `CST_PIS`, `CST_COFINS`,
`COD_MOD`, `COD_SIT`, `IND_EMIT`, `COD_MUN`, `COD_PAIS`, `CEST`, `COD_GEN`,
`TP_CT-e`, `COD_AJ_APUR`, `COD_REC`, `COD_INF_ADIC` (ICMS/IPI) e `NAT_BC_CRED`,
`COD_CRED`, `COD_AJ`, `IND_NAT_PROC` (Contribuições) — 16 e 12 domínios,
respectivamente, lidos de 267 tabelas.

O diálogo diz **de onde veio** cada verificação: a versão da base de
referência, quais campos foram validados por tabela oficial e quais tabelas
não foram encontradas. Sem a base (executável danificado) ou com a versão do
arquivo fora dela, valem as regras embutidas e o programa avisa.

Três cuidados embutidos: a **vigência** de cada código é respeitada (a tabela
única de CST do ICMS foi revogada em 2012 — hoje é origem + situação); os
códigos de **ajuste são estaduais**, e a UF sai do próprio 0000; e **zero à
esquerda sobrando não é erro** (`COD_PAIS 01058` é o `1058` da tabela), embora
código só de zeros seja tratado como campo vazio.

### Corrigir campos pelo leiaute

Aberta pelo **Diagnóstico**, na linha *Corrigir campos pelo leiaute*, confere **todo o
arquivo** contra o domínio de cada campo — NCM com 8 dígitos, CEST com 7, CFOP
com 4 começando por 1/2/3/5/6/7, CST de PIS e COFINS na tabela oficial, datas
que existem de verdade, campos de valor no formato numérico do SPED, e assim por
diante. A regra vale por **nome de campo**, então alcança qualquer registro que
o possua.

O resultado vem separado em duas naturezas:

- **Com conserto automático** — o valor está certo mas perdeu o zero à esquerda
  (CEST com 6 dígitos, NCM com 7, `TIPO_ITEM` com 1) ou é texto de vazio
  (`NULL`, `None`, `#N/A`, `#REF!`) em **qualquer** campo, inclusive nos de
  texto livre, como a descrição. O botão **Normalizar** corrige todos de uma vez, e a
  sugestão só existe quando falta **exatamente um** dígito — repor dois zeros
  seria inventar.
- **Exigem correção manual** — CST do ICMS incompleto, CFOP inexistente, data
  impossível. Esses ficam na lista, e o **duplo-clique leva até o registro**
  para você corrigir na grade.

Os dois filtros do topo (natureza e campo) servem para triagem em arquivo
grande. Num SPED real de 28.475 registros a varredura levou 0,11 s e encontrou
24.751 campos fora do domínio, 14.253 deles corrigidos num clique.

O diagnóstico procura ser específico. O erro mais comum no `CST_ICMS`, por
exemplo, não é lixo: é o **CSOSN do fornecedor do Simples** (`101`, `201`)
copiado sem o dígito de origem. O programa diz isso em vez de apenas "valor
inválido" — mas não sugere a correção, porque a origem da mercadoria é
informação fiscal, não formatação.

### Preencher COD_GEN pelo NCM (0200)

**Ferramentas → Cadastros → Preencher (COD_GEN) pelo NCM (0200)…** preenche o
gênero do item a partir do próprio NCM — são os **dois primeiros dígitos**
(Tabela 4.2.1). Como é derivável, não depende de a planilha trazer a coluna, e
não erra o zero à esquerda: o NCM é normalizado antes do corte.

Isso importa mais do que parece. Calcular `LEFT(NCM;2)` numa planilha cuja
célula de NCM é **numérica** devolve `40` para o NCM `04012010` — borracha no
lugar de laticínios. Num arquivo real seriam 593 itens com gênero errado, todos
com código existente, portanto sem erro visível. (Se preferir manter a coluna na
planilha, use `=LEFT(TEXT(NCM;"00000000");2)`.)

O diálogo mostra quantos itens estão sem COD_GEN e quantos têm outro valor,
com exemplos, antes de gravar. Itens sem NCM de 8 dígitos ficam de fora: não há
capítulo de onde tirar o gênero.

### Modo Relatório (comparação com o banco)
A aba **📊 Modo Relatório** mostra os itens do arquivo numa **tabela achatada**.
Um seletor de **Fonte** escolhe o registro de origem, porque nem todo documento
tem detalhamento por item:

- **Itens (C170)** — uma linha por item, com dados do documento (C100) e do
  produto (0200): tipo, data, nota, item, código/descrição/NCM do produto,
  quantidades e valores, CFOP, ICMS, ICMS-ST, PIS, COFINS e IPI.
- **PIS/COFINS consolidado (C175)** — para documentos sem C170, como a **NFC-e
  (modelo 65)**: CFOP, valor da operação/desconto e os campos de PIS e COFINS.
- **ICMS consolidado (C190)** — também típico de **NFC-e (modelo 65)** e outros
  consolidados: CST, CFOP, alíquota, base e valor de ICMS, ICMS-ST, redução de
  base, IPI e código de observação.

Ao trocar a fonte, apenas os filtros aplicáveis ficam ativos. Todos os campos de
filtro aceitam **vários valores separados por ponto e vírgula** (`;`) — por
exemplo, CFOP `1101;1102`, CST `000;020;060` ou Alíq. PIS `1,65;0,65`. Usa-se
`;` (e não vírgula) para não conflitar com a vírgula decimal das alíquotas; o
filtro de NCM aceita vários prefixos (ex.: `02;2202`).

A tabela do relatório é **editável**: as colunas próprias do registro-fonte
(C170/C175/C190) podem ser alteradas diretamente — como uma *query* editável —,
gravando no registro correspondente do SPED (é preciso salvar o arquivo para
persistir). As colunas derivadas (produto, dados da nota, valores calculados)
aparecem em cinza e são somente-leitura. Há atalhos no estilo do Excel:
**Ctrl+D** preenche as células selecionadas para baixo (com o valor da primeira
linha da seleção) e **Ctrl+R** preenche para a direita.

O painel de **Filtros** reproduz os do script SQL (data inicial/final, tipo de
movimento, modelo, nº da nota, código do produto, nº do item, NCM por prefixo,
CFOP, CST de ICMS/PIS/COFINS/IPI e alíquotas de PIS/COFINS — todos aceitando
listas separadas por **ponto e vírgula**). Clique em **Gerar relatório** para aplicar os filtros
e **Exportar CSV** para salvar o resultado (separador `;`, latin-1), que pode ser
confrontado com a saída do mesmo relatório no banco.

### Importar inventário (bloco H)

**Ferramentas → Inventário → Importar o inventário (bloco H)…** lê o estoque
do **sistema da empresa** numa data, ou
uma planilha **XLSX** ou **CSV** com o inventário, e gera os registros do bloco H:
**H001** (com movimento), **H005** (data, motivo e valor total), um **H010** por
item — com unidade, quantidade, valor unitário, valor total, indicador de
propriedade e, quando informados, participante, complemento, conta contábil e
valor para IR — e o **H990** de encerramento.

**Do sistema (Companion e Full).** Informe a data e clique em *Ler do
sistema…*. Nada é gravado ainda: a tela mostra quantos itens têm saldo e o
que conferir, e *Importar inventário* grava. Data futura é recusada, e mudar
a data depois de ler pede uma leitura nova. No **E-Trade**, a posição de uma
data passada é a de hoje com os movimentos posteriores desfeitos:

- o valor é o **custo de hoje** (tabela *Custo1*), não o da data;
- item inativo hoje que tinha saldo na data fica de fora, como no relatório
  do E-Trade, e a prévia diz quantos são: desmarque *Não incluir produtos
  inativos* para incluí-los;
- item com saldo zero ou negativo fica de fora, e a prévia os conta;
- item sem custo entra com valor zero, também contado.

**Atualizar o cadastro dos itens que já existem.** Marcando a opção, a planilha
também corrige o **0200** dos itens já cadastrados, e não só cria os ausentes —
é o caminho para quando o cadastro do arquivo é que está errado (NCM sem o zero
à esquerda, CEST faltando, descrição velha).

A correção **não é cega**: antes de gravar qualquer coisa, o programa mostra
campo a campo quantos valores mudariam, com exemplos, e você marca só o que deve
ser aplicado. Campo cujo valor novo está **fora da tabela oficial** nasce
desmarcado — vale a pena: num arquivo real, a mesma planilha que corrigia 447
NCM truncados traria `TIPO_ITEM` = `N`, que não existe na tabela, para 1.273
itens que estavam certos. Quando a planilha **zeraria a alíquota de ICMS**, o
aviso é separado, porque isso é mudança de tributação e não de cadastro.

Coluna não mapeada e célula vazia **nunca apagam** o que já está no cadastro.

**Planilha avulsa: código, quantidade e valor bastam.** A unidade do H010
sai do **0200** do arquivo. O item que ainda não está no 0200 precisa de
descrição e unidade para ser cadastrado: o que a planilha não trouxer vem
do **cadastro de produtos do ERP** da empresa (Companion e Full). Sem conexão de ERP e com o
**E-Trade** instalado no computador, o programa se liga a ele sozinho:
servidor, usuário e senha saem do `C:\Etrade\ArqID.txt`. Item que nem a planilha nem o ERP descrevem recusa a
importação inteira, com a linha e o que falta: o 0200 em branco seria
recusado pelo PVA.

**Número que não é número recusa a importação.** Quantidade, valores e
alíquota com `abc`, `1.2.3` ou `NULL` não viram zero: a importação inteira é
recusada antes de mexer no arquivo, e a mensagem diz a **linha da planilha** e
a coluna de cada célula. Até a 0.56.0 o item entrava no inventário com
quantidade zerada.

A primeira linha da planilha deve ser o **cabeçalho**. As colunas são
reconhecidas automaticamente pelo nome (por exemplo *Código do Produto*,
*Descrição*, *Unidade*, *Quantidade*, *Valor Unitário*, *NCM*, *Conta Contábil*)
e o **mapeamento pode ser ajustado manualmente**, de modo que qualquer layout de
planilha funciona. Só *código*, *unidade* e *quantidade* são obrigatórios; o
valor total é calculado (quantidade × valor unitário) quando não vier na
planilha.

**Comparar sem alterar:** o botão *Comparar com inventário atual* confronta o
**H010 já escriturado** com a planilha por **código e quantidade**, sem modificar
o arquivo — útil para conferir a contagem física contra o que foi escriturado.
O resultado separa os itens que conferem, os de quantidade divergente (com a
diferença), os que só existem no SPED e os que só existem na planilha, além das
somas dos dois lados, e pode ser exportado em CSV.

**Coerência com o cadastro 0200:** antes de gravar, o botão *Conferir com o 0200*
informa quantos itens já estão cadastrados, quantos serão criados, códigos
repetidos na planilha e divergências de descrição/unidade/NCM frente ao cadastro
atual. Na importação, os itens ausentes do **0200** são cadastrados (com
descrição, unidade, tipo e NCM da planilha) e os existentes **não são
duplicados**; unidades ainda não declaradas geram registros **0190**.

### Verificar CST por NCM (tabelas da RFB)
**Ferramentas → PIS/COFINS → Conferir o CST de PIS/COFINS pelo NCM…**
classifica cada item **C170** pelo NCM e aponta CST de PIS/COFINS incoerentes,
separando entradas e saídas. A classificação usa as tabelas oficiais do
EFD-Contribuições: **produtos de alíquota zero** (CST 06) e **monofásicos**.

As tabelas vêm da **base de referência** (ver adiante): não há pasta nem
arquivo para configurar, e o diálogo mostra a versão de cada tabela usada.
A verificação respeita a **vigência** (DT_INI/DT_FIM) na data de referência —
por padrão a DT_FIN do arquivo — e as exceções (NCM_EX); o **gênero** do item
vem dos dois primeiros dígitos do NCM.

**Tabela NCM Vigente (Siscomex).** Antes dava para apontar a planilha XLSX
nesta tela; agora ela entra na base, entregue ao consolidador
(`python -m consolidador extrair --ncm planilha.xlsx`). **A base entregue com
esta versão (`2026.12.1`) foi extraída sem ela**, então a conferência de NCM
vigente está **desligada** até alguém extrair de novo com `--ncm` e publicar
a base.

Exemplos de achados típicos: entrada de produto **monofásico** (bebidas) com CST
50 — crédito indevido, quando o correto seria 73/98 — ou produto de **alíquota
zero** escriturado como tributado. O resultado é navegável (duplo clique leva ao
registro) e exportável em CSV. Como o **C175** (NFC-e consolidada) não traz o
item/NCM, a verificação por NCM cobre os **C170** (entradas e saídas detalhadas).

### Fechar a escrituração

O botão **Fechar arquivo**, na barra, encerra a escrituração aberta e volta à
tela inicial. Se houver alterações não salvas, ele pergunta antes: **Salvar**,
**Descartar** ou **Cancelar**. Cancelar — ou fechar o diálogo de *Salvar como*
que aparece depois de escolher salvar — mantém o arquivo aberto, sem perder
nada. A mesma pergunta é feita ao sair do programa.

### Tela inicial

Sem nenhum arquivo aberto, a janela mostra uma **tela inicial** em vez das abas
de modo vazias:

- **Continuar** — abre o último período arquivado, com empresa e mês no rótulo;
- **Arrastar e soltar** — largue um `.txt` de SPED na janela para abrir;
- **Matriz empresa × período** (últimos 8 meses) — `●●` os dois leiautes
  arquivados, `●` só um, `—` nenhum; duplo clique abre o período;
- **Pendências** — empresa com arquivo mas sem cadastro (as rotinas por regime
  não rodam para ela) e cadastro que nunca recebeu arquivo;
- **Atalhos** — Empresas, Correlações de CFOP e tema.

> A matriz diz o que está **arquivado neste sistema**, não o que foi entregue
> ao Fisco: um período pode ter sido transmitido sem nunca ter sido aberto aqui.

A janela abre grande e centralizada; se a resolução for pequena, abre
**maximizada** e a interface passa à **densidade compacta**, com fonte e
espaçamentos menores para caber mais colunas na grade.

### Empresas, histórico e memória persistente

O botão **Empresas**, na barra principal, funciona como um **interruptor**:
clique e o editor dá lugar ao painel de empresas; clique de novo e você volta
de onde parou. Enquanto o painel está aberto, o botão fica com **moldura na cor
do acento**. O painel ocupa a janela inteira — lista de empresas à esquerda,
cadastro e histórico à direita — e funciona **sem nenhum arquivo aberto**, para
você cadastrar a empresa antes de importar o primeiro SPED (*Nova empresa…*,
pelo CNPJ). A lista reúne as empresas de `empresas.json` com as que já têm
arquivo no histórico.

**Memória persistente:** ao **abrir** e ao **salvar**, o programa guarda uma
cópia do arquivo em

```
arquivos/<CNPJ>/<LEIAUTE>_<AAAAMM>/v0001.txt, v0002.txt…
```

É a mesma ideia do banco interno do PVA, adaptada a um editor que trabalha o
texto direto: **todas as versões de cada empresa, leiaute e período** — cada
importação (como uma nova exportação do ERP) e cada salvamento feito aqui.
Conteúdo igual não vira versão nova. O painel *Histórico de arquivos* lista os
períodos daquela empresa — duplo clique **abre a versão mais recente**, não o
arquivo de origem, que pode ter sido movido ou apagado.

#### Versões do arquivo

Toda correção apaga o erro original; se ela causar outro erro, as versões
dizem o que havia antes e permitem voltar. *Ferramentas → Arquivo → Versões do arquivo…*
mostra as versões do período aberto, e com ela dá para:

- **ver as alterações** de um salvamento: o que mudou desde a versão de que
  ele partiu, agrupado por registro e campo, com a linha e os valores de
  antes e de depois;
- **comparar** duas versões quaisquer (selecione as duas);
- **restaurar** uma versão: ela volta ao editor como alteração pendente, e
  salvar grava no arquivo de sempre — a versão que estava antes continua
  guardada;
- **marcar a versão validada no PVA** (por enquanto, à mão).

**Limpeza.** Arquivo grande com muitos salvamentos pesa com o tempo, como o
banco do PVA. *Configurações → Limpar versões antigas…* apaga, só nos
períodos com versão validada, o arquivo dos salvamentos intermediários; as
alterações deles ficam no histórico. A primeira importação, as exportações do
ERP, as versões validadas e a mais recente nunca saem. Antes de apagar, a
tela diz quantos arquivos e quantos MB serão liberados.

> **Fluxo com o PVA:** ao salvar, o aviso lembra de validar o arquivo no PVA e
> **reabrir aqui a versão validada**. Se o PVA regravar alguma coisa, a cópia
> interna só passa a refletir o arquivo definitivo depois que você reabri-lo no
> sistema.

A pasta `arquivos/` fica fora do controle de versão — são arquivos fiscais de
clientes.

### Configuração por empresa e rotinas de correção

**Ferramentas → Empresa → Empresa/Regime…** abre o cadastro da empresa do
arquivo (identificada pelo **CNPJ do registro 0000**) e as rotinas que
dependem dele — nos dois leiautes.

O cadastro guarda o que o arquivo não diz: **regime federal** (Simples
Nacional, Lucro Presumido, Lucro Real), **regime de PIS/COFINS** (cumulativo,
não-cumulativo ou ambos), atividade, as alíquotas de saída e de crédito e o CST
a gravar quando um crédito indevido é retirado. Uma empresa ainda não cadastrada
vem pré-preenchida com o nome, a UF e o regime do registro **0110** — confira
antes de gravar. Os dados ficam em `empresas.json`, na pasta de dados (ver 3A).

O cadastro também decide duas coisas do **ICMS**:

- **Código de receita do E116** — um seletor com a tabela de receitas da UF
  tirada do PVA (para supermercado em MG, *1206 – ICMS COMÉRCIO - OUTROS*).
- **Entradas do Simples** — o fornecedor do Simples emite com **CSOSN**
  (101, 102, 202…) e o ERP o copia para o CST do item; o PVA lê `102` como
  monofásico de combustível e o recusa sem alíquota. Com a caixa marcada, a
  rotina troca o CSOSN pelo CST que a empresa escritura: a **tabela CSOSN →
  situação** (padrão 101/102 → 00, 103 → 40, 201/202 → 10, 203 → 30,
  300/400 → 41, 500 → 60, 900 → 90, editável como `102=00, 202=10`), a
  **origem** (padrão 0) e a situação da **compra com ST** (CFOP 1403/2403,
  padrão 60). CST que já é válido — o x10 ou x70 que a nota de compra
  trouxer — não é tocado.

Quando o **0110 do arquivo contraria o cadastro**, o diálogo avisa: é a
escrituração discordando do que a empresa declara ser, e vale conferir qual dos
dois está errado antes de rodar qualquer rotina.

As rotinas desta versão:

| Rotina | O que aponta | Corrige? |
|---|---|---|
| Alíquota de saída fora do regime | Itens de saída com CST 01 fora da alíquota do regime | Sim — aplica a alíquota e recalcula o valor |
| Crédito indevido na entrada | Entradas com CST de crédito (50-56, 60-66) e valor lançado, em empresa **cumulativa** | Sim — zera base/alíquota/valor e troca o CST |
| Alíquota de crédito fora do regime | Entradas do não-cumulativo com alíquota de crédito errada | Sim — aplica a alíquota de crédito |
| Valor lançado em CST sem direito a crédito | Entradas em CST sem crédito com base ou valor lançados | Sim — zera base/alíquota/valor |
| CST incoerente com o NCM | Monofásico / alíquota zero, pelas tabelas da RFB | Nas **entradas** que tomam crédito, sim; nas saídas, não — lá o CST depende de o produto ser revenda |
| Crédito em CFOP que não dá direito | CST de crédito em CFOP fora da tabela 4.3.7 do PVA | Sim — troca o CST e zera o crédito |
| CSOSN do Simples no CST do ICMS (os dois leiautes) | Entradas com CSOSN no `CST_ICMS` (C170 e, no ICMS/IPI, C190) | Sim, pelo cadastro — o C190 acompanha, e dois que passem a ter a mesma chave são somados |
| Natureza da receita fora da tabela do CST | M410/M810 com código que não existe na tabela do CST do M400/M800 | Bebida fria vendida por empresa de **comércio** com CST 06 → **918** (Lei 13.097/2015), somando na linha que já existir; o resto é apontado para conferir o CST no ERP/PDV |
| CST de PIS/COFINS em branco (entradas) | C170 de entrada sem `CST_PIS`/`CST_COFINS` | Sim — pelo regime, CFOP e NCM: cumulativo → CST sem crédito do cadastro; não-cumulativo → 73 (NCM monofásico/alíquota zero), CST sem crédito (CFOP fora da 4.3.7) ou 50 com base `VL_ITEM − VL_DESC − VL_ICMS` e a alíquota de crédito; dois regimes só aponta |
| Código de receita em branco | E116 (ICMS) e M205/M605 (PIS/COFINS) sem `COD_REC` | Sim — E116 pelo cadastro; M205/M605 pelo campo do M200/M600 (08: 6912-01/5856-01; 12: 8109-02/2172-01) |

**Toda rotina roda primeiro em conferência.** O relatório é navegável (duplo
clique vai ao registro) e exportável em CSV; a correção só é aplicada depois de
confirmar, informando **quantos registros serão alterados**, e atua exatamente
sobre as ocorrências que você viu — nunca sobre um segundo diagnóstico. O
arquivo continua não salvo até você usar *Salvar como*.

> **Atenção ao regime "ambos":** quando a empresa tem receita nos dois regimes,
> as rotinas de alíquota se abstêm — 0,65/3,00 e 1,65/7,60 podem estar ambas
> corretas no mesmo arquivo, e apontar qualquer uma delas seria falso positivo.
> Pelo mesmo motivo, só o **CST 01** tem alíquota conferida: o 02 é justamente
> "alíquota diferenciada" e o 03 é por quantidade.

### Barra de título própria

A janela principal usa uma barra de título própria, no estilo do tema,
mostrando **empresa · período · leiaute · arquivo** e um indicador visível de
**alterações não salvas**.

A janela **continua nativa**: em vez de `FramelessWindowHint` — que faria o
Windows deixar de tratá-la como janela —, o programa intercepta três mensagens
(`WM_NCCALCSIZE`, `WM_NCHITTEST`, `WM_GETMINMAXINFO`). Com isso **Aero Snap**,
redimensionar pelas bordas, duplo clique para maximizar, menu de sistema e
sombra continuam funcionando, o que importa num editor quase sempre aberto ao
lado do PVA. A margem usada ao maximizar acompanha o **DPI do monitor**, para
o conteúdo não transbordar em telas com escala acima de 100%.

As **subjanelas têm a mesma barra** — ferramentas, avisos de resultado e
caixas de pergunta —, com o título da janela e os botões que ela tem (caixa
de mensagem só fecha). Ficam com a barra do Windows as esperas com
*Cancelar* e os seletores de arquivo. Fora do Windows, ou se a preparação
falhar, a barra nativa é usada e o programa avisa na barra de status. Para
forçá-la:

```bash
set SPED_TABLES_BARRA_NATIVA=1
python sped_editor.py
```

### Tema claro e escuro

A interface tem paleta própria, com **tema claro e escuro**. O botão à direita
da barra de ferramentas alterna entre os dois — o rótulo anuncia o destino
(*Tema escuro* quando você está no claro) — e a escolha é **gravada entre
sessões**, por máquina.

O acento é o **vinho** (`#7D0E0E`) da assinatura visual compartilhada pelas
ferramentas da família. As cores de significado são separadas do acento —
verde para "confere", âmbar para "atenção", vermelho para "divergência", azul
para a coluna **REG** (a chave estrutural) —, de modo que a cor de ação nunca se
confunde com a cor de estado; o erro vem sempre com texto, nunca só pela cor.
O foco do teclado tem borda própria de 2 px em todo campo, botão e grade, e a
célula selecionada ganha uma linha de acento além do fundo suave. No tema
escuro as cores não são invertidas automaticamente: sobem de saturação para
continuar legíveis sobre fundo escuro.

A paleta e a folha de estilo ficam em **`sped_tables/interface/tema.py`**; os ícones do "✓" e da seta
dos combos são desenhados em tempo de execução na cor da paleta ativa
(**`interface/icones.py`**), porque o Qt Style Sheets não aceita imagem embutida.

### Base de referência

Tudo o que o programa sabe do SPED fora do próprio código — a estrutura do
leiaute de cada versão, as tabelas oficiais (CST, CFOP, códigos de ajuste e de
receita por UF, naturezas da receita, monofásicos e alíquota zero…) e os
guias práticos — vem de uma **base de referência**, compilada quando o
programa é gerado e **embutida no executável**. O PVA instalado na máquina
**não é lido** para validar, diagnosticar nem corrigir: com PVA antigo, ou sem
PVA nenhum, a pré-validação dá o mesmo resultado. A instalação só é usada pelo
**Abrir no PVA**.

- **Ver a versão em uso.** *Configurações → Base de
  referência…* mostra a versão (`AAAA.MM.n`), a data, de onde ela veio
  (embutida no executável ou importada), os leiautes com as versões de cada
  um que ela guarda (hoje ICMS/IPI 015 a 020 e Contribuições 006) e a
  impressão digital (SHA-256).
- **Atualizar sem trocar de programa.** Quando o PVA muda, quem compila o
  programa refaz a base e publica um pacote `base_referencia-AAAA.MM.n.zip`.
  Na mesma tela, *Importar base mais nova…* abre o pacote e mostra versão,
  data e impressão digital — compare com a publicada — antes de importar. O
  programa **recusa, dizendo o motivo**, o pacote cuja impressão digital não
  confere com a do manifesto (adulterado ou corrompido), o que é igual ou mais
  antigo que a base em uso e o feito para um programa mais novo ("atualize o
  programa"). Vale a mais nova entre a embutida e a importada; a importada
  fica na pasta de dados e já vale no próximo diagnóstico.
- **Cada arquivo, pela sua versão.** O `COD_VER` do 0000 escolhe a estrutura
  do leiaute. A base guarda as versões com vigência nos últimos 5 anos mais
  a atual; arquivo de versão mais antiga é avisado como "fora da base" e as
  verificações que dependem do leiaute se abstêm.
- **Se a base faltar** (executável danificado), o programa abre e avisa; as
  verificações que dependem do leiaute e das tabelas oficiais ficam
  desligadas, e o Diagnóstico diz isso em vez de dizer "nenhum problema".
- **Para quem compila o programa.** O pacote `consolidador/` roda na
  máquina de quem gera o executável (nunca na de quem o usa):
  `python -m consolidador extrair` lê os PVAs instalados nela (e, com `--ncm`, a
  planilha de NCM vigente do Siscomex — a base `2026.12.1` foi extraída sem
  ela) e regrava as fontes em `base/`, em texto, para revisar com
  `git diff base/`; `guia` extrai um guia prático de um PDF e avança a
  versão da base no manifesto (sem isso o pacote sairia com o mesmo número
  de uma base diferente); `compilar` gera o banco; `publicar` gera o pacote
  para importação. O `ferramentas/gerar_executavel.py` compila a base antes do
  PyInstaller.

### Pasta dos PVAs

Só o **Abrir no PVA** precisa saber onde os PVAs estão instalados — as
verificações não leem a instalação (ver *Base de referência*). O programa
procura sozinho na pasta padrão da Receita
(`C:\Arquivos de Programas RFB\Programas SPED`) e nas de *Arquivos de
Programas*. Se a instalação estiver noutro lugar, aponte em **Configurações →
Pasta dos validadores (Abrir no PVA)…** — a pasta certa é a
que contém `Fiscal` e/ou `EFD-Contribuicoes`. A escolha fica gravada; para
voltar à detecção automática, escolha a pasta padrão de novo.

### Quando algo dá errado

Um erro que o programa não esperava **não fecha a janela**. Ele é gravado
num registro, e uma caixa diz o que aconteceu e onde ficou o registro. Se
havia alteração não salva, uma **cópia de emergência** do arquivo é gravada
antes, na pasta `recuperacao` (ver 3A) — nunca por cima do seu arquivo.

Ao pedir ajuda, mande o arquivo `logs\sped_tables.log`: ele tem o rastro
completo do erro.

## 3A. Onde ficam os dados

Rodando **do código-fonte**, cadastro, configurações e cópias dos SPED ficam
na pasta do projeto. No **executável instalado**, vão para
`%APPDATA%\SPED Tables` (a pasta que o instalador gravou em
`instalacao.json`); no **portátil**, para a pasta `dados` ao lado do
executável — ou para `%APPDATA%\SPED Tables`, se a pasta do executável não
aceitar gravação ou se ali já estiverem os dados de antes.

| Na pasta de dados | O que é |
|---|---|
| `empresas.json` | Cadastro das empresas (regime, alíquotas). |
| `correlacoes_cfop.json` | Correlações de CFOP saída → entrada. |
| `configuracao.json` | A pasta dos PVAs escolhida (para o *Abrir no PVA*) e as preferências. |
| `base_referencia.db` | A base de referência importada, quando houver (vale se for mais nova que a do executável). |
| `arquivos\` | O acervo: as versões de cada SPED por empresa e período. |
| `logs\` | Registro de erros (`sped_tables.log`) e de quedas nativas. |
| `recuperacao\` | Cópias de emergência gravadas quando um erro acontece. |

Nada disso vai para o repositório (`.gitignore`): são dados de clientes.

Na **primeira execução** do executável, o programa cria essa pasta, copia
para lá os padrões que vieram no pacote (sem sobrescrever nada que já seja
seu) e oferece criar um **atalho na área de trabalho**.

Para conferir se o executável está inteiro — tradução, ícone, pasta de
dados, base de referência, registro de erros —, rode
`"SPED Tables.exe" --autoteste relatorio.json` (com um SPED no fim, testa
também abrir e salvar). Ele trabalha numa pasta temporária, sem tocar no
seu cadastro, e grava o resultado no `relatorio.json`.

Duas variáveis de ambiente mudam os caminhos:

| Variável | Efeito |
|---|---|
| `SPED_TABLES_DADOS` | Usa outra pasta de dados (um disco de rede, por exemplo). |
| `SPED_TABLES_PVA` | Força a raiz das instalações dos PVAs (só o *Abrir no PVA* a usa). |
| `SPED_TABLES_BARRA_NATIVA=1` | Usa a barra de título do Windows. |

## 4. Estrutura do projeto

O programa é o pacote `sped_tables/`, organizado em camadas — a explicação
completa está em [docs/ARQUITETURA.md](docs/ARQUITETURA.md).

| Caminho | Conteúdo |
|---|---|
| `sped_editor.py` | Lançador: `python sped_editor.py [arquivo.txt]`. |
| `sped_tables/dominio/` | O documento SPED e as regras fiscais (sem tela, sem disco, sem PVA). |
| `sped_tables/aplicacao/` | Casos de uso: o arquivo aberto (abrir/salvar/fechar), mandar ao PVA, a montagem. |
| `sped_tables/infra/` | Configuração, pasta de dados, base de referência e suas tabelas, automação do PVA, acervo, registro de falhas. |
| `sped_tables/interface/` | A aplicação PyQt6: janela, tabela de ações, controladores, grades, diálogos, tema. |
| `consolidador/` | `python -m consolidador extrair\|guia\|compilar\|publicar`: lê os PVAs e os guias na máquina de **quem compila** e regrava `base/`. O `sped_tables` não o importa. |
| `base/` | As fontes da base de referência, em texto e versionadas: manifesto, leiaute por versão, tabelas oficiais, guias práticos e, quando extraído com `--ncm`, o NCM vigente (a `2026.12.1` não o traz). |
| `recursos/base_referencia.db` | A base compilada de `base/` (o programa a recompila sozinho; não vai para o git); vai junto no executável. |
| `tests/` | Suíte automática (ver [docs/TESTES.md](docs/TESTES.md)). |
| `SPED Tables.spec` | Empacotamento (PyInstaller, arquivo único). |
| `icon.ico`, `correlacoes_cfop.json` | Recursos que vão junto no executável. |
| `ferramentas/` | `gerar_executavel.py` (executável, com a base compilada), `cobertura_guias.py` (gera o `docs/COBERTURA.md`), `validar_no_pva.py` (roteiro 2.1 no PVA de ensaio). |
| `docs/COBERTURA.md` | Quanto das validações do guia e do PVA o programa reproduz, por registro. |
| `docs/ARQUITETURA.md` | Como o código se organiza e onde entra o que é novo. |
| `docs/ROADMAP.md` | Canais de versão, critério de aceite e o caminho até a 1.0.0. |
| `docs/TESTES.md` | A suíte automática e o roteiro manual (PVA, executável). |
| `CHANGELOG.md` | Histórico de versões (Keep a Changelog). |
| `CLAUDE.md` | Convenções do projeto para desenvolvimento assistido. |
| `LICENSE` | GNU GPL versão 3. |

### Testes

```bash
python -m unittest discover -s tests -t .
```

A suíte monta arquivos SPED sintéticos na hora — nenhum dado de cliente entra
no repositório — e roda também contra cópias de arquivos reais quando
`SPED_TABLES_ARQUIVOS_REAIS` aponta para elas. Ela roda **sem PVA**, com a
pasta dos PVAs apontada para um diretório vazio: tudo vem da base de
referência, compilada de `base/`. Detalhes em [docs/TESTES.md](docs/TESTES.md).

## 5. Notas e limitações

- A hierarquia espelha a visão do Validador nos dois leiautes: o **C100** é
  registro **principal** do bloco C (vira aba de topo) e seus filhos **C170**
  (itens), **C190**, **C195**, **C110** ficam em **nível 3**, logo abaixo. No
  **Contribuições**, o **C010** (estabelecimento) é tratado como registro de
  abertura/contexto (nível 1), o mesmo valendo para **A010** e **D010**.
- As **sub-abas de filhos** mostram apenas os tipos de registro que **já
  existem** sob aquele pai. Para acrescentar um tipo de filho ainda inexistente
  (ex.: criar o primeiro C170 de um C100 que só tem C190), seria necessário um
  catálogo completo de filhos permitidos por registro — fora do escopo atual.
  Adicionar **mais** registros de um tipo já presente funciona normalmente.
- O leiaute cobre os dois SPEDs inteiros; uma coluna genérica (`Campo NN`)
  só aparece se o arquivo trouxer mais campos que o leiaute conhecido — e
  mesmo assim a edição e a gravação preservam tudo.
- Arquivos grandes (dezenas de milhares de registros) abrem em frações de
  segundo; as abas de bloco são construídas sob demanda para manter a abertura
  rápida.
- A **ordem, a fixação e o fechamento de abas** valem apenas **durante a
  sessão** — ao reabrir o programa, tudo volta ao padrão.
- **Não há desfazer (undo)** para edições em lote: prefira executar as rotinas
  com o arquivo já salvo, para poder voltar à cópia anterior.
- Os CST esperados na verificação por NCM (`CST_ACEITOS`/`CST_SUGERIDO`, em
  `sped_tables/dominio/ncm.py`) foram montados para **comércio/revenda**.
- As regras compostas do PVA (implementadas em Java dentro dele) não são
  reproduzidas; o diagnóstico diz quantas se aplicam ao arquivo. O validador
  oficial continua sendo o juiz.

## 6. Licença

O SPED Tables é software livre, distribuído sob a **GNU General Public
License, versão 3** (GPL-3.0) — o texto completo está em [LICENSE](LICENSE).
Você pode usar, estudar, modificar e redistribuir o programa; quem
distribuir uma versão modificada precisa fazê-lo sob a mesma licença e com
o código-fonte.

O programa é oferecido **sem nenhuma garantia** (seções 15 e 16 da
licença). Ele não substitui o validador oficial: confira todo arquivo no
PVA antes de transmitir.

A interface usa o **PyQt6**, também GPL-3.0, e a leitura de planilhas, o
**openpyxl** (MIT).
