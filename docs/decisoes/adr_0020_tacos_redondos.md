# ADR 0020: tacos redondos, que não rodam

Data: 2026-11-09. Quem decidiu: @AntoniovonHafe, por confirmar pelo grupo no PR.

Contexto: o taco do hóquei era um retângulo de 16 × 80 que rodava com Q e E. Rodar era mais uma coisa a controlar com o teclado, e o taco de pé não chegava ao disco parado ao centro. Os testes tinham de o deitar primeiro.

Opções: (a) manter o retângulo; (b) um taco redondo, como o do hóquei de mesa; (c) um retângulo que não roda.

Decisão: (b), com raio 30: duas vezes e meia o disco e um décimo da altura da pista. O hóquei ignora o `turn` da intenção, e Q e E ficam no teclado para apontar na Pinta e na petanca. Com o taco a chegar até à parede, a física fazia-o tremer contra ela. Por isso, o `Paddle.update` corta a velocidade para o passo acabar no limite (`_stop_at_edge`), e o limite fica 1 unidade antes da parede.

Consequências: o disco sai sempre na direção de centro a centro, e os choques do hóquei passam a ser círculo contra círculo ou círculo contra polígono. O SAT continua na física, mas já não corre durante a partida. Desaparece o disco entalado por um taco a rodar (P6, deteção contínua). O ângulo continua no `PaddleState`, sempre 0, porque tirá-lo muda o formato do estado (ADR 0008): fica para um PR à parte, lido pelos dois (saiu na #14). Medido lado a lado: o tick fica 5 a 10% mais lento, cerca de 2% do frame, porque os tacos, agora círculos, entram na procura da deteção contínua.
