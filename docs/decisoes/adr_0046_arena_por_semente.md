# ADR 0046: a arena da Pinta gerada por semente

Data: 2026-12-01. Quem decidiu: @AntoniovonHafe, por confirmar pelo grupo no PR.

Contexto: issue #30. O `design.md` põe a geração procedural (P10) na Pinta: as paredes e os obstáculos saem de uma semente, e pela rede só segue a semente. A IA com A* (#31) precisa de obstáculos.

Opções: o que se gera: (A) blocos retangulares alinhados à grelha, (B) formas livres; como se garante que a arena é jogável: (1) regras de folga por construção, (2) gerar à vontade e confirmar com uma procura, tentando outra vez; o que viaja: (i) a semente, (ii) os blocos.

Decisão: (A1i). `arena.py`: `generate_arena(seed)` com `random.Random(seed)` põe 3 blocos de 2 a 4 casas na metade esquerda e o espelho de cada um na direita; 2 casas de folga entre blocos e às bordas (mais do que um jogador), e 60 unidades das partidas e das marcas; 200 tentativas no máximo, por isso cada semente dá sempre a mesma arena. A semente 0 é o chão sem blocos (dos testes). A simulação põe os blocos como corpos estáticos; os jogadores param neles, as bolas voam por cima; as casas debaixo não se pintam e a percentagem conta só as livres. O estado leva a semente (4 bytes, 1467 no total); o desenho e a IA geram a arena a partir dela. O tamanho da arena e as partidas passaram do `simulation.py` para o `arena.py`, para não haver importação circular. A (B) não batia com as casas do chão; a (2) era mais lenta e menos previsível; a (ii) eram mais 1200 bytes por estado, acima do MTU.

Consequências: a partida contra a IA sorteia uma semente de 1 a 2³²−1. Gerar custa ~50 µs. O tick IA contra IA passou de 116–123 para 167–176 µs com 6 blocos (~1% do frame), sobretudo porque a broad phase volta a pôr os corpos estáticos na grelha em cada passo; guardá-los é uma otimização da física que fica por fazer. A IA ainda anda a direito e pode encostar-se a um bloco: o caminho à volta é a #31.

Fontes: P10 (PCG); P8 pp.7 e 20; ADR 0008, 0036 e 0044; issue #30.
