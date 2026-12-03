# `tests/test_remote_match.py`

**Em resumo:** estes testes jogam partidas de hóquei entre dois "PCs" dentro do mesmo teste, sem sockets. Um fio de mentira leva os datagramas de um lado para o outro, e pode perder e trocar alguns. Os testes provam que o jogador do convidado chega ao anfitrião, que um disparo conta uma vez mesmo com perdas e trocas, que a imagem do convidado nunca anda para trás nem fica mais atrasada do que a reserva explica, que os dois lados usam no próprio frame o que já estava na porta, e que o silêncio do outro PC durante 3 s quer dizer que a ligação caiu.

São 12 testes. Correm com `python -m unittest tests.test_remote_match`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). O código testado está explicado em [`remote_match.md`](../party/net/remote_match.md).

## O código, bloco a bloco

### As constantes

**Problema:** os testes precisam de números com nome: a partida, os dois PCs, quanto dura cada partida de teste e quando o convidado carrega e larga.

```python
MATCH_NUMBER: int = 41  # agreed in the lobby; the game draws the first one at random
OTHER_MATCH: int = 40  # the match before
HOST_PORT: int = 50200
GUEST_PORT: int = 50201
HOST_IP: str = "192.168.1.50"
GUEST_IP: str = "192.168.1.98"
BURST_TICKS: int = 3  # one frame three ticks long, as after a slow frame
HALF_TICK_NS: int = TICK_NS // 2  # a frame shorter than a tick, as at 120 frames per second
QUARTER_TICK_NS: int = TICK_NS // 4  # what a frame a quarter longer than a tick leaves for the next one
SLOW_FRAME_TICKS: int = 5  # a slow first frame, longer than the delay, so the drawn moment falls between two states
SHORT_MATCH_FRAMES: int = 20  # a third of a second, one tick per frame
LONG_MATCH_FRAMES: int = 90  # three seconds, two ticks per frame
PAIR_TICKS: int = 2  # ticks per frame when each side must send a pair the wire can swap
CHARGE_TICK: int = 2  # when the guest starts to charge
RELEASE_TICK: int = 10  # and lets go
LOSE_EVERY: int = 3  # one datagram in three is lost, both ways
GUEST_SEAT: int = 1  # the host plays seat 0

Script = Mapping[int, Sequence[Callable[[int], Command]]]
```

- `MATCH_NUMBER` e `OTHER_MATCH` são o número desta partida e o da anterior ([`match.md`](../party/net/match.md)). O segundo serve para fazer chegar um datagrama atrasado de outra partida.
- Os IPs e as portas são só texto e números: nada liga a lado nenhum. Servem para apontar as portas de mentira, como a sala faz.
- `BURST_TICKS` é um frame com 3 ticks, como depois de um frame lento ([explicação do loop](../party/core/loop.md)).
- `HALF_TICK_NS` é o contrário: um frame com meio tick. O desenho corre a 120 frames por segundo sem vsync, ou ao ritmo do ecrã com ele (ADR 0059), e o tick a 60, por isso há frames em que não corre tick nenhum, e o desenho fica a meio entre dois estados. `//` é a divisão inteira.
- `QUARTER_TICK_NS` é o quarto de tick que sobra de um frame de um tick e um quarto. Com o meio tick do frame seguinte, faz três quartos: esse frame não corre tick nenhum.
- `SLOW_FRAME_TICKS` é um primeiro frame lento, de 5 ticks. Com 5 estados, o convidado desenha 3 ticks atrás do 5, entre o 2 e o 3. Com 3 ou menos, ficava parado no primeiro estado, e o teste não via se o desenho andou.
- O teste importa também o `PLAYOUT_DELAY_TICKS`, a reserva de 3 ticks do convidado ([`remote_state.md`](../party/net/remote_state.md)), para o limite do atraso não ser um número solto.
- `LOSE_EVERY = 3` perde um datagrama em cada três, nos dois sentidos: 33%, muito acima dos 0 a 2% medidos no hotspot (ADR 0007). É de propósito: se o código aguenta isto, aguenta a rede real.
- `GUEST_SEAT` é o lugar do convidado no anfitrião: o 1. O anfitrião joga no 0.
- `Script` é um **alias de tipo**: um nome curto para um tipo comprido ([bases: Variáveis e type hints](../../bases.md#variáveis-e-type-hints)). Lê-se "um dicionário de tick para uma lista de funções que, dado o tick, fazem um comando". É o guião do jogador de teste.

### O jogador com guião e o hóquei que regista

**Problema:** o teste tem de decidir o que o convidado carrega em cada tick, e de ver o que chegou ao minijogo do anfitrião, no lugar do convidado.

```python
class _Scripted:
    """A player that does, at each of its ticks, what the test wrote down for it."""

    def __init__(self, script: Script | None = None) -> None:
        self._script: Script = {} if script is None else script

    def poll(self, tick: int, state: State[Any]) -> list[Command]:
        return [make(tick) for make in self._script.get(tick, ())]


class _Recorder:
    """The hockey, writing down what the guest's seat wanted at each tick."""

    def __init__(self) -> None:
        self._hockey: HockeySimulation = HockeySimulation()
        self.guest_moves: list[float] = []  # move_x of each tick
        self.guest_releases: int = 0  # ticks in which a charge was let go

    def initial_state(self) -> HockeyState:
        return self._hockey.initial_state()

    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> HockeyState:
        self.guest_moves.append(intents[GUEST_SEAT].move_x)
        if intents[GUEST_SEAT].released:
            self.guest_releases += 1
        return self._hockey.update(tick, intents, dt)
```

- `_Scripted` cumpre o contrato `Controller` ([explicação](../party/core/controller.md)), como o teclado. Em cada tick, procura no guião as funções desse tick e chama cada uma com o tick, para o comando levar o tick certo. Sem nada no guião, devolve uma lista vazia: o jogador está parado.
- O guião guarda funções, e não comandos já feitos, porque o tick de cada comando só se sabe quando o `poll` corre. `lambda tick: Release(tick)` é uma função pequena, sem nome, que faz um `Release` com o tick que lhe derem.
- `_Recorder` cumpre o contrato `Simulation` do loop ([explicação](../party/core/loop.md)) e embrulha o hóquei verdadeiro: composição, e não herança, porque o `update` dos minijogos não se redefine (ADR 0021). Antes de passar o tick ao hóquei, regista a intenção do lugar 1: o `move_x` e se houve disparo.
- Assim, o teste vê o que o minijogo recebeu, depois de tudo o que a rede fez pelo caminho.

### O fio de mentira

**Problema:** o UDP perde datagramas e pode trocar-lhes a ordem (P8 p.11), e o teste tem de provocar as duas coisas quando quer, sempre da mesma maneira.

```python
class _Wire:
    """Carries what each port sent to the other one, once per frame, as UDP may (P8 p.11): with
    `lose_every`, one datagram in that many is lost; with `swap`, each pair left comes swapped.
    It counts both, so a test can check that its network really lost and swapped."""

    def __init__(self, host: FakePort, guest: FakePort, lose_every: int = 0, swap: bool = False) -> None:
        self._ends: tuple[tuple[FakePort, FakePort], ...] = ((host, guest), (guest, host))
        self._lose_every: int = lose_every
        self._swap: bool = swap
        self._count: int = 0
        self.lost: int = 0
        self.swapped: int = 0  # pairs

    def carry(self) -> None:
        for source, target in self._ends:
            kept: list[bytes] = []
            for datagram in source.sent:
                self._count += 1
                if self._lose_every and not self._count % self._lose_every:
                    self.lost += 1
                else:
                    kept.append(datagram)
            source.sent.clear()
            if self._swap:
                for index in range(0, len(kept) - 1, 2):
                    kept[index], kept[index + 1] = kept[index + 1], kept[index]
                    self.swapped += 1
            target.inbox.extend(kept)
```

- O fio liga as duas portas de mentira ([`doubles.md`](doubles.md)). Em cada `carry`, tira o que cada porta mandou (`sent`) e põe-no na caixa de entrada da outra (`inbox`), nos dois sentidos.
- **Perdas:** conta cada datagrama. `self._count % self._lose_every` é o resto da divisão; quando dá 0, o datagrama é o terceiro, o sexto, o nono..., e perde-se. Sem `lose_every` (0), não se perde nada.
- **Trocas:** com `swap`, troca cada par do que sobrou: o 1.º com o 2.º, o 3.º com o 4.º. `range(0, len(kept) - 1, 2)` anda de dois em dois. A linha `kept[index], kept[index + 1] = kept[index + 1], kept[index]` troca dois elementos numa só linha: o lado direito calcula-se primeiro.
- **Conta o que fez**, em `lost` e em `swapped`. Uma primeira versão deste teste corria um tick por frame: cada lado mandava um datagrama por `carry`, e não havia par para trocar. O teste passava sem nunca trocar nada. Agora corre dois ticks por frame, e confere que houve perdas e trocas. Sem esta conferência, a premissa do teste podia voltar a desaparecer sem ninguém dar por isso.
- É **determinístico**: perde e troca sempre os mesmos. Um fio ao calhas dava testes que falhavam de vez em quando, sem se saber porquê.

### Os auxiliares e o `setUp`

**Problema:** cada teste precisa das duas portas apontadas uma à outra, como a sala as deixa, e de um anfitrião e um convidado da mesma partida.

```python
def _ports() -> tuple[FakePort, FakePort]:
    """The two PCs' ports, aimed at each other as the room leaves them."""
    host, guest = FakePort(HOST_PORT), FakePort(GUEST_PORT)
    host.aim((GUEST_IP, GUEST_PORT))
    guest.aim((HOST_IP, HOST_PORT))
    return host, guest


class RemoteMatchTest(unittest.TestCase):
    def setUp(self) -> None:
        self.host_port, self.guest_port = _ports()
        self.recorder: _Recorder = _Recorder()

    def _host(self) -> HostMatch[HockeyState]:
        return HostMatch(self.recorder, _Scripted(), self.host_port, MATCH_NUMBER)

    def _guest(self, script: Script | None = None) -> GuestMatch[HockeyState]:
        return GuestMatch(_Scripted(script), HockeySimulation().initial_state(), self.guest_port, MATCH_NUMBER)
```

- `_ports` faz o que a sala faz quando o lobby abre: aponta cada porta ao outro PC ([`session.md`](../party/net/session.md)).
- O anfitrião corre o `_Recorder`, com um jogador parado no lugar 0. O convidado recebe o estado inicial do hóquei, o mesmo nos dois PCs, e o guião do teste.
- Os dois usam o mesmo número de partida, combinado no lobby no jogo a sério.

### O que cada lado manda

**Problema:** o anfitrião tem de mandar cada estado novo, com o número da partida à frente, e o convidado tem de mandar alguma coisa em cada tick, mesmo parado.

```python
    def test_the_host_sends_each_new_state_after_the_match_number(self) -> None:
        host = self._host()
        self.assertEqual(host.advance(BURST_TICKS * TICK_NS), BURST_TICKS)
        header = match_header(MATCH_NUMBER)
        self.assertTrue(all(datagram.startswith(header) for datagram in self.host_port.sent))
        ticks = [HockeyState.unpack(datagram[len(header):]).tick for datagram in self.host_port.sent]
        self.assertEqual(ticks, [1, 2, 3])
        self.assertEqual([state.tick for state in host.frame_states], [1, 2, 3])

    def test_an_idle_guest_still_sends_the_match_number_every_tick(self) -> None:
        guest = self._guest()
        guest.advance(BURST_TICKS * TICK_NS)
        self.assertEqual(self.guest_port.sent, [match_header(MATCH_NUMBER)] * BURST_TICKS)

    def test_before_any_state_the_guest_draws_the_first_one(self) -> None:
        guest = self._guest()
        guest.advance(TICK_NS)
        initial = HockeySimulation().initial_state()
        self.assertEqual((guest.previous, guest.current, guest.alpha), (initial, initial, 0.0))
        self.assertEqual(list(guest.frame_states), [])
```

- **O primeiro** dá ao anfitrião um frame de 3 ticks. Saem 3 datagramas, um por estado, todos a começar pelo número da partida. `datagram[len(header):]` corta o número e deixa os bytes do estado, que o `HockeyState.unpack` lê ([explicação](../party/net/remote_state.md)). Os ticks são 1, 2 e 3, por ordem. Um frame lento não junta estados num datagrama (ADR 0027).
- `all(...)` dá verdadeiro se a condição se cumprir para todos os elementos.
- **O segundo** dá 3 ticks a um convidado parado. Manda 3 datagramas só com o número da partida. É este datagrama de presença que deixa o anfitrião distinguir um jogador parado de um PC que saiu (ADR 0031). Sem ele, um convidado que ainda não carregou em nada não mandava nada, porque o `CommandSender` devolve `b""` quando não tem o que dizer, e ficar 3 s parado no início parecia uma queda.
- `[x] * 3` é uma lista com o mesmo elemento três vezes.
- **O terceiro** confere o que o convidado desenha antes de chegar qualquer estado: o estado inicial, igual nos dois PCs. Assim, o primeiro frame já tem o que desenhar.

### A partida de ponta a ponta

**Problema:** com os dois lados ligados, o jogador do convidado tem de chegar ao lugar 1 do anfitrião, e o convidado tem de desenhar os estados do anfitrião um pouco atrás.

```python
    def test_over_a_clean_wire_the_guest_plays_seat_1_and_draws_the_hosts_states(self) -> None:
        host, guest = self._host(), self._guest({1: (lambda tick: Move(tick, 1.0, 0.0),)})
        wire = _Wire(self.host_port, self.guest_port)
        for _ in range(SHORT_MATCH_FRAMES):
            host.advance(TICK_NS)
            guest.advance(TICK_NS)
            wire.carry()
        self.assertEqual(self.recorder.guest_moves[-1], 1.0)
        self.assertTrue(0 < guest.current.tick < host.current.tick)
        self.assertLessEqual(guest.previous.tick, guest.current.tick)
        self.assertFalse(host.peer_silent or guest.peer_silent)
```

- O convidado carrega para a direita no tick 1. Passam 20 frames, um tick cada, com o fio sem perdas.
- No fim, o lugar 1 do anfitrião anda para a direita: o comando atravessou o fio e entrou pelo `NetworkController` ([explicação](../party/net/remote_commands.md)).
- O convidado desenha um estado depois do inicial e antes do mais recente do anfitrião. É a reserva de 3 ticks do `RemoteStates` (ADR 0027).
- Nenhum dos dois acha que a ligação caiu.

**Problema:** o momento desenhado do convidado tem de andar um tick em cada tick. Se andasse um por frame, num frame de 2 ticks ficava cada vez mais para trás, e o teste de cima não o via.

```python
    def test_over_a_clean_wire_the_guest_stays_within_the_delay_and_one_frame(self) -> None:
        host, guest = self._host(), self._guest()
        wire = _Wire(self.host_port, self.guest_port)
        lags: list[int] = []
        for _ in range(LONG_MATCH_FRAMES):
            host.advance(PAIR_TICKS * TICK_NS)
            guest.advance(PAIR_TICKS * TICK_NS)
            wire.carry()
            lags.append(host.current.tick - guest.current.tick)
        # the delay, and the frame the wire holds each datagram: the drawn moment moves on every tick, not every frame
        self.assertLessEqual(max(lags), PLAYOUT_DELAY_TICKS + PAIR_TICKS)
```

- Correm 90 frames de 2 ticks, com o fio sem perdas. Em cada frame, `lags` guarda quantos ticks o convidado desenha atrás do anfitrião.
- **O limite tem duas partes.** A reserva, 3 ticks, que o convidado guarda de propósito (ADR 0027). E o frame que o fio segura cada datagrama: o `carry` só leva no fim do frame o que os dois mandaram, e isso vale 2 ticks. Medido: o atraso fica em 4 ticks, um a menos do que o limite, porque o estado desenhado é o que vem logo a seguir ao momento desenhado.
- Um mutante prova que o teste serve: com o `RemoteStates.advance` chamado uma vez por frame, o atraso cresce até o convidado recomeçar, e passa do limite.

**Problema:** num frame mais curto do que um tick, não corre tick nenhum. Os dois lados têm de desenhar a meio caminho entre dois estados, e o convidado não pode voltar a dar os estados do frame anterior.

```python
    def test_a_frame_shorter_than_a_tick_runs_none_and_draws_between_two_states_on_both_pcs(self) -> None:
        host, guest = self._host(), self._guest()
        wire = _Wire(self.host_port, self.guest_port)
        for _ in range(SHORT_MATCH_FRAMES):
            host.advance(TICK_NS)
            guest.advance(TICK_NS)
            wire.carry()
        self.assertTrue(guest.frame_states)  # a frame with a tick passes that tick's state
        self.assertEqual((host.advance(HALF_TICK_NS), guest.advance(HALF_TICK_NS)), (0, 0))
        self.assertAlmostEqual(host.alpha, HALF_TICK_NS / TICK_NS)
        self.assertAlmostEqual(guest.alpha, HALF_TICK_NS / TICK_NS)
        self.assertEqual(list(guest.frame_states), [])  # each state once: none again in a frame with no tick
```

- Primeiro, 20 frames de um tick, para a partida estar a correr. No último, o convidado passou um estado (`frame_states` não está vazio).
- Depois, um frame de meio tick nos dois lados. Os dois devolvem 0: não correu tick nenhum.
- **O `alpha` vale meio.** É a fração de tick que ficou por correr, e diz ao desenho onde ficar entre o estado anterior e o atual (Double Buffer, P4 p.23; [`loop.md`](../party/core/loop.md)). `assertAlmostEqual` compara números com vírgula sem exigir todos os dígitos, porque uma conta com vírgula pode falhar na última casa ([bases: Testes com unittest](../../bases.md#testes-com-unittest)).
- **O convidado não dá os estados outra vez.** Num frame sem tick, `frame_states` fica vazio. Se a lista não fosse limpa, o ecrã tocava duas vezes os sons dos estados do frame anterior.
- Três mutantes provam que o teste serve: o `alpha` do anfitrião sempre 0, o do convidado sempre 0, e a lista limpa só nos frames com tick. Com qualquer um deles, o teste falha.

**Problema:** com perdas e trocas, um disparo do convidado tem de contar uma vez no anfitrião, e o convidado tem de mostrar os estados por ordem, cada um uma vez, sem a imagem andar para trás.

```python
    def test_with_losses_and_swaps_a_release_reaches_the_host_once_and_states_play_in_order(self) -> None:
        script: Script = {
            CHARGE_TICK: (lambda tick: Charge(tick),),
            RELEASE_TICK: (lambda tick: Release(tick),),
        }
        host, guest = self._host(), self._guest(script)
        wire = _Wire(self.host_port, self.guest_port, lose_every=LOSE_EVERY, swap=True)
        played: list[int] = []
        drawn: list[int] = []
        for _ in range(LONG_MATCH_FRAMES):
            host.advance(PAIR_TICKS * TICK_NS)
            guest.advance(PAIR_TICKS * TICK_NS)
            wire.carry()
            played.extend(state.tick for state in guest.frame_states)
            drawn.append(guest.current.tick)
        self.assertGreater(wire.lost, 0)
        self.assertGreater(wire.swapped, 0)
        self.assertEqual(self.recorder.guest_releases, 1)
        self.assertEqual(played, sorted(set(played)))  # each once, in order
        self.assertEqual(drawn, sorted(drawn))  # the picture never goes back
        self.assertGreater(drawn[-1], 0)
        self.assertFalse(host.peer_silent or guest.peer_silent)
```

- É o teste principal. O convidado carrega no tick 2 e larga no tick 10. O fio perde um datagrama em três e troca cada par. Correm 90 frames de 2 ticks: 3 s.
- Com 2 ticks por frame, cada lado manda 2 datagramas por `carry`, e o fio tem um par para trocar. As duas primeiras conferências provam que houve perdas e trocas.
- **O disparo conta uma vez.** O `Release` vai repetido em todos os datagramas do segundo seguinte ([explicação](../party/net/remote_commands.md)). Perder um em três não o perde, e a marca de água do anfitrião não o deixa entrar duas vezes, mesmo com os datagramas trocados.
- **Os estados tocam por ordem, cada um uma vez.** `played` junta os ticks dos estados que o convidado passou em cada frame. `sorted(set(played))` tira os repetidos (`set`) e ordena: se for igual a `played`, não havia repetidos nem trocas.
- **A imagem nunca anda para trás.** `drawn` guarda o tick desenhado em cada frame. Se estiver por ordem, nunca voltou atrás.
- `drawn[-1] > 0` confirma que o convidado chegou a desenhar estados do anfitrião, para o teste não passar com uma imagem parada no início.
- Um mutante prova que o teste apanha uma troca mal tratada: com o `RemoteStates` a pôr no fim, em vez de no sítio, um estado fora de ordem, este teste falha. Na versão de um tick por frame, sem trocas, o mesmo mutante passava.

**Problema:** o que já estava na porta quando o frame começou tem de entrar no tick desse frame, nos dois lados, e não só no frame seguinte.

```python
    def test_what_waits_at_the_port_before_a_frame_reaches_that_frames_tick(self) -> None:
        host = self._host()
        self.host_port.inbox.append(match_header(MATCH_NUMBER) + Move(1, 1.0, 0.0).pack())
        host.advance(TICK_NS)
        self.assertEqual(self.recorder.guest_moves, [1.0])  # the guest's move of tick 1, in tick 1
        guest = self._guest()
        self.guest_port.inbox.extend(self.host_port.sent)  # the host's state of tick 1
        guest.advance(TICK_NS)
        self.assertEqual(guest.current.tick, 1)
```

- No anfitrião: um `Move` desta partida espera na porta. No tick desse frame, o lugar 1 já anda para a direita. Se o anfitrião lesse a porta depois dos ticks, o comando só entrava no frame seguinte, mais 16,7 ms de atraso em cada comando.
- No convidado: o estado do tick 1, que o anfitrião acabou de mandar, espera na porta. Nesse frame, o convidado já o desenha.
- Um mutante prova o lado do anfitrião: com a porta lida depois dos ticks, o teste falha. É a ordem que a P8 Expanded p.28 pede: ler, e só depois avançar o tick.

**Problema:** o convidado tem de dizer ao buffer onde começa cada frame. Sem isso, depois dos primeiros estados, o desenho ficava parado à espera de um estado mais novo, ou só andava aos saltos de recomeços.

```python
    def test_after_its_first_states_the_guest_moves_on_in_the_next_frame_without_a_newer_one(self) -> None:
        host, guest = self._host(), self._guest()
        host.advance(PAIR_TICKS * TICK_NS)  # the host's first frame: the states of ticks 1 and 2
        self.guest_port.inbox.extend(self.host_port.sent)
        guest.advance(TICK_NS)  # it starts over, 3 ticks behind 2
        for _ in range(PLAYOUT_DELAY_TICKS - 1):  # nothing more comes, yet each frame moves it a tick: to 1
            guest.advance(TICK_NS)
        self.assertEqual((guest.previous.tick, guest.current.tick), (1, 2))
```

- O anfitrião corre um frame de 2 ticks e manda os estados 1 e 2. O convidado lê-os os dois no primeiro frame e recomeça 3 ticks atrás do 2: o momento desenhado fica no -1.
- Depois, nada mais chega, como se os estados seguintes se atrasassem. Mesmo assim, cada frame anda um tick, e ao fim de 2 o desenho vai do 1 para o 2.
- Prova a ligação entre as duas classes: o `GuestMatch` chama o `begin_frame` ([explicação](../party/net/remote_match.md)). Sem a chamada, ou com o buffer antigo, que esperava por um estado mais novo, o desenho ficava no -1 e o teste via o 1 parado, `(1, 1)`. Foi o que deu antes da correção.

**Problema:** o `begin_frame` tem de vir antes dos ticks de cada frame, mesmo num frame sem nenhum. Noutro sítio, o desenho anda nos ticks em atraso de um frame lento, ou o `alpha` fica parado.

```python
    def test_a_slow_first_frame_draws_the_delay_behind_the_newest_state(self) -> None:
        host, guest = self._host(), self._guest()
        host.advance(SLOW_FRAME_TICKS * TICK_NS)  # the states of ticks 1 to 5
        self.guest_port.inbox.extend(self.host_port.sent)
        guest.advance(SLOW_FRAME_TICKS * TICK_NS)  # the first tick starts it over, 3 behind 5; the others stand still
        self.assertEqual((guest.previous.tick, guest.current.tick, guest.alpha), (2, 3, 0.0))

    def test_alpha_moves_the_picture_from_the_frame_after_a_start_over_even_with_no_tick(self) -> None:
        host, guest = self._host(), self._guest()
        host.advance(SLOW_FRAME_TICKS * TICK_NS)  # the states of ticks 1 to 5
        self.guest_port.inbox.extend(self.host_port.sent)
        guest.advance(TICK_NS + QUARTER_TICK_NS)  # one tick, which starts it over at 2, and a quarter left over
        self.assertEqual((guest.previous.tick, guest.current.tick, guest.alpha), (2, 3, 0.0))  # alpha does not move it
        self.assertEqual(guest.advance(HALF_TICK_NS), 0)  # the next frame runs no tick...
        self.assertEqual((guest.previous.tick, guest.current.tick), (2, 3))
        self.assertAlmostEqual(guest.alpha, (QUARTER_TICK_NS + HALF_TICK_NS) / TICK_NS)  # ...but alpha moves it
```

- **O primeiro:** o primeiro frame do convidado é lento e corre 5 ticks seguidos. O primeiro tick apanha os 5 estados e recomeça 3 ticks atrás do 5, no 2. Os outros 4 não trazem tempo, e o desenho fica no 2, entre o 2 e o 3, com o `alpha` a 0. Se o `begin_frame` estivesse dentro do ciclo dos ticks, o 2.º tick soltava o desenho, e no fim do frame ele estava no 6, para lá do mais novo: o teste via o 5 parado, `(5, 5, 0.0)`.
- **O segundo:** o frame do recomeço tem um tick e um quarto. O tick recomeça no 2, e sobra um quarto de tick para o `alpha`. Nesse frame, o `alpha` não mexe no desenho, porque os ticks do frame do recomeço não trazem tempo. O frame seguinte tem meio tick e não corre tick nenhum, como a 120 frames por segundo. Mesmo assim, já é outro frame, e o `alpha`, três quartos de tick, mexe no desenho.
- **Os mutantes da chamada.** Correram-se com a chamada em três sítios errados, um de cada vez, em memória, sem mudar o código do repositório. Dentro do ciclo dos ticks, falham os dois testes. Só quando o frame tem ticks, o segundo falha: o frame sem tick não chama o `begin_frame`, e o `alpha` fica parado. Depois dos ticks, também o segundo falha, mas na primeira verificação: o `begin_frame` vinha antes do `frame`, e o `alpha` já mexia no frame do próprio recomeço. É por isso que o frame do recomeço deixa sobrar um quarto de tick. Com o `alpha` a 0, este mutante passava nos dois testes.

**Problema:** um datagrama atrasado da partida anterior não pode mexer no jogador do convidado.

```python
    def test_a_late_datagram_of_the_match_before_moves_nothing(self) -> None:
        host = self._host()
        self.host_port.inbox.append(match_header(OTHER_MATCH) + Move(1, 1.0, 0.0).pack())
        host.advance(TICK_NS)
        self.assertEqual(self.recorder.guest_moves, [0.0])
```

- O teste põe na porta do anfitrião um `Move` para a direita, com o número da partida anterior. No tick seguinte, o lugar 1 continua parado: o `NetworkController` deita fora o datagrama de outra partida.

### A queda pelo silêncio

**Problema:** o UDP não tem ligação que caia, e o único sinal de que o outro PC saiu é deixar de chegar datagramas. 3 s de silêncio contam como queda; menos, não.

```python
    def test_silence_from_the_other_pc_means_the_connection_fell(self) -> None:
        for name, make in (("host", self._host), ("guest", self._guest)):
            with self.subTest(name):
                self.host_port.inbox.clear()
                self.guest_port.inbox.clear()
                match = make()
                match.advance(PEER_SILENCE_NS - 1)
                self.assertFalse(match.peer_silent)
                match.advance(1)
                self.assertTrue(match.peer_silent)

    def test_any_datagram_from_the_other_pc_starts_the_silence_again(self) -> None:
        for name, make, port in (("host", self._host, self.host_port), ("guest", self._guest, self.guest_port)):
            with self.subTest(name):
                match = make()
                match.advance(PEER_SILENCE_NS - 1)
                port.inbox.append(match_header(OTHER_MATCH))  # even of another match: the PC is there
                match.advance(1)
                match.advance(PEER_SILENCE_NS - 1)
                self.assertFalse(match.peer_silent)

    def test_once_fallen_the_connection_stays_fallen(self) -> None:
        host = self._host()
        host.advance(PEER_SILENCE_NS)
        self.host_port.inbox.append(match_header(MATCH_NUMBER))
        host.advance(TICK_NS)
        self.assertTrue(host.peer_silent)
```

- `subTest` corre o mesmo teste duas vezes, para o anfitrião e para o convidado, e diz qual falhou. Os dois lados usam a mesma regra (`PeerSilence`, [explicação](../party/net/remote_match.md)).
- **O primeiro** mede a fronteira exata: 1 ns antes dos 3 s, ainda não caiu; com mais 1 ns, caiu. Um frame de quase 3 s é possível: é o que mede um PC com a janela presa. O loop só corre os ticks de 250 ms, mas o silêncio conta o tempo real.
- **O segundo** prova que qualquer datagrama recomeça a contagem, até um de outra partida: diz que o outro PC está lá. Depois dele, mais quase 3 s de silêncio ainda não chegam.
- **O terceiro** prova que a queda é para sempre. Depois de cair, um datagrama que chegue não a desfaz: o ecrã já disse «A ligação caiu.», e voltar atrás confundia o jogador.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| TCP e UDP: o UDP não tem ligação nem reenvia o que se perde | P8 p.11 | o `_Wire` perde e troca datagramas; a queda vê-se pelo silêncio |
| Command: o pedido como objeto | P4 pp.3–7 | o `_Scripted` devolve comandos, e o anfitrião recebe-os no lugar 1 como de outro controlador |
| Game Loop: ler o input, atualizar, desenhar | P4 p.24 | cada `advance` da partida é uma volta do ciclo, um frame |
| Autoridade do anfitrião | P8 Expanded p.30 | o anfitrião corre o hóquei; o convidado só manda comandos e desenha |
| Timeout como decisão de política | P8 Expanded p.43 | os 3 s de `PEER_SILENCE_NS`, testados na fronteira |

Fora dos slides: o passo fixo com acumulador, em que um frame lento corre vários ticks seguidos (`advance(BURST_TICKS * TICK_NS)` corre 3 e manda 3 estados; Nystrom, "Game Loop", e Fiedler, "Fix Your Timestep!", [explicação do loop](../party/core/loop.md)); os duplos de teste, o `subTest`, os alias de tipo, as `lambda` e os mutantes.

## O que dizer na defesa

- "A partida em rede testa-se sem sockets: duas portas de mentira e um fio que perde um datagrama em três e troca cada par. Com isso, o disparo do convidado conta uma vez no anfitrião, e a imagem do convidado nunca anda para trás."
- "O fio conta o que perdeu e trocou, e o teste confere-o. Uma primeira versão nunca trocava nada, porque cada lado mandava um datagrama por vez, e passava na mesma. Um mutante mostrou a diferença."
- "A queda testa-se na fronteira: 1 ns antes dos 3 s ainda não caiu, 1 ns depois caiu, e qualquer datagrama recomeça a contagem."

## Perguntas que o docente pode fazer

1. **Porque perder um datagrama em três, se no hotspot se perde 0 a 2%?** Para pôr o código muito pior do que a rede real. Se o disparo conta uma vez com 33% de perdas, conta com 2%.
2. **As trocas do fio são realistas?** São o caso mais simples: dois datagramas seguidos que chegam ao contrário. Chega para provar a marca de água do anfitrião e a ordem da reserva do convidado. Atrasos maiores testam-se no `test_remote_state.md` e no `test_remote_commands.md`, peça a peça, e na rede real no ensaio da #23.
3. **Porque é que o fio não perde ao calhas?** Porque um teste ao calhas pode passar hoje e falhar amanhã com o mesmo código. Com perdas fixas, uma falha repete-se sempre, e pode-se procurar a causa.
4. **Como sabem que o teste das trocas troca mesmo alguma coisa?** O fio conta as trocas, e o teste confere que houve. Foi assim que se apanhou a primeira versão, que corria um tick por frame e nunca tinha um par para trocar. Um mutante confirma: com os estados fora de ordem postos no fim da reserva, o teste falha.
5. **Porque testam o silêncio com um frame de quase 3 s, e não com 180 frames?** Porque o silêncio conta o tempo real, e não os ticks. Um frame longo é o caso difícil: o loop só corre 250 ms de ticks, mas o tempo passou todo. O datagrama que chegou durante esse frame já está na porta, e conta: por isso a partida lê a porta antes de contar o silêncio.
6. **Porque é que um datagrama de outra partida recomeça a contagem?** Porque a pergunta é "o outro PC está lá?", e não "esta partida está viva?". Um datagrama da partida anterior diz que o PC está lá. O conteúdo dele vai fora na mesma.
7. **O que é um mutante, e para que serve?** É uma cópia do código com um erro posto de propósito, como ler a porta depois dos ticks. Se os testes passam na mesma, não protegem aquela linha. A revisão encontrou quatro mutantes que passavam, e daí vieram três testes novos: agora cada mutante faz falhar um teste. Correram-se à parte, sem mudar o código do repositório.
8. **Isto testa o ecrã?** Não. Aqui testa-se a partida: o que cada lado manda, recebe e desenha. O ecrã da partida em rede testa-se em [`test_screens.md`](test_screens.md), e os dois PCs inteiros, do lobby ao fim, em [`test_app.md`](test_app.md).
