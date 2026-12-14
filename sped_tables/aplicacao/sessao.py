# -*- coding: utf-8 -*-
"""Caso de uso: o arquivo aberto — abrir, salvar, fechar.

Cada operação junta três coisas que a janela fazia sozinha: o documento
(`SpedDocument`), o caminho no disco e a cópia no acervo (`infra.arquivos`).
A regra que atravessa as três fica aqui, testável sem tela:

* **arquivar nunca impede abrir nem salvar.** Pasta sem permissão, disco
  cheio: a falha do acervo vira um aviso, não um erro;
* **salvar só limpa o "alterado" se gravou.** Falha na gravação propaga
  (a mensagem do `salvar` diz a linha e o caractere) e o estado não muda;
* **fechar esquece tudo** — documento, caminho, alteração e os XMLs;
* **a sessão sabe de qual versão partiu** (`versao`): é contra ela que o
  salvamento calcula as alterações, e restaurar uma versão antiga mantém a
  base, para que o registro diga o que a restauração mudou;
* **salvar não grava por cima do que mudou no disco:** se o arquivo não é
  mais o que a sessão leu ou gravou por último (alterado fora, em outra
  janela, ou pelas correções levadas do SPED do outro imposto), levanta
  `ArquivoMudouPorFora`; a interface pergunta e repete com `sobrescrever`.
  A conferência é pelo SHA-256 guardado na própria sessão, não pela versão
  do acervo — arquivamento que falhou não pode virar falso alarme;
* **a sessão guarda os fatos em comum com o SPED do outro imposto**
  (`fatos_base`, tirados ao abrir e a cada salvamento — restaurar não os
  troca, e o que a restauração desfez também é levado; sem acervo, nem
  são tirados): o salvamento deriva deles as
  correções a levar (`mudancas_do_salvamento`), sem depender do arquivo
  da versão, que a limpeza pode ter apagado;
* **os XMLs do período são lidos uma vez por arquivo.** Toda conferência e
  correção pelos XMLs usa o mesmo lote (`xmls`, de `origem_xmls`); pedir a
  pasta de novo a cada função era a maior fonte de ida e volta da tela.
"""

import os

from sped_tables.dominio import alteracoes as alt
from sped_tables.dominio import comparacao_impostos as ci
from sped_tables.dominio.sped_model import SpedDocument
from sped_tables.infra import arquivos
from sped_tables.infra import falhas
from sped_tables.infra import versoes


class Resultado:
    """O que a interface precisa mostrar depois de abrir ou salvar."""

    def __init__(self, caminho, entrada=None, aviso=""):
        self.caminho = caminho
        self.entrada = entrada        # item do índice do acervo, ou None
        self.aviso = aviso            # texto para a barra de status

    @property
    def periodo(self):
        return (self.entrada or {}).get("periodo", "")


class ArquivoMudouPorFora(Exception):
    """O arquivo no disco não é mais a versão de que a sessão partiu."""


def _fatos_por_estab(doc):
    return {c: ci.fatos(doc, c) for c in ci.estabelecimentos(doc) if c}


class Sessao:
    """Estado do arquivo aberto na janela."""

    def __init__(self, arquivar=True):
        # o Quick (sem cadastro de empresa) não guarda cópia do arquivo
        self.arquivar = arquivar
        self.doc = None
        self.caminho = ""
        self.alterado = False
        self._esquecer_versao()
        self.esquecer_xmls()
        self.fatos_base = {}              # CNPJ do estabelecimento → Fatos
        self.mudancas_do_salvamento = {}  # CNPJ → [Mudanca]
        self._sha_disco = ""              # do arquivo lido ou gravado

    def _esquecer_versao(self):
        self.versao = None            # número da versão de que a sessão partiu
        self.restaurada = None        # versão trazida de volta por restaurar
        self.acoes = []               # rótulos das ações desde o salvamento

    def esquecer_xmls(self):
        self.xmls = None              # xml_fiscal.Lote do período
        self.origem_xmls = ""         # "pasta …" ou "ERP …", para a tela

    def guardar_xmls(self, lote, origem):
        self.xmls, self.origem_xmls = lote, origem

    @property
    def aberta(self):
        return self.doc is not None

    # ------------------------------------------------------------ operações
    def abrir(self, caminho):
        """Lê o SPED e guarda a cópia do período. Erro de leitura propaga
        (o arquivo não abriu); erro do acervo vira aviso."""
        doc = SpedDocument.carregar(caminho)
        self.doc, self.caminho, self.alterado = doc, caminho, False
        self._esquecer_versao()
        self.esquecer_xmls()
        self.fatos_base = self._fatos(doc)
        self.mudancas_do_salvamento = {}
        self._lembrar_disco(caminho)
        entrada, aviso = self._arquivar("abertura", caminho)
        self.versao = (entrada or {}).get("versao")
        if entrada is None and not aviso:
            aviso = "Arquivo sem CNPJ no 0000: não foi arquivado no histórico."
        return Resultado(caminho, entrada, aviso)

    def salvar(self, caminho=None, descartar_invalidas=False,
               sobrescrever=False):
        """Grava (atomicamente — ver `SpedDocument.salvar`) e atualiza a
        cópia do período. Sem caminho, grava onde o arquivo está.

        Arquivo com linhas fora do formato levanta `LinhasInvalidas`: quem
        chama pergunta ao usuário e, com o sim, repete com
        `descartar_invalidas=True`.
        """
        if self.doc is None:
            raise ValueError("Nenhum arquivo aberto.")
        destino = caminho or self.doc.caminho or self.caminho
        if not destino:
            raise ValueError("O arquivo ainda não tem onde ser gravado.")
        if not sobrescrever:
            self._conferir_disco(destino)
        self.doc.salvar(destino, descartar_invalidas=descartar_invalidas)
        if descartar_invalidas:
            falhas.log.warning("gravado sem %d linha(s) fora do formato: %s",
                               len(self.doc.linhas_invalidas), destino)
            self.doc.linhas_invalidas = []
        self.caminho = destino
        self.alterado = False
        self._lembrar_disco(destino)
        atual = self._fatos(self.doc)
        self.mudancas_do_salvamento = {
            c: ci.mudancas(self.fatos_base[c], f) for c, f in atual.items()
            if c in self.fatos_base}
        self.fatos_base = atual
        entrada, aviso = self._arquivar(
            "salvamento", destino, base=self.versao,
            restaurada=self.restaurada, acoes=self.acoes)
        if entrada is not None:
            self.versao = entrada.get("versao")
            self.restaurada, self.acoes = None, []
        return Resultado(destino, entrada, aviso)

    def _fatos(self, doc):
        """Fatos em comum com o outro imposto — só com acervo: sem ele
        (Quick) não há outro arquivo para onde levar correções."""
        return _fatos_por_estab(doc) if self.arquivar else {}

    def _lembrar_disco(self, caminho):
        """Guarda o SHA-256 do que está no disco (só com acervo: o Quick
        não confere)."""
        self._sha_disco = ""
        if self.arquivar:
            try:
                self._sha_disco = versoes.sha256(caminho)
            except OSError:
                pass

    def _conferir_disco(self, destino):
        """`ArquivoMudouPorFora` se o próprio arquivo aberto não é mais, no
        disco, o que a sessão leu ou gravou por último."""
        if not self._sha_disco or not os.path.isfile(destino) or \
                os.path.normcase(os.path.abspath(destino)) != \
                os.path.normcase(os.path.abspath(self.caminho or "")):
            return
        if versoes.sha256(destino) != self._sha_disco:
            raise ArquivoMudouPorFora(
                "%s mudou no disco desde que foi aberto (alterado fora do "
                "programa, em outra janela ou pelas correções levadas do "
                "SPED do outro imposto)." % os.path.basename(destino))

    def fechar(self):
        self.doc = None
        self.caminho = ""
        self.alterado = False
        self._esquecer_versao()
        self.esquecer_xmls()
        self.fatos_base = {}
        self.mudancas_do_salvamento = {}
        self._sha_disco = ""

    def marcar_alterado(self, acao=""):
        """Marca alteração pendente; `acao` é o rótulo de quem alterou, que
        vai para o registro da próxima versão."""
        self.alterado = True
        if acao and acao not in self.acoes:
            self.acoes.append(acao)

    # ------------------------------------------------------------ versões
    def chave(self):
        """`(cnpj, layout, periodo)` do arquivo aberto, ou None."""
        if self.doc is None:
            return None
        cnpj, _nome, layout, periodo = arquivos.identificar(self.doc)
        return (cnpj, layout, periodo) if cnpj else None

    def versoes(self):
        chave = self.chave()
        return versoes.listar(*chave) if chave else []

    def restaurar(self, numero):
        """Traz a versão `numero` para o editor, como alteração pendente do
        arquivo aberto. Salvar grava no caminho de sempre e cria uma versão
        de restauração; a base continua a versão que estava aberta."""
        chave = self.chave()
        if chave is None:
            raise ValueError("Nenhum arquivo aberto com CNPJ no 0000.")
        copia = versoes.caminho(*chave, numero)
        if not os.path.isfile(copia):
            raise FileNotFoundError(
                "A versão %d não tem mais o arquivo: a limpeza o apagou. "
                "As alterações dela continuam no histórico." % numero)
        doc = SpedDocument.carregar(copia)
        doc.caminho = self.caminho
        # `fatos_base` continua o do disco: o salvamento oferece levar ao
        # outro arquivo o que a restauração desfez
        self.doc, self.alterado, self.restaurada = doc, True, numero

    # ----------------------------------------------------------- consultas
    def identificacao(self):
        """`{nome, periodo, leiaute, arquivo}` para títulos e barras."""
        if self.doc is None:
            return {}
        try:
            _cnpj, nome, layout, periodo = arquivos.identificar(self.doc)
        except Exception:                                   # noqa: BLE001
            nome = periodo = ""
            layout = self.doc.layout
        return {
            "nome": nome,
            "periodo": arquivos.formatar_periodo(periodo) if periodo else "",
            "leiaute": ("EFD Contribuições" if layout == "CONTRIB"
                        else "EFD ICMS/IPI"),
            "arquivo": os.path.basename(self.caminho or ""),
        }

    def copia_de_emergencia(self):
        """Cópia em `recuperacao/` quando há alteração pendente (chamada pelo
        fallback de exceções). Devolve o caminho, ou None."""
        if self.doc is None or not self.alterado:
            return None
        return falhas.gravar_emergencia(self.doc, self.caminho)

    # --------------------------------------------------------------- acervo
    def _arquivar(self, motivo, caminho, **versao):
        """`(entrada, aviso)` — arquivar é conveniência e nunca levanta."""
        if not self.arquivar:
            return None, ""
        try:
            return arquivos.arquivar(self.doc, caminho, motivo=motivo,
                                     **versao), ""
        except Exception as exc:                            # noqa: BLE001
            falhas.log.warning("acervo: %s", exc)
            return None, "Não foi possível arquivar a cópia interna: %s" % exc


def layout_do_caminho(caminho, linhas=5000):
    """"CONTRIB" ou "ICMS" pelas primeiras linhas, sem carregar o arquivo
    inteiro ('' se não der para ler) — o Companion decide antes de abrir."""
    from sped_tables.dominio.sped_layouts import detectar_layout
    try:
        with open(caminho, "r", encoding="latin-1", newline="") as fh:
            amostra = [ln.strip() for _n, ln in zip(range(linhas), fh)]
    except OSError:
        return ""
    return detectar_layout(amostra)


def cnpj_do_caminho(caminho, linhas=64):
    """O CNPJ do 0000 lido das primeiras linhas do arquivo, sem carregá-lo
    inteiro ('' se não achar) — o Companion confere a empresa **antes** de
    abrir. O CNPJ é o primeiro campo de 14 dígitos válido do 0000 (a
    posição muda de um leiaute para o outro)."""
    from sped_tables.dominio import empresas
    try:
        with open(caminho, "rb") as fh:
            for _n, bruto in zip(range(linhas), fh):
                linha = bruto.removeprefix(b"\xef\xbb\xbf").decode(
                    "latin-1").strip()
                if not linha.startswith("|0000|"):
                    continue
                for campo in linha.split("|")[2:]:
                    if len(campo) == 14 and campo.isdigit() \
                            and empresas.cnpj_valido(campo):
                        return campo
                return ""
    except OSError:
        pass
    return ""


def comparar_versoes(cnpj, layout, periodo, a, b):
    """O que mudou da versão `a` para a `b` do período."""
    caminhos = []
    for n in (a, b):
        c = versoes.caminho(cnpj, layout, periodo, n)
        if not os.path.isfile(c):
            raise FileNotFoundError(
                "A versão %d não tem mais o arquivo: a limpeza o apagou. "
                "Dá para ver as alterações dela, mas não comparar." % n)
        caminhos.append(c)
    return alt.comparar(alt.linhas_de(caminhos[0]),
                        alt.linhas_de(caminhos[1]), layout)
