# `party/net/lobby.py`

**Em resumo:** depois de escolher a sala, o PC do convidado liga-se ao do anfitrião, e os dois combinam a partida. Este ficheiro tem as regras dessa conversa: quem diz o quê, por que ordem, e o que fazer quando o outro diz uma coisa sem sentido. Não tem rede nenhuma: a ligação está em `link.py`, e por isso estas regras testam-se sem rede.

## A ideia, sem código

Pensa em duas pessoas a combinar um jogo por telefone. Quem liga diz «sou eu, e as jogadas mandas-mas para este número». Quem atende responde «entra, hoje é hóquei, e as tuas mandas para este». Depois, cada um diz «pronto» quando quiser. Quem atendeu é o árbitro: quando ouviu os dois «pronto», diz «começa a partida 42». Para a revanche, os dois voltam a dizer «pronto», e o árbitro diz «partida 43». Quem sai diz «adeus» antes de desligar, e o outro fica a saber que saiu; se a chamada cai sem «adeus», o outro sabe que foi a linha. Quem atende e não ouve ninguém em 5 s desliga. E se um diz uma coisa sem sentido naquele momento, como «começa» antes de alguém dizer «pronto», o outro desliga: do outro lado não está quem devia.

O telefone é o TCP (P8 Expanded p.11: um fluxo de bytes pela ordem, que reenvia o que se perde). Os números de telefone das jogadas são as portas UDP, por onde vão os comandos e o estado durante a partida (ADR 0026). A decisão está no ADR 0029.

**Problema:** quem lê pela primeira vez tem de ver a conversa toda de uma vez: quem manda cada mensagem e por que ordem, antes, durante e depois da partida.

```text
 convidado                                   anfitrião
     │  connect, na thread do link ──────────►  accept, lido uma vez por frame
     │  Join (porta UDP do convidado) ───────►
     │  ◄──────────── Welcome (minijogo, porta UDP do anfitrião)
     │  Ready ───────────────────────────────►  o convidado disse sim
     │  ◄──────────────────────────── Ready     o anfitrião disse sim
     │  ◄─────────────────── Start(42, semente) os dois disseram: começa
     │        ... a partida, por UDP ...
     │  Throw (mira, carga) ─────────────────►  na petanca, por cada lançamento
     │  Ready, Ready, Start(43)                 a revanche
     │  Leave ───────────────────────────────►  saiu da sala
```

Os dois `Ready` podem vir por qualquer ordem. O `Start` vem sempre do anfitrião. O `Leave` só se manda depois de os dois se conhecerem; antes disso, quem sai só fecha a ligação. Na petanca em rede, depois de a partida começar, o convidado manda ainda um `Throw` por cada lançamento, também pelo TCP (#39).

## O código, bloco a bloco

### Importações

**Problema:** o lobby precisa de passar mensagens para bytes, de duas classes-base, de sortear sementes, de uma fila, da unidade de tempo do jogo e do número de partidas que cabe num byte.

```python
import math
import random
import struct
from collections import deque
from abc import ABC, abstractmethod
from collections.abc import Buffer, Callable, Sequence
from dataclasses import dataclass
from enum import Enum, IntEnum, auto
from typing import Protocol

from party.core.loop import NANOSECONDS_PER_SECOND
from party.core.state import MinigameId
from party.net.match import MATCH_NUMBERS
```

- `math` dá o `isfinite`, com que o `Throw` recusa uma mira que não é um número.
- `random` sorteia a **semente** de cada partida, no `HostLobby`. A semente é o número de onde parte um sorteio: com a mesma semente saem sempre os mesmos números, e por isso a Pinta faz sempre a mesma arena ([explicação](../minigames/paint/arena.md)).
- `struct` passa números para bytes com um formato fixo ([bases: Bytes e struct](../../../bases.md#bytes-e-struct)).
- `deque` é a fila do `ThrowInbox`, explicada no bloco do `Throw`.
- `ABC` e `abstractmethod` fazem uma classe-base que não se usa sozinha ([bases: Herança e classes abstratas](../../../bases.md#herança-e-classes-abstratas)). É o caso do `Lobby`, que só existe como anfitrião ou como convidado.
- `Buffer` quer dizer «qualquer coisa que guarde bytes»: `bytes`, `bytearray` ou uma `memoryview`. Existe desde o Python 3.12 (PEP 688). `Sequence` quer dizer «uma lista ou parecida». `Callable` quer dizer «uma função»: o `HostLobby` recebe assim a função que sorteia a semente.
- `Protocol` é um contrato sem herança ([bases: Protocol](../../../bases.md#protocol-contrato-sem-herança)), como o `Controller` ([explicação](../core/controller.md)).
- `NANOSECONDS_PER_SECOND` vem do loop ([explicação](../core/loop.md)): o jogo conta o tempo em nanossegundos inteiros, e o prazo do lobby também.
- `MinigameId` diz que minijogo a sala joga ([explicação](../core/state.md)). `MATCH_NUMBERS` são os 256 números de partida que cabem no cabeçalho dos datagramas ([explicação](match.md)). Vem de lá para o «um byte» estar escrito num sítio só.

### As constantes do protocolo

**Problema:** um programa qualquer pode ligar-se à porta do anfitrião. O lobby tem de reconhecer um convidado deste jogo, e desta versão.

```python
MAGIC: bytes = b"TPJL"  # first in the guest's first message: a connection from another program is dropped
# A guest of another version is dropped, since the two could not play together (3: the seed in
# Start; 4: the petanque's throws; 5: the petanque's hit bits; 6: the Pinta's and the petanque's
# event bits cut, ADR 0062).
VERSION: int = 6
MIN_PORT: int = 1  # port 0 means "any" to the system, so it is never where the other PC sends
MAX_PORT: int = 65535  # a port has 16 bits
NO_SEED: int = 0  # the seed of a match that draws nothing from one; a drawn seed is never it
MAX_SEED: int = 2**32 - 1  # a seed has 32 bits
# From the connection to the join. Connecting and one message took 60 to 277 ms on the hotspot
# (ADR 0007); 5 s, like the guest's connect, leave TCP room to resend a lost segment.
JOIN_TIMEOUT_NS: int = 5 * NANOSECONDS_PER_SECOND
```

- `MAGIC` é a **marca**: quatro letras que vão à frente da primeira mensagem do convidado. Um browser ou outro programa que se ligue à porta não as manda, e a ligação fecha. O `b` antes das aspas faz bytes, e não texto. As salas usam outra marca, `TPJR` (ADR 0028), para um anúncio nunca se confundir com uma mensagem do lobby.
- `VERSION` é a versão do protocolo. Duas versões do jogo podiam ter mensagens diferentes, e não jogavam juntas; assim, a diferença vê-se logo na entrada. Passou de 1 para 2 na #14, quando o estado do hóquei perdeu o ângulo dos tacos e ficou com 51 bytes em vez de 59; para 3 com a semente no `Start` (#32); para 4 com o `Throw` da petanca (#39); para 5 com os bits de choque da petanca (#44); e para 6 quando os bits de evento da Pinta e da petanca saíram com os sons delas (#150, ADR 0062). Nestas duas o estado não mudou de tamanho: só mudaram os valores que o byte dos eventos aceita, e o outro jogo recusava os estados com um bit que não conhece. Sem isso, um PC com o jogo antigo entrava na sala, e cada estado com o tamanho errado era deitado fora no outro PC: o ecrã do convidado ficava parado, sem aviso. As salas usam esta mesma constante ([`rooms.md`](rooms.md)), e um teste prende o tamanho do estado à versão ([`test_lobby.md`](../../tests/test_lobby.md)).
- `MIN_PORT` e `MAX_PORT` são os limites de uma porta UDP. Uma porta tem 16 bits, por isso vai até 65535. A porta 0 não serve: para o sistema quer dizer «escolhe tu uma», e nunca é uma porta para onde o outro PC possa mandar.
- `NO_SEED` e `MAX_SEED` são os limites da semente (#32). A semente tem 32 bits, por isso vai de 0 a 2³²−1. A 0 é a de uma partida que não sorteia nada; uma semente sorteada nunca é a 0.
- `JOIN_TIMEOUT_NS` é o **prazo** para os dois se conhecerem: a partir da ligação, o outro lado tem 5 s para dizer quem é. Um programa que se liga e não diz nada prendia a sala para sempre, porque o anfitrião deixa de escutar depois da primeira ligação ([`link.md`](link.md)). O número vem de uma medição: no hotspot, abrir a ligação e trocar uma mensagem levou 60 a 277 ms (ADR 0007). 5 s ficam muito acima disso, dão tempo ao TCP para reenviar um segmento perdido, e são o mesmo prazo do `connect` do convidado.

### `MessageType`: o primeiro byte

**Problema:** quem recebe uns bytes tem de saber que mensagem são, e quantos bytes tem.

```python
class MessageType(IntEnum):
    """The first byte of every message: it says what the message is, and so how long it is."""

    JOIN = 1  # guest to host: who is connecting, and where it takes the host's datagrams
    WELCOME = 2  # host to guest: the guest is in; what the room plays, and where to send datagrams
    READY = 3  # both ways: this player said yes ("Começar", or "Revanche")
    START = 4  # host to guest: both said yes; the number and the seed of the match that begins
    LEAVE = 5  # both ways: this player left the room
    THROW = 6  # guest to host: the petanque's guest let go of a throw, with the aim and charge it saw
```

- São as seis mensagens do lobby. O comentário de cada uma diz quem a manda e o que leva.
- O `THROW` é o lançamento da petanca: só o convidado o manda, e só depois de uma partida começar (#39).
- `IntEnum` é uma lista de nomes com um número cada, que se comportam como inteiros ([bases: Enum, IntEnum e IntFlag](../../../bases.md#enum-intenum-e-intflag)). Vai para a rede como um byte e compara-se com o byte que chega, sem conversões.
- Não há tipo 0: um byte a zero é sempre inválido, e os testes usam-no como lixo.
- O mesmo `READY` serve para «Começar», antes da primeira partida, e para «Revanche», no fim de cada uma. Não há forma de retirar o sim: quem se arrepende sai da sala (ADR 0029).

### Os formatos em bytes

**Problema:** cada mensagem tem de ter sempre o mesmo tamanho e a mesma ordem de campos, nos dois PCs.

```python
# One fixed layout per type, in network byte order, the type byte included (P8 p.20: binary).
JOIN: struct.Struct = struct.Struct("!B4sBH")  # type, magic, version, guest's UDP port: 8 bytes
WELCOME: struct.Struct = struct.Struct("!BBH")  # type, minigame, host's UDP port: 4 bytes
START: struct.Struct = struct.Struct("!BBI")  # type, match number, seed: 6 bytes
THROW: struct.Struct = struct.Struct("!BBff")  # type, match number, aim, charge: 10 bytes
ONLY_TYPE: struct.Struct = struct.Struct("!B")  # READY and LEAVE: the type says it all, 1 byte
SIZES: dict[int, int] = {
    MessageType.JOIN: JOIN.size,
    MessageType.WELCOME: WELCOME.size,
    MessageType.READY: ONLY_TYPE.size,
    MessageType.START: START.size,
    MessageType.LEAVE: ONLY_TYPE.size,
    MessageType.THROW: THROW.size,
}
```

- É o protocolo binário da P8 p.20, como nos comandos e no estado ([`p08_rede.md`](../../../p08_rede.md)). Cada `struct.Struct` é um formato preparado uma vez e usado muitas.
- `!` é a ordem de bytes da rede. `B` é um inteiro de 1 byte (0 a 255), `H` um de 2 bytes (0 a 65535, a porta), `I` um de 4 bytes (0 a 2³²−1, a semente) e `4s` são 4 bytes seguidos (a marca).
- O `Join` tem 8 bytes, o `Welcome` 4, o `Start` 6, o `Throw` 10 (`f` é um `float32`, de 4 bytes), e o `Ready` e o `Leave` 1: o tipo diz tudo.
- `SIZES` liga cada tipo ao seu tamanho. Os tamanhos saem dos formatos (`.size`), para nunca se escreverem à mão.
- Porque é que um dicionário com chaves `MessageType` aceita um `int` que chega da rede? Porque um `IntEnum` é um inteiro: `MessageType.JOIN == 1`, e os dois dão a mesma chave.

### `_check_port` e `_check_match_number`

**Problema:** uma porta ou um número de partida fora dos limites tem de dar erro logo, e com uma mensagem clara.

```python
def _check_port(port: int) -> None:
    if not MIN_PORT <= port <= MAX_PORT:
        raise ValueError(f"a UDP port must be in [{MIN_PORT}, {MAX_PORT}], got {port}")


def _check_match_number(number: int) -> None:
    if not 0 <= number < MATCH_NUMBERS:
        raise ValueError(f"match number must be in [0, {MATCH_NUMBERS - 1}], got {number}")
```

- Duas verificações, cada uma num sítio, usadas pelas mensagens, pelo `MatchNumbers` e pelo `Lobby`.
- Dão `ValueError`, como o resto do projeto para valores inválidos ([bases: Erros](../../../bases.md#erros-raise-try-e-with)). Sem elas, o `struct` dava outro erro, o `struct.error`, só na hora de mandar.
- O `_` no início do nome diz que são só deste ficheiro.

### As seis mensagens

**Problema:** dentro do jogo, uma mensagem deve ser um objeto com nome e campos, e não uns bytes soltos.

```python
@dataclass(frozen=True, slots=True)
class Join:
    """The guest's first message: the UDP port where it takes the host's states."""

    udp_port: int

    def __post_init__(self) -> None:
        _check_port(self.udp_port)


@dataclass(frozen=True, slots=True)
class Welcome:
    """The host's answer to a valid Join: what the room plays, and the UDP port where it takes
    the guest's commands."""

    minigame: MinigameId
    udp_port: int

    def __post_init__(self) -> None:
        _check_port(self.udp_port)


@dataclass(frozen=True, slots=True)
class Ready:
    """This player said yes to the next match."""


@dataclass(frozen=True, slots=True)
class Start:
    """Both said yes: the match begins, and all its datagrams start with this number (ADR 0026).
    The seed is the match's, the same on both PCs: the Pinta makes its arena from it, so only the
    seed travels, once, and never the arena (ADR 0046, ADR 0048)."""

    match_number: int
    seed: int = NO_SEED

    def __post_init__(self) -> None:
        _check_match_number(self.match_number)
        if not NO_SEED <= self.seed <= MAX_SEED:
            raise ValueError(f"a seed must be in [{NO_SEED}, {MAX_SEED}], got {self.seed}")


@dataclass(frozen=True, slots=True)
class Leave:
    """This player left the room."""


type Message = Join | Welcome | Ready | Start | Leave | Throw
```

- Cada mensagem é uma dataclass imutável (`frozen=True`), como os comandos ([bases: Dataclasses](../../../bases.md#dataclasses)). Duas mensagens com os mesmos campos são iguais, e é isso que os testes comparam.
- O `__post_init__` corre logo depois de o objeto nascer. Aqui verifica a porta, o número ou a semente, por isso uma mensagem inválida nunca chega a existir. Vale para as que o jogo cria e para as que chegam da rede.
- O `Join` leva a porta UDP do convidado, onde ele recebe o estado. O `Welcome` leva o minijogo da sala e a porta UDP do anfitrião, onde ele recebe os comandos. Assim, cada PC pode usar a porta que o sistema lhe der, e nenhuma porta UDP fica fixa (ADR 0029).
- O `Start` leva o número da partida, que vai à frente de cada datagrama dessa partida (ADR 0026; [explicação](match.md)), e a semente. A semente é a mesma nos dois PCs: a Pinta faz a arena a partir dela, por isso viaja só a semente, uma vez, e nunca a arena (ADR 0046 e 0048). Um `Start` criado sem semente fica com a `NO_SEED` (o `= NO_SEED` do campo).
- O `Ready` e o `Leave` não têm campos: o tipo diz tudo.
- `type Message = ...` dá um nome à união das seis: «uma mensagem é um `Join`, ou um `Welcome`, ou…». A barra `|` quer dizer «ou». A palavra `type` para isto existe desde o Python 3.12 (PEP 695). Não vem dos slides.
- A sexta, o `Throw`, fica de fora deste excerto: tem o seu bloco, mais abaixo, ao lado da caixa onde o anfitrião o guarda.

### `pack`: a mensagem em bytes

**Problema:** cada mensagem tem de virar os bytes do seu formato, prontos a mandar.

```python
READY_BYTES: bytes = ONLY_TYPE.pack(MessageType.READY)
LEAVE_BYTES: bytes = ONLY_TYPE.pack(MessageType.LEAVE)


def pack(message: Message) -> bytes:
    """The message in bytes, ready to send."""
    match message:
        case Join(udp_port):
            return JOIN.pack(MessageType.JOIN, MAGIC, VERSION, udp_port)
        case Welcome(minigame, udp_port):
            return WELCOME.pack(MessageType.WELCOME, minigame, udp_port)
        case Start(match_number, seed):
            return START.pack(MessageType.START, match_number, seed)
        case Throw(match_number, aim, charge):
            return THROW.pack(MessageType.THROW, match_number, aim, charge)
        case Ready():
            return READY_BYTES
        case Leave():
            return LEAVE_BYTES
```

- O `Ready` e o `Leave` são sempre os mesmos bytes, por isso fazem-se uma vez, ao carregar o ficheiro.
- O `match` escolhe pelo tipo da mensagem ([bases: match](../../../bases.md#match-escolher-pelo-valor)). Aqui faz mais do que escolher pelo valor: `case Join(udp_port)` quer dizer «se for um `Join`, chama `udp_port` ao seu campo». As dataclasses dizem ao `match` a ordem dos campos, por isso isto funciona sem mais código. É a parte do `match` que desmonta estruturas (PEP 634); não vem dos slides.
- A marca e a versão só vão no `Join`, a primeira mensagem. Depois dela, o anfitrião já sabe com quem fala.
- O `Start` vai com o número e a semente, e o `Throw` com o número, a mira e a carga, pela ordem do seu formato.

### `message_size` e `unpack_from`: dos bytes à mensagem

**Problema:** quem recebe tem de saber o tamanho de uma mensagem pelo primeiro byte, e depois lê-la, recusando tudo o que este jogo nunca manda.

```python
def message_size(first_byte: int) -> int:
    """How many bytes the message that starts with `first_byte` has. ValueError if no message
    starts with it."""
    size = SIZES.get(first_byte)
    if size is None:
        raise ValueError(f"no message starts with byte {first_byte}")
    return size


def unpack_from(data: Buffer, offset: int) -> Message:
    """The message at `offset`, which must be whole there. ValueError if it is not one this
    version of the game sends: other magic, other version, a minigame or a port out of range."""
    kind = ONLY_TYPE.unpack_from(data, offset)[0]  # the type byte
    message_size(kind)  # an unknown type stops here
    if kind == MessageType.JOIN:
        _, magic, version, udp_port = JOIN.unpack_from(data, offset)
        if magic != MAGIC:
            raise ValueError("not a guest of this game")
        if version != VERSION:
            raise ValueError(f"guest of version {version}, this game speaks {VERSION}")
        return Join(udp_port)
    if kind == MessageType.WELCOME:
        _, minigame, udp_port = WELCOME.unpack_from(data, offset)
        return Welcome(MinigameId(minigame), udp_port)
    if kind == MessageType.START:
        _, match_number, seed = START.unpack_from(data, offset)
        return Start(match_number, seed)
    if kind == MessageType.THROW:
        _, match_number, aim, charge = THROW.unpack_from(data, offset)
        return Throw(match_number, aim, charge)
    return Ready() if kind == MessageType.READY else Leave()
```

- `message_size` procura o tamanho no `SIZES`. O `.get` devolve `None` quando o byte não é de nenhum tipo, e aí dá `ValueError`.
- `unpack_from` lê a mensagem que começa em `offset`, sem copiar os bytes para outro sítio. A mensagem tem de estar inteira: quem garante isso é o `MessageReader`, no bloco seguinte.
- Primeiro lê só o byte do tipo, e o `message_size` para logo um tipo desconhecido.
- No `Join`, confere a marca e a versão. O `_` guarda o tipo, que já se leu e não faz falta.
- No `Welcome`, `MinigameId(minigame)` transforma o byte num minijogo. Um byte que não é de nenhum minijogo dá `ValueError`, porque é isso que um `Enum` faz com um valor que não tem.
- As portas e o número passam pelas verificações do `__post_init__` ao criar a mensagem. Uma porta 0 vinda da rede dá erro como uma porta 0 escrita no código.
- No `Start`, o número vem de um byte e a semente de quatro, e os dois cabem sempre. A verificação fica na mesma, porque o `Start` também se cria no jogo.
- No `Throw`, a mira e a carga chegam como `float32`, que pode trazer um NaN («não é um número»), um infinito ou uma carga fora de 0..1. O `__post_init__` recusa-os com `ValueError`, como uma porta 0.
- No fim só sobram o `Ready` e o `Leave`.
- É a validação da P8 Expanded p.42: conferir comprimentos e tipos antes de executar uma mensagem. A outra parte dessa validação, se a mensagem faz sentido naquele momento, está no `Lobby`.

### `MessageReader`: de um fluxo de bytes para mensagens

**Problema:** o TCP entrega um fluxo de bytes, e não mensagens. Um `recv` pode trazer meia mensagem, ou duas e um bocado da terceira.

```python
class MessageReader:
    """TCP carries a stream of bytes, not of messages (P8 Expanded p.25: "a persistent session
    needs explicit message framing"): one recv can bring half a message, or two and a bit. The
    reader keeps what arrived and hands out only whole messages, in order; the first byte of each
    says how long it is. It never holds more than one message's bytes, so a peer cannot make it
    grow."""

    __slots__ = ("_pending",)

    def __init__(self) -> None:
        self._pending: bytearray = bytearray()  # the start of a message still incomplete

    def feed(self, data: Buffer) -> list[Message]:
        """The whole messages that `data` completes, oldest first. ValueError at the first one
        that is invalid: nothing after it can be trusted to start where a message starts."""
        pending = self._pending
        pending += data
        messages: list[Message] = []
        offset = 0
        while offset < len(pending):
            size = message_size(pending[offset])
            if len(pending) - offset < size:
                break  # the rest of this message comes in a later recv
            messages.append(unpack_from(pending, offset))
            offset += size
        del pending[:offset]
        return messages
```

- Pensa numa carta que chega em vários envelopes, sem ordem de corte. Quem recebe junta os bocados e só lê uma frase quando a tem inteira.
- O TCP garante que os bytes chegam todos e pela ordem, mas não sabe onde acaba cada mensagem. O UDP sabe, porque cada datagrama é uma mensagem. A tabela da P8 Expanded p.11 diz isto mesmo: no TCP, os limites são da aplicação («Application framing»); no UDP, o datagrama guarda-os. Por isso o lobby tem de marcar os limites ele próprio: é o *framing* da P8 Expanded p.25. O exemplo dessa página lê até a ligação fechar, e uma sessão que fica aberta não pode fazer isso.
- Aqui, o limite sai do primeiro byte: o tipo dá o tamanho. Não é preciso um campo de comprimento nem um separador, como o `\n` do exemplo em texto da p.25.
- `_pending` é um `bytearray`, uma lista de bytes que se pode mudar. Guarda o início de uma mensagem que ainda não chegou toda.
- `feed` junta os bytes novos ao que estava guardado (`pending += data`). Depois, a partir do início:
  - lê o tamanho da mensagem pelo primeiro byte;
  - se ainda não há bytes que cheguem, para (`break`): o resto vem num `recv` seguinte;
  - se há, lê a mensagem e avança `offset` para a seguinte.
- `del pending[:offset]` apaga os bytes já lidos. No fim, só fica o bocado de uma mensagem incompleta, no máximo 7 bytes. Assim, o outro PC não consegue fazer o leitor crescer sem fim. É metade do «limitar o estado de cada ligação» da P8 Expanded p.42; a outra metade é a fila da thread, que tem um teto ([`link.md`](link.md), `MAX_QUEUED`).
- Um byte inválido dá `ValueError`, e nada depois dele se lê. Num fluxo, depois de um byte errado já não se sabe onde começa a mensagem seguinte. Quem chama, o `link.py`, fecha a ligação. As mensagens boas que vinham no mesmo `recv`, antes do lixo, também se perdem; não faz mal, porque a ligação acaba na mesma.
- Devolve uma lista nova em cada chamada. É uma lista por `recv`, não por frame, e o lobby troca uma mão-cheia de mensagens por sala.

### `LinkEvent`, `Link` e `LobbyEvent`: o que entra e o que sai

**Problema:** o lobby tem de saber, além das mensagens, se a ligação se fez ou caiu. E tem de dizer ao seu ecrã o que aconteceu.

```python
class LinkEvent(Enum):
    """What the connection reports besides the messages. Its thread queues them in the same queue,
    so they come in order with the messages (`party.net.link`)."""

    CONNECTED = auto()  # the guest's connect went through
    REFUSED = auto()  # the guest's connect failed: nobody listens there any more
    CLOSED = auto()  # the other side closed, the network fell, or a message was invalid


class Link(Protocol):
    """What a lobby uses of its connection, so the tests can give it one with no socket."""

    def send(self, message: Message) -> None: ...

    def poll(self) -> Sequence[Message | LinkEvent]: ...

    def close(self) -> None: ...


class LobbyEvent(Enum):
    """What the lobby tells its screen after each update or choice."""

    JOINED = auto()  # the two know each other: the lobby opens
    OTHER_READY = auto()  # the other player said yes
    STARTED = auto()  # both said yes: a match begins, with the number in `match_number`
    OTHER_LEFT = auto()  # the other player left the room, and said so
    CONNECTION_LOST = auto()  # after joining, the connection fell, or the other side broke the rules
    FAILED = auto()  # the room could not be joined: gone, taken, silent, or another version
```

- `LinkEvent` é o que a ligação conta sobre si própria: o `connect` do convidado passou, foi recusado, ou a ligação acabou. `auto()` dá um valor a cada nome; aqui o valor não interessa, porque estes eventos nunca vão para a rede.
- Os eventos vão na mesma fila das mensagens, por isso chegam pela ordem em que aconteceram. Um `CLOSED` nunca passa à frente da última mensagem que veio antes dele.
- `Link` é o contrato da ligação: mandar, ver o que chegou e fechar. O `TcpLink`, em `link.py`, cumpre-o sem herdar dele, e os testes dão ao lobby uma ligação falsa que também o cumpre ([`test_lobby.md`](../../tests/test_lobby.md)). É o mesmo truque do `Controller`: o lobby não sabe se fala com um socket ou com um teste.
- `LobbyEvent` é o que o lobby conta ao ecrã: os dois já se conhecem, o outro disse sim, a partida começou, o outro saiu, a ligação perdeu-se, ou não se conseguiu entrar. O ecrã decide o que mostrar ([`screens.md`](../screens.md)).
- `FAILED` é o fim antes de os dois se conhecerem: a sala já não existe, está ocupada, é de outra versão, ou o outro lado não disse nada a tempo.
- Depois de se conhecerem, há dois fins, e o ecrã pode dizer qual foi:
  - `OTHER_LEFT`: o outro jogador escolheu sair, e disse-o com um `Leave`;
  - `CONNECTION_LOST`: a ligação acabou sem `Leave` (a rede caiu, o outro jogo fechou de repente) ou o outro lado mandou uma mensagem fora do sítio.
- É para isto que serve o `Leave`. Sem ele, o fim da ligação não diz se o outro saiu de propósito ou se foi a rede.

### `MatchNumbers`: um número novo para cada partida

**Problema:** cada partida precisa de um número diferente do da anterior, também quando se muda de sala e quando os dois trocam de papel, para um datagrama atrasado da partida antiga ficar de fora (ADR 0026).

```python
class MatchNumbers:
    """This PC's match numbers: the game gives it a random first one, then each match gets one
    more, wrapping inside the byte of the datagrams' header. Two matches in a row never share a
    number, so a late datagram from the match before is told apart (ADR 0026). One object lives as
    long as the game and goes from room to room, on both sides: the host takes each number from it,
    and the guest moves it past each number the host starts. So after a match the two PCs' counters
    agree, and whichever hosts the next room, its first number comes after the last match the two
    played (ADR 0029)."""

    __slots__ = ("_next",)

    def __init__(self, first: int) -> None:
        _check_match_number(first)
        self._next: int = first

    def next(self) -> int:
        """Host side: the number of the match that begins."""
        number = self._next
        self.follow(number)
        return number

    def follow(self, number: int) -> None:
        """A match with `number` began on this PC, as host or guest: the next number this PC
        gives, if it hosts, comes after it."""
        self._next = (number + 1) % MATCH_NUMBERS
```

- É um contador, um por PC. `next` devolve o número atual e prepara o seguinte; é o que o anfitrião usa.
- `follow` é o lado do convidado: o anfitrião começou a partida `number`, e o contador deste PC salta para depois dela. O `next` usa o mesmo `follow`, por isso os dois lados avançam da mesma maneira.
- `% MATCH_NUMBERS` é o resto da divisão por 256: depois do 255 vem o 0, e o número cabe sempre num byte.
- O primeiro número dá-o o jogo, ao acaso (passo 2 da #19). Assim, um jogo que se fecha e se volta a abrir não começa sempre no mesmo número.
- O mesmo objeto vive o jogo todo e passa de sala em sala. Se cada sala tivesse o seu contador, a partida de uma sala nova podia repetir o número da última partida da sala anterior, e os datagramas atrasados dessa partida entravam na nova.
- Porque é que o convidado também avança o seu: imagina que o PC A foi anfitrião e a última partida foi a 41. Na sala seguinte, quem cria é o PC B. Se o contador de B nunca tivesse visto o 41, o número dele era um qualquer, e havia 1 hipótese em 256 de ser o 41. Com o `follow`, B ficou no 42, como A. Depois de uma partida, os dois contadores concordam, seja quem for o anfitrião a seguir.
- Porque basta somar 1: o número só tem de ser diferente nas partidas cujos datagramas ainda podem chegar. Com +1, as 255 partidas anteriores têm todas outro número ([explicação](match.md)).
- `__slots__` fixa os atributos do objeto, como nas dataclasses com `slots=True` ([bases: Dataclasses](../../../bases.md#dataclasses)).

### `Lobby`: a máquina de cada lado

**Problema:** os dois lados têm quase tudo em comum: o estado, o que o ecrã chama e o que fazer quando a ligação cai. Só a resposta a cada mensagem muda.

```python
class Lobby(ABC):
    """One side of the lobby, over its link. It is a small machine of its own: connecting, then
    joined, where each side's yes is a flag until both are up and a match starts; from any state it
    ends when a side leaves, the connection falls, or, before joining, the other side stays silent
    too long (P8 p.15: a TCP connection has states). Each message is checked against that state
    before it changes anything (P8 Expanded p.42): one out of place means the other side is not
    this game, and the lobby ends. Runs in the game loop's thread only; the link's thread just
    queues (Event Queue, P4 pp.34-35)."""

    __slots__ = (
        "_link",
        "_numbers",
        "_events",
        "_update_events",
        "_waited_ns",
        "udp_port",
        "minigame",
        "peer_udp_port",
        "joined",
        "local_ready",
        "remote_ready",
        "match_number",
        "match_seed",
        "closed",
    )

    def __init__(self, link: Link, udp_port: int, minigame: MinigameId | None, numbers: MatchNumbers) -> None:
        _check_port(udp_port)
        self._link: Link = link
        self._numbers: MatchNumbers = numbers  # the game's one counter, which goes from room to room
        # Time since the connection, while the other side has not said who it is; None while the
        # clock is stopped: once joined, and on the guest until its connect goes through.
        self._waited_ns: int | None = 0
        self._update_events: list[LobbyEvent] = []  # reused by every update
        self._events: list[LobbyEvent] = self._update_events  # the list the call under way fills
        self.udp_port: int = udp_port  # where this PC takes the other's datagrams
        self.minigame: MinigameId | None = minigame  # what the room plays; the guest learns it on joining
        self.peer_udp_port: int | None = None  # where the other PC takes datagrams, once joined
        self.joined: bool = False
        self.local_ready: bool = False  # this player said yes to the next match
        self.remote_ready: bool = False  # the other player did
        self.match_number: int | None = None  # the number of the last match that started
        self.match_seed: int | None = None  # and its seed
        self.closed: bool = False
```

- O lobby é uma pequena **máquina de estados**. A P8 p.15 mostra os estados de uma ligação TCP; o lobby tem os seus, por cima dela:

| Estado | Os atributos | Sai para |
|---|---|---|
| A ligar | `joined` falso; `_waited_ns` conta o tempo desde a ligação | juntos, com o `Join` e o `Welcome`; fechado, se a ligação cair ou se passarem 5 s |
| Juntos, à espera dos sins | `joined`; `local_ready` e `remote_ready` dizem quem já disse sim | partida a começar, com os dois sins; fechado, se alguém sair ou a ligação cair |
| Fechado | `closed` | nenhum: é o fim |

- Quando a partida começa, os dois sins voltam a falso, e o lobby fica outra vez à espera, agora para a revanche. Por isso, a primeira partida e cada revanche passam pelo mesmo caminho.
- Cada mensagem confere-se com o estado antes de mudar alguma coisa (P8 Expanded p.42). Uma mensagem fora do sítio, como um `Start` sem os dois sins, quer dizer que do outro lado não está este jogo, e o lobby acaba.
- O lobby só corre na thread do jogo. A thread da ligação só mete coisas numa fila (Event Queue, P4 pp.34–35; [`link.md`](link.md)), por isso nenhum destes atributos precisa de cadeado.
- `udp_port` é a porta onde este PC recebe os datagramas do outro, e `peer_udp_port` a do outro PC, que se fica a saber ao entrar. A sala usa a `peer_udp_port` para apontar a sua porta ao outro PC ([explicação](session.md)).
- `minigame` é o que a sala joga. O anfitrião sabe-o desde o início; o convidado fica a sabê-lo no `Welcome`, por isso começa em `None`.
- `match_number` é o número da última partida que começou neste lobby. O convidado usa-o para recusar um `Start` com o mesmo número.
- `_numbers` é o `MatchNumbers` do jogo, que vem de fora, para passar de sala em sala. Os dois lados recebem-no.
- `_waited_ns` é o relógio do prazo. Conta os nanossegundos desde a ligação enquanto o outro lado não disser quem é. `None` quer dizer «relógio parado»: depois de os dois se conhecerem, e no convidado enquanto o `connect` não passar. O anfitrião começa em 0, porque o lobby dele só nasce depois do `accept`, com a ligação já feita.
- A lista que o `update` devolve ao ecrã é sempre a mesma, esvaziada em cada frame: o `update` corre em todos os frames, e assim não se cria uma lista nova por frame (regra do projeto para os caminhos quentes).
- O `ready` devolve uma lista nova em cada chamada. Um ecrã pode chamar o `update` e o `ready` no mesmo frame, e até dois `ready`, se o jogador carregar duas vezes. Com uma lista partilhada, cada chamada esvaziava a que a anterior acabou de devolver, e o ecrã perdia esses eventos. O `ready` é uma tecla, não um frame, por isso a lista nova não pesa. `_events` aponta para a lista da chamada em curso, e é aí que os auxiliares escrevem.

### `update`, `ready` e `leave`: o que o ecrã chama

**Problema:** o ecrã tem de entregar ao lobby o que chegou da rede e o tempo que passou, uma vez por frame, e as escolhas do jogador: o sim e a saída.

```python
    def update(self, frame_ns: int) -> list[LobbyEvent]:
        """Once per frame: take what the link's thread queued since the last frame, in order, and
        answer it (P7 Expanded p.27: the loop applies a worker's result at a set point of the
        frame). Then the frame's time goes by: before joining, the other side has JOIN_TIMEOUT_NS
        from the connection to say who it is, and one that stays silent, as a program of another
        kind may, ends the lobby (P8 Expanded p.43: a timeout is a policy decision). What arrived
        is read first, so a long frame does not fail a join that came in time. And a frame counts
        only if the clock already ran when it began, so the frame in which the guest's connect went
        through takes nothing from the host's time. Returns what happened, in order, in a list that
        the next update reuses."""
        events = self._events = self._update_events
        events.clear()
        if self.closed:
            return events
        clock_ran = self._waited_ns is not None  # at the last update, or since the host's lobby was made
        for item in self._link.poll():
            if isinstance(item, LinkEvent):
                self._on_link(item)
            else:
                self._on_message(item)
            if self.closed:
                return events  # nothing after the end is read
        if clock_ran and self._waited_ns is not None:  # not joined in this frame
            self._waited_ns += frame_ns
            if self._waited_ns >= JOIN_TIMEOUT_NS:
                self._fall()
        return events
```

- O ecrã chama o `update` uma vez por frame, com os nanossegundos que o frame durou (`frame_ns`), como as salas fazem. O lobby pede à ligação o que chegou desde o frame anterior (`poll`) e trata cada coisa, pela ordem.
- É o que a P7 Expanded p.27 pede ao resultado de um trabalhador (*worker*): aplicá-lo num momento definido do frame, na thread do jogo. Aqui, o trabalhador é a thread da ligação.
- `isinstance(item, LinkEvent)` pergunta «isto é um evento da ligação?». Se for, vai para o `_on_link`; se não, é uma mensagem e vai para o `_on_message`. O `isinstance` não vem dos slides.
- Depois do fim, nada mais se lê (`return events`). Um `Ready` que chegue atrás de um `Leave` já não conta, e o relógio também já não anda.
- Só depois das mensagens passa o tempo do frame. Pensa num frame comprido, porque alguém arrastou a janela: o `Join` chegou cedo, mas o frame durou muito. Se o tempo contasse primeiro, o prazo acabava antes de o lobby ler um `Join` que chegou a horas.
- Um frame só conta se o relógio já andava quando ele começou. O `clock_ran` guarda isso antes de ler as mensagens: o relógio andava no fim do `update` anterior ou, no anfitrião, desde que o lobby nasceu. No convidado, o relógio arranca com o `CONNECTED`, que chega a meio de um frame. Se esse frame contasse, um frame comprido gastava o prazo do anfitrião antes de ele ter a ligação: o convidado mandava o `Join` e desistia logo a seguir. Foi um erro, apanhado numa revisão, e o teste `test_the_frame_of_the_connection_does_not_count` prova a correção ([`test_lobby.md`](../../tests/test_lobby.md)).
- Com o relógio a andar no início e no fim do frame, soma o frame. A segunda condição (`_waited_ns` não é `None`) é para o lado que conheceu o outro neste frame: o `_open` parou o relógio. Quando chega aos 5 s, o lobby acaba com `FAILED`, pelo `_fall`.
- Porque um prazo aqui e não no `recv`: antes de os dois se conhecerem, um PC com este jogo responde em milissegundos, e o silêncio quer dizer que está lá outra coisa. Depois, o silêncio é normal, porque um jogador pode levar o tempo que quiser a dizer sim. A P8 Expanded p.43 diz que o silêncio tanto pode ser perda como um processo parado, e que um timeout é uma decisão de política: esta é a nossa.
- O prazo vive no lobby, e não na thread, por duas razões. O lobby é Python puro, e o teste avança o tempo à mão, sem esperar 5 s. E a thread não precisa de saber em que fase está a conversa: só lê bytes, e as regras ficam todas no lobby (ver [`link.md`](link.md)).
- Um lobby fechado devolve a lista vazia e não pede nada à ligação.

**Problema:** o jogador carrega em «Começar» ou «Revanche»: o lobby tem de registar o sim e avisar o outro PC, sem deixar o sim contar duas vezes nem antes de os dois se conhecerem.

```python
    def ready(self) -> list[LobbyEvent]:
        """The local player said yes. Before the lobby opens, after it ends, or a second time, it
        changes nothing. Returns what happened in a new list, so the list of the frame's update and
        that of an earlier yes stay as they were: a screen may hold several in one frame. A yes is a
        key press, not a frame, so the new list costs nothing that matters."""
        events: list[LobbyEvent] = []
        self._events = events
        if self.joined and not self.closed and not self.local_ready:
            self.local_ready = True
            if self._send(Ready()):  # the other side shows it
                self._after_ready()
        return events
```

- O ecrã chama o `ready` quando o jogador escolhe «Começar» ou «Revanche».
- Só conta com os dois já juntos, com o lobby aberto e se o jogador ainda não tiver dito sim. Um segundo sim não manda um segundo `Ready`, e um sim antes do `Welcome` não faz nada.
- Manda o `Ready`, para o outro ecrã mostrar que este jogador está pronto. Se o envio passou, chama o `_after_ready`: no anfitrião, é aí que a partida pode começar.
- Devolve o que aconteceu, numa lista nova: no anfitrião, pode ser o `STARTED`; se o envio falhar, o `CONNECTION_LOST`. A lista do `update` desse frame e a de um sim anterior ficam como estavam. Antes da correção, o `ready` reutilizava uma lista sua, e um segundo sim no mesmo frame esvaziava o `[STARTED]` do primeiro; o teste `test_a_second_yes_keeps_the_events_of_the_first` prova a correção.
- Esse segundo sim não é repetido: a partida que começou pôs os dois sins a falso, por isso já é o sim à revanche, e o outro ecrã mostra-o. O lobby não tem como distinguir uma tecla a mais de um sim a sério. Quem o evita é o ecrã do lobby, que deixa de ler as teclas do lobby assim que a partida começa ([`screens.md`](../screens.md); ver os limites).

**Problema:** quem sai tem de avisar o outro lado, se já se conhecem, e fechar a ligação, sem esperar por uma ligação ainda a meio e sem falhar se a rede já caiu.

```python
    def leave(self) -> None:
        """The local player left: once joined, the other side is told, if the connection still
        works, and the link closes. Before joining nothing is sent: the guest's connect may still be
        under way, and a send would wait for it. The other side reads the end of the stream."""
        if self.closed:
            return
        if self.joined:
            try:
                self._link.send(Leave())
            except OSError:
                pass  # the connection already fell, so there is nobody to tell
        self._close()
```

- O jogador saiu da sala. Se os dois já se conheciam, o lobby avisa o outro com um `Leave`. Depois fecha a ligação.
- Antes de se conhecerem, não manda nada, só fecha. O `connect` do convidado pode ainda estar a meio, e um envio nesse momento ficava à espera dele: até 5 s com o jogo congelado, medido no Windows ([`link.md`](link.md)). Do outro lado, o fim da ligação chega na mesma, e dá `FAILED`, que é o que interessa antes de se conhecerem.
- Se a ligação já caiu, o envio dá `OSError`, e não há ninguém a quem avisar: ignora-se e fecha-se na mesma. É o único sítio onde um erro se ignora, e o comentário diz porquê.
- Não devolve eventos: quem saiu foi este jogador, e o ecrã já sabe.
- Sair duas vezes não faz nada.

**Problema:** quando a partida fica 3 s sem ouvir o outro PC, a sala acaba. O outro PC, se ainda lá estiver, tem de ler uma queda, e não uma saída.

```python
    def drop(self) -> None:
        """The match heard nothing from the other PC for too long (ADR 0031): the link closes
        without a word. A `Leave` would tell the other side, if it is still there, that this player
        chose to go; without it, the other side reads the end of the stream, as for any fall, and
        says the connection fell. After the end it does nothing."""
        if not self.closed:
            self._close()
```

- É o `leave` sem o `Leave`: fecha a ligação e não diz nada. Do outro lado, o fim da ligação dá `CONNECTION_LOST`, «A ligação caiu.» (passo 3b da #19, ADR 0032).
- **Porque não o `leave`?** O `Leave` quer dizer «saí por vontade», e o outro ecrã mostrava «O outro jogador saiu.». Quem ficou calado foi o outro PC, ou a rede: dizer-lhe que ele saiu era falso.
- Quem o chama é a sala (`RoomSession.lose`), quando a partida diz que o outro ficou calado ([`session.md`](session.md)). Não devolve eventos, como o `leave`: quem decidiu foi este PC, e o ecrã já sabe.
- Num lobby já fechado, não faz nada.

### Os auxiliares da base

**Problema:** os dois lados mandam mensagens, abrem o lobby, começam partidas e acabam da mesma maneira. Escreve-se uma vez, na base.

```python
    def _on_link(self, event: LinkEvent) -> None:
        """Only the guest's link ever connects; any other report is the end of the connection."""
        self._fall()

    @abstractmethod
    def _on_message(self, message: Message) -> None:
        """Check one message against the state, then act on it."""

    def _after_ready(self) -> None:
        """What a side does once its own yes went out; the host checks whether both are in."""

    def _send(self, message: Message) -> bool:
        """Send, or end the lobby if the connection fell. Returns whether it went."""
        try:
            self._link.send(message)
        except OSError:
            self._fall()
            return False
        return True

    def _open(self, peer_udp_port: int) -> None:
        """The two know each other: the lobby opens."""
        self.peer_udp_port = peer_udp_port
        self.joined = True
        self._waited_ns = None  # from now on silence is normal: a player may take long to say yes
        self._events.append(LobbyEvent.JOINED)

    def _begin(self, match_number: int, seed: int) -> None:
        self.match_number = match_number
        self.match_seed = seed
        self.local_ready = self.remote_ready = False  # the next match needs two new yeses
        self._events.append(LobbyEvent.STARTED)

    def _other_left(self) -> None:
        """The other player said it left: the screen can say so, rather than that the network
        fell."""
        self._end(LobbyEvent.OTHER_LEFT)

    def _fall(self) -> None:
        """The other side is gone without a word, or is not this game: the lobby ends."""
        self._end(LobbyEvent.CONNECTION_LOST if self.joined else LobbyEvent.FAILED)

    def _end(self, event: LobbyEvent) -> None:
        self._events.append(event)
        self._close()

    def _close(self) -> None:
        self.closed = True
        self._link.close()
```

- `_on_link`: na base, qualquer evento da ligação é o fim. A ligação do anfitrião já vem feita do `accept`, por isso nunca manda o `CONNECTED`; só o convidado o trata, e reescreve este método.
- `_on_message` é **abstrato**: cada lado tem de o escrever, e a base não se pode usar sozinha. É aqui que o anfitrião e o convidado diferem.
- `_after_ready` não faz nada na base. Só o anfitrião o reescreve.
- `_send` manda uma mensagem e diz se ela foi. Se a ligação caiu (`OSError`), o lobby acaba logo. Assim, nenhum sítio do código tem de tratar o erro à parte.
- `_open` abre o lobby: guarda a porta UDP do outro, marca os dois como juntos, para o relógio do prazo e avisa o ecrã com o `JOINED`.
- `_begin` começa uma partida: guarda o número, põe os dois sins a falso, porque a revanche precisa de dois sins novos, e avisa o ecrã com o `STARTED`.
- `_other_left` é o fim com aviso: o outro mandou um `Leave`, e o ecrã recebe `OTHER_LEFT`.
- `_fall` é o fim sem aviso: o outro lado foi embora sem dizer nada, ficou calado até ao prazo, ou não é este jogo. Antes de os dois se conhecerem é `FAILED`; depois, `CONNECTION_LOST`.
- `_end` junta o evento à lista e fecha. `_close` marca o lobby como fechado e fecha a ligação. Depois disto, o `update` e o `ready` já não fazem nada.
- A base dá as operações (`_send`, `_open`, `_begin`, `_other_left`, `_fall`) e cada lado escreve o seu `_on_message` com elas. Lembra o Subclass Sandbox da P4 pp.28–29, mas em pequeno, com só dois lados; o código não o regista como esse padrão.

### `Throw` e `ThrowInbox`: o lançamento da petanca por TCP (#39)

**Problema:** na petanca em rede, o lançamento do convidado tem de chegar ao anfitrião uma vez, inteiro, e com a mira e a força que o convidado viu (ADR 0054).

```python
@dataclass(frozen=True, slots=True)
class Throw:
    match_number: int
    aim: float
    charge: float

    def __post_init__(self) -> None:
        _check_match_number(self.match_number)
        if not math.isfinite(self.aim):
            raise ValueError(f"an aim must be a finite number, got {self.aim}")
        if not 0.0 <= self.charge <= 1.0:  # a NaN fails this too
            raise ValueError(f"a charge must be in [0, 1], got {self.charge}")
```

- **A mensagem** leva o número da partida, para um lançamento atrasado de uma partida anterior não entrar nesta, e a mira e a carga.
- **Recusa valores impossíveis** antes de tocarem na simulação: uma mira que não é um número (NaN, infinito) e uma carga fora de 0..1. É a regra da P8 Expanded p.42: validar antes de executar. A comparação `0.0 <= x <= 1.0` é falsa para NaN, por isso apanha-o também.

**Problema:** o lobby recebe os lançamentos do convidado uma vez por frame, mas a petanca tira-os um por tick; precisam de um sítio onde esperam, pela ordem em que chegaram.

```python
class ThrowInbox:
    def put(self, aim: float, charge: float) -> None:
        self._throws.append((aim, charge))

    def take(self) -> tuple[float, float] | None:
        return self._throws.popleft() if self._throws else None
```

- **Uma fila** (Event Queue, P4 pp.34–35): o lobby põe, uma vez por frame, e a simulação tira, um lançamento por tick. As duas correm na thread do jogo; a thread da ligação só mete as mensagens na fila do lobby.
- **`deque`** é uma lista com as duas pontas rápidas: tirar do início (`popleft`) não obriga a mexer no resto.

### `HostLobby`: o árbitro

**Problema:** o anfitrião deixa o convidado entrar e decide quando começa cada partida, com que número.

```python
class HostLobby(Lobby):
    """The host's side, and the referee, since the host has the authority (ADR 0026): it lets the
    guest in, and starts each match, with a new number, once it has both yeses. Neither side
    decides alone, and the two never disagree on the number."""

    __slots__ = ("_room", "_draw_seed", "throws")

    def __init__(
        self, link: Link, udp_port: int, minigame: MinigameId, numbers: MatchNumbers,
        draw_seed: Callable[[], int] = lambda: random.randint(NO_SEED + 1, MAX_SEED),
    ) -> None:
        """Made once the guest's connection is accepted, so the clock of the join starts now.
        `draw_seed` gives each match its seed, at random unless a test says otherwise."""
        super().__init__(link, udp_port, minigame, numbers)
        self._room: MinigameId = minigame
        self._draw_seed: Callable[[], int] = draw_seed
        self.throws: ThrowInbox = ThrowInbox()  # the petanque's guest's throws, for the simulation
```

- O anfitrião é quem corre a simulação (ADR 0026), por isso também é o árbitro do lobby. Nenhum lado começa sozinho, e os dois nunca discordam do número, porque só um o escolhe.
- O lobby do anfitrião nasce com a ligação já feita, logo a seguir ao `accept`. Por isso o relógio do prazo começa aqui, a zero, como a base o deixa.
- **`_draw_seed`** sorteia a semente de cada partida (#32): de 1 a 2³²−1, nunca a 0 (a arena sem blocos). Um teste pode dar a sua função, para saber a semente.
- `_room` é o minijogo da sala, que vai no `Welcome`. Fica guardado à parte com o tipo `MinigameId`, sem o `None` do atributo da base.
- **`throws`** é a caixa dos lançamentos do convidado (#39), um `ThrowInbox` que a petanca do anfitrião lê ([`app.md`](../app.md)). Não tem o `_` à frente porque quem a lê é a petanca, de fora do lobby.

**Problema:** o anfitrião tem de reagir a cada mensagem do convidado conforme a fase em que está, e acabar a sala se vier uma que não faz sentido naquele momento.

```python
    def _on_message(self, message: Message) -> None:
        match message:
            case Join(udp_port) if not self.joined:
                if self._send(Welcome(self._room, self.udp_port)):
                    self._open(udp_port)
            case Ready() if self.joined and not self.remote_ready:
                self.remote_ready = True
                self._events.append(LobbyEvent.OTHER_READY)
                self._start_if_both()
            case Leave() if self.joined:
                self._other_left()
            case Throw(match_number, aim, charge) if self.joined and self.match_number is not None:
                if match_number == self.match_number:  # one of a match before is late, and harmless
                    self.throws.put(aim, charge)
            case _:  # out of place: the guest is not this game
                self._fall()
```

- Cada `case` tem uma **guarda**, o `if` depois do padrão: o caso só corre se o tipo bater certo e a condição for verdadeira. É assim que cada mensagem se confere com o estado.
- Um `Join` antes de os dois se conhecerem: responde com o `Welcome` e abre o lobby com a porta UDP do convidado. Se o `Welcome` não passar, o `_send` já acabou o lobby.
- Um `Ready` com os dois juntos e o convidado ainda sem sim: marca o sim dele, avisa o ecrã e vê se a partida pode começar.
- Um `Leave` com os dois juntos: o convidado saiu, e o ecrã recebe `OTHER_LEFT`.
- Um `Throw` depois de uma partida começar (#39): se for desta partida, vai para a caixa `throws`, que a petanca do anfitrião lê. Um de uma partida anterior chegou tarde e não faz mal: ignora-se, sem acabar o lobby. Antes de qualquer partida, é uma mensagem fora do sítio.
- Tudo o resto vai para o `case _` e acaba o lobby com `_fall`. São as mensagens fora do sítio: um segundo `Join`, um `Ready` ou um `Leave` antes do `Join`, um segundo `Ready`, ou um `Welcome` ou um `Start`, que o convidado nunca manda.

**Problema:** a partida só pode começar quando os dois disseram sim, seja qual for o primeiro a dizê-lo, e os dois PCs têm de receber o mesmo número e a mesma semente.

```python
    def _after_ready(self) -> None:
        self._start_if_both()

    def _start_if_both(self) -> None:
        if self.local_ready and self.remote_ready:
            number, seed = self._numbers.next(), self._draw_seed()
            if self._send(Start(number, seed)):
                self.throws.clear()  # nothing of the match before carries into this one
                self._begin(number, seed)
```

- A partida pode começar em dois momentos: quando chega o sim do convidado, ou quando o anfitrião diz o seu. Os dois caminhos acabam no `_start_if_both`.
- Com os dois sins, tira o número seguinte e sorteia a semente, manda o `Start` com os dois e começa a partida deste lado. A semente é o que faz os dois PCs jogarem na mesma arena da Pinta: o anfitrião sorteia-a, e o convidado recebe-a (ADR 0046 e 0048). O convidado começa a sua quando o `Start` lhe chegar.
- Cada partida começa com a caixa dos lançamentos vazia: um que ficasse da anterior saía sozinho na nova.
- Como o TCP entrega pela ordem (P8 Expanded p.11), o convidado recebe sempre o `Ready` do anfitrião antes do `Start`. Por isso pode exigir os dois sins antes de aceitar o `Start`.

### `GuestLobby`: o lado do convidado

**Problema:** o convidado tem de se apresentar quando a ligação se faz, e só começa uma partida quando o anfitrião o diz.

```python
class GuestLobby(Lobby):
    """The guest's side: it says who it is once connected, and starts a match only on the host's
    word, after both yeses, with a number other than the last one's. Each number it starts moves
    the game's counter past it, so if this PC hosts the next room, it does not repeat it."""

    __slots__ = ()

    def __init__(self, link: Link, udp_port: int, numbers: MatchNumbers) -> None:
        super().__init__(link, udp_port, None, numbers)
        self._waited_ns = None  # until connected, the link's connect has its own deadline

    def _on_link(self, event: LinkEvent) -> None:
        if event is LinkEvent.CONNECTED:
            self._waited_ns = 0  # from the next frame, the host has JOIN_TIMEOUT_NS to welcome it
            self._send(Join(self.udp_port))
        else:
            self._fall()
```

- O convidado ainda não sabe o minijogo, por isso passa `None` à base.
- `__slots__ = ()`: não acrescenta atributos, mas tem de o dizer, para os objetos continuarem sem dicionário de atributos.
- O lobby do convidado nasce antes de a ligação existir, ao mesmo tempo que o `connect` arranca. Por isso o relógio começa parado (`None`): enquanto liga, quem tem prazo é o `connect`, na thread ([`link.md`](link.md)).
- Quando a ligação se faz (`CONNECTED`), o relógio vai a zero e o convidado manda o `Join` com a sua porta UDP. O frame em que isto acontece não conta (ver o `update`): a partir do seguinte, o anfitrião tem 5 s para responder com o `Welcome`.
- Um `REFUSED` ou um `CLOSED` acabam o lobby, e como ainda não se juntou, o ecrã recebe `FAILED`.

**Problema:** o convidado tem de aceitar cada mensagem do anfitrião só na fase certa, começar a partida só com um `Start` que chega depois dos dois sins, e poder mandar ao anfitrião o lançamento da petanca.

```python
    def _on_message(self, message: Message) -> None:
        match message:
            case Welcome(minigame, udp_port) if not self.joined:
                self.minigame = minigame
                self._open(udp_port)
            case Ready() if self.joined and not self.remote_ready:
                self.remote_ready = True
                self._events.append(LobbyEvent.OTHER_READY)
            case Start(match_number, seed) if (
                self.local_ready and self.remote_ready and match_number != self.match_number
            ):
                self._numbers.follow(match_number)
                self._begin(match_number, seed)
            case Leave() if self.joined:
                self._other_left()
            case _:  # out of place, a Throw too, which only the guest sends: the host is not this game
                self._fall()

    def throw(self, aim: float, charge: float) -> None:
        if self.joined and not self.closed and self.match_number is not None:
            self._send(Throw(self.match_number, aim, charge))
```

- Um `Welcome` antes de se juntar: fica a saber o minijogo e abre o lobby com a porta UDP do anfitrião.
- Um `Ready` do anfitrião: marca o sim dele. O convidado nunca começa a partida sozinho.
- Um `Start` só vale com três condições: o convidado disse sim, o anfitrião disse sim, e o número é diferente do da última partida deste lobby. Um anfitrião deste jogo nunca repete o número (`MatchNumbers` soma 1), por isso um número repetido quer dizer que do outro lado está outra coisa. É a «janela de sequência» que a P8 Expanded p.42 manda conferir.
- Antes de começar, o `follow` passa o contador do jogo para depois deste número. Se este PC criar a sala seguinte, o primeiro número dele já não repete este.
- Um `Leave` com os dois juntos: o anfitrião saiu, e o ecrã recebe `OTHER_LEFT`.
- Tudo o resto acaba o lobby com `_fall`: um segundo `Welcome`, um `Join`, um `Ready` ou um `Leave` antes do `Welcome`, um segundo `Ready`, um `Start` sem os dois sins, ou um `Throw`, que só o convidado manda.
- **`throw`** (#39) é o que o `ThrowSender` da petanca chama quando o jogador larga ([`room.md`](../minigames/petanque/room.md)): manda o `Throw` com o número da partida em curso. Fora de uma partida, ou com o lobby fechado, não manda nada.

## Limites conhecidos

- **Depois de se conhecerem, uma queda sem aviso não se vê logo.** Se o Wi-Fi do outro PC cair, nenhum lado recebe o fim da ligação. Enquanto ninguém mandar nada, o lobby continua à espera. Só quando um envio esgota os reenvios do TCP é que a ligação dá erro e o lobby acaba; isto não se mediu. O prazo de 5 s só vale antes de os dois se conhecerem, porque à espera do sim o silêncio é normal (P8 Expanded p.43: um timeout é uma decisão de política). Durante a partida, os datagramas param, e a partida dá por isso ao fim de 3 s de silêncio; aí, o `drop` fecha a ligação, e o outro lado, se ainda lá estiver, lê o fim dela ([explicação](remote_match.md)).
- **O lobby não sabe se há uma partida a decorrer.** Um `Ready` que chegue a meio da partida conta para a revanche. O jogo só manda o sim no fim da partida, na opção «Revanche» do ecrã de fim em rede ([`screens.md`](../screens.md)); a partida não tem tecla que o mande.
- **O sim não se retira.** Quem se arrepende sai da sala (ADR 0029).
- **Quem o usa:** a sala (`RoomSession`) e os ecrãs das salas, do lobby e da partida em rede chamam o `update`, o `ready`, o `leave` e o `drop`, e a `app.py` sorteia o primeiro número ([`session.md`](session.md), [`screens.md`](../screens.md)). A partida em rede usa as portas UDP e o número ([`remote_match.md`](remote_match.md)).
- **O contrato, e onde os ecrãs o cumprem.** Todas as maneiras de sair da sala chamam o `leave`. Sem ele, a ligação e a thread ficam abertas, e o outro lado só dá por isso quando um envio falhar. O Esc no lobby chama-o no próprio ecrã; a saída da sala do anfitrião e do ecrã de entrada chama-o no `exit`, se os dois ainda não se conheciam; e fechar a janela no lobby chama-o no `finally` do `run` ([`app.md`](../app.md)). Na partida em rede, «Sair da sala» chama-o no menu por cima e no fim, e o Esc no fim; fechar a janela chama-o no `finally`. Num lobby já fechado, o `leave` não faz nada, por isso chamá-lo sempre é seguro. Com uma partida começada que o ecrã ainda não mostra, nem o lobby nem o fim em rede leem o Enter: um segundo sim já é o sim à revanche (ver o `ready`). Por fim, o `HostLobby` que nasce no frame do `accept` só recebe o primeiro `update` no frame seguinte; o ecrã da sala do anfitrião é que o garante. No mesmo frame, o tempo desse frame, que passou quase todo antes de a ligação existir, contava para o prazo do convidado: o mesmo erro que o convidado tinha com o `CONNECTED`, do lado do anfitrião.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| TCP: fluxo de bytes pela ordem, com os limites das mensagens a cargo da aplicação | P8 Expanded p.11 | o lobby confia na ordem (o `Ready` do anfitrião chega sempre antes do `Start`) e marca os limites ele próprio |
| Estados de uma ligação TCP | P8 p.15 | o `Lobby` tem os seus: a ligar, juntos, fechado |
| Protocolo binário | P8 p.20 | as seis mensagens em `struct`, de 1 a 10 bytes |
| TCP para o que tem de chegar uma vez | P8 pp.14–17 | o `Throw` da petanca (#39) |
| Fluxo fiável quando a mensagem completa e ordenada pesa mais do que a frescura | P8 Expanded p.15 | o lobby vai por TCP, e a partida por UDP (ADR 0026) |
| *Framing* explícito numa sessão que fica aberta | P8 Expanded p.25 | o `MessageReader` corta o fluxo pelo tamanho que o primeiro byte dá |
| Validar comprimentos, tipos e janelas de sequência antes de executar; limitar o estado por ligação | P8 Expanded p.42 | o `unpack_from`, as guardas dos `case`, o número diferente no `Start`, o leitor que não cresce |
| Um timeout é uma decisão de política | P8 Expanded p.43 | 5 s para os dois se conhecerem (`JOIN_TIMEOUT_NS`), e nenhum prazo depois |
| O resultado de um trabalhador aplica-se num momento definido do frame | P7 Expanded p.27 | o `update`, uma vez por frame |
| Event Queue | P4 pp.34–35 | a thread da ligação mete, o `update` tira |

Fora dos slides: o `match` com padrões de classe e guardas (PEP 634), o `type` para dar nome a uma união (PEP 695), o `Buffer` (PEP 688), o `bytearray`, o `isinstance` e o `__slots__` numa classe que não é dataclass.

## O que dizer na defesa

- **Framing:** "O TCP entrega bytes, não mensagens: um `recv` pode trazer meia mensagem ou duas. O primeiro byte de cada mensagem é o tipo, e o tipo dá o tamanho, por isso o `MessageReader` só entrega mensagens inteiras. É o *framing* explícito da P8 Expanded p.25."
- **Árbitro:** "O anfitrião tem a autoridade, como na partida. O convidado manda o seu sim, e o anfitrião, com os dois, manda o `Start` com o número. Assim, os dois nunca discordam de quando começa nem do número."
- **Validação pelo estado:** "Cada mensagem confere-se com o estado antes de mudar alguma coisa, como a P8 Expanded p.42 pede. Um `Start` sem os dois sins, ou um segundo `Join`, quer dizer que do outro lado não está este jogo, e o lobby fecha a ligação. Antes de os dois se conhecerem, o silêncio também conta: ao fim de 5 s, a sala acaba."

## Perguntas que o docente pode fazer

1. **Porque é que o lobby vai por TCP e a partida por UDP?** No lobby, cada mensagem tem de chegar, e pela ordem: um `Ready` perdido deixava os dois à espera para sempre. E não há pressa de frescura, que é o caso em que a P8 Expanded p.15 aceita o fluxo fiável. Na partida é ao contrário: um comando atrasado já não serve (ADR 0026).
2. **Como é que quem recebe sabe onde acaba cada mensagem?** Pelo primeiro byte, que é o tipo, e o tipo dá o tamanho: 8 bytes o `Join`, 4 o `Welcome`, 6 o `Start`, 10 o `Throw`, 1 o `Ready` e o `Leave`. O `MessageReader` guarda o que sobra até a mensagem chegar inteira.
3. **E se chegar um byte que não é de nenhuma mensagem?** O `MessageReader` dá `ValueError`, e a ligação fecha. Num fluxo, depois de um byte errado já não se sabe onde começa a mensagem seguinte.
4. **Um programa qualquer pode ligar-se à porta do anfitrião?** Pode ligar-se, mas a primeira mensagem tem de ser um `Join` com a marca `TPJL` e a versão do protocolo (`VERSION`, hoje 6). Se não for, a ligação fecha, e o ecrã do anfitrião recebe `FAILED`. Um programa que se ligue e fique calado também: ao fim de 5 s, o prazo acaba com a sala. Como o anfitrião deixa de escutar depois da primeira ligação, essa sala acaba ali, e quem quiser jogar cria outra ([`link.md`](link.md)).
5. **Porque é que o convidado não pode começar a partida quando tem os dois sins?** Porque os dois sins podem cruzar-se na rede, e cada lado teria de chegar sozinho ao mesmo número. Com um só árbitro, há um só número.
6. **Como sabem que o `Ready` do anfitrião chega antes do `Start`?** O anfitrião manda-os por essa ordem na mesma ligação TCP, e o TCP entrega pela ordem (P8 Expanded p.11). Por isso o convidado pode exigir os dois sins antes de aceitar o `Start`, e recusar um `Start` sem eles.
7. **Porque é que o número da partida não pode repetir-se?** Porque cada datagrama da partida começa por ele, e o anfitrião deita fora os de outra partida. Um número repetido deixava entrar datagramas atrasados da partida anterior (ADR 0026; [`remote_commands.md`](remote_commands.md)).
8. **Porque é que o `MatchNumbers` passa de sala em sala, e porque é que o convidado também o tem?** Porque, se cada sala começasse a contar de novo, a primeira partida de uma sala nova podia ter o número da última partida da sala anterior. E os dois podem trocar de papel: se o convidado criar a sala seguinte, o contador dele tem de já ter passado o último número. Por isso o convidado avança o seu a cada `Start` (`follow`), e depois de uma partida os dois contadores concordam.
9. **Porque é que o primeiro número é ao acaso?** Para um jogo que se fecha e se volta a abrir não começar sempre no mesmo número.
10. **Porque é que um sim não se pode retirar?** Um cancelamento podia cruzar-se com o `Start` que o anfitrião já mandou, e os dois ficavam a discordar. Quem se arrepende sai da sala (ADR 0029).
11. **Porque não usaram uma tabela de transições, como no fluxo do jogo?** As transições dependem de mais do que o par (estado, mensagem): o `Start` também depende dos dois sins e do número. Ficava uma tabela com condições. O `match` com guardas diz o mesmo em três casos por lado, e o `case _` é a passagem para o fim de tudo o que não está previsto.
12. **Isto é o Subclass Sandbox?** Parece: a base dá as operações (`_send`, `_begin`, `_fall`), e cada lado escreve o seu `_on_message` com elas, como na P4 pp.28–29. Mas são só dois lados, e a base também tem comportamento partilhado (`update`, `ready`, `leave`); por isso o código não o regista como esse padrão.
13. **Como testam isto sem rede?** O lobby só conhece o contrato `Link`. Os testes dão-lhe uma ligação falsa, que passa as mensagens por bytes e de volta, como na rede, e assim testam cada caso, também os que uma rede real raramente dá ([`test_lobby.md`](../../tests/test_lobby.md)).
14. **E se o Wi-Fi do outro PC cair a meio do lobby?** Antes de os dois se conhecerem, o prazo de 5 s apanha-o. Depois, nenhum lado recebe o fim da ligação, e o lobby só dá por isso quando um envio esgotar os reenvios do TCP. É um limite conhecido. Um prazo aí não serve, porque à espera do sim o silêncio é normal.
15. **Para que serve o `Leave`, se fechar a ligação já avisa o outro lado?** O fim da ligação não diz porquê. Com o `Leave`, o ecrã sabe que o outro saiu de propósito (`OTHER_LEFT`); sem ele, foi a rede ou um erro (`CONNECTION_LOST`). Antes de os dois se conhecerem não se manda: o `connect` podia estar a meio, e o envio congelava o jogo à espera dele.
16. **Porque é que o `update` reutiliza a sua lista e o `ready` cria uma nova?** O `update` corre em todos os frames, e uma lista nova por frame é lixo que se evita. O `ready` é uma tecla, e um ecrã pode chamá-lo depois do `update`, ou duas vezes, no mesmo frame. Com uma lista partilhada, cada chamada esvaziava a que a anterior devolveu, e perdiam-se eventos, como o `STARTED`.
17. **Porque é que o frame da ligação não conta para o prazo?** O relógio do convidado arranca com o `CONNECTED`, que chega a meio de um frame. Num frame comprido, esse tempo passou quase todo antes de haver ligação, e o anfitrião ficava sem prazo: o convidado mandava o `Join` e desistia no mesmo frame. Por isso um frame só conta se o relógio já andava quando ele começou.
18. **Se a partida fica calada 3 s, porque é que o lobby fecha sem mandar o `Leave`?** Porque o `Leave` quer dizer «saí por vontade», e o outro PC mostrava «O outro jogador saiu.». Foi a rede, ou o outro PC, que ficou calado. Sem `Leave`, o outro lado lê o fim da ligação e diz «A ligação caiu.», que é o que aconteceu (`drop`, ADR 0032).
- **Porque é que a semente vai no `Start` e não em cada estado?** Porque é uma por partida, e o TCP entrega-a de certeza, antes da partida começar. Assim, os dois PCs montam a mesma arena já no tick 0, antes do primeiro estado chegar.
- **Porque subiram a versão para 3?** Porque o `Start` passou de 2 para 6 bytes. Um jogo da versão 2 leria o `Start` com o tamanho errado; com a versão nova, o anfitrião recusa-o logo no `Join`.
