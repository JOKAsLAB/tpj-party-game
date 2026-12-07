# Paragem 9: física

**Em resumo:** os três minijogos usam o mesmo motor de física, na pasta `party/physics/`. Em cada tick, ele mexe as coisas e descobre o que bate em quê, em duas fases: primeiro deita fora depressa os pares que estão longe, depois confirma os que sobram com contas exatas. Esta paragem mostra essas duas fases, os dois algoritmos de colisão da matéria (SAT e GJK) e a peça em L, que tem um canto para dentro e por isso se parte em duas.

<a id="p9-passo"></a>
## 1. Os corpos e o passo

**Abrir:** `party/physics/world.py` (Ctrl+P, `physics/world`), linhas 65 a 89.

```python
    def step(self, dt: float) -> Sequence[Contact]:
        """One step: friction changes the velocity, then the velocity moves the body (semi-implicit
        Euler), then the hits are found and resolved. A fast circle moves only up to its time of
        impact, so it cannot pass through anything. A body in the air has no friction and touches
        nothing: gravity changes its height, and it moves only up to the moment it lands. Returns
        this step's contacts in a list that is reused on the next step: copy it to keep it."""
        if not (math.isfinite(dt) and dt > 0):
            raise ValueError(f"dt must be positive and finite, got {dt}")
        bodies = self._bodies
        self._landings.clear()
        for body in bodies:
            if not (body.is_static or body.is_airborne):
                _apply_friction(body, dt)
        self._find_impacts(dt)
        for body, time in zip(bodies, self._travel):
            if body.is_static:
                continue
            if body.is_airborne:
                time = self._fly(body, dt)
            body.x += body.vx * time
            body.y += body.vy * time
        self._find_contacts()
        for contact in self._contacts:
            _resolve(contact)
        return self._contacts
```

**Dizer:** «A física está toda na pasta `physics`, e os três minijogos usam-na. Cada coisa que se mexe, ou em que se bate, é um corpo: tem posição, velocidade, massa, quanto ressalta e uma forma, que é um círculo, um polígono ou uma peça partida em polígonos. O mundo guarda os corpos e, em cada tick, dá um passo: o atrito trava-os, eles andam, procuram-se os choques e cada choque resolve-se com um impulso. Os valores do mundo estão no topo deste ficheiro, nas linhas 11 a 13; os de cada corpo, como a massa e o ressalto, no topo do `simulation.py` de cada minijogo. O passo dura sempre 1/60 s, seja o PC rápido ou lento, e por isso os mesmos comandos dão sempre o mesmo resultado.»

**Perceber:**

- **Corpo** (`Body`, `physics/body.py`, linha 107): os dados de uma coisa física. Um corpo **estático** (`is_static`, linha 122) nunca se mexe: as paredes, os obstáculos, as pedras da petanca.
- **Euler semi-implícito:** primeiro muda a velocidade (o atrito, linhas 75 a 77), depois a posição anda com a velocidade nova (linhas 84 e 85). No Euler simples, a posição andava com a velocidade antiga. Não vem nos slides.
- **Impulso** (P6 p.2): num choque, os dois corpos levam o mesmo empurrão em sentidos contrários (3.ª lei de Newton), e o mais leve muda mais de velocidade (2.ª lei). A fórmula está no `_resolve` (linha 198) e não vem nos slides.
- **Restituição:** quanto um choque devolve da velocidade com que os corpos se aproximaram. Com 1, afastam-se tão depressa como chegaram; com 0, ficam juntos. Num choque conta a menor das duas (linha 209; ADR 0012): uma bola de borracha contra uma de barro não ressalta.
- **Deteção contínua** (P6 pp.17–18): um círculo que, num passo, anda mais de meio raio (`CONTINUOUS_TRAVEL`, linha 11) só avança até ao momento em que vai bater, o **time of impact** (`_find_impacts`, linha 112). Sem isto, um disco rápido podia atravessar uma barra fina entre dois ticks (ADR 0015).
- Um corpo no ar não choca com nada: a gravidade (`GRAVITY`, linha 12) muda-lhe a altura até ele aterrar (`_fly`, linha 91). São as bolas da Pinta e os lançamentos da petanca; a [paragem 6](06_pinta.md#p6-arco) explica o voo.
- O atrito tira à velocidade o mesmo em cada segundo, até parar (`_apply_friction`, linha 185; ADR 0012). Também não vem nos slides.

<a id="p9-grelha"></a>
## 2. A broad phase: a grelha

**Abrir:** `party/physics/broadphase.py` (Ctrl+P, `broadphase`), linhas 138 a 152; depois `world.py`, linha 13.

```python
        for key, column, row in zip(self._used, self._used_x, self._used_y):
            members = cells[key]
            size_here = len(members)
            for p in range(size_here - 1):
                i = members[p]
                i_min_x, i_min_y, i_max_x, i_max_y = min_x[i], min_y[i], max_x[i], max_y[i]
                for q in range(p + 1, size_here):
                    j = members[q]
                    if not (i_min_x <= max_x[j] and min_x[j] <= i_max_x
                            and i_min_y <= max_y[j] and min_y[j] <= i_max_y):
                        continue
                    if (math.floor(max(i_min_x, min_x[j]) / size) != column
                            or math.floor(max(i_min_y, min_y[j]) / size) != row):
                        continue  # this pair is kept in another cell
                    keys.append(i * count + j)  # members go in by index, so i < j
```

```python
CELL_SIZE: float = 64.0  # world units: a little over a paddle across; measured in tools/measure_broadphase.py
```

**Dizer:** «Testar todos os pares de corpos cresce com o quadrado do número de corpos: com mil, são meio milhão de pares. Por isso a física trabalha em duas fases (P6 pp.4–5). Esta é a primeira, a broad phase. Põe uma caixa à volta de cada forma e arruma as caixas numa grelha de quadrados iguais. Só se comparam as caixas que partilham uma célula, e só os pares cujas caixas se tocam passam à fase seguinte. O tamanho das células muda-se no `CELL_SIZE`, na linha 13 do `world.py`. São 64 unidades porque foi o tamanho mais rápido que medimos. Com mil bolas, a fase seguinte recebe 614 pares em vez de meio milhão, e o passo desce de 784 para 9 ms.»

**Perceber:**

- **AABB** (P6 pp.6–8): *axis-aligned bounding box*, a caixa mais pequena com os lados na horizontal e na vertical que contém a forma. Duas caixas tocam-se se se sobrepõem em x e em y: quatro comparações (linhas 146 e 147).
- **Grelha uniforme** (P6 pp.4–8): o espaço cortado em quadrados do mesmo tamanho. Cada caixa entra em todas as células que cobre. Com coisas pequenas e espalhadas, o custo cresce perto do número de corpos, O(n), e não do seu quadrado, O(n²).
- Um par que partilha várias células conta só numa: a do canto onde as duas caixas começam a sobrepor-se (linhas 149 a 151). Assim não é preciso guardar uma lista dos pares já vistos.
- Os pares saem pela ordem que um ciclo duplo por todos os pares daria (`keys.sort()`, linha 153). Por isso a grelha muda o custo e nunca o resultado: 10 partidas de hóquei dão os mesmos estados com ela e sem ela (ADR 0044).
- A deteção contínua também a usa. A caixa de cada corpo cresce o que ele pode andar no passo, por isso dois corpos que se podem encontrar nesse passo chegam sempre à fase seguinte (`_fill_grid`, `world.py`, linha 164).
- O tamanho da célula, com 500 bolas: 0,90 ms com 64, 0,99 ms com 128, 1,6 ms com 16 e com 256. Células pequenas põem as paredes compridas em centenas de células; células grandes juntam caixas que estão longe. As tabelas completas estão em [`p06_fisica.md`](../../p06_fisica.md#broad-phase-aabb-e-grelha-uniforme-pp48).
- O F3 do hóquei desenha as células ocupadas e as caixas (`hockey/debug.py`, linha 58).
- Ficaram de fora o *sweep and prune* (ordenar as caixas por x) e a *quadtree*, que servem melhor coisas de tamanhos muito diferentes (ADR 0044).

<a id="p9-sat"></a>
## 3. A narrow phase e o SAT

**Abrir:** `party/physics/collision.py` (Ctrl+P, `collision`), linhas 23 a 36; depois as linhas 173 a 188.

```python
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

```python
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

**Dizer:** «A segunda fase, a narrow phase, confirma cada par que a grelha deu: se as formas se sobrepõem, para que lado se empurram e quanto (P6 p.9). O `_shapes` escolhe o teste pelo par de formas: dois círculos, um círculo e um polígono, ou dois polígonos. Para juntar uma forma nova à física, junta-se aqui o seu caso. Dois polígonos convexos testam-se com o SAT. Projeta-se a sombra dos dois num eixo; se as sombras não se sobrepõem, as formas não se tocam. Basta experimentar as normais das arestas. Se nenhuma separa, a de menor sobreposição dá a direção e a profundidade do empurrão. Numa partida, porém, o SAT não corre. Todos os corpos que se mexem são círculos, e dois polígonos parados nunca se testam (ADR 0020). Contámos um minuto de cada minijogo, IA contra IA: zero vezes.»

**Perceber:**

- **Narrow phase** (P6 p.9): o teste exato, caro, que só corre nos pares que a broad phase deixou passar. Devolve a **normal** (a direção do empurrão, uma seta de comprimento 1) e a **profundidade** (quanto as formas estão uma dentro da outra).
- **Convexo** (P6 p.10): uma forma sem reentrâncias; o segmento entre dois pontos dela fica sempre lá dentro. Um círculo e um retângulo são convexos; o L não é.
- **SAT** (*Separating Axis Theorem*, P6 pp.13–15): dois convexos não se tocam se, e só se, há um eixo onde as sombras deles não se sobrepõem. Nos polígonos, os eixos a experimentar são as normais das arestas dos dois. O `_least_overlap` (linha 162) experimenta as de um; o `_polygon_polygon` (linha 142) chama-o para os dois.
- A **sombra** de um polígono num eixo vai do canto mais baixo ao mais alto, medidos com o produto escalar (`_project`, linha 191).
- Roda-se o eixo para o referencial do polígono (linhas 179 e 180), em vez de rodar todos os cantos para o mundo: uma rotação em vez de várias.
- Sai ao primeiro eixo que separa (linha 185). Como quase todos os pares que não se tocam acabam cedo, o caso comum é barato.
- Dois círculos tocam-se se a distância entre os centros for menor do que a soma dos raios (`_circle_circle`, linha 60).
- Porque não corre: os tacos do hóquei eram retângulos que rodavam e passaram a círculos (ADR 0020). O SAT ficou na física, com os seus testes, e volta a correr no dia em que uma coisa com cantos se mexer.

<a id="p9-gjk"></a>
## 4. O GJK

**Abrir:** `party/physics/gjk.py` (Ctrl+P, `gjk`), linhas 72 a 95.

```python
def gjk(support: Support) -> tuple[float, Point]:
    """GJK (Gilbert, Johnson and Keerthi; P6 p.16): the distance between two convex shapes A and B,
    given the support mapping of their Minkowski difference A - B (the point of A - B farthest along
    a direction, which is the farthest point of A along it minus the farthest of B against it).
    A and B are apart by the distance from the origin to A - B, and touch if A - B holds the
    origin. It keeps a simplex, one to three points of A - B, and moves it towards the origin: each
    time it asks for the support point along the direction to the origin, and keeps the points of
    the simplex nearest it. Returns the distance (0 when they touch or overlap) and the point of
    A - B nearest the origin, which is the closest point of A minus the closest of B."""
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
    return math.sqrt(vx * vx + vy * vy), (vx, vy)
```

**Dizer:** «O GJK mede a distância entre duas formas convexas (P6 p.16). Usamo-lo no teste mais comum do jogo, um círculo contra um polígono: o disco contra uma barra, uma bola contra uma pedra da petanca. Mede-se a distância do centro do círculo ao polígono, e, se for menor do que o raio, tocam-se. A ideia é a diferença de Minkowski: subtrair cada ponto de uma forma a cada ponto da outra. Se o resultado contém a origem, as formas sobrepõem-se; se não, a distância da origem ao resultado é a distância entre elas. O GJK nunca constrói essa diferença inteira. Pede só o ponto dela mais afastado numa direção e vai aproximando da origem um simplex, que em 2D tem no máximo três pontos. Não tem valores de jogo para afinar: as constantes do topo só dizem quando parar as contas. Num minuto de IA contra IA, o círculo contra polígono correu 626 vezes no hóquei e 2368 na petanca.»

**Perceber:**

- **Diferença de Minkowski** A − B: a forma feita de todos os pontos de A menos todos os pontos de B. Se A e B se tocam, há um ponto igual nas duas, e a diferença tem a origem, (0, 0).
- **Função de suporte:** o ponto de uma forma mais afastado numa direção. Num polígono, é o canto com o maior produto escalar (`polygon_support`, linha 15). Na diferença, é o mais afastado de A nessa direção menos o mais afastado de B na direção contrária.
- **Simplex:** em 2D, um ponto, um segmento ou um triângulo de pontos da diferença. Cada volta pede o ponto de suporte na direção da origem (linha 87). Se ele não está mais perto do que o atual, a resposta é esta (linha 88). Senão, junta-o e fica só com a parte do simplex mais perto da origem (`_reduce`, linha 91).
- No nosso teste, B é um ponto só, o centro do círculo (`gjk_point`, linha 98), por isso a diferença é o polígono deslocado.
- Com o centro dentro do polígono, o GJK diz só «distância 0», sem a profundidade. Aí, a normal e a profundidade vêm da aresta mais próxima (`_polygon_point`, `collision.py`, linha 98). A profundidade pelo GJK pedia outro algoritmo, o EPA, que não vem nos slides (ADR 0049).
- A deteção contínua também o usa, para medir a distância de um círculo rápido a cada corpo (`collision.py`, linha 267).
- Os números de cima contam também as previsões das IA, que correm a mesma física (contado a 7 dez, 60 s por minijogo).

<a id="p9-l"></a>
## 5. O L partido em convexas

**Abrir:** `party/minigames/hockey/obstacles.py` (Ctrl+P, `hockey/obstacles`), linhas 55 a 59; depois `party/physics/concave.py` (Ctrl+P, `concave`), linhas 40 a 56.

```python
def _kind(name: str, fields: dict[str, Any]) -> ObstacleType:
    """One kind: a convex outline is a Polygon, a concave one a Compound of hull and parts."""
    outline = tuple((float(x), float(y)) for x, y in field(fields, "outline"))
    parts = convex_parts(outline)
    shape: Polygon | Compound = Polygon(parts[0]) if len(parts) == 1 else make_compound(outline)
```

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

**Dizer:** «O L do hóquei é côncavo: tem um canto para dentro. O SAT e o GJK só servem para formas convexas, por isso o L parte-se em duas convexas quando o jogo arranca. Cada tipo do `obstacles.json` passa pelo `convex_parts`. Se sai uma parte só, é um polígono; se saem várias, é um `Compound`, com o invólucro convexo e as partes. Para fazer outra peça côncava não se mexe no código: escreve-se o contorno no JSON, e ela parte-se sozinha. Num choque, testa-se primeiro o invólucro, que é rápido, e só se ele tocar se testam as partes, uma a uma. Num minuto de hóquei, IA contra IA, o L chegou à narrow phase 108 vezes.»

**Perceber:**

- **Côncavo** (P6 p.10): uma forma com uma reentrância. No L, o segmento entre a ponta de cima e a ponta do pé passa por fora da peça.
- **Invólucro convexo** (*convex hull*, P6 p.11): a forma de um elástico esticado à volta da peça. O do L tapa o canto de dentro com uma aresta inclinada. Calcula-se com o Quickhull (`convex_hull`, `concave.py`, linha 10).
- **Decomposição convexa** (P6 p.12): enquanto uma parte tem um canto para dentro, corta-se a partir dele, a direito pela aresta que lá chega, até bater no contorno (linhas 49 a 55). Cada corte tira um canto para dentro; o L tem um e dá dois retângulos.
- O teste do L tem duas fases, como a física toda: o invólucro deita fora depressa, as partes confirmam. Das partes que tocam, a mais funda dá a normal e a profundidade (`_compound`, `collision.py`, linha 39).
- Tudo isto corre uma vez, quando o jogo carrega o JSON, e nunca a cada tick.
- Um contorno que se cruza a si próprio dá erro logo ao arrancar (`_check_simple`, linha 46), em vez de um choque estranho a meio da partida.
- O F3 do hóquei mostra o invólucro e o corte do L.

## Experimenta

Cada mudança faz-se, corre-se o jogo, joga-se o hóquei contra a IA com o F3 ligado e desfaz-se, como na paragem 1.

1. **Células maiores.** Em `world.py`, linha 13: `CELL_SIZE: float = 128.0`. Com o F3, as células desenhadas têm o dobro do lado. O jogo é igual, porque a grelha dá os mesmos pares; só muda o custo, um pouco acima do de 64 (secção 2). Todos os testes passam.
2. **Uma célula só.** Linha 13: `CELL_SIZE: float = 10000.0`. A arena inteira cabe numa célula, e a grelha compara todos os pares, como se não existisse. O jogo continua igual, mais uma prova de que a broad phase só poupa trabalho. Falha 1 teste, com um erro: com o F3, procura a linha da célula à volta do taco, que agora fica na borda de cima da janela, e espreita os píxeis à volta, saindo da imagem.
3. **Um U em vez do L.** Em `obstacles.json`, linha 4, troca o contorno por `[[0, 0], [20, 0], [20, 100], [60, 100], [60, 0], [80, 0], [80, 120], [0, 120]]`. A peça fica em U, de boca para cima, e parte-se em três retângulos sem se mudar código. A boca tem 40 de largura, e o disco, 24: cabe lá dentro. Falha 1 teste, que procura com o F3 a aresta inclinada do invólucro do L. O invólucro do U é um retângulo e não a tem.
4. **Sem deteção contínua.** Em `world.py`, linha 11: `CONTINUOUS_TRAVEL: float = math.inf`. Nenhum círculo conta como rápido, e só fica o teste no fim de cada passo. Contra as paredes, com 100 de grossura, nada muda. Uma barra tem 16: um disco que acabe um tick com o centro para lá do meio dela é empurrado para o outro lado, e atravessa-a. Falham 4 testes, que disparam bolas a 6000 unidades por segundo, 100 por tick. Num, a bola atravessa uma parede fina; noutro, uma parede a dez células; no terceiro, duas bolas que vêm de frente já não param no ponto de choque; e o quarto confirma que a bola parada no time of impact acaba o passo encostada, o que deixou de acontecer.
5. **O ressalto do mais vivo.** Em `world.py`, linha 209, troca `min` por `max`. O disco (0,9) passa a ressaltar nas paredes e nos tacos (1,0) sem perder velocidade, e nas barras (0,6) com 0,9. Na petanca, as bolas (0,6) ressaltam mais nas pedras (0,4). Falham 2 testes. Um confirma a regra da menor restituição. O outro é da IA do hóquei: calcula à mão onde um remate chega depois de ressaltar na parede de cima, com o 0,9 do disco. A IA corre a física, que agora dá 1,0, e espera o disco noutro sítio. A IA continua certa; é a conta do teste que tem a regra antiga.

## Perguntas

<a id="p9-fisica-pergunta"></a>
**★ 1. Onde está a física, e o que acontece num passo?**

<details><summary>Resposta</summary>

Na pasta `party/physics/`, partilhada pelos três minijogos. O `PhysicsWorld.step` (`world.py`, linha 65) faz, por esta ordem: o atrito trava os corpos no chão, a deteção contínua vê até onde cada círculo rápido pode andar, os corpos andam (os que estão no ar voam com a gravidade), a broad phase dá os pares cujas caixas se tocam, a narrow phase confirma-os e cada choque resolve-se com um impulso. O passo é sempre de 1/60 s.

</details>

<a id="p9-grelha-pergunta"></a>
**★ 2. O que é a broad phase? Porquê uma grelha?**

<details><summary>Resposta</summary>

É a fase que deita fora, depressa, os pares de corpos que não podem estar a tocar-se (P6 pp.4–8). Cada forma ganha uma caixa alinhada com os eixos (AABB), e as caixas arrumam-se numa grelha de células de 64 unidades (`CELL_SIZE`, `world.py`, linha 13). Só se comparam as caixas da mesma célula. Medimos com bolas numa arena: com mil, testar todos os pares levava 784 ms por passo, e a grelha 9 ms, com 614 pares em vez de meio milhão. Escolhemos a grelha e não o *sweep and prune* nem a *quadtree* porque é a dos slides e serve coisas de tamanho parecido e espalhadas (ADR 0044).

</details>

<a id="p9-sat-pergunta"></a>
**★ 3. O que é o SAT, e onde é que o usam?**

<details><summary>Resposta</summary>

É o teorema do eixo separador (P6 pp.13–15): dois polígonos convexos não se tocam se houver um eixo onde as sombras deles não se sobrepõem, e basta experimentar as normais das arestas. Se nenhuma separa, a de menor sobreposição dá a normal e a profundidade do empurrão (`_least_overlap`, `collision.py`, linha 162). Está na física para os pares de polígonos, mas numa partida não corre: todos os corpos que se mexem são círculos, e dois polígonos parados nunca se testam. Contámos um minuto de cada minijogo, IA contra IA: zero vezes. Corria quando os tacos eram retângulos que rodavam (ADR 0020).

</details>

<a id="p9-gjk-pergunta"></a>
**★ 4. O que é o GJK? Porque têm o GJK e o SAT?**

<details><summary>Resposta</summary>

O GJK (P6 p.16) dá a distância entre duas formas convexas. Trabalha com a diferença de Minkowski, A − B: se ela contém a origem, as formas tocam-se; se não, a distância da origem a ela é a distância entre as formas. Nunca a constrói: pede só o ponto mais afastado numa direção (a função de suporte) e aproxima da origem um simplex, que em 2D é no máximo um triângulo (`gjk.py`, linha 72). Usamo-lo no círculo contra polígono, o teste mais comum (626 vezes num minuto de hóquei, 2368 na petanca). O SAT ficou nos pares de polígonos porque dá logo a normal e a profundidade, que o impulso precisa; o GJK, com as formas sobrepostas, só diz que se tocam. Medimos com os nossos polígonos: o SAT leva 4,5 µs e o GJK 9,5 µs (ADR 0049).

</details>

<a id="p9-l-pergunta"></a>
**★ 5. Como é que o disco choca com o L, se o L é côncavo?**

<details><summary>Resposta</summary>

O SAT e o GJK só servem para convexos, por isso o L parte-se em dois retângulos quando o jogo arranca (`convex_parts`, `concave.py`, linha 40; P6 p.12). Corta-se a partir do canto de dentro, a direito pela aresta que lá chega. A peça fica um `Compound`: o invólucro convexo (P6 p.11, calculado com o Quickhull) e as partes. Num choque, testa-se primeiro o invólucro, que é rápido; só se ele tocar se testam as partes, e a mais funda dá o empurrão (`_compound`, `collision.py`, linha 39). O contorno vem do `obstacles.json`, por isso uma peça côncava nova não pede código.

</details>

**6. Como é que o disco não atravessa as barras?**

<details><summary>Resposta</summary>

Com a deteção contínua (P6 pp.17–18; ADR 0015). Um círculo que anda mais de meio raio num passo (`CONTINUOUS_TRAVEL`, `world.py`, linha 11) só avança até ao primeiro momento em que vai bater em alguma coisa, o time of impact. Esse momento encontra-se por avanço conservador, que não vem nos slides (a P6 p.18 só define o time of impact): anda-se a distância a dividir pela velocidade, repetidamente, até a distância ser quase zero. Sem isto, um disco rápido podia acabar um tick do outro lado de uma barra. As paredes têm 100 de grossura pela mesma razão.

</details>

**7. O que acontece quando dois corpos chocam?**

<details><summary>Resposta</summary>

A narrow phase dá a normal e a profundidade. O `_resolve` (`world.py`, linha 198) dá aos dois o mesmo impulso, em sentidos contrários, ao longo da normal (3.ª lei de Newton), e cada um muda de velocidade na razão inversa da massa (2.ª lei): o taco, com massa 10, quase não sente o disco, com massa 1. A restituição é a menor das duas (linha 209). Depois, a sobreposição desfaz-se na mesma proporção. O momento linear conserva-se, e os testes confirmam-no.

</details>

**8. Se o hóquei tem 15 corpos, para que serve a grelha?**

<details><summary>Resposta</summary>

No hóquei, não poupa nada: o tick passou de cerca de 160 para 263 µs com ela, 1,6% do frame, porque as paredes compridas enchem muitas células. Ficou porque a broad phase é matéria da P6 e porque, a partir de algumas dezenas de corpos, ganha muito (de 784 para 9 ms com mil bolas). Como os pares saem pela mesma ordem, o jogo dá exatamente os mesmos estados com e sem ela. Os números estão no `p06_fisica.md` e no ADR 0044.

</details>

**9. Porque é que o passo da física é fixo?**

<details><summary>Resposta</summary>

Para os mesmos comandos darem sempre o mesmo resultado, em qualquer PC (Game Loop, P4 p.24). Com um passo do tamanho do frame, um PC lento dava passos maiores, e um disco podia saltar uma parede. As IA do hóquei e da petanca preveem o futuro correndo a mesma física à frente, e isso só bate certo com passos sempre iguais. A [paragem 3](03_tick.md#p3-passo-fixo) mostra como o ciclo junta os ticks.

</details>

**10. Porque é que os tacos são redondos?**

<details><summary>Resposta</summary>

Eram retângulos que rodavam com Q e E. Rodar era mais uma coisa a controlar com o teclado, e o taco de pé não chegava a um disco parado ao centro (ADR 0020). Redondos, como no hóquei de mesa, o disco sai sempre na direção de centro a centro. Desapareceu também um erro: o taco a rodar entalava o disco contra a parede. O custo é que o SAT deixou de correr numa partida.

</details>

**11. Onde se muda a gravidade?**

<details><summary>Resposta</summary>

No `GRAVITY`, `world.py`, linha 12: 980 unidades por segundo ao quadrado, o g da Terra se uma unidade fosse um centímetro. Usam-na a Pinta (as bolas e as gotas) e a petanca (o lançamento); o hóquei não, porque nada voa. Os tempos de voo calculam-se a partir dela quando o jogo arranca, por isso mudam sozinhos. Mas a rede neuronal da petanca aprendeu com a gravidade de agora e teria de ser treinada outra vez ([paragem 7](07_petanca.md)).

</details>

**12. Porque é que o L é um corpo só, e não dois retângulos?**

<details><summary>Resposta</summary>

Com dois corpos, o invólucro não tinha onde viver, e o L deixava de ser uma peça: o JSON, o desenho e a IA teriam de saber que são dois. Com um `Compound`, o resto do jogo vê um obstáculo, e só a narrow phase sabe que tem partes (ADR 0014).

</details>

**13. Como sabem que a física está certa?**

<details><summary>Resposta</summary>

Pelos testes, em `tests/`. Confirmam que o momento linear se conserva com qualquer massa e restituição, que a energia se conserva com restituição 1 e que bolas iguais trocam de velocidade num choque de frente. O GJK foi comparado com o teste antigo e com o SAT em 1000 casos ao calhas cada, com semente. A grelha dá os mesmos pares que testar todos. E há testes que disparam bolas a 100 unidades por tick contra paredes finas, para provar que não as atravessam.

</details>

**14. O pygame tem funções de colisão. Porque não as usam?**

<details><summary>Resposta</summary>

O pygame testa colisões sobretudo com retângulos (PyGame 101 p.12): o `collidepoint` vê se um ponto está dentro de um, o `colliderect` se dois se sobrepõem, o `spritecollide` que sprites de um grupo tocam num sprite. Um `Rect` é uma AABB, uma caixa alinhada com os eixos. Também tem testes com círculos e com máscaras de píxeis (`collide_circle`, `collide_mask`), mas todos só respondem sim ou não, ou dão um ponto. Não os usamos por três razões. As colisões são a matéria da P6, e no exercício da aula 5 o docente pediu-as sem as do pygame. A resposta física precisa do que esses testes não dão: a normal e a profundidade, para o impulso, e o tempo do impacto, para a deteção contínua (`collision.py`). E a física corre sem pygame, para se testar sozinha e para a IA a poder correr à frente.

</details>
