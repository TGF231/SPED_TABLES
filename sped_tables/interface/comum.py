# -*- coding: utf-8 -*-
"""Utilidades compartilhadas pelas telas: preferências, formatação de número e data para exibição."""

import os
import re
import threading

from PyQt6.QtCore import QObject, QSettings, Qt, pyqtSignal
from PyQt6.QtWidgets import (QApplication, QFileDialog, QFrame, QLabel,
                             QScrollArea,
                             QVBoxLayout, QWidget)

from sped_tables.aplicacao import erp as caso_erp
from sped_tables.aplicacao import leitura_xml
from sped_tables.dominio import fontes_xml, modos
from sped_tables.dominio.fontes_xml import FonteXml
from sped_tables.dominio.sped_model import EntradaInvalida
from sped_tables.infra import cadastro, config, dados
from sped_tables.infra.paralelo import Cancelado
from sped_tables.infra import exportacao
from sped_tables.version import APP_NAME
from sped_tables.interface.aviso_embutido import Caixa


def definir_papel(widget, papel):
    """Troca o papel visual (`role`, ver tema.py) e repinta o widget.

    Mudar uma propriedade usada em seletor de QSS **não** repinta sozinho: o
    Qt já resolveu o estilo daquele widget. Sem o unpolish/polish o rótulo
    continua com a cor antiga e parece que a folha de estilo está errada."""
    widget.setProperty("role", papel)
    estilo = widget.style()
    estilo.unpolish(widget)
    estilo.polish(widget)
    widget.update()
    return widget


def marcar_erro(campo, mensagem=None, rotulo_msg=None):
    """Marca (ou, com `mensagem=None`, desmarca) um campo com erro: borda e
    fundo de erro **e** a mensagem com "⚠" no `rotulo_msg` — cor nunca é o
    único sinal. A mensagem vira também a descrição acessível do campo,
    para o leitor de tela anunciar o erro."""
    erro = bool(mensagem)
    campo.setProperty("erro", "true" if erro else "false")
    estilo = campo.style()
    estilo.unpolish(campo)
    estilo.polish(campo)
    campo.setAccessibleDescription(mensagem or "")
    if rotulo_msg is not None:
        rotulo_msg.setText("⚠ %s" % mensagem if erro else "")
        rotulo_msg.setVisible(erro)
        definir_papel(rotulo_msg, "erro")
    return erro


def janela_de(widget):
    """A janela principal a que o widget pertence, ou None (diálogo montado
    sozinho). **Não use `self.parent()` para isso:** embutida, a ferramenta
    é filha do painel que a mostra (`TelaFerramentas.mostrar` troca o pai),
    e a alteração feita nela não marcava o arquivo como alterado."""
    while widget is not None:
        if hasattr(widget, "_marcar_alterado"):
            return widget
        widget = widget.parentWidget()
    return None


def arquivo_alterado(widget):
    """A ferramenta `widget` gravou no documento: marca o arquivo como
    alterado e refaz as abas da janela dela."""
    jan = janela_de(widget)
    if jan is not None:
        jan._marcar_alterado()
        jan._montar_abas()


def respostas_da_sessao(widget, mapa):
    """Antes de gravar as empresas de `mapa`: a que não estava no cadastro
    leva os *Está certo* dados neste arquivo, que só a sessão guardava.
    Sempre depois de `cadastro.manter_respostas`."""
    jan = janela_de(widget)
    if jan is not None:
        jan.juntar_respostas_da_sessao(mapa)


def calcular(parent, titulo, funcao, *args, **kwargs):
    """Roda um cálculo que grava no arquivo. Devolve `(True, resultado)`,
    ou `(False, None)` quando ele recusou por campo numérico inválido — e
    aí a pessoa já viu quais campos e onde corrigir.

    O cálculo recusa **antes** de alterar qualquer coisa
    (`SpedDocument._exigir_numeros`): lixo num campo de valor seria lido
    como zero e gravado num total com cara de certo.
    """
    try:
        return True, funcao(*args, **kwargs)
    except EntradaInvalida as exc:
        Caixa.warning(parent, titulo, str(exc))
        return False, None


class _Entrega(QObject):
    pronto = pyqtSignal(object)


def sem_travar(dono, chave, trabalho, ao_terminar):
    """Roda `trabalho()` numa thread e entrega o resultado (ou a exceção)
    a `ao_terminar` na thread da interface — para o que pode demorar sem
    que a tela deva esperar, como olhar uma pasta de rede. Sem barra nem
    Cancelar: quem chama mostra "contando…" até a entrega. Se `dono` já
    não existir quando o trabalho acabar, o resultado se perde.

    Um trabalho por `chave` de cada vez: pedido de novo com um em curso
    (pasta de rede pendurada), fica só o último, que roda quando o atual
    voltar — em vez de mais uma thread presa no mesmo servidor."""
    em_curso = dono.__dict__.setdefault("_sem_travar", {})
    if chave in em_curso:
        em_curso[chave] = (trabalho, ao_terminar)       # o pedido mais novo
        return
    em_curso[chave] = None
    entrega = _Entrega(dono)

    def entregar(resultado):
        entrega.deleteLater()
        proximo = em_curso.pop(chave, None)
        if proximo is not None:
            sem_travar(dono, chave, *proximo)
            return                    # o resultado de agora já é velho
        ao_terminar(resultado)
    entrega.pronto.connect(entregar)

    def rodar():
        try:
            resultado = trabalho()
        except Exception as exc:                            # noqa: BLE001
            resultado = exc
        try:
            entrega.pronto.emit(resultado)
        except RuntimeError:                  # o dono foi destruído
            pass
    threading.Thread(target=rodar, daemon=True).start()


def em_segundo_plano(pai, titulo, texto, trabalho):
    """Roda `trabalho(progresso, cancelar)` fora da thread da interface, com
    barra de andamento e botão Cancelar, e devolve o que ele devolver.

    `progresso(feitos, total)` atualiza a barra; `cancelar()` diz se a
    pessoa pediu para parar (o trabalho levanta `Cancelado`). O que o
    trabalho levantar sobe aqui, na thread da interface — e nenhum widget é
    tocado fora dela: a barra lê o andamento de um dicionário."""
    from sped_tables.interface.aviso_embutido import Progresso
    barra = Progresso(texto, "Cancelar", 0, 0, pai)
    barra.setWindowTitle(titulo)
    barra.setWindowModality(Qt.WindowModality.ApplicationModal)
    barra.setMinimumDuration(0)
    barra.setAutoReset(False)
    barra.show()
    QApplication.processEvents()
    andamento = {"feitos": 0, "total": 0}
    saida = {}
    parar = threading.Event()

    def progresso(feitos, total):
        andamento["feitos"], andamento["total"] = feitos, total

    def rodar():
        try:
            saida["valor"] = trabalho(progresso, parar.is_set)
        except BaseException as exc:                        # noqa: BLE001
            saida["erro"] = exc

    th = threading.Thread(target=rodar, daemon=True)
    th.start()
    mostrado = None
    # a barra segura a entrada da janela inteira: tem de sair até no erro,
    # senão o programa fica sem mouse e sem teclado
    try:
        while th.is_alive():
            if barra.wasCanceled():
                parar.set()
            feitos, total = andamento["feitos"], andamento["total"]
            if total and (feitos, total) != mostrado:
                mostrado = (feitos, total)
                barra.setMaximum(total)
                barra.setValue(feitos)
                barra.setLabelText("%s %s de %s" % (
                    texto, _milhar(feitos), _milhar(total)))
            QApplication.processEvents()
            th.join(0.05)
    finally:
        parar.set()
        barra.close()
    if "erro" in saida:
        raise saida["erro"]
    return saida.get("valor")


def _milhar(n):
    return "{:,}".format(n).replace(",", ".")


def escolher_origem_xml(pai, titulo, conexoes):
    """"pasta", a conexão do ERP escolhida, ou None (desistiu). Só pergunta
    quando a empresa do arquivo tem conexão de ERP com XMLs."""
    caixa = Caixa(Caixa.Icon.Question, titulo,
                        "De onde vêm os XMLs?", parent=pai)
    botoes = {caixa.addButton("Banco do ERP: %s" % c.nome,
                              Caixa.ButtonRole.AcceptRole): c
              for c in conexoes}
    b_pasta = caixa.addButton("Uma pasta…",
                              Caixa.ButtonRole.AcceptRole)
    caixa.addButton("Cancelar", Caixa.ButtonRole.RejectRole)
    caixa.exec()
    if caixa.clickedButton() is b_pasta:
        return "pasta"
    return botoes.get(caixa.clickedButton())


def ler_pasta_xml(pai, titulo, pergunta, reler=False):
    """O lote (`xml_fiscal.Lote`) dos XMLs do período, ou None se a pessoa
    desistiu ou a leitura falhou — o erro já foi mostrado.

    **Lido uma vez por arquivo aberto.** A primeira função que precisa dos
    XMLs pergunta de onde vêm — uma pasta (as subpastas entram) ou, quando a
    empresa do arquivo tem conexão de ERP com XMLs, o banco, no período do
    arquivo — e o lote fica na sessão; as seguintes o reaproveitam sem
    perguntar nada. `reler=True` (a ação *XMLs do período…*) troca a origem.

    **A empresa que já diz onde ficam os XMLs** (as fontes do cadastro) não
    é perguntada: as pastas e conexões dela são lidas juntas, sem repetir
    documento. Com arquivo aberto, a leitura é **só da empresa do 0000**:
    numa pasta geral, os XMLs das outras empresas nem são lidos.
    """
    sessao = getattr(pai, "sessao", None)
    if sessao is not None and sessao.xmls is not None and not reler:
        _status(pai, "XMLs do período: %s (já lidos)." % sessao.origem_xmls)
        return sessao.xmls
    doc = getattr(pai, "doc", None)
    modo = getattr(pai, "modo", None)
    # o Quick Support não fala com o ERP: vai direto à pasta
    com_erp = doc is not None and (modo is None or modo.tem_erp)
    cfg = caso_erp.carregar() if com_erp else None
    cnpj = caso_erp.cnpj(doc) if doc is not None else ""
    fontes = [] if reler or not com_erp else _fontes_da_empresa(cnpj, pai)
    if not fontes:
        conexoes = (caso_erp.conexoes_da_empresa(cfg, cnpj, "xmls")
                    if cfg is not None else [])
        origem = (escolher_origem_xml(pai, titulo, conexoes) if conexoes
                  else "pasta")
        if origem is None:
            return None
        if origem == "pasta":
            pasta = QFileDialog.getExistingDirectory(pai, pergunta)
            if not pasta:
                return None
            fontes = [FonteXml("pasta", pasta)]
        else:
            fontes = [FonteXml("erp", origem.nome)]
    if cnpj:
        periodo = caso_erp.periodo(doc)

        def trabalho(prog, canc):
            return leitura_xml.ler_fontes(fontes, cnpj, periodo, prog, canc,
                                          erp_cfg=cfg)
    else:
        # sem arquivo aberto não há empresa para filtrar: a pasta inteira
        pasta = fontes[0].destino

        def trabalho(prog, canc):
            return leitura_xml.ler_pasta_fiscal(pasta, prog, canc)
    try:
        lote = em_segundo_plano(pai, titulo, "Lendo os XMLs…", trabalho)
    except Cancelado:
        return None
    except Exception as e:                                  # noqa: BLE001
        Caixa.critical(pai, titulo, "Erro ao ler os XMLs:\n%s" % e)
        return None
    n = len(lote.nfes) + len(lote.sem_chave) + len(lote.ctes)
    descricao = leitura_xml.descrever(fontes, lote)
    falhas = leitura_xml.falhas_de_fonte(lote)
    if falhas:
        informar(pai, titulo, "Não foi possível ler %s:\n\n%s" % (
            "uma das fontes" if len(falhas) == 1 else "algumas fontes",
            "\n".join("• %s: %s" % (f[len("fonte "):], m)
                      for f, m in falhas)))
    # lote vazio não fica guardado: foi a pasta errada, e a próxima função
    # tem de poder perguntar de novo
    if sessao is not None and n:
        sessao.guardar_xmls(lote, descricao)
    _status(pai, "XMLs do período: %s." % descricao)
    return lote


def _fontes_da_empresa(cnpj, pai=None):
    """As fontes de XML da empresa: no Full System com a organização
    ligada, a pasta organizada dela; depois as do cadastro (vazio sem
    nenhuma)."""
    if not cnpj:
        return []
    fontes = []
    modo = getattr(pai, "modo", None)
    if modo is not None and modo.id == modos.FULL:
        fontes += leitura_xml.fontes_organizadas(config.organizacao_xml(),
                                                 cnpj)
    emp = cadastro.carregar_empresas().get(cnpj)
    if emp is not None:
        fontes += emp.fontes_xml
    return fontes_xml.de_lista(fontes)


def _status(pai, texto):
    barra = getattr(pai, "statusBar", None)
    if callable(barra):
        barra().showMessage(texto, 10000)


def nfes_do_lote(lote):
    """As NF-e/NFC-e numeradas do lote, inclusive as sem chave (a entrada
    que o ERP exporta), na ordem."""
    return [n for n in lote.nfes + lote.sem_chave if n.nnf]


def ler_nfes_da_pasta(pai, titulo, pergunta):
    """`(nfes, erros)` dos XMLs do período (`ler_pasta_xml`), ou None."""
    lote = ler_pasta_xml(pai, titulo, pergunta)
    if lote is None:
        return None
    return nfes_do_lote(lote), lote.erros


# janelas soltas que nasceram sem pai (os testes chamam assim): sem esta
# referência o coletor de lixo as fecharia no mesmo instante
_SEM_PAI = []


def abrir_janela(pai, dlg, ao_aceitar=None, chave=None):
    """Mostra a ferramenta `dlg` **dentro da janela**, na tela das
    ferramentas (spec 2026-12-14, Parte C: tudo embutido, como num
    aplicativo web), sem bloquear o resto: o anfitrião
    (`anfitriao_de(pai)`) a põe por cima dos cartões, e aceitar ou cancelar
    a tira de lá. Vale com ou sem arquivo aberto (as configurações, o
    cadastro de empresas).

    `ao_aceitar()` roda quando a pessoa confirma (o `accepted` do diálogo) —
    é o lugar do que vinha depois de `if dlg.exec() == Accepted`. Há uma
    ferramenta por `chave` (o nome da classe, por padrão): abrir de novo
    fecha a anterior, que mostraria um resultado velho. A referência fica
    guardada em `pai._janelas`; sem ela o diálogo seria coletado (CLAUDE.md,
    "Ao adicionar ações").

    Sem anfitrião nenhum — `pai` None, como nos testes que montam o diálogo
    sozinho —, ele abre como janela própria: é o único caso."""
    dlg.setModal(False)
    dlg.setWindowModality(Qt.WindowModality.NonModal)
    # a ferramenta aberta pela tabela de ações tem o nome dela no título:
    # um nome só, no cartão, no menu e na janela
    em_curso = getattr(pai, "_acao_em_curso", "")
    if em_curso:
        dlg.setWindowTitle(em_curso)
    anfitriao = anfitriao_de(pai)
    hospedado = anfitriao is not None and anfitriao.recebe(dlg)
    if not hospedado:
        dlg.setWindowFlags(Qt.WindowType.Window
                           | Qt.WindowType.WindowTitleHint
                           | Qt.WindowType.WindowSystemMenuHint
                           | Qt.WindowType.WindowMinMaxButtonsHint
                           | Qt.WindowType.WindowCloseButtonHint)
    chave = chave or type(dlg).__name__
    if pai is not None:
        abertas = getattr(pai, "_janelas", None)
        if abertas is None:
            abertas = {}
            setattr(pai, "_janelas", abertas)
        anterior = abertas.get(chave)
        if anterior is not None and anterior is not dlg:
            # painel dentro da tela (não visível como janela) não recebe o
            # close() como recusa: é preciso recusar para ele sair
            if anterior.isWindow():
                anterior.close()
            else:
                anterior.reject()
        abertas[chave] = dlg

        def esquecer(_codigo=0):
            if abertas.get(chave) is dlg:
                del abertas[chave]
        dlg.finished.connect(esquecer)
    else:
        _SEM_PAI.append(dlg)
        dlg.finished.connect(lambda _c=0: _SEM_PAI.remove(dlg)
                             if dlg in _SEM_PAI else None)
    if ao_aceitar is not None:
        dlg.accepted.connect(ao_aceitar)
    if hospedado:
        anfitriao.mostrar(dlg, chave)
        dlg.show()
        return dlg
    dlg.show()
    dlg.raise_()
    dlg.activateWindow()
    return dlg


def anfitriao_de(widget):
    """O anfitrião de ferramentas (`anfitriao_de_ferramentas`) do widget ou
    de um dos pais dele — quem informa é muitas vezes o diálogo da própria
    ferramenta, já posto dentro da tela. Widget fora da árvore da janela
    (um diálogo montado sem pai e passado adiante) usa o da janela
    principal: nada vira janela solta em silêncio. None só sem widget ou
    sem janela principal."""
    inicio = widget
    while widget is not None:
        anfitriao = getattr(widget, "anfitriao_de_ferramentas", None)
        if anfitriao is not None:
            return anfitriao
        widget = widget.parentWidget() if hasattr(widget, "parentWidget") \
            else None
    if inicio is None:
        return None
    return next((getattr(w, "anfitriao_de_ferramentas")
                 for w in QApplication.topLevelWidgets()
                 if getattr(w, "anfitriao_de_ferramentas", None) is not None
                 and w.isVisible()), None)


def cartao(pai=None):
    """Quadro de painel (`QFrame[role="cartao"]`): o bloco das telas que
    não são planilha."""
    quadro = QFrame(pai)
    quadro.setProperty("role", "cartao")
    return quadro


def campo(rotulo, widget):
    """O campo com o rótulo **em cima** (`QLabel[role="rotuloCampo"]`) — o
    arranjo das seções em cartão. Rótulo à esquerda (o `QFormLayout`)
    obrigava a coluna inteira a ter a largura do rótulo mais comprido e
    empurrava os campos para a direita."""
    from sped_tables.interface import tema_tokens as megui
    caixa = QWidget()
    caixa.setProperty("role", "campo")       # transparente sobre o cartão
    lay = QVBoxLayout(caixa)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(megui.ESPACO["meio"])
    texto = QLabel(rotulo)
    texto.setProperty("role", "rotuloCampo")
    texto.setWordWrap(True)          # rótulo comprido quebra, não alarga
    texto.setBuddy(widget)
    lay.addWidget(texto)
    lay.addWidget(widget)
    return caixa


def rolavel(widget):
    """`widget` numa área rolável sem moldura. É o que impede uma coluna de
    cartões mais alta que a tela de ser espremida — o Qt sobrepõe os campos
    quando a janela não comporta o mínimo do leiaute."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    # folga para a barra de rolagem não encostar na borda do cartão
    area.setViewportMargins(0, 0, 8, 0)
    area.setWidget(widget)
    return area


def cartao_com_titulo(numero, nome, texto=""):
    """O cartão do megstation.com, a referência da pessoa para os cartões:
    o número em mono pequeno no alto (`01`), o nome em negrito e, se houver,
    um texto curto. Devolve `(quadro, leiaute)`: o leiaute já tem o
    cabeçalho, e o conteúdo do cartão vai embaixo dele."""
    from sped_tables.interface import tema_tokens as megui
    e = megui.ESPACO
    quadro = cartao()
    lay = QVBoxLayout(quadro)
    # 16 px dentro do cartão, em toda tela (MegUI 3)
    lay.setContentsMargins(e["4"], e["4"], e["4"], e["4"])
    lay.setSpacing(e["2"])
    num = QLabel(numero)
    num.setProperty("role", "cartaoNum")
    lay.addWidget(num)
    titulo = QLabel(nome)
    titulo.setProperty("role", "cartaoNome")
    titulo.setWordWrap(True)
    lay.addWidget(titulo)
    if texto:
        sub = QLabel(texto)
        sub.setProperty("role", "cartaoTexto")
        sub.setWordWrap(True)
        lay.addWidget(sub)
    return quadro, lay


def cartao_de_numero(legenda, numero="—"):
    """Cartão com um número em destaque e a legenda embaixo. Devolve
    `(quadro, rótulo do número, rótulo da legenda)`."""
    quadro = cartao()
    interno = QVBoxLayout(quadro)
    valor = QLabel(numero)
    valor.setProperty("role", "tituloInicial")
    texto = QLabel(legenda)
    texto.setProperty("role", "dica")
    texto.setWordWrap(True)
    interno.addWidget(valor)
    interno.addWidget(texto)
    return quadro, valor, texto


def proximo(janela, atributo):
    """O botão de próximo passo de `informar`: o rótulo da ferramenta na
    tabela de ações e a própria ação (o título da janela sai dela). `None`
    quando a ação não existe neste modo ou nesta versão (numa release, a
    `pronta=False` não é criada) — `informar` deixa o botão de fora."""
    from sped_tables.interface import acoes
    acao = getattr(janela, atributo, None)
    if acao is None:
        return None
    return (acoes.por_atributo(atributo).rotulo, acao.trigger)


def informar(pai, titulo, texto, proximos=()):
    """Aviso de resultado que **não espera o OK**: a caixa fica aberta ao
    lado do trabalho, e a pessoa segue usando o programa. Pergunta que
    precisa de resposta continua modal — esta é só para o "feito".

    `proximos` são `(rótulo, função)` da etapa seguinte — "Recalcular bloco
    M" depois de trocar alíquotas, por exemplo: um botão no próprio aviso,
    em vez de mandar a pessoa procurar a função no menu.

    Com anfitrião (o Quick Support), o aviso vai para a área de resultado
    da tela, sem caixa nenhuma."""
    proximos = tuple(p for p in proximos if p)
    anfitriao = anfitriao_de(pai)
    if anfitriao is not None and anfitriao.recebe(None):
        anfitriao.resultado(titulo, texto, proximos)
        return None
    # sem a tela das ferramentas (sem arquivo aberto): o aviso embutido,
    # sem esperar a resposta
    caixa = Caixa(Caixa.Icon.Information, titulo, texto,
                  Caixa.StandardButton.Ok, pai)
    caixa.setEscapeButton(Caixa.StandardButton.Ok)
    for rotulo, funcao in proximos:
        b = caixa.addButton(rotulo, Caixa.ButtonRole.ActionRole)
        b.clicked.connect(lambda _=False, f=funcao: f())
    caixa.mostrar()
    return caixa


def lista_de_mudancas(mudou):
    """`{campo: (antes, depois)}` como linhas "• campo: antes → depois"."""
    return "\n".join("• %s: %s → %s" % (c, _br(a), _br(b))
                     for c, (a, b) in mudou.items())


def ajustes():
    """Preferências da interface (tema, última empresa escolhida).

    Normalmente no registro do Windows. Com a pasta de dados redirecionada
    (`SPED_TABLES_DADOS`, como faz a suíte de testes), vão para um `.ini`
    dentro dela: o teste que alterna o tema não pode trocar a preferência de
    quem usa o programa.
    """
    if os.environ.get("SPED_TABLES_DADOS"):
        return QSettings(os.path.join(dados.pasta_dados(), "preferencias.ini"),
                         QSettings.Format.IniFormat)
    return QSettings(APP_NAME, APP_NAME)


def _br(v):
    """Formata número no padrão brasileiro: 1234.5 -> '1.234,50'."""
    try:
        return ("%0.2f" % float(v)).replace(".", "@").replace(",", ".").replace("@", ",")
    except (TypeError, ValueError):
        return str(v)


# número no padrão BR: inteiro, com pontos de milhar e/ou vírgula decimal.
# (evita tratar códigos como "3.1.1" ou datas como número)
_RE_NUM_BR = re.compile(r"^-?\d{1,3}(\.\d{3})+(,\d+)?$|^-?\d+(,\d+)?$")


def _num_celula(texto):
    """Converte o texto de uma célula em float se for um número BR; senão None.
    Ignora inteiros muito longos (ex.: chave de acesso de 44 dígitos), que não
    são valores somáveis e perderiam precisão."""
    s = (texto or "").strip()
    if not s or not _RE_NUM_BR.match(s):
        return None
    if len(s.replace("-", "").replace(".", "").replace(",", "")) > 15:
        return None
    try:
        return float(s.replace(".", "").replace(",", "."))
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Página inicial: cabeçalho do arquivo e contagem de registros
# ---------------------------------------------------------------------------
def _data_br(s):
    s = (s or "").strip()
    if len(s) == 8 and s.isdigit():
        return "%s/%s/%s" % (s[0:2], s[2:4], s[4:8])
    return s or "—"


def exportar_csv(pai, titulo, nome_sugerido, cabecalho, linhas):
    """Pergunta onde, grava (`infra.exportacao`) e avisa. Devolve o caminho
    gravado, ou None se o usuário desistiu ou a gravação falhou.

    `linhas` pode ser um gerador: só é percorrido depois da escolha do
    arquivo.
    """
    caminho, _ = QFileDialog.getSaveFileName(pai, titulo, nome_sugerido,
                                             "CSV (*.csv)")
    if not caminho:
        return None
    try:
        caminho, n = exportacao.gravar_csv(caminho, cabecalho, linhas)
    except OSError as exc:
        Caixa.critical(pai, titulo, "Não foi possível gravar:\n%s"
                             % exc)
        return None
    informar(pai, titulo, "%d linha(s) exportada(s) para:\n%s"
             % (n, caminho))
    return caminho


def linhas_da_tabela(tabela):
    """O texto de cada célula de um QTableWidget, linha a linha."""
    for r in range(tabela.rowCount()):
        yield [(tabela.item(r, c).text() if tabela.item(r, c) else "")
               for c in range(tabela.columnCount())]
