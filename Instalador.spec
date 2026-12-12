# -*- mode: python ; coding: utf-8 -*-
r"""Empacotamento do instalador (PyInstaller, arquivo único).

Leva os três executáveis de modo fixo (`dist/SPED Tables Quick.exe`,
`… Companion.exe`, `… Full.exe`) dentro, em `payload/` — o arquivo único
os guarda compactados —, e os widgets do programa que as páginas usam
(cadastro rápido, fontes de XML, organização). Gere os executáveis antes:

    python ferramentas/gerar_executavel.py
    python ferramentas/gerar_instalador.py
"""

import os
import sys

import PyQt6

sys.path.insert(0, os.path.join(SPECPATH, "ferramentas"))
import modulos_por_modo  # noqa: E402

_payload = []
for _modo in modulos_por_modo.MODOS:
    _exe = os.path.join("dist", modulos_por_modo.NOMES[_modo] + ".exe")
    if not os.path.isfile(_exe):
        raise SystemExit("Falta %s: gere os executáveis antes." % _exe)
    _payload.append((_exe, "payload"))

_traducoes_qt = os.path.join(os.path.dirname(PyQt6.__file__), "Qt6",
                             "translations")
_qm = [(os.path.join(_traducoes_qt, "qtbase_pt_BR.qm"), "traducoes")]

_EXCLUIR = [
    "firebirdsql", "pyodbc", "pymysql", "openpyxl",
    "lzma", "_lzma", "bz2", "_bz2", "compression.zstd", "_zstd",
    "tkinter", "_tkinter", "unittest", "pydoc", "pydoc_data", "doctest",
    "lib2to3", "idlelib", "turtle", "turtledemo", "ensurepip", "venv",
    "curses", "_curses",
    "PyQt6.QtNetwork", "PyQt6.QtSvg", "PyQt6.QtPdf", "PyQt6.QtDBus",
    "PyQt6.QtOpenGL", "PyQt6.QtOpenGLWidgets", "PyQt6.QtPrintSupport",
    "PyQt6.QtQml", "PyQt6.QtQuick", "PyQt6.QtMultimedia", "PyQt6.QtSql",
    "PyQt6.QtXml", "PyQt6.QtTest", "PyQt6.QtWebEngineCore",
]
_QT_FORA = ("opengl32sw.dll", "d3dcompiler_47.dll", "qt6pdf", "qt6network",
            "qt6svg", "qt6qml", "qt6quick", "qt6opengl", "qt6dbus",
            "qt6virtualkeyboard")
_PLUGINS_FICAM = {"platforms/qwindows.dll",
                  "styles/qmodernwindowsstyle.dll",
                  "imageformats/qico.dll"}


def _desnecessario(destino):
    d = destino.replace("\\", "/").lower()
    nome = d.rsplit("/", 1)[-1]
    if "/qt6/translations/" in d:
        return True
    if "/qt6/plugins/" in d:
        return d.split("/qt6/plugins/", 1)[1] not in _PLUGINS_FICAM
    return nome.startswith(_QT_FORA) or nome in _QT_FORA


a = Analysis(
    [os.path.join("instalador", "__main__.py")],
    pathex=[SPECPATH],
    binaries=[],
    datas=_qm + [("icon.ico", "."),
                 ("recursos/fontes/Inter-Variable-latin.ttf",
                  "recursos/fontes"),
                 ("recursos/fontes/JetBrainsMono-Variable-latin.ttf",
                  "recursos/fontes")] + _payload,
    hiddenimports=["instalador.paginas"],
    excludes=_EXCLUIR,
    noarchive=False,
    optimize=0,
)
a.binaries = [t for t in a.binaries if not _desnecessario(t[0])]
a.datas = [t for t in a.datas if not _desnecessario(t[0])]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='SPED Tables Instalador',
    debug=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,
    icon=['icon.ico'],
)
