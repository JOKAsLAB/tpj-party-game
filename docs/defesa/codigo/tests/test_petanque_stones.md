# `tests/test_petanque_stones.py`

**Em resumo:** confirma que as pedras da petanca são polígonos convexos irregulares, que um erro no `stones.json` é apanhado ao ler, que a simulação recusa pedras mal postas, e que uma bola a rolar para contra uma pedra em vez de a atravessar.

Os testes das pedras (`party/minigames/petanque/stones.py`, [explicação](../party/minigames/petanque/stones.md)) e do `_place_stones` da simulação ([explicação](../party/minigames/petanque/simulation.md)). Comando: `python -m unittest tests.test_petanque_stones`, na raiz e com o `.venv` ativo. São 5 testes.

## O código, bloco a bloco

### Constantes e `_throw_straight`

**Problema:** para ver uma bola bater numa pedra, é preciso um lançamento que, sem a pedra, acabe onde ela está.

```python
CHARGE_TICKS: int = 32  # lands 229 ahead, just short of STONE_AHEAD, and would roll on to where it stands
STONE_AHEAD: Stone = Stone(CIRCLE_X, CIRCLE_Y - 260.0, Polygon(((-30.0, 10.0), (0.0, -25.0), (30.0, 10.0))))
STONE_NEAR_EDGE: float = STONE_AHEAD.y + 10.0  # the edge of STONE_AHEAD that faces the circle
```

- Uma pedra em triângulo, a direito, 260 à frente do círculo. A aresta virada para o círculo fica 250 à frente.
- 32 ticks de carga fazem a bola cair 229 à frente: antes da pedra, porque uma bola no ar passa por cima. Depois rola, e sem pedra chegaria lá.
- `_throw_straight` monta uma simulação com o bolim longe, em `AWAY`, carrega, larga e deixa tudo parar.

### `LoadStonesTest`: o ficheiro

**Problema:** as pedras do jogo têm de ser convexas e irregulares, e um ficheiro com erros tem de dar um `ValueError` ao ler.

```python
        def concave(data: dict[str, Any]) -> None:
            data["stones"][0]["points"] = [[0, 0], [40, 0], [10, 10], [0, 40]]
```

- Pega no `stones.json` verdadeiro e estraga-o de três maneiras: sem `points`, com uma forma côncava (um canto metido para dentro) e com só dois pontos. As três têm de dar `ValueError`.
- "Irregular": os lados de cada pedra não têm todos o mesmo comprimento.

### `StonesOnTheFieldTest`: as pedras no campo

**Problema:** a simulação tem de aceitar as pedras do jogo, recusar as mal postas e pô-las mesmo na física.

```python
        on_circle = Stone(CIRCLE_X, CIRCLE_Y, STONE_AHEAD.polygon)
        on_spot = Stone(JACK_SPOTS[0][0], JACK_SPOTS[0][1], STONE_AHEAD.polygon)
        off_field = Stone(-10.0, 300.0, STONE_AHEAD.polygon)
```

- Uma pedra em cima do círculo, outra em cima de um sítio do bolim e outra fora do campo: as três dão `ValueError`.

**Problema:** uma pedra posta no campo tem de parar a bola que rola, e o teste tem de provar que foi a pedra a pará-la, e não o atrito ou o fim do lançamento.

```python
        free = _throw_straight(())
        (ball,) = free.balls
        self.assertLess(ball.y - BALL_RADIUS, STONE_NEAR_EDGE)  # with no stone, it ends where the stone stands
        blocked = _throw_straight((STONE_AHEAD,))
        (ball,) = blocked.balls
        self.assertGreater(ball.y, free.balls[0].y)  # the stone stopped it short
        self.assertGreaterEqual(ball.y - BALL_RADIUS, STONE_NEAR_EDGE - 0.5)  # outside the stone, give or take the skin
```

- **Sem pedras,** a bola chega onde a pedra estaria: o teste prova que o lançamento serve.
- **Com a pedra,** a bola fica mais atrás, e fora da pedra. A folga de 0,5 é a pele do contacto (`CONTACT_SKIN`, [`collision.md`](../party/physics/collision.md)).
- `(ball,) = ...` desfaz um tuplo de um só elemento, e falha se houver mais do que uma bola.
- No y do ecrã, "mais atrás" é um y maior: o y cresce para baixo, e o círculo está em baixo.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Formas convexas | P6 p.10 | o ficheiro com uma pedra côncava é recusado |
| GJK | P6 p.16 | a folga das pedras; a bola para contra a pedra |
| Leis de Newton, impulsos | P6 p.2 | a bola ressalta na pedra parada |

## O que dizer na defesa

- "As pedras testam-se como dados e como física: um ficheiro com erros não carrega, uma pedra mal posta é recusada, e uma bola a rolar para contra uma pedra em vez de a atravessar."

## Perguntas que o docente pode fazer

1. **Como sabem que a bola parou por causa da pedra, e não por acaso?** O mesmo lançamento sem a pedra chega onde ela está; com a pedra fica antes.
2. **Porque é que a bola cai antes da pedra?** Porque uma bola no ar passa por cima das pedras (ADR 0036). O teste quer uma bola a rolar contra ela.
