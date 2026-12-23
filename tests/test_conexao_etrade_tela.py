# -*- coding: utf-8 -*-
"""Conectar ao E-Trade pela tela: sozinho quando o CNPJ bate, perguntando só
o que ficou em dúvida, e com três campos quando o E-Trade não está neste
computador. O servidor é falso: `procurar` devolve o que o teste mandar."""

import os
import sys
import time
import traceback
import unittest
from unittest import mock

from PyQt6 import sip
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QDialog, QLineEdit

from sped_tables.aplicacao import conexao_etrade as caso
from sped_tables.aplicacao import erp as caso_erp
from sped_tables.dominio import erp, etrade, modos
from sped_tables.dominio.empresas import formatar_cnpj
from sped_tables.infra import config, sistemas_erp
from tests.fabrica import CNPJ_TESTE, PastaTemporaria, icms_basico
from tests.test_interface import _app, _esperar

OUTRO = "11444777000161"
SENHA = "s3nh4-secreta"
DADOS = {"servidor": "localhost\\sql2019", "usuario": "sa", "senha": SENHA}
TITULO = "Obter produtos"


def _filial(codigo, cnpj, nome="LOJA"):
    return {"codigo": codigo, "nome": nome, "cnpj": cnpj}


def _achado(*filiais, base="ETrade", recusadas=()):
    return caso.Achado(base, list(filiais),
                       etrade.filial_do_cnpj(filiais, CNPJ_TESTE), recusadas)


def _outro_sistema(*entidades):
    return erp.Sistema("Outro ERP", "sqlite", {
        e: {"tabela": "T", "colunas": {
            i.chave: "C" for i in erp.ENTIDADES[e].obrigatorias}}
        for e in entidades}, "outro")


class _ComJanela(unittest.TestCase):

    def setUp(self):
        _app()
        from sped_tables.interface import janela
        from sped_tables.interface.aviso_embutido import Caixa, Pergunta
        from sped_tables.interface.dialogos import conexao_etrade
        from sped_tables.interface.dialogos import erp as dlg
        self.tela, self.dlg, self.Caixa = conexao_etrade, dlg, Caixa
        self.erros, self.caixas, self.perguntas = [], [], []
        self.avisos, self.pedidos = [], []
        self.addCleanup(setattr, sys, "excepthook", sys.excepthook)
        sys.excepthook = lambda *e: self.erros.append(e)
        pasta = PastaTemporaria()
        p = pasta.__enter__()
        self.addCleanup(pasta.__exit__, None, None, None)
        self.resposta = None            # índice escolhido na pergunta
        self.arqid = DADOS              # None: não há ArqID aqui
        self.achados = [_achado(_filial(1, CNPJ_TESTE))]

        def caixa(nome):
            def chamar(_pai, _titulo, texto, *a, **k):
                self.caixas.append((nome, texto))
                return Caixa.StandardButton.Yes
            return staticmethod(chamar)

        def pergunta(_pai, _titulo, rotulo, itens, *a, **k):
            self.perguntas.append((rotulo, list(itens)))
            if self.resposta is None:
                return "", False
            return list(itens)[self.resposta], True

        def arqid(*_a):
            if self.arqid is None:
                raise caso.ErroDeBanco("não há ArqID.txt")
            return dict(self.arqid)

        def procurar(dados, cnpj):
            self.pedidos.append(dict(dados))
            r = self.achados(dados) if callable(self.achados) \
                else self.achados
            if isinstance(r, Exception):
                raise r
            return r

        def informar(_pai, _titulo, texto, *a):
            self.avisos.append(texto)
        for alvo, nome, novo in (
                (Caixa, "question", caixa("question")),
                (Caixa, "warning", caixa("warning")),
                (Caixa, "critical", caixa("critical")),
                (Pergunta, "getItem", staticmethod(pergunta)),
                (caso, "dados_etrade", arqid),
                (caso, "procurar", procurar),
                (dlg, "informar", informar),
                (conexao_etrade, "informar", informar)):
            pt = mock.patch.object(alvo, nome, novo)
            pt.start()
            self.addCleanup(pt.stop)
        amb = mock.patch.dict(os.environ, {
            "SPED_TABLES_DADOS": p, "SPED_TABLES_MODO": "full",
            config.VARIAVEL_ETRADE: os.path.join(p, "sem-arqid.txt")})
        amb.start()
        self.addCleanup(amb.stop)
        self.j = janela.JanelaPrincipal()
        self.assertTrue(self.j.abrir_caminho(icms_basico().gravar(p)))
        _esperar()
        self.addCleanup(self._fechar)

    def _fechar(self):
        self.j.alterado = False
        self.j.close()
        self.assertEqual(self.erros, [], "\n".join(
            "".join(traceback.format_exception(*e)) for e in self.erros))

    def gravar(self, sistemas, *conexoes):
        sistemas_erp.salvar(sistemas_erp.Configuracao(
            {s.ident: s for s in sistemas}, conexoes))

    def gravadas(self):
        return sistemas_erp.carregar().conexoes

    def escolher(self, entidade="produtos"):
        return self.dlg.escolher_conexao(self.j, self.j.doc, entidade,
                                         TITULO)

    def no_formulario(self, *acoes):
        """Cada formulário que abrir recebe a próxima ação; sem ação, é
        cancelado, para o teste não esperar para sempre."""
        fila, vistos = list(acoes), []
        tempo = QTimer(self.j)

        def olhar():
            f = next((w for w in self.j.findChildren(
                self.tela.FormularioETrade) if w.isVisible()
                and w not in vistos), None)
            if f is None:
                return
            vistos.append(f)
            try:
                (fila.pop(0) if fila else QDialog.reject)(f)
            except Exception:                               # noqa: BLE001
                f.reject()
                raise
        tempo.timeout.connect(olhar)
        tempo.start(10)
        self.addCleanup(tempo.stop)
        return vistos


def _digitar(servidor, usuario, senha):
    def acao(f):
        f.cb_servidor.setCurrentText(servidor)
        f.ed_usuario.setText(usuario)
        f.ed_senha.setText(senha)
        f.b_conectar.click()
    return acao


class TestEscolherConexao(_ComJanela):

    def test_filial_do_cnpj_liga_sem_perguntar(self):
        for entidade in ("produtos", "participantes", "estoque"):
            with self.subTest(entidade=entidade):
                if os.path.exists(sistemas_erp.caminho()):
                    os.remove(sistemas_erp.caminho())
                cfg, con = self.escolher(entidade)
                self.assertEqual((con.base, con.empresa, con.cnpjs),
                                 ("ETrade", "1", [CNPJ_TESTE]))
                self.assertTrue(cfg.sistema_da(con).oferece(entidade))
                self.assertEqual([c.empresa for c in self.gravadas()], ["1"])
        self.assertEqual((self.caixas, self.perguntas, self.avisos),
                         ([], [], []))

    def test_conexao_ligada_nao_procura_de_novo(self):
        _cfg, con = self.escolher()
        _cfg, outra = self.escolher("estoque")
        self.assertEqual(outra.ident, con.ident)
        self.assertEqual(len(self.pedidos), 1)

    def test_nenhuma_filial_com_o_cnpj_pergunta_e_diz_que_e_outro(self):
        self.achados = [_achado(_filial(1, OUTRO, "CENTRO"),
                                _filial(2, None, "DEPÓSITO"))]
        self.resposta = 1
        _cfg, con = self.escolher()
        rotulo, itens = self.perguntas[0]
        self.assertEqual(itens, ["1 — CENTRO (11.444.777/0001-61)",
                                 "2 — DEPÓSITO (sem CNPJ)"])
        self.assertIn(formatar_cnpj(CNPJ_TESTE), rotulo)
        self.assertIn("outro CNPJ", rotulo)
        self.assertEqual(con.empresa, "2")

    def test_cancelar_a_filial_nao_grava(self):
        self.achados = [_achado(_filial(1, OUTRO))]
        self.assertIsNone(self.escolher())
        self.assertEqual(len(self.perguntas), 1)
        self.assertEqual(self.gravadas(), [])

    def test_duas_filiais_com_o_cnpj_so_lista_as_duas(self):
        self.achados = [_achado(_filial(1, CNPJ_TESTE), _filial(2, OUTRO),
                                _filial(3, CNPJ_TESTE))]
        self.resposta = 1
        _cfg, con = self.escolher()
        self.assertEqual([i[0] for i in self.perguntas[0][1]], ["1", "3"])
        self.assertNotIn("outro CNPJ", self.perguntas[0][0])
        self.assertEqual(con.empresa, "3")

    def test_dois_bancos_a_pessoa_escolhe(self):
        self.achados = [
            _achado(_filial(1, CNPJ_TESTE, "LOJA A"), base="Producao"),
            _achado(_filial(1, CNPJ_TESTE, "LOJA B"), base="Teste")]
        self.assertIsNone(self.escolher())
        self.assertEqual(self.gravadas(), [])
        self.resposta = 1
        _cfg, con = self.escolher()
        self.assertEqual(self.perguntas[0][1],
                         ["Producao — LOJA A", "Teste — LOJA B"])
        self.assertEqual(con.base, "Teste")

    def test_banco_que_nao_deu_para_ler_e_dito_e_nao_impede(self):
        self.achados = [_achado(_filial(1, CNPJ_TESTE), recusadas=["Loja2"])]
        self.assertIsNotNone(self.escolher())
        self.assertEqual(self.perguntas, [])
        self.assertIn("Loja2", self.avisos[0])
        # na dúvida da filial, o banco da empresa pode ser o recusado
        os.remove(sistemas_erp.caminho())
        self.achados = [_achado(_filial(1, OUTRO), recusadas=["Loja2"])]
        self.assertIsNone(self.escolher())
        self.assertIn("Loja2", self.perguntas[0][0])

    def test_conexao_antiga_sem_filial_e_ligada_de_novo(self):
        self.gravar([etrade.perfil()], erp.Conexao(
            "E-Trade", etrade.IDENT, host=DADOS["servidor"], base="ETrade",
            cnpjs=[CNPJ_TESTE]))
        self.achados = [_achado(_filial(1, OUTRO), _filial(2, CNPJ_TESTE))]
        _cfg, con = self.escolher()
        self.assertEqual(con.empresa, "2")
        self.assertEqual(len(self.gravadas()), 1)
        self.assertEqual(self.perguntas, [])

    def test_perfil_antigo_so_de_produtos_ganha_o_estoque(self):
        sistema = etrade.perfil()
        sistema.entidades = {"produtos": sistema.entidades["produtos"]}
        self.gravar([sistema], erp.Conexao(
            "E-Trade", etrade.IDENT, host=DADOS["servidor"], base="ETrade",
            empresa="1", cnpjs=[CNPJ_TESTE]))
        cfg, con = self.escolher("estoque")
        self.assertTrue(cfg.sistema_da(con).oferece("estoque"))
        self.assertEqual(len(self.gravadas()), 1)

    def test_perfil_que_a_pessoa_deixou_pela_metade_e_dito(self):
        sistema = etrade.perfil()
        sistema.entidades["produtos"] = erp.Mapeamento(tabela="Minha")
        self.gravar([sistema])
        self.assertIsNone(self.escolher())
        self.assertIn("falta a coluna", self.avisos[0])

    def test_outro_sistema_ligado_a_mao_tem_precedencia(self):
        antiga = erp.Conexao("E-Trade", etrade.IDENT, host="x", base="y",
                             cnpjs=[CNPJ_TESTE])
        manual = erp.Conexao("Manual", "outro", cnpjs=[CNPJ_TESTE])
        self.gravar([_outro_sistema("produtos"), etrade.perfil()], antiga,
                    manual)
        self.assertEqual(self.escolher()[1].nome, "Manual")
        self.assertEqual((self.pedidos, self.perguntas), ([], []))
        # o que o outro sistema não oferece vem do E-Trade
        self.assertEqual(self.escolher("estoque")[1].sistema, etrade.IDENT)

    def test_entidade_que_o_etrade_nao_tem_nao_conecta(self):
        self.assertIsNone(self.escolher("xmls"))
        self.assertEqual(self.pedidos, [])
        self.assertIn("Conexões com sistemas", self.avisos[0])

    def test_quick_nao_fala_com_o_erp(self):
        with mock.patch.object(self.j, "modo", modos.MODOS[modos.QUICK]):
            self.assertIsNone(self.escolher())
        self.assertEqual((self.pedidos, len(self.avisos)), ([], 1))

    def test_arquivo_trocado_na_espera_nao_grava(self):
        doc = self.j.doc

        def troca(_dados):
            self.j.sessao.doc = None
            return [_achado(_filial(1, CNPJ_TESTE))]
        self.achados = troca
        try:
            self.assertIsNone(self.escolher())
        finally:
            self.j.sessao.doc = doc
        self.assertEqual(self.gravadas(), [])

    def test_dialogo_que_sumiu_na_pergunta_nao_grava(self):
        self.achados = [_achado(_filial(1, OUTRO))]
        pai = QDialog(self.j)

        def some(_pai, _titulo, _rotulo, itens, *_a):
            sip.delete(pai)
            return itens[0], True
        with mock.patch.object(self.tela.Pergunta, "getItem",
                               staticmethod(some)):
            self.assertIsNone(self.dlg.escolher_conexao(
                pai, self.j.doc, "produtos", TITULO))
        self.assertEqual(self.gravadas(), [])

    def test_cancelar_a_procura_nao_grava(self):
        from sped_tables.interface.aviso_embutido import Progresso

        def devagar(_dados):
            time.sleep(0.5)
            return [_achado(_filial(1, CNPJ_TESTE))]
        self.achados = devagar
        QTimer.singleShot(50, lambda: [
            b.cancelar() for b in self.j.findChildren(Progresso)])
        self.assertIsNone(self.escolher())
        self.assertEqual(self.gravadas(), [])

    def test_falha_ao_gravar_avisa(self):
        with mock.patch.object(sistemas_erp, "salvar",
                               side_effect=OSError("disco cheio")):
            self.assertIsNone(self.escolher())
        self.assertEqual(self.caixas[0][0], "critical")
        self.assertIn("disco cheio", self.caixas[0][1])


class TestFormulario(_ComJanela):

    def setUp(self):
        super().setUp()
        self.arqid = None
        self.j.show()           # o formulário só aparece com a janela

    def test_sem_arqid_pede_os_tres_campos(self):
        visto = {}

        def olhar(f):
            visto.update(
                modo=f.ed_senha.echoMode(), janela=f.isWindow(),
                itens=[f.cb_servidor.itemText(i)
                       for i in range(f.cb_servidor.count())],
                servidor=f.cb_servidor.currentText())
            _digitar("SERVIDOR\\SQL", "leitor", SENHA)(f)
        with mock.patch.object(caso_erp, "instancias",
                               lambda: ["localhost\\A"]):
            self.no_formulario(olhar)
            _cfg, con = self.escolher()
        self.assertEqual(visto, {
            "modo": QLineEdit.EchoMode.Password, "janela": False,
            "itens": ["localhost\\A"], "servidor": ""})
        self.assertEqual((con.host, con.usuario, con.senha, con.empresa),
                         ("SERVIDOR\\SQL", "leitor", SENHA, "1"))
        with open(sistemas_erp.caminho(), encoding="utf-8") as fh:
            self.assertNotIn(SENHA, fh.read())

    def test_erro_volta_ao_formulario_sem_a_senha(self):
        def responde(dados):
            if dados["senha"] != SENHA:
                return caso.ErroDeBanco(
                    "Não foi possível conectar: 28000 [28000] [Microsoft]"
                    "[SQL Server]Login failed for user 'leitor'. (18456)")
            return [_achado(_filial(1, CNPJ_TESTE))]
        self.achados = responde
        visto = {}

        def segunda(f):
            visto.update(servidor=f.cb_servidor.currentText(),
                         usuario=f.ed_usuario.text(),
                         senha=f.ed_senha.text(), erro=f.lbl_erro.text())
            f.ed_senha.setText(SENHA)
            f.b_conectar.click()
        self.no_formulario(_digitar("SRV", "leitor", "errada"), segunda)
        self.assertIsNotNone(self.escolher())
        self.assertEqual((visto["servidor"], visto["usuario"],
                          visto["senha"]), ("SRV", "leitor", ""))
        self.assertIn("usuário ou a senha", visto["erro"])
        self.assertNotIn("errada", visto["erro"])
        self.assertNotIn("SQL Server", visto["erro"])
        self.assertEqual(self.caixas, [])

    def test_servidor_do_arqid_fora_do_ar_abre_o_formulario(self):
        self.arqid = DADOS
        self.achados = caso.ErroDeBanco(
            "Não foi possível conectar: HYT00 Login timeout expired")
        visto = []

        def olhar(f):
            visto.append((f.cb_servidor.currentText(), f.ed_senha.text(),
                          f.lbl_erro.text()))
            f.b_cancelar.click()
        self.no_formulario(olhar)
        self.assertIsNone(self.escolher())
        self.assertEqual(visto[0][:2], (DADOS["servidor"], ""))
        self.assertIn("não respondeu", visto[0][2])
        self.assertEqual(self.gravadas(), [])

    def test_cancelar_mostra_o_caminho_das_configuracoes(self):
        self.no_formulario(lambda f: f.b_cancelar.click())
        self.assertIsNone(self.escolher())
        self.assertIn("Configurações → Conexões com sistemas",
                      self.avisos[0])
        self.assertEqual(self.gravadas(), [])

    def test_erp_opcional_sem_etrade_segue_sem_perguntar(self):
        # a planilha avulsa só usa o ERP para completar o cadastro: sem
        # E-Trade nem conexão, o formulário a cada importação seria ruído
        with mock.patch.object(self.dlg, "conectar") as conectar:
            self.assertIsNone(self.dlg.escolher_conexao(
                self.j, self.j.doc, "produtos", "Teste", opcional=True))
        conectar.assert_not_called()
        self.assertEqual(self.avisos, [])

    def test_pergunta_nao_pinta_a_moldura_no_cartao(self):
        visto = []

        def olhar(f):
            visto.append(f.property("embutido"))
            f.b_cancelar.click()
        self.no_formulario(olhar)
        self.assertIsNone(self.escolher())
        self.assertEqual(visto, [True])

    def test_sem_servidor_nao_segue(self):
        visto = []

        def vazio(f):
            f.b_conectar.click()
            visto.append((f.isVisible(), f.lbl_erro.text()))
            f.b_cancelar.click()
        self.no_formulario(vazio)
        self.assertIsNone(self.escolher())
        self.assertTrue(visto[0][0])
        self.assertIn("servidor", visto[0][1])
        self.assertEqual(self.pedidos, [])

    def test_o_foco_entra_no_campo_que_falta(self):
        foco = []

        def primeira(f):
            foco.append(self.j.focusWidget() is f.cb_servidor)
            _digitar("SRV", "leitor", "x")(f)

        def segunda(f):
            foco.append(self.j.focusWidget() is f.ed_senha)
            f.reject()
        self.achados = caso.ErroDeBanco("Login failed (18456)")
        self.no_formulario(primeira, segunda)
        self.assertIsNone(self.escolher())
        self.assertEqual(foco, [True, True])

    def test_enter_conecta_e_esc_cancela(self):
        def enter(f):
            f.cb_servidor.setCurrentText("SRV")
            QTest.keyClick(f.ed_senha, Qt.Key.Key_Return)

        def esc(f):
            QTest.keyClick(f.ed_usuario, Qt.Key.Key_Escape)
        self.no_formulario(enter)
        self.assertIsNotNone(self.escolher())
        os.remove(sistemas_erp.caminho())
        self.no_formulario(esc)
        self.assertIsNone(self.escolher())

    def test_conexao_gravada_poupa_o_formulario(self):
        """Ligada noutra versão a um servidor da rede: o acesso gravado
        serve, e só a filial é que faltava."""
        self.gravar([etrade.perfil()], erp.Conexao(
            "E-Trade", etrade.IDENT, host="REDE\\SQL", base="ETrade",
            usuario="leitor", senha=SENHA, cnpjs=[CNPJ_TESTE]))
        _cfg, con = self.escolher()
        self.assertEqual((con.host, con.empresa), ("REDE\\SQL", "1"))
        self.assertEqual(self.pedidos[0]["usuario"], "leitor")

    def test_acesso_gravado_que_falha_cai_no_arqid(self):
        self.arqid = DADOS
        self.gravar([etrade.perfil()], erp.Conexao(
            "E-Trade", etrade.IDENT, host="VELHO", base="ETrade",
            cnpjs=[CNPJ_TESTE]))
        self.achados = lambda d: caso.ErroDeBanco("fora do ar") \
            if d["servidor"] == "VELHO" else [_achado(_filial(1, CNPJ_TESTE))]
        self.assertEqual(self.escolher()[1].host, DADOS["servidor"])


class TestDialogo(_ComJanela):

    def abrir(self, doc=True):
        d = self.dlg.DialogoSistemasERP(self.j,
                                        doc=self.j.doc if doc else None)
        self.addCleanup(d.deleteLater)
        return d

    def test_avancado_nasce_fechado_e_abre_no_lugar(self):
        d = self.abrir()
        self.assertTrue(d.cx_avancado.isHidden())
        self.assertTrue(d.b_salvar.isHidden())
        d.b_avancado.click()
        self.assertFalse(d.cx_avancado.isHidden())
        self.assertFalse(d.b_salvar.isHidden())

    def test_avancado_so_com_o_etrade_nasce_fechado(self):
        self.gravar([etrade.perfil()])
        self.assertTrue(self.abrir().cx_avancado.isHidden())

    def test_avancado_nasce_aberto_com_outro_sistema(self):
        self.gravar([_outro_sistema("produtos"), etrade.perfil()])
        self.assertFalse(self.abrir().cx_avancado.isHidden())

    def test_conectar_mostra_o_resultado_e_grava(self):
        d = self.abrir()
        d.b_etrade.click()
        self.assertIn("Conectado: banco ETrade, filial 1",
                      d.lbl_etrade.text())
        self.assertNotIn(SENHA, d.lbl_etrade.text())
        self.assertEqual(len(self.gravadas()), 1)
        self.assertEqual(d._serial(), d._inicial)
        # quem abre de novo vê a que banco a empresa está ligada
        self.assertIn("banco ETrade, filial 1", self.abrir().lbl_etrade.text())

    def test_conectar_sem_arquivo_aberto_pergunta_a_filial(self):
        self.achados = [caso.Achado("ETrade", [_filial(1, OUTRO)], None)]
        self.resposta = 0
        d = self.abrir(doc=False)
        d.b_etrade.click()
        self.assertNotIn("outro CNPJ", self.perguntas[0][0])
        self.assertEqual(self.gravadas()[0].cnpjs, [])

    def test_alteracao_pendente_nao_e_gravada_sem_perguntar(self):
        self.gravar([_outro_sistema("produtos")],
                    erp.Conexao("Manual", "outro"))
        d = self.abrir()
        d.c_nome.setText("Mudada")
        with mock.patch.object(self.Caixa, "question", staticmethod(
                lambda *a, **k: self.Caixa.StandardButton.Cancel)):
            d.b_etrade.click()
        self.assertEqual([c.nome for c in self.gravadas()], ["Manual"])
        self.assertEqual(self.pedidos, [])
        d.b_etrade.click()                      # agora responde Sim
        self.assertEqual(self.gravadas()[0].nome, "Mudada")
        self.assertEqual(len(self.gravadas()), 2)

    def test_falha_ao_gravar_deixa_a_lista_como_estava(self):
        d = self.abrir()
        with mock.patch.object(sistemas_erp, "salvar",
                               side_effect=OSError("disco cheio")):
            d.b_etrade.click()
        self.assertEqual((d.cfg.conexoes, d.lst_con.count()), ([], 0))
        self.assertNotIn("Conectado", d.lbl_etrade.text())


class TestObterPeloMenu(_ComJanela):

    def test_obter_produtos_chega_a_previa_sem_pergunta(self):
        linhas = [{"cod_item": "P1", "cod_ncm": "04012010"}]
        with mock.patch.object(caso_erp, "ler", lambda *a, **k: linhas):
            self.j.act_0200_erp.trigger()
        self.assertIn("erp:0200", self.j._janelas)
        self.assertEqual((self.caixas, self.perguntas), ([], []))

    def test_arquivo_trocado_durante_a_leitura(self):
        doc = self.j.doc

        def ler(*_a, **_k):
            self.j.sessao.doc = None
            return [{"cod_item": "P1", "cod_ncm": "04012010"}]
        try:
            with mock.patch.object(caso_erp, "ler", ler):
                self.j.act_0200_erp.trigger()
        finally:
            self.j.sessao.doc = doc
        self.assertNotIn("erp:0200", getattr(self.j, "_janelas", {}))


if __name__ == "__main__":
    unittest.main()
