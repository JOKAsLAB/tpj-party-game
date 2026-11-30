# `party/minigames/paint/state.py`

**Em resumo:** a fotografia de um tick da Pinta. Diz onde está cada jogador, para onde aponta e quanto já carregou, quanto tempo falta, que bolas e que gotas estão no ar e de que cor está cada casa do chão. É o que o desenho, a IA e, mais tarde, o outro PC leem.

## A ideia, sem código

Pensa num tabuleiro de xadrez com 40 × 30 casas, onde cada casa só pode estar limpa, vermelha ou azul. Para dizer como está o tabuleiro, basta uma lista de 1200 letras, uma por casa. A fotografia da Pinta é isso, mais os dois jogadores, o relógio e as bolas e as gotas que ainda não caíram.

A parte comum a todos os minijogos (tick, eventos, marcador, resultado) está no `State` base ([`state.md`](../../core/state.md)). Este ficheiro acrescenta só o que é da Pinta, como o `hockey/state.py` faz para o hóquei.

## O código, bloco a bloco

### Importações e constantes do formato

**Problema:** o tamanho do chão e o número de bolas e de gotas no ar têm de ser fixos, para o estado ter sempre o mesmo tamanho em bytes.

```python
COLUMNS: int = 40  # the floor is a grid of cells, 40 across
ROWS: int = 30  # and 30 down
CELLS: int = COLUMNS * ROWS  # each one byte in the state: who painted it last
NO_PAINT: int = 0  # a bare cell; seat s paints with `paint_of(s)`
MAX_BALLS_PER_SEAT: int = 4  # balls of one seat in the air at once
MAX_BALLS: int = MAX_BALLS_PER_SEAT * PLAYERS  # the state has a slot for each
MAX_DROPS: int = 18  # drops in the air at once: three splashes; with them the state still fits one datagram

_PLAYER: str = "4f"  # x, y, aim, charge
_BALL: str = "B3f"  # seat, x, y, z
_DROP: str = "B2HB"  # seat, x, y, z, in whole world units: 6 bytes, where floats would take 13


def paint_of(seat: int) -> int:
    """The byte a cell holds once `seat` has painted it: 1 for seat 0, 2 for seat 1."""
    return seat + 1
```

- **A grelha:** 40 × 30 = 1200 casas. Cada casa tem 20 × 20 unidades do mundo, por isso a grelha cobre a arena de 800 × 600, a mesma janela do hóquei (`simulation.py`).
- **Um byte por casa:** 0 é limpa, 1 é a tinta do lugar 0, 2 a do lugar 1. `paint_of` faz a conta num sítio só.
- **As bolas no ar:** no máximo 4 por jogador. O `simulation.py` garante-o com o intervalo entre disparos, e um teste prende essa relação.
- **As gotas no ar:** no máximo 18, as de três salpicos de 6. É o que cabe: com 18 gotas de 6 bytes, o estado fica em 1460 bytes, abaixo dos 1472 de um datagrama (bloco do `PaintState`). A simulação não faz mais do que isto ([`simulation.md`](simulation.md)).
- `_PLAYER`, `_BALL` e `_DROP` são pedaços do formato `struct` ([bases: Bytes e struct](../../../../bases.md#bytes-e-struct)): `4f` são quatro números de vírgula de 4 bytes; `B3f` é um byte e três números; `B2HB` é um byte, dois inteiros sem sinal de 2 bytes (0 a 65 535) e outro byte.

### Os eventos e as partes do estado

**Problema:** o som e o desenho precisam de saber o que aconteceu neste tick, e o estado precisa de peças com nome.

```python
class PaintEvent(IntFlag):
    """What happened this tick, one bit each: several splats in one tick make one sound."""

    SHOT = 1  # a ball left a player
    SPLAT = 2  # a ball landed and painted the floor
    DRIP = 4  # a drop of a splash landed and painted the floor


@dataclass(frozen=True, slots=True)
class PlayerState:
    x: float
    y: float
    aim: float
    charge: float


@dataclass(frozen=True, slots=True)
class BallState:
    seat: int
    x: float
    y: float
    z: float


EMPTY_BALL: BallState = BallState(0, 0.0, 0.0, 0.0)  # fills the slots of the balls that are not in the air


@dataclass(frozen=True, slots=True)
class DropState:
    seat: int
    x: int
    y: int
    z: int


EMPTY_DROP: DropState = DropState(0, 0, 0, 0)  # fills the slots of the drops that are not in the air
```

- **`PaintEvent`** são interruptores, um bit cada, como no hóquei ([bases: Enum](../../../../bases.md#enum-intenum-e-intflag)): `SHOT` quando sai uma bola, `SPLAT` quando uma cai e pinta, `DRIP` quando uma gota cai e pinta.
- **`PlayerState`:** o centro do jogador, a pontaria em radianos (0 é para a direita; cresce no sentido dos ponteiros do relógio, porque no ecrã o y cresce para baixo) e a carga, de 0 (um toque) a 1 (carga cheia).
- **`BallState`:** de quem é a bola, onde está a sombra (x, y) e a que altura voa (z). O x e o y são a sombra, como no `Body` (ADR 0036).
- **`EMPTY_BALL`** enche os lugares das bolas que não existem, para o formato ter sempre o mesmo tamanho.
- **`DropState`:** uma gota, como uma bola, mas em inteiros. Uma gota é um ponto no ecrã, e meio píxel não se vê. Em `float`, cada gota ocupava 13 bytes; em inteiros, 6. As 18 de `float` não cabiam no datagrama. Na simulação, as gotas são arrays ([`drops.md`](drops.md)); o estado leva-as como objetos, porque é uma fotografia imutável. **`EMPTY_DROP`** enche os lugares vazios.
- `frozen=True`: ninguém muda uma fotografia depois de tirada ([bases: Dataclasses](../../../../bases.md#dataclasses)).

### `Ink` e `INKS`: um objeto por tinta, partilhado por todas as casas

**Problema:** a simulação tem de saber a quem conta cada casa, e guardar isso em cada uma das 1200 era repetir os mesmos dados.

```python
@dataclass(frozen=True, slots=True)
class Ink:
    byte: int
    owner: int | None


INKS: tuple[Ink, ...] = (Ink(NO_PAINT, None), *(Ink(paint_of(seat), seat) for seat in range(PLAYERS)))  # by byte
```

- **É o Flyweight da P4 pp.8–11** ([`p04_padroes.md`](../../../../p04_padroes.md#flyweight-pp811)). O `Ink` guarda o que todas as casas de uma tinta têm igual, o estado intrínseco: o byte e o dono. Há três, um por tinta.
- **A casa guarda só o byte**, que é o índice do seu `Ink` na tabela, como o mapa do slide p.11 guarda uma referência a um de três terrenos. O lugar da casa na grelha é o estado extrínseco.
- **`owner`:** o lugar a que a casa conta, ou `None` no chão limpo. O `*(...)` desembrulha os dois `Ink` dos lugares dentro do tuplo, a seguir ao do chão.
- **`frozen=True`:** um objeto partilhado não pode mudar, ou mudava todas as casas de uma vez.

### `PaintState`: os campos e o formato

**Problema:** a fotografia tem de caber num datagrama UDP e de dizer que o marcador é uma percentagem.

```python
@dataclass(frozen=True, slots=True)
class PaintState(State[PaintEvent]):
    players: tuple[PlayerState, PlayerState]
    ticks_left: int
    balls: tuple[BallState, ...]
    drops: tuple[DropState, ...]
    floor: bytes

    MINIGAME = MinigameId.PAINT
    EVENT_BITS = PaintEvent.SHOT | PaintEvent.SPLAT | PaintEvent.DRIP
    # two players, the ticks left, the count of balls and every ball's slot, the same for the drops, then the floor
    BODY = struct.Struct(f"!{_PLAYER * PLAYERS}IB{_BALL * MAX_BALLS}B{_DROP * MAX_DROPS}{CELLS}s")
    SCORE_KIND = ScoreKind.PERCENT
```

- **O corpo, em bytes:** os dois jogadores (2 × 16), os ticks que faltam (`I`, 4), quantas bolas há (`B`, 1), os 8 lugares das bolas (8 × 13), quantas gotas há (`B`, 1), os 18 lugares das gotas (18 × 6) e o chão (`1200s`, uma fila de 1200 bytes). Dá 1450 bytes; com os 10 do cabeçalho, 1460. Antes das gotas (#24) eram 1351.
- **Cabe num datagrama:** o máximo sem fragmentar é 1472 bytes (MTU de 1500, P8 p.7, menos os cabeçalhos IP e UDP). Um teste confirma-o. Mandar só as casas que mudaram é a #32 (P8 p.20).
- **`1200s`** é o campo de bytes que o contrato passou a aceitar (ADR 0038). Com 1200 números `B`, cada estado teria 1200 valores para validar e empacotar um a um; assim, o `struct` copia-os de uma vez.
- **`SCORE_KIND = ScoreKind.PERCENT`:** o marcador é a parte do chão de cada um, de 0 a 100. Os eventos não tomam a subida por um golo, e o HUD escreve «%» (ADR 0037).
- **`ticks_left`** são os ticks até ao fim. O desenho mostra-os em segundos.

### `_validate`: o que não pode existir

**Problema:** um estado feito por engano, ou vindo estragado da rede, tem de dar erro logo.

```python
    def _validate(self) -> None:
        if self.ticks_left < 0:
            raise ValueError(f"ticks_left must not be negative, got {self.ticks_left}")
        if len(self.balls) > MAX_BALLS:
            raise ValueError(f"at most {MAX_BALLS} balls fly at once, got {len(self.balls)}")
        if not all(0 <= ball.seat < PLAYERS for ball in self.balls):
            raise ValueError(f"every ball needs a seat in [0, {PLAYERS - 1}]")
        if len(self.drops) > MAX_DROPS:
            raise ValueError(f"at most {MAX_DROPS} drops fly at once, got {len(self.drops)}")
        if not all(0 <= drop.seat < PLAYERS for drop in self.drops):
            raise ValueError(f"every drop needs a seat in [0, {PLAYERS - 1}]")
        if len(self.floor) != CELLS:
            raise ValueError(f"the floor has {CELLS} cells, got {len(self.floor)}")
        if max(self.floor) > paint_of(PLAYERS - 1):
            raise ValueError(f"unknown paint {max(self.floor)} on the floor")
```

- O tick, os eventos, o marcador e os NaN já os verifica a base. Aqui ficam as regras da Pinta: relógio não negativo, bolas ou gotas a mais, bolas ou gotas de um lugar que não existe, chão com o tamanho errado ou com uma tinta que não existe (3 ou mais).
- `max(self.floor)` percorre os 1200 bytes em C, numa só chamada: é barato, mesmo em cada tick.

### `_body_values` e `_from_body`: para bytes e de volta

**Problema:** a base empacota o corpo a partir de uma fila de valores, e reconstrói o estado a partir dela. Só a Pinta sabe a ordem dos seus.

```python
    def _body_values(self) -> tuple[BodyValue, ...]:
        values: list[BodyValue] = []
        for player in self.players:
            values += (player.x, player.y, player.aim, player.charge)
        values += (self.ticks_left, len(self.balls))
        for slot in range(MAX_BALLS):
            ball = self.balls[slot] if slot < len(self.balls) else EMPTY_BALL
            values += (ball.seat, ball.x, ball.y, ball.z)
        values.append(len(self.drops))
        for slot in range(MAX_DROPS):
            drop = self.drops[slot] if slot < len(self.drops) else EMPTY_DROP
            values += (drop.seat, drop.x, drop.y, drop.z)
        values.append(self.floor)
        return tuple(values)
```

- A ordem é a do `BODY`: jogadores, relógio, contagem das bolas e os 8 lugares (os vazios com `EMPTY_BALL`), contagem das gotas e os 18 lugares (os vazios com `EMPTY_DROP`), e o chão.
- **Cada lugar vazio também conta:** a base confere todos estes valores à procura de NaN em cada estado. As 18 vagas das gotas são mais 72 valores, e o estado ficou 6 a 7 µs mais caro de criar (medido; [`simulation.md`](simulation.md)).
- É o Template Method do `state.md`: a base tem o `pack` e o `unpack`, e cada minijogo preenche estes dois passos.

```python
    @classmethod
    def _from_body(cls, header: Header, values: tuple[BodyValue, ...]) -> Self:
        numbers = [float(value) for value in values[:-1] if not isinstance(value, bytes)]
        floor = values[-1]
        if not isinstance(floor, bytes):
            raise ValueError("the floor must come as bytes")
        ...
        ticks_left, count = int(numbers[at]), int(numbers[at + 1])
        ...
        for _ in range(count):
            seat, x, y, z = numbers[at:at + 4]
            balls.append(BallState(int(seat), x, y, z))
            at += 4
        at += 4 * (MAX_BALLS - count)  # past the empty slots
        count = int(numbers[at])
        at += 1
        drops: list[DropState] = []
        for _ in range(count):
            seat, x, y, z = numbers[at:at + 4]
            drops.append(DropState(int(seat), int(x), int(y), int(z)))
            at += 4
```

- Lê os números por ordem, com um índice (`at`) que avança. Das bolas, só lê as `count` que existem, e salta os lugares vazios (`at += 4 * (MAX_BALLS - count)`) para chegar à contagem das gotas. Com as gotas é igual. Antes das gotas, os lugares vazios das bolas eram os últimos números e não era preciso saltá-los; agora, sem o salto, as gotas liam-se do sítio errado, e o teste com uma bola e uma gota falhava.
- O chão é o último valor, e tem de ser bytes. O resto da validação faz-se quando o estado é criado, no `__post_init__` da base: um estado que chega pela rede passa pelas mesmas verificações que um feito aqui.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Double Buffer: um estado imutável por tick | P4 p.23 | `PaintState` com `frozen=True` |
| Flyweight | P4 pp.8–11 | `Ink` e `INKS`: a casa guarda o byte, o índice do objeto partilhado |
| Protocolo binário | P8 p.20 | `BODY` com `struct`, o chão em `1200s` |
| MTU | P8 p.7 | 1460 bytes, abaixo dos 1472 de um datagrama; as gotas em inteiros para caberem |
| Balística: a sombra e a altura | ficha da UC | `BallState` com x, y da sombra e z |

Fora dos slides: Template Method (`_body_values` e `_from_body`), `IntFlag`, o campo de bytes (ADR 0038).

## O que dizer na defesa

- "O estado da Pinta é a fotografia de um tick: os jogadores, o relógio, as bolas e as gotas no ar e o chão, uma casa por byte. Tem sempre 1460 bytes, por isso cabe num datagrama, abaixo dos 1472 de um MTU de 1500. As gotas vão em inteiros, 6 bytes cada, para caberem."
- "O marcador é uma percentagem do chão. O estado di-lo com `SCORE_KIND`, e por isso nenhuma subida conta como golo."

## Perguntas que o docente pode fazer

1. **Porque é que o chão vai inteiro em cada estado?** Porque o desenho só lê estados (ADR 0008), e o chão é o que mais se vê. Inteiro tem 1200 bytes e ainda cabe num datagrama. Mandar só as casas que mudaram é a #32, que é onde entra a matéria da P8 p.20.
2. **Porque há lugares vazios para as bolas?** Para o estado ter sempre o mesmo tamanho: valida-se pelo tamanho e lê-se sempre da mesma maneira. Um byte diz quantos lugares estão ocupados.
3. **Porquê um byte por casa e não bits?** Com três valores (limpa, vermelha, azul), dois bits chegavam, e o chão caía para 300 bytes. Um byte por casa lê-se e escreve-se sem contas de bits, e ainda cabe. Se a #32 precisar de espaço, é aí que se poupa.
4. **Como sabe o HUD que é uma percentagem?** Pelo `SCORE_KIND` da classe, que nunca viaja: os dois PCs têm a mesma classe (ADR 0037).
5. **E se chegar uma tinta 3 pela rede?** `ValueError`: o `_validate` recusa uma tinta que não existe, e o teste `test_unknown_paint_from_the_network_is_rejected` muda o último byte do datagrama para o provar.
6. **Porque é que as gotas vão em inteiros e as bolas não?** Por espaço. Em `float`, as 18 gotas eram 234 bytes, e o estado passava os 1472. Em inteiros são 108. Uma gota é um ponto de 3 píxeis, e meio píxel não se vê; uma bola é maior, e a sombra dela segue a física com décimas.
7. **Porque é que só cabem 18 gotas?** Porque o chão inteiro já ocupa 1200 bytes. Quando a #32 mandar só as casas que mudaram, sobra espaço, e o `MAX_DROPS` pode crescer.
8. **Onde está o Flyweight?** No `INKS`: três objetos `Ink`, um por tinta, e o chão guarda em cada casa só o byte que aponta para um deles. No desenho, cada tinta tem também um ladrilho partilhado ([`renderer.md`](renderer.md)).

Testes: [`tests/test_paint_state.py`](../../../tests/test_paint_state.md).
