# `tests/test_physics_collision.py`

**Em resumo:** estes testes põem peças em sítios escolhidos de propósito (uma moeda encostada a uma face, a um canto, já dentro de um quadrado; dois quadrados rodados quase a tocar) e confirmam que a narrow phase responde certo: se se tocam, em que direção os separar e quanto. Os últimos atiram um círculo rápido contra outras peças e confirmam em que instante ele toca (o time of impact). Os valores esperados fazem-se à mão, com geometria simples.

Os testes de `party/physics/collision.py`. Comando: `python -m unittest tests.test_physics_collision`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 26 testes: 7 no `CirclePolygonTest` (círculo contra polígono), 5 no `PolygonPolygonTest` (SAT), 6 no `CompoundTest` (a peça em L) e 8 no `TimeOfImpactTest` (deteção contínua). O círculo contra círculo já está testado no mundo (`test_physics_api.md`).

## O código, bloco a bloco

### Constantes e auxiliares

**Problema:** todos os testes usam o mesmo círculo e o mesmo quadrado, rodado ou não; com nomes, os números esperados leem-se como geometria.

```python
RADIUS: float = 1.0
HALF: float = 1.0  # half the side of the test square
SQUARE: Polygon = Polygon(((-HALF, -HALF), (HALF, -HALF), (HALF, HALF), (-HALF, HALF)))
SQUARE_OTHER_WAY: Polygon = Polygon(tuple(reversed(SQUARE.points)))
DIAMOND_ANGLE: float = math.pi / 4  # the square turned so that its corners point along the axes
SQRT_HALF: float = math.sqrt(0.5)
L_PIECE: Compound = Compound(  # an upright bar 1 wide and 3 tall, with a foot 2 long to its right
    hull=Polygon(((0.0, 0.0), (3.0, 0.0), (3.0, 1.0), (1.0, 3.0), (0.0, 3.0))),
    parts=(
        Polygon(((0.0, 0.0), (1.0, 0.0), (1.0, 3.0), (0.0, 3.0))),
        Polygon(((1.0, 0.0), (3.0, 0.0), (3.0, 1.0), (1.0, 1.0))),
    ),
)
SMALL_RADIUS: float = 0.2
FAST: float = 100.0  # world units per second
STEP: float = 0.1  # seconds: long enough for the fast circle to cross 10 units
THIN: float = 0.5  # a wall thinner than the fast circle moves in a step


def _circle(x: float, y: float) -> Body:
    return Body(Circle(RADIUS), x, y)


def _square(x: float, y: float, angle: float = 0.0, shape: Polygon = SQUARE) -> Body:
    return Body(shape, x, y, angle=angle)
```

- Um círculo de raio 1 e um quadrado de lado 2, centrado no corpo.
- `SQUARE_OTHER_WAY` tem os mesmos cantos pela ordem inversa. O `Polygon` aceita os dois sentidos, e a normal "para fora" depende do sentido (`_winding`, em `collision.md`), por isso há testes com os dois.
- Rodado 45° (`DIAMOND_ANGLE`), o quadrado fica um losango, com os cantos sobre os eixos, a √2 do centro.
- `SQRT_HALF` (≈ 0,707) é a componente de uma seta diagonal de comprimento 1: (0,707; 0,707).
- `L_PIECE` é um L escrito à mão: uma barra em pé (de x 0 a 1, y 0 a 3) e um pé para a direita (x 1 a 3, y 0 a 1). O hull é o pentágono que tapa o canto de dentro com a reta de (3, 1) a (1, 3). `SMALL_RADIUS` é o raio de um disco pequeno, que cabe nesse canto.
- `FAST`, `STEP` e `THIN` são dos testes do time of impact: um círculo a 100 por segundo, num passo de 0,1 s, anda 10, muito mais do que a espessura de uma parede de 0,5.

### `HitTestCase`: comparar um resultado

**Problema:** cada teste compara três números (normal x, normal y, profundidade), e um resultado `None` tem de dar uma mensagem clara, não um erro estranho.

```python
class HitTestCase(unittest.TestCase):
    def assertHit(self, hit: Hit | None, normal_x: float, normal_y: float, depth: float) -> None:
        if hit is None:
            self.fail("expected the bodies to overlap")
        self.assertAlmostEqual(hit[0], normal_x)
        self.assertAlmostEqual(hit[1], normal_y)
        self.assertAlmostEqual(hit[2], depth)
```

- As duas classes de testes herdam esta, para partilhar o `assertHit` ([bases: Herança e classes abstratas](../../bases.md#herança-e-classes-abstratas)). Não tem testes próprios.
- O `self.fail` para o teste com a mensagem; depois dele, o verificador de tipos sabe que `hit` não é `None`.
- `assertAlmostEqual`, porque há senos, cossenos e raízes pelo meio.

### Círculo contra polígono

**Problema:** confirmar os três casos do teste (face, canto, centro dentro), a convenção da normal, a rotação e a fronteira do "só encostado".

```python
    def test_circle_against_a_face_is_pushed_straight_out(self) -> None:
        self.assertHit(collide(_square(0.0, 0.0), _circle(1.5, 0.0)), 1.0, 0.0, 0.5)

    def test_the_normal_goes_from_the_first_body_to_the_second(self) -> None:
        self.assertHit(collide(_circle(1.5, 0.0), _square(0.0, 0.0)), -1.0, 0.0, 0.5)

    def test_circle_against_a_corner_is_pushed_away_from_the_corner(self) -> None:
        hit = collide(_square(0.0, 0.0), _circle(1.5, 1.5))
        self.assertHit(hit, SQRT_HALF, SQRT_HALF, RADIUS - math.hypot(0.5, 0.5))

    def test_circle_near_a_corner_but_not_touching_it_misses(self) -> None:
        self.assertIsNone(collide(_square(0.0, 0.0), _circle(1.8, 1.8)))
```

- **Face:** a face direita do quadrado está em x = 1 e o centro do círculo em x = 1,5. O ponto mais perto é (1, 0), a 0,5; a sobreposição é 1 − 0,5 = 0,5, e a normal aponta a direito para fora, (1, 0).
- **Ordem trocada:** o mesmo par com o círculo primeiro. A normal vira, (−1, 0), porque vai sempre do primeiro corpo para o segundo; a profundidade fica.
- **Canto:** o centro em (1,5; 1,5) fica na diagonal do canto (1, 1). A normal sai do canto na diagonal, e a sobreposição é o raio menos a distância ao canto, √(0,5² + 0,5²) ≈ 0,707.
- **Quase no canto:** em (1,8; 1,8), a distância ao canto é ≈ 1,13, mais do que o raio. Não há choque, embora o quadrado à volta do círculo (de 0,8 a 2,8) se sobreponha ao quadrado. Um teste só com caixas diria que sim; este teste mostra que o canto é tratado como redondo.

**Problema:** um círculo só encostado ou afastado não pode contar como choque, um centro que já está dentro do polígono tem de sair pela face mais perto, e um polígono rodado tem de ser tratado rodado.

```python
    def test_circle_that_only_touches_or_is_apart_misses(self) -> None:
        for x in (HALF + RADIUS, HALF + RADIUS + 1.0):
            with self.subTest(x=x):
                self.assertIsNone(collide(_square(0.0, 0.0), _circle(x, 0.0)))

    def test_centre_inside_is_pushed_out_through_the_nearest_face(self) -> None:
        for shape in (SQUARE, SQUARE_OTHER_WAY):
            with self.subTest(points=shape.points):
                hit = collide(_square(0.0, 0.0, shape=shape), _circle(0.6, 0.0))
                self.assertHit(hit, 1.0, 0.0, RADIUS + HALF - 0.6)

    def test_the_polygon_turns_with_its_body(self) -> None:
        corner = HALF * math.sqrt(2)  # a diamond's corner, on the x axis
        hit = collide(_square(0.0, 0.0, DIAMOND_ANGLE), _circle(2.2, 0.0))
        self.assertHit(hit, 1.0, 0.0, RADIUS - (2.2 - corner))
```

- **Encostado ou longe:** à distância exata de um raio da face, ou mais, não há choque.
- **Centro dentro:** em (0,6; 0), dentro do quadrado. A face mais perto é a direita, a 0,4; o círculo sai por ela, e a profundidade é o raio mais essa distância, 1,4. Testa-se com os cantos nos dois sentidos: com o sentido mal tratado, a normal sairia para dentro, (−1, 0).
- **Rotação:** o losango tem um canto em (√2, 0) ≈ (1,414; 0). O círculo em (2,2; 0) está a 0,786 desse canto e sobrepõe-se 0,214, com a normal ao longo do eixo x. Sem rodar o centro para o referencial do polígono, o teste via um quadrado direito, com a face em x = 1, e não havia choque.

### O SAT

**Problema:** confirmar que o SAT encontra o eixo de menor sobreposição, que deteta folgas que as caixas não veem, que funciona com peças rodadas e que a normal aponta de `a` para `b`.

```python
    def test_overlapping_squares_part_along_the_axis_of_least_overlap(self) -> None:
        self.assertHit(collide(_square(0.0, 0.0), _square(1.5, 0.2)), 1.0, 0.0, 0.5)

    def test_squares_apart_on_one_axis_miss(self) -> None:
        self.assertIsNone(collide(_square(0.0, 0.0), _square(2.5, 0.0)))

    def test_a_diagonal_gap_is_found_even_when_the_boxes_around_them_overlap(self) -> None:
        self.assertIsNone(collide(_square(0.0, 0.0, DIAMOND_ANGLE), _square(1.9, 1.9)))
```

- **Menor sobreposição:** o segundo quadrado está deslocado (1,5; 0,2). Em x sobrepõem-se 0,5, em y 1,8. O mais curto é separá-los em x: normal (1, 0), profundidade 0,5. É o exemplo do `p06_fisica.md`.
- **Separados:** a 2,5 de distância em x, há folga nesse eixo.
- **Folga na diagonal:** o losango e um quadrado direito em (1,9; 1,9). As caixas à volta dos dois sobrepõem-se (o losango vai até 1,414 em x e y; o quadrado começa em 0,9). Mas o canto do quadrado, (0,9; 0,9), está para lá da face do losango: no eixo diagonal, a sombra do quadrado começa em 1,27 e a do losango acaba em 1. O SAT encontra essa folga numa das normais do losango. É o caso que mostra porque o SAT testa os eixos de **ambos** os polígonos.

**Problema:** quando um canto entra numa face rodada a normal tem de ser a dessa face, e tem de apontar sempre do primeiro corpo para o segundo, seja qual for a ordem dos dois.

```python
    def test_a_corner_into_a_turned_face_parts_along_that_face_normal(self) -> None:
        corner_along_normal = (0.4 + 0.4) * SQRT_HALF  # the square's nearest corner is (0.4, 0.4)
        hit = collide(_square(0.0, 0.0, DIAMOND_ANGLE), _square(1.4, 1.4))
        self.assertHit(hit, SQRT_HALF, SQRT_HALF, HALF - corner_along_normal)

    def test_swapping_the_bodies_flips_the_normal_and_keeps_the_depth(self) -> None:
        a = _square(0.0, 0.0, 0.3)
        b = _square(1.2, 0.9, -0.7, SQUARE_OTHER_WAY)
        forward = collide(a, b)
        if forward is None:
            self.fail("expected the bodies to overlap")
        self.assertHit(collide(b, a), -forward[0], -forward[1], forward[2])
        self.assertGreater((b.x - a.x) * forward[0] + (b.y - a.y) * forward[1], 0.0)
```

- **Canto contra face rodada:** o mesmo quadrado mais perto, em (1,4; 1,4). O canto (0,4; 0,4) entra pela face do losango. No eixo dessa face, a sombra do canto está a (0,4 + 0,4) × 0,707 ≈ 0,566 do centro, e a face do losango a 1 (metade do lado): sobreposição 0,434. Nos outros eixos a sobreposição é maior, por isso a normal é a da face, na diagonal.
- **Ordem trocada:** dois quadrados rodados por ângulos diferentes, um com os cantos ao contrário. Trocar a ordem tem de virar a normal e manter a profundidade. A última linha confirma que a normal aponta mesmo de `a` para `b`: o produto escalar com o vetor de `a` para `b` é positivo.

### A peça em L

**Problema:** confirmar que uma peça côncava se testa pelas partes, que o hull é só o teste rápido, e que as partes andam e rodam com o corpo.

```python
class CompoundTest(HitTestCase):
    def test_a_circle_inside_the_hull_but_in_the_notch_misses(self) -> None:
        notch = Body(Circle(SMALL_RADIUS), 1.9, 1.9)  # above the foot, right of the bar, under the hull
        self.assertIsNone(collide(Body(L_PIECE, 0.0, 0.0), notch))

    def test_a_circle_on_one_part_is_pushed_out_of_that_part(self) -> None:
        on_the_foot = Body(Circle(SMALL_RADIUS), 2.0, 1.15)
        self.assertHit(collide(Body(L_PIECE, 0.0, 0.0), on_the_foot), 0.0, 1.0, SMALL_RADIUS - 0.15)

    def test_in_the_inner_corner_the_deepest_part_decides(self) -> None:
        corner = Body(Circle(SMALL_RADIUS), 1.12, 1.1)  # 0.12 from the bar, 0.1 above the foot
        self.assertHit(collide(Body(L_PIECE, 0.0, 0.0), corner), 0.0, 1.0, SMALL_RADIUS - 0.1)
```

- **No canto de dentro, sem tocar:** o disco em (1,9; 1,9) está dentro do hull (1,9 + 1,9 = 3,8, abaixo da reta x + y = 4) mas a 0,9 da barra e a 0,9 do pé. O hull toca, as partes não: a resposta é "não se tocam". É o teste que mostra que o hull é só um filtro e que a resposta exata vem das partes.
- **Em cima do pé:** a 0,15 da face de cima do pé, sobrepõe-se 0,05, com a normal para cima.
- **No canto de dentro, a tocar as duas partes:** a 0,12 da barra (sobreposição 0,08) e a 0,1 do pé (sobreposição 0,1). Fica o pé, a mais funda, com a normal para cima.

**Problema:** um disco longe do hull tem de falhar logo, sem se testar nenhuma parte, e as partes têm de andar e rodar com o corpo e dar a normal certa a um polígono por cima do pé, nas duas ordens.

```python
    def test_a_circle_far_from_the_hull_misses(self) -> None:
        self.assertIsNone(collide(Body(L_PIECE, 0.0, 0.0), Body(Circle(SMALL_RADIUS), 5.0, 5.0)))

    def test_the_parts_move_and_turn_with_the_body(self) -> None:
        turned = Body(L_PIECE, 10.0, 0.0, angle=math.pi / 2)  # the foot now points up, along y
        above_the_foot_end = Body(Circle(SMALL_RADIUS), 9.5, 3.15)
        self.assertHit(collide(turned, above_the_foot_end), 0.0, 1.0, SMALL_RADIUS - 0.15)

    def test_a_polygon_on_the_foot_and_the_order_flips_the_normal(self) -> None:
        box = _square(2.0, 1.4)  # its bottom face is at y = 0.4, 0.6 into the foot
        piece = Body(L_PIECE, 0.0, 0.0)
        self.assertHit(collide(piece, box), 0.0, 1.0, 0.6)
        self.assertHit(collide(box, piece), 0.0, -1.0, 0.6)
```

- **Longe:** o hull não toca, e nenhuma parte se chega a testar.
- **Rodado e deslocado:** o L em (10, 0), rodado um quarto de volta. O pé passa a apontar para cima: ocupa x de 9 a 10 e y de 1 a 3. O disco a 0,15 acima da ponta do pé sobrepõe-se 0,05, com a normal para cima. As partes andam e rodam com o corpo, sem se criar nenhum corpo por parte.
- **Contra um polígono:** um quadrado de lado 2 com a face de baixo 0,6 dentro do pé. É o SAT contra a parte. Com a ordem trocada, a normal vira e a profundidade fica.

### O time of impact

**Problema:** confirmar que a deteção contínua encontra o instante certo do choque, também contra uma parede fina, uma peça a mexer-se e o L, e que não inventa choques.

```python
class TimeOfImpactTest(unittest.TestCase):
    def assertImpact(self, impact: float | None, gap: float, speed: float) -> None:
        """The circle meets the other body when it has closed `gap` and gone the skin into it."""
        if impact is None:
            self.fail("expected the bodies to meet in this step")
        self.assertAlmostEqual(impact, (gap + CONTACT_SKIN) / speed, delta=TOI_TOLERANCE / speed)
```

- O instante esperado é (folga + pele) ÷ velocidade: o tempo de fechar a folga e entrar a pele no outro corpo. A tolerância é a da procura, também a dividir pela velocidade, porque está em distância e o resultado em tempo.
- **A primeira versão desta fórmula tinha "folga − pele"**, com o mesmo engano que o código. Os testes passavam os dois juntos. Foi o teste do mundo, que verifica o contacto no fim do passo, que mostrou que ambos estavam mal (`test_physics_api.md`). Um teste que copia a conta do código não a confirma.

**Problema:** o instante do choque tem de dar certo contra um círculo parado, uma parede mais fina do que o passo, um alvo que também se mexe e uma peça côncava.

```python
    def test_a_circle_meets_a_still_circle_when_the_gap_closes(self) -> None:
        moving = Body(Circle(RADIUS), 0.0, 0.0, vx=FAST)
        still = Body(Circle(RADIUS), 10.0, 0.0)
        self.assertImpact(time_of_impact(moving, RADIUS, still, STEP), 10.0 - 2 * RADIUS, FAST)

    def test_a_thin_wall_is_met_before_the_circle_jumps_it(self) -> None:
        moving = Body(Circle(RADIUS), 0.0, 0.0, vx=FAST)
        wall = Body(Polygon(((-THIN / 2, -5.0), (THIN / 2, -5.0), (THIN / 2, 5.0), (-THIN / 2, 5.0))), 5.0, 0.0)
        self.assertImpact(time_of_impact(moving, RADIUS, wall, STEP), 5.0 - THIN / 2 - RADIUS, FAST)

    def test_the_speed_that_counts_is_the_relative_one(self) -> None:
        moving = Body(Circle(RADIUS), 0.0, 0.0, vx=FAST / 2)
        oncoming = Body(Circle(RADIUS), 10.0, 0.0, vx=-FAST / 2)
        self.assertImpact(time_of_impact(moving, RADIUS, oncoming, STEP), 10.0 - 2 * RADIUS, FAST)

    def test_a_concave_piece_is_met_at_its_parts_not_its_hull(self) -> None:
        falling = Body(Circle(SMALL_RADIUS), 2.0, 5.0, vy=-FAST)  # straight down onto the foot
        piece = Body(L_PIECE, 0.0, 0.0)
        self.assertImpact(time_of_impact(falling, SMALL_RADIUS, piece, STEP), 5.0 - 1.0 - SMALL_RADIUS, FAST)
```

- **Círculo parado:** a 10 de distância entre centros, com raios de 1, a folga é 8. A 100 por segundo, toca ao fim de (8 + 0,01) ÷ 100 ≈ 0,08 s.
- **Parede fina:** uma parede de 0,5 com o centro a 5. A face está a 4,75, e a folga até à borda do círculo é 3,75. Num passo, o círculo anda 10: na fase discreta ia de 0 a 10 e passava a parede sem nunca a tocar numa fotografia. Aqui o choque é encontrado.
- **Velocidade relativa:** dois círculos a 50 um contra o outro tocam no mesmo instante que um a 100 contra um parado.
- **O L:** um círculo pequeno cai a direito sobre o pé, ao lado da barra. Toca o pé ao fim de 3,8 de folga. **Este teste falhou com a primeira versão**, que procurava a distância ao L inteiro: ao lado da barra a distância ficava parada, e a procura desistia antes de chegar ao pé.

**Problema:** a deteção contínua não pode inventar choques onde não os há, e um par que só encosta tem de ser apanhado logo, para a fase discreta o ver neste passo.

```python
    def test_no_impact_when_too_far_moving_away_or_passing_by(self) -> None:
        still = Body(Circle(RADIUS), 10.0, 0.0)
        cases = {
            "too far for one step": Body(Circle(RADIUS), -20.0, 0.0, vx=FAST),
            "moving away": Body(Circle(RADIUS), 0.0, 0.0, vx=-FAST),
            "passing by": Body(Circle(RADIUS), 0.0, 3.0, vx=FAST),
            "not moving": Body(Circle(RADIUS), 0.0, 0.0),
            "touching and moving away": Body(Circle(RADIUS), 10.0 - 2 * RADIUS, 0.0, vx=-FAST),
        }
        for name, moving in cases.items():
            with self.subTest(name):
                self.assertIsNone(time_of_impact(moving, RADIUS, still, STEP))

    def test_bodies_only_touching_meet_at_once(self) -> None:
        moving = Body(Circle(RADIUS), 0.0, 0.0, vx=FAST)
        touching = Body(Circle(RADIUS), 2 * RADIUS, 0.0)
        self.assertImpact(time_of_impact(moving, RADIUS, touching, STEP), 0.0, FAST)

    def test_bodies_already_overlapping_are_left_to_the_discrete_test(self) -> None:
        moving = Body(Circle(RADIUS), 0.0, 0.0, vx=FAST)
        overlapping = Body(Circle(RADIUS), RADIUS, 0.0)
        self.assertIsNone(time_of_impact(moving, RADIUS, overlapping, STEP))
```

- **Sem choque**, cinco casos: longe demais para um passo (a 28 de folga, anda 10); a afastar-se; a passar ao lado (3 acima, com raios que somam 2); parado; e encostado mas a afastar-se, como o disco logo depois de ressaltar. Este último é o que a regra "se a distância deixa de descer, não se tocam" despacha.
- **Só encostados e a aproximar-se:** o choque é já, ao fim de só a pele. Assim a fase discreta vê o contacto neste passo, e não no seguinte.
- **Já sobrepostos:** a deteção contínua não se mete; a fase discreta trata deles.

## O que dizer na defesa

- "Os testes da narrow phase usam posições escolhidas para cada caso do algoritmo: face, canto, centro dentro, peça rodada e a fronteira do só encostado. Os valores esperados fazem-se à mão."
- "Há um teste em que as caixas à volta das peças se sobrepõem mas há uma folga na diagonal: é aí que se vê que o SAT faz mais do que um teste de caixas."
- "Na peça em L há um disco dentro do hull que não toca nenhuma parte: mostra que o hull é só o teste rápido e que a resposta exata vem das partes."
- "O time of impact testa-se com instantes feitos à mão, incluindo uma parede mais fina do que o círculo anda num passo, que a fase discreta deixaria passar."

## Perguntas que o docente pode fazer

1. **Como sabem que a normal está certa e não só a resposta sim/não?** Cada teste compara a normal e a profundidade com valores feitos à mão, e há testes que trocam a ordem dos corpos e confirmam que a normal vira.
2. **Porque testam os cantos nos dois sentidos?** Porque a normal "para fora" de uma aresta depende do sentido em que os cantos estão escritos. Com o sentido errado, o círculo dentro do quadrado era empurrado para dentro.
3. **Que caso mostra que o SAT é preciso?** O losango e o quadrado com as caixas sobrepostas e uma folga na diagonal. Só o eixo da face do losango os separa.
4. **Porque é que o círculo contra círculo não está aqui?** Porque já estava testado no mundo, desde a tarefa dos impulsos, e continua (`test_physics_api.md`).
5. **Que erros apanharam estes testes?** Dois na deteção contínua. A pele estava com o sinal trocado, e o círculo parava antes da parede em vez de dentro dela (apanhado pelo teste do mundo, porque este teste tinha a mesma conta errada). E a procura no L desistia ao lado da barra (apanhado pelo teste do L).
