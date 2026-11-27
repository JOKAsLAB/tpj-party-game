# P8 Rede, no nosso código

A matéria da P8 tal como está no party game. A descoberta, o TCP e o UDP medidos no M0 estão no protótipo (`prototypes/network/README.md`) e no ADR 0007; a rede do jogo entra no M2. Por agora há as salas anunciadas por multicast (#18), o formato binário das mensagens, das interfaces do M1, e a repetição dos comandos do convidado, do M2.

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
- **Estado**, do anfitrião para o outro PC: `State.pack` e `State.unpack`, em `party/core/state.py` ([explicação](codigo/party/core/state.md)), com o corpo do hóquei em `party/minigames/hockey/state.py` ([explicação](codigo/party/minigames/hockey/state.md)). Cabeçalho `!BIHBBB` (minijogo, tick, eventos, os dois pontos do marcador e o resultado) e o corpo `!4f6fB2f`.

```python
    BODY = struct.Struct("!4f6fB2f")  # puck x y vx vy, two paddles x y angle, power-up kind x y
```

### Porquê assim, e a alternativa

- **Tamanho fixo por tipo.** Cada comando e cada estado têm um tamanho que o tipo determina, por isso não há campo de comprimento, e uma mensagem com o tamanho errado rejeita-se logo.
- **Tudo é validado ao chegar.** Tipo desconhecido, dados cortados, eixos fora de [-1, 1], NaN ou infinito no estado, bits de evento que não existem, um resultado que não existe e o id de outro minijogo dão `ValueError`. Nada se ignora em silêncio. Os mesmos testes correm quando o anfitrião cria um comando ou um estado (tick fora dos 4 bytes, marcador fora de um byte).
- **Ordem de rede (`!`)**, como no protótipo. Os dois PCs são x86 e lê-se igual nos dois; o `!` é a convenção dos protocolos e não deixa o `struct` meter bytes de enchimento.
- **Alternativa: JSON.** Mais fácil de ler e de depurar, mas maior e mais lento a interpretar (ver os números). Ficou de fora.
- **Ainda não está:** mandar só as diferenças, a outra regra da p.20. No hóquei, o estado inteiro tem 59 bytes e não vale a pena; entra na Pinta, onde a grelha do chão é grande.

### Números

| Mensagem | Bytes de dados | Datagrama IP (+ UDP 8, p.12, + IP 20, p.6) |
|---|---|---|
| `Charge`, `Release`, `Neutral` | 5 | 33 |
| `Aim` | 9 | 37 |
| `Move` | 13 | 41 |
| `HockeyState` | 59 | 87 |
| O mesmo `HockeyState` em JSON compacto | 224 | 252 |

Os 59 e os 224 foram medidos a 2026-11-11 com o estado de exemplo dos testes (`tests/test_state.py`), o JSON feito com `json.dumps` e sem espaços. Antes dos power-ups (ADR 0018) eram 49 e 169; antes de o marcador e o resultado passarem para o cabeçalho (ADR 0021), 58 e 212. O JSON sai 3,8 vezes maior, e com números de mais casas decimais seria pior. Tudo fica muito abaixo do MTU de 1500 da Ethernet (p.7): nenhuma mensagem se fragmenta. A 30 estados por segundo, o hóquei gasta cerca de 2,6 kB/s em datagramas IP, contas feitas a partir do tamanho e não medidas na rede. No hotspot (Wi-Fi, ADR 0007) cada pacote leva ainda o enquadramento 802.11, que estas contas não incluem.

### Perguntas que o júri pode fazer

1. **Porque binário e não texto?** A P8 p.20 recomenda-o: o mesmo estado do hóquei tem 59 bytes em binário e 224 em JSON, e o binário lê-se sem interpretar texto.
2. **Como é que quem recebe sabe o que chegou?** O primeiro byte: o tipo do comando, ou o minijogo do estado. O tipo dá o tamanho e o formato do resto.
3. **Alguma mensagem se fragmenta?** Não. A maior é o estado do hóquei, com um datagrama IP de 87 bytes, e o MTU da Ethernet é 1500 (p.7).
4. **Porque `!` no formato?** É a ordem de bytes da rede (big-endian), a convenção dos protocolos, e não tem bytes de enchimento. O protótipo do M0 usa a mesma.
5. **E mandar só as diferenças (p.20)?** No hóquei o estado é pequeno e manda-se inteiro. As diferenças entram na Pinta, onde a grelha do chão não caberia inteira num pacote.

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
- **Ainda falta:** o socket UDP e a thread que recebe, que entram com o lobby (#19).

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
