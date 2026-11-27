# `party/net/session.py`

**Em resumo:** este ficheiro é a sala em que este PC está: o seu lado do lobby e a sua porta UDP, desde a ligação até à saída. Há um só objeto, que dura o jogo todo, e a `app.py` entrega-o a cada ecrã de uma sala. Assim, todos os ecrãs veem a mesma sala, e sair dela fecha tudo de uma vez.

## A ideia, sem código

Pensa na chave de um quarto de hotel. Quem entra recebe uma chave, e a mesma chave serve no elevador, no quarto e no pequeno-almoço. Ninguém faz uma chave nova em cada porta. À saída, entrega-se a chave, e o quarto fica livre.

Aqui, a chave é a `RoomSession`. O ecrã de criar sala, o de procurar, o de entrar e o do lobby recebem todos a mesma. Quem cria a sala ou entra numa abre a sessão (`host` ou `join`). Os ecrãs seguintes leem-na. Qualquer saída a fecha (`leave`): a ligação TCP e a porta UDP fecham juntas, e o outro PC é avisado.

O ficheiro não tem sockets. A ligação e a porta chegam de fora, por isso os ecrãs de uma sala testam-se sem rede.

## O código, bloco a bloco

### Importações e os fins de uma sala

**Problema:** a sala usa as regras do lobby, e tem de saber que acontecimentos querem dizer «a sala acabou».

```python
from collections.abc import Callable, Sequence
from typing import Protocol

from party.core.state import MinigameId
from party.net.lobby import GuestLobby, HostLobby, Link, Lobby, LobbyEvent, MatchNumbers

# The events after which the lobby is closed, and the room is over for this PC.
ENDINGS: frozenset[LobbyEvent] = frozenset({LobbyEvent.OTHER_LEFT, LobbyEvent.CONNECTION_LOST, LobbyEvent.FAILED})
```

- Do `lobby.py` vêm os dois lados do lobby (`HostLobby` e `GuestLobby`), a base deles (`Lobby`), o contrato da ligação (`Link`), os acontecimentos (`LobbyEvent`) e o contador dos números de partida (`MatchNumbers`). Tudo explicado em [`lobby.md`](lobby.md).
- `Callable[[str], Link]` quer dizer «uma função que recebe um texto e devolve uma ligação» ([bases: Funções](../../../bases.md#funções)).
- `ENDINGS` junta os três acontecimentos depois dos quais o lobby fica fechado. `FAILED`: não deu para entrar. `OTHER_LEFT`: o outro jogador saiu e avisou. `CONNECTION_LOST`: a ligação acabou sem aviso. É um `frozenset`, um conjunto que não muda.

### Os dois contratos: `DatagramPort` e `Listener`

**Problema:** a sala precisa de uma porta UDP e, do lado do anfitrião, de quem espere pelo convidado. Não pode depender dos sockets verdadeiros, ou os testes precisavam de rede.

```python
class DatagramPort(Protocol):
    """A UDP port of this PC, open for as long as the room: the lobby tells the other PC its
    number, and the match's datagrams come in through it (ADR 0026)."""

    @property
    def port(self) -> int: ...

    def close(self) -> None: ...


class Listener(Protocol):
    """Host side: what waits for the guest's connection, read once per frame (ADR 0029)."""

    def accept(self) -> Link | None: ...

    def close(self) -> None: ...
```

- Um `Protocol` é um contrato: diz que métodos um objeto tem de ter, sem obrigar a herdar de nada ([bases: Protocol](../../../bases.md#protocol-contrato-sem-herança)).
- `DatagramPort` pede duas coisas: o número da porta e fechá-la. O `UdpPort` verdadeiro cumpre-o ([`datagrams.md`](datagrams.md)), e o `FakePort` dos testes também ([`doubles.md`](../../tests/doubles.md)).
- O `port` está escrito como `@property` de leitura. Uma classe com um atributo `port` normal cumpre o contrato na mesma, e a sala só o lê.
- `Listener` é o que espera pelo convidado: `accept` devolve a ligação que chegou, ou `None` se ainda não chegou ninguém. O `LobbyListener` do [`link.md`](link.md) cumpre-o, e o `FakeListener` dos testes também.
- A sala não usa o `Listener`: quem o usa é o ecrã de criar sala. Está aqui porque este ficheiro junta os contratos da rede de uma sala, e o `screens.py` e a `app.py` importam-no daqui.

### `RoomSession`: o que a sala guarda

**Problema:** quatro ecrãs mexem na mesma sala, uns a seguir aos outros. O lobby, a porta e os números de partida têm de viver num sítio que todos alcancem, sem variável global.

```python
class RoomSession:
    """The room this PC is in, if any: its side of the lobby and its UDP port, from the connection
    until this PC leaves. One object lives as long as the game and is handed to every screen of a
    room, so they all see the same lobby with no global to reach for, as the rooms' network is
    handed to its screens (ADR 0028). It keeps the game's match numbers, which go from room to
    room, and why the room ended, since the screen that shows it may not be the one that read it."""

    __slots__ = ("_minigame", "_numbers", "_open_port", "_connect", "_lobby", "_port", "_ended")

    def __init__(
        self,
        minigame: MinigameId,
        numbers: MatchNumbers,
        open_port: Callable[[], DatagramPort],
        connect: Callable[[str], Link],
    ) -> None:
        self._minigame: MinigameId = minigame  # what this PC's rooms play
        self._numbers: MatchNumbers = numbers
        self._open_port: Callable[[], DatagramPort] = open_port
        self._connect: Callable[[str], Link] = connect
        self._lobby: Lobby | None = None  # None while this PC is in no room
        self._port: DatagramPort | None = None
        self._ended: LobbyEvent | None = None
```

- **Um objeto para o jogo todo, entregue a quem precisa.** A `app.py` cria-o uma vez e passa-o aos quatro ecrãs de uma sala ([`app.md`](../app.md)). Chama-se a isto *injeção de dependências*: cada ecrã recebe aquilo de que depende, em vez de o ir buscar.
- **Porque não um Singleton?** O Singleton da P4 pp.18–19 garante um só objeto e dá-lhe um ponto de acesso global. O acesso global é o que não queremos: qualquer ficheiro podia mexer na sala, e os testes partilhavam a mesma. Com a entrega, cada teste cria a sua sessão, e dois testes simulam dois PCs com duas sessões no mesmo processo.
- **Porque não o Service Locator?** O locator (P4 pp.36–37) fica para os serviços que o código pede de longe, como o áudio. A sala só interessa a quatro ecrãs, e a `app.py` monta-os todos no mesmo sítio. É a mesma escolha que o ADR 0028 fez para a rede das salas.
- `minigame` é o que as salas deste PC jogam. Hoje é sempre o hóquei.
- `numbers` é o contador dos números de partida. Vive o jogo todo e passa de sala em sala, para duas partidas seguidas nunca terem o mesmo número, seja quem for o anfitrião ([`lobby.md`](lobby.md), `MatchNumbers`).
- **Recebe duas funções, e não uma porta e uma ligação já abertas.** `open_port` abre uma porta UDP e `connect` começa uma ligação a um IP. A sala chama-as quando uma sala começa de facto, e não quando o jogo abre. No jogo são as funções verdadeiras; nos testes, as de mentira.
- `_lobby`, `_port` e `_ended` começam a `None`: este PC não está em sala nenhuma.

### `lobby`, `joined` e `ended`: o que os ecrãs leem

**Problema:** cada ecrã tem de saber três coisas sem guardar nada seu: se há sala, se os dois PCs já se conhecem e porque é que a sala acabou.

```python
    @property
    def lobby(self) -> Lobby | None:
        """This PC's side of the lobby, or None in no room. It stays, closed, after the room ends,
        until this PC leaves."""
        return self._lobby

    @property
    def joined(self) -> bool:
        """Whether this PC is in a room where the two know each other and that has not ended."""
        return self._lobby is not None and self._lobby.joined and not self._lobby.closed

    @property
    def ended(self) -> LobbyEvent | None:
        """Why the room ended without this PC leaving it, or None if it did not."""
        return self._ended
```

- Uma `@property` lê-se como um atributo, sem parênteses, e não se pode escrever de fora ([bases: property](../../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)).
- `lobby` é o lado deste PC, ou `None` fora de uma sala. Depois de a sala acabar, o lobby fica lá, fechado, até este PC sair: o ecrã ainda o lê para mostrar o que aconteceu.
- **`joined` pede duas coisas ao lobby:** os dois já se conhecem (trocaram o `Join` e o `Welcome`) *e* o lobby ainda está aberto. A segunda parte apanha um caso raro: um convidado que diz quem é e sai no mesmo frame. O lobby do anfitrião dá então «entrou» e «a ligação caiu» juntos. Sem o `not closed`, o anfitrião ia para um lobby vazio.
- `ended` guarda o fim da sala. O `update` do lobby só devolve cada acontecimento uma vez, e o ecrã desenha depois, em todos os frames seguintes. A sala lembra-se por ele.

### `host` e `join`: entrar numa sala

**Problema:** os dois lados entram na sala de maneiras diferentes, e em nenhum dos dois pode ficar uma ligação ou uma porta aberta se alguma coisa falhar a meio.

```python
    def host(self, link: Link) -> None:
        """Host side: a guest's connection was accepted, and it now has the lobby's deadline to say
        who it is. OSError if this PC has no UDP port to give; the connection is then closed."""
        self.leave()
        try:
            port = self._open_port()
        except OSError:
            link.close()
            raise
        self._port = port
        self._lobby = HostLobby(link, port.port, self._minigame, self._numbers)

    def join(self, ip: str) -> None:
        """Guest side: start connecting to the room hosted at `ip`. Returns at once; the updates
        report whether it got in. OSError if this PC has no UDP port or no socket to connect with."""
        self.leave()
        port = self._open_port()
        try:
            link = self._connect(ip)
        except OSError:
            port.close()
            raise
        self._port = port
        self._lobby = GuestLobby(link, port.port, self._numbers)
```

- **Os dois começam por `leave`.** Se este PC ainda estava noutra sala, sai dela primeiro. Assim nunca há duas ligações abertas.
- **`host`** recebe a ligação que o ecrã de criar sala acabou de aceitar. Abre a porta UDP e cria o `HostLobby`, o lado que arbitra a sala. O convidado tem então 5 s para dizer quem é, contados pelo lobby.
- Se a porta não abrir, o `host` fecha a ligação do convidado e passa o erro. A ligação já existia, e sem isto ficava aberta sem ninguém a ler.
- **`join`** abre primeiro a porta e só depois começa a ligação. Por esta ordem, um PC sem porta nem chega a ligar-se. Se o `connect` falhar, a porta que já estava aberta fecha.
- O `join` volta logo. O `connect` verdadeiro só cria a thread da ligação, e é ela que espera pela rede ([`link.md`](link.md)). Se entrou ou não, sabe-se nos `update` seguintes.
- O `raise` sozinho passa o mesmo erro a quem chamou, depois de arrumar ([bases: Erros](../../../bases.md#erros-raise-try-e-with)). Quem chama é um ecrã, que mostra «Sem rede».
- Cada lado dá ao seu lobby o número da sua porta (`port.port`). O lobby manda-o ao outro PC.
- O `HostLobby` recebe o minijogo, porque é o anfitrião que o escolhe. O convidado fica a sabê-lo pelo `Welcome`.

### `update`, `ready` e `leave`: o que os ecrãs chamam

**Problema:** os ecrãs têm de dar tempo ao lobby, dizer o «sim» do jogador e sair, sem perguntar primeiro se há sala.

```python
    def update(self, frame_ns: int) -> Sequence[LobbyEvent]:
        """Once per frame: what happened in the lobby since the last one; nothing in no room."""
        return () if self._lobby is None else self._keep(self._lobby.update(frame_ns))

    def ready(self) -> Sequence[LobbyEvent]:
        """The local player said yes to the next match; nothing in no room."""
        return () if self._lobby is None else self._keep(self._lobby.ready())

    def leave(self) -> None:
        """This PC leaves the room: the other side is told, if it can be, and the connection and the
        UDP port close. In no room it does nothing, so every way out of a room can call it."""
        if self._lobby is not None:
            self._lobby.leave()
            self._lobby = None
        if self._port is not None:
            self._port.close()
            self._port = None
        self._ended = None

    def _keep(self, events: Sequence[LobbyEvent]) -> Sequence[LobbyEvent]:
        for event in events:
            if event in ENDINGS:
                self._ended = event
        return events
```

- `update` corre uma vez por frame. Passa a duração do frame ao lobby e devolve o que aconteceu desde o frame anterior. Fora de uma sala, devolve um tuplo vazio.
- `ready` é o «sim» do jogador deste PC. Também pode devolver acontecimentos: no anfitrião, o segundo «sim» começa a partida.
- Os dois passam pelo `_keep`, que guarda em `_ended` o fim da sala, se houver, e devolve os acontecimentos tal como vieram.
- **`leave` fecha tudo o que a sala abriu.** O `leave` do lobby manda o `Leave` ao outro lado, se os dois já se conhecem, e fecha a ligação. A porta UDP fecha a seguir. O `_ended` volta a `None`, para o fim de uma sala não aparecer na seguinte.
- **Fora de uma sala, o `leave` não faz nada.** Por isso todas as saídas o podem chamar sem perguntar: o Esc, o fecho da janela, a desistência a meio da ligação. É o contrato do passo 2, escrito nos limites do [`lobby.md`](lobby.md).

## Limites conhecidos

- **Uma sala de cada vez.** A sessão guarda um lobby e uma porta. Um PC não pode ser anfitrião de uma sala e convidado de outra ao mesmo tempo.
- **O minijogo é fixo.** A sessão recebe-o quando é criada, e hoje é o hóquei. Escolher o minijogo da sala entra com os outros minijogos (M3).
- **A porta só abre e fecha.** A partida em rede, que manda e recebe por ela, é o passo 3 da #19.
- **A sessão não sabe se há uma partida a decorrer.** Só passa as chamadas ao lobby. Quem decide quando o «sim» se pode dar é o ecrã.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Singleton: um só objeto, com acesso global | P4 pp.18–19 | não se usa: a `RoomSession` é uma só, mas chega a cada ecrã pelo construtor |
| Service Locator | P4 pp.36–37 | fica para o áudio; a sala é entregue pela `app.py` (ADR 0028) |
| Sockets TCP e UDP | P8 p.14 | a sala guarda uma ligação TCP e uma porta UDP, sem tocar em sockets |
| UDP sempre que possível, TCP quando é preciso chegar | P8 p.20 | o lobby por TCP e a porta UDP da partida abrem e fecham juntos |
| O DFA só se lembra do estado | P5 p.7 | a sala vive fora do fluxo, e os ecrãs recebem-na |

Fora dos slides: a injeção de dependências, o `Protocol`, receber funções em vez de objetos abertos, e arrumar com `try`/`except`/`raise` quando um passo falha a meio.

## O que dizer na defesa

- **O que é:** "A `RoomSession` é a sala em que este PC está: o lado dele do lobby, por TCP, e a porta UDP da partida. Abre com o `host` ou o `join` e fecha com o `leave`, que avisa o outro PC e fecha as duas coisas."
- **Sem Singleton:** "Há um só objeto, mas ninguém o vai buscar a um sítio global, como no Singleton da P4. A `app.py` cria-o e entrega-o aos quatro ecrãs da sala. Nos testes, cada teste cria o seu, e dois objetos fazem de dois PCs."
- **Sair é sempre seguro:** "Fora de uma sala, o `leave` não faz nada. Por isso todas as saídas o chamam, e nunca fica uma ligação nem uma porta aberta."

## Perguntas que o docente pode fazer

1. **Porque é que a sala é um objeto à parte, e não vive num ecrã?** Porque passa por quatro ecrãs. O fluxo é um DFA, e um DFA só se lembra do estado em que está (P5 p.7). O que tem de durar de um ecrã para o seguinte vive fora, como a partida vive no ecrã do jogo e não na tabela.
2. **Isto não é um Singleton?** Não. Há um só objeto porque a `app.py` só cria um, e não porque a classe o proíba. E não há acesso global: quem precisa recebe-o no construtor. A P4 pp.18–19 define o Singleton pelas duas coisas juntas.
3. **Porque recebe funções, em vez de abrir os sockets ela própria?** Para não depender da rede. No jogo, recebe o `open_port` e o `connect` verdadeiros. Nos testes, recebe os de mentira, e os ecrãs de uma sala testam-se sem um único socket.
4. **O que acontece se o jogador fechar a janela a meio de uma sala?** Depende do ecrã. Em «Criar sala» e «A entrar», o fluxo corre o `exit` do ecrã, que sai da sala; como os dois ainda não se conheciam, não há `Leave` a mandar, e a ligação fecha. No lobby, que não tem `exit`, é o `finally` do `run` da `app.py` que chama o `leave`. O outro PC recebe o `Leave` e mostra «O outro jogador saiu».
5. **Porque é que o `join` abre a porta antes de ligar?** Para um PC sem porta UDP nem chegar a ligar-se. E se a ligação falhar logo, a porta fecha: em nenhum dos dois casos fica alguma coisa aberta.
6. **Para que serve o `ended`, se o `update` já devolve os acontecimentos?** O `update` devolve cada um só uma vez. O ecrã desenha depois, e continua a desenhar nos frames seguintes. A sala guarda o fim até este PC sair.
7. **Porque é que `joined` também olha para o `closed`?** Por causa de um convidado que entra e sai no mesmo frame. O lobby do anfitrião diz as duas coisas nesse frame, e sem o `closed` o anfitrião abria um lobby sem ninguém do outro lado. Há um teste.
8. **Como é que duas partidas seguidas não repetem o número?** O `MatchNumbers` vive na sessão, e a sessão dura o jogo todo. O anfitrião soma 1 a cada partida, e o convidado acompanha o número que recebe. Numa sala nova, com os papéis trocados, o número seguinte já é outro.
9. **Porque é que cada ecrã não entrega a sala ao seguinte, quando muda?** Porque quem muda de ecrã é o fluxo, e o fluxo só conhece símbolos. O `Flow._change` chama o `exit()` do ecrã velho e o `enter()` do novo, sem argumentos (`party/core/flow.py`). Para a sala passar por ali, o fluxo tinha de saber o que cada ecrã leva ao seguinte, e ficava preso aos ecrãs. Com a sala injetada nos quatro, o fluxo continua a ser só a tabela (ADR 0024 e 0030).
