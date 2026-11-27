# `party/net/remote_commands.py`

**Em resumo:** em rede, o jogador do outro PC (o convidado) carrega nas teclas no PC dele, mas o jogo corre aqui, no anfitrião. Este ficheiro traz os comandos dele até cá em pacotes UDP, que se podem perder, repetir ou trocar de ordem, e garante que cada comando conta uma vez, pela ordem certa. Para o minijogo, o convidado é só mais um jogador, igual ao teclado e à IA.

## A ideia, sem código

Pensa em alguém que dita uma lista de compras por um rádio com interferências. Para não se perder nada, em cada mensagem repete tudo o que pediu no último minuto, com a hora de cada pedido. Quem ouve guarda a hora do último pedido que anotou e só escreve os pedidos mais recentes do que esse. Se uma mensagem se perder, a seguinte traz o mesmo. Se chegar repetida ou atrasada, nada se escreve duas vezes. E cada mensagem começa pelo número da lista: quando se começa uma lista nova, uma mensagem atrasada da antiga não se mistura com as da nova.

Aqui, o rádio é o UDP (P8 p.11: não reenvia o que se perde, e é mais rápido), as mensagens são datagramas, a hora é o tick de cada comando, o último minuto é o último segundo e cada lista é uma partida. A decisão está no ADR 0026.

## O código, bloco a bloco

### Importações e constantes

**Problema:** os dois lados precisam dos comandos e do seu formato em bytes, de saber quanto tempo dura a repetição e de escrever o número da partida.

```python
import queue
import struct
from collections import deque
from collections.abc import Sequence
from typing import Any

from party.core.commands import Aim, Command, Move, Neutral, unpack_command
from party.core.loop import TICK_RATE
from party.core.state import State

RESEND_TICKS: int = TICK_RATE  # each datagram repeats the last second of one-off commands (ADR 0026)
NO_TICK: int = -1  # before the first tick; every real tick is 0 or more
MATCH_HEADER: struct.Struct = struct.Struct("!B")  # the match number, first in every datagram
MATCH_NUMBERS: int = 256**MATCH_HEADER.size  # all that the header holds: 0 to 255 in one byte
```

- `queue` e `deque` são duas filas da biblioteca padrão do Python, explicadas nos blocos onde se usam. Não vêm dos slides.
- Dos comandos vêm as classes e o `unpack_command`, que lê um comando de dentro de uns bytes ([explicação](../core/commands.md)). Nenhum contrato muda: este ficheiro só usa o que já existia.
- `RESEND_TICKS` é a janela de repetição: durante quantos ticks cada comando se repete. `TICK_RATE` são 60 ticks por segundo ([explicação](../core/loop.md)), por isso a janela é de um segundo. É uma constante com nome, para se afinar num sítio só.
- `NO_TICK` quer dizer "ainda nenhum". Os ticks verdadeiros começam no 0, por isso o -1 fica antes de todos.
- `MATCH_HEADER` é o cabeçalho de cada datagrama: um só byte, com o número da partida. O `struct` passa números para bytes com um formato fixo, como nos comandos ([bases: Bytes e struct](../../../bases.md#bytes-e-struct)), e `!B` é um inteiro sem sinal de 1 byte, de 0 a 255. É o protocolo binário da P8 p.20. O nome diz de que cabeçalho se trata, porque os comandos e o estado têm os seus (`_HEADER`).
- `MATCH_NUMBERS` são os números que cabem nesse cabeçalho: 256 elevado ao número de bytes, ou seja 256, de 0 a 255. Sai do tamanho do `MATCH_HEADER`, para o "um byte" estar escrito num sítio só.

### `_match_header`: o número da partida

**Problema:** na revanche, os ticks voltam ao 0. Um datagrama atrasado da partida anterior traz ticks altos, e pelo tick o anfitrião não o distingue dos da partida nova.

```python
def _match_header(match_number: int) -> bytes:
    """The match number in bytes, to start every datagram of that match. After a rematch, ticks
    start again from 0, so the tick alone cannot tell a late datagram from the match before. The
    lobby must give each match a number different from the one before, in a new room too."""
    if not 0 <= match_number < MATCH_NUMBERS:
        raise ValueError(f"match number must be in [0, {MATCH_NUMBERS - 1}], got {match_number}")
    return MATCH_HEADER.pack(match_number)
```

- Cada partida tem um número. O anfitrião e o convidado vão combiná-lo no lobby, por TCP, antes de a partida começar (#19). Cada lado dá-o ao criar o seu `CommandSender` ou `NetworkController`.
- O número tem de mudar de uma partida para a seguinte, também numa sala nova. Nada neste ficheiro o garante: quem o faz é o lobby, e por isso a regra está escrita na docstring.
- A função passa o número para bytes, uma vez por partida, e os dois lados guardam o resultado.
- Um número que não cabe num byte dá `ValueError` logo ao criar o objeto, como um tick que não cabe em 4 bytes nos comandos ([explicação](../core/commands.md)). Sem esta verificação, o `struct` dava outro erro, o `struct.error`, e o projeto usa sempre `ValueError` para valores inválidos.
- Porque é preciso: o convidado continua a mandar datagramas da partida anterior até a revanche lhe chegar, e alguns chegam atrasados. Um `NetworkController` novo não chega, porque esses datagramas chegam depois de ele existir. Com a marca de água no início (-1), os comandos deles corriam na partida nova: um `Release` velho era um remate que ninguém fez. E a marca subia para o tick alto deles, por exemplo 5000, e os comandos da partida nova ficavam todos de fora até os ticks dela lá chegarem: 83 s com o convidado calado.
- Vai em cada datagrama porque o UDP não tem ligação (P8 p.11: o TCP é "connection oriented", o UDP "stateless"). Não há uma sessão onde dizer o número uma vez só.
- Porque chega um byte: o número só tem de ser diferente nas partidas cujos datagramas ainda podem chegar. Somando 1 em cada partida, as 255 anteriores têm todas outro número, e no hotspot o p95 do RTT chegou aos 400 ms (ADR 0007). Custa 1 byte em cada datagrama, ao lado dos 28 dos cabeçalhos UDP e IP (P8 pp.6 e 12).
- A alternativa que ficou de lado: recusar os comandos com um tick muito à frente do tick do anfitrião. Não mudava o formato, mas precisava de relógios de tick alinhados, e os dois afastam-se: o loop conta um frame longo, como um alt-tab, como no máximo 250 ms, e em pausa não conta ticks ([explicação](../core/loop.md)). Precisava também de uma tolerância afinada à mão, e deixava passar datagramas velhos com ticks perto dos atuais. O número da partida é exato e não depende dos relógios.

### `CommandSender`: o lado do convidado

**Problema:** o convidado tem de mandar os seus comandos de maneira que um pacote perdido não estrague nada, e sem esperar por reenvios.

```python
class CommandSender:
    """Guest side: one UDP datagram per tick, so a lost one costs a tick, because the next one
    repeats what it had (P8 pp.11 and 20). It carries the Charge, Release and Neutral of the last
    second, in order, and the current Move and Aim. Those two go as the latest value only: the host
    runs a whole datagram in one tick, so an older value would be overwritten at once. Ticks must
    go up from one datagram to the next, or the host would take the second one as a repeat. Every
    datagram starts with the match number, agreed with the host in the lobby; a new match needs a
    new sender and a new number, because its ticks start again."""

    __slots__ = ("_header", "_recent", "_move", "_aim", "_parts", "_last_tick")

    def __init__(self, match_number: int) -> None:
        self._header: bytes = _match_header(match_number)
        self._recent: deque[tuple[int, bytes]] = deque()  # (tick, packed) of the one-off commands
        self._move: bytes = b""  # the current Move, packed; empty until the first one
        self._aim: bytes = b""  # the current Aim, packed; empty until the first one
        self._parts: list[bytes] = []  # reused by every datagram
        self._last_tick: int = NO_TICK
```

- Os comandos dividem-se em dois grupos:
  - **Os de um só toque** (`Charge`, `Release`, `Neutral`): cada um tem de contar exatamente uma vez. Um `Release` perdido deixava a carga presa; um repetido disparava duas vezes. Ficam em `_recent`, com o tick, e repetem-se durante um segundo.
  - **Os que dizem um valor** (`Move`, `Aim`): só interessa o último. Guarda-se um de cada.
- Porque não repetir também os `Move` antigos? O anfitrião aplica um datagrama inteiro no mesmo tick. Se o datagrama trouxesse três `Move`, cada um escrevia por cima do anterior, e só o último chegava ao minijogo. Mandar os outros era gastar bytes.
- `deque` é uma fila com duas pontas: junta-se no fim e tira-se do princípio sem custo. Numa lista, tirar o primeiro obriga a mudar todos os outros de lugar. Não vem dos slides.
- Os comandos guardam-se já em bytes (`pack`, o protocolo binário da P8 p.20), feitos uma vez, quando o comando nasce. Cada datagrama só junta bytes que já existem.
- `__slots__` fixa os atributos do objeto, como o `slots=True` das dataclasses ([bases: Dataclasses](../../../bases.md#dataclasses)): gasta menos memória, e um nome mal escrito dá erro em vez de criar um atributo novo.
- `_parts` é a lista onde se juntam as partes do datagrama. É a mesma em todos os ticks, como a lista do teclado ([explicação](../core/keyboard.md)): não se cria uma lista nova por tick.
- `_header` é o número da partida, já em bytes, feito uma vez pelo `_match_header`. Vai à frente de cada datagrama.
- `_last_tick` é o tick do último datagrama, para o bloco seguinte poder verificar que os ticks sobem.

### `datagram`: o datagrama de um tick

**Problema:** em cada tick, montar o datagrama com tudo o que é preciso repetir, e esquecer o que já tem mais de um segundo.

```python
    def datagram(self, tick: int, commands: Sequence[Command]) -> bytes:
        """The datagram for `tick`: the match number, then the commands, with this tick's local ones
        in. Empty while there is nothing to say, so the caller can skip sending it."""
        if tick <= self._last_tick:
            raise ValueError(f"tick {tick} must come after {self._last_tick}")
        for command in commands:
            if command.tick != tick:
                raise ValueError(f"a command for tick {command.tick} in the datagram for tick {tick}")
        self._last_tick = tick
        for command in commands:
            self._keep(command)
        oldest = tick - RESEND_TICKS
        while self._recent and self._recent[0][0] <= oldest:
            self._recent.popleft()
        if not (self._recent or self._move or self._aim):
            return b""
        parts = self._parts
        parts.clear()
        parts.append(self._header)
        for _, packed in self._recent:
            parts.append(packed)
        parts.append(self._move)
        parts.append(self._aim)
        return b"".join(parts)
```

- Primeiro verifica e só depois muda alguma coisa. O tick tem de ser maior do que o do datagrama anterior, e cada comando tem de ser desse tick. Se o convidado repetisse um tick, o anfitrião tomava o segundo datagrama por uma repetição, e um `Release` desse tick perdia-se sem ninguém saber. Assim dá logo erro (`ValueError`), como o `check_tick` dos comandos ([bases: Erros](../../../bases.md#erros-raise-try-e-with)).
- Depois arruma cada comando com o `_keep`, no bloco seguinte.
- `oldest` é o limite da janela. No tick 61, `oldest` é 1, e sai tudo o que tem tick 1 ou menos. Assim, um comando do tick 1 vai nos datagramas dos ticks 1 a 60: 60 vezes, um segundo.
- O `while` tira do princípio da fila os comandos velhos (`popleft`). Como entram por ordem de tick, os mais velhos estão sempre à frente, e o ciclo para no primeiro que ainda vale.
- Antes de montar, o `if` vê se há alguma coisa a dizer. Se não houver nenhum comando de um só toque na janela, nem ainda nenhum `Move` ou `Aim`, sai `b""`, sem o número, e quem envia pode não mandar nada.
- O datagrama leva primeiro o número da partida, depois os comandos de um só toque, pela ordem em que foram feitos, e no fim o `Move` e o `Aim` atuais. A ordem importa: o `Move` e o `Aim` são o estado final, por isso aplicam-se depois dos outros.
- `b"".join(parts)` cola os bytes todos num só, sem nada entre eles ([bases: Bytes e struct](../../../bases.md#bytes-e-struct)). Entre os comandos não é preciso mais nada: cada um começa pelo seu tipo, e o tipo diz o tamanho ([explicação](../core/commands.md)).

### `_keep`: cada comando no seu grupo

**Problema:** cada comando tem de ir para o grupo certo, e um `Neutral` tem de pôr também o `Move` e o `Aim` a zero.

```python
    def _keep(self, command: Command) -> None:
        """Pack each command once, when it is made: every datagram after that only joins bytes."""
        if isinstance(command, Move):
            self._move = command.pack()
        elif isinstance(command, Aim):
            self._aim = command.pack()
        else:
            self._recent.append((command.tick, command.pack()))
            if isinstance(command, Neutral):  # it also stops the paddle and the aim
                if self._move:
                    self._move = Move(command.tick, 0.0, 0.0).pack()
                if self._aim:
                    self._aim = Aim(command.tick, 0.0).pack()
```

- `isinstance(command, Move)` pergunta "este objeto é um `Move`?". Não vem dos slides.
- Um `Move` novo substitui o anterior, e o mesmo com o `Aim`.
- Os outros (`Charge`, `Release`, `Neutral`) entram no fim da fila, com o tick.
- O `Neutral` repõe a intenção toda: o taco para, a mira para e a carga cai sem disparar ([explicação](../core/commands.md)). Por isso, depois dele, o `Move` e o `Aim` que se repetem passam a zero, com o tick do `Neutral`.
- Sem isto, havia um caso mau. O convidado faz alt-tab, a rede corta durante mais de um segundo e o `Neutral` perde-se. Os datagramas seguintes continuavam a repetir o `Move` antigo, e o taco andava sozinho no anfitrião.
- O `if self._move` só cria o `Move` a zero se já tiver havido algum. Antes do primeiro, o taco do convidado já está parado no anfitrião.

### `NetworkController`: o lado do anfitrião

**Problema:** no anfitrião, o jogador do outro PC tem de entrar no jogo pela mesma porta do teclado e da IA, e cada comando tem de contar uma vez, mesmo que chegue repetido, atrasado ou fora de ordem.

```python
class NetworkController:
    """Host side: the other PC's player as one more controller (Command, P4 pp.3-7), so the
    minigame gets its commands the same way as the keyboard's and the AI's. The network thread
    only queues each datagram and returns; `poll` takes them later, in the game loop's thread and
    in arrival order (Event Queue, P4 pp.34-35), so the filter needs no lock. UDP does not resend
    what it loses (P8 p.11), and a datagram can also come twice or out of order; every datagram
    repeats the last second, and each command carries its tick, so the host takes only those newer
    than the newest it has taken: each once, in the order they were made. A new match needs a new
    controller and a new match number: its ticks start again, and a late datagram from the match
    before, with higher ticks, would hold back every command of the new one."""

    __slots__ = ("_header", "_inbox", "_commands", "_unpacked", "_newest_tick", "other_match", "dropped")

    def __init__(self, match_number: int) -> None:
        self._header: bytes = _match_header(match_number)  # every datagram of this match starts with it
        self._inbox: queue.SimpleQueue[bytes] = queue.SimpleQueue()
        self._commands: list[Command] = []  # reused by every poll
        self._unpacked: list[Command] = []  # one datagram's commands before the filter; reused
        self._newest_tick: int = NO_TICK  # every guest command up to this tick is taken or lost
        self.other_match: int = 0  # datagrams from another match, normal for a moment around a rematch
        self.dropped: int = 0  # datagrams thrown away whole because something in them was invalid
```

- É o terceiro controlador, ao lado do teclado e da IA do hóquei. Cumpre o contrato `Controller` ([explicação](../core/controller.md)), por isso o loop pede-lhe os comandos como pede aos outros. É o padrão **Command** (P4 pp.3–7): o minijogo executa pedidos sem saber de onde vêm.
- `_inbox` é a caixa de entrada. Os datagramas vão chegar por uma **thread** de rede, que corre ao mesmo tempo que o jogo: é como um segundo trabalhador dentro do mesmo programa. A `SimpleQueue` é uma fila feita para isso: um trabalhador mete, o outro tira, e nunca se atropelam (em inglês, *thread-safe*). A classe e as threads não vêm dos slides.
- A ideia vem: é o padrão **Event Queue** (P4 pp.34–35). Quem envia mete o pedido numa fila e volta logo ao que estava a fazer; quem trata dos pedidos tira-os mais tarde, pela ordem em que chegaram. O teclado já usa o mesmo padrão para as teclas ([explicação](../core/keyboard.md)), e o `docs/design.md` (secção Motor) previa que "a thread de rede mete mensagens num `queue.Queue`".
- `_header` é o número desta partida, em bytes. Todos os datagramas desta partida começam por ele.
- `_newest_tick` é a **marca de água**: o tick mais recente que o anfitrião já aceitou. Tudo o que tiver esse tick ou um mais antigo já entrou, ou já não vale.
- Há dois contadores, públicos, para o modo de debug e para os testes. O `other_match` conta os datagramas de outra partida, que são normais durante um momento em cada revanche. O `dropped` conta os que trazem lixo, que nunca deviam aparecer. Com um só contador, o modo de debug não distinguia uma revanche de um erro.

### `receive` e `poll`: quem mete e quem tira

**Problema:** a thread de rede tem de entregar os datagramas sem mexer no estado do controlador, que o loop está a usar.

```python
    def receive(self, datagram: bytes) -> None:
        """Queue one datagram; safe to call from the network thread."""
        self._inbox.put(datagram)

    def poll(self, tick: int, state: State[Any]) -> list[Command]:
        """The guest's new commands, oldest first, from the datagrams queued before this poll
        began; any that come meanwhile wait for the next one, so a flood cannot hold the loop. The
        host runs them in the tick they arrive, so `tick` and `state` are not used. The list is
        reused on the next poll: copy it to keep it."""
        self._commands.clear()
        for _ in range(self._inbox.qsize()):  # only this thread takes, so they are all still there
            self._take(self._inbox.get_nowait())
        return self._commands
```

- `receive` é a única coisa que a thread de rede faz: mete o datagrama na fila e volta a escutar. Não lê nem filtra nada.
- `poll` corre no loop, uma vez por tick ([explicação](../core/loop.md)). Tira da fila os datagramas que lá estavam quando começou, pela ordem de chegada, e passa cada um pelo `_take`. Como só o loop mexe no filtro, não é preciso um cadeado (*lock*) à volta dele.
- Porque só os que lá estavam? `qsize()` diz quantos há no início. Os que chegarem entretanto ficam para o tick seguinte. Assim, mesmo que chegassem datagramas sem parar, o `poll` acabava sempre, e o jogo não ficava preso.
- `get_nowait` tira da fila sem ficar à espera. Aqui nunca falha, porque só esta thread tira: os datagramas contados no início continuam lá.
- O `tick` e o `state` não se usam, porque o anfitrião aplica os comandos no tick em que chegam. Estão lá porque o contrato os pede; o teclado também não lê o estado.
- Devolve sempre a mesma lista, esvaziada no início, como os outros controladores.

### `_take`: o filtro pelo tick

**Problema:** de cada datagrama desta partida, aceitar só os comandos que ainda não entraram, pela ordem, e recusar o lixo e os datagramas de outras partidas sem parar o jogo.

```python
    def _take(self, datagram: bytes) -> None:
        """Skip a datagram from another match, then unpack the whole datagram before taking
        anything: one invalid command drops it all. This makes an object for every command, repeats
        included, against the rule of no new objects per tick: measured at about 1 µs per tick
        (docs/defesa/p08_rede.md), so not worth it."""
        if len(datagram) < MATCH_HEADER.size:  # not even a match number
            self.dropped += 1
            return
        if not datagram.startswith(self._header):
            self.other_match += 1
            return
        unpacked = self._unpacked
        unpacked.clear()
        offset = MATCH_HEADER.size
        try:
            while offset < len(datagram):
                command, offset = unpack_command(datagram, offset)
                unpacked.append(command)
        except ValueError:
            self.dropped += 1
            return
        floor = self._newest_tick  # fixed for the whole datagram: one tick can hold several commands
        for command in unpacked:
            if command.tick > floor:
                self._commands.append(command)
                self._newest_tick = max(self._newest_tick, command.tick)
```

- Primeiro, o tamanho. Um datagrama mais curto do que o número da partida, ou seja vazio, é lixo: vai fora e conta no `dropped`.
- Depois, o número. `startswith` pergunta se os bytes começam pelo número desta partida. Se não começam, o datagrama é de outra partida: fica de fora inteiro e conta no `other_match`. Os ticks dele nem se leem, por isso não mexem na marca de água.
- Só então lê o resto do datagrama, comando a comando, a partir do byte a seguir ao número (`offset = MATCH_HEADER.size`). O `unpack_command` devolve o comando e o sítio onde começa o seguinte ([explicação](../core/commands.md)).
- Ler um comando cria um objeto novo, mesmo para os repetidos que o filtro vai deitar fora. As regras do projeto pedem que não se criem objetos a cada tick nos caminhos quentes. Aqui abre-se uma exceção, medida: receber e filtrar um datagrama custa cerca de 1 µs por tick (números no `p08_rede.md`), e evitá-lo complicava o código sem ganho que se veja.
- Se algum comando vier estragado (tipo desconhecido, bytes a menos, um eixo fora de [-1, 1]), o `unpack_command` dá `ValueError` ([bases: Erros](../../../bases.md#erros-raise-try-e-with)). O datagrama vai fora inteiro, para nunca se aplicar meio datagrama.
- O lixo não passa em silêncio: fica contado no `dropped`. Também não para o jogo, porque um pacote estranho na rede não pode acabar com uma partida.
- Depois vem o filtro. `floor` é a marca de água no início deste datagrama, e fica fixa até ao fim dele. Só passa o comando com tick maior do que ela.
- Porque fica fixa? Um tick pode ter vários comandos: carregar e largar o espaço no mesmo tick dá um `Charge` e um `Release` com o mesmo tick (ADR 0010). Se a marca subisse logo com o `Charge`, o `Release` desse tick ficava de fora.
- Os três problemas do UDP resolvem-se assim. O slide (P8 p.11) só diz que o UDP não reenvia o que se perde; que um datagrama também pode chegar repetido ou fora de ordem não está no slide.
  - **Perdido:** o datagrama seguinte repete o comando, e o comando entra.
  - **Repetido:** o tick do comando já não é maior do que a marca, e não entra outra vez.
  - **Atrasado ou fora de ordem:** um datagrama antigo só traz comandos que um mais novo já trouxe, porque cada datagrama repete o último segundo. Nenhum entra duas vezes nem fora de ordem.
- Há um caso a mais, que vem da revanche: um datagrama atrasado da partida anterior. Traz outro número e fica de fora logo no início, antes de se lerem os ticks.

## Limites conhecidos

- **Um corte de rede de mais de um segundo** perde os comandos de um só toque feitos durante o corte. O `Move` e o `Aim` voltam no primeiro datagrama que chegar. Uma carga começada antes do corte pode ficar ligada no anfitrião até ao `Charge`, `Release` ou `Neutral` seguinte.
- **Depois de um pico de rede**, chegam vários datagramas juntos, e os comandos deles aplicam-se no mesmo tick. No hóquei não se nota. Na Pinta, uma carga feita durante o pico pode sair mais curta no anfitrião, e dois disparos no mesmo pico viram um só, porque a intenção só guarda um sim ou não para o disparo em cada tick (teste `test_two_shots_in_one_poll_reach_the_minigame_as_one`). O ensaio da #23 vai dizer se se nota.
- **A marca de água só sobe.** Um datagrama desta partida com um tick alto calaria o convidado até os ticks dele lá chegarem. O caso provável era a revanche, e esse resolve-o o número da partida. Dentro da mesma partida, o `CommandSender` só manda o tick atual do convidado, e a thread de rede vai aceitar só datagramas do endereço dele (#19).
- **Em pausa ou no menu**, ninguém chama o `poll`, e os datagramas juntam-se na fila, 60 por segundo. Ao voltar, entravam todos no mesmo tick. Quem fizer a pausa, na #11, tem de esvaziar a fila ou criar um controlador novo.
- **Ainda falta a rede a sério:** o socket UDP, a thread que chama o `receive` e quem chama o `datagram` em cada tick entram com o lobby (#19) e o fluxo do jogo (#11). O lobby combina o número de cada partida, por TCP, e tem de o mudar de uma partida para a seguinte, também numa sala nova. A thread só vai aceitar datagramas do endereço do convidado: o número diz de que partida é o datagrama, não quem o mandou.
- **O estado tem o mesmo problema, no outro sentido.** O cabeçalho do `State` leva o minijogo, o tick e os eventos, mas não o número da partida ([explicação](../core/state.md)). Na revanche, um estado atrasado da partida anterior, com um tick alto, pode congelar o ecrã do convidado, se ele guardar só o estado mais recente. O `State` é um contrato, por isso a correção fica para a #20, a do estado em UDP.

Os tamanhos dos datagramas e o tempo que cada lado gasta por tick estão no [`p08_rede.md`](../../../p08_rede.md), na secção "Comandos por UDP, repetidos".

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Command: o pedido como objeto, separado de quem o executa | P4 pp.3–7 | `NetworkController.poll` devolve comandos, como o teclado e a IA |
| Event Queue: quem envia mete o pedido numa fila e volta; quem trata tira-o mais tarde, por ordem | P4 pp.34–35 | o `receive` mete, o `poll` tira |
| TCP e UDP: o UDP não reenvia o que se perde | P8 p.11 | a repetição no `CommandSender`; o filtro no `_take` trata também os repetidos e a troca de ordem, que não estão no slide |
| Regras dos protocolos de jogo: UDP sempre que possível, protocolo binário | P8 p.20 | comandos por UDP (ADR 0026), em bytes com `struct`, com um byte à frente para o número da partida |
| Temas de investigação: "predictive state updates", para poupar dados | P8 p.21 | não entra. A previsão no cliente, que esconderia o atraso do convidado, também não, e não está nos slides |

Fora dos slides: `deque`, a classe `SimpleQueue` (o padrão que ela serve é o Event Queue da P4), threads, `isinstance` e `__slots__` numa classe que não é dataclass. Repetir os comandos em cada pacote vem de G. Fiedler, "Deterministic Lockstep" (https://gafferongames.com/post/deterministic_lockstep/), que repete até o outro lado confirmar que recebeu. Aqui, a janela fixa de um segundo dispensa a confirmação (ADR 0026).

## O que dizer na defesa

- **UDP com repetição:** "Os comandos do convidado vão por UDP, como a P8 p.20 manda para o tempo real. Cada datagrama repete os comandos do último segundo, por isso um pacote perdido custa um tick, 16,7 ms, e nunca uma espera por reenvio, como no TCP."
- **Marca de água:** "Cada comando leva o seu tick. O anfitrião guarda o tick mais recente que já aceitou e só deixa entrar comandos mais novos. Assim, um repetido não entra duas vezes, e um atrasado não entra fora de ordem."
- **Mesmo contrato:** "No anfitrião, o jogador do outro PC é um controlador, como o teclado e a IA. O minijogo não sabe que ele está noutro PC: é o padrão Command da P4."
- **Event Queue:** "A thread de rede só mete os datagramas numa fila e volta a escutar. O loop tira-os no seu tick, pela ordem de chegada. É o Event Queue da P4, o mesmo do teclado, e é por isso que o filtro não precisa de lock."
- **Número da partida:** "Na revanche, os ticks voltam ao 0. Por isso cada datagrama leva à frente o número da partida, combinado no lobby, e o anfitrião deita fora os de outra partida. Sem isso, um datagrama atrasado da partida anterior podia rematar na partida nova ou calar o convidado."

## Perguntas que o docente pode fazer

1. **O que acontece quando se perde um datagrama?** Nada se perde: o seguinte, 16,7 ms depois, traz os mesmos comandos, porque cada datagrama repete o último segundo.
2. **E um `Release` repetido? Não dispara duas vezes?** Não. O anfitrião guarda o tick mais recente que já aceitou, e um comando com um tick igual ou mais antigo não volta a entrar. Está no teste `test_a_repeated_release_is_taken_once`.
3. **Porque não usaram TCP, que já garante a entrega?** Porque o TCP garante-a esperando: um segmento perdido segura todos os comandos que vêm atrás até ser reenviado. No hotspot, onde o p95 do RTT chegou aos 400 ms (ADR 0007), o taco do convidado ficava parado. A decisão e as fontes estão no ADR 0026.
4. **Porque é que os `Move` antigos não se repetem, como os outros comandos?** Porque o anfitrião aplica um datagrama inteiro no mesmo tick: de três `Move`, só o último chegava ao minijogo. Basta mandar o atual.
5. **A p.20 diz "send only differences". Porque mandam o `Move` em todos os datagramas?** Mandar só as diferenças exige um canal que não perca nada: em UDP, um `Move` perdido nunca mais chegava. O `Move` tem 13 bytes, e repeti-lo sai mais barato do que tornar o canal fiável.
6. **Porque é que a marca de água fica fixa durante um datagrama?** Porque um tick pode ter vários comandos, como um `Charge` e um `Release` no mesmo tick. Se a marca subisse logo com o primeiro, o segundo ficava de fora.
7. **O que acontece se chegar lixo pela rede?** O datagrama inteiro vai fora e fica contado no `dropped`. O jogo continua.
8. **Porque não precisam de lock, se há duas threads?** Porque a thread de rede só mete datagramas numa fila feita para duas threads (`SimpleQueue`), como no Event Queue da P4 pp.34–35. Quem lê e filtra é sempre o loop, numa thread só.
9. **E se a rede cortar mais de um segundo?** Os comandos de um só toque desse intervalo perdem-se, e o `Move` e o `Aim` voltam no primeiro datagrama que chegar. O ensaio da #23 vai medir quantas vezes isto acontece no hotspot.
10. **Dois disparos seguidos do convidado saem sempre os dois?** Se chegarem em ticks diferentes, sim. Se chegarem no mesmo tick, depois de um pico de rede, contam como um, porque a intenção só guarda um sim ou não para o disparo em cada tick. É um limite conhecido, com teste. O hóquei não dispara; a Pinta sim.
11. **E se chegar um datagrama atrasado da partida anterior?** Fica de fora e conta no `other_match`, porque traz outro número de partida. Sem o número, os comandos dele corriam na partida nova (um `Release` velho era um remate que ninguém fez), e a marca de água subia para o tick alto dele, calando o convidado até os ticks da partida nova lá chegarem: com o tick 5000, 83 s. Está no teste `test_late_datagrams_from_the_match_before_are_skipped_and_counted`.
12. **Porque chega um byte para o número da partida?** O número só tem de ser diferente nas partidas cujos datagramas ainda podem chegar. Somando 1 em cada partida, as 255 anteriores têm todas outro número, e no hotspot o p95 do RTT chegou aos 400 ms (ADR 0007). Custa 1 byte por datagrama, ao lado dos 28 dos cabeçalhos UDP e IP.
13. **Porque não recusar só os comandos com um tick muito à frente do anfitrião?** Precisava de relógios de tick alinhados, e os dois afastam-se: um alt-tab conta no máximo 250 ms, e a pausa não conta ticks. Precisava também de uma tolerância afinada, e deixava passar datagramas velhos com ticks perto dos atuais. O número da partida é exato e não depende dos relógios.
14. **Quem garante que o número muda de partida para partida?** O lobby, que ainda não existe (#19). A regra está na docstring do `_match_header`: um número diferente do da partida anterior, também numa sala nova.
15. **O número impede que outro PC mande comandos?** Não. Diz de que partida é o datagrama, não quem o mandou. Isso fica para a thread de rede, que só vai aceitar o endereço do convidado (#19).
