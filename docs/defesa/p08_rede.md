# P8 Rede, no nosso código

**Em resumo:** este ficheiro explica como os dois PCs se encontram e jogam juntos pela rede. Um PC anuncia a sala, e o outro encontra-a sem ninguém escrever endereços. Depois trocam os pedidos dos jogadores e o estado do jogo: uns por um canal que garante a entrega, outros por um canal mais rápido que pode perder mensagens. Para cada passo, o ficheiro mostra o código, os tamanhos e os tempos medidos e as alternativas que ficaram de fora.

A matéria da P8 tal como está no party game. A descoberta, o TCP e o UDP medidos no M0 estão no protótipo (`prototypes/network/README.md`) e no ADR 0007; a rede do jogo entra no M2. Por agora há as salas anunciadas por multicast (#18), o lobby por TCP, com os ecrãs até ao início da partida (#19), o formato binário das mensagens, das interfaces do M1, e, do M2, a repetição dos comandos do convidado, o estado desenhado com atraso e a partida em rede, que os põe a circular pela porta UDP da sala (passo 3a da #19; o ecrã vem no 3b).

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

**Problema:** um PC com várias placas de rede (WSL, VPN) pode mandar o anúncio por uma placa onde o outro PC não está; o anfitrião anuncia por cada placa, e uma placa em baixo não impede as outras.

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

**Problema:** no Windows o `bind` ao endereço do grupo dá erro, e dois jogos no mesmo PC não podiam ouvir a mesma porta; o `bind` é só à porta, e o socket aceita que outro a partilhe.

```python
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # two games on one PC can both listen
        sock.bind(("", PORT))
        group = socket.inet_aton(GROUP)
```

**Problema:** ouvir a porta não chega para receber multicast: o PC tem de entrar no grupo, em cada placa, para o sistema lhe entregar os anúncios.

```python
                sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, group + interface)
```

- O grupo é o 239.255.42.99, porta 50000, com TTL 1: o anúncio fica na rede local e não passa do primeiro router. O 239.255.0.0/16 é o âmbito local do IPv4 (RFC 2365, https://www.rfc-editor.org/rfc/rfc2365), que não vem dos slides.
- O anúncio são 6 bytes em `struct`: a marca `TPJR`, a versão e o minijogo. O IP do anfitrião não vai no anúncio: vem no próprio datagrama, de onde ele chegou.
- **O `bind` é na porta, sem endereço.** A P8 p.18 faz `bind` ao endereço do grupo, mas no Windows isso dá `WinError 10049`. Na porta sem endereço funciona nos dois sistemas.
- **Por cada placa** (`IP_MULTICAST_IF` e a entrada no grupo com o IP da placa): um PC com placas virtuais (WSL, Hyper-V, VPN) pode mandar o multicast por uma delas, onde o outro PC não está. Isto também não vem dos slides; o protótipo do M0 resolvia-o com uma opção na linha de comandos, que o jogo não tem.
- Os sockets não bloqueiam e leem-se uma vez por frame, no ecrã da sala, sem thread. Abrem-se no `enter` do ecrã e fecham-se no `exit` ([`rooms.md`](codigo/party/screens/rooms.md)).
- A lista de salas é Python puro: uma sala calada há 5 s sai, e a ordem não salta ([`rooms.md`](codigo/party/net/rooms.md)).

### Porquê assim, e a alternativa

- **Broadcast**, que ficou de fora: todos os PCs da rede leem cada anúncio para o deitar fora, e a P8 manda usar multicast. A decisão está no ADR 0028.
- **Só a placa que o sistema escolhe**, que ficou de fora: num PC com uma placa virtual, a sala ficava invisível sem erro nenhum.
- **Uma thread à espera no `recvfrom`**, que ficou de fora: precisava de uma fila entre as duas threads. Num ecrã de menu, ler uma vez por frame chega. A thread entra com o TCP do lobby (#19), onde o `recv` espera. A porta UDP da partida também se lê assim, uma vez por frame, sem thread (ADR 0031).

### Números

- O anúncio: 6 bytes, a cada 0,5 s, por placa.
- O prazo: uma sala sai ao fim de 5 s calada. No ensaio do M0 no hotspot, a descoberta mais lenta levou 3 s (ADR 0007); com 5 s, uma sala não pisca. O plano dizia 2 s.
- Num PC, com sockets verdadeiros, a procura encontrou o anfitrião no primeiro frame (2026-11-27). Entre dois PCs no hotspot, no ensaio de 7 dez, a sala apareceu sem ninguém escrever IPs (#23); o tempo da descoberta ficou no registo do PC 2.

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

**Problema:** números escritos como texto gastam mais bytes e têm de ser interpretados ao chegar; o `struct` põe-nos em bytes de tamanho fixo, que se leem diretamente.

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

**Problema:** os dois PCs têm de ler o corpo do estado do hóquei pela mesma ordem e com o mesmo tamanho; o formato fixa quantos números há e como se escrevem.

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

**Problema:** o TCP entrega bytes seguidos, sem marcar onde acaba cada mensagem, e um `recv` pode trazer meia mensagem; o `MessageReader` junta os bocados e só entrega mensagens inteiras.

```python
from party.net.lobby import MessageReader, Ready, Start, pack

reader = MessageReader()
stream = pack(Ready()) + pack(Start(7))       # 1 + 6 bytes seguidos, como o TCP os entrega
assert len(stream) == 7
assert reader.feed(stream[:2]) == [Ready()]   # o Ready inteiro e o primeiro byte do Start
assert reader.feed(stream[2:]) == [Start(7)]  # o resto do Start
```

- **O `connect` e o `recv` esperam**, e um frame tem 16,7 ms (P7 Expanded p.22). Quem espera tem de ser outro trabalhador, uma thread, que entrega o que chega ao loop por uma fila (Event Queue, P4 pp.34–35; [`p04_padroes.md`](p04_padroes.md)).

### Onde está no nosso código

- **As regras da conversa**, em `party/net/lobby.py` ([explicação](codigo/party/net/lobby.md)): as seis mensagens (`Join`, `Welcome`, `Ready`, `Start`, `Leave`, `Throw`), o `MessageReader` que corta o fluxo, e os dois lados, `HostLobby` e `GuestLobby`. Não tem sockets, por isso testa-se sem rede.
- **A ligação**, em `party/net/link.py` ([explicação](codigo/party/net/link.md)): o `TcpLink`, com uma thread por ligação, e o `LobbyListener`, o socket do anfitrião que espera pelo convidado.

A thread lê até o outro lado fechar, como o servidor da p.16, só mete mensagens inteiras na fila, e nunca deixa a fila passar de 16:

**Problema:** o `recv` fica parado até chegarem bytes, e o loop do jogo não pode esperar; uma thread lê o socket e mete só mensagens inteiras numa fila com teto.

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

E o anfitrião é o árbitro:

**Problema:** se cada lado começasse sozinho quando os dois dizem sim, os sins podiam cruzar-se e os PCs ficavam com números de partida diferentes; o anfitrião é o árbitro, escolhe o número e a semente e manda o `Start`.

```python
    def _start_if_both(self) -> None:
        if self.local_ready and self.remote_ready:
            number, seed = self._numbers.next(), self._draw_seed()
            if self._send(Start(number, seed)):
                self.throws.clear()  # nothing of the match before carries into this one
                self._begin(number, seed)
```

- O convidado liga-se e manda o `Join`, com a marca `TPJL`, a versão e a porta onde recebe o estado. O anfitrião responde com o `Welcome`: o minijogo e a porta onde recebe os comandos.
- «Começar» e «Revanche» são o mesmo `Ready`. Com os dois, o anfitrião manda o `Start` com o número da partida, que vai à frente de cada datagrama dela (ADR 0026). Cada partida soma 1 ao número (`MatchNumbers`). O `Start` leva também a semente da partida, sorteada pelo anfitrião e nunca 0: a Pinta faz a arena a partir dela, por isso só a semente viaja, uma vez, e nunca a arena (ADR 0046 e ADR 0048). Antes de começar, o anfitrião esvazia os lançamentos da petanca que tenham ficado da partida anterior.
- O número também não se repete numa sala nova, seja quem for o anfitrião dela. Cada PC tem um contador que vive o jogo todo, e o convidado avança o seu a cada `Start` que recebe (`follow`). Depois de uma partida, os dois contadores concordam.
- Cada mensagem confere-se com o estado do lobby antes de mudar alguma coisa, como a P8 Expanded p.42 pede: um `Start` sem os dois sins, ou com o número da partida anterior, fecha a ligação.
- O lobby diz ao ecrã como acabou. Antes de os dois se conhecerem, é `FAILED`. Depois, é `OTHER_LEFT` se o outro avisou com um `Leave`, e `CONNECTION_LOST` se a ligação acabou sem aviso ou o outro partiu as regras. É para isso que serve o `Leave`.
- Antes de os dois se conhecerem, o outro lado tem 5 s para dizer quem é (`JOIN_TIMEOUT_NS`). Um programa que se ligue e fique calado não prende a sala. Depois, não há prazo: um jogador pode levar o tempo que quiser a dizer sim. É a política de timeout da P8 Expanded p.43, e vive no lobby, que recebe a duração de cada frame.
- A fila entre a thread e o loop tem teto, como a P8 Expanded p.28 pede («Bound receive and send queues»). Um PC com este jogo deixa no máximo 5 coisas entre dois frames; acima de 16 (`MAX_QUEUED`), a thread acaba a ligação.
- O anfitrião espera pelo convidado com um socket que não bloqueia, lido uma vez por frame, como as salas. Com o convidado na fila do `listen`, o `accept` não tem nada a esperar.
- **Os ecrãs e a sala** (passo 2 da #19): o anfitrião espera na sua sala, o convidado escolhe uma da lista e espera pela ligação, e os dois passam ao lobby, onde cada um diz que sim ([`rooms.md`](codigo/party/screens/rooms.md)). A ligação e o lobby vivem num objeto só, a sala (`RoomSession`, em `party/net/session.py`), que os quatro ecrãs partilham ([`session.md`](codigo/party/net/session.md)).
- **A porta UDP abre com a sala**, em `party/net/datagrams.py` ([explicação](codigo/party/net/datagrams.md)), porque o `Join` e o `Welcome` levam o número dela. O sistema escolhe uma porta livre:

**Problema:** dois jogos no mesmo PC não podem disputar a mesma porta UDP, e o outro PC tem de saber qual é; pede-se uma porta livre ao sistema e lê-se qual foi.

```python
        sock.bind((ip, ANY_PORT))
        self.port: int = sock.getsockname()[1]
```

- O `ip` é, por omissão, `ANY_ADDRESS` (todas as placas). O anfitrião liga a sua porta ao IP que o convidado marcou, para os datagramas saírem do IP de onde o convidado os espera, mesmo num PC com duas placas na mesma rede.
- O `ANY_PORT` é 0: o `bind` à porta 0 pede ao sistema uma porta livre, e o `getsockname` diz qual. Assim, dois jogos no mesmo PC não disputam a mesma porta UDP. O UDP não tem ligação (p.11): para mandar para esta porta, o outro PC só precisa do IP, que já tem, e deste número, que o lobby lhe dá.
- **Do lobby à partida:** quando o anfitrião tem os dois sins, o lobby passa à partida, que manda os comandos e o estado pela porta UDP (secção "Partida em rede", abaixo). No fim, a revanche volta a pedir os dois sins pelo mesmo lobby TCP, sem sair do ecrã de fim (ADR 0032; [`room_match.md`](codigo/party/screens/room_match.md)).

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
| `Start`: tipo, número da partida, semente | 6 |
| `Throw`: tipo, número da partida, pontaria, carga | 10 |
| `Ready`, `Leave`: só o tipo | 1 |

Medido no Windows 11, no loopback, a 2026-11-27: o `close` solta a thread parada no `recv` em 0,5 ms; um `connect` recusado leva 2,0 s; o socket do `accept` herda o modo sem bloquear de quem escuta, embora o Python diga que bloqueia; e, antes da correção, um envio com o `connect` a meio parava o jogo 5,0 s ([`link.md`](codigo/party/net/link.md)). Entre dois PCs, no hotspot, a ligação funcionou no ensaio de 7 dez (#23).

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

**Problema:** o UDP perde, repete e troca a ordem dos pacotes; repetir os comandos e numerá-los pelo tick faz com que cada um conte uma vez, pela ordem.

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

**Problema:** o mesmo comando chega em vários datagramas e não pode ser aplicado duas vezes; o anfitrião só deixa entrar comandos com um tick mais novo do que o último aceite.

```python
        floor = self._newest_tick  # fixed for the whole datagram: one tick can hold several commands
        for command in unpacked:
            if command.tick > floor:
                self._commands.append(command)
                self._newest_tick = max(self._newest_tick, command.tick)
```

- A marca de água (`_newest_tick`) é o tick mais recente que já entrou. Fica fixa durante o datagrama, porque um tick pode ter vários comandos, como um `Charge` e um `Release`.
- **Quem manda e quem recebe:** o `GuestMatch` manda um datagrama em cada tick, e o `HostMatch` lê a porta da sala uma vez por frame e passa cada datagrama ao `NetworkController` (secção "Partida em rede", abaixo).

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

**Problema:** um estado perdido ou atrasado dava um solavanco se o convidado desenhasse cada estado quando chega; o convidado desenha uns ticks atrás e passa por cima do buraco.

```python
from dataclasses import replace

from party.minigames.hockey.simulation import HockeySimulation
from party.minigames.hockey.state import HockeyState
from party.net.remote_state import RemoteStates, StateSender

host, guest = StateSender(match_number=1), RemoteStates(HockeyState, match_number=1)
start = HockeySimulation().initial_state()
for tick in range(10):  # cada volta é um frame com um tick
    if tick not in (6, 7):  # dois estados perdem-se
        guest.receive(host.datagram(replace(start, tick=tick)))
    guest.begin_frame()
    guest.advance()
previous, current, alpha = guest.frame(0.5)
assert (previous.tick, current.tick, alpha) == (5, 8, 0.5)  # desenha o 6,5, por cima do buraco
assert guest.holds == 0
```

O `replace` faz cópias do estado inicial com outro tick ([bases: Dataclasses](bases.md#dataclasses)). No tick 9, o convidado desenha o momento 6,5: o 6 e o 7 perderam-se, por isso desenha entre o 5 e o 8, a meio do caminho. A imagem nunca parou. A reserva e a interpolação entre estados recebidos não estão nos slides: vêm de G. Fiedler, "Snapshot Interpolation", e G. Gambetta, "Entity Interpolation" (ADR 0027).

### Onde está no nosso código

- **No anfitrião:** `StateSender`, em `party/net/remote_state.py` ([explicação](codigo/party/net/remote_state.md)). Cada datagrama é o número da partida e o estado em binário.
- **No convidado:** `RemoteStates`, no mesmo ficheiro. Guarda os estados por ordem de tick. O momento desenhado anda um tick por tick, no relógio do convidado; se não houver nada à frente, a imagem para no último estado, e nada se inventa. De 30 em 30 ticks com estado, confere a reserva:

**Problema:** a rede e os relógios dos dois PCs mudam com o tempo, e o desenho afastava-se dos 3 ticks de reserva, para mais ou para menos; de 30 em 30 ticks com estado, o convidado vê a que distância chegam os estados e salta à frente ou espera o que falta.

```python
        if self._least > PLAYOUT_DELAY_TICKS:
            self._playout += self._least - PLAYOUT_DELAY_TICKS
            self.skips += 1
        elif self._most < PLAYOUT_DELAY_TICKS:
            self._waits_left = PLAYOUT_DELAY_TICKS - self._most
            self.waits += 1
```

- `_least` e `_most` são a menor e a maior distância a que os estados chegaram à frente do momento desenhado, nesses 30 ticks. Todas acima dos 3 ticks: a rede ficou mais rápida, ou o relógio do convidado mais lento, e o desenho salta o que sobra, `_least − 3` ticks. Todas abaixo: o contrário, e o desenho espera o que falta, `3 − _most` ticks. Misturadas, não faz nada: um estado atrasado sozinho não mexe na reserva.
- Se um dos PCs parar (alt-tab, janela arrastada), o convidado recomeça 3 ticks atrás do estado mais recente e não toca os sons dos estados velhos. Depois fica parado no resto desse frame: um frame lento corre os ticks em atraso seguidos, e só o primeiro traz estados, por isso andar nos outros levava o desenho para lá deles. O `GuestMatch` diz ao buffer onde começa cada frame (`begin_frame`), e no frame seguinte o desenho anda, chegue ou não um estado novo.
- Quando é o anfitrião que para, há uma zona morta. Se a janela dele ficou presa, volta com uma rajada dos ticks em atraso, até 15: parado 3 a 16 ticks, a imagem do convidado para e segue logo que ele volta; parado 17 a 21, a rajada não chega, os estados seguintes chegam todos tarde, e a imagem fica parada mais 0,50 a 1,05 s, até a verificação esperar. Sem rajada, como numa rede que fica de repente mais lenta, 3 a 21 ticks sem estados deixam a imagem parada mais 0,50 a 1,28 s. Em rede não há pausa (ADR 0031), por isso um anfitrião parado volta sempre com a rajada. A partir de 22, nos dois casos, o convidado recomeça. Ficou assim. O roteiro do ensaio de 7 dez tinha um passo para o anfitrião parado (o 4.2), mas do passo 4 em diante não ficou registo no PC 1, e na #23 não há registo deste passo.
- A reserva fica nos 3 ticks, mesmo que o estado a seguir a um recomeço se atrase. Com 1 ou 2 ticks de atraso, a reserva absorve-o. Com 3 ou mais, esse estado conta como atrasado, e o desenho passa por cima dele, como por um perdido. Se os seguintes também vierem 3 ou mais ticks mais tarde, porque a rede ficou mais lenta logo a seguir ao recomeço, é a zona morta da rede mais lenta: a imagem fica parada cerca de 0,55 s (3 ticks) a 1,15 s (21 ticks), com o buraco sem estados, até a verificação esperar (medido num teste). Contados como no ponto de cima, depois de voltarem a chegar estados, são 0,55 a 0,85 s. Ficou assim, e estas paragens ficaram para o ensaio da #23 contar, no primeiro segundo de cada partida. No ensaio de 7 dez leram-se no PC 2, e os números ficaram no registo dele, ainda por juntar à #23. Quando o desenho esperava por um estado mais novo, a reserva subia, e numa rede com jitter ficava assim a partida toda: em 53 de 120 corridas da rede má dos testes, 4 a 6 ticks, até 50 ms a mais no taco ([explicação](codigo/party/net/remote_state.md), no `_start_over`).
- O `frame` entrega ao desenho dois estados e onde desenhar entre eles, como o loop no jogo local (Double Buffer, P4 p.23). O desenho do hóquei não muda para jogar em rede.
- **Quem manda e quem recebe:** o `HostMatch` manda um estado por tick; o `GuestMatch` lê a porta uma vez por frame, chama o `begin_frame` antes dos ticks, o `advance` em cada tick e o `frame` no fim do frame (secção "Partida em rede", abaixo). No ensaio de 7 dez, entre dois PCs, as partidas jogaram-se sem paragens à vista; os contadores ficaram no registo do PC 2 (#23).

### Porquê assim, e a alternativa

- **Alternativa: interpolar só entre os dois últimos estados**, como no jogo local. A 60 por segundo, o taco do convidado aparece mais cedo, 50 a 84 ms depois da tecla em vez de 84 a 117, mas cada estado perdido ou atrasado dá um solavanco. Ficou de fora. O código faz esta opção com `PLAYOUT_DELAY_TICKS = 1`. O ensaio de 7 dez não comparou as duas: não estava no roteiro da #23.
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
| Convidado | O primeiro `advance` com 3600 datagramas na fila | 0,2 ms; 11,4 ms se lesse a fila toda |

Os bytes foram medidos com o próprio código a 2026-11-27, com o estado de 51 bytes, já sem o ângulo dos tacos (#14). Com o estado de 59 bytes eram 60, e a 2026-11-13, antes dos power-ups e do cabeçalho do ADR 0021, 50; os bytes por segundo são contas, não medidos na rede. Os tempos mediram-se a 2026-11-13, ainda com o estado antigo, no mesmo portátil (`timeit`, o melhor de 5 corridas de 200 000); o do convidado varia entre as medições feitas, e a de 2026-11-14, depois das correções, deu 3,9 µs. O `advance` com 3600 datagramas na fila mediu-se a 2026-11-14 (o melhor de 5): eram os de 60 s de pausa, quando ainda se previa pausa em rede. Um tick tem 16,7 ms.

O atraso do taco do convidado são contas com as medianas do RTT do hotspot (8,7 a 41,8 ms, ADR 0007): meio tick de espera, em média, em três sítios (o convidado a ler a tecla, o anfitrião a aplicar o comando e o convidado a receber o estado, 3 × 8 ms), o RTT, a espera do envio do estado (nenhuma a 60 por segundo; 17 ms a 30) e a reserva (50 ms). Dá 84 a 117 ms, sem a folga para o jitter e sem contar o próprio ecrã. No ensaio de 7 dez não se mediu ponto a ponto; o RTT desse dia ficou no registo do PC 2 (#23).

### O que dizer na defesa

"O anfitrião manda o estado de cada tick por UDP. O convidado desenha 3 ticks atrás do mais recente, como um vídeo em direto com reserva. Assim, perder dois estados seguidos não se nota: o desenho passa do anterior para o seguinte por cima do buraco. Se a reserva acabar, a imagem para, e nunca se inventa onde o disco está. De meio em meio segundo, o convidado acerta a reserva pela distância a que os estados chegam. O estado vai a 60 por segundo e não a 30, porque o convidado não prevê o próprio taco, e a reserva custa-lhe metade do atraso."

### Perguntas que o júri pode fazer

1. **Porque é que o estado não se repete, como os comandos?** Porque cada estado substitui o anterior por inteiro. Um comando de um só toque tem de contar uma vez; um estado velho já não interessa.
2. **Porque 3 ticks de atraso?** Para aguentar dois estados perdidos seguidos, como recomenda Fiedler. Cada tick a mais custa 16,7 ms no taco do convidado.
3. **O que acontece se a reserva acabar?** A imagem para no último estado, e o contador `holds` sobe. O momento desenhado continua a andar: quando os estados voltam, os que chegaram tarde vão fora, e a imagem segue logo no sítio certo. No ensaio de 7 dez, no hotspot, a imagem não parou à vista; a contagem dos `holds` ficou no registo do PC 2 (#23).
4. **Porque não extrapolar?** Quem extrapola não conhece as colisões: o disco atravessava a parede e voltava para trás quando chegasse o estado verdadeiro.
5. **Os relógios dos dois PCs não se desalinham?** Desalinham, devagar, e a rede também muda de ritmo. O convidado não lê o relógio do anfitrião: de meio em meio segundo, vê a distância a que os estados chegaram e salta ou espera o que for preciso para voltar aos 3 ticks.
6. **E se um dos PCs parar?** Se for o convidado, os estados acumulam-se e o mais recente fica muito à frente; se for o anfitrião, os estados voltam muito atrasados. Nos dois casos o convidado recomeça 3 ticks atrás do mais recente e fica parado no resto desse frame, e os eventos dos estados velhos não se tocam, porque um som atrasado é pior do que nenhum. Se o anfitrião parar 17 a 21 ticks e voltar com uma rajada, ou se a rede atrasar os estados 3 a 21 ticks, sem rajada, não recomeça: a imagem fica parada mais 0,50 a 1,05 s com rajada, e até 1,28 s sem ela, até a verificação esperar. É a zona morta. O ensaio de 7 dez tinha um passo para o anfitrião parado (o 4.2), mas do passo 4 em diante não ficou registo no PC 1, e na #23 não há registo deste passo.
7. **Isto está nos slides?** O UDP e o protocolo binário estão (pp.11 e 20). A reserva e a interpolação dos estados recebidos não: vêm de Fiedler e de Gambetta, citados no ADR 0027. O acerto da reserva e os recomeços são nossos. A previsão no cliente, que esconderia o atraso do taco, também não entra, e a p.21 só lista os "predictive state updates" entre os temas de investigação.

## A Pinta em rede: só as casas que mudaram, abaixo do MTU (pp.7 e 20)

### O conceito

- **O MTU** (*maximum transmission unit*, P8 p.7) é o maior pacote que uma rede leva de uma vez: 1500 bytes em Ethernet. Um datagrama maior parte-se em bocados (fragmenta-se), e basta perder um bocado para se perder o datagrama inteiro. Tirando os cabeçalhos IP (20 bytes) e UDP (8), cabem 1472 bytes de conteúdo.
- **Mandar só as diferenças** é uma das regras dos protocolos de jogos da P8 p.20 («Optimize data transferred (send only differences)»): em vez do mundo todo em cada pacote, só o que mudou.
- Uma imagem do dia a dia: ditar por telefone um quadro que vais pintando. Não repetes o quadro todo a cada minuto; dizes o que mudou. Como a linha corta, repetes cada novidade algumas vezes, e de vez em quando ditas o quadro todo.
- **O que não vem do slide:** com UDP, uma diferença só serve a quem recebeu a anterior. Por isso, cada mudança vai em vários pacotes seguidos, com o valor que tem (e não o que mudou), e de tempos a tempos vai o quadro inteiro, a que o vídeo chama *keyframe*.

### Onde está no nosso código

- **`party/minigames/paint/codec.py`:** o `PaintCodec` escreve e lê os estados da Pinta. Cada datagrama leva o estado sem o chão (267 bytes) e, ou o chão inteiro (de 60 em 60 ticks e no primeiro), ou as casas que mudaram nos últimos 8 ticks, 3 bytes cada (o índice e a tinta). Explicação em [`codigo/party/minigames/paint/codec.md`](codigo/party/minigames/paint/codec.md).

**Problema:** mandar o chão inteiro em cada tick enche o datagrama até ao limite; vai o chão inteiro de tempos a tempos, ou quando mudaram muitas casas, e nos outros ticks só as casas que mudaram.

```python
        if self._last_keyframe is None or tick - self._last_keyframe >= KEYFRAME_TICKS or len(cells) > MAX_CHANGES:
            self._last_keyframe = tick
            return _KIND.pack(KEYFRAME) + head + floor
        changes = b"".join(_CHANGE.pack(cell, floor[cell]) for cell in cells)
        return _KIND.pack(CHANGES) + head + _COUNT.pack(len(cells)) + changes
```

- **O convidado** junta as casas ao chão que já sabe, e cada casa guarda o tick do seu valor: um datagrama atrasado não desfaz tinta mais nova.
- **`party/net/remote_state.py`:** a rede passou a falar de **codecs** (`StateCodec`). O hóquei e a petanca usam o `PackCodec`, o estado inteiro, como antes; a Pinta dá o seu a cada lado da partida ([`codigo/party/net/remote_state.md`](codigo/party/net/remote_state.md)).
- **A semente da arena** vai uma vez, no `Start` do lobby, por TCP, e os dois PCs montam a mesma arena ([`codigo/party/net/lobby.md`](codigo/party/net/lobby.md)). A Pinta escolhe-se no menu para criar uma sala, e a sala anuncia-se como da Pinta ([`codigo/party/app.md`](codigo/party/app.md)).

### Porquê assim, e o que ficou de fora

- **Ficou de lado a diferença para o último estado que o convidado confirmou:** era mais pequena, mas o convidado tinha de confirmar o que recebeu nos seus datagramas, o que mudava o formato dos comandos da rede e enchia o anfitrião de estado por convidado. A repetição de 8 ticks não precisa de nada do convidado.
- **Ficou de lado comprimir o chão** (por exemplo, contar casas seguidas da mesma cor): no pior caso, com as cores às riscas, ficava maior do que o chão, e passava o MTU.
- **O estado inteiro ainda cabia** (1467 bytes), mas no limite: qualquer campo novo o fazia passar. Com as diferenças sobra espaço.

### Números

Medido a 2026-12-01 com `python -m tools.measure_paint_network`, uma partida de 60 s, IA contra IA (`tools/measure_paint_network.py`):

| | O estado inteiro em cada tick | Só as casas que mudaram |
|---|---|---|
| Datagrama médio | 1468 bytes | 300 bytes |
| Datagrama maior | 1468 bytes | 1469 bytes (um keyframe), abaixo dos 1472 |
| Por segundo | 88 kB/s | 18 kB/s |

- Com 10%, 30% e 50% dos datagramas perdidos ao calhas, o chão do convidado ficou sempre igual ao do anfitrião.
- O anfitrião escreve um datagrama em 14 µs, e o convidado lê-o em 62 µs.

### O que dizer na defesa

- "Na Pinta em rede mandamos só as diferenças, da P8 p.20: as casas que mudaram nos últimos 8 ticks, e o chão inteiro uma vez por segundo. Cada datagrama tem 300 bytes em média em vez de 1468, e nenhum passa os 1472 do MTU da p.7."
- "Como o UDP perde pacotes, cada casa vai em 8 seguidos, com a cor que tem e não com o que mudou. Medimos com metade dos pacotes perdidos, e o chão do convidado ficou sempre certo."

### Perguntas que o júri pode fazer

1. **Porque é que importa ficar abaixo do MTU?** Porque um datagrama maior parte-se em bocados, e perder um bocado é perder tudo. Abaixo dos 1472 bytes de conteúdo, cada estado vai num só pacote.
2. **Porque não mandar só o que mudou desde o tick anterior?** Porque se esse pacote se perdesse, o convidado nunca sabia da mudança. Por isso cada mudança vai em 8 pacotes, e o chão inteiro vai uma vez por segundo.
3. **E o hóquei, porque não manda diferenças?** Porque o estado inteiro tem 51 bytes: as diferenças poupavam quase nada e complicavam. A rede deixa cada minijogo escolher o seu codec.
4. **Como é que os dois PCs têm a mesma arena?** A semente vai no `Start` do lobby, por TCP, uma vez por partida. Os dois montam a simulação com ela.

## Partida em rede (p.11; Expanded pp.27–28, 30 e 43)

### O conceito

As peças das duas secções anteriores já empacotam comandos e estados sem tocar num socket. Falta pô-las a circular: alguém tem de ler a porta UDP, entregar cada datagrama a quem o trata, correr os ticks e mandar o que sai deles. É isso a partida em rede.

Cada PC tem o seu papel. O anfitrião é a **autoridade**: corre o minijogo e decide o que acontece. O convidado só propõe, com os seus comandos, e desenha o que o anfitrião publica. A P8 Expanded p.30 diz isto mesmo: o cliente propõe, o servidor decide e publica o estado. Como na regra de um jogo de tabuleiro por correspondência: um dos dois guarda o tabuleiro verdadeiro, e o outro só manda as jogadas e recebe fotografias.

Em cada frame, os dois fazem o mesmo, por esta ordem:

1. **Ler a porta**, sem esperar, até 30 datagramas. A P8 Expanded p.28 pede sockets que não bloqueiam e "um orçamento fixo de leitura antes do tick".
2. **Entregar** cada datagrama: no anfitrião, ao controlador do convidado; no convidado, à reserva dos estados.
3. **Correr os ticks** que o frame vale, e mandar: o anfitrião, um estado por tick; o convidado, os comandos de cada tick.

Falta uma coisa: saber quando o outro PC saiu. O UDP não tem ligação (P8 p.11), por isso não há ligação que caia: um PC que fechou o jogo, ou saiu da rede, simplesmente deixa de mandar. O único sinal é o **silêncio**. Quanto silêncio conta como queda é uma decisão de política, como diz a P8 Expanded p.43 sobre os timeouts. Aqui são 3 s.

Para o silêncio querer dizer alguma coisa, os dois têm de falar sempre. O anfitrião manda um estado em cada tick. O convidado, num tick sem comandos, manda só o número da partida, um byte. É um **datagrama de presença**: diz "continuo aqui".

**Problema:** o UDP não tem ligação, por isso um PC que saiu só se nota pelo silêncio; para o silêncio querer dizer alguma coisa, os dois têm de mandar algo em todos os ticks.

```python
from typing import Any

from party.core.commands import Command
from party.core.loop import TICK_NS
from party.core.state import State
from party.minigames.hockey.simulation import HockeySimulation
from party.net.remote_match import GuestMatch, HostMatch
from tests.doubles import FakePort


class Idle:
    def poll(self, tick: int, state: State[Any]) -> list[Command]:
        return []


host_port, guest_port = FakePort(50200), FakePort(50201)
host_port.aim(("192.168.1.98", 50201))
guest_port.aim(("192.168.1.50", 50200))
host = HostMatch(HockeySimulation(), Idle(), host_port, match_number=1)
guest = GuestMatch(Idle(), HockeySimulation().initial_state(), guest_port, match_number=1)
for _ in range(10):
    host.advance(TICK_NS)
    guest.advance(TICK_NS)
    guest_port.inbox.extend(host_port.sent)  # the network, with nothing lost
    host_port.sent.clear()
    host_port.inbox.extend(guest_port.sent)
    guest_port.sent.clear()
assert host.current.tick == 10
assert (guest.previous.tick, guest.current.tick) == (6, 7)
```

Dez frames de um tick. As portas de mentira (`tests/doubles.py`) fazem de rede sem perdas: no fim de cada frame, o que um mandou passa para o outro. O anfitrião vai no tick 10. O convidado já recebeu até ao 9 (o 10 só chega no frame seguinte) e desenha entre o 6 e o 7, três ticks atrás, por causa da reserva.

### Onde está no nosso código

- **A porta**, em `party/net/datagrams.py` ([explicação](codigo/party/net/datagrams.md)). O `UdpPort` lê sem bloquear, no máximo 30 por frame, e só aceita datagramas do outro PC:

**Problema:** ler a porta não pode bloquear, nem parar o jogo quando vem um erro, nem deixar entrar datagramas de quem não é o outro PC; lê-se um máximo por frame, e cada falha só se conta.

```python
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
```

- O `BlockingIOError` é a resposta de um socket sem bloquear quando não há nada: acabou a leitura deste frame. O `ConnectionResetError` e o datagrama grande demais (`EMSGSIZE`) são do Windows, medidos neste portátil (ADR 0031), e cada um conta num contador em vez de parar o jogo, como a p.28 pede («Record dropped or delayed messages rather than freezing the simulation»). Um erro que não se espera conta em `read_failures` e acaba a leitura deste frame, porque se pode repetir em cada tentativa.
- No anfitrião, a porta abre no IP que o convidado marcou, e não em todas as placas. Num PC com duas placas na mesma rede, o sistema podia mandar os estados pela outra, e o convidado deitava-os fora pelo filtro da origem ([explicação](codigo/party/net/datagrams.md)).
- **A sala**, em `party/net/session.py` ([explicação](codigo/party/net/session.md)), aponta a porta ao outro PC quando o lobby abre: o IP vem da ligação TCP, e a porta UDP vem no `Join` ou no `Welcome`.
- **A partida**, em `party/net/remote_match.py` ([explicação](codigo/party/net/remote_match.md)). O `HostMatch` tem um `GameLoop`, com o teclado no lugar 0 e o jogador do outro PC no lugar 1, como mais um controlador (Command, P4 pp.3–7):

**Problema:** o anfitrião tem de ler os comandos do convidado, avançar a partida e mandar o estado de cada tick, tudo no mesmo frame e sem esperar.

```python
    def advance(self, frame_ns: int) -> int:
        received = self._port.receive()
        for datagram in received:
            self._guest.receive(datagram)
        self._silence.update(bool(received), frame_ns)
        ticks = self._loop.advance(frame_ns)
        for state in self._loop.frame_states:
            self._port.send(self._sender.datagram(state))
        return ticks
```

- O `GuestMatch` não corre minijogo. Tem o seu próprio passo fixo, e em cada tick manda os comandos do teclado, ou o datagrama de presença:

**Problema:** o convidado tem de mandar alguma coisa em cada tick, mesmo sem comandos, para o anfitrião saber que ele ainda lá está.

```python
            self._port.send(self._sender.datagram(self._tick, commands) or self._alive)
```

- O `or` devolve o primeiro valor verdadeiro: se o `CommandSender` devolver `b""` (nada a dizer), manda o `_alive`, só com o número da partida.
- **O silêncio**, no `PeerSilence` do mesmo ficheiro: soma a duração de cada frame sem datagramas e põe a zero quando chega algum. Aos 3 s (`PEER_SILENCE_NS`), a ligação caiu, e fica caída.
- Os dois lados leem como o `GameLoop`: `previous`, `current`, `alpha` e `frame_states`. O ecrã que desenha uma partida não precisa de saber qual das três tem: o `RoomMatchScreen` só conhece o `RoomMatch`, um `Protocol` com estas perguntas ([`room_match.md`](codigo/party/screens/room_match.md)).

### Porquê assim, e a alternativa

- **Alternativa: uma thread à espera no `recvfrom`**, como a do TCP do lobby. Ficou de fora (ADR 0031). No UDP, cada datagrama chega inteiro, e uma leitura vazia custa 1,7 µs, por isso a thread não poupava nada ao loop. Só trazia uma fila entre duas threads. A thread do TCP existe porque o `connect` e o `recv` esperam e uma mensagem pode chegar aos bocados.
- **Alternativa: um modo de rede dentro do `GameLoop`**. Ficou de fora: enchia de `if` o loop que joga contra a IA. O `HostMatch` tem um loop, em vez de ser um (composição), e o loop não mudou.
- **Alternativa: ver a queda pelo `ConnectionResetError`.** Só existe no Windows, e só quando o outro PC continua na rede com a porta fechada. Um PC que desliga o Wi-Fi não responde nada.
- **Alternativa: ver a queda só pelo TCP do lobby.** O TCP só dá pela queda quando um envio esgota os reenvios, o que pode levar muito mais do que 3 s, e durante a partida não se manda nada por TCP.
- **Porquê 3 s?** A 60 datagramas por segundo, são 180 perdidos seguidos: nenhuma rede que se jogue perde tanto. Mais curto, um PC com a janela arrastada caía mais depressa. No ensaio de 7 dez, as partidas e as revanches dos passos 3.1 a 3.3 acabaram nos dois PCs; do passo 4 em diante não ficou registo no PC 1 (#23).

### Números

| O quê | Valor |
|---|---|
| Ler a porta sem nada lá | 1,7 µs |
| `sendto` de um datagrama de 52 bytes | 4,1 µs |
| Datagramas lidos por frame, no máximo (`MAX_READ_PER_FRAME`) | 30 |
| Silêncio até «A ligação caiu.» (`PEER_SILENCE_NS`) | 3 s, 180 datagramas |
| Datagrama de presença | 1 byte de dados, 29 no datagrama IP |
| Frame do anfitrião, com um tick e um datagrama do convidado, sem sockets | 89,5 µs, dos quais 78,3 µs são o tick do hóquei |
| Frame do convidado, com um tick e um estado do anfitrião, sem sockets | 8,7 µs |

A leitura vazia e o `sendto` mediram-se no Windows 11, neste portátil, a 2026-11-27. Os frames mediram-se no mesmo dia, com as portas de mentira (`timeit`, o melhor de 5 corridas de 20 000). O tick do hóquei mediu-se à parte, com um `GameLoop` e dois jogadores parados, por isso a diferença, cerca de 11 µs, é só uma ordem de grandeza do que a rede junta. Um frame tem 16,7 ms. Os 30 por frame são o dobro dos ticks de um frame no máximo (15, com o limite de 250 ms do loop): cobre uma rajada depois de um frame lento, e o resto fica no buffer do sistema para o frame seguinte.

### O que dizer na defesa

"Os dois PCs leem a porta UDP uma vez por frame, sem bloquear e no máximo 30 datagramas, como a P8 Expanded p.28 pede. O anfitrião é a autoridade: corre o minijogo, recebe o jogador do outro PC como mais um controlador e manda um estado por tick. O convidado manda os comandos de cada tick, ou só o número da partida, e desenha os estados com reserva. Como o UDP não tem ligação, a queda vê-se pelo silêncio: 3 s sem nada do outro PC."

### Perguntas que o júri pode fazer

1. **Porque não uma thread para ler a porta, como no lobby?** Porque no UDP não há nada para esperar: cada datagrama chega inteiro, e uma leitura vazia custa 1,7 µs. A thread do lobby existe porque o `connect` e o `recv` do TCP bloqueiam. Com tudo na thread do loop, não há fila partilhada nem locks (ADR 0031).
2. **Como sabem que o outro PC saiu, se o UDP não tem ligação?** Pelo silêncio. Os dois mandam em todos os ticks, até o convidado parado, com o datagrama de presença. 3 s sem nada é uma queda. A p.43 diz que o prazo é uma decisão de política.
3. **Porque é que o convidado manda um datagrama mesmo sem comandos?** Para o anfitrião distinguir um jogador parado de um PC que saiu. Custa 29 bytes por tick.
4. **E se outro PC na rede mandar datagramas para a porta?** A porta só aceita os do IP e da porta do outro PC; os outros contam em `strangers` e vão fora. Mas cada um gasta uma das 30 leituras do frame. Quem mandar sem parar deixa os datagramas do outro jogador por ler na fila do sistema, e ao fim de 3 s a partida dá a ligação por caída: pode fingir uma queda. Também não é autenticação: quem forjar o endereço de origem passa. Para um jogo numa rede local, chega (ADR 0031); contra quem ataca de propósito, era preciso autenticar e limitar cada remetente.
5. **Porque ler no máximo 30 por frame?** Para um frame nunca pagar uma fila inteira. Depois de uma janela presa, podem estar centenas à espera. Lê-se o dobro do que um frame no limite precisa, e o resto fica para o frame seguinte, no buffer do sistema operativo. O buffer é uma fila, e a porta tira primeiro os mais velhos. Por isso, depois de uma janela presa no convidado, cada frame traz 30 estados antigos, e o convidado recomeça várias vezes, uma por frame, até apanhar o mais recente. O ensaio de 7 dez tinha um passo para isto (o 4.1, com a janela do convidado presa), mas do passo 4 em diante não ficou registo no PC 1, e na #23 não há registo deste passo.
6. **O que é o `ConnectionResetError` no UDP, se não há ligação?** É o Windows a contar que um envio anterior chegou a uma porta fechada: o outro PC respondeu com um ICMP "porta inalcançável". Chega na leitura seguinte, um por envio, e os datagramas que vêm atrás chegam na mesma. Conta em `resets`, e a leitura continua. Medido neste portátil a 2026-11-27.
7. **Porque é que a partida continua depois do fim?** Para o fim chegar ao convidado mesmo que se percam estados: o anfitrião continua a mandar o estado final em cada tick, por baixo do ecrã de fim, até à revanche ou à saída (ADR 0031 e 0032).
8. **Há pausa em rede?** Não. O relógio do outro PC não para, e uma pausa só de um lado deixava o outro à espera. O Esc, ou a janela perder o foco, abre «Continuar / Sair da sala» por cima da partida, que continua; o teclado larga as teclas, e o taco de quem abriu o menu fica parado (ADR 0031 e 0032).

## A petanca em rede: os lançamentos por TCP (pp.11, 14–17 e 20)

### O conceito

- **UDP ou TCP, conforme o que se manda.** O UDP (P8 p.11) é rápido mas pode perder ou trocar pacotes: serve para o que se repete e envelhece depressa, como a posição do disco ou uma tecla premida. O TCP (pp.14–17) entrega tudo, uma vez e pela ordem, mas espera pelo que se perdeu: serve para o que tem de chegar e só acontece uma vez.
- **Um lançamento é dos segundos.** Na petanca, a vez fica parada até o lançamento chegar. Perdê-lo deixava a partida presa; atrasá-lo mudava a força, que sobe a cada tick enquanto se carrega.
- Uma imagem do dia a dia: ao telefone, «estou a apontar… mais à esquerda…» pode falhar uma palavra, que a seguinte corrige. Mas «lancei, com esta força» manda-se por escrito, para não haver dúvidas.

### Onde está no nosso código

- **A mensagem `Throw`** (`party/net/lobby.py`): 10 bytes, com o tipo, o número da partida, a mira e a carga. Vai pela ligação TCP do lobby, a mesma do `Ready` e do `Start`. O anfitrião guarda os da partida em curso numa `ThrowInbox` ([`codigo/party/net/lobby.md`](codigo/party/net/lobby.md)).
- **No convidado**, o `ThrowSender` embrulha o teclado: os comandos seguem todos por UDP, e ao largar manda também o `Throw`, com a mira e a carga do estado que está a desenhar ([`codigo/party/minigames/petanque/room.md`](codigo/party/minigames/petanque/room.md)).
- **No anfitrião**, a simulação tira da caixa um lançamento por tick e lança-o, se for a vez do convidado ([`codigo/party/minigames/petanque/simulation.md`](codigo/party/minigames/petanque/simulation.md)).

**Problema:** um lançamento do convidado só conta na vez dele e enquanto se aponta; o que chegar fora de vez deita-se fora, e é o anfitrião que confere.

```python
        if self._throws is None:
            return None
        thrown = self._throws.take()
        if thrown is None or self._phase is not Phase.AIMING or self._thrower != self._remote_seat:
            return None
```

- **O estado** (110 bytes) vai por UDP, inteiro, como o do hóquei. O rodar e o carregar do convidado também: os dois PCs veem a mira a mexer.

### Porquê assim, e o que ficou de fora

- **Ficou de lado o `Release` por UDP, como no hóquei** (ADR 0054): o anfitrião lançava com a carga que tivesse quando o `Release` chegasse, e não com a que o convidado viu.
- **Ficou de lado a petanca toda por TCP:** um segmento perdido atrasava todos os estados seguintes, e as bolas a rolar davam saltos no convidado.
- **O que o convidado vê é o que lança:** a mira e a carga vão tal como o ecrã dele as mostra. O anfitrião, que é a autoridade, só confere que é a vez do convidado.

### Números

- O `Throw` tem 10 bytes, uma vez por lançamento. Os estados, 111 bytes por datagrama (1 do número da partida e 110 do estado), 60 por segundo.
- Nos dois PCs de mentira dos testes, que entregam o TCP no mesmo frame, a bola sai no anfitrião no frame a seguir ao convidado largar a tecla. Na rede verdadeira junta-se meia ida e volta (60 a 277 ms medidos no hotspot, ADR 0007).

### O que dizer na defesa

- "Na petanca, o lançamento do convidado vai por TCP: tem de chegar, uma vez, e com a força que ele viu. O resto, o estado e o rodar da mira, vai por UDP como no hóquei, porque se repete e envelhece."

### Perguntas que o júri pode fazer

1. **Porque não tudo por TCP, se a petanca é por turnos?** Porque as bolas rolam em tempo real depois de cada lançamento, e um segmento perdido no TCP atrasava todos os estados a seguir.
2. **E se o convidado largar duas vezes?** O `ThrowSender` só manda uma por vez, e o anfitrião deita fora um lançamento que chegue fora de vez.
3. **O convidado pode fazer batota com a força?** Pode mandar a força que quiser entre 0 e 1, como o jogador do anfitrião pode carregar o que quiser. O anfitrião confere a vez e o limite da mira, que são as regras.
