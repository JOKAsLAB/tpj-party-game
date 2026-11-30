# ADR 0040: as gotas da Pinta em ECS com arrays, comparadas com sprites e objetos

Data: 2026-11-30. Quem decidiu: @AntoniovonHafe, por confirmar pelo grupo no PR.

Contexto: issue #25. O `design.md` põe o ECS e o data oriented design (P9 pp.7–8) nas gotas da Pinta, comparadas com um `Sprite` por gota. Na #24 só havia bolas, no máximo 8, cada uma um `Body`: poucas para o ECS ter sentido.

Opções: o que são as gotas: (A) salpicos na simulação, (B) as bolas em arrays, (C) salpicos só no desenho; com quê: (1) `array` da biblioteca padrão, (2) NumPy.

Decisão: (A1). Cada bola que cai pinta como antes e atira 6 gotas, que voam 0,33 s e pintam 1 a 4 casas a 70 do centro. As gotas são entidades sem objeto: um índice nos arrays `seat`, `x`, `y`, `z`, `vx`, `vy`, `vz` da `Drops`, feitos uma vez; os sistemas `fly` e `land` correm-nos; quem sai troca com a última. No estado vão no máximo 18, em inteiros (6 bytes cada), e o estado passa de 1351 para 1460 bytes, abaixo dos 1472 de um datagrama. A (B) não mudava o jogo e só se media fora dele; a (C) tirava as gotas da simulação pura e da rede; a (2) era uma dependência nova.

Consequências: medido com `python -m tools.measure_drops`: com um ciclo Python por gota, os arrays são cerca de 2× mais lentos do que um objeto simples por gota (5,2 contra 2,8 ms a 10 000 gotas), porque cada leitura de um `array` cria um float novo; tratar o array inteiro com `map` só baixa para 4,6 ms (experiência à parte). Contra um `Sprite` por gota num `Group`, os arrays são 8× mais rápidos a 10 000 gotas (5,2 contra 41 ms). Em memória, 49 bytes por gota, contra 97 dos objetos e 414 dos sprites. No jogo, com no máximo 18 gotas, o tick passa de 69–73 para 94–96 µs (o estado maior custa 6–7 µs) e o desenho de 88–92 para 108–113 µs: 0,6% do frame. Fica o ECS: é a matéria, não cria objetos em cada tick e gasta menos memória; em CPython não é o mais rápido, e isso diz-se.

Fontes: P9 pp.7–8; ficha da UC (balística); ADR 0008, 0036 e 0039; issue #25.
