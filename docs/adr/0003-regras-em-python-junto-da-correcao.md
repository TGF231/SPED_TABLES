# Regras próprias em Python, junto do cálculo que corrige

Substitui o ADR 0002 (regras em SQL sobre o arquivo montado como banco), que
nunca foi construído. As regras de validação são funções do domínio, na lista
`REGRAS` de `dominio/regras_guia.py`, e chamam o **mesmo cálculo** que a
ferramenta de correção usa.

Motivo: o objetivo passou a ser corrigir depressa os erros gerais dos clientes
atendidos, não reproduzir o PVA regra a regra. Em SQL, cada total teria um
cálculo para conferir e outro, em Python, para corrigir; quando os dois
discordam, o programa acusa um erro que o próprio botão não conserta.

Consequência aceita: regra nova chega por versão nova do programa. Leiaute,
tabelas oficiais e guias continuam atualizáveis pela base de referência
(ADR 0001), que não muda.

## Considered Options

- Motor SQL (ADR 0002): atualiza regra sem trocar o programa, mas duplica os
  cálculos e exige construir o motor antes da primeira regra.
- Ler o resultado da validação do PVA e mostrá-lo no programa: traz as
  mensagens oficiais, mas depende do PVA instalado e de validar a cada rodada.
