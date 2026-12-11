# ADR 0044: broad phase com grelha uniforme, sem mudar os resultados da física

Data: 2026-11-30. Quem decidiu: @AntoniovonHafe, por confirmar pelo grupo no PR.

Contexto: issue #26. O mundo testava todos os pares de corpos, O(n²), na procura de contactos e na deteção contínua (cada círculo contra todos os outros). Com os 15 corpos do hóquei chega; com as centenas de gotas da Pinta não (P6 pp.4–8). As gotas vão viver em arrays (#25), não em `Body`.

Opções: (A) grelha uniforme com AABB; (B) sweep and prune (ordenar as caixas por x); (C) quadtree. E para os pares: ordem livre, ou a ordem de um ciclo duplo.

Decisão: (A), num módulo novo, `party/physics/broadphase.py`, que só conhece caixas (`add`) e, por conveniência, as formas (`add_shape`), para servir os corpos do mundo e os arrays das gotas. O mundo usa-a nas duas partes: na deteção contínua, com a caixa de cada corpo alargada por velocidade × dt (quem pode bater neste passo tem caixas que se tocam), e na procura de contactos. Os pares saem ordenados como num ciclo duplo, por isso os resultados são os mesmos de antes, número a número (testado, e 10 partidas de hóquei dão os mesmos estados). Cada par conta só numa célula, a do canto onde as caixas começam a sobrepor-se, sem conjunto de pares vistos. Células de 64 unidades, medidas com `tools/measure_broadphase.py`. (B) e (C) servem melhor tamanhos muito diferentes; as gotas são iguais e espalhadas, e a grelha é a dos slides.

Consequências: a API pública do `PhysicsWorld` não muda (só o `CELL_SIZE` novo), por isso não é um PR de contrato. O hóquei paga a grelha sem precisar dela (números em `docs/defesa/p06_fisica.md`, na secção da broad phase). A medição com as gotas da Pinta e a grelha no debug da Pinta ficam para quando a #24 e a #25 estiverem na `main`.

Fontes: P6 pp.4–9 (broad e narrow phase, AABB, grelha); P9 pp.7–8 (dados em arrays); issues #25 e #26; ADR 0015 (deteção contínua).

Nota (2026-12-11, #160): as gotas ficaram em arrays sem passar pela grelha (#25), e a medição com as gotas e o debug da Pinta não se fizeram. A grelha serve os corpos do mundo nos três minijogos e o debug do hóquei.
