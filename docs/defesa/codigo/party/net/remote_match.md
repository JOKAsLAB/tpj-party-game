# `party/net/remote_match.py`

**Em resumo:** este ficheiro é a partida entre dois PCs. No anfitrião, o `HostMatch` corre o jogo, com o jogador do outro PC como mais um comando, e manda cada estado novo. No convidado, o `GuestMatch` manda os comandos do teclado e desenha os estados que chegam, um pouco atrasados. Os dois leem a porta UDP uma vez por frame e contam o silêncio do outro: 3 s sem nada, e a ligação caiu (ADR 0031).

## A ideia, sem código

Pensa num jogo de xadrez por correspondência com um árbitro. Só o árbitro tem o tabuleiro verdadeiro. O outro jogador manda-lhe as jogadas, e o árbitro manda de volta fotografias do tabuleiro, uma a cada instante. Se uma fotografia se perder, a seguinte mostra tudo na mesma. Se o outro jogador não tiver nada para jogar, manda na mesma um postal a dizer «estou aqui», para o árbitro não pensar que ele desistiu. E se passarem 3 segundos sem postal nenhum, o árbitro conclui que o outro se foi embora.

No jogo, o árbitro é o anfitrião, o PC que criou a sala (ADR 0026). As jogadas são os comandos do convidado ([`remote_commands.md`](remote_commands.md)), as fotografias são os estados ([`remote_state.md`](remote_state.md)), e os postais vão pela porta UDP ([`datagrams.md`](datagrams.md)). Este ficheiro junta as peças: não inventa nenhum protocolo novo.

## O código, bloco a bloco

### Importações e o prazo do silêncio

**Problema:** a partida em rede usa peças que já existem, e precisa de um prazo para dizer que o outro PC saiu.

```python
from collections.abc import Sequence
from typing import Any, Protocol

from party.core.controller import Controller
from party.core.loop import NANOSECONDS_PER_SECOND, FixedStep, GameLoop, Simulation
from party.core.state import State
from party.net.match import match_header
from party.net.remote_commands import CommandSender, NetworkController
from party.net.remote_state import PlayoutCounts, RemoteStates, StateCodec, StateSender

# This long with nothing from the other PC, and the connection fell: both PCs send 60 datagrams
# per second, so 3 s is 180 lost in a row (ADR 0031).
PEER_SILENCE_NS: int = 3 * NANOSECONDS_PER_SECOND
HOST_SEAT: int = 0  # the host's keyboard plays seat 0, the left paddle
GUEST_SEAT: int = 1  # the guest's player, through the network, seat 1, the right paddle
```

- As importações dizem de onde vem cada peça: o loop de passo fixo ([`loop.md`](../core/loop.md)), os dois lados dos comandos ([`remote_commands.md`](remote_commands.md)), os dois lados do estado e o `StateCodec`, que diz como cada estado vira bytes ([`remote_state.md`](remote_state.md)), e o número da partida ([`match.md`](match.md)). O `PlayoutCounts` (#146) é o tipo da propriedade `counters`, que dá ao painel do F3 do convidado os contadores do desenho ([`remote_state.md`](remote_state.md), [`room_match.md`](../screens/room_match.md)).
- `PEER_SILENCE_NS` é o prazo, em nanossegundos, como todo o tempo do loop ([`loop.md`](../core/loop.md)). Os dois PCs mandam um datagrama por tick, 60 por segundo. Em 3 s, perder 180 seguidos por azar não acontece numa rede que funcione; o mais certo é o outro PC ter saído.
- `HOST_SEAT` e `GUEST_SEAT` dão nome aos dois lugares: o anfitrião joga no 0, à esquerda, e o convidado no 1, à direita. O `HostMatch` monta o loop por essa ordem, e o ecrã da partida em rede usa os mesmos nomes para pôr o «TU» do HUD no lado certo ([`room_match.md`](../screens/room_match.md)). Com os nomes num só sítio, os dois não se podem desencontrar.
- **O prazo é uma escolha nossa.** A P8 Expanded p.43 diz que o silêncio pode ser perda, congestão, um processo que caiu ou um caminho cortado, e que um timeout é uma decisão de política. Mais curto, um soluço do Wi-Fi acabava a partida; mais longo, o jogador ficava mais tempo a olhar para um jogo parado.

### `MatchPort`: o que a partida usa da porta

**Problema:** a partida só manda e recebe; não precisa de saber abrir, apontar nem fechar a porta, e os testes têm de lhe poder dar uma porta de mentira.

```python
class MatchPort(Protocol):
    """What a match uses of the room's UDP port, already aimed at the other PC."""

    def send(self, datagram: bytes) -> None: ...

    def receive(self) -> Sequence[bytes]: ...
```

- Um `Protocol` diz que métodos um objeto tem de ter, sem dizer de que classe é ([bases: Protocol](../../../bases.md#protocol-contrato-sem-herança)). Serve a `UdpPort` verdadeira e a `FakePort` dos testes (`tests/doubles.py`).
- Só tem os dois métodos que a partida chama. A sala usa uma interface maior, com o `aim` e o `close` ([`session.md`](session.md)). Cada um vê só o que usa: é o «I» do SOLID, a segregação de interfaces (não vem dos slides).

### `PeerSilence`: o relógio do silêncio

**Problema:** o UDP não avisa quando o outro PC sai; é preciso contar o tempo sem notícias dele, sem confundir um frame longo deste PC com o silêncio do outro.

```python
class PeerSilence:
    """How long the other PC has sent nothing. UDP has no connection to fall (P8 p.11): a PC that
    closed the game, or left the network, just stops sending, so silence is the only sign, and
    how long counts as gone is a policy decision (P8 Expanded p.43). A datagram of any match
    counts, since it says the other PC is there. Once fallen, it stays fallen: the screen has
    already said so."""

    __slots__ = ("_quiet_ns", "fell")

    def __init__(self) -> None:
        self._quiet_ns: int = 0
        self.fell: bool = False

    def update(self, heard: bool, frame_ns: int) -> None:
        """One frame, after its datagrams were read: those that came during a long frame are
        there, so the frame counts only if none came."""
        if heard:
            self._quiet_ns = 0
            return
        self._quiet_ns += frame_ns
        if self._quiet_ns >= PEER_SILENCE_NS:
            self.fell = True
```

- **O UDP não tem ligação** (P8 p.11, «Stateless»). No TCP, o fim da ligação chega como um aviso ([`link.md`](link.md)). No UDP, um PC que fechou o jogo, ou saiu da rede, simplesmente deixa de mandar.
- `_quiet_ns` é o tempo desde o último datagrama. Cada frame com pelo menos um datagrama põe-no a zero; cada frame sem nenhum soma a sua duração.
- **A ordem importa: lê-se primeiro, conta-se depois.** A partida chama o `update` depois de ler a porta. Se este PC parou 5 s (a janela a ser arrastada, por exemplo), os datagramas que o outro mandou nesse tempo estão no buffer do sistema e são lidos nesse frame. O frame longo não conta como silêncio. É a mesma regra do prazo do lobby ([`lobby.md`](lobby.md)).
- **Um datagrama de outra partida também conta.** Depois de uma revanche, ainda podem chegar datagramas da partida anterior. A fila do controlador ou do buffer deita-os fora ([`match.md`](match.md)), mas dizem que o outro PC está lá.
- **`fell` não volta atrás.** Quando passa a verdadeiro, o ecrã da partida acaba a sala, e o lobby diz «A ligação caiu.» ([`room_match.md`](../screens/room_match.md)). Se os datagramas voltassem, o ecrã mudava outra vez, e o jogador via a mensagem a piscar.

### `HostMatch`: o anfitrião, que manda no jogo

**Problema:** o anfitrião tem de jogar como contra a IA, mas com o lugar do adversário a vir da rede, e mandar cada estado ao convidado.

```python
class HostMatch[S: State[Any]]:
    """Host side, the authority (P8 Expanded p.30; ADR 0026): this PC runs the match in a
    `GameLoop`, with its keyboard on seat 0 and the other PC's player on seat 1, as one more
    controller (Command, P4 pp.3-7). Each frame it hands the guest's datagrams to that controller,
    runs the ticks the frame is worth, and sends each new state in a datagram of its own (ADR
    0027). It holds the loop rather than extending it (composition): the loop stays the one that
    plays against the AI. No pause: the other PC's clock does not stop (ADR 0031)."""

    __slots__ = ("_port", "_guest", "_loop", "_sender", "_silence")

    def __init__(
        self, simulation: Simulation[S], keyboard: Controller[S], port: MatchPort, match_number: int,
        codec: StateCodec[S] | None = None,
    ) -> None:
        self._port: MatchPort = port
        self._guest: NetworkController = NetworkController(match_number)
        # The controllers in seat order: HOST_SEAT first, then GUEST_SEAT.
        self._loop: GameLoop[S] = GameLoop(simulation, (keyboard, self._guest), FixedStep())
        self._sender: StateSender = StateSender(match_number, codec)
        self._silence: PeerSilence = PeerSilence()
```

- **A autoridade do servidor** (P8 Expanded p.30): o cliente propõe um comando, como «mover à direita no tick 42», e o servidor valida-o, aplica as regras e publica o resultado. Aqui, o servidor é o anfitrião.
- `[S: State[Any]]` faz da classe uma classe genérica: `S` é o tipo do estado do minijogo, e o `HostMatch` do hóquei devolve `HockeyState` sem conversões ([bases: Genéricos](../../../bases.md#genéricos)).
- `NetworkController` é o jogador do outro PC visto como um controlador, igual ao teclado e à IA (Command, P4 pp.3–7; [`remote_commands.md`](remote_commands.md)). Entra no `GameLoop` no lugar 1, onde contra a IA está a `HockeyAI`. O teclado deste PC fica no lugar 0.
- **Composição em vez de herança.** O `HostMatch` *tem* um `GameLoop`, não *é* um. O loop fica exatamente como contra a IA, com os mesmos testes, e o `HostMatch` só acrescenta a leitura e o envio. Com herança, ou com um modo de rede dentro do loop (opção (d) do ADR 0031), cada método do loop passava a ter de pensar na rede. A preferência pela composição não vem dos slides.
- `StateSender` põe o número da partida à frente de cada estado ([`remote_state.md`](remote_state.md)).
- **Sem pausa.** Contra a IA, o Esc para o relógio do loop. Em rede, o relógio do outro PC não para, e a partida continua: o Esc abre um menu por cima dela (ADR 0031 e 0032; [`room_match.md`](../screens/room_match.md)).

**Problema:** o ecrã desenha uma partida sem saber se é a do anfitrião ou a do convidado, por isso o `HostMatch` tem de responder às mesmas perguntas que o `GameLoop`, e dizer se o outro PC se calou.

```python
    @property
    def previous(self) -> S:
        return self._loop.previous

    @property
    def current(self) -> S:
        return self._loop.current

    @property
    def alpha(self) -> float:
        return self._loop.alpha

    @property
    def frame_states(self) -> Sequence[S]:
        """Every state made in the last frame, oldest first, as the loop gives them."""
        return self._loop.frame_states

    @property
    def peer_silent(self) -> bool:
        """Whether the guest sent nothing for PEER_SILENCE_NS: the connection fell. It stays so."""
        return self._silence.fell

    @property
    def counters(self) -> None:
        """None: the host draws the states it makes, so it has no playout to count."""
        return None
```

- Os quatro primeiros têm os mesmos nomes que no `GameLoop` ([`loop.md`](../core/loop.md)) e passam-lhe a pergunta. Assim, o ecrã da partida desenha o `HostMatch`, o `GuestMatch` ou o `GameLoop` da mesma maneira: o desenho entre os dois últimos estados (Double Buffer, P4 p.23) e os eventos de cada tick do frame. O `RoomMatch` de [`room_match.md`](../screens/room_match.md) junta-os numa interface comum, um `Protocol`.
- `peer_silent` é a pergunta nova: o convidado ainda está lá?
- `counters` é `None`: o anfitrião desenha os estados que ele próprio faz, sem reserva, e por isso não tem paragens nem saltos para contar. O ecrã da partida em rede vê o `None` e não desenha o painel do F3 ([`room_match.md`](../screens/room_match.md)). O tipo de retorno `None` cumpre o `PlayoutCounts | None` do contrato.

**Problema:** em cada frame o anfitrião tem de ler o que o convidado mandou, correr os ticks e mandar ao convidado cada estado novo, por esta ordem.

```python
    def advance(self, frame_ns: int) -> int:
        """Read the guest's datagrams, run the frame's ticks and send their states; returns how
        many ticks ran. The match goes on after its end, so the end reaches the guest even if some
        states are lost (ADR 0031)."""
        received = self._port.receive()
        for datagram in received:
            self._guest.receive(datagram)
        self._silence.update(bool(received), frame_ns)
        ticks = self._loop.advance(frame_ns)
        for state in self._loop.frame_states:
            self._port.send(self._sender.datagram(state))
        return ticks
```

- **A ordem de um frame:** ler a rede, avançar o jogo, mandar o resultado. É o que a P8 Expanded p.28 pede: ler os sockets prontos, tratar um orçamento fixo, e só depois avançar o tick. Os comandos que chegaram entram logo nos ticks deste frame.
- `receive` mete cada datagrama na fila do controlador e volta. É o padrão **Event Queue** (P4 pp.34–35): o datagrama chega uma vez por frame, e o controlador tira-o da fila no tick, quando o loop lhe pede comandos ([`remote_commands.md`](remote_commands.md)).
- `bool(received)` é verdadeiro se a lista tiver alguma coisa: em Python, uma lista vazia conta como falso, e uma com elementos como verdadeiro. É o que o relógio do silêncio precisa de saber.
- O ciclo do fim manda **um datagrama por estado**, 60 por segundo, cada um com o seu tick (ADR 0027). Um estado perdido é tapado pelo seguinte, e o convidado desenha uns ticks atrás para isso não se ver. A P8 Expanded p.31 mostra que o servidor pode mandar menos vezes do que simula (de três em três ticks, no exemplo); mandamos todos porque um estado do hóquei tem só 52 bytes.
- **A partida continua depois do fim.** O loop não para quando alguém ganha, e o anfitrião continua a mandar estados com o resultado. Se o primeiro estado com o fim se perder, o seguinte também o leva.

### `GuestMatch`: o convidado, que propõe e desenha

**Problema:** o convidado não corre o jogo; tem de mandar o que o jogador faz, a cada tick, e desenhar o que o anfitrião decidiu, sem saltos quando um estado se perde.

```python
class GuestMatch[S: State[Any]]:
    """Guest side, the client (P8 Expanded p.30; ADR 0026): this PC runs no minigame, proposes its
    player's commands, and draws the host's accepted result, without predicting. Its own fixed
    step gives the ticks: in each one it sends its keyboard's commands, and moves on the moment it
    draws, a few ticks behind the newest state of the host's (ADR 0027). With nothing to say, it still sends the match number
    alone, so the host can tell an idle player from a PC that is gone. Before the first state it
    draws `initial`, the minigame's tick-0 state, the same on both PCs. No pause, as on the host."""

    __slots__ = (
        "_port", "_keyboard", "_sender", "_states", "_step", "_alive", "_tick", "_previous", "_current", "_alpha",
        "_frame_states", "_silence",
    )

    def __init__(
        self, keyboard: Controller[S], initial: S, port: MatchPort, match_number: int,
        codec: StateCodec[S] | None = None,
    ) -> None:
        self._port: MatchPort = port
        self._keyboard: Controller[S] = keyboard
        self._sender: CommandSender = CommandSender(match_number)
        self._states: RemoteStates[S] = RemoteStates(type(initial), match_number, codec)
        self._step: FixedStep = FixedStep()
        self._alive: bytes = match_header(match_number)  # the datagram of a tick with nothing to say
        self._tick: int = initial.tick  # this PC's last tick: its commands carry the next ones
        self._previous: S = initial
        self._current: S = initial
        self._alpha: float = 0.0
        self._frame_states: list[S] = []  # reused by every frame
        self._silence: PeerSilence = PeerSilence()
```

- O convidado é o cliente da P8 Expanded p.30: propõe comandos e mostra o estado com autoridade, que vem do anfitrião. A p.30 fala também de prever no cliente; não o fazemos (ADR 0026).
- `FixedStep` é o mesmo relógio de passo fixo do loop ([`loop.md`](../core/loop.md)), sem simulação: diz quantos ticks este frame vale. Em cada tick, o convidado manda um datagrama e avança o momento desenhado.
- `CommandSender` faz o datagrama de comandos de cada tick, com o último segundo de comandos repetido ([`remote_commands.md`](remote_commands.md)).
- `RemoteStates` guarda os estados que chegam e diz o que desenhar, uns ticks atrás do mais recente ([`remote_state.md`](remote_state.md)). `type(initial)` dá a classe do estado, por exemplo `HockeyState`, que o buffer usa para desempacotar.
- `_alive` é o datagrama de um tick sem comandos: só o número da partida, 1 byte. Ver o `advance`.
- `_tick` é o relógio do convidado, que começa no tick do estado inicial, 0. Os ticks do convidado e os do anfitrião não precisam de bater certo: o anfitrião só usa o tick dos comandos para os pôr por ordem e não repetir nenhum ([`remote_commands.md`](remote_commands.md)).
- `initial` é o estado do tick 0, o mesmo nos dois PCs, porque o minijogo começa sempre igual. Assim, o ecrã tem o que desenhar desde o primeiro frame, antes de chegar algum estado.

**Problema:** o ecrã tem de poder fazer ao convidado as mesmas perguntas que faz ao anfitrião: que dois estados desenhar, onde entre eles, que eventos ouvir e se o outro PC se calou.

```python
    @property
    def previous(self) -> S:
        return self._previous

    @property
    def current(self) -> S:
        return self._current

    @property
    def alpha(self) -> float:
        return self._alpha

    @property
    def frame_states(self) -> Sequence[S]:
        """The host's states the drawn moment passed in the last frame, oldest first, each once,
        for their events. The list is reused on the next frame: copy it to keep it."""
        return self._frame_states

    @property
    def peer_silent(self) -> bool:
        """Whether the host sent nothing for PEER_SILENCE_NS: the connection fell. It stays so."""
        return self._silence.fell

    @property
    def counters(self) -> PlayoutCounts:
        """The playout's counters, for the debug view: how this PC drew the host's states."""
        return self._states
```

- Os mesmos nomes do `HostMatch` e do `GameLoop`. Aqui, `previous` e `current` são os dois estados entre os quais o momento desenhado está, e `alpha` diz onde, de 0 a 1 (Double Buffer, P4 p.23). Vêm do `frame` do buffer ([`remote_state.md`](remote_state.md)).
- `frame_states` são os estados do anfitrião que o momento desenhado passou neste frame, cada um uma vez e por ordem, para os eventos (um golo, por exemplo) se ouvirem no convidado também.
- `counters` devolve o próprio `RemoteStates`, visto pelo contrato `PlayoutCounts`: o ecrã lê os seis números, e o Pyright, o verificador de tipos, recusa a escrita; o Python, a correr, não ([`remote_state.md`](remote_state.md)). Não cria nada: é sempre o mesmo objeto, e os números que o ecrã lê são os de agora.

**Problema:** em cada frame o convidado tem de ler o que veio do anfitrião, mandar os comandos do jogador a cada tick, mesmo que não haja nenhum, e avançar o desenho.

```python
    def advance(self, frame_ns: int) -> int:
        """Read the host's datagrams and tell the states a frame began, then, in each of the frame's
        ticks, send the commands and move the drawn moment on; returns how many ticks ran."""
        received = self._port.receive()
        for datagram in received:
            self._states.receive(datagram)
        self._states.begin_frame()
        self._silence.update(bool(received), frame_ns)
        ticks = self._step.advance(frame_ns)
        frame_states = self._frame_states
        frame_states.clear()
        for _ in range(ticks):
            self._tick += 1
            commands = self._keyboard.poll(self._tick, self._current)
            self._port.send(self._sender.datagram(self._tick, commands) or self._alive)
            frame_states.extend(self._states.advance())
        frame = self._states.frame(self._step.alpha)
        if frame is not None:
            self._previous, self._current, self._alpha = frame
        return ticks
```

- A mesma ordem do anfitrião: ler, avançar, mandar. Os estados lidos vão para a fila do buffer (Event Queue, P4 pp.34–35), que os tira no primeiro tick.
- **`begin_frame`.** Diz ao buffer que começou um frame, uma vez por frame, mesmo sem ticks. Depois de um frame lento, o passo fixo corre de seguida os ticks em atraso, e eles não trazem tempo. É o acumulador, que não está nos slides: vem de Nystrom e de Fiedler ([explicação do loop](../core/loop.md)). A seguir a um recomeço, o desenho fica parado no resto desse frame e anda no seguinte, chegue ou não um estado novo ([`remote_state.md`](remote_state.md), no `begin_frame` e no `_start_over`). Sem esta chamada, o desenho ficava parado depois dos primeiros estados, e só andava aos saltos, com um recomeço a cada ~16 ticks.
- Em cada tick: o teclado dá os comandos desse tick (Command, P4 pp.3–7; [`keyboard.md`](../core/keyboard.md)), o `CommandSender` faz o datagrama, e a porta manda-o.
- **`... or self._alive`.** O `CommandSender` devolve bytes vazios quando não há nada para dizer: o jogador ainda não carregou em nada. Bytes vazios contam como falso, como a lista vazia, e `a or b` dá `a` se `a` contar como verdadeiro, e `b` se não. O convidado manda, por isso, o número da partida sozinho. Sem isto, um jogador que ficasse 3 s parado no início parecia ao anfitrião um PC que saiu. O anfitrião lê o datagrama sem comandos e não faz nada com ele ([`remote_commands.md`](remote_commands.md)), mas o relógio do silêncio fica a zero.
- `extend` junta à lista do frame os estados que o momento desenhado passou neste tick. O buffer reutiliza a lista dele no tick seguinte, por isso copia-se para a nossa.
- No fim, `frame` dá os dois estados e o `alpha` para o desenho, com o `alpha` do relógio. Antes do primeiro estado, dá `None`, e fica o estado inicial. Num frame sem ticks (o ecrã a 120 FPS, com o jogo a 60), o `alpha` anda na mesma, e o desenho também.

## Limites conhecidos

- **Quem as usa.** O `match_in_room` de [`matches.md`](../matches.md) faz um `HostMatch` ou um `GuestMatch`, conforme o PC criou a sala ou entrou nela, e o `RoomMatchScreen` de [`room_match.md`](../screens/room_match.md) corre-o e desenha-o (ADR 0032). Os testes deste ficheiro jogam as duas pontas uma contra a outra, sem socket (`tests/test_remote_match.py`); os de `tests/test_app.py` jogam dois PCs inteiros, do lobby ao fim.
- **Um PC parado mais de 3 s** (a janela a ser arrastada no Windows, que para o loop) deixa de mandar, e o outro conta-o como queda. No ensaio de 7 dez, as partidas e as revanches dos passos 3.1 a 3.3 acabaram nos dois PCs; do passo 4 em diante não ficou registo no PC 1 (#23).
- **O convidado vê o seu taco atrasado:** a ida dos comandos, o tick do anfitrião, a volta do estado e os 3 ticks do buffer (ADR 0026 e 0027). Sem previsão no cliente; no ensaio de 7 dez jogou-se até ao fim, mas o atraso não se mediu ponto a ponto (#23).
- **Testado no PC com uma porta de mentira.** As perdas e as trocas dos testes são regulares (um em três, aos pares); a rede real perde aos bocados. No ensaio de 7 dez, no hotspot, não houve paragens à vista; os contadores ficaram no registo do PC 2 (#23).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| UDP sem ligação («Stateless») | P8 p.11 | o silêncio é o único sinal de que o outro saiu |
| Autoridade do servidor: o cliente propõe, o servidor decide e publica | P8 Expanded p.30 | `HostMatch` corre o jogo; `GuestMatch` manda comandos e desenha |
| Tick de simulação e ritmo dos estados | P8 Expanded p.31 | um estado por tick, 60 por segundo |
| Ler a rede com um orçamento fixo, depois avançar o tick | P8 Expanded p.28 | a ordem do `advance` |
| O silêncio tem várias causas; o timeout é uma decisão de política | P8 Expanded p.43 | `PEER_SILENCE_NS` e `PeerSilence` |
| Command: o jogador da rede como mais um controlador | P4 pp.3–7 | o `NetworkController` no lugar 1 |
| Game Loop | P4 p.24 | o `GameLoop` dentro do `HostMatch` |
| Double Buffer: desenhar entre dois estados acabados | P4 p.23 | `previous`, `current` e `alpha` |
| Event Queue | P4 pp.34–35 | os datagramas vão para as filas e saem no tick |

Fora dos slides: a composição em vez de herança, a segregação de interfaces (`MatchPort`), o datagrama só com o número da partida para o anfitrião não confundir silêncio com um jogador parado, e o passo fixo sem simulação no convidado.

## O que dizer na defesa

- **As duas pontas:** "O anfitrião é a autoridade, como na P8 Expanded p.30: corre o jogo com o jogador do outro PC como mais um controlador, o padrão Command, e manda um estado por tick. O convidado só manda comandos e desenha os estados que chegam, três ticks atrás."
- **Composição:** "O `HostMatch` tem um `GameLoop` dentro, não é um. O loop contra a IA fica igual, e a rede é só ler antes e mandar depois."
- **A queda:** "O UDP não avisa quando o outro sai. Contamos o silêncio: 3 s sem datagramas é queda, e a P8 Expanded p.43 diz que esse prazo é uma decisão de política. Para um jogador parado não parecer uma queda, o convidado manda o número da partida em todos os ticks."

## Perguntas que o docente pode fazer

1. **Porque é que o anfitrião corre o jogo e o convidado não?** Para haver uma só versão da verdade (ADR 0026). Se os dois simulassem, a física tinha de dar o mesmo resultado bit a bit nos dois PCs. Com um só a decidir, o outro desenha o que recebe.
2. **Como é que o comando do convidado entra no jogo do anfitrião?** Pelo `NetworkController`, que está no lugar 1 do `GameLoop`, onde contra a IA está a `HockeyAI`. O loop pede-lhe comandos como pede ao teclado. É o padrão Command (P4 pp.3–7).
3. **Porque não usaram herança, um `NetworkGameLoop` que estende o `GameLoop`?** Porque a rede não muda o que o loop faz num tick; só acrescenta o que acontece antes e depois. Com composição, o loop fica igual e com os mesmos testes, e o `HostMatch` só tem a parte da rede.
4. **Como sabem que o outro PC saiu?** Pelo silêncio. Os dois mandam um datagrama por tick; 3 s sem nenhum é queda. O UDP não tem ligação (P8 p.11), por isso não há um aviso de fim como no TCP. O silêncio também se pode fingir: um PC da rede que mande sem parar para a nossa porta gasta as 30 leituras de cada frame, e os datagramas do outro jogador ficam por ler na fila do sistema. Ao fim de 3 s, a partida dá a ligação por caída. Para o evitar era preciso autenticar e limitar cada remetente, que não está nos slides ([`datagrams.md`](datagrams.md), Limites conhecidos).
5. **E se o jogador do convidado não carregar em nada?** O convidado manda na mesma o número da partida, 1 byte, em cada tick. O anfitrião não tira comandos dele, mas sabe que o PC está lá.
6. **E se este PC parar 5 s, a arrastar a janela? Conta como silêncio do outro?** Não. Lê-se a porta antes de contar: o que o outro mandou nesses 5 s está no buffer do sistema e chega nesse frame. Só conta um frame em que não chegou nada.
7. **Porque é que a partida continua depois de alguém ganhar?** Para o fim chegar ao convidado mesmo que o primeiro estado com o resultado se perca: o seguinte leva-o outra vez.
8. **Porque mandam um estado em cada tick, se a P8 Expanded p.31 diz que se pode mandar menos?** Um estado do hóquei tem 52 bytes, cerca de 4,8 kB/s a 60 por segundo (contas). Mandar todos simplifica o buffer do convidado e tapa as perdas mais depressa.
9. **O que é que o convidado desenha antes de chegar o primeiro estado?** O estado do tick 0, que é igual nos dois PCs. O ecrã nunca fica sem nada para desenhar.
- **O que é o `codec` das duas partidas?** O que escreve e lê os estados nos datagramas (#32; [`remote_state.md`](remote_state.md)). Sem ele, o estado vai inteiro, como no hóquei. A Pinta dá um `PaintCodec` a cada lado, porque o do anfitrião se lembra do que mandou e o do convidado do chão que leu.
