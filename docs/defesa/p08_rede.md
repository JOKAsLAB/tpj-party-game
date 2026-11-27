# P8 Rede, no nosso código

A matéria da P8 tal como está no party game. A descoberta, o TCP e o UDP medidos no M0 estão no protótipo (`prototypes/network/README.md`) e no ADR 0007; a rede do jogo entra no M2. Por agora há as salas anunciadas por multicast (#18), o lobby por TCP, com os ecrãs até ao início da partida (#19), o formato binário das mensagens, das interfaces do M1, e, do M2, a repetição dos comandos do convidado e o estado desenhado com atraso.

## Salas por multicast (pp.4, 10, 13 e 18–20)

### O conceito

Para jogar em rede, o PC do convidado tem de saber o endereço do anfitrião. Escrever um IP à mão é lento e dá erros. A alternativa é o anfitrião gritar «estou aqui» de meio em meio segundo, e quem procura ouvir.

Há três maneiras de mandar um datagrama (P8 p.13). O **unicast** vai para um PC só, e por isso já precisa do IP. O **broadcast** vai para todos os PCs da rede, e cada um tem de o ler, mesmo os que não jogam. O **multicast** vai para um *grupo*: só o recebem os PCs que pediram para entrar nele. É como um canal de rádio: quem emite não sabe quem ouve, e só ouve quem sintoniza. A P8 p.20 manda usar multicast sempre que se possa.

Um grupo é um endereço IP de **classe D**, de 224.0.0.0 a 239.255.255.255: os quatro primeiros bits são `1110` (P8 p.4). O multicast só funciona por UDP, porque o TCP é uma ligação entre dois (P8 p.11). O **TTL** (*time to live*) diz quantos routers o datagrama pode passar antes de ser deitado fora (P8 p.10).

Os dois lados, como nas pp.18–19:

- **Quem emite** cria um socket UDP, põe o TTL e manda para o endereço do grupo e uma porta.
- **Quem ouve** faz `bind` na porta, entra no grupo com `IP_ADD_MEMBERSHIP` e lê.

### Onde está no nosso código

Em `party/net/rooms.py` ([explicação](codigo/party/net/rooms.md)). O anfitrião anuncia por cada placa de rede do PC:

```python
        for interface in self._interfaces:
            try:
                self._sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, interface)
                self._sock.sendto(self._datagram, (GROUP, PORT))
            except BlockingIOError:  # the system's buffer is full: the card is up, the next one goes
                working = True
            except OSError as error:  # this card is down, as a VPN that is off; the others may work
                failure = error
            else:
                working = True
```

E quem procura entra no grupo em cada placa:

```python
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # two games on one PC can both listen
        sock.bind(("", PORT))
        group = socket.inet_aton(GROUP)
```

```python
                sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, group + interface)
```

- O grupo é o 239.255.42.99, porta 50000, com TTL 1: o anúncio fica na rede local e não passa do primeiro router. O 239.255.0.0/16 é o âmbito local do IPv4 (RFC 2365, https://www.rfc-editor.org/rfc/rfc2365), que não vem dos slides.
- O anúncio são 6 bytes em `struct`: a marca `TPJR`, a versão e o minijogo. O IP do anfitrião não vai no anúncio: vem no próprio datagrama, de onde ele chegou.
- **O `bind` é na porta, sem endereço.** A P8 p.18 faz `bind` ao endereço do grupo, mas no Windows isso dá `WinError 10049`. Na porta sem endereço funciona nos dois sistemas.
- **Por cada placa** (`IP_MULTICAST_IF` e a entrada no grupo com o IP da placa): um PC com placas virtuais (WSL, Hyper-V, VPN) pode mandar o multicast por uma delas, onde o outro PC não está. Isto também não vem dos slides; o protótipo do M0 resolvia-o com uma opção na linha de comandos, que o jogo não tem.
- Os sockets não bloqueiam e leem-se uma vez por frame, no ecrã da sala, sem thread. Abrem-se no `enter` do ecrã e fecham-se no `exit` ([`screens.md`](codigo/party/screens.md)).
- A lista de salas é Python puro: uma sala calada há 5 s sai, e a ordem não salta ([`rooms.md`](codigo/party/net/rooms.md)).

### Porquê assim, e a alternativa

- **Broadcast**, que ficou de fora: todos os PCs da rede leem cada anúncio para o deitar fora, e a P8 manda usar multicast. A decisão está no ADR 0028.
- **Só a placa que o sistema escolhe**, que ficou de fora: num PC com uma placa virtual, a sala ficava invisível sem erro nenhum.
- **Uma thread à espera no `recvfrom`**, que ficou de fora: precisava de uma fila entre as duas threads. Num ecrã de menu, ler uma vez por frame chega. A thread entra com o TCP do lobby (#19), onde o `recv` espera.

### Números

- O anúncio: 6 bytes, a cada 0,5 s, por placa.
- O prazo: uma sala sai ao fim de 5 s calada. No ensaio do M0 no hotspot, a descoberta mais lenta levou 3 s (ADR 0007); com 5 s, uma sala não pisca. O plano dizia 2 s.
- Num PC, com sockets verdadeiros, a procura encontrou o anfitrião no primeiro frame (2026-11-27). Entre dois PCs no hotspot falta ensaiar.

### O que dizer na defesa

- "O anfitrião anuncia a sala por multicast UDP, num grupo de classe D com TTL 1, de meio em meio segundo e por cada placa de rede. Quem procura entra no grupo e lê o IP do anfitrião no próprio datagrama, e ninguém escreve IPs."
- "Escolhemos multicast e não broadcast porque só o recebe quem entrou no grupo, como a P8 recomenda. O TCP não serve aqui, porque não tem multicast."

### Perguntas que o júri pode fazer

1. **Porque é que o `bind` não é ao grupo, como no slide?** Porque no Windows dá `WinError 10049`. Na porta sem endereço funciona, e a entrada no grupo faz o resto.
2. **Para que serve o TTL 1?** Para o anúncio não sair da rede local: o primeiro router deita-o fora (P8 p.10).
3. **Porque mandam por todas as placas?** Porque o sistema pode escolher uma placa virtual, onde o outro PC não está, e aí a sala ficava invisível sem erro.
4. **E se se perder um anúncio?** Vem outro meio segundo depois. A sala só sai ao fim de 5 s sem anúncios, mais do que os 3 s medidos no hotspot.
5. **Porque não usaram TCP para a descoberta?** O TCP liga dois PCs que já se conhecem; para ligar, já era preciso o IP. O multicast só existe em UDP (P8 p.11).

## Protocolo binário com `struct` (p.20)

### O conceito

A P8 p.20 dá regras para protocolos de jogo, e uma delas é usar protocolos binários, por eficiência: mensagens menores fragmentam-se menos. Numa mensagem de texto, o número 300.25 são 6 caracteres e tem de ser interpretado ao chegar; em binário é um `float32`, sempre 4 bytes, que se lê diretamente. O `struct` do Python passa números para bytes com um formato fixo:

```python
import struct

packet = struct.pack("!BI", 1, 812) + struct.pack("!ff", -1.0, 0.5)
assert len(packet) == 13
assert struct.unpack("!BIff", packet) == (1, 812, -1.0, 0.5)
```

`!` é a ordem de bytes da rede (big-endian), `B` um inteiro de 1 byte, `I` um de 4 e `f` um `float32`. É exatamente um `Move` (tipo 1, tick 812, eixos -1 e 0.5).

### Onde está no nosso código

- **Comandos**, de quem joga para o anfitrião: `Command.pack` e `unpack_command`, em `party/core/commands.py` ([explicação](codigo/party/core/commands.md)). Cabeçalho `!BI` (tipo, tick) e os campos de cada comando.
- **Estado**, do anfitrião para o outro PC: `State.pack` e `State.unpack`, em `party/core/state.py` ([explicação](codigo/party/core/state.md)), com o corpo do hóquei em `party/minigames/hockey/state.py` ([explicação](codigo/party/minigames/hockey/state.md)). Cabeçalho `!BIHBBB` (minijogo, tick, eventos, os dois pontos do marcador e o resultado) e o corpo `!4f4fB2f`.

```python
    BODY = struct.Struct("!4f4fB2f")  # puck x y vx vy, two paddles x y, power-up kind x y
```

### Porquê assim, e a alternativa

- **Tamanho fixo por tipo.** Cada comando e cada estado têm um tamanho que o tipo determina, por isso não há campo de comprimento, e uma mensagem com o tamanho errado rejeita-se logo.
- **Tudo é validado ao chegar.** Tipo desconhecido, dados cortados, eixos fora de [-1, 1], NaN ou infinito no estado, bits de evento que não existem, um resultado que não existe e o id de outro minijogo dão `ValueError`. Nada se ignora em silêncio. Os mesmos testes correm quando o anfitrião cria um comando ou um estado (tick fora dos 4 bytes, marcador fora de um byte).
- **Ordem de rede (`!`)**, como no protótipo. Os dois PCs são x86 e lê-se igual nos dois; o `!` é a convenção dos protocolos e não deixa o `struct` meter bytes de enchimento.
- **Alternativa: JSON.** Mais fácil de ler e de depurar, mas maior e mais lento a interpretar (ver os números). Ficou de fora.
- **Só o que o jogo tem.** O taco é redondo e não roda (ADR 0020), por isso o ângulo, sempre 0, saiu do estado na #14: 8 bytes a menos, e um campo a menos para alguém ler como se valesse alguma coisa. Mudar o formato subiu a versão do protocolo para 2, nas salas e no lobby ([`lobby.md`](codigo/party/net/lobby.md)), para um PC com o jogo antigo não entrar numa sala e ficar com o ecrã parado.
- **Alternativa: números em inteiros de 2 bytes** em vez de `float32`, com uma escala fixa (fora dos slides). Os 10 `float` do corpo poupavam até 20 bytes, mas tinha custos: a posição passava a andar aos passos da escala, era preciso escolher um máximo para a velocidade do disco e cortar o que passasse dele, e cada número precisava de código para escalar e validar nos dois sentidos. O datagrama já tem 80 bytes contra os 1500 do MTU, e nenhuma medição o pede. Ficou de fora.
- **Ainda não está:** mandar só as diferenças, a outra regra da p.20. No hóquei, o estado inteiro tem 51 bytes e não vale a pena; entra na Pinta, onde a grelha do chão é grande.

### Números

| Mensagem | Bytes de dados | Datagrama IP (+ UDP 8, p.12, + IP 20, p.6) |
|---|---|---|
| `Charge`, `Release`, `Neutral` | 5 | 33 |
| `Aim` | 9 | 37 |
| `Move` | 13 | 41 |
| `HockeyState` | 51 | 79 |
| O mesmo `HockeyState` em JSON compacto | 199 | 227 |

Os 51 e os 199 foram medidos a 2026-11-27 com o estado de exemplo dos testes (`tests/test_state.py`), o JSON feito com `json.dumps` e sem espaços. Antes dos power-ups (ADR 0018) eram 49 e 169; antes de o marcador e o resultado passarem para o cabeçalho (ADR 0021), 58 e 212; antes de o ângulo dos tacos sair (#14), 59 e 224. O JSON sai 3,9 vezes maior, e com números de mais casas decimais seria pior. Tudo fica muito abaixo do MTU de 1500 da Ethernet (p.7): nenhuma mensagem se fragmenta. A 60 estados por segundo (ADR 0027), com o byte do número da partida, o hóquei gasta cerca de 4,8 kB/s em datagramas IP, contas feitas a partir do tamanho e não medidas na rede. No hotspot (Wi-Fi, ADR 0007) cada pacote leva ainda o enquadramento 802.11, que estas contas não incluem.

### Perguntas que o júri pode fazer

1. **Porque binário e não texto?** A P8 p.20 recomenda-o: o mesmo estado do hóquei tem 51 bytes em binário e 199 em JSON, e o binário lê-se sem interpretar texto.
2. **Como é que quem recebe sabe o que chegou?** O primeiro byte: o tipo do comando, ou o minijogo do estado. O tipo dá o tamanho e o formato do resto.
3. **Alguma mensagem se fragmenta?** Não. A maior é o estado do hóquei, com um datagrama IP de 80 bytes, contando o byte do número da partida, e o MTU da Ethernet é 1500 (p.7).
4. **Porque `!` no formato?** É a ordem de bytes da rede (big-endian), a convenção dos protocolos, e não tem bytes de enchimento. O protótipo do M0 usa a mesma.
5. **E mandar só as diferenças (p.20)?** No hóquei o estado é pequeno e manda-se inteiro. As diferenças entram na Pinta, onde a grelha do chão não caberia inteira num pacote.

## Lobby por TCP (pp.11 e 14–17; Expanded pp.11, 15, 23–25, 28, 42 e 43)

### O conceito

Um **socket** é a ponta de uma ligação: o programa entrega-lhe dados, e o sistema manda-os pela rede (P8 p.14). Há dois tipos principais: o `SOCK_STREAM`, que é TCP, e o `SOCK_DGRAM`, que é UDP.

O TCP liga dois PCs, como uma chamada telefónica: primeiro liga-se, depois fala-se, e no fim desliga-se. Entrega tudo, sem duplicar e reenviando o que se perde (p.11). Entrega pela ordem, mas como um fluxo de bytes, sem marcar onde acaba cada mensagem (P8 Expanded p.11: «Ordered byte stream», «Boundaries: Application framing»). E a ligação passa por estados (p.15). Os dois lados fazem coisas diferentes:

- **O servidor** prende um socket a uma porta (`bind`), põe-no à escuta (`listen`) e vai buscar cada ligação que chega (`accept`). Depois lê até o outro lado fechar: um `recv` vazio é o fim (p.16, `if not data`). O exemplo da p.16 salta o `bind` e o `listen`; o da P8 Expanded p.24 tem-nos.
- **O cliente** liga-se ao servidor com `connect`, que fica parado até ser aceite (p.17).

O TCP serve quando cada mensagem tem de chegar, e pela ordem. O preço é que um segmento perdido segura os que vêm atrás até ser reenviado (*head-of-line blocking*). A P8 Expanded p.15 diz que isso se aceita quando a mensagem completa e ordenada pesa mais do que a frescura. É o caso do lobby: um «pronto» perdido deixava os dois à espera, e uns milissegundos a mais não se notam. Na partida é ao contrário, e os comandos vão por UDP (ADR 0026).

Há dois cuidados que o TCP pede:

- **O TCP entrega bytes, e não mensagens.** Um `recv` pode trazer meia mensagem, ou duas e um bocado. Numa sessão que fica aberta, quem recebe tem de saber onde acaba cada mensagem: é o *framing* explícito da P8 Expanded p.25, a cargo da aplicação, como a tabela da p.11 diz. No nosso protocolo, o primeiro byte é o tipo, e o tipo dá o tamanho:

```python
from party.net.lobby import MessageReader, Ready, Start, pack

reader = MessageReader()
stream = pack(Ready()) + pack(Start(7))       # 1 + 2 bytes seguidos, como o TCP os entrega
assert len(stream) == 3
assert reader.feed(stream[:2]) == [Ready()]   # o Ready inteiro e o primeiro byte do Start
assert reader.feed(stream[2:]) == [Start(7)]  # o resto do Start
```

- **O `connect` e o `recv` esperam**, e um frame tem 16,7 ms (P7 Expanded p.22). Quem espera tem de ser outro trabalhador, uma thread, que entrega o que chega ao loop por uma fila (Event Queue, P4 pp.34–35; [`p04_padroes.md`](p04_padroes.md)).

### Onde está no nosso código

- **As regras da conversa**, em `party/net/lobby.py` ([explicação](codigo/party/net/lobby.md)): as cinco mensagens (`Join`, `Welcome`, `Ready`, `Start`, `Leave`), o `MessageReader` que corta o fluxo, e os dois lados, `HostLobby` e `GuestLobby`. Não tem sockets, por isso testa-se sem rede.
- **A ligação**, em `party/net/link.py` ([explicação](codigo/party/net/link.md)): o `TcpLink`, com uma thread por ligação, e o `LobbyListener`, o socket do anfitrião que espera pelo convidado.

A thread lê até o outro lado fechar, como o servidor da p.16, só mete mensagens inteiras na fila, e nunca deixa a fila passar de 16:

```python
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

E o anfitrião é o árbitro: com os dois sins, escolhe o número da partida e manda o `Start`:

```python
    def _start_if_both(self) -> None:
        if self.local_ready and self.remote_ready:
            number = self._numbers.next()
            if self._send(Start(number)):
                self._begin(number)
```

- O convidado liga-se e manda o `Join`, com a marca `TPJL`, a versão e a porta onde recebe o estado. O anfitrião responde com o `Welcome`: o minijogo e a porta onde recebe os comandos.
- «Começar» e «Revanche» são o mesmo `Ready`. Com os dois, o anfitrião manda o `Start` com o número da partida, que vai à frente de cada datagrama dela (ADR 0026). Cada partida soma 1 ao número (`MatchNumbers`).
- O número também não se repete numa sala nova, seja quem for o anfitrião dela. Cada PC tem um contador que vive o jogo todo, e o convidado avança o seu a cada `Start` que recebe (`follow`). Depois de uma partida, os dois contadores concordam.
- Cada mensagem confere-se com o estado do lobby antes de mudar alguma coisa, como a P8 Expanded p.42 pede: um `Start` sem os dois sins, ou com o número da partida anterior, fecha a ligação.
- O lobby diz ao ecrã como acabou. Antes de os dois se conhecerem, é `FAILED`. Depois, é `OTHER_LEFT` se o outro avisou com um `Leave`, e `CONNECTION_LOST` se a ligação acabou sem aviso ou o outro partiu as regras. É para isso que serve o `Leave`.
- Antes de os dois se conhecerem, o outro lado tem 5 s para dizer quem é (`JOIN_TIMEOUT_NS`). Um programa que se ligue e fique calado não prende a sala. Depois, não há prazo: um jogador pode levar o tempo que quiser a dizer sim. É a política de timeout da P8 Expanded p.43, e vive no lobby, que recebe a duração de cada frame.
- A fila entre a thread e o loop tem teto, como a P8 Expanded p.28 pede («Bound receive and send queues»). Um PC com este jogo deixa no máximo 5 coisas entre dois frames; acima de 16 (`MAX_QUEUED`), a thread acaba a ligação.
- O anfitrião espera pelo convidado com um socket que não bloqueia, lido uma vez por frame, como as salas. Com o convidado na fila do `listen`, o `accept` não tem nada a esperar.
- **Os ecrãs e a sala** (passo 2 da #19): o anfitrião espera na sua sala, o convidado escolhe uma da lista e espera pela ligação, e os dois passam ao lobby, onde cada um diz que sim ([`screens.md`](codigo/party/screens.md)). A ligação e o lobby vivem num objeto só, a sala (`RoomSession`, em `party/net/session.py`), que os quatro ecrãs partilham ([`session.md`](codigo/party/net/session.md)).
- **A porta UDP abre com a sala**, em `party/net/datagrams.py` ([explicação](codigo/party/net/datagrams.md)), porque o `Join` e o `Welcome` levam o número dela. O sistema escolhe uma porta livre:

```python
        sock.bind((ANY_ADDRESS, ANY_PORT))
        self.port: int = sock.getsockname()[1]
```

- O `ANY_PORT` é 0: o `bind` à porta 0 pede ao sistema uma porta livre, e o `getsockname` diz qual. Assim, dois jogos no mesmo PC não disputam a mesma porta UDP. O UDP não tem ligação (p.11): para mandar para esta porta, o outro PC só precisa do IP, que já tem, e deste número, que o lobby lhe dá.
- **Ainda falta:** a partida em rede (passo 3 da #19), com os comandos e o estado a passar pela porta UDP, e a revanche em rede. O lobby para em «A partida vai começar…» (ADR 0030).

### Porquê assim, e a alternativa

- **A porta UDP só na partida**, que ficou de fora: o lobby tinha de mandar o número numa mensagem a mais, depois do `Start`, e a porta podia falhar já com a partida combinada. Aberta com a sala, um PC sem porta UDP descobre-o antes de alguém dizer que sim (ADR 0030).
- **UDP para o lobby**, que ficou de fora: cada mensagem do lobby tem de chegar, e o TCP já garante isso. Repetir e confirmar por UDP era refazer o TCP.
- **Um socket sem bloquear, lido uma vez por frame** (P8 Expanded p.28), que ficou de fora para a ligação: o loop tinha de acompanhar um `connect` a meio e juntar os bocados de cada mensagem entre frames. Com a thread, o socket fica na forma dos slides, e o loop só lê uma fila (ADR 0029).
- **Cada lado começar sozinho, com os dois sins**, que ficou de fora: os sins podiam cruzar-se, e cada lado tinha de chegar ao mesmo número. Com o anfitrião árbitro, há um só número (ADR 0029).
- **Mensagens em texto, separadas por `\n`**, como o `MOVE 1 0\n` da P8 Expanded p.25, que ficaram de fora: a p.20 manda usar protocolos binários, e com o tamanho no tipo não é preciso separador.
- **Um prazo no `recv` da thread**, que ficou de fora: no lobby, o prazo é Python puro e testa-se sem esperar 5 s. E a thread teria de saber em que fase está a conversa; assim, só lê bytes, e as regras ficam todas no lobby ([`link.md`](codigo/party/net/link.md)).

### Números

| Mensagem | Bytes |
|---|---|
| `Join`: tipo, marca, versão, porta UDP | 8 |
| `Welcome`: tipo, minijogo, porta UDP | 4 |
| `Start`: tipo, número da partida | 2 |
| `Ready`, `Leave`: só o tipo | 1 |

Medido no Windows 11, no loopback, a 2026-11-27: o `close` solta a thread parada no `recv` em 0,5 ms; um `connect` recusado leva 2,0 s; o socket do `accept` herda o modo sem bloquear de quem escuta, embora o Python diga que bloqueia; e, antes da correção, um envio com o `connect` a meio parava o jogo 5,0 s ([`link.md`](codigo/party/net/link.md)). Entre dois PCs, no hotspot, falta ensaiar.

### O que dizer na defesa

- "O lobby vai por TCP, porque cada mensagem tem de chegar e pela ordem, e uns milissegundos não pesam: é o caso em que a P8 Expanded p.15 aceita o fluxo fiável. A partida vai por UDP."
- "O TCP entrega bytes, não mensagens. O primeiro byte é o tipo, e o tipo dá o tamanho, por isso o `MessageReader` só entrega mensagens inteiras: é o *framing* da P8 Expanded p.25."
- "O `connect` e o `recv` bloqueiam, por isso cada ligação tem uma thread que mete o que chega numa fila com teto, e o loop tira-a uma vez por frame. O anfitrião é o árbitro: com os dois sins, manda o `Start` com o número da partida, e o convidado avança o seu contador para a sala seguinte não o repetir."
- "O prazo de 5 s é uma decisão de política, como diz a P8 Expanded p.43, e conta-se com o tempo dos frames. O frame em que o anfitrião aceita a ligação não conta: passou quase todo antes de ela existir. E um convidado que desiste antes do `accept` não fecha o jogo do anfitrião: a sala continua à escuta."

### Perguntas que o júri pode fazer

1. **Porque TCP no lobby e UDP na partida?** No lobby, cada mensagem tem de chegar, e um atraso não se nota. Na partida, um comando atrasado já não serve, e um segmento perdido seguraria os seguintes (P8 Expanded p.15; ADR 0026).
2. **Como sabe quem recebe onde acaba cada mensagem?** Pelo primeiro byte, que é o tipo, e o tipo dá o tamanho. O `MessageReader` guarda o resto até a mensagem chegar inteira.
3. **Porque uma thread por ligação?** Porque o `connect` e o `recv` ficam parados, e um frame tem 16,7 ms. A thread espera e mete o que chega numa `SimpleQueue`; o loop tira uma vez por frame.
4. **Quem decide quando começa a partida?** O anfitrião, que tem a autoridade (ADR 0026). O convidado só começa com o `Start` dele, e os dois ficam com o mesmo número.
5. **O que acontece se outro programa se ligar à porta?** A primeira mensagem tem de ser um `Join` com a marca e a versão certas. Se não for, a ligação fecha. Se ficar calado, ao fim de 5 s a ligação fecha. Nos dois casos, a sala volta a esperar por outro convidado.
6. **E se o outro PC desaparecer sem fechar a ligação?** Antes de os dois se conhecerem, o prazo de 5 s apanha-o. Depois, enquanto ninguém mandar nada, o lobby não dá por isso: não há prazo, porque à espera do sim o silêncio é normal (P8 Expanded p.43). É um limite conhecido.
7. **E se o outro lado mandar mensagens sem parar?** A fila nunca passa de 16. Um PC com este jogo deixa no máximo 5 entre dois frames; acima de 16, a thread acaba a ligação. É o «Bound receive and send queues» da P8 Expanded p.28.
8. **Se fechar a ligação já avisa o outro, para que serve o `Leave`?** O fim da ligação não diz porquê. Com o `Leave`, o ecrã sabe que o outro saiu de propósito (`OTHER_LEFT`); sem ele, foi a rede ou um erro (`CONNECTION_LOST`).
9. **Porque é que o TCP chega para o convidado exigir o `Ready` do anfitrião antes do `Start`?** Porque o anfitrião manda-os por essa ordem na mesma ligação, e o TCP entrega pela ordem (P8 Expanded p.11). Um `Start` sem o `Ready` antes quer dizer que do outro lado não está este jogo.
10. **E se o convidado desistir entre o seu `connect` e o `accept` do anfitrião?** O sistema já tinha feito a ligação, e o `accept` encontra-a cortada: o Windows dá `ConnectionResetError` e o Linux `ConnectionAbortedError`. O `accept` apanha os dois e devolve `None`, como sem ninguém, e a sala continua à escuta. Foi a revisão que o apanhou, e há um teste ([`link.md`](codigo/party/net/link.md)).

## Comandos por UDP, repetidos (pp.11 e 20)

### O conceito

A P8 p.11 compara os dois protocolos. O TCP é fiável: não duplica e reenvia o que se perde. O UDP não reenvia nada e é mais rápido. A p.20 dá a regra para jogos: "Use UDP whenever possible (faster)" e "Use TCP when reliability is required". Num jogo em tempo real, um comando que chega tarde já não serve, por isso os comandos do convidado vão por UDP (ADR 0026). O preço é tratar no nosso código o que o UDP não trata: pacotes perdidos, repetidos e fora de ordem. A troca de ordem não está no slide.

A solução é repetir e numerar. Cada datagrama leva os comandos do último segundo, e cada comando leva o seu tick. Quem recebe guarda o tick mais recente que já aceitou e só deixa entrar comandos mais novos:

```python
from party.core.commands import Charge, Release
from party.net.remote_commands import CommandSender, NetworkController

guest, host = CommandSender(match_number=1), NetworkController(match_number=1)
first = guest.datagram(1, [Charge(1)])
second = guest.datagram(2, [Release(2)])  # leva outra vez o Charge(1)
host.receive(second)
host.receive(first)                       # chega depois, fora de ordem
host.receive(second)                      # e repetido
assert host.poll(3, None) == [Charge(1), Release(2)]  # cada um uma vez, pela ordem
```

O anfitrião não lê o estado, por isso o exemplo passa `None` no lugar dele. O `1` é o número da partida, que os dois PCs combinam no lobby. Vai à frente de cada datagrama, e o anfitrião deita fora os de outra partida: na revanche, os ticks voltam ao 0, e um datagrama atrasado da partida anterior traz ticks altos.

### Onde está no nosso código

- **No convidado:** `CommandSender`, em `party/net/remote_commands.py` ([explicação](codigo/party/net/remote_commands.md)). Faz um datagrama por tick: o número da partida, o `Charge`, o `Release` e o `Neutral` do último segundo e o `Move` e o `Aim` atuais.
- **No anfitrião:** `NetworkController`, no mesmo ficheiro. É o controlador do jogador do outro PC. Deita fora os datagramas de outra partida e filtra os comandos pelo tick, no fim do `_take`:

```python
        floor = self._newest_tick  # fixed for the whole datagram: one tick can hold several commands
        for command in unpacked:
            if command.tick > floor:
                self._commands.append(command)
                self._newest_tick = max(self._newest_tick, command.tick)
```

- A marca de água (`_newest_tick`) é o tick mais recente que já entrou. Fica fixa durante o datagrama, porque um tick pode ter vários comandos, como um `Charge` e um `Release`.
- **Ainda falta:** o socket UDP já abre com a sala, no lobby (passo 2 da #19), e o número da porta vai no `Join` e no `Welcome`; falta a thread que recebe e quem manda um datagrama em cada tick, no passo 3.

### Porquê assim, e a alternativa

- **Alternativa: TCP**, na ligação do lobby. Garante a entrega, mas esperando: um segmento perdido segura todos os comandos que vêm atrás até ser reenviado. No hotspot, onde o p95 do RTT chegou aos 400 ms (ADR 0007), o taco do convidado parava. Ficou de fora; a decisão e as fontes estão no ADR 0026.
- **Alternativa: confirmar a receção**, e repetir só até o anfitrião dizer que recebeu. Poupa bytes, mas pedia um campo novo no estado, que é um contrato. A janela fixa de um segundo é mais simples, e os bytes a mais não pesam (ver os números).
- **Só o último `Move` e o último `Aim`:** o anfitrião aplica um datagrama inteiro no mesmo tick, por isso os valores antigos seriam logo substituídos.
- **O número da partida à frente de cada datagrama:** a marca de água só sobe, e na revanche os ticks voltam ao 0. Sem o número, um datagrama atrasado da partida anterior, com ticks altos, calava o convidado na partida nova. A alternativa era recusar os ticks muito à frente do anfitrião, mas isso assumia que os ticks dos dois PCs começam quase juntos.

### Números

| Datagrama | Bytes de dados | Datagrama IP (+ UDP 8, p.12, + IP 20, p.6) | A 60 por segundo |
|---|---|---|---|
| Só o `Move` (o hóquei) | 14 | 42 | 2,5 kB/s |
| `Move` e `Aim` | 23 | 51 | 3,1 kB/s |
| `Move`, `Aim`, `Charge` e `Release`, no segundo depois de um disparo | 33 | 61 | 3,7 kB/s |

Os bytes foram medidos a 2026-11-13 com o próprio código, pelo tamanho de cada datagrama, e incluem o byte do número da partida; os bytes por segundo são contas, não medidos na rede. No mesmo portátil, montar o datagrama de um tick custa 0,20 µs, e receber e filtrar um datagrama com um `Move` custa 1,0 µs (`timeit`, o melhor de 5 corridas de 200 000). Um tick tem 16,7 ms.

### O que dizer na defesa

"Os comandos do convidado vão por UDP, como a P8 p.20 manda para o tempo real. Cada datagrama repete os comandos do último segundo, e cada comando leva o seu tick: o anfitrião só aceita comandos mais novos do que o último que aceitou. Assim, um pacote perdido custa um tick, e um repetido ou atrasado não entra duas vezes."

### Perguntas que o júri pode fazer

1. **Porque UDP nos comandos, se o UDP perde pacotes?** Porque a p.20 manda usar UDP sempre que possível, e aqui é possível: a repetição em cada datagrama cobre as perdas, e um comando nunca espera por um reenvio.
2. **Como é que o anfitrião não aplica um comando duas vezes?** Pelo tick. Guarda o tick mais recente que já aceitou e recusa os comandos com um tick igual ou mais antigo.
3. **Quanto custa repetir tudo em cada datagrama?** Entre 42 e 61 bytes por datagrama IP, 2,5 a 3,7 kB/s. É da mesma ordem do estado do hóquei, que vai no outro sentido.
4. **Porque não TCP?** Porque um segmento perdido segura todos os comandos que vêm atrás até ser reenviado. Num jogo em tempo real, isso é o taco parado.
5. **E na revanche, quando os ticks voltam ao 0?** Cada datagrama traz à frente o número da partida, combinado no lobby, e o anfitrião deita fora os de outra partida. Assim, um datagrama atrasado da partida anterior não bloqueia a nova.

## Estado por UDP, desenhado com atraso (pp.11 e 20)

### O conceito

No outro sentido, o anfitrião manda ao convidado o estado de cada tick, também por UDP (p.20). Um estado perdido não se reenvia: o seguinte, 16,7 ms depois, diz tudo o que o jogo é. O problema é outro: se o convidado desenhar cada estado no instante em que chega, cada pacote perdido ou atrasado dá um solavanco.

A solução é desenhar um pouco atrasado, como um vídeo em direto que guarda uma reserva. O convidado desenha 3 ticks (50 ms) atrás do estado mais recente. Quando um estado se perde, o seguinte já lá está, e o desenho passa do anterior para o seguinte por cima do buraco:

```python
from dataclasses import replace

from party.minigames.hockey.simulation import HockeySimulation
from party.minigames.hockey.state import HockeyState
from party.net.remote_state import RemoteStates, StateSender

host, guest = StateSender(match_number=1), RemoteStates(HockeyState, match_number=1)
start = HockeySimulation().initial_state()
for tick in range(10):
    if tick not in (6, 7):  # dois estados perdem-se
        guest.receive(host.datagram(replace(start, tick=tick)))
    guest.advance()
previous, current, alpha = guest.frame(0.5)
assert (previous.tick, current.tick, alpha) == (5, 8, 0.5)  # desenha o 6,5, por cima do buraco
assert guest.holds == 0
```

O `replace` faz cópias do estado inicial com outro tick ([bases: Dataclasses](bases.md#dataclasses)). No tick 9, o convidado desenha o momento 6,5: o 6 e o 7 perderam-se, por isso desenha entre o 5 e o 8, a meio do caminho. A imagem nunca parou. A reserva e a interpolação entre estados recebidos não estão nos slides: vêm de G. Fiedler, "Snapshot Interpolation", e G. Gambetta, "Entity Interpolation" (ADR 0027).

### Onde está no nosso código

- **No anfitrião:** `StateSender`, em `party/net/remote_state.py` ([explicação](codigo/party/net/remote_state.md)). Cada datagrama é o número da partida e o estado em binário.
- **No convidado:** `RemoteStates`, no mesmo ficheiro. Guarda os estados por ordem de tick. O momento desenhado anda um tick por tick, no relógio do convidado; se não houver nada à frente, a imagem para no último estado, e nada se inventa. De 30 em 30 ticks com estado, confere a reserva:

```python
        if self._least > PLAYOUT_DELAY_TICKS:
            self._playout += self._least - PLAYOUT_DELAY_TICKS
            self.skips += 1
        elif self._most < PLAYOUT_DELAY_TICKS:
            self._waits_left = PLAYOUT_DELAY_TICKS - self._most
            self.waits += 1
```

- `_least` e `_most` são a menor e a maior distância a que os estados chegaram à frente do momento desenhado, nesses 30 ticks. Todas acima dos 3 ticks: a rede ficou mais rápida, ou o relógio do convidado mais lento, e o desenho salta o que sobra, `_least − 3` ticks. Todas abaixo: o contrário, e o desenho espera o que falta, `3 − _most` ticks. Misturadas, não faz nada: um estado atrasado sozinho não mexe na reserva.
- Se um dos PCs parar (alt-tab, janela arrastada, pausa), o convidado recomeça 3 ticks atrás do estado mais recente e não toca os sons dos estados velhos. Depois fica parado até chegar um estado mais novo: um frame lento corre os ticks em atraso seguidos, e só o primeiro traz estados, por isso andar nos outros levava o desenho para lá deles.
- Quando é o anfitrião que para, há uma zona morta. Se a janela dele ficou presa, volta com uma rajada dos ticks em atraso, até 15: parado 3 a 16 ticks, a imagem do convidado para e segue logo que ele volta; parado 17 a 21, a rajada não chega, os estados seguintes chegam todos tarde, e a imagem fica parada mais 0,50 a 1,05 s, até a verificação esperar. Depois de uma pausa não há rajada, porque o loop não corre o tempo em pausa, e o mesmo vale para uma rede que fica de repente mais lenta: 3 a 21 ticks sem estados deixam a imagem parada mais 0,50 a 1,28 s. A partir de 22, nos dois casos, o convidado recomeça. Ficou assim, e o ensaio da #23 diz se faz falta mais.
- A reserva é de 3 ticks ou mais. Se o estado a seguir a um recomeço se atrasar, o desenho fica parado esse tempo e a reserva fica maior. Numa rede perfeita, a verificação baixa-a em quase 1 s. Numa rede com jitter, não a baixa, porque nunca vê meio segundo de estados todos adiantados. Custa 16,7 ms por tick a mais no desenho, e protege de mais perdas.
- O `frame` entrega ao desenho dois estados e onde desenhar entre eles, como o loop no jogo local (Double Buffer, P4 p.23). O desenho do hóquei não muda para jogar em rede.
- **Ainda falta:** a thread que recebe, que entra com a partida em rede (passo 3 da #19; o socket UDP já abre com a sala), e o loop do convidado que chama o `advance` e o `frame` (#23).

### Porquê assim, e a alternativa

- **Alternativa: interpolar só entre os dois últimos estados**, como no jogo local. A 60 por segundo, o taco do convidado aparece mais cedo, 50 a 84 ms depois da tecla em vez de 84 a 117, mas cada estado perdido ou atrasado dá um solavanco. Ficou de fora. O código faz esta opção com `PLAYOUT_DELAY_TICKS = 1`, e o ensaio da #23 pode comparar as duas.
- **Alternativa: a mesma reserva, a 30 estados por segundo**, como o ADR 0026 contava. Gasta metade dos bytes, mas os 3 intervalos de reserva passam a 100 ms. Como o convidado não prevê o próprio movimento (ADR 0026), esse atraso sente-se no taco: 150 a 184 ms entre a tecla e o ecrã, contra 84 a 117 ms. Ficou de fora (ADR 0027).
- **Alternativa: correr ao dobro para recuperar**, quando o desenho fica para trás. Foi a primeira versão. Depois de um frame lento, o loop corre vários ticks seguidos, e essa rajada parecia atraso da rede: o desenho corria quando não devia, e a reserva ia encolhendo. Trocou-se pelo acerto por janelas, que mede a distância a que os estados chegam.
- **Alternativa: extrapolar** quando falta um estado, e continuar o movimento. Fiedler mostra que falha quando há colisões: o disco atravessava a parede e voltava para trás.
- **Alternativa: TCP.** Um segmento perdido segura os que vêm atrás até ser reenviado, e a imagem parava à espera de um estado que já não interessa.
- **O número da partida à frente, e não dentro do `State`:** é da rede, não do jogo. Dentro do `State`, o contrato mudava e o minijogo teria de o receber só para o pôr em cada tick.

### Números

| Lado | O quê | Valor |
|---|---|---|
| Os dois | Datagrama do estado do hóquei: número da partida e estado | 52 bytes de dados, 80 no datagrama IP |
| Os dois | A 60 estados por segundo | 4,8 kB/s |
| Anfitrião | Montar o datagrama de um tick | 0,3 µs |
| Convidado | Receber, guardar e escolher o que desenhar, por tick | 3,7 a 3,9 µs |
| Convidado | Só o `frame`, por frame | 0,1 µs |
| Convidado | O primeiro `advance` depois de 60 s de pausa | 0,2 ms; 11,4 ms se lesse a fila toda |

Os bytes foram medidos com o próprio código a 2026-11-27, com o estado de 51 bytes, já sem o ângulo dos tacos (#14). Com o estado de 59 bytes eram 60, e a 2026-11-13, antes dos power-ups e do cabeçalho do ADR 0021, 50; os bytes por segundo são contas, não medidos na rede. Os tempos mediram-se a 2026-11-13, ainda com o estado antigo, no mesmo portátil (`timeit`, o melhor de 5 corridas de 200 000); o do convidado varia entre as medições feitas, e a de 2026-11-14, depois das correções, deu 3,9 µs. O `advance` depois de 60 s de pausa mediu-se a 2026-11-14, com 3600 datagramas na fila (o melhor de 5). Um tick tem 16,7 ms.

O atraso do taco do convidado são contas com as medianas do RTT do hotspot (8,7 a 41,8 ms, ADR 0007): meio tick de espera, em média, em três sítios (o convidado a ler a tecla, o anfitrião a aplicar o comando e o convidado a receber o estado, 3 × 8 ms), o RTT, a espera do envio do estado (nenhuma a 60 por segundo; 17 ms a 30) e a reserva (50 ms). Dá 84 a 117 ms, sem a folga para o jitter e sem contar o próprio ecrã. O ensaio da #23 vai medi-lo a sério.

### O que dizer na defesa

"O anfitrião manda o estado de cada tick por UDP. O convidado desenha 3 ticks atrás do mais recente, como um vídeo em direto com reserva. Assim, perder dois estados seguidos não se nota: o desenho passa do anterior para o seguinte por cima do buraco. Se a reserva acabar, a imagem para, e nunca se inventa onde o disco está. De meio em meio segundo, o convidado acerta a reserva pela distância a que os estados chegam. O estado vai a 60 por segundo e não a 30, porque o convidado não prevê o próprio taco, e a reserva custa-lhe metade do atraso."

### Perguntas que o júri pode fazer

1. **Porque é que o estado não se repete, como os comandos?** Porque cada estado substitui o anterior por inteiro. Um comando de um só toque tem de contar uma vez; um estado velho já não interessa.
2. **Porque 3 ticks de atraso?** Para aguentar dois estados perdidos seguidos, como recomenda Fiedler. Cada tick a mais custa 16,7 ms no taco do convidado.
3. **O que acontece se a reserva acabar?** A imagem para no último estado, e o contador `holds` sobe. O momento desenhado continua a andar: quando os estados voltam, os que chegaram tarde vão fora, e a imagem segue logo no sítio certo. O ensaio da #23 vai contar quantas vezes isto acontece no hotspot.
4. **Porque não extrapolar?** Quem extrapola não conhece as colisões: o disco atravessava a parede e voltava para trás quando chegasse o estado verdadeiro.
5. **Os relógios dos dois PCs não se desalinham?** Desalinham, devagar, e a rede também muda de ritmo. O convidado não lê o relógio do anfitrião: de meio em meio segundo, vê a distância a que os estados chegaram e salta ou espera o que for preciso para voltar aos 3 ticks.
6. **E se um dos PCs parar?** Se for o convidado, os estados acumulam-se e o mais recente fica muito à frente; se for o anfitrião, os estados voltam muito atrasados. Nos dois casos o convidado recomeça 3 ticks atrás do mais recente e fica parado até chegar um mais novo, e os eventos dos estados velhos não se tocam, porque um som atrasado é pior do que nenhum. Se o anfitrião parar 17 a 21 ticks e voltar com uma rajada, ou 3 a 21 ticks e voltar sem ela, depois de uma pausa, não recomeça: a imagem fica parada mais 0,50 a 1,05 s com rajada, e até 1,28 s sem ela, até a verificação esperar. É a zona morta, e o ensaio da #23 diz se pede mais.
7. **Isto está nos slides?** O UDP e o protocolo binário estão (pp.11 e 20). A reserva e a interpolação dos estados recebidos não: vêm de Fiedler e de Gambetta, citados no ADR 0027. O acerto da reserva e os recomeços são nossos. A previsão no cliente, que esconderia o atraso do taco, também não entra, e a p.21 só lista os "predictive state updates" entre os temas de investigação.
