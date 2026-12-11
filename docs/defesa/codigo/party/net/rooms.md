# `party/net/rooms.py`

**Em resumo:** para jogar em rede, um PC cria uma sala e o outro tem de a encontrar sem escrever o IP dele. O PC da sala grita, duas vezes por segundo, «tenho uma sala de hóquei», mas só para quem está à escuta num endereço combinado. O outro PC escuta nesse endereço, vê de onde veio cada grito e mostra a lista das salas. Uma sala que se cala durante 5 s sai da lista.

## A ideia, sem código

Pensa num grupo de mensagens. Quem quer saber de jogos de hóquei entra no grupo. O anfitrião escreve no grupo, a cada meio segundo, «tenho sala de hóquei». Quem está no grupo vê a mensagem e o número de quem a mandou, e não precisa que ninguém lho dite. Quem não está no grupo não recebe nada, ao contrário de um altifalante, que obriga toda a gente a ouvir. Se o anfitrião deixar de escrever durante 5 s, quem escuta conclui que a sala fechou.

Aqui, o grupo é um endereço de multicast (P8 p.13: «one-to-many», «group based management»), cada mensagem é um datagrama UDP de 6 bytes e o número de quem manda é o IP de onde o datagrama vem. O altifalante seria o broadcast, que ficou de fora. A decisão está no ADR 0028.

## O código, bloco a bloco

### Importações e constantes

**Problema:** os dois PCs têm de combinar, sem falar um com o outro, onde se anuncia, quanto vive um anúncio, o formato dele e de quanto em quanto tempo se repete.

```python
import socket
import struct
from collections.abc import Buffer, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from party.core.loop import NANOSECONDS_PER_SECOND
from party.core.state import MinigameId
from party.net.lobby import VERSION  # one version for the whole protocol: rooms of another are ignored

GROUP: str = "239.255.42.99"  # class D (P8 p.4), in the local scope 239.255.0.0/16 (RFC 2365)
PORT: int = 50000
TTL: int = 1  # the first router drops the announcement, so it stays on this network (P8 p.10)
ANY_INTERFACE: str = "0.0.0.0"  # the system picks the network card; only when the PC lists none
MAGIC: bytes = b"TPJR"  # first in every announcement: datagrams of other programs are ignored
ANNOUNCEMENT: struct.Struct = struct.Struct("!4sBB")  # magic, version, minigame: 6 bytes
MAX_DATAGRAM: int = 65535  # bytes: no UDP datagram is bigger, so none fails to fit the buffer
MAX_READS_PER_FRAME: int = 32  # a flood on the port cannot hold the loop; the rest waits a frame
ANNOUNCE_INTERVAL_NS: int = NANOSECONDS_PER_SECOND // 2
ROOM_TIMEOUT_NS: int = 5 * NANOSECONDS_PER_SECOND  # above the 3 s gap seen on the hotspot (ADR 0007)
```

- `socket` é a ligação do programa à rede, a que a P8 p.14 chama «an interface between an application and the network». O programa cria o socket e o sistema operativo trata do resto. `SOCK_DGRAM` quer dizer UDP (P8 p.14).
- `struct` passa números para bytes com um formato fixo ([bases: Bytes e struct](../../../bases.md#bytes-e-struct)). `Buffer` é qualquer objeto que guarde bytes (`bytes`, `bytearray`, `memoryview`). `Protocol` está explicado nas [bases](../../../bases.md#protocol-contrato-sem-herança), e a `dataclass` também ([bases: Dataclasses](../../../bases.md#dataclasses)).
- `NANOSECONDS_PER_SECOND` vem do loop ([explicação](../core/loop.md)): todos os tempos do jogo contam-se em nanossegundos inteiros ([bases: Tempo em nanossegundos](../../../bases.md#tempo-em-nanossegundos)). `MinigameId` é o número de cada minijogo, o mesmo que vai no estado ([explicação](../core/state.md)).
- `GROUP` é o endereço do grupo. Um endereço de classe D começa pelos bits 1110 e serve para multicast (P8 p.4); em decimal, vai de 224 a 239 no primeiro número. O slide usa 224.1.1.1 (p.18). Nós usamos um do bloco 239.255.0.0/16, que a RFC 2365 reserva para o «âmbito local», o uso dentro de uma rede ou organização. A RFC não está nos slides.
- `PORT` é a porta onde se escuta. O grupo diz que PCs recebem; a porta diz que programa dentro de cada PC. É a mesma do protótipo do M0.
- `TTL` é o «Time to Live» do cabeçalho IP (P8 p.10): cada router tira-lhe pelo menos 1, e quando chega a 0 deita o datagrama fora. Com 1, o primeiro router já o deita fora, e o anúncio fica na rede onde nasceu. O slide usa 2 (p.19).
- `ANY_INTERFACE` é o endereço 0.0.0.0. Dado como placa de rede, quer dizer «escolhe tu, sistema». Só se usa se o PC não disser que placas tem.
- `MAGIC` são 4 bytes fixos à cabeça de cada anúncio. Na mesma porta podem chegar datagramas de outros programas; sem estes bytes certos, o datagrama ignora-se. O protótipo usava `TPJ0`; o `R` é de «room».
- `VERSION` é a versão do protocolo, e vem do lobby ([`lobby.md`](lobby.md)): há uma só para o jogo todo. Se um dos PCs tiver uma versão mais velha do jogo, não mostra as salas do outro, em que não conseguiria entrar. Até à #14 as salas tinham a sua própria `VERSION`, com o mesmo valor, e nada obrigava as duas a subir juntas. Sobe sempre que uma mensagem ou um estado muda de formato: passou a 2 quando o estado do hóquei perdeu o ângulo dos tacos (#14).
- `ANNOUNCEMENT` é o formato: `!` é a ordem de bytes da rede, `4s` são 4 bytes (a marca), e cada `B` um inteiro sem sinal de 1 byte (a versão e o minijogo). Dá 6 bytes. É o protocolo binário da P8 p.20.
- `MAX_DATAGRAM` é o tamanho da zona de memória onde se lê. O tamanho de um datagrama IP vai num campo de 2 bytes, por isso nunca passa de 65 535 bytes (P8 p.7), e um datagrama UDP, que vai dentro dele, também não. No Windows, ler um datagrama maior do que a zona dá erro em vez de o cortar. Com esta zona, nenhum datagrama, mesmo de outro programa, dá esse erro.
- `MAX_READS_PER_FRAME` limita as leituras em cada frame. Um programa que inundasse a porta não prendia o loop: o que sobra lê-se no frame seguinte.
- `ANNOUNCE_INTERVAL_NS` é de meio segundo, como no protótipo. `ROOM_TIMEOUT_NS` é o tempo que uma sala pode ficar calada antes de sair da lista: 5 s. No hotspot, uma descoberta levou 3 s, porque o Wi-Fi perde anúncios (ADR 0007). Com menos do que isso, uma sala viva piscava na lista.

### `pack_announcement` e `unpack_announcement`: o anúncio em bytes

**Problema:** o anfitrião tem de pôr o anúncio em bytes, e quem escuta tem de os ler e recusar tudo o que não for um anúncio nosso.

```python
def pack_announcement(minigame: MinigameId) -> bytes:
    """The announcement of a room for `minigame`, in network byte order (P8 p.20: binary)."""
    return ANNOUNCEMENT.pack(MAGIC, VERSION, minigame)


def unpack_announcement(datagram: Buffer) -> MinigameId:
    """The minigame of a room announcement. ValueError if the datagram is not one, or comes from
    another version of the game."""
    if memoryview(datagram).nbytes != ANNOUNCEMENT.size:
        raise ValueError(f"an announcement has {ANNOUNCEMENT.size} bytes")
    magic, version, minigame = ANNOUNCEMENT.unpack(datagram)
    if magic != MAGIC:
        raise ValueError("not a room announcement")
    if version != VERSION:
        raise ValueError(f"announcement of version {version}, this game speaks {VERSION}")
    return MinigameId(minigame)  # ValueError for a minigame this game does not have
```

- `pack_announcement` junta os três campos em 6 bytes. O `MinigameId` é um `IntEnum`, por isso o `struct` aceita-o como número ([bases: Enum](../../../bases.md#enum-intenum-e-intflag)).
- `unpack_announcement` verifica quatro coisas, por esta ordem: o tamanho, a marca, a versão e o minijogo. Qualquer falha dá `ValueError`, como os comandos fazem com bytes inválidos ([explicação](../core/commands.md)). Quem chama apanha o erro e conta o datagrama como ignorado ([bases: Erros](../../../bases.md#erros-raise-try-e-with)).
- `memoryview(datagram).nbytes` dá o tamanho em bytes de qualquer `Buffer`. Quem escuta passa uma `memoryview` sobre a zona de leitura, e assim não se copiam os bytes.
- `MinigameId(minigame)` converte o número no minijogo, e dá `ValueError` sozinho se o número não for de nenhum.

### `Room`: uma sala

**Problema:** o ecrã precisa de saber, de cada sala, onde está o anfitrião e o que se joga lá.

```python
@dataclass(frozen=True, slots=True)
class Room:
    """A room heard on the network: where its host is, and what it plays."""

    ip: str
    minigame: MinigameId
```

- Uma dataclass imutável com dois campos. O IP é o que a #19 vai usar para abrir a ligação TCP do lobby.

### `RoomList`: as salas ouvidas há pouco

**Problema:** quem procura ouve o mesmo anúncio duas vezes por segundo, e tem de mostrar cada sala uma vez, e tirá-la quando o anfitrião se cala. Os testes têm de o provar sem esperar 5 s de verdade.

```python
class RoomList:
    """The rooms heard lately, in the order they were first heard, so a line never jumps on screen.
    Pure: the time is the sum of the frames it is given, so tests move it without waiting. A room
    silent for ROOM_TIMEOUT_NS leaves the list: its host closed it or went away. One room per IP,
    since a PC hosts one room at a time."""

    __slots__ = ("_heard", "_now_ns", "_rooms", "version")

    def __init__(self) -> None:
        self._heard: dict[str, tuple[MinigameId, int]] = {}  # IP -> (minigame, when last heard)
        self._now_ns: int = 0
        self._rooms: tuple[Room, ...] = ()
        self.version: int = 0  # goes up when the list changes, so the screen renders it only then

    @property
    def rooms(self) -> tuple[Room, ...]:
        return self._rooms

    def heard(self, ip: str, minigame: MinigameId) -> None:
        """An announcement came from `ip`: a new room, or one still there."""
        before = self._heard.get(ip)
        self._heard[ip] = (minigame, self._now_ns)  # an IP already there keeps its place
        if before is None or before[0] is not minigame:
            self._changed()

    def advance(self, elapsed_ns: int) -> None:
        """A frame's time went by: what is heard next was heard at the frame's end."""
        self._now_ns += elapsed_ns

    def drop_silent(self) -> None:
        """The rooms silent for ROOM_TIMEOUT_NS leave the list."""
        silent = [ip for ip, (_, heard_ns) in self._heard.items() if self._now_ns - heard_ns >= ROOM_TIMEOUT_NS]
        for ip in silent:
            del self._heard[ip]
        if silent:
            self._changed()

    def _changed(self) -> None:
        self._rooms = tuple(Room(ip, minigame) for ip, (minigame, _) in self._heard.items())
        self.version += 1
```

- A lista não sabe nada de sockets: é Python puro, como as regras do jogo, e testa-se sem rede.
- `_heard` é um dicionário do IP para o minijogo e a hora do último anúncio. Um dicionário do Python guarda a ordem em que as chaves entraram, e reescrever uma chave que já existe não a muda de sítio. Por isso a lista fica pela ordem em que cada sala apareceu, e uma linha nunca salta de lugar no ecrã.
- A hora não vem do relógio do PC: é a soma dos frames que o `advance` recebe, como o acumulador do game loop ([explicação](../core/loop.md)). Num teste, `advance(ROOM_TIMEOUT_NS)` faz passar 5 s sem esperar.
- **A hora anda e as salas saem em dois passos.** O `advance` só faz andar a hora; o `drop_silent` tira as salas caladas há 5 s ou mais. Quem procura lê os anúncios entre os dois (bloco do `RoomFinder`).
- `heard` marca a hora de cada anúncio. Só muda a lista se a sala for nova, ou se o mesmo IP passar a anunciar outro minijogo (quando houver mais do que um, no M3).
- No `drop_silent`, a lista `silent` é preciso fazê-la antes de apagar: o Python não deixa apagar chaves de um dicionário enquanto se anda por ele.
- `version` sobe sempre que a lista muda. O ecrã guarda a versão que desenhou e só volta a fazer o texto quando ela muda, porque o pygame cria uma imagem nova para cada texto (como o HUD, [explicação](../core/hud.md)).
- `rooms` é uma `property` ([bases](../../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)) que devolve um tuplo, que ninguém de fora consegue alterar.

### `DatagramSocket`: o que se usa de um socket

**Problema:** os testes têm de dar ao anunciante e a quem procura um socket que não toca na rede, para testar os erros (uma placa desligada, a rede que cai) sem os provocar a sério.

```python
class DatagramSocket(Protocol):
    """What the announcer and the finder use of a UDP socket, so the tests can give them one that
    never touches the network."""

    def setsockopt(self, level: int, option: int, value: int | bytes, /) -> None: ...

    def setblocking(self, flag: bool, /) -> None: ...

    def bind(self, address: tuple[str, int], /) -> None: ...

    def sendto(self, data: bytes, address: tuple[str, int], /) -> int: ...

    def recvfrom_into(self, buffer: bytearray, /) -> tuple[int, Any]: ...

    def close(self) -> None: ...
```

- Um `Protocol` diz que métodos um objeto tem de ter, sem obrigar a herdar de nada. O `socket.socket` do Python já os tem, e o `FakeSocket` dos testes também (`tests/doubles.py`).
- As duas classes abaixo dependem deste contrato e não do socket verdadeiro. É a inversão de dependências, o D do SOLID, que não vem dos slides. Quem cria o socket verdadeiro são as funções `open_announcer` e `open_finder`, no fim do ficheiro.
- A `/` no fim dos parâmetros quer dizer que se passam pela posição, como o socket verdadeiro os recebe.

### `local_addresses` e `_interfaces`: as placas de rede

**Problema:** um PC com WSL, Hyper-V ou uma VPN tem placas de rede virtuais. O sistema pode mandar o multicast por uma delas, e o anúncio nunca chega ao Wi-Fi, onde está o outro PC, sem dar erro nenhum. O protótipo resolvia isto com o `--iface`, escrito à mão; o jogo não tem onde o escrever.

```python
def local_addresses() -> tuple[str, ...]:
    """The IPv4 address of each network card of this PC, loopback left out. A PC with WSL, Hyper-V
    or a VPN has virtual cards, and the system may send multicast through one of them."""
    return tuple(ip for ip in socket.gethostbyname_ex(socket.gethostname())[2] if not ip.startswith("127."))


def _interfaces(addresses: Sequence[str]) -> tuple[bytes, ...]:
    """The cards to announce or listen on, packed once: all of them, or the system's choice."""
    return tuple(socket.inet_aton(ip) for ip in (addresses or (ANY_INTERFACE,)))
```

- `gethostbyname_ex(gethostname())` pede ao sistema os IPs deste PC, um por placa; o `[2]` é a lista deles. É a mesma chamada do `_local_ips` do protótipo.
- Os IPs que começam por 127 são o loopback, a placa de faz de conta que só fala com o próprio PC. Ficam de fora.
- `_interfaces` passa cada IP para os 4 bytes que o sistema quer (`inet_aton`), uma vez só, e não em cada anúncio. Se não houver nenhum IP, fica o 0.0.0.0: o sistema escolhe.
- A solução é usar todas as placas: o anfitrião anuncia por cada uma, e quem procura junta-se ao grupo em cada uma. Assim, a placa certa está sempre incluída. O custo são uns poucos datagramas de 6 bytes a cada meio segundo.

### `RoomAnnouncer`: o lado do anfitrião

**Problema:** enquanto a sala está aberta, o anfitrião tem de a anunciar sem parar, e sem que o jogo fique à espera da rede.

```python
class RoomAnnouncer:
    """Host side: one multicast datagram every ANNOUNCE_INTERVAL_NS, through every network card,
    so it reaches the other PC whichever card shares its network (P8 pp.13 and 19). UDP, because
    TCP cannot multicast (P8 p.11). Wi-Fi loses multicast, so it never stops announcing while the
    room is open (ADR 0007). The socket does not block: `update` runs once per frame, in the game
    loop, with no thread."""

    __slots__ = ("_sock", "_datagram", "_interfaces", "_due_ns", "minigame", "addresses")

    def __init__(self, minigame: MinigameId, sock: DatagramSocket, addresses: Sequence[str]) -> None:
        self.minigame: MinigameId = minigame
        self.addresses: tuple[str, ...] = tuple(addresses)  # this PC's IPs, for the screen
        self._sock: DatagramSocket = sock
        self._datagram: bytes = pack_announcement(minigame)
        self._interfaces: tuple[bytes, ...] = _interfaces(addresses)
        self._due_ns: int = 0  # the first update announces at once
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, TTL)
        sock.setblocking(False)
```

- O anúncio é UDP porque o TCP não serve para multicast (P8 p.11: «can't be used in broadcast/multicast scenarios»). O TCP liga dois pontos; o multicast é de um para muitos.
- O datagrama faz-se uma vez, no início: é sempre o mesmo.
- `IP_MULTICAST_TTL` põe o TTL dos datagramas de multicast deste socket, como o emissor da P8 p.19.
- `setblocking(False)`: um socket normal fica à espera quando não pode fazer o que se lhe pede. Este nunca espera; se não puder, dá logo um erro (`BlockingIOError`). Assim, o loop do jogo nunca pára por causa da rede, e não é preciso uma thread.
- `addresses` fica guardado para o ecrã mostrar o IP deste PC.

**Problema:** a sala tem de se anunciar de meio em meio segundo, por todas as placas de rede, sem parar o jogo e sem repetir anúncios depois de um frame longo; só dá erro se nenhuma placa conseguir mandar.

```python
    def update(self, frame_ns: int) -> None:
        """A frame went by; announce if it is time. After a long frame it announces once, not once
        for every interval missed. Every card gets the datagram: a card that takes it may lead to a
        virtual network, where the other PC is not. OSError if no card could send: no network."""
        self._due_ns -= frame_ns
        if self._due_ns > 0:
            return
        self._due_ns = ANNOUNCE_INTERVAL_NS
        working = False  # whether some card is up
        failure: OSError | None = None
        for interface in self._interfaces:
            try:
                self._sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, interface)
                self._sock.sendto(self._datagram, (GROUP, PORT))
            except BlockingIOError:  # the system's buffer is full: the card is up, the next one goes
                working = True
            except OSError as error:  # this card is down, as a VPN that is off; the others may work
                failure = error
            else:
                working = True
        if not working and failure is not None:
            raise failure

    def close(self) -> None:
        self._sock.close()
```

- `_due_ns` é o tempo que falta para o próximo anúncio. Cada frame tira-lhe o seu tempo; quando chega a 0, anuncia e volta a meio segundo. No primeiro frame já está a 0, por isso a sala anuncia-se logo.
- Depois de um frame muito longo (a janela arrastada, por exemplo), anuncia uma vez e não uma por cada meio segundo perdido: volta a meio segundo, em vez de somar.
- `IP_MULTICAST_IF` escolhe a placa por onde sai o próximo datagrama. Muda-se antes de cada `sendto`, uma vez por placa.
- `sendto` manda o datagrama para o grupo e a porta, como na P8 p.19.
- Os erros tratam-se por placa. `BlockingIOError` quer dizer que a memória de envio do sistema está cheia: a placa funciona, e o anúncio seguinte vai daqui a meio segundo. Outro `OSError` quer dizer que esta placa não consegue mandar, como uma VPN desligada. As outras continuam.
- Só se nenhuma placa funcionou é que o erro sobe. O ecrã apanha-o e mostra «Sem rede».
- O `try … except … else` corre o `else` só quando não houve erro ([bases: Erros](../../../bases.md#erros-raise-try-e-with)).
- `close` fecha o socket. Quem o chama é o ecrã, ao sair.

### `RoomFinder`: o lado de quem procura

**Problema:** quem procura tem de se juntar ao grupo e ler, em cada frame, os anúncios que chegaram, sem nunca ficar à espera e sem copiar memória em cada leitura.

```python
class RoomFinder:
    """Guest side: joins the group on every network card and reads, once per frame and without
    blocking, the announcements that arrived meanwhile (P8 p.18). The host's IP comes from the
    datagram itself. Binds to the port with no address: binding to the group's address fails on
    Windows (WinError 10049)."""

    __slots__ = ("_sock", "_buffer", "_view", "_list", "ignored")

    def __init__(self, sock: DatagramSocket, addresses: Sequence[str]) -> None:
        self._sock: DatagramSocket = sock
        self._buffer: bytearray = bytearray(MAX_DATAGRAM)  # reused by every read
        self._view: memoryview = memoryview(self._buffer)
        self._list: RoomList = RoomList()
        self.ignored: int = 0  # datagrams on the port that were not our announcements
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # two games on one PC can both listen
        sock.bind(("", PORT))
        group = socket.inet_aton(GROUP)
        failure: OSError | None = None
        joined = False
        for interface in _interfaces(addresses):
            try:
                sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, group + interface)
                joined = True
            except OSError as error:
                failure = error
        if not joined and failure is not None:
            raise failure
        sock.setblocking(False)
```

- `_buffer` é a zona de memória onde cada datagrama se lê, feita uma vez. `_view` é uma `memoryview` sobre ela: deixa ler um pedaço sem copiar os bytes.
- `SO_REUSEADDR` deixa mais do que um socket usar a mesma porta. Sem ele, dois jogos no mesmo PC (um teste) não podiam procurar ao mesmo tempo. Vem do recetor da P8 p.18.
- `bind(("", PORT))` liga o socket à porta, em todas as placas. O slide liga-o ao endereço do grupo (p.18), mas no Windows isso dá o erro 10049; com o endereço vazio funciona (testado a 2026-09-28, `design.md`, secção Rede).
- `IP_ADD_MEMBERSHIP` junta o socket ao grupo, como na P8 p.18: é o pedido à placa de rede para entregar os datagramas do grupo. O valor são 8 bytes: o grupo e a placa. O slide usa `INADDR_ANY` como placa, que é o 0.0.0.0, a escolha do sistema; aqui junta-se em cada placa, pela razão do `local_addresses`.
- Uma placa que não consegue entrar no grupo não impede as outras. Só se nenhuma entrou é que o erro sobe, e o ecrã mostra «Sem rede».

**Problema:** o ecrã de procura tem de ler o que chegou sem esperar por mais, e tirar da lista as salas que se calaram, sem tirar por engano as que só pareceram caladas num frame longo.

```python
    @property
    def rooms(self) -> tuple[Room, ...]:
        return self._list.rooms

    @property
    def version(self) -> int:
        """Goes up each time the rooms change."""
        return self._list.version

    def update(self, frame_ns: int) -> None:
        """The frame's time goes by, then what arrived is read as heard now, and only then do the
        silent rooms leave: after a frame longer than the timeout (a dragged window, a breakpoint)
        the rooms still announcing keep their places. OSError if the network fails."""
        self._list.advance(frame_ns)
        for _ in range(MAX_READS_PER_FRAME):
            try:
                size, (ip, _) = self._sock.recvfrom_into(self._buffer)
            except BlockingIOError:
                break  # nothing more for now
            try:
                minigame = unpack_announcement(self._view[:size])
            except ValueError:
                self.ignored += 1
                continue
            self._list.heard(ip, minigame)
        self._list.drop_silent()

    def close(self) -> None:
        self._sock.close()
```

- `recvfrom_into` lê um datagrama para dentro da zona e devolve quantos bytes leu e de onde veio: o IP e a porta de quem o mandou. O IP de onde veio é o IP do anfitrião, e é assim que ninguém o escreve.
- Sem nada para ler, o socket que não bloqueia dá `BlockingIOError`, e a leitura acaba por este frame.
- `self._view[:size]` é o pedaço da zona com o datagrama, sem cópia. Um datagrama que não seja um anúncio nosso conta em `ignored`, e a leitura continua no seguinte.
- **A ordem conta: a hora, a leitura e só depois as salas caladas.** Um anúncio lido agora foi ouvido agora, no fim do frame. Se o loop parar 5 s ou mais (arrastar a janela no Windows segura o loop, e um breakpoint também), o frame seguinte é longo, mas os anúncios que esperavam no socket ainda contam, e as salas ficam nos seus lugares. Com a leitura antes da hora, essas salas saíam no próprio frame em que foram ouvidas; com as salas caladas a sair antes da leitura, saíam e voltavam no fim da lista. A revisão do código apanhou o primeiro caso, e um teste fixa-o.
- Outro `OSError` (a rede caiu) não se apanha aqui: sobe para o ecrã, que mostra «Sem rede».
- Ler o socket vazio custa uma exceção por frame. É num ecrã de menu, e não num caminho quente da partida; a alternativa, uma thread à espera no `recvfrom`, pedia uma fila entre as duas threads (ADR 0028).

### `open_announcer` e `open_finder`: os sockets verdadeiros

**Problema:** o jogo precisa de sockets de verdade, e se algo falhar a meio não pode deixar um aberto.

```python
def open_announcer(minigame: MinigameId) -> RoomAnnouncer:
    """A host's announcer on a new UDP socket. OSError if the system refuses the socket."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        return RoomAnnouncer(minigame, sock, local_addresses())
    except OSError:
        sock.close()
        raise


def open_finder() -> RoomFinder:
    """A guest's finder on a new UDP socket. OSError if it cannot listen to the group."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        return RoomFinder(sock, local_addresses())
    except OSError:
        sock.close()
        raise
```

- `AF_INET` é o IPv4 e `SOCK_DGRAM` o UDP (P8 p.14).
- Se o construtor falhar, o socket fecha-se antes de o erro subir. O `raise` sozinho volta a lançar o mesmo erro.
- São as únicas linhas que tocam na rede verdadeira. A `app.py` passa-as aos ecrãs ([explicação](../app.md)); os testes passam outras, com o `FakeSocket`.

## Limites conhecidos

- **Uma sala é um IP.** Um anfitrião com duas placas na mesma rede (cabo e Wi-Fi, por exemplo) aparece duas vezes, uma por IP. O mesmo num teste com os dois jogos no mesmo PC, se ele tiver placas virtuais: o anúncio volta ao próprio PC por cada placa. Os dois IPs servem para entrar.
- **As placas leem-se ao entrar no ecrã.** Quem ligar o Wi-Fi depois tem de sair e voltar a entrar.
- **Uma sala fechada fica até 5 s na lista.** Quem a escolher nesse intervalo vê «Não deu para entrar. A sala fechou ou está cheia.» no ecrã «A entrar», e o Esc volta à lista (#19, [`screens/rooms.md`](../screens/rooms.md)).
- **Redes que não deixam passar multicast entre clientes** não mostram as salas. Por isso se joga no hotspot de um telemóvel (ADR 0007). O plano B, o IP escrito à mão, não foi preciso: no ensaio de 7 dez, no hotspot, as salas apareceram (#23).
- **A firewall do Windows** pode perguntar, na primeira vez, se deixa o Python usar a rede. Sem autorização, quem procura não recebe nada.
- **Entrar numa sala** já se faz: a escolha na lista leva ao lobby por TCP (#19, [`lobby.md`](lobby.md) e [`session.md`](session.md)). A partida em rede é o passo seguinte.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Classes de endereços IP: a classe D é de multicast | P8 p.4 | `GROUP`, no âmbito local 239.255.0.0/16 (RFC 2365, fora dos slides) |
| Cabeçalho IPv4: o tamanho máximo e o TTL | P8 pp.7 e 10 | `MAX_DATAGRAM`; `TTL` = 1 |
| TCP e UDP: só o UDP faz multicast | P8 p.11 | o anúncio vai por UDP |
| Unicast, multicast e broadcast | P8 p.13 | multicast para anunciar; o broadcast ficou de fora (ADR 0028) |
| Sockets, `SOCK_DGRAM` | P8 p.14 | `open_announcer`, `open_finder` |
| Recetor de multicast: `SO_REUSEADDR`, `bind`, `IP_ADD_MEMBERSHIP` | P8 p.18 | `RoomFinder`, com o `bind` sem endereço (Windows) e uma entrada no grupo por placa |
| Emissor de multicast: `IP_MULTICAST_TTL`, `sendto` | P8 p.19 | `RoomAnnouncer`, com `IP_MULTICAST_IF` por placa |
| Regras dos protocolos de jogo: multicast sempre que possível, protocolo binário | P8 p.20 | anúncio de 6 bytes com `struct` |

Fora dos slides: o âmbito local da RFC 2365, `IP_MULTICAST_IF`, os sockets que não bloqueiam e o `BlockingIOError`, `recvfrom_into` e `memoryview`, a ordem das chaves de um dicionário e a inversão de dependências (o D do SOLID).

## O que dizer na defesa

- **Multicast:** "O anfitrião anuncia a sala num grupo de multicast, de classe D, a cada meio segundo. Quem procura junta-se ao grupo e lê o IP do anfitrião no próprio datagrama, por isso ninguém escreve IPs. É o que a P8 p.20 pede: multicast sempre que possível."
- **TTL 1 e UDP:** "O anúncio vai por UDP, porque o TCP não faz multicast, e com TTL 1, para o primeiro router o deitar fora: fica na nossa rede."
- **Sem thread:** "Os sockets não bloqueiam e leem-se uma vez por frame, no loop. A lista das salas vive na thread do jogo, por isso não há fila nem lock."
- **Todas as placas:** "Com WSL ou VPN, o sistema pode mandar o multicast por uma placa virtual, sem erro. Por isso anunciamos e escutamos em todas as placas."

## Perguntas que o docente pode fazer

1. **Porque multicast e não broadcast?** O broadcast entrega o datagrama a todos os PCs da rede, que o têm de ler para o deitar fora. O multicast só chega a quem se juntou ao grupo (P8 p.13), e a P8 p.20 manda usá-lo sempre que possível.
2. **Como é que o outro PC sabe o IP do anfitrião?** Pelo datagrama: o `recvfrom_into` devolve o endereço de quem o mandou. O anúncio só leva o minijogo.
3. **Para que serve o TTL 1?** Cada router tira 1 ao TTL e deita fora o datagrama quando ele chega a 0 (P8 p.10). Com 1, o anúncio não sai da rede local.
4. **Porque é que não fizeram `bind` ao endereço do grupo, como no slide?** No Windows dá o erro 10049. Com `bind(("", PORT))` o socket recebe na porta, em todas as placas, e o `IP_ADD_MEMBERSHIP` é que pede os datagramas do grupo.
5. **Porque é que uma sala só sai da lista ao fim de 5 s?** No hotspot, uma descoberta levou 3 s, porque o Wi-Fi perde anúncios de multicast (ADR 0007). Com menos tempo, uma sala viva piscava na lista.
6. **Porque não usaram uma thread para ler?** Porque aqui não há nada por que esperar: o socket não bloqueia e lê-se no loop, uma vez por frame. Assim, a lista vive numa thread só, sem fila nem lock. A thread entra no lobby (#19), onde o TCP espera.
7. **O que acontece se chegar à porta um datagrama de outro programa?** Não tem o tamanho, a marca, a versão ou o minijogo certos, fica contado em `ignored` e a leitura continua. Está no teste `test_a_foreign_datagram_is_counted_and_the_next_one_still_read`.
8. **E se alguém inundar a porta?** Cada frame lê no máximo 32 datagramas, e o resto espera pelo frame seguinte. O jogo não pára.
9. **Porque anunciam por todas as placas?** Com WSL, Hyper-V ou uma VPN, o sistema pode mandar o multicast por uma placa virtual, e a sala nunca aparece, sem erro nenhum. O protótipo resolvia isto com o `--iface`, escrito à mão.
10. **Como testam isto sem rede?** As classes recebem o socket de fora, por um `Protocol`, e os testes dão-lhes um `FakeSocket` que regista o que lhe pedem e simula placas desligadas e a rede a cair. A lista das salas é Python puro, e a hora é a soma dos frames, por isso 5 s passam num teste sem esperar.
11. **O que acontece se a rede cair com a sala aberta?** O `sendto` falha em todas as placas, o erro sobe ao ecrã, que fecha o socket e mostra «Sem rede».
