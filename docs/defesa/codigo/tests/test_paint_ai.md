# `tests/test_paint_ai.py`

**Em resumo:** põe a IA da Pinta a jogar contra um jogador que não faz nada e confirma que pinta depressa, dos dois lados, que ganha a partida, e que só usa os comandos do teclado. Testa também a escolha do alvo.

Os testes da IA da Pinta (`party/minigames/paint/ai.py`, [explicação](../party/minigames/paint/ai.md)). Comando: `python -m unittest tests.test_paint_ai`, na raiz e com o `.venv` ativo. São 7 testes.

## O código, bloco a bloco

### O adversário parado e a partida

```python
class Idle:
    """A player who never touches the keys."""

    def poll(self, tick: int, state: PaintState) -> list[Command]:
        return []


def _match(seat: int) -> GameLoop[PaintState]:
    """The AI on `seat`, and an idle player on the other."""
```

- `Idle` é um controlador que nunca dá comandos. A partida corre no game loop verdadeiro (`GameLoop`, com `FixedStep`), um tick por `advance(TICK_NS)`.

### Os testes

- **Pinta depressa, dos dois lados:** em 5 s, a IA no lugar 0 e no lugar 1 já tem casas da sua cor. Prova que a pontaria funciona a apontar para a direita e para a esquerda.
- **Ganha a quem não joga:** 60 s contra o `Idle`, e o resultado é a vitória do lugar da IA, no chão sem blocos e na arena da semente 5 (#30).
- **Um bloco nunca é alvo:** com o chão todo da cor da IA menos duas casas, uma debaixo do bloco da semente 5 e mais perto, outra livre e mais longe, a IA escolhe a de baixo do bloco se não souber dele, e a livre se souber. Escrito antes do código, falhava: o `nearest_to_paint` ainda não recebia as casas bloqueadas.
- **Os mesmos comandos do teclado:** em 5 s, a IA só dá `Move`, `Aim`, `Charge` e `Release`, e dá `Charge` e `Release` (dispara).
- **O alvo:** com a casa 80 à frente já da sua cor, o alvo escolhido não é dessa cor e está a 80 ou mais. Com o chão todo da sua cor, não há alvo (`None`).
- **Lugares que não existem:** −1 e 2 dão erro.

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
