# Fontes da interface (MegUI 2.0)

- `Inter-Variable-latin.ttf` — Inter (Rasmus Andersson), SIL Open Font
  License 1.1, https://github.com/rsms/inter
- `JetBrainsMono-Variable-latin.ttf` — JetBrains Mono (JetBrains), SIL Open
  Font License 1.1, https://github.com/JetBrains/JetBrainsMono

Convertidas do `.woff2` do design system MegUI (subconjunto latino, que
cobre a acentuação do português) para `.ttf`, o formato que o Qt carrega,
com `fontTools.ttLib.woff2 decompress`. São carregadas por
`tema.carregar_fontes()` no início do programa e do instalador e viajam no
executável (`SPED Tables.spec`, `Instalador.spec`).
