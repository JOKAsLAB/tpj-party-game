# ADR 0063: dividir o `screens.py` e o `app.py` por função

Data: 2026-12-10. Quem decidiu: Joaquim Martins, depois de o docente ver o projeto; por confirmar pelo grupo no PR. Fecha a issue #165.

Contexto: o `screens.py` tinha 1203 linhas e 24 classes, juntas só por serem ecrãs. É a coesão *logical* da P3 p.7, e quem procurava a pausa tinha de passar pelos menus e pelas salas. O `app.py` (592 linhas) juntava a janela e o ciclo com a montagem da partida de cada minijogo, que muda sempre que muda um minijogo. Na defesa, o docente abre o projeto e pergunta «onde está X e como mudo».

Opções: (a) dividir os dois ficheiros por função, sem mudar o comportamento; (b) a (a), e tirar as repetições entre o jogo contra a IA e o jogo em rede; (c) a (b), e um catálogo único por minijogo.

Decisão: (a). Os ecrãs passam a `party/screens/`, com sete módulos (`screen`, `texts`, `menu_panel`, `menus`, `rooms`, `match`, `room_match`), e a montagem da partida de cada minijogo, contra a IA e em rede, passa a `party/matches.py`. O código mudou de sítio sem mudar, conferido linha a linha; só saiu o `NETWORKED`, que tinha os três minijogos e já não escolhia nada. Os testes seguem os módulos, sem nenhuma asserção mudada (1335 antes e depois).

Consequências: cada ficheiro junta o que muda junto, e o nome do ficheiro responde a «onde está». A (b) e a (c) ficaram de lado porque mudam o comportamento perto da entrega e obrigam a estudar outra vez código já estudado. Os números de linha da visita guiada e das explicações mudaram com os ficheiros; os ADR antigos ficam como estavam.
