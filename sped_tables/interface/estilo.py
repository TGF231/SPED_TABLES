# -*- coding: utf-8 -*-
"""O que a folha de estilo não alcança, acertado no polimento do widget.

O QSS do tema dá a todo campo o mesmo recuo (`padding`). No campo numérico
e no de data (`QAbstractSpinBox`) o Qt aplica só o recuo **vertical**: o
editor interno é posicionado a partir da borda esquerda do widget, e o
texto fica colado nela — nenhum seletor move isso (nem `padding-left` no
campo, nem regra para o `QLineEdit` de dentro, que herda o desenho do pai).

O conserto é dar ao editor interno uma margem de texto igual ao recuo do
tema. Para valer em **todo** campo, inclusive os de `QInputDialog` e os que
ainda vão ser escritos, isso é feito num `QProxyStyle`: o Qt chama
`polish()` uma vez por widget (e de novo quando a folha de estilo é
reaplicada, na troca de tema ou de densidade), sem custo por evento.
"""

from PyQt6.QtWidgets import QAbstractSpinBox, QDateTimeEdit, QProxyStyle

from sped_tables.interface import tema


class EstiloDoPrograma(QProxyStyle):
    """O estilo da plataforma, com o recuo do campo numérico acertado."""

    def polish(self, alvo):
        # o mesmo método atende aos três `polish` do Qt (widget, aplicação
        # e paleta — este devolve a paleta)
        resultado = super().polish(alvo)
        if isinstance(alvo, QAbstractSpinBox):
            editor = alvo.lineEdit()
            if editor is not None:
                # o campo de data com calendário é montado como lista de
                # escolha, e nele o Qt respeita o recuo: a margem dobraria
                com_calendario = (isinstance(alvo, QDateTimeEdit)
                                  and alvo.calendarPopup())
                editor.setTextMargins(
                    0 if com_calendario else tema.recuo_do_campo(), 0, 0, 0)
        return resultado


def instalar(app):
    """Põe o estilo na aplicação. A referência fica em `app._estilo`: sem
    ela o objeto Python some e o estilo com ele (como os tradutores)."""
    app._estilo = EstiloDoPrograma()
    app.setStyle(app._estilo)
    return app._estilo
