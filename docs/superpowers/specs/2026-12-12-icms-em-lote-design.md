# Trocar CST e alíquota de ICMS em lote — design curto

**Por quê:** o grupo ICMS Direto não tinha o equivalente da troca em lote
de PIS/COFINS, e no varejo o CST e a alíquota errados vêm do cadastro do
ERP em muitos itens de uma vez.

**Abordagens:** (A) agir nos itens (C170) e, nas notas sem itens (NFC-e),
no resumo (C190), fundindo grupos iguais; (B) só itens, deixando a NFC-e
para o resumo pelos XMLs. **Escolhida: A** (pedido da pessoa): cobre o
supermercado sem depender de XML e corrige a NFC-e quando o próprio XML
traz o CST errado.

**Decidido:** o padrão do *Trocar CST e alíquota de PIS/COFINS em lote*
(filtros por tipo, modelo, notas, CST e alíquota atuais; base manter,
gerar ou zerar), mais filtro por CFOP; ICMS = base × alíquota; CST sem ICMS
próprio (`situacao_icms`) zera base, alíquota e valor; ICMS-ST intocado;
C190 e totais das notas tocadas refeitos com o cálculo que já existe
(`consolidar_c190` + `recalcular_totais_c100` na nota com itens;
`refazer_c190` na sem itens); aviso oferece a apuração (E110).

**Ao construtor:** a redução percentual na base gerada dos CST x20/x70; o
VL_RED_BC do C190 da NFC-e (VL_OPR − base) quando reduzido.
