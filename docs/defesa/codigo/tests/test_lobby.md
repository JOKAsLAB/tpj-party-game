# `tests/test_lobby.py`

**Em resumo:** estes testes provam as regras do lobby sem rede nenhuma. Uma ligação falsa leva as mensagens de um lado ao outro, e o teste decide o que chega, quando e por que ordem, também os casos que uma rede real raramente dá. O tempo também é o teste que o dá: o prazo de 5 s prova-se sem esperar 5 s.

São 61 testes: 12 das mensagens, 2 da caixa dos lançamentos, 6 do leitor que corta o fluxo, 37 do lobby e 4 dos números de partida. Correm com `python -m unittest tests.test_lobby`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)).

## O código, bloco a bloco

### As constantes

**Problema:** os testes precisam de portas, números de partida e durações com nome, e de saber o tamanho certo de cada mensagem sem o perguntar ao próprio módulo.

```python
UDP_PORT: int = 50123  # any port the system could give
HOST_PORT: int = 50124  # where the host takes the guest's commands; any will do
GUEST_PORT: int = 50125  # where the guest takes the host's states; any will do
FIRST_NUMBER: int = 41  # the host's first match number; the game draws it at random
GUEST_FIRST_NUMBER: int = 200  # the guest PC's own first number, which it would give if it hosted
FRAME_NS: int = TICK_NS  # a frame as long as one tick of the game loop
LONG_SILENCE_NS: int = 10 * JOIN_TIMEOUT_NS  # a player who takes long to say yes
EVERY_MESSAGE: tuple[Message, ...] = (
    Join(UDP_PORT), Welcome(MinigameId.HOCKEY, UDP_PORT), Ready(), Start(7, 4_000_000_000), Leave(), Throw(7, -1.5, 0.5),
)
EXPECTED_SIZES: dict[type, int] = {Join: 8, Welcome: 4, Ready: 1, Start: 6, Leave: 1, Throw: 10}
AIM, CHARGE = -1.25, 0.5  # a throw's values that float32 keeps exact, so they come back equal
UNKNOWN_TYPE: int = 0  # no message starts with it
STATE_BYTES_AND_VERSION: tuple[int, int, int, int] = (51, 1467, 110, 5)
```

- As portas e os números são valores quaisquer, com nome. As duas portas do lobby são diferentes, para um teste ver que cada lado ficou com a porta do outro, e não com a sua.
- `GUEST_FIRST_NUMBER` é o contador do PC do convidado, que ele usaria se criasse a sala. É diferente do do anfitrião, para os testes verem que número conta quando os papéis trocam.
- `FRAME_NS` é a duração de um frame nos testes: um tick do game loop, cerca de 16,7 ms (`TICK_NS`, de `party/core/loop.py`).
- `LONG_SILENCE_NS` são 50 s, dez vezes o prazo: um jogador que leva muito tempo a dizer sim. Os testes usam-no para provar que, depois de os dois se conhecerem, o silêncio não acaba a sala.
- `EVERY_MESSAGE` tem uma mensagem de cada tipo, para os testes que passam por todas.
- `EXPECTED_SIZES` são os tamanhos escritos à mão, e não tirados do módulo: se o módulo tivesse um formato errado, um teste que usasse o mesmo formato concordava com ele.
- `UNKNOWN_TYPE` é um byte que não é de nenhuma mensagem.
- `STATE_BYTES_AND_VERSION` junta o tamanho do estado do hóquei, o da Pinta (que vai pela rede desde a #32), o da petanca (desde a #39) e a versão do protocolo que os fala. A #32 subiu a versão para 3, porque o `Start` passou a levar a semente (6 bytes em vez de 2); a #39 para 4, com a mensagem `Throw`; a #44 para 5, com os bits de choque da petanca. Nessa, o tamanho não mudou: o byte dos eventos ganhou valores que um jogo antigo recusa. O teste não apanha uma mudança assim, por isso a versão subiu à mão, com o tuplo. Estão juntos de propósito: quem mudar um tem de olhar para o outro.
- `AIM` e `CHARGE` são valores que um `float32` guarda exatos (−1,25 e 0,5 são somas de potências de 2), para o lançamento voltar igual depois de ir pelos bytes.

### As mensagens: `MessageTest`

**Problema:** cada mensagem tem de passar a bytes e voltar igual, com o tamanho certo, e o que não for deste jogo tem de dar erro em vez de virar uma mensagem.

```python
class MessageTest(unittest.TestCase):
    def test_every_message_comes_back_the_same(self) -> None:
        for message in EVERY_MESSAGE:
            with self.subTest(message=message):
                self.assertEqual(unpack_from(pack(message), 0), message)

    def test_sizes(self) -> None:
        for message in EVERY_MESSAGE:
            with self.subTest(message=message):
                self.assertEqual(len(pack(message)), EXPECTED_SIZES[type(message)])

    def test_a_message_is_read_at_its_offset(self) -> None:
        data = pack(Ready()) + pack(Start(200))
        self.assertEqual(unpack_from(data, 1), Start(200))

    def test_join_of_another_program_or_version_is_refused(self) -> None:
        for magic, version in ((b"HTTP", VERSION), (MAGIC, VERSION + 1)):
            with self.subTest(magic=magic, version=version), self.assertRaises(ValueError):
                unpack_from(JOIN.pack(MessageType.JOIN, magic, version, UDP_PORT), 0)

    def test_a_new_state_format_comes_with_a_new_version(self) -> None:
        """With the same version, an old game would join and drop every state of the new size."""
        sizes = (HockeyState.packed_size(), PaintState.packed_size(), PetanqueState.packed_size())
        self.assertEqual((*sizes, VERSION), STATE_BYTES_AND_VERSION)

    def test_unknown_type_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            unpack_from(bytes([UNKNOWN_TYPE]), 0)

    def test_unknown_minigame_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            unpack_from(struct.pack("!BBH", MessageType.WELCOME, 0, UDP_PORT), 0)

    def test_ports_out_of_range_are_refused(self) -> None:
        for port in (0, 65536):
            with self.subTest(port=port), self.assertRaises(ValueError):
                Join(port)
            with self.subTest(port=port), self.assertRaises(ValueError):
                Welcome(MinigameId.HOCKEY, port)

    def test_port_zero_on_the_wire_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            unpack_from(JOIN.pack(MessageType.JOIN, MAGIC, VERSION, 0), 0)

    def test_a_start_carries_the_seed_of_the_matchs_arena(self) -> None:
        self.assertEqual(unpack_from(pack(Start(3, MAX_SEED)), 0), Start(3, MAX_SEED))
        self.assertEqual(Start(3).seed, 0)  # a match that draws nothing from a seed
        for seed in (-1, MAX_SEED + 1):
            with self.subTest(seed=seed), self.assertRaises(ValueError):
                Start(3, seed)

    def test_match_numbers_out_of_one_byte_are_refused(self) -> None:
        self.assertEqual(Start(255).match_number, 255)
        for number in (-1, 256):
            with self.subTest(number=number), self.assertRaises(ValueError):
                Start(number)
```

- `assertRaises(ValueError)` usado com `with` exige que o bloco lá dentro dê esse erro; se não der, o teste falha. Juntar o `subTest` e o `assertRaises` no mesmo `with` faz cada caso falhar à parte, com o seu valor.
- `test_every_message_comes_back_the_same`: cada mensagem passa a bytes e volta, igual. O `subTest` corre o mesmo teste com cada mensagem e, se falhar, diz com qual. Não vem dos slides.
- `test_sizes`: cada mensagem tem o tamanho esperado, de 1 a 10 bytes.
- `test_a_message_is_read_at_its_offset`: com um `Ready` e um `Start` seguidos, o `Start` lê-se a partir do byte 1. É o que o leitor do fluxo faz.
- `test_join_of_another_program_or_version_is_refused`: um `Join` com a marca `HTTP`, como mandaria outro programa, ou com outra versão, dá erro.
- `test_a_new_state_format_comes_with_a_new_version`: os tamanhos dos estados dos três minijogos e a versão têm de estar todos escritos à mão. Se alguém mudar o formato do estado e não subir a `VERSION`, este teste falha e lembra-o. Sem isso, um PC com o jogo antigo entrava na sala, e o convidado deitava fora todos os estados por terem o tamanho errado, com o ecrã parado. Entrou na #14, e verificou-se que falha com a versão 1.
- `test_unknown_type_is_refused` e `test_unknown_minigame_is_refused`: um tipo ou um minijogo que não existem dão erro. O `Welcome` com o minijogo 0 faz-se com o `struct` à mão, porque o jogo nunca o criaria.
- `test_ports_out_of_range_are_refused`: as portas 0 e 65536 dão erro, no `Join` e no `Welcome`.
- `test_port_zero_on_the_wire_is_refused`: a porta 0 também dá erro quando vem da rede, e não só quando o jogo cria a mensagem.
- `test_a_start_carries_the_seed_of_the_matchs_arena`: o `Start` com a maior semente (`MAX_SEED`, 32 bits) passa a bytes e volta igual. Sem semente, vale 0, para os minijogos que não tiram nada dela. Uma semente negativa ou acima dos 32 bits dá erro.
- `test_match_numbers_out_of_one_byte_are_refused`: o 255 serve; o -1 e o 256 dão erro.

### O leitor do fluxo: `MessageReaderTest`

**Problema:** o TCP pode partir as mensagens em qualquer sítio, ou juntar várias num `recv`. Cada forma de partir tem o seu teste.

```python
    def test_a_message_split_byte_by_byte_comes_out_once_whole(self) -> None:
        reader = MessageReader()
        data = pack(Join(UDP_PORT))
        for byte in data[:-1]:
            self.assertEqual(reader.feed(bytes([byte])), [])
        self.assertEqual(reader.feed(data[-1:]), [Join(UDP_PORT)])
```

- O caso mais partido possível: o `Join`, de 8 bytes, chega um byte de cada vez. Nos primeiros 7 não sai nada; no oitavo sai o `Join`, uma vez.
- `bytes([byte])` faz uns bytes com um byte só. `data[-1:]` é o último byte.

Os outros:

- `test_several_messages_in_one_recv_come_out_in_order`: as cinco mensagens num só `recv` saem as cinco, pela ordem.
- `test_two_messages_and_a_half_then_the_rest`: um `Ready`, um `Start` e metade de um `Welcome` dão as duas primeiras; o resto do `Welcome` dá o `Welcome`.
- `test_nothing_in_nothing_out`: zero bytes, zero mensagens.
- `test_an_invalid_byte_between_messages_stops_the_stream`: um `Ready` seguido de um byte inválido dá erro.
- `test_after_whole_messages_only_the_unfinished_one_waits`: três `Join` e cinco bytes do quarto dão três `Join`; os três bytes que faltam dão o quarto; e depois não sobra nada. Prova que o leitor apaga o que já leu e só guarda a mensagem por acabar.

### A ligação falsa: `FakeLink`

**Problema:** o lobby precisa de uma ligação, e uma ligação a sério precisa de sockets, de uma thread e de tempo. Para testar as regras, basta algo que cumpra o contrato `Link`.

```python
from tests.doubles import FakeLink
```

- O `FakeLink` é um **duplo de teste**: um objeto que faz o papel da ligação a sério. Nasceu neste ficheiro e passou para o `tests/doubles.py` quando os testes da sala e dos ecrãs também precisaram dele (passo 2 da #19). O código está explicado em [`doubles.md`](doubles.md).
- Duas ligações falsas apontam uma para a outra (`peer`). O que um lado manda vai para a caixa de entrada (`inbox`) do outro, depois de passar a bytes e voltar, como na rede.
- `sent` guarda o que cada lado mandou, e `broken` faz os envios falharem, como numa ligação que caiu. Os testes do lobby usam os dois.
- O teste é que decide quando cada lado lê: nada chega sozinho. Com uma ligação a sério, a ordem dependia das threads e da rede.

### O lobby: `LobbyTest`

**Problema:** cada teste precisa de uma sala nova, e muitos repetem os mesmos passos: ligar, conhecerem-se, dizer os dois sim. Alguns precisam de duas salas seguidas, com os mesmos contadores.

```python
class LobbyTest(unittest.TestCase):
    def setUp(self) -> None:
        self._new_room(MatchNumbers(FIRST_NUMBER), MatchNumbers(GUEST_FIRST_NUMBER))

    def _new_room(self, host_numbers: MatchNumbers, guest_numbers: MatchNumbers) -> None:
        """Two lobbies over a new connection, each PC with its game's counter."""
        self.host_link: FakeLink = FakeLink()
        self.guest_link: FakeLink = FakeLink()
        self.host_link.peer, self.guest_link.peer = self.guest_link, self.host_link
        self.host: HostLobby = HostLobby(self.host_link, HOST_PORT, MinigameId.HOCKEY, host_numbers)
        self.guest: GuestLobby = GuestLobby(self.guest_link, GUEST_PORT, guest_numbers)

    def _play_a_room(self, host_numbers: MatchNumbers, guest_numbers: MatchNumbers) -> tuple[int | None, int | None]:
        """A new room plays its first match; the number each side started."""
        self._new_room(host_numbers, guest_numbers)
        self._join()
        self._start()
        return self.host.match_number, self.guest.match_number

    def _connect(self) -> None:
        """The guest's link thread connected, as it reports to the loop."""
        self.guest_link.inbox.append(LinkEvent.CONNECTED)

    def _join(self) -> None:
        self._connect()
        self.guest.update(FRAME_NS)  # sends the Join
        self.host.update(FRAME_NS)  # answers with the Welcome
        self.guest.update(FRAME_NS)

    def _start(self) -> None:
        """Both say yes, the host first, and the match starts on both sides."""
        self.host.ready()
        self.guest.update(FRAME_NS)
        self.guest.ready()
        self.host.update(FRAME_NS)
        self.guest.update(FRAME_NS)
```

- Antes de cada teste, o `setUp` cria uma sala nova com o `_new_room`: um anfitrião e um convidado, ligados pelas duas ligações falsas. O anfitrião joga hóquei e conta as partidas a partir do 41; o PC do convidado tem o seu contador, a partir do 200.
- `_new_room` recebe os contadores de fora. Assim, um teste pode criar uma segunda sala com os mesmos contadores da primeira, como o jogo faz, e até com os papéis trocados.
- `_play_a_room` cria uma sala, junta os dois, joga a primeira partida e devolve o número com que cada lado a começou.
- `_connect` mete o `CONNECTED` na caixa do convidado, como a thread da ligação faria quando o `connect` passa.
- `_join`: o convidado manda o `Join`, o anfitrião responde com o `Welcome`, e o convidado lê-o. No fim, os dois conhecem-se. Cada `update` leva um frame de tempo.
- `_start`: os dois dizem sim, o anfitrião primeiro, e a partida começa dos dois lados.

O caminho normal:

- `test_the_guest_says_who_it_is_once_connected`: antes da ligação, o convidado não manda nada; depois, manda o `Join` com a sua porta.
- `test_both_sides_join_and_learn_where_to_send`: os dois recebem o `JOINED`, cada um fica com a porta UDP do outro, e o convidado fica a saber que a sala joga hóquei.
- `test_one_yes_starts_nothing_and_the_other_side_sees_it`: um sim só não começa nada, e o outro lado recebe o `OTHER_READY`.

O teste mais importante, que fixa o anfitrião como árbitro.

**Problema:** provar que o convidado nunca começa a partida sozinho, e que os dois ficam com o mesmo número.

```python
    def test_both_yeses_start_the_same_match_host_first(self) -> None:
        self._join()
        self.host.ready()
        self.guest.update(FRAME_NS)
        self.assertEqual(self.guest.ready(), [])  # the guest waits for the host's word
        self.assertEqual(self.host.update(FRAME_NS), [LobbyEvent.OTHER_READY, LobbyEvent.STARTED])
        self.assertEqual(self.guest.update(FRAME_NS), [LobbyEvent.STARTED])
        self.assertEqual((self.host.match_number, self.guest.match_number), (FIRST_NUMBER, FIRST_NUMBER))
```

- O anfitrião diz sim, e o convidado vê-o. Depois o convidado diz sim, e não começa nada do lado dele: espera pela palavra do anfitrião.
- O anfitrião recebe o sim, e a partida começa do lado dele. O convidado recebe o `Start` e começa também. Os dois ficam com o mesmo número, o 41.

Os outros:

- `test_both_yeses_start_the_same_match_guest_first`: o mesmo, com o convidado a dizer sim primeiro. A partida começa no `ready` do anfitrião, e o convidado recebe o `Ready` e o `Start` juntos, por esta ordem.
- `test_a_rematch_needs_two_new_yeses_and_gets_a_new_number`: depois da primeira partida, os sins voltam a falso; um sim só não começa a revanche; com os dois, a revanche tem o número 42, nos dois lados.
- `test_saying_yes_twice_is_once`: dois sins seguidos mandam um só `Ready`.
- `test_a_yes_before_joining_changes_nothing`: um sim antes do `Welcome` não faz nada e não manda nada.

As saídas e as falhas.

**Problema:** sair antes de os dois se conhecerem não pode mandar nada, porque o `connect` pode estar a meio, e um envio esperava por ele.

```python
    def test_leaving_before_the_join_only_closes(self) -> None:
        self.guest.leave()  # its connect may still be under way, and a send would wait for it
        self.assertEqual(self.guest_link.sent, [])
        self.assertTrue(self.guest.closed and self.guest_link.closed)
```

- O convidado sai antes de ligar. Não manda nada (`sent` vazio) e fecha a ligação.
- É o teste da correção do bloqueador da revisão: com o `connect` a meio, o `Leave` congelava o jogo 5 s. Aqui prova-se a regra do lobby; o tempo real prova-se com sockets, em `test_link.py` ([explicação](test_link.md)).

**Problema:** um ecrã pode chamar o `update` e o `ready` no mesmo frame, e o `ready` não pode apagar os eventos que o `update` acabou de devolver.

```python
    def test_a_yes_keeps_the_events_of_the_frames_update(self) -> None:
        self._connect()
        self.guest.update(FRAME_NS)
        events = self.host.update(FRAME_NS)
        self.host.ready()  # a screen may answer the update and the key in the same frame
        self.assertEqual(events, [LobbyEvent.JOINED])
```

- O anfitrião recebe o `Join`, e o `update` devolve o `JOINED`. No mesmo frame, o jogador carrega no sim.
- A lista que o `update` devolveu tem de continuar com o `JOINED`. Antes da correção, o `ready` reutilizava a mesma lista, esvaziava-a, e o ecrã perdia o evento. Agora o `ready` devolve sempre uma lista nova.

**Problema:** um segundo `ready` no mesmo frame não pode apagar os eventos que o primeiro devolveu.

```python
    def test_a_second_yes_keeps_the_events_of_the_first(self) -> None:
        self._join()
        self.guest.ready()
        self.host.update(FRAME_NS)
        events = self.host.ready()  # both said yes: the match starts
        self.host.ready()  # a second key press in the same frame: a yes to the rematch
        self.assertEqual(events, [LobbyEvent.STARTED])
```

- O convidado diz sim, e o anfitrião fica a saber no `update`. O sim do anfitrião começa a partida, e o `ready` devolve o `STARTED`.
- No mesmo frame, o jogador carrega outra vez. A partida que começou pôs os dois sins a falso, por isso este é um sim a sério, o da revanche.
- A lista do primeiro `ready` tem de continuar com o `STARTED`. Antes da correção, os dois `ready` partilhavam uma lista, e o segundo esvaziava-a: o ecrã nunca sabia que a partida tinha começado. O teste falhou antes da correção e passa depois.
- Que o segundo sim conte para a revanche é outra coisa, e quem a evita é o ecrã, que não lê mais teclas do lobby no frame do `STARTED` ([explicação](../party/net/lobby.md)).

**Problema:** quando a partida deixa de ouvir o outro PC durante 3 s, a sala acaba como uma queda. O lobby tem de fechar a ligação sem mandar o `Leave`, para o outro lado, se ainda lá estiver, também dizer que a ligação caiu, e não que este jogador saiu.

```python
    def test_dropping_closes_without_a_word_and_the_other_side_sees_a_fall(self) -> None:
        self._join()
        self._start()
        sent = len(self.host_link.sent)
        self.host.drop()  # the match heard nothing from the guest for too long
        self.assertTrue(self.host.closed and self.host_link.closed)
        self.assertEqual(len(self.host_link.sent), sent)  # no Leave: the guest did not choose to go
        self.assertEqual(self.guest.update(FRAME_NS), [LobbyEvent.CONNECTION_LOST])
        self.host.drop()  # once closed, nothing more happens
        self.assertEqual(len(self.host_link.sent), sent)
```

- Os dois lados conhecem-se e começam a partida. O teste conta as mensagens que o anfitrião já mandou, para ver depois se o `drop` mandou mais alguma.
- O `drop` fecha o lobby e a ligação, e o número de mensagens mandadas fica igual: não saiu nenhum `Leave`.
- No frame seguinte, o convidado vê a ligação acabar sem `Leave` e recebe `CONNECTION_LOST`, e não `OTHER_LEFT`. É a mesma regra do `test_a_connection_that_ends_after_the_join_is_lost`: o `OTHER_LEFT` fica só para quem avisou.
- Um segundo `drop` não faz nada nem rebenta. A sala pode chamá-lo depois de o lobby já ter fechado por outra razão.
- Porque não usar o `leave`: o `leave` manda o `Leave`, e o outro PC mostrava «O outro jogador saiu.» a um jogador cujo adversário não saiu, só ficou sem rede. Quem decide que houve silêncio é a partida (ADR 0031); o lobby só fecha da maneira certa.

Os outros:

- `test_leaving_tells_the_other_side_and_closes_both`: depois de se conhecerem, o convidado sai; o anfitrião recebe o `OTHER_LEFT`, e as duas ligações ficam fechadas.
- `test_leaving_after_the_connection_fell_still_closes`: com a ligação partida, sair fecha na mesma, sem rebentar.
- `test_no_room_there_is_a_failure`: um `REFUSED` dá `FAILED` e fecha a ligação.
- `test_a_connection_that_ends_before_the_join_is_a_failure` e `test_a_connection_that_ends_after_the_join_is_lost`: o mesmo `CLOSED` dá `FAILED` antes de os dois se conhecerem, e `CONNECTION_LOST` depois. O `OTHER_LEFT` fica só para quando o outro avisou com um `Leave`.
- `test_a_send_that_fails_ends_the_lobby`: um sim com a ligação partida dá `CONNECTION_LOST` e fecha tudo.

O prazo para os dois se conhecerem.

**Problema:** um programa que se liga e fica calado não pode prender a sala para sempre, mas um jogador que demora a dizer sim também não pode perder a sala.

```python
    def test_a_silent_guest_fails_the_room_in_time(self) -> None:
        self.assertEqual(self.host.update(JOIN_TIMEOUT_NS - 1), [])
        self.assertEqual(self.host.update(1), [LobbyEvent.FAILED])
        self.assertTrue(self.host.closed and self.host_link.closed)
```

- O convidado nunca manda o `Join`. O anfitrião recebe um frame de 5 s menos 1 nanossegundo, e nada acontece. No frame seguinte, de 1 nanossegundo, o prazo acaba: `FAILED`, e a ligação fecha.
- O teste dá o tempo à mão, nos argumentos do `update`. Assim, prova a fronteira exata sem esperar 5 s. É por isso que o prazo vive no lobby, e não na thread ([explicação](../party/net/lobby.md)).

**Problema:** no convidado, o relógio arranca com o `CONNECTED`, a meio de um frame, e esse frame não pode gastar o prazo do anfitrião.

```python
    def test_the_frame_of_the_connection_does_not_count(self) -> None:
        self._connect()  # it went through during a long frame
        self.assertEqual(self.guest.update(JOIN_TIMEOUT_NS), [])
        self.assertEqual(self.guest_link.sent, [Join(GUEST_PORT)])
```

- A ligação faz-se durante um frame de 5 s inteiros. O convidado lê o `CONNECTED`, manda o `Join`, e não pode desistir no mesmo frame.
- Antes da correção, esse frame contava: o relógio ia a zero com o `CONNECTED`, somava logo os 5 s, e o convidado dava `FAILED` depois de mandar o `Join`, sem o anfitrião ter tido tempo nenhum. O teste falhou antes da correção e passa depois.
- A regra: um frame só conta se o relógio já andava quando ele começou ([explicação](../party/net/lobby.md)).

Os outros:

- `test_a_silent_host_fails_the_guest_in_time`: do lado do convidado, enquanto liga, o relógio não anda, mesmo 50 s, porque o `connect` tem o seu prazo. Depois do `CONNECTED` e do frame em que ele chega, que não conta, o anfitrião tem 5 s para mandar o `Welcome`. A linha desse frame (`self.guest.update(FRAME_NS)`) entrou com a correção de cima; as asserções ficaram como estavam.
- `test_a_join_that_came_in_time_counts_after_a_long_frame`: o `Join` chega, e o frame seguinte dura os 5 s inteiros. O anfitrião lê o `Join` antes de contar o tempo, por isso dá `JOINED`, e não `FAILED`.
- `test_after_joining_silence_is_normal`: depois de se conhecerem, 50 s sem nada não acabam a sala, de nenhum lado.

Os números de partida.

**Problema:** uma sala nova não pode repetir o número da última partida, seja quem for o anfitrião, senão os datagramas atrasados dessa partida entravam na nova.

```python
    def test_a_new_room_never_repeats_the_last_match_whoever_hosts(self) -> None:
        for name, swapped in (("the same host", False), ("the roles swapped", True)):
            with self.subTest(name):
                first, second = MatchNumbers(FIRST_NUMBER), MatchNumbers(GUEST_FIRST_NUMBER)
                self.assertEqual(self._play_a_room(first, second), (FIRST_NUMBER, FIRST_NUMBER))
                next_room = (second, first) if swapped else (first, second)
                self.assertEqual(self._play_a_room(*next_room), (FIRST_NUMBER + 1, FIRST_NUMBER + 1))
```

- Dois casos, cada um com dois PCs e os seus contadores: 41 e 200.
- A primeira sala joga a partida 41, nos dois lados.
- A segunda sala usa os mesmos contadores. No primeiro caso, o mesmo PC volta a ser anfitrião; no segundo, os papéis trocam. Nos dois, a partida da sala nova é a 42.
- O caso dos papéis trocados é o que importa. Sem o `follow`, o PC do convidado criava a sala com o seu 200, e havia 1 hipótese em 256 de um número ao acaso repetir o último. Com o `follow`, o contador dele já tinha saltado para o 42.
- `*next_room` espalha o tuplo nos dois argumentos ([bases: Funções](../../bases.md#funções)).

Os outros:

- `test_a_start_after_only_the_guests_yes_ends_the_lobby`: o convidado diz sim, e chega um `Start` sem o `Ready` do anfitrião. O convidado acaba com `CONNECTION_LOST`. A revisão tirou do código a condição `self.remote_ready` e os testes de antes continuavam a passar. Este foi escrito para a apanhar: sem ela, o convidado aceitava o `Start` e devolvia `STARTED`.
- `test_a_start_with_the_last_match_number_ends_the_lobby`: depois da partida 41, um `Start` com o 41 outra vez acaba o lobby, mesmo com os dois sins. É a regra de que o número muda sempre.

As mensagens fora do sítio, a validação da P8 Expanded p.42.

**Problema:** cada mensagem tem de se conferir com o estado do lobby, e uma fora do sítio acaba-o; cada caso precisa de um lobby novo.

```python
    def test_messages_out_of_place_end_the_lobby(self) -> None:
        cases: list[tuple[str, bool, Message]] = [  # name, to the host, message
            ("host gets a yes before the join", True, Ready()),
            ("host gets a welcome", True, Welcome(MinigameId.HOCKEY, GUEST_PORT)),
            ("host gets a start", True, Start(1)),
            ("host gets a leave before the join", True, Leave()),
            ("guest gets a join", False, Join(HOST_PORT)),
            ("guest gets a yes before the welcome", False, Ready()),
            ("guest gets a start before the welcome", False, Start(1)),
        ]
        for name, to_host, message in cases:
            with self.subTest(name):
                self.setUp()
                lobby, link = (self.host, self.host_link) if to_host else (self.guest, self.guest_link)
                link.inbox.append(message)
                self.assertEqual(lobby.update(FRAME_NS), [LobbyEvent.FAILED])
                self.assertTrue(lobby.closed and link.closed)
```

- Uma tabela de casos: o nome, a que lado vai, e a mensagem. Cada caso começa com um lobby novo (`self.setUp()`), mete a mensagem na caixa de um lado e confere que esse lado acaba com `FAILED` e fecha a ligação.
- Todos são antes de os dois se conhecerem, por isso o evento é `FAILED`. Um `Leave` antes do `Join` também: ninguém saiu de uma sala onde nunca entrou.

Os outros:

- `test_messages_out_of_place_after_the_join_lose_the_connection`: a mesma ideia depois do `Welcome`: um segundo `Join`, dois `Ready`, um segundo `Welcome`, um `Start` sem nenhum sim, e um `Start` só com o sim do anfitrião. Todos acabam em `CONNECTION_LOST`, porque o outro lado partiu as regras, e não avisou que saía.
- `test_nothing_is_read_after_the_end`: um `Ready` atrás de um `Leave`, na mesma leva, já não conta.
- `test_after_the_end_nothing_changes`: depois do fim, um `Ready` que chegue, um sim local e uma segunda saída não fazem nada.
- `test_invalid_udp_port_is_refused`: um lobby com a porta 0 dá erro logo ao nascer.

### Os números de partida: `MatchNumbersTest`

**Problema:** o contador do jogo tem de dar números seguidos, dar a volta dentro de um byte, saltar os números das partidas em que este PC foi convidado, e recusar um primeiro número que não cabe no byte.

```python
class MatchNumbersTest(unittest.TestCase):
    def test_each_match_gets_the_next_number(self) -> None:
        numbers = MatchNumbers(FIRST_NUMBER)
        self.assertEqual([numbers.next() for _ in range(3)], [FIRST_NUMBER, FIRST_NUMBER + 1, FIRST_NUMBER + 2])

    def test_numbers_wrap_inside_one_byte(self) -> None:
        numbers = MatchNumbers(255)
        self.assertEqual([numbers.next(), numbers.next()], [255, 0])

    def test_a_match_this_pc_joined_moves_the_next_number_past_it(self) -> None:
        numbers = MatchNumbers(FIRST_NUMBER)
        numbers.follow(GUEST_FIRST_NUMBER)
        self.assertEqual(numbers.next(), GUEST_FIRST_NUMBER + 1)
        numbers.follow(255)
        self.assertEqual(numbers.next(), 0)

    def test_a_first_number_out_of_one_byte_is_refused(self) -> None:
        for first in (-1, 256):
            with self.subTest(first=first), self.assertRaises(ValueError):
                MatchNumbers(first)
```

- `[numbers.next() for _ in range(3)]` chama o `next` três vezes e junta os resultados numa lista (uma *list comprehension*; o `_` diz que a contagem não interessa).
- `test_each_match_gets_the_next_number`: 41, 42, 43.
- `test_numbers_wrap_inside_one_byte`: depois do 255 vem o 0.
- `test_a_match_this_pc_joined_moves_the_next_number_past_it`: um contador no 41 segue uma partida 200, e o número seguinte é o 201. Segue a 255, e o seguinte é o 0.
- `test_a_first_number_out_of_one_byte_is_refused`: o -1 e o 256 dão erro.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| TCP: fluxo de bytes pela ordem, com os limites das mensagens a cargo da aplicação | P8 Expanded p.11 | o `MessageReaderTest`; o convidado exige o `Ready` do anfitrião antes do `Start` |
| Protocolo binário | P8 p.20 | os tamanhos escritos à mão, de 1 a 10 bytes |
| *Framing* explícito | P8 Expanded p.25 | a mensagem byte a byte; várias num só `recv`; duas e meia |
| Validar antes de executar; limitar o estado por ligação | P8 Expanded p.42 | as mensagens fora do sítio, o número repetido, o leitor que só guarda a mensagem por acabar |
| Um timeout é uma decisão de política | P8 Expanded p.43 | 5 s para os dois se conhecerem, ao nanossegundo; nenhum prazo depois |
| O resultado de um trabalhador aplica-se num momento definido do frame | P7 Expanded p.27 | cada `update` recebe a duração do frame |
| Autoridade do anfitrião | ADR 0026 | o convidado só começa com o `Start` do anfitrião |

Fora dos slides: o duplo de teste (`FakeLink`), o `subTest` e o tempo dado à mão ao `update`.

## O que dizer na defesa

- "O lobby testa-se sem rede, com uma ligação falsa que passa as mensagens por bytes e de volta. O teste decide o que chega e quando, e também o tempo: o prazo de 5 s prova-se ao nanossegundo, sem esperar."
- "Os testes fixam o anfitrião como árbitro: o convidado nunca começa sozinho, e os dois ficam com o mesmo número. E uma sala nova nunca repete o número da última partida, mesmo com os papéis trocados."
- "Cada mensagem fora do sítio tem o seu caso, antes e depois de os dois se conhecerem. Antes, o fim é `FAILED`; depois, é `CONNECTION_LOST`, e o `OTHER_LEFT` fica só para quem avisou que saía. Por isso, quando a partida se cala, o lobby fecha com o `drop`, sem `Leave`, e o outro lado também lê uma queda."

## Perguntas que o docente pode fazer

1. **Como testam o lobby sem rede?** O lobby só conhece o contrato `Link`. Os testes dão-lhe uma ligação falsa, que entrega as mensagens quando o teste quer. A rede a sério testa-se à parte, em `test_link.py`, que também junta os dois lobbies por sockets verdadeiros ([explicação](test_link.md)).
2. **A ligação falsa não esconde erros do formato em bytes?** Não, porque passa cada mensagem a bytes e de volta, como na rede.
3. **Como sabem que o anfitrião é mesmo o árbitro?** No teste em que o convidado diz sim em segundo, o `ready` dele não devolve nada: só começa quando chega o `Start` do anfitrião. E um `Start` sem o `Ready` do anfitrião acaba o lobby.
4. **Testam o que acontece se o outro lado for outro programa?** Sim: uma marca ou versão erradas no `Join`, mensagens fora do sítio antes e depois do `Welcome`, e um programa que se liga e fica calado. Em todos, o lobby fecha a ligação.
5. **E a revanche?** Tem o seu teste: os sins voltam a falso, um sim só não chega, e a revanche tem o número seguinte nos dois lados.
6. **Como testam um prazo de 5 s sem o teste demorar 5 s?** O `update` recebe a duração do frame como argumento, e o teste passa-lhe os nanossegundos que quiser: 5 s menos 1 ns, e depois 1 ns. No jogo, o ecrã passa o tempo real do frame.
7. **Como sabem que os testes apanham os erros?** Os cinco erros das revisões (o `leave` com o `connect` a meio, o `settimeout` fora do `try`, a lista partilhada pelo `update` e pelo `ready`, o frame da ligação a contar para o prazo e o segundo `ready` a esvaziar a lista do primeiro) tiveram o teste escrito primeiro, a falhar, e só depois a correção. Para duas correções fez-se a prova ao contrário: com o `leave` antigo e com a fila sem teto, os testes novos falham.
8. **Porque é que o lobby tem um `drop` além do `leave`?** Porque são duas coisas diferentes para quem está do outro lado. O `leave` diz «saí» com um `Leave`; o `drop` fecha calado, como uma queda. Quando a partida deixa de ouvir o outro PC, ninguém escolheu sair, e o teste confirma que não sai nenhuma mensagem e que o outro lado recebe `CONNECTION_LOST`.

### O lançamento da petanca por TCP (#39)

- **A mensagem:** o `Throw` vai e volta igual (está no `EVERY_MESSAGE`) e tem 10 bytes. Uma mira NaN ou infinita, e uma carga fora de 0..1 ou NaN, são recusadas ao criar.
- **A caixa (`ThrowInboxTest`):** os lançamentos saem pela ordem em que entraram, uma vez cada; o `clear` deita fora o que ficou.
- **No lobby:**
  - um `Throw` da partida em curso chega à caixa do anfitrião tal como o convidado o mandou, e a sala continua;
  - um de uma partida anterior é ignorado, e a sala continua;
  - um antes de qualquer partida acaba a sala, como qualquer mensagem fora do sítio;
  - um `Throw` que chegue ao convidado acaba a sala: só o convidado os manda;
  - fora de uma partida, o convidado não manda nada;
  - uma partida nova começa com a caixa vazia.

### A semente no `Start` (#32)

- **`test_a_start_carries_the_seed_of_the_matchs_arena`:** um `Start` com a maior semente (2³²−1) vai e volta igual; sem semente, é 0; −1 e 2³² são recusadas.
- **No teste em que o anfitrião diz sim primeiro**, os dois lobbies acabam com a mesma semente, e nunca a 0: é a semente que faz os dois PCs jogarem na mesma arena da Pinta.
- Escritos antes do código, falhavam: o `Start` ainda não recebia a semente.
