# ADR 0066: os níveis da petanca pela força medida

Data: 2026-12-20. Quem decidiu: Joaquim Martins, por confirmar pelo grupo no PR. Issue #175. Substitui em parte o ADR 0050 e o 0051 (os níveis do menu).

Contexto: o menu dava o fácil e o médio ao MINIMAX com profundidade 1 e 2 (ADR 0050) e o difícil ao MCTS (ADR 0051). O ADR 0051 mediu que o MCTS perde a ambos, e já tinha esta mudança como opção (C), «o MCTS dos slides, com outro nome no menu»; o António escolheu então a (A), que o deixava no difícil. Não há medição nova que o mude: muda-se porque o menu prometia ao jogador o contrário do jogo, e o «difícil» era o mais fácil de bater.

Opções: (A) deixar e explicar na defesa; (B) tornar o MCTS mais forte: a variante que chega à profundidade 2 sai dos slides, e o prémio por pontos, C = √2 e 150 iterações não melhoraram (ADR 0051); (C) ordenar os níveis pela força: fácil = MCTS, médio = profundidade 1, difícil = profundidade 2.

Decisão: (C). Os métodos não mudam, só o nível de cada um. Os nomes no código seguem o menu (`EASY_PLANNER` é o MCTS, `MEDIUM_DEPTH` = 1, `HARD_DEPTH` = 2), e um teste confere a ordem. O F3 mostra a procura do MCTS, agora no fácil. A (A) ficou de lado porque o menu dizia o contrário do jogo; a (B) porque a única variante que lá chegava já não é o MCTS dos slides. Medido a 2026-12-20 com `python -m tools.measure_petanque_ai`, com a rede, 10 partidas por confronto, com os lados trocados:

| Confronto | Difícil contra médio | Difícil contra fácil | Médio contra fácil | Cada nível contra o NPC simples |
|---|---|---|---|---|
| Resultado | 8–2 (5–0 quando abre o médio, 3–2 quando abre o difícil) | 10–0 | 10–0 | 10–0 |

Consequências: o fácil é o que mais pensa: 153 lançamentos simulados e 3,26 s por jogada, contra 10 e 0,21 s no médio e 81 e 1,76 s no difícil. As medições antigas, nos documentos, passam a dizer «profundidade 1 e 2» e «MCTS». A ordem foi medida só entre IAs, que quase não falham; contra pessoas não se mediu, e os rollouts do MCTS, que supõem jogadores que falham, podem valer mais aí. O fácil, primeiro do menu, faz esperar mais sem sinal de que a IA pensa. O smoke test continua a entrar no fácil, onde a IA não chega a pensar, porque o teclado lança primeiro. Fontes: ADR 0050, 0051 e 0052; issue #175.
