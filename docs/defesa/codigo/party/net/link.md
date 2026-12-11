# `party/net/link.py`

**Em resumo:** este ficheiro é a ligação TCP entre os dois PCs, a parte que fala com a rede. Esperar pela rede pode levar segundos, e o jogo não pode parar, por isso quem espera é um segundo trabalhador, uma thread, que deixa o que chega numa fila. O jogo vê a fila uma vez por frame. As regras da conversa estão ao lado, em `lobby.py`.

## A ideia, sem código

Pensa num restaurante com uma rececionista ao telefone. O cozinheiro não pode largar o fogão para esperar que alguém ligue. A rececionista fica ao telefone, escreve cada pedido num papel e põe-no num tabuleiro. O cozinheiro olha para o tabuleiro entre dois pratos e trata os papéis pela ordem em que lá foram postos. Quando o cozinheiro quer dizer alguma coisa ao cliente, fala ele próprio ao telefone, porque isso é rápido.

Aqui, o cozinheiro é o game loop, a rececionista é a thread da ligação, o tabuleiro é a fila e o telefone é o socket TCP. É o padrão Event Queue da P4 pp.34–35, na forma com duas threads da p.35. A decisão está no ADR 0029.

Do lado do anfitrião há ainda a porta de entrada: o socket que espera pelo convidado. Esse não precisa de rececionista. Quando o convidado chega, o sistema já completou a ligação e guardou-a; o jogo só a vai buscar, uma vez por frame.

## O código, bloco a bloco

### Importações e constantes

**Problema:** a ligação precisa de sockets, de threads e de uma fila entre elas, e de alguns números com nome.

```python
import queue
import socket
import sys
import threading

from party.net.lobby import LinkEvent, Message, MessageReader, pack

LOBBY_PORT: int = 50001  # the host listens here; the room's announcement carries no port (ADR 0029)
ANY_ADDRESS: str = ""  # listen on every network card, as the rooms do
BACKLOG: int = 1  # connections the system holds before the accept: one guest per room
CONNECT_TIMEOUT_S: float = 5.0  # a host gone from the network never answers; a refusal came in 2 s on Windows
RECV_SIZE: int = 4096  # bytes per recv; a lobby message has at most 8
CLOSE_WAIT_S: float = 0.1  # how long `close` waits for the thread; it ended in 0.5 ms on Windows
# A peer that follows the rules leaves at most 5 items between two frames, all on the guest's side:
# the host's yes, the start, the host's yes to the rematch, a leave and the end. Above this, it is
# flooding, and the link ends.
MAX_QUEUED: int = 16
# Linux and macOS keep a closed room's port taken for a while (TIME_WAIT), and SO_REUSEADDR lets a
# new room bind it at once. On Windows the same option let a second game listen on the same port
# (measured), and the port came back at once without it.
REUSE_ADDRESS: bool = sys.platform != "win32"
```

- `socket` é a biblioteca de sockets do Python. Um **socket** é a ponta de uma ligação: o programa entrega-lhe dados e o sistema manda-os pela rede, e ao contrário (P8 p.14).
- `threading` cria threads. Uma **thread** é um segundo trabalhador dentro do mesmo programa, que corre ao mesmo tempo que o primeiro. `queue` tem filas feitas para passar coisas entre threads. Nenhuma das duas vem dos slides; a ideia de passar trabalho que espera a um trabalhador vem da P7 Expanded p.22.
- `sys` só serve para saber em que sistema o jogo corre (`sys.platform`), por causa do `REUSE_ADDRESS`.
- Do `lobby.py` vêm as mensagens, o `pack`, o leitor que corta o fluxo em mensagens e os eventos da ligação ([explicação](lobby.md)).
- `LOBBY_PORT` é a porta onde o anfitrião espera. É fixa, porque o anúncio da sala só leva a marca, a versão e o minijogo (ADR 0028), e o convidado tem de saber para onde ligar. O preço é um anfitrião por PC (ver os limites).
- `ANY_ADDRESS` vazio quer dizer «em todas as placas de rede», como nas salas.
- `BACKLOG` é quantas ligações o sistema guarda à espera do `accept`. Uma sala tem um convidado, por isso chega uma.
- `CONNECT_TIMEOUT_S` é quanto tempo o convidado espera pela ligação. Um PC que saiu da rede nunca responde, e sem prazo o convidado esperava muito tempo. No Windows, uma recusa levou 2 s a chegar, por isso o prazo tem folga.
- `RECV_SIZE` é quantos bytes se pedem de cada vez. Uma mensagem do lobby tem no máximo 8, por isso 4096 sobra.
- `CLOSE_WAIT_S` é quanto tempo o `close` espera que a thread acabe. Mediu-se 0,5 ms no Windows; 0,1 s é um teto.
- `MAX_QUEUED` é o máximo de coisas que a fila pode ter à espera do loop. Um PC com este jogo deixa, entre dois frames, no máximo 5, todos do lado do convidado: o `Ready` do anfitrião, o `Start`, o `Ready` do anfitrião para a revanche, um `Leave` e o `CLOSED`. O `CONNECTED` e o `Welcome` nunca chegam no frame de um `Start`, porque o `Start` espera pelo «sim» do convidado, que só se dá depois do `Welcome`. 16 dá folga mais do que dupla. Acima disso, do outro lado não está este jogo, e a thread acaba a ligação (ver o `_run`). É o que a P8 Expanded p.28 pede: «Bound receive and send queues».
- `REUSE_ADDRESS` diz se o socket que escuta usa a opção `SO_REUSEADDR`: sim em Linux e macOS, não em Windows. A razão está no `LobbyListener`.

### `TcpLink`: uma ligação, com a sua thread

**Problema:** o `connect` e o `recv` podem esperar segundos, e o loop tem 16,7 ms por frame (P7 Expanded p.22). Quem espera tem de ser outra thread, e o que ela recebe tem de chegar ao loop sem os dois se atropelarem.

```python
class TcpLink:
    """One TCP connection to the other PC. Every call that can wait runs in the link's thread: the
    guest's connect, which took 2 s to be refused on Windows, and each recv, which waits until the
    other side says something. The loop's thread only sends, and drains the queue once per frame.
    The socket is the one thing the two threads share. Once connected, a few bytes go into the
    system's buffer at once, with the connect's deadline or without it (a few microseconds, both
    measured); a send while the connect is under way waits for that deadline, 5 s (measured), so
    the lobby sends nothing before CONNECTED. `queue.SimpleQueue` is safe between threads, and the
    thread touches nothing else of the game, so there is no lock. The thread is a daemon: one that
    is still waiting never keeps the game from closing."""

    __slots__ = ("_sock", "_inbox", "_items", "_thread", "peer_ip", "local_ip")

    def __init__(self, sock: socket.socket, address: tuple[str, int], connected: bool = False) -> None:
        """`address` is the other PC's. With `connected`, `sock` is already connected there, as the
        host's accepted socket is. Otherwise the thread first connects it, as the guest does, and
        reports how it went."""
        self.peer_ip: str = address[0]  # the match's datagrams are kept only from there (ADR 0031)
        # This PC's IP on the connection, the one the guest dialled: the host's UDP port binds to it (ADR 0031). The
        # guest's is known only once connected, and it needs none: ANY_ADDRESS, every card.
        self.local_ip: str = sock.getsockname()[0] if connected else ANY_ADDRESS
        self._sock: socket.socket = sock
        self._inbox: queue.SimpleQueue[Message | LinkEvent] = queue.SimpleQueue()
        self._items: list[Message | LinkEvent] = []  # reused by every poll
        to_connect = None if connected else address
        self._thread: threading.Thread = threading.Thread(target=self._run, args=(to_connect,), name="lobby-link", daemon=True)
        self._thread.start()
```

- Tudo o que pode esperar corre na thread: o `connect` do convidado e cada `recv`. O loop só faz o que é rápido: mandar uns bytes, e só depois de ligado, e esvaziar a fila uma vez por frame.
- `_inbox` é a fila. A `SimpleQueue` é uma fila FIFO (o primeiro a entrar é o primeiro a sair) que duas threads podem usar ao mesmo tempo sem se atropelarem (em inglês, *thread-safe*). A thread só mete, o loop só tira.
- Porque não é preciso um cadeado (*lock*)? Um lock serve para duas threads não mexerem no mesmo dado ao mesmo tempo. Aqui, a thread não toca em mais nada do jogo: só no socket e na fila. O lobby, os ecrãs e a partida vivem todos na thread do loop.
- O socket é a única coisa que as duas threads partilham. A da ligação só recebe, o loop só manda. Uma ligação TCP tem os dois sentidos independentes, e o sistema aceita um envio e uma receção ao mesmo tempo no mesmo socket.
- Mas o modo do socket também é partilhado, e foi aí que esteve um erro. Um socket com prazo (`settimeout`) faz o `sendall` do Python esperar que o socket possa escrever antes de mandar. Com o `connect` a meio, o socket só pode escrever quando a ligação se faz. Antes da correção, um jogador que saísse da sala com o `connect` a meio ficava com o jogo congelado até ao fim do prazo: 5,0 s, medido no Windows.
- Por isso o lobby não manda nada antes de a ligação se fazer: o `Join` só sai depois do `CONNECTED`, e o `leave` só manda o `Leave` depois de os dois se conhecerem ([explicação](lobby.md)). Depois de ligado, o socket pode escrever logo, e um `sendall` de 8 bytes volta em microssegundos, com o prazo ou sem ele: 1000 envios por loopback, no Windows, deram uma média de 3,7 µs com o prazo de 5 s e de 2,6 µs sem prazo. O prazo que a thread tira depois do `connect` é uma regra do `recv`, não do envio (ver o `_run`).
- `_items` é a lista que o `poll` devolve, sempre a mesma, para não criar uma por frame.
- O mesmo `TcpLink` serve os dois lados, e os dois dão o endereço do outro PC. No anfitrião, o socket já vem ligado do `accept`, e `connected` é verdadeiro. No convidado, `connected` fica no valor por defeito, falso, e a thread liga-se primeiro a `address`. `to_connect` é o que a thread recebe: o endereço, se tiver de ligar, ou `None`.
- `peer_ip` é o IP do outro PC, o primeiro elemento do par (IP, porta). A sala usa-o para apontar a porta UDP, que depois só aceita datagramas desse IP ([`session.md`](session.md), [`datagrams.md`](datagrams.md)). É um atributo público porque a sala o lê, e cumpre o contrato `PeerLink`.
- `local_ip` é o contrário: o IP deste PC na ligação. No anfitrião, o `getsockname()` do socket aceite dá o endereço deste lado, e o `[0]` é o IP, o mesmo que o convidado marcou. A sala abre ali a porta UDP do anfitrião, para os estados saírem do IP de onde o convidado os espera, mesmo num PC com duas placas na mesma rede ([`datagrams.md`](datagrams.md)). No convidado, o socket ainda não está ligado quando o objeto nasce, e no Windows o `getsockname` de um socket assim dá erro (medido: erro 10022). O convidado também não precisa dele, e fica `ANY_ADDRESS`, todas as placas. A expressão `a if condição else b` vale `a` quando a condição é verdadeira e `b` quando é falsa.
- `connected: bool = False` é um parâmetro com valor por defeito ([bases: Funções](../../../bases.md#funções)): quem não o dá, como o `connect` do convidado, fica com `False`.
- `threading.Thread(target=self._run, ...)` prepara a thread para correr o método `_run`, e o `start` põe-na a correr. O nome `lobby-link` aparece nas ferramentas de depuração.
- `daemon=True` quer dizer que esta thread não segura o programa: quando o jogo fecha, ela acaba com ele, mesmo que esteja à espera de um `recv` ou de um `connect`.
- `__slots__` fixa os atributos, como nas dataclasses com `slots=True` ([bases: Dataclasses](../../../bases.md#dataclasses)).

### `running`, `send` e `poll`: o que o loop chama

**Problema:** o loop tem de mandar mensagens e de ir buscar o que chegou, sem nunca esperar.

```python
    @property
    def running(self) -> bool:
        """Whether the thread still reads. After `close` it does not."""
        return self._thread.is_alive()

    def send(self, message: Message) -> None:
        """From the loop's thread. `sendall`, because one `send` may take only part of the bytes.
        OSError if the connection fell."""
        self._sock.sendall(pack(message))

    def poll(self) -> list[Message | LinkEvent]:
        """What the thread queued before this call, oldest first: the queue keeps the stream's
        order. The list is reused on the next poll."""
        items = self._items
        items.clear()
        for _ in range(self._inbox.qsize()):  # only this thread takes, so they are all still there
            items.append(self._inbox.get_nowait())
        return items
```

- `running` diz se a thread ainda está viva. Os testes usam-no para provar que o `close` a para. `@property` faz um método ler-se como um atributo ([bases](../../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)).
- `send` passa a mensagem a bytes e manda-a. Usa `sendall`, como os exemplos da P8 Expanded pp.24–25, porque um `send` sozinho pode mandar só parte dos bytes e dizer quantos mandou; o `sendall` repete até ir tudo. Se a ligação caiu, dá `OSError`, e o lobby trata disso ([explicação](lobby.md)).
- `send` corre no loop e, depois de ligado, não espera, com prazo ou sem ele: o sistema copia os bytes para o seu buffer de envio e volta logo. Com 1 a 8 bytes por mensagem, o buffer nunca enche.
- Antes de ligado, o `send` ficava à espera de poder escrever até ao fim do prazo do socket, como se viu no bloco anterior. Quem o garante é o lobby, que não manda nada antes do `CONNECTED`, e não o `send`.
- `poll` tira da fila o que lá estava quando começou, pela ordem. `qsize()` diz quantos são, e `get_nowait` tira um sem esperar. Como só o loop tira, os que foram contados continuam lá.
- O que chegar durante o `poll` fica para o frame seguinte (P7 Expanded p.23, «limitar o trabalho por frame»). O `NetworkController` faz o mesmo com os datagramas ([explicação](remote_commands.md)).
- Só isso não chegava: um frame tirava pouco, mas a fila podia crescer sem fim enquanto o loop não a visse. Por isso a fila nunca passa de `MAX_QUEUED`, mais o `CLOSED`: a thread acaba a ligação antes disso (ver o `_run`). Assim, o trabalho de cada frame tem um teto de 17 coisas, mesmo que o outro lado mandasse bytes sem parar.

### `close`: acabar a ligação

**Problema:** ao sair da sala, a ligação tem de fechar já, o outro lado tem de saber, e a thread, que pode estar parada num `recv`, tem de acabar.

```python
    def close(self) -> None:
        """End the connection, from the loop's thread. The shutdown makes the other side read the
        end of the stream and the thread's recv return at once. Before the guest is connected there
        is nothing to shut down, and the close alone makes its connect fail at once. Both measured
        on Windows."""
        try:
            self._sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass  # not connected yet, or the connection already fell: the close is all that is left
        self._sock.close()
        self._thread.join(CLOSE_WAIT_S)
```

- `shutdown(SHUT_RDWR)` acaba a ligação nos dois sentidos. O outro PC lê o fim do fluxo (um `recv` vazio), e o `recv` da nossa thread volta logo. A P8 Expanded p.25 usa o `shutdown(SHUT_WR)`, só no sentido de envio, para o servidor saber que o cliente acabou.
- Antes de o convidado estar ligado, não há ligação para acabar, e o `shutdown` dá `OSError`. Ignora-se: nesse caso, o `close` chega, e faz falhar logo o `connect` que a thread tinha a meio. O mesmo se a ligação já tiver caído. O comentário diz os dois casos.
- `close` liberta o socket.
- `join(CLOSE_WAIT_S)` espera que a thread acabe, no máximo 0,1 s. No Windows, acabou em 0,5 ms. Se demorasse mais, o loop seguia na mesma, e a thread, que é daemon, acabava sozinha quando o seu `recv` falhasse.

### `_run`: a thread

**Problema:** a thread tem de ligar (no convidado) e depois ler até a ligação acabar, entregando ao loop só mensagens inteiras e pela ordem.

```python
    def _run(self, address: tuple[str, int] | None) -> None:
        """The thread: connect if asked to, then read until the stream ends. It only puts things in
        the queue, whole messages and the link's events, in the order they happened, and never more
        than MAX_QUEUED at once (P8 Expanded p.28: "Bound receive and send queues")."""
        if address is not None:
            try:
                self._sock.settimeout(CONNECT_TIMEOUT_S)  # fails too if `close` came first
                self._sock.connect(address)  # blocks until accepted (P8 p.17)
                self._sock.settimeout(None)  # from now on each recv waits as long as it takes
            except OSError:  # refused, no answer in time, or closed by `close` meanwhile
                self._inbox.put(LinkEvent.REFUSED)
                return
            self._inbox.put(LinkEvent.CONNECTED)
```

- Só o convidado passa por aqui. `connect` liga ao anfitrião e fica parado até a ligação se fazer, como na P8 p.17 («block until accepted»). É por isso que corre na thread.
- `settimeout(CONNECT_TIMEOUT_S)` põe um prazo de 5 s ao `connect`. Depois de ligar, `settimeout(None)` tira o prazo: cada `recv` espera o tempo que for preciso (P8 Expanded p.43: um timeout é uma decisão de política). O prazo para os dois se conhecerem vive no lobby, que é Python puro e se testa sem esperar 5 s ([explicação](lobby.md)).
- Sem o `settimeout(None)`, cada `recv` ficava com o prazo de 5 s do `connect`. Cinco segundos sem o anfitrião dizer nada, com os jogadores a pensar no «sim», acabavam a ligação: o `recv` dava erro, e a thread punha o `CLOSED` na fila. O teste `test_once_connected_the_guest_waits_past_the_connects_deadline` apanha-o, com o prazo encurtado para 0,05 s (`tests/test_link.py`).
- O envio do loop não depende desta linha: depois de ligado, o `sendall` volta logo, com prazo ou sem ele. O que o protege é a regra do lobby, que não manda nada antes de ler o `CONNECTED` (ver o `TcpLink`).
- Qualquer `OSError` quer dizer que não se ligou: ninguém escuta nessa porta (recusada), ninguém respondeu a tempo, ou o `close` fechou o socket a meio. A thread mete o `REFUSED` na fila e acaba.
- O `settimeout` também está dentro do `try`, e foi uma correção. Se o jogador sair logo a seguir a escolher a sala, o `close` pode chegar antes de a thread correr a primeira linha. Num socket fechado, o próprio `settimeout` dá `OSError` (no Windows, o `WinError 10038`). Fora do `try`, esse erro matava a thread sem ninguém o tratar: um erro escrito na consola e nenhum `REFUSED`. Aconteceu 8 vezes em 300 numa medição. O teste `test_a_link_closed_before_its_thread_runs_is_refused` apanha-o.
- Se ligou, mete o `CONNECTED`. O lobby do convidado responde com o `Join`.

**Problema:** a thread tem de ir lendo o que chega, juntar os bytes em mensagens inteiras e pô-las na fila, sem nunca deixar a fila crescer sem limite, e acabar sempre com um aviso de fim, qualquer que seja a causa.

```python
        reader = MessageReader()
        buffer = bytearray(RECV_SIZE)  # reused by every recv
        while True:
            try:
                size = self._sock.recv_into(buffer)
            except OSError:  # closed by `close`, or the network fell
                break
            if size == 0:  # the other side closed: the end of the stream (P8 p.16, "if not data")
                break
            try:
                messages = reader.feed(memoryview(buffer)[:size])
            except ValueError:  # a message from no version of this game: the rest cannot be read
                break
            if self._inbox.qsize() + len(messages) > MAX_QUEUED:
                break  # more than the game ever sends between two frames: drop them and end
            for message in messages:
                self._inbox.put(message)
        self._inbox.put(LinkEvent.CLOSED)
```

- É o ciclo do servidor da P8 p.16: ler até o outro lado fechar. A diferença é que aqui corre nos dois PCs, e cada um lê numa thread.
- `recv_into(buffer)` espera até chegarem bytes e escreve-os no `buffer`, que é sempre o mesmo. Devolve quantos bytes escreveu. O `recv` dos slides cria um objeto `bytes` novo em cada chamada; este reutiliza o buffer.
- Um `OSError` quer dizer que o `close` fechou o socket ou que a rede caiu. A thread sai do ciclo.
- `size == 0` é o fim do fluxo: o outro lado fechou. É o `if not data: break` da P8 p.16.
- `memoryview(buffer)[:size]` é uma janela sobre os primeiros `size` bytes do buffer, sem os copiar. O `MessageReader` junta-os ao que tinha e devolve só as mensagens inteiras ([explicação](lobby.md)).
- Um byte que não é de nenhuma mensagem dá `ValueError`. Depois dele já não se sabe onde começa a mensagem seguinte, por isso a thread para de ler.
- Antes de meter as mensagens na fila, a thread conta: as que lá estão mais as novas não podem passar de `MAX_QUEUED`. Se passarem, a thread deita as novas fora e acaba a ligação.
- Porquê. Sem teto, um programa que mandasse 1 MB de bytes `Ready` enchia a fila com cerca de um milhão de objetos antes do frame seguinte. A P8 Expanded p.28 manda limitar as filas de receção.
- Porque acabar, e não só deitar fora as que sobram: o TCP é uma conversa pela ordem, e uma mensagem perdida a meio estragava-a (um `Ready` perdido deixava os dois à espera). Um PC com este jogo deixa no máximo 5; quem passa de 16 não é este jogo.
- A conta com o `qsize()` é segura. Só esta thread mete; entre a conta e o `put`, o loop só pode tirar. A fila só pode ter menos do que o contado, nunca mais.
- Se couberem, cada mensagem vai para a fila, pela ordem do fluxo.
- Saia como sair, a thread mete o `CLOSED` no fim. Como vai na mesma fila, chega ao lobby depois de todas as mensagens que vieram antes. O lobby fecha a ligação ao recebê-lo.

### `LobbyListener`: a porta de entrada do anfitrião

**Problema:** o anfitrião tem de esperar pelo convidado sem parar o jogo, e aceitar só um.

```python
class LobbyListener:
    """Host side: the socket that waits for the guest (bind, listen and accept, P8 Expanded p.24).
    It does not block, and the room's screen reads it once per frame, like the rooms (ADR 0028):
    an accept has nothing to wait for once a guest is there. One guest per room: after the first,
    it stops listening, and the next guest's connect is refused."""

    __slots__ = ("_sock", "port", "closed")

    def __init__(self, sock: socket.socket, port: int) -> None:
        """Listens on `port` of every network card; port 0 lets the system choose, as the tests do.
        OSError if the port is taken, as by a second game hosting on the same PC."""
        self._sock: socket.socket = sock
        if REUSE_ADDRESS:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # before the bind, or it counts for nothing
        sock.bind((ANY_ADDRESS, port))
        sock.listen(BACKLOG)
        sock.setblocking(False)
        self.port: int = sock.getsockname()[1]
        self.closed: bool = False
```

- O servidor TCP faz três passos (P8 Expanded p.24): `bind` prende o socket a uma porta, `listen` põe-no à escuta, e `accept` vai buscar cada ligação que chega. O servidor da P8 p.16 salta o `bind` e o `listen`; o da p.24 tem-nos.
- Antes do `bind`, em Linux e macOS, liga-se a opção `SO_REUSEADDR`. Quando uma ligação TCP acaba, o sistema guarda a porta durante algum tempo, no estado `TIME_WAIT`, para um segmento atrasado da ligação velha não entrar numa nova. Nesses sistemas, sem a opção, o anfitrião que acabou de sair pode não conseguir criar outra sala na mesma porta durante esse tempo. A opção deixa reabri-la logo. Tem de vir antes do `bind`, porque é o `bind` que a confere.
- No Windows, a mesma opção faz outra coisa: deixa um segundo programa escutar na mesma porta, ao mesmo tempo (medido a 2026-11-27). Dois jogos a criar sala no mesmo PC deixavam de dar `OSError`, e o convidado não sabia a qual ligava. E no Windows a porta volta logo, sem a opção (medido; o teste `test_the_port_comes_back_after_a_whole_room`). Por isso só se liga fora do Windows.
- O comportamento em Linux e macOS não se mediu: os nossos dois PCs são Windows. O teste `test_the_address_is_reused_only_off_windows` confirma que a opção fica ligada ou desligada conforme o sistema. Nada disto vem dos slides.
- `bind((ANY_ADDRESS, port))` escuta na porta em todas as placas de rede. Se outro programa já tiver a porta, como um segundo jogo a criar sala no mesmo PC, dá `OSError`.
- `listen(BACKLOG)` põe o socket à escuta. Quando um convidado liga, o sistema faz a ligação sozinho e guarda-a numa fila, à espera do `accept`. O `connect` do convidado acaba logo, sem esperar pelo frame do anfitrião.
- `setblocking(False)` faz o `accept` voltar logo quando não há ninguém, em vez de esperar. Assim pode ler-se uma vez por frame, sem thread, como os sockets das salas (ADR 0028).
- Porque não uma thread também aqui? Com o convidado na fila do `listen`, o `accept` não tem nada a esperar. Uma thread parada no `accept` só servia para esperar, e teria de ser acordada para fechar a sala (ADR 0029).
- `getsockname()[1]` lê a porta onde o socket ficou. Com a porta 0, o sistema escolhe uma livre, e é assim que os testes correm sem disputar a 50001.

**Problema:** o anfitrião tem de ver, uma vez por frame, se alguém ligou, sem esperar por ninguém; só aceita um convidado, e o socket que recebe dele tem de esperar por mensagens na thread.

```python
    def accept(self) -> TcpLink | None:
        """The guest's connection, if one arrived since the last frame; the listener then closes."""
        if self.closed:
            return None
        try:
            conn, address = self._sock.accept()
        except (BlockingIOError, ConnectionError):
            return None  # nobody yet, or a caller gone before the accept: the room keeps listening
        conn.setblocking(True)  # Windows hands it over without blocking, like the listener, though Python says it blocks
        self.close()
        return TcpLink(conn, address, connected=True)

    def close(self) -> None:
        self.closed = True
        self._sock.close()
```

- O ecrã chama o `accept` uma vez por frame. Sem ninguém à espera, o socket que não bloqueia dá `BlockingIOError`, e o `accept` devolve `None`.
- Um convidado pode ligar e desistir antes do frame do anfitrião: o sistema já fez a ligação, e o convidado fecha-a. O `accept` encontra-a cortada. O Windows diz `ConnectionResetError` (WSAECONNRESET) e o Linux `ConnectionAbortedError` (ECONNABORTED); as duas são `ConnectionError`. Sem as apanhar, o erro subia até ao `run` e fechava o jogo do anfitrião. Assim, a sala continua à escuta e o convidado seguinte entra. O teste `test_a_caller_gone_before_the_accept_leaves_the_room_listening` simula o corte com um socket que o dá no primeiro `accept`, porque um corte real nesse instante não se provoca de forma fiável.
- Com um convidado, o `accept` devolve um socket novo, só para essa ligação (`conn`), e o endereço do convidado, o par (IP, porta). O `TcpLink` guarda o IP: o anfitrião manda o estado para lá, e a porta UDP só aceita os datagramas que vêm de lá (ADR 0031).
- `conn.setblocking(True)` põe o socket novo a bloquear, para o `recv` da thread esperar. No Windows, o socket do `accept` herda o modo sem bloquear de quem escuta, embora o Python diga que bloqueia: o `getblocking()` dá `True` e o `recv` dá `BlockingIOError` (medido a 2026-11-27). Sem esta linha, a thread do anfitrião acabava logo no primeiro `recv`. O teste `test_the_accepted_socket_waits_for_the_guest` apanha-o.
- Porque é que o Python se engana. O `accept` do Python, em `socket.py`, só força o socket novo a bloquear se quem escuta tiver um prazo: `if getdefaulttimeout() is None and self.gettimeout():` (comentário «Issue #7995» no código). Um socket sem bloquear tem o prazo `0.0`, e o `0.0` conta como falso, por isso o Python não mexe no socket novo. O objeto Python nasce a achar que bloqueia, e o Windows deu-lhe o modo de quem escuta. Os dois discordam, e manda o Windows. Confirmado no `socket.py` do Python 3.14 do `.venv`.
- Depois do primeiro convidado, o anfitrião deixa de escutar (`self.close()`): uma sala tem um convidado, e o `connect` do seguinte é recusado.
- Devolve um `TcpLink` com o socket já ligado (`connected=True`), e com o endereço do convidado, para o IP dele.

### `open_listener` e `connect`: as duas portas de entrada do código

**Problema:** o resto do jogo não deve ter de criar sockets à mão.

```python
def open_listener(port: int = LOBBY_PORT) -> LobbyListener:
    """A host's listener on a new TCP socket. OSError if the port is taken."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        return LobbyListener(sock, port)
    except OSError:
        sock.close()
        raise


def connect(ip: str, port: int = LOBBY_PORT) -> TcpLink:
    """A guest's link to the host at `ip`. Returns at once: the thread connects, and the link
    reports CONNECTED or REFUSED."""
    return TcpLink(socket.socket(socket.AF_INET, socket.SOCK_STREAM), (ip, port))
```

- `socket.socket(AF_INET, SOCK_STREAM)` cria um socket TCP sobre IPv4. `SOCK_STREAM` é o tipo TCP da P8 p.14; o UDP é o `SOCK_DGRAM`.
- `open_listener` cria o socket do anfitrião. Se a porta estiver ocupada, fecha o socket antes de passar o erro para cima (`raise`), para não deixar um socket aberto sem dono.
- `connect` cria o `TcpLink` do convidado e volta logo. A ligação faz-se na thread, e o resultado chega pela fila: `CONNECTED` ou `REFUSED`.
- A porta é a 50001 por omissão. Os testes passam outra, a que o sistema escolheu.

## Números

Medidos no Windows 11, com sockets no loopback (os dois lados no mesmo PC), a 2026-11-27:

| O quê | Quanto |
|---|---|
| Do `close` ao fim da thread parada no `recv` | 0,5 ms |
| Um `connect` recusado (ninguém a escutar) | 2,0 s |
| O socket do `accept`, com quem escuta sem bloquear | sem bloquear, embora o Python diga que bloqueia |
| Um `sendall` com o `connect` a meio e o prazo de 5 s no socket (antes da correção) | 5,0 s parado |
| Um `close` antes de a thread correr, com o `settimeout` fora do `try` (antes da correção) | a thread morria sem `REFUSED` 8 vezes em 300 |
| Um 2.º socket a escutar na mesma porta, com `SO_REUSEADDR` | aceite, sem erro |
| A mesma porta outra vez, depois de uma sala inteira, sem `SO_REUSEADDR` | aceite logo |

Os tamanhos das mensagens estão no [`p08_rede.md`](../../../p08_rede.md), na secção do lobby. Entre dois PCs, no hotspot, o lobby funcionou no ensaio de 7 dez (#23).

## Limites conhecidos

- **Um anfitrião por PC.** A porta 50001 é fixa, e um segundo jogo a criar sala no mesmo PC recebe `OSError`. O ecrã de criar sala diz «Este PC já tem uma sala.» e não anuncia nada ([`rooms.md`](../screens/rooms.md)).
- **Uma ligação de cada vez.** Depois da primeira ligação, o anfitrião deixa de escutar. Se o primeiro a ligar não for um convidado deste jogo, a ligação acaba: logo, se ele mandar um byte sem sentido; ao fim de 5 s, se ficar calado (o prazo do lobby, [explicação](lobby.md)). Aí, o ecrã da sala abre uma espera nova e aceita outro convidado ([`rooms.md`](../screens/rooms.md)). Enquanto isso, um convidado a sério que tente ligar-se é recusado e tem de tentar outra vez.
- **Uma queda sem aviso não se vê logo.** Depois de os dois se conhecerem, o `recv` não tem prazo, e o fim só chega quando um envio esgota os reenvios do TCP ([explicação](lobby.md)). Durante a partida, quem a vê é o silêncio da porta UDP: 3 s sem datagramas ([`remote_match.md`](remote_match.md)).
- **Linux e macOS não se testaram.** O `SO_REUSEADDR` segue o que esses sistemas documentam, mas os nossos PCs são Windows.
- **O firewall do Windows** pode bloquear a porta 50001 no anfitrião. No ensaio de 7 dez não bloqueou: a rede do hotspot estava marcada como Privada nos dois PCs (#23).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Socket: a interface entre o programa e a rede; `SOCK_STREAM` é TCP | P8 p.14 | `open_listener` e `connect` criam sockets `SOCK_STREAM` |
| Servidor TCP: `accept` e ler até `if not data` | P8 p.16 | o ciclo do `_run` |
| Cliente TCP: o `connect` bloqueia até ser aceite | P8 p.17 | o `connect` corre na thread |
| Ciclo de vida do socket TCP: `bind`, `listen`, `accept`, `sendall`, `shutdown` | P8 Expanded pp.23–25 | o `LobbyListener`, o `send` e o `close` |
| Sockets sem bloquear, lidos uma vez por tick | P8 Expanded p.28 | o `accept`, lido uma vez por frame |
| Limitar as filas de receção e de envio | P8 Expanded p.28 | a fila nunca passa de `MAX_QUEUED`; acima, a ligação acaba |
| Um timeout é uma decisão de política | P8 Expanded p.43 | 5 s no `connect`, nenhum no `recv`; o prazo para os dois se conhecerem fica no lobby |
| Passar trabalho que espera a um trabalhador | P7 Expanded p.22 | a thread do `TcpLink` |
| Limitar o trabalho por frame | P7 Expanded p.23 | o `poll` só tira o que lá estava |
| Aplicar o resultado do trabalhador num momento definido do frame | P7 Expanded p.27 | o lobby chama o `poll` uma vez por frame |
| Event Queue, com duas threads | P4 pp.34–35 | a thread mete na `SimpleQueue`, o `poll` tira |

Fora dos slides: as threads e o `daemon`, a `SimpleQueue`, o `recv_into` com `memoryview`, o `settimeout` e o `setblocking`, o `sendall` que, num socket com prazo e com o `connect` a meio, espera até ao fim do prazo, o socket do `accept` que no Windows não bloqueia (e a «Issue #7995» do `socket.py`), e o `SO_REUSEADDR` com o `TIME_WAIT`.

## O que dizer na defesa

- **Thread e fila:** "O `connect` e o `recv` bloqueiam, e um frame tem 16,7 ms. Por isso cada ligação tem uma thread que espera por eles e mete o que chega numa `SimpleQueue`. O loop tira da fila uma vez por frame. É o Event Queue da P4, com duas threads, como na p.35. A fila tem teto, como a P8 Expanded p.28 pede: acima de 16, a ligação acaba."
- **Sem lock:** "A thread só mexe no socket e na fila, e a fila é feita para duas threads. O lobby e o resto do jogo vivem só na thread do loop, por isso não há nada a proteger com um lock. O socket é partilhado, e o modo dele também: um envio com o `connect` a meio ficava à espera de poder escrever até ao fim do prazo do socket, e congelava o jogo 5 s. Por isso o lobby não manda nada antes de a ligação se fazer. Depois, o envio volta logo."
- **O `accept` sem thread:** "Quando o convidado liga, o sistema completa a ligação e guarda-a na fila do `listen`. O ecrã do anfitrião só a vai buscar, uma vez por frame, com um socket que não bloqueia, como as salas."

## Perguntas que o docente pode fazer

1. **Porque é que precisam de uma thread?** Porque o `recv` fica parado até o outro lado dizer alguma coisa, e o `connect` levou 2 s a ser recusado no Windows. Se fosse no loop, o jogo congelava. A P7 Expanded p.22 diz isto mesmo: o trabalho que espera passa para um trabalhador.
2. **Duas threads a usar o mesmo socket não dá problemas?** Uma só recebe, a outra só manda. Uma ligação TCP tem os dois sentidos independentes, e o sistema aceita um envio e uma receção ao mesmo tempo. O que é partilhado e pode dar problemas é o modo do socket. Com o `connect` a meio e o prazo posto, o `sendall` do loop ficava à espera de poder escrever até ao fim do prazo: 5 s com o jogo congelado, numa saída a meio da ligação. Por isso o lobby não manda nada antes do `CONNECTED`. Depois de ligado, o `sendall` volta em microssegundos, com prazo ou sem ele (medimos). Há um teste: sair com o `connect` a meio volta em menos de 1 s.
3. **Porque não usaram um socket sem bloquear, como nas salas?** Era possível (P8 Expanded p.28). Mas o loop tinha de acompanhar um `connect` a meio e de juntar os bocados de cada mensagem entre frames. Com a thread, o socket fica na forma dos slides (P8 pp.16–17), e o loop só lê uma fila (ADR 0029).
4. **Como é que a thread acaba, se está parada num `recv`?** O `close` faz `shutdown` e `close` no socket, e o `recv` volta logo, com zero bytes ou com um erro. Mediu-se 0,5 ms no Windows. E a thread é daemon: mesmo que ficasse presa, não segurava o jogo ao fechar.
5. **Porque é que o `poll` só tira o que estava na fila quando começou?** Para o trabalho de cada frame ter um limite. O que chegar entretanto fica para o frame seguinte (P7 Expanded p.23).
6. **Para que serve o `setblocking(True)` depois do `accept`?** No Windows, o socket que o `accept` devolve herda o modo sem bloquear de quem escuta. O Python só o corrige quando quem escuta tem um prazo (`self.gettimeout()` verdadeiro, «Issue #7995» no `socket.py`), e um socket sem bloquear tem o prazo `0.0`, que conta como falso. Sem a linha, o primeiro `recv` da thread dava `BlockingIOError`, e a ligação acabava logo. Medimos, e há um teste.
7. **Porque `sendall` e não `send`?** Um `send` pode mandar só parte dos bytes e diz quantos mandou; o `sendall` repete até ir tudo. Os exemplos da P8 Expanded pp.24–25 também usam o `sendall`.
8. **O que acontece se dois convidados ligarem à mesma sala?** O primeiro entra, e o anfitrião deixa de escutar. O `connect` do segundo é recusado, e o ecrã dele recebe `FAILED`. Se os dois chegassem no mesmo frame, o segundo podia ficar ligado um instante e ser cortado ao fechar o socket que escuta; o lobby dele dá na mesma `FAILED`, mas esse caso não tem teste.
9. **Porque é que a porta TCP é fixa?** Para o anúncio da sala ficar como está: só leva a marca, a versão e o minijogo (ADR 0028). O convidado lê o IP no próprio datagrama do anúncio e liga à 50001. O preço é um anfitrião por PC.
10. **E as portas UDP, também são fixas?** Não. Cada PC diz a sua no `Join` ou no `Welcome`, e pode usar a que o sistema lhe der ([explicação](lobby.md)).
11. **E se o outro lado mandar mensagens sem parar?** A thread nunca deixa a fila passar de 16 (`MAX_QUEUED`). Um PC com este jogo deixa no máximo 5 entre dois frames; acima de 16, a thread deita fora as novas e acaba a ligação. Sem teto, 1 MB de bytes punha um milhão de objetos na fila antes do frame seguinte. É o «Bound receive and send queues» da P8 Expanded p.28. Há dois testes: 16 esperam pelo loop, 17 acabam a ligação.
12. **Porque é que acabam a ligação, em vez de deitar fora só as que não cabem?** Porque no TCP a conversa vai pela ordem, e uma mensagem perdida a meio estragava-a: um `Ready` perdido deixava os dois à espera para sempre. E quem passa de 16 não é este jogo.
13. **Para que serve o `SO_REUSEADDR`, e porque não no Windows?** Em Linux e macOS, a porta de uma ligação que acabou fica presa algum tempo (`TIME_WAIT`), e a opção deixa uma sala nova abri-la logo. No Windows, a opção deixa um segundo programa escutar na mesma porta ao mesmo tempo, e dois jogos a criar sala no mesmo PC deixavam de dar erro. Medimos isso, e que no Windows a porta volta logo sem a opção. Linux e macOS não se testaram.
14. **Para que guarda o `TcpLink` o IP do outro PC, se o lobby não o usa?** Para a partida. A ligação TCP é o único sítio onde o anfitrião fica a saber o IP do convidado: o `accept` dá-o. A sala junta-o à porta UDP que o convidado disse no `Join`, e a porta UDP passa a aceitar só os datagramas desse endereço (ADR 0031).
