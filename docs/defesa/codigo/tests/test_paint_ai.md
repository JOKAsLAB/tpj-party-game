# `tests/test_paint_ai.py`

**Em resumo:** põe a IA da Pinta a jogar contra um jogador que não faz nada e confirma que pinta depressa, dos dois lados, que ganha a partida, e que só usa os comandos do teclado. Testa também a escolha do alvo.

Os testes da IA da Pinta (`party/minigames/paint/ai.py`, [explicação](../party/minigames/paint/ai.md)). Comando: `python -m unittest tests.test_paint_ai`, na raiz e com o `.venv` ativo. São 10 testes.

## O código, bloco a bloco

### O adversário parado e a partida

**Problema:** para ver se a IA joga bem, é preciso um adversário previsível e uma partida a correr como no jogo verdadeiro, sem janela nem rede.

```python
class Idle:
    """A player who never touches the keys."""

    def poll(self, tick: int, state: PaintState) -> list[Command]:
        return []


TAKE_SECONDS: int = 4  # time enough to walk round a block to the pick-up
FAR_X, FAR_Y = 30.0, 30.0  # the top left corner: farther from seat 1 than any shot reaches
BLOCKED_SEED: int = 5  # a block in front of seat 0, where its nearest cell would be


def _match(seat: int, seed: int = OPEN_SEED, paths: AIPaths | None = None) -> GameLoop[PaintState]:
    """The AI on `seat`, and an idle player on the other, in the arena of `seed`."""
    controllers = [PaintAI(seat, paths) if place == seat else Idle() for place in range(PLAYERS)]
    return GameLoop(PaintSimulation(seed), controllers, FixedStep())
```

- `Idle` é um controlador que nunca dá comandos.
- `TAKE_SECONDS`, `FAR_X` e `FAR_Y` servem os testes do A\* (#31), mais abaixo. `BLOCKED_SEED` é a semente 5, a arena com um bloco à frente do lugar 0, que os testes das duas classes usam.
- O `_match` põe a IA num lugar e o `Idle` no outro, na arena da semente dada (por omissão, `OPEN_SEED`, o chão sem blocos). O `paths` recebe os caminhos que a IA publica, para os testes do A\* os lerem. A partida corre no game loop verdadeiro (`GameLoop`, com `FixedStep`), um tick por `advance(TICK_NS)`.

### Os testes

- **Pinta depressa, dos dois lados:** em 5 s, a IA no lugar 0 e no lugar 1 já tem casas da sua cor. Prova que a pontaria funciona a apontar para a direita e para a esquerda.
- **Ganha a quem não joga:** 60 s contra o `Idle`, e o resultado é a vitória do lugar da IA, no chão sem blocos e na arena da semente 5 (#30).
- **Um bloco nunca é alvo:** com o chão todo da cor da IA menos duas casas, uma debaixo do bloco da semente 5 e mais perto, outra livre e mais longe, a IA escolhe a de baixo do bloco se não souber dele, e a livre se souber. Escrito antes do código, falhava: o `nearest_to_paint` ainda não recebia as casas bloqueadas.
- **Os mesmos comandos do teclado:** em 5 s, a IA só dá `Move`, `Aim`, `Charge` e `Release`, e dá `Charge` e `Release` (dispara).
- **O alvo:** com a casa 80 à frente já da sua cor, o alvo escolhido não é dessa cor e está a 80 ou mais. Com o chão todo da sua cor, não há alvo (`None`).
- **Lugares que não existem:** −1 e 2 dão erro.

### `PaintAIPathTest`: o A\* na IA (#31)

- **Apanha uma marca atrás de um bloco:** na semente 5, um bloco fica entre a partida do lugar 1 e a primeira marca (o teste confirma-o, olhando para as casas na linha entre os dois). A andar a direito, a IA ficava encostada a ele. Com o A\*, apanha a marca em menos de 4 s depois de ela aparecer. Escrito antes do código, falhava: a IA antiga nem ia às marcas. Depois do código, voltou a falhar, e mostrou um erro: a IA parava a uma casa do centro da casa da marca, fora do alcance dela. Daí o troço final direito à marca.
- **Um alvo longe faz andar e não carregar:** com o chão todo da cor da IA menos a casa do canto (30, 30), longe do alcance, o primeiro `poll` dá um `Move` e nenhum `Charge`. O caminho publicado no `AIPaths` acaba nessa casa e começa ao lado da partida (as casas a menos de `ARRIVE` já contam como passadas). O outro lugar não planeia nada.
- **O caminho contorna os blocos:** numa partida na semente 5, nenhuma casa de nenhum caminho que a IA publica está debaixo de um bloco.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Command: a IA dá os mesmos comandos do teclado | P4 pp.3–7 | só `Move`, `Aim`, `Charge` e `Release` |
| NPC que joga com o que vê | P10 | a IA só recebe o estado, e pinta e ganha |
| Game Loop | P4 p.24 | a IA joga dentro do `GameLoop`, como no jogo |

## O que dizer na defesa

- "A IA testa-se a jogar de verdade, no game loop, contra um jogador parado: pinta nos primeiros segundos, dos dois lados, e ganha a partida, só com os comandos do teclado."

## Perguntas que o docente pode fazer

1. **Porque é que o adversário não faz nada?** Para o teste não depender de outra IA: o que se prova é que esta pinta e ganha. A IA contra IA mediu-se à parte (perto do empate).
2. **Como sabem que a IA não faz batota?** Só recebe o estado, e o teste confirma que os comandos que dá são os do teclado.
