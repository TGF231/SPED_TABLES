# -*- coding: utf-8 -*-
"""Ações do menu: ferramentas do efd contribuições"""


from sped_tables.interface.comum import (_br, abrir_janela, calcular,
                                         informar, proximo)
from sped_tables.interface.dialogos.cadastro import DialogoEmpresa
from sped_tables.interface.dialogos.correcao import (
    DialogoAlterarPisCofins, DialogoVerificarCST,
)
from sped_tables.interface.aviso_embutido import Caixa


class ControladorContribuicoes:
    """Ferramentas do EFD Contribuições.

    Mixin da `JanelaPrincipal`: usa `self.doc`, `self.statusBar()` e os
    demais membros da janela.
    """

    def recalcular_bloco_m(self):
        """Recalcula a apuração do bloco M (M200/M210 e M600/M610) conforme o
        regime declarado no registro 0110."""
        if not self.doc or self.doc.layout != "CONTRIB":
            informar(
                self, "Bloco M",
                "A apuração do bloco M aplica-se ao EFD Contribuições.")
            return
        ok, res = calcular(self, "Bloco M", self.doc.recalcular_bloco_m)
        if not ok:
            return
        if not res:
            Caixa.warning(self, "Bloco M",
                                "Não foi possível recalcular o bloco M.")
            return
        self._marcar_alterado()
        self._montar_abas()

        def linha(t, d):
            if isinstance(d, dict):
                return ("• %s: apurado R$ %s  |  a recolher R$ %s"
                        % (t, _br(d["apurado"]), _br(d["a_recolher"])))
            return "• %s: %s" % (t, d)

        cred = res.get("creditos") or {}
        if cred:
            det = "\n".join(
                "• crédito de %s: base refeita em %d grupo(s), "
                "R$ %s disponível, R$ %s descontado"
                % (t, d["grupos"], _br(d["disponivel"]), _br(d["descontado"]))
                for t, d in sorted(cred.items()))
            obs = ("Os créditos (M100/M105 e M500/M505) foram **refeitos** "
                   "a partir das entradas: um grupo por alíquota, com a "
                   "natureza da base vinda do CFOP pela tabela do PVA. O "
                   "desconto vai até o limite do débito do período; o resto "
                   "fica como saldo.\n\n" + det)
        else:
            obs = ("Observação: os créditos (M100/M105/M500/M505) foram "
                   "preservados — %s."
                   % (res.get("creditos_motivo")
                      or "não havia o que refazer"))
        msg = ("Apuração recalculada — regime %s.\n\n%s\n%s\n\n"
               "As bases e contribuições foram somadas das receitas "
               "tributadas de saída (C175/C170) por alíquota.\n\n%s"
               % (res.get("regime", "?"),
                  linha("PIS", res.get("PIS", "—")),
                  linha("COFINS", res.get("COFINS", "—")), obs))
        if res.get("avisos"):
            msg += "\n\nConfira:\n" + "\n".join(
                "• %s" % a for a in res["avisos"])
        self.statusBar().showMessage("Bloco M recalculado (regime %s)."
                                     % res.get("regime", "?"))
        informar(self, "Bloco M", msg)

    def _data_fin_doc(self):
        """DT_FIN do registro 0000 (DDMMAAAA), para referência de vigência."""
        if not self.doc:
            return ""
        i = self.doc._ix("0000", "DT_FIN")
        for r in self.doc.registros:
            if r.reg == "0000":
                return (r.valor(i) or "").strip() if i is not None else ""
        return ""

    def verificar_cst_ncm(self):
        """Verifica o CST de PIS/COFINS dos itens C170 por NCM, usando as
        tabelas oficiais da RFB (alíquota zero e monofásicos)."""
        if not self.doc or self.doc.layout != "CONTRIB":
            informar(
                self, "Verificar CST",
                "Esta verificação aplica-se ao EFD Contribuições (CST de "
                "PIS/COFINS por NCM).")
            return
        self._dlg_cst = abrir_janela(self, DialogoVerificarCST(
            self.doc, self._data_fin_doc(), self))

    def alterar_pis_cofins(self):
        """CST, alíquota e base de PIS/COFINS dos itens filtrados (tipo do
        documento, notas, modelo, CST e alíquota atuais)."""
        if not self.doc or self.doc.layout != "CONTRIB":
            return
        dlg = DialogoAlterarPisCofins(self.doc, self)
        doc = self.doc

        def aplicar():
            if self.doc is not doc:
                return
            try:
                v = dlg.valores()
            except ValueError:
                return
            ok, res = calcular(self, "Alterar PIS/COFINS",
                               doc.alterar_pis_cofins, **v)
            if not ok or res.get("sem_alvo"):
                if ok:
                    informar(self, "Alterar PIS/COFINS",
                             "Nenhum item passa nos filtros.")
                return
            self._marcar_alterado()
            self._montar_abas()
            self.statusBar().showMessage(
                "PIS/COFINS alterados: %d item(ns), %d C100."
                % (res["itens"], res["c100"]))
            informar(
                self, "Alterar PIS/COFINS",
                "%d item(ns) alterado(s) em %d documento(s) C100.\n"
                "Totais desses documentos: VL_PIS = %s, VL_COFINS = %s\n\n"
                "A apuração (bloco M) ainda é a de antes."
                % (res["itens"], res["c100"], _br(res["vl_pis"]),
                   _br(res["vl_cofins"])),
                proximos=(proximo(self, "act_recalc_m"),))
        abrir_janela(self, dlg, ao_aceitar=aplicar)

    def configurar_empresa(self):
        """Cadastro da empresa e rotinas de conferência/correção.

        Não-modal (`show()`), para o usuário navegar até um registro apontado
        sem fechar o diálogo — por isso a referência fica guardada, senão o
        coletor de lixo leva a janela embora.
        """
        if self.doc is None:
            return
        empresa = (self._empresa_da_sessao()
                   if not self.modo.tem_cadastro else None)
        self._dlg_empresa = abrir_janela(
            self, DialogoEmpresa(self.doc, self, empresa=empresa))
