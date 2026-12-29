# Testes — SPED Tables

Duas partes: a **suíte automática** (`tests/`), que roda a cada mudança, e o
**roteiro manual**, só para o que a automação não alcança — o PVA de verdade,
o executável e o comportamento da janela no Windows.

---

## 1. Suíte automática

### Rodar

Da raiz do projeto, com o ambiente do projeto ativo (`.venv\Scripts\activate`;
ver *Instalação* no `README.md`):

```bash
python -m unittest discover -s tests -t .
```

Os testes são `unittest` puro; com o pytest instalado, `python -m pytest tests`
também roda. A suíte tem cerca de 1.050 testes. Num processo só, o comando
acima leva cerca de 2 min e meio e chega a ~250 MB de memória (156 s medidos
em 23/12/2026). `tests/__init__.py` apaga as janelas principais que cada teste
criou (com um segundo de folga, para os `singleShot` pendentes dispararem):
sem isso elas se acumulavam, cada troca de folha de estilo repintava todas, e
a suíte levava 439 s e ~1 GB. Para o dia a dia, o corredor em processos leva
pouco mais de 1 minuto:

```bash
python ferramentas/rodar_suite.py                      # a suíte inteira
python ferramentas/rodar_suite.py tests.test_arranjo   # só esses módulos
```

A interface roda **sem tela** (`QT_QPA_PLATFORM=offscreen`, definido em
`tests/__init__.py`). Cadastro de empresas, acervo, registros e preferências
que os testes gravam vão para uma pasta temporária (`SPED_TABLES_DADOS`). O
cadastro de verdade e o registro do Windows não são tocados.

**A suíte roda sem PVA**, como o programa na máquina de quem não o tem:
`tests/__init__.py` aponta `SPED_TABLES_PVA` para um diretório vazio e liga a
**base de referência** (`montagem.configurar()`), que o próprio programa
compila de `base/` quando ela falta ou quando `base/` mudou
(`recursos/base_referencia.db`, fora do git). A instalação de verdade do PVA,
se existir nesta máquina, fica guardada em `tests.PVA_REAL` — só o teste de
equivalência a usa. Nenhum outro teste pula por falta de PVA.

### O que cada arquivo cobre

| Arquivo | Cobre |
|---|---|
| `test_documento` | Ida e volta byte a byte, hierarquia, encoding (UTF-8 lido, latin-1 gravado), gravação que não destrói o destino, bloco 9, largura de registro novo. |
| `test_calculos` | Formatos numéricos, zero à esquerda de planilha, GTIN, `NULL` do ERP, rateio de acessórios, C190 (agrupamento, frete, x20, x70 pela base de PIS/COFINS). |
| `test_bloco_m` | Débito, crédito refeito das entradas, ordem do leiaute, idempotência, cumulativo, conferência igual à geração. |
| `test_correcoes` | Cada correção que **grava**: NULL pela validação e normalizar, planilha de inventário com célula inválida, cálculos que recusam número inválido, COD_GEN, COD_CTA + 0500, itens sem referência, ICMS dos itens, C190 em massa, datas. Confere o conserto, a idempotência e o arquivo bem formado depois de salvar. |
| `test_conferencia` | Leitura de NF-e (XML sintético); conferência de entradas (casamento, divergência por item, CSOSN ignorado, nota sem C100); classificação de NCM (prefixo, exceção, vigência) e CST esperado; totais do C100; NFC-e 65 — C170 fictícios, regeneração do C175 e rateio igual na conferência e na geração. |
| `test_validacao` | Domínios de campo, sugestões (só com um dígito faltando), CST_ICMS e CFOP nunca sugeridos, normalização. |
| `test_revisao` | Todas as regras nos dois leiautes sem exceção, e as que reproduzem mensagens do PVA. |
| `test_diagnostico` | Diagnóstico nos dois leiautes e a pré-checagem do que o PVA recusa na importação. |
| `test_etrade_perfil` | As consultas do E-Trade num SQLite: produtos, pessoas e a posição do estoque numa data, movimento a movimento. |
| `test_conexao_etrade` | Achar o banco e a filial pelo CNPJ, e ligar a empresa sem duplicar conexão. |
| `test_inventario_etrade` | O inventário lido do sistema: que linhas entram, data recusada sem consultar, a prévia na tela e o `VL_INV` igual à soma dos H010. |
| `test_empresas_rotinas` | Alíquota normalizada, cadastro corrompido, rotinas por regime, `executar` sem propagar exceção. |
| `test_arquivos` | Acervo: cópia por período, índice, abrir do histórico sem truncar, remover. |
| `test_robustez` | Um teste por achado da revisão de código; configuração (`config`); JSON atômico; CSV com `;` e travessão. |
| `test_arquitetura` | **Regra de dependência entre as camadas** — inclusive que o `sped_tables` não importa o `consolidador` e que só o *Abrir no PVA* cita a pasta do PVA; a porta das tabelas oficiais com fonte inventada (regras testadas sem PVA); sem base, a montagem liga a fonte vazia; sessão e envio ao PVA sem tela; canal da versão. |
| `test_base_referencia` | A base: compilação reproduzível (mesmas fontes, mesmo SHA-256), leitura, escolha entre a embutida e a importada, e a importação que recusa pacote adulterado, igual ou mais antigo, de esquema novo, truncado ou ilegível — e a falha de gravação. |
| `test_referencias_base` | O adaptador da porta sobre a base: estrutura pela versão do arquivo, "fora da base" (e "mais nova que a base"), vigência, tabelas, classificador de NCM. |
| `test_tabelas_oficiais` | As tabelas oficiais lidas de texto (formato do PVA, com vigência), independente de onde o texto veio. |
| `test_versao_leiaute` | Quem tem o documento pede a estrutura do `COD_VER` dele (diagnóstico e validação); a geração, a versão vigente no período; só `COD_VER` ilegível cai na mais recente. Sobre a **base entregue**, a mesma linha é acusada no arquivo 019 e não no 020 (`C120.COD_DOC_IMP`, `1310`). |
| `test_consolidador` | `python -m consolidador` sobre uma instalação de PVA **inventada**: extrai, compila, publica, avança a versão da base ao trocar um guia (`guia`), e recusa — sem deixar `base/` quebrada — o que não serve. |
| `test_equivalencia_base` | **O teste central da migração:** a base compilada de `base/` responde igual ao PVA instalado nesta máquina. Pula sem PVA (ver 1.2.1). |
| `test_estrutura` | Armadilhas: código depois de `return`, import sem uso, nome da biblioteca padrão, método duplicado. |
| `test_interface` | A janela nasce; **toda ação do menu roda** nos dois leiautes; a tabela de ações é coerente; o formulário de empresa; `main()` inteiro pelo `sped_editor.py`. |
| `test_tema` | Nenhuma cor literal na interface fora de `tema.py`; folha de estilo completa nos dois temas e nas duas densidades. |
| `test_falhas` | Fallback de exceções: registro, cópia de emergência, aviso sem empilhar, e — em subprocesso — o processo sobrevive à exceção num slot (e morre sem o gancho). |
| `test_pva` | Cancelamento de cada espera da automação e classificação das telas do PVA, **sem abrir o PVA**. |
| `test_reais` | Arquivos reais, fora do repositório (ver 1.2). |

### 1.1 Arquivos de teste: sintéticos, nunca de cliente

`tests/fabrica.py` monta SPED completos na hora, **pelo nome dos campos**:

```python
m = icms_basico(itens=[{"COD_ITEM": "P1", "CST_ICMS": "020",
                        "VL_BC_ICMS": "6,00"}], frete="1,00")
doc = SpedDocument.carregar(m.gravar(pasta))
```

Os blocos são abertos e fechados, o X990 e o bloco 9 são contados e o fim de
linha é CRLF, como num arquivo de verdade. O CNPJ é inventado
(`CNPJ_TESTE`). **Nenhum arquivo, XML, planilha ou nome de cliente entra no
repositório.**

### 1.2 Arquivos reais: invariantes e gabarito

`test_reais` só roda quando uma variável aponta para uma pasta com cópias
dos arquivos reais (fora do git):

```bash
set SPED_TABLES_ARQUIVOS_REAIS=C:\caminho\das\copias
python -m unittest tests.test_reais
```

Em todo `.txt` que começa com `|0000|`, confere:

- gravar e reabrir não perde registro e estabiliza;
- recálculo do bloco M idempotente;
- nenhuma verificação levanta exceção;
- **as correções em lote** (normalizar — que esvazia o NULL —, COD_GEN, C190 em
  massa, bloco M): acabam com o que corrigem, não criam erro de estrutura,
  são idempotentes e o arquivo gravado volta idêntico;
- **gabarito**: se houver um `gabarito.json` na pasta, os números exatos de
  cada arquivo — quantos achados por regra de revisão e por tipo de
  diagnóstico. Gerar (depois de conferir os números à mão):

  ```bash
  python -m tests.test_reais gerar
  ```

É o "validar contra arquivos reais com números exatos" do projeto, sem pôr
dado de cliente no git. Mudança que altera o gabarito tem de ser explicada no
CHANGELOG. Os arquivos reais rodam **sem PVA** (a suíte aponta a pasta do PVA
para um diretório vazio): o que eles medem vem da base de referência.

Para medir o efeito de mexer numa verificação, antes e depois:

```bash
python ferramentas/medir_regras.py C:\caminho\das\copias --json saida.json
```

Imprime, por leiaute, tipo do achado e gravidade, os casos e em quantos
arquivos — só contagens, sem nome nem CNPJ —, com cópias do mesmo arquivo
contadas uma vez. Sai com 1 se o diagnóstico falhou em algum arquivo ou se
alguma verificação foi interrompida.

**Regra nova do guia (`dominio/regras_guia.py`) passa antes nos arquivos
reais que o PVA validou**: ela não pode acusar nada que o PVA aceite. O
banco de cada validação do PVA de ensaio (`banco_pva.inconsistencias`, no
`consolidador/`) diz o que o PVA acusou; o que a regra acusa a mais é falso positivo — quase
sempre condição ou tolerância que o guia não escreve e o PVA aplica (ver
CLAUDE.md, "Os guias práticos e as regras do guia").

### 1.2.1 Leiaute e tabelas: a base confere com o programa e com o PVA

Dois testes cuidam de a **fonte** estar certa — nenhum é juiz do que o
programa acusa —, e só um deles olha o PVA:

- `tests/test_guias.py` roda **sem PVA** e confere o leiaute do programa
  contra o descritor **guardado na base**: a **estrutura** (largura e posição
  de cada campo, registro a registro) e, onde o guia nomeia o campo, que o
  nome bata com o do leiaute na mesma posição. Saiu guia novo ou leiaute
  novo: rode a suíte antes de qualquer outra coisa — a divergência aparece
  aqui, não na grade do usuário.
- `tests/test_equivalencia_base.py` é o **único que compara com o PVA** e roda
  **só com PVA instalado** (`tests.PVA_REAL`): a base compilada de `base/` tem
  de responder igual à instalação — versões do leiaute, estrutura, tabelas e
  cada método da porta. **Falhou** (o PVA foi atualizado e a base ficou para
  trás)? Rode `python -m consolidador extrair`, **revise o `git diff base/`** (o
  que mudou deve ser o que o PVA novo trouxe: versão de leiaute, campo, código
  de tabela), rode a suíte de novo e faça o commit da base.

Para refazer os JSON dos guias e o `COBERTURA.md`:

```bash
python -m consolidador guia ICMS "Guia Prático EFD - Versão X.pdf"
python -m consolidador guia CONTRIB "Guia_Pratico_EFD_Contribuicoes_X.pdf"
python ferramentas/cobertura_guias.py
```

Cada `guia` regrava também o `base/manifesto.json`: registra o guia em
`origem.guias` e **avança a versão da base** (`AAAA.MM.n`, pela regra do
`extrair`; `--data` e `--versao` valem aqui também). Sem isso o pacote
publicado teria o mesmo número de uma base de conteúdo diferente. Revise o
`git diff base/` — guias e manifesto — antes de publicar.

`base/` é regravada pelo consolidador, nunca à mão. O `.db` compilado é
reproduzível: duas compilações das mesmas fontes dão o mesmo SHA-256.

### 1.3 Ao escrever um teste

- **Teste de ação de menu chama a ação**, não o diálogo. Foi pulando o
  método do menu que o "Validar campos pelo leiaute" derrubou o programa por
  três versões sem teste nenhum ver.
- **Guarde a referência do `QApplication`** (`_app()` em `test_interface`).
  Sem ela o processo morre com *exit 127* e nenhum traceback.
- **Nunca abra o PVA nem mande tecla**: troque `pva.janela`, `pva._janelas`
  e afins por falsos (`unittest.mock`).
- **Nome de arquivo com prefixo** (`test_`): um `select.py` na pasta sombreia
  a biblioteca padrão (há um teste que confere).
- Regra que precisa de tabela oficial: ligue uma fonte inventada com
  `referencias.definir(...)` e restaure no `tearDown` (ver
  `test_arquitetura.FonteDeTeste`).

---

## 2. Roteiro manual

Só o que a suíte não cobre. Trabalhe sempre com **cópias**.

Marque: ✅ passou · ❌ falhou · ⏭️ não se aplica.

### 2.1 No PVA (antes de cada release)

O único juiz do arquivo é o validador oficial. `ferramentas/validar_no_pva.py`
faz este roteiro inteiro: grava uma cópia de cada arquivo real por fluxo de
correção, importa e valida cada uma no PVA e compara o que a validação
acusou com o arquivo original passado pelo mesmo caminho. Uma correção passa
quando não aparece mensagem nova nem aumenta a contagem de nenhuma.

```bash
python ferramentas/validar_no_pva.py preparar  --ensaio D:\pva_ensaio
python ferramentas/validar_no_pva.py gerar     --reais D:\reais --saida D:\saida
python ferramentas/validar_no_pva.py validar   --ensaio D:\pva_ensaio --saida D:\saida
python ferramentas/validar_no_pva.py relatorio --saida D:\saida
```

- **Roda numa cópia da instalação** (`preparar`), com porta de banco própria:
  importar no PVA de uso uma cópia do mesmo CNPJ e período **substituiria**
  a escrituração que está lá. A automação só dirige janela cujo executável
  está dentro da pasta de ensaio.
- `validar --manual`: sem automação — a ferramenta põe o caminho na área de
  transferência, você importa e valida, e ela só lê o resultado do banco do
  PVA (`consolidador/banco_pva.py`).
- A saída fica **fora do repositório** (a ferramenta recusa o contrário).
- Retoma de onde parou: o que já foi validado não é refeito. `gerar
  --fluxos x` refaz só esses e mantém o resto do manifesto.
- **Arquivo que o PVA recusa na importação** ganha uma segunda série,
  `arqNN_…_prep`, sobre uma **régua importável**: campos
  normalizados (o que esvazia o NULL), `TIPO_ITEM` inválido do 0200 como `00` e CST_ICMS curto
  completado com zeros. São decisões que o programa, de propósito, não toma
  sozinho — valem só para o roteiro poder julgar as correções pela
  validação, e não pela recusa.
- **CST por NCM** não tinha caso que grava nos arquivos reais (a correção só
  age em entrada que **toma** crédito). A série `arqNN_…_cstncm` põe o erro
  clássico sobre o arquivo real — entrada de monofásico ou alíquota zero com
  CST 50 e crédito, bloco M refeito — e julga só a correção contra ela.
- **O teto do PVA:** o relatório para de listar erros em 1.000 (as
  advertências vêm à parte). Acima disso, uma correção isolada só troca
  erros por outros que estavam escondidos, e o relatório diz
  "inconclusivo". O fluxo **cadeia** — todas as correções em sequência —
  é o que desce abaixo do teto e testa a interação entre elas.
- **Recusa** é o "Resultado da Importação". Um "Erro" sozinho é o fim de
  uma validação que achou erros.

Os fluxos cobertos:

- [ ] Recalcular C190 (um documento e em massa) → importar e validar no PVA
- [ ] Recalcular ICMS dos itens → PVA
- [ ] Alterar CST e alíquotas de PIS/COFINS + recalcular bloco M → PVA
- [ ] Rotinas por regime (aplicar a correção) + bloco M → PVA
- [ ] Validar e regenerar C175 (NFC-e 65) → PVA
- [ ] Importar inventário (bloco H) → PVA
- [ ] Normalizar campos (inclui NULL), preencher COD_GEN e COD_CTA → PVA
- [ ] Alterar datas (C100) → PVA
- [ ] **Abrir no PVA** pelo botão, com o PVA fechado e com ele aberto numa
      escrituração: chega até "Validando a escrituração…"
- [ ] Anote os números (erros antes × depois) na entrada do CHANGELOG

### 2.1.1 Bancos de ERP de verdade

`tests/test_erp.py` roda SQLite e DBF sempre. Contra servidor, aponte um
banco de teste (de preferência com usuário só de leitura) numa variável
`servidor;porta;banco;usuário;senha`:

```bash
set SPED_TABLES_ERP_FIREBIRD=localhost;3050;C:\dados\ERP.FDB;LEITOR;senha
set SPED_TABLES_ERP_SQLSERVER=.\SQL2019;;master;;
set SPED_TABLES_ERP_MYSQL=localhost;3306;erp;leitor;senha
python -m unittest tests.test_erp
```

Cada um conecta, lista as tabelas e lê uma linha da primeira. Sem usuário,
o SQL Server entra com a conta do Windows.

O E-Trade instalado na máquina (pelo `C:\Etrade\ArqID.txt`, ou o arquivo de
`SPED_TABLES_ETRADE_ARQID`): `set SPED_TABLES_ETRADE_REAL=1` e
`python -m unittest tests.test_etrade tests.test_inventario_etrade` — acha o
banco na instância, lê o cadastro de produtos com a unidade e confere a
posição do estoque: na véspera do primeiro movimento da filial, toda
quantidade tem de dar zero. Só lê. Sem servidor, as mesmas consultas rodam
num SQLite com as tabelas mínimas (`test_etrade_perfil`).

### 2.2 No executável

```bash
python ferramentas/gerar_executavel.py          # os três modos
"dist\SPED Tables Full.exe" --autoteste relatorio.json arquivo_real.txt
python ferramentas/gerar_instalador.py
```

Cada executável é de um modo (`--modo quick|companion|full` gera só um) e
`build/manifesto_<modo>.txt` lista o que foi no pacote dele.

O primeiro comando monta o ambiente mínimo do uv (`.venv-exe`, com
`requirements-executavel.txt`), **compila a base de referência de `base/`**
(`recursos/base_referencia.db`, a que vai dentro do executável), gera o
executável e já roda o autoteste sobre um SPED sintético. `build/manifesto_executavel.txt` lista o que foi
no pacote e o que o `.spec` tirou. O executável leva só o plugin de tela do
Windows: com `QT_QPA_PLATFORM=offscreen` no ambiente ele não abre.

O **`--autoteste`** roda de dentro do executável o que só o empacotamento
quebra, e grava o resultado no JSON (código de saída 0 = passou). Ele usa
sempre uma pasta de dados temporária: nunca mexe no cadastro nem no acervo
de quem usa o programa. Cobre:

- tradução pt-BR do Qt (os botões "Sim", "Cancelar", "Salvar");
- ícone e correlações de CFOP empacotados; `openpyxl`;
- instalação da pasta de dados, e a segunda instalação não copia nada por
  cima;
- **base de referência** embutida: carrega, e cada leiaute traz a estrutura
  da versão mais recente e o guia prático (o relatório mostra a versão da
  base e de onde ela veio);
- **modo de execução**: o embutido é o que vale, e se o executável está
  portátil ou instalado;
- drivers dos bancos de ERP: presentes no Companion e no Full, **ausentes**
  no Quick (que roda sem eles);
- **HTTPS disponível** (o `ssl` da consulta de CNPJ, sem rede): presente
  no Companion e no Full, ausente no Quick; e o `sqlite` do índice de XMLs;
- **leitura por fontes**: 300 XMLs de duas empresas numa pasta, só os de
  uma entram;
- no Quick, com um arquivo: janela sem assistente e ferramenta aberta
  dentro da tela (sem janela solta);
- leitura paralela de XMLs: 300 XMLs lidos por processos — o processo
  filho é o próprio executável, e sem o `freeze_support()` do lançador cada
  um abriria uma janela —, sem cair para threads e com o mesmo resultado da
  leitura um por um;
- registro de falhas: um erro provocado vai para `logs\sped_tables.log`
  e chega ao aviso;
- janela principal criada com ícone;
- recuo do campo numérico: o estilo do programa (um `QProxyStyle`) dá ao
  campo a margem do tema;
- barra própria nas subjanelas: um diálogo aparece com a barra do
  programa e sem a moldura do Windows (o filtro nativo e o `ctypes`
  dele só se provam no executável);
- com um arquivo: abrir, salvar e reabrir, com a cópia no acervo.

**O instalador, numa pasta de teste** — nunca no `%LOCALAPPDATA%` nem no
`%APPDATA%` de quem usa: rode `instalador.instalacao.instalar` com
`destino` e `pasta_dados` numa pasta temporária e o atalho e o registro
substituídos (`criar_atalho=`, `registrar=`), e confira: instalar o Quick
(a pasta tem só o executável dele, `instalacao.json` e `instalador.exe`; o
`--autoteste` do instalado diz *embutido quick, instalado*), trocar para o
Full (sai o executável do Quick, os dados ficam) e desinstalar mantendo
os dados. As páginas do instalador são exercitadas em
`tests/test_instalador.py`.

**Atualizar não apaga cadastro nem acervo:** rode o `--autoteste`, sem
arquivo, com `SPED_TABLES_DADOS` apontando para uma pasta com cadastro,
correlações e acervo, e confira que nada mudou.

Na tela, que o autoteste não vê:

- [ ] Primeira execução: cria `%APPDATA%\SPED Tables`, oferece o atalho
      (a pergunta em português, "Sim"/"Não")
- [ ] Ícone na janela, na barra própria e na barra de tarefas
- [ ] *Configurações → Base de referência…* mostra a versão e a impressão
      digital; importar um pacote de `python -m consolidador publicar` com versão
      mais nova é aceito (e vale no próximo diagnóstico), e o mesmo pacote
      de novo é recusado como "não é mais nova que a em uso" — com
      `SPED_TABLES_DADOS` numa pasta de teste, para não deixar a base
      importada na pasta de uso

### 2.3 Na janela, no Windows

- [ ] Barra de título própria: arrastar, Aero Snap, redimensionar pelas
      oito bordas, duplo clique maximiza, menu de sistema
- [ ] Subjanelas com a mesma barra: uma ferramenta (arrastar, Snap,
      maximizar, redimensionar), um aviso de resultado e uma pergunta
      modal (só o X; sem bordas de redimensionar)
- [ ] Monitor com escala acima de 100%
- [ ] Arrastar uma aba leva o conteúdo junto; fixar/fechar/resetar sub-aba
- [ ] Tema escuro: grade, diálogos e células coloridas legíveis
- [ ] Arrastar um `.txt` para a tela inicial abre o arquivo

### 2.4 Conferência com XMLs reais

A lógica é coberta pela suíte; a leitura dos XMLs de cada emissor, não.

- [ ] Conferir itens com XMLs (NF-e 55): documentos casam por modelo+série+número
- [ ] Conferir C190 com XMLs: grupos reconstruídos pela classificação do C170
- [ ] Validar C175 (NFC-e 65): C170 fictícios criados e removidos, contagem
      final igual à inicial
