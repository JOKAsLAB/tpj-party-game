# `party/core/commands.py`

Os comandos dos jogadores. O teclado, a IA e a rede produzem os mesmos objetos (`Move`, `Aim`, `Charge`, `Release`), e o minijogo nunca sabe de onde vieram. É o padrão Command da P4 (pp.3–7), e a razão de ser está no ADR 0008.

O caminho de um comando: um controlador cria-o (`party/core/controller.py`), o minijogo chama `execute`, e o comando escreve na `PlayerIntent` do jogador. No tick seguinte, o minijogo lê a intenção e decide o que o taco faz. Em rede, pelo meio, o comando passa a bytes com `pack` e volta a objeto com `unpack_command`.

## O código, bloco a bloco

### Importações

```python
import struct
from abc import ABC, abstractmethod
from dataclasses import astuple, dataclass
from typing import ClassVar

from party.core.state import check_tick
```

- `struct` passa números para bytes num formato fixo, para o protocolo binário da P8 p.20.
- `check_tick` vem do estado, porque o tick é o mesmo nos comandos e nos estados: um inteiro de 0 a 2³² − 1, que viaja em 4 bytes (ver `state.md`).
- `ABC` e `abstractmethod` fazem do `Command` uma classe abstrata: não se cria um `Command` sozinho, só um `Move`, um `Aim`, etc.
- `dataclass` escreve o `__init__`, o `__eq__` e o `__repr__` a partir dos campos; `astuple` dá os valores dos campos por ordem.
- `ClassVar` marca um atributo que é da classe e não de cada objeto (ver `Command`).

### Constantes

```python
AXIS_MIN: float = -1.0
AXIS_MAX: float = 1.0

_HEADER: struct.Struct = struct.Struct("!BI")  # type id, tick; network byte order
```

- Os eixos vão de -1 a 1: -1 é "tudo para um lado", 0 é parado, 1 é "tudo para o outro". O comando diz só a vontade; a velocidade em píxeis por segundo é do minijogo. Assim, afinar o jogo mexe num sítio só, e a IA e o teclado falam a mesma língua.
- `_HEADER` é o cabeçalho de todos os comandos: `!` é a ordem de bytes da rede (big-endian), sem bytes de enchimento; `B` é um inteiro sem sinal de 1 byte (o tipo do comando, até 255 tipos); `I` é um inteiro sem sinal de 4 bytes (o tick). São 5 bytes. O protótipo de rede usa a mesma ordem (`!I`). A ordem dos bytes e os códigos do `struct` estão fora dos slides.
- Um `_` à frente quer dizer "interno a este módulo": quem está de fora usa `pack` e `unpack_command`, não o cabeçalho.

### `PlayerIntent`: o que o jogador quer

```python
@dataclass(slots=True)
class PlayerIntent:
    """What one player wants right now. Commands write it; the minigame reads it each tick.
    PlayerIntent() is the neutral one, and the Neutral command puts it back on pause or focus
    loss, so a charge never stays stuck waiting for a Release."""

    move_x: float = 0.0
    move_y: float = 0.0
    turn: float = 0.0
    charging: bool = False
    released: bool = False

    def reset(self) -> None:
        """Back to the neutral intent in place, without making a new object."""
        self.move_x = 0.0
        self.move_y = 0.0
        self.turn = 0.0
        self.charging = False
        self.released = False

    def clear_edges(self) -> None:
        """Forget one-tick events once the minigame has read them."""
        self.released = False
```

- É o recetor dos comandos. No slide (P4 p.6), o comando recebe o ator e mexe nele diretamente; aqui recebe a intenção do jogador. A diferença conta: o comando não sabe o que é um taco, uma velocidade máxima ou uma colisão. Isso fica no minijogo, que lê a intenção no passo fixo. O preço é que os comandos e o minijogo partilham esta estrutura: um escreve, o outro lê. Pelas definições da P3 p.9 é common coupling ("multiple modules share a common data structure"), e não data coupling, que seria passar dados sem conhecer a estrutura. Fica contido: são cinco campos, no mesmo ficheiro dos comandos, e sabe-se quem escreve e quem lê.
- `slots=True` faz a classe guardar os campos numa estrutura fixa, em vez de um dicionário por objeto: gasta menos memória, lê mais depressa e rejeita atributos com o nome mal escrito (`intent.mvoe_x = 1` dá erro). Está fora dos slides.
- Não é `frozen`, ao contrário dos comandos: a intenção muda a cada comando, de propósito.
- Há dois tipos de campo. `move_x`, `move_y`, `turn` e `charging` são estados: valem até outro comando os mudar (a tecla continua premida). `released` é um evento de um só tick: o disparo sai uma vez. Por isso o minijogo chama `clear_edges` depois de o ler; sem isso, o disparo repetia-se em todos os ticks.
- A intenção neutra é a de uma `PlayerIntent()` acabada de criar, tudo a zero. O `reset` repõe-na no mesmo objeto, sem criar outro: o minijogo guarda uma referência à intenção de cada jogador, e um objeto novo deixava essa referência a apontar para o antigo. Quem chama o `reset` é o comando `Neutral` (mais abaixo).
- O teste `test_neutral_drops_everything_without_a_shot` compara a intenção depois do `reset` com uma `PlayerIntent()` nova. Se alguém acrescentar um campo e se esquecer do `reset`, o teste falha.
- A ordem conta. Um `Release` seguido de um `Charge` no mesmo tick deixa `released` e `charging` ligados: o disparo sai e começa logo outra carga, que é o que o jogador fez.

### `_check_axis`: validar um eixo

```python
def _check_axis(name: str, value: float) -> None:
    if not AXIS_MIN <= value <= AXIS_MAX:
        raise ValueError(f"{name} must be in [{AXIS_MIN}, {AXIS_MAX}], got {value}")
```

- Os comandos também chegam pela rede, por isso não se confia nos valores. Um eixo de 50 punha o taco a voar.
- O `not (a <= v <= b)` apanha também o NaN ("not a number"): qualquer comparação com NaN dá `False`, por isso o `not` dá `True` e o comando é rejeitado. Escrito como `v < a or v > b`, o NaN passava. Está fora dos slides.

### `Command`: a base

```python
@dataclass(frozen=True, slots=True)
class Command(ABC):
    """Command (P4 pp.3-7): a player's request as an object, the same whoever produced it."""

    tick: int

    TYPE_ID: ClassVar[int]
    PAYLOAD: ClassVar[struct.Struct]

    def __post_init__(self) -> None:
        check_tick(self.tick)
        self._validate()

    def _validate(self) -> None:
        """Check the fields after the tick; a command without fields has nothing to check."""

    @abstractmethod
    def execute(self, intent: PlayerIntent) -> None:
        """Apply the request to the player's intent."""

    def pack(self) -> bytes:
        """Binary form for the network (P8 p.20): type id, tick, then the fields after the tick."""
        return _HEADER.pack(self.TYPE_ID, self.tick) + self.PAYLOAD.pack(*astuple(self)[1:])
```

- Command, P4 pp.3–7: um pedido feito objeto. Na versão ingénua (p.4), o código das teclas chama as ações diretamente, e a IA e a rede teriam de imitar teclas. Com o pedido feito objeto, quem o cria (teclado, IA, rede) separa-se de quem o executa (o minijogo).
- `frozen=True`: depois de criado, um comando não muda. É um facto ("no tick 812, o jogador quis ir para a esquerda"): pode guardar-se numa fila ou mandar-se pela rede sem medo de alguém o alterar pelo caminho (a fila e o log de pedidos do explicador da P4, secção 1.5). Um replay teria um cuidado: pela rede os eixos passam a `float32`, por isso grava-se o comando já descodificado.
- `__post_init__` corre logo depois do `__init__` que a dataclass escreveu. Verifica o tick (tem de caber nos 4 bytes) e chama `_validate`, onde cada comando verifica os seus campos. Assim, um comando inválido nem chega a existir, quer seja criado no anfitrião quer chegue pela rede.
- `_validate` tem um corpo vazio (só a docstring): o `Charge` e o `Release` não têm campos para verificar e ficam com este. A verificação do tick fica num sítio só, e as subclasses não precisam de chamar `super()`.
- `tick` é o único campo comum: diz para que tick é o comando. No M2 serve para o anfitrião descartar comandos repetidos ou atrasados e para prever o taco do jogador que não é anfitrião.
- `TYPE_ID` e `PAYLOAD` são `ClassVar`: pertencem à classe (todos os `Move` têm o tipo 1), por isso não são campos, não entram no `__init__` e não aparecem no `astuple`.
- `execute` é abstrato: cada comando diz o que faz. Esta é a única herança do ficheiro, um nível, para dar a todos o mesmo `pack` e a mesma interface; não é uma árvore de classes.
- `pack`: o cabeçalho e depois os campos a seguir ao tick. `astuple(self)` dá `(tick, x, y)` num `Move`, e o `[1:]` tira o tick, que já foi no cabeçalho. O `*` espalha os valores como argumentos do `PAYLOAD.pack`.

### `Move` e `Aim`: os eixos

```python
@dataclass(frozen=True, slots=True)
class Move(Command):
    """Move direction; each axis in [-1, 1]. The minigame decides the speed."""

    x: float
    y: float

    TYPE_ID = 1
    PAYLOAD = struct.Struct("!ff")

    def _validate(self) -> None:
        _check_axis("x", self.x)
        _check_axis("y", self.y)

    def execute(self, intent: PlayerIntent) -> None:
        intent.move_x = self.x
        intent.move_y = self.y
```

- `Move` leva dois `float` de 4 bytes (`f`): 5 + 8 = 13 bytes por comando. O `float32` guarda cerca de 7 algarismos: 0.1 chega ao outro lado como 0.100000001 (teste `test_axes_cross_the_network_as_float32`). Para o jogo não se nota.
- `_validate` verifica os dois eixos: um `Move` fora de [-1, 1] nem chega a existir.
- `execute` escreve na intenção e não faz mais nada. É o comando parametrizado da P4 p.6, com a intenção no lugar do ator.
- `Aim` é igual, com um só eixo, `turn` (9 bytes): -1 roda o taco à velocidade máxima para um lado, 1 para o outro. A velocidade de rotação é do minijogo.

### `Charge` e `Release`: o disparo

```python
@dataclass(frozen=True, slots=True)
class Charge(Command):
    """Start charging a shot; the force grows while it lasts."""

    TYPE_ID = 3
    PAYLOAD = struct.Struct("!")

    def execute(self, intent: PlayerIntent) -> None:
        intent.charging = True


@dataclass(frozen=True, slots=True)
class Release(Command):
    """Let the charged shot go."""

    TYPE_ID = 4
    PAYLOAD = struct.Struct("!")

    def execute(self, intent: PlayerIntent) -> None:
        intent.charging = False
        intent.released = True
```

- Servem à Pinta e à petanca (carregar a força enquanto a tecla está premida, `design.md`). Ficam já aqui para os três minijogos usarem os mesmos comandos.
- Não têm campos além do tick: `struct.Struct("!")` tem tamanho 0, e o comando inteiro são os 5 bytes do cabeçalho.
- O `Release` desliga a carga e liga o `released`, o evento de um tick que o `clear_edges` apaga.

### `Neutral`: largar tudo

```python
@dataclass(frozen=True, slots=True)
class Neutral(Command):
    """Let go of everything: stop, stop turning and drop a charge without shooting. The local
    controller sends it on pause or focus loss, when key releases can be lost."""

    TYPE_ID = 5
    PAYLOAD = struct.Struct("!")

    def execute(self, intent: PlayerIntent) -> None:
        intent.reset()
```

- O problema: quando a janela perde o foco (alt-tab), o jogo pausa e ninguém consulta os controladores. O que estava premido quando a pausa começou não pode continuar premido no regresso, ou o jogador ficava a andar ou a carregar sozinho. O `Neutral` faz a intenção recomeçar limpa, faça o sistema o que fizer às teclas largadas fora da janela.
- A solução: o controlador local, ao ver a perda de foco ou a pausa, manda um `Neutral`. O `execute` repõe a intenção neutra, e a carga cai sem disparar (`released` fica `False`): largar o jogo não é um lançamento.
- Porque é um comando e não uma troca feita pelo game loop: por ser comando, viaja pela rede como os outros (5 bytes). No M2, se o convidado fizer alt-tab, o anfitrião recebe o `Neutral` e o taco dele para. Se fosse o loop a trocar a intenção, o anfitrião só sabia do seu próprio foco (ADR 0009).
- Não tem campos, como o `Charge` e o `Release`.

### `COMMAND_TYPES` e `_BY_TYPE_ID`: do número à classe

```python
COMMAND_TYPES: tuple[type[Command], ...] = (Move, Aim, Charge, Release, Neutral)
_BY_TYPE_ID: dict[int, type[Command]] = {command.TYPE_ID: command for command in COMMAND_TYPES}
```

- Ao receber bytes, o primeiro byte diz o tipo e o dicionário dá a classe, numa só procura. É uma tabela, como o dicionário de comandos mapeados da P4 p.5, em vez de uma cadeia de `if type_id == 1 ... elif ...`.
- Um comando novo é uma classe nova e uma entrada no tuplo; o resto do código não muda.
- Se dois comandos tivessem o mesmo `TYPE_ID`, o dicionário guardava só o último, sem aviso. O teste `test_type_ids_are_unique` apanha esse erro.

### `unpack_command`: dos bytes ao comando

```python
def unpack_command(data: bytes, offset: int = 0) -> tuple[Command, int]:
    """Read one command at `offset`; returns it and the offset of whatever follows."""
    if offset < 0:
        raise ValueError(f"offset must not be negative, got {offset}")
    if len(data) < offset + _HEADER.size:
        raise ValueError("truncated command header")
    type_id, tick = _HEADER.unpack_from(data, offset)
    command_type = _BY_TYPE_ID.get(type_id)
    if command_type is None:
        raise ValueError(f"unknown command type {type_id}")
    payload_offset = offset + _HEADER.size
    end = payload_offset + command_type.PAYLOAD.size
    if len(data) < end:
        raise ValueError(f"truncated {command_type.__name__} payload")
    return command_type(tick, *command_type.PAYLOAD.unpack_from(data, payload_offset)), end
```

- Lê um comando a partir de `offset` e devolve-o com o sítio onde acaba. Assim, um datagrama com vários comandos seguidos lê-se num ciclo (o teste `test_commands_read_back_to_back` faz isso), sem campo de tamanho: cada tipo tem tamanho fixo, e o tipo diz o tamanho.
- Quatro verificações, cada uma com `ValueError`: offset negativo (em Python, um índice negativo conta a partir do fim, e o ciclo de leitura podia nunca avançar), cabeçalho incompleto, tipo desconhecido, dados incompletos. Num tipo desconhecido não se pode saltar só aquele comando, porque não se sabe o tamanho dele; rejeita-se tudo, e quem chama decide (deitar fora o datagrama). Nunca se ignora em silêncio.
- `unpack_from` lê sem copiar o resto dos bytes. A última linha cria o comando com o tick e os campos, e o `__post_init__` valida-os outra vez: um `Move` com um eixo de 50 que chegue pela rede também é rejeitado.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Command: o pedido feito objeto | P4 pp.3–4 | `Command`, `Move`, `Aim`, `Charge`, `Release`, `Neutral` |
| Comandos mapeados numa tabela | P4 p.5 | `_BY_TYPE_ID` |
| Comandos parametrizados pelo ator | P4 p.6 | `execute(intent)`, com a intenção no lugar do ator |
| Desfazer | P4 p.7 | ainda não: entra no desfazer da petanca (M3) |
| Acoplamento comum (common coupling) | P3 p.9 | o comando e o minijogo partilham a `PlayerIntent` |
| Protocolo binário | P8 p.20 | `pack`, `unpack_command`, `_HEADER` |

Fora dos slides: dataclasses, `slots`, `frozen`, `ClassVar`, a ordem dos bytes (`!`), os códigos do `struct` e o caso do NaN.

## Perguntas que o docente pode fazer

1. **Porque é que o minijogo não lê as teclas diretamente?** Porque há três fontes de comandos: o teclado, a IA e a rede. Com o Command (P4 pp.3–4), as três produzem os mesmos objetos e o minijogo trata-os da mesma maneira.
2. **Porque é que o comando escreve numa intenção e não mexe no taco, como no slide (p.6)?** Para o comando não saber nada de física: diz só o que o jogador quer. A velocidade, os limites e as colisões ficam no minijogo, que lê a intenção no passo fixo. O preço é partilharem a `PlayerIntent`, que é common coupling (P3 p.9); fica contido numa estrutura de cinco campos.
3. **Porque é que os comandos são imutáveis?** Porque são factos sobre o que o jogador quis num tick. Passam por uma fila, pela rede e talvez por um replay; se alguém os pudesse mudar pelo caminho, deixavam de ser fiáveis.
4. **Como é que quem recebe os bytes sabe que comando é?** O primeiro byte é o `TYPE_ID`, e o dicionário `_BY_TYPE_ID` dá a classe. A classe dá o tamanho do resto.
5. **O que acontece se chegar lixo pela rede?** Cabeçalho incompleto, tipo desconhecido, dados incompletos ou um eixo fora de [-1, 1] (incluindo NaN) dão `ValueError`. Nada passa em silêncio.
6. **Porque é que cada comando leva o tick?** Por UDP, os pacotes podem chegar repetidos, atrasados ou fora de ordem (P8 p.11). Com o tick, o anfitrião sabe a que momento do jogo o comando pertence (M2).
7. **Quantos bytes tem um comando?** 5 de cabeçalho (1 do tipo e 4 do tick), mais 8 no `Move`, 4 no `Aim` e 0 no `Charge`, no `Release` e no `Neutral`.
8. **Porque é que os eixos vão de -1 a 1 e não em píxeis por segundo?** Para afinar as velocidades num só sítio, o minijogo. A IA e o teclado dizem a mesma coisa ("tudo para a esquerda") sem conhecerem os números.
9. **Onde está o desfazer da P4 p.7?** Ainda não está. Entra na petanca, onde desfazer o último lançamento contra a IA é um comando com `undo`.
10. **Isto não é herança, quando a regra é composição?** É um nível só, para dar a todos os comandos a mesma interface e o mesmo `pack`. O próprio padrão do slide é uma classe base `Command` com subclasses.
11. **E se o jogador fizer alt-tab a meio de uma carga?** O controlador local manda um `Neutral`, que repõe a intenção neutra: a carga cai sem disparar e não fica presa à espera de um `Release` que nunca vem. É um comando para viajar pela rede: no M2, o anfitrião fica a saber que o convidado largou o jogo (ADR 0009).
