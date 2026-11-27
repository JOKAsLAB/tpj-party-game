# `tests/test_session.py`

**Em resumo:** estes testes põem duas salas a falar uma com a outra, como se fossem dois PCs, sem um único socket. Provam que a sala abre e fecha a ligação e a porta juntas, que os dois lados se encontram e apontam a porta UDP um ao outro, que começam a mesma partida, que o fim de uma sala fica guardado até se sair dela, que uma partida que deixa de ouvir o outro PC acaba a sala como uma queda nos dois lados, e que nada fica aberto quando um passo falha.

São 21 testes. Correm com `python -m unittest tests.test_session`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). O código testado está explicado em [`session.md`](../party/net/session.md).

## O código, bloco a bloco

### As constantes e os auxiliares de fora da classe

**Problema:** os testes precisam de dois PCs com nomes, de um frame com duração e de uma maneira curta de chegar ao lobby de uma sala.

```python
HOST_IP: str = "192.168.1.50"  # where the room's host is, as the guest heard it
GUEST_IP: str = "192.168.1.98"  # the other PC, when it is the one that hosts
FIRST_NUMBER: int = 41  # the first PC's first match number; the game draws it at random
OTHER_FIRST_NUMBER: int = 200  # the second PC's own
FRAME_NS: int = TICK_NS  # a frame as long as one tick of the game loop


def _lobby(session: RoomSession) -> Lobby:
    lobby = session.lobby
    if lobby is None:
        raise AssertionError("in no room")
    return lobby


def _refuses(ip: str) -> FakeLink:
    raise OSError("no socket to connect with")
```

- Os dois IPs são só texto: nenhum teste liga a lado nenhum. Servem para conferir que a sala ligou ao IP que lhe deram e que cada porta UDP ficou apontada ao IP do outro PC.
- Os primeiros números de partida são diferentes de propósito, 41 e 200. No jogo, cada PC sorteia o seu. Os testes conferem que a partida fica com o do anfitrião.
- `FRAME_NS` é a duração de um frame, igual a um tick do jogo, em nanossegundos ([bases: Tempo em nanossegundos](../../bases.md#tempo-em-nanossegundos)).
- `_lobby` devolve o lobby de uma sala e falha com uma mensagem clara se não houver. Também serve o verificador de tipos: `session.lobby` pode ser `None`, e depois desta função já não é.
- `_refuses` é um `connect` que falha sempre com `OSError`, como um PC sem socket para ligar. Usa-o o último teste.

### O `setUp`: dois PCs

**Problema:** cada teste precisa de dois PCs, cada um com a sua rede e a sua sala, sem nada partilhado.

```python
class RoomSessionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.first_net: FakeRoomNetwork = FakeRoomNetwork()
        self.second_net: FakeRoomNetwork = FakeRoomNetwork()
        self.first: RoomSession = RoomSession(
            MinigameId.HOCKEY, MatchNumbers(FIRST_NUMBER), self.first_net.open_port, self.first_net.connect
        )
        self.second: RoomSession = RoomSession(
            MinigameId.HOCKEY, MatchNumbers(OTHER_FIRST_NUMBER), self.second_net.open_port, self.second_net.connect
        )
```

- O `setUp` corre antes de cada teste. Cria dois PCs: `first` e `second`.
- Cada um tem uma `FakeRoomNetwork`, a rede de mentira de um PC ([`doubles.md`](doubles.md)). Ela dá portas UDP numeradas e ligações sem socket, e guarda tudo em listas, para o teste ver o que se abriu e o que se fechou.
- A sala recebe as funções da rede de mentira (`open_port` e `connect`) no lugar das verdadeiras. É para isto que a `RoomSession` recebe funções: aqui prova-se que funciona.
- Duas salas no mesmo processo fazem de dois PCs. Com um Singleton, só havia uma, e este ficheiro não se escrevia assim.

### `_meet` e `_play`: encontrar-se e começar

**Problema:** quase todos os testes começam com os dois PCs já na mesma sala, e alguns com uma partida começada. Repetir esses passos em cada teste escondia o que cada um prova.

```python
    def _meet(self, host: RoomSession, guest: RoomSession, guest_net: FakeRoomNetwork) -> None:
        """The guest connects, the host accepts, and frames go by until the two know each other."""
        guest.join(HOST_IP)
        host.host(guest_net.far_ends[-1])
        guest.update(FRAME_NS)  # connected: says who it is
        host.update(FRAME_NS)  # welcomes it
        guest.update(FRAME_NS)

    def _play(self, host: RoomSession, guest: RoomSession) -> int:
        """Both say yes, and the match starts; returns its number."""
        guest.ready()
        host.update(FRAME_NS)
        host.ready()
        guest.update(FRAME_NS)
        number = _lobby(host).match_number
        if number is None:
            raise AssertionError("no match started")
        return number
```

- **`_meet`** faz a conversa de entrada. O convidado liga-se (`join`). A rede de mentira cria as duas pontas da ligação e guarda a do anfitrião em `far_ends`; o teste entrega-a ao anfitrião (`host`), como o ecrã de criar sala faria depois do `accept`.
- Depois passam três frames. No primeiro, o convidado vê que está ligado e manda o `Join`. No segundo, o anfitrião recebe-o e responde com o `Welcome`. No terceiro, o convidado recebe o `Welcome`. Os dois já se conhecem.
- **`_play`** dá os dois «sim». O convidado diz sim, o anfitrião recebe-o, diz o seu e manda o `Start`; o convidado recebe-o. Devolve o número da partida, lido no anfitrião.
- Recebem quem é o anfitrião e quem é o convidado, para um teste poder trocar os papéis.

### Fora de uma sala, e os dois lados

**Problema:** a sala tem de ser segura antes de haver sala, e cada lado tem de criar o lobby certo, com a sua própria porta.

```python
    def test_in_no_room_nothing_happens_and_leaving_is_safe(self) -> None:
        self.assertIsNone(self.first.lobby)
        self.assertIsNone(self.first.ended)
        self.assertEqual(list(self.first.update(FRAME_NS)), [])
        self.assertEqual(list(self.first.ready()), [])
        self.first.leave()
        self.assertEqual(self.first_net.ports, [])

    def test_the_host_side_is_the_referee_on_a_udp_port_of_its_own(self) -> None:
        self.second.join(HOST_IP)
        self.first.host(self.second_net.far_ends[0])
        self.assertIsInstance(self.first.lobby, HostLobby)
        self.assertEqual(_lobby(self.first).udp_port, self.first_net.ports[0].port)

    def test_the_hosts_port_binds_to_the_ip_the_guest_dialled_and_the_guests_to_every_card(self) -> None:
        self.second.join(HOST_IP)
        self.first.host(self.second_net.far_ends[0])
        self.assertEqual(self.first_net.ports[0].ip, HOST_IP)  # its states leave from where the guest expects them
        self.assertEqual(self.second_net.ports[0].ip, ANY_ADDRESS)

    def test_the_guest_side_dials_the_rooms_ip(self) -> None:
        self.second.join(HOST_IP)
        self.assertEqual(self.second_net.dialled, [HOST_IP])
        self.assertIsInstance(self.second.lobby, GuestLobby)
        self.assertEqual(_lobby(self.second).udp_port, self.second_net.ports[0].port)
```

- **Fora de uma sala**, o `update` e o `ready` não devolvem nada, e o `leave` não faz nada: nenhuma porta se abriu. É o que deixa todas as saídas chamar o `leave` sem perguntar.
- **O anfitrião** fica com um `HostLobby`, o lado que arbitra. O lobby leva a porta UDP que a rede deste PC abriu.
- **A placa de cada porta.** A ponta da ligação que o anfitrião aceita sabe o IP que o convidado marcou, `HOST_IP` (`local_ip`, [`doubles.md`](doubles.md)). A porta do anfitrião abre nesse IP; a do convidado, em todas as placas (`ANY_ADDRESS`, importado do `link.py`). A porta de mentira guarda em `ip` onde abriu. Um mutante confirma: com o anfitrião a abrir em todas as placas, o teste falha. A razão das duas escolhas está em [`session.md`](../party/net/session.md), no `host` e no `join`.
- **O convidado** liga ao IP da sala (`dialled`), fica com um `GuestLobby` e com a sua própria porta.
- `assertIsInstance` confere a classe do objeto.

### A porta apontada e o papel

**Problema:** a partida em rede precisa da porta UDP já apontada ao outro PC, e só depois de os dois se conhecerem, porque antes disso falta a porta UDP do outro. O ecrã também tem de saber se este PC é o anfitrião, para criar a partida certa.

```python
    def test_once_the_two_know_each_other_each_port_is_aimed_at_the_other_pc(self) -> None:
        self.second_net.ip = GUEST_IP
        self._meet(self.first, self.second, self.second_net)
        host_port, guest_port = self.first_net.ports[0], self.second_net.ports[0]
        self.assertEqual(host_port.peer, (GUEST_IP, guest_port.port))
        self.assertEqual(guest_port.peer, (HOST_IP, host_port.port))
        self.assertIs(self.first.port, host_port)
        self.assertIs(self.second.port, guest_port)

    def test_before_the_two_know_each_other_the_port_is_not_aimed(self) -> None:
        self.second.join(HOST_IP)
        self.first.host(self.second_net.far_ends[0])
        self.assertIsNone(self.first_net.ports[0].peer)
        self.assertIsNone(self.second_net.ports[0].peer)

    def test_only_the_host_side_hosts(self) -> None:
        self.assertFalse(self.first.hosting)
        self._meet(self.first, self.second, self.second_net)
        self.assertTrue(self.first.hosting)
        self.assertFalse(self.second.hosting)
        self.first.leave()
        self.assertFalse(self.first.hosting)
        self.assertIsNone(self.first.port)
```

- **O primeiro** dá ao segundo PC o IP `GUEST_IP`. A rede de mentira põe esse IP na ponta da ligação que o anfitrião recebe, como o `accept` verdadeiro faz ([`doubles.md`](doubles.md)). Depois de se conhecerem, a porta do anfitrião aponta ao IP do convidado e à porta UDP dele, que veio no `Join`; a do convidado aponta ao IP da sala e à porta UDP do anfitrião, que veio no `Welcome`. O `peer` é o endereço a que a porta de mentira foi apontada.
- O IP do convidado mudou de propósito: com os dois PCs no IP por defeito da rede de mentira, o teste não via se a porta do anfitrião usou o IP certo.
- `assertIs` confere que a sala dá a própria porta que abriu, e não uma cópia. É essa que a partida vai ler.
- **O segundo** para antes da conversa de entrada. Nenhuma porta está apontada: o anfitrião ainda não sabe a porta UDP do convidado, nem o convidado a do anfitrião.
- **O terceiro** confere o papel. Só o PC que recebeu o convidado é anfitrião. Depois de sair, deixa de o ser, e a sala já não tem porta.

### Encontrar-se e começar a partida

**Problema:** os dois PCs têm de ficar a saber a porta um do outro, e a partida só pode começar com os dois «sim», com o mesmo número nos dois lados.

```python
    def test_the_two_meet_and_learn_each_others_udp_port(self) -> None:
        self._meet(self.first, self.second, self.second_net)
        self.assertTrue(_lobby(self.first).joined)
        self.assertTrue(_lobby(self.second).joined)
        self.assertEqual(_lobby(self.first).peer_udp_port, self.second_net.ports[0].port)
        self.assertEqual(_lobby(self.second).peer_udp_port, self.first_net.ports[0].port)

    def test_a_match_starts_with_both_yeses_and_the_hosts_number(self) -> None:
        self._meet(self.first, self.second, self.second_net)
        self.assertEqual(list(self.second.ready()), [])
        self.assertEqual(list(self.first.update(FRAME_NS)), [LobbyEvent.OTHER_READY])
        self.assertEqual(list(self.first.ready()), [LobbyEvent.STARTED])
        self.assertEqual(list(self.second.update(FRAME_NS)), [LobbyEvent.OTHER_READY, LobbyEvent.STARTED])
        self.assertEqual(_lobby(self.first).match_number, FIRST_NUMBER)
        self.assertEqual(_lobby(self.second).match_number, FIRST_NUMBER)

    def test_the_match_numbers_go_on_from_room_to_room_whoever_hosts(self) -> None:
        self._meet(self.first, self.second, self.second_net)
        self.assertEqual(self._play(self.first, self.second), FIRST_NUMBER)
        self.second.leave()
        self.first.leave()
        self._meet(self.second, self.first, self.first_net)  # the roles swap
        self.assertEqual(self._play(self.second, self.first), FIRST_NUMBER + 1)
```

- **As portas cruzam-se:** cada lado fica com a porta do outro em `peer_udp_port`. É para lá que a partida vai mandar os datagramas.
- **Os dois «sim»:** o do convidado sozinho não começa nada. O anfitrião vê-o (`OTHER_READY`), dá o seu, e é esse que começa a partida (`STARTED`). O convidado recebe as duas notícias no mesmo frame, pela ordem certa.
- O número da partida é o 41 nos dois lados. O 200 do convidado não conta: o anfitrião é o árbitro (ADR 0029).
- **De sala em sala:** os dois jogam uma partida com o 41, saem, e encontram-se de novo com os papéis trocados. O novo anfitrião tinha o 200, mas acompanhou o 41 que recebeu, e a partida seguinte é a 42. Dois datagramas de partidas diferentes nunca se confundem. O contador vive na sala, que dura o jogo todo.

### Sair, e os fins da sala

**Problema:** quando um lado sai ou a ligação cai, o outro tem de saber qual das duas foi, e tem de continuar a saber até sair também.

```python
    def test_leaving_tells_the_other_side_and_closes_the_link_and_the_port(self) -> None:
        self._meet(self.first, self.second, self.second_net)
        self.second.leave()
        self.assertIsNone(self.second.lobby)
        self.assertTrue(self.second_net.links[0].closed)
        self.assertTrue(self.second_net.ports[0].closed)
        self.assertEqual(list(self.first.update(FRAME_NS)), [LobbyEvent.OTHER_LEFT])

    def test_the_reason_a_room_ended_stays_until_this_pc_leaves(self) -> None:
        self._meet(self.first, self.second, self.second_net)
        self.second.leave()
        self.first.update(FRAME_NS)
        self.assertIs(self.first.ended, LobbyEvent.OTHER_LEFT)
        self.first.update(FRAME_NS)  # a later frame with nothing new
        self.assertIs(self.first.ended, LobbyEvent.OTHER_LEFT)
        self.assertTrue(_lobby(self.first).closed)  # the lobby stays, closed, for the screen to read
        self.assertFalse(self.first_net.ports[0].closed)
        self.first.leave()
        self.assertIsNone(self.first.ended)
        self.assertIsNone(self.first.lobby)
        self.assertTrue(self.first_net.ports[0].closed)

    def test_a_connection_that_falls_is_told_apart_from_a_player_who_left(self) -> None:
        self._meet(self.first, self.second, self.second_net)
        self.second_net.links[0].close()  # the Wi-Fi fell: the stream ends with no Leave
        self.assertEqual(list(self.first.update(FRAME_NS)), [LobbyEvent.CONNECTION_LOST])
        self.assertIs(self.first.ended, LobbyEvent.CONNECTION_LOST)
```

- **Sair** fecha a ligação e a porta de quem sai, e o outro lado recebe `OTHER_LEFT` no frame seguinte.
- **O fim fica guardado.** O `update` só devolve o `OTHER_LEFT` uma vez. O `ended` continua a dizê-lo nos frames seguintes, e o lobby fica lá, fechado, para o ecrã o ler. A porta deste PC só fecha quando ele próprio sai; aí, o `ended` e o lobby voltam a `None`.
- **Queda ou saída:** fechar a ligação por baixo, sem `Leave`, é o que acontece quando o Wi-Fi cai. O outro lado recebe `CONNECTION_LOST`, e não `OTHER_LEFT`. O ecrã mostra uma frase diferente em cada caso.

**Problema:** às vezes a ligação TCP continua aberta, mas os datagramas UDP da partida deixam de chegar. Quando a partida passa 3 s sem ouvir o outro PC (ADR 0031), a sala tem de acabar como uma queda, deste lado e do outro, e sem apagar uma razão que já lá estivesse.

```python
    def test_a_silent_match_ends_the_room_as_a_fall_on_both_sides(self) -> None:
        self._meet(self.first, self.second, self.second_net)
        self._play(self.first, self.second)
        self.first.lose()  # the match heard nothing from the other PC for too long
        self.assertIs(self.first.ended, LobbyEvent.CONNECTION_LOST)
        self.assertFalse(self.first.joined)
        self.assertFalse(self.first_net.ports[0].closed)  # it stays until this PC leaves, as after any ending
        self.assertEqual(list(self.second.update(FRAME_NS)), [LobbyEvent.CONNECTION_LOST])  # not OTHER_LEFT

    def test_losing_keeps_the_first_reason_and_does_nothing_in_no_room(self) -> None:
        self.first.lose()
        self.assertIsNone(self.first.ended)
        self._meet(self.first, self.second, self.second_net)
        self.second.leave()
        self.first.update(FRAME_NS)
        self.first.lose()  # the silence comes after the Leave: the player did leave
        self.assertIs(self.first.ended, LobbyEvent.OTHER_LEFT)
```

- **Uma partida calada é uma queda.** Os dois PCs encontram-se e começam a partida. O anfitrião chama o `lose`, que é o que o ecrã da partida faz quando ela diz que o outro se calou. A razão do fim passa a `CONNECTION_LOST`, e o `joined` passa a falso, porque o lobby fechou.
- **A porta fica.** A porta UDP deste PC não fecha no `lose`, tal como não fecha nos outros fins. Fecha quando este PC sair da sala, e o teste do fim guardado, acima, já o prova.
- **O outro lado lê o mesmo.** O `lose` fecha o lobby com o `drop`, sem `Leave` ([explicação](test_lobby.md)). No frame seguinte, o outro PC recebe `CONNECTION_LOST`, e não `OTHER_LEFT`. Os dois jogadores veem «A ligação caiu.», que é a verdade: ninguém escolheu sair.
- **Fora de uma sala, nada.** O primeiro `lose` acontece antes de haver sala, e o `ended` fica `None`, sem erro.
- **A primeira razão fica.** O outro PC sai com um `Leave`, e este lê o `OTHER_LEFT`. Se a partida só der pelo silêncio depois, o `lose` não troca a razão: o jogador saiu mesmo, e a frase certa é «O outro jogador saiu.». O `lose` só age com o lobby ainda aberto.

**Problema:** uma entrada que falha, ou uma sala nova por cima de outra, não podem deixar a razão do fim antigo nem a ligação antiga para a sala seguinte.

```python
    def test_a_room_that_is_gone_fails_the_join(self) -> None:
        self.second_net.refused = True
        self.second.join(HOST_IP)
        self.assertEqual(list(self.second.update(FRAME_NS)), [LobbyEvent.FAILED])
        self.assertIs(self.second.ended, LobbyEvent.FAILED)

    def test_a_reason_from_the_room_before_does_not_stay_on_the_next(self) -> None:
        self.second_net.refused = True
        self.second.join(HOST_IP)
        self.second.update(FRAME_NS)
        self.second_net.refused = False
        self.second.join(HOST_IP)
        self.assertIsNone(self.second.ended)

    def test_a_new_room_leaves_the_one_before(self) -> None:
        self._meet(self.first, self.second, self.second_net)
        self.second.join(GUEST_IP)
        self.assertTrue(self.second_net.links[0].closed)
        self.assertEqual([port.closed for port in self.second_net.ports], [True, False])
        self.assertEqual(list(self.first.update(FRAME_NS)), [LobbyEvent.OTHER_LEFT])
```

- **Uma sala que já não existe:** com `refused`, a rede de mentira responde que ninguém escuta naquele IP. O `join` volta sem erro, e é o `update` seguinte que dá `FAILED`. No jogo é igual: a recusa chega da thread da ligação.
- **O fim de uma sala não passa para a seguinte.** Um `join` novo começa por sair da sala anterior, e isso limpa o `ended`. Sem isto, a segunda tentativa abria já a dizer «Não deu para entrar».
- **Entrar noutra sala sai da primeira:** a ligação e a porta antigas fecham, abre-se uma porta nova, e o anfitrião da primeira sala recebe `OTHER_LEFT`. A lista `[True, False]` são as duas portas: a antiga fechada, a nova aberta.

### Quando um passo falha a meio

**Problema:** entrar numa sala tem dois passos, a porta e a ligação. Se um falhar, o outro não pode ficar aberto.

```python
    def test_a_host_with_no_udp_port_closes_the_guests_connection(self) -> None:
        link = FakeLink()
        self.first_net.no_ports = True
        with self.assertRaises(OSError):
            self.first.host(link)
        self.assertTrue(link.closed)
        self.assertIsNone(self.first.lobby)

    def test_a_guest_with_no_udp_port_does_not_connect(self) -> None:
        self.second_net.no_ports = True
        with self.assertRaises(OSError):
            self.second.join(HOST_IP)
        self.assertEqual(self.second_net.dialled, [])
        self.assertIsNone(self.second.lobby)

    def test_a_connect_that_fails_closes_the_port_it_had_opened(self) -> None:
        guest = RoomSession(MinigameId.HOCKEY, MatchNumbers(FIRST_NUMBER), self.second_net.open_port, _refuses)
        with self.assertRaises(OSError):
            guest.join(HOST_IP)
        self.assertTrue(self.second_net.ports[0].closed)
        self.assertIsNone(guest.lobby)
```

- `with self.assertRaises(OSError):` diz que o bloco tem de dar esse erro; se não der, o teste falha.
- **Anfitrião sem porta:** a ligação do convidado, que já estava aceite, fecha. O convidado vê a sala acabar, em vez de ficar à espera de um anfitrião que não pode jogar.
- **Convidado sem porta:** nem chega a ligar (`dialled` fica vazia). A porta abre-se primeiro por isso mesmo.
- **Ligação que falha logo:** este teste cria uma sala com o `_refuses` no lugar do `connect`. A porta que já estava aberta fecha.
- Nos três casos, a sala fica sem lobby, como se nunca tivesse entrado.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Singleton: um só objeto, com acesso global | P4 pp.18–19 | não se usa: duas `RoomSession` fazem de dois PCs no mesmo teste |
| TCP para o que tem de chegar, UDP para o resto | P8 p.20 | cada sala tem uma ligação e uma porta, e os testes veem as duas abrir e fechar |
| Conferir cada mensagem com o estado da conversa | P8 Expanded p.42 | o `Start` só chega com os dois «sim»; o número da partida não se repete |
| UDP sem ligação: o endereço do outro diz-se a cada envio | P8 p.11 | a porta só fica apontada quando os dois já se conhecem |
| Um timeout é uma decisão de política | P8 Expanded p.43 | o silêncio da partida acaba a sala como queda, nos dois lados (`lose`) |

Fora dos slides: os duplos de teste (`FakeRoomNetwork`, `FakeLink`, `FakePort`), o `assertRaises`, o `assertIsInstance`, o `assertIs` e o tempo dado à mão ao `update`.

## O que dizer na defesa

- "A sala testa-se sem rede: recebe as funções que abrem a porta e a ligação, e os testes dão-lhe umas de mentira. Dois objetos no mesmo teste fazem de dois PCs."
- "Os testes seguem a sala inteira: encontrar-se, os dois «sim», a partida com o número do anfitrião, sair. E os três casos em que um passo falha a meio, para provar que nada fica aberto."

## Perguntas que o docente pode fazer

1. **Como testam dois PCs num só?** Cada PC é uma `RoomSession` com a sua rede de mentira. A ligação de mentira tem duas pontas, e o que uma manda aparece na outra, empacotado e desempacotado como na rede.
2. **Porque é que os testes chamam o `update` à mão?** Porque são eles que fazem de game loop. Cada chamada é um frame, com a duração que o teste lhe dá. Assim, a ordem dos frames é sempre a mesma, e nenhum teste depende do relógio.
3. **O que prova o teste dos papéis trocados?** Que o número da partida nunca se repete, mesmo quando o convidado de uma sala é o anfitrião da seguinte. O contador vive na sala, que dura o jogo todo, e o convidado acompanha o número que recebe.
4. **Porque é que distinguir «saiu» de «a ligação caiu» merece um teste?** Porque o jogador vê frases diferentes, e a diferença está só em ter chegado ou não um `Leave` antes do fim da ligação.
5. **Estes testes apanham erros de rede a sério?** Não. Provam a lógica da sala. Os sockets verdadeiros testam-se no [`test_link.md`](test_link.md) e no [`test_datagrams.md`](test_datagrams.md), e os dois PCs no ensaio da #23.
6. **Porque se aponta a porta só depois do `Join` e do `Welcome`, e não logo no `host` ou no `join`?** Porque falta a porta UDP do outro, que só vem nessas mensagens. O IP já se sabe antes: o convidado tem o da sala, e o anfitrião tem o do convidado, que vem da ligação TCP. O teste `test_before_the_two_know_each_other_the_port_is_not_aimed` prova que antes não há meio endereço.
7. **Se a ligação TCP ainda está aberta, porque é que o silêncio do UDP acaba a sala?** Porque a partida vive do UDP. Sem datagramas, o convidado não vê o jogo e o anfitrião não recebe as teclas dele, mesmo com o TCP aberto. Ao fim de 3 s, a partida diz que o outro se calou, e a sala acaba como uma queda. Os testes provam que os dois lados ficam com `CONNECTION_LOST` e que um `Leave` que chegou antes não é apagado.
