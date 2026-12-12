# -*- coding: utf-8 -*-
"""O instalador do SPED Tables.

    instalador.exe                  instala (ou atualiza)
    instalador.exe --trocar-modo    troca o modo da instalação desta pasta
    instalador.exe --desinstalar    desinstala (pergunta se mantém os dados)

Do código-fonte: `python -m instalador`, com os executáveis em `dist/`.
"""

import os
import shutil
import subprocess
import sys
import tempfile

from instalador import desinstalacao, instalacao


def _payload():
    """`{modo: executável}` — dentro do instalador (empacotado) ou em
    `dist/` (código-fonte)."""
    base = getattr(sys, "_MEIPASS", None)
    pasta = os.path.join(base, "payload") if base else os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dist")
    return {modo: os.path.join(pasta, nome)
            for modo, nome in instalacao.NOMES.items()
            if os.path.isfile(os.path.join(pasta, nome))}


def _argumento(nome):
    if nome in sys.argv:
        i = sys.argv.index(nome)
        return sys.argv[i + 1] if i + 1 < len(sys.argv) else ""
    return None


def _preparar_qt():
    from PyQt6.QtWidgets import QApplication

    from sped_tables.interface import estilo, tema
    from sped_tables.interface.app import instalar_traducao
    app = QApplication(sys.argv)
    instalar_traducao(app)
    tema.carregar_fontes()
    estilo.instalar(app)
    app.setStyleSheet(tema.folha_estilo())
    return app


def desinstalar():
    from PyQt6.QtWidgets import QCheckBox, QMessageBox
    destino = _argumento("--destino") or os.path.dirname(
        os.path.abspath(sys.executable))
    # o executável em uso não se apaga: roda de uma cópia na pasta temporária
    if getattr(sys, "frozen", False) and "--fora" not in sys.argv:
        copia = os.path.join(tempfile.gettempdir(),
                             "sped_tables_desinstalar_%d.exe" % os.getpid())
        shutil.copyfile(sys.executable, copia)
        subprocess.Popen([copia, "--desinstalar", "--destino", destino,
                          "--fora"])
        return 0
    app = _preparar_qt()                                    # noqa: F841
    caixa = QMessageBox(QMessageBox.Icon.Question, "Desinstalar",
                        "Desinstalar o SPED Tables de %s?" % destino)
    apagar = QCheckBox("Apagar também os dados (cadastro, cópias dos SPED, "
                       "XMLs organizados)")
    caixa.setCheckBox(apagar)
    sim = caixa.addButton("Desinstalar", QMessageBox.ButtonRole.AcceptRole)
    caixa.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
    caixa.exec()
    if caixa.clickedButton() is not sim:
        return 1
    try:
        sobrou = desinstalacao.desinstalar(
            destino, manter_dados=not apagar.isChecked())
    except instalacao.InstalacaoFalhou as exc:
        QMessageBox.warning(None, "Desinstalar", str(exc))
        return 1
    QMessageBox.information(
        None, "Desinstalar", "Desinstalado." if not sobrou else
        "%d arquivo(s) em uso ficaram. Feche o programa e desinstale de novo "
        "(a entrada continua em Aplicativos)." % len(sobrou))
    return 0


def instalar():
    from sped_tables.version import __version__
    trocar = "--trocar-modo" in sys.argv
    destino = (os.path.dirname(os.path.abspath(sys.executable)) if trocar
               else instalacao.local_registrado()
               or instalacao.destino_padrao())
    atual = instalacao.ler(destino)
    # as páginas leem e gravam o cadastro na pasta de dados da instalação
    os.environ["SPED_TABLES_DADOS"] = (atual or {}).get("pasta_dados") \
        or instalacao.dados_padrao()
    app = _preparar_qt()
    from instalador.paginas import Assistente
    payload = _payload()
    if not payload:
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.critical(None, "Instalar o SPED Tables",
                             "Os executáveis não estão no instalador.")
        return 1
    assistente = Assistente(payload, destino, atual=atual,
                            versao=__version__)
    assistente.show()
    return app.exec()


def main():
    if "--desinstalar" in sys.argv:
        return desinstalar()
    return instalar()


if __name__ == "__main__":
    sys.exit(main())
