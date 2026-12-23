# -*- coding: utf-8 -*-
"""Ícones desenhados em runtime para a folha de estilo.

O Qt Style Sheets não aceita data URI, e substituir o fundo do indicador de um
QCheckBox descarta o desenho nativo do "✓". Em vez de arrastar arquivos .png
pelo projeto, desenhamos os poucos ícones necessários e gravamos numa pasta
temporária, referenciada pelo QSS.

Os arquivos são nomeados pela paleta, para que trocar de tema não reaproveite
um ícone com a cor do tema anterior.

Portado do Backup Maximus (PySide6) para PyQt6: aqui os enums são acessados
pelo nome completo — `Qt.GlobalColor.transparent`, não `Qt.transparent`.
"""

import os
import tempfile

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import (QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap,
                         QPolygonF)

_cache = {}


def _pasta():
    caminho = os.path.join(tempfile.gettempdir(), "sped_tables_icones")
    os.makedirs(caminho, exist_ok=True)
    return caminho


def _gravar(nome, pixmap):
    """Devolve o caminho no formato que o QSS entende (barras normais)."""
    caminho = os.path.join(_pasta(), nome)
    pixmap.save(caminho, "PNG")
    return caminho.replace("\\", "/")


def _check(tam, cor):
    pixmap = QPixmap(tam, tam)
    pixmap.fill(Qt.GlobalColor.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    caneta = QPen(QColor(cor))
    caneta.setWidthF(tam * 0.16)
    caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
    caneta.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(caneta)
    # traço do "✓" em coordenadas proporcionais ao tamanho
    p.drawPolyline(QPolygonF([
        QPointF(tam * 0.22, tam * 0.52),
        QPointF(tam * 0.42, tam * 0.72),
        QPointF(tam * 0.78, tam * 0.28),
    ]))
    p.end()
    return pixmap


# o "v" aberto para baixo, em coordenadas proporcionais; as outras direções
# são a mesma forma girada
_PONTAS = {
    "baixo": ((0.22, 0.38), (0.50, 0.66), (0.78, 0.38)),
    "cima": ((0.22, 0.62), (0.50, 0.34), (0.78, 0.62)),
    "direita": ((0.38, 0.22), (0.66, 0.50), (0.38, 0.78)),
    "esquerda": ((0.62, 0.22), (0.34, 0.50), (0.62, 0.78)),
}


def _ponto(tam, cor):
    """O miolo do botão de opção marcado."""
    pixmap = QPixmap(tam, tam)
    pixmap.fill(Qt.GlobalColor.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(cor))
    p.drawEllipse(QPointF(tam / 2, tam / 2), tam * 0.22, tam * 0.22)
    p.end()
    return pixmap


def _chevron(larg, alt, cor, direcao="baixo"):
    pixmap = QPixmap(larg, alt)
    pixmap.fill(Qt.GlobalColor.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    caneta = QPen(QColor(cor))
    caneta.setWidthF(1.6)
    caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
    caneta.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(caneta)
    p.drawPolyline(QPolygonF([QPointF(larg * x, alt * y)
                              for x, y in _PONTAS[direcao]]))
    p.end()
    return pixmap


# Os ícones da barra e da faixa, numa grade de 24 (formas do mockup v3).
# Comandos, sempre absolutos: M x y, L x y…, Q cx cy x y, C (três pontos),
# Z fecha e E cx cy raio desenha um círculo.
ICONES = {
    "abrir": "M 3 7 L 3 5 Q 3 3 5 3 L 9 3 L 11 6 L 19 6 Q 21 6 21 8 L 21 10 "
             "M 3 7 L 3 19 Q 3 21 5 21 L 18 21 L 21 10 L 6 10 L 3 19",
    "salvar": "M 5 3 L 16 3 L 21 8 L 21 19 Q 21 21 19 21 L 5 21 "
              "Q 3 21 3 19 L 3 5 Q 3 3 5 3 Z M 7 3 L 7 8 L 15 8 L 15 3 "
              "M 7 21 L 7 13 L 17 13 L 17 21",
    "salvar_como": "M 12 3 L 5 3 Q 3 3 3 5 L 3 19 Q 3 21 5 21 L 19 21 "
                   "Q 21 21 21 19 L 21 12 M 18 3 L 21 6 L 12 15 L 9 15 "
                   "L 9 12 Z",
    "pva": "M 22 2 L 11 13 M 22 2 L 15 22 L 11 13 L 2 9 Z",
    "empresas": "M 4 21 L 4 4 Q 4 3 5 3 L 14 3 Q 15 3 15 4 L 15 21 "
                "M 15 9 L 19 9 Q 20 9 20 10 L 20 21 M 2 21 L 22 21 "
                "M 8 7 L 11 7 M 8 11 L 11 11 M 8 15 L 11 15",
    "ajuda": "E 12 12 9 M 9.5 9 C 9.5 5.7 14.5 5.7 14.5 9 "
             "C 14.5 11 12 11 12 13 M 12 16.8 L 12 17",
    "config": "M 4 7 L 14 7 M 18 7 L 20 7 M 4 17 L 6 17 M 10 17 L 20 17 "
              "E 16 7 2 E 8 17 2",
    "sol": "E 12 12 4 M 12 2 L 12 4 M 12 20 L 12 22 M 2 12 L 4 12 "
           "M 20 12 L 22 12 M 5 5 L 6.4 6.4 M 17.6 17.6 L 19 19 "
           "M 5 19 L 6.4 17.6 M 17.6 6.4 L 19 5",
    "lua": "M 21 12.8 C 20.5 17.4 16.6 21 12 21 C 7 21 3 17 3 12 "
           "C 3 7.4 6.6 3.5 11.2 3 C 9.8 4.4 9 6.1 9 8 "
           "C 9 11.9 12.1 15 16 15 C 17.9 15 19.6 14.2 21 12.8 Z",
    "fechar": "M 6 6 L 18 18 M 18 6 L 6 18",
    "diagnostico": "M 3 12 L 7 12 L 10 4 L 14 20 L 17 12 L 21 12",
    "assistente": "M 9 11 L 12 14 L 20 6 M 20 12 L 20 19 Q 20 21 18 21 "
                  "L 5 21 Q 3 21 3 19 L 3 6 Q 3 4 5 4 L 14 4",
}
_GRADE = 24
_TRACO = 1.6
_LADO = 16                        # o ícone em 1x
_ESCALAS = (1, 1.5, 2)
_desenhados = {}


def _forma(desenho):
    """O `QPainterPath` dos comandos de `ICONES`."""
    caminho = QPainterPath()
    partes = desenho.split()
    comando, i = "", 0

    def ponto():
        nonlocal i
        p = QPointF(float(partes[i]), float(partes[i + 1]))
        i += 2
        return p

    while i < len(partes):
        if partes[i].isalpha():
            comando = partes[i]
            i += 1
        if comando == "Z":
            caminho.closeSubpath()
        elif comando == "M":
            caminho.moveTo(ponto())
        elif comando == "L":
            caminho.lineTo(ponto())
        elif comando == "Q":
            controle = ponto()
            caminho.quadTo(controle, ponto())
        elif comando == "C":
            primeiro, segundo = ponto(), ponto()
            caminho.cubicTo(primeiro, segundo, ponto())
        else:                                   # E: círculo
            centro, raio = ponto(), float(partes[i])
            i += 1
            caminho.addEllipse(centro, raio, raio)
    return caminho


def _desenho(forma, cor, escala, vao):
    pixmap = QPixmap(round((_LADO + vao) * escala), round(_LADO * escala))
    pixmap.setDevicePixelRatio(escala)
    pixmap.fill(Qt.GlobalColor.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(_LADO / _GRADE, _LADO / _GRADE)
    caneta = QPen(QColor(cor))
    caneta.setWidthF(_TRACO)
    caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
    caneta.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(caneta)
    p.drawPath(forma)
    p.end()
    return pixmap


def icone(nome, paleta, vao=0):
    """O `QIcon` de `ICONES[nome]`: `ink`, e `ink_3` desabilitado. `vao` é a
    margem à direita do desenho: o `QToolButton` não tem como afastar o
    ícone do texto."""
    guardado = _desenhados.get((nome, paleta.nome, vao))
    if guardado is None:
        forma = _forma(ICONES[nome])
        guardado = QIcon()
        for modo, cor in ((QIcon.Mode.Normal, paleta.ink),
                          (QIcon.Mode.Disabled, paleta.ink_3)):
            for escala in _ESCALAS:
                guardado.addPixmap(_desenho(forma, cor, escala, vao), modo)
        _desenhados[(nome, paleta.nome, vao)] = guardado
    return guardado


def caminhos(paleta):
    """Gera (uma vez por paleta) e devolve os caminhos dos ícones."""
    guardado = _cache.get(paleta.nome)
    if guardado is not None:
        return guardado

    suf = paleta.nome
    art = {
        "check": _gravar("check_%s.png" % suf, _check(14, paleta.on_accent)),
        "chevron": _gravar("chevron_%s.png" % suf,
                           _chevron(12, 12, paleta.ink_2)),
        "chevron_off": _gravar("chevron_off_%s.png" % suf,
                               _chevron(12, 12, paleta.ink_3)),
        # marca do item de menu marcado e miolo do botão de opção
        "check_menu": _gravar("check_menu_%s.png" % suf,
                              _check(14, paleta.ink)),
        "ponto": _gravar("ponto_%s.png" % suf, _ponto(14, paleta.on_accent)),
    }
    # setas dos campos numéricos, da ordenação, dos submenus e da rolagem
    # das abas: o Qt desenharia as do estilo nativo, pretas nos dois temas
    for direcao in ("cima", "baixo", "direita", "esquerda"):
        for sufixo, cor in (("", paleta.ink_2), ("_off", paleta.ink_3)):
            chave = "seta_%s%s" % (direcao, sufixo)
            art[chave] = _gravar("%s_%s.png" % (chave, suf),
                                 _chevron(10, 10, cor, direcao))
    _cache[paleta.nome] = art
    return art
