# `party/physics/body.py`

**Em resumo:** este ficheiro diz o que é uma "coisa física" no jogo: o disco, os tacos, as bolas, as paredes. Cada uma tem uma forma (um círculo, um polígono, ou uma forma composta, como a peça em L), uma posição, uma velocidade, um peso, e agora também o quanto salta num choque e o quanto trava a deslizar. É Python puro, sem pygame, para se testar e para a IA poder simular sem desenhar.

## A ideia, sem código

Pensa numa mesa de matraquilhos vista de cima. Para saber o que acontece a seguir, basta saber de cada peça: que forma tem, onde está, para onde vai e a que velocidade, quanto pesa, se é de borracha (salta) ou de barro (não salta), e se está a deslizar em gelo ou em terra.

Aqui, a forma é um `Circle` ou um `Polygon`, e o resto está num `Body` (corpo). As formas nunca mudam; o corpo muda a cada passo da física (`world.md`).

Na matéria, é a base das leis de Newton (P6 p.2): a massa diz quanto um empurrão muda a velocidade de um corpo.

## O código, bloco a bloco

### Importações e constantes

**Problema:** o ficheiro precisa de contas (`math`), de dataclasses, e de tolerâncias e limites com nome, em vez de números soltos no meio do código.

```python
import math
from dataclasses import dataclass

Point = tuple[float, float]

MIN_POLYGON_POINTS: int = 3
MIN_COMPOUND_PARTS: int = 2
MIN_EDGE_LENGTH: float = 1e-6  # world units; a shorter edge has no reliable direction
COLLINEAR_SINE: float = 1e-9  # a corner straighter than this counts as collinear
MIN_RESTITUTION: float = 0.0  # the bodies stop together, like clay
MAX_RESTITUTION: float = 1.0  # they part as fast as they met, like an ideal ball
```

- `Point` é só um nome para "par de floats", para os tipos se lerem melhor ([bases: Variáveis e type hints](../../../bases.md#variáveis-e-type-hints)).
- Um polígono precisa de pelo menos 3 pontos; com 2 é um segmento.
- Uma forma composta precisa de pelo menos 2 partes; com uma só, é um `Polygon`.
- As duas tolerâncias servem a verificação de convexidade (abaixo). Com floats, "exatamente zero" quase nunca acontece: dois pontos a 1e-13 um do outro não são iguais, mas a aresta entre eles não tem direção que se aproveite. Uma milionésima de píxel (`MIN_EDGE_LENGTH`) é muito menos do que qualquer forma do jogo. `COLLINEAR_SINE` é o seno do ângulo de viragem abaixo do qual um canto conta como reto; não depende do tamanho do polígono.
- `MIN_RESTITUTION` e `MAX_RESTITUTION` são os limites da **restituição**, explicada no `Body` (abaixo): 0 é barro, 1 é uma bola ideal.

### `Circle`

**Problema:** o disco e as bolas são redondos, e um círculo descreve-se só pelo raio.

```python
@dataclass(frozen=True, slots=True)
class Circle:
    radius: float

    def __post_init__(self) -> None:
        if not self.radius > 0:
            raise ValueError(f"radius must be positive, got {self.radius}")
```

- `frozen=True`: a forma é imutável, um disco não muda de tamanho a meio do jogo ([bases: Dataclasses](../../../bases.md#dataclasses)). O que muda (posição, velocidade) está no `Body`.
- O `not r > 0` rejeita 0, negativos e NaN, porque qualquer comparação com NaN dá `False` ([bases: Números especiais](../../../bases.md#números-especiais-nan-infinito-e-float32)).

### `_is_strictly_convex`: o polígono é convexo?

**Problema:** o teste de colisão entre polígonos (SAT) só funciona com formas sem "reentrâncias", por isso um polígono mal escrito tem de ser recusado logo ao criar.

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

- Uma forma é **convexa** quando o segmento entre dois pontos dela fica sempre dentro dela; uma bola de futebol é convexa, uma banana não (P6 p.10). Para um polígono, o teste prático é este: a andar pelas arestas, vira-se sempre para o mesmo lado.
- Para cada canto (`a` → `b` → `c`), o **produto vetorial** (`cross`) da aresta `ab` com a aresta `bc` diz para que lado se vira: positivo para um lado, negativo para o outro, 0 se `a`, `b` e `c` estão em linha. O `% count` fecha o polígono: depois do último ponto vem o primeiro.
- Uma aresta mais curta do que `MIN_EDGE_LENGTH` é rejeitada (`math.hypot` dá o comprimento): é um ponto repetido, ou quase, e no SAT a normal dessa aresta seria ruído.
- Três pontos em linha, ou quase, também são rejeitados. O produto vetorial é |ab| × |bc| × sen(ângulo da viragem); dividido pelos dois comprimentos, fica o seno. Se for menor do que `COLLINEAR_SINE`, o canto é reto. Com `cross == 0` exato, um ponto desviado 1e-12 passava; os testes "almost collinear" e "almost repeated" apanham os dois casos.
- Se algum canto vira para o lado contrário, a forma é **côncava** (como o L, que se decompõe antes, P6 p.12).
- A última verificação apanha as estrelas. Num pentagrama, todos os cantos viram para o mesmo lado, mas a volta dá duas voltas completas em vez de uma. O `atan2(cross, dot)` é o ângulo de cada viragem, com sinal; somados, dão 2π (`math.tau`) num polígono convexo e 4π na estrela.
- O produto vetorial vem da geometria dos slides (normais das arestas, P6 pp.13–15). A soma das viragens está fora dos slides.

### `Polygon`

**Problema:** os tacos, as barras e as pedras são polígonos, e têm de ser convexos para o SAT.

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
- Só aceita convexos porque o SAT só funciona com convexos (P6 p.13). O L entra como dois retângulos (**decomposição convexa**, P6 p.12).
- Aceita os pontos nos dois sentidos (horário e anti-horário). O SAT, quando entrar, acerta o sentido das normais.
- Validar aqui serve sobretudo os obstáculos do JSON (Type Object): um polígono mal escrito no ficheiro dá erro ao carregar, e não colisões estranhas a meio do jogo.

### `_covers`: um ponto está dentro de um convexo?

**Problema:** a forma composta tem de confirmar que as suas partes cabem dentro do hull; um ficheiro mal escrito daria um hull que não serve de teste rápido.

```python
def _covers(outline: tuple[Point, ...], point: Point) -> bool:
    """The point is inside the convex outline, or on an edge (closer than MIN_EDGE_LENGTH): its
    signed distance to every edge line has the same sign."""
    px, py = point
    count = len(outline)
    side_sign = 0
    for i in range(count):
        ax, ay = outline[i]
        bx, by = outline[(i + 1) % count]
        edge_x, edge_y = bx - ax, by - ay
        side = (edge_x * (py - ay) - edge_y * (px - ax)) / math.hypot(edge_x, edge_y)
        if abs(side) <= MIN_EDGE_LENGTH:
            continue
        sign = 1 if side > 0 else -1
        if side_sign and sign != side_sign:
            return False
        side_sign = sign
    return True
```

- Num polígono convexo, um ponto está dentro se ficar do mesmo lado de todas as arestas. Pensa numa sala quadrada: estar lá dentro é estar do lado de dentro das quatro paredes ao mesmo tempo.
- Para cada aresta, o produto vetorial da aresta com o vetor "canto → ponto", dividido pelo comprimento da aresta, é a distância do ponto à reta da aresta, com sinal (positivo de um lado, negativo do outro).
- Um ponto em cima de uma aresta (distância quase 0) não conta para nenhum lado: os cantos das partes do L ficam mesmo em cima do hull, e têm de ser aceites.
- Não importa o sentido em que os cantos foram escritos: só se exige que o sinal seja sempre o mesmo, qualquer que seja.

### `Compound`: uma forma côncava

**Problema:** o L é côncavo, e o SAT só funciona com convexos (P6 p.13). Tem de entrar na física como várias peças convexas, sem deixar de ser um corpo só.

```python
@dataclass(frozen=True, slots=True)
class Compound:
    """A concave shape, like the L: its convex parts (convex decomposition, P6 p.12) and their
    convex hull (P6 p.11). The collision tries the hull first, which is cheap: whatever misses
    the hull misses every part."""

    hull: Polygon
    parts: tuple[Polygon, ...]

    def __post_init__(self) -> None:
        if len(self.parts) < MIN_COMPOUND_PARTS:
            raise ValueError(
                f"a compound needs {MIN_COMPOUND_PARTS} parts, got {len(self.parts)}; one convex part is a Polygon"
            )
        if not all(_covers(self.hull.points, point) for part in self.parts for point in part.points):
            raise ValueError("every part must lie inside the hull")
```

- As **partes** são a **decomposição convexa** do L (P6 p.12): o L é a união de dois retângulos, cada um convexo, e o SAT trabalha com cada um. É como cortar uma peça de cartão em L em dois retângulos com uma tesoura.
- O **hull**, ou **invólucro convexo**, é a menor forma convexa que contém a peça toda (P6 p.11). Pensa num elástico esticado à volta do L: fica com a forma do L, mas com o "canto de dentro" tapado por uma reta.
- A colisão (`collision.md`) testa primeiro o hull. Se algo não toca o hull, não toca nenhuma parte, e acaba-se ali com um só teste. Se toca, testam-se as partes, que dão a resposta exata.
- É imutável e partilhável, como o `Polygon`: um corpo dá-lhe a posição e o ângulo, e todas as partes rodam e andam juntas.
- Valida duas coisas. Uma só parte é erro, porque então a forma é convexa e devia ser um `Polygon`. Um canto de uma parte fora do hull também é erro, porque o teste rápido deixaria escapar choques. O `all(... for ... for ...)` percorre todos os cantos de todas as partes ([bases: Funções](../../../bases.md#funções)).
- Quem calcula o hull e as partes a partir do contorno do L é a tarefa da peça em L. Aqui só se guarda o resultado, e qualquer um se pode escrever à mão, como nos testes.

### `Shape`

**Problema:** um corpo tem uma forma, e há três tipos de forma.

```python
Shape = Circle | Polygon | Compound
```

- Um corpo tem um círculo, um polígono convexo ou uma forma composta, e o verificador de tipos sabe que são só estes três. A narrow phase escolhe o teste pelo par de formas, e trata a forma composta pelas suas partes (`collision.md`).

### `Body`: o corpo

**Problema:** guardar tudo o que a física precisa de saber de uma peça, e recusar valores sem sentido logo ao criar.

```python
@dataclass(slots=True, eq=False)
class Body:
    """A rigid body. Mutable on purpose: the physics changes it in place every step instead of
    making a new one. eq=False makes two bodies with the same values still two bodies.
    `restitution` is how bouncy a hit is, from 0 to 1 (ADR 0012). `friction` is the speed the
    body loses each second while it slides, in world units per second per second. `z` is the
    height above the ground and `vz` the speed upwards (ballistics, ficha; ADR 0036): x and y are
    where the body's shadow is."""

    shape: Shape
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    angle: float = 0.0
    mass: float = 1.0
    is_static: bool = False
    restitution: float = MAX_RESTITUTION
    friction: float = 0.0
    z: float = 0.0
    vz: float = 0.0
```

- Ao contrário das formas e do estado, o corpo é **mutável**. A física muda-o a cada passo; criar um corpo novo por passo seria criar objetos em cada frame, que a regra do `CLAUDE.md` proíbe nos caminhos quentes. O `State` imutável faz-se a partir dos corpos, uma vez por tick.
- `slots=True`: menos memória e acesso mais rápido aos campos, que a física lê muitas vezes por passo.
- `eq=False` é importante. Por omissão, uma dataclass compara os valores, e dois discos parados no mesmo sítio seriam "iguais"; o `remove` do mundo podia tirar o errado. Com `eq=False`, compara-se a identidade: cada corpo é ele próprio.
- `x`, `y` são a posição; `vx`, `vy` a velocidade, em unidades do mundo por segundo; `angle` a rotação, em radianos.
- `mass` é a **massa**, o "peso" do corpo: quanto mais pesado, menos um choque lhe muda a velocidade (2.ª lei de Newton, P6 p.2).
- `is_static` marca as paredes e as barras, que não se mexem.
- `restitution` é a **restituição**: quanto o choque "devolve". Com uma bola de borracha que bate numa parede a 10, sai a quase 10 (restituição perto de 1). Com uma bola de barro, fica colada (restituição 0). Num choque entre dois corpos vale a menor das duas (ADR 0012). Fora dos slides.
- `friction` é o **atrito**: quanto o corpo trava enquanto desliza, em velocidade perdida por segundo. Com 50, um disco a 200 para em 4 segundos. No gelo é perto de 0; na terra da petanca é grande. É o atrito de Coulomb dos livros de física, uma travagem constante; os slides não o trazem (ADR 0012).
- `z` é a **altura** acima do chão e `vz` a **velocidade para cima**, para o voo em arco da Pinta e da petanca (balística, ficha; ADR 0036). O jogo é visto de cima, por isso o `x` e o `y` dizem onde está a **sombra**, o ponto do chão por baixo do corpo; o `z` diz a que altura o corpo vai sobre ela. Um corpo no chão tem `z` e `vz` a 0.
- A restituição, o atrito e a altura entraram depois dos outros campos e estão no fim, com valores por omissão que não mudam nada (choques perfeitos, sem atrito, no chão). Assim, o `Body(forma, x, y)` que o hóquei já usa continua a funcionar.

**Problema:** um corpo com massa 0 ou restituição 3 faria a física dar números absurdos; é melhor recusá-lo ao criar.

```python
    def __post_init__(self) -> None:
        if not self.mass > 0:
            raise ValueError(f"mass must be positive, got {self.mass}")
        if not MIN_RESTITUTION <= self.restitution <= MAX_RESTITUTION:
            raise ValueError(
                f"restitution must be in [{MIN_RESTITUTION}, {MAX_RESTITUTION}], got {self.restitution}"
            )
        if not (math.isfinite(self.friction) and self.friction >= 0):
            raise ValueError(f"friction must be finite and not negative, got {self.friction}")
        if not (math.isfinite(self.z) and self.z >= 0):
            raise ValueError(f"z must be finite and not negative, got {self.z}")
        if not math.isfinite(self.vz):
            raise ValueError(f"vz must be finite, got {self.vz}")
        if self.z == 0.0 and self.vz < 0.0:
            raise ValueError(f"a body on the ground cannot move down, got vz {self.vz}")
        if self.is_static and self.is_airborne:
            raise ValueError("a static body must stay on the ground")
```

- A massa tem de ser positiva: com 0, dividir por ela dava infinito.
- A restituição fica entre 0 e 1. Acima de 1, cada choque criava energia do nada e o disco acelerava sozinho. A comparação dupla também rejeita NaN.
- O atrito não pode ser negativo (empurrava em vez de travar) nem infinito. O `math.isfinite` rejeita infinito e NaN.
- A altura não pode ser negativa: o corpo estaria debaixo do chão. A velocidade vertical pode ter qualquer sinal (para cima ou para baixo), mas tem de ser finita.
- No chão, a velocidade vertical não pode ser para baixo: o corpo estaria a entrar no chão. Não contava como no ar e ficava com essa velocidade para sempre, sem nunca aterrar.
- Um corpo estático não voa. Uma parede no ar deixava de tocar nos outros (ver `is_airborne`), e o mundo nunca a move nem a deixa cair.

### `is_airborne`: está no ar?

**Problema:** o mundo tem de saber, em cada passo, que corpos estão no ar: a gravidade puxa-os, o chão não os trava e não tocam em nada.

```python
    @property
    def is_airborne(self) -> bool:
        """Above the ground, or leaving it. In the air gravity pulls the body, nothing touches
        it and the ground's friction does not slow it down (ADR 0036)."""
        return self.z > 0.0 or self.vz > 0.0
```

- Está no ar quem está acima do chão (`z > 0`) ou quem está a sair dele (`z` 0, mas `vz` para cima). É o caso da bola no instante do lançamento, ainda no chão, mas já a subir.
- Um corpo com `z` 0 e `vz` 0 está no chão: o hóquei inteiro, sempre.
- É uma `property`, como o `inverse_mass`: calcula-se dos dois campos em vez de se guardar num terceiro, que podia ficar a dizer outra coisa ([bases: ClassVar, classmethod, property](../../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)).

### `inverse_mass`: 1 a dividir pela massa

**Problema:** o choque usa sempre "1 ÷ massa", e as paredes têm de se portar como se fossem infinitamente pesadas, sem casos especiais.

```python
    @property
    def inverse_mass(self) -> float:
        """1 / mass, which is what an impulse needs (P6 p.2: a = F / m). A static body gives 0:
        no impulse moves it, as if its mass were infinite."""
        return 0.0 if self.is_static else 1.0 / self.mass
```

- É uma `property`: lê-se como um campo, `corpo.inverse_mass`, sem parênteses ([bases: ClassVar, classmethod, property](../../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)).
- Da 2.ª lei, F = m·a, sai a = F ÷ m = F × (1 ÷ m). Um empurrão muda a velocidade de um corpo na proporção de 1 ÷ massa.
- Uma parede tem `inverse_mass` 0: qualquer empurrão vezes 0 dá 0, e a parede não se mexe. A fórmula do choque (`world.md`) serve assim para bola contra bola e para bola contra parede, sem um `if` para cada caso.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Leis de Newton, massa | P6 p.2 | `Body.mass`, `inverse_mass`, `is_static` |
| Convexo e côncavo | P6 p.10 | `_is_strictly_convex`, `Polygon` |
| Convex hull | P6 p.11 | `Compound.hull`, o teste rápido |
| Decomposição convexa | P6 p.12 | `Compound.parts`, os `Polygon` convexos do L |
| SAT só em convexos | P6 p.13 | `Polygon` rejeita côncavos |
| Balística e gravidade | ficha | `Body.z`, `Body.vz`, `is_airborne` (o voo está no `world.md`) |

Fora dos slides: restituição e atrito de Coulomb (ADR 0012), o ponto dentro de um convexo pelos lados das arestas, dataclasses com `slots` e `eq=False`, o `atan2` e a soma das viragens, o caso do NaN, a sombra como posição no chão (ADR 0036).

## O que dizer na defesa

- "O `Body` é o corpo rígido da física: forma, posição, velocidade, massa, restituição e atrito. É mutável porque a física o atualiza no lugar a cada passo, sem criar objetos; o que os outros leem é o `State`, imutável."
- "A massa entra pela 2.ª lei de Newton: o choque usa o inverso da massa, e as paredes têm inverso 0, como uma massa infinita. Assim o mesmo impulso serve para bola contra bola e bola contra parede."
- "Os polígonos têm de ser convexos porque o SAT só é válido para convexos. O L é um `Compound`: as partes convexas da decomposição, para o teste exato, e o hull, para o teste rápido."

## Perguntas que o docente pode fazer

1. **Porque é que o `Polygon` rejeita formas côncavas?** O SAT só é válido para formas convexas (P6 p.13). As côncavas, como o L, decompõem-se em convexas (p.12).
2. **Como se sabe se um polígono é convexo?** Anda-se pelas arestas e vê-se para que lado se vira em cada canto, pelo sinal do produto vetorial. Convexo é virar sempre para o mesmo lado e dar uma volta só.
3. **Porque não basta ver o sinal?** Uma estrela vira sempre para o mesmo lado e não é convexa: dá duas voltas. A soma dos ângulos das viragens apanha-a.
4. **Porque é que o corpo é mutável e o estado não?** O corpo é o mundo a ser atualizado, e muda a cada passo sem criar objetos. O estado é a fotografia que os outros leem, e não pode mudar debaixo deles.
5. **Porque `eq=False`?** Para comparar corpos pela identidade. Dois corpos com os mesmos valores continuam a ser dois corpos, e o `remove` tira o que se pediu.
6. **Para que serve `inverse_mass`, e porque dá 0 nas paredes?** O impulso muda a velocidade em impulso × (1 ÷ massa). Uma parede com 0 nunca se mexe, como se fosse infinitamente pesada, e a fórmula não precisa de casos especiais.
7. **Porque é que a restituição não pode passar de 1?** Porque cada choque devolveria mais velocidade do que recebeu: criava energia, e o disco acelerava sozinho.
8. **Porque atrito constante e não um fator que multiplica a velocidade?** Com a travagem constante, o corpo para mesmo, num tempo finito; com o fator, a velocidade nunca chega a 0, e a petanca precisa de saber quando todas as bolas pararam (ADR 0012).
9. **O que é o `Compound`, e porque tem o hull?** Uma forma côncava guardada como partes convexas, porque o SAT só serve para convexos, mais o hull, a menor forma convexa à volta. O hull testa-se primeiro: o que não lhe toca não toca nenhuma parte.
10. **Porque é que o `Compound` recusa uma parte fora do hull?** Porque o teste rápido pelo hull deixaria escapar os choques com essa parte.
11. **Num jogo visto de cima, onde está a altura?** No `z`, à parte. O `x` e o `y` são a sombra no chão; o desenho põe a bola acima da sombra, conforme o `z`. Por isso a bola cai onde a sombra estiver quando o `z` chega a 0.
12. **Porque é que um corpo com `z` 0 e `vz` positivo conta como no ar?** Porque é a bola no instante do lançamento: ainda está no chão, mas já está a subir. Se contasse como no chão, o atrito travava-a e os choques apanhavam-na antes de sair.
