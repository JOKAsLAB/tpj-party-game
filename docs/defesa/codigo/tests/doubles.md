# `tests/doubles.py`

**Em resumo:** guarda as peças de mentira que mais de um ficheiro de testes usa. Há duas. Uma partida de hóquei que a esquerda ganha logo no primeiro tick: com ela, um teste chega num instante ao fim da partida, que no jogo leva minutos. E um socket que não toca na rede: com ele, testam-se as salas, as placas desligadas e a rede a cair sem rede nenhuma.

## A ideia, sem código

Num ensaio de teatro, não é preciso esperar pelo último ato para ensaiar os agradecimentos: alguém diz «agora é o fim», e o elenco ensaia o que vem depois. A partida de mentira faz isso. Diz «a esquerda ganhou» logo no primeiro tick, e o teste ensaia o que vem a seguir: o ecrã do fim e a revanche. O socket de mentira é como um telefone de palco: o ator fala para ele, e alguém nos bastidores anota o que foi dito e faz tocar a campainha quando a cena o pede.

Em testes, chama-se *duplo de teste* (*test double*) a um objeto que toma o lugar de um verdadeiro. Este ficheiro não tem testes, e o nome não começa por `test`, por isso o `unittest` não o corre: só o importam os testes que precisam dele. Está à parte porque cada peça é usada por mais de um ficheiro: a partida pelo [`test_screens.md`](test_screens.md) e pelo [`test_app.md`](test_app.md), e o socket por esses dois e pelo [`test_rooms.md`](test_rooms.md).

## O código, bloco a bloco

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
- Os testes dão-na ao ecrã do jogo no lugar da partida verdadeira. O ecrã não nota a diferença e, no primeiro tick, diz que a partida acabou.

### O socket de mentira: `FakeSocket`

**Problema:** as salas usam sockets UDP de multicast. Os testes têm de ver o que o código pede ao socket, entregar-lhe anúncios e simular uma placa desligada ou a rede a cair, sem mandar nada para a rede verdadeira.

```python
ANY_CARD: str = "0.0.0.0"  # what a socket sends through before it is told a card
```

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

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Subclass Sandbox: o `update` dos minijogos não se redefine | P4 pp.28–29 | o `WonAtOnce` embrulha o hóquei em vez de herdar dele |
| Game Loop: o loop só pede o contrato da simulação | P4 p.24 | `GameLoop(WonAtOnce(), ...)` |
| Recetor e emissor de multicast | P8 pp.18–19 | o `FakeSocket` responde às mesmas chamadas: `bind`, `IP_ADD_MEMBERSHIP`, `sendto` |

Fora dos slides: os duplos de teste, a composição em vez da herança, o `replace` das dataclasses e os sockets que não bloqueiam.

## Perguntas que o docente pode fazer

1. **Porque não herdam do hóquei e redefinem o `update`?** Porque o `update` dos minijogos é `final`, e é isso que mantém o Subclass Sandbox (ADR 0021). Nem os testes fogem à regra: usam composição.
2. **Porque está num ficheiro à parte?** Porque cada peça é usada por mais de um ficheiro de testes. Com uma cópia em cada um, uma mudança numa podia não chegar à outra.
3. **O `unittest` não corre isto como teste?** Não. O `discover` só procura ficheiros cujo nome começa por `test`.
4. **O `FakeSocket` não pode esconder um erro que o socket verdadeiro teria?** Pode: prova a lógica das salas, não o sistema operativo. Por isso a #18 foi também corrida com sockets verdadeiros num PC, e fica feita só quando os dois PCs se encontram no hotspot.
