# -*- coding: utf-8 -*-
"""Ler pastas de XMLs com o trabalho repartido entre processos.

O domínio (`xml_fiscal`) sabe ler e montar o lote; aqui ele recebe o leitor
paralelo (`infra.paralelo`). Toda leitura de pasta do programa passa por
este módulo — a tela, a geração pelos XMLs e as conferências —, com
andamento (`progresso(feitos, total)`) e cancelamento (`cancelar()`, que
levanta `paralelo.Cancelado`).
"""

import os

from sped_tables.dominio import xml_fiscal as xf
from sped_tables.infra import paralelo


def _leitor(progresso, cancelar):
    def ler(caminhos):
        return paralelo.em_lotes(xf.ler_arquivos, caminhos,
                                 progresso=progresso, cancelar=cancelar)
    return ler


def ler_pasta_fiscal(pasta, progresso=None, cancelar=None, recursivo=True):
    """`xml_fiscal.Lote` da pasta e das subpastas."""
    return xf.ler_pasta_fiscal(pasta, recursivo,
                               ler=_leitor(progresso, cancelar))


def ler_pasta(pasta, progresso=None, cancelar=None):
    """`(nfes, erros)` dos XMLs da pasta, sem subpastas."""
    return xf.ler_pasta(pasta, ler=_leitor(progresso, cancelar))


# ------------------------------------------------- por fontes e empresa
def ler_fontes(fontes, cnpj, periodo=None, progresso=None, cancelar=None,
               erp_cfg=None):
    """O `Lote` dos XMLs da empresa `cnpj` em todas as `fontes`
    (`fontes_xml.FonteXml`: pastas e conexões do ERP), na ordem delas.

    * **Uma vez cada documento:** tudo passa por um único `montar_lote`, que
      descarta o repetido pela chave (e, sem chave, por emitente + série +
      número + valor) — a mesma nota na pasta e no banco conta uma vez.
    * **Só a empresa:** o XML de outra empresa é reconhecido pela sonda e
      não é lido (`Lote.ignorados_por_empresa` conta); o índice
      (`infra.indice_xml`) evita até abrir, da segunda vez, o que já se sabe
      ser de outra. Evento de cancelamento entra quando é de documento que
      entrou ou emitido pela empresa.
    * **Fonte que falha não derruba as outras:** pasta que sumiu, banco
      fora do ar ou conexão que não existe mais vão para `Lote.erros` como
      `("fonte <descrição>", motivo)`, e o resto é lido.

    `periodo` é `(DT_INI, DT_FIN)` em DDMMAAAA: só o banco do ERP o usa
    (a pasta traz tudo, e quem gera separa o período)."""
    from sped_tables.aplicacao import erp as caso_erp
    from sped_tables.dominio import xml_fiscal as xf_
    cnpj = "".join(c for c in str(cnpj or "") if c.isdigit())
    lidos, falhas = [], []
    contagem = {"fora": 0}
    for fonte in fontes:
        try:
            if fonte.tipo == "pasta":
                inacessiveis = []
                lidos += _lidos_da_pasta_da_empresa(
                    fonte.destino, cnpj, contagem, progresso, cancelar,
                    inacessiveis)
                if inacessiveis:
                    falhas.append((
                        "fonte %s" % fonte.descricao(),
                        "leitura incompleta: %d subpasta(s) inacessível(is) "
                        "— %s" % (len(inacessiveis), ", ".join(
                            os.path.relpath(c, fonte.destino)
                            for c, _m in inacessiveis[:5]))))
            else:
                if erp_cfg is None:
                    erp_cfg = caso_erp.carregar()
                conexao = next((c for c in erp_cfg.conexoes
                                if c.nome == fonte.destino), None)
                if conexao is None:
                    raise ValueError("a conexão não está mais cadastrada "
                                     "em Conexões com sistemas")
                ini, fim = periodo or (None, None)
                if not ini or not fim:
                    raise ValueError("o banco do ERP precisa do período")
                lidos += caso_erp.lidos_do_erp(
                    erp_cfg, conexao, ini, fim, progresso, cancelar,
                    cnpj=cnpj, contagem=contagem)
        except paralelo.Cancelado:
            raise
        except Exception as exc:                            # noqa: BLE001
            falhas.append(("fonte %s" % fonte.descricao(), str(exc)))
    lote = xf_.montar_lote(lidos, empresa=cnpj)
    lote.erros = falhas + lote.erros
    lote.ignorados_por_empresa = contagem["fora"]
    chaves = {d.chave for d in lote.documentos}
    lote.eventos = [e for e in lote.eventos
                    if e.chave in chaves or e.chave[6:20] == cnpj]
    return lote


def fontes_organizadas(org, cnpj):
    """No Full System com a organização ligada, a pasta já organizada da
    empresa (`<raiz>/<CNPJ>`) — vazio sem organização ou sem a pasta."""
    if org is None:
        return []
    from sped_tables.dominio.fontes_xml import FonteXml
    pasta = os.path.join(org.raiz, cnpj)
    return [FonteXml("pasta", pasta)] if os.path.isdir(pasta) else []


def contar_no_indice(pasta, cnpj):
    """Quantos documentos da pasta o índice (`infra.indice_xml`) já sabe
    serem da empresa — numa consulta, **sem percorrer a pasta**: a tela
    inicial não pode travar numa pasta de rede com milhares de XMLs. O que
    ainda não foi lido não conta; *Reler* o lê."""
    from sped_tables.infra import indice_xml
    with indice_xml.abrir() as indice:
        return indice.contar(pasta, cnpj)


def descrever(fontes, lote):
    """O que a tela mostra do lote lido por fontes: de onde, quantos
    documentos, quantos repetidos, quantos de outras empresas e quantas
    fontes falharam."""
    fontes = list(fontes)
    onde = (fontes[0].descricao() if len(fontes) == 1
            else "%d fontes" % len(fontes))
    n = len(lote.nfes) + len(lote.sem_chave) + len(lote.ctes)
    partes = ["%s documento(s)" % _milhar(n)]
    if lote.repetidos:
        partes.append("%s repetido(s)" % _milhar(len(lote.repetidos)))
    if lote.ignorados_por_empresa:
        partes.append("%s de outras empresas ignorado(s)"
                      % _milhar(lote.ignorados_por_empresa))
    texto = "%s — %s" % (onde, ", ".join(partes))
    falhas = falhas_de_fonte(lote)
    if falhas:
        texto += "; %d fonte(s) com falha" % len(falhas)
    return texto


def falhas_de_fonte(lote):
    """`[(fonte, motivo)]` das fontes que não puderam ser lidas."""
    return [(f, m) for f, m in lote.erros if f.startswith("fonte ")]


def _milhar(n):
    return "{:,}".format(n).replace(",", ".")


def _lidos_da_pasta_da_empresa(pasta, cnpj, contagem, progresso, cancelar,
                               inacessiveis=None):
    """`[(nome, documento, erro)]` da pasta, só da empresa."""
    from sped_tables.infra import indice_xml
    if not os.path.isdir(pasta):
        raise FileNotFoundError("a pasta não existe ou não está acessível")
    lidos, pendentes = [], []
    with indice_xml.abrir() as indice:
        for cam in xf.listar_xmls(pasta, inacessiveis=inacessiveis):
            nome = os.path.relpath(cam, pasta)
            try:
                st = os.stat(cam)
            except OSError as exc:
                lidos.append((nome, None, "não foi possível ler: %s" % exc))
                continue
            sabido = indice.consultar(cam, st.st_size, st.st_mtime_ns)
            if sabido is not None and sabido[0] != "evento" \
                    and cnpj not in sabido[1]:
                contagem["fora"] += 1
                continue
            # já se sabe que é dela: lê direto, sem sondar de novo
            pendentes.append((cam, nome, st, sabido is not None
                              and sabido[0] != "evento"))
        res = paralelo.em_lotes(
            xf.ler_arquivos_da_empresa,
            [(cam, cnpj, dela) for cam, _n, _s, dela in pendentes],
            progresso=progresso, cancelar=cancelar)
        for (cam, nome, st, _d), (doc, erro, tipo, cnpjs, fora) in zip(
                pendentes, res):
            if tipo and cnpjs is not None:
                indice.guardar(cam, st.st_size, st.st_mtime_ns, tipo, cnpjs)
            if fora:
                contagem["fora"] += 1
                continue
            lidos.append((nome, doc, erro))
    return lidos
