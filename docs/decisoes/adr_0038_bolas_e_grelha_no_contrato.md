# ADR 0038: as bolas que aterram e a grelha da Pinta no contrato

Data: 2026-11-30. Quem decidiu: @AntoniovonHafe, por confirmar pelo grupo no PR.

Contexto: issue #24. As bolas de tinta voam no `PhysicsWorld`, com o voo em arco do ADR 0036, e rebentam onde caem. O mundo é privado da base (ADR 0021), e a base não dava as aterragens nem tirava corpos. A grelha do chão (40 × 30 casas) é o que o desenho mostra, por isso vai no estado; o `State` só aceitava números no corpo, e verificava cada um com `math.isfinite`.

Opções: para as bolas, (A) duas operações novas na base, ou (B) a Pinta voa as bolas com as fórmulas, fora do mundo, que é a opção que o ADR 0036 recusou; para a grelha, (1) 1200 números `B` no corpo, ou (2) um campo de bytes `1200s`.

Decisão: (A2). O `Minigame` ganha `_remove_body` e `_landings` (as aterragens do último passo). O corpo de um estado passa a aceitar bytes de tamanho fixo (`BodyValue = float | int | bytes`), e a verificação de finitos só olha para os `float`. (1) obrigava a validar e a empacotar 1200 valores um a um em cada tick; com (2), o `struct` copia-os de uma vez.

Consequências: o hóquei não muda. O estado da Pinta leva a grelha inteira, 1351 bytes, abaixo dos 1472 de um datagrama; mandar só as casas que mudaram é a #32. A passagem das bolas para arrays é a #25.

Fontes: P4 pp.28–29 (Subclass Sandbox); P8 pp.7 e 20 (MTU e protocolo binário); ADR 0021 e 0036; issue #24.
