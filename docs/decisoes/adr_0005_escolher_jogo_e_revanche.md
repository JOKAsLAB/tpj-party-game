# ADR 0005: escolher o jogo e jogar, com revanche, em vez de uma partida com pódio

Data: 2026-09-30. Quem decidiu: Joaquim Martins. As opções e a recomendação vieram da IA.

Contexto: o desenho seguia o Buzz! Junior: uma partida era a sequência dos três minijogos, com pontos acumulados e pódio no fim. Nenhum tópico da matéria depende dessa camada.

Opções: (a) manter a partida com pódio; (b) como os jogos de dois jogadores de telemóvel: escolher o minijogo e o modo (em rede ou contra a IA), jogar, e no fim revanche ou sair.

Decisão: (b). Cada minijogo acaba com um vencedor: 5 golos no hóquei, mais área pintada ao fim de 60 s na Pinta, 5 pontos na petanca (valores de referência, que vão para constantes).

Consequências: a matéria não muda. O fluxo continua a ser um DFA com o padrão State (P5, P4), agora com um ramo (rede ou IA) e um ciclo (revanche); o scene graph (P9) leva um ecrã de fim em vez do pódio; o TCP (P8) leva a revanche, que em rede espera pelo sim dos dois. Saem a pontuação acumulada, o ecrã de resultados entre jogos, o pódio e a sincronização da sequência pela rede. Cada marco acaba num jogo completo, e na defesa abre-se qualquer jogo diretamente. Se sobrar tempo, uma partida de três com pódio monta-se por cima, sem mexer nos minijogos.
