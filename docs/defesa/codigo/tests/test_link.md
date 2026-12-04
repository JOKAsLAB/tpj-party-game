# `tests/test_link.py`

**Em resumo:** estes testes usam sockets verdadeiros, com os dois lados no mesmo PC, para provar que a ligação TCP liga, entrega as mensagens inteiras, fecha depressa, não deixa a fila crescer sem fim e recusa o que deve. Os dois últimos juntam a ligação e o lobby, como os ecrãs os vão usar. Quase tudo passa pelo loopback, o endereço do próprio PC; os dois testes que esperam num `connect` sem resposta precisam de rede (ver o `UNROUTABLE`).

São 21 testes: 19 da ligação (`LinkTest`) e 2 dos dois lobbies a falar por sockets verdadeiros (`LobbiesOverTcpTest`). Correm com `python -m unittest tests.test_link`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)).

## O código, bloco a bloco

### As constantes

**Problema:** os testes precisam de números com nome: onde ligar, quanto esperar pela outra thread, onde cortar uma mensagem.

```python
LOOPBACK: str = "127.0.0.1"  # both ends on this PC: real sockets, no network needed
OTHER_LOOPBACK: str = "127.0.0.2"  # another of this PC's IPs, as a second network card is
ANY_FREE_PORT: int = 0  # the system picks one
UDP_PORT: int = 50123  # carried in the messages only; nothing listens on it
GUEST_UDP_PORT: int = 50124  # the same, for the guest
HOST_FIRST: int = 41  # the host's first match number; the game draws it at random
GUEST_FIRST: int = 200  # the guest PC's own first number
LEAVE_LIMIT_S: float = 10 * CLOSE_WAIT_S  # far above the close's wait, far below the connect's 5 s
WAIT_S: float = 2.0  # the longest a test waits for the other thread; on loopback it takes milliseconds
POLL_S: float = 0.001  # pause between two looks at the queue
QUIET_S: float = 0.2  # how long nothing must happen
SHORT_CONNECT_S: float = 0.05  # a connect's deadline that QUIET_S outlasts four times
SPLIT_AT: int = 3  # where a message is cut in two sends
GAP_S: float = 0.05  # between the two halves: long enough for them to come in two recvs
UNROUTABLE: str = "10.255.255.1"  # private, and no PC answers there: a connect that waits
INVALID_BYTE: bytes = b"\x00"  # no message starts with it
```

- O **loopback** (127.0.0.1) é o endereço do próprio PC. Os bytes não saem do PC, mas passam pelos mesmos sockets e pelo mesmo TCP do sistema.
- `OTHER_LOOPBACK` (127.0.0.2) também é o próprio PC, no Windows e no Linux, mas é outro IP: faz o papel de uma segunda placa de rede. No macOS só responde o 127.0.0.1, e o teste que o usa não corre lá.
- A porta 0 pede ao sistema uma porta livre. Assim, os testes nunca disputam a 50001 com um jogo aberto.
- As portas UDP só viajam dentro das mensagens; ninguém escuta nelas. São diferentes, para o teste ver que cada lado ficou com a do outro.
- `HOST_FIRST` e `GUEST_FIRST` são os primeiros números de partida de cada PC. São diferentes de propósito: o teste confere que a partida fica com o número do anfitrião, que é o árbitro.
- `LEAVE_LIMIT_S` é 10 vezes o `CLOSE_WAIT_S`, ou seja 1 s. É muito mais do que o `close` pode esperar (0,1 s) e muito menos do que os 5 s que o jogo congelava antes da correção. Vem da constante do `link.py`, por isso acompanha-a se ela mudar.
- `WAIT_S` é o tempo máximo que um teste espera pela outra thread. No loopback demora milissegundos; 2 s só serve para um teste falhar em vez de ficar preso.
- `QUIET_S` é o tempo em que nada pode acontecer, ou o tempo que se dá à thread para chegar ao `recv` ou ao `connect`.
- `SHORT_CONNECT_S` é um prazo do `connect` encurtado, para um teste provar em 200 ms o que com o prazo verdadeiro levava 5 s.
- `SPLIT_AT` e `GAP_S` servem para cortar uma mensagem em dois envios, com uma pausa entre eles, para chegarem em dois `recv`.
- `UNROUTABLE` é um endereço privado onde nenhum PC responde. Um `connect` para lá fica à espera, e é isso que dois testes precisam. Mas isto depende da rede: o pedido de ligação (o SYN) sai pela gateway, e ninguém responde. Sem rede nenhuma, o `connect` deve falhar logo (não se verificou). Nesse caso, o `test_closing_while_connecting_stops_the_thread` falha com a sua mensagem, e o `test_leaving_while_connecting_returns_at_once` passa sem provar nada.
- Os testes importam do `link.py` as constantes que conferem (`MAX_QUEUED`, `REUSE_ADDRESS`, `CONNECT_TIMEOUT_S`, `CLOSE_WAIT_S`), em vez de repetirem os números. Um teste troca o `CONNECT_TIMEOUT_S` pelo `SHORT_CONNECT_S`, com o `mock` da biblioteca padrão (`from unittest import mock`).

### Os auxiliares de fora da classe

**Problema:** com threads, o resultado não está pronto na linha seguinte. O teste tem de perguntar várias vezes, até um prazo.

```python
def _wait_until(condition: Callable[[], bool]) -> bool:
    deadline = time.perf_counter() + WAIT_S
    while not condition():
        if time.perf_counter() > deadline:
            return False
        time.sleep(POLL_S)
    return True


def _accepted(listener: LobbyListener, accepted: list[TcpLink]) -> bool:
    """One look at the listener, as a frame of the room's screen; what arrives goes in `accepted`."""
    link = listener.accept()
    if link is not None:
        accepted.append(link)
    return bool(accepted)
```

- `_wait_until` pergunta de milissegundo a milissegundo se a condição já se cumpriu, até ao prazo. Devolve verdadeiro se se cumpriu e falso se o prazo acabou. `Callable[[], bool]` quer dizer «uma função sem argumentos que devolve verdadeiro ou falso».
- `perf_counter` é um relógio preciso, para medir intervalos.
- `_accepted` é uma olhadela ao socket que escuta, como um frame do ecrã da sala faria. Se chegou uma ligação, guarda-a na lista. Devolve se a lista já tem alguma.
- A lista vem de fora porque o `_wait_until` só aceita uma condição sem argumentos: a condição devolve verdadeiro ou falso, e a ligação aceite fica na lista para o teste a usar.

**Problema:** um convidado que liga e desiste antes do frame do anfitrião deixa no `accept` uma ligação cortada, e esse instante não se provoca de propósito num teste.

```python
class _ResetBeforeAccept(socket.socket):
    """A listening socket whose first accept finds the caller already gone: Winsock reports it as
    WSAECONNRESET, Linux as ECONNABORTED. The next accepts are the real ones."""

    def __init__(self) -> None:
        super().__init__(socket.AF_INET, socket.SOCK_STREAM)
        self.resets: int = 1

    def accept(self) -> tuple[socket.socket, tuple[str, int]]:
        if self.resets > 0:
            self.resets -= 1
            raise ConnectionResetError("the caller reset the connection before the accept")
        return super().accept()
```

- No ficheiro, esta classe fica entre o `_wait_until` e o `_accepted`.
- É um socket verdadeiro com um só método trocado: herda do `socket.socket` e redefine o `accept` ([bases: Herança e classes abstratas](../../bases.md#herança-e-classes-abstratas)). O `super().__init__` cria o socket TCP como o `open_listener`.
- O primeiro `accept` dá o erro que o Windows dá nesse caso (`ConnectionResetError`). Os seguintes chamam o `accept` verdadeiro (`super().accept()`), e um convidado real pode entrar.
- O `LobbyListener` recebe o socket de fora, por isso o teste dá-lhe este, sem `mock`.

### Os auxiliares de `LinkTest`

**Problema:** muitos testes repetem os mesmos passos: abrir a sala, aceitar o convidado, esperar pelo que chega e fechar tudo no fim, mesmo quando o teste falha.

```python
class LinkTest(unittest.TestCase):
    def setUp(self) -> None:
        self.listener: LobbyListener = open_listener(ANY_FREE_PORT)
        self.addCleanup(self.listener.close)

    def _link(self, link: TcpLink) -> TcpLink:
        self.addCleanup(link.close)
        return link

    def _accept(self) -> TcpLink:
        """The host's side of a connection a guest has made."""
        accepted: list[TcpLink] = []
        self.assertTrue(_wait_until(lambda: _accepted(self.listener, accepted)), "the guest's connection never arrived")
        return self._link(accepted[0])

    def _receive(self, link: TcpLink, count: int) -> list[Message | LinkEvent]:
        """The next `count` items of the link's queue, waiting for them."""
        items: list[Message | LinkEvent] = []

        def enough() -> bool:
            items.extend(link.poll())
            return len(items) >= count

        self.assertTrue(_wait_until(enough), f"only {items} arrived")
        return items

    def _raw_guest(self) -> socket.socket:
        """A guest that writes bytes by hand, to cut and to break messages."""
        sock = socket.create_connection((LOOPBACK, self.listener.port), timeout=WAIT_S)
        self.addCleanup(sock.close)
        return sock
```

- `setUp` abre um `LobbyListener` numa porta livre antes de cada teste. `addCleanup` regista o fecho para o fim do teste, e o `unittest` corre-o mesmo que o teste falhe. Sem isso, um teste falhado deixava a porta aberta e a thread viva para o seguinte.
- `_link` regista o fecho de uma ligação no fim do teste, pela mesma razão, e devolve a própria ligação, para se usar numa linha só.
- `_accept` espera que a ligação do convidado chegue ao anfitrião, com o `_accepted`, uma olhadela por volta. O `lambda: ...` é uma função pequena, sem nome, escrita no sítio onde se usa; aqui, uma função sem argumentos que chama o `_accepted` com o listener e a lista. Se o prazo acabar, o teste falha com a mensagem «the guest's connection never arrived».
- `_receive` espera até a fila de uma ligação ter `count` coisas, e devolve-as. O `enough` é uma função definida dentro de outra: vê o `items` e o `link` da função de fora, junta-lhes o que o `poll` trouxe e diz se já chega. Se não chegar a tempo, a mensagem diz o que chegou (`f"only {items} arrived"`, uma f-string).
- `_raw_guest` é um convidado que escreve os bytes à mão, com um socket simples (`create_connection` faz o socket e o `connect` numa chamada). Serve para cortar mensagens ao meio e para mandar lixo, o que o `TcpLink` nunca faria.

### Os testes da ligação: `LinkTest`

O caminho normal.

**Problema:** provar que, com sockets verdadeiros, a ligação se faz e as mensagens passam inteiras nos dois sentidos.

```python
    def test_the_guest_connects_and_the_two_talk_both_ways(self) -> None:
        guest = self._link(connect(LOOPBACK, self.listener.port))
        host = self._accept()
        self.assertEqual(self._receive(guest, 1), [LinkEvent.CONNECTED])
        guest.send(Join(UDP_PORT))
        self.assertEqual(self._receive(host, 1), [Join(UDP_PORT)])
        host.send(Welcome(MinigameId.HOCKEY, UDP_PORT))
        self.assertEqual(self._receive(guest, 1), [Welcome(MinigameId.HOCKEY, UDP_PORT)])
```

- O convidado liga, o anfitrião aceita, e o convidado recebe o `CONNECTED`. Depois, um `Join` vai num sentido e um `Welcome` no outro, e cada um chega inteiro e igual.
- `test_nobody_has_connected_yet`: sem convidado, o `accept` devolve `None` e não espera.

**Problema:** a porta UDP de cada PC tem de ser apontada ao IP do outro, e o anfitrião só sabe o IP do convidado pelo que o `accept` viu.

```python
    def test_each_side_knows_the_other_pcs_ip(self) -> None:
        guest = self._link(connect(LOOPBACK, self.listener.port))
        host = self._accept()
        self.assertEqual(guest.peer_ip, LOOPBACK)  # the one it dialled
        self.assertEqual(host.peer_ip, LOOPBACK)  # the one the accept saw
```

- O convidado guarda o IP a que ligou. O anfitrião guarda o IP que o `accept` devolveu com a ligação nova ([`link.md`](../party/net/link.md)). É daqui que a sala tira o IP para apontar a porta UDP ([`session.md`](../party/net/session.md)).
- No loopback os dois IPs são `127.0.0.1`. O teste prova que cada lado guarda um IP e que é o do outro; com dois PCs, seriam dois IPs diferentes. Que o anfitrião usa o IP do convidado, e não o seu, prova-se no `test_session`, com IPs diferentes nos dois lados.

**Problema:** o anfitrião tem de saber qual dos seus IP o convidado marcou, para abrir ali a porta UDP. Num PC com duas placas, pode ser qualquer um dos dois.

```python
    @unittest.skipIf(sys.platform == "darwin", "macOS answers only on 127.0.0.1 unless told otherwise")
    def test_the_host_knows_which_of_its_ips_the_guest_dialled(self) -> None:
        guest = self._link(connect(OTHER_LOOPBACK, self.listener.port))
        host = self._accept()
        self.assertEqual(host.local_ip, OTHER_LOOPBACK)  # its UDP port binds there
        self.assertEqual(guest.local_ip, ANY_ADDRESS)  # the guest needs none
```

- O convidado liga ao 127.0.0.2, a «segunda placa». O anfitrião escuta em todas as placas, por isso aceita.
- O `local_ip` do anfitrião é o 127.0.0.2, o IP que o convidado marcou, e não o 127.0.0.1. É daqui que a sala tira o IP da porta UDP do anfitrião ([`session.md`](../party/net/session.md)).
- O convidado fica com `ANY_ADDRESS`: o socket dele ainda não estava ligado quando o objeto nasceu, e ele não precisa deste IP.
- Um mutante confirma: com o `local_ip` igual ao `peer_ip`, o teste falha.

O fluxo de bytes.

**Problema:** o TCP pode partir uma mensagem em dois `recv`, e o leitor tem de a entregar uma vez, inteira, e só no fim.

```python
    def test_a_message_cut_in_two_sends_arrives_once_whole(self) -> None:
        guest = self._raw_guest()
        host = self._accept()
        data = pack(Join(UDP_PORT))
        guest.sendall(data[:SPLIT_AT])
        time.sleep(GAP_S)
        self.assertEqual(host.poll(), [])
        guest.sendall(data[SPLIT_AT:])
        self.assertEqual(self._receive(host, 1), [Join(UDP_PORT)])
```

- O convidado à mão manda os 3 primeiros bytes de um `Join`, espera 50 ms e manda os outros 5. Entre os dois, o anfitrião não tem nada na fila; no fim, tem o `Join`, uma vez. É o *framing* da P8 Expanded p.25 com sockets a sério.
- `test_an_invalid_byte_ends_the_link`: um byte que não é de nenhuma mensagem acaba a ligação, e o anfitrião recebe o `CLOSED`.

O fecho.

**Problema:** o `close` tem de soltar a thread parada no `recv`, e o outro lado tem de saber que a ligação acabou.

```python
    def test_closing_one_side_stops_its_thread_and_ends_the_other(self) -> None:
        guest = self._link(connect(LOOPBACK, self.listener.port))
        host = self._accept()
        self._receive(guest, 1)  # connected
        time.sleep(QUIET_S)  # by now the thread waits in its recv
        self.assertTrue(guest.running)
        guest.close()
        self.assertTrue(_wait_until(lambda: not guest.running))  # the close set its recv free
        self.assertEqual(self._receive(host, 1), [LinkEvent.CLOSED])
        self.assertTrue(_wait_until(lambda: not host.running))
```

- O convidado liga-se, e o teste dá 200 ms à thread para chegar ao `recv`. Assim, o `close` apanha-a mesmo parada à espera, que é o caso que interessa.
- Depois do `close`, a thread do convidado acaba, e o anfitrião recebe o `CLOSED` e acaba também.
- O teste espera com o `_wait_until`, e não com um prazo fixo de 0,1 s, para não falhar ao acaso numa máquina ocupada. Foi uma correção da revisão.

**Problema:** o jogador pode sair enquanto o `connect` ainda espera resposta, e o `close` tem de soltar a thread parada lá.

```python
    def test_closing_while_connecting_stops_the_thread(self) -> None:
        guest = self._link(connect(UNROUTABLE, self.listener.port))
        time.sleep(QUIET_S)  # by now the thread waits in its connect
        self.assertTrue(guest.running, "the connect ended by itself: nothing waited there")
        guest.close()
        self.assertTrue(_wait_until(lambda: not guest.running))
        self.assertEqual(guest.poll(), [LinkEvent.REFUSED])  # it ended through the connect, not a crash
```

- Um `connect` para um endereço onde ninguém responde fica à espera. Passados 200 ms, o teste confirma que a thread ainda está viva, ou seja, parada no `connect`. Se o `connect` tivesse acabado sozinho, o teste falhava com essa mensagem, em vez de passar sem provar nada.
- O `close` faz falhar o `connect` a meio, e a thread acaba. Na fila fica o `REFUSED`: a thread saiu pelo `except` do `connect`, e não por um erro por tratar.
- Antes da revisão, este teste fechava logo, antes de a thread entrar no `connect`, e passava pelo outro caminho. Agora prova o que o nome diz.

**Problema:** o `close` pode chegar antes de a thread correr a primeira linha, e a thread tem de acabar pelo caminho normal, com o `REFUSED`, e não com um erro que ninguém trata.

```python
    def test_a_link_closed_before_its_thread_runs_is_refused(self) -> None:
        errors: list[threading.ExceptHookArgs] = []
        self.addCleanup(setattr, threading, "excepthook", threading.excepthook)
        threading.excepthook = errors.append  # an exception the thread does not handle lands here
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.close()  # as if `close` came before the thread's first line
        link = self._link(TcpLink(sock, (LOOPBACK, self.listener.port)))
        self.assertEqual(self._receive(link, 1), [LinkEvent.REFUSED])
        self.assertEqual(errors, [])
```

- É o teste da correção do `settimeout` dentro do `try` ([explicação](../party/net/link.md)). Na vida real, o `close` só chega antes da primeira linha da thread de vez em quando (8 vezes em 300 numa medição). O teste força essa ordem: dá ao `TcpLink` um socket já fechado.
- Um erro que uma thread não trata não faz falhar o teste: o Python só o escreve na consola. Para o apanhar, o teste troca o `threading.excepthook`, a função que o Python chama nesse caso, por `errors.append`, que guarda o erro numa lista. No fim, a lista tem de estar vazia.
- O `addCleanup(setattr, threading, "excepthook", threading.excepthook)` guarda a função original e repõe-na no fim, para os outros testes não ficarem com a troca.
- A thread tem de meter o `REFUSED` e acabar sem erro.

O teto da fila.

**Problema:** a fila não pode crescer sem fim, mas tudo o que um PC com este jogo manda tem de caber.

```python
    def test_a_flood_ends_the_link(self) -> None:
        guest = self._raw_guest()
        host = self._accept()
        guest.sendall(pack(Ready()) * (MAX_QUEUED + 1))  # the loop takes nothing meanwhile
        self.assertTrue(_wait_until(lambda: not host.running))
        items = host.poll()
        self.assertEqual(items[-1], LinkEvent.CLOSED)
        self.assertLessEqual(len(items), MAX_QUEUED + 1)  # the end comes on top of what fit

    def test_as_many_as_fit_wait_for_the_loop(self) -> None:
        guest = self._raw_guest()
        host = self._accept()
        guest.sendall(pack(Ready()) * MAX_QUEUED)
        time.sleep(QUIET_S)  # the thread has read them all by now
        self.assertTrue(host.running)
        self.assertEqual(host.poll(), [Ready()] * MAX_QUEUED)
```

- O primeiro manda 17 `Ready` de seguida, e o teste não tira nada da fila entretanto. A thread do anfitrião acaba a ligação. Na fila, o último é o `CLOSED`, e nunca há mais de 17 coisas: as que couberam e o `CLOSED` por cima.
- O segundo manda exatamente 16. Passados 200 ms, a ligação continua viva, e a fila tem os 16, pela ordem.
- Os dois juntos fixam a fronteira: 16 cabem, 17 não. `pack(Ready()) * 17` repete os bytes 17 vezes.
- Com o teto tirado (uma mutação feita à mão), o primeiro falha.

O socket do `accept`.

**Problema:** no Windows, o socket que o `accept` devolve pode não bloquear, e a thread do anfitrião acabava no primeiro `recv`.

```python
    def test_the_accepted_socket_waits_for_the_guest(self) -> None:
        self._raw_guest()
        host = self._accept()
        time.sleep(QUIET_S)
        self.assertTrue(host.running)  # it would end at once if the socket did not block
        self.assertEqual(host.poll(), [])
```

- O convidado liga e não diz nada. 200 ms depois, a thread do anfitrião continua viva, à espera, e a fila está vazia.
- É o teste do `setblocking(True)` do `accept`. No Windows, sem essa linha, o primeiro `recv` dava `BlockingIOError`, e a thread acabava logo ([explicação](../party/net/link.md)).

**Problema:** depois de ligar, o `recv` do convidado não pode herdar o prazo de 5 s do `connect`, ou uma ligação calada acabava sozinha.

```python
    def test_once_connected_the_guest_waits_past_the_connects_deadline(self) -> None:
        self.enterContext(mock.patch("party.net.link.CONNECT_TIMEOUT_S", SHORT_CONNECT_S))
        guest = self._link(connect(LOOPBACK, self.listener.port))
        self._accept()
        self.assertEqual(self._receive(guest, 1), [LinkEvent.CONNECTED])
        time.sleep(QUIET_S)  # nobody says anything
        self.assertTrue(guest.running)  # with the deadline left on, its recv would have ended
        self.assertEqual(guest.poll(), [])
```

- `mock.patch` troca o `CONNECT_TIMEOUT_S` do `link.py` por 0,05 s enquanto o teste corre. O `enterContext` desfaz a troca no fim, mesmo que o teste falhe. A thread lê a constante do módulo quando corre o `settimeout`, por isso apanha o valor trocado. Assim, o teste não espera 5 s.
- O convidado liga-se, e ninguém diz nada durante 200 ms, quatro vezes o prazo encurtado.
- A thread tem de continuar viva, com a fila vazia. Sem o `settimeout(None)` depois do `connect`, o `recv` dava erro aos 0,05 s, e a thread acabava com o `CLOSED`. Confirmou-se tirando essa linha: este teste falha, e só ele ([explicação](../party/net/link.md)).

A porta.

**Problema:** uma sala tem um convidado e uma porta fixa, por isso o anfitrião tem de largar a porta no fim, recusar um segundo anfitrião no mesmo PC, e o convidado tem de saber quando não há sala.

```python
    def test_after_the_first_guest_the_room_stops_listening(self) -> None:
        self._raw_guest()
        self._accept()
        self.assertTrue(self.listener.closed)
        self.assertIsNone(self.listener.accept())
        again = open_listener(self.listener.port)  # the port is free again
        again.close()

    def test_a_second_host_on_the_same_port_fails(self) -> None:
        with self.assertRaises(OSError):
            open_listener(self.listener.port)

    def test_the_port_comes_back_after_a_whole_room(self) -> None:
        guest = self._link(connect(LOOPBACK, self.listener.port))
        host = self._accept()
        self._receive(guest, 1)
        host.close()
        guest.close()
        again = open_listener(self.listener.port)
        again.close()

    def test_no_room_there_is_refused(self) -> None:
        free = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        free.bind((LOOPBACK, ANY_FREE_PORT))
        port = free.getsockname()[1]
        free.close()  # nobody listens on it now
        guest = self._link(connect(LOOPBACK, port))
        items: list[Message | LinkEvent] = []
        deadline = time.perf_counter() + CONNECT_TIMEOUT_S + WAIT_S
        while not items and time.perf_counter() < deadline:
            items.extend(guest.poll())
            time.sleep(POLL_S)
        self.assertEqual(items, [LinkEvent.REFUSED])
```

- `test_after_the_first_guest_the_room_stops_listening`: depois do primeiro convidado, o anfitrião deixa de escutar, o `accept` devolve `None`, e a porta fica livre para outro jogo a abrir.
- `test_a_second_host_on_the_same_port_fails`: um segundo anfitrião na mesma porta dá `OSError`.
- `test_the_port_comes_back_after_a_whole_room`: depois de uma sala inteira, com as duas ligações fechadas, a mesma porta volta a abrir-se.
- `test_no_room_there_is_refused`: o teste pede uma porta livre, fecha-a, e o convidado liga para lá. Recebe o `REFUSED`. Este espera até 7 s, o prazo do `connect` mais 2 s, porque no Windows a recusa levou 2 s.

**Problema:** a opção `SO_REUSEADDR` faz falta em Linux e macOS e estraga o «um anfitrião por PC» no Windows, por isso tem de ficar ligada só fora do Windows.

```python
    def test_the_address_is_reused_only_off_windows(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener = LobbyListener(sock, ANY_FREE_PORT)
        self.addCleanup(listener.close)
        self.assertEqual(bool(sock.getsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR)), REUSE_ADDRESS)
        self.assertEqual(REUSE_ADDRESS, sys.platform != "win32")
```

- O teste cria o socket ele próprio, para depois perguntar ao sistema se a opção ficou ligada (`getsockopt`). Tem de bater com o `REUSE_ADDRESS`.
- A segunda linha fixa a regra: ligada fora do Windows, desligada no Windows. Se alguém trocasse a regra, o teste falhava.
- No Windows, o `test_a_second_host_on_the_same_port_fails` e o `test_the_port_comes_back_after_a_whole_room` provam as duas razões: sem a opção, um segundo anfitrião dá erro, e a porta volta logo.

**Problema:** um convidado que desiste entre o seu `connect` e o frame do anfitrião não pode fechar o jogo do anfitrião, nem a sala.

```python
    def test_a_caller_gone_before_the_accept_leaves_the_room_listening(self) -> None:
        listener = LobbyListener(_ResetBeforeAccept(), ANY_FREE_PORT)
        self.addCleanup(listener.close)
        self.assertIsNone(listener.accept())
        self.assertFalse(listener.closed)
        guest = connect(LOOPBACK, listener.port)
        self.addCleanup(guest.close)
        accepted: list[TcpLink] = []
        self.assertTrue(_wait_until(lambda: _accepted(listener, accepted)))
        self.addCleanup(accepted[0].close)
```

- O primeiro `accept` encontra a ligação cortada: devolve `None`, como sem ninguém, e o socket continua a escutar (`closed` falso).
- Depois, um convidado verdadeiro liga e entra. A sala não ficou estragada pelo corte.
- Antes da correção, o primeiro `accept` deixava subir o `ConnectionResetError`, e o teste dava erro. Foi a revisão que o apontou.

### Os dois lobbies por sockets verdadeiros: `LobbiesOverTcpTest`

**Problema:** os testes do lobby usam uma ligação falsa, e os da ligação não usam o lobby. Falta provar que os dois encaixam, como os ecrãs os vão usar: um `update` de cada lado por frame, com o tempo que passou de verdade.

```python
class LobbiesOverTcpTest(unittest.TestCase):
    """The two lobbies over real sockets on this PC, as the screens will drive them: each frame,
    one update on each side, with the time that really went by."""

    def setUp(self) -> None:
        listener = open_listener(ANY_FREE_PORT)
        self.addCleanup(listener.close)
        self.guest: GuestLobby = GuestLobby(connect(LOOPBACK, listener.port), GUEST_UDP_PORT, MatchNumbers(GUEST_FIRST))
        self.addCleanup(self.guest.leave)
        accepted: list[TcpLink] = []
        self.assertTrue(_wait_until(lambda: _accepted(listener, accepted)), "the guest's connection never arrived")
        self.host: HostLobby = HostLobby(accepted[0], UDP_PORT, MinigameId.HOCKEY, MatchNumbers(HOST_FIRST))
        self.addCleanup(self.host.leave)
        self.host_events: list[LobbyEvent] = []
        self.guest_events: list[LobbyEvent] = []
        self.last_ns: int = time.perf_counter_ns()

    def _frames_until(self, condition: Callable[[], bool]) -> None:
        def framed() -> bool:
            now = time.perf_counter_ns()
            frame_ns, self.last_ns = now - self.last_ns, now
            self.host_events.extend(self.host.update(frame_ns))
            self.guest_events.extend(self.guest.update(frame_ns))
            return condition()

        self.assertTrue(_wait_until(framed), f"host saw {self.host_events}, guest saw {self.guest_events}")

    def _both_saw(self, event: LobbyEvent) -> bool:
        return event in self.host_events and event in self.guest_events
```

- O `setUp` monta uma sala inteira: o anfitrião escuta, o convidado liga-se com o seu lobby, e o anfitrião aceita e cria o seu. Cada PC tem o seu contador de partidas: 41 no anfitrião, 200 no convidado.
- No fim, o `addCleanup` chama o `leave` dos dois lobbies, que fecha as ligações. Sair duas vezes não faz nada, por isso não faz mal se o teste já tiver saído.
- `_frames_until` faz de game loop: em cada volta do `_wait_until`, mede o tempo desde a volta anterior (`perf_counter_ns`, em nanossegundos, [bases: Tempo em nanossegundos](../../bases.md#tempo-em-nanossegundos)) e chama um `update` de cada lado com esse tempo. Os eventos de cada lado juntam-se numa lista.
- `frame_ns, self.last_ns = now - self.last_ns, now` faz as duas atribuições de uma vez: o lado direito calcula-se primeiro, com o `last_ns` antigo.
- Se a condição não se cumprir a tempo, a mensagem diz o que cada lado viu.
- `_both_saw` pergunta se os dois lados já receberam um evento.

**Problema:** uma sala entre dois PCs só se vê a funcionar com ligações a sério: os dois têm de se conhecer, dizer sim e começar a mesma partida, e a saída do convidado tem de chegar ao anfitrião.

```python
    def test_join_both_yeses_start_and_leave(self) -> None:
        self._frames_until(lambda: self._both_saw(LobbyEvent.JOINED))
        self.assertEqual((self.host.peer_udp_port, self.guest.peer_udp_port), (GUEST_UDP_PORT, UDP_PORT))
        self.host.ready()
        self.guest.ready()
        self._frames_until(lambda: self._both_saw(LobbyEvent.STARTED))
        self.assertEqual((self.host.match_number, self.guest.match_number), (HOST_FIRST, HOST_FIRST))
        self.guest.leave()
        self._frames_until(lambda: self.host.closed)
        self.assertEqual(self.host_events[-1], LobbyEvent.OTHER_LEFT)
```

- A sala inteira, pela rede a sério. Os dois conhecem-se (`JOINED`), e cada um fica com a porta UDP do outro.
- Os dois dizem sim no mesmo frame, e os dois veem a partida começar. O número é o 41, o do anfitrião, nos dois lados: o anfitrião é o árbitro, e o 200 do convidado não conta.
- O convidado sai, e o último evento do anfitrião é o `OTHER_LEFT`: o `Leave` chegou antes do fim da ligação.

**Problema:** sair da sala com o `connect` a meio não pode congelar o jogo à espera do prazo do `connect`.

```python
    def test_leaving_while_connecting_returns_at_once(self) -> None:
        guest = GuestLobby(connect(UNROUTABLE, LOBBY_PORT), GUEST_UDP_PORT, MatchNumbers(GUEST_FIRST))
        time.sleep(QUIET_S)  # by now its thread waits in the connect
        started = time.perf_counter()
        guest.leave()
        self.assertLess(time.perf_counter() - started, LEAVE_LIMIT_S)
```

- É o teste do erro que a revisão chamou bloqueador: sair da sala com o `connect` a meio congelava o jogo 5 s.
- O convidado liga-se a um endereço onde ninguém responde, e o teste dá 200 ms à thread para ficar parada no `connect`. Depois, o `leave` tem de voltar em menos de 1 s.
- Com o `leave` antigo, que mandava o `Leave` antes de saber se estava ligado, o teste falha. Com o novo, o `leave` só fecha, e o `close` espera no máximo 0,1 s pela thread.
- Este teste não usa a sala do `setUp`: cria o seu convidado, sem anfitrião.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Socket TCP (`SOCK_STREAM`) | P8 p.14 | todos os testes usam sockets verdadeiros, no loopback |
| Servidor e cliente TCP: o `connect` bloqueia, ler até `if not data` | P8 pp.16–17 | o fecho de um lado acaba o outro; o `connect` parado é solto pelo `close` |
| Ciclo de vida do socket TCP: `bind`, `listen`, `accept` | P8 Expanded p.24 | os testes da porta e do primeiro convidado |
| *Framing* explícito | P8 Expanded p.25 | a mensagem cortada em dois envios; o byte inválido |
| Limitar as filas de receção | P8 Expanded p.28 | 16 esperam pelo loop, 17 acabam a ligação |
| Um timeout é uma decisão de política | P8 Expanded p.43 | a recusa espera até 7 s; sair a meio do `connect` volta já; uma ligação calada passa do prazo do `connect` |
| Trabalhador que espera; o resultado aplica-se numa fase do frame | P7 Expanded pp.22 e 27 | o `LobbiesOverTcpTest` corre um `update` de cada lado por frame |
| Event Queue com duas threads | P4 pp.34–35 | o `_receive` tira da fila como o loop |

Fora dos slides: o `addCleanup` e o `lambda`, o `mock.patch` com o `enterContext`, o `threading.excepthook`, o `socket.create_connection`, o `getsockopt` e o loopback.

## O que dizer na defesa

- "Os testes da ligação usam sockets verdadeiros no loopback, porque o que se testa é a rede: o `connect`, a thread, o fecho e o modo do socket do `accept`. Foi assim que apanhámos o `accept` do Windows."
- "Cada correção da revisão tem um teste que falha sem ela: sair com o `connect` a meio volta em menos de 1 s, um `close` antes da thread dá `REFUSED` sem erro perdido, a fila não passa de 16, e uma ligação calada sobrevive ao prazo do `connect`."
- "O `LobbiesOverTcpTest` junta as duas metades: os dois lobbies a falar por sockets, com um `update` de cada lado por frame, do `Join` ao `Start` e à saída."

## Perguntas que o docente pode fazer

1. **Porque usam sockets verdadeiros, e não uma ligação falsa, como no lobby?** Porque aqui o que se testa é a ligação: o `connect`, a thread, o fecho e o modo do socket do `accept`. Uma ligação falsa não apanhava o problema do Windows com o `accept`, nem o `send` que esperava pelo `connect`.
2. **Testes com threads e tempo não falham ao acaso?** Quase todos esperam até a condição se cumprir, com o `_wait_until` e um prazo largo. Os que contam com o tempo têm folga: no loopback, cada coisa leva milissegundos, e eles dão 200 ms. O da mensagem cortada só exige que nada chegue antes da segunda metade, que ainda não foi mandada. O do `leave` aceita até 1 s, e o `close` espera no máximo 0,1 s. Os do `connect` parado falham com uma mensagem clara se o `connect` acabar sozinho, em vez de passarem sem provar nada.
3. **Precisam de dois PCs para correr isto?** Não. Os dois lados estão no mesmo PC, no loopback. Mas os dois testes que esperam num `connect` sem resposta precisam de rede: o pedido sai pela gateway, e ninguém responde. Sem rede nenhuma, o `connect` deve falhar logo, e esses dois deixam de provar o que dizem (não se verificou). Entre dois PCs, no hotspot, falta o ensaio.
4. **Como sabem que o `close` é rápido?** Os testes do fecho confirmam que a thread acaba logo depois do `close`, e o do `leave` mede menos de 1 s com o `connect` a meio. A medição deu 0,5 ms para soltar o `recv`.
5. **Como testam um erro dentro de uma thread, se o `unittest` não o vê?** Um erro por tratar numa thread só aparece escrito na consola, e o teste passava na mesma. Por isso o teste troca o `threading.excepthook` por uma função que guarda o erro numa lista, e exige a lista vazia.
6. **Porque é que esse teste dá ao `TcpLink` um socket já fechado?** Para forçar a ordem que só acontecia às vezes: o `close` antes da primeira linha da thread. Numa medição, foram 8 vezes em 300. Com o socket já fechado, acontece sempre, e o teste não depende da sorte.
7. **Para que serve o `LobbiesOverTcpTest`, se já testam o lobby e a ligação à parte?** Os testes à parte provam cada metade. Este prova que encaixam: o lobby lê a fila do `TcpLink` verdadeiro, com threads e tempo real, como os ecrãs o vão fazer.
8. **Porque é que o teste do convidado que desiste usa um socket falso, se os outros usam verdadeiros?** Porque o corte tem de cair entre o `connect` do convidado e o `accept` do anfitrião, e no loopback esse intervalo é de microssegundos. Um teste que o tentasse provocar passava ou falhava ao acaso. O socket falso só troca o primeiro `accept`; o convidado que entra a seguir é verdadeiro.
