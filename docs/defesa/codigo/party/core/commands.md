# `party/core/commands.py`

**Em resumo:** quando um jogador quer fazer alguma coisa (andar, rodar a mira, carregar um lançamento), esse desejo vira um pequeno objeto chamado **comando**. O teclado, a IA e a rede produzem exatamente os mesmos comandos, por isso o jogo nunca precisa de saber quem está a jogar. Este ficheiro define os comandos e a forma de os mandar pela rede em bytes.

## A ideia, sem código

Pensa num restaurante. O cliente pode pedir ao balcão, por telefone ou por uma app; em todos os casos o pedido acaba num papel igual, que vai para a cozinha. A cozinha só lê papéis: não quer saber de onde vieram.

Aqui, o papel é o **comando** (`Move`, `Aim`, `Charge`, `Release`, `Neutral`, `Undo`). Quem escreve o papel é um **controlador**: o teclado, a IA ou a rede (`controller.md`). A cozinha é o **minijogo**, que lê os pedidos e decide o que acontece.

Na matéria, é o padrão **Command** (P4 pp.3–7): transformar um pedido num objeto. A razão de o usarmos está no ADR 0008.

## O caminho de um comando

1. Um controlador cria o comando, por exemplo `Move(tick=812, x=-1.0, y=0.0)`: "no tick 812, quero ir para a esquerda".
2. O minijogo chama `comando.execute(intenção)`. O comando escreve o que o jogador quer na `PlayerIntent` (a intenção) desse jogador.
3. No passo seguinte da simulação, o minijogo lê a intenção e decide o que o taco faz: a que velocidade anda, se bate numa parede.
4. Em rede (M2), pelo meio: o comando passa a bytes com `pack`, viaja, e do outro lado volta a ser objeto com `unpack_command`.

## O código, bloco a bloco

### Importações

**Problema:** o ficheiro precisa de ferramentas do Python e de uma verificação que já existe noutro ficheiro.

```python
import struct
from abc import ABC, abstractmethod
from dataclasses import astuple, dataclass
from typing import ClassVar

from party.core.state import check_tick
```

- `struct` transforma números em bytes num formato fixo, para os mandar pela rede ([bases: Bytes e struct](../../../bases.md#bytes-e-struct)). É o protocolo binário da P8 p.20.
- `ABC` e `abstractmethod` servem para fazer um molde incompleto: não se cria um `Command` "genérico", só um `Move`, um `Aim`, etc. ([bases: Herança e classes abstratas](../../../bases.md#herança-e-classes-abstratas)).
- `dataclass` escreve sozinho o código de criar, comparar e mostrar objetos; `astuple` dá os valores dos campos por ordem ([bases: Dataclasses](../../../bases.md#dataclasses)).
- `ClassVar` marca um valor que é da classe e não de cada objeto ([bases: ClassVar](../../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)).
- `check_tick` vem do estado porque o tick é o mesmo nos comandos e nos estados: um número de 0 a 2³² − 1, que viaja em 4 bytes (`state.md`).

### Constantes

**Problema:** o teclado, a IA e a rede têm de dizer "quanto" o jogador quer andar na mesma escala, e todos os comandos precisam de um cabeçalho igual para a rede.

```python
AXIS_MIN: float = -1.0
AXIS_MAX: float = 1.0

_HEADER: struct.Struct = struct.Struct("!BI")  # type id, tick; network byte order
```

- **Os eixos vão de -1 a 1.** Pensa num joystick: -1 é "todo para um lado", 0 é parado, 1 é "todo para o outro". O comando diz só a vontade; quantos píxeis por segundo isso dá é decidido pelo minijogo. Assim, para afinar a velocidade mexe-se num sítio só, e a IA e o teclado falam a mesma língua.
- **`_HEADER` é o cabeçalho de todos os comandos**, como o envelope de uma carta: antes do conteúdo, diz que tipo de comando é e para que tick.
  - `!`: a ordem dos bytes da rede (big-endian: o byte mais importante primeiro), sem bytes de enchimento. Os dois PCs têm de combinar a ordem; o protótipo de rede usa a mesma (`!I`).
  - `B`: um número de 1 byte, de 0 a 255: o tipo do comando. Dá para 255 tipos.
  - `I`: um número de 4 bytes: o tick.
  - Total: 5 bytes.
  - A ordem dos bytes e os códigos do `struct` não vêm dos slides ([bases: Bytes e struct](../../../bases.md#bytes-e-struct)).
- O `_` no início de `_HEADER` quer dizer "interno a este ficheiro": quem está de fora usa `pack` e `unpack_command`, e nunca toca no cabeçalho.

### `PlayerIntent`: o que o jogador quer

**Problema:** o comando tem de deixar o desejo do jogador num sítio onde o minijogo o vá ler, sem o comando saber nada de tacos, velocidades ou colisões.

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
    undo: bool = False  # one tick: take back this player's last move, where the minigame allows it

    def reset(self) -> None:
        """Back to the neutral intent in place, without making a new object."""
        self.move_x = 0.0
        self.move_y = 0.0
        self.turn = 0.0
        self.charging = False
        self.released = False
        self.undo = False

    def clear_edges(self) -> None:
        """Forget one-tick events once the minigame has read them."""
        self.released = False
        self.undo = False
```

- **O que é:** um quadro branco por jogador. Os comandos escrevem no quadro ("quero ir para a esquerda", "estou a carregar"); o minijogo lê o quadro a cada tick e decide.
- **Na matéria:** é o **recetor** do comando. No slide (P4 p.6), o comando recebe o ator (o boneco) e mexe nele diretamente. Aqui recebe a intenção. A diferença conta: o comando não sabe o que é um taco, uma velocidade máxima ou uma colisão. Isso fica no minijogo, que lê a intenção no passo fixo.
- **O preço:** os comandos e o minijogo partilham esta estrutura: um escreve, o outro lê. Pelas definições da P3 p.9, isto é **common coupling** (acoplamento comum: "multiple modules share a common data structure"), e não **data coupling** (passar só dados, sem conhecer a estrutura). Fica contido: são seis campos, no mesmo ficheiro dos comandos, e sabe-se quem escreve e quem lê.
- **`slots=True`:** os campos ficam numa estrutura fixa. Gasta menos memória, lê mais depressa e dá erro se alguém escrever um nome errado (`intent.mvoe_x = 1`) ([bases: Dataclasses](../../../bases.md#dataclasses)). Não vem dos slides.
- **Não é `frozen` (imutável)**, ao contrário dos comandos: a intenção muda a cada comando, de propósito.
- **Há dois tipos de campo:**
  - `move_x`, `move_y`, `turn` e `charging` são **estados**: valem até outro comando os mudar, como uma tecla que continua premida.
  - `released` e `undo` são **eventos de um só tick**: o lançamento sai uma vez, e o pedido de desfazer também. Por isso o minijogo chama `clear_edges` depois de os ler; sem isso, repetiam-se em todos os ticks seguintes.
- **A intenção neutra** é a de uma `PlayerIntent()` acabada de criar: tudo a zero. O `reset` repõe-na **no mesmo objeto**, sem criar outro. Porquê: o minijogo guarda uma referência à intenção de cada jogador; um objeto novo deixava essa referência a apontar para o antigo. Quem chama o `reset` é o comando `Neutral` (mais abaixo).
- O teste `test_neutral_drops_everything_without_a_shot` compara a intenção depois do `reset` com uma `PlayerIntent()` nova. Se alguém acrescentar um campo e se esquecer do `reset`, o teste falha.
- **A ordem conta.** Um `Release` seguido de um `Charge` no mesmo tick deixa `released` e `charging` ligados: o lançamento sai e começa logo outra carga, que é o que o jogador fez.

### `_check_axis`: validar um eixo

**Problema:** os comandos também chegam pela rede, e pela rede pode chegar lixo. Um eixo de 50 punha o taco a voar.

```python
def _check_axis(name: str, value: float) -> None:
    if not AXIS_MIN <= value <= AXIS_MAX:
        raise ValueError(f"{name} must be in [{AXIS_MIN}, {AXIS_MAX}], got {value}")
```

- Se o valor não estiver entre -1 e 1, lança um erro (`ValueError`) e o comando não chega a existir ([bases: Erros](../../../bases.md#erros-raise-try-e-with)).
- **Pormenor que importa:** escrito como `not (a <= v <= b)`, apanha também o **NaN** ("not a number", o resultado de contas sem sentido). Qualquer comparação com NaN dá `False`, por isso o `not` dá `True` e o comando é rejeitado. Escrito como `v < a or v > b`, o NaN passava ([bases: NaN](../../../bases.md#números-especiais-nan-infinito-e-float32)). Não vem dos slides.

### `Command`: o molde de todos os comandos

**Problema:** os cinco comandos têm de ter a mesma forma (todos levam o tick, todos se validam, todos se mandam pela rede da mesma maneira), para quem os recebe os tratar todos igual.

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

- **O padrão Command (P4 pp.3–7): um pedido feito objeto.** Na versão ingénua do slide (p.4), o código das teclas chama as ações diretamente ("se carregou no A, anda para a esquerda"). Assim, a IA e a rede teriam de fingir que carregam em teclas. Com o pedido feito objeto, quem o cria (teclado, IA, rede) fica separado de quem o executa (o minijogo).
- **`frozen=True` (imutável):** depois de criado, um comando não muda. É um facto: "no tick 812, o jogador quis ir para a esquerda". Pode ficar numa fila ou ir pela rede sem medo de alguém o alterar pelo caminho (a fila e o registo de pedidos do explicador da P4, secção 1.5). Um replay teria um cuidado: pela rede, os eixos passam a `float32` (com menos casas decimais), por isso gravava-se o comando já descodificado.
- **`__post_init__`** corre logo depois de o objeto ser criado ([bases: Dataclasses](../../../bases.md#dataclasses)). Verifica o tick (tem de caber em 4 bytes) e chama `_validate`, onde cada comando verifica os seus campos. Assim, um comando inválido nem chega a existir, quer seja criado aqui quer chegue pela rede.
- **`_validate`** tem um corpo vazio (só a docstring). O `Charge` e o `Release` não têm campos para verificar e ficam com este. A verificação do tick fica num sítio só, e as subclasses não precisam de chamar `super()`: a mãe chama a filha, e não ao contrário.
- **`tick`** é o único campo comum: diz para que tick é o comando. No M2, os comandos vão por UDP e repetem-se em cada datagrama (ADR 0026), e o tick serve para o anfitrião aplicar cada um uma só vez e deitar fora os atrasados. Também permitiria prever o taco do convidado no PC dele (previsão no cliente), que fica de fora e não está nos slides.
- **`TYPE_ID` e `PAYLOAD` são `ClassVar`:** pertencem à classe (todos os `Move` têm o tipo 1). Por isso não são campos: não entram na criação do objeto nem no `astuple`.
  - `TYPE_ID`: o número que identifica o tipo de comando na rede.
  - `PAYLOAD`: o formato dos campos que vêm depois do cabeçalho.
- **`execute` é abstrato:** cada comando diz o que faz. Esta é a única herança do ficheiro, de um nível só, para dar a todos o mesmo `pack` e a mesma interface; não é uma árvore de classes.
- **`pack` passa o comando a bytes:** primeiro o cabeçalho, depois os campos a seguir ao tick. Num `Move`, `astuple(self)` dá `(tick, x, y)`; o `[1:]` tira o tick, que já foi no cabeçalho; o `*` espalha os valores como argumentos ([bases: Funções](../../../bases.md#funções)).

### `Move` e `Aim`: os eixos

**Problema:** andar precisa de duas direções (horizontal e vertical); rodar a mira precisa de uma.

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

- **`Move`** leva dois números com vírgula de 4 bytes cada (`f`): 5 + 8 = **13 bytes** por comando.
- **`float32`** guarda cerca de 7 algarismos certos: 0.1 chega ao outro lado como 0.100000001 (teste `test_axes_cross_the_network_as_float32`). No jogo, não se nota ([bases: float32](../../../bases.md#números-especiais-nan-infinito-e-float32)).
- **`_validate`** verifica os dois eixos: um `Move` fora de [-1, 1] nem chega a existir.
- **`execute`** escreve na intenção e não faz mais nada. É o **comando parametrizado** da P4 p.6, com a intenção no lugar do ator.
- **`Aim`** é igual, com um só eixo, `turn` (5 + 4 = **9 bytes**): -1 roda a mira à velocidade máxima para um lado, 1 para o outro. A velocidade de rotação é decidida pelo minijogo; o hóquei ignora-o, porque o taco é redondo (ADR 0020).

### `Charge` e `Release`: carregar e lançar

**Problema:** na Pinta e na petanca, a força do lançamento cresce enquanto a tecla está premida. São precisos dois pedidos: "começa a carregar" e "larga".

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

- Ficam já aqui para os três minijogos usarem os mesmos comandos (`design.md`), mesmo que o hóquei ainda não os use.
- Não têm campos além do tick: `struct.Struct("!")` tem tamanho 0, e o comando inteiro são os **5 bytes** do cabeçalho.
- O `Release` desliga a carga e liga o `released`, o evento de um tick que o `clear_edges` apaga depois de o minijogo o ler.

### `Neutral`: largar tudo

**Problema:** quando a janela perde o foco (alt-tab), o jogo pausa e ninguém consulta os controladores. O que estava premido quando a pausa começou não pode continuar premido no regresso, senão o jogador ficava a andar ou a carregar sozinho.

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

- **A solução:** o controlador local, quando vê a perda de foco ou a pausa, manda um `Neutral`. O `execute` repõe a intenção neutra. A intenção recomeça limpa, faça o sistema o que fizer às teclas largadas fora da janela.
- **A carga cai sem lançar** (`released` fica `False`): sair do jogo não é um lançamento.
- **Porque é um comando, e não uma limpeza feita pelo game loop:** por ser comando, viaja pela rede como os outros (5 bytes). No M2, se o convidado fizer alt-tab, o anfitrião recebe o `Neutral` e o taco dele para. Se fosse o loop a limpar a intenção, o anfitrião só sabia do seu próprio foco (ADR 0009).
- Não tem campos, como o `Charge` e o `Release`.

### `Undo`: desfazer

**Problema:** contra a IA, o jogador pode querer voltar atrás no último lançamento (#38). O pedido tem de ser um comando como os outros, para vir do teclado, da IA ou da rede, sem o teclado saber o que «desfazer» quer dizer em cada minijogo.

```python
@dataclass(frozen=True, slots=True)
class Undo(Command):
    """Take back this player's last move, for one tick: the minigame decides what that is and
    whether it may (the undo of the Command pattern, P4 p.7). A minigame without an undo ignores it."""

    TYPE_ID = 6
    PAYLOAD = struct.Struct("!")

    def execute(self, intent: PlayerIntent) -> None:
        intent.undo = True
```

- **Só liga um sinal:** o `undo` da intenção, durante um tick. É o minijogo que sabe o que é «a última jogada» e se a pode desfazer: na petanca, o último lançamento, só contra a IA e com a ronda a decorrer. O hóquei e a Pinta não leem o sinal, e o comando não faz nada neles.
- **O desfazer da P4 p.7.** No slide, cada comando tem um `undo()` que desfaz o seu próprio `execute`. Aqui não serve: o que se desfaz não é «carregar a tecla», é o lançamento inteiro e tudo o que a física fez depois. Por isso o pedido é um comando, e o desfazer vive no minijogo, que guarda o estado de antes de cada lançamento (#38).
- **Sem campos:** 5 bytes, como o `Neutral`. O `TYPE_ID` 6 é o seguinte livre.

### `COMMAND_TYPES` e `_BY_TYPE_ID`: do número à classe

**Problema:** quando chegam bytes pela rede, o primeiro byte diz o tipo (1, 2, 3…), e é preciso saber que classe criar a partir desse número.

```python
COMMAND_TYPES: tuple[type[Command], ...] = (Move, Aim, Charge, Release, Neutral, Undo)
_BY_TYPE_ID: dict[int, type[Command]] = {command.TYPE_ID: command for command in COMMAND_TYPES}
```

- `COMMAND_TYPES` é a lista de todos os tipos de comando.
- `_BY_TYPE_ID` é um dicionário, como uma lista telefónica: dado o número, dá a classe numa só procura (`{1: Move, 2: Aim, …}`). É feito numa linha a partir da lista ([bases: Funções](../../../bases.md#funções)).
- **Na matéria:** é a tabela de comandos mapeados da P4 p.5, em vez de uma cadeia de `if type_id == 1 … elif …`.
- Um comando novo é uma classe nova e uma entrada no tuplo; o resto do código não muda.
- Se dois comandos tivessem o mesmo `TYPE_ID`, o dicionário guardava só o último, sem aviso. O teste `test_type_ids_are_unique` apanha esse erro.

### `unpack_command`: dos bytes ao comando

**Problema:** do outro lado da rede chegam bytes, possivelmente vários comandos seguidos no mesmo pacote, e possivelmente lixo. É preciso voltar a ter objetos, sem nunca aceitar lixo em silêncio.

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

- **O que faz:** lê um comando a partir da posição `offset` e devolve-o, junto com a posição onde ele acaba.
- **Porque devolve onde acaba:** assim, um pacote com vários comandos seguidos lê-se num ciclo: lê um, avança, lê o próximo (o teste `test_commands_read_back_to_back` faz isso). Não é preciso um campo com o tamanho: cada tipo tem tamanho fixo, e o tipo diz o tamanho.
- **Quatro verificações**, cada uma com `ValueError`:
  1. Posição negativa. Em Python, um índice negativo conta a partir do fim, e o ciclo de leitura podia nunca avançar.
  2. Cabeçalho incompleto (o pacote acaba antes dos 5 bytes).
  3. Tipo desconhecido. Aqui não se pode saltar só aquele comando, porque não se sabe quanto ocupa; rejeita-se tudo, e quem chama decide (deitar fora o pacote). Nunca se ignora em silêncio.
  4. Campos incompletos.
- `unpack_from` lê a partir da posição sem copiar o resto dos bytes.
- A última linha cria o comando com o tick e os campos, e o `__post_init__` valida-os outra vez. Um `Move` com um eixo de 50 que chegue pela rede também é rejeitado.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Command: o pedido feito objeto | P4 pp.3–7 | `Command`, `Move`, `Aim`, `Charge`, `Release`, `Neutral`, `Undo` |
| Comandos mapeados numa tabela | P4 p.5 | `_BY_TYPE_ID` |
| Comandos parametrizados pelo ator | P4 p.6 | `execute(intent)`, com a intenção no lugar do ator |
| Desfazer | P4 p.7 | o pedido: o comando `Undo` e o `undo` da intenção; o desfazer em si é da petanca (#38) |
| Acoplamento comum (common coupling) | P3 p.9 | o comando e o minijogo partilham a `PlayerIntent` |
| Protocolo binário | P8 p.20 | `pack`, `unpack_command`, `_HEADER` |

Fora dos slides: dataclasses, `slots`, `frozen`, `ClassVar`, a ordem dos bytes (`!`), os códigos do `struct` e o caso do NaN. Tudo explicado em `bases.md`.

## O que dizer na defesa

- **Command:** "O teclado, a IA e a rede transformam o que o jogador quer em objetos comando, todos iguais. O minijogo só executa comandos e nunca sabe de onde vieram. É o Command da P4: separa quem pede de quem executa."
- **Intenção em vez do ator:** "O comando não mexe no taco, como no slide: escreve numa intenção, e o minijogo decide a física no passo fixo. O preço é common coupling entre os comandos e o minijogo, contido numa estrutura de seis campos."
- **Rede:** "Cada comando passa a bytes com `struct`: 5 de cabeçalho, com o tipo e o tick, mais os campos. Do outro lado, o tipo diz a classe e o tamanho, e tudo o que não for válido é rejeitado com erro."

## Perguntas que o docente pode fazer

1. **Porque é que o minijogo não lê as teclas diretamente?** Porque há três fontes de comandos: o teclado, a IA e a rede. Com o Command (P4 pp.3–7), as três produzem os mesmos objetos e o minijogo trata-os da mesma maneira.
2. **Porque é que o comando escreve numa intenção e não mexe no taco, como no slide (p.6)?** Para o comando não saber nada de física: diz só o que o jogador quer. A velocidade, os limites e as colisões ficam no minijogo, que lê a intenção no passo fixo. O preço é partilharem a `PlayerIntent`, que é common coupling (P3 p.9); fica contido numa estrutura de seis campos.
3. **Porque é que os comandos são imutáveis?** Porque são factos sobre o que o jogador quis num tick. Passam por uma fila, pela rede e talvez por um replay; se alguém os pudesse mudar pelo caminho, deixavam de ser fiáveis.
4. **Como é que quem recebe os bytes sabe que comando é?** O primeiro byte é o `TYPE_ID`, e o dicionário `_BY_TYPE_ID` dá a classe. A classe dá o tamanho do resto.
5. **O que acontece se chegar lixo pela rede?** Cabeçalho incompleto, tipo desconhecido, dados incompletos ou um eixo fora de [-1, 1] (incluindo NaN) dão `ValueError`. Nada passa em silêncio.
6. **Porque é que cada comando leva o tick?** Os comandos vão por UDP, e cada datagrama repete os do último segundo, para uma perda não custar mais do que um tick (ADR 0026). Por isso o mesmo comando chega várias vezes, e o UDP também o pode trazer atrasado ou fora de ordem (P8 p.11). Com o tick, o anfitrião aplica cada comando uma só vez e pela ordem certa (M2).
7. **Quantos bytes tem um comando?** 5 de cabeçalho (1 do tipo e 4 do tick), mais 8 no `Move`, 4 no `Aim` e 0 no `Charge`, no `Release`, no `Neutral` e no `Undo`.
8. **Porque é que os eixos vão de -1 a 1 e não em píxeis por segundo?** Para afinar as velocidades num só sítio, o minijogo. A IA e o teclado dizem a mesma coisa ("tudo para a esquerda") sem conhecerem os números.
9. **Onde está o desfazer da P4 p.7?** O pedido é o comando `Undo` (tecla U). O desfazer é da petanca: guarda a mesa de antes de cada lançamento e repõe-na (#38). Não é o `undo()` de cada comando, como no slide, porque o que se desfaz é o lançamento e a física que veio depois, e não a tecla.
10. **Isto não é herança, quando a regra é composição?** É um nível só, para dar a todos os comandos a mesma interface e o mesmo `pack`. O próprio padrão do slide é uma classe base `Command` com subclasses.
11. **E se o jogador fizer alt-tab a meio de uma carga?** O controlador local manda um `Neutral`, que repõe a intenção neutra: a carga cai sem lançar e não fica presa à espera de um `Release` que nunca vem. É um comando para viajar pela rede: no M2, o anfitrião fica a saber que o convidado largou o jogo (ADR 0009).
