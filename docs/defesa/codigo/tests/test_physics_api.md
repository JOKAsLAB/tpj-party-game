# `tests/test_physics_api.py`

**Em resumo:** estes testes são pequenos programas que confirmam, sozinhos, que a física faz o que deve: que as formas erradas são recusadas, que os corpos não aceitam valores absurdos, que o atrito trava como deve e que as bolas ressaltam como na vida real. Correm em milésimos de segundo e sem janela, por isso correm antes de cada PR.

Os testes da API da física (`party/physics/body.py` e `party/physics/world.py`). Comando: `python -m unittest tests.test_physics_api`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 30 testes: `ShapeTest` valida as formas, `CompoundTest` as formas compostas, `BodyTest` os corpos, `WorldTest` o mundo, `FrictionTest` o atrito e `CollisionTest` os choques.

## O código, bloco a bloco

### Importações e constantes

**Problema:** os testes de física precisam todos do mesmo passo do jogo, de uma forma simples, de duas bolas que se tocam e de uma parede fina, e escolhê-los uma vez evita que cada teste invente os seus números.

```python
import math
import unittest

from party.physics.body import Body, Circle, Compound, Polygon
from party.physics.world import PhysicsWorld

STEP: float = 1 / 60
SQUARE: tuple[tuple[float, float], ...] = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
RADIUS: float = 1.0
TOUCHING: float = 2 * RADIUS  # distance between the centres of two balls that just touch
BULLET_SPEED: float = 6000.0  # world units per second: 100 per step, far more than the wall is thick
THIN_WALL_HALF: float = 0.25
THIN_WALL: tuple[tuple[float, float], ...] = (
    (-THIN_WALL_HALF, -5.0), (THIN_WALL_HALF, -5.0), (THIN_WALL_HALF, 5.0), (-THIN_WALL_HALF, 5.0),
)
```

- `STEP` é o passo fixo de 60 por segundo, o mesmo que o jogo usa (o passo fixo é fora dos slides e está explicado no `loop.md`).
- `SQUARE` é um quadrado de lado 1, o polígono convexo mais simples.
- `RADIUS` é o raio das bolas dos testes de choque, e `TOUCHING` a distância entre os centros de duas bolas só encostadas: a soma dos raios.
- `BULLET_SPEED` e `THIN_WALL` são dos testes da deteção contínua: uma bola a 6000 por segundo anda 100 num passo de 1/60 s, contra uma parede com 0,5 de espessura.

### Auxiliares

**Problema:** os testes de choque criam muitas bolas e mundos, e medem o momento linear e a energia; escrever isso em cada teste esconderia o que o teste verifica.

```python
def _ball(
    x: float, y: float = 0.0, vx: float = 0.0, vy: float = 0.0, *,
    mass: float = 1.0, restitution: float = 1.0, is_static: bool = False,
) -> Body:
    return Body(Circle(RADIUS), x, y, vx, vy, mass=mass, restitution=restitution, is_static=is_static)


def _world(*bodies: Body) -> PhysicsWorld:
    world = PhysicsWorld()
    for body in bodies:
        world.add(body)
    return world


def _momentum(*bodies: Body) -> tuple[float, float]:
    return sum(b.mass * b.vx for b in bodies), sum(b.mass * b.vy for b in bodies)


def _kinetic_energy(*bodies: Body) -> float:
    return sum(b.mass * (b.vx * b.vx + b.vy * b.vy) / 2 for b in bodies)
```

- `_ball` cria uma bola de raio 1. O `*` na lista de parâmetros obriga a escrever `mass=3.0` pelo nome, para se ler o que cada número é ([bases: Funções](../../bases.md#funções)).
- `_world(*bodies)` aceita quantos corpos se quiser e mete-os num mundo novo.
- `_momentum` é o **momento linear**, a "quantidade de movimento": massa × velocidade, somado para todos os corpos, em x e em y. Num choque entre dois corpos, sem nada de fora a empurrar, não muda: é a consequência da 3.ª lei de Newton (P6 p.2).
- `_kinetic_energy` é a **energia cinética**, ½ × massa × rapidez². Num choque perfeitamente elástico (restituição 1) também não muda; com restituição menor, perde-se.

### Formas

**Problema:** um polígono mal feito (com poucos pontos, côncavo, em linha, com um ponto quase repetido ou em estrela), um raio a zero ou uma massa a zero fariam os choques darem resultados errados sem avisar, e por isso têm de ser recusados logo à entrada.

```python
    def test_convex_polygons_are_accepted_either_way_round(self) -> None:
        Polygon(SQUARE)
        Polygon(tuple(reversed(SQUARE)))

    def test_bad_polygons_are_rejected(self) -> None:
        bad = {
            "too few points": ((0.0, 0.0), (1.0, 0.0)),
            "concave": ((0.0, 0.0), (2.0, 0.0), (1.0, 0.5), (2.0, 2.0), (0.0, 2.0)),
            "collinear": ((0.0, 0.0), (1.0, 0.0), (2.0, 0.0), (2.0, 1.0)),
            "almost collinear": ((0.0, 0.0), (1.0, 0.0), (2.0, 1e-12), (2.0, 1.0)),
            "almost repeated": ((0.0, 0.0), (1.0, 0.0), (1.0 + 1e-13, 1e-13), (1.0, 1.0), (0.0, 1.0)),
            "star": ((0.0, 1.0), (0.588, -0.809), (-0.951, 0.309), (0.951, 0.309), (-0.588, -0.809)),
        }
        for name, points in bad.items():
            with self.subTest(name), self.assertRaises(ValueError):
                Polygon(points)

    def test_non_positive_sizes_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            Circle(0.0)
        with self.assertRaises(ValueError):
            Body(Circle(1.0), 0.0, 0.0, mass=0.0)
```

- O quadrado tem de passar nos dois sentidos (horário e anti-horário). O primeiro teste não tem `assert`: passa se não houver exceção.
- Os seis polígonos maus cobrem cada caminho de rejeição do `_is_strictly_convex`:
  - **poucos pontos**: só dois;
  - **côncavo**: um quadrado com um bico para dentro em (1, 0.5), um canto vira ao contrário;
  - **colinear**: três pontos em linha no eixo x, produto vetorial 0;
  - **quase colinear**: o terceiro ponto sai da linha só 1e-12, e o seno da viragem fica abaixo de `COLLINEAR_SINE`;
  - **quase repetido**: um ponto a 1e-13 do anterior, uma aresta mais curta do que `MIN_EDGE_LENGTH`;
  - **estrela**: um pentagrama, com os cinco pontos de um pentágono ligados de dois em dois. Todos os cantos viram para o mesmo lado, por isso só a soma das viragens (duas voltas) o rejeita. Confirmou-se à parte que é mesmo essa verificação que o apanha.
- O dicionário dá um nome a cada caso, e o `subTest(name)` mostra esse nome se falhar.

### As formas compostas

**Problema:** uma forma composta só serve se o hull tapar todas as partes, e se tiver mesmo mais do que uma parte.

```python
class CompoundTest(unittest.TestCase):
    def test_parts_inside_the_hull_are_accepted(self) -> None:
        left = Polygon(((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)))
        right = Polygon(((1.0, 0.0), (2.0, 0.0), (2.0, 1.0), (1.0, 1.0)))
        Compound(Polygon(((0.0, 0.0), (2.0, 0.0), (2.0, 1.0), (0.0, 1.0))), (left, right))

    def test_one_part_or_a_part_outside_the_hull_is_rejected(self) -> None:
        hull = Polygon(SQUARE)
        inside = Polygon(((0.0, 0.0), (0.5, 0.0), (0.5, 0.5)))
        outside = Polygon(((0.5, 0.5), (2.0, 0.5), (2.0, 2.0)))
        for name, parts in {"one part": (inside,), "part outside": (inside, outside)}.items():
            with self.subTest(name), self.assertRaises(ValueError):
                Compound(hull, parts)
```

- **Aceita:** dois quadrados lado a lado, dentro de um retângulo que é o seu hull. Os cantos das partes ficam em cima das arestas do hull, e isso conta como dentro. (Esta forma até é convexa; aqui só se testa a validação.)
- **Recusa uma só parte:** uma forma com uma parte é convexa e devia ser um `Polygon`.
- **Recusa uma parte fora:** o triângulo `outside` sai do quadrado de lado 1 até (2, 2). O teste rápido pelo hull deixaria escapar os choques com essa parte.

### Os corpos

**Problema:** a restituição, o atrito e a massa inversa entram no choque; um valor absurdo daria choques que criam energia ou paredes que se mexem.

```python
class BodyTest(unittest.TestCase):
    def test_restitution_outside_zero_to_one_is_rejected(self) -> None:
        for restitution in (-0.1, 1.1, math.nan):
            with self.subTest(restitution=restitution), self.assertRaises(ValueError):
                Body(Circle(1.0), 0.0, 0.0, restitution=restitution)

    def test_negative_or_not_finite_friction_is_rejected(self) -> None:
        for friction in (-1.0, math.inf, math.nan):
            with self.subTest(friction=friction), self.assertRaises(ValueError):
                Body(Circle(1.0), 0.0, 0.0, friction=friction)

    def test_inverse_mass_is_one_over_mass_and_zero_when_static(self) -> None:
        self.assertEqual(Body(Circle(1.0), 0.0, 0.0, mass=4.0).inverse_mass, 0.25)
        self.assertEqual(Body(Circle(1.0), 0.0, 0.0, mass=4.0, is_static=True).inverse_mass, 0.0)
```

- **Restituição**: um valor logo abaixo de 0, um logo acima de 1 e NaN. Os dois primeiros testam as fronteiras; o NaN, porque qualquer comparação com ele dá `False` e passaria numa verificação mal escrita.
- **Atrito**: negativo (empurraria em vez de travar), infinito e NaN.
- **Massa inversa**: com massa 4, dá 1 ÷ 4 = 0,25. O mesmo corpo marcado como estático dá 0, seja qual for a massa: é assim que as paredes não se mexem no choque. 0,25 escreve-se exato em binário, por isso aqui `assertEqual` chega.

### O mundo

**Problema:** o mundo tem de mover cada corpo pela velocidade vezes o tempo do passo, e 60 passos, um segundo, dão números redondos que se conferem de cabeça.

```python
    def test_body_moves_by_velocity_times_dt(self) -> None:
        world = PhysicsWorld()
        body = Body(Circle(1.0), 10.0, 20.0, vx=120.0, vy=-60.0)
        world.add(body)
        for _ in range(60):
            world.step(STEP)
        self.assertAlmostEqual(body.x, 130.0)
        self.assertAlmostEqual(body.y, -40.0)
```

- 60 passos de 1/60 s são um segundo. A 120 por segundo em x e -60 em y, o corpo vai de (10, 20) a (130, -40).
- `assertAlmostEqual` aceita diferenças até à 7.ª casa decimal: 1/60 não é exato em binário, e somar 60 vezes deixa um erro minúsculo.

**Problema:** uma parede estática tem de ficar parada mesmo com velocidade, e tirar um corpo do mundo tem de tirar esse e não outro com os mesmos valores.

```python
    def test_static_body_stays(self) -> None:
        world = PhysicsWorld()
        wall = Body(Polygon(SQUARE), 5.0, 5.0, vx=100.0, is_static=True)
        world.add(wall)
        world.step(STEP)
        self.assertEqual((wall.x, wall.y), (5.0, 5.0))

    def test_remove_takes_that_body_even_if_another_looks_the_same(self) -> None:
        world = PhysicsWorld()
        first = Body(Circle(1.0), 0.0, 0.0)
        twin = Body(Circle(1.0), 0.0, 0.0)
        world.add(first)
        world.add(twin)
        world.remove(twin)
        self.assertEqual(len(world.bodies), 1)
        self.assertIs(world.bodies[0], first)
```

- **Estático**: uma parede com velocidade 100 não se mexe. O `is_static` manda.
- **Gémeos**: dois corpos com os mesmos valores; tira-se o segundo e tem de ficar o primeiro. O `assertIs` compara a identidade, não os valores. Sem o `eq=False` no `Body`, o `remove` tirava o primeiro que fosse "igual", que é o `first`, e este teste falhava.
- **Duplicados e estranhos** (`test_adding_twice_or_removing_a_stranger_is_rejected`): pôr o mesmo corpo duas vezes, ou tirar um que nunca entrou, dá `ValueError`.
- **dt inválido** (`test_dt_that_is_not_positive_and_finite_is_rejected`): 0, negativo, infinito e NaN dão `ValueError`.

### O atrito

**Problema:** o atrito tem de travar sempre o mesmo por segundo, sem desviar o corpo, sem o fazer andar para trás, e antes de o corpo se mover (Euler semi-implícito).

```python
class FrictionTest(unittest.TestCase):
    def test_friction_takes_the_same_speed_off_every_second_and_keeps_the_direction(self) -> None:
        body = Body(Circle(RADIUS), 0.0, 0.0, vx=30.0, vy=40.0, friction=10.0)
        world = _world(body)
        for _ in range(60):
            world.step(STEP)
        self.assertAlmostEqual(body.vx, 24.0)
        self.assertAlmostEqual(body.vy, 32.0)

    def test_friction_slows_the_body_before_it_moves(self) -> None:
        body = Body(Circle(RADIUS), 0.0, 0.0, vx=120.0, friction=60.0)
        _world(body).step(STEP)
        self.assertAlmostEqual(body.vx, 119.0)
        self.assertAlmostEqual(body.x, 119.0 * STEP)

    def test_friction_stops_the_body_instead_of_turning_it_back(self) -> None:
        body = Body(Circle(RADIUS), 0.0, 0.0, vx=1.0, friction=100.0)
        _world(body).step(STEP)
        self.assertEqual((body.vx, body.vy), (0.0, 0.0))
        self.assertEqual(body.x, 0.0)
```

- **Mesma travagem, mesma direção**: a velocidade (30, 40) tem rapidez 50. Com atrito 10, ao fim de um segundo (60 passos) a rapidez é 40, e a direção mantém-se: (24, 32), que é (30, 40) × 0,8.
- **Antes de andar**: num passo de 1/60 s, o atrito 60 tira 1 à velocidade, que passa de 120 a 119. O corpo anda com a velocidade nova, 119 × 1/60. Com o Euler explícito andaria 120 × 1/60, e o teste falhava.
- **Para, não volta para trás**: com velocidade 1 e atrito 100, a travagem do passo (100 ÷ 60 ≈ 1,67) é maior do que a velocidade. O corpo para em 0 e não anda nada; sem o `max(..., 0.0)` ficava a −0,67 e andava para trás. Aqui o `assertEqual` é exato, porque o 0 é escrito pelo código.

### Os choques

**Problema:** confirmar que o choque obedece às leis de Newton, que a restituição e as paredes funcionam, e que os corpos deixam de estar sobrepostos.

```python
    def test_equal_balls_swap_velocities_in_an_elastic_head_on_hit(self) -> None:
        left, right = _ball(0.0, vx=10.0), _ball(1.9, vx=-10.0)
        _world(left, right).step(STEP)
        self.assertAlmostEqual(left.vx, -10.0)
        self.assertAlmostEqual(right.vx, 10.0)

    def test_momentum_is_kept_whatever_the_masses_and_restitution(self) -> None:
        for restitution in (0.0, 0.5, 1.0):
            with self.subTest(restitution=restitution):
                light = _ball(0.0, vx=30.0, restitution=restitution)
                heavy = _ball(1.5, 1.0, mass=3.0, restitution=restitution)
                before = _momentum(light, heavy)
                contacts = _world(light, heavy).step(STEP)
                self.assertEqual(len(contacts), 1)
                after = _momentum(light, heavy)
                self.assertAlmostEqual(after[0], before[0])
                self.assertAlmostEqual(after[1], before[1])

    def test_an_elastic_hit_keeps_the_kinetic_energy(self) -> None:
        light, heavy = _ball(0.0, vx=30.0), _ball(1.5, 1.0, mass=3.0)
        before = _kinetic_energy(light, heavy)
        _world(light, heavy).step(STEP)
        self.assertAlmostEqual(_kinetic_energy(light, heavy), before)
```

- **Bolas iguais de frente**: duas bolas com a mesma massa, num choque elástico de frente, trocam de velocidade, como no bilhar ou no pêndulo de Newton. É o resultado conhecido que mostra que a fórmula está certa.
- **Momento linear**: uma bola leve bate de lado (a outra está mais acima, em y = 1) numa três vezes mais pesada. A normal fica na diagonal, e verifica-se x e y. Repete-se para três restituições, porque o momento conserva-se sempre, mesmo quando se perde energia. O `assertEqual(len(contacts), 1)` garante que houve mesmo choque: sem ele, o teste passava com a física desligada.
- **Energia**: com restituição 1, a energia cinética antes e depois é a mesma.

**Problema:** num choque entre corpos diferentes a menor restituição manda, um corpo estático fica onde está, dois corpos sobrepostos separam-se com o mais pesado a mexer-se menos, e dois que já se afastam não levam impulso.

```python
    def test_a_hit_is_as_bouncy_as_the_less_bouncy_body(self) -> None:
        rubber, clay = _ball(0.0, vx=10.0, restitution=1.0), _ball(1.9, restitution=0.0)
        _world(rubber, clay).step(STEP)
        self.assertAlmostEqual(rubber.vx, 5.0)
        self.assertAlmostEqual(clay.vx, 5.0)

    def test_a_ball_bounces_off_a_static_ball_which_stays(self) -> None:
        ball, post = _ball(0.0, vx=10.0), _ball(1.9, is_static=True)
        _world(ball, post).step(STEP)
        self.assertAlmostEqual(ball.vx, -10.0)
        self.assertEqual((post.x, post.y, post.vx, post.vy), (1.9, 0.0, 0.0, 0.0))

    def test_the_overlap_is_undone_and_the_heavier_body_moves_less(self) -> None:
        light, heavy = _ball(0.0), _ball(1.0, mass=3.0)
        _world(light, heavy).step(STEP)
        self.assertAlmostEqual(light.x, -0.75)
        self.assertAlmostEqual(heavy.x, 1.25)
        self.assertAlmostEqual(heavy.x - light.x, TOUCHING)

    def test_bodies_already_moving_apart_get_no_impulse(self) -> None:
        left, right = _ball(0.0, vx=-5.0), _ball(1.0, vx=5.0)
        _world(left, right).step(STEP)
        self.assertEqual((left.vx, right.vx), (-5.0, 5.0))
```

- **Borracha contra barro**: vale a menor restituição, 0. Com massas iguais, a bola a 10 e a parada seguem juntas a 5. O momento (10) reparte-se pelas duas.
- **Poste estático**: a bola ressalta com a mesma rapidez (restituição 1), e o poste não muda de sítio nem de velocidade. É a massa inversa 0 a funcionar.
- **Separação**: duas bolas paradas, sobrepostas 1. A soma das massas inversas é 1 + 1/3 = 4/3; a leve anda 1 ÷ (4/3) = 0,75, a pesada 0,25. Ficam só encostadas, à distância `TOUCHING`.
- **Já a afastar-se**: sobrepostas mas a afastar-se, não levam impulso. As velocidades ficam exatamente iguais, só as posições se separam.

**Problema:** o mundo tem de devolver o contacto de cada passo e aguentar os casos difíceis: dois centros no mesmo sítio, bolas só encostadas, paredes de polígono e uma bola tão rápida que atravessava uma parede fina num passo.

```python
    def test_step_returns_the_pair_with_the_normal_from_a_to_b_and_the_depth(self) -> None:
        a, b = _ball(0.0), _ball(0.6, 0.8)
        contacts = _world(a, b).step(STEP)
        self.assertEqual(len(contacts), 1)
        contact = contacts[0]
        self.assertIs(contact.a, a)
        self.assertIs(contact.b, b)
        self.assertAlmostEqual(contact.normal_x, 0.6)
        self.assertAlmostEqual(contact.normal_y, 0.8)
        self.assertAlmostEqual(contact.depth, TOUCHING - 1.0)

    def test_balls_on_the_same_spot_are_pushed_apart(self) -> None:
        a, b = _ball(3.0, 4.0), _ball(3.0, 4.0)
        _world(a, b).step(STEP)
        self.assertAlmostEqual(math.dist((a.x, a.y), (b.x, b.y)), TOUCHING)

    def test_balls_that_only_touch_or_are_apart_do_not_collide(self) -> None:
        for gap in (TOUCHING, TOUCHING + 1.0):
            with self.subTest(gap=gap):
                self.assertEqual(len(_world(_ball(0.0), _ball(gap)).step(STEP)), 0)

    def test_a_ball_bounces_off_a_static_polygon_wall(self) -> None:
        ball = _ball(0.95, vx=10.0)
        wall = Body(Polygon(((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0))), 3.0, 0.0, is_static=True)
        contacts = _world(ball, wall).step(STEP)
        self.assertEqual(len(contacts), 1)
        self.assertAlmostEqual(contacts[0].normal_x, 1.0)
        self.assertAlmostEqual(ball.vx, -10.0)
        self.assertAlmostEqual(ball.x, 2.0 - RADIUS)
        self.assertEqual((wall.x, wall.y), (3.0, 0.0))

    def test_a_fast_ball_bounces_off_a_wall_thinner_than_its_step(self) -> None:
        ball = _ball(0.0, vx=BULLET_SPEED)
        wall = Body(Polygon(THIN_WALL), 50.0, 0.0, is_static=True)
        world = _world(ball, wall)
        world.step(STEP)
        world.step(STEP)
        self.assertLess(ball.vx, 0.0)
        self.assertLess(ball.x, 50.0)

    def test_a_ball_stopped_by_its_time_of_impact_ends_the_step_touching(self) -> None:
        ball = _ball(0.0, vx=BULLET_SPEED)
        wall = Body(Polygon(THIN_WALL), 50.0, 0.0, is_static=True)
        contacts = _world(ball, wall).step(STEP)
        self.assertEqual(len(contacts), 1)
        self.assertAlmostEqual(ball.x, 50.0 - THIN_WALL_HALF - RADIUS)

    def test_static_bodies_never_collide_with_each_other(self) -> None:
        contacts = _world(_ball(0.0, is_static=True), _ball(1.0, is_static=True)).step(STEP)
        self.assertEqual(len(contacts), 0)
```

- **O contacto devolvido**: `b` está em (0,6; 0,8), a distância 1 de `a`. A normal é esse vetor, que já tem comprimento 1, e a sobreposição é 2 − 1 = 1. Verifica a convenção do `Contact`: a normal vai de `a` para `b`. O hóquei vai usar estes contactos para os sons e os eventos.
- **Mesmo sítio**: dois centros iguais não têm direção entre eles; o código usa `SAME_CENTRE_NORMAL` e separa-os. Sem isso, dividia por zero e as posições ficavam NaN. `math.dist` é a distância entre dois pontos.
- **Encostadas ou longe**: à distância exata da soma dos raios, ou mais, não há choque.
- **Parede polígono** (tarefa do SAT): uma bola contra um quadrado estático com a face esquerda em x = 2. O mundo usa a narrow phase de `collision.py`, e o resultado é o de qualquer parede: a bola ressalta com a mesma rapidez, fica só encostada (centro a um raio da face) e a parede não se mexe. Os casos do círculo contra polígono testam-se um a um em `test_physics_collision.md`; aqui confirma-se que o mundo os usa.
- **Bala contra parede fina** (tarefa da deteção contínua): uma bola a 100 por passo contra uma parede de 0,5 a 50 de distância. Sem deteção contínua, no primeiro passo ia de 0 a 100 e passava para o outro lado sem nunca tocar: **este teste falhava antes da tarefa**, com a bola a 6000 para a direita. Com ela, ao fim de dois passos a bola vem para trás e está do lado de cá da parede.
- **Acaba o passo encostada**: no primeiro passo, a bola para no time of impact, uma pele dentro da parede; a fase discreta vê o contacto e encosta-a à face, a um raio dela. Foi este teste que apanhou o sinal trocado da pele: com ele, a bola parava fora da parede e não havia contacto (`0 != 1`).
- **Estáticos**: duas paredes sobrepostas não geram contactos.

## O que não se testou, e porquê

O plano tinha um teste de "nenhum objeto novo por passo", com `tracemalloc`. Ficou de fora: em CPython, cada conta com floats (`body.x += body.vx * dt`) cria um objeto `float` novo, que é libertado logo. O teste mediria fugas de memória, não alocações, e o nome prometeria uma coisa que não verifica. Na física, o desenho evita criar objetos nossos por passo (corpos mutáveis, lista de contactos reutilizada). Fora da física há objetos por tick que o ADR 0008 aceita (o `State`, os comandos, a lista do `poll`); nada disto está medido, e mede-se com o profiler quando o game loop existir.

## O que dizer na defesa

- "Os testes da física correm sem pygame e sem janela, porque a física é Python puro. Cobrem cada maneira de uma forma ou de um corpo serem inválidos, e o movimento do mundo."
- "Nos números testamos as fronteiras e o NaN, porque uma comparação com NaN dá sempre falso e deixaria passar um valor estragado."
- "Os choques testam-se pelas leis da física: o momento linear conserva-se com qualquer massa e restituição, a energia conserva-se num choque elástico, e bolas iguais trocam de velocidade."

## Perguntas que o docente pode fazer

1. **Como sabem que a verificação de convexidade funciona?** Há um caso para cada maneira de falhar: poucos pontos, côncavo, colinear, quase colinear, ponto quase repetido e estrela. A estrela só cai na última verificação, e confirmou-se isso à parte.
2. **Porque `assertAlmostEqual` e não `assertEqual` no movimento?** 1/60 não se escreve exato em binário; somado 60 vezes, deixa um erro na 14.ª casa.
3. **Porque não testaram as alocações?** Porque em Python cada conta com floats aloca. O teste não provaria o que diz, e um teste que mente é pior do que nenhum.
4. **Como sabem que o impulso está certo, e não só "parece bem"?** Pelas leis de conservação: o momento linear tem de ficar igual em qualquer choque, e a energia num choque elástico. São resultados da física, não do nosso código, por isso não se podem ajustar para o teste passar.
5. **Porque é que o teste do momento verifica que houve um contacto?** Porque sem choque o momento também se conserva. Sem essa linha, o teste passava com a física desligada.
