# ADR 0014: a peça em L como forma composta, com quickhull e cortes nos cantos de dentro

Data: 2026-11-02. Quem decidiu: @AntoniovonHafe, por confirmar pelo grupo no PR.

Contexto: a tarefa "Peça em L: convex hull e decomposição" (P6 pp.10–12) põe uma peça côncava no hóquei. O SAT só serve para convexos, por isso o L tem de entrar na física como partes convexas, e o hull serve de teste rápido (`design.md`).

Opções da forma: (a) um corpo por parte, sem hull; (b) um corpo só, com uma forma composta (`Compound`: hull e partes). Da decomposição: (c) cortar cada canto de dentro pelo prolongamento da aresta que lá chega; (d) triangular e juntar triângulos (Hertel-Mehlhorn); (e) V-HACD, que a P6 p.12 cita, para 3D e aproximado.

Decisão: (b) e (c), com o quickhull da P6 p.11 para o hull. Com (a), o hull não tinha onde viver e o L não era uma peça só. (c) dá no máximo uma parte a mais por canto de dentro, e no L dá os dois retângulos do `design.md`; (d) é mais geral mas dá mais partes; (e) é para malhas 3D e aproximado. O contrato (o `Compound`) foi num PR à parte; aqui ficam os algoritmos (`physics/concave.py`), que correm uma vez, quando a forma se faz.

Consequências: o L fica em constantes no `simulation.py`, astride a linha do meio e acima do disco, até à tarefa dos obstáculos em JSON. A forma calcula-se uma vez, quando o módulo carrega; o corpo faz-se em cada partida, para não haver estado partilhado. Medido: o tick passou de 73,8 para 83,7 µs (0,50% do frame). Um disco longe do L testa-se em 4,4 µs pelo hull e em 11,1 µs parte a parte; no canto de dentro, o hull custa um teste a mais (50 contra 35 µs). Como o disco passa quase sempre longe, o hull compensa.
