# ADR 0019: a IA do hóquei como FSM com tabela de transições, que prevê o disco correndo a física

Data: 2026-11-02. Quem decidiu: @AntoniovonHafe, por confirmar pelo grupo no PR.

Contexto: a tarefa "Hóquei: IA com FSM (Defender, Atacar, Recuperar); Moore e Mealy (P5, P10)". A IA só guardava a baliza (ADR 0010). O `design.md` pede que preveja a trajetória do disco simulando a física para a frente, e que mostre Moore e Mealy.

Opções da FSM: (a) uma tabela (estado, evento) → próximo estado, como na P5 p.17; (b) objetos de estado com `enter`, `update` e `exit` (P5 pp.19–24); (c) `if`s espalhados. Da previsão: (d) correr a física com o disco sozinho na pista; (e) contas de reflexão nas paredes.

Decisão: (a), com três estados (`DEFEND`, `ATTACK`, `RECOVER`) e quatro eventos lidos de cada estado do jogo, por prioridade (P5 p.26): remate à baliza, disco a ir-se embora, disco na minha metade, em casa. Fica o primeiro evento que tem regra no estado atual; um laço (DEFEND, remate) → DEFEND (P5 p.8) faz o remate ganhar ao "disco na minha metade". Moore (P5 p.14): cada estado tem o seu alvo. Mealy: o comando depende do estado e de onde está o taco, e só sai quando muda. A previsão é (d): a pista e o disco da partida (`add_arena`, `new_puck`), corridos até 1,5 s, uma vez por trajetória. A (b) dava três classes para estados que só diferem no alvo; a (c) escondia as regras. A (e) não via os obstáculos, o atrito nem a restituição. O "sprite pelo estado" e o "som na transição" do `design.md` esperam pela arte e pelo som (M4); o `design.md` muda nisso.

Consequências: contra um jogador ao acaso (8 partidas de 3 minutos), o disco bateu na parede atrás do jogador 193 vezes (22 com a IA antiga) e atrás da IA 8 (9). A previsão custa 3,7 a 4,8 ms; a primeira versão repetia-a em todos os ticks quando o disco não chegava à linha, e as partidas levavam 183 s em vez de 24 s; um teste prova agora que corre uma vez por trajetória. Fora disso, a IA custa ~5–9 µs por tick. A IA não roda o taco (fica em pé), por isso não alcança o disco parado ao centro, como o jogador; o saque resolve isso. A injeção do `LookAhead` no construtor serve os testes.
