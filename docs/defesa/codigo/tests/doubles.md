# `tests/doubles.py`

**Em resumo:** guarda as peças de mentira que mais de um ficheiro de testes usa. Uma partida de hóquei que a esquerda ganha logo no primeiro tick: com ela, um teste chega num instante ao fim da partida, que no jogo leva minutos. Um socket que não toca na rede: com ele, testam-se as salas, as placas desligadas e a rede a cair sem rede nenhuma. E a rede de uma sala sem sockets: a ligação, quem espera pelo convidado e a porta UDP, com que dois PCs se encontram dentro de um teste. Uma fila de avisos numa lista, que o teste esvazia quando quer, no lugar da fila do pygame. Um serviço de som que não toca nada e anota os sons que lhe pedem. Por fim, um serviço de imagens com quadrados de cores fáceis de reconhecer, para um teste saber pela cor de um píxel que imagem foi desenhada.

## A ideia, sem código

Num ensaio de teatro, não é preciso esperar pelo último ato para ensaiar os agradecimentos: alguém diz «agora é o fim», e o elenco ensaia o que vem depois. A partida de mentira faz isso. Diz «a esquerda ganhou» logo no primeiro tick, e o teste ensaia o que vem a seguir: o ecrã do fim e a revanche. O socket de mentira é como um telefone de palco: o ator fala para ele, e alguém nos bastidores anota o que foi dito e faz tocar a campainha quando a cena o pede.

Em testes, chama-se *duplo de teste* (*test double*) a um objeto que toma o lugar de um verdadeiro. Este ficheiro não tem testes, e o nome não começa por `test`, por isso o `unittest` não o corre: só o importam os testes que precisam dele. Está à parte porque cada peça é usada por mais de um ficheiro: a partida pelo [`test_screens.md`](test_screens.md) e pelo [`test_app.md`](test_app.md), e o socket por esses dois e pelo [`test_rooms.md`](test_rooms.md). A ligação de mentira serve o [`test_lobby.md`](test_lobby.md) e o [`test_session.md`](test_session.md), e a rede da sala serve o `test_session.md`, o `test_screens.md` e o `test_app.md`. A fila de eventos serve o [`test_events.md`](test_events.md), o `test_screens.md` e o `test_app.md`, e o áudio que regista serve o [`test_services.md`](test_services.md) e o `test_app.md`. As imagens de mentira servem o [`test_hud.md`](test_hud.md), o [`test_hockey_renderer.md`](test_hockey_renderer.md), o `test_screens.md`, o `test_services.md` e o `test_app.md`.

## O código, bloco a bloco

### Um estado com percentagem: `ShareState`

**Problema:** o HUD, os eventos e o formato do estado têm de ser testados com um marcador em percentagem, como o da Pinta, sem depender da Pinta inteira.

```python
@dataclass(frozen=True, slots=True)
class ShareState(State[ShareEvent]):
    """The smallest state whose score is a share in percent, as the Pinta's area painted: a header
    and nothing else."""

    MINIGAME = MinigameId.PAINT  # any id will do: the tests send it only to themselves
    EVENT_BITS = 0
    BODY = struct.Struct("!")
    SCORE_KIND = ScoreKind.PERCENT
```

- Só tem o cabeçalho: o tick, os eventos, o marcador e o resultado. O corpo é vazio (`struct.Struct("!")`, 0 bytes).
- `SCORE_KIND = ScoreKind.PERCENT` é a única coisa que o distingue: o marcador é uma percentagem, de 0 a 100 ([`state.md`](../party/core/state.md)).
- `SHARE_START` é o seu tick 0, a 0%–0%, a jogar. Os testes partem dele com `replace`, como partem do `START` do hóquei.
- Usam-no o `test_state.py`, o `test_events.py` e o `test_hud.py`.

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
- Os testes dão-na ao ecrã do jogo no lugar da partida verdadeira. O ecrã não nota a diferença e, no primeiro tick, publica o fim da partida.

### `EventQueue`: a fila do pygame numa lista

**Problema:** o `GameEvents` do jogo mete os eventos na fila do pygame, que só existe com o pygame iniciado e é a mesma para todos os testes. Os testes precisam de uma fila só sua, que possam ver e esvaziar no momento que quiserem.

```python
class EventQueue:
    """pygame's queue as a list, which needs no window: what `events` publishes waits in `posted`
    until a test hands it on. The list is emptied in place, never swapped for a new one, because
    `events` keeps the `append` of this one."""

    def __init__(self) -> None:
        self.posted: list[pygame.event.Event] = []
        self.events: GameEvents = GameEvents(self.posted.append)

    def take(self) -> list[pygame.event.Event]:
        """Every event waiting, oldest first, and the queue empty, as `pygame.event.get` gives them."""
        waiting = self.posted.copy()
        self.posted.clear()
        return waiting

    def deliver(self) -> None:
        """The window loop's first step: each game event waiting goes to its handlers (P7 p.13)."""
        for event in self.take():
            self.events.dispatch(event)
```

- **`posted` faz de fila.** O `GameEvents` recebe a função que mete um evento na fila; aqui recebe o `append` desta lista, em vez do `pygame.event.post` ([`events.md`](../party/core/events.md)). O que se publica fica na lista, e o teste vê-o.
- **`take` faz o que o `pygame.event.get` faz à fila real:** devolve tudo o que está à espera, do mais velho para o mais novo, e deixa a fila vazia. Os testes da `app.py` dão esta lista ao `deliver_events`, a mesma função que o `run` chama com a lista do pygame ([`app.md`](../party/app.md)). Assim testa-se a entrega que o jogo faz, e não uma cópia dela.
- **`deliver` é o primeiro passo do loop da janela** (P7 p.13): entrega ao `dispatch` cada evento que estava à espera. Os testes dos ecrãs chamam-no no início de cada frame, porque lá só há eventos de jogo.
- **Copia e esvazia antes de entregar.** Um handler pode publicar outro evento durante a entrega. Esse fica na lista para a entrega seguinte, como no jogo, em que o loop tira a lista da fila uma vez por frame.
- **Esvazia a lista, não a troca por outra.** O `GameEvents` guardou o `append` desta lista. Com `self.posted = []`, os eventos seguintes iam para a lista antiga, que já ninguém lê, e um teste passava sem ter visto nada.
- É usado pelo [`test_events.md`](test_events.md), pelo [`test_screens.md`](test_screens.md) e pelo [`test_app.md`](test_app.md).

### O áudio que regista: `RecordingAudio`

**Problema:** o som não se ouve num teste. Para saber se um golo pediu o som do golo, é preciso um provider de áudio que anote o que lhe pedem.

```python
class RecordingAudio(Audio):
    """An audio provider that plays nothing and writes down each sound asked of it, in order, for a
    test to read."""

    __slots__ = ("played",)

    def __init__(self) -> None:
        self.played: list[Sound] = []

    def play(self, sound: Sound) -> None:
        self.played.append(sound)
```

- **É um provider como os outros:** herda da interface `Audio` e cumpre o `play` ([`services.md`](../party/core/services.md)). O locator entrega-o a quem pede o áudio, e quem toca não nota a diferença.
- **O `play` anota em vez de tocar.** O `played` fica com os sons pela ordem em que foram pedidos, e o teste compara-o com a lista que espera.
- É o mesmo papel do `LoggedAudio` do livro de Nystrom, que regista cada som, mas sem tocar nada por baixo.
- É usado pelo [`test_services.md`](test_services.md), para provar que o locator entrega o provider que lhe deram, e pelo [`test_app.md`](test_app.md), para provar que o golo e o fim pedem os seus sons.

### Os sons de um minijogo que registam: `RecordingSounds`

**Problema:** para testar que os ecrãs da partida dão aos sons o primeiro estado de cada partida e todos os estados de cada frame, é preciso um objeto de sons que anote o que recebe, em vez de tocar.

```python
class RecordingSounds[S]:
    """A minigame's sounds (`MatchSounds`) that note what they are given: each match's first state,
    and the states of each frame."""

    def __init__(self) -> None:
        self.started: list[S] = []
        self.heard: list[list[S]] = []

    def start(self, first: S) -> None:
        self.started.append(first)

    def hear(self, states: Sequence[S]) -> None:
        self.heard.append(list(states))  # a copy: the loop reuses its list
```

- **Tem a forma do `MatchSounds`** ([`screens.md`](../party/screens.md)): um `start` e um `hear`. Não herda de nada, porque o contrato é um `Protocol` ([bases: Protocol](../../bases.md#protocol-contrato-sem-herança)).
- **É genérico (`[S]`)**, como o contrato: o teste diz que estados guarda, e o Pyright confere ([bases: Genéricos](../../bases.md#genéricos)).
- O `started` fica com o primeiro estado de cada partida; o `heard`, com uma lista por frame.
- **Copia a lista de cada frame.** O `GameLoop` volta a usar a mesma lista no frame seguinte, para não criar objetos a cada frame. Sem a cópia, todas as entradas do `heard` acabavam iguais à do último frame.
- É usado pelo [`test_screens.md`](test_screens.md), nos dois ecrãs da partida, e pelo [`test_app.md`](test_app.md), no `MinigameSounds`.

### As imagens de mentira: `StubImages`

**Problema:** as imagens verdadeiras precisam de uma janela aberta, por causa do `convert` ([`images.md`](../party/core/images.md)), e os testes correm sem janela. E um teste quer saber que imagem foi desenhada, e onde, o que num desenho a sério não se lê com facilidade.

```python
STUB_BACKGROUND: tuple[int, int, int] = (40, 0, 40)  # the stub's colours: none is drawn by the game
STUB_AVATAR_COLOURS: tuple[tuple[int, int, int], tuple[int, int, int]] = ((0, 200, 0), (0, 0, 200))
STUB_AVATAR_SIZE: int = 48
STUB_SPARK_COLOURS: tuple[tuple[int, int, int], ...] = tuple(  # one per frame
    (250, 40 * index, 0) for index in range(SPARK_FRAME_COUNT)
)
STUB_SPARK_SIZES: dict[Spark, int] = {spark: round(SPARK_FRAME_SIZE * scale) for spark, scale in SPARK_SCALES.items()}
```

- **Cada imagem tem uma cor só dela**, que o jogo nunca usa: o fundo é roxo escuro, os avatares são verde e azul puros, e cada imagem da faísca tem o seu vermelho-amarelo (`40 * index` sobe o verde de 0 a 200). Um teste lê um píxel e sabe que imagem lá está, e em que imagem da animação vai.
- **Os tamanhos são os do jogo, calculados das constantes do jogo.** Os avatares têm 48 px, como os PNG ([`make_images.md`](../tools/make_images.md)). A faísca tem tantos frames como o `SPARK_FRAME_COUNT`, e cada uma o tamanho que o `load_images` lhe dá: o `SPARK_FRAME_SIZE` vezes a escala do `SPARK_SCALES` ([`images.md`](../party/core/images.md)), 80 px no taco e 64 px na parede. Com os números copiados, mudar uma escala no jogo deixava o duplo com o tamanho velho, e os testes de posição passavam a conferir contas que o jogo já não faz.
- São constantes do módulo para o teste as importar e comparar com o que leu, em vez de repetir números.

**Problema:** cada imagem de mentira é um quadrado de uma só cor, e sem esta função as três linhas que o fazem repetiam-se em cada imagem.

```python
def _square(size: int, colour: tuple[int, int, int]) -> pygame.Surface:
    square = pygame.Surface((size, size), pygame.SRCALPHA)
    square.fill(colour)
    return square
```

- Uma superfície quadrada, pintada de uma cor. O `SRCALPHA` dá-lhe transparência por píxel, como as imagens verdadeiras dos avatares e da faísca, que são `convert_alpha` ([multimedia: Imagens, transparência e animação](../../multimedia.md#imagens-transparência-e-animação-pygame-101-pp59-ficha)). Assim, o teste desenha o mesmo tipo de superfície que o jogo, com a mesma mistura de alfa quando o HUD a torna meio transparente.

**Problema:** os testes que desenham precisam de imagens, mas carregar os PNG a sério exige uma janela aberta; faltava um fornecedor que as fizesse em memória, cada uma com a sua cor, para o teste saber qual foi desenhada.

```python
class StubImages(Images):
    """An images provider with plain squares made in memory, each picture and each frame in a
    colour of its own, so a test tells by a pixel which one was drawn. It needs no window, which
    `load_images` does."""

    __slots__ = ("background", "avatars", "sparks")

    def __init__(self, size: tuple[int, int]) -> None:
        self.background: pygame.Surface = pygame.Surface(size)
        self.background.fill(STUB_BACKGROUND)
        self.avatars: tuple[pygame.Surface, ...] = tuple(_square(STUB_AVATAR_SIZE, c) for c in STUB_AVATAR_COLOURS)
        self.sparks: dict[Spark, tuple[pygame.Surface, ...]] = {
            spark: tuple(_square(side, colour) for colour in STUB_SPARK_COLOURS)
            for spark, side in STUB_SPARK_SIZES.items()
        }

    def menu_background(self) -> pygame.Surface | None:
        return self.background

    def avatar(self, seat: int) -> pygame.Surface | None:
        return self.avatars[seat]

    def spark_frames(self, spark: Spark) -> tuple[pygame.Surface, ...]:
        return self.sparks[spark]
```

- **É um provider como os outros:** herda da interface `Images` e cumpre os três métodos ([`services.md`](../party/core/services.md)). O locator entrega-o a quem pede as imagens, e o HUD, os menus e o renderer do hóquei não notam a diferença. É o mesmo papel do `RecordingAudio` no som (Service Locator, P4 p.36).
- **O fundo tem o tamanho que o teste lhe der** (`size`), em regra o da superfície onde desenha. Os avatares e a faísca têm tamanho fixo.
- **A faísca tem seis imagens**, uma por cor, como a folha verdadeira tem seis. O `spark_frames` devolve as do tipo pedido, do taco ou da parede.
- As superfícies fazem-se uma vez, no construtor, e o teste pode lê-las pelos atributos públicos (`background`, `avatars`, `sparks`) quando precisa de comparar.
- É usado pelo [`test_hud.md`](test_hud.md) (os avatares), pelo [`test_hockey_renderer.md`](test_hockey_renderer.md) (a faísca), pelo [`test_screens.md`](test_screens.md) (o fundo dos menus), pelo [`test_services.md`](test_services.md) (o locator entrega o provider que lhe deram) e pelo [`test_app.md`](test_app.md).

### O socket de mentira: `FakeSocket`

**Problema:** as salas usam sockets UDP de multicast. Os testes têm de ver o que o código pede ao socket, entregar-lhe anúncios e simular uma placa desligada ou a rede a cair, sem mandar nada para a rede verdadeira.

```python
ANY_CARD: str = "0.0.0.0"  # what a socket sends through before it is told a card
```

**Problema:** o anúncio e a procura das salas falam por um socket UDP, e um socket a sério precisava de rede e de placas ligadas; faltava um que guarde o que lhe pedem, entregue o que o teste lhe puser e falhe como uma placa desligada.

```python
class FakeSocket:
    """A UDP socket that never touches the network. It writes down what it is asked, hands out the
    datagrams put in `inbox`, and fails as a card that is down on the cards listed in `down`: it
    will not send through them nor join the group on them."""

    def __init__(self, down: Iterable[str] = ()) -> None:
        self.down: set[str] = set(down)
        self.options: dict[tuple[int, int], int | bytes] = {}  # the last value of each option
        self.joined: list[str] = []  # the cards that joined a group
        self.sent: list[tuple[str, bytes, tuple[str, int]]] = []  # (card, datagram, address)
        self.inbox: deque[tuple[bytes, tuple[str, int]]] = deque()
        self.bound: tuple[str, int] | None = None
        self.blocking: bool = True
        self.closed: bool = False
        self.error: OSError | None = None  # raised by every read while set, as a network gone
```

- Tem os seis métodos do contrato `DatagramSocket` das salas ([explicação](../party/net/rooms.md)). Não herda de nada: um `Protocol` só pede os métodos ([bases: Protocol](../../bases.md#protocol-contrato-sem-herança)).
- Cada atributo guarda uma coisa que o teste quer ver ou mudar: as opções que o código pôs (`options`, pela camada e pela opção), as placas que entraram no grupo (`joined`), os datagramas que saíram e por que placa (`sent`), o que está à espera de ser lido (`inbox`), onde se fez o `bind`, se bloqueia e se está fechado.
- `down` são as placas desligadas, e `error` é o erro de uma rede que caiu: enquanto estiver posto, cada leitura dá-o.

**Problema:** o código escolhe a placa de saída e entra no grupo das salas através de opções do socket, e o teste tem de saber que opções foram postas e de ver falhar uma placa desligada.

```python
    def setsockopt(self, level: int, option: int, value: int | bytes, /) -> None:
        if (level, option) == (socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP) and isinstance(value, bytes):
            card = socket.inet_ntoa(value[4:])  # the group's 4 bytes, then the card's
            if card in self.down:
                raise OSError(f"card {card} is down")
            self.joined.append(card)
        self.options[(level, option)] = value
```

- Guarda cada opção. A entrada no grupo tem 8 bytes: o grupo e a placa. Os últimos 4 voltam a IP escrito (`inet_ntoa`, o contrário do `inet_aton`), e uma placa desligada dá `OSError`, como daria a verdadeira.

**Problema:** o teste tem de saber por que placa saiu cada datagrama e de pôr datagramas à espera para o código ler, e uma leitura sem nada tem de dar o erro de um socket que não bloqueia.

```python
    def sendto(self, data: bytes, address: tuple[str, int], /) -> int:
        card = self.options.get((socket.IPPROTO_IP, socket.IP_MULTICAST_IF))
        card_ip = socket.inet_ntoa(card) if isinstance(card, bytes) else ANY_CARD  # none set: the system's
        if card_ip in self.down:
            raise OSError(f"card {card_ip} is down")
        self.sent.append((card_ip, data, address))
        return len(data)

    def recvfrom_into(self, buffer: bytearray, /) -> tuple[int, tuple[str, int]]:
        if self.error is not None:
            raise self.error
        if not self.inbox:
            raise BlockingIOError("nothing to read")
        data, address = self.inbox.popleft()
        buffer[: len(data)] = data
        return len(data), address
```

- `sendto` vê por que placa o código mandou sair o datagrama (a última `IP_MULTICAST_IF`) e regista-o com ela. Assim, um teste confirma que o anúncio saiu por cada placa.
- `recvfrom_into` faz o que o socket verdadeiro faz quando não bloqueia: sem nada para ler, dá `BlockingIOError`; com um datagrama, copia-o para a zona de leitura e devolve o tamanho e de onde veio.
- `bind`, `setblocking` e `close` só registam o que lhes pedem.

### A ligação de mentira: `FakeLink`

**Problema:** o lobby precisa de uma ligação, e uma ligação a sério precisa de sockets, de uma thread e de tempo. Para testar as regras do lobby, a sala e os ecrãs, basta algo que cumpra o contrato `Link`.

```python
class FakeLink:
    """A connection with no socket and no thread: what one side sends goes, packed and unpacked
    as on the wire, into the other side's queue, and closing one side tells the other, as the end
    of a TCP stream does."""

    def __init__(self, peer_ip: str = SOME_PC_IP, local_ip: str = ANY_ADDRESS) -> None:
        self.peer_ip: str = peer_ip  # the other end's PC
        self.local_ip: str = local_ip  # this end's PC, as the other end dialled it
        self.peer: FakeLink | None = None
        self.inbox: list[Message | LinkEvent] = []
        self.sent: list[Message] = []
        self.closed: bool = False
        self.broken: bool = False  # sending fails, as on a connection that fell

    def send(self, message: Message) -> None:
        if self.broken or self.closed:
            raise OSError("the connection fell")
        self.sent.append(message)
        if self.peer is not None and not self.peer.closed:
            self.peer.inbox.append(unpack_from(pack(message), 0))

    def poll(self) -> list[Message | LinkEvent]:
        items, self.inbox = self.inbox, []
        return items

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            if self.peer is not None:
                self.peer.inbox.append(LinkEvent.CLOSED)
```

- Cumpre o contrato `Link` do lobby (`send`, `poll` e `close`) sem herdar dele, e o lobby não nota a diferença ([`lobby.md`](../party/net/lobby.md)). No jogo, quem o cumpre é o `TcpLink` ([`link.md`](../party/net/link.md)).
- Cumpre também o `PeerLink` da sala, que junta ao `Link` dois IP ([`session.md`](../party/net/session.md)). O `peer_ip` é o IP do PC do outro lado, para a sala apontar a porta UDP; por defeito é o `SOME_PC_IP`. O `local_ip` é o IP deste lado que o outro marcou, onde o anfitrião abre a porta; por defeito é o `ANY_ADDRESS`, todas as placas, como no convidado verdadeiro ([`link.md`](../party/net/link.md)). Um teste que precise de outros dá-os ao criar a ligação.
- Duas ligações de mentira apontam uma para a outra (`peer`). O que um lado manda vai para a caixa de entrada (`inbox`) do outro.
- A mensagem passa a bytes e volta (`unpack_from(pack(message), 0)`), como na rede. Assim, um teste também apanha uma mensagem que não sobrevivesse à viagem.
- `sent` guarda o que este lado mandou, para os testes conferirem.
- `poll` entrega o que chegou e esvazia a caixa. O `items, self.inbox = self.inbox, []` faz as duas coisas de uma vez: o lado direito calcula-se primeiro.
- Fechar um lado põe o `CLOSED` na caixa do outro, como o fim de um fluxo TCP. Fechar duas vezes só avisa uma.
- `broken` faz os envios falharem com `OSError`, como numa ligação que caiu.
- O teste é que decide quando cada lado lê: nada chega sozinho. Com uma ligação a sério, a ordem dependia das threads e da rede.
- Esta classe estava no `tests/test_lobby.py`. Passou para aqui no passo 2 da #19, quando os testes da sala e dos ecrãs também precisaram dela.

### Quem espera pelo convidado e a porta UDP: `FakeListener` e `FakePort`

**Problema:** os testes da rede precisam de um IP e de portas de mentira, sempre os mesmos, para conferirem para onde cada porta foi apontada sem dependerem da rede do PC.

```python
FIRST_UDP_PORT: int = 50200  # the first port a fake network gives; each one after is one more
SOME_PC_IP: str = "192.168.1.77"  # a fake PC's IP, where a test does not say another
```

**Problema:** o ecrã de criar sala espera por uma ligação, e a sala abre uma porta UDP. Os testes têm de fazer chegar um convidado quando querem, de ver para onde a porta foi apontada e o que mandou, de lhe pôr datagramas para ler e de ver se fechou.

```python
class FakeListener:
    """A host's listener with no socket: a test hands it the connections that arrive, and an
    accept gives the first and closes the listener, as the real one does (ADR 0029)."""

    def __init__(self) -> None:
        self.arrived: list[FakeLink] = []
        self.closed: bool = False

    def accept(self) -> FakeLink | None:
        if self.closed or not self.arrived:
            return None
        self.closed = True
        return self.arrived.pop(0)

    def close(self) -> None:
        self.closed = True


class FakePort:
    """A room's UDP port with no socket: it writes down what it sends, and hands out, once, the
    datagrams a test puts in `inbox`."""

    def __init__(self, port: int, ip: str = ANY_ADDRESS) -> None:
        self.port: int = port
        self.ip: str = ip  # the network card it was bound to; ANY_ADDRESS for every card
        self.peer: tuple[str, int] | None = None  # where it was aimed
        self.sent: list[bytes] = []
        self.inbox: list[bytes] = []
        self.closed: bool = False

    def aim(self, peer: tuple[str, int]) -> None:
        self.peer = peer

    def send(self, datagram: bytes) -> None:
        if self.peer is None:
            raise RuntimeError("no other PC to send to: aim the port first")
        self.sent.append(datagram)

    def receive(self) -> list[bytes]:
        received, self.inbox = self.inbox, []
        return received

    def close(self) -> None:
        self.closed = True
```

- O `FakeListener` cumpre o contrato `Listener` da sala ([`session.md`](../party/net/session.md)). O teste põe uma ligação em `arrived`, e o `accept` seguinte entrega-a. Sem ninguém à espera, o `accept` devolve `None`, como o verdadeiro num frame em que não chegou ninguém.
- **Depois do primeiro `accept`, fecha-se.** O verdadeiro faz o mesmo: uma sala tem um convidado (ADR 0029). Os testes conferem `closed` para saber se a sala ainda escuta.
- O `FakePort` cumpre o contrato `DatagramPort` da sala e o `MatchPort` da partida ([`remote_match.md`](../party/net/remote_match.md)), sem socket.
- `ip` guarda a placa em que a porta abriu, para o teste conferir que a do anfitrião abriu no IP que o convidado marcou ([`test_session.md`](test_session.md)). Não manda nada a lado nenhum: é só o registo.
- `aim` guarda o endereço em `peer`, para o teste conferir a que IP e porta a sala a apontou. Antes disso, o `send` dá `RuntimeError`, como a verdadeira ([`datagrams.md`](../party/net/datagrams.md)).
- `send` só junta o datagrama a `sent`. O `receive` entrega o que o teste pôs em `inbox` e esvazia-o, como uma leitura verdadeira que já tirou os datagramas da fila. É a mesma troca numa linha do `poll` do `FakeLink`.
- Não perde nem troca nada. As perdas e as trocas de ordem fazem-se nos testes da partida, que passam os datagramas de uma porta para a outra à mão ([`test_remote_match.md`](test_remote_match.md)).
- `SOME_PC_IP` é um IP de mentira para os PCs e as ligações em que o teste não diz outro. É de uma rede privada (192.168.x.x), como as de casa.
- `FIRST_UDP_PORT` é a primeira porta que a rede de mentira dá. Cada porta seguinte soma 1, e assim as portas de um PC são todas diferentes e o teste sabe qual é qual.

### A rede de um PC: `FakeRoomNetwork`

**Problema:** a sala recebe duas funções, uma que abre a porta e outra que liga, e o ecrã de criar sala recebe a que escuta. Os testes precisam das três, de ver tudo o que elas abriram e de as fazer falhar quando querem.

```python
class FakeRoomNetwork:
    """All that one PC's rooms open beyond the announcements, with no socket: its UDP ports, its
    listeners and the connections it starts, each kept in order so a test can look at them. A
    connection it starts is one end of a pair; the other end, in `far_ends`, is the host's, for the
    test to hand to a listener or to speak through itself."""

    def __init__(self, ip: str = SOME_PC_IP) -> None:
        self.ip: str = ip  # this PC's, as the host it connects to sees it
        self.ports: list[FakePort] = []
        self.listeners: list[FakeListener] = []
        self.links: list[FakeLink] = []  # this PC's end of each connection it started
        self.far_ends: list[FakeLink] = []  # the host's end of each
        self.dialled: list[str] = []  # the IP each connection went to
        self.no_ports: bool = False  # the system refuses a UDP socket
        self.port_taken: bool = False  # another game on this PC listens on the lobby's port
        self.refused: bool = False  # nobody listens where this PC connects

    def open_port(self, ip: str) -> FakePort:
        if self.no_ports:
            raise OSError("no socket")
        self.ports.append(FakePort(FIRST_UDP_PORT + len(self.ports), ip))
        return self.ports[-1]

    def listen(self) -> FakeListener:
        if self.port_taken:
            raise OSError("the port is taken")
        self.listeners.append(FakeListener())
        return self.listeners[-1]

    def connect(self, ip: str) -> FakeLink:
        """This PC's end of a new connection to `ip`, with the thread's report already queued."""
        near, far = FakeLink(peer_ip=ip), FakeLink(peer_ip=self.ip, local_ip=ip)
        near.peer, far.peer = far, near
        near.inbox.append(LinkEvent.REFUSED if self.refused else LinkEvent.CONNECTED)
        self.links.append(near)
        self.far_ends.append(far)
        self.dialled.append(ip)
        return near
```

- **Um objeto destes é a rede de um PC.** Um teste com dois PCs cria dois. As três funções (`open_port`, `listen`, `connect`) têm a forma das verdadeiras e entregam-se no lugar delas.
- **As listas** guardam tudo o que este PC abriu, pela ordem: as portas, quem escuta, as ligações. O teste lê-as para conferir, por exemplo, que a porta da primeira sala fechou e a da segunda está aberta.
- **`connect` cria as duas pontas de uma ligação.** A de perto (`near`) é a deste PC e é a que a função devolve. A de longe (`far`) é a do anfitrião e fica em `far_ends`. O teste entrega-a a quem escuta do outro lado, ou fala ele próprio por ela, para fazer de um convidado que não segue as regras.
- **Cada ponta sabe o IP do outro lado**, como o `TcpLink`. A de perto fica com o IP a que este PC ligou; a de longe, com o IP deste PC (`ip`), que é o que o `accept` do anfitrião veria. A de longe sabe também o seu próprio IP, o que este PC marcou (`local_ip=ip`), como o socket que o `accept` verdadeiro devolve. O `open_port` recebe a placa e entrega-a à porta, para o teste a conferir. Um teste dá IPs diferentes aos dois PCs para conferir que cada porta aponta ao outro, e não a si própria.
- A linha do `near.inbox.append` põe logo na caixa o que a thread verdadeira diria: `CONNECTED`, ou `REFUSED` se o teste ligou `refused`. No jogo, essa notícia chega algum tempo depois; aqui chega no primeiro `poll`.
- **As três falhas:** `no_ports` faz o `open_port` dar `OSError`, como um sistema que recusa o socket. `port_taken` faz o `listen` falhar, como quando outro jogo neste PC já tem uma sala. `refused` faz a ligação ser recusada, como uma sala que já fechou.
- `self.ports[-1]` é o último da lista, o que acabou de entrar.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Subclass Sandbox: o `update` dos minijogos não se redefine | P4 pp.28–29 | o `WonAtOnce` embrulha o hóquei em vez de herdar dele |
| Game Loop: o loop só pede o contrato da simulação | P4 p.24 | `GameLoop(WonAtOnce(), ...)` |
| Recetor e emissor de multicast | P8 pp.18–19 | o `FakeSocket` responde às mesmas chamadas: `bind`, `IP_ADD_MEMBERSHIP`, `sendto` |
| Servidor e cliente TCP: `accept` e `connect`; o fim do fluxo | P8 pp.16–17 | o `FakeListener`, o `connect` da rede de mentira e o `CLOSED` do `FakeLink` |
| Event Queue: o que chega espera numa fila pelo loop | P4 pp.34–35 | a `inbox` do `FakeLink`, que o `poll` esvazia; a lista do `EventQueue` |
| Esvaziar a fila uma vez no início do frame; testar eventos | P7 pp.13 e 28 | o `take` e o `deliver` do `EventQueue`, com a fila injetada no `GameEvents` |
| Service Locator: um provider concreto da interface do serviço | P4 p.36 | o `RecordingAudio`, um provider de `Audio` |
| Game Loop: o estado de cada tick, lido por quem precisa | P4 p.24 | o `RecordingSounds` guarda os estados de cada frame que os ecrãs lhe dão |
| Service Locator: outro provider da mesma interface | P4 p.36 | o `StubImages`, um provider de `Images` que não precisa de janela |
| Surface: uma imagem em memória, pintada com `fill` | PyGame 101 p.5 | o `_square` e o fundo do `StubImages` |
| Transparência por píxel (`SRCALPHA`) | ficha da UC | os quadrados do `StubImages`, como os PNG `convert_alpha` |

Fora dos slides: os duplos de teste, a composição em vez da herança, o `replace` das dataclasses, os sockets que não bloqueiam e o provider que regista, à maneira do `LoggedAudio` de Nystrom.

## Perguntas que o docente pode fazer

1. **Porque não herdam do hóquei e redefinem o `update`?** Porque o `update` dos minijogos é `final`, e é isso que mantém o Subclass Sandbox (ADR 0021). Nem os testes fogem à regra: usam composição.
2. **Porque está num ficheiro à parte?** Porque cada peça é usada por mais de um ficheiro de testes. Com uma cópia em cada um, uma mudança numa podia não chegar à outra.
3. **O `unittest` não corre isto como teste?** Não. O `discover` só procura ficheiros cujo nome começa por `test`.
4. **O `FakeSocket` não pode esconder um erro que o socket verdadeiro teria?** Pode: prova a lógica das salas, não o sistema operativo. Por isso a #18 foi também corrida com sockets verdadeiros num PC, e fica feita só quando os dois PCs se encontram no hotspot.
5. **Como é que dois PCs se encontram dentro de um teste?** Cada PC tem a sua `FakeRoomNetwork`. Quando um liga, ela cria as duas pontas de uma ligação de mentira, e o teste entrega a ponta de longe a quem escuta no outro PC. O que um lado manda aparece na caixa do outro, depois de passar a bytes e voltar.
6. **A ligação de mentira não esconde os problemas das threads?** Esconde, e é de propósito: aqui testam-se as regras, com a ordem dos frames decidida pelo teste. A thread, a fila e os sockets testam-se com ligações verdadeiras no [`test_link.md`](test_link.md).
7. **Porque é que o `FakeListener` se fecha depois do primeiro `accept`?** Para se portar como o verdadeiro: uma sala tem um convidado, e depois do primeiro o anfitrião deixa de escutar (ADR 0029). Um duplo mais permissivo deixava passar um ecrã que contasse com um segundo `accept`.
8. **Porque é que o `FakePort` não perde datagramas, se o UDP perde?** Porque cada peça de mentira faz uma coisa. A porta só regista e entrega; quem decide o que se perde, se repete ou troca de ordem é o teste da partida, que leva os datagramas de uma porta para a outra. Assim, cada teste diz no próprio corpo que rede está a simular.
9. **Porque não usam o `NullAudio` nos testes dos sons?** Porque o nulo não diz nada: um golo que não pedisse som passava na mesma. O `RecordingAudio` anota cada pedido, e o teste vê se o golo pediu o som do golo. O `NullAudio` fica para todos os outros testes, que não querem saber do som.
10. **Porque é que o `RecordingSounds` copia a lista de cada frame?** Porque o game loop reutiliza a mesma lista de frame para frame, para não criar objetos. Guardada sem cópia, a lista do primeiro frame mudava no segundo, e o teste lia o último frame em todas as entradas.
11. **Porque não usam os PNG verdadeiros nos testes do HUD, dos menus e do hóquei?** Por duas razões. O `load_images` precisa de uma janela aberta, por causa do `convert`, e esses testes correm sem janela. E num desenho a sério não se sabe por um píxel que imagem lá está; com uma cor por imagem, sabe-se. Os PNG verdadeiros têm os seus testes no [`test_images.md`](test_images.md) e no [`test_make_images.md`](test_make_images.md).
