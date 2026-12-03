# `party/minigames/petanque/state.py`

**Em resumo:** a fotografia de um tick da petanca: de quem é a vez, para onde aponta, quanto carregou, quantas bolas faltam a cada um, onde está o bolim e onde estão as bolas em jogo. O desenho, a IA e o outro PC só veem isto. Cabe sempre em 110 bytes.

## A ideia, sem código

Pensa no marcador de um jogo de petanca num café: alguém aponta num papel de quem é a vez, quantas bolas tem ainda cada equipa e onde ficou cada bola. Quem chega a meio percebe o jogo só pelo papel. O `PetanqueState` é esse papel, tirado 60 vezes por segundo.

## O código, bloco a bloco

### Constantes e formato binário

**Problema:** o estado tem de ter sempre o mesmo tamanho em bytes, para seguir pela rede num datagrama, e precisa de saber quantas bolas pode haver.

```python
BALLS_PER_SEAT: int = 3  # design.md: each player has three balls a round
MAX_BALLS: int = BALLS_PER_SEAT * PLAYERS  # the state has a slot for each
CHARGE_MIN: float = 0.0  # a tap
CHARGE_MAX: float = 1.0  # a full charge

_TURN: str = "2B2f2B"  # phase, thrower, the thrower's aim and charge, each seat's balls left
_JACK: str = "2f?"  # x, y, still on the field
_BALL: str = "B3f"  # seat, x, y, z
```

- **`BALLS_PER_SEAT`:** três bolas por jogador e por ronda, como diz o `design.md`. Com dois jogadores, há no máximo 6 bolas em jogo (`MAX_BALLS`).
- **A carga** vai de 0 (um toque) a 1 (carga cheia).
- **As letras do `struct`** dizem o tipo de cada número em bytes (o `bases.md` explica o `struct`): `B` é um byte sem sinal (0 a 255), `f` um real de 4 bytes, `?` um booleano. `2B2f2B` são a fase e quem lança, a pontaria e a carga, e as bolas que faltam a cada lugar.

### `Phase`: as três fases da ronda

**Problema:** o mesmo tick faz coisas diferentes conforme a ronda espera um lançamento, tem bolas a rolar ou acabou.

```python
class Phase(IntEnum):
    AIMING = 0  # the thrower turns the aim and charges; the other seat waits
    MOVING = 1  # a ball flies or something still rolls; nobody plays
    ROUND_OVER = 2  # every ball has stopped and the round's points are given; a pause, then the next round
```

- É uma **máquina de estados pequena** (o DFA da P5 p.8): três estados, e só a simulação muda de um para outro. Quem desenha lê a fase para saber o que mostrar: a mira só na AIMING, o anel dos pontos só na ROUND_OVER.
- `IntEnum` porque segue pela rede como um número (um byte).

### `PetanqueEvent`: o que aconteceu neste tick

**Problema:** o som e o ecrã precisam de saber que uma bola saiu, caiu, bateu ou foi para fora, mesmo que o momento tenha passado entre dois frames.

```python
class PetanqueEvent(IntFlag):
    """What happened this tick, one bit each: several hits of one kind in one tick make one sound."""

    THROW = 1  # a ball left the throwing circle
    LAND = 2  # a ball touched the ground and started to roll
    OUT = 4  # a ball or the jack left the field and is out of the round
    UNDO = 8  # the field went back to before a throw (#38)
    BALL_HIT = 16  # two balls hit each other
    JACK_HIT = 32  # a ball and the jack hit each other
    STONE_HIT = 64  # a ball or the jack hit a stone
```

- Um bit por acontecimento, como no hóquei e na Pinta: no mesmo tick podem acontecer vários, e somam-se com `|`.
- **`UNDO`** (#38): o jogador desfez o seu último lançamento, e o campo voltou atrás ([`simulation.md`](simulation.md)). Cabe no mesmo byte dos eventos, e o tamanho do estado não muda.
- **Os três choques** (#44): bola contra bola, contra o bolim, e bola ou bolim contra uma pedra. O `_hits` da simulação liga-os a partir dos contactos da física ([`simulation.md`](simulation.md)). Três choques do mesmo tipo no mesmo tick dão um bit, e por isso um som. Os eventos ocupam agora 7 dos 8 bits do byte do cabeçalho; o tamanho do estado continua igual.
- **Dois tipos de bit.** `THROW`, `LAND`, `OUT` e `UNDO` são factos de um tick: acontecem num tick e acabam. Os choques podem ficar ligados vários ticks seguidos, quando as bolas amontoadas passam o choque umas às outras. Os sons tratam-nos de maneira diferente ([`sounds.md`](sounds.md)).

### `JackState` e `BallState`

**Problema:** o bolim e cada bola precisam de poucos números, e de nada mais.

```python
@dataclass(frozen=True, slots=True)
class JackState:
    x: float
    y: float
    in_play: bool = True
```

- O bolim tem posição e um booleano: se saiu do campo, a ronda é nula (ADR 0045).
- A `BallState` tem o lugar do dono, a posição da sombra no chão (`x`, `y`) e a altura `z`, que é 0 depois de cair. É a mesma ideia da Pinta (ADR 0036): a sombra diz onde a bola está por cima do chão.
- `frozen=True` torna-os imutáveis: o desenho e a IA não conseguem mudar o estado por engano (ADR 0008).

### `PetanqueState`: o estado inteiro

**Problema:** juntar tudo num só objeto, com o cabeçalho comum aos três minijogos.

```python
    phase: Phase
    thrower: int
    aim: float
    charge: float
    balls_left: tuple[int, int]
    jack: JackState
    balls: tuple[BallState, ...]

    MINIGAME = MinigameId.PETANQUE
    EVENT_BITS = (
        PetanqueEvent.THROW | PetanqueEvent.LAND | PetanqueEvent.OUT | PetanqueEvent.UNDO
        | PetanqueEvent.BALL_HIT | PetanqueEvent.JACK_HIT | PetanqueEvent.STONE_HIT
    )
    BODY = struct.Struct(f"!{_TURN}{_JACK}B{_BALL * MAX_BALLS}")
```

- Herda de `State` (`core/state.py`): o tick, os eventos, o placar e o resultado vêm do cabeçalho comum.
- **`aim` e `charge` são só de quem lança.** Quem espera não tem nada a mostrar.
- **`EVENT_BITS`** junta todos os bits que existem. O cabeçalho comum recusa um estado com um bit ligado que não esteja aqui ([`core/state.md`](../../core/state.md)): por isso os três choques novos (#44) tiveram de entrar, e o teste `test_the_hit_bits_survive` prova que passam pelo `pack` e pelo `unpack`.
- **`balls_left`** conta o que cada lugar ainda pode lançar. Uma bola que saiu do campo deixa `balls`, mas conta como lançada.
- **`BODY`:** a fase e a vez, o bolim, um byte com quantas bolas há, e 6 lugares de bola. Os lugares vazios vão a zeros (`EMPTY_BALL`), por isso o estado tem sempre 100 bytes de corpo e 110 com o cabeçalho, muito abaixo dos 1472 de um datagrama (P8 p.7).

### `_validate`: estados impossíveis

**Problema:** um estado com uma carga de 1,5 ou uma bola debaixo do chão é um erro, e deve rebentar onde nasce.

```python
    def _validate(self) -> None:
        if not 0 <= self.thrower < PLAYERS:
            raise ValueError(f"thrower must be in [0, {PLAYERS - 1}], got {self.thrower}")
        if not CHARGE_MIN <= self.charge <= CHARGE_MAX:
            raise ValueError(f"charge must be in [{CHARGE_MIN}, {CHARGE_MAX}], got {self.charge}")
```

- A base chama o `_validate` ao criar o estado. Recusa também mais bolas por lançar do que 3, mais de 6 bolas, uma bola sem lugar e uma bola com `z` negativo.

### `_body_values` e `_from_body`: para bytes e de volta

**Problema:** o número de bolas muda, mas o formato é fixo.

```python
        for slot in range(MAX_BALLS):
            ball = self.balls[slot] if slot < len(self.balls) else EMPTY_BALL
            values += (ball.seat, ball.x, ball.y, ball.z)
```

- Ao empacotar, enche os 6 lugares: as bolas reais primeiro, e a `EMPTY_BALL` no resto.

**Problema:** do outro lado, tirar dos números só as bolas que estavam em jogo.

```python
        for _ in range(int(count)):
            seat, x, y, z = numbers[at:at + _BALL_VALUES]
            balls.append(BallState(int(seat), x, y, z))
            at += _BALL_VALUES
```

- `_FIXED_VALUES` (10) são os valores antes dos lugares das bolas: os seis da vez, os três do bolim e a contagem. `_BALL_VALUES` (4) são os de cada lugar: dono, x, y e altura.
- Ao desempacotar, lê só as `count` primeiras e ignora os lugares vazios. Assim o estado que chega é igual ao que partiu, com o mesmo número de bolas.
- `Phase(int(phase))` rebenta com uma fase que não existe: um datagrama estragado não passa.

## Porquê assim, e o que ficou de fora

- **Tamanho fixo, com lugares vazios,** em vez de um tamanho que muda com as bolas. É o que o hóquei e a Pinta fazem: quem recebe sabe sempre quantos bytes ler, e o teste confirma os 110.
- **A sombra e a altura,** em vez de uma posição no ar: o desenho põe a sombra no chão e a bola acima dela, como na Pinta (ADR 0036).
- **A pontaria só de quem lança:** guardar as duas não serve a ninguém, porque só um joga de cada vez.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Máquina de estados (DFA) | P5 p.8 | `Phase`: AIMING, MOVING, ROUND_OVER |
| Double Buffer | P4 p.23 | o estado imutável que o desenho lê entre dois ticks |
| Protocolo binário e MTU | P8 p.7 | 110 bytes fixos, num só datagrama |

## O que dizer na defesa

- "O estado da petanca é imutável e tem sempre 110 bytes: tem lugar para as 6 bolas, e os lugares das que não estão em jogo vão a zeros. Leva a fase da ronda, que é uma máquina de estados de três estados."
- "Uma bola fora sai da lista, mas conta como lançada: por isso o estado guarda também as bolas que faltam a cada um."

## Perguntas que o docente pode fazer

1. **Porque é que o estado não muda de tamanho com as bolas?** Quem recebe lê sempre 110 bytes e não precisa de um comprimento. Seis lugares de 13 bytes custam pouco.
2. **Porque é que a pontaria é só uma?** Só lança um de cada vez; o outro espera e não tem mira.
3. **O que acontece se chegar uma fase 7?** `Phase(7)` dá `ValueError` e o datagrama é recusado.

Testes: [`tests/test_petanque_state.py`](../../../tests/test_petanque_state.md).
