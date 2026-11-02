# `party/physics/collision.py`

**Em resumo:** este ficheiro responde a uma pergunta, para cada par de peças: "estas duas estão a tocar-se?". Se estão, diz também em que direção as separar e quanto estão sobrepostas. Sabe tratar os três casos do jogo: círculo com círculo (bolas), círculo com polígono (o disco contra um taco ou uma parede) e polígono com polígono (taco contra barra), este com o SAT. Uma peça côncava, como o L, testa-se pelas suas partes convexas, depois de um teste rápido pelo hull.

## A ideia, sem código

Imagina duas peças de cartão em cima de uma mesa, vistas de cima. Para saber se se sobrepõem:

- **Duas moedas:** basta medir a distância entre os centros. Se for menor do que a soma dos raios, tocam-se.
- **Uma moeda e um cartão retangular:** procura-se o ponto do cartão mais perto do centro da moeda. Se esse ponto estiver a menos de um raio, tocam-se.
- **Dois cartões:** aponta-se uma lanterna e olha-se para as sombras na parede. Se houver uma direção da lanterna em que as duas sombras não se tocam, os cartões não se tocam. Para polígonos convexos, basta experimentar as direções perpendiculares aos lados de cada um. É o **SAT**, teorema do eixo separador (P6 pp.13–15).

Quando se tocam, o ficheiro devolve a **normal**, a direção em que as separar, e a **profundidade**, quanto se sobrepõem. O mundo da física (`world.md`) usa-as para o impulso e para desfazer a sobreposição.

Na matéria, isto é a **narrow phase** (P6 p.9): a fase que confirma se os pares candidatos se tocam mesmo e calcula os dados do contacto.

## O código, bloco a bloco

### Importações, tipo e constante

**Problema:** as funções têm de devolver três números juntos, ou "nada" quando não há choque, e precisam de saber para onde empurrar dois círculos com o mesmo centro.

```python
import math

from party.physics.body import Body, Circle, Point, Polygon

Hit = tuple[float, float, float]  # normal x, normal y (a unit vector from a to b), depth

SAME_CENTRE_NORMAL: tuple[float, float] = (1.0, 0.0)  # any unit vector will do when the centres meet
```

- `Hit` é só um nome para "três floats": x e y da normal, e a profundidade ([bases: Variáveis e type hints](../../../bases.md#variáveis-e-type-hints)). Devolver um tuplo, e não um `Contact`, deixa este ficheiro sem depender do mundo: o `world.py` é que junta os dois corpos e faz o `Contact`.
- A normal tem comprimento 1 e aponta do primeiro corpo (`a`) para o segundo (`b`). É a convenção do `Contact` (`world.md`).
- `SAME_CENTRE_NORMAL`: se dois círculos tiverem o centro no mesmo ponto, não há direção "de um para o outro". Qualquer direção serve para os separar; escolhe-se a do eixo x, em vez de dividir por zero.

### `collide`: que teste usar?

**Problema:** há vários tipos de par (círculo-círculo, círculo-polígono, polígono-polígono, e qualquer um com uma peça composta), e o mundo não deve ter de saber qual é qual.

```python
def collide(a: Body, b: Body) -> Hit | None:
    """Narrow phase (P6 p.9): picks the test by the pair of shapes. The normal always goes from
    `a` to `b`, whatever the order of the shapes."""
    return _shapes(a, a.shape, b, b.shape)


def _shapes(a: Body, a_shape: Shape, b: Body, b_shape: Shape) -> Hit | None:
    """The test for this pair of shapes. The shapes come apart from the bodies so that each part
    of a compound can stand in for the whole, at the compound's position and angle."""
    if isinstance(a_shape, Compound):
        return _compound(a, a_shape, b, b_shape)
    if isinstance(b_shape, Compound):
        return _reversed(_compound(b, b_shape, a, a_shape))
    if isinstance(a_shape, Circle):
        if isinstance(b_shape, Circle):
            return _circle_circle(a, a_shape.radius, b, b_shape.radius)
        return _reversed(_polygon_circle(b, b_shape, a, a_shape.radius))
    if isinstance(b_shape, Circle):
        return _polygon_circle(a, a_shape, b, b_shape.radius)
    return _polygon_polygon(a, a_shape, b, b_shape)
```

- É a única função pública do ficheiro: as outras começam por `_`, que em Python quer dizer "só para uso interno" ([bases: Módulos e imports](../../../bases.md#módulos-e-imports)).
- O `collide` só passa as formas ao `_shapes`. A forma vai separada do corpo porque, numa peça composta, cada parte tem de ser testada como se fosse a forma do corpo, na posição e no ângulo dele, sem criar um corpo novo por parte.
- `isinstance` pergunta "é uma forma composta?" e "é um círculo?". Primeiro tratam-se as compostas (`_compound`, abaixo), em qualquer dos lados. Depois, como a forma só pode ser `Circle` ou `Polygon` (`Shape`, em `body.md`), quando não é círculo é polígono, e o verificador de tipos sabe isso. Não há um caso esquecido.
- O teste círculo-polígono está escrito numa só ordem: o polígono primeiro, com a normal do polígono para o círculo. Se o círculo vier primeiro, troca-se a ordem e vira-se a normal com `_reversed`. Assim a convenção "de `a` para `b`" vale sempre.
- Devolve `None` quando não se tocam ([bases: Funções](../../../bases.md#funções)).

### `_compound`: uma peça côncava

**Problema:** testar uma peça côncava, como o L, contra qualquer outra forma, sem fazer sempre o trabalho de todas as partes.

```python
def _compound(body: Body, compound: Compound, other: Body, other_shape: Shape) -> Hit | None:
    """A concave shape against anything: the hull first, as the quick test (P6 p.11); only if it
    hits, each convex part, as the exact test (P6 p.12). Of the parts that touch, the deepest
    gives the normal and the depth."""
    if _shapes(body, compound.hull, other, other_shape) is None:
        return None
    deepest: Hit | None = None
    for part in compound.parts:
        hit = _shapes(body, part, other, other_shape)
        if hit is not None and (deepest is None or hit[2] > deepest[2]):
            deepest = hit
    return deepest
```

- **Teste rápido pelo hull** (P6 p.11): o hull é convexo, por isso testa-se com os testes de sempre. Se não toca, nenhuma parte toca, e fica um teste em vez de um por parte. É o caso mais comum: o disco passa quase sempre longe do L.
- **Teste exato pelas partes** (P6 p.12): se o hull toca, testa-se cada parte convexa. Um disco no "canto de dentro" do L toca o hull mas pode não tocar nenhuma parte; aí a resposta é "não se tocam" (teste `test_a_circle_inside_the_hull_but_in_the_notch_misses`).
- Se tocar em mais do que uma parte, por exemplo no canto de dentro, fica a de maior profundidade. É uma aproximação: o choque resolve-se pela parte onde o disco entrou mais, e no passo seguinte, se ainda tocar a outra, resolve-se essa.
- O `_shapes` chama-se a si próprio com cada parte. Se a outra forma também for composta, o mesmo `_shapes` trata dela: duas peças compostas testam-se parte contra parte, sem código à parte.

### `_reversed`: virar a normal

**Problema:** quando se troca a ordem dos corpos, a normal tem de passar a apontar ao contrário, e a profundidade fica igual.

```python
def _reversed(hit: Hit | None) -> Hit | None:
    if hit is None:
        return None
    normal_x, normal_y, depth = hit
    return -normal_x, -normal_y, depth
```

- Desempacota os três números, troca o sinal aos dois da normal e devolve-os.

### `_circle_circle`: duas bolas

**Problema:** saber se dois círculos se sobrepõem e, se sim, em que direção e quanto.

```python
def _circle_circle(a: Body, a_radius: float, b: Body, b_radius: float) -> Hit | None:
    """Two circles overlap when their centres are closer than the sum of the radii. Squared
    distances first, so pairs far apart need no square root."""
    dx = b.x - a.x
    dy = b.y - a.y
    reach = a_radius + b_radius
    distance_squared = dx * dx + dy * dy
    if distance_squared >= reach * reach:
        return None
    distance = math.sqrt(distance_squared)
    if distance == 0.0:
        normal_x, normal_y = SAME_CENTRE_NORMAL
    else:
        normal_x, normal_y = dx / distance, dy / distance
    return normal_x, normal_y, reach - distance
```

- Dois círculos tocam-se quando a distância entre os centros é menor do que a soma dos raios (`reach`). Duas moedas de raio 1 sobrepõem-se se os centros estiverem a menos de 2.
- Compara-se o quadrado da distância com o quadrado da soma dos raios. Dá o mesmo resultado e poupa a raiz quadrada, a conta mais cara, em todos os pares que não se tocam, que são quase todos.
- Exatamente encostados (distância igual à soma) não conta: não há sobreposição para desfazer.
- A normal é o vetor de `a` para `b` dividido pelo seu comprimento, para ficar com comprimento 1. A profundidade é quanto falta para estarem só encostados.
- Veio do `world.py`, onde estava na tarefa dos impulsos; mudou para aqui para a narrow phase ficar toda num sítio.

### `_winding`: para que lado vão os cantos?

**Problema:** para saber qual dos dois lados de uma aresta é "fora", é preciso saber se os cantos do polígono foram escritos no sentido dos ponteiros do relógio ou ao contrário.

```python
def _winding(points: tuple[Point, ...]) -> float:
    """1 if the points go anticlockwise (with y up), -1 if clockwise. A convex polygon turns the
    same way at every corner, so the first corner is enough."""
    (ax, ay), (bx, by), (cx, cy) = points[0], points[1], points[2]
    return 1.0 if (bx - ax) * (cy - by) - (by - ay) * (cx - bx) > 0 else -1.0
```

- O `Polygon` aceita os cantos nos dois sentidos (`body.md`). O sinal do **produto vetorial** das duas primeiras arestas diz para que lado se vira no primeiro canto. Num polígono convexo, vira-se sempre para o mesmo lado, por isso o primeiro canto chega.
- Com este sinal, a **normal exterior** de uma aresta (x, y) é `sinal × (y, −x)`: a seta perpendicular à aresta que aponta para fora do polígono (P6 p.15: "points outside the polygon").
- "Com y para cima" é só o nome do sentido nas contas. No ecrã o y cresce para baixo e os sentidos trocam, mas o resultado é o mesmo, porque a normal sai sempre para fora.

### `_polygon_circle`: o disco contra um taco ou uma parede

**Problema:** saber se um círculo toca um polígono rodado, e em que direção o empurrar para fora, sem passar os cantos do polígono para o mundo a cada tick.

```python
def _polygon_circle(body: Body, polygon: Polygon, circle: Body, radius: float) -> Hit | None:
    """Circle against a convex polygon (P6 pp.9-10): the point of the polygon closest to the
    centre gives the normal and the depth; a centre inside leaves through the nearest edge. It
    works in the polygon's own frame: only the centre is turned, never the corners. The normal
    goes from the polygon to the circle."""
    cos, sin = math.cos(body.angle), math.sin(body.angle)
    dx, dy = circle.x - body.x, circle.y - body.y
    centre_x, centre_y = dx * cos + dy * sin, dy * cos - dx * sin
```

- Os cantos do polígono estão em coordenadas do corpo, à volta da sua origem (`body.md`). Em vez de rodar os 4 cantos para o mundo, faz-se o contrário: põe-se o centro do círculo "do ponto de vista do polígono". Subtrai-se a posição do polígono e roda-se pelo ângulo ao contrário. É uma só rotação, e não se cria nenhuma lista de cantos.
- Exemplo do dia a dia: para saber se um carro está dentro de um lugar de estacionamento inclinado, é mais fácil olhar a partir do lugar (endireitar o lugar na cabeça e ver onde fica o carro) do que endireitar o lugar no mapa.
- A rotação de um ponto (x, y) por −θ é (x·cos θ + y·sen θ, y·cos θ − x·sen θ). Calculam-se o `cos` e o `sin` uma vez.

```python
    points = polygon.points
    count = len(points)
    winding = _winding(points)
    inside = True
    nearest_edge_distance = -math.inf
    edge_normal_x = edge_normal_y = 0.0
    closest_squared = math.inf
    closest_x = closest_y = 0.0
```

- Duas procuras ao mesmo tempo, numa só volta às arestas:
  - o **ponto do contorno mais perto** do centro (`closest_*`), para quando o centro está fora;
  - a **aresta mais perto** do centro (`nearest_edge_*`), para quando o centro está dentro.
- Começam com infinito, para o primeiro valor encontrado ganhar sempre.

```python
    for i in range(count):
        ax, ay = points[i]
        bx, by = points[(i + 1) % count]
        edge_x, edge_y = bx - ax, by - ay
        length_squared = edge_x * edge_x + edge_y * edge_y
        length = math.sqrt(length_squared)
        normal_x, normal_y = winding * edge_y / length, -winding * edge_x / length  # outwards
        to_x, to_y = centre_x - ax, centre_y - ay
        distance = to_x * normal_x + to_y * normal_y  # above 0 on the outer side of this edge
        if distance > 0.0:
            inside = False
        if distance > nearest_edge_distance:
            nearest_edge_distance, edge_normal_x, edge_normal_y = distance, normal_x, normal_y
```

- Para cada aresta (de `a` para `b`; o `% count` liga o último canto ao primeiro), calcula-se a normal exterior, com comprimento 1.
- O **produto escalar** do vetor "canto → centro" com a normal dá a distância do centro à reta da aresta, com sinal: positiva do lado de fora, negativa do lado de dentro.
- Se for positiva para alguma aresta, o centro está fora do polígono. Num convexo, estar dentro é estar do lado de dentro de todas as arestas.
- Guarda-se a aresta com a maior distância com sinal. Se o centro estiver dentro, as distâncias são todas negativas, e a maior é a da aresta mais perto: é por aí que o círculo sai.

```python
        along = min(max((to_x * edge_x + to_y * edge_y) / length_squared, 0.0), 1.0)
        point_x, point_y = ax + along * edge_x, ay + along * edge_y
        squared = (centre_x - point_x) ** 2 + (centre_y - point_y) ** 2
        if squared < closest_squared:
            closest_squared, closest_x, closest_y = squared, point_x, point_y
```

- O ponto da aresta mais perto do centro: projeta-se o centro na reta da aresta (`along` vai de 0 em `a` a 1 em `b`) e prende-se a [0, 1], para o ponto ficar no segmento e não na reta infinita. Se a projeção cair antes de `a` ou depois de `b`, o ponto mais perto é o canto.
- De todas as arestas, fica o ponto mais perto. Comparam-se quadrados, para não tirar raízes.

```python
    if inside:
        normal_x, normal_y = edge_normal_x, edge_normal_y
        depth = radius - nearest_edge_distance
    else:
        if closest_squared >= radius * radius:
            return None
        distance = math.sqrt(closest_squared)
        normal_x, normal_y = (centre_x - closest_x) / distance, (centre_y - closest_y) / distance
        depth = radius - distance
    return normal_x * cos - normal_y * sin, normal_x * sin + normal_y * cos, depth
```

- **Centro dentro** (raro, mas acontece num choque muito rápido): sai pela aresta mais perto. A profundidade é o raio mais a distância do centro a essa aresta (a distância é negativa, por isso `radius − distância` soma).
- **Centro fora**: se o ponto mais perto estiver a um raio ou mais, não há choque. Senão, a normal vai desse ponto para o centro, e a profundidade é o que falta para ficarem só encostados. Contra uma face, a normal é perpendicular à face; contra um canto, aponta do canto para o centro, na diagonal (teste `test_circle_against_a_corner_is_pushed_away_from_the_corner`).
- A normal foi calculada do ponto de vista do polígono. No fim roda-se pelo ângulo do polígono, de volta ao mundo: (x·cos θ − y·sen θ, x·sen θ + y·cos θ).

### `_polygon_polygon`: o SAT

**Problema:** saber se dois polígonos convexos rodados se sobrepõem, e qual é a direção mais curta para os separar.

```python
def _polygon_polygon(a: Body, a_polygon: Polygon, b: Body, b_polygon: Polygon) -> Hit | None:
    """SAT (P6 pp.13-15): two convex polygons are apart if and only if some axis keeps their
    shadows apart, and for polygons it is enough to try the edge normals of both. If no axis
    separates them, the one with the least overlap is the normal and that overlap is the depth."""
    a_cos, a_sin = math.cos(a.angle), math.sin(a.angle)
    b_cos, b_sin = math.cos(b.angle), math.sin(b.angle)
    on_a = _least_overlap(a, a_polygon, a_cos, a_sin, b, b_polygon, b_cos, b_sin)
    if on_a is None:
        return None
    on_b = _least_overlap(b, b_polygon, b_cos, b_sin, a, a_polygon, a_cos, a_sin)
    if on_b is None:
        return None
```

- O **teorema do eixo separador** (SAT, P6 p.13): dois convexos **não** se tocam se e só se houver um eixo em que as suas sombras (projeções) não se sobrepõem. Em 2D, esse eixo é perpendicular a uma reta que passa entre os dois (P6 p.14).
- Há infinitos eixos possíveis, mas para dois polígonos basta experimentar as normais das arestas de cada um (P6 p.15). Dois retângulos dão 4 + 4 = 8 eixos; como as arestas opostas de um retângulo são paralelas, na prática são 4 direções diferentes.
- Primeiro as normais de `a`, depois as de `b`. Mal um eixo os separe, a resposta é "não se tocam" e não se testa mais nada. É o que torna o SAT barato para peças afastadas: muitas vezes o primeiro eixo chega.
- O `cos` e o `sin` de cada ângulo calculam-se uma vez e passam-se às funções, em vez de se recalcularem por eixo.

```python
    normal_x, normal_y, depth = on_a if on_a[2] <= on_b[2] else on_b
    a_low, a_high = _project(a, a_polygon, a_cos, a_sin, normal_x, normal_y)
    b_low, b_high = _project(b, b_polygon, b_cos, b_sin, normal_x, normal_y)
    if b_low + b_high < a_low + a_high:  # b's shadow is behind a's: turn the normal round
        normal_x, normal_y = -normal_x, -normal_y
    return normal_x, normal_y, depth
```

- Se nenhum eixo os separa, tocam-se. De todos os eixos, o de **menor sobreposição** é a direção mais curta para os separar: é a normal, e essa sobreposição é a profundidade. Esta parte (a menor sobreposição como normal) não está nos slides, que só usam o SAT para dizer "tocam-se ou não".
- O eixo pode apontar de `a` para `b` ou ao contrário. Para acertar o sentido, comparam-se os centros das duas sombras nesse eixo (a soma do mínimo e do máximo é o dobro do centro). Se a sombra de `b` ficar atrás da de `a`, vira-se a normal.
- Porque não comparar as posições dos corpos? Porque a origem de um corpo pode não estar dentro do polígono: as duas partes da peça em L, depois da decomposição, ficam deslocadas da origem. As sombras dizem sempre a verdade.

### `_least_overlap`: os eixos de um dos polígonos

**Problema:** experimentar as normais das arestas de um polígono como eixos separadores e ficar com a de menor sobreposição.

```python
def _least_overlap(
    owner: Body, owner_polygon: Polygon, owner_cos: float, owner_sin: float,
    other: Body, other_polygon: Polygon, other_cos: float, other_sin: float,
) -> Hit | None:
    """Try each edge normal of `owner` as the separating axis. None as soon as one separates the
    two shadows; otherwise the axis, in world coordinates, with the least overlap, and the overlap."""
    points = owner_polygon.points
    count = len(points)
    winding = _winding(points)
    least = math.inf
    least_x = least_y = 0.0
    for i in range(count):
        ax, ay = points[i]
        bx, by = points[(i + 1) % count]
        edge_x, edge_y = bx - ax, by - ay
        length = math.hypot(edge_x, edge_y)
        local_x, local_y = winding * edge_y / length, -winding * edge_x / length
        axis_x = local_x * owner_cos - local_y * owner_sin
        axis_y = local_x * owner_sin + local_y * owner_cos
        owner_low, owner_high = _project(owner, owner_polygon, owner_cos, owner_sin, axis_x, axis_y)
        other_low, other_high = _project(other, other_polygon, other_cos, other_sin, axis_x, axis_y)
        overlap = min(owner_high, other_high) - max(owner_low, other_low)
        if overlap <= 0.0:
            return None
        if overlap < least:
            least, least_x, least_y = overlap, axis_x, axis_y
    return least_x, least_y, least
```

- `owner` é o polígono cujas arestas dão os eixos; `other` é o outro. A função chama-se duas vezes, com os papéis trocados.
- Para cada aresta: a normal exterior em coordenadas do corpo (como no `_polygon_circle`), rodada pelo ângulo do dono para o mundo.
- Projetam-se os dois polígonos nesse eixo (`_project`, abaixo). Cada sombra é um intervalo [mínimo, máximo].
- A **sobreposição** de dois intervalos é o menor dos máximos menos o maior dos mínimos. Com [0, 3] e [2, 5]: 3 − 2 = 1. Com [0, 1] e [2, 5]: 1 − 2 = −1, ou seja, há uma folga entre eles, e este eixo separa-os. Exatamente encostados (0) também conta como separados.
- Guarda-se o eixo de menor sobreposição.

### `_project`: a sombra de um polígono num eixo

**Problema:** saber de onde a onde vai a sombra de um polígono rodado num eixo do mundo, sem rodar os cantos.

```python
def _project(
    body: Body, polygon: Polygon, cos: float, sin: float, axis_x: float, axis_y: float
) -> tuple[float, float]:
    """The shadow of a polygon on a world axis, as (lowest, highest). The axis is turned into the
    polygon's frame instead of turning every corner into the world."""
    local_x = axis_x * cos + axis_y * sin
    local_y = axis_y * cos - axis_x * sin
    points = polygon.points
    first_x, first_y = points[0]
    lowest = highest = first_x * local_x + first_y * local_y
    for i in range(1, len(points)):
        x, y = points[i]
        shadow = x * local_x + y * local_y
        if shadow < lowest:
            lowest = shadow
        elif shadow > highest:
            highest = shadow
    offset = body.x * axis_x + body.y * axis_y
    return offset + lowest, offset + highest
```

- A **projeção** de um ponto num eixo (com comprimento 1) é o produto escalar dos dois: "quanto o ponto avança na direção do eixo". A sombra de um polígono vai da projeção mais baixa à mais alta dos seus cantos.
- A mesma ideia do `_polygon_circle`: em vez de rodar cada canto para o mundo, roda-se o eixo para o referencial do polígono, uma vez. Projetar um canto rodado num eixo dá o mesmo que projetar o canto original no eixo rodado ao contrário.
- A posição do corpo soma-se no fim, como uma só projeção (`offset`). Isto também se pode fazer porque a projeção é linear: projetar (posição + canto) é projetar a posição mais projetar o canto.
- Usa-se `range(1, …)` com índices, e não `points[1:]`, porque a fatia criava um tuplo novo em cada chamada, e esta função corre muitas vezes por tick.

## Números

Medido com `python -m tools.measure_tick` a 2026-11-02, no PC do António. O hóquei passou a ter 7 corpos (disco, dois tacos, quatro paredes). Tirando os pares de paredes, são 15 pares por tick: 6 de círculo-polígono e 9 de polígono-polígono.

| Medida | Antes (só círculos) | Depois (com SAT e paredes) |
|---|---|---|
| Tick do hóquei, o mais rápido de 5 × 10 000 | 9,7 µs | 71 a 72 µs |
| Parte do orçamento de um frame a 60 FPS | 0,06% | 0,43% |
| Memória temporária por tick | 648 bytes | 648 bytes |

O perfil (`cProfile`, no mesmo comando) mostra o tempo quase todo no `_polygon_circle`, no `_least_overlap` e no `_project`. Não se otimizou: 0,43% do frame não pede isso. Se a IA da petanca precisar, um teste rápido por círculos envolventes, antes do SAT, corta os pares afastados, e mede-se antes e depois (ADR 0013).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Narrow phase: confirmar e calcular o contacto | P6 p.9 | `collide`, que devolve normal e profundidade |
| Convex hull como teste rápido | P6 p.11 | `_compound` testa o hull primeiro |
| Decomposição convexa | P6 p.12 | `_compound` testa cada parte convexa |
| Formas convexas | P6 p.10 | o "dentro" do `_polygon_circle` só vale para convexos |
| SAT: há um eixo que separa as sombras | P6 pp.13–14 | `_polygon_polygon`, `_least_overlap` |
| Normais das arestas como eixos, a apontar para fora | P6 p.15 | `_winding`, as normais em `_least_overlap` |

Fora dos slides: o ponto mais perto num segmento, a menor sobreposição como normal e profundidade, o sentido da normal pelas sombras, trabalhar no referencial do polígono, a rotação de um vetor por cos e sen.

## O que dizer na defesa

- "A narrow phase está toda em `collision.py`. O `collide` escolhe o teste pelo par de formas e devolve a normal, de `a` para `b`, e a profundidade. O mundo usa-as para o impulso e para separar os corpos."
- "Para polígonos usamos o SAT: dois convexos não se tocam se houver um eixo em que as sombras não se sobrepõem, e basta testar as normais das arestas dos dois. O eixo de menor sobreposição é a normal do contacto."
- "Trabalhamos no referencial do polígono: rodamos o centro do círculo ou o eixo, uma vez, em vez de rodar todos os cantos. Não se cria nenhuma lista por par."

## Perguntas que o docente pode fazer

1. **O que diz o SAT?** Dois polígonos convexos não se intersetam se e só se existir pelo menos um eixo em que as projeções não se sobrepõem (P6 p.13).
2. **Porque é que basta testar as normais das arestas?** Para polígonos convexos, se existir um eixo separador, uma das normais das arestas também separa (P6 p.15). Dois retângulos dão no máximo 8 eixos.
3. **E se as formas forem côncavas?** O SAT deixa de valer: há côncavos cujas sombras se sobrepõem em todos os eixos sem se tocarem. Por isso o `Polygon` só aceita convexos, e o L decompõe-se em dois retângulos (P6 p.12).
4. **Como se obtém a normal e a profundidade?** O eixo com a menor sobreposição é a direção mais curta para separar os dois; a sobreposição nesse eixo é a profundidade. O sentido acerta-se pelas sombras, para apontar de `a` para `b`.
5. **Como é o teste do disco contra o taco?** Procura-se o ponto do retângulo mais perto do centro do disco. Se estiver a menos de um raio, há choque: a normal vai desse ponto para o centro, e a profundidade é o raio menos a distância. Se o centro estiver dentro, sai pela aresta mais perto.
6. **Porque não rodam os cantos para o mundo?** Porque criava uma lista de cantos por par e por tick. Rodar só o centro, ou só o eixo, dá o mesmo resultado com uma rotação.
7. **Onde está a broad phase?** Ainda não há: testam-se todos os pares, porque o hóquei tem 7 corpos. A broad phase com AABB e grelha entra na Pinta, com centenas de gotas (P6 pp.5–8).
8. **Quanto custa?** O tick do hóquei passou de 9,7 para 72 µs, 0,43% de um frame. Está medido, e não se otimizou por não ser preciso.
9. **Como testam o L, se é côncavo?** Primeiro o hull, que é convexo; se não toca, acabou. Se toca, cada parte convexa, e fica a mais funda.
