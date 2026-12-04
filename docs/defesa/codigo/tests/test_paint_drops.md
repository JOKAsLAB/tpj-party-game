# `tests/test_paint_drops.py`

**Em resumo:** confirma que as gotas guardadas em arrays nascem no chão a subir, que não passam do lugar que há, que uma gota que sai deixa a última no lugar dela, e que voam em arco e caem exatamente onde a velocidade as leva, a pintar e a sair.

Os testes das gotas em ECS (`party/minigames/paint/drops.py`, [explicação](../party/minigames/paint/drops.md)). Comando: `python -m unittest tests.test_paint_drops`, na raiz e com o `.venv` ativo. São 8 testes. Foram escritos antes do código, e falhavam no import.

## O código, bloco a bloco

### Constantes e auxiliares

**Problema:** os testes precisam de saber quanto tempo uma gota voa, e de ver onde caiu sem pintar chão nenhum.

```python
DT: float = 1 / TICK_RATE
UP: float = 160.0  # world units per second upwards
FLIGHT_SECONDS: float = time_to_land(0.0, UP, GRAVITY)
FLIGHT_TICKS: int = math.ceil(FLIGHT_SECONDS * TICK_RATE)  # the tick a drop added before tick 1 lands in


class _Landings:
    """A paint that writes down every landing instead of painting."""

    def __init__(self) -> None:
        self.seen: list[tuple[float, float, int]] = []

    def __call__(self, x: float, y: float, seat: int) -> None:
        self.seen.append((x, y, seat))


def _tick(drops: Drops, paint: _Landings) -> int:
    fly(drops, GRAVITY, DT)
    return land(drops, paint)
```

- **`FLIGHT_TICKS`:** a 160 para cima, a gota voa 2 × 160 ÷ 980 ≈ 0,33 s, 19,6 ticks: cai no 20.º tick.
- **`_Landings`** faz de função de pintar: um objeto com `__call__` pode ser chamado como uma função ([bases: Funções](../../bases.md#funções)). Em vez de pintar, anota cada aterragem. É um duplo de teste, como os de [`doubles.md`](doubles.md).
- **`_tick`** é um tick das gotas como a simulação o faz: primeiro o voo, depois a aterragem.

### `DropsTest`: os componentes

- **Uma gota nova** está no chão (`z` 0), com o lugar, a posição e as velocidades que recebeu, e há uma gota viva.
- **Cheio, não entra:** com lugar para 2, a terceira devolve `False` e a contagem fica em 2.
- **Tem de subir:** `vz` 0 ou negativo dá `ValueError`.
- **Lugar para uma, pelo menos:** `Drops(0)` dá `ValueError`.
- **A que sai deixa a última no lugar:** três gotas (x 1, 2, 3); tirar a primeira deixa [3, 2]. O teste confere também o `vx` e o `seat`: todos os componentes mudaram juntos, e nenhuma gota ficou com a posição de uma e a velocidade de outra.

### `FlyAndLandTest`: os sistemas

**Problema:** uma gota que voa tem de cair exatamente onde a velocidade a leva, nem um tick antes nem uma casa ao lado, senão a tinta aparecia onde ninguém apontou.

```python
    def test_a_drop_flies_an_arc_and_lands_where_its_speed_takes_it(self) -> None:
        drops, paint = Drops(1), _Landings()
        drops.add(1, 100.0, 200.0, 60.0, -30.0, UP)
        highest = 0.0
        for _ in range(FLIGHT_TICKS - 1):
            self.assertEqual(_tick(drops, paint), 0)
            highest = max(highest, drops.z[0])
        self.assertAlmostEqual(highest, UP * UP / (2 * GRAVITY), delta=UP * DT)  # the top of the parabola
        self.assertEqual(_tick(drops, paint), 1)
        self.assertEqual(drops.count, 0)
        ((x, y, seat),) = paint.seen
        self.assertAlmostEqual(x, 100.0 + 60.0 * FLIGHT_SECONDS)
        self.assertAlmostEqual(y, 200.0 - 30.0 * FLIGHT_SECONDS)
        self.assertEqual(seat, 1)
```

- **O arco:** durante 19 ticks nenhuma cai, e a altura mais alta é a do topo da parábola, v² ÷ 2g ≈ 13 (balística, ficha), com a folga de um tick.
- **A queda:** no 20.º tick cai uma, e já não há gotas. A posição onde pintou é a inicial mais a velocidade vezes o tempo de voo, exata: a gota não anda o resto do tick para lá do chão.
- `((x, y, seat),) = paint.seen` desembrulha uma lista com um só elemento; se tivesse mais, ou nenhum, dava erro, e o teste falhava.
- **Várias de uma vez:** quatro gotas, duas que sobem ao dobro (voam o dobro do tempo). Depois de 20 ticks, caíram as duas curtas, cada uma com o seu lugar e no seu sítio, e as duas longas continuam, a que estava parada de lado no mesmo x e a outra mais à frente. Prova que o `land` tira as certas, mesmo com a troca com a última a meio.
- **Sem gotas, sem trabalho:** um tick sem gotas não pinta nada.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| ECS: componentes em arrays, sistemas sobre eles | P9 pp.7–8 | os arrays lidos pelo índice; `fly` e `land` |
| Balística e gravidade | ficha da UC | o topo da parábola e o ponto de queda |

## O que dizer na defesa

- "As gotas testam-se sem a Pinta: os arrays, a troca com a última, e os dois sistemas. Uma gota cai exatamente na posição mais a velocidade vezes o tempo de voo, e sobe à altura que a fórmula da parábola diz."

## Perguntas que o docente pode fazer

1. **Como testam a aterragem sem chão?** A função de pintar é um duplo que só anota onde a gota caiu. O sistema não sabe a diferença: só chama a função que recebe.
2. **Porque testam várias gotas a cair no mesmo tick?** Porque o `land` tira gotas enquanto percorre os arrays, e a troca com a última podia fazer saltar uma. Com quatro gotas, duas a cair, o teste vê as duas certas a sair e as outras duas a ficar.
