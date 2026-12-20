# ADR 0051: MCTS no nível difícil da petanca

Data: 2026-12-01. Quem decidiu: António von Hafe, por confirmar pelo grupo no PR.
Estado: substituído em parte pelo ADR 0066 (níveis do menu).

Contexto: issue #36. O nível difícil usa MCTS (P10 p.12) com rollouts de lançamentos ao acaso (Monte Carlo, P10 p.15), comparado com o MINIMAX (ADR 0050) em jogos IA contra IA. Usa os mesmos operadores, sucessor e mesa do MINIMAX, por isso a comparação mede o método. Os ensaios mostraram que, entre IAs que quase não falham, ganha o lugar que lança em segundo, e que o MCTS com rollouts ao calhas não chega ao médio.

Opções: (A) o MCTS dos slides, com rollouts até acabarem as bolas; (B) rollouts de um lançamento, e depois a avaliação do MINIMAX (fica ao nível do médio, mas sai dos slides); (C) o MCTS dos slides, com outro nome no menu.

Decisão: (A), escolhida pelo António. Rollouts com lançamentos a um ponto ao acaso num disco de 60 à volta do bolim (ao acaso a sério quase nunca chega perto); prémio de 1, 0 ou 0,5 por ronda ganha, perdida ou sem pontos; UCB1 (fora dos slides) com C = 0,7; 60 iterações; escolhe-se o filho mais visitado; semente fixa. O prémio pela fração de pontos e C = √2 perderam os ensaios contra o médio, e não melhoraram com 150 iterações. Lançamentos que anulam a ronda ficam de fora, como no MINIMAX.

Consequências: o difícil ganha 10–0 ao NPC simples, mas perde 0–10 ao fácil e 1–9 ao médio: os rollouts ao calhas avaliam as mesas como se os jogadores falhassem muito. Simula 153 lançamentos por jogada (até 307) e pensa 3,2 s (até 6,7 s). O menu da petanca tem fácil, médio e difícil.

Fontes: P10 pp.12, 15; ADR 0050; issue #36; `tools/measure_petanque_ai`.
