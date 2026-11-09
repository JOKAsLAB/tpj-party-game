# ADR 0012: atrito como travagem constante e restituição pela menor dos dois corpos

Data: 2026-11-02. Quem decidiu: @AntoniovonHafe, por confirmar pelo grupo no PR.

Contexto: a tarefa "Corpos circulares, atrito e impulsos" (P6 p.2) muda a API do `Body`, que é contrato (ADR 0011). O disco do hóquei desliza quase sem parar; as bolas da petanca rolam e param, e a ronda só continua quando todas estão paradas. A P6 só traz as leis de Newton: o modelo de atrito e a fórmula do impulso vêm de fora dos slides.

Opções do atrito: (a) travagem constante, a velocidade desce `friction` × dt por passo até 0 (atrito de Coulomb, F = μN, com a massa a cortar: a = μg); (b) arrasto, a velocidade multiplica-se por um fator menor do que 1 em cada passo; (c) as duas.

Decisão: (a). Um corpo para mesmo, num tempo finito (velocidade ÷ `friction`), sem um limiar de "quase parado" com número mágico, e a petanca sabe quando a jogada acabou. Com a (b), a velocidade nunca chega a 0. A (c) fica para se houver necessidade medida. O `friction` é em unidades do mundo por segundo²: diz-se em números do jogo e não precisa de gravidade numa vista de cima.

Restituição: um campo de 0 a 1 por corpo; num choque vale a menor das duas (o barro não salta, seja contra o que for). O Box2D usa a maior; ficou de lado, porque uma bola saltitona faria saltar tudo o que toca.

Consequências: campos novos no fim do `Body`, com omissões que não mudam nada (`restitution=1`, `friction=0`), por isso o hóquei e os testes de agora continuam iguais. `inverse_mass` dá 0 nos corpos estáticos, e o impulso trata as paredes sem casos à parte. O atrito não tem direção própria: trava ao longo da velocidade, sem rotação nem atrito tangencial no choque, que não fazem falta com círculos vistos de cima.
