# `tests/doubles.py`

**Em resumo:** guarda as peças de mentira que mais de um ficheiro de testes usa. Por agora há uma: uma partida de hóquei que a esquerda ganha logo no primeiro tick. Com ela, um teste chega num instante ao fim da partida, que no jogo leva minutos.

## A ideia, sem código

Num ensaio de teatro, não é preciso esperar pelo último ato para ensaiar os agradecimentos: alguém diz «agora é o fim», e o elenco ensaia o que vem depois. A partida de mentira faz isso. Diz «a esquerda ganhou» logo no primeiro tick, e o teste ensaia o que vem a seguir: o ecrã do fim e a revanche.

Em testes, chama-se *duplo de teste* (*test double*) a um objeto que toma o lugar de um verdadeiro. Este ficheiro não tem testes, e o nome não começa por `test`, por isso o `unittest` não o corre: só o importam os testes que precisam dele. Está à parte porque o usam dois ficheiros, o [`test_screens.md`](test_screens.md) e o [`test_app.md`](test_app.md).

## O código, bloco a bloco

### A partida ganha logo: `WonAtOnce`

**Problema:** um teste precisa de uma partida que acabe já, sem jogar cinco golos, e que no resto seja o hóquei de verdade.

```python
class WonAtOnce:
    """The hockey, with the left seat the winner from the first tick. It wraps the hockey instead
    of extending it, because the minigames' `update` is final (ADR 0021)."""

    def __init__(self) -> None:
        self._hockey: HockeySimulation = HockeySimulation()

    def initial_state(self) -> HockeyState:
        return self._hockey.initial_state()

    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> HockeyState:
        return replace(self._hockey.update(tick, intents, dt), outcome=Outcome.SEAT_0_WON)
```

- Guarda um hóquei verdadeiro (`_hockey`) e passa-lhe o trabalho. O estado inicial é o do hóquei.
- **O `update`** deixa o hóquei correr o tick e devolve uma cópia do estado com uma diferença: o `outcome` diz que a esquerda ganhou. O `replace` faz essa cópia, com o campo mudado ([bases: Dataclasses](../../bases.md#dataclasses)). O estado é imutável (ADR 0008): não se muda, copia-se.
- **Embrulha o hóquei em vez de herdar dele.** O `update` dos minijogos é `final` (ADR 0021): nenhuma subclasse o pode redefinir, e o Pyright recusa quem o tente. Embrulhar é composição: o `WonAtOnce` tem um hóquei, em vez de ser um.
- O game loop aceita-o porque só pede o contrato `Simulation`, um `initial_state` e um `update` com esta forma ([`loop.md`](../party/core/loop.md)). Não precisa de ser um `Minigame`.

### A partida pronta a jogar: `won_at_once`

**Problema:** o ecrã do jogo cria as partidas com uma função que recebe o teclado. Os testes precisam de uma função dessas que dê a partida ganha logo.

```python
def won_at_once(keyboard: KeyboardController) -> GameLoop[HockeyState]:
    """A match against the AI, made as `party.app` makes one, that the left seat wins on its first
    tick."""
    return GameLoop(WonAtOnce(), (keyboard, HockeyAI(seat=1)), FixedStep())
```

- Tem a mesma forma do `hockey_against_ai` da `app.py` ([`app.md`](../party/app.md)): o teclado no lugar da esquerda, a IA no da direita e o passo fixo. Só muda a simulação.
- Os testes dão-na ao ecrã do jogo no lugar da partida verdadeira. O ecrã não nota a diferença e, no primeiro tick, diz que a partida acabou.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Subclass Sandbox: o `update` dos minijogos não se redefine | P4 pp.28–29 | o `WonAtOnce` embrulha o hóquei em vez de herdar dele |
| Game Loop: o loop só pede o contrato da simulação | P4 p.24 | `GameLoop(WonAtOnce(), ...)` |

Fora dos slides: os duplos de teste, a composição em vez da herança e o `replace` das dataclasses.

## Perguntas que o docente pode fazer

1. **Porque não herdam do hóquei e redefinem o `update`?** Porque o `update` dos minijogos é `final`, e é isso que mantém o Subclass Sandbox (ADR 0021). Nem os testes fogem à regra: usam composição.
2. **Porque está num ficheiro à parte?** Porque dois ficheiros de testes o usam. Com uma cópia em cada um, uma mudança numa podia não chegar à outra.
3. **O `unittest` não corre isto como teste?** Não. O `discover` só procura ficheiros cujo nome começa por `test`.
