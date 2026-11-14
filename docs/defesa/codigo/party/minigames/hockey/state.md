# `party/minigames/hockey/state.py`

O estado do hóquei: o disco, os dois tacos, o marcador e os eventos do tick. É o que o desenho desenha, o que a IA lê e o que o anfitrião manda ao outro PC 30 vezes por segundo. A parte comum (cabeçalho, validação, `pack`, `unpack`) está em `party/core/state.py`; aqui fica só o que é do hóquei.

Os power-ups entram neste estado quando forem feitos (tarefa do Type Object); o formato cresce nessa altura.

## O código, bloco a bloco

### Importações

```python
import struct
from dataclasses import dataclass
from enum import IntFlag
from typing import Self

from party.core.state import MinigameId, State

SCORE_MAX: int = 255  # a score travels as one unsigned byte
NO_POWERUP: int = 0  # the kind of an empty ice; kind k > 0 is the k-th power-up type in powerups.json
POWERUP_KIND_MAX: int = 255  # the kind travels as one unsigned byte
```

- `IntFlag` é uma enumeração de bits: os valores combinam-se com `|` (`GOAL | PUCK_HIT_WALL`).
- O hóquei depende do `core`, nunca o contrário: o `core` não sabe que o hóquei existe.
- `SCORE_MAX` é o maior marcador que cabe num byte. O jogo acaba aos 5; este é o limite do formato, não uma regra do jogo.
- `NO_POWERUP` é o tipo de "não há power-up no gelo"; o tipo 1 é o primeiro do `powerups.json`, o 2 o segundo, e assim por diante (`powerups.md`). `POWERUP_KIND_MAX` é o maior tipo que cabe num byte.

### `HockeyEvent`: o que aconteceu neste tick

```python
class HockeyEvent(IntFlag):
    """What happened this tick, one bit each: several hits in one tick make one sound."""

    GOAL = 1
    PUCK_HIT_PADDLE = 2
    PUCK_HIT_WALL = 4
    POWERUP_TAKEN = 8
```

- Cada evento é um bit (1, 2, 4, depois 8, 16…), e todos cabem nos 16 bits do cabeçalho.
- Servem o som e o game feel no PC que não simula. Ele não vê a colisão acontecer, só recebe posições; o evento diz-lhe "houve choque, toca o som". É uma saída de Mealy (P5 pp.14–15): sai na transição, e não do estado em que se está. O sprite da IA, que depende só do estado, é Moore.
- Em bits, dois choques no mesmo tick dão um só bit ligado, e portanto um só som, que é o que se quer. Também se juntam vários ticks com `|`, o que vai fazer falta no M2: a simulação corre a 60 ticks por segundo e o estado vai a 30, por isso o anfitrião junta com `|` os eventos desde o último estado enviado. Sem isso, os eventos dos ticks que não se mandam nunca chegavam ao outro PC (ADR 0008).
- Não há "golo da esquerda" e "golo da direita": quem marcou vê-se pelo marcador.
- `POWERUP_TAKEN` (ADR 0018): o disco apanhou um power-up neste tick. O outro PC vê o power-up desaparecer, mas é o evento que lhe diz para tocar o som.

### `PuckState` e `PaddleState`

```python
@dataclass(frozen=True, slots=True)
class PuckState:
    x: float
    y: float
    vx: float
    vy: float


@dataclass(frozen=True, slots=True)
class PaddleState:
    x: float
    y: float
    angle: float
```

- O disco leva a posição e a velocidade. A velocidade serve à IA, que prevê a trajetória simulando a física para a frente (`design.md`); com a posição só, não sabia para onde o disco vai.
- O taco leva a posição e o ângulo, em radianos, porque roda para apontar. A velocidade do taco não vai: nada a lê por agora.
- São imutáveis pela mesma razão que o estado: fazem parte dele.

### `PowerUpState`: o power-up no gelo

```python
@dataclass(frozen=True, slots=True)
class PowerUpState:
    """The power-up on the ice, if any. It names its type by number, which fits one byte."""

    kind: int
    x: float
    y: float


NO_POWERUP_STATE: PowerUpState = PowerUpState(NO_POWERUP, 0.0, 0.0)
```

- É o objeto com tipo do Type Object dos power-ups (P4 pp.30–31; `powerups.md`): diz de que tipo é, por número, e onde está. O número cabe num byte e quer dizer o mesmo nos dois PCs, que leem o mesmo `powerups.json`.
- `NO_POWERUP_STATE` é o "gelo vazio": tipo 0. Como é imutável, um só objeto serve para todos os estados sem power-up.

### `HockeyState`: o estado e o seu formato

```python
@dataclass(frozen=True, slots=True)
class HockeyState(State[HockeyEvent]):
    puck: PuckState
    paddles: tuple[PaddleState, PaddleState]
    score: tuple[int, int]
    powerup: PowerUpState = NO_POWERUP_STATE

    MINIGAME = MinigameId.HOCKEY
    EVENT_BITS = (
        HockeyEvent.GOAL | HockeyEvent.PUCK_HIT_PADDLE | HockeyEvent.PUCK_HIT_WALL | HockeyEvent.POWERUP_TAKEN
    )
    BODY = struct.Struct("!4f6f2BB2f")  # puck x y vx vy, two paddles x y angle, two scores, power-up kind x y
```

- `State[HockeyEvent]` diz que os eventos do hóquei são `HockeyEvent`: o `events` do `HockeyState` tem esse tipo, e o pyright aceita `HockeyEvent.GOAL in state.events` sem conversões.
- Os campos vêm depois dos da base (`tick`, `events`), por isso cria-se com `HockeyState(tick, events, puck, paddles, score)`.
- `paddles` e `score` são tuplos de dois, um por jogador: o tipo diz que são sempre dois, e um tuplo, ao contrário de uma lista, não se altera.
- `powerup` tem um valor por omissão, o gelo vazio. Assim, quem cria estados sem power-ups (os testes do game loop e da IA) continua a escrever `HockeyState(tick, events, puck, paddles, score)` (ADR 0018).
- `EVENT_BITS` junta todos os eventos. O teste `test_every_event_has_a_known_bit` falha se alguém acrescentar um evento e se esquecer de o pôr aqui.
- `BODY`: `4f` são os 4 `float` do disco, `6f` os 3 de cada taco, `2B` os dois marcadores (um byte cada, de 0 a 255; o jogo acaba aos 5), `B` o tipo do power-up e `2f` a sua posição. São 16 + 24 + 2 + 1 + 8 = 51 bytes, e com os 7 do cabeçalho o estado tem **58 bytes**, medidos com `HockeyState.packed_size()`. Antes dos power-ups eram 49.
- Pela rede: 58 bytes de dados, mais 8 do cabeçalho UDP (P8 p.12) e 20 do IP (P8 p.6), dão 86 bytes por pacote, longe dos 1500 do MTU da Ethernet (P8 p.7). A 30 pacotes por segundo são cerca de 2,6 kB/s, contas feitas a partir do tamanho e não medidas na rede.
- O power-up vai em todos os estados, mesmo quando não há (tipo 0), porque o formato tem tamanho fixo (ADR 0008). São 9 bytes que às vezes não dizem nada; mandar campos opcionais pedia um formato de tamanho variável, que só compensa na Pinta.
- `float32` (`f`) tem cerca de 7 algarismos significativos. Numa arena de 1000 píxeis, o erro anda pelos 0,0001 píxeis, invisível. O erro também não se acumula: até ao M2, o PC que recebe só desenha. Se entrar a previsão do taco, ele simula só o seu taco e corrige-o a cada estado do anfitrião, que repõe os valores. O `float64` (`d`) dobrava o tamanho sem ganho. Está fora dos slides.

### `_validate`: o marcador e o tipo do power-up

```python
    def _validate(self) -> None:
        if not all(0 <= points <= SCORE_MAX for points in self.score):
            raise ValueError(f"scores must be in [0, {SCORE_MAX}], got {self.score}")
        if not NO_POWERUP <= self.powerup.kind <= POWERUP_KIND_MAX:
            raise ValueError(
                f"power-up kind must be in [{NO_POWERUP}, {POWERUP_KIND_MAX}], got {self.powerup.kind}"
            )
```

- São as regras do hóquei que a base não conhece (ver `party/core/state.md`). Um marcador ou um tipo de power-up de 256 ou de -1 dava erro só no `pack`, e só em rede. Assim dá erro logo no anfitrião, onde está a causa.

### `_body_values`: do estado aos números

```python
    def _body_values(self) -> tuple[float | int, ...]:
        puck = self.puck
        left, right = self.paddles
        return (
            puck.x, puck.y, puck.vx, puck.vy,
            left.x, left.y, left.angle,
            right.x, right.y, right.angle,
            *self.score,
            self.powerup.kind, self.powerup.x, self.powerup.y,
        )
```

- A ordem tem de ser exatamente a do `BODY`: disco, taco esquerdo, taco direito, marcadores, power-up. Se duas linhas se trocassem, o `struct` não dava erro (são todos `float`), e o taco apareceria onde está o disco. É esse engano que o teste de ida e volta apanha.

### `_from_body`: dos números ao estado

```python
    @classmethod
    def _from_body(cls, tick: int, events: int, values: tuple[float | int, ...]) -> Self:
        px, py, pvx, pvy, lx, ly, la, rx, ry, ra, left_score, right_score, kind, ux, uy = values
        return cls(
            tick,
            HockeyEvent(events),
            PuckState(px, py, pvx, pvy),
            (PaddleState(lx, ly, la), PaddleState(rx, ry, ra)),
            (int(left_score), int(right_score)),
            PowerUpState(int(kind), ux, uy),
        )
```

- O contrário do anterior, pela mesma ordem. Desempacotar em 15 nomes dá erro se vierem mais ou menos valores.
- `HockeyEvent(events)` transforma o número que chegou outra vez num `HockeyEvent`. Sem isso, no anfitrião `events` seria um `HockeyEvent` e no outro PC um `int`, e `HockeyEvent.GOAL in state.events` dava `TypeError` só no outro PC. O teste `test_decoded_events_work_like_the_hosts` verifica isto.
- O `struct` já devolve os marcadores como `int`; o `int()` é para o verificador de tipos, que só sabe que os valores são `float | int`.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Saídas de Mealy e de Moore | P5 pp.14–15 | `HockeyEvent`: o som sai na transição |
| Protocolo binário | P8 p.20 | `BODY` |
| MTU, cabeçalhos IP e UDP | P8 pp.6–7, p.12 | 58 bytes de dados, 86 no fio |
| Type Object, o objeto com tipo | P4 pp.30–31 | `PowerUpState.kind` |
| Double Buffer | P4 p.23 | estado imutável (ver `party/core/state.md`) |

Fora dos slides: `IntFlag`, a precisão do `float32`, as contas de banda.

## Perguntas que o docente pode fazer

1. **Quantos bytes tem um estado do hóquei, e cabe num pacote?** 58 bytes de dados (49 antes dos power-ups), 86 com os cabeçalhos UDP (8, P8 p.12) e IP (20, p.6). O MTU da Ethernet é 1500 (p.7), por isso nunca se fragmenta.
2. **Porque `float32` e não `float64`?** Metade do tamanho, e a precisão chega: o erro é de décimas de milésima de píxel. O PC que recebe só desenha, ou, com previsão, corrige o seu taco a cada estado, por isso o erro não se acumula.
3. **Para que servem os eventos, se o outro PC já recebe as posições?** Para o som e os efeitos. Com as posições só, ele teria de adivinhar que houve um choque. É uma saída de Mealy (P5 pp.14–15).
4. **Porque bits e não uma lista de eventos?** Tamanho fixo, sem limite a gerir, e dois choques no mesmo tick dão um som só. Juntam-se vários ticks com um `|`.
5. **E se o pacote com o golo se perder?** Perde-se o som desse golo, mas o marcador vem em todos os estados, por isso o golo conta na mesma.
6. **Porque é que o disco leva a velocidade e os tacos não?** A IA precisa da velocidade do disco para prever onde ele vai. A dos tacos ninguém lê por agora; entra quando fizer falta.
7. **O que acontece se trocarem a ordem dos campos no `_body_values`?** O `struct` não dá erro, porque são todos `float`, e o jogo desenha os objetos no sítio errado. O teste de ida e volta compara o estado inteiro e apanha isso.
8. **Porque é que o power-up vai em todos os estados, mesmo quando não há?** Porque o formato tem tamanho fixo (ADR 0008): o tipo 0 quer dizer "nenhum". São 9 bytes; um formato de tamanho variável só compensa na Pinta.
