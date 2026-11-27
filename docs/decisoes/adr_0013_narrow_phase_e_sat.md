# ADR 0013: narrow phase num módulo à parte, no referencial do polígono; paredes do hóquei como corpos estáticos

Data: 2026-11-02. Quem decidiu: @AntoniovonHafe, por confirmar pelo grupo no PR.

Contexto: a tarefa "Narrow phase e SAT" (P6 pp.9–15) põe o disco a bater nos tacos e nas paredes, que são polígonos. A física serve os três minijogos e a IA da petanca vai correr muitas simulações, por isso o código tem de ser claro e sem objetos novos a cada par testado.

Opções: (a) passar os cantos de cada polígono para o mundo e testar aí; (b) testar no referencial do polígono: roda-se o centro do círculo, ou o eixo do SAT, em vez dos cantos. Para as paredes: (c) prender o disco à arena como se prende o taco; (d) quatro retângulos estáticos à volta.

Decisão: (b) e (d). A narrow phase fica em `physics/collision.py`, com `collide(a, b)`, que escolhe o teste pelo par de formas e devolve normal e profundidade (ou nada); o `world.py` só faz o `Contact`. O SAT testa as normais das arestas dos dois e fica com o eixo de menor sobreposição. O sentido da normal sai das sombras no eixo e não dos centros, para servir peças cuja origem não está dentro delas, como as partes do L. Com (a), criava-se uma lista de cantos por par e por tick. Com (c), o disco não tinha choques a sério com a parede e os cantos ficavam de fora; com (d), o mesmo impulso serve paredes e tacos, e as balizas serão aberturas entre retângulos.

Consequências: as paredes têm 100 de espessura, mais do que o disco anda num tick. Os tacos são corpos com massa 10 (o disco tem 1), e a velocidade é reposta pelo `update` a cada tick, por isso um choque quase não os desvia. O disco sai do taco a até 691 por segundo, 11,5 por tick, menos do que o raio: ainda não atravessa nada, e a deteção contínua trata do resto. Medido: o tick do hóquei passou de 9,7 para 72 µs (0,43% do frame). Não se otimiza sem necessidade; se a petanca o pedir, um teste rápido por círculos envolventes corta os pares afastados, medido antes e depois.
