# Protótipo de rede (M0)

**Em resumo:** este protótipo é um programa pequeno que testou, antes de o jogo existir, se dois PCs na mesma rede se encontram e falam bem. Um PC faz de anfitrião e o outro de convidado (o «join», no código). O convidado procura o anfitrião, diz-lhe olá por um canal que garante a entrega e mede quanto tempo demora a ida e volta por um canal rápido, que pode perder mensagens. Este ficheiro diz como correr o teste, explica o código passo a passo e junta as perguntas que o docente pode fazer.

Descartável. Responde a uma pergunta: nesta rede, os dois PCs encontram-se por multicast e falam TCP e UDP, e com que latência? Fica em `prototypes/`, à parte do jogo, que nunca o importa: serve para repetir as medições do ADR 0007 e para testar uma rede antes de se jogar nela. A rede do jogo escreve-se de raiz no M2.

Este ficheiro diz como correr o protótipo, explica o código quase linha a linha, liga-o à matéria da P8 e junta as perguntas que o docente pode fazer.

## Correr

Usa só a biblioteca padrão, por isso basta o `python`, sem venv. Os dois PCs ficam na mesma rede: o hotspot, ou a rede que se está a testar.

1. PC A: `python prototypes/network/net_probe.py host`
2. PC B: `python prototypes/network/net_probe.py join`
3. Ctrl+C no A para parar.
4. Trocar os papéis, porque qualquer um dos PCs pode vir a criar a sala.

Na primeira vez, o Windows pergunta nos dois PCs se deixa o Python receber ligações. Tem de deixar no tipo de rede em que o PC está, Pública ou Privada (vê-se em Definições > Rede e Internet). Sem isso o teste falha por causa da firewall, e não da rede.

## Ler o resultado

O `join` escreve uma linha por teste:

- `multicast: OK, host at <IP>`: encontrou o anfitrião sem ninguém escrever IPs.
- `TCP: OK`: a ligação abriu e a mensagem foi e voltou. O tempo inclui abrir a ligação.
- `UDP: OK, RTT min / median / p95 / max`: tempo de ida e volta de 100 pings, 30 por segundo, e quantos se perderam. Para o jogo contam a mediana, o p95 e a perda.

Quando falha:

- `multicast: FAIL`: se a linha `this PC:` mostrar vários IPs, o multicast pode estar a sair por uma placa virtual (WSL, Hyper-V, VPN). Repetir nos dois PCs com `--iface <IP do Wi-Fi>`, que se vê com `ipconfig`. Se continuar a falhar, `join --host-ip <IP do A>` testa o TCP e o UDP sem multicast.
- `TCP: FAIL` com a ligação recusada: o host não está a correr. Com timeout: firewall do host, ou a rede isola os PCs.
- O host escreve `UDP pings from <IP>` e o join perde tudo: os pings chegam e as respostas não voltam.

## Anotar

Por rede e por sentido: a rede, quem foi host, as três linhas do `join` e se os portáteis estavam ligados à corrente ou em bateria (em bateria, o Wi-Fi poupa energia e a latência pode subir). Os números vão para o ADR da escolha da rede.

## O código, bloco a bloco

O `net_probe.py` tem duas metades: o anfitrião (`run_host` e as funções que ele chama) e o join (`run_join` e as suas). O `main` escolhe uma delas pela linha de comandos.

### Importações

**Problema:** o protótipo tem de falar com a rede, ler a linha de comandos e medir tempos sem instalar nada; tudo isso já vem com o Python.

```python
import argparse
import select
import socket
import statistics
import struct
import time
```

- `argparse` lê a linha de comandos: `host` ou `join`, `--iface` e `--host-ip`.
- `select` espera por vários sockets ao mesmo tempo, no anfitrião.
- `socket` é a interface entre o programa e a rede (P8 p.14).
- `statistics` calcula a mediana e os percentis dos tempos.
- `struct` passa números para bytes num formato fixo: o protocolo binário da P8 p.20.
- `time` dá os relógios para medir e esperar.

Tudo isto vem com o Python, por isso o protótipo corre em qualquer PC sem instalar nada.

### Constantes

**Problema:** os dois PCs têm de usar os mesmos endereços, portas e formato de mensagem sem os combinarem na hora, por isso ficam fixos num sítio, com nome.

```python
MCAST_GROUP = "239.255.42.99"  # IPv4 local scope (RFC 2365)
MCAST_PORT = 50000
MCAST_TTL = 1  # announcements never cross a router
ANY_INTERFACE = "0.0.0.0"
TCP_PORT = 50001
UDP_PORT = 50002
MAGIC = b"TPJ0"
PING = struct.Struct("!I")  # sequence number, network byte order
```

- `MCAST_GROUP` é o endereço do grupo multicast. É de classe D, porque começa pelos bits `1110` (P8 p.4), o que dá de 224.0.0.0 a 239.255.255.255. Dentro da classe D, a gama 239.0.0.0/8 é para usar dentro de uma rede ou organização e não sai para a Internet, e 239.255.0.0/16 é a parte de âmbito local (RFC 2365, fora dos slides). Os slides usam 224.1.1.1 (pp.18–19).
- `MCAST_PORT`, `TCP_PORT` e `UDP_PORT` são as portas. Uma porta diz a que programa do PC se destina o pacote, e vai no cabeçalho TCP ou UDP (P8 p.12). As três estão acima de 49152, a zona que a IANA deixa para uso privado (fora dos slides). São fixas para o `--host-ip` funcionar sem multicast: o join já as conhece.
- `MCAST_TTL = 1`: cada router desce o TTL pelo menos 1, e a 0 deita o pacote fora (P8 p.10). Com 1, o anúncio morre no primeiro router e nunca sai da rede local. O emissor dos slides usa 2 (p.19).
- `ANY_INTERFACE`: "0.0.0.0" quer dizer "qualquer placa de rede", e o sistema escolhe.
- `MAGIC` são 4 bytes que identificam as nossas mensagens. Se outro programa mandar alguma coisa para a mesma porta, não se confunde com um anúncio nosso. O `0` é a versão do formato.
- `PING` é o formato de um ping. O `!` é a ordem de bytes da rede (big-endian) e o `I` um inteiro sem sinal de 4 bytes. Assim o número ocupa sempre 4 bytes e os dois PCs leem-no da mesma maneira, seja qual for o processador. A ordem dos bytes não vem nos slides.

**Problema:** as esperas, o número de pings e a cadência do teste têm de se poder mudar num só sítio, sem números soltos pelo código.

```python
BUFFER_SIZE = 1024
ANNOUNCE_INTERVAL_S = 0.5
DISCOVERY_TIMEOUT_S = 5.0
TCP_TIMEOUT_S = 3.0
PING_COUNT = 100
PING_INTERVAL_S = 1 / 30
PING_TIMEOUT_S = 0.5
QUANTILE_GROUPS = 20  # with 20 groups, the last cut point is the 95th percentile
MS_PER_S = 1000.0
```

- O sufixo `_S` diz que o valor está em segundos.
- `BUFFER_SIZE` é o máximo de bytes lido de uma vez. As nossas mensagens têm 4.
- `ANNOUNCE_INTERVAL_S`: o anfitrião anuncia-se duas vezes por segundo. O UDP não reenvia o que se perde (P8 p.11); se um anúncio se perder, vem outro meio segundo depois.
- `DISCOVERY_TIMEOUT_S` é quanto o join espera por um anúncio, e `TCP_TIMEOUT_S` quanto se espera por uma ligação ou por uma resposta TCP.
- `PING_COUNT` e `PING_INTERVAL_S`: 100 pings, 30 por segundo, uma cadência parecida com a de um jogo a enviar o estado. Demora cerca de 3,3 s.
- `PING_TIMEOUT_S`: um ping sem resposta ao fim de meio segundo conta como perdido.
- `QUANTILE_GROUPS` e `MS_PER_S` explicam-se em `_report` e `_ms_since`.

### `run_host`: o anfitrião

**Problema:** o anfitrião tem de estar pronto para três coisas ao mesmo tempo: aceitar ligações TCP, responder a pings UDP e anunciar-se por multicast; abre um socket para cada.

```python
with (
    socket.create_server(("", TCP_PORT)) as listener,
    socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as echo,
    socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as announcer,
):
    echo.bind(("", UDP_PORT))
    announcer.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, MCAST_TTL)
    if iface:
        announcer.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(iface))
```

- O anfitrião abre três sockets. O tipo de cada socket decide o protocolo (P8 p.14).
- `listener` é TCP. O `create_server` faz numa só chamada os três primeiros passos do servidor no diagrama de estados (P8 p.15): `socket`, `bind` e `listen`. O `""` quer dizer "todas as placas de rede deste PC".
- `echo` é UDP (`SOCK_DGRAM`) e recebe os pings. O `bind` reserva-lhe a porta 50002 em todas as placas.
- `announcer` é UDP e envia os anúncios. Não precisa de `bind`, porque só envia.
- `AF_INET` quer dizer IPv4.
- O `with` fecha os três sockets à saída, mesmo com Ctrl+C ou com um erro.
- `IP_MULTICAST_TTL` põe o TTL dos anúncios, como no emissor dos slides (p.19).
- `IP_MULTICAST_IF` escolhe a placa por onde sai o multicast. Sem o `--iface` escolhe o sistema, e com placas virtuais (WSL, Hyper-V, VPN) pode escolher mal. O `inet_aton` converte um IP escrito, como "192.168.1.162", nos 4 bytes do endereço.

**Problema:** o anfitrião faz três trabalhos num só fio de execução e não pode ficar parado num deles enquanto os outros esperam; o `select` espera pelo primeiro que tiver trabalho, e no máximo até ao anúncio seguinte.

```python
next_announce = time.perf_counter()
while True:
    if time.perf_counter() >= next_announce:
        announcer.sendto(MAGIC, (MCAST_GROUP, MCAST_PORT))
        next_announce = time.perf_counter() + ANNOUNCE_INTERVAL_S
    wait_s = max(0.0, next_announce - time.perf_counter())
    readable, _, _ = select.select([listener, echo], [], [], wait_s)
    if listener in readable:
        _answer_hello(listener)
    if echo in readable:
        _echo_ping(echo)
```

- `perf_counter` é um relógio preciso que só anda para a frente. Serve para medir intervalos porque não muda quando alguém acerta o relógio do PC.
- Quando chega a hora, o anfitrião envia os 4 bytes do `MAGIC` para o grupo e marca o anúncio seguinte para daqui a 0,5 s. O `sendto` diz o destino em cada envio, porque o UDP não tem ligação.
- O `select` espera até um dos dois sockets ter alguma coisa para ler, ou até chegar a hora do próximo anúncio, e devolve a lista dos sockets prontos. Assim um só thread faz os três trabalhos (anunciar, TCP e UDP) sem gastar CPU a perguntar a cada socket. É a ideia do event loop da P7: esperar por eventos e entregá-los a quem os trata. O `select` em si não vem nos slides.
- O `max(0.0, …)` está lá porque o `select` não aceita tempos negativos, e a conta pode dar um pouco abaixo de zero.
- `listener` pronto quer dizer que há uma ligação à espera de ser aceite; `echo` pronto quer dizer que chegou um datagrama.
- Ficou de lado um thread por trabalho: três threads a partilhar o programa, com cuidados de sincronização, sem ganho num teste destes.

### `_answer_hello`: responder ao TCP

**Problema:** quando um join liga por TCP, o anfitrião tem de confirmar que é o nosso programa e responder, sem ficar preso se o outro deixar de falar.

```python
conn, (ip, _) = listener.accept()
with conn:
    conn.settimeout(TCP_TIMEOUT_S)
    try:
        hello = _recv_exact(conn, len(MAGIC))
        if hello != MAGIC:
            print(f"host: TCP from {ip} sent {hello!r}, ignored")
            return
        conn.sendall(MAGIC)
        print(f"host: TCP hello from {ip}")
    except OSError as error:
        print(f"host: TCP from {ip} failed ({error})")
```

- O `accept` é o ponto de sincronização do diagrama (P8 p.15), que emparelha com o `connect` do join. Devolve um socket novo, `conn`, só para esta ligação, e o endereço de quem ligou. O `listener` fica livre para a ligação seguinte.
- `settimeout`: se o join deixar de responder, o anfitrião desiste ao fim de 3 s em vez de ficar parado para sempre.
- Lê os 4 bytes do olá. Se não forem o `MAGIC`, avisa e ignora.
- O `sendall` devolve os 4 bytes. Um `send` simples pode enviar só parte; o `sendall` repete até ir tudo.
- `OSError` apanha qualquer erro de rede, como tempo esgotado ou ligação cortada. O anfitrião escreve-o e continua.
- Enquanto atende um olá, o anfitrião não anuncia nem responde a pings, no máximo durante 3 s. Num protótipo não faz mal; no jogo, a rede não pode parar o resto.

### `_recv_exact`: ler uma mensagem TCP inteira

**Problema:** o TCP entrega bytes e não mensagens, e os 4 bytes do olá podem chegar em bocados; este ciclo lê até ter a mensagem inteira, ou até o outro lado fechar.

```python
data = b""
while len(data) < size:
    chunk = conn.recv(size - len(data))
    if not chunk:
        break
    data += chunk
return data
```

- O TCP entrega um fluxo de bytes, não mensagens. Os 4 bytes do olá podem chegar em dois `recv`, por exemplo 1 e depois 3. O ciclo lê até ter os bytes todos.
- O `recv` devolve `b""` (vazio) quando o outro lado fecha a ligação, e aí o ciclo para.
- O servidor dos slides (p.16) faz um só `recv(1024)` e assume que é a mensagem inteira. Com mensagens curtas costuma dar, mas nada o garante. No jogo, cada mensagem TCP vai ter de dizer onde acaba, por exemplo com o tamanho à frente.

### `_echo_ping`: devolver os pings

**Problema:** o anfitrião tem de devolver cada ping a quem o mandou, para o join medir a ida e volta, e um erro do Windows não o pode deitar abaixo.

```python
try:
    data, address = sock.recvfrom(BUFFER_SIZE)
except ConnectionResetError:
    print("host: an echo reached a closed port (the join had finished)")
    return
sock.sendto(data, address)
if data == PING.pack(0):
    print(f"host: UDP pings from {address[0]}")
```

- O `recvfrom` devolve os dados e o endereço (IP e porta) de quem os enviou. O UDP não tem ligação (P8 p.11, "stateless"), por isso cada datagrama traz o remetente.
- O `sendto` devolve os mesmos bytes ao remetente: é um eco.
- Só escreve uma linha no primeiro ping, o número 0, para mostrar que os pings chegam sem encher o ecrã com 100 linhas.
- O `ConnectionResetError` é um caso do Windows (fora dos slides). Se o anfitrião enviar um eco para uma porta que já fechou, porque o join acabou, o PC do join responde com uma mensagem ICMP de "porta inalcançável". O ICMP é o protocolo 1 do cabeçalho IP (P8 p.10). O Windows entrega esse aviso como erro no `recvfrom` seguinte, e sem o `except` o anfitrião ia abaixo.

### `run_join`: o join

**Problema:** o join corre os três testes pela ordem (multicast, TCP, UDP). Sem anfitrião não há o que testar, e para; mas um TCP falhado não impede o UDP, porque uma rede pode bloquear um e deixar passar o outro.

```python
if host_ip is None:
    start = time.perf_counter()
    host_ip = _discover(iface)
    if host_ip is None:
        print(
            f"multicast: FAIL, no announcement in {DISCOVERY_TIMEOUT_S:.0f} s"
            " (try --iface, or --host-ip to test TCP and UDP)"
        )
        return
    print(f"multicast: OK, host at {host_ip} after {_ms_since(start):.0f} ms")
try:
    start = time.perf_counter()
    _say_hello(host_ip)
    print(f"TCP: OK, hello answered in {_ms_since(start):.1f} ms")
except OSError as error:
    print(f"TCP: FAIL ({error})")
try:
    rtts_ms = _ping(host_ip)
except ConnectionResetError:
    print("UDP: FAIL, the host's UDP port is closed (is the host running?)")
    return
except OSError as error:
    print(f"UDP: FAIL ({error})")
    return
_report(rtts_ms)
```

- Sem `--host-ip`, descobre o anfitrião por multicast. Se não o encontrar, diz o que tentar e para.
- Testa o TCP e escreve o resultado. Se falhar, segue para o UDP na mesma, porque uma rede pode bloquear um e deixar passar o outro.
- No UDP, o `ConnectionResetError` é o mesmo ICMP de cima, visto do outro lado: a porta UDP do anfitrião está fechada. Outro `OSError` é, por exemplo, não haver caminho até ao anfitrião.

### `_discover`: encontrar o anfitrião por multicast

**Problema:** o join não sabe o IP do anfitrião, e escrevê-lo à mão é lento e dá erros; escuta os anúncios do grupo multicast, e para isso tem de entrar nele.

```python
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("", MCAST_PORT))  # binding to the group address fails on Windows (WinError 10049)
    membership = socket.inet_aton(MCAST_GROUP) + socket.inet_aton(iface or ANY_INTERFACE)
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, membership)
```

- O socket é UDP porque o multicast só existe em UDP. O TCP liga dois pontos e não serve para multicast (P8 p.11).
- O `SO_REUSEADDR` deixa vários programas do mesmo PC escutar a mesma porta, como no recetor dos slides (p.18). Dá jeito para correr dois joins no mesmo PC.
- O `bind` é a `("", MCAST_PORT)`. O recetor dos slides faz `bind` ao endereço do grupo, e no Windows isso dá `WinError 10049` (testado a 28 set). Com `""` recebe-se a porta em todas as placas, e é a adesão ao grupo que decide que datagramas chegam.
- `IP_ADD_MEMBERSHIP` é entrar no grupo, a gestão por grupos do multicast (P8 p.13). O sistema passa a entregar a este socket o que for enviado para o grupo e avisa a rede de que este PC o quer receber, com o protocolo IGMP (fora dos slides).
- O pedido de adesão tem 8 bytes: o endereço do grupo e o da placa, 4 bytes cada. O recetor dos slides monta-o com `struct.pack("4sl", …)`, mas o tamanho do `l` depende do sistema (4 bytes no Windows, 8 num Linux de 64 bits). Dois `inet_aton` dão os mesmos 8 bytes em todo o lado.

**Problema:** o join não pode esperar para sempre por um anúncio, nem tomar um datagrama de outro programa por um dos nossos; espera até um prazo total e só aceita a marca do protótipo.

```python
deadline = time.perf_counter() + DISCOVERY_TIMEOUT_S
while (remaining_s := deadline - time.perf_counter()) > 0:
    sock.settimeout(remaining_s)
    try:
        data, (ip, _) = sock.recvfrom(BUFFER_SIZE)
    except TimeoutError:
        return None
    if data == MAGIC:
        return ip
```

- O prazo é de 5 s no total, e não de 5 s por datagrama. Se chegarem datagramas de outro programa, o join não fica à espera para sempre.
- O `:=` calcula o tempo que falta e compara-o com zero na mesma linha.
- O `settimeout(remaining_s)` faz o `recvfrom` desistir quando o tempo acaba, com um `TimeoutError`.
- O IP do anfitrião vem do próprio datagrama. O cabeçalho IP leva o endereço de origem (P8 p.6) e o `recvfrom` devolve-o. O anúncio não precisa de levar o IP, e é por isso que ninguém o escreve.
- Um datagrama que não seja o `MAGIC` é ignorado, e o join continua à espera.

### `_say_hello`: o olá por TCP

**Problema:** o join tem de provar que uma ligação TCP abre e que a resposta é a esperada, e medir quanto custa abri-la.

```python
with socket.create_connection((host_ip, TCP_PORT), timeout=TCP_TIMEOUT_S) as conn:
    conn.sendall(MAGIC)
    reply = _recv_exact(conn, len(MAGIC))
if reply != MAGIC:
    raise ConnectionError(f"unexpected reply {reply!r}")
```

- O `create_connection` faz o lado do cliente no diagrama (P8 p.15): `socket` e `connect`. O `connect` emparelha com o `accept` do anfitrião.
- Para abrir a ligação, o sistema troca três pacotes com o anfitrião antes de haver dados (o three-way handshake, fora dos slides). Por isso o tempo do TCP que o join mostra inclui abrir a ligação.
- Envia o olá, lê a resposta inteira e confirma que é o `MAGIC`. Uma resposta errada conta como falha.

### `_ping` e `_await_echo`: medir o UDP

**Problema:** para medir a ida e volta no UDP, o join manda pings numerados, até 30 por segundo, e anota o tempo de cada eco.

```python
for seq in range(PING_COUNT):
    ping = PING.pack(seq)
    sent_at = time.perf_counter()
    sock.sendto(ping, (host_ip, UDP_PORT))
    if _await_echo(sock, ping):
        rtts_ms.append(_ms_since(sent_at))
    time.sleep(max(0.0, sent_at + PING_INTERVAL_S - time.perf_counter()))
```

- Para cada número de 0 a 99: põe-no em 4 bytes, anota a hora, envia e espera pelo eco. Se o eco vier, guarda o tempo de ida e volta (RTT, round-trip time). Metade do RTT aproxima a latência num sentido (fora dos slides).
- O `sleep` do fim mantém os 30 pings por segundo, demore o eco o que demorar.
- Vai um ping de cada vez: o seguinte só parte depois do eco ou do tempo esgotado. É mais simples de medir. No pior caso, com tudo perdido, são 100 × 0,5 s = 50 s.

**Problema:** o UDP não garante ordem nem entrega, e o eco atrasado de um ping antigo contava como resposta do ping atual; só se aceita o eco com o mesmo número, dentro de um prazo.

```python
deadline = time.perf_counter() + PING_TIMEOUT_S
while (remaining_s := deadline - time.perf_counter()) > 0:
    sock.settimeout(remaining_s)
    try:
        data, _ = sock.recvfrom(BUFFER_SIZE)
    except TimeoutError:
        return False
    if data == ping:
        return True
return False
```

- É o mesmo prazo total do `_discover`.
- Só aceita o eco deste ping. O UDP não garante ordem nem entrega (P8 p.11). Se o eco do ping 7 chegar atrasado, depois de se ter desistido dele e enviado o 8, sem número contava como eco do 8 e o tempo ficava errado. É por isso que cada ping leva o número de sequência.

### `_report`: os números

**Problema:** uma média esconderia os maus momentos, que no jogo se sentem como soluços; calcula-se a mediana (o tempo normal) e o p95 (o limite abaixo do qual ficam 95% dos tempos).

```python
lost = PING_COUNT - len(rtts_ms)
if len(rtts_ms) < 2:
    print(f"UDP: FAIL, {lost} of {PING_COUNT} pings lost")
    return
ordered = sorted(rtts_ms)
p95 = statistics.quantiles(ordered, n=QUANTILE_GROUPS)[-1]
```

- Os perdidos são os enviados menos os que voltaram. Com menos de 2 tempos não há estatística, e o teste conta como falhado.
- O `quantiles` com `n=20` divide os tempos em 20 grupos iguais e devolve os 19 pontos de corte. O último deixa 95% dos tempos abaixo dele: é o p95.
- A mediana é o tempo normal, porque metade dos pings foi mais rápida. O p95 mostra os maus momentos, porque só 5% foram piores.
- Ficou de lado a média: um pico de 200 ms em 100 pings quase não a mexe, mas no jogo sente-se como um soluço. A mediana e o p95 vêm da estatística, não dos slides.

### `_ms_since`, `_local_ips` e `main`

- `_ms_since` devolve os milissegundos passados desde um instante: segundos vezes 1000.
- `_local_ips` pede ao sistema os endereços IPv4 do PC, um por placa de rede. Serve para escolher o `--iface`.
- O `main` lê a linha de comandos com o `argparse`, escreve os IPs do PC e chama o anfitrião ou o join. O Ctrl+C chega ao Python como `KeyboardInterrupt`, e o programa escreve `stopped` em vez de um erro. Um `OSError` que escape, como a porta já ocupada por outro anfitrião, sai numa linha legível.
- O `if __name__ == "__main__"` corre o `main` só quando o ficheiro é executado diretamente, e não quando é importado.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Classes de endereços IP; classe D para multicast | P8 p.4 | `MCAST_GROUP` |
| Endereço de origem no cabeçalho IP | P8 p.6 | `_discover` tira dele o IP do anfitrião |
| MTU | P8 p.7 | mensagens de 4 bytes, que nunca se fragmentam |
| TTL e campo Protocolo (ICMP 1, TCP 6, UDP 17) | P8 p.10 | `MCAST_TTL`; o `ConnectionResetError` é um ICMP |
| TCP contra UDP | P8 p.11 | TCP no olá; UDP nos anúncios e nos pings |
| Portas nos cabeçalhos TCP e UDP | P8 p.12 | as três portas |
| Unicast, multicast e broadcast | P8 p.13 | anúncio por multicast, pings por unicast |
| Sockets, `SOCK_STREAM` e `SOCK_DGRAM` | P8 p.14 | todos os sockets |
| Estados dos sockets | P8 p.15 | `create_server`, `accept`, `create_connection` |
| Servidor e cliente TCP | P8 pp.16–17 | `_answer_hello`, `_say_hello` |
| Recetor e emissor multicast | P8 pp.18–19 | `_discover`, `run_host` |
| Regras dos protocolos de jogo | P8 p.20 | multicast para descobrir, TCP para o olá, UDP para medir, mensagens binárias |
| Event loop | P7 | o `select` do anfitrião |

Fora dos slides: o `select`, a gama 239.255.0.0/16 (RFC 2365), o IGMP, o three-way handshake, as portas acima de 49152, a ordem dos bytes, o `WinError 10049` e o `ConnectionResetError` do Windows, a mediana e o p95.

## Perguntas que o docente pode fazer

1. **Porque é que a descoberta é por multicast e não por TCP?** O TCP liga dois pontos que já se conhecem e não funciona em multicast (P8 p.11). Para descobrir, ainda ninguém sabe o IP do outro. Com multicast, o anfitrião envia para o grupo e recebe quem entrou nele.
2. **E porque não broadcast?** O broadcast vai para todos os PCs da rede, e todos o têm de tratar (P8 p.13). O multicast só chega a quem entrou no grupo, e os slides recomendam-no sempre que possível (p.20).
3. **Que endereço usam, e porquê?** 239.255.42.99. É de classe D, porque começa por `1110` (p.4), e está na gama de âmbito local (RFC 2365), feita para uso dentro da rede e nunca na Internet.
4. **Para que serve o TTL 1?** Cada router desce o TTL, e a 0 deita o pacote fora (p.10). Com 1, o anúncio não passa do primeiro router, e uma sala nunca se anuncia fora da rede local.
5. **Como é que o join fica a saber o IP do anfitrião?** Vem no cabeçalho IP do anúncio, no endereço de origem (p.6), e o `recvfrom` devolve-o.
6. **Porque é que o `bind` não é feito ao grupo, como no slide?** No Windows dá `WinError 10049`. Com `""` recebe-se a porta em todas as placas, e o `IP_ADD_MEMBERSHIP` escolhe o grupo.
7. **O que faz o `IP_ADD_MEMBERSHIP`?** Junta o socket ao grupo. O sistema passa a entregar-lhe os datagramas do grupo e avisa a rede (IGMP).
8. **Porque é que não leem a mensagem TCP com um só `recv`, como no slide?** O TCP é um fluxo de bytes e a mensagem pode chegar partida. O `_recv_exact` lê até ter os 4 bytes.
9. **Qual é a diferença entre o `listener` e o `conn`?** O `listener` só aceita ligações. Cada `accept` devolve um socket novo para falar com aquele cliente (p.15).
10. **Porque é que os pings levam um número?** O UDP não garante ordem nem entrega (p.11). Sem número, um eco atrasado contava como resposta ao ping seguinte.
11. **As mensagens podem ser fragmentadas?** Não. Um ping são 4 bytes de dados, mais 8 do cabeçalho UDP (p.12) e 20 do IP (p.6): 32 bytes, muito abaixo do MTU de 1500 da Ethernet (p.7).
12. **Porque é que um socket UDP dá `ConnectionResetError`, se o UDP não tem ligação?** É o aviso ICMP de porta inalcançável (protocolo 1, p.10), que o Windows entrega no `recvfrom` seguinte.
13. **Porque um só thread com `select`?** São três trabalhos pequenos. O `select` espera por qualquer um sem gastar CPU, e com threads haveria estado partilhado e sincronização sem ganho nenhum.
14. **Porque medem a mediana e o p95, e não a média?** A média esconde os picos, e num jogo em tempo real são os picos que se sentem.
15. **E se a rede bloquear o multicast?** Para testar, há o `join --host-ip`. No jogo, o anfitrião aceita um IP escrito à mão (o plano B do `design.md`). Os slides propõem outra saída: um servidor central que faz o multicast ao nível da aplicação (p.20).
16. **Porque é que este código não entra no jogo?** É um protótipo: responde a uma pergunta, se a rede deixa passar, e não segue as regras do motor (testes, serviços, fila de eventos). A rede do jogo escreve-se de raiz no M2.
