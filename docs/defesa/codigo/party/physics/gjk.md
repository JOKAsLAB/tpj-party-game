# `party/physics/gjk.py`

**Em resumo:** o GJK calcula a distância entre duas formas convexas e o ponto onde estão mais perto. A física usa-o para saber se uma bola toca num polígono (as pedras da petanca, as paredes e as barras do hóquei). Faz isto sem olhar para as arestas uma a uma: pergunta só "qual é o ponto da forma mais longe nesta direção?".

## A ideia, sem código

Imagina duas pedras num campo, e queres saber a que distância estão. Em vez de medir de cada canto a cada canto, fazes um truque: "subtrais" uma pedra da outra. Ficas com uma forma nova, a **diferença de Minkowski**. As duas pedras tocam-se exatamente quando essa forma nova tapa o ponto (0, 0), a **origem**. A distância entre as pedras é a distância da origem a essa forma.

Não é preciso construir a forma nova. Basta saber responder a uma pergunta: "qual é o ponto dela mais longe numa direção?". A essa pergunta chama-se **função de suporte**.

O GJK anda com um pequeno grupo de pontos dessa forma, de 1 a 3 (um ponto, um segmento ou um triângulo), a que se chama **simplex**. Em cada passo:
1. vê qual é o ponto do simplex mais perto da origem;
2. pergunta à função de suporte pelo ponto mais longe na direção da origem;
3. se esse ponto não está mais perto, parou: a distância é a que tem. Senão, junta-o ao simplex e deita fora os pontos que já não ajudam.

Se o triângulo chegar a tapar a origem, as formas sobrepõem-se.

## O código, bloco a bloco

### Constantes e o tipo `Support`

**Problema:** a procura tem de acabar sempre, mesmo com os arredondamentos dos `float`.

```python
MAX_ITERATIONS: int = 32  # a polygon of n corners needs about n; this is room to spare for rounding
TOLERANCE: float = 1e-10  # relative: a new support point no closer than this ends the search
TOUCHING: float = 1e-12  # squared distance below which the origin counts as reached: the shapes touch

Support = Callable[[float, float], Point]  # the point of a shape farthest along a direction
```

- **`MAX_ITERATIONS`:** um teto. Num polígono de n cantos, o GJK precisa de cerca de n passos; 32 dá folga. É um seguro, não uma regra do jogo.
- **`TOLERANCE`:** quando o ponto novo não traz quase nada, para. É relativa (multiplica pela distância ao quadrado), para valer com formas grandes e pequenas.
- **`TOUCHING`:** abaixo disto, a origem conta como alcançada: tocam-se.
- **`Support`:** um nome para "uma função que recebe uma direção (dx, dy) e devolve um ponto". O `Callable` está em [`bases.md`](../../../bases.md).

### `polygon_support`: o canto mais longe numa direção

**Problema:** para um polígono rodado e mexido, qual é o canto mais longe numa direção, sem rodar os cantos todos?

```python
def polygon_support(body: Body, polygon: Polygon, dx: float, dy: float) -> Point:
    cos, sin = math.cos(body.angle), math.sin(body.angle)
    local_x, local_y = dx * cos + dy * sin, dy * cos - dx * sin
    best_x, best_y = polygon.points[0]
    best = best_x * local_x + best_y * local_y
    for x, y in polygon.points[1:]:
        along = x * local_x + y * local_y
        if along > best:
            best, best_x, best_y = along, x, y
    return body.x + best_x * cos - best_y * sin, body.y + best_x * sin + best_y * cos
```

- Roda a **direção** para o referencial do polígono (o contrário do ângulo do corpo), uma vez. É o mesmo truque do `_polygon_point` e do SAT em [`collision.md`](collision.md): rodar uma seta em vez de todos os cantos.
- "Mais longe numa direção" é o maior **produto escalar** (`x * local_x + y * local_y`): a sombra do canto nessa direção, como no SAT (P6 p.15).
- No fim, roda o canto escolhido de volta e soma a posição do corpo: o canto no mundo.
- Num polígono convexo, o ponto mais longe é sempre um canto. Por isso o GJK só serve a formas convexas (P6 p.10).

### `_nearest_on_segment`: o ponto de um segmento mais perto da origem

**Problema:** o simplex de dois pontos é um segmento; onde está, nele, o ponto mais perto da origem?

```python
def _nearest_on_segment(ax: float, ay: float, bx: float, by: float) -> tuple[float, float, float]:
    ex, ey = bx - ax, by - ay
    length_squared = ex * ex + ey * ey
    along = 0.0 if length_squared == 0.0 else min(max(-(ax * ex + ay * ey) / length_squared, 0.0), 1.0)
    return ax + along * ex, ay + along * ey, along
```

- Projeta a origem na reta do segmento: `along` é a fração do caminho de a para b (0 em a, 1 em b).
- O `min(max(...))` prende-a entre 0 e 1: se a projeção cai fora, o mais perto é uma das pontas.
- Um segmento de comprimento 0 (dois pontos iguais) não divide por zero: fica `a`.

### `_reduce`: o passo de Johnson

**Problema:** dado o simplex (1, 2 ou 3 pontos), qual é o seu ponto mais perto da origem, e que pontos são precisos para lá chegar?

```python
    if len(simplex) == 2:
        (ax, ay), (bx, by) = simplex
        x, y, along = _nearest_on_segment(ax, ay, bx, by)
        if along <= 0.0:
            del simplex[1]
        elif along >= 1.0:
            del simplex[0]
        return x, y
```

- **Segmento:** se o mais perto é uma ponta, a outra ponta já não serve e sai. Fica só o que é preciso.

**Problema:** o simplex de três pontos é um triângulo: ou a origem está lá dentro, e as formas sobrepõem-se, ou fica só a aresta mais perto da origem.

```python
    side_ab = (bx - ax) * (0.0 - ay) - (by - ay) * (0.0 - ax)
    side_bc = (cx - bx) * (0.0 - by) - (cy - by) * (0.0 - bx)
    side_ca = (ax - cx) * (0.0 - cy) - (ay - cy) * (0.0 - cx)
    if (side_ab >= 0 and side_bc >= 0 and side_ca >= 0) or (side_ab <= 0 and side_bc <= 0 and side_ca <= 0):
        return None
```

- **Triângulo:** o produto vetorial diz de que lado de cada aresta fica a origem. Se fica do mesmo lado das três, está lá dentro: devolve `None`, e as formas sobrepõem-se.
- Senão, procura a aresta mais perto da origem, fica com essa aresta como simplex, e chama-se a si mesmo para, se for preciso, ficar só com uma ponta.
- Chama-se "subalgoritmo de Johnson" no artigo original do GJK. Nos slides só aparece a ideia (P6 p.16); o nome e as contas não vêm de lá.

### `gjk`: a procura

**Problema:** aproximar o simplex da origem até não haver ponto da forma mais perto.

```python
    vx, vy = support(1.0, 0.0)
    simplex: list[Point] = [(vx, vy)]
    for _ in range(MAX_ITERATIONS):
        squared = vx * vx + vy * vy
        if squared < TOUCHING:
            return 0.0, (vx, vy)
        wx, wy = support(-vx, -vy)
        if squared - (vx * wx + vy * wy) <= TOLERANCE * squared:  # no point of A - B is nearer: v is it
            return math.sqrt(squared), (vx, vy)
        simplex.append((wx, wy))
        nearest = _reduce(simplex)
        if nearest is None:
            return 0.0, (0.0, 0.0)
        vx, vy = nearest
```

- Começa com um ponto qualquer da forma (o mais longe para a direita).
- `v` é o ponto do simplex mais perto da origem. Pede o ponto da forma mais longe na direção **para a origem**, `−v`: é `w`.
- **O teste de paragem:** `v·v − v·w` mede quanto `w` ainda se aproxima da origem do que `v`. Se for quase nada, não há ponto mais perto, e a distância é `|v|`.
- Senão, junta `w`, reduz o simplex e repete.
- Devolve a distância e `v`, o ponto da diferença mais perto da origem: é o ponto mais perto de A menos o ponto mais perto de B.

### `gjk_point` e `gjk_polygons`: as duas perguntas da física

**Problema:** a física pergunta duas coisas: a que distância está um ponto (o centro da bola) de um polígono, e a que distância estão dois polígonos.

```python
def gjk_point(body: Body, polygon: Polygon, x: float, y: float) -> tuple[float, Point]:
    distance, (nx, ny) = gjk(lambda dx, dy: _shifted(polygon_support(body, polygon, dx, dy), x, y))
    return distance, (nx + x, ny + y)
```

- **Ponto:** a forma B é só o ponto (x, y). A diferença A − B é o polígono deslocado de −(x, y): a função de suporte é a do polígono, menos o ponto.
- O ponto mais perto da diferença, somado de volta ao ponto, é o ponto do polígono mais perto do centro da bola. É daí que sai a normal do choque, em [`collision.md`](collision.md).
- O `lambda` é uma função pequena sem nome ([`bases.md`](../../../bases.md)).

**Problema:** construir a diferença de dois polígonos ponto a ponto seria caro; basta saber qual é o ponto mais longe numa direção, a partir dos dois.

```python
    def support(dx: float, dy: float) -> Point:
        ax, ay = polygon_support(a, a_polygon, dx, dy)
        bx, by = polygon_support(b, b_polygon, -dx, -dy)
        return ax - bx, ay - by
```

- **Dois polígonos:** o ponto da diferença A − B mais longe numa direção é o ponto de A mais longe nessa direção menos o de B mais longe na direção contrária. É a fórmula que torna o GJK barato: nunca se constrói a diferença.
- Na física, os pares de polígonos continuam no SAT (ver "Porquê assim"). O `gjk_polygons` serve para os testes e para a medição o compararem com o SAT.

## Números

Medido com `python -m tools.measure_gjk` a 2026-12-01, 20 000 pares ao calhas, o mais rápido de 5 ([`measure_gjk.md`](../../tools/measure_gjk.md)):

| Teste | Antes | GJK | Concordam |
|---|---|---|---|
| Ponto contra polígono | aresta a aresta, 3,8 µs | 4,9 µs | 20 000 / 20 000 |
| Polígono contra polígono | SAT, 4,5 µs | 9,5 µs | 20 000 / 20 000 |

O tick do hóquei, que usa o círculo-polígono contra as paredes e as barras, ficou igual: 275 µs antes, 271 µs depois, no mesmo PC.

## Porquê assim, e o que ficou de fora

- **O GJK no círculo-polígono de toda a física,** e não só nas pedras: um teste para uma pergunta. Os testes mostram que dá o mesmo que o anterior.
- **O SAT fica nos pares de polígonos:** o SAT dá logo a normal e a profundidade, que o impulso precisa. O GJK só dá a distância, e com sobreposição só diz "tocam-se".
- **Sem EPA:** para saber quanto se sobrepõem, o GJK precisa de outro algoritmo, o EPA, que não está nos slides. Com o centro da bola dentro do polígono (raro), a física usa a aresta mais perto, como antes.
- **Mais lento em Python:** chama a função de suporte por cada ponto novo, e cada chamada em Python custa. Num polígono de 4 a 6 cantos, percorrer as arestas é mais barato. O GJK ganha com formas de muitos cantos, ou com formas curvas, onde as arestas não existem.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| GJK: distância entre convexos, pontos mais próximos | P6 p.16 | `gjk`, `gjk_point`, `gjk_polygons` |
| Formas convexas | P6 p.10 | `polygon_support`: o mais longe é sempre um canto |
| Produto escalar como projeção | P6 p.15 | `polygon_support` |
| Narrow phase | P6 p.9 | o `_polygon_circle` em `collision.py` usa o `gjk_point` |

Fora dos slides: a diferença de Minkowski como forma, o subalgoritmo de Johnson, o teste de paragem `v·v − v·w`, o EPA (que não se usa).

## O que dizer na defesa

- "O GJK diz a distância entre dois convexos sem olhar para as arestas: só pergunta pelo ponto mais longe numa direção. Trabalha na diferença de Minkowski, que tapa a origem quando as formas se tocam (P6 p.16)."
- "Usamo-lo no teste bola contra polígono de toda a física: as pedras da petanca e as paredes do hóquei. Concorda com o teste antigo em 20 000 casos, e o SAT fica nos pares de polígonos, porque dá a normal e a profundidade."

## Perguntas que o docente pode fazer

1. **O que é a diferença de Minkowski?** Todos os pontos a − b, com a em A e b em B. A e B tocam-se se e só se ela tiver a origem; a distância entre eles é a distância da origem a ela.
2. **O que é a função de suporte?** O ponto de uma forma mais longe numa direção. Para a diferença, é o mais longe de A nessa direção menos o mais longe de B na contrária.
3. **Porque só serve a convexos?** Porque a procura assume que, se nenhum ponto está mais perto na direção da origem, chegou ao mínimo. Numa forma côncava, pode haver um ponto mais perto escondido numa reentrância. O L do hóquei é partido em convexos antes (P6 p.12).
4. **E quando a bola está lá dentro?** O GJK diz "distância 0" e não diz quanto. Para isso era o EPA, que não está nos slides; usamos a aresta mais perto, o teste de antes.
5. **Qual é melhor, GJK ou SAT?** Depende. O SAT dá a normal e a profundidade e, com polígonos pequenos, é mais rápido. O GJK dá a distância mesmo afastados e serve qualquer forma convexa com função de suporte. Medimos: em Python, com polígonos de 3 a 7 cantos, o SAT ganha (4,5 contra 9,5 µs).
6. **Como sabem que está certo?** Os testes comparam-no com o teste antigo e com o SAT em 1000 casos ao calhas cada, com semente; a medição em 20 000.

Testes: [`tests/test_physics_gjk.py`](../../tests/test_physics_gjk.md).
