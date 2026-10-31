# `party/physics/body.py`

Os corpos e as formas da física: círculos (disco, bolas) e polígonos convexos (tacos, barras, pedras). É Python puro, sem pygame, para se testar e para a IA poder simular sem desenhar. Por agora os corpos só têm o que o movimento precisa; o atrito e os impulsos entram na tarefa seguinte do roadmap.

## O código, bloco a bloco

### Importações e constantes

```python
import math
from dataclasses import dataclass

Point = tuple[float, float]

MIN_POLYGON_POINTS: int = 3
MIN_EDGE_LENGTH: float = 1e-6  # world units; a shorter edge has no reliable direction
COLLINEAR_SINE: float = 1e-9  # a corner straighter than this counts as collinear
```

- `Point` é só um nome para "par de floats", para os tipos se lerem melhor.
- Um polígono precisa de pelo menos 3 pontos; com 2 é um segmento.
- As duas tolerâncias servem a verificação de convexidade (abaixo). Com floats, "exatamente zero" quase nunca acontece: dois pontos a 1e-13 um do outro não são iguais, mas a aresta entre eles não tem direção que se aproveite. Uma milionésima de píxel (`MIN_EDGE_LENGTH`) é muito menos do que qualquer forma do jogo. `COLLINEAR_SINE` é o seno do ângulo de viragem abaixo do qual um canto conta como reto; não depende do tamanho do polígono.

### `Circle`

```python
@dataclass(frozen=True, slots=True)
class Circle:
    radius: float

    def __post_init__(self) -> None:
        if not self.radius > 0:
            raise ValueError(f"radius must be positive, got {self.radius}")
```

- A forma é imutável: um disco não muda de tamanho a meio do jogo. O que muda (posição, velocidade) está no `Body`.
- O `not r > 0` rejeita 0, negativos e NaN (qualquer comparação com NaN dá `False`).

### `_is_strictly_convex`: o polígono é convexo?

```python
def _is_strictly_convex(points: tuple[Point, ...]) -> bool:
    """Every corner turns the same way and the turns add up to one full turn.
    The second check rejects stars, whose corners all turn the same way twice round."""
    count = len(points)
    turn_sign = 0
    total_turn = 0.0
    for i in range(count):
        ax, ay = points[i]
        bx, by = points[(i + 1) % count]
        cx, cy = points[(i + 2) % count]
        edge_x, edge_y = bx - ax, by - ay
        next_x, next_y = cx - bx, cy - by
        edge_length = math.hypot(edge_x, edge_y)
        if edge_length < MIN_EDGE_LENGTH:
            return False
        cross = edge_x * next_y - edge_y * next_x
        if abs(cross) <= COLLINEAR_SINE * edge_length * math.hypot(next_x, next_y):
            return False
        sign = 1 if cross > 0 else -1
        if turn_sign and sign != turn_sign:
            return False
        turn_sign = sign
        total_turn += math.atan2(cross, edge_x * next_x + edge_y * next_y)
    return math.isclose(abs(total_turn), math.tau)
```

- Uma forma é convexa se o segmento entre dois pontos dela fica sempre dentro (P6 p.10). Para um polígono, o teste prático é este: a andar pelas arestas, vira-se sempre para o mesmo lado.
- Para cada canto (`a` → `b` → `c`), o produto vetorial (`cross`) da aresta `ab` com a aresta `bc` diz para que lado se vira: positivo para um lado, negativo para o outro, 0 se `a`, `b` e `c` estão em linha. O `% count` fecha o polígono: depois do último ponto vem o primeiro.
- Uma aresta mais curta do que `MIN_EDGE_LENGTH` é rejeitada (`math.hypot` dá o comprimento): é um ponto repetido, ou quase, e no SAT a normal dessa aresta seria ruído.
- Três pontos em linha, ou quase, também são rejeitados. O produto vetorial é |ab| × |bc| × sen(ângulo da viragem); dividido pelos dois comprimentos, fica o seno. Se for menor do que `COLLINEAR_SINE`, o canto é reto. Com `cross == 0` exato, um ponto desviado 1e-12 passava; os testes "almost collinear" e "almost repeated" apanham os dois casos.
- Se algum canto vira para o lado contrário, a forma é côncava (como o L, que se decompõe antes, P6 p.12).
- A última verificação apanha as estrelas. Num pentagrama, todos os cantos viram para o mesmo lado, mas a volta dá duas voltas completas em vez de uma. O `atan2(cross, dot)` é o ângulo de cada viragem, com sinal; somados, dão 2π (`math.tau`) num polígono convexo e 4π na estrela. Verificado à parte com a estrela do teste: todos os cantos com o mesmo sinal, e 2,0 voltas.
- O produto vetorial vem da geometria dos slides (normais das arestas, P6 pp.13–15). A soma das viragens está fora dos slides.

### `Polygon`

```python
@dataclass(frozen=True, slots=True)
class Polygon:
    """Convex polygon in body coordinates. SAT works only on convex shapes (P6 pp.10, 13);
    a concave piece, like the L, is split into convex parts first (P6 p.12)."""

    points: tuple[Point, ...]

    def __post_init__(self) -> None:
        if len(self.points) < MIN_POLYGON_POINTS:
            raise ValueError(f"a polygon needs {MIN_POLYGON_POINTS} points, got {len(self.points)}")
        if not _is_strictly_convex(self.points):
            raise ValueError("polygon must be strictly convex, with no repeated or collinear points")
```

- Os pontos estão em coordenadas do corpo, à volta da sua origem; o `Body` diz onde está e para onde roda.
- Só aceita convexos porque o SAT só funciona com convexos (P6 p.13). O L entra como dois retângulos (decomposição, P6 p.12).
- Aceita os pontos nos dois sentidos (horário e anti-horário). O SAT, quando entrar, acerta o sentido das normais.
- Validar aqui serve sobretudo os obstáculos do JSON (Type Object): um polígono mal escrito no ficheiro dá erro ao carregar, e não colisões estranhas a meio do jogo.

### `Shape`

```python
Shape = Circle | Polygon
```

- Um corpo tem um círculo ou um polígono, e o verificador de tipos sabe que são só estes dois. A narrow phase vai escolher o teste pelo par de formas (círculo-círculo, círculo-polígono, polígono-polígono).

### `Body`: o corpo

```python
@dataclass(slots=True, eq=False)
class Body:
    """A rigid body. Mutable on purpose: the physics changes it in place every step instead of
    making a new one. eq=False makes two bodies with the same values still two bodies."""

    shape: Shape
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    angle: float = 0.0
    mass: float = 1.0
    is_static: bool = False

    def __post_init__(self) -> None:
        if not self.mass > 0:
            raise ValueError(f"mass must be positive, got {self.mass}")
```

- Ao contrário das formas e do estado, o corpo é mutável. A física muda-o a cada passo; criar um corpo novo por passo seria criar objetos em cada frame, que a regra do `CLAUDE.md` proíbe nos caminhos quentes. O `State` imutável faz-se a partir dos corpos, uma vez por tick.
- `slots=True`: menos memória e acesso mais rápido aos campos, que a física lê muitas vezes por passo.
- `eq=False` é importante. Por omissão, uma dataclass compara os valores, e dois discos parados no mesmo sítio seriam "iguais"; o `remove` do mundo podia tirar o errado. Com `eq=False`, compara-se a identidade: cada corpo é ele próprio. O teste `test_remove_takes_that_body_even_if_another_looks_the_same` verifica isso.
- `is_static` marca as paredes e as barras, que não se mexem. Nos impulsos, um corpo estático porta-se como se tivesse massa infinita.
- A massa conta nos impulsos (P6 p.2, leis de Newton: massas diferentes no choque taco-disco). Tem de ser positiva.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Leis de Newton, massa | P6 p.2 | `Body.mass`, `is_static` |
| Convexo e côncavo | P6 p.10 | `_is_strictly_convex`, `Polygon` |
| Decomposição convexa | P6 p.12 | o L entra como dois `Polygon` (tarefa seguinte) |
| SAT só em convexos | P6 p.13 | `Polygon` rejeita côncavos |

Fora dos slides: dataclasses com `slots` e `eq=False`, o `atan2` e a soma das viragens, o caso do NaN.

## Perguntas que o docente pode fazer

1. **Porque é que o `Polygon` rejeita formas côncavas?** O SAT só é válido para formas convexas (P6 p.13). As côncavas, como o L, decompõem-se em convexas (p.12).
2. **Como se sabe se um polígono é convexo?** Anda-se pelas arestas e vê-se para que lado se vira em cada canto, pelo sinal do produto vetorial. Convexo é virar sempre para o mesmo lado e dar uma volta só.
3. **Porque não basta ver o sinal?** Uma estrela vira sempre para o mesmo lado e não é convexa: dá duas voltas. A soma dos ângulos das viragens apanha-a.
4. **Porque é que o corpo é mutável e o estado não?** O corpo é o mundo a ser atualizado, e muda a cada passo sem criar objetos. O estado é a fotografia que os outros leem, e não pode mudar debaixo deles.
5. **Porque `eq=False`?** Para comparar corpos pela identidade. Dois corpos com os mesmos valores continuam a ser dois corpos, e o `remove` tira o que se pediu.
6. **Para que serve `is_static`?** Paredes e barras não se mexem nem recebem impulsos; no choque contam como massa infinita.
