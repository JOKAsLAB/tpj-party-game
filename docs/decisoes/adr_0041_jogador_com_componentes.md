# ADR 0041: o jogador da Pinta feito de componentes

Data: 2026-11-30. Quem decidiu: @AntoniovonHafe, por confirmar pelo grupo no PR.

Contexto: issue #27. O ADR 0021 deixou o Component (P4 pp.32–33) para o jogador da Pinta. Na #24, o `Painter` movia o corpo, rodava a pontaria e carregava o disparo no mesmo `update`.

Opções: (a) componentes com código, um por domínio, dentro do jogador, como o `GameObject` da p.33; (b) o jogador também em ECS, como as gotas; (c) deixar o jogador como estava.

Decisão: (a). `party/minigames/paint/player.py`: o `Painter` tem o corpo e três componentes que não se conhecem: o `Movement` (física: a velocidade do corpo e a borda), o `Aim` (a pontaria) e o `Launcher` (a carga e o intervalo). O `update` do `Painter` chama-os por ordem. Não há `Graphics` (a simulação não desenha, ADR 0008) nem `Input` (a intenção dos comandos já é o input). As constantes do jogador mudaram-se para o `player.py`, para o `simulation.py` não ser importado por quem ele importa. A (b) dava um ECS para duas entidades diferentes entre si; a (c) deixava o padrão fora do projeto e o disparo da #29 preso ao movimento.

Consequências: cada componente testa-se sozinho (`tests/test_paint_player.py`); os testes da simulação passam sem mudar as regras. O tick ficou dentro do ruído (92–93 µs antes, 93–95 µs depois). A #29 põe os tipos de disparo no `Launcher`.

Fontes: P4 pp.25–26 e 32–33; P9 p.7; ADR 0008, 0021 e 0040; issue #27.
