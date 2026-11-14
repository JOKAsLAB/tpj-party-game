# `tests/test_physics_outline.py`

**Em resumo:** estes testes confirmam as contas do modo de debug: que uma forma rodada e deslocada fica com os cantos onde deve, que as listas se reutilizam em vez de se criarem novas, e que as setas das normais saem do meio de cada lado e apontam para fora, seja qual for o sentido dos cantos.

Os testes de `party/physics/outline.py`. Comando: `python -m unittest tests.test_physics_outline`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 3 testes, sem pygame.

## O código, bloco a bloco

### Constantes e auxiliares

**Problema:** os testes usam um quadrado simples e listas vazias para as funções preencherem.

```python
SQUARE: tuple[Point, ...] = ((0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0))
LENGTH: float = 0.5


def _corners(count: int) -> list[Corner]:
    return [[0.0, 0.0] for _ in range(count)]


def _arrows(count: int) -> list[Arrow]:
    return [[0.0, 0.0, 0.0, 0.0] for _ in range(count)]
```

- Um quadrado de lado 2, com um canto na origem, e setas de 0,5.
- `_corners` e `_arrows` fazem as listas que, no jogo, o desenho cria uma vez.

### `place`

**Problema:** confirmar a rotação e a deslocação, e que a lista dada é reescrita e não trocada por outra.

```python
    def test_points_are_turned_then_moved(self) -> None:
        corners = _corners(len(SQUARE))
        place(SQUARE, 10.0, 5.0, math.pi / 2, corners)  # a quarter turn: (x, y) becomes (-y, x)
        expected = ((10.0, 5.0), (10.0, 7.0), (8.0, 7.0), (8.0, 5.0))
        for corner, (x, y) in zip(corners, expected):
            self.assertAlmostEqual(corner[0], x)
            self.assertAlmostEqual(corner[1], y)

    def test_the_same_buffer_is_written_again(self) -> None:
        corners = _corners(len(SQUARE))
        first = corners[0]
        place(SQUARE, 0.0, 0.0, 0.0, corners)
        place(SQUARE, 3.0, 0.0, 0.0, corners)
        self.assertIs(corners[0], first)
        self.assertEqual(corners[0], [3.0, 0.0])
```

- **Rodar e deslocar:** um quarto de volta leva (x, y) a (−y, x). O canto (2, 0) vai para (0, 2) e, somada a posição (10, 5), fica em (10, 7). `assertAlmostEqual` porque o cosseno de π/2 não dá 0 exato em binário.
- **A mesma lista:** depois de duas chamadas, o primeiro canto continua a ser o mesmo objeto (`assertIs`), só com os números novos. É o que garante que o desenho não cria listas a cada frame.

### `edge_normals`

**Problema:** confirmar que cada seta sai do meio do seu lado, para fora, com o comprimento pedido, com os cantos num sentido ou no outro.

```python
    def test_each_arrow_leaves_the_middle_of_its_edge_outwards(self) -> None:
        expected = (
            (1.0, 0.0, 1.0, -LENGTH),  # bottom edge, with y up: out is down
            (2.0, 1.0, 2.0 + LENGTH, 1.0),
            (1.0, 2.0, 1.0, 2.0 + LENGTH),
            (0.0, 1.0, -LENGTH, 1.0),
        )
        for points in (SQUARE, tuple(reversed(SQUARE))):
            with self.subTest(points=points):
                arrows = _arrows(len(points))
                edge_normals([list(point) for point in points], LENGTH, arrows)
                for arrow in expected:
                    self.assertIn(list(arrow), arrows)
```

- As quatro setas esperadas, uma por lado: do meio do lado de baixo (1, 0) para baixo, do lado direito (2, 1) para a direita, e assim por diante. Todas para fora do quadrado.
- Testa-se com os cantos nos dois sentidos. A ordem das setas muda, por isso verifica-se que cada seta esperada está na lista (`assertIn`), e não a posição de cada uma.
- Aqui a comparação pode ser exata: os meios e as normais de um quadrado com lados de 2 escrevem-se exatos em binário.

## O que dizer na defesa

- "As contas do modo de debug testam-se sem janela: a rotação com um quarto de volta feito à mão, e as normais com um quadrado, nos dois sentidos."

## Perguntas que o docente pode fazer

1. **Como sabem que as normais apontam para fora com os cantos ao contrário?** Há um teste que dá o mesmo quadrado nos dois sentidos e espera as mesmas quatro setas.
2. **Porque testam que a lista é a mesma?** Porque o desenho corre a cada frame e não deve criar objetos novos. O `assertIs` confirma que se reescreve a lista que já existia.
