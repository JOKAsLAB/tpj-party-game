# ADR 0036: o voo em arco no contrato da física, com a fórmula exata e sem choques no ar

Data: 2026-11-30. Quem decidiu: Joaquim Martins, por confirmar pelo grupo no PR.
Estado: em vigor, menos o `landing` do `PhysicsWorld`, que saiu na #129 (2026-12-04) porque só os testes o chamavam. A Pinta e a petanca preveem a queda antes do lançamento, com o seu `landing_point`, e o teste do voo faz a conta com o `time_to_land`.

Contexto: issue #22. A Pinta e a petanca atiram bolas em arco, e a issue pede uma altura z com z'' = −g, uma sombra que mostre onde a bola vai cair e testes em que a bola cai onde a sombra dizia. O mundo move x e y com Euler semi-implícito; aplicado à altura, o Euler perde g·dt²/2 por passo, e uma bola lançada a 300 por segundo para cima e 300 de lado cai um tick antes, 5 px antes do sítio previsto (medido a 2026-11-30).

Opções: (A) `z` e `vz` no `Body`, com a gravidade no `PhysicsWorld`; (B) um módulo à parte de funções sobre números, sem tocar no contrato, com cada minijogo a colar a altura ao corpo e a tirá-lo do mundo durante o voo.

Decisão: (A). O `Body` ganha `z` e `vz` (por omissão 0, no chão) e o `is_airborne`. O `PhysicsWorld(gravity=GRAVITY)` muda a altura com as fórmulas exatas da aceleração constante, e a bola cai onde o `landing` prevê. No ar não há atrito nem choques: a bola passa por cima de tudo, paredes incluídas. Ao chegar ao chão, aterra nesse instante, fica com `z` e `vz` a 0, para o resto do passo, como no time of impact, e entra em `landings`. O minijogo decide o que a aterragem faz (a Pinta rebenta, a petanca rola). O (B) repetia a cola na Pinta e na petanca, e uma bola esquecida no mundo chocava no ar.

Consequências: muda o contrato da física, num PR só com isto. Para o hóquei, mais 3 µs por tick (de 83,6–84,0 para 86,7–87,1 µs) e a mesma memória; não se otimiza. Ficam para quando fizerem falta: desenhar a sombra (com a Pinta), obstáculos com altura, travar a bola ao aterrar e separar as fórmulas para as gotas da Pinta, se forem arrays (no segundo uso).

Fontes: ficha da UC (balística e gravidade); P6 pp.17–18 (time of impact); issue #22; ADR 0012 e 0015.
