# `tests/test_physics_api.py`

Os testes da API da física (`party/physics/body.py` e `party/physics/world.py`). Comando: `python -m unittest tests.test_physics_api`, na raiz e com o `.venv` ativo. São 8 testes: `ShapeTest` valida as formas e `WorldTest` o mundo.

## O código, bloco a bloco

### Importações e constantes

```python
import math
import unittest

from party.physics.body import Body, Circle, Polygon
from party.physics.world import PhysicsWorld

STEP: float = 1 / 60
SQUARE: tuple[tuple[float, float], ...] = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
```

- `STEP` é o passo fixo de 60 por segundo, o mesmo que o jogo usa (o passo fixo é fora dos slides e está explicado no `loop.md`).
- `SQUARE` é um quadrado de lado 1, o polígono convexo mais simples.

### Formas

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

### O mundo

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

## O que não se testou, e porquê

O plano tinha um teste de "nenhum objeto novo por passo", com `tracemalloc`. Ficou de fora: em CPython, cada conta com floats (`body.x += body.vx * dt`) cria um objeto `float` novo, que é libertado logo. O teste mediria fugas de memória, não alocações, e o nome prometeria uma coisa que não verifica. Na física, o desenho evita criar objetos nossos por passo (corpos mutáveis, lista de contactos reutilizada). Fora da física há objetos por tick que o ADR 0008 aceita (o `State`, os comandos, a lista do `poll`); nada disto está medido, e mede-se com o profiler quando o game loop existir.

## Perguntas que o docente pode fazer

1. **Como sabem que a verificação de convexidade funciona?** Há um caso para cada maneira de falhar: poucos pontos, côncavo, colinear, quase colinear, ponto quase repetido e estrela. A estrela só cai na última verificação, e confirmou-se isso à parte.
2. **Porque `assertAlmostEqual` e não `assertEqual` no movimento?** 1/60 não se escreve exato em binário; somado 60 vezes, deixa um erro na 14.ª casa.
3. **Porque não testaram as alocações?** Porque em Python cada conta com floats aloca. O teste não provaria o que diz, e um teste que mente é pior do que nenhum.
