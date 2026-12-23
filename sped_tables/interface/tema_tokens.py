# -*- coding: utf-8 -*-
"""GERADO por gerar/gerar_tema.py — não editar à mão."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Paleta:
    nome: str
    bg: str
    surface: str
    surface2: str
    sunken: str
    linha_alt: str
    somente_leitura: str
    ink: str
    ink2: str
    ink3: str
    border: str
    border2: str
    accent: str
    accent_hover: str
    accent_linha: str
    accent_soft: str
    on_accent: str
    ok: str
    warn: str
    bad: str
    info: str
    realce_texto: str
    realce_texto2: str


CLARO = Paleta(
    nome="claro",
    bg="#D6DAE1",
    surface="#FFFFFF",
    surface2="#E9ECF1",
    sunken="#DFE3EA",
    linha_alt="#F6F7F9",
    somente_leitura="#EEF0F4",
    ink="#1D1F23",
    ink2="#454850",
    ink3="#585B63",
    border="#E1E4E9",
    border2="#B7B9BE",
    accent="#483BBA",
    accent_hover="#3823A2",
    accent_linha="#483BBA",
    accent_soft="#EEEFFF",
    on_accent="#FFFFFF",
    ok="#15803D",
    warn="#A16207",
    bad="#D92D20",
    info="#1565C0",
    realce_texto="#000000",
    realce_texto2="#14161A",
)

ESCURO = Paleta(
    nome="escuro",
    bg="#111214",
    surface="#2B2C31",
    surface2="#1D1E22",
    sunken="#151618",
    linha_alt="#2F3036",
    somente_leitura="#25262A",
    ink="#E8E9EC",
    ink2="#B2B4B9",
    ink3="#9DA0A6",
    border="#3A3B41",
    border2="#4B4D52",
    accent="#B3202A",
    accent_hover="#C9303A",
    accent_linha="#E0645E",
    accent_soft="#3A1A1E",
    on_accent="#FFFFFF",
    ok="#4ADE80",
    warn="#FBBF24",
    bad="#FF8A8A",
    info="#60A5FA",
    realce_texto="#F2F3F5",
    realce_texto2="#D4D6DA",
)

CLARO_ALTO = Paleta(
    nome="claroAlto",
    bg="#E4E6EA",
    surface="#FFFFFF",
    surface2="#F2F3F5",
    sunken="#F8F8F9",
    linha_alt="#F2F3F5",
    somente_leitura="#ECEDEF",
    ink="#000000",
    ink2="#14161A",
    ink3="#262A30",
    border="#6B6F76",
    border2="#2A2D33",
    accent="#2D1888",
    accent_hover="#220E6F",
    accent_linha="#2D1888",
    accent_soft="#EDEBFA",
    on_accent="#FFFFFF",
    ok="#0B5A2A",
    warn="#6B4200",
    bad="#9E1409",
    info="#0B4A94",
    realce_texto="#000000",
    realce_texto2="#14161A",
)

ESCURO_ALTO = Paleta(
    nome="escuroAlto",
    bg="#000000",
    surface="#0B0B0C",
    surface2="#141416",
    sunken="#000000",
    linha_alt="#1B1B1E",
    somente_leitura="#121214",
    ink="#FFFFFF",
    ink2="#EDEEF0",
    ink3="#D9DBDE",
    border="#8E9198",
    border2="#D2D4D8",
    accent="#FF9A94",
    accent_hover="#FFB8B3",
    accent_linha="#FF9A94",
    accent_soft="#3A0E12",
    on_accent="#000000",
    ok="#7CF5A4",
    warn="#FFD45A",
    bad="#FFA8A8",
    info="#8CC4FF",
    realce_texto="#FFFFFF",
    realce_texto2="#EDEEF0",
)


FONT_UI = '"Inter", sans-serif'
FONT_MONO = '"JetBrains Mono", monospace'
PESOS = [400, 600, 700]

ESCALA_TIPO = {"dica": {"px": 12, "pt": "9pt", "peso": 400, "altura": 1.4}, "corpo": {"px": 13, "pt": "9.75pt", "peso": 400, "altura": 1.5}, "titulo": {"px": 18, "pt": "13.5pt", "peso": 700, "altura": 1.3}, "destaque": {"px": 24, "pt": "18pt", "peso": 700, "altura": 1.2}}
ESPACO = {"meio": 2, "1": 4, "2": 8, "3": 12, "4": 16, "6": 24, "8": 32, "12": 48}
DENSIDADES = {"normal": {"multiplicador": 1.0, "alturaLinha": 36, "alturaControle": 32}, "compacta": {"multiplicador": 0.75, "alturaLinha": 28, "alturaControle": 28}}
RAIO = 8
RAIOS = {"base": 8, "campo": 8, "cartao": 12}
ELEVACAO = {"claro": {"elevada": "inset 0 1px 0 #FFFFFFCC", "janela": "0 8px 12px #1E1F2126, 0 0 1px #1E1F214F"}, "escuro": {"elevada": "inset 0 1px 0 #FFFFFF10", "janela": "0 0 0 1px #BDBDBD1F, 0 8px 12px #0104045C, 0 0 1px 1px #01040480"}, "brilho": "rgba(125, 14, 14, 0.55)", "brilhoAcao": "0 8px 12px -2px", "brilhoAcaoHover": "0 12px 18px -2px", "fioDeLuz": "inset 0 1px 0 rgba(255, 255, 255, 0.18)", "subida": 2, "subidaCartao": 3, "realceVidro": 9, "realceVidroLinha": 24, "tomBotao": 14, "claroAlto": {"elevada": "none", "janela": "0 0 0 1px #000000, 0 8px 12px #00000040"}, "escuroAlto": {"elevada": "none", "janela": "0 0 0 1px #FFFFFF, 0 8px 12px #000000"}}
LAYOUT = {"barraTitulo": 32, "faixaAbas": 40, "rodape": 24, "painelContexto": {"min": 280, "max": 360}, "aba": {"min": 120, "max": 220, "fechar": 16, "fecharAncora": "direita, sempre"}, "acaoFlutuante": {"tamanho": 48, "margem": 20, "reservaFim": 88, "ancora": "inferior-direita do conteudo", "nota": "Opcional (mg-acao-primaria--flutuante). O padrao e a acao primaria na barra de acoes, sem cobrir conteudo. Quando flutuante, a regiao rolavel reserva reservaFim."}, "conteudoMax": 1440, "tabelaHierarquica": {"modulo": "opcional — apenas onde a tabela e o conteudo principal e o dado tem hierarquia declarada", "faixaNivel": 28, "niveisMax": 5, "niveisVisiveis": 3, "abasPlanilha": 26, "marcaAtivo": 2, "marcaCor": "accentLinha", "nota": "Niveis acima da grade; abas de planilha abaixo da grade (modelo Excel) listando os filhos da linha selecionada. Marca de acento em cima na aba de topo, embaixo na aba de planilha."}, "virada": {"razao": 1.0, "largura": 900, "regra": "o que vier primeiro", "estreita": 600, "nota": "largura: container query do .mg-janela / .mg-adaptavel; estreita (600) esconde o contexto e compacta a barra"}}
MOVIMENTO = {"decorativo": "proibido", "instantaneo": 0, "feedback": 220, "painel": 220, "easing": "cubic-bezier(0.2, 0.7, 0.2, 1)"}
