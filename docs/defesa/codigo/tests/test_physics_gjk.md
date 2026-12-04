# `tests/test_physics_gjk.py`

**Em resumo:** confirma que o GJK dá as distâncias certas em casos feitos à mão, e que concorda com os testes que a física tinha antes: o teste aresta a aresta (ponto contra polígono) e o SAT (polígono contra polígono), em 1000 casos ao calhas cada. Confirma também que a bola contra um polígono continua a dar a normal e a profundidade certas.

Os testes do GJK (`party/physics/gjk.py`, [explicação](../party/physics/gjk.md)) e do círculo contra polígono em `collision.py` ([explicação](../party/physics/collision.md)). Comando: `python -m unittest tests.test_physics_gjk`, na raiz e com o `.venv` ativo. São 10 testes.

## O código, bloco a bloco

### Constantes e `_random_polygon`

**Problema:** comparar dois algoritmos pede muitos casos diferentes, mas sempre os mesmos, para um erro se poder repetir.

```python
RANDOM_PAIRS: int = 1000  # random shapes compared with the tests the physics had before GJK
CHANCE_SEED: int = 34
PLACES: int = 6

def _random_polygon(chance: random.Random) -> Polygon:
    while True:
        count = chance.randint(3, 7)
        angles = sorted(chance.uniform(0.0, math.tau) for _ in range(count))
        points = tuple((r * math.cos(a), r * math.sin(a)) for a, r in ((a, chance.uniform(8.0, 30.0)) for a in angles))
        try:
            return Polygon(points)
        except ValueError:
            continue
```

- Um gerador de números ao calhas com **semente** (`random.Random(34)`): os mesmos "acasos" em cada corrida, como na arena da Pinta.
- Um polígono ao calhas: 3 a 7 cantos à volta de um círculo, por ordem de ângulo, cada um a uma distância diferente do centro. Às vezes sai uma forma não convexa (um canto metido para dentro); o `Polygon` recusa-a, e tenta-se outra.
- `PLACES = 6`: as distâncias têm de bater até à 6.ª casa decimal.

### `GjkPointTest`: ponto contra polígono

**Problema:** o GJK tem de dar a distância certa ao lado de uma aresta, junto a um canto, com o polígono rodado, e 0 lá dentro.

```python
    def test_a_point_off_a_corner_is_nearest_the_corner(self) -> None:
        body = Body(SQUARE, 0.0, 0.0, is_static=True)
        distance, closest = gjk_point(body, SQUARE, 13.0, 14.0)
        self.assertAlmostEqual(distance, 5.0)
```

- Um quadrado de lado 20 com o centro na origem: o canto está em (10, 10). O ponto (13, 14) está a 3 e 4 dele, ou seja a 5 (o triângulo 3-4-5). O ponto mais perto tem de ser o canto.
- Ao lado de uma aresta, a distância é só a folga; rodado 45°, o canto aponta para o ponto e a distância é 30 − 10√2.

**Problema:** para confiar no GJK, a distância que ele dá tem de ser a mesma que o teste aresta a aresta dava antes, em muitos pontos e polígonos diferentes.

```python
            expected = _polygon_point(body, polygon, x, y)[2]
            with self.subTest(pair=pair):
                self.assertAlmostEqual(gjk_point(body, polygon, x, y)[0], max(expected, 0.0), places=PLACES)
```

- **1000 casos ao calhas:** o GJK contra o teste aresta a aresta de antes. O teste antigo dá uma distância negativa lá dentro; o GJK dá 0. Por isso compara-se com `max(expected, 0)`.
- `subTest` diz qual dos 1000 falhou, sem parar nos outros ([`bases.md`](../../bases.md#testes-com-unittest)).

### `GjkPolygonsTest`: polígono contra polígono

**Problema:** o GJK com dois polígonos tem de dizer "tocam-se" exatamente quando o SAT o diz.

```python
            apart = gjk_polygons(a, first, b, second) > 0.0
            with self.subTest(pair=pair):
                self.assertEqual(apart, collide(a, b) is None)
```

- 1000 pares de polígonos ao calhas, rodados e afastados até 70. O GJK diz "afastados" quando a distância é maior do que 0; o SAT, quando o `collide` não devolve contacto. Têm de concordar em todos.
- Dois casos à mão: dois quadrados 15 afastados, e dois sobrepostos com um rodado.

### `CircleAgainstPolygonTest`: a bola contra um polígono

**Problema:** com o GJK no `_polygon_circle`, a física tem de continuar a dar a normal e a profundidade certas, também com o centro lá dentro.

```python
    def test_a_circle_whose_centre_is_inside_still_gets_pushed_out(self) -> None:
        square = Body(SQUARE, 0.0, 0.0, is_static=True)
        ball = Body(Circle(5.0), 8.0, 0.0)  # the centre 2 inside the right edge
        hit = collide(square, ball)
        assert hit is not None
        self.assertAlmostEqual(hit[0], 1.0)
        self.assertAlmostEqual(hit[2], 7.0)
```

- **Encostada a uma aresta:** uma bola de raio 5 com o centro a 3 da aresta direita sobrepõe-se 2, e a normal aponta para a direita (1, 0).
- **Com o centro lá dentro:** o GJK dá 0, e a física usa a aresta mais perto. O centro está 2 dentro da aresta direita: a bola sai pela direita, e a profundidade é o raio mais esses 2, ou seja 7.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| GJK | P6 p.16 | as distâncias e os pontos mais próximos |
| SAT | P6 pp.13–15 | a referência dos pares de polígonos |
| Narrow phase | P6 p.9 | a normal e a profundidade da bola contra um polígono |

## O que dizer na defesa

- "Provamos o GJK contra os testes que já tínhamos: 1000 pontos ao calhas contra o teste aresta a aresta, e 1000 pares de polígonos contra o SAT. Com semente, para se repetirem."

## Perguntas que o docente pode fazer

1. **Porque compararam com os testes antigos?** Porque já estavam provados pelos testes da física e pelo jogo. Se o GJK der o mesmo em 2000 casos ao calhas, a troca não muda o jogo.
2. **Porque é que os casos ao calhas têm semente?** Para um teste que falha falhar sempre igual, e se poder ver porquê.
