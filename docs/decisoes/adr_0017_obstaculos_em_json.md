# ADR 0017: obstáculos do hóquei em JSON, com Type Object

Data: 2026-11-02. Quem decidiu: @AntoniovonHafe, por confirmar pelo grupo no PR.

Contexto: a tarefa "Hóquei: obstáculos e power-ups em JSON (Type Object) e power-ups em bytecode" (P4 pp.27, 30–31). O L estava em constantes no `simulation.py`, e o `design.md` pede também barras rodadas a meio da pista. A tarefa divide-se em duas: aqui os obstáculos; os power-ups (tipos em JSON e efeitos em bytecode) vêm a seguir, noutro ramo.

Opções: (a) uma subclasse por tipo de obstáculo (`LPiece`, `Bar`); (b) Type Object: uma classe `ObstacleType`, com o que todos os obstáculos de um tipo partilham, lida de um ficheiro, e um `Obstacle` que aponta para o tipo e só guarda a posição e o ângulo; (c) tudo em constantes, como estava.

Decisão: (b). Os tipos (contorno, restituição, cor) e a pista (que obstáculo, onde, com que ângulo) ficam em `party/minigames/hockey/obstacles.json`, lido uma vez quando o jogo arranca. A forma sai do contorno: convexo dá um `Polygon`, côncavo dá um `Compound` (ADR 0014). Um erro no ficheiro (tipo desconhecido, campo em falta, cor fora de 0–255, contorno que se cruza, restituição acima de 1) dá `ValueError` ao carregar. A (a) obrigava a uma classe por tipo e a mexer no código para cada obstáculo novo; a (c) misturava dados com regras.

Consequências: a pista tem o L e duas barras rodadas, de restituição 0,6, que o disco perde velocidade a bater. Os tacos chegam às barras, e o SAT corre entre retângulos rodados, como o `design.md` pede. Em rede, os dois PCs leem o mesmo ficheiro, por isso os obstáculos não viajam no `State`. Medido lado a lado: o tick passou de ~91 para ~111 µs (0,66% do frame), pelos 6 pares a mais das duas barras. Os tacos também podem entalar o disco contra uma barra, a mesma limitação do ADR 0015: numa de oito partidas de 3 minutos ao acaso, o disco esteve fora da pista em 6 ticks, até 6,9.
