# -*- coding: utf-8 -*-
"""Assistente de correção: as etapas do trabalho e as tarefas de cada uma.

Funções puras, sem Qt e sem disco. Recebem o que o diagnóstico achou e o
estado da sessão e devolvem as seis etapas com as tarefas: o que falta, em
que ordem, e **qual ação resolve** — ou, quando não há correção automática,
o caminho para resolver. Nada fiscal é calculado aqui: cada tarefa aponta
para a ação que o programa já tem.

O estado sai do próprio arquivo: tarefa de correção existe enquanto o
diagnóstico acusar o problema, e some (vira "feita") quando ele deixa de
acusar. Por isso reabrir o arquivo retoma de onde parou sem guardar nada.
"""

from sped_tables.dominio import diagnostico, regras_guia

# estado da etapa
CONCLUIDO, PARCIAL, NAO_FEITO = "concluido", "parcial", "nao_feito"
PULADO = "pulado"
# etapa que não segura as seguintes: feita, ou pulada com motivo
RESOLVIDAS = (CONCLUIDO, PULADO)
# estado da tarefa (o aviso só informa: não é cobrado nem prende a etapa)
FEITA, PENDENTE, OPCIONAL, AVISO = "feita", "pendente", "opcional", "aviso"
# grupo das tarefas que só têm avisos do diagnóstico — o que o PVA não
# recusa (o COD_GEN em branco): o painel as reúne em "Avisos (opcional)",
# recolhido, e elas não prendem a etapa
GRUPO_AVISOS = "avisos"

ETAPAS = (
    ("configuracao", "Configuração"),
    ("conferencia", "Conferência"),
    ("correcao", "Correção"),
    ("recalculo", "Recálculo"),
    ("geracao", "Geração"),
    ("validacao", "Validação"),
)

# ações que não são módulo do diagnóstico (a interface liga cada uma ao
# método da janela; as demais chaves são os rótulos de `diagnostico.MODULOS`)
EMPRESA = "assistente:empresa"
XMLS = "assistente:xmls"
REVISAR = "assistente:revisar"
SALVAR = "assistente:salvar"
VERSOES = "assistente:versoes"
PVA = "assistente:pva"
VALIDADA = "assistente:validada"


def revisar(modulo):
    """Ação de *Ver ocorrências…* de um módulo sem correção automática: a
    lista abre já com as ocorrências **dele**, não o resumo da revisão."""
    return "%s:%s" % (REVISAR, modulo)


RECALCULAR_M = diagnostico.RECALCULAR_M[0]
RECALCULOS = {
    "ICMS": (regras_guia.RECALCULAR_C190[0], regras_guia.RECALCULAR_E110[0]),
    "CONTRIB": (RECALCULAR_M,),
}
TODOS_RECALCULOS = frozenset(m for ms in RECALCULOS.values() for m in ms)

# a ordem em que as correções automáticas devem rodar: primeiro o que o PVA
# recusa já na importação, depois os cadastros, os documentos e as rotinas
# da empresa. O que não está aqui é correção manual e vem depois.
ORDEM_CORRECAO = (
    "Corrigir campos pelo leiaute",
    "Remover produtos não vinculados (0200)",
    "Preencher conta contábil",
    "Preencher (COD_GEN) pelo NCM (0200)",
    diagnostico.FUNDIR_CHAVES[0],
    regras_guia.ALTERAR_DATAS[0],
    "Importar XMLs",
    "Empresa/Regime",
)


class Tarefa:
    __slots__ = ("id", "titulo", "detalhe", "estado", "acao", "botao",
                 "quantidade", "grupo")

    def __init__(self, id, titulo, detalhe, estado, acao=None, botao="",
                 quantidade=0, grupo=""):
        self.id = id
        self.titulo = titulo
        self.detalhe = detalhe
        self.estado = estado
        self.acao = acao
        self.botao = botao
        self.quantidade = quantidade
        self.grupo = grupo


class Etapa:
    __slots__ = ("id", "nome", "tarefas", "motivo")

    def __init__(self, id, nome, tarefas, motivo=""):
        self.id = id
        self.nome = nome
        self.tarefas = tarefas
        self.motivo = motivo          # por que a pessoa pulou a etapa

    @property
    def pendentes(self):
        return [t for t in self.tarefas if t.estado == PENDENTE]

    @property
    def estado(self):
        """Tarefa opcional e aviso não prendem a etapa. A etapa pulada
        continua pulada enquanto tiver tarefa pendente: feitas as tarefas,
        está concluída e o pulo perde o sentido."""
        cobradas = [t for t in self.tarefas
                    if t.estado not in (OPCIONAL, AVISO)]
        pendentes = len(self.pendentes)
        if not pendentes:
            return CONCLUIDO
        if self.motivo:
            return PULADO
        return NAO_FEITO if pendentes == len(cobradas) else PARCIAL


def _plural(n, um, varios):
    return "%d %s" % (n, um if n == 1 else varios)


def contar(achados):
    """`(problemas, avisos)`: problema é o que o PVA recusa (gravidade
    "erro"); aviso ele não cobra e não conta como problema do arquivo."""
    erros = sum(a.quantidade for a in achados if a.gravidade == "erro")
    return erros, sum(a.quantidade for a in achados) - erros


def _configuracao(ctx):
    if ctx.get("empresa"):
        t = Tarefa("empresa", "Empresa cadastrada",
                   "O regime e as rotinas de correção saem do cadastro.",
                   FEITA, EMPRESA, "Empresa/Regime…")
    else:
        t = Tarefa("empresa", "Cadastrar a empresa",
                   "A empresa deste arquivo não está no cadastro. O regime "
                   "de PIS/COFINS, a conversão do CSOSN e as rotinas de "
                   "correção dependem dele.",
                   PENDENTE, EMPRESA, "Empresa/Regime…")
    return [t]


def _conferencia(achados, info, ctx):
    total, avisos = contar(achados)
    if info.get("depois_do_9999"):
        diag = Tarefa("diagnostico", "Registros depois do encerramento",
                      "%s. As outras verificações não rodaram."
                      % achados[0].detalhe, PENDENTE, quantidade=total)
    elif info.get("fora_da_base") or info.get("sem_base"):
        # só as regras embutidas rodaram: dizer "nenhum problema" aprovaria
        # o que não foi conferido
        if info.get("mais_nova_que_a_base"):
            motivo = ("a versão %s do leiaute é mais nova que a base de "
                      "referência — importe uma base mais nova em "
                      "Configurações → Base de referência…"
                      % info["fora_da_base"])
        elif info.get("fora_da_base"):
            motivo = ("a versão %s do leiaute não está na base de "
                      "referência" % info["fora_da_base"])
        else:
            motivo = "base de referência indisponível"
        diag = Tarefa("diagnostico", "Conferência pelo leiaute não rodou",
                      "Valeram só as regras embutidas (%s): %s."
                      % (_plural(total, "problema", "problemas"), motivo),
                      PENDENTE)
    else:
        diag = Tarefa(
            "diagnostico", "Arquivo conferido",
            "%s%s em %s." % (_plural(total, "problema", "problemas"),
                             " e " + _plural(avisos, "caso a conferir",
                                             "casos a conferir")
                             if avisos else "",
                             _plural(len(achados), "verificação",
                                     "verificações"))
            if total or avisos else
            "Nenhum problema nas verificações automáticas.",
            FEITA, quantidade=total)
    if ctx.get("xmls") is None:
        xml = Tarefa("xmls", "XMLs do período",
                     "Sem os XMLs, as conferências e correções que dependem "
                     "deles (datas, extemporâneos, entradas) não rodam.",
                     OPCIONAL, XMLS, "Importar XMLs…")
    else:
        xml = Tarefa("xmls", "XMLs do período carregados",
                     "%s%s." % (_plural(ctx["xmls"], "documento",
                                        "documentos"),
                                " (%s)" % ctx["origem_xmls"]
                                if ctx.get("origem_xmls") else ""),
                     FEITA, XMLS, "Importar XMLs…")
    return [diag, xml]


def _ordem(grupo):
    mod, _onde, n, _lst = grupo
    if mod in ORDEM_CORRECAO:
        return (0, ORDEM_CORRECAO.index(mod), 0)
    return (1, 0, -n)


def _correcao(achados, ctx):
    com_acao = ctx.get("com_acao") or ()
    grupos = [g for g in diagnostico.resumo_por_modulo(achados)
              if g[0] not in TODOS_RECALCULOS]
    tarefas, presentes = [], set()
    for mod, onde, n, lst in sorted(grupos, key=_ordem):
        presentes.add(mod)
        so_aviso = all(a.gravidade != "erro" for a in lst)
        if so_aviso:
            # o PVA não recusa: não é cobrado, só oferecido
            tarefas.append(Tarefa(
                mod, mod, "%s — o PVA não recusa o arquivo por isso."
                % _plural(n, "caso a conferir", "casos a conferir"), OPCIONAL,
                mod if mod in com_acao else revisar(mod),
                "Corrigir…" if mod in com_acao else "Ver ocorrências…", n,
                GRUPO_AVISOS))
            continue
        qtd = _plural(n, "problema", "problemas")
        if mod in com_acao:
            tarefas.append(Tarefa(mod, mod, "%s. Abre a correção com a "
                                  "prévia do que muda." % qtd, PENDENTE,
                                  mod, "Corrigir…", n))
        elif mod == "Salvar":
            tarefas.append(Tarefa(mod, "Linhas sem o | final", "%s: %s."
                                  % (qtd, onde), PENDENTE, SALVAR, "Salvar",
                                  n))
        else:
            # sem correção automática: dizer onde se resolve e mostrar as
            # ocorrências, uma a uma
            tarefas.append(Tarefa(mod, mod, "%s — %s. Não há correção "
                                  "automática: veja as ocorrências e corrija "
                                  "na grade ou no ERP." % (qtd, onde),
                                  PENDENTE, revisar(mod), "Ver ocorrências…",
                                  n))
    for mod in ctx.get("vistos") or ():
        if mod not in presentes and mod not in TODOS_RECALCULOS:
            tarefas.append(Tarefa(mod, mod, "Corrigido: o diagnóstico não "
                                  "acusa mais.", FEITA))
    return tarefas


def _recalculo(layout, achados, ctx):
    por_mod = {m: n for m, _o, n, _l in diagnostico.resumo_por_modulo(achados)}
    feitos = ctx.get("recalculados") or ()
    if any(a.tipo == "depois_do_9999" for a in achados):
        return [Tarefa(mod, mod, "Não conferido: há registros depois do "
                       "encerramento, sem ligação com as notas.", PENDENTE)
                for mod in RECALCULOS.get(layout, ())]
    tarefas = []
    for mod in RECALCULOS.get(layout, ()):
        n = por_mod.get(mod, 0)
        if n:
            estado, detalhe = PENDENTE, (
                "%s: os totais não fecham com os documentos."
                % _plural(n, "divergência", "divergências"))
        elif ctx.get("corrigido") and mod not in feitos:
            estado, detalhe = PENDENTE, (
                "Houve correção nos documentos: recalcule para os totais "
                "acompanharem.")
        else:
            estado, detalhe = FEITA, "Os totais fecham com os documentos."
        tarefas.append(Tarefa(mod, mod, detalhe, estado, mod,
                              "Recalcular…", n))
    return tarefas


def _geracao(ctx):
    if ctx.get("alterado"):
        salvar = Tarefa("salvar", "Salvar o arquivo corrigido",
                        "Há alterações não salvas. Salvar guarda uma versão "
                        "nova; a anterior continua em Versões do arquivo.",
                        PENDENTE, SALVAR, "Salvar")
    else:
        salvar = Tarefa("salvar", "Arquivo salvo",
                        "Nenhuma alteração pendente.", FEITA)
    return [salvar,
            Tarefa("versoes", "Conferir o que mudou",
                   "Compare a versão importada com a atual, alteração por "
                   "alteração, ou restaure uma versão anterior.",
                   OPCIONAL, VERSOES, "Versões do arquivo…")]


def _validacao(ctx):
    if ctx.get("validada"):
        return [Tarefa("validada", "Versão validada no PVA",
                       "A versão salva está marcada como validada.", FEITA,
                       VERSOES, "Versões do arquivo…")]
    return [
        Tarefa("pva", "Validar no PVA",
               "Importa e valida o arquivo salvo no validador oficial."
               + (" Salve antes." if ctx.get("alterado") else ""),
               PENDENTE, PVA, "Abrir no PVA…"),
        Tarefa("validada", "Confirmar a validação",
               "Depois que o PVA validar sem erros, marque aqui: a versão "
               "fica registrada como validada.",
               PENDENTE, VALIDADA, "Marcar como validada"),
    ]


def montar(layout, achados, info, ctx):
    """As seis etapas, na ordem. `ctx`: `empresa` (cadastrada?), `xmls`
    (quantidade, ou None), `origem_xmls`, `alterado`, `corrigido` (houve
    correção desde o último recálculo), `recalculados`, `validada`,
    `vistos` (módulos já acusados nesta sessão), `com_acao` (módulos que
    têm correção automática) e `pulados` (`{etapa: motivo}`)."""
    tarefas = {
        "configuracao": _configuracao(ctx),
        "conferencia": _conferencia(achados, info, ctx),
        "correcao": _correcao(achados, ctx),
        "recalculo": _recalculo(layout, achados, ctx),
        "geracao": _geracao(ctx),
        "validacao": _validacao(ctx),
    }
    pulados = ctx.get("pulados") or {}
    etapas = [Etapa(i, nome, tarefas[i], pulados.get(i, ""))
              for i, nome in ETAPAS]
    # quem gera ou valida depois de pular etapa vê isso escrito na própria
    # etapa: o arquivo sai sem o que as etapas puladas fariam
    for i in (4, 5):
        antes = puladas(etapas[:i])
        if antes:
            etapas[i].tarefas.insert(0, Tarefa(
                "puladas", "Etapas puladas antes desta",
                "%s. O arquivo sai sem o que essas etapas fariam."
                % "; ".join("%s — %s" % par for par in antes), AVISO))
    return etapas


def modulos_de_correcao(achados):
    """Os módulos que o diagnóstico acusa agora — para lembrar o que já foi
    visto e mostrar como corrigido quando sumir."""
    return [g[0] for g in diagnostico.resumo_por_modulo(achados)]


def limite(etapas):
    """Índice da etapa mais adiante que a pessoa pode abrir: a primeira que
    não está concluída nem pulada (a última, se todas estão). As seguintes
    ficam bloqueadas — para passar por cima de uma etapa é preciso pulá-la,
    dizendo o motivo."""
    for i, e in enumerate(etapas):
        if e.estado not in RESOLVIDAS:
            return i
    return len(etapas) - 1


def proxima(etapas):
    """A etapa em que o trabalho está: a primeira por resolver."""
    return limite(etapas)


def pode_pular(etapas, i):
    """A última etapa (validação) não se pula: não há o que liberar depois
    dela, e a conclusão só existe com a validação."""
    return i < len(etapas) - 1 and etapas[i].estado in (PARCIAL, NAO_FEITO)


def puladas(etapas):
    """`[(nome da etapa, motivo)]` das etapas puladas."""
    return [(e.nome, e.motivo) for e in etapas if e.estado == PULADO]


def faltam(etapas):
    """`[(nome da etapa, tarefas pendentes)]` do que ainda não foi feito
    (as puladas ficam de fora: aparecem com o motivo)."""
    return [(e.nome, len(e.pendentes)) for e in etapas
            if e.estado in (PARCIAL, NAO_FEITO)]


def linha_de_contexto(etapas):
    """O estado do trabalho numa linha, sempre à vista: o que foi pulado
    (com o motivo) e o que falta. Só fala em conclusão com tudo feito."""
    partes = []
    pul = puladas(etapas)
    if pul:
        partes.append("Etapas puladas: " + "; ".join(
            "%s — %s" % par for par in pul))
    falta = faltam(etapas)
    if falta:
        partes.append("Falta: " + "; ".join("%s (%d)" % par for par in falta))
    if not partes:
        return ("Todas as etapas concluídas: arquivo corrigido, salvo e "
                "validado no PVA.")
    return ". ".join(partes) + "."
