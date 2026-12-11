# `party/net/remote_state.py`

**Em resumo:** em rede, o jogo corre no anfitrião, e o outro PC (o convidado) só desenha o que recebe. Este ficheiro leva o estado de cada tick do anfitrião até ao convidado, em pacotes UDP que se podem perder, repetir ou trocar de ordem. O convidado desenha o jogo com 50 ms de atraso, e é esse atraso que deixa um pacote perdido passar sem se notar.

## A ideia, sem código

Pensa num vídeo em direto na internet. O leitor não mostra cada imagem no instante em que ela chega: guarda uma reserva e mostra-as um bocadinho atrasadas. Se a rede engasgar, a reserva cobre o buraco e o vídeo não para. Se a reserva acabar, a imagem fica parada; quando a rede volta, o leitor segue do ponto em que devia estar, e o que chegou tarde já não se mostra.

Aqui é igual, em ponto pequeno. Cada estado é uma fotografia de um tick do jogo, com o seu número. A reserva são 3 ticks, 50 ms. O momento que se desenha anda um tick por tick, ao ritmo do relógio do convidado. Um estado perdido não se nota, porque o desenho passa do estado anterior para o seguinte por cima do buraco. De meio em meio segundo, o convidado confere se a reserva continua nos 3 ticks e acerta-a. Se um dos PCs parar, recomeça a partir do estado mais recente e espera pelo seguinte antes de voltar a andar. As fotografias vão por UDP (P8 p.11), cada uma com o número da partida à frente, como os comandos. A decisão está no ADR 0027.

## O código, bloco a bloco

### Importações e constantes

**Problema:** o convidado tem de saber ler qualquer estado, guardar os que chegam por ordem, e saber quanto atraso aceita e quando o acerta.

```python
import queue
from collections import deque
from collections.abc import Sequence
from typing import Any, Protocol

from party.core.loop import MAX_FRAME_NS, TICK_NS, TICK_RATE
from party.core.state import NO_TICK, State
from party.net.match import MATCH_HEADER, match_header

PLAYOUT_DELAY_TICKS: int = 3  # drawn 3 ticks (50 ms) behind the newest state: 2 lost in a row cost nothing (ADR 0027)
CHECK_SAMPLES: int = 30  # ticks with a state between two checks of the delay: half a second
JUMP_LAG_TICKS: int = PLAYOUT_DELAY_TICKS + MAX_FRAME_NS // TICK_NS  # more than the longest frame's ticks explain
MAX_READ_PER_TICK: int = 2 * JUMP_LAG_TICKS  # more come only after a stop, and the start over keeps the newest
OPENING_TICKS: int = TICK_RATE  # the first second after the first states, where a slow start holds (ADR 0027)
```

- `queue` e `deque` são as mesmas filas dos comandos, explicadas no [`remote_commands.md`](remote_commands.md). Não vêm dos slides.
- `Protocol` é um contrato sem herança ([bases: Protocol](../../../bases.md#protocol-contrato-sem-herança)): são o `PlayoutCounts` e o `StateCodec`, mais abaixo.
- `TICK_NS`, `MAX_FRAME_NS` e `TICK_RATE` vêm do loop ([explicação](../core/loop.md)). Um tick dura 16,7 ms, há 60 ticks por segundo, e depois de um frame lento o loop corre no máximo 250 ms de ticks seguidos, ou seja 15 ticks.
- Do `State` vem o `unpack`, que transforma bytes num estado ([explicação](../core/state.md)). Nenhum contrato muda: o estado viaja tal como o `pack` o escreve.
- `MATCH_HEADER` e `match_header` são o número da partida, o mesmo dos comandos ([explicação](match.md)).
- **Playout** é o momento do jogo que se está a desenhar. A palavra vem do vídeo e do som pela rede, não dos slides. `PLAYOUT_DELAY_TICKS` diz quantos ticks atrás do estado mais recente se desenha: 3 ticks são 50 ms.
- Porquê 3: Fiedler mostra que a reserva deve aguentar dois pacotes perdidos seguidos ("Snapshot Interpolation", nas fontes do ADR 0027). Com 3 ticks, perder 2 estados seguidos não custa nada; perder 3 para a imagem um tick. Fiedler junta ainda 1 a 2 frames de folga para o jitter, que é a variação do tempo que cada pacote demora. Essa folga ficou de fora, e no ensaio de 7 dez não fez falta: a imagem não parou à vista (#23).
- O preço: o convidado não prevê o próprio movimento (ADR 0026), por isso cada tick de reserva é mais 16,7 ms entre carregar na tecla e ver o taco mexer. É por isso que o estado vai em todos os ticks, a 60 por segundo, e não a 30: os mesmos 3 intervalos são 50 ms em vez de 100.
- `CHECK_SAMPLES` diz de quantos em quantos ticks com estado o convidado confere a reserva. 30 é meio segundo: chega para um estado atrasado, sozinho, não mudar nada, e é pouco para um desvio durar. Explica-se no `_check`.
- `JUMP_LAG_TICKS` são 3 + 15 = 18 ticks, 300 ms. Um frame lento traz até 15 estados de uma vez, e isso é normal. Mais longe do que isso, só se um dos PCs parou, e o convidado recomeça (`_start_over`). A conta usa as constantes do loop, por isso acompanha-o se ele mudar.
- `MAX_READ_PER_TICK` são 2 × 18 = 36: o máximo de datagramas que um `advance` lê. Explica-se no `advance`.
- `OPENING_TICKS` é o primeiro segundo da partida, contado a partir dos primeiros estados: `TICK_RATE`, 60 ticks. As paragens que começam nele contam à parte (`PlayoutCounts`, a seguir). Como vem do `TICK_RATE`, continua a ser um segundo se o loop mudar de ritmo.
- As cinco são constantes com nome, para se afinarem num sítio só. O ensaio de 7 dez não pediu mudanças (#23).

### `PlayoutCounts`: o que o modo de debug lê

**Problema:** no ensaio em dois PCs (#23), quem jogava no convidado tinha de ver quantas vezes a imagem parou, esperou ou saltou. O ecrã tinha de ler esses números sem os poder mudar e sem conhecer o resto do `RemoteStates`.

```python
class PlayoutCounts(Protocol):
    """What the guest's debug view reads of its playout, and never writes: how many times the
    picture held, waited and skipped, how many states came late, and, apart, the holds that began
    in the first second after the first states and the ticks the picture stood on them."""

    @property
    def holds(self) -> int: ...

    @property
    def waits(self) -> int: ...

    @property
    def skips(self) -> int: ...

    @property
    def late(self) -> int: ...

    @property
    def opening_holds(self) -> int: ...

    @property
    def opening_held_ticks(self) -> int: ...
```

- **O que é.** Um contrato só de leitura, com seis números. Quem o cumpre é o `RemoteStates`, que tem esses seis atributos. O `GuestMatch` entrega-o ao ecrã pela propriedade `counters` ([`remote_match.md`](remote_match.md)), e o painel do F3 desenha-o ([`room_match.md`](../screens/room_match.md)).
- **Só de leitura para o verificador de tipos.** Cada número é uma propriedade sem setter ([bases: property](../../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)). Quem tem um `PlayoutCounts` pode ler `counts.holds`, mas o Pyright recusa `counts.holds = 0`. O Python, a correr, não: o objeto que chega é o `RemoteStates`, com atributos normais, e a escrita passava. O `RemoteStates` cumpre o contrato sem mudar nada nele, porque um atributo normal lê-se como uma propriedade.
- **Porquê um contrato, e não o `RemoteStates` direto.** A P3 p.9 define assim o acoplamento *stamp*: "one module uses only a part of the other module's state", um módulo usa só uma parte do estado do outro. Sem o contrato, era o caso: o ecrã recebia a classe inteira, com a fila, a reserva e o `advance`, para ler seis números, e podia chamar o `advance` ou zerar um contador sem o verificador se queixar.
- **Com o contrato, o stamp fica reduzido no tipo, e não eliminado.** O ecrã vê só os seis números que lê, mais perto do acoplamento de dados da mesma página (data coupling: passar dados sem conhecer a estrutura de dentro). Mas, em execução, o objeto é o mesmo `RemoteStates`.
- Dar a cada leitor só o que ele usa é a segregação de interfaces, o I de SOLID (fora dos slides), como o `MatchPort` da partida ([`remote_match.md`](remote_match.md)).
- **Os quatro da partida inteira** (`holds`, `waits`, `skips`, `late`) explicam-se no `RemoteStates`, a seguir: paragens, esperas, saltos e estados atrasados.
- **Os dois do primeiro segundo** contam à parte as paragens que começaram no primeiro segundo depois dos primeiros estados (`opening_holds`) e os ticks que a imagem esteve parada nelas (`opening_held_ticks`; 60 ticks são 1 s). Porquê à parte: no arranque, a janela da verificação começa no recomeço dos primeiros estados, e se a rede ficar 3 a 21 ticks mais lenta logo aí, a imagem para 0,55 a 1,15 s até a verificação esperar (Limites conhecidos). O ADR 0027 aceitou esse preço e deixou ao ensaio da #23 contar estas paragens. Contadas à parte, não se confundem com as do resto da partida.
- No ensaio de 7 dez, estes números leram-se no F3 do PC 2 (passo 3.4 do roteiro, na #23). O registo do PC 1 diz só isso: os números ficaram no registo do PC 2 e ainda não estão na #23.
- **Ficaram depois do ensaio.** A #152 tirava-os, por serem diagnóstico sem tópico novo (ADR 0062). O grupo largou esse corte a 11 dez, com o código já fechado: apagava código de rede que funciona e tem testes, sem ocasião para o voltar a ensaiar nos dois PCs (ADR 0064).

### `StateCodec` e `PackCodec`: como um estado vira bytes, e de volta

**Problema:** o hóquei e a petanca mandam o estado inteiro em cada datagrama, mas a Pinta, com 1200 casas de chão, manda só as casas que mudaram (#32). A rede tem de servir os dois sem saber de que minijogo é.

```python
class StateCodec[S: State[Any]](Protocol):
    def encode(self, state: S) -> bytes: ...

    def decode(self, payload: bytes) -> S:
        """The state back, or ValueError if the payload is not one."""
        ...


class PackCodec[S: State[Any]]:
    __slots__ = ("_state_type",)

    def __init__(self, state_type: type[S]) -> None:
        self._state_type: type[S] = state_type

    def encode(self, state: S) -> bytes:
        return state.pack()

    def decode(self, payload: bytes) -> S:
        return self._state_type.unpack(payload)
```

- **Um codec** (de *codificador/descodificador*) diz como um estado vira o conteúdo de um datagrama (`encode`) e como volta (`decode`). É um `Protocol`: qualquer objeto com estes dois métodos serve ([bases: Protocol](../../../bases.md#protocol-contrato-sem-herança)).
- **Pode lembrar-se do que mandou ou leu.** O da Pinta lembra-se, por isso cada lado de uma partida precisa do seu ([`codec.md`](../minigames/paint/codec.md); ADR 0048).
- **`PackCodec`** é o de antes: o estado inteiro, como o `pack` o escreve (P8 p.20). É o que o hóquei e a petanca usam, e o que se usa quando ninguém dá outro.

### `StateSender`: o lado do anfitrião

**Problema:** o anfitrião tem de mandar cada estado novo num pacote que o convidado reconheça como desta partida.

```python
class StateSender:
    __slots__ = ("_header", "_codec")

    def __init__(self, match_number: int, codec: StateCodec[Any] | None = None) -> None:
        self._header: bytes = match_header(match_number)
        self._codec: StateCodec[Any] | None = codec

    def datagram(self, state: State[Any]) -> bytes:
        codec = self._codec
        return self._header + (state.pack() if codec is None else codec.encode(state))
```

- O datagrama é o número da partida (1 byte) seguido do estado em binário: o `pack`, o protocolo binário da P8 p.20, ou o que o codec escrever. No hóquei são 52 bytes; na Pinta, 300 em média ([`p08_rede.md`](../../../p08_rede.md)).
- **Sem codec, o estado vai inteiro**, como antes: os testes e o hóquei não mudaram.
- Juntar os bytes com `+` cria um objeto novo em cada tick. As regras do projeto pedem que não se criem objetos a cada tick nos caminhos quentes, mas aqui custa 0,3 µs, de um tick de 16,7 ms, e evitá-lo complicava o código sem ganho que se meça (números no [`p08_rede.md`](../../../p08_rede.md)).
- O número da partida passa para bytes uma vez, ao criar o objeto. Um número que não cabe num byte dá `ValueError` logo aí.
- Ao contrário dos comandos, **nada se repete**. Um comando de um só toque, como um `Release`, tem de contar exatamente uma vez, e por isso repete-se durante um segundo. Um estado diz tudo o que o jogo é naquele tick: o estado seguinte substitui-o por inteiro. Se um se perder, o convidado passa do anterior para o seguinte.
- `State[Any]` aceita o estado de qualquer minijogo. `Any` quer dizer "qualquer tipo de eventos" ([bases: Genéricos](../../../bases.md#genéricos)).
- `__slots__` fixa os atributos do objeto, como no `remote_commands.py`.

### `RemoteStates`: o lado do convidado

**Problema:** o convidado tem de guardar os estados que chegam, por ordem de tick, lembrar-se de onde vai o desenho e contar o que corre mal, para o ensaio da #23 o medir.

```python
class RemoteStates[S: State[Any]]:
    """Guest side: the host's states, drawn `PLAYOUT_DELAY_TICKS` behind the newest one, so the
    next state is usually here before it is needed, and two lost in a row cost nothing. The drawn
    moment moves one tick per tick, on this PC's clock; with no newer state, the newest stays on
    screen, never extrapolated. Every `CHECK_SAMPLES` ticks with a state, it checks how far ahead
    of the drawn moment the states came: all further than the delay, it skips the extra; all
    nearer, it waits. When one of the two PCs stood still, it starts over from the newest state,
    and the drawn moment stands still for the rest of that frame. UDP loses, repeats and reorders
    datagrams (P8 p.11); each state carries its tick, so the buffer keeps them in tick order, each
    once. The match reads the room's port once per frame and only queues each datagram; `advance`
    takes them in the tick (Event Queue, P4 pp.34-35). It all runs in the game loop's thread (ADR
    0031), so nothing needs a lock. A new match needs a new object and a new match number. The
    counters are what the guest's debug view shows (`PlayoutCounts`); the holds of the first
    second count apart too, since a slow start holds there until a check mends the delay."""

    __slots__ = (
        "_codec", "_header", "_inbox", "_buffer", "_passed", "_started", "_playout", "_handed",
        "_rate", "_waits_left", "_standing", "_starving", "_samples", "_least", "_most", "_seen",
        "_resume", "_since_start", "_opening_hold", "other_match", "dropped", "late", "holds", "waits", "skips",
        "opening_holds", "opening_held_ticks",
    )

    def __init__(self, state_type: type[S], match_number: int, codec: StateCodec[S] | None = None) -> None:
        """`codec` reads each state; with none, the whole state, as `state_type.unpack` reads it."""
        self._codec: StateCodec[S] = PackCodec(state_type) if codec is None else codec
        self._header: bytes = match_header(match_number)
        self._inbox: queue.SimpleQueue[bytes] = queue.SimpleQueue()
        self._buffer: deque[S] = deque()  # in tick order: the one at or before the drawn moment, then those ahead
        self._passed: list[S] = []  # reused by every advance
        self._started: bool = False  # the first states set the drawn moment
        self._playout: int = 0  # the tick drawn at alpha 0
        self._handed: int = NO_TICK  # advance passed the states up to this tick, or skipped them
        self._rate: int = 1  # ticks the drawn moment moves in this tick: 1, or 0 while it waits or stands still
        self._waits_left: int = 0  # ticks still to wait, to give the delay back
        self._standing: bool = False  # started over in this frame: the drawn moment stands still until the next
        self._starving: bool = False  # no state ahead of the drawn moment
        self._samples: int = 0  # ticks with a state since the last check
        self._least: int = 0  # the least ticks ahead of the drawn moment that a state came, since the last check
        self._most: int = 0  # and the most
        self._seen: int = NO_TICK  # the newest tick of a state that came, kept or late
        self._resume: S | None = None  # in this tick, the newest late state, if it is newer than all kept
        self._since_start: int = 0  # ticks since the first states, up to OPENING_TICKS; a later start over leaves it
        self._opening_hold: bool = False  # the last hold began in the first OPENING_TICKS ticks
        self.other_match: int = 0  # datagrams from another match, normal for a moment around a rematch
        self.dropped: int = 0  # datagrams thrown away because something in them was invalid
        self.late: int = 0  # states that came after their tick was drawn, or twice
        self.holds: int = 0  # times the picture stopped on the newest state, with no newer one
        self.waits: int = 0  # times the drawn moment waited, because the states came later than before
        self.skips: int = 0  # times it skipped: the states came earlier, or one of the PCs stood still
        self.opening_holds: int = 0  # holds that began in the first OPENING_TICKS ticks after the first states
        self.opening_held_ticks: int = 0  # ticks the picture stood on those holds, each to its end
```

- `RemoteStates[S: State[Any]]` é uma classe genérica, como o `GameLoop` ([explicação](../core/loop.md), [bases: Genéricos](../../../bases.md#genéricos)). `S` é o tipo de estado do minijogo, por exemplo `HockeyState`. A mesma classe serve os três minijogos, e o verificador de tipos sabe que o `frame` do hóquei devolve estados do hóquei.
- `state_type` é a própria classe do estado, e não um estado. Sem `codec`, o convidado faz com ela um `PackCodec`, que chama, por exemplo, `HockeyState.unpack` e lê o estado inteiro.
- `codec` é o leitor do minijogo cujo estado não viaja inteiro, como o `PaintCodec` da Pinta (ADR 0048). O que fica em uso, um ou outro, guarda-se em `_codec`.
- `_inbox` é a fila onde a partida mete os datagramas que leu da porta, como no anfitrião ([explicação](remote_match.md)). É o padrão Event Queue (P4 pp.34–35): quem recebe mete e volta, e o tick tira mais tarde.
- `_buffer` é a reserva: os estados por ordem de tick. O primeiro é o que está no momento do desenho ou logo antes; os outros estão à frente. Um `deque` tira do princípio sem custo.
- `_passed` é a lista dos estados que o desenho passou num tick. É sempre a mesma lista, para não criar uma por tick.
- `_started` diz se os primeiros estados já chegaram. Antes disso não há momento a desenhar.
- `_playout` é o tick que se desenha com `alpha` 0.
- `_handed` é o tick até onde o `advance` já devolveu os estados, para os eventos. Garante que nenhum estado é devolvido duas vezes, mesmo quando o desenho recomeça mais atrás (explica-se no `_start_over`). Começa em `NO_TICK`, o "ainda nenhum" que vem do `state.py` ([explicação](../core/state.md)): como os ticks começam no 0, o primeiro estado já fica depois dele. O `_seen` começa no mesmo valor, pela mesma razão.
- `_rate` é quanto o momento desenhado anda neste tick: 1, ou 0 enquanto espera ou no resto do frame de um recomeço. `_waits_left` são os ticks que ainda falta esperar.
- `_standing` diz que o convidado recomeçou neste frame. Até ao frame seguinte, o desenho não anda (explica-se no `begin_frame` e no `_start_over`).
- `_starving` diz se não há nenhum estado à frente do momento desenhado, ou seja, se a imagem está parada. Serve para contar cada paragem uma vez.
- `_samples`, `_least` e `_most` são a janela da verificação: quantos ticks com estado houve desde a última, e a menor e a maior distância a que os estados chegaram à frente do momento desenhado.
- `_seen` é o tick mais novo que chegou desta partida, guardado ou atrasado. Diz há quanto tempo não chega nada novo, para se saber se o anfitrião parou (explica-se no `advance`).
- `_resume` guarda, durante um tick, o estado atrasado mais novo, se for mais novo do que todos os guardados. Se o anfitrião parou, é dele que o convidado recomeça (explica-se no `advance` e no `_take`).
- **O relógio do primeiro segundo** (#146). `_since_start` conta os ticks desde os primeiros estados, até `OPENING_TICKS` (60), e aí fica. Só o recomeço dos primeiros estados o põe a contar: um recomeço mais tarde, depois de um dos PCs parar, não o volta a zero, porque o que se mede é o arranque da partida. `_opening_hold` lembra se a paragem mais recente começou dentro desse segundo (explica-se no `advance`).
- Os contadores são públicos, como no `NetworkController`. Seis são da partida inteira: `other_match` (outra partida), `dropped` (lixo), `late` (atrasados ou repetidos), `holds` (vezes que a imagem parou), `waits` (esperas) e `skips` (saltos e recomeços). Dois são do primeiro segundo: `opening_holds` (paragens que começaram nele) e `opening_held_ticks` (os ticks que a imagem esteve parada nessas paragens, cada uma até ao fim).
- O F3 do convidado mostra seis deles, os do `PlayoutCounts`: todos menos o `other_match` e o `dropped`. No ensaio de 7 dez leram-se no PC 2, e os números ficaram no registo dele (#23).

### `receive`, `begin_frame` e `advance`: quem mete, onde começa o frame e quem tira

**Problema:** em cada tick, o convidado tem de andar com o desenho, tirar da fila o que chegou e ver se a reserva precisa de acerto, sem nunca devolver um estado duas vezes. E tem de saber que ticks são do mesmo frame, porque os ticks em atraso de um frame lento correm todos no mesmo instante.

```python
    def receive(self, datagram: bytes) -> None:
        """Queue one datagram, read from the room's port; the next advance takes it."""
        self._inbox.put(datagram)

    def begin_frame(self) -> None:
        """Once per frame, before its ticks, even with none. After a slow frame, the fixed step runs
        the ticks it owes in a row, at once (the accumulator, not in the slides: Nystrom, "Game
        Loop", and Fiedler, "Fix Your Timestep!"), so those after a start over bring no time: the
        drawn moment stands still in them, and moves on from the next frame, a newer state or not."""
        if self._standing:
            self._standing = False
            self._rate = 1

    def advance(self) -> Sequence[S]:
        """Once per tick, in the frame `begin_frame` began: move the drawn moment on, take the
        datagrams queued before this call, and mend the delay when the states say so. Returns the
        states the drawn moment passed, oldest first, each once, for their events. When it starts
        over, it passes none of those it skips, as they are too old to play. After this PC stood
        still, it reads only the newest MAX_READ_PER_TICK datagrams. The list is reused on the next
        advance: copy it to keep it."""
        passed = self._passed
        passed.clear()
        if self._started:
            self._playout += self._rate
            if self._since_start < OPENING_TICKS:
                self._since_start += 1
        overdue = self._playout - self._seen - 1  # ticks since the state after the newest that came was due
        queued = self._inbox.qsize()  # only this thread takes, so they are all still there
        for _ in range(queued - MAX_READ_PER_TICK):  # after a stop: the start over would skip them anyway
            self._inbox.get_nowait()
        nearest: int | None = None  # the least ticks ahead among the states that came this tick
        for _ in range(min(queued, MAX_READ_PER_TICK)):
            ahead = self._take(self._inbox.get_nowait())
            if ahead is not None and (nearest is None or ahead < nearest):
                nearest = ahead
        buffer = self._buffer
        resume = self._resume
        self._resume = None
        # the host stood still: a late state newer than all came, nothing newer did, and before this tick nothing had
        # come for longer than a slow frame explains. An old straggler does not count, nor late states that keep coming
        host_stood_still = False
        if resume is not None:
            if resume.tick > buffer[-1].tick and overdue > JUMP_LAG_TICKS:
                buffer.append(resume)
                host_stood_still = True
            else:
                self.late += 1  # it does not start over from it, so it was only late
        if not buffer:
            return passed
        newest = buffer[-1].tick
        this_pc_stood_still = newest - self._playout > JUMP_LAG_TICKS  # what came meanwhile is too old to play
        if not self._started or host_stood_still or this_pc_stood_still:
            self._start_over(newest)
        if self._standing:  # it started over in this frame: its other ticks bring no time
            return passed
        if nearest is not None:
            self._check(nearest)
        if self._waits_left:
            self._waits_left -= 1
            self._rate = 0
        else:
            self._rate = 1
        starving = newest <= self._playout
        if starving and not self._starving:
            self.holds += 1
            self._opening_hold = self._since_start < OPENING_TICKS
            if self._opening_hold:
                self.opening_holds += 1
        if starving and self._opening_hold:
            self.opening_held_ticks += 1
        self._starving = starving
        for state in buffer:
            if state.tick > self._playout:
                break
            if state.tick > self._handed:
                passed.append(state)
        if passed:
            self._handed = passed[-1].tick
        self._prune()
        return passed
```

- O `receive` e o ciclo do `qsize` são os mesmos do `NetworkController` ([explicação](remote_commands.md)): a partida mete, o tick tira, tudo na thread do loop, e por isso não é preciso lock.
- **O `begin_frame` diz onde começa cada frame.** O `GuestMatch` chama-o uma vez por frame, antes dos ticks, mesmo num frame sem nenhum ([explicação](remote_match.md)). Depois de um frame lento, o passo fixo corre de seguida os ticks em atraso, até 15, quase no mesmo instante. É o acumulador, que não está nos slides: a P4 p.24 só mostra o ciclo ler o input, atualizar e desenhar, e a técnica vem de Nystrom, "Game Loop", secção "Play catch up", e de Fiedler, "Fix Your Timestep!" ([explicação](../core/loop.md)). Esses ticks não trazem tempo. Por isso, a seguir a um recomeço, o desenho fica parado no resto desse frame e volta a andar no frame seguinte, chegue ou não um estado novo (a razão está no `_start_over`).
- Além de desligar o `_standing`, põe `_rate` a 1. Assim, o primeiro tick do frame seguinte já anda um tick. E num frame sem tick, a 120 frames por segundo, o `alpha` volta logo a mexer no desenho.
- Um tick é um `advance`. Um frame é um `begin_frame` e os `advance` que vêm a seguir. Um `advance` sem `begin_frame` antes é mais um tick do mesmo frame.
- **Porquê um método à parte, e a alternativa.** O `advance` podia receber um booleano, `advance(first_in_frame)`, que o `GuestMatch` punha a verdadeiro no primeiro tick de cada frame. Era **control coupling** (acoplamento de controlo, P3 p.9): quem chama passa uma flag que decide o que o outro faz por dentro. E num frame sem ticks não havia `advance` para levar a flag, por isso o `alpha` ficava parado até ao primeiro frame com tick. Ficou de lado.
- **O preço do `begin_frame`** é a ordem das chamadas: tem de vir antes dos ticks de cada frame, e esquecê-lo deixa o desenho parado depois do primeiro recomeço, só aos saltos de novos recomeços. Chama-se a isto acoplamento temporal, e não está na lista da P3 p.9: o contrato está na ordem das chamadas, e a assinatura não o mostra. Fica contido num sítio só, o `GuestMatch.advance`, e os testes de integração falham se a chamada sair de lá ou mudar de lugar (`tests/test_remote_match.py`).
- **Uma paragem longa não pesa num tick.** O limite foi medido com uma pausa, quando ainda se previa pausa em rede. Em pausa, ninguém chamava o `advance`, e a fila juntava 60 datagramas por segundo. O primeiro `advance` a seguir lia-os todos: medido, 11,4 ms depois de 60 s de pausa, mais de meio frame. Agora tira os mais velhos sem os ler e lê só os 36 mais novos (`MAX_READ_PER_TICK`), e custa 0,2 ms. Não se perde nada: com tantos na fila, o mais novo está muito à frente do momento desenhado, e o convidado recomeça a partir dele, que é dos que se leem. Os velhos seriam saltados na mesma. São 36, o dobro do limite do salto, porque um salto já acontece com 17 estados de uma vez, e a folga cobre repetidos e lixo na fila.
- **Hoje, sem pausa em rede (ADR 0031)**, a fila só passa dos 36 depois de uma janela presa no convidado. A porta lê no máximo 30 datagramas por frame ([explicação](datagrams.md)), mas o desenho corre a 120 frames por segundo sem vsync, ou ao ritmo do ecrã com ele (240 num ecrã de 240 Hz; ADR 0059), e um frame mais curto do que um tick pode não correr nenhum `advance`: dois frames seguidos podem meter 60 na fila antes do tick seguinte. Os dois limites somam-se: o da porta protege o frame, este protege o tick.
- **O recomeço depois de uma janela presa no convidado não é um só.** Enquanto a janela esteve presa, os estados juntaram-se no buffer do sistema, e a porta entrega-os aos 30 por frame, os mais velhos primeiro. O mais novo que este `advance` vê ainda é antigo. No frame seguinte chegam 30 mais recentes, o mais novo fica outra vez muito à frente, e o convidado recomeça outra vez. Recomeça assim uma vez por frame, até o buffer esvaziar e chegar o mais recente. Ficou assim. O roteiro do ensaio de 7 dez tinha um passo para este caso (o 4.1, com a janela do convidado presa 1 e 2 s), mas do passo 4 em diante não ficou registo no PC 1, e na #23 não há registo deste passo.
- **Primeiro anda, depois olha.** O momento desenhado anda `_rate` ticks, quase sempre 1, antes de ver o que chegou. Anda ao ritmo do relógio do convidado, chegue ou não alguma coisa. É isto que deixa um estado perdido passar sem se notar: o desenho continua, e o estado seguinte já está na reserva. As exceções são as esperas do `_check` e o resto do frame de um recomeço, em que `_rate` é 0.
- **O relógio do primeiro segundo anda com os ticks, não com o desenho.** Depois dos primeiros estados, cada `advance` soma 1 ao `_since_start`, até 60, e aí para de contar. Conta ticks, e não o `_playout`: numa espera, o desenho fica parado, mas o segundo continua a passar.
- `overdue` são os ticks que já passaram desde a hora em que devia ter chegado o estado a seguir ao mais novo que chegou (`_seen`). Mede-se antes de ler a fila deste tick. Com tudo a tempo vale -3: o estado seguinte ainda só faz falta daqui a 3 ticks. Serve para saber se o anfitrião parou.
- `nearest` é a menor distância a que chegou um estado neste tick, à frente do momento desenhado. Quando tudo chega a horas, vale 3. É a amostra que o `_check` usa para acertar a reserva.
- Porquê a menor, quando chegam vários de uma vez? Depois de um frame lento, o loop corre vários ticks seguidos, e o primeiro `advance` apanha os estados de todos eles. O mais antigo chegou no tick que este `advance` representa; o mais recente chegou agora. Medida pelo mais recente, a reserva parecia maior do que é, e o desenho saltava sem razão.
- `resume` é o estado que o `_take` pôs de lado: o atrasado mais novo deste tick, mais novo do que todos os guardados. O anfitrião parou se, além disso, não chegou neste tick nenhum estado mais novo e, antes dele, não chegava nada novo há mais de 18 ticks depois da hora (`overdue`). Então o estado entra na reserva, e o convidado recomeça a partir dele. Senão, era só um atrasado, e conta como `late`.
- **Porque recomeça a partir do mais novo.** Quando o anfitrião volta de uma janela presa, o loop dele corre de seguida os ticks em atraso, até 15, e manda um estado por cada um. Chegam todos atrasados, no mesmo tick do convidado. A versão anterior recomeçava a partir do mais novo dos que vinham mais de 18 ticks atrasados: com o anfitrião parado 30 ticks, que volta com o 20 ao 34, recomeçava do 28 e desenhava o 25, 6 ticks mais atrás do que precisava. Agora recomeça do 34 e desenha o 31 (teste `test_after_the_host_stood_still_it_starts_over_from_the_newest_of_its_burst`). Depois de uma pausa não há rajada, porque o loop não corre o tempo em pausa ([explicação](../core/loop.md)): os estados voltam um por tick, e o convidado recomeça a partir do primeiro, se a pausa durou 22 ticks ou mais (Limites conhecidos).
- **Porque se mede a partir do mais novo que chegou, e antes de ler a fila.** Medir pelo `nearest`, o estado mais atrasado do tick, enganava-se com uma cópia velha que a rede segurou: chegava junto com um estado só um pouco atrasado, e parecia um anfitrião parado. Em 120 corridas do teste da rede má, 9 recomeçaram assim, sem razão, e a reserva ficava maior até ao fim (teste `test_an_old_straggler_with_a_late_state_does_not_start_it_over`). Medir a partir do mais novo guardado enganava-se ao contrário: com a rede 5 ticks mais lenta, todos os estados chegam atrasados, nenhum se guarda, e o buraco parecia crescer sem fim (teste `test_a_slower_network_makes_it_wait_and_a_faster_one_skip`). O mais novo que chegou, guardado ou não, só fica parado quando nada novo chega, que é o que um anfitrião parado faz.
- O convidado recomeça (`_start_over`) em três casos: os primeiros estados; o anfitrião parou; este PC parou. Este PC parou quando o estado mais recente está mais de 18 ticks à frente do momento desenhado: o loop não correu (alt-tab, a janela arrastada), mas os estados continuaram a chegar. O que chegou entretanto já é velho para se jogar.
- No resto do frame de um recomeço, o `advance` acaba logo ali (`_standing`): não verifica a reserva, não anda e não devolve estados. O próprio tick do recomeço também acaba ali, porque o `_start_over` põe `_standing` a verdadeiro. A razão está no `_start_over`.
- No caso normal, o `_check` recebe a amostra do tick. Se ele mandar esperar, o desenho fica parado (`_rate` a 0) os ticks que faltam.
- `starving` quer dizer que não há nenhum estado à frente do momento desenhado. A imagem fica parada no mais recente, e o `holds` conta uma paragem, só quando ela começa. Não há extrapolação: o desenho nunca inventa um sítio onde o disco ainda não esteve.
- **As paragens do primeiro segundo contam também à parte.** Quando uma paragem começa, o `_opening_hold` guarda se começou antes de o `_since_start` chegar a 60, e se sim soma 1 ao `opening_holds`. Enquanto a imagem estiver parada nessa paragem, cada tick soma 1 ao `opening_held_ticks`, mesmo depois de o primeiro segundo acabar: mede-se a paragem toda, e não só a parte que cabe no segundo. Uma paragem que começa mais tarde põe o `_opening_hold` a falso, e não mexe nestes dois.
- Porque não extrapolar? Fiedler testou e mostra que falha quando há colisões: o disco seguia em frente através da parede e voltava para trás quando chegasse o estado verdadeiro. Uma paragem de um tick nota-se menos.
- `passed` são os estados por onde o desenho passou neste tick, por ordem. São para os eventos: o som do golo e dos toques, quando houver som (M4). É a mesma ideia do `frame_states` do loop ([explicação](../core/loop.md)): num tick em que o desenho salta 2 ticks para acertar a reserva, o golo de um tick do meio não se perde.
- O `_handed` diz até onde já se devolveu. Só sai um estado com tick acima dele, e por isso cada estado sai uma vez só.
- No fim, o `_prune` corta os estados que já ficaram para trás.

Um exemplo, com o atraso de 3 ticks. A coluna "Desenha" é o `_playout` depois do tick, e "À frente" é a distância do mais recente ao momento desenhado:

| Tick do convidado | Chega | Mais recente | Desenha | À frente | O que se vê |
|---|---|---|---|---|---|
| 20 | o 20 | 20 | 17 | 3 | a tempo |
| 21 | nada (perdeu-se) | 20 | 18 | 2 | normal: o 19 e o 20 estão à frente |
| 22 | nada (perdeu-se) | 20 | 19 | 1 | normal: o 20 está à frente |
| 23 | o 23 | 23 | 20 | 3 | normal; do 20 ao 23, interpola por cima do buraco |

Com 3 perdidos seguidos, no tick 23 o desenho chegava ao 20, o mais recente, e a imagem parava um tick. No tick 24 chega o 24, o desenho está no 21, e a imagem segue do 20 para o 24, sem correr para recuperar.

### `frame`: o que se desenha

**Problema:** o desenho do hóquei recebe dois estados e um `alpha`, e desenha entre eles. O convidado tem de lhe dar o mesmo, a partir da reserva.

```python
    def frame(self, alpha: float) -> tuple[S, S, float] | None:
        """Double Buffer (P4 p.23): two finished states and where to draw between them, as the
        renderer takes them, for `alpha`, the fraction of a tick the loop has left. The same state
        twice, at 0, until the drawn moment reaches the first state, and while no newer one has
        come; while it waits, or stands still in the frame of a start over, `alpha` does not move it. None
        before any state. Each call makes a tuple, against the rule of no new objects per frame:
        0.1 µs, so not worth avoiding."""
        buffer = self._buffer
        if not buffer:
            return None
        first = buffer[0]
        if len(buffer) == 1 or first.tick > self._playout:
            return first, first, 0.0
        second = buffer[1]
        drawn = self._playout + alpha * self._rate
        return first, second, (drawn - first.tick) / (second.tick - first.tick)
```

- Devolve o que o `HockeyRenderer` já recebe no jogo local: o estado anterior, o seguinte e onde desenhar entre eles. É a ideia do Double Buffer (P4 p.23): dois estados acabados e imutáveis, e o desenho só os lê ([explicação](../core/loop.md)). O desenho não muda nada para jogar em rede.
- `alpha` é a fração de tick que sobrou no acumulador do loop do convidado (`FixedStep.alpha`). O momento a desenhar (`drawn`) é `_playout + alpha`, por exemplo 20,25.
- Enquanto espera, ou no resto do frame de um recomeço, `_rate` é 0, e o `alpha` não mexe no desenho: a imagem fica no mesmo sítio durante a espera, em vez de andar dentro do tick e voltar atrás no seguinte.
- A conta da última linha diz onde fica esse momento entre os dois estados. Com o 20 e o 21, fica a 0,25 do caminho. Se o 21 se perdeu e os estados são o 20 e o 23, fica a 0,25 de 3 ticks, ou seja 0,083 do caminho: a interpolação passa por cima do buraco.
- Como o `_prune` corta a reserva, o primeiro estado é sempre o último antes do momento do desenho, e o segundo o primeiro depois. Não é preciso procurar.
- O mesmo estado duas vezes, com 0, quer dizer "imagem parada". Acontece em dois casos: até o desenho chegar ao primeiro estado, no início e depois de um recomeço, e quando não há nenhum estado à frente (um `hold`).
- `None` quer dizer que ainda não chegou nada. Quem desenha mostra outra coisa, por exemplo "a ligar". O tipo `... | None` obriga quem chama a tratar este caso ([bases: Variáveis e type hints](../../../bases.md#variáveis-e-type-hints)).
- Cada chamada cria um tuplo. As regras do projeto pedem que não se criem objetos a cada frame nos caminhos quentes; aqui é um objeto pequeno, e a chamada inteira custa 0,1 µs (números no [`p08_rede.md`](../../../p08_rede.md)).

### `_check`: acertar a reserva

**Problema:** os relógios dos dois PCs nunca andam exatamente ao mesmo ritmo, e a rede pode ficar mais lenta ou mais rápida. Sem acerto, a reserva ia encolhendo ou crescendo devagar, e a imagem acabava por parar ou por ficar mais atrasada do que precisa.

```python
    def _check(self, ahead: int) -> None:
        """Every CHECK_SAMPLES ticks with a state, compare how far ahead of the drawn moment the
        states came with the delay. All further: the network got faster, or this PC's clock slower,
        so skip the extra, least - delay ticks. All nearer: the network got slower, or this clock
        faster, so wait the missing ticks, delay - most. A lost state adds no sample, and a burst of
        ticks in one frame adds its oldest state's, so neither moves the delay."""
        if self._samples == 0:
            self._least = self._most = ahead
        else:
            self._least = min(self._least, ahead)
            self._most = max(self._most, ahead)
        self._samples += 1
        if self._samples < CHECK_SAMPLES:
            return
        self._samples = 0
        if self._least > PLAYOUT_DELAY_TICKS:
            self._playout += self._least - PLAYOUT_DELAY_TICKS
            self.skips += 1
        elif self._most < PLAYOUT_DELAY_TICKS:
            self._waits_left = PLAYOUT_DELAY_TICKS - self._most
            self.waits += 1
```

- Recebe, por cada tick em que chegou algum estado, a distância `ahead` a que ele chegou à frente do momento desenhado. Os atrasados também contam, com distâncias de 0 ou menos.
- Guarda a menor (`_least`) e a maior (`_most`) da janela. Quando a janela começa (`_samples == 0`), as duas são a primeira amostra.
- De 30 em 30 amostras, compara-as com a reserva de 3 ticks:
  - **Todas mais longe** (a menor passa dos 3): a rede ficou mais rápida, ou o relógio do convidado anda mais devagar. O desenho salta o que sobra, `_least − 3` ticks, de uma vez, e conta um `skip`.
  - **Todas mais perto** (a maior fica abaixo dos 3): a rede ficou mais lenta, ou o relógio do convidado anda mais depressa. O desenho espera os ticks que faltam, `3 − _most`, com a imagem parada, e conta um `wait`.
  - **Misturadas**: não faz nada. Um estado que demorou mais, sozinho, não mexe na reserva, e é para isso que ela existe.
- Uma janela que apanha uma mudança a meio ainda tem amostras de antes, e por isso não faz nada. Quem acerta é a janela seguinte, meio segundo depois.
- Um recomeço começa uma janela nova (explica-se no `_start_over`).
- Um estado perdido não dá amostra, e uma rajada de ticks depois de um frame lento dá só a do estado mais antigo (`advance`). Assim, nem perdas nem frames lentos mexem na reserva. Os testes verificam os dois casos.
- Isto não está nos slides. Acompanha o relógio do outro PC a partir do que já chega, sem mensagens a mais.

### `_start_over`: recomeçar

**Problema:** no início não há momento a desenhar. E quando um dos PCs para, o que chega já não serve para acertar a reserva aos poucos.

```python
    def _start_over(self, newest: int) -> None:
        """At the first states, and when one of the PCs stood still: draw the delay behind the
        newest state, as if it had just come on time, and stand still for the rest of this frame. A
        slow frame runs its ticks in a row, and the first takes all the states, so moving on in the
        others would run the drawn moment past them; the next frame says time moved on. The states
        at or before that moment are not passed, and a state already passed is not passed again,
        even if the drawn moment goes back."""
        if self._started:
            self.skips += 1
        self._started = True
        self._playout = newest - PLAYOUT_DELAY_TICKS
        self._handed = max(self._handed, self._playout)
        self._rate, self._waits_left = 0, 0  # it stands still, and a wait under way is void
        self._standing = True
        self._samples = 0  # the check starts over too: the samples so far were taken from the old drawn moment
        self._prune()
```

- Põe o desenho 3 ticks atrás do estado mais recente, como se ele tivesse acabado de chegar a horas.
- Acontece nos três casos que o `advance` decide:
  - **os primeiros estados:** ainda não havia momento a desenhar;
  - **este PC parou** (alt-tab, a janela arrastada): o loop não correu, os estados continuaram a chegar, e o mais recente está mais de 18 ticks à frente;
  - **o anfitrião parou** (pausa, ou a janela arrastada do outro lado): o relógio do convidado continuou a andar, e os estados voltam com ticks que ele já passou há muito.
- Conta um `skip`, menos no início.
- `_handed` sobe até ao novo momento desenhado. Os estados que o recomeço salta não são devolvidos: os eventos deles, por exemplo o som de um toque, saíam meio segundo atrasados ou todos de rajada.
- O `max` cobre o recomeço para trás. Quando o anfitrião para e volta, o primeiro estado novo pode ser só 1 tick mais recente do que o último que está no ecrã, e o momento desenhado fica 2 ticks antes dele. A imagem não anda para trás: os estados mais antigos já saíram da reserva, e o `frame` mostra o último parado até o desenho o alcançar. E esse último não sai outra vez no `advance`, porque `_handed` não desceu.
- **Fica parado no resto deste frame** (`_standing`, com `_rate` a 0). Depois de um frame lento, o loop corre de seguida os ticks em atraso, até 15, quase no mesmo instante. Só o primeiro `advance` apanha estados; os outros não trazem nada, porque entretanto não passou tempo nenhum. Se o desenho andasse neles, ia parar 11 ticks à frente do estado mais novo, e os estados seguintes chegavam todos atrasados: a imagem ficava parada meio segundo ou mais, até a verificação esperar. Parado, o desenho volta a andar no frame seguinte, com ou sem estado novo, porque um frame novo quer dizer que o tempo passou (o `begin_frame`; teste `test_after_this_pc_stood_still_the_rest_of_its_burst_stands_still_until_the_next_frame`). O mesmo vale no início, se o primeiro frame for lento, e num PC a 30 frames por segundo (testes `test_the_first_states_in_a_slow_frame_stand_still_until_the_next_frame` e `test_a_lower_frame_rate_keeps_the_delay`).
- **Porquê até ao frame seguinte, e não até chegar um estado mais novo.** A versão anterior esperava por um estado mais novo, como sinal de que o tempo passou. Não distinguia os ticks vazios de uma rajada dos ticks em que o estado seguinte se perdeu ou atrasou: se o estado a seguir a um recomeço se atrasasse, o desenho ficava parado esse tempo, e a reserva ficava acima dos 3 ticks. Todas as partidas começam com um recomeço, nos primeiros estados. Numa rede perfeita, se o frame do anfitrião a seguir ao primeiro estado corresse k ticks seguidos, a reserva ficava em k + 2 ticks quase 1 s, até a verificação a baixar. Numa rede com jitter, ficava a partida toda: na rede má dos testes, com só o primeiro estado a tempo, 53 de 120 corridas ficaram com 4 a 6 ticks, até 50 ms a mais no taco. Sabendo o frame, a reserva fica nos 3 ticks nas 120 corridas (verificado uma vez nas sementes 0 a 119; a suite corre a semente 20 com `FIRST_ON_TIME = 1`, e o teste `test_after_a_start_over_a_lost_state_does_not_add_to_the_delay` fixa o caso mais pequeno). Se o estado seguinte se atrasar 1 ou 2 ticks, a reserva absorve o atraso, como em qualquer outro tick: é para isso que ela existe (o teste tem um `subTest` com o estado 1 perdido e outro com ele 2 ticks atrasado). Com 3 ou mais, esse estado conta como `late`, e o desenho passa por cima dele, como por um perdido, sem paragem (o terceiro `subTest`, com ele 3 ticks atrasado). **O preço:** se os seguintes também vierem 3 ou mais ticks mais tarde, porque a rede ficou mais lenta logo a seguir ao recomeço, é a zona morta da rede mais lenta (Limites conhecidos): um `hold`, e a imagem parada cerca de 0,55 s com 3 ticks, 0,65 s com 6 e 1,15 s com 21, até a verificação esperar (teste `test_a_slower_network_right_after_the_start_holds_the_picture_until_a_check`, com um teto em cada caso; contam-se desde que a imagem devia andar, com o buraco sem estados). O buffer antigo absorvia esse caso, mas com até 50 ms a mais no taco a partida toda. Ficou assim (decisão de 2026-11-30): é a mesma zona morta que já se aceitou a meio da partida, e as paragens no primeiro segundo de cada partida ficaram para o ensaio da #23 contar. O plano era encurtar a janela da verificação depois de um recomeço, se aparecessem; com o código fechado a 11 dez (`ROADMAP.md`), já não se encurta. No ensaio de 7 dez leram-se no PC 2, e os números ficaram no registo dele, ainda por juntar à #23.
- **Um estado a meio da rajada já não solta o desenho antes de tempo.** Na versão anterior, um estado mais novo que chegasse entre dois ticks da rajada punha o desenho a andar, e o resto da rajada levava-o para lá do estado mais novo: a imagem parava cerca de 1 s. Agora o desenho só anda no frame seguinte (teste `test_a_state_in_the_middle_of_a_burst_does_not_stop_the_picture`). O `GuestMatch` lê a porta antes dos ticks, e por isso este caso nem chega a acontecer no jogo; o teste guarda o contrato da classe.
- Uma espera a meio deixa de fazer sentido, por isso `_waits_left` volta a 0.
- **A janela da verificação também recomeça** (`_samples` a 0). As amostras de antes foram medidas a partir do momento desenhado antigo. Se ficassem, a primeira amostra depois do recomeço podia fechar uma janela de amostras velhas, e um acerto que fizesse falta ficava meio segundo atrasado (teste `test_a_start_over_starts_the_check_over`).

### `_prune`: cortar o que ficou para trás

**Problema:** os estados por onde o desenho já passou não voltam a servir, menos o último, de onde parte a interpolação. Sem os cortar, a reserva crescia a partida toda.

```python
    def _prune(self) -> None:
        """Drop the states behind the drawn moment, but the last one: the interpolation starts there."""
        buffer = self._buffer
        while len(buffer) > 1 and buffer[1].tick <= self._playout:
            buffer.popleft()
```

- Tira do princípio da reserva os estados que já ficaram para trás, menos um: o último antes do momento desenhado, que é o ponto de partida da interpolação.
- Assim, o primeiro estado da reserva é sempre o último antes do momento desenhado, e o segundo o primeiro depois. O `frame` não precisa de procurar.

### `_take`: o filtro

**Problema:** de cada datagrama, aceitar só um estado desta partida, válido e ainda útil, pô-lo no sítio certo da reserva e dizer a que distância chegou.

```python
    def _take(self, datagram: bytes) -> int | None:
        """Skip a datagram from another match or one that does not unpack; keep the state in tick
        order, unless its tick is already drawn or already kept. The newest late state, if newer
        than all, is kept aside: if nothing newer comes in this tick, and before it the state after
        the newest that came was overdue by more than JUMP_LAG_TICKS, the host stood still, and
        `advance` starts over from it, the newest of the ticks the host ran in a row when it came
        back. Returns how many ticks ahead of the drawn moment the state came, late ones too, for
        `_check`; None for a skipped datagram and before the first states. The slice and the
        unpack make objects for every datagram, against the rule of no new objects per tick: the
        guest side costs under 4 µs per tick in all (docs/defesa/p08_rede.md)."""
        if len(datagram) < MATCH_HEADER.size:  # not even a match number
            self.dropped += 1
            return None
        if not datagram.startswith(self._header):
            self.other_match += 1
            return None
        try:
            state = self._codec.decode(datagram[MATCH_HEADER.size:])
        except ValueError:
            self.dropped += 1
            return None
        if state.tick > self._seen:
            self._seen = state.tick
        buffer = self._buffer
        ahead = state.tick - self._playout
        # drawn already, or, at the start, older than the one on screen
        if self._started and (ahead <= 0 or state.tick < buffer[0].tick):
            newest = buffer[-1] if self._resume is None else self._resume
            if state.tick > newest.tick:  # it may be where advance starts over: not counted as late yet
                if self._resume is not None:
                    self.late += 1  # the one it replaces is only late
                self._resume = state
            else:
                self.late += 1
        elif not buffer or state.tick > buffer[-1].tick:  # the usual case: the newest so far
            buffer.append(state)
        else:
            for index, kept in enumerate(buffer):
                if kept.tick == state.tick:  # a repeat
                    self.late += 1
                    break
                if kept.tick > state.tick:  # out of order: into its place
                    buffer.insert(index, state)
                    break
        return ahead if self._started else None
```

- Os dois primeiros testes são os dos comandos: um datagrama mais curto do que o número da partida é lixo (`dropped`), e um com outro número é de outra partida (`other_match`).
- O número da partida é o que impede o ecrã congelado da revanche. Na partida nova, os ticks voltam ao 0. Um estado atrasado da partida anterior traz um tick alto, por exemplo 5000. Sem o número, entrava na reserva como o mais recente, o desenho saltava para ele, e os estados da partida nova, todos com ticks mais baixos, ficavam de fora como atrasados: o ecrã ficava parado no estado velho.
- O `unpack` lê o resto. Tamanho errado, outro minijogo, um NaN ou bits de evento que não existem dão `ValueError` ([explicação](../core/state.md), [bases: Erros](../../../bases.md#erros-raise-try-e-with)). O datagrama vai fora e conta no `dropped`, e o jogo continua.
- `_seen` sobe com cada estado desta partida que se lê, guardado ou não. O `advance` usa-o para saber há quanto tempo não chega nada novo.
- `ahead` é a distância a que o estado chegou à frente do momento desenhado. A tempo vale 3; atrasado, 0 ou menos. O momento desenhado já andou no topo do `advance`, antes de se ler o primeiro datagrama do tick, por isso a ordem por que os datagramas do mesmo tick chegam não muda o `ahead` de nenhum.
- Um estado com tick igual ou anterior ao momento desenhado já não serve: conta como `late` e vai fora. Os eventos dele perdem-se, como se o pacote se tivesse perdido, porque um som meio segundo atrasado é pior do que nenhum.
- No início há um caso a mais: um estado mais antigo do que o que está no ecrã. Se entrasse, a imagem andava para trás. Também conta como `late`.
- Entre os atrasados, um pode ser diferente: o mais novo do tick, se for mais novo do que todos os que o convidado guardou. Fica de lado, em `_resume`, e ainda não conta como `late`, porque pode ser o estado de onde o convidado recomeça. Se chegar outro atrasado mais novo, o que estava de lado passa a `late`, e o novo fica no lugar dele. No fim do tick, o `advance` decide: se o anfitrião parou, recomeça a partir dele; senão, conta-o como `late`. Assim, o `late` conta só os estados que foram mesmo fora.
- O resto vai para o sítio certo. Quase sempre é o mais recente e vai para o fim. Se chegou fora de ordem, entra no seu lugar; se o tick já lá está, é uma repetição e conta como `late`.
- Devolve o `ahead`, também dos atrasados, para o `_check`, e `None` para um datagrama que foi fora ou antes dos primeiros estados, quando ainda não há momento desenhado.
- A fatia `datagram[MATCH_HEADER.size:]` e o `unpack` criam objetos em cada datagrama. Todo o lado do convidado custa menos de 4 µs por tick (números no [`p08_rede.md`](../../../p08_rede.md)).

## Limites conhecidos

- **O convidado vê o próprio taco com atraso.** Sem previsão no cliente, entre a tecla e o taco no ecrã vão 84 a 117 ms, nas contas do ADR 0027 com as medianas do hotspot, sem contar o próprio ecrã. No ensaio de 7 dez jogou-se até ao fim, mas o atraso não se mediu ponto a ponto (#23).
- **Um estado perdido ou atrasado leva os eventos do seu tick.** O golo continua a ver-se pela mudança do placar, que vai em todos os estados, e por isso o som do golo deve sair do placar e não do evento (#15). Um toque perdido fica sem som. Com 0 a 2% de perdas no hotspot (ADR 0007), é raro.
- **Interpolar por cima de um buraco corta a curva.** Se o disco bateu numa parede num tick perdido, o desenho vai em linha reta entre os dois estados que chegaram, durante 2 ou 3 ticks.
- **Esperas e saltos notam-se um pouco.** Uma espera para a imagem 1 ou 2 ticks, e um salto adianta-a 1 ou 2. Só acontecem quando a rede muda de ritmo ou os relógios se afastam, e no máximo um a cada meio segundo.
- **Se a rede ficar de repente 3 a 21 ticks mais lenta**, e assim continuar, todos os estados chegam atrasados, e a imagem para até a verificação esperar: 0,50 a 1,28 s depois de voltarem a chegar estados, conforme a fase da janela e o tamanho do atraso, porque a primeira janela ainda tem amostras de antes. No início da partida, logo a seguir aos primeiros estados, a janela começa no recomeço: contada como acima, depois de voltarem a chegar estados, a paragem é de 0,55 a 0,85 s, e de 0,55 a 1,15 s com o buraco sem estados (no `_start_over`). A partir de 22 ticks, o buraco sem estados é igual ao de um anfitrião parado, e o convidado recomeça logo. Um `CHECK_SAMPLES` mais pequeno encurta esta paragem, mas acerta a reserva com menos amostras.
- **Zona morta do anfitrião parado.** Depende de como ele volta. Se a janela dele ficou presa, o loop volta com uma rajada dos ticks em atraso, até 15. Parado 3 a 16 ticks, a imagem do convidado para e segue logo que ele volta, porque a rajada apanha o atraso. Parado 17 a 21, a rajada não chega: os estados seguintes chegam todos tarde, e a imagem fica parada mais 0,50 a 1,05 s depois de ele voltar, até a verificação esperar. Se fez pausa, não há rajada, porque o loop não corre o tempo em pausa: é o caso da rede que ficou mais lenta, e parado 3 a 21 ticks a imagem fica parada mais 0,50 a 1,28 s. Os 22 ticks são 0,37 s: uma pausa mais curta tinha de abrir e fechar o menu nesse tempo. A partir de 22, nos dois casos, o convidado recomeça logo (teste `test_the_host_starts_it_over_after_standing_still_22_ticks`). Os números saem de simulações com todas as fases da janela. Ficou assim (decisão de 2026-11-13). O roteiro do ensaio de 7 dez tinha um passo para o anfitrião parado (o 4.2), mas do passo 4 em diante não ficou registo no PC 1, e na #23 não há registo deste passo. Em rede não há pausa (ADR 0031), por isso o caso da pausa não acontece no jogo.
- **Quem chama tem de dizer onde começa cada frame** (o acoplamento temporal do `begin_frame`). Se o `begin_frame` não for chamado, o desenho fica parado depois do primeiro recomeço, que é o dos primeiros estados, e só anda aos saltos, com um recomeço a cada ~16 ticks, quando o estado mais novo fica mais de 18 ticks à frente. Só o `GuestMatch` o chama. O teste `test_after_its_first_states_the_guest_moves_on_in_the_next_frame_without_a_newer_one` falha sem a chamada. Com ela dentro do ciclo dos ticks, falham os dois testes novos; depois dos ticks ou só nos frames com ticks, falha o do `alpha` (`tests/test_remote_match.py`). Um `advance_frame(ticks)` tirava esta obrigação, mas reescrevia o `advance` e todos os testes que o chamam.
- **Depois de um recomeço, a imagem salta.** Nada esconde o que o PC parado não mostrou. Quando foi o anfitrião que parou, há mais um pormenor: durante os 3 ticks seguintes, o disco desenha-se na reta entre o último estado antes da paragem e o estado do recomeço, porque os estados do meio chegaram atrasados e foram fora. Se o disco bateu numa parede nesse intervalo, o desenho corta a curva.
- **Em pausa.** Em rede não há pausa desde o ADR 0031: o Esc abre um menu por cima da partida, que continua. Se houvesse uma pausa para os dois, seria assim: o anfitrião deixa de mandar estados, e a imagem do convidado para no último. Quando o jogo volta, os estados voltam um por tick, sem rajada. Se a pausa durou 22 ticks ou mais, o convidado recomeça a partir do primeiro; mais curta, cai na zona morta acima. Se for o convidado a parar, ninguém lê a porta, e os datagramas esperam no buffer do sistema operativo.
- **Medido só no PC.** O `GuestMatch` lê a porta, chama o `receive` por cada datagrama, o `begin_frame` uma vez por frame, o `advance` em cada tick e o `frame` no fim do frame ([explicação](remote_match.md)), e o `RoomMatchScreen` desenha-o ([`room_match.md`](../screens/room_match.md)). Os números deste ficheiro mediram-se num PC só, com os testes e as ferramentas de medição. O ensaio de 7 dez, em dois PCs, não os voltou a medir: o registo do PC 1 diz o que passou, sem tempos (#23).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Event Queue: quem envia mete o pedido numa fila e volta; quem trata tira-o mais tarde, por ordem | P4 pp.34–35 | o `receive` mete, o `advance` tira |
| Game Loop: ler o input, atualizar, desenhar, e de novo | P4 p.24 | cada volta do ciclo é um frame, e o `begin_frame` diz onde começa |
| Acoplamento de controlo (control coupling): uma flag decide o que o outro faz por dentro | P3 p.9 | evitado: o `begin_frame` em vez de um booleano no `advance` |
| Acoplamento stamp: "one module uses only a part of the other module's state" | P3 p.9 | reduzido no tipo: o painel do F3 lê um `PlayoutCounts`, e não o `RemoteStates`, mais perto do data coupling; em execução é o mesmo objeto |
| Double Buffer: o desenho lê estados acabados e imutáveis | P4 p.23 | o `frame` devolve dois estados e onde desenhar entre eles, como o loop |
| TCP e UDP: o UDP não reenvia o que se perde | P8 p.11 | a reserva de 3 ticks cobre 2 estados perdidos seguidos; a repetição e a troca de ordem, que não estão no slide, trata-as o `_take` |
| Regras dos protocolos de jogo: UDP sempre que possível, protocolo binário | P8 p.20 | o estado por UDP, em bytes com `struct`, com um byte à frente para o número da partida |
| Temas de investigação: "predictive state updates" | P8 p.21 | não entra; a previsão no cliente, que esconderia o atraso do convidado, também não |

Fora dos slides: a reserva de reprodução (o "playout" atrasado) e a interpolação entre estados recebidos, de G. Fiedler, "Snapshot Interpolation" (https://gafferongames.com/post/snapshot_interpolation/), e G. Gambetta, "Entity Interpolation" (https://www.gabrielgambetta.com/entity-interpolation.html); o acerto da reserva por janelas de amostras e os recomeços, que são nossos; os ticks em atraso que um frame lento corre de seguida, do acumulador do passo fixo (R. Nystrom, *Game Programming Patterns*, "Game Loop", secção "Play catch up", https://gameprogrammingpatterns.com/game-loop.html; G. Fiedler, "Fix Your Timestep!", https://gafferongames.com/post/fix_your_timestep/); o acoplamento temporal; o `deque.insert`; a classe genérica com `type[S]`; o contrato só de leitura do `PlayoutCounts` e a segregação de interfaces, o I de SOLID.

## O que dizer na defesa

- **Estado por UDP com atraso:** "O anfitrião manda o estado de cada tick por UDP. O convidado desenha 3 ticks atrás do estado mais recente, 50 ms. Assim, perder dois estados seguidos não se nota: o desenho passa do anterior para o seguinte por cima do buraco."
- **Porquê 60 por segundo:** "O convidado não prevê o próprio taco, por isso todo o atraso se sente no taco. A 60 por segundo, os mesmos 3 intervalos de reserva são 50 ms em vez de 100."
- **Sem extrapolação:** "Se a reserva acabar, a imagem para no último estado. Extrapolar fazia o disco atravessar paredes, porque quem extrapola não conhece as colisões."
- **Relógios e paragens:** "O desenho anda ao ritmo do relógio do convidado. De meio em meio segundo, o convidado compara a distância a que os estados chegaram com a reserva, e salta ou espera o que for preciso. Se um dos PCs parar, recomeça a partir do estado mais recente, sem tocar os sons dos estados velhos, e fica parado no resto desse frame: os ticks em atraso de um frame lento correm de seguida e não trazem tempo, por isso não o podem levar à frente."
- **Mesmo desenho:** "O convidado entrega ao desenho dois estados e o `alpha`, como o loop no jogo local. É o Double Buffer da P4, e o desenho não sabe que o jogo vem da rede."
- **Número da partida:** "Cada estado leva à frente o número da partida, como os comandos. Sem ele, um estado atrasado da partida anterior, com um tick alto, congelava o ecrã na revanche."

## Perguntas que o docente pode fazer

1. **O que acontece quando se perde um estado?** Nada que se veja. O convidado desenha 3 ticks atrás, por isso o estado seguinte já lá está, e o desenho vai do anterior para o seguinte. Está no teste `test_two_lost_in_a_row_cost_nothing`.
2. **E se se perderem três seguidos?** A imagem para um tick no último estado e depois continua. Teste `test_three_lost_in_a_row_hold_the_picture_for_one_tick`.
3. **Porque não repetem os estados, como os comandos?** Um comando de um só toque tem de contar uma vez, e por isso repete-se até ser seguro. Um estado é substituído por inteiro pelo seguinte, 16,7 ms depois: repetir era mandar uma fotografia velha.
4. **Porque não TCP?** Um segmento perdido segura todos os que vêm atrás até ser reenviado: a imagem parava à espera de um estado que já não interessa. No hotspot, o p95 do RTT chegou aos 400 ms (ADR 0007).
5. **Porque 3 ticks de atraso e não 1?** Com 1, cada estado perdido ou atrasado dava um solavanco. Fiedler recomenda aguentar dois perdidos seguidos, e 3 ticks fazem isso. Cada tick a mais é 16,7 ms de atraso no taco do convidado: com 1 tick, o taco aparecia 50 a 84 ms depois da tecla, com 3, 84 a 117 ms. Com `PLAYOUT_DELAY_TICKS = 1`, o código faz a outra opção. O ensaio de 7 dez não comparou as duas: não estava no roteiro da #23.
6. **Porque não extrapolar quando falta um estado?** Fiedler testou: com colisões, o objeto extrapolado atravessa o chão e volta para trás quando chega o estado verdadeiro. No hóquei, o disco atravessava a parede.
7. **A imagem pode andar para trás?** Não. Um estado com tick igual ou anterior ao que se desenha vai fora, e no início também um mais antigo do que o que está no ecrã. Num recomeço para trás, o último estado fica parado no ecrã até o desenho o alcançar (teste `test_after_the_host_stood_still_the_picture_goes_on_at_once`). O teste com rede má (`test_on_a_bad_network_exactly_the_states_that_come_in_time_are_passed`) verifica, em cinco minutos de jogo com perdas, repetições e atrasos, que o desenho nunca anda para trás.
8. **O que acontece ao som do golo se o estado do golo se perder?** O evento perde-se com ele, mas o golo vê-se na mesma pelo placar, que vai em todos os estados, e por isso o som do golo deve sair do placar. Num salto pequeno, de acerto da reserva, os eventos não se perdem: o `advance` devolve todos os estados por onde passou. Num recomeço, perdem-se de propósito, porque saíam atrasados.
9. **Os relógios dos dois PCs não se desalinham?** Desalinham, devagar. O convidado não lê o relógio do anfitrião: vê a distância a que os estados chegam. De meio em meio segundo, se todos chegaram mais perto do que a reserva, espera o que falta; se todos chegaram mais longe, salta o que sobra. Teste `test_slow_frames_and_a_drifting_clock_keep_the_delay`.
10. **E se o convidado desenhar a 30 frames por segundo?** Cada frame corre 2 ticks seguidos, e o primeiro apanha 2 estados de uma vez. A amostra é a do mais antigo, e no início o desenho fica parado no segundo tick do frame, por isso a reserva fica nos 3 ticks, sem esperas. Teste `test_a_lower_frame_rate_keeps_the_delay`.
11. **E se o anfitrião fizer pausa, ou a janela dele ficar presa?** Os ticks dele param, o relógio do convidado não. Se a janela ficou presa, quando volta o loop dele corre de seguida os ticks em atraso, até 15, e os estados chegam todos atrasados no mesmo tick. Se fez pausa, o loop não corre o tempo em pausa, e os estados voltam um por tick. Nos dois casos, se antes deles não chegava nada novo há mais de 18 ticks depois da hora, o convidado recomeça a partir do mais novo, sem devolver outra vez o último que já tinha mostrado. Testes `test_after_the_host_stood_still_the_picture_goes_on_at_once` e `test_after_the_host_stood_still_it_starts_over_from_the_newest_of_its_burst`. Parado 17 a 21 ticks com rajada, ou 3 a 21 sem ela, cai na zona morta (Limites conhecidos). Em rede não há pausa (ADR 0031), por isso hoje só acontece o caso da janela presa.
12. **Quanto custa isto por tick?** No convidado, receber, guardar e escolher o que desenhar custa menos de 4 µs por tick, de um tick de 16,7 ms. No anfitrião, montar o datagrama custa 0,3 µs.
13. **Porque é que o número da partida não vai dentro do `State`?** Porque é da rede, não do jogo. Dentro do `State`, o minijogo teria de o receber só para o pôr em cada tick, e no modo contra a IA não servia para nada. Assim, o contrato do `State` não mudou (ADR 0027).
14. **Porque é que o desenho fica parado depois de um recomeço?** Porque o loop corre de seguida os ticks de um frame lento, e só o primeiro traz estados. Se andasse nos outros, ia 11 ticks à frente do estado mais novo, e a imagem ficava parada meio segundo ou mais. Fica parado só no resto desse frame: o `GuestMatch` chama o `begin_frame` antes dos ticks de cada frame, e no frame seguinte o desenho anda, chegue ou não um estado novo. Teste `test_after_this_pc_stood_still_the_rest_of_its_burst_stands_still_until_the_next_frame`. A versão anterior esperava por um estado mais novo, e pagava isso de duas maneiras. Se o estado seguinte se atrasasse, a reserva ficava acima dos 3 ticks, em 53 de 120 corridas da rede má, a partida toda. E um estado a meio da rajada parava a imagem cerca de 1 s.
15. **Como distinguem um anfitrião parado de um pacote velho que a rede segurou?** Pelo tempo sem chegar nada novo. O anfitrião parou se, antes deste tick, o estado a seguir ao mais novo que chegou já devia ter chegado há mais de 18 ticks. Uma cópia velha não muda o mais novo que chegou, por isso não conta. Teste `test_an_old_straggler_with_a_late_state_does_not_start_it_over`.
16. **E depois de o convidado ficar parado muito tempo?** A fila pode juntar mais do que um tick consome: a porta lê até 30 datagramas por frame, e há frames sem tick. O `advance` lê só os 36 mais novos: medido com 3600 datagramas na fila, custa 0,2 ms em vez de 11,4 ms. Os outros seriam saltados pelo recomeço na mesma. Teste `test_after_a_long_pause_only_the_newest_datagrams_are_read`.
17. **Isto é matéria dos slides?** O UDP, o protocolo binário, o Event Queue e o Double Buffer são. A reserva com atraso e a interpolação entre estados recebidos não estão nos slides: vêm de Fiedler e de Gambetta, citados no ADR 0027. Os ticks em atraso de um frame lento também não: são do acumulador do passo fixo, de Nystrom e de Fiedler. O acerto da reserva e os recomeços são nossos.
18. **Porquê um `begin_frame` à parte, e não um booleano no `advance`?** Um `advance(first_in_frame)` era control coupling (P3 p.9): o `GuestMatch` passava uma flag que decide o que o `advance` faz por dentro. E num frame sem ticks não havia `advance` para a levar, e o `alpha` ficava parado. O `begin_frame` também tem preço, o acoplamento temporal: tem de ser chamado antes dos ticks de cada frame, e esquecê-lo para o desenho. Fica num sítio só, o `GuestMatch.advance`, e os testes de integração falham se a chamada sair de lá ou mudar de lugar.
19. **Para que servem os contadores do primeiro segundo, se o jogo não os usa?** Para medir. O ADR 0027 aceitou que, se a rede ficar mais lenta logo no arranque, a imagem do convidado pare 0,55 a 1,15 s, e deixou ao ensaio contar essas paragens. Contadas à parte das do resto da partida, leram-se no F3 do PC 2 no ensaio de 7 dez. Os números ficaram no registo do PC 2 e ainda não estão na #23. Os contadores ficaram depois do ensaio: cortá-los já com o código fechado apagava código de rede com testes, sem ocasião para o voltar a ensaiar (ADR 0064).
20. **Porque é que o painel recebe um `PlayoutCounts`, e não o `RemoteStates`?** Para ler seis números sem ver o resto. A P3 p.9 chama acoplamento *stamp* a "one module uses only a part of the other module's state": com a classe inteira, era o caso, e o ecrã podia chamar o `advance` ou mudar um contador sem erro. O contrato reduz o stamp no tipo, para mais perto do data coupling: tem só propriedades sem setter, e o Pyright recusa uma escrita; o Python, a correr, não. Em execução, o objeto é o mesmo `RemoteStates`, que cumpre o contrato tal como está.
- **Um estado com o chão aos bocados ainda é um estado?** Sim: o codec da Pinta junta as casas que chegaram ao chão que já tinha e devolve um `PaintState` inteiro. Daí em diante, o `RemoteStates` trata-o como os outros.
