# -*- coding: utf-8 -*-
"""Tabela única das ações da janela: menu Ferramentas, barra e habilitação.

Até a 0.52.0 cada ação existia em **quatro** lugares — criada em
`_criar_acoes` (sem o `.ui`), religada em `_conectar_ui` (com o `.ui`),
habilitada numa lista em `_carregado` e desabilitada noutra em
`fechar_arquivo`. Esquecer um deles derrubou a janela na criação duas vezes
(*Empresas*, *Limpar campos com NULL*), e a ação *Conferir entradas (NF-e
55)* ficou fora de todos os menus sem ninguém notar.

Agora uma ação é **uma linha** desta tabela. A janela cria, conecta, põe no
menu e habilita tudo a partir dela; `tests/test_interface.py` confere que
cada linha aponta para um método que existe e que toda ação está alcançável.
"""

import html
from dataclasses import dataclass

from sped_tables.dominio import modos as _modos

# quando a ação fica habilitada
SEMPRE = "sempre"          # mesmo sem arquivo aberto
ARQUIVO = "arquivo"        # qualquer arquivo aberto
ICMS = "ICMS"              # arquivo do EFD ICMS/IPI
CONTRIB = "CONTRIB"        # arquivo do EFD Contribuições
COM_PVA = "pva"            # arquivo aberto e o PVA do leiaute instalado

# onde ela aparece. As ferramentas ficam em **grupos por assunto** — o que
# a pessoa reconhece ("o problema está no ICMS", "está no cadastro") —, não
# pelas etapas do trabalho nem pelo leiaute (1.1.0-dev.48, pedido da
# pessoa: Quick e Companion vão para quem não domina o SPED). Os grupos são
# os submenus de Ferramentas e as seções da tela do Quick; a ação que não
# vale para o leiaute aberto some (`_habilitar_acoes`), e o grupo sem ação
# visível some junto.
BARRA = "barra"            # barra de ferramentas, fora do menu
MENU_RAIZ = "raiz"         # direto no menu Ferramentas, antes dos submenus
GRUPO_XML = "xml"
GRUPO_ICMS = "icms"
GRUPO_PIS_COFINS = "pis_cofins"
GRUPO_EMPRESA = "empresa"
GRUPO_CADASTROS = "cadastros"
GRUPO_NOTAS = "notas"
GRUPO_INVENTARIO = "inventario"
MENU_CONFIG = "config"
OCULTA = ""                # só atalho de teclado ou chamada interna


@dataclass(frozen=True)
class Acao:
    atributo: str               # nome do atributo na janela (self.act_...)
    rotulo: str
    metodo: str                 # método da janela chamado ao acionar
    quando: str = ARQUIVO
    onde: str = OCULTA
    atalho: str = ""            # nome de QKeySequence.StandardKey
    argumento: object = None    # passado ao método, se houver
    alternavel: bool = False    # botão liga/desliga (toggled)
    separador: bool = False     # separador ANTES dela no menu
    # cumpre o critério de aceite do ROADMAP? Ação com `pronta=False` existe
    # nos canais de desenvolvimento e **some** de uma versão de release
    pronta: bool = True
    # em que modos de execução ela existe (`dominio/modos.py`); o que não
    # vale para o modo some da barra e dos menus
    modos: tuple = (_modos.QUICK, _modos.COMPANION, _modos.FULL)
    # some no executável portátil
    so_instalado: bool = False
    # o que a ferramenta faz, em uma ou duas frases sem jargão: a dica do
    # cartão e do item de menu e o texto do Guia das ferramentas
    descricao: str = ""


# Até a 1.1.0-dev.11 havia três menus por leiaute e funções repetidas:
# *Conferir itens* duas vezes (uma por tributo) e *Conferir entradas (NF-e
# 55)*, que era a mesma conferência sem o botão de corrigir; *Revisar erros*
# ao lado do *Diagnóstico*, que já cobria todas as verificações dela. Ficou
# uma de cada — a revisão por ocorrência abre de dentro do Diagnóstico.
ACOES = (
    # ---- barra: o caminho do arquivo, do abrir ao PVA
    Acao("act_abrir", "Abrir…", "abrir", SEMPRE, BARRA, atalho="Open"),
    Acao("act_salvar", "Salvar", "salvar", ARQUIVO, BARRA, atalho="Save"),
    Acao("act_salvar_como", "Salvar como…", "salvar_como", ARQUIVO, BARRA,
         atalho="SaveAs"),
    Acao("act_fechar", "Fechar arquivo", "fechar_arquivo", ARQUIVO, BARRA,
         separador=True),
    # Quick Support: da grade de registros de volta à tela das ferramentas
    Acao("act_ferramentas", "Ferramentas na tela", "mostrar_ferramentas",
         ARQUIVO, BARRA, modos=(_modos.QUICK,)),
    # Empresas fica na barra, não dentro do menu: é o cadastro que dá
    # sentido às rotinas e funciona sem nenhum arquivo aberto
    Acao("act_empresas", "Empresas", "mostrar_empresas", SEMPRE, BARRA,
         alternavel=True, separador=True, modos=(_modos.FULL,)),
    # o assistente conduz as etapas; o diagnóstico é a visão por
    # verificação, para quem quer o detalhe
    Acao("act_assistente", "Assistente", "assistente", ARQUIVO, BARRA,
         modos=(_modos.COMPANION, _modos.FULL)),
    Acao("act_diagnostico", "Diagnóstico", "diagnosticar", ARQUIVO, BARRA),

    # ---- Ferramentas: direto no menu
    # o Quick não guarda cópias do arquivo: não há versões a mostrar
    Acao("act_versoes", "Versões do arquivo…", "versoes_do_arquivo",
         ARQUIVO, MENU_RAIZ, modos=(_modos.COMPANION, _modos.FULL)),

    # ---- 1. XMLs (o lote do período vale para todas as funções)
    Acao("act_xmls", "Escolher os XMLs do período…", "escolher_xmls",
         ARQUIVO, GRUPO_XML, descricao=(
             "Indica a pasta (ou o ERP) com os XMLs das notas do mês. As "
             "outras ferramentas de XML usam esse lote; use de novo para "
             "trocar de pasta ou ler notas que chegaram depois.")),
    Acao("act_conferir_itens", "Comparar os itens das notas com os XMLs…",
         "conferir_itens_xml", ARQUIVO, GRUPO_XML, descricao=(
             "Mostra os itens em que o arquivo e o XML da nota discordam — "
             "valores, CST e alíquotas — no imposto do arquivo aberto, e "
             "permite corrigir.")),
    Acao("act_conferir_c190", "Comparar o resumo de ICMS com os XMLs "
         "(C190)…", "conferir_c190_xml", ICMS, GRUPO_XML, descricao=(
             "Soma os itens dos XMLs pelo CFOP, CST e alíquota do arquivo e "
             "compara com o resumo de ICMS de cada nota.")),
    # NFC-e 65: gravam o C175 a partir dos XMLs dos cupons, e nenhum
    # arquivo gerado por elas passou pelo PVA — faltam os XMLs de um mês
    # real (critério 3 do ROADMAP). Somem de uma release até lá.
    Acao("act_validar_c175_65", "Comparar o resumo da NFC-e com os XMLs "
         "(C175)…", "validar_c175_65", CONTRIB, GRUPO_XML, pronta=False,
         descricao=(
             "Monta os itens das NFC-e pelos XMLs dos cupons e mostra onde o "
             "resumo de PIS/COFINS do arquivo não bate.")),
    Acao("act_datas_xml", "Corrigir datas e notas de outro mês pelos "
         "XMLs…", "datas_pelo_xml", ARQUIVO, GRUPO_XML, descricao=(
             "Acerta as datas das notas pelo XML e marca como extemporânea a "
             "nota emitida em outro mês, como a NFC-e em contingência. No "
             "ICMS a apuração é ajustada junto.")),
    Acao("act_reducao_xml", "Calcular a redução de base das compras pelos "
         "XMLs…", "reducao_c190_pelo_xml", ICMS, GRUPO_XML, descricao=(
             "Preenche a redução de base de ICMS das compras com CST x20 ou "
             "x70 que está zerada, pela base reduzida informada no XML de "
             "compra.")),
    # sem arquivo aberto: é daqui que o arquivo nasce
    Acao("act_gerar_xml", "Gerar o SPED do mês a partir dos XMLs…",
         "gerar_de_xml", SEMPRE, GRUPO_XML, pronta=False, descricao=(
             "Monta o arquivo do período só com os XMLs e com o que o "
             "programa aprendeu da empresa. Depois é abrir, conferir e "
             "mandar ao PVA."),
         modos=(_modos.COMPANION, _modos.FULL)),
    Acao("act_regenerar_entradas", "Refazer as notas de compra a partir dos "
         "XMLs…", "regenerar_entradas", ARQUIVO, GRUPO_XML, pronta=False,
         descricao=(
             "Reescreve as notas de entrada pelos XMLs, escriturando cada "
             "produto como a empresa já faz no próprio arquivo. Mostra a "
             "prévia antes de gravar.")),
    # NFC-e 65 no ICMS/IPI: o mesmo andaime do Contribuições, para o C190
    # sair dos itens do XML. Família NFC-e: sem ensaio no PVA, pronta=False
    Acao("act_c170_ficticios_icms", "Criar itens provisórios da NFC-e pelos "
         "XMLs…", "gerar_c170_ficticios_icms", ICMS, GRUPO_XML,
         pronta=False, descricao=(
             "A NFC-e não traz itens no arquivo. Cria itens provisórios pelos "
             "XMLs para refazer o resumo de ICMS; remova-os antes de mandar "
             "ao PVA.")),
    Acao("act_remover_ficticios_icms", "Remover os itens provisórios da "
         "NFC-e", "remover_c170_ficticios_icms", ICMS, GRUPO_XML,
         pronta=False, descricao=(
             "Tira os itens provisórios criados pelos XMLs e devolve a NFC-e "
             "à forma resumida. Necessário antes de mandar ao PVA.")),
    Acao("act_importar_xml", "Montar o resumo da NFC-e pelos XMLs (C175)…",
         "importar_xml_c175", CONTRIB, GRUPO_XML, pronta=False, descricao=(
             "Refaz o resumo de PIS/COFINS de cada NFC-e somando os itens "
             "dos XMLs dos cupons.")),
    Acao("act_organizar_xmls", "Organizar os XMLs de compra em pastas",
         "organizar_xmls", SEMPRE, GRUPO_XML, modos=(_modos.FULL,),
         descricao=(
             "Separa a pasta de entrada por CNPJ e mês. Havendo XMLs além do "
             "prazo de guarda, mostra a lista e pede confirmação antes de "
             "apagar.")),

    # ---- 2. ICMS Direto
    Acao("act_credito_st", "Tirar o crédito de ICMS das compras com ST…",
         "zerar_credito_icms_st", ICMS, GRUPO_ICMS, descricao=(
             "Compra para revenda com ICMS retido por substituição (CFOP "
             "1403/2403, CST x10/x70) não dá crédito do ICMS próprio: zera "
             "base e valor desses itens e refaz os totais.")),
    Acao("act_recalc_icms", "Recalcular o ICMS de cada item (C170)…",
         "recalcular_icms", ICMS, GRUPO_ICMS, descricao=(
             "Refaz a base e o valor do ICMS dos itens pela alíquota e pela "
             "redução de base informadas.")),
    Acao("act_recalc_c190_massa", "Refazer o resumo de ICMS das notas "
         "(C190)…", "recalcular_c190_massa", ICMS, GRUPO_ICMS, descricao=(
             "Refaz o resumo de ICMS só nas notas em que ele não bate com os "
             "itens ou está sem a redução de base. As notas certas não são "
             "tocadas.")),
    Acao("act_apuracao_icms", "Refazer a apuração do ICMS do mês (E110)",
         "recalcular_apuracao_icms", ICMS, GRUPO_ICMS, descricao=(
             "Soma de novo os débitos e créditos do mês a partir dos resumos "
             "e recalcula o saldo a recolher ou a transportar.")),

    # ---- 3. PIS/COFINS Direto
    Acao("act_verificar_cst", "Conferir o CST de PIS/COFINS pelo NCM…",
         "verificar_cst_ncm", CONTRIB, GRUPO_PIS_COFINS, descricao=(
             "Compara o CST dos itens com as tabelas da Receita (monofásicos "
             "e alíquota zero) e aponta os que estão diferentes.")),
    Acao("act_alterar_pis_cofins", "Trocar CST e alíquota de PIS/COFINS em "
         "lote…", "alterar_pis_cofins", CONTRIB, GRUPO_PIS_COFINS,
         descricao=(
             "Altera CST, alíquota e base de PIS/COFINS dos itens escolhidos "
             "por filtro — entradas ou saídas, notas, modelo, CST atual — e "
             "refaz os totais das notas.")),
    Acao("act_regenerar_c175_65", "Refazer o resumo da NFC-e a partir dos "
         "itens (C175)…", "regenerar_c175_65", CONTRIB, GRUPO_PIS_COFINS,
         pronta=False, descricao=(
             "Depois de corrigir os itens provisórios da NFC-e, refaz o "
             "resumo de PIS/COFINS com eles e remove os provisórios.")),
    Acao("act_recalc_m", "Refazer a apuração de PIS/COFINS do mês "
         "(bloco M)…", "recalcular_bloco_m", CONTRIB, GRUPO_PIS_COFINS,
         descricao=(
             "Recalcula a apuração e os créditos de PIS/COFINS a partir das "
             "notas, conforme o regime informado no arquivo.")),

    # ---- 4. Empresa e regime
    # as rotinas valem para os dois leiautes desde que o ICMS/IPI ganhou as
    # suas (CSOSN no CST, código de receita)
    Acao("act_empresa", "Dados da empresa e regime de tributação…",
         "configurar_empresa", ARQUIVO, GRUPO_EMPRESA, descricao=(
             "Regime (cumulativo ou não cumulativo), alíquotas e as correções "
             "automáticas que valem para esta empresa, como converter o "
             "CSOSN do Simples em CST.")),

    # ---- 5. Cadastros (ERP: só leitura do banco)
    Acao("act_0200_erp", "Atualizar produtos pelo ERP (0200)…",
         "atualizar_0200_erp", ARQUIVO, GRUPO_CADASTROS, pronta=False,
         descricao=(
             "Lê o cadastro de produtos do ERP e atualiza NCM, CEST, código "
             "de barras e tipo do item, mostrando antes o que muda."),
         modos=(_modos.COMPANION, _modos.FULL)),
    Acao("act_0150_erp", "Atualizar clientes e fornecedores pelo ERP "
         "(0150)…", "atualizar_0150_erp", ARQUIVO, GRUPO_CADASTROS,
         pronta=False, descricao=(
             "Lê o cadastro de clientes e fornecedores do ERP e atualiza "
             "nome, endereço e documentos, mostrando antes o que muda."),
         modos=(_modos.COMPANION, _modos.FULL)),
    Acao("act_cod_gen", "Preencher o gênero do produto pelo NCM…",
         "preencher_cod_gen", ICMS, GRUPO_CADASTROS, descricao=(
             "Preenche o gênero do item (COD_GEN) com os dois primeiros "
             "dígitos do NCM, onde estiver em branco.")),
    Acao("act_cod_cta", "Preencher a conta contábil que falta…",
         "preencher_cod_cta", ARQUIVO, GRUPO_CADASTROS, descricao=(
             "Coloca a conta contábil nos registros que estão sem ela — "
             "obrigatória em parte das empresas e comum de faltar no "
             "inventário.")),
    Acao("act_itens_sem_ref", "Produtos cadastrados que nenhuma nota usa…",
         "itens_sem_referencia", ARQUIVO, GRUPO_CADASTROS, descricao=(
             "Lista os produtos do cadastro (0200) que não aparecem em "
             "nenhuma nota nem no inventário. O PVA pede que não fiquem; a "
             "remoção é escolhida na lista.")),

    # ---- 6. Notas
    Acao("act_alterar_datas", "Alterar datas de emissão e de "
         "entrada/saída…", "alterar_datas", ARQUIVO, GRUPO_NOTAS,
         descricao=(
             "Troca as datas das notas escolhidas por um filtro de data.")),
    Acao("act_fundir_chaves", "Juntar resumos repetidos na mesma nota…",
         "fundir_chaves_repetidas", ARQUIVO, GRUPO_NOTAS, descricao=(
             "Quando a mesma nota tem duas linhas de resumo com a mesma "
             "chave (CST, CFOP, alíquota), soma as duas numa só. Mostra cada "
             "caso antes.")),

    # ---- 7. Inventário
    Acao("act_importar_inventario", "Importar o inventário de estoque "
         "(bloco H)…", "importar_inventario", ICMS, GRUPO_INVENTARIO,
         descricao=(
             "Lê o estoque de uma planilha ou do ERP e monta o inventário do "
             "bloco H, cadastrando os produtos que ainda não existem.")),

    # ---- Configurações
    Acao("act_correlacoes_cfop", "Correlações de CFOP (entradas)…",
         "editar_correlacoes_cfop", SEMPRE, MENU_CONFIG),
    Acao("act_sistemas_erp", "Sistemas ERP (conexões e mapeamento)…",
         "sistemas_erp", SEMPRE, MENU_CONFIG, pronta=False,
         modos=(_modos.COMPANION, _modos.FULL)),
    Acao("act_base_referencia", "Base de referência…",
         "mostrar_base_referencia", SEMPRE, MENU_CONFIG),
    Acao("act_pasta_pva", "Pasta dos PVAs (para o Abrir no PVA)…",
         "escolher_pasta_pva", SEMPRE, MENU_CONFIG),
    Acao("act_limpar_versoes", "Limpar versões antigas…", "limpar_versoes",
         SEMPRE, MENU_CONFIG, modos=(_modos.COMPANION, _modos.FULL)),
    Acao("act_modo", "Modo de execução…", "escolher_modo", SEMPRE,
         MENU_CONFIG, so_instalado=True),
    Acao("act_organizacao_xml", "Organização dos XMLs…",
         "configurar_organizacao_xml", SEMPRE, MENU_CONFIG,
         modos=(_modos.FULL,)),

    # ---- barra, depois de Ferramentas: o fim do caminho
    # o catálogo inteiro, por grupo, com o que cada ferramenta faz — e o que
    # está em construção (pedido da pessoa: quem não domina o SPED precisa
    # saber o que esperar antes de clicar)
    Acao("act_guia", "Guia das ferramentas", "guia_das_ferramentas", SEMPRE,
         BARRA, descricao="O que cada ferramenta faz, agrupado por "
         "assunto, e o que ainda está em construção."),
    Acao("act_abrir_pva", "Abrir no PVA", "abrir_no_pva", COM_PVA, BARRA),
)

# o rótulo do tema anuncia o destino ("Tema escuro" no tema claro), por isso
# é a janela que o escreve; a ação em si é uma linha como as outras
ACAO_TEMA = Acao("act_tema", "Tema", "alternar_tema", SEMPRE, BARRA,
                 separador=True)

# (chave, título) dos grupos de ferramentas, na ordem: submenus de
# Ferramentas e seções da tela do Quick. Grupo sem ferramenta não entra
# (o CIAP, por ora): nada de "em breve".
GRUPOS = ((GRUPO_XML, "XMLs"),
          (GRUPO_ICMS, "ICMS Direto"),
          (GRUPO_PIS_COFINS, "PIS/COFINS Direto"),
          (GRUPO_EMPRESA, "Empresa e regime"),
          (GRUPO_CADASTROS, "Cadastros"),
          (GRUPO_NOTAS, "Notas"),
          (GRUPO_INVENTARIO, "Inventário"))
MENUS = GRUPOS + ((MENU_CONFIG, "Configurações"),)

# as ações da barra que vêm depois do botão Ferramentas
DEPOIS_DO_MENU = ("act_guia", "act_abrir_pva")

# o que está previsto e ainda não existe: só no Guia das ferramentas, nunca
# como cartão ou item de menu ("em breve" seria um clique frustrado)
EM_CONSTRUCAO = (
    ("XMLs", "Uma leitura só dos XMLs e a comparação geral com o arquivo e "
             "o regime da empresa."),
    ("ICMS Direto", "Trocar CST e alíquota de ICMS em lote."),
    ("PIS/COFINS Direto", "Comparar o SPED ICMS com o SPED PIS/COFINS."),
    ("Cadastros", "Plano de contas."),
    ("Notas", "CFOP, tipo de emissão, situação especial, modelo e série, "
              "conferir cancelamento, excluir movimentos duplicados."),
    ("CIAP", "Controle do crédito do ativo imobilizado."),
)


def visiveis(versao=None, modo=_modos.FULL):
    """As ações da versão em curso no `modo`: numa release, só as prontas.
    No executável portátil some a troca de modo (o modo é o do
    executável; quem troca é o instalador)."""
    from sped_tables import version
    from sped_tables.infra import dados
    portatil = dados.portatil()
    do_modo = tuple(a for a in ACOES if modo in a.modos
                    and not (portatil and a.so_instalado))
    if version.e_release(versao):
        return tuple(a for a in do_modo if a.pronta)
    return do_modo


def habilitada(acao, layout, tem_pva=False):
    """A ação vale para o estado atual? `layout` é None sem arquivo aberto."""
    if acao.quando == SEMPRE:
        return True
    if layout is None:
        return False
    if acao.quando == ARQUIVO:
        return True
    if acao.quando == COM_PVA:
        return bool(tem_pva)
    return acao.quando == layout


def aparece(acao, layout):
    """A ação fica no menu? A de um leiaute some quando o arquivo aberto é
    do outro; sem arquivo, tudo aparece."""
    if acao.quando not in (ICMS, CONTRIB) or layout is None:
        return True
    return acao.quando == layout


def nome(acao):
    """O nome da ferramenta sem as reticências (cartão, título da janela)."""
    return acao.rotulo.rstrip("…").strip()


def dica(acao):
    """A descrição como dica: em rich text, que o Qt quebra em linhas (a
    dica de texto puro vira uma faixa da largura da tela)."""
    if not acao.descricao:
        return ""
    return "<p>%s</p>" % html.escape(acao.descricao)


def por_atributo(atributo):
    return next(a for a in ACOES + (ACAO_TEMA,) if a.atributo == atributo)
