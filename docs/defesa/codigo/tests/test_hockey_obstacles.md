# `tests/test_hockey_obstacles.py`

**Em resumo:** estes testes dão ao leitor de obstáculos um ficheiro de exemplo, escrito no próprio teste, e confirmam que dois obstáculos do mesmo tipo partilham o mesmo tipo, que o L vira uma forma composta e a barra um polígono, e que cada erro possível no ficheiro é recusado logo ao carregar. Confirmam também que o ficheiro verdadeiro do jogo tem o L e barras rodadas.

Os testes de `party/minigames/hockey/obstacles.py`. Comando: `python -m unittest tests.test_hockey_obstacles`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 4 testes, sem pygame.

## O código, bloco a bloco

### O ficheiro de exemplo

**Problema:** testar o leitor sem depender do ficheiro do jogo, que pode mudar, e poder estragar o exemplo de propósito em cada teste.

```python
L_OUTLINE: list[list[float]] = [[0, 0], [20, 0], [20, 100], [80, 100], [80, 120], [0, 120]]
BAR_OUTLINE: list[list[float]] = [[-50, -8], [50, -8], [50, 8], [-50, 8]]
GREY: list[int] = [120, 130, 150]


def _data() -> dict[str, Any]:
    """Two types and three obstacles; both bars share one type."""
    return {
        "types": {
            "l_piece": {"outline": L_OUTLINE, "restitution": 1.0, "colour": GREY},
            "bar": {"outline": BAR_OUTLINE, "restitution": 0.6, "colour": GREY},
        },
        "arena": [
            {"type": "l_piece", "x": 360, "y": 60, "angle": 0},
            {"type": "bar", "x": 300, "y": 480, "angle": 0.5},
            {"type": "bar", "x": 500, "y": 480, "angle": -0.5},
        ],
    }


def _load(data: dict[str, Any]) -> tuple[Any, ...]:
    return load_obstacles(json.dumps(data))
```

- `_data` devolve, de cada vez, um dicionário novo com a mesma forma do `obstacles.json`: dois tipos e três obstáculos, duas barras do mesmo tipo.
- `_load` passa-o a texto JSON com `json.dumps` (o contrário do `json.loads`) e dá-o ao leitor, que lê texto.
- Por ser um dicionário novo de cada vez, cada teste pode estragá-lo sem afetar os outros.

### Partilha do tipo e escolha da forma

**Problema:** confirmar o coração do Type Object e a decisão entre `Polygon` e `Compound`.

```python
    def test_obstacles_of_one_type_share_the_type_object(self) -> None:
        _, left_bar, right_bar = _load(_data())
        self.assertIs(left_bar.kind, right_bar.kind)
        self.assertEqual((left_bar.x, left_bar.y, left_bar.angle), (300.0, 480.0, 0.5))
        self.assertEqual(left_bar.kind.restitution, 0.6)

    def test_a_concave_outline_becomes_a_compound_and_a_convex_one_a_polygon(self) -> None:
        l_piece, bar, _ = _load(_data())
        self.assertIsInstance(l_piece.kind.shape, Compound)
        self.assertIsInstance(bar.kind.shape, Polygon)
```

- **A partilha:** as duas barras apontam para o mesmo objeto tipo (`assertIs` compara a identidade, não os valores). É o que o Type Object promete: o que é do tipo guarda-se uma vez. Cada barra guarda só a sua posição e o seu ângulo.
- **A forma:** o contorno do L é côncavo e vira um `Compound`; o da barra é convexo e vira um `Polygon`. O ficheiro não diz qual é: o leitor descobre pela decomposição convexa.

### Os erros no ficheiro

**Problema:** cada erro que alguém pode fazer ao escrever o ficheiro tem de dar `ValueError` ao carregar.

```python
    def test_mistakes_in_the_file_are_refused_when_it_loads(self) -> None:
        def unknown_type(data: dict[str, Any]) -> None:
            data["arena"][0]["type"] = "tower"

        def missing_field(data: dict[str, Any]) -> None:
            del data["types"]["bar"]["restitution"]

        def bad_colour(data: dict[str, Any]) -> None:
            data["types"]["bar"]["colour"] = [300, 0, 0]

        def crossed_outline(data: dict[str, Any]) -> None:
            data["types"]["bar"]["outline"] = [[0, 0], [10, 10], [10, 0], [0, 10]]

        def bouncier_than_one(data: dict[str, Any]) -> None:
            data["types"]["bar"]["restitution"] = 1.5

        for mistake in (unknown_type, missing_field, bad_colour, crossed_outline, bouncier_than_one):
            with self.subTest(mistake.__name__):
                data = _data()
                mistake(data)
                with self.assertRaises(ValueError):
                    _load(data)
```

- Cada erro é uma pequena função que estraga o exemplo de uma maneira: um tipo que não existe ("tower"), um campo em falta, uma cor fora de 0–255, um contorno em laço (as arestas cruzam-se a meio) e uma restituição acima de 1.
- O ciclo aplica cada uma a um exemplo novo e espera `ValueError`. O `subTest` usa o nome da função (`mistake.__name__`), por isso, se um falhar, a mensagem diz qual.
- Funções dentro de funções são normais em Python ([bases: Funções](../../bases.md#funções)): servem só este teste.

### O ficheiro verdadeiro

**Problema:** confirmar que o `obstacles.json` do jogo se lê e tem o que o `design.md` pede.

```python
    def test_the_arena_file_has_the_l_and_turned_bars(self) -> None:
        kinds = {obstacle.kind.name: obstacle for obstacle in ARENA_OBSTACLES}
        self.assertIsInstance(kinds["l_piece"].kind.shape, Compound)
        self.assertIsInstance(kinds["bar"].kind.shape, Polygon)
        self.assertTrue(any(obstacle.angle != 0.0 for obstacle in ARENA_OBSTACLES))
```

- O ficheiro do jogo já foi lido quando o módulo foi importado; se tivesse um erro, o próprio import falhava.
- Tem de ter um L (composto) e barras (polígonos), e pelo menos um obstáculo rodado: "barras rodadas e uma peça em forma de L", como diz o `design.md`.

## O que dizer na defesa

- "O Type Object testa-se pela identidade: as duas barras apontam para o mesmo objeto tipo. E cada erro possível no JSON tem um teste que espera `ValueError` ao carregar."

## Perguntas que o docente pode fazer

1. **Como provam que o tipo é partilhado e não copiado?** Com `assertIs`, que compara a identidade: as duas barras têm exatamente o mesmo objeto `kind`.
2. **Porque escrevem o JSON no teste em vez de usar o ficheiro do jogo?** Para o teste não mudar quando a pista muda, e para poder estragar o exemplo de propósito em cada caso de erro.
