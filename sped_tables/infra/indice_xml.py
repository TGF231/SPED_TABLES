# -*- coding: utf-8 -*-
"""Índice dos XMLs já sondados: de quem é cada arquivo.

Numa pasta geral com os XMLs de todas as empresas, a segunda leitura não
precisa abrir de novo o que já se sabe ser de outra empresa. O índice
guarda, por arquivo (caminho, tamanho e data de modificação), o tipo do
documento e os CNPJ das partes. Arquivo trocado muda de tamanho ou de data
e é sondado de novo.

É **só cache**: `indice_xml.db` na pasta de dados pode ser apagado a
qualquer hora. Banco que não abre (disco cheio, arquivo corrompido, pasta
sem permissão) desliga o índice em silêncio — a leitura continua, só mais
lenta. Usa o `sqlite3` da biblioteca padrão.
"""

import ntpath
import os
import sqlite3

from sped_tables.infra import dados

ARQUIVO = "indice_xml.db"


def caminho():
    return dados.caminho(ARQUIVO)


def _chave(cam):
    return ntpath.normcase(os.path.abspath(cam))


class Indice:
    """Use com `with indice_xml.abrir() as ind:` — uma conexão por
    leitura, gravada no fim."""

    def __init__(self, arquivo):
        self._con = None
        try:
            self._con = sqlite3.connect(arquivo)
            self._con.execute(
                "CREATE TABLE IF NOT EXISTS xml (caminho TEXT PRIMARY KEY, "
                "tamanho INTEGER, mtime INTEGER, tipo TEXT, cnpjs TEXT)")
        except (sqlite3.Error, OSError):
            self._desligar()

    def _desligar(self):
        if self._con is not None:
            try:
                self._con.close()
            except sqlite3.Error:
                pass
        self._con = None

    def consultar(self, cam, tamanho, mtime_ns):
        """`(tipo, frozenset de CNPJ)` do arquivo, ou None se ele não está
        no índice (ou mudou desde que entrou)."""
        if self._con is None:
            return None
        try:
            linha = self._con.execute(
                "SELECT tipo, cnpjs FROM xml WHERE caminho = ? AND "
                "tamanho = ? AND mtime = ?",
                (_chave(cam), tamanho, mtime_ns)).fetchone()
        except sqlite3.Error:
            self._desligar()
            return None
        if linha is None:
            return None
        return linha[0], frozenset(c for c in linha[1].split(",") if c)

    def contar(self, pasta, cnpj):
        """Quantos documentos (eventos fora) da pasta e das subpastas o
        índice já sabe serem do `cnpj` — sem tocar no disco."""
        if self._con is None:
            return 0
        prefixo = _chave(pasta).rstrip("\\") + "\\"
        try:
            linha = self._con.execute(
                "SELECT COUNT(*) FROM xml WHERE substr(caminho, 1, ?) = ? "
                "AND tipo <> 'evento' AND ',' || cnpjs || ',' LIKE ?",
                (len(prefixo), prefixo, "%%,%s,%%" % cnpj)).fetchone()
        except sqlite3.Error:
            self._desligar()
            return 0
        return linha[0]

    def guardar(self, cam, tamanho, mtime_ns, tipo, cnpjs):
        if self._con is None:
            return
        try:
            self._con.execute(
                "INSERT OR REPLACE INTO xml VALUES (?, ?, ?, ?, ?)",
                (_chave(cam), tamanho, mtime_ns, tipo,
                 ",".join(sorted(cnpjs))))
        except sqlite3.Error:
            self._desligar()

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        if self._con is not None:
            try:
                self._con.commit()
            except sqlite3.Error:
                pass
        self._desligar()
        return False


def abrir():
    return Indice(caminho())
