# ADR 0039: a Pinta a arena, base: grelha, bolas no mundo da física e menu por minijogo

Data: 2026-11-30. Quem decidiu: @AntoniovonHafe, por confirmar pelo grupo no PR.

Contexto: issue #24. A Pinta precisa de um chão que guarde a tinta, de bolas que voem e de entrar no menu, que só conhecia o hóquei. A rede da Pinta é a #32, as gotas em arrays a #25 e a IA com A* a #31.

Opções: chão (A) uma grelha de casas, ou (B) uma imagem com a tinta e a área contada em píxeis; bolas (1) corpos do `PhysicsWorld`, ou (2) arrays desde já; menu (i) o modo igual para todos, ou (ii) o modo com as opções do minijogo escolhido.

Decisão: (A1ii). Grelha de 40 × 30 casas de 20 unidades, um byte cada (quem pintou por último), com a contagem de cada lugar mantida a cada mancha. Cada bola é um `Body` que sai do centro do jogador a 400 para cima, voa 0,82 s e pinta as casas a menos de 40 do sítio onde cai; carregar 1 s leva o alcance de 80 a 400. O menu dos modos lê as opções do minijogo escolhido (`ChangingMenuScreen`): a Pinta só tem «Contra a IA» até à #32. A IA é simples: aponta à casa por pintar mais próxima e carrega o que a faz lá cair. (B) não se diz pela rede nem se testa com números; (2) é a #25, que mede contra esta versão; (i) abria salas de um jogo que ainda não joga em rede.

Consequências: a Pinta joga-se contra a IA no menu. Um tick com duas IAs custa ~69 µs e o desenho ~90 µs, porque o chão é uma superfície guardada e só as casas que mudaram se pintam outra vez. A IA vence quem não joga (25% a 0% em 60 s), mas sobrepõe muitas manchas; melhorá-la é a #31. Fica por fazer a nota de acessibilidade da #24 (carregar com dois toques).

Fontes: P4 pp.25–29 (Update Method, Subclass Sandbox); ficha da UC (balística); P5 p.7; ADR 0036, 0037 e 0038; issue #24.
