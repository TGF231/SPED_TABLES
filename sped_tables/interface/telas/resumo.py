# -*- coding: utf-8 -*-
"""Aba de resumo do arquivo aberto."""

import datetime
import os

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QHBoxLayout, QLabel, QScrollArea, QVBoxLayout,
                             QWidget)

from sped_tables.version import APP_NAME
from sped_tables.version import __version__
from sped_tables.interface import tema
from sped_tables.interface import tema_tokens as megui
from sped_tables.interface.comum import (_br, _data_br, cartao,
                                         cartao_de_numero)


class ResumoWidget(QWidget):
    """Aba de resumo: quem é o arquivo, os números do período em cartões
    (ICMS: débitos, créditos e o que recolher; Contribuições: receitas e
    bases) e, em quadros, a apuração por CST/CFOP e os registros por bloco.
    Só o detalhamento por CST/CFOP continua em tabela — ali o dado é
    tabular."""

    def __init__(self, doc, caminho, parent=None):
        super().__init__(parent)
        self.doc = doc
        ext = QVBoxLayout(self)
        ext.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(scroll.Shape.NoFrame)
        ext.addWidget(scroll)
        cont = QWidget()
        scroll.setWidget(cont)
        lay = QVBoxLayout(cont)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(12)

        def v(nome):
            i = doc._ix("0000", nome)
            r0 = next((r for r in doc.registros if r.reg == "0000"), None)
            return (r0.valor(i) if (r0 and i is not None) else "") or ""

        tipo = ("EFD Contribuições" if doc.layout == "CONTRIB"
                else "EFD ICMS/IPI")
        nome = v("NOME") or "—"
        cnpj = v("CNPJ")
        cnpj_fmt = ("%s.%s.%s/%s-%s" % (cnpj[0:2], cnpj[2:5], cnpj[5:8],
                                        cnpj[8:12], cnpj[12:14])
                    if len(cnpj) == 14 else (cnpj or "—"))
        periodo = "%s a %s" % (_data_br(v("DT_INI")), _data_br(v("DT_FIN")))
        mod = "—"
        if caminho and os.path.exists(caminho):
            ts = os.path.getmtime(caminho)
            mod = datetime.datetime.fromtimestamp(ts).strftime(
                "%d/%m/%Y %H:%M:%S")
        nome_arq = os.path.basename(caminho) if caminho else "(não salvo)"

        # ---- quem é o arquivo ---------------------------------------------
        titulo = QLabel(nome)
        titulo.setProperty("role", "tituloInicial")
        titulo.setWordWrap(True)
        lay.addWidget(titulo)
        linha = QLabel("  ·  ".join((
            tipo, periodo, "CNPJ %s" % cnpj_fmt, "IE %s" % (v("IE") or "—"),
            "UF %s" % (v("UF") or "—"))))
        linha.setProperty("role", "info")
        linha.setWordWrap(True)
        lay.addWidget(linha)
        arquivo = QLabel("%s  ·  modificado em %s  ·  %s v%s" % (
            nome_arq, mod, APP_NAME, __version__))
        arquivo.setProperty("role", "dica")
        arquivo.setWordWrap(True)
        lay.addWidget(arquivo)

        # ---- os números do período ----------------------------------------
        faixa = QHBoxLayout()
        faixa.setSpacing(megui.ESPACO["3"])
        self.cartoes = {}
        numeros = [("registros", "%d" % len(doc.registros), "registros")]
        numeros += self._numeros_do_periodo()
        for chave, numero, legenda in numeros:
            quadro, valor, _texto = cartao_de_numero(legenda, numero)
            self.cartoes[chave] = valor
            faixa.addWidget(quadro, 1)
        lay.addLayout(faixa)

        # ---- apuração do período (conforme o layout) ---------------------
        if doc.layout == "ICMS":
            self._painel_icms(lay)
        else:
            self._painel_contrib(lay)

        # ---- lista simples de registros (agrupada por bloco) -------------
        from collections import Counter
        cont_reg = Counter(r.reg for r in doc.registros)
        nomes_bloco = {
            "0": "Abertura", "A": "Serviços", "B": "ISS", "C": "Mercadorias",
            "D": "Transporte/Serviços", "E": "Apuração ICMS/IPI", "F": "Demais",
            "G": "CIAP", "H": "Inventário", "I": "Outras", "K": "Produção",
            "M": "PIS/COFINS", "P": "Previdenciária", "1": "Outras",
            "9": "Controle",
        }
        por_bloco = {}
        for reg in sorted(cont_reg):
            por_bloco.setdefault(reg[0], []).append(
                "%s&nbsp;(%d)" % (reg, cont_reg[reg]))
        linhas_html = []
        for b in sorted(por_bloco):
            rot = nomes_bloco.get(b, "")
            linhas_html.append(
                "<div style='margin:3px 0'><b>Bloco %s</b>"
                "<span style='color:%s'> — %s:</span> %s</div>"
                % (b, tema.atual().ink_2, rot, ", ".join(por_bloco[b])))
        lst = QLabel("".join(linhas_html))
        lst.setTextFormat(Qt.TextFormat.RichText)
        lst.setWordWrap(True)
        self._em_quadro(lay, "Registros por bloco", lst)
        lay.addStretch(1)

    # ---------------------------------------------------------- painel
    @staticmethod
    def _em_quadro(lay, titulo, conteudo):
        quadro = cartao()
        interno = QVBoxLayout(quadro)
        rotulo = QLabel(titulo)
        rotulo.setProperty("role", "subtitulo")
        interno.addWidget(rotulo)
        interno.addWidget(conteudo)
        lay.addWidget(quadro)
        return quadro

    def _numeros_do_periodo(self):
        """`(chave, número, legenda)` dos cartões, conforme o leiaute."""
        doc = self.doc
        if doc.layout == "ICMS":
            ap = doc.apuracao_e110()
            if not ap:
                return []
            return [(chave, _br(ap.get(campo, 0.0)), legenda)
                    for chave, campo, legenda in (
                        ("debitos", "VL_TOT_DEBITOS", "débitos de ICMS"),
                        ("creditos", "VL_TOT_CREDITOS", "créditos de ICMS"),
                        ("recolher", "VL_ICMS_RECOLHER", "ICMS a recolher"),
                        ("transportar", "VL_SLD_CREDOR_TRANSPORTAR",
                         "saldo credor a transportar"))]
        c = doc.consolidacao_cst_pis_cofins()
        return [("receitas", _br(c["tot_receitas"][0]), "receitas e saídas"),
                ("bc_pis", _br(c["tot_receitas"][1]), "base de PIS/Pasep"),
                ("bc_cofins", _br(c["tot_receitas"][2]), "base de COFINS"),
                ("aquisicoes", _br(c["tot_aquisicoes"][0]),
                 "aquisições, custos e despesas")]

    # ---------------------------------------------------------- helpers UI
    @staticmethod
    def _tabela_html(titulo, colunas, linhas, total=None, aligns=None):
        aligns = aligns or (["left"] + ["right"] * (len(colunas) - 1))
        borda = tema.atual().border_2
        th = "".join("<th style='text-align:%s;padding:2px 10px;"
                     "border-bottom:1px solid %s'>%s</th>" % (a, borda, c)
                     for a, c in zip(aligns, colunas))
        trs = []
        for ln in linhas:
            tds = "".join("<td style='text-align:%s;padding:1px 10px'>%s</td>"
                          % (a, x) for a, x in zip(aligns, ln))
            trs.append("<tr>%s</tr>" % tds)
        tot_html = ""
        if total is not None:
            tds = "".join("<td style='text-align:%s;padding:3px 10px;"
                          "border-top:1px solid %s;font-weight:bold'>%s</td>"
                          % (a, borda, x) for a, x in zip(aligns, total))
            tot_html = "<tr>%s</tr>" % tds
        return ("<div style='font-weight:bold;margin:10px 0 2px'>%s</div>"
                "<table cellspacing='0' style='font-size:12px'>"
                "<tr>%s</tr>%s%s</table>"
                % (titulo, th, "".join(trs), tot_html))

    def _painel_icms(self, lay):
        doc = self.doc
        cols = ["CST", "CFOP", "Alíq.", "Valor Operação", "BC ICMS",
                "Valor ICMS", "BC ST", "ICMS ST"]

        def montar(op, titulo):
            linhas, tot = doc.resumo_c190(op)
            corpo = [[c, f, _br(a), _br(vo), _br(vb), _br(vi), _br(vbs),
                      _br(vis)] for (c, f, a, vo, vb, vi, vbs, vis) in linhas]
            total = ["TOTAL", "", "", _br(tot[0]), _br(tot[1]), _br(tot[2]),
                     _br(tot[3]), _br(tot[4])]
            return self._tabela_html(titulo, cols, corpo, total)

        html = (montar("0", "Entradas — resumo por CST / CFOP / alíquota")
                + montar("1", "Saídas — resumo por CST / CFOP / alíquota"))

        ap = doc.apuracao_e110()
        if ap:
            itens = [
                ("Saídas com débito do imposto", "VL_TOT_DEBITOS"),
                ("Créditos por entradas e aquisições", "VL_TOT_CREDITOS"),
                ("Ajustes a débito", "VL_TOT_AJ_DEBITOS"),
                ("Ajustes a crédito", "VL_TOT_AJ_CREDITOS"),
                ("Saldo credor do período anterior", "VL_SLD_CREDOR_ANT"),
                ("Saldo devedor apurado", "VL_SLD_APURADO"),
                ("ICMS a recolher", "VL_ICMS_RECOLHER"),
                ("Saldo credor a transportar", "VL_SLD_CREDOR_TRANSPORTAR"),
            ]
            linhas = [[rot, _br(ap.get(k, 0.0))] for rot, k in itens]
            html += self._tabela_html(
                "Apuração do ICMS — operações próprias (E110)",
                ["Descrição", "Valor R$"], linhas,
                aligns=["left", "right"])

        w = QLabel(html)
        w.setTextFormat(Qt.TextFormat.RichText)
        self._em_quadro(lay, "Apuração do ICMS no período", w)

    def _painel_contrib(self, lay):
        c = self.doc.consolidacao_cst_pis_cofins()
        cols = ["CST", "Valor Total do Item", "BC PIS/Pasep", "BC COFINS"]

        def corpo(linhas):
            return [[cst, _br(vi), _br(bp), _br(bc)]
                    for (cst, vi, bp, bc) in linhas]

        html = self._tabela_html(
            "Receitas / Saídas", cols, corpo(c["receitas"]),
            ["TOTAL RECEITAS/SAÍDAS", _br(c["tot_receitas"][0]),
             _br(c["tot_receitas"][1]), _br(c["tot_receitas"][2])])
        html += self._tabela_html(
            "Aquisições / Custos / Despesas", cols, corpo(c["aquisicoes"]),
            ["TOTAL AQUISIÇÕES/CUSTOS", _br(c["tot_aquisicoes"][0]),
             _br(c["tot_aquisicoes"][1]), _br(c["tot_aquisicoes"][2])])
        if c["outras"]:
            html += self._tabela_html("Outras operações (CST 99)", cols,
                                      corpo(c["outras"]))
        w = QLabel(html)
        w.setTextFormat(Qt.TextFormat.RichText)
        self._em_quadro(lay, "PIS/COFINS por CST no período", w)
