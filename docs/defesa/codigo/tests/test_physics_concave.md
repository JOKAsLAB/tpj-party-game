# `tests/test_physics_concave.py`

**Em resumo:** estes testes dão contornos ao ficheiro que calcula o hull e corta peças côncavas (um quadrado, um L, um U, uma nuvem de 200 pontos ao acaso, um laço que se cruza) e confirmam que o "elástico" fica à volta de tudo e que os cortes dão o número certo de pedaços convexos, com a mesma área da peça.

Os testes de `party/physics/concave.py`. Comando: `python -m unittest tests.test_physics_concave`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 11 testes: 4 no `ConvexHullTest`, 5 no `ConvexPartsTest` e 2 no `MakeCompoundTest`.

## O código, bloco a bloco

### Constantes

**Problema:** os testes usam sempre as mesmas formas, e o resultado esperado de cada uma faz-se à mão.

```python
L_OUTLINE: tuple[Point, ...] = ((0.0, 0.0), (3.0, 0.0), (3.0, 1.0), (1.0, 1.0), (1.0, 3.0), (0.0, 3.0))
L_HULL: set[Point] = {(0.0, 0.0), (3.0, 0.0), (3.0, 1.0), (1.0, 3.0), (0.0, 3.0)}
U_OUTLINE: tuple[Point, ...] = (
    (0.0, 0.0), (3.0, 0.0), (3.0, 3.0), (2.0, 3.0), (2.0, 1.0), (1.0, 1.0), (1.0, 3.0), (0.0, 3.0),
)
SQUARE: tuple[Point, ...] = ((0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0))
CLOUD_SEED: int = 2026
CLOUD_SIZE: int = 200
CLOUD_SPAN: float = 100.0
INSIDE_TOLERANCE: float = 1e-9
```

- O L é o mesmo dos testes da colisão: barra de 1 × 3 e pé de 2 × 1. O seu hull tem 5 cantos: todos os do L menos o canto de dentro, (1, 1).
- O U tem dois cantos de dentro, (2, 1) e (1, 1). É um conjunto (`set`) no hull do L porque a ordem dos cantos não interessa ao teste, só quais são.
- A nuvem: 200 pontos ao acaso num quadrado de 100, sempre os mesmos porque a semente (`CLOUD_SEED`) é fixa. Um teste com acaso tem de dar sempre o mesmo resultado.

### Auxiliares: área e "estar dentro"

**Problema:** para confirmar os resultados é preciso medir áreas e ver se um ponto está dentro de um convexo, sem usar o próprio código que se está a testar.

```python
def _area(points: tuple[Point, ...]) -> float:
    """Shoelace formula: positive when the points go anticlockwise (with y up)."""
    count = len(points)
    return sum(
        points[i][0] * points[(i + 1) % count][1] - points[(i + 1) % count][0] * points[i][1]
        for i in range(count)
    ) / 2


def _inside(outline: tuple[Point, ...], point: Point) -> bool:
    """Inside an anticlockwise convex outline, or on its edge."""
    count = len(outline)
    for i in range(count):
        (ax, ay), (bx, by) = outline[i], outline[(i + 1) % count]
        if (bx - ax) * (point[1] - ay) - (by - ay) * (point[0] - ax) < -INSIDE_TOLERANCE:
            return False
    return True
```

- `_area` é a fórmula do atacador: a área do polígono, positiva se os cantos derem a volta no sentido contrário ao dos ponteiros.
- `_inside`: num convexo anti-horário, um ponto está dentro se ficar à esquerda (ou em cima) de todas as arestas. A tolerância deixa passar pontos em cima de uma aresta, com arredondamento.
- São escritos no teste, à parte, para não se confirmar o código com ele próprio.

### O hull

**Problema:** confirmar que o hull deixa de fora os pontos de dentro e os do meio de um lado, que tapa o canto de dentro do L, e que segura todos os pontos de uma nuvem.

```python
    def test_inner_points_and_points_on_an_edge_are_left_out(self) -> None:
        points = (*SQUARE, (1.0, 1.0), (0.5, 1.5), (1.0, 0.0), (2.0, 1.0))
        hull = convex_hull(points)
        self.assertEqual(set(hull), set(SQUARE))
        self.assertGreater(_area(hull), 0.0)

    def test_the_hull_of_the_l_closes_its_inner_corner(self) -> None:
        self.assertEqual(set(convex_hull(L_OUTLINE)), L_HULL)

    def test_the_hull_of_a_cloud_is_convex_and_holds_every_point(self) -> None:
        generator = random.Random(CLOUD_SEED)
        cloud = tuple(
            (generator.uniform(0, CLOUD_SPAN), generator.uniform(0, CLOUD_SPAN)) for _ in range(CLOUD_SIZE)
        )
        hull = convex_hull(cloud)
        Polygon(hull)
        self.assertTrue(all(_inside(hull, point) for point in cloud))

    def test_points_in_a_line_have_no_hull(self) -> None:
        with self.assertRaises(ValueError):
            convex_hull(((0.0, 0.0), (1.0, 1.0), (2.0, 2.0), (3.0, 3.0)))
```

- **Pontos de dentro e no meio de um lado:** os 4 cantos do quadrado, dois pontos lá dentro e dois no meio de lados. O hull são só os 4 cantos. A área positiva confirma que vem no sentido anti-horário.
- **O L:** o hull são os 5 cantos de fora; o canto de dentro fica tapado.
- **A nuvem:** 200 pontos ao acaso. O hull tem de ser aceite pelo `Polygon` (ou seja, convexo, sem pontos em linha) e conter os 200 pontos. É um teste de propriedade: não se sabe o resultado exato, mas sabe-se o que tem de ser verdade.
- **Em linha:** quatro pontos numa reta não têm hull com área.

### A decomposição

**Problema:** confirmar que os pedaços são convexos, que somam a área da peça, que são tantos quantos devem, e que o sentido do contorno não importa.

```python
class ConvexPartsTest(unittest.TestCase):
    def assertSplits(self, outline: tuple[Point, ...], parts_expected: int) -> None:
        parts = convex_parts(outline)
        self.assertEqual(len(parts), parts_expected)
        for part in parts:
            Polygon(part)
        self.assertAlmostEqual(sum(abs(_area(part)) for part in parts), abs(_area(outline)))
```

- Três verificações para cada contorno: o número de pedaços, que cada pedaço é aceite pelo `Polygon` (convexo, sem pontos repetidos nem em linha), e que as áreas somam a área da peça. Se os pedaços se sobrepusessem ou deixassem buracos, a soma não batia certo.

**Problema:** o corte de uma peça côncava tem de dar o número certo de pedaços, com o contorno nos dois sentidos, e recusar um contorno cujas arestas se cruzam.

```python
    def test_the_l_splits_into_two_rectangles(self) -> None:
        self.assertSplits(L_OUTLINE, 2)
        self.assertTrue(all(len(part) == 4 for part in convex_parts(L_OUTLINE)))

    def test_the_outline_can_go_either_way_round(self) -> None:
        self.assertSplits(tuple(reversed(L_OUTLINE)), 2)

    def test_each_inner_corner_adds_at_most_one_part(self) -> None:
        self.assertSplits(U_OUTLINE, 3)

    def test_a_convex_outline_is_one_part(self) -> None:
        self.assertSplits(SQUARE, 1)

    def test_an_outline_that_crosses_itself_is_rejected(self) -> None:
        bow_tie = ((0.0, 0.0), (2.0, 2.0), (2.0, 0.0), (0.0, 2.0))
        with self.assertRaises(ValueError):
            convex_parts(bow_tie)
```

- **O L:** dois pedaços, cada um com 4 cantos: dois retângulos, como pede o `design.md`.
- **Ao contrário:** o mesmo L com os cantos pela ordem inversa dá o mesmo resultado, porque o código põe o contorno no sentido anti-horário antes de cortar.
- **O U:** dois cantos de dentro, três pedaços: um corte vertical tira o lado direito, e depois o L que sobra parte-se em dois.
- **Convexo:** um quadrado não tem canto de dentro e fica inteiro.
- **Laço:** quatro pontos ligados em cruz formam um laço (bow tie), cujas arestas se cruzam a meio. Não tem "dentro" e é recusado.

### O `Compound`

**Problema:** confirmar que a função que o hóquei usa junta o hull e as partes, e que recusa contornos convexos.

```python
class MakeCompoundTest(unittest.TestCase):
    def test_the_l_becomes_a_hull_and_two_parts(self) -> None:
        compound = make_compound(L_OUTLINE)
        self.assertEqual(set(compound.hull.points), L_HULL)
        self.assertEqual(len(compound.parts), 2)

    def test_a_convex_outline_is_not_a_compound(self) -> None:
        with self.assertRaises(ValueError):
            make_compound(SQUARE)
```

- O L dá um `Compound` com o hull de 5 cantos e as duas partes.
- Um quadrado daria uma parte só, e o `Compound` recusa-o: devia ser um `Polygon`.

## O que dizer na defesa

- "A decomposição testa-se pela área: os pedaços têm de somar a área da peça, o que apanha sobreposições e buracos. E cada pedaço tem de passar no `Polygon`, ou seja, ser convexo."
- "O hull testa-se com uma nuvem de 200 pontos ao acaso, com semente fixa: o hull tem de ser convexo e conter todos os pontos."

## Perguntas que o docente pode fazer

1. **Como sabem que a decomposição não deixa buracos?** A soma das áreas dos pedaços tem de dar a área da peça. Um buraco ou uma sobreposição mudava a soma.
2. **Porque usam pontos ao acaso, e como é que o teste dá sempre o mesmo?** Para testar casos que ninguém escreveria à mão. A semente fixa faz o gerador dar sempre os mesmos pontos.
3. **Porque calculam a área e o "dentro" no próprio teste?** Para não confirmar o código com ele próprio: se a conta do código estivesse errada, o teste também estaria.
