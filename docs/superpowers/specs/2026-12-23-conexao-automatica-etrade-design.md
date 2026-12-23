# Conexão automática com o E-Trade

Aprovado em 23/12/2026. Só E-Trade nesta entrega; outros sistemas continuam
pelo mapeamento manual.

## Intenção

Quem usa o programa não sabe nada de banco de dados. O programa conecta,
encontra as tabelas e liga a empresa sozinho; a pessoa só pede "produtos",
"pessoas" ou "inventário na data tal".

## O que a pessoa vê

- **Conectar ao E-Trade**: um botão. No fim, uma linha: "Conectado: banco
  ETrade, filial 1".
- *Obter produtos*, *Obter pessoas* e *Importar o inventário* conectam
  sozinhos na primeira vez, sem passar pelas configurações.
- Sem o `ArqID.txt` (o E-Trade está noutro computador), a tela pede só
  servidor, usuário e senha.
- O inventário pede só a data, mostra a prévia e só grava quando a pessoa
  confirma.
- As telas de tabelas e colunas ficam em **Avançado**, fechado, para os
  outros sistemas.

## Regras

- **O programa só lê o banco.** Vale tudo o que já vale: um único SELECT,
  sem comentário, sem `commit`. A senha não aparece em tela, aviso ou log.
- **Banco:** o da instância que tem as tabelas `Produto`, `Cli_For`,
  `Filial`, `Estoque_Atual`, `Movimento` e `Movimento_Produto`. Havendo mais
  de um, vale o que tem uma filial com o CNPJ do arquivo; ainda empatado, a
  pessoa escolhe.
- **Filial:** a de mesmo CNPJ do arquivo aberto (comparado só pelos
  dígitos). Nenhuma igual: a pessoa escolhe na lista, avisada de que o CNPJ
  é outro. Nunca se escolhe sozinho uma filial de CNPJ diferente.
- **Produtos** (`Produto`): código, nome, unidade, NCM, CEST, EX, código de
  barras e alíquota de ICMS. `Produto.Tipo` não é o TIPO_ITEM do SPED e não é
  lido. A alíquota sai da classe de imposto, operação 500, UF da filial, e só
  nos CST de final 00 ou 20; sem regra, fica vazia (nunca zero).
- **Pessoas** (`Cli_For`): CNPJ ou CPF, inscrição, endereço; o código do
  município sai de `Cidades` (nome e UF) e o do país, de `Pais.Codigo__Pais`.
- **Inventário na data D**, pela regra do script de quem pediu: quantidade
  de hoje (`Estoque_Atual`) com o efeito dos movimentos de D+1 em diante
  desfeito, na mesma filial, só dos efetivados e não desefetivados.
  Movimento S ou B soma; E, P ou A subtrai; I sem relacionado subtrai; I de
  composição soma a quantidade (`TipoBaixaComposicao` 1) ou a quantidade
  vezes a do relacionado (0). As grades do mesmo produto se somam.
- **Valor:** a tabela de preço `Custo1`, a mesma do script. É o custo de
  hoje, não o da data: a prévia diz isso.
- **Item inativo com estoque na data:** fica de fora por padrão, como no
  script e no relatório oficial do E-Trade (*Modelo P7*), pela caixa *Não
  incluir produtos inativos*. A prévia diz quantos tinham saldo, e desmarcar
  os inclui. (Mudou em 23/12/2026, a pedido: antes entravam sempre.)
- **O que não entra é dito:** itens com quantidade negativa ficam de fora e
  a prévia os conta; item sem custo entra com valor zero e é contado.
- O perfil pronto gravado por versão anterior (só produtos) ganha pessoas e
  estoque; mapeamento que a pessoa tenha alterado não é tocado.

## Caminhos considerados

1. **Perfil pronto com consultas próprias (escolhido).** Usa a conexão, as
   prévias e os cálculos que já existem.
2. Detectar tabelas pelo nome em qualquer ERP: erra em silêncio, e o
   inventário não sai de uma tabela só.
3. Rodar o script como está: tem `DECLARE`, filial, UF e data fixas.

## Fora desta entrega

XMLs guardados no E-Trade (`Movimento_NFe`), outros sistemas, custo médio e
gravar qualquer coisa no banco do ERP.

## Aceite

- Na base local do E-Trade: a posição antes do primeiro movimento dá zero em
  todos os itens; em 30/11/2026, 46 itens com saldo e 1 negativo.
- Arquivo de teste com o CNPJ de uma filial: *Obter produtos* chega à prévia
  sem nenhuma pergunta de conexão.
- Teste sem servidor cobre as regras; o do servidor real só roda quando o
  ambiente aponta um.
