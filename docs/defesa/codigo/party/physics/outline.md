# `party/physics/outline.py`

**Em resumo:** a física guarda as formas "à volta do próprio corpo", sem posição nem rotação. Para as desenhar no ecrã, é preciso pô-las no sítio certo e rodá-las. Este ficheiro faz isso e calcula, para cada lado de um polígono, uma pequena seta a apontar para fora. São as contas do modo de debug, em Python puro e testadas sem janela.

## A ideia, sem código

Pensa num carimbo. O desenho do carimbo é sempre o mesmo (a forma, em coordenadas do corpo); o que muda é onde o pousas e quanto o rodas. `place` é pousar o carimbo: roda os cantos pelo ângulo do corpo e soma a posição.

As setas para fora são as **normais das arestas**: em cada lado do polígono, uma seta perpendicular a esse lado, a apontar para fora da forma. São exatamente os eixos que o SAT experimenta (P6 p.15), por isso vê-las no ecrã ajuda a explicar o SAT.

## O código, bloco a bloco

### Importações e tipos

**Problema:** o desenho reutiliza as mesmas listas de frame para frame, e precisa de nomes para o que lá vai dentro.

```python
import math
from collections.abc import Sequence

from party.physics.body import Point

Corner = list[float]  # [x, y], written in place
Arrow = list[float]  # [from x, from y, to x, to y], written in place
```

- `Corner` é um canto já no mundo, `[x, y]`; `Arrow` é uma seta, do ponto de partida ao de chegada. São listas, e não tuplos, porque se escrevem no lugar: o desenho cria-as uma vez e reescreve os números a cada frame. A regra do `CLAUDE.md` pede que não se criem objetos a cada frame nos caminhos quentes ([bases: Variáveis e type hints](../../../bases.md#variáveis-e-type-hints)).

### `place`: pousar e rodar uma forma

**Problema:** passar os cantos de uma forma, em coordenadas do corpo, para o mundo, sem criar listas novas.

```python
def place(points: Sequence[Point], x: float, y: float, angle: float, into: Sequence[Corner]) -> None:
    """Turn body-space points by `angle`, then move them to (x, y), one corner of `into` per point:
    the 2D rotation x' = x cos - y sin, y' = x sin + y cos."""
    cos, sin = math.cos(angle), math.sin(angle)
    for corner, (local_x, local_y) in zip(into, points):
        corner[0] = x + local_x * cos - local_y * sin
        corner[1] = y + local_x * sin + local_y * cos
```

- É a **matriz de rotação 2D**: um ponto (x, y) rodado por um ângulo θ vai para (x·cos θ − y·sen θ, x·sen θ + y·cos θ). Depois soma-se a posição do corpo. Fora dos slides.
- O seno e o cosseno calculam-se uma vez, não por canto.
- Escreve em `into`, um canto por ponto. Quem chama dá a lista; esta função só lhe muda os números.
- Antes estava escrito dentro do `renderer.py`, para os tacos. Passou para aqui para o desenho normal e o de debug usarem a mesma conta, e para se testar sem pygame.

### `edge_normals`: as setas para fora

**Problema:** para cada lado de um polígono convexo, saber onde fica o meio e para que lado é "fora", quaisquer que sejam a rotação e o sentido dos cantos.

```python
def edge_normals(corners: Sequence[Sequence[float]], length: float, into: Sequence[Arrow]) -> None:
    """For each edge of a convex outline, an arrow `length` long from the middle of the edge along
    its outward normal: the axes SAT tries (P6 p.15). Which side is out comes from the sign of the
    area (shoelace formula), so the corners may go either way round."""
    count = len(corners)
    twice_area = 0.0
    for i in range(count):
        (ax, ay), (bx, by) = corners[i], corners[(i + 1) % count]
        twice_area += ax * by - bx * ay
    winding = 1.0 if twice_area > 0 else -1.0
```

- Primeiro, o sentido dos cantos, pelo sinal da área (**fórmula do atacador**: a soma dos produtos vetoriais de cada canto com o seguinte dá o dobro da área, com sinal). É a mesma conta do `concave.md`. Positiva quer dizer sentido anti-horário (com y para cima).

**Problema:** sabido o sentido dos cantos, falta pôr uma seta em cada aresta, a sair do meio dela e a apontar para fora.

```python
    for i in range(count):
        (ax, ay), (bx, by) = corners[i], corners[(i + 1) % count]
        edge_x, edge_y = bx - ax, by - ay
        scale = winding * length / math.hypot(edge_x, edge_y)
        arrow = into[i]
        arrow[0], arrow[1] = (ax + bx) / 2, (ay + by) / 2
        arrow[2], arrow[3] = arrow[0] + edge_y * scale, arrow[1] - edge_x * scale
```

- Para cada aresta, o ponto de partida é o meio: a média dos dois cantos.
- A perpendicular a uma aresta (x, y) é (y, −x). Multiplicada pelo sinal do sentido, aponta para fora; dividida pelo comprimento da aresta e multiplicada por `length`, fica com o tamanho certo. É a mesma normal exterior do `collision.md` (`_winding`), aqui já no mundo.
- O ponto de chegada é o meio mais essa seta.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Normais das arestas, a apontar para fora, como eixos do SAT | P6 p.15 | `edge_normals` |

Fora dos slides: a matriz de rotação 2D, a fórmula do atacador, escrever em listas reutilizadas.

## O que dizer na defesa

- "O modo de debug desenha a física com as mesmas formas que ela usa. Este ficheiro põe cada forma no sítio, com a rotação 2D, e calcula as normais das arestas, que são os eixos que o SAT testa."
- "As contas estão em Python puro, com testes, e escrevem em listas que se reutilizam a cada frame, para o desenho não criar objetos."

## Perguntas que o docente pode fazer

1. **Como se roda um ponto em 2D?** x' = x·cos θ − y·sen θ e y' = x·sen θ + y·cos θ; depois soma-se a posição do corpo.
2. **Como sabem para que lado é "fora"?** Pelo sinal da área do polígono: diz em que sentido estão os cantos, e a perpendicular (y, −x) multiplicada por esse sinal aponta sempre para fora.
3. **Porque é que isto está na física e não no desenho?** Porque é geometria, sem pygame, e assim testa-se sem janela. O pygame fica só em quem desenha as linhas.
