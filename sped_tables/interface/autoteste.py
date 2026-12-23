# -*- coding: utf-8 -*-
"""Autoteste do pacote: o roteiro 2.2 do docs/TESTES.md que dá para automatizar.

    "SPED Tables.exe" --autoteste relatorio.json [arquivo.txt]

Confere, **de dentro do executável**, o que só o empacotamento quebra e a
suíte (que roda do código-fonte) não vê: a tradução do Qt que o PyInstaller
não inclui sozinho, o ícone e as correlações que viajam como recurso, o
`openpyxl` opcional, a instalação da pasta de dados, o registro de falhas e,
com um arquivo, abrir → salvar → reabrir com a cópia no acervo.

**Nunca toca nos dados de quem usa o programa:** sem `SPED_TABLES_DADOS` no
ambiente, a pasta de dados vira uma temporária antes de qualquer outra coisa
— senão o arquivo aberto aqui iria parar no acervo de verdade. Pela mesma
razão o relatório não leva nome, CNPJ nem caminho do arquivo: só contagens.

Devolve 0 quando tudo passou e 1 quando algo falhou; o detalhe vai no JSON
(o executável não tem console).
"""

import json
import os
import shutil
import sys
import tempfile
import traceback

from sped_tables.version import __version__

# texto que a tradução pt-BR do Qt dá ao botão "Yes" das caixas de mensagem
_BOTOES = {"&Yes": "&Sim", "Cancel": "Cancelar", "Save": "Salvar"}
# NFC-e mínima para a leitura paralela: chave e número
_XML_MINIMO = ('<nfeProc><NFe><infNFe Id="NFe3126089999999900019965001'
               '%09d1%08d0"><ide><mod>65</mod><serie>1</serie><nNF>1</nNF>'
               '</ide></infNFe></NFe></nfeProc>')


_XML_EMPRESA = ('<nfeProc><NFe><infNFe Id="NFe312608%s55001%09d1%08d0">'
                '<ide><mod>55</mod><serie>1</serie><nNF>1</nNF></ide>'
                '<emit><CNPJ>%s</CNPJ><xNome>X</xNome></emit>'
                '</infNFe></NFe></nfeProc>')


class _Relatorio:
    def __init__(self):
        self.itens = []

    def conferir(self, nome, funcao):
        """Roda `funcao()`, que devolve `(ok, detalhe)`; exceção é falha."""
        try:
            ok, detalhe = funcao()
        except Exception as exc:                            # noqa: BLE001
            ok, detalhe = False, "%s: %s\n%s" % (
                type(exc).__name__, exc, traceback.format_exc(limit=4))
        self.itens.append({"nome": nome, "ok": bool(ok),
                           "detalhe": detalhe})
        return ok

    @property
    def passou(self):
        return all(i["ok"] for i in self.itens)


def _isolar_dados():
    """Pasta de dados temporária, a menos que o ambiente já tenha uma."""
    if os.environ.get("SPED_TABLES_DADOS"):
        return None
    pasta = tempfile.mkdtemp(prefix="sped_tables_autoteste_")
    os.environ["SPED_TABLES_DADOS"] = pasta
    return pasta


def executar(app, argumentos):
    """`argumentos` = `[relatorio.json, arquivo.txt?]`. Devolve o código de
    saída."""
    if not argumentos:
        return 2
    destino = os.path.abspath(argumentos[0])
    arquivo = argumentos[1] if len(argumentos) > 1 else None
    temporaria = _isolar_dados()
    # só agora: tudo que lê a pasta de dados precisa já ver a isolada
    from sped_tables.infra import dados, falhas
    rel = _Relatorio()
    try:
        _conferir(app, rel, arquivo, dados, falhas)
    finally:
        saida = {"versao": __version__, "empacotado": dados.empacotado(),
                 "passou": rel.passou, "itens": rel.itens}
        with open(destino, "w", encoding="utf-8") as fh:
            json.dump(saida, fh, ensure_ascii=False, indent=2)
        if temporaria:
            shutil.rmtree(temporaria, ignore_errors=True)
    return 0 if rel.passou else 1


def _conferir(app, rel, arquivo, dados, falhas):
    from PyQt6.QtCore import QCoreApplication
    from PyQt6.QtGui import QIcon

    from sped_tables.aplicacao import montagem
    from sped_tables.interface.app import instalar_traducao

    avisos = []
    falhas.instalar(avisar=lambda tipo, valor, detalhe, copia:
                    avisos.append((tipo.__name__, copia)))

    def traducao():
        carregados = instalar_traducao(app)
        errados = {en: QCoreApplication.translate("QPlatformTheme", en)
                   for en in _BOTOES}
        errados = {en: pt for en, pt in errados.items() if pt != _BOTOES[en]}
        return (not errados, "carregados: %s; botões fora do português: %s"
                % (carregados, errados or "nenhum"))
    rel.conferir("tradução pt-BR do Qt", traducao)

    def icone():
        cam = dados.recurso("icon.ico")
        return (os.path.isfile(cam) and not QIcon(cam).isNull(), cam)
    rel.conferir("ícone", icone)

    def correlacoes():
        cam = dados.recurso("correlacoes_cfop.json")
        with open(cam, encoding="utf-8") as fh:
            n = len(json.load(fh))
        return n > 0, "%d correlações" % n
    rel.conferir("correlações CFOP padrão", correlacoes)

    def planilhas():
        import openpyxl
        return True, "openpyxl %s" % openpyxl.__version__
    rel.conferir("leitura de planilhas (openpyxl)", planilhas)

    def instalacao():
        copiados = dados.instalar()
        pasta = dados.pasta_dados()
        # empacotado, a instalação copia as correlações; do código-fonte a
        # pasta de dados é a do projeto e não há o que copiar
        esperado = ["correlacoes_cfop.json"] if dados.empacotado() else []
        faltam = [n for n in esperado
                  if not os.path.isfile(os.path.join(pasta, n))]
        # atualizar não pode sobrescrever: a segunda vez não copia nada
        return (not faltam and dados.instalar() == [],
                "copiados na primeira: %s" % copiados)
    rel.conferir("instalação da pasta de dados", instalacao)

    def base_de_referencia():
        # vai dentro do executável (SPED Tables.spec); sem ela as
        # validações pelo leiaute e as tabelas oficiais se desligam
        from sped_tables.dominio import referencias
        from sped_tables.infra import base_referencia
        montagem.configurar()
        base, origem = base_referencia.em_uso()
        if base is None:
            return False, origem
        info = {"versao": base.manifesto()["versao"], "origem": origem}
        for layout in base_referencia.LEIAUTES:
            est, meta = referencias.atual().estrutura(layout)
            guia = referencias.atual().guia(layout)
            info[layout] = "versão %s, %d registros, guia %s" % (
                meta.get("versao"), len(est), guia.get("versao"))
            if not est or not guia:
                return False, info
        return True, info
    rel.conferir("base de referência", base_de_referencia)

    def leitura_paralela():
        # o processo filho é o próprio executável: sem o `freeze_support` do
        # lançador cada um abriria uma janela, e sem processos a leitura cai
        # para threads (avisa no log) — as duas coisas aparecem aqui
        import logging
        from sped_tables.aplicacao import leitura_xml
        from sped_tables.dominio import xml_fiscal
        from sped_tables.infra import paralelo
        qtd = paralelo.MINIMO_PROCESSOS + 44
        pasta = tempfile.mkdtemp(prefix="sped_tables_xml_")
        avisos_log = []

        class _Captura(logging.Handler):
            def emit(self, registro):
                avisos_log.append(registro.getMessage())
        captura = _Captura(logging.WARNING)
        paralelo.log.addHandler(captura)
        try:
            for i in range(qtd):
                with open(os.path.join(pasta, "%04d.xml" % i), "w",
                          encoding="utf-8") as fh:
                    fh.write(_XML_MINIMO % (i + 1, i + 1))
            lote = leitura_xml.ler_pasta_fiscal(pasta)
            serial = xml_fiscal.ler_pasta_fiscal(pasta)
        finally:
            paralelo.log.removeHandler(captura)
            shutil.rmtree(pasta, ignore_errors=True)
        iguais = ([n.chave for n in lote.nfes]
                  == [n.chave for n in serial.nfes])
        ok = len(lote.nfes) == qtd and iguais and not avisos_log
        return ok, "%d XMLs, %d trabalhadores%s" % (
            len(lote.nfes), paralelo.trabalhadores(),
            "; " + avisos_log[0] if avisos_log else "")
    rel.conferir("leitura paralela de XMLs", leitura_paralela)

    from sped_tables.dominio import modos
    from sped_tables.infra import config
    embutido = config.modo_embutido()
    quick = embutido == modos.QUICK

    def modo():
        # o executável de modo fixo tem o modo dentro; do código-fonte, não
        atual = config.modo()
        ok = (embutido is None or atual == embutido) and (
            embutido is not None or not dados.empacotado())
        return ok, "embutido %s, em uso %s, %s" % (
            embutido, atual, "portátil" if dados.portatil() else
            "instalado" if dados.instalacao() else "código-fonte")
    rel.conferir("modo de execução", modo)

    def drivers_erp():
        # importados só dentro dos adaptadores: o PyInstaller os acha pela
        # análise, e é aqui que se confere que vieram no pacote — e que o
        # Quick Support, que não fala com o ERP, roda sem eles
        info, faltam = {}, []
        for nome in ("firebirdsql", "pyodbc", "pymysql"):
            try:
                mod = __import__(nome)
                info[nome] = getattr(mod, "__version__", "ok")
            except ImportError:
                info[nome] = "ausente"
                faltam.append(nome)
        if quick:
            return len(faltam) == 3, info
        return not faltam, info
    rel.conferir("drivers dos bancos de ERP", drivers_erp)

    def https():
        # a consulta pública de CNPJ (Companion e Full) precisa do ssl; o
        # Quick vai sem ele. Sem rede: só o contexto.
        try:
            import ssl
        except ImportError:
            return quick, "ssl ausente"
        if quick and dados.empacotado():
            return False, "ssl presente no Quick Support"
        ssl.create_default_context()
        return True, ssl.OPENSSL_VERSION
    rel.conferir("HTTPS disponível", https)

    def sqlite():
        # o índice dos XMLs (`indice_xml.db`) vive no sqlite da biblioteca
        import _sqlite3
        import sqlite3
        return bool(_sqlite3), "sqlite %s" % sqlite3.sqlite_version
    rel.conferir("sqlite do índice de XMLs", sqlite)

    def leitura_por_fontes():
        # pasta geral com XMLs de duas empresas: só os de uma entram, lidos
        # em processos filhos
        from sped_tables.aplicacao import leitura_xml
        from sped_tables.dominio.fontes_xml import FonteXml
        pasta = tempfile.mkdtemp(prefix="sped_tables_fontes_")
        donos = ("11222333000181", "11444777000161")
        try:
            for i in range(300):
                emit = donos[i % 2]
                with open(os.path.join(pasta, "%04d.xml" % i), "w",
                          encoding="utf-8") as fh:
                    fh.write(_XML_EMPRESA % (emit, i + 1, i + 1, emit))
            lote = leitura_xml.ler_fontes([FonteXml("pasta", pasta)],
                                          donos[0])
        finally:
            shutil.rmtree(pasta, ignore_errors=True)
        return len(lote.nfes) == 150, "%d de 300 XMLs da empresa" % len(
            lote.nfes)
    rel.conferir("leitura por fontes", leitura_por_fontes)

    def registro_de_falhas():
        try:
            raise RuntimeError("falha provocada pelo autoteste")
        except RuntimeError:
            falhas.tratar(*sys.exc_info())
        with open(falhas.caminho_log(), encoding="utf-8") as fh:
            texto = fh.read()
        ok = "falha provocada pelo autoteste" in texto and \
            avisos[-1:] == [("RuntimeError", None)]
        return ok, "registro e aviso"
    rel.conferir("registro de falhas e aviso", registro_de_falhas)

    def janela():
        from sped_tables.interface.janela import JanelaPrincipal
        from sped_tables.interface.telas.assistente import PainelAssistente
        j = JanelaPrincipal()
        ok = not j.windowIcon().isNull()
        detalhe = "ícone da janela %s" % ("ok" if ok else "vazio")
        if quick and arquivo:
            # Quick Support: sem assistente, e a ferramenta abre dentro da
            # tela inicial (filha dela, sem barra própria)
            from PyQt6.QtWidgets import QDialog

            from sped_tables.interface.comum import abrir_janela
            j.abrir_caminho(arquivo)
            sem_assistente = not j.findChildren(PainelAssistente)
            dlg = QDialog()
            abrir_janela(j, dlg)
            embutido_ok = not dlg.isWindow()
            dlg.reject()
            j.sessao.alterado = False
            ok = ok and sem_assistente and embutido_ok
            detalhe += "; assistente %s; painel %s" % (
                "ausente" if sem_assistente else "presente",
                "embutido" if embutido_ok else "solto")
        j.close()
        j.deleteLater()
        return ok, detalhe
    rel.conferir("janela principal", janela)

    def subjanelas():
        # o filtro nativo e o ctypes dele só se provam no executável: o
        # diálogo tem de aparecer sem a moldura do Windows e com a barra
        from PyQt6.QtWidgets import QDialog, QLabel, QVBoxLayout

        from sped_tables.interface import barra_titulo, janela_custom
        moldura = barra_titulo.instalar(app)
        if moldura is None:
            return True, "barra própria desligada nesta máquina"
        dlg = QDialog()
        dlg.setWindowTitle("autoteste")
        QVBoxLayout(dlg).addWidget(QLabel("subjanela"))
        dlg.move(-30000, -30000)          # fora da tela: o autoteste não pisca
        dlg.show()
        app.processEvents()
        hwnd = int(dlg.winId())
        barra = moldura.barras.get(hwnd)
        # medir antes de fechar: fechado, o Qt destrói a janela nativa
        posta = barra is not None and barra.isVisible()
        retirada = janela_custom.sem_moldura(hwnd)
        dlg.close()
        dlg.deleteLater()
        return posta and retirada, "barra %s, moldura do Windows %s" % (
            "posta" if posta else "ausente",
            "retirada" if retirada else "presente")
    rel.conferir("barra própria nas subjanelas", subjanelas)

    def recuo_do_campo_numerico():
        # o QProxyStyle depende do plugin de estilo do pacote: sem ele o
        # texto do campo numérico volta a colar na borda
        from PyQt6.QtWidgets import QSpinBox

        from sped_tables.interface import estilo, tema
        estilo.instalar(app)
        app.setStyleSheet(tema.folha_estilo())
        campo = QSpinBox()
        campo.move(-30000, -30000)
        campo.show()
        app.processEvents()
        margem = campo.lineEdit().textMargins().left()
        campo.close()
        campo.deleteLater()
        return margem == tema.recuo_do_campo(), "margem de %d px" % margem
    rel.conferir("recuo do campo numérico", recuo_do_campo_numerico)

    def fontes_do_megui():
        # sem os .ttf no pacote a interface cai na Segoe UI em silêncio
        from sped_tables.interface import tema
        familias = tema.carregar_fontes()
        return ({"Inter", "JetBrains Mono"} <= set(familias),
                ", ".join(familias) or "nenhuma")
    rel.conferir("fontes do MegUI", fontes_do_megui)

    rel.conferir("ícones da barra", lambda: _icones_da_barra(app))

    rel.conferir("versões do arquivo", lambda: _versoes(dados))

    if arquivo:
        rel.conferir("abrir, salvar e reabrir",
                     lambda: _ida_e_volta(arquivo, dados))
        rel.conferir("caixas das ferramentas",
                     lambda: _caixas_das_ferramentas(app, arquivo, dados))


def _icones_da_barra(app):
    """Os ícones são desenhados em runtime: botão sem desenho (ou nome de
    ícone que `icones` não conhece) fica só com o texto, ou vazio."""
    from sped_tables.interface import acoes
    from sped_tables.interface.janela import JanelaPrincipal

    j = JanelaPrincipal()
    try:
        botoes = {a.atributo: getattr(j, a.atributo).icon()
                  for a in acoes.visiveis(modo=j.modo.id) + (acoes.ACAO_TEMA,)
                  if a.onde in (acoes.BARRA, acoes.BARRA_DIREITA)}
        botoes["configurações"] = j.b_config.icon()
        nulos = sorted(n for n, icone in botoes.items() if icone.isNull())
        return not nulos, "%d ícones; vazios: %s" % (len(botoes),
                                                     nulos or "nenhum")
    finally:
        j.close()
        j.deleteLater()


def _caixas_das_ferramentas(app, arquivo, dados):
    """Com o visual do programa (as fontes embutidas decidem a largura dos
    nomes), a 1200 × 760 tudo cabe sem rolar e nenhum nome é cortado."""
    from PyQt6.QtCore import Qt

    from sped_tables.interface import estilo, tema
    from sped_tables.interface.janela import JanelaPrincipal

    pasta = os.path.join(dados.pasta_dados(), "autoteste")
    os.makedirs(pasta, exist_ok=True)
    copia = os.path.join(pasta, "caixas.txt")
    shutil.copyfile(arquivo, copia)            # o original nunca é aberto
    estilo.instalar(app)
    tema.carregar_fontes()
    app.setStyleSheet(tema.folha_estilo())
    j = JanelaPrincipal()
    try:
        # sem ir para a tela: não pisca, e o Windows não limita a janela ao
        # monitor (numa tela baixa o 760 viraria a altura dela)
        j.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        j.show()
        if not j.abrir_caminho(copia):
            return False, "o arquivo não abriu"
        t = j.tela_ferramentas
        t.fechar_paineis()          # o cadastro que o Companion oferece
        # a janela pode ter nascido maximizada (tela pequena)
        j.showNormal()
        j.resize(1200, 760)
        for _ in range(3):          # o arranjo se refaz no laço de eventos
            app.processEvents()
        cortados = []
        for botao, c in t.botoes.items():
            nome = c.lbl_nome
            if nome.height() < nome.heightForWidth(nome.width()) \
                    or nome.width() < nome.minimumSizeHint().width() \
                    or not c.parentWidget().rect().contains(c.geometry()):
                cortados.append(botao)
        a = t.caixas.arranjo
        cabe = a is not None and a.cabe
        medida = (j.width(), j.height()) == (1200, 760)
        return bool(t.botoes) and medida and cabe and not cortados, (
            "janela %d × %d, %d cartões de %s, %s; cortados: %s"
            % (j.width(), j.height(), len(t.botoes),
               "× ".join(map(str, a.cartao)) if a else "?",
               "sem rolar" if cabe else "com rolagem",
               cortados or "nenhum"))
    finally:
        j.sessao.alterado = False
        j.close()
        j.deleteLater()


def _versoes(dados):
    """Duas versões de um arquivo mínimo, na pasta de dados isolada: a
    guarda, o hash e o cálculo das alterações rodam dentro do executável."""
    from sped_tables.infra import versoes

    pasta = os.path.join(dados.pasta_dados(), "autoteste")
    os.makedirs(pasta, exist_ok=True)
    arq = os.path.join(pasta, "versao.txt")
    chave = ("00000000000000", "ICMS", "202601")
    for n, valor in enumerate(("10,00", "12,00")):
        with open(arq, "wb") as fh:
            fh.write(("|0000|020|0|01012026|31012026|AUTOTESTE|\r\n"
                      "|C170|1|P1||1|UN|%s|0|\r\n" % valor).encode("latin-1"))
        versoes.registrar(arq, *chave, "importacao" if n == 0
                          else "salvamento", base=None if n == 0 else 1)
    lista = versoes.listar(*chave)
    mud = versoes.alteracoes(*chave, 2)
    ok = (len(lista) == 2 and len(mud) == 1
          and mud[0].get("campo") == "VL_ITEM")
    return ok, "%d versões, %d alteração(ões)" % (len(lista), len(mud))


def _ida_e_volta(arquivo, dados):
    from sped_tables.aplicacao.sessao import Sessao
    from sped_tables.dominio.sped_model import SpedDocument
    from sped_tables.infra import arquivos

    pasta = os.path.join(dados.pasta_dados(), "autoteste")
    os.makedirs(pasta, exist_ok=True)
    copia = os.path.join(pasta, "entrada.txt")
    shutil.copyfile(arquivo, copia)            # o original nunca é aberto
    s = Sessao()
    r = s.abrir(copia)
    n = len(s.doc.registros)
    salvo = os.path.join(pasta, "salvo.txt")
    s.salvar(salvo)
    de_novo = SpedDocument.carregar(salvo)
    with open(copia, "rb") as a, open(salvo, "rb") as b:
        identico = a.read() == b.read()
    acervo = len(arquivos.historico())
    ok = len(de_novo.registros) == n and acervo >= 1 and r.entrada
    return ok, ("%d registros, gravado %s, %d cópia(s) no acervo"
                % (n, "idêntico" if identico else "diferente do original",
                   acervo))
