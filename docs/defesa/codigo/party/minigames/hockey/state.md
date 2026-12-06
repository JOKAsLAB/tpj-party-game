# `party/minigames/hockey/state.py`

**Em resumo:** este ficheiro descreve a fotografia de um instante do hóquei: onde estão o disco, os tacos e o power-up, e o que aconteceu, como um golo ou um toque. O desenho, a IA e o outro PC leem essa fotografia, e aqui diz-se como ela vira bytes para viajar pela rede.

O estado do hóquei: o disco, os dois tacos, o power-up e os eventos do tick. É o que o desenho desenha, o que a IA lê e o que o anfitrião manda ao outro PC 30 vezes por segundo. A parte comum (cabeçalho com o marcador e o resultado, validação, `pack`, `unpack`) está em `party/core/state.py`; aqui fica só o que é do hóquei.

O power-up no gelo também vai no estado: o tipo, num byte, e a posição (ADR 0018).

## O código, bloco a bloco

### Importações

**Problema:** o estado do hóquei reaproveita o que é comum a todos os minijogos (cabeçalho, marcador, resultado) e precisa de dizer num só sítio os tipos e os limites que usa.

```python
import struct
from dataclasses import dataclass
from enum import IntFlag
from typing import Self

from party.core.state import BodyValue, Header, MinigameId, State

NO_POWERUP: int = 0  # the kind of an empty ice; kind k > 0 is the k-th power-up type in powerups.json
POWERUP_KIND_MAX: int = 255  # the kind travels as one unsigned byte
```

- `IntFlag` é uma enumeração de bits: os valores combinam-se com `|` (`GOAL | PUCK_HIT_WALL`).
- O hóquei depende do `core`, nunca o contrário: o `core` não sabe que o hóquei existe.
- `Header` é o cabeçalho já lido, que o `unpack` da base passa ao `_from_body` (abaixo). `BodyValue` é o tipo de cada valor do corpo (um número ou bytes), definido na base ([`state.md`](../../core/state.md)).
- O `SCORE_MAX` (o maior marcador que cabe num byte) estava aqui e passou para o `party/core/state.py`, com o marcador (ADR 0021).
- `NO_POWERUP` é o tipo de "não há power-up no gelo"; o tipo 1 é o primeiro do `powerups.json`, o 2 o segundo, e assim por diante (`powerups.md`). `POWERUP_KIND_MAX` é o maior tipo que cabe num byte.

### `HockeyEvent`: o que aconteceu neste tick

**Problema:** o outro PC não vê os choques, só recebe posições, por isso tem de ser avisado do que aconteceu neste tick (golo, toque, serviço) para tocar o som certo, e dois choques no mesmo tick dão um só som.

```python
class HockeyEvent(IntFlag):
    """What happened this tick, one bit each: several hits in one tick make one sound."""

    GOAL = 1
    PUCK_HIT_PADDLE = 2
    PUCK_HIT_WALL = 4
    POWERUP_TAKEN = 8
    SERVE = 16  # the puck and the paddles were put back for a serve, in one jump
```

- Cada evento é um bit (1, 2, 4, 8, 16), e todos cabem nos 16 bits do cabeçalho.
- Servem o som e o game feel no PC que não simula. Ele não vê a colisão acontecer, só recebe posições; o evento diz-lhe "houve choque, toca o som". É a diferença entre estado e evento da P7 (p.4): a posição é estado, e dura; o choque é evento, e acontece num tick. Não é uma saída de Mealy: não sai de uma máquina de estados com transições. A única saída de Mealy do jogo é a `OUTPUTS` da IA ([`ai.md`](ai.md); #151, ADR 0062).
- Em bits, dois choques no mesmo tick dão um só bit ligado, e portanto um só som, que é o que se quer. O anfitrião manda o estado de cada tick (ADR 0027), e o convidado dá ao som cada estado por onde o desenho passou, uma vez ([`remote_state.md`](../../net/remote_state.md)). Um estado perdido por UDP leva o seu bit com ele; por isso o serviço, que tem de se ouvir sempre, lê-se do disco parado, e não do bit (ADR 0056).
- Não há "golo da esquerda" e "golo da direita": quem marcou vê-se pelo marcador.
- `POWERUP_TAKEN` (ADR 0018): o disco apanhou um power-up neste tick. O outro PC vê o power-up desaparecer, mas é o evento que lhe diz para tocar o som.
- `SERVE` (ADR 0022): neste tick, o disco e os tacos foram postos no sítio do serviço, de um salto. O desenho lê-o para não os fazer deslizar até lá (`renderer.md`), e o som do M4 e o outro PC ficam a saber do serviço pelo mesmo bit. É um evento, e não um campo, porque só é verdade num tick.

### `PuckState` e `PaddleState`

**Problema:** o disco e os tacos têm de ser lidos pela IA e viajar pela rede só com o que alguém usa: o disco leva a velocidade, que a IA usa para o prever, e o taco só a posição.

```python
@dataclass(frozen=True, slots=True)
class PuckState:
    x: float
    y: float
    vx: float
    vy: float


@dataclass(frozen=True, slots=True)
class PaddleState:
    """Only the centre: a round paddle looks the same at every angle (ADR 0020)."""

    x: float
    y: float
```

- O disco leva a posição e a velocidade. A velocidade serve à IA, que prevê a trajetória simulando a física para a frente (`design.md`); com a posição só, não sabia para onde o disco vai.
- O taco leva só a posição. É redondo e não roda (ADR 0020), e um círculo é igual em todos os ângulos. Até à #14 levava também o ângulo, sempre 0: o estado ficou 8 bytes mais pequeno, e ninguém pode ler um ângulo que não existe. A velocidade do taco não vai: nada a lê por agora.
- São imutáveis pela mesma razão que o estado: fazem parte dele.

### `PowerUpState`: o power-up no gelo

**Problema:** o power-up no gelo tem de ir no estado para o outro PC o ver, e diz-se com um número pequeno em vez de um objeto com o efeito.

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

**Problema:** é preciso juntar tudo numa só fotografia do tick e dizer como ela se escreve em bytes, para ir pela rede sempre com o mesmo tamanho.

```python
@dataclass(frozen=True, slots=True)
class HockeyState(State[HockeyEvent]):
    puck: PuckState
    paddles: tuple[PaddleState, PaddleState]
    powerup: PowerUpState = NO_POWERUP_STATE

    MINIGAME = MinigameId.HOCKEY
    EVENT_BITS = (
        HockeyEvent.GOAL | HockeyEvent.PUCK_HIT_PADDLE | HockeyEvent.PUCK_HIT_WALL | HockeyEvent.POWERUP_TAKEN
        | HockeyEvent.SERVE
    )
    BODY = struct.Struct("!4f4fB2f")  # puck x y vx vy, two paddles x y, power-up kind x y
```

- `State[HockeyEvent]` diz que os eventos do hóquei são `HockeyEvent`: o `events` do `HockeyState` tem esse tipo, e o pyright aceita `HockeyEvent.GOAL in state.events` sem conversões.
- Os campos vêm depois dos da base (`tick`, `events`, `score`, `outcome`), pela ordem em que viajam, por isso cria-se com `HockeyState(tick, events, score, outcome, puck, paddles)`.
- `paddles` é um tuplo de dois, um por jogador: o tipo diz que são sempre dois, e um tuplo, ao contrário de uma lista, não se altera.
- O marcador (`score`) estava aqui e passou para a base, com o resultado (`outcome`), porque os três minijogos os têm (ADR 0021).
- `powerup` tem um valor por omissão, o gelo vazio. Assim, quem cria estados sem power-ups (os testes do game loop e da IA) não o tem de escrever (ADR 0018).
- `EVENT_BITS` junta todos os eventos. O teste `test_every_event_has_a_known_bit` falha se alguém acrescentar um evento e se esquecer de o pôr aqui.
- `BODY`: o primeiro `4f` são os 4 `float` do disco, o segundo os 2 de cada taco (x e y), `B` o tipo do power-up e `2f` a sua posição. São 16 + 16 + 1 + 8 = 41 bytes, e com os 10 do cabeçalho o estado tem **51 bytes**, medidos com `HockeyState.packed_size()`. O estado inteiro tinha 49 bytes antes dos power-ups, 58 antes de o marcador passar para o cabeçalho e 59 antes de o ângulo dos tacos sair (#14).
- Pela rede: 51 bytes de dados, mais 8 do cabeçalho UDP (P8 p.12) e 20 do IP (P8 p.6), dão 79 bytes por pacote, longe dos 1500 do MTU da Ethernet (P8 p.7). O datagrama leva ainda à frente o byte do número da partida ([`remote_state.md`](../../net/remote_state.md)): 80 bytes, e a 60 estados por segundo (ADR 0027) cerca de 4,8 kB/s, contas feitas a partir do tamanho e não medidas na rede.
- O power-up vai em todos os estados, mesmo quando não há (tipo 0), porque o formato tem tamanho fixo (ADR 0008). São 9 bytes que às vezes não dizem nada; mandar campos opcionais pedia um formato de tamanho variável, que só compensa na Pinta.
- `float32` (`f`) tem cerca de 7 algarismos significativos. Numa arena de 1000 píxeis, o erro anda pelos 0,0001 píxeis, invisível. O erro também não se acumula: até ao M2, o PC que recebe só desenha. Se entrar a previsão do taco, ele simula só o seu taco e corrige-o a cada estado do anfitrião, que repõe os valores. O `float64` (`d`) dobrava o tamanho sem ganho. Está fora dos slides.

### `_validate`: o tipo do power-up

**Problema:** um tipo de power-up que não cabe num byte só daria erro ao empacotar, e só em rede, longe de onde está a causa.

```python
    def _validate(self) -> None:
        if not NO_POWERUP <= self.powerup.kind <= POWERUP_KIND_MAX:
            raise ValueError(
                f"power-up kind must be in [{NO_POWERUP}, {POWERUP_KIND_MAX}], got {self.powerup.kind}"
            )
```

- É a regra do hóquei que a base não conhece (ver `party/core/state.md`). Um tipo de power-up de 256 ou de -1 dava erro só no `pack`, e só em rede. Assim dá erro logo no anfitrião, onde está a causa.
- O marcador também se verificava aqui. Passou para a base com o marcador, e agora vale para todos os minijogos.

### `_body_values`: do estado aos números

**Problema:** o `struct` só escreve uma fila de números por uma ordem fixa, por isso é preciso tirar do estado os números, por essa ordem.

```python
    def _body_values(self) -> tuple[BodyValue, ...]:
        puck = self.puck
        left, right = self.paddles
        return (
            puck.x, puck.y, puck.vx, puck.vy,
            left.x, left.y,
            right.x, right.y,
            self.powerup.kind, self.powerup.x, self.powerup.y,
        )
```

- A ordem tem de ser exatamente a do `BODY`: disco, taco esquerdo, taco direito, power-up. O marcador já não vai aqui: vai no cabeçalho, que a base empacota. Se duas linhas se trocassem, o `struct` não dava erro (são todos `float`), e o taco apareceria onde está o disco. É esse engano que o teste de ida e volta apanha.

### `_from_body`: dos números ao estado

**Problema:** o outro PC recebe só números, e é preciso voltar a fazer deles um estado, pela mesma ordem e com os eventos outra vez no tipo certo.

```python
    @classmethod
    def _from_body(cls, header: Header, values: tuple[BodyValue, ...]) -> Self:
        px, py, pvx, pvy, lx, ly, rx, ry, kind, ux, uy = values
        return cls(
            header.tick,
            HockeyEvent(header.events),
            header.score,
            header.outcome,
            PuckState(px, py, pvx, pvy),
            (PaddleState(lx, ly), PaddleState(rx, ry)),
            PowerUpState(int(kind), ux, uy),
        )
```

- O contrário do anterior, pela mesma ordem. Desempacotar em 11 nomes dá erro se vierem mais ou menos valores.
- O `header` é o cabeçalho que o `unpack` da base já leu: o tick, os eventos, o marcador e o resultado. O hóquei só os passa ao estado, pela ordem dos campos.
- `HockeyEvent(header.events)` transforma o número que chegou outra vez num `HockeyEvent`. Sem isso, no anfitrião `events` seria um `HockeyEvent` e no outro PC um `int`, e `HockeyEvent.GOAL in state.events` dava `TypeError` só no outro PC. O teste `test_decoded_events_work_like_the_hosts` verifica isto.
- O `struct` já devolve o tipo do power-up como `int`; o `int()` é para o verificador de tipos, que só sabe que cada valor é um `BodyValue` (um número ou bytes).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Estado e evento | P7 p.4 | `HockeyEvent`: o que aconteceu neste tick, ao lado das posições |
| Protocolo binário | P8 p.20 | `BODY` |
| MTU, cabeçalhos IP e UDP | P8 pp.6–7, p.12 | 51 bytes de estado, 80 no datagrama IP com o byte da partida |
| Type Object, o objeto com tipo | P4 pp.30–31 | `PowerUpState.kind` |
| Double Buffer | P4 p.23 | estado imutável (ver `party/core/state.md`) |

Fora dos slides: `IntFlag`, a precisão do `float32`, as contas de banda.

## Perguntas que o docente pode fazer

1. **Quantos bytes tem um estado do hóquei, e cabe num pacote?** 51 bytes de estado (10 de cabeçalho e 41 de corpo). O datagrama leva à frente o byte do número da partida e ainda os cabeçalhos UDP (8, P8 p.12) e IP (20, p.6): 80 bytes ao todo. O MTU da Ethernet é 1500 (p.7), por isso nunca se fragmenta.
2. **Porque `float32` e não `float64`?** Metade do tamanho, e a precisão chega: o erro é de décimas de milésima de píxel. O PC que recebe só desenha, ou, com previsão, corrige o seu taco a cada estado, por isso o erro não se acumula.
3. **Para que servem os eventos, se o outro PC já recebe as posições?** Para o som e os efeitos. Com as posições só, ele teria de adivinhar que houve um choque. A posição é estado; o choque é evento (P7 p.4).
4. **Porque bits e não uma lista de eventos?** Tamanho fixo, sem limite a gerir, e dois choques no mesmo tick dão um som só. Juntam-se vários ticks com um `|`.
5. **E se o pacote com o golo se perder?** Perde-se o som desse golo, mas o marcador vem no cabeçalho de todos os estados, por isso o golo conta na mesma. O mesmo vale para o fim da partida, que vai no resultado.
6. **Porque é que o disco leva a velocidade e os tacos não?** A IA precisa da velocidade do disco para prever onde ele vai. A dos tacos ninguém lê por agora; entra quando fizer falta.
7. **O que acontece se trocarem a ordem dos campos no `_body_values`?** O `struct` não dá erro, porque são todos `float`, e o jogo desenha os objetos no sítio errado. O teste de ida e volta compara o estado inteiro e apanha isso.
8. **Porque é que o power-up vai em todos os estados, mesmo quando não há?** Porque o formato tem tamanho fixo (ADR 0008): o tipo 0 quer dizer "nenhum". São 9 bytes; um formato de tamanho variável só compensa na Pinta.
9. **Porque tiraram o ângulo dos tacos, se eram só 8 bytes?** Porque o formato descreve o jogo. O taco é redondo e não roda (ADR 0020), por isso o ângulo era sempre 0: um campo que nada lê, e que um dia alguém leria como se valesse alguma coisa. Os 8 bytes a menos (59 para 51) vêm por acréscimo. Mudar o formato obrigou a subir a versão do protocolo, para dois jogos de versões diferentes não se juntarem ([`lobby.md`](../../net/lobby.md)).
