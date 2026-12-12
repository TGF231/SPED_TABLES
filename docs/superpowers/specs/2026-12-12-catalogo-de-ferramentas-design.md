# Catálogo das ferramentas — desenho (passo 2)

## Por quê

O Quick e o Companion vão para gente que não domina o SPED nem a linguagem
técnica. Hoje as ferramentas têm o nome do registro (C190, C175, COD_GEN,
0200, bloco M, E110, "C170 fictícios") e ficam agrupadas pela etapa
(Conferir, Corrigir, Recalcular, Gerar). Quem não conhece o SPED clica num
cartão esperando outra coisa. Pedido da pessoa (12/12/2026): nomes que
digam o que a ferramenta faz, grupos pelo assunto, uma descrição ao passar
o mouse e um botão de ajuda.

## Objetivos

- **Um nome só por ferramenta, em todos os modos** (decisão da pessoa,
  opção A): cartão do Quick, menu *Ferramentas*, botões de "próximo passo"
  do resultado, módulos do Diagnóstico e do Assistente e textos "onde
  corrigir" falam a mesma língua. O código do registro fica entre
  parênteses só quando ajuda quem conhece o SPED.
- **Grupos por assunto** (decididos pela pessoa), na ordem: 1. XMLs ·
  2. ICMS Direto · 3. PIS/COFINS Direto · 4. Empresa e regime ·
  5. Cadastros · 6. Notas · 7. Inventário · 8. CIAP. Valem para os cartões
  do Quick e para os submenus de *Ferramentas*.
- **Descrição curta** (uma ou duas frases, sem jargão) de cada ferramenta:
  dica do cartão e do item de menu.
- **Botão *Guia das ferramentas*** na barra, em todos os modos: o catálogo
  inteiro por grupo, com nome, descrição e para qual SPED vale, e a seção
  *Em construção* com o que está previsto.

## Fora do escopo

- Juntar ferramentas parecidas e a leitura única dos XMLs (passo 3).
- Ferramentas novas: ICMS em lote, comparação ICMS × PIS/COFINS, funções
  de Notas (CFOP, tipo de emissão, cancelamento, situação especial,
  modelo/série, movimentos duplicados), plano de contas, CIAP, reforma
  tributária. Entram só na seção *Em construção* da ajuda.
- Dicas nas outras telas (diálogos das ferramentas): ficam para quando cada
  ferramenta for revista no passo 3.

## Anti-objetivos

- Cartão ou item de menu que não faz nada ("em breve"): grupo sem
  ferramenta pronta **não aparece** (o CIAP, hoje). É a regra do projeto —
  nenhuma função pela metade numa versão.
- Dois nomes para a mesma ferramenta (um no menu, outro no Diagnóstico).

## Restrições

- A tabela única de ações (`interface/acoes.py`) continua sendo a única
  fonte: nome, grupo e descrição são campos da `Acao`.
- O domínio não importa a interface: os nomes dos módulos em
  `diagnostico.MODULOS`, `regras_guia` e `assistente` são texto do domínio;
  um teste garante que batem com a tabela de ações.
- Português do Brasil, sem "você/nós" nos rótulos; tokens do MegUI.

## Abordagens consideradas

1. **Campos novos na `Acao` + grupos no lugar das etapas (escolhida).**
   `onde` passa a guardar o grupo; `descricao` novo. Menus, cartões e ajuda
   leem a mesma tabela. Custo: renomear os textos de módulo do domínio.
2. Tabela de catálogo à parte, mapeando atributo → nome/grupo/descrição.
   Rejeitada: duas tabelas para manter, o que a 0.52.0 eliminou.
3. Nomes claros só na interface, com o domínio mantendo os antigos.
   Rejeitada: o Diagnóstico mostraria "Recalcular C190 (analítico)" e o
   cartão "Refazer o resumo de ICMS das notas" — dois nomes.

## O catálogo

Rótulo com "…" quando abre uma janela (convenção de sempre); o cartão o
mostra sem as reticências.

### 1. XMLs
| Ação | Nome | Descrição |
|---|---|---|
| act_xmls | Escolher os XMLs do período… | Indica a pasta (ou o ERP) com os XMLs das notas do mês. As outras ferramentas de XML usam esse lote; use de novo para trocar de pasta ou ler notas que chegaram depois. |
| act_conferir_itens | Comparar os itens das notas com os XMLs… | Mostra os itens em que o arquivo e o XML da nota discordam — valores, CST e alíquotas — no imposto do arquivo aberto, e permite corrigir. |
| act_conferir_c190 | Comparar o resumo de ICMS com os XMLs (C190)… | Soma os itens dos XMLs pelo CFOP, CST e alíquota do arquivo e compara com o resumo de ICMS de cada nota. |
| act_validar_c175_65 | Comparar o resumo da NFC-e com os XMLs (C175)… | Monta os itens das NFC-e pelos XMLs dos cupons e mostra onde o resumo de PIS/COFINS do arquivo não bate. |
| act_datas_xml | Corrigir datas e notas de outro mês pelos XMLs… | Acerta as datas das notas pelo XML e marca como extemporânea a nota emitida em outro mês, como a NFC-e em contingência. No ICMS a apuração é ajustada junto. |
| act_reducao_xml | Calcular a redução de base das compras pelos XMLs… | Preenche a redução de base de ICMS das compras com CST x20 ou x70 que está zerada, pela base reduzida informada no XML de compra. |
| act_gerar_xml | Gerar o SPED do mês a partir dos XMLs… | Monta o arquivo do período só com os XMLs e com o que o programa aprendeu da empresa. Depois é abrir, conferir e mandar ao PVA. |
| act_regenerar_entradas | Refazer as notas de compra a partir dos XMLs… | Reescreve as notas de entrada pelos XMLs, escriturando cada produto como a empresa já faz no próprio arquivo. Mostra a prévia antes de gravar. |
| act_c170_ficticios_icms | Criar itens provisórios da NFC-e pelos XMLs… | A NFC-e não traz itens no arquivo. Cria itens provisórios pelos XMLs para refazer o resumo de ICMS; remova-os antes de mandar ao PVA. |
| act_remover_ficticios_icms | Remover os itens provisórios da NFC-e | Tira os itens provisórios criados pelos XMLs e devolve a NFC-e à forma resumida. Necessário antes de mandar ao PVA. |
| act_importar_xml | Montar o resumo da NFC-e pelos XMLs (C175)… | Refaz o resumo de PIS/COFINS de cada NFC-e somando os itens dos XMLs dos cupons. |
| act_organizar_xmls | Organizar os XMLs de compra em pastas | Separa a pasta de entrada por CNPJ e mês. Havendo XMLs além do prazo de guarda, mostra a lista e pede confirmação antes de apagar. |

### 2. ICMS Direto
| Ação | Nome | Descrição |
|---|---|---|
| act_credito_st | Tirar o crédito de ICMS das compras com ST… | Compra para revenda com ICMS retido por substituição (CFOP 1403/2403, CST x10/x70) não dá crédito do ICMS próprio: zera base e valor desses itens e refaz os totais. |
| act_recalc_icms | Recalcular o ICMS de cada item (C170)… | Refaz a base e o valor do ICMS dos itens pela alíquota e pela redução de base informadas. |
| act_recalc_c190_massa | Refazer o resumo de ICMS das notas (C190)… | Refaz o resumo de ICMS só nas notas em que ele não bate com os itens ou está sem a redução de base. As notas certas não são tocadas. |
| act_apuracao_icms | Refazer a apuração do ICMS do mês (E110) | Soma de novo os débitos e créditos do mês a partir dos resumos e recalcula o saldo a recolher ou a transportar. |

### 3. PIS/COFINS Direto
| Ação | Nome | Descrição |
|---|---|---|
| act_verificar_cst | Conferir o CST de PIS/COFINS pelo NCM… | Compara o CST dos itens com as tabelas da Receita (monofásicos e alíquota zero) e aponta os que estão diferentes. |
| act_alterar_pis_cofins | Trocar CST e alíquota de PIS/COFINS em lote… | Altera CST, alíquota e base de PIS/COFINS dos itens escolhidos por filtro — entradas ou saídas, notas, modelo, CST atual — e refaz os totais das notas. |
| act_regenerar_c175_65 | Refazer o resumo da NFC-e a partir dos itens (C175)… | Depois de corrigir os itens provisórios da NFC-e, refaz o resumo de PIS/COFINS com eles e remove os provisórios. |
| act_recalc_m | Refazer a apuração de PIS/COFINS do mês (bloco M)… | Recalcula a apuração e os créditos de PIS/COFINS a partir das notas, conforme o regime informado no arquivo. |

### 4. Empresa e regime
| Ação | Nome | Descrição |
|---|---|---|
| act_empresa | Dados da empresa e regime de tributação… | Regime (cumulativo ou não cumulativo), alíquotas e as correções automáticas que valem para esta empresa, como converter o CSOSN do Simples em CST. |

### 5. Cadastros
| Ação | Nome | Descrição |
|---|---|---|
| act_0200_erp | Atualizar produtos pelo ERP (0200)… | Lê o cadastro de produtos do ERP e atualiza NCM, CEST, código de barras e tipo do item, mostrando antes o que muda. |
| act_0150_erp | Atualizar clientes e fornecedores pelo ERP (0150)… | Lê o cadastro de clientes e fornecedores do ERP e atualiza nome, endereço e documentos, mostrando antes o que muda. |
| act_cod_gen | Preencher o gênero do produto pelo NCM… | Preenche o gênero do item (COD_GEN) com os dois primeiros dígitos do NCM, onde estiver em branco. |
| act_cod_cta | Preencher a conta contábil que falta… | Coloca a conta contábil nos registros que estão sem ela — obrigatória em parte das empresas e comum de faltar no inventário. |
| act_itens_sem_ref | Produtos cadastrados que nenhuma nota usa… | Lista os produtos do cadastro (0200) que não aparecem em nenhuma nota nem no inventário. O PVA pede que não fiquem; a remoção é escolhida na lista. |

### 6. Notas
| Ação | Nome | Descrição |
|---|---|---|
| act_alterar_datas | Alterar datas de emissão e de entrada/saída… | Troca as datas das notas escolhidas por um filtro de data. |
| act_fundir_chaves | Juntar resumos repetidos na mesma nota… | Quando a mesma nota tem duas linhas de resumo com a mesma chave (CST, CFOP, alíquota), soma as duas numa só. Mostra cada caso antes. |

### 7. Inventário
| Ação | Nome | Descrição |
|---|---|---|
| act_importar_inventario | Importar o inventário de estoque (bloco H)… | Lê o estoque de uma planilha ou do ERP e monta o inventário do bloco H, cadastrando os produtos que ainda não existem. |

### 8. CIAP
Sem ferramenta: o grupo não aparece.

### Em construção (só na ajuda)
- XMLs: uma leitura só dos XMLs e a comparação geral com o arquivo e o regime.
- ICMS Direto: trocar CST e alíquota de ICMS em lote.
- PIS/COFINS Direto: comparar o SPED ICMS com o SPED PIS/COFINS.
- Cadastros: plano de contas.
- Notas: CFOP, tipo de emissão, situação especial, modelo e série, conferir cancelamento, excluir movimentos duplicados.
- CIAP: controle do crédito do ativo imobilizado.

## O que o construtor decide

- Onde fica o botão *Guia das ferramentas* na barra (sugestão: antes de
  *Abrir no PVA*) e a forma do diálogo — uma coluna rolável, um cartão por
  grupo, seguindo o MegUI. Abre por `comum.abrir_janela`.
- Selo do leiaute na ajuda ("só ICMS/IPI", "só Contribuições").
- `QMenu.setToolTipsVisible(True)` para a dica aparecer no menu.
- Os botões de próximo passo (`informar(..., proximos=)`) e os textos
  "Ferramentas → Grupo → Nome" do domínio passam a usar os nomes novos;
  um teste confere que cada caminho citado existe na tabela.
