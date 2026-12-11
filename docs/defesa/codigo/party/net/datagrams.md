# `party/net/datagrams.py`

**Em resumo:** este ficheiro é a porta UDP de uma sala, o sítio deste PC por onde entram e saem os datagramas da partida. Abre-se com a sala, porque o lobby tem de dizer o número dela ao outro PC. Depois de o lobby abrir, aponta-se ao outro PC: manda só para lá e só aceita o que vem de lá. O jogo lê-a uma vez por frame, sem esperar e sem thread (ADR 0031).

## A ideia, sem código

Pensa em duas pessoas que combinam por telefone trocar postais. Antes de desligar, cada uma tem de dizer à outra a sua caixa de correio. Só pode dizer o número de uma caixa que já seja sua.

Aqui, o telefonema é o lobby, que vai por TCP ([`lobby.md`](lobby.md)). Os postais são os datagramas da partida, que vão por UDP (ADR 0026). A caixa de correio é a porta UDP: cada PC abre a sua quando entra numa sala, e o lobby leva o número ao outro lado, no `Join` ou no `Welcome`. Por isso a porta abre-se já no lobby, antes de haver partida.

Durante a partida, cada um vai à caixa uma vez por frame, tira o que lá estiver e volta logo ao jogo, mesmo que a caixa esteja vazia. Os postais de remetentes que não são o outro jogador vão para o lixo sem se lerem.

## O código, bloco a bloco

### Importações e as constantes

**Problema:** a porta precisa de um socket, o pedido «uma porta livre qualquer» precisa de um nome, e a leitura precisa de dois limites: o tamanho de um datagrama e quantos se leem num frame.

```python
import errno
import socket

from party.core.loop import MAX_FRAME_NS, TICK_NS
from party.net.link import ANY_ADDRESS

ANY_PORT: int = 0  # the system picks a free port, and the lobby tells the other PC which
MAX_DATAGRAM: int = 1472  # Ethernet's 1500-byte MTU less the IP and UDP headers (P8 pp.6-7, p.12): ours are far smaller
# Twice the datagrams the longest frame's ticks bring from the other PC: more come only after a long
# stop, and the rest waits in the system's buffer for the next frame, so a flood cannot hold the loop.
MAX_READ_PER_FRAME: int = 2 * MAX_FRAME_NS // TICK_NS
```

- O `errno` é o módulo do Python com os números dos erros do sistema. Serve para saber, no `receive`, que erro deu uma leitura.
- Um **socket** é a ponta de uma ligação: o programa entrega-lhe dados e o sistema manda-os pela rede, e ao contrário (P8 p.14).
- Uma **porta** é um número de 1 a 65535 que diz a que programa do PC se destina o que chega. O IP leva ao PC, a porta leva ao programa.
- `ANY_ADDRESS` vem do [`link.md`](link.md) e é o texto vazio: quer dizer «em todas as placas de rede», como nas salas e na ligação do lobby.
- `ANY_PORT` é 0. Pedir a porta 0 é pedir ao sistema uma porta livre, a que ele escolher. Não vem dos slides: o recetor UDP da P8 Expanded p.26 usa uma porta escrita à mão, a 5008.
- `MAX_DATAGRAM` é o maior datagrama que se lê. O **MTU** é o maior pacote que a rede leva de uma vez: 1500 bytes na Ethernet (P8 p.7). Tirando os 20 bytes do cabeçalho IP (p.6) e os 8 do UDP (p.12), sobram 1472 para os dados. Os nossos são muito mais pequenos: 52 bytes um estado, uns poucos um datagrama de comandos.
- `MAX_READ_PER_FRAME` é quantos datagramas uma leitura tira, no máximo. O frame mais longo que o loop conta tem 250 ms (`MAX_FRAME_NS`, [`loop.md`](../core/loop.md)), 15 ticks, e o outro PC manda um datagrama por tick. O dobro dá 30. Mais do que isso só depois de uma paragem longa, como uma janela presa, e o resto fica no buffer do sistema para o frame seguinte. O buffer é uma fila: cada leitura tira primeiro os mais velhos. Assim, um PC que mande datagramas sem parar não segura o loop. É o que a P8 Expanded p.28 pede: ler os sockets prontos, tratar no máximo um orçamento fixo de trabalho, e só depois avançar o tick («parse at most a fixed work budget, then advance the simulation tick»).

### `UdpPort`: a porta aberta

**Problema:** o lobby tem de dizer ao outro PC uma porta que exista mesmo, a partida tem de a ler sem parar o jogo, e a sala tem de a devolver ao sistema quando acaba.

```python
class UdpPort:
    """A UDP socket bound to a free port of this PC. UDP has no connection (P8 p.11), so the other
    PC needs only this port's number to send here, and the lobby gives it (ADR 0029). The socket
    does not block, and the game loop reads it once per frame, a bounded batch before the ticks
    (P8 Expanded p.28), as the rooms are read (ADR 0028): with no thread, nothing is shared
    between threads (ADR 0031). Once aimed at the other PC, it
    sends only there, and keeps only what comes from there: the source of a datagram is the one
    thing that tells the other PC from anyone else on the network. The host's port is bound to the
    IP the guest dialled, so its datagrams leave from the IP the guest keeps them from, even on a
    PC with two network cards on the same network."""

    __slots__ = (
        "_sock", "_peer", "_received", "port", "closed", "strangers", "resets", "dropped", "read_failures",
        "send_failures",
    )

    def __init__(self, sock: socket.socket, ip: str = ANY_ADDRESS) -> None:
        """Binds `sock` on the network card with `ip`, or on every card with ANY_ADDRESS. OSError if
        the system refuses the bind."""
        self._sock: socket.socket = sock
        sock.bind((ip, ANY_PORT))
        sock.setblocking(False)
        self._peer: tuple[str, int] | None = None  # the other PC's IP and UDP port, once the lobby opens
        self._received: list[bytes] = []  # reused by every receive
        self.port: int = sock.getsockname()[1]
        self.closed: bool = False
        self.strangers: int = 0  # datagrams from anywhere but the other PC, thrown away
        self.resets: int = 0  # Windows: a send of ours found no port open at the other end (measured)
        self.dropped: int = 0  # datagrams too big to be this game's, thrown away
        self.read_failures: int = 0  # reads the system refused for any other reason
        self.send_failures: int = 0  # sends the system refused; UDP loses datagrams anyway
```

- **O UDP não tem ligação.** A P8 p.11 põe os dois lado a lado: o TCP é «Connection Oriented», o UDP é «Stateless». No TCP, os dois PCs ligam-se primeiro (`connect` e `accept`) e só depois falam. No UDP, cada datagrama vai sozinho, com o IP e a porta do destino. Por isso o outro PC só precisa de saber o número desta porta.
- `bind` reserva a porta para este socket. Com `ANY_ADDRESS`, vale em todas as placas de rede: os datagramas do outro PC chegam pela placa que estiver na rede dele, e o código não tem de saber qual é. Com o IP de uma placa, vale só nessa. Com `ANY_PORT`, o sistema escolhe a porta. É o `bind` do recetor UDP da P8 Expanded p.26.
- **Porque é que o anfitrião faz `bind` a um IP.** Um portátil pode estar na mesma rede por duas placas ao mesmo tempo, por exemplo Wi-Fi e cabo, cada uma com o seu IP. Um socket em todas as placas manda pela placa que o sistema escolher para chegar ao destino, e essa pode não ser a placa do IP que o convidado marcou. O convidado só aceita datagramas desse IP (`receive`, abaixo), e deitava fora todos os estados. Por isso a sala abre a porta do anfitrião no IP da ligação TCP, o que o convidado marcou ([`session.md`](session.md)). Um socket preso a um IP manda sempre a partir dele. O convidado não precisa disto: a ligação TCP e os datagramas vão para o mesmo IP do anfitrião, e o sistema escolhe a mesma placa para os dois.
- `setblocking(False)`: um socket que **não bloqueia**. Ler um socket normal espera até chegar alguma coisa; este responde logo, e quando não há nada dá um erro, o `BlockingIOError`. É como as salas leem o multicast ([`rooms.md`](rooms.md)) e como o anfitrião espera pelo convidado ([`link.md`](link.md)). O loop não pode esperar: um frame tem 16,7 ms (P7 Expanded p.22).
- `getsockname()` devolve o endereço que o socket ficou a ter, um par (IP, porta). O `[1]` é a porta. Só depois do `bind` se sabe que porta o sistema deu.
- `port` é o número que o lobby manda ao outro PC: o convidado no `Join`, o anfitrião no `Welcome` ([`lobby.md`](lobby.md)). Cada PC fica com a porta do outro em `peer_udp_port`.
- `_peer` é o endereço do outro PC, o IP e a porta UDP dele. Começa a `None` e só ganha valor quando o lobby abre (`aim`, abaixo).
- `_received` é a lista que cada leitura devolve. É sempre a mesma, esvaziada a cada frame, para não criar uma lista nova por frame (regra do `CLAUDE.md`).
- Os cinco contadores contam o que se deita fora ou falha, para os testes e para o ensaio da #23 verem o que aconteceu. A P8 Expanded p.28 pede isto mesmo: registar as mensagens deitadas fora, em vez de parar a simulação («Record dropped or delayed messages rather than freezing the simulation»). São eles: `strangers`, os datagramas de outro remetente; `resets`, os avisos do Windows de que um envio nosso não encontrou porta (ver `receive`); `dropped`, os grandes demais; `read_failures`, as leituras que falharam por outra razão; `send_failures`, os envios que o sistema recusou.
- `__slots__` fixa os atributos ([bases: Dataclasses](../../../bases.md#dataclasses)).

### `aim`: apontar ao outro PC

**Problema:** a porta abre antes de se saber onde está o outro PC; só o lobby, ao abrir, sabe a porta dele.

```python
    def aim(self, peer: tuple[str, int]) -> None:
        """From now on, send to `peer` and keep only what comes from it."""
        self._peer = peer
```

- Quem chama é a sala, quando o lobby abre: junta o IP do outro PC, que veio da ligação TCP, à porta UDP dele, que veio no `Join` ou no `Welcome` ([`session.md`](session.md)).
- A partir daqui, o mesmo par serve para as duas coisas: o destino de cada envio e o filtro de cada leitura.

### `send`: um datagrama para o outro PC

**Problema:** mandar sem nunca parar o jogo, nem por um envio que o sistema recuse.

```python
    def send(self, datagram: bytes) -> None:
        """One datagram to the other PC. A send the system refuses, as with its buffer full, is
        lost like any other datagram: the next one repeats or replaces it (ADR 0026, ADR 0027).
        RuntimeError before `aim`."""
        if self._peer is None:
            raise RuntimeError("no other PC to send to: aim the port first")
        try:
            self._sock.sendto(datagram, self._peer)
        except OSError:
            self.send_failures += 1
```

- `sendto` é o envio do UDP: os dados e o endereço do destino, em cada chamada, porque não há ligação (o emissor da P8 Expanded p.27). Custa uns 4,1 µs por datagrama de 52 bytes no Windows (medido no loopback, 27 nov).
- **Mandar antes do `aim` é um erro de programação**, e por isso dá `RuntimeError` em vez de ser ignorado: não há destino.
- **Um envio recusado conta-se e esquece-se.** Com o socket sem bloquear, o sistema recusa um envio quando o buffer de saída está cheio, em vez de esperar. Para o UDP, isso é igual a um datagrama perdido na rede, e o jogo já vive com isso: o convidado repete o último segundo de comandos em cada datagrama (ADR 0026), e o anfitrião manda um estado novo no tick seguinte (ADR 0027).

### `receive`: o que chegou desde o último frame

**Problema:** tirar tudo o que o outro PC mandou, sem esperar, sem deixar passar mais ninguém e sem rebentar com os avisos do Windows.

```python
    def receive(self) -> list[bytes]:
        """The other PC's datagrams that arrived since the last call, oldest first, at most
        MAX_READ_PER_FRAME. Each read that finds nothing costs about 1.7 µs on Windows (measured).
        The list is reused on the next call: copy it to keep it."""
        received = self._received
        received.clear()
        if self.closed:
            return received
        for _ in range(MAX_READ_PER_FRAME):
            try:
                data, source = self._sock.recvfrom(MAX_DATAGRAM)
            except BlockingIOError:
                break  # nothing more for now
            except ConnectionResetError:
                # Windows reports here, once per send, that an earlier send of ours found no port at
                # the other end; what comes after still arrives (measured). Silence is what says the
                # other PC is gone (ADR 0031), so this is only counted.
                self.resets += 1
                continue
            except OSError as error:
                if error.errno != errno.EMSGSIZE:
                    # no other failure is expected here, and it may repeat on every read: stop for this frame
                    self.read_failures += 1
                    break
                # Windows (WinError 10040, which Python reports as EMSGSIZE): bigger than MAX_DATAGRAM, and
                # already out of the queue (measured)
                self.dropped += 1
                continue
            if source != self._peer:
                self.strangers += 1
                continue
            received.append(data)
        return received
```

- `recvfrom` tira um datagrama e diz quem o mandou: o par (IP, porta) da origem. É a leitura do recetor UDP da P8 Expanded p.26, que avisa que «um datagrama grande demais pode exceder este buffer»; daí o `MAX_DATAGRAM`.
- O ciclo lê até não haver mais (`BlockingIOError`) ou até ao teto, `MAX_READ_PER_FRAME`. A leitura que encontra a fila vazia custa uns 1,7 µs (medido no Windows), e há uma por frame.
- **A ordem dos `except` importa.** O `BlockingIOError` e o `ConnectionResetError` são casos particulares do `OSError` ([bases: Erros](../../../bases.md#erros-raise-try-e-with)). O Python usa o primeiro `except` que serve, por isso os dois particulares vêm antes do geral.
- **O `ConnectionResetError` do Windows.** Quando um envio nosso chega a um PC sem ninguém naquela porta, o PC responde com uma mensagem ICMP «porta inalcançável». O Windows guarda-a e dá-a como erro na leitura seguinte, um erro por envio. Medimos a 27 nov: depois do erro, os datagramas que vêm atrás chegam normalmente. Por isso conta-se e continua-se. Não vem dos slides. Noutros sistemas, um socket UDP sem ligação não recebe estes avisos.
- **Porque não serve de aviso de queda:** porque só aparece no Windows, e só quando o outro PC fecha a porta mas continua ligado à rede. Um PC que saia da rede não responde nada. O sinal que serve para todos os casos é o silêncio, contado na partida ([`remote_match.md`](remote_match.md)).
- **O datagrama grande demais.** No Windows, um datagrama maior do que `MAX_DATAGRAM` dá `OSError` (erro 10040), e sai da fila na mesma (medido). Nenhum datagrama deste jogo é tão grande, por isso conta-se como deitado fora e lê-se o seguinte.
- **Só esse erro conta como deitado fora.** `as error` dá um nome ao erro apanhado, e `error.errno` é o número dele. No Windows, o Python dá ao erro 10040 o número `errno.EMSGSIZE` («mensagem grande demais»; medido a 27 nov), por isso a comparação serve nos dois sistemas. Qualquer outro `OSError` não era esperado, e pode repetir-se em todas as leituras, como num socket que o sistema estragou. Conta-se em `read_failures`, e o `break` acaba a leitura deste frame, em vez de tentar mais 29 vezes. Antes desta correção, contava como datagrama grande demais e lia outra vez.
- **O filtro pela origem.** O datagrama só entra se vier do endereço a que a porta foi apontada: o IP do outro PC e a porta UDP dele. Os outros contam-se em `strangers` e não se leem. O número da partida, à frente de cada datagrama ([`match.md`](match.md)), diz de que partida ele é; a origem diz quem o mandou. Antes do `aim`, `_peer` é `None`, e nenhuma origem é igual a `None`: não entra nada.
- A lista devolvida é sempre a mesma, por isso quem a recebe tem de a usar antes da leitura seguinte. A partida passa logo cada datagrama à fila do controlador ou do buffer de estados ([`remote_match.md`](remote_match.md)).

### `close`: devolver a porta

**Problema:** quando a sala acaba, o socket tem de voltar ao sistema para a porta ficar livre, e fechar duas vezes não pode dar erro.

```python
    def close(self) -> None:
        self.closed = True
        self._sock.close()
```

- `close` fecha o socket, e o sistema fica com a porta outra vez. Fechar duas vezes não dá erro: o `close` de um socket já fechado não faz nada.
- Depois de fechada, `receive` devolve a lista vazia sem tocar no socket.

### `open_port`: um socket novo, já com porta

**Problema:** quem abre a sala precisa de uma porta pronta numa só chamada, na placa certa, e um pedido recusado não pode deixar um socket aberto.

```python
def open_port(ip: str = ANY_ADDRESS) -> UdpPort:
    """A room's UDP port on a new socket, on the network card with `ip`, or on every card with
    ANY_ADDRESS. OSError if the system refuses the socket or the bind."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        return UdpPort(sock, ip)
    except OSError:
        sock.close()
        raise
```

- `AF_INET` é IPv4. `SOCK_DGRAM` é o tipo de socket do UDP; o `SOCK_STREAM` é o do TCP (P8 p.14).
- `ip` diz em que placa fica a porta. O anfitrião passa o IP da ligação TCP; o convidado passa `ANY_ADDRESS` ([`session.md`](session.md)). O valor por omissão, todas as placas, é o que os testes usam.
- Se o `bind` falhar, o `except` fecha o socket e o `raise` sozinho passa o mesmo erro a quem chamou ([bases: Erros](../../../bases.md#erros-raise-try-e-with)). Sem isto, ficava um socket aberto que ninguém guardava.
- Um `OSError` aqui quer dizer que o sistema não deu socket ou porta. Quem chamou decide o que fazer: a sala fecha o que já tinha aberto, e o ecrã diz «Sem rede» ([`session.md`](session.md), [`rooms.md`](../screens/rooms.md)).
- **A sala não chama esta função pelo nome.** A `app.py` entrega-a à `RoomSession` ([`app.md`](../app.md)), e os testes entregam outra, que dá portas de mentira (`tests/doubles.py`).

## Limites conhecidos

- **O filtro confia no endereço de origem.** Um PC da mesma rede que finja ser o outro (que escreva o IP e a porta dele como origem) passa o filtro. Para um jogo numa rede de casa ou da universidade, chega; contra quem ataca de propósito, era preciso autenticar os datagramas, e isso não está nos slides.
- **Um PC que mande sem parar para esta porta** gasta as 30 leituras de cada frame. Os datagramas do outro jogador ficam atrás dos dele na fila do sistema, e se não chegarem a ser lidos durante 3 s a partida dá a ligação por caída. O filtro só impede que entrem no jogo; não impede que gastem a leitura. Contra isto era preciso autenticar e limitar cada remetente, que não está nos slides.
- **Duas placas de rede.** No anfitrião resolveu-se com o `bind` ao IP da ligação. Testou-se num só PC, com o 127.0.0.2 no papel da segunda placa; no ensaio de 7 dez, entre dois PCs, a ligação funcionou (#23).
- **O firewall do Windows** pode bloquear a porta. No ensaio de 7 dez não bloqueou: a rede do hotspot estava marcada como Privada nos dois PCs (#23).
- **Só se correu no Windows.** Os testes usam sockets verdadeiros, nos nossos PCs. O do datagrama grande demais só corre no Windows: noutros sistemas, o `recvfrom` corta o datagrama em vez de dar erro, e o pedaço é deitado fora mais à frente, quando não se consegue ler.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Socket: a interface entre o programa e a rede; `SOCK_DGRAM` é UDP | P8 p.14 | `open_port` cria um socket `SOCK_DGRAM` |
| TCP com ligação, UDP sem ela («Stateless») | P8 p.11 | o outro PC só precisa do número da porta; o filtro pela origem |
| Recetor e emissor UDP: `bind`, `recvfrom`, `sendto`; um datagrama grande pode não caber no buffer | P8 Expanded pp.26–27 | `receive`, `send` e `MAX_DATAGRAM` |
| MTU e cabeçalhos IP e UDP | P8 pp.6–7, p.12 | `MAX_DATAGRAM` |
| Sockets sem bloquear, um orçamento fixo de leitura antes do tick, registar o que se deita fora | P8 Expanded p.28 | `setblocking(False)`, `MAX_READ_PER_FRAME` e os contadores |
| O loop não pode esperar: 16,7 ms por frame | P7 Expanded p.22 | o socket que não bloqueia, lido uma vez por frame |
| UDP sempre que possível, TCP quando é preciso chegar | P8 p.20 | o lobby (TCP) combina as portas da partida (UDP) |

Fora dos slides: a porta 0, que pede ao sistema uma porta livre, o `getsockname`, o `bind` sem endereço para valer em todas as placas e o `bind` a um IP para mandar sempre dele, fechar o socket quando o `bind` falha, o `ConnectionResetError` do Windows, o erro do datagrama grande demais e o `errno`.

## O que dizer na defesa

- **Porque existe:** "A partida vai por UDP, e o UDP não tem ligação: cada PC tem de saber para que porta do outro mandar. Cada um abre um socket UDP numa porta livre quando entra na sala, e o lobby, que vai por TCP, leva o número ao outro lado."
- **Sem thread:** "O socket não bloqueia, e o loop lê-o uma vez por frame, como as salas. Uma leitura vazia custa 1,7 µs. Sem thread, não há nada partilhado entre threads e não é preciso lock."
- **O filtro:** "Depois do lobby, a porta só aceita datagramas do IP e da porta do outro PC. O número da partida diz de que partida é o datagrama; a origem diz quem o mandou."

## Perguntas que o docente pode fazer

1. **Porque abrem o socket UDP no lobby, se só a partida o usa?** Porque o lobby tem de dizer ao outro PC uma porta que já exista. O número só se conhece depois do `bind`, e vai no `Join` e no `Welcome`.
2. **Porque não usaram uma porta UDP fixa?** Era a opção (f) do ADR 0029. Com a porta dada pelo sistema, os dois jogos podem correr no mesmo PC, para testar, e a porta TCP fixa do lobby fica a ser a única que tem de estar livre.
3. **O que é a porta 0?** É o pedido de uma porta livre qualquer. O sistema escolhe, e o `getsockname` diz qual foi. Nenhum PC manda para a porta 0, e o lobby recusa uma mensagem que a traga.
4. **Porque é que o UDP não precisa de `listen` nem de `accept`?** Porque não tem ligação (P8 p.11). O `bind` chega para receber: quem souber o IP e a porta manda, sem pedir licença (P8 Expanded p.26).
5. **Então qualquer um pode mandar datagramas para o vosso jogo?** Pode chegar à porta, mas a leitura deita-o fora: depois do lobby, só entram os datagramas do IP e da porta do outro jogador. Antes do lobby, não entra nada. Mas cada um gasta uma das 30 leituras do frame: quem mandar sem parar pode atrasar os do outro jogador até a partida dar a ligação por caída (Limites conhecidos).
6. **Porque não usaram uma thread para ler a porta, como no lobby?** O lobby precisa dela porque o `connect` e o `recv` do TCP esperam, e uma mensagem pode chegar aos bocados. No UDP, cada datagrama chega inteiro, e com o socket sem bloquear a leitura volta logo. Lido uma vez por frame, custa microssegundos e não deixa nada partilhado entre duas threads (ADR 0031).
7. **O que é o `ConnectionResetError` num socket UDP, se o UDP não tem ligação?** É o Windows a dizer que um envio nosso chegou a um PC sem ninguém naquela porta (a resposta ICMP). Aparece na leitura seguinte, um por envio, e os datagramas que vêm atrás chegam na mesma (medido). Conta-se e segue-se; quem diz que o outro PC saiu é o silêncio.
8. **Porque é que a leitura tem teto?** Para um PC que mande sem parar não segurar o loop. O teto é o dobro do que o frame mais longo traz; o que fica lê-se no frame seguinte.
9. **E se o sistema recusar a porta?** O `open_port` fecha o socket e passa o `OSError`. A sala fecha a ligação que já tinha, e o ecrã mostra «Sem rede».
10. **Porque é que a porta do anfitrião fica só num IP, e a do convidado em todos?** Num PC com duas placas na mesma rede, um socket em todas as placas pode mandar pela outra placa, e o convidado deitava fora os estados, porque só aceita os do IP que marcou. Preso ao IP da ligação TCP, o anfitrião manda sempre desse. O convidado manda para o mesmo IP do anfitrião pela ligação e pelos datagramas, e o sistema escolhe a mesma placa para os dois.
11. **Porque é que um erro de leitura desconhecido acaba a leitura do frame?** Porque não se sabe o que é, e pode repetir-se em cada tentativa. Conta-se, e o frame seguinte tenta outra vez. Só o erro do datagrama grande demais deixa ler o seguinte, porque se sabe que esse datagrama já saiu da fila (medido).
