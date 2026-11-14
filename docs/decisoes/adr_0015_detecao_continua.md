# ADR 0015: deteção contínua por avanço conservador, só para círculos rápidos

Data: 2026-11-02. Quem decidiu: @AntoniovonHafe, por confirmar pelo grupo no PR.

Contexto: a tarefa "Deteção contínua com time of impact" (P6 pp.17–18). Sem ela, uma bola que anda num passo mais do que a espessura de uma parede atravessa-a (tunneling): um teste mostra uma bola a 100 por passo a passar uma parede de 0,5. A P6 diz que o time of impact é a menor raiz da distância ao longo do tempo, mas não diz como a encontrar.

Opções: (a) avanço conservador: avança-se distância ÷ velocidade relativa até a distância ser quase zero; (b) bisseção no tempo; (c) o círculo varrido contra a forma alargada, com contas exatas por forma; (d) passos mais pequenos para o mundo todo.

Decisão: (a), só para círculos (o disco e as bolas da petanca) que, contra outro corpo, andem mais de meio raio num passo. Os tacos e os polígonos não chegam a atravessar nada. A (a) nunca salta a raiz e usa as distâncias que a narrow phase já calcula. A (b) só funciona se no fim do passo houver sobreposição, que é justamente o que falha numa parede fina. A (c) pedia uma conta à parte para cada par de formas. A (d) multiplicava o custo de tudo. O círculo para no time of impact, uma pele de 0,01 dentro do outro corpo, e a fase discreta trata do choque como sempre. O L procura-se parte a parte, porque a regra "se a distância deixa de descer, não se encontram" só vale para formas convexas.

Consequências: o resto do passo, depois do choque, perde-se para esse círculo, porque não se subdivide o passo. O tick do hóquei passou de cerca de 87 para 92 µs com o disco parado e de 97 para 110 µs com ele a voar (0,66% do frame). Fica de fora a rotação dos tacos, que muda o ângulo sem velocidade: um taco a rodar contra o disco encostado à parede entala-o, e o disco pode sair até 2,5 da pista num tick, como já acontecia antes desta tarefa.
