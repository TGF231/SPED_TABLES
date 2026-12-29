# -*- coding: utf-8 -*-
"""Cadastro do usuário gravado em disco: empresas e correlações de CFOP.

As regras (o que é uma `Empresa`, como se normaliza uma correlação) ficam no
domínio; aqui só se lê e grava o JSON na pasta de dados (`dados`). Até a
0.52.0 essa leitura morava dentro dos próprios módulos de regra, que por
isso dependiam do disco.

Arquivo ausente ou corrompido nunca impede o programa de abrir: vira
cadastro vazio (empresas) ou a tabela padrão (correlações). A gravação é
atômica (`dados.gravar_json`).
"""


from sped_tables.dominio import conferencia
from sped_tables.dominio import empresas
from sped_tables.infra import dados

ARQUIVO_EMPRESAS = "empresas.json"
ARQUIVO_CORRELACOES = "correlacoes_cfop.json"


def _ler_json(caminho):
    """Objeto JSON do arquivo; ilegível é guardado à parte e avisado
    (`dados.ler_json_do_usuario`) — nunca vira vazio para ser
    sobrescrito."""
    return dados.ler_json_do_usuario(caminho, dict)


# ------------------------------------------------------------- empresas
def caminho_empresas(caminho=None):
    """Onde fica o cadastro. Empacotado, em %APPDATA% (ver `dados`)."""
    return caminho or dados.caminho(ARQUIVO_EMPRESAS)


def carregar_empresas(caminho=None):
    """`{cnpj: Empresa}`; vazio se o arquivo faltar. Ilegível, ele é
    guardado como `.corrompido-…` antes — senão cadastrar uma empresa
    gravaria por cima do cadastro inteiro."""
    bruto = _ler_json(caminho_empresas(caminho))
    if bruto is None:
        return {}
    mapa = {}
    for cnpj, registro in bruto.items():
        emp = empresas.de_registro(cnpj, registro)
        if emp is not None:
            mapa[emp.cnpj] = emp
    return mapa


def salvar_empresas(mapa, caminho=None):
    cam = caminho_empresas(caminho)
    serial = {cnpj: empresas.para_registro(mapa[cnpj])
              for cnpj in sorted(mapa)}
    dados.gravar_json(cam, serial)
    return cam


# o que se responde nas telas de validação, fora do formulário da empresa
RESPOSTAS = ("aceitos", "aliquotas_internas")


def manter_respostas(mapa):
    """Antes de gravar um `mapa` que ficou na memória de uma tela: as
    respostas da validação são as que estão em disco. A tela aberta antes de
    a pessoa marcar um caso como certo gravaria por cima dele."""
    em_disco = carregar_empresas()
    for cnpj in mapa.keys() & em_disco.keys():
        for campo in RESPOSTAS:
            setattr(mapa[cnpj], campo, getattr(em_disco[cnpj], campo))


# ------------------------------------------------------ correlações CFOP
# ---------------------------------------------- Companion: uma empresa só
def empresa_unica():
    """A empresa do Companion: a do `companion_cnpj` da configuração, se
    ela ainda está no cadastro (apagada, é como se não houvesse)."""
    from sped_tables.infra import config
    cnpj = str(config.ler().get("companion_cnpj") or "")
    return carregar_empresas().get(cnpj) if cnpj else None


def definir_empresa_unica(empresa):
    """Grava a empresa no cadastro e a marca como a do Companion. Trocar
    de empresa é decisão da pessoa: quem pergunta é a interface."""
    from sped_tables.infra import config
    manter_respostas({empresa.cnpj: empresa})
    mapa = carregar_empresas()
    mapa[empresa.cnpj] = empresa
    salvar_empresas(mapa)
    config.gravar(companion_cnpj=empresa.cnpj)


def caminho_correlacoes(caminho=None):
    return caminho or dados.caminho(ARQUIVO_CORRELACOES)


def carregar_correlacoes(caminho=None):
    """`{cfop_saida: {cfops_entrada}}`; a tabela padrão se não houver
    arquivo (ou se ele estiver corrompido)."""
    bruto = _ler_json(caminho_correlacoes(caminho))
    # JSON válido no formato errado (uma lista, por exemplo) impedia a
    # janela principal de nascer; agora ele é guardado à parte e avisado
    if bruto is None:
        bruto = conferencia.CORRELACOES_CFOP_PADRAO
    return conferencia.normalizar_correlacoes(bruto)


def salvar_correlacoes(mapa, caminho=None):
    """Grava num JSON legível (listas ordenadas)."""
    serial = {k: sorted(v) for k, v in sorted(mapa.items())}
    return dados.gravar_json(caminho_correlacoes(caminho), serial)
