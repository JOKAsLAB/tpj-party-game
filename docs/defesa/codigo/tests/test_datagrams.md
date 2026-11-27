# `tests/test_datagrams.py`

**Em resumo:** estes testes abrem portas UDP verdadeiras neste PC e provam duas coisas. A primeira: a porta lê e manda como a partida precisa, sem ficar à espera, só do outro PC, no máximo 30 datagramas por frame, e sem parar com os erros que o Windows dá. A segunda: o sistema dá uma porta que o lobby pode dizer ao outro PC, na placa que se pedir, e recebe-a de volta quando a sala fecha.

São 15 testes; um só corre no Windows, e outro em todo o lado menos no macOS. Correm com `python -m unittest tests.test_datagrams`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). O código testado está explicado em [`datagrams.md`](../party/net/datagrams.md).

## O código, bloco a bloco

### As constantes e os sockets que falham

**Problema:** os testes usam a rede de verdade, e têm de esperar o suficiente para um datagrama chegar sem ficarem presos se ele nunca chegar. E precisam de sockets que falhem quando o teste quer.

```python
LOOPBACK: str = "127.0.0.1"  # both ends on this PC: real sockets, no network needed
OTHER_LOOPBACK: str = "127.0.0.2"  # another of this PC's IPs, as a second network card is
WAIT_S: float = 2.0  # the longest a test waits for a datagram; on loopback it takes microseconds
POLL_S: float = 0.001  # pause between two reads
SETTLE_S: float = 0.05  # time for every datagram sent on loopback to reach the other socket
EXTRA: int = 5  # datagrams past the cap of one read


class _RefusesSends(socket.socket):
    """A UDP socket whose system refuses every send, as with its buffer full."""

    def __init__(self) -> None:
        super().__init__(socket.AF_INET, socket.SOCK_DGRAM)

    def sendto(self, *_: object) -> int:
        raise OSError("no buffer space")


class _FailsReads(socket.socket):
    """A UDP socket whose every read fails for a reason other than size, as one the system broke."""

    def __init__(self) -> None:
        super().__init__(socket.AF_INET, socket.SOCK_DGRAM)
        self.reads: int = 0

    def recvfrom(self, *_: object) -> tuple[bytes, tuple[str, int]]:
        self.reads += 1
        raise OSError(errno.ENETDOWN, "the network is down")
```

- `127.0.0.1` é o endereço de **loopback**: o próprio PC. Um datagrama mandado para lá não sai pela placa de rede, mas passa pelo sistema operativo como qualquer outro. Os testes correm sem Wi-Fi.
- `127.0.0.2` também é o próprio PC: no Windows e no Linux, todos os endereços que começam por 127 são loopback. Para o sistema, é outro IP deste PC, como o de uma segunda placa de rede. No macOS só o 127.0.0.1 responde, se ninguém configurar outro, e por isso o teste que o usa não corre lá.
- `WAIT_S` é o tempo máximo que um teste espera por um datagrama. No loopback, um datagrama chega em microssegundos; os 2 s só contam se algo correr mal, e aí o teste falha em vez de ficar preso.
- `SETTLE_S` é uma pausa curta para todos os datagramas mandados chegarem ao outro socket, antes de um teste que conta quantos lê de uma vez.
- `_RefusesSends` é um socket verdadeiro com o `sendto` trocado por um que dá sempre `OSError`, como faz o sistema com o buffer de envio cheio. É herança só para o teste: o resto do socket (o `bind`, o `getsockname`, o `close`) é o verdadeiro. O `*_` num parâmetro faz o contrário do `*` numa chamada ([bases: Funções](../../bases.md#funções)): junta quaisquer argumentos num tuplo, e o nome `_` diz que não se usam.
- `_FailsReads` faz o mesmo à leitura: o `recvfrom` dá sempre um `OSError` que não é o do datagrama grande demais, aqui o «rede em baixo» (`errno.ENETDOWN`). Conta em `reads` quantas vezes a porta tentou ler.

### A classe e os auxiliares

**Problema:** cada teste abre portas verdadeiras, e nenhuma pode ficar aberta se o teste falhar a meio.

```python
class UdpPortTest(unittest.TestCase):
    """With real sockets: what the system does with a port is what this file is about."""

    def _open(self) -> UdpPort:
        port = open_port()
        self.addCleanup(port.close)
        return port

    def _pair(self) -> tuple[UdpPort, UdpPort]:
        """Two ports aimed at each other, as two PCs' after the lobby opens."""
        first, second = self._open(), self._open()
        first.aim((LOOPBACK, second.port))
        second.aim((LOOPBACK, first.port))
        return first, second

    def _raw(self) -> socket.socket:
        """A socket that is not one of the two PCs: anyone else on the network."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.addCleanup(sock.close)
        return sock

    def _wait_for(self, port: UdpPort, count: int) -> list[bytes]:
        """The next `count` datagrams, reading once per pass as the loop does once per frame."""
        got: list[bytes] = []
        deadline = time.perf_counter() + WAIT_S
        while len(got) < count and time.perf_counter() < deadline:
            got.extend(port.receive())
            time.sleep(POLL_S)
        return got
```

- **Sockets verdadeiros, e não de mentira.** O que se testa é o que o sistema faz com uma porta: dá-a, entrega datagramas, dá erros, recebe-a de volta. Um socket de mentira só provava o que nós escrevemos nele.
- `addCleanup` regista uma função que o `unittest` chama no fim do teste, mesmo que ele falhe. Aqui fecha a porta. Como fechar duas vezes é seguro, não faz mal se o teste já a tiver fechado.
- `_pair` faz o que o lobby faz nos dois PCs: abre uma porta de cada lado e aponta cada uma à outra ([`session.md`](../party/net/session.md)). Aqui os dois "PCs" são o mesmo, em portas diferentes.
- `_raw` é um socket qualquer, que não é nenhum dos dois: faz de outro PC na mesma rede.
- `_wait_for` lê a porta como a partida a lê, uma vez por volta, até ter `count` datagramas ou passarem `WAIT_S`. Entre duas leituras dorme 1 ms, para não gastar o processador à toa. `perf_counter` é o relógio de alta resolução do Python.

### Mandar e ler

**Problema:** a partida lê a porta uma vez por frame e não pode ficar à espera, e um datagrama de quem não é o outro PC não pode chegar ao jogo.

```python
    def test_two_aimed_ports_talk_both_ways(self) -> None:
        first, second = self._pair()
        first.send(b"command")
        second.send(b"state")
        self.assertEqual(self._wait_for(second, 1), [b"command"])
        self.assertEqual(self._wait_for(first, 1), [b"state"])

    def test_a_read_with_nothing_there_returns_at_once(self) -> None:
        first, _ = self._pair()
        self.assertEqual(first.receive(), [])

    def test_a_datagram_from_anyone_else_is_thrown_away(self) -> None:
        first, second = self._pair()
        self._raw().sendto(b"stranger", (LOOPBACK, first.port))
        second.send(b"peer")
        self.assertEqual(self._wait_for(first, 1), [b"peer"])
        self.assertEqual(first.strangers, 1)
```

- O primeiro manda nos dois sentidos, como na partida: o convidado manda comandos, o anfitrião manda estados.
- O segundo lê sem nada lá. Se a porta bloqueasse, o teste ficava parado para sempre. Devolver `[]` logo é o que deixa ler uma vez por frame (P8 Expanded p.28).
- O terceiro manda um datagrama de um socket estranho antes do datagrama do outro PC. Só o do outro PC chega, e o estranho fica contado em `strangers`. É o filtro pela origem (ADR 0031). O datagrama estranho vai primeiro de propósito: quando o do outro PC chega, o estranho já foi lido e deitado fora.

**Problema:** depois de uma janela presa, a porta pode ter centenas de datagramas à espera, e lê-los todos num frame atrasava esse frame.

```python
    def test_one_read_takes_at_most_its_cap_and_leaves_the_rest_for_the_next(self) -> None:
        first, second = self._pair()
        for index in range(MAX_READ_PER_FRAME + EXTRA):
            second.send(bytes([index]))
        time.sleep(SETTLE_S)
        self.assertEqual(len(first.receive()), MAX_READ_PER_FRAME)
        rest = [bytes([index]) for index in range(MAX_READ_PER_FRAME, MAX_READ_PER_FRAME + EXTRA)]
        self.assertEqual(self._wait_for(first, EXTRA), rest)
```

- Manda 35 datagramas, cada um com o seu número num byte (`bytes([index])`), e espera que cheguem todos.
- A primeira leitura traz 30, o `MAX_READ_PER_FRAME`. As seguintes trazem os outros 5, pela ordem. Nada se perde: o que passa do limite fica na fila do sistema para o frame seguinte.
- O `rest` é uma *list comprehension*: a lista dos bytes 30 a 34, escrita numa linha ([bases: Funções](../../bases.md#funções)).

### Os erros do sistema

**Problema:** o Windows avisa na leitura seguinte quando um datagrama foi para uma porta fechada, e dá erro com um datagrama grande de mais. Nenhum dos dois pode parar as leituras.

```python
    def test_a_send_to_a_closed_port_does_not_stop_the_reads(self) -> None:
        first, second = self._pair()
        gone = second.port
        second.close()
        first.send(b"to nobody")  # on Windows, the next read reports that nobody was there
        time.sleep(SETTLE_S)
        back = self._raw()
        back.bind((LOOPBACK, gone))  # the other PC opens the same port again
        back.sendto(b"back", (LOOPBACK, first.port))
        self.assertEqual(self._wait_for(first, 1), [b"back"])
        if sys.platform == "win32":  # elsewhere the system tells an unconnected socket nothing
            self.assertEqual(first.resets, 1)

    @unittest.skipUnless(sys.platform == "win32", "elsewhere the system cuts the datagram short instead")
    def test_a_datagram_too_big_to_be_ours_is_thrown_away(self) -> None:
        first, second = self._pair()
        second.send(bytes(MAX_DATAGRAM + 1))
        second.send(b"next")
        self.assertEqual(self._wait_for(first, 1), [b"next"])
        self.assertEqual(first.dropped, 1)
```

- O primeiro fecha a porta do outro lado e manda-lhe um datagrama. No Windows, a leitura seguinte dá `ConnectionResetError` (erro 10054): o sistema recebeu a resposta ICMP "porta inalcançável" e conta-a ao socket. Depois, o "outro PC" abre a mesma porta e manda um datagrama. Esse tem de chegar: o erro conta-se em `resets` e as leituras continuam.
- Porque reabrir a mesma porta? Porque a porta só aceita datagramas da origem a que está apontada. Um socket noutra porta seria um estranho.
- O `if sys.platform == "win32"` existe porque noutros sistemas um socket sem `connect` não recebe este aviso. O teste corre em todo o lado, mas o contador só se confere no Windows.
- O segundo manda um datagrama de 1473 bytes, um a mais do que o buffer de leitura (`MAX_DATAGRAM`, 1472). No Windows, a leitura dá o erro 10040 e o datagrama sai da fila; conta-se em `dropped`, e o seguinte chega. Noutros sistemas, o datagrama chegava cortado, sem erro, por isso o teste só corre no Windows (`skipUnless`).
- Os dois comportamentos foram medidos neste PC a 27 nov, antes de se escrever o código (ADR 0031).

**Problema:** uma leitura pode falhar por uma razão que não se espera, e que se repete a cada tentativa. Não pode contar como datagrama grande demais, nem gastar as 30 leituras do frame a falhar.

```python
    def test_a_read_that_fails_for_another_reason_ends_the_frames_reads(self) -> None:
        sock = _FailsReads()
        port = UdpPort(sock)
        self.addCleanup(port.close)
        self.assertEqual(port.receive(), [])
        self.assertEqual((sock.reads, port.read_failures, port.dropped), (1, 1, 0))  # one try, not MAX_READ_PER_FRAME
```

- A porta recebe o socket que falha a ler. A leitura devolve a lista vazia, sem deixar sair o erro.
- A última linha confere três coisas de uma vez, com um tuplo: tentou-se ler uma só vez, a falha contou em `read_failures`, e `dropped` ficou a zero. Antes da correção do `qa`, a porta contava-a como datagrama grande demais e tentava mais 29 vezes.
- Um mutante prova o teste: com o `continue` de antes no lugar do `break`, `reads` dá 30 e o teste falha.

**Problema:** a porta aberta num IP tem de mandar a partir desse IP, mesmo quando o sistema escolheria outro para chegar ao destino. É o caso do anfitrião com duas placas na mesma rede.

```python
    @unittest.skipIf(sys.platform == "darwin", "macOS answers only on 127.0.0.1 unless told otherwise")
    def test_a_port_opened_on_one_of_the_pcs_ips_sends_from_it(self) -> None:
        port = open_port(OTHER_LOOPBACK)
        self.addCleanup(port.close)
        other = self._raw()
        other.bind((LOOPBACK, ANY_PORT))
        other.settimeout(WAIT_S)
        port.aim(other.getsockname())
        port.send(b"state")
        _, source = other.recvfrom(MAX_DATAGRAM)
        self.assertEqual(source, (OTHER_LOOPBACK, port.port))  # on every card, the system would pick LOOPBACK
```

- A porta abre no 127.0.0.2, a «segunda placa». O outro lado é um socket simples no 127.0.0.1, numa porta livre (`ANY_PORT`).
- `settimeout(WAIT_S)` põe um prazo à leitura: se nada chegar em 2 s, o `recvfrom` dá erro e o teste falha, em vez de ficar preso.
- O datagrama chega com a origem 127.0.0.2. Numa porta em todas as placas, o sistema mandava pelo 127.0.0.1, o caminho natural até ao destino, e o teste falhava. Um mutante confirma: com o `UdpPort` a ignorar o IP, o teste falha.
- `_, source` desfaz o par que o `recvfrom` devolve: os bytes, que não interessam (`_`), e a origem.
- `skipIf` salta o teste no macOS (`darwin` é o nome do sistema para o Python), pela razão das constantes.

**Problema:** o sistema pode recusar um envio, por exemplo com o buffer cheio, e isso não pode rebentar a partida.

```python
    def test_a_send_the_system_refuses_is_lost_like_any_datagram(self) -> None:
        port = UdpPort(_RefusesSends())
        self.addCleanup(port.close)
        port.aim((LOOPBACK, port.port))
        port.send(b"lost")
        self.assertEqual(port.send_failures, 1)
```

- A porta recebe o socket que recusa. O envio falha por dentro, e a porta conta-o em `send_failures` em vez de deixar sair o `OSError`. Para a partida, é um datagrama perdido como outro qualquer: o seguinte repete os comandos, ou traz o estado seguinte.
- O socket aponta-se a si próprio só porque o `send` pede um destino. Nada sai.

### Os usos errados

**Problema:** mandar sem destino é um erro de quem programa, e uma porta fechada não pode rebentar a leitura.

```python
    def test_a_port_not_yet_aimed_cannot_send(self) -> None:
        with self.assertRaises(RuntimeError):
            self._open().send(b"to whom?")

    def test_a_closed_port_reads_nothing(self) -> None:
        port = self._open()
        port.close()
        self.assertEqual(port.receive(), [])
```

- Uma porta que ainda não sabe o endereço do outro PC não tem para onde mandar. Isso só acontece se o código chamar o `send` antes de o lobby abrir, e por isso é um `RuntimeError`, que se vê logo, e não um contador ([bases: Erros](../../bases.md#erros-raise-try-e-with)).
- Uma porta fechada devolve uma lista vazia. A sala pode fechar a porta num frame em que a partida ainda a lê, e isso não pode dar erro.

### A porta que o sistema dá

**Problema:** o lobby recusa uma porta fora de 1 a 65535, e duas salas no mesmo PC não podem receber na mesma porta.

```python
    def test_the_system_gives_a_port_the_lobby_can_tell_the_other_pc(self) -> None:
        port = self._open()
        self.assertTrue(MIN_PORT <= port.port <= MAX_PORT)
        self.assertFalse(port.closed)

    def test_two_ports_open_at_once_have_different_numbers(self) -> None:
        self.assertNotEqual(self._open().port, self._open().port)
```

- `MIN_PORT` e `MAX_PORT` vêm do `lobby.py`: 1 e 65535. São os limites que o `Join` e o `Welcome` aceitam ([`lobby.md`](../party/net/lobby.md)). O teste confere que a porta que o sistema dá cabe neles. Em especial, não é 0: pediu-se a porta 0, e o que se lê depois do `bind` é a porta escolhida.
- O segundo teste abre duas portas sem fechar a primeira. O sistema nunca dá a mesma porta a dois sockets abertos. É isto que deixa dois jogos correr no mesmo PC, um anfitrião e um convidado, cada um com a sua porta UDP.

**Problema:** uma sala que acaba tem de devolver a porta, ou cada sala nova gastava mais uma.

```python
    def test_closing_gives_the_port_back_to_the_system(self) -> None:
        port = self._open()
        port.close()
        self.assertTrue(port.closed)
        again = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.addCleanup(again.close)
        again.bind((ANY_ADDRESS, port.port))  # OSError here if the port were still taken

    def test_closing_twice_is_safe(self) -> None:
        port = self._open()
        port.close()
        port.close()
```

- O terceiro teste fecha a porta e depois abre outro socket na mesma porta, agora pelo número. Se a porta ainda estivesse ocupada, o `bind` dava `OSError` e o teste falhava. Não há `assert` nessa linha: basta ela não rebentar.
- O quarto fecha duas vezes. A sala pode fechar a porta por mais de um caminho (o Esc e, depois, o fecho da janela), e o segundo fecho não pode dar erro.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| TCP e UDP: o UDP não tem ligação nem garante a entrega | P8 p.11 | um envio para uma porta fechada não para nada; o envio recusado é um datagrama perdido |
| Socket UDP (`SOCK_DGRAM`) | P8 p.14 | os testes abrem sockets verdadeiros |
| Recetor e emissor UDP: `bind`, `recvfrom`, `sendto` | P8 Expanded pp.26–27 | o `bind` na porta que o primeiro socket largou; os envios e as leituras |
| Sockets sem bloquear, orçamento fixo de leitura, registar o que se deita fora | P8 Expanded p.28 | a leitura vazia volta logo; no máximo 30 por leitura; os contadores |

Fora dos slides: a porta 0, que pede uma porta livre, o loopback e o 127.0.0.2 como segunda placa, o `bind` a um IP, o `addCleanup`, o `skipUnless` e o `skipIf`, o `errno` e os erros 10054 e 10040 do Windows.

## O que dizer na defesa

- "A porta UDP testa-se com sockets verdadeiros, porque o que queremos saber é o que o sistema faz: dá uma porta válida, não a repete, e aceita-a de volta quando a fechamos."
- "Os testes provam o que a P8 Expanded p.28 pede: a leitura não bloqueia, lê no máximo 30 datagramas por frame e conta o que deita fora, sem parar. O datagrama de um estranho, o aviso de porta fechada e o datagrama grande de mais ficam contados, e o datagrama seguinte do outro PC chega."

## Perguntas que o docente pode fazer

1. **Porque sockets verdadeiros aqui, e de mentira nos testes da sala?** Aqui testa-se o sistema: a porta que ele dá e o que acontece quando se fecha. Nos testes da sala testa-se a nossa lógica, e a rede só atrapalhava.
2. **Estes testes precisam de rede?** Não. Os datagramas vão pelo loopback, `127.0.0.1`, e nunca saem do PC.
3. **O teste das duas portas não pode falhar por azar?** Não. As duas estão abertas ao mesmo tempo, e o sistema não dá a mesma porta a dois sockets abertos.
4. **Os testes com `sleep` não podem falhar por azar?** O `_wait_for` não espera um tempo fixo: lê até chegar o que espera, e só desiste aos 2 s. No loopback um datagrama leva microssegundos. O único `sleep` fixo é o `SETTLE_S`, 50 ms, antes do teste do limite: se os datagramas ainda não tivessem chegado todos, a primeira leitura trazia menos de 30 e o teste falhava, mas 50 ms são milhares de vezes o que o loopback precisa.
5. **Porque é que o teste do datagrama grande só corre no Windows?** Porque o comportamento é do sistema. No Windows, o `recvfrom` dá o erro 10040 e tira o datagrama da fila; noutros sistemas, entrega-o cortado, sem erro. Medimos no Windows, que é onde o jogo corre, e o teste não promete o que não se mediu.
6. **Porque herdar do `socket` para o envio recusado, se o projeto prefere composição?** Porque é um duplo de teste com uma só diferença: o `sendto` falha. Tudo o resto tem de ser o socket verdadeiro, para o `UdpPort` o abrir e fechar como sempre. Escrever um socket de mentira inteiro só para isto dava mais código e testava menos.
7. **Como testam duas placas de rede com um PC só?** Com o 127.0.0.2, que é outro IP do mesmo PC. A porta abre nele, e o datagrama tem de sair com essa origem, embora o caminho natural até ao 127.0.0.1 fosse sair pelo 127.0.0.1. É o mesmo que acontece num portátil com Wi-Fi e cabo na mesma rede. A confirmação com duas placas a sério fica para o ensaio da #23.
8. **O que falta testar?** A partida entre dois PCs a sério, com perdas reais: é o ensaio da #23. As perdas e as trocas de ordem já se testam com uma porta de mentira, em [`test_remote_match.md`](test_remote_match.md).
