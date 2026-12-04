# `tests/test_rooms.py`

**Em resumo:** testa as salas anunciadas por multicast (`party/net/rooms.py`) sem rede nenhuma. Os anúncios em bytes e a lista das salas testam-se diretamente; o anfitrião e quem procura recebem um socket a fingir, que regista o que lhe pedem e simula placas desligadas e a rede a cair. São 38 testes: 5 do anúncio, 10 da lista, 10 do anfitrião e 13 de quem procura.

## O código, bloco a bloco

### As constantes

**Problema:** os testes precisam de IPs inventados e do prazo da descoberta mais lenta, e o prazo fica escrito à mão, e não tirado do módulo, para um valor errado no módulo não se confirmar a si próprio.

```python
WIFI: str = "192.168.1.98"
VIRTUAL: str = "172.20.0.1"  # a card of WSL or Hyper-V, where the other PC never is
HOST: tuple[str, int] = ("192.168.1.50", 61000)  # where an announcement comes from: an IP, any port
OTHER_HOST: tuple[str, int] = ("192.168.1.51", 61000)
FRAME_NS: int = 16_666_666  # one frame at 60 FPS
HOTSPOT_GAP_NS: int = 3 * NANOSECONDS_PER_SECOND  # the slowest discovery measured (ADR 0007)
```

- `WIFI` e `VIRTUAL` são as duas placas de um PC de teste: a do Wi-Fi, onde está o outro PC, e uma virtual, onde ele nunca está. Os testes das placas usam as duas.
- `HOST` e `OTHER_HOST` são de onde vêm os anúncios: o IP e a porta de quem os manda. A porta não conta para nada.
- `HOTSPOT_GAP_NS` são os 3 s da descoberta mais lenta no hotspot. Está escrito à mão, e não tirado do módulo, para o teste não concordar com uma constante errada.

### O anúncio: `AnnouncementTest`

**Problema:** o anúncio tem de caber em seis bytes e voltar igual para cada minijogo, e um datagrama que não seja um anúncio tem de ser recusado.

```python
    def test_an_announcement_says_which_minigame_in_six_bytes(self) -> None:
        for minigame in MinigameId:
            datagram = pack_announcement(minigame)
            self.assertEqual(len(datagram), 6)
            self.assertIs(unpack_announcement(datagram), minigame)
```

- Ida e volta para cada minijogo: o que se empacota lê-se igual, em 6 bytes. O 6 está escrito à mão.
- Os outros quatro testes passam datagramas que não são anúncios e esperam um `ValueError`: de tamanho errado (vazio, um byte a menos, um a mais), com outra marca, de outra versão e de um minijogo que não existe.

### A lista: `RoomListTest`

**Problema:** uma sala que deixa de anunciar tem de sair da lista, mas só passado o prazo e nem um instante antes, senão as salas piscavam no ecrã ou ficavam lá para sempre.

```python
    def _frame(self, elapsed_ns: int) -> None:
        """A frame with nothing read, as the finder runs one: the time, then the silent rooms."""
        self.rooms.advance(elapsed_ns)
        self.rooms.drop_silent()

    def test_the_clock_alone_drops_no_room(self) -> None:
        self.rooms.heard(HOST[0], MinigameId.HOCKEY)
        self.rooms.advance(ROOM_TIMEOUT_NS)
        self.assertEqual(len(self.rooms.rooms), 1)
        self.rooms.drop_silent()
        self.assertEqual(self.rooms.rooms, ())

    def test_a_room_silent_for_the_timeout_leaves_and_not_before(self) -> None:
        self.rooms.heard(HOST[0], MinigameId.HOCKEY)
        self._frame(ROOM_TIMEOUT_NS - 1)
        self.assertEqual(len(self.rooms.rooms), 1)
        self._frame(1)
        self.assertEqual(self.rooms.rooms, ())
        self.assertEqual(self.rooms.version, 2)
```

- O `_frame` faz um frame sem leituras, pelos dois passos da lista: a hora anda, depois saem as caladas. O primeiro teste prova que são dois passos: a hora sozinha não tira nenhuma sala.
- A fronteira testa-se dos dois lados: a 1 ns do prazo a sala ainda lá está, e no prazo já saiu. A versão sobe duas vezes, uma quando a sala entra e outra quando sai.
- Os outros testes: a lista começa vazia; um anúncio põe a sala com o IP; o mesmo anúncio outra vez não muda nada; as salas ficam pela ordem em que apareceram; uma sala anunciada a tempo nunca sai, durante 20 s; só sai a sala calada; o tempo a passar sem mudanças não sobe a versão; o prazo é maior do que os 3 s do hotspot.
- A hora é a soma dos frames, e por isso 20 s passam sem esperar.
- O caso de um IP que passa a anunciar outro minijogo ainda não tem teste: só existe o hóquei. Entra com o segundo minijogo, no M3.

### O anfitrião: `RoomAnnouncerTest`

**Problema:** um PC pode ter várias placas de rede, e uma desligada não pode calar o anúncio nas outras; só quando todas falham é que não há rede.

```python
    def test_a_card_that_is_down_leaves_the_others_announcing(self) -> None:
        self.sock.down.add(VIRTUAL)
        self._announcer((VIRTUAL, WIFI)).update(FRAME_NS)
        self.assertEqual([card for card, _, _ in self.sock.sent], [WIFI])

    def test_with_every_card_down_there_is_no_network(self) -> None:
        self.sock.down.update((VIRTUAL, WIFI))
        with self.assertRaises(OSError):
            self._announcer((VIRTUAL, WIFI)).update(FRAME_NS)
```

- O `FakeSocket` falha nas placas que estão em `down` ([explicação](doubles.md)). Uma placa em baixo não cala as outras; todas em baixo dão `OSError`, que o ecrã mostra como «Sem rede».
- Os outros testes: o socket tem TTL 1 e não bloqueia, e nada sai antes do primeiro frame; o primeiro frame manda o anúncio para o grupo e a porta; o grupo é de classe D (os 4 primeiros bits são 1110, P8 p.4) e do âmbito local; volta a anunciar ao fim de meio segundo e não antes (a 1 ns de distância); um frame longo anuncia uma vez só; todas as placas recebem o anúncio; sem placas, o sistema escolhe; `close` fecha o socket.

### Quem procura: `RoomFinderTest`

**Problema:** quem procura salas não pode ficar preso a ler uma inundação de pacotes, e por isso lê só alguns por frame.

```python
    def test_a_frame_reads_a_bounded_number_of_datagrams(self) -> None:
        finder = self._finder()
        for _ in range(MAX_READS_PER_FRAME + 1):
            self.sock.inbox.append((b"flood", OTHER_HOST))
        finder.update(FRAME_NS)
        self.assertEqual(finder.ignored, MAX_READS_PER_FRAME)
        self.assertEqual(len(self.sock.inbox), 1)  # read on the next frame
```

- Uma inundação não prende o loop: um frame lê no máximo 32 datagramas, e o resto fica para o seguinte.

**Problema:** se o jogo parar uns segundos, por exemplo ao arrastar a janela, as salas que continuam a anunciar não podem desaparecer da lista, e têm de ficar pela ordem em que apareceram.

```python
    def test_a_frame_as_long_as_the_timeout_keeps_the_rooms_heard_in_it_in_their_places(self) -> None:
        """A dragged window or a breakpoint stalls the loop; what is read after it was heard now."""
        finder = self._finder()
        for host in (HOST, OTHER_HOST):
            self.sock.inbox.append((pack_announcement(MinigameId.HOCKEY), host))
        finder.update(FRAME_NS)
        for host in (OTHER_HOST, HOST):  # the stalled frame reads them the other way round
            self.sock.inbox.append((pack_announcement(MinigameId.HOCKEY), host))
        finder.update(ROOM_TIMEOUT_NS)
        self.assertEqual([room.ip for room in finder.rooms], [HOST[0], OTHER_HOST[0]])
```

- Um frame de 5 s, como depois de arrastar a janela, com as duas salas ainda a anunciar. Ficam as duas, na ordem em que apareceram, mesmo lidas ao contrário. Este teste nasceu da revisão do código: com a leitura antes da hora, a lista ficava vazia. Falhou primeiro, e a correção veio depois.
- Os outros testes: escuta na porta sem endereço (o `bind` ao grupo falha no Windows), com `SO_REUSEADDR`, e não bloqueia; junta-se ao grupo em cada placa, com os 8 bytes do grupo e da placa; sem placas, junta-se onde o sistema diz; uma placa que não entra não cala as outras, e nenhuma dá `OSError`; um anúncio mostra a sala com o IP de onde veio; um frame sem nada para ler não muda nada; um datagrama estranho conta em `ignored` e o seguinte ainda se lê; um anfitrião que se cala sai da lista; a rede que cai dá `OSError`; `close` fecha o socket.

## Matéria usada

| Tópico | Slides | Nos testes |
|---|---|---|
| Classe D | P8 p.4 | os 4 primeiros bits do grupo |
| TTL | P8 p.10 | o socket do anfitrião tem TTL 1 |
| Recetor e emissor de multicast | P8 pp.18–19 | `bind` sem endereço, `SO_REUSEADDR`, a entrada no grupo, o envio para o grupo |
| Protocolo binário | P8 p.20 | o anúncio de 6 bytes, ida e volta |

Fora dos slides: o duplo de teste (`FakeSocket`) e o `subTest` ([bases: Testes com unittest](../../bases.md#testes-com-unittest)).

## Perguntas que o docente pode fazer

1. **Como testam a rede sem rede?** As classes recebem o socket de fora, e os testes dão-lhes um `FakeSocket`. Ele regista as opções, os envios e as entradas no grupo, entrega os datagramas que o teste lhe põe na caixa e falha nas placas marcadas como desligadas.
2. **Isto prova que funciona no hotspot?** Não. Prova a lógica: o formato, a lista, os prazos e o tratamento dos erros. A rede verdadeira prova-se com os dois PCs (a #18 fica feita quando eles se encontram no hotspot). Num só PC, um anfitrião e um procurador verdadeiros encontraram-se no primeiro frame (2026-11-27).
3. **Porque escrevem o 6 e os 3 s à mão?** Se a constante do módulo estivesse errada, um teste que a usasse concordava com ela.
4. **Como testam 5 s sem esperar?** A lista não lê o relógio: a hora é a soma dos frames que recebe, e o teste dá-lhe os frames que quiser.
