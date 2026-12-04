# `party/physics/concave.py`

**Em resumo:** a física só sabe testar choques com peças "sem reentrâncias" (convexas), e o L do hóquei tem uma reentrância, o canto de dentro. Este ficheiro pega no contorno do L e faz duas coisas: corta-o em pedaços convexos (dois retângulos) e calcula o "elástico esticado" à volta dele (o invólucro convexo, ou hull). Corre uma vez, quando a peça é criada, e nunca durante o jogo.

## A ideia, sem código

Pensa numa peça de cartão em forma de L, em cima da mesa.

- **O hull:** estica-se um elástico à volta da peça. O elástico toca nas pontas de fora e passa a direito por cima do canto de dentro. A forma do elástico é o **invólucro convexo** (convex hull), a menor forma convexa que contém a peça (P6 p.11).
- **A decomposição:** pega-se numa tesoura e corta-se o L a partir do canto de dentro, a direito, até à borda. Ficam dois retângulos, cada um convexo. É a **decomposição convexa** (P6 p.12): a união dos pedaços é exatamente a peça.

Na colisão (`collision.md`), o hull é o teste rápido, porque o que não toca o elástico não toca a peça. As partes são o teste exato. As duas coisas juntam-se num `Compound` (`body.md`).

## O código, bloco a bloco

### Importações

**Problema:** o ficheiro usa as mesmas tolerâncias e formas que o `body.py`, para que os pedaços que faz sejam aceites pelo `Polygon`.

```python
import math
from collections.abc import Sequence

from party.physics.body import COLLINEAR_SINE, MIN_EDGE_LENGTH, MIN_POLYGON_POINTS, Compound, Point, Polygon
```

- `Sequence` aceita uma lista ou um tuplo de pontos ([bases: Variáveis e type hints](../../../bases.md#variáveis-e-type-hints)).
- `COLLINEAR_SINE` e `MIN_EDGE_LENGTH` são as tolerâncias com que o `Polygon` recusa pontos repetidos ou em linha (`body.md`). Usar as mesmas aqui garante que um pedaço feito por este ficheiro nunca é recusado.

### `convex_hull`: o elástico à volta

**Problema:** dado um conjunto de pontos, encontrar os que ficam na borda do elástico, por ordem.

```python
def convex_hull(points: Sequence[Point]) -> tuple[Point, ...]:
    """Quickhull (P6 p.11): the leftmost and rightmost points are on the hull; the point farthest
    from the line between them is too, and splits the rest into two smaller problems. Average
    O(n log n). Anticlockwise (with y up), without points inside or on an edge."""
    left, right = min(points), max(points)
    hull = (left, *_chain(left, right, points), right, *_chain(right, left, points))
    if len(hull) < MIN_POLYGON_POINTS:
        raise ValueError("the points are all in a line and have no hull")
    return hull
```

- É o **quickhull**, o algoritmo que a P6 p.11 recomenda, com custo médio O(n log n).
- O ponto mais à esquerda e o mais à direita estão de certeza no elástico. O `min` e o `max` de tuplos comparam primeiro o x e, em caso de empate, o y.
- A reta entre eles divide os pontos em dois lados. O `_chain` (abaixo) encontra a parte do elástico de cada lado: primeiro a de baixo, da esquerda para a direita, e depois a de cima, da direita para a esquerda. O `*` desembrulha a lista dentro do tuplo.
- O resultado dá a volta no sentido contrário ao dos ponteiros do relógio (com y para cima). O `Polygon` aceita os dois sentidos, mas assim fica sempre igual.
- Pontos todos em linha não têm elástico com área, e isso é erro.

### `_chain`: um lado do elástico

**Problema:** dos pontos de um lado de uma reta, encontrar os que ficam no elástico, sem testar todos contra todos.

```python
def _chain(start: Point, end: Point, points: Sequence[Point]) -> list[Point]:
    """The hull points to the right of the line from `start` to `end`, in order from one to the
    other. Points closer to the line than MIN_EDGE_LENGTH count as on it."""
    (sx, sy), (ex, ey) = start, end
    length = math.hypot(ex - sx, ey - sy)
    outside: list[Point] = []
    farthest = start
    farthest_distance = MIN_EDGE_LENGTH
    for point in points:
        distance = ((point[0] - sx) * (ey - sy) - (point[1] - sy) * (ex - sx)) / length  # >0 to the right
        if distance > MIN_EDGE_LENGTH:
            outside.append(point)
            if distance > farthest_distance:
                farthest, farthest_distance = point, distance
    if not outside:
        return []
    return [*_chain(start, farthest, outside), farthest, *_chain(farthest, end, outside)]
```

- Para cada ponto, calcula a distância à reta de `start` a `end`, com sinal (produto vetorial a dividir pelo comprimento). Positiva quer dizer "à direita" de quem anda de `start` para `end`.
- Ficam só os pontos à direita (`outside`); os outros estão do lado de dentro e não interessam a este lado.
- O ponto **mais afastado** da reta está de certeza no elástico: nenhum ponto vai mais longe naquela direção.
- Esse ponto parte o problema em dois mais pequenos: a reta de `start` até ele e a reta dele até `end`. A função chama-se a si própria para cada um (**recursão**). Os pontos dentro do triângulo `start`, mais afastado, `end` ficam de fora nas duas chamadas e nunca mais são vistos. É isso que torna o quickhull rápido em média: cada passo deita fora muitos pontos.
- Quando não há pontos à direita, a reta já é um lado do elástico, e devolve-se a lista vazia.
- Pontos a menos de `MIN_EDGE_LENGTH` da reta contam como em cima dela e não entram: um ponto no meio de um lado do elástico não é um canto, e o `Polygon` recusaria três pontos em linha (teste `test_inner_points_and_points_on_an_edge_are_left_out`).
- Cria listas novas, o que não se faria num caminho quente. Aqui corre uma vez, quando a peça é criada.

### `convex_parts`: cortar em pedaços convexos

**Problema:** partir um contorno côncavo em pedaços convexos, com poucos pedaços.

```python
def convex_parts(outline: Sequence[Point]) -> tuple[tuple[Point, ...], ...]:
    """Convex decomposition (P6 p.12): while a part has an inner (reflex) corner, cut it from that
    corner along its incoming edge, straight on until the cut meets the outline. Each cut leaves
    one inner corner fewer, so r inner corners give at most r + 1 parts; the L gives two
    rectangles. The outline must not cross itself."""
    points = _anticlockwise(_tidy(list(outline)))
    _check_simple(points)
    pending = [points]
    parts: list[tuple[Point, ...]] = []
    while pending:
        part = pending.pop()
        corner = _inner_corner(part)
        if corner is None:
            parts.append(tuple(part))
        else:
            pending.extend(_tidy(piece) for piece in _cut(part, corner))
    return tuple(parts)
```

- Um **canto de dentro** (canto reflexo) é um canto onde a forma "dobra para dentro", com mais de 180° por dentro. O L tem um; um U tem dois. Uma forma sem cantos de dentro é convexa.
- Primeiro arruma-se o contorno: sem pontos repetidos nem em linha (`_tidy`), sempre no mesmo sentido (`_anticlockwise`) e sem se cruzar a si próprio (`_check_simple`).
- Depois, uma lista de pedaços por tratar (`pending`). Enquanto houver: se o pedaço não tem canto de dentro, está pronto; se tem, corta-se nesse canto (`_cut`) e os dois pedaços voltam para a lista.
- Cada corte acaba com o canto de dentro onde começou e não cria nenhum novo. Por isso o ciclo acaba sempre, e uma forma com r cantos de dentro dá no máximo r + 1 pedaços: o L (1 canto) dá 2, o U (2 cantos) dá 3.
- A P6 p.12 diz que a decomposição exata pode dar muitos pedaços e cita o V-HACD, que aproxima malhas 3D. Para os contornos 2D simples do jogo, este corte é exato e chega. A escolha está no ADR 0014.

### `make_compound`: juntar tudo

**Problema:** quem cria uma peça côncava quer a forma pronta a usar, com hull e partes.

```python
def make_compound(outline: Sequence[Point]) -> Compound:
    """The `Compound` of a concave outline: its hull, for the quick test, and its convex parts,
    for the exact one. A convex outline is refused: it is a plain `Polygon`."""
    return Compound(Polygon(convex_hull(outline)), tuple(Polygon(part) for part in convex_parts(outline)))
```

- Calcula o hull e as partes e junta-os num `Compound` (`body.md`). Cada um passa pelo `Polygon`, que confirma que é convexo.
- Um contorno convexo dá uma só parte, e o `Compound` recusa-o: devia ser um `Polygon` simples.
- O hóquei usa-a através do leitor de obstáculos (`obstacles.md`), que também usa o `convex_parts` para saber se um contorno do JSON é convexo.

### `_cross` e `_turn`: para que lado se vira

**Problema:** quase tudo aqui depende de saber se, num canto, o contorno vira à esquerda ou à direita.

```python
def _cross(ax: float, ay: float, bx: float, by: float) -> float:
    return ax * by - ay * bx


def _turn(previous: Point, corner: Point, following: Point) -> float:
    """Above 0 if the outline turns left (anticlockwise, with y up) at `corner`, below 0 if right."""
    in_x, in_y = corner[0] - previous[0], corner[1] - previous[1]
    out_x, out_y = following[0] - corner[0], following[1] - corner[1]
    return _cross(in_x, in_y, out_x, out_y)
```

- O **produto vetorial** em 2D, de dois vetores (a e b), é um número. O sinal diz para que lado se roda para ir de a para b: positivo para a esquerda, negativo para a direita, zero se estão em linha. É a mesma conta do `_is_strictly_convex` (`body.md`).
- `_turn` aplica-a à aresta que chega ao canto e à que sai dele.

### `_tidy`: arrumar o contorno

**Problema:** um contorno escrito à mão, ou um pedaço acabado de cortar, pode ter pontos repetidos ou pontos no meio de um lado, que o `Polygon` recusa.

```python
def _tidy(points: list[Point]) -> list[Point]:
    """Without repeated points and without points in a straight line with their neighbours, which
    a `Polygon` refuses. A cut leaves both behind."""
    changed = True
    while changed and len(points) >= MIN_POLYGON_POINTS:
        changed = False
        count = len(points)
        for i in range(count):
            previous, corner, following = points[i - 1], points[i], points[(i + 1) % count]
            before = math.hypot(corner[0] - previous[0], corner[1] - previous[1])
            after = math.hypot(following[0] - corner[0], following[1] - corner[1])
            straight = abs(_turn(previous, corner, following)) <= COLLINEAR_SINE * before * after
            if before < MIN_EDGE_LENGTH or straight:
                del points[i]
                changed = True
                break
    if len(points) < MIN_POLYGON_POINTS:
        raise ValueError("the outline has no area")
    return points
```

- Tira um ponto se estiver em cima do anterior (aresta mais curta do que `MIN_EDGE_LENGTH`) ou se estiver em linha reta com os vizinhos (o mesmo teste do seno do `body.md`).
- Depois de tirar um, recomeça, porque tirar um ponto pode deixar outro em linha. Repete até não mudar nada.
- Um corte deixa sempre um ponto destes: o canto de dentro fica em linha reta num dos pedaços (o corte prolonga a aresta que lá chegava), e é tirado aqui.
- `points[i - 1]` com `i = 0` dá o último ponto: em Python, o índice −1 é o último elemento. É o que fecha o contorno.

### `_anticlockwise`: sempre no mesmo sentido

**Problema:** o resto do código precisa de saber o sentido do contorno para distinguir "virar para dentro" de "virar para fora".

```python
def _anticlockwise(points: list[Point]) -> list[Point]:
    """The same outline, anticlockwise (with y up), by the sign of its area (shoelace formula)."""
    count = len(points)
    twice_area = sum(_cross(*points[i], *points[(i + 1) % count]) for i in range(count))
    return points if twice_area > 0 else points[::-1]
```

- A **fórmula do atacador** (shoelace) soma os produtos vetoriais de cada ponto com o seguinte e dá o dobro da área, com sinal: positiva no sentido contrário ao dos ponteiros (com y para cima), negativa no outro. Fora dos slides.
- Se estiver ao contrário, inverte-se a lista (`[::-1]`). Assim, num contorno anti-horário, um canto de dentro é sempre um canto que vira à direita.

### `_check_simple`: o contorno não se cruza

**Problema:** um contorno que se cruza a si próprio (como um laço) não tem um "dentro", e o corte daria pedaços sem sentido.

```python
def _check_simple(points: list[Point]) -> None:
    """No two edges that are not neighbours may cross: a self-crossing outline has no inside."""
    count = len(points)
    for i in range(count):
        a, b = points[i], points[(i + 1) % count]
        for j in range(i + 2, count):
            if i == 0 and j == count - 1:
                continue  # the last edge is the first one's neighbour
            c, d = points[j], points[(j + 1) % count]
            if _turn(a, b, c) * _turn(a, b, d) < 0 and _turn(c, d, a) * _turn(c, d, b) < 0:
                raise ValueError("the outline crosses itself")
```

- Testa cada par de arestas que não são vizinhas (as vizinhas partilham um canto e tocam-se sempre).
- Duas arestas `ab` e `cd` cruzam-se quando `c` e `d` ficam em lados opostos da reta de `ab`, e `a` e `b` em lados opostos da reta de `cd`. "Lados opostos" é o produto dos dois sinais ser negativo.
- São O(n²) pares, o que não importa: o L tem 6 cantos, e isto corre uma vez. Serve sobretudo os obstáculos em JSON, para um contorno mal escrito dar erro ao carregar.

### `_inner_corner`: onde cortar

**Problema:** encontrar um canto de dentro, ou saber que não há nenhum.

```python
def _inner_corner(points: list[Point]) -> int | None:
    """The index of the first corner that turns right in an anticlockwise outline, or None if the
    outline is convex."""
    count = len(points)
    for i in range(count):
        if _turn(points[i - 1], points[i], points[(i + 1) % count]) < 0:
            return i
    return None
```

- Num contorno anti-horário, os cantos de fora viram à esquerda e os de dentro à direita. O primeiro que vira à direita é onde se corta.
- `None` quer dizer que o pedaço já é convexo.

### `_cut`: o corte com a tesoura

**Problema:** cortar o contorno em dois, a direito, a partir do canto de dentro, sem sair da peça.

```python
def _cut(points: list[Point], corner: int) -> tuple[list[Point], list[Point]]:
    """Split the outline with a cut from the inner `corner`, carrying on its incoming edge, to the
    nearest edge it meets. At an inner corner that line goes into the shape, so the cut is inside."""
    count = len(points)
    vx, vy = points[corner]
    px, py = points[corner - 1]
    dx, dy = vx - px, vy - py
    nearest = math.inf
    edge = -1
```

- O corte começa no canto de dentro (`v`) e segue a direção da aresta que lá chega (de `p` para `v`), como se essa aresta continuasse. Num canto de dentro, esse prolongamento entra na peça. No L dos testes, a aresta que chega ao canto de dentro é a de cima do pé, e o corte atravessa a barra; no L do hóquei, desenhado pela outra ordem, é o lado de dentro da barra, e o corte atravessa o pé. Nos dois casos ficam dois retângulos.

**Problema:** para saber até onde vai o corte, é preciso achar a primeira aresta que ele encontra, senão podia sair da peça.

```python
    for j in range(count):
        if j == corner or (j + 1) % count == corner:
            continue  # the two edges that meet at the corner
        (ax, ay), (bx, by) = points[j], points[(j + 1) % count]
        ex, ey = bx - ax, by - ay
        denominator = _cross(dx, dy, ex, ey)
        if abs(denominator) <= COLLINEAR_SINE * math.hypot(dx, dy) * math.hypot(ex, ey):
            continue  # parallel to the cut
        wx, wy = ax - vx, ay - vy
        along_cut = _cross(wx, wy, ex, ey) / denominator
        along_edge = _cross(wx, wy, dx, dy) / denominator
        if 0.0 < along_cut < nearest and 0.0 <= along_edge <= 1.0:
            nearest, edge = along_cut, j
```

- Procura, de todas as arestas (menos as duas que tocam no canto), a primeira que o corte encontra.
- O encontro de uma semirreta (o corte) com um segmento (a aresta) resolve-se com dois produtos vetoriais. `along_cut` diz quanto o corte anda até ao encontro (em múltiplos da aresta de chegada); `along_edge` diz onde, na aresta, fica o encontro (de 0 no princípio a 1 no fim). Fora dos slides.
- Aceita-se o encontro se for para a frente (`along_cut > 0`) e dentro do segmento (`along_edge` entre 0 e 1). Fica o mais perto: o corte para na primeira borda que encontra, por isso fica todo dentro da peça.
- Uma aresta paralela ao corte nunca o encontra, e salta-se (sem isso, dividia-se por quase zero).

**Problema:** achado o ponto de corte, falta partir o contorno em dois, um de cada lado do corte.

```python
    hit = (vx + nearest * dx, vy + nearest * dy)
    first = [points[corner], *_walk(points, corner + 1, edge), hit]
    second = [hit, *_walk(points, edge + 1, corner - 1), points[corner]]
    return first, second
```

- `hit` é o ponto onde o corte toca a borda.
- O primeiro pedaço vai do canto, pela borda para a frente até à aresta encontrada, e fecha no ponto do corte. O segundo vai do ponto do corte, pela borda até voltar ao canto. Os dois partilham o segmento do corte.
- No segundo pedaço, o canto fica em linha reta com o ponto anterior e com o do corte. O `_tidy` tira-o, e o canto de dentro desaparece.

### `_walk`: andar pela borda

**Problema:** copiar os pontos de um índice a outro, dando a volta ao fim da lista.

```python
def _walk(points: list[Point], start: int, stop: int) -> list[Point]:
    """The points from index `start` to `stop`, both included, going forward round the outline."""
    count = len(points)
    walked = [points[start % count]]
    index = start % count
    while index != stop % count:
        index = (index + 1) % count
        walked.append(points[index])
    return walked
```

- O `% count` (resto da divisão) faz o índice voltar a 0 depois do último ponto, como os ponteiros de um relógio voltam ao 12.

## Números

Medido a 2026-11-02, no PC do António, nas mesmas condições antes e depois:

| Medida | Antes (sem o L) | Depois (com o L) |
|---|---|---|
| Tick do hóquei, o mais rápido de 5 × 10 000 | 73,8 µs | 83,7 µs |
| Parte do frame a 60 FPS | 0,44% | 0,50% |
| Memória temporária por tick | 648 bytes | 648 bytes |

O que o hull poupa, medido com `timeit` à parte (o melhor de 5 × 100 000 chamadas):

| Disco | Pelo hull primeiro | Só pelas partes |
|---|---|---|
| Longe do L, o caso normal | 4,4 µs | 11,1 µs |
| No canto de dentro, sem tocar | 50 µs | 35 µs |

Longe, o hull poupa 60%, porque um só teste chega. No canto de dentro custa um teste a mais, porque o hull toca e as partes testam-se na mesma. Como o disco passa quase sempre longe, o hull compensa (ADR 0014). Os números absolutos variam com a carga do PC; comparam-se só números medidos lado a lado.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Convexo e côncavo | P6 p.10 | `_inner_corner`: um canto de dentro torna a forma côncava |
| Convex hull, quickhull, O(n log n) em média | P6 p.11 | `convex_hull`, `_chain` |
| Decomposição convexa | P6 p.12 | `convex_parts`, `_cut` |

Fora dos slides: o corte pelo prolongamento da aresta, a fórmula do atacador, o cruzamento de segmentos e o encontro de uma semirreta com um segmento por produtos vetoriais.

## O que dizer na defesa

- "O L é côncavo, e o SAT só serve para convexos. Por isso decompomo-lo em partes convexas, cortando no canto de dentro pelo prolongamento de uma aresta: o L dá dois retângulos (P6 p.12)."
- "O hull calcula-se com o quickhull, que a P6 p.11 cita: os pontos extremos estão no hull, e o mais afastado de cada reta parte o problema em dois. Serve de teste rápido: o que não toca o hull não toca a peça."
- "Medimos: com o disco longe, o hull testa em 4,4 µs em vez de 11,1; no canto de dentro custa um teste a mais. Como o disco passa quase sempre longe, compensa."

## Perguntas que o docente pode fazer

1. **Como funciona o quickhull?** Os pontos mais à esquerda e mais à direita estão no hull. A reta entre eles divide os pontos; de cada lado, o mais afastado da reta está no hull e parte o problema em dois mais pequenos. Os pontos dentro dos triângulos são deitados fora.
2. **Porque é que o quickhull é O(n log n) em média e não sempre?** Porque depende de quantos pontos cada passo deita fora. Se os pontos estiverem todos num círculo, nenhum é deitado fora cedo e o pior caso é O(n²).
3. **Como decompõem o L?** Corta-se no canto de dentro, pelo prolongamento da aresta que lá chega, até à borda. Cada corte tira um canto de dentro, por isso r cantos dão no máximo r + 1 partes.
4. **Porque não V-HACD, que vem no slide?** É para malhas 3D e dá uma aproximação. Para um contorno 2D com poucos cantos, o corte é exato e simples.
5. **Isto corre em cada tick?** Não: corre uma vez, quando o módulo do hóquei carrega. Em cada tick só se usam o hull e as partes já calculados.
6. **E se o contorno do JSON estiver mal escrito?** Um contorno que se cruza, sem área ou convexo dá erro ao carregar, e não colisões estranhas a meio do jogo.
