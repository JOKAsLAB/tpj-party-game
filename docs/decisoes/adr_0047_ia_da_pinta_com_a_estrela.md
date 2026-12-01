# ADR 0047: a IA da Pinta anda com A*

Data: 2026-12-01. Quem decidiu: @AntoniovonHafe, por confirmar pelo grupo no PR.

Contexto: issue #31. Com os blocos da #30, a IA, que andava a direito, encostava-se a eles. O `design.md` põe o A* (P10 p.13) na IA da Pinta, com o caminho no modo de debug. Como o disparo voa por cima dos blocos, pintar quase nunca obriga a andar.

Opções: para onde anda pelo A*: (A) às marcas de disparo e às zonas por pintar fora do alcance, (B) só à zona por pintar mais próxima pelo caminho; o corpo do jogador: (1) engordar os blocos, (2) não cortar cantos e dar a casa por passada a uma casa do centro; o caminho no debug: (i) num objeto à parte, (ii) no estado.

Decisão: (A2i), decidido com o António. `pathfinding.py`: A* com 8 vizinhas (√2 na diagonal), heurística octil (admissível) e sem cortar cantos. A IA vai a uma marca se o seu caminho não custar mais do que o do adversário, com o último troço direito à marca; senão, à casa por pintar mais próxima em linha reta, e só anda pelo caminho se ela estiver fora do alcance. Recalcula duas vezes por segundo. O caminho vai para um `AIPaths` que a `app.py` dá pelo construtor à IA e ao desenho, que o desenha com o F3. A (B) andava sem razão, porque o disparo chega por cima dos blocos; a (1) fechava as folgas de 2 casas da arena; a (ii) punha um plano da IA no estado da rede.

Consequências: um caminho custa 0,26 ms (mediana) e 3,5 ms no pior caso; 48 caminhos por partida IA contra IA, mais 4 a 6 µs no tick médio. Contra um jogador parado, a IA passou de 25% para 37% do chão.

Fontes: P10 pp.9 e 13; ADR 0008, 0043 e 0046; issue #31.
