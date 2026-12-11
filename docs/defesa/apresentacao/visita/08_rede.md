# Paragem 8: rede

**Em resumo:** dois PCs jogam a mesma partida sem ninguém escrever um IP. Quem cria a sala anuncia-a na rede local; o outro PC ouve o anúncio, liga-se, e os dois combinam a partida. Depois, um PC corre o jogo e o outro manda as teclas e desenha o que recebe. Esta paragem mostra o que vai por TCP e o que vai por UDP, e porquê.

## 1. O que vai por onde

**Abrir:** a pasta `party/net/` no explorador do VS Code (Ctrl+Shift+E).

| O quê | Por onde | Quando | Onde está |
|---|---|---|---|
| O anúncio da sala: marca, versão e minijogo (6 bytes) | UDP multicast, grupo `239.255.42.99`, porta 50000 | duas vezes por segundo, enquanto a sala está aberta | `net/rooms.py` |
| O lobby: quem é quem, os «sim» e o começo de cada partida | TCP, porta 50001 | uma mensagem por acontecimento | `net/lobby.py`, `net/link.py` |
| A semente da arena da Pinta | TCP, dentro do `START` do lobby | uma vez por partida | `net/lobby.py` |
| O lançamento do convidado na petanca | TCP, a mesma ligação | um por vez | `petanque/room.py` |
| As teclas do convidado | UDP, numa porta que o sistema escolhe | um datagrama por tick | `net/remote_commands.py` |
| A fotografia de cada tick, do anfitrião | UDP, a mesma porta | um datagrama por tick | `net/remote_state.py` |

**Dizer:** «A rede está toda na pasta `net`, menos duas peças que são de um minijogo. Há três caminhos. As salas anunciam-se por UDP multicast, um aviso para quem estiver a ouvir. Escolhida a sala, os dois PCs ligam-se por TCP: é o lobby, onde se combinam as partidas, e o que lá passa tem de chegar sempre. Durante a partida, as teclas e as fotografias vão por UDP, 60 por segundo, porque, se uma se perde, a seguinte substitui-a. Cada valor da rede é uma constante no topo do seu ficheiro. A regra vem da P8 (p.20): UDP sempre que se possa, TCP quando a mensagem tem de chegar.»

**Perceber:**

- **TCP** (P8 pp.11 e 14–17): uma ligação entre dois PCs, como uma chamada telefónica. Tudo chega, pela ordem, ou a ligação cai. Se um pedaço se perde, o TCP manda-o outra vez e segura o que vem atrás até ele chegar.
- **UDP** (P8 p.11): mensagens soltas, os **datagramas**, como postais. Cada um pode perder-se, chegar duas vezes ou fora de ordem, mas nenhum espera por outro.
- **Multicast** (P8 p.4): um datagrama mandado para um grupo, que recebe quem se juntou ao grupo. O **unicast** vai para um PC só; o **broadcast**, para todos os PCs da rede, mesmo os que não querem saber.
- **Anfitrião e convidado:** quem cria a sala é o anfitrião e corre a simulação; quem a procura é o convidado (ADR 0026).
- **Porta:** um número que diz a que programa do PC vai a mensagem. As salas usam a 50000 e o lobby a 50001; a porta UDP da partida é o sistema que a escolhe, e o lobby diz ao outro PC qual é.

<a id="p8-salas"></a>
## 2. As salas

**Abrir:** `party/net/rooms.py` (Ctrl+P, `net/rooms`), linhas 15 a 24.

```python
GROUP: str = "239.255.42.99"  # class D (P8 p.4), in the local scope 239.255.0.0/16 (RFC 2365)
PORT: int = 50000
TTL: int = 1  # the first router drops the announcement, so it stays on this network (P8 p.10)
ANY_INTERFACE: str = "0.0.0.0"  # the system picks the network card; only when the PC lists none
MAGIC: bytes = b"TPJR"  # first in every announcement: datagrams of other programs are ignored
ANNOUNCEMENT: struct.Struct = struct.Struct("!4sBB")  # magic, version, minigame: 6 bytes
MAX_DATAGRAM: int = 65535  # bytes: no UDP datagram is bigger, so none fails to fit the buffer
MAX_READS_PER_FRAME: int = 32  # a flood on the port cannot hold the loop; the rest waits a frame
ANNOUNCE_INTERVAL_NS: int = NANOSECONDS_PER_SECOND // 2
ROOM_TIMEOUT_NS: int = 5 * NANOSECONDS_PER_SECOND  # above the 3 s gap seen on the hotspot (ADR 0007)
```

**Dizer:** «Quem cria a sala manda, duas vezes por segundo, um datagrama de 6 bytes para um grupo multicast: a marca `TPJR`, a versão do jogo e o minijogo. O outro PC junta-se ao grupo e faz a lista das salas que ouve. O IP do anfitrião não vai no anúncio: o convidado lê-o do próprio datagrama, que diz de onde veio. É por isso que ninguém escreve IPs. Uma sala calada durante 5 s sai da lista. Para mudar, mexe-se aqui: o `ANNOUNCE_INTERVAL_NS` é o ritmo dos anúncios e o `ROOM_TIMEOUT_NS` o prazo. O prazo é de 5 s porque, no ensaio no hotspot de um telemóvel, a descoberta mais lenta levou 3 s; com menos, a sala piscava na lista.»

**Perceber:**

- `239.255.42.99` é um endereço de classe D, a dos grupos multicast (P8 p.4), na gama reservada às redes locais.
- `TTL = 1`: o primeiro router deita o datagrama fora, por isso o anúncio nunca sai da rede local (P8 p.10).
- `struct.Struct("!4sBB")` é o formato binário do anúncio: `!` é a ordem de rede, `4s` são 4 bytes de texto e cada `B` é um byte, de 0 a 255 (P8 p.20; [bases.md, Bytes e struct](../../bases.md#bytes-e-struct)).
- O anúncio sai por todas as placas de rede do PC (`RoomAnnouncer.update`, linha 142). Um PC com WSL, Hyper-V ou VPN tem placas virtuais, e o sistema podia escolher uma delas: a sala ficava invisível, sem erro nenhum.
- Os sockets das salas não esperam: o ecrã lê-os uma vez por frame, dentro do ciclo de jogo, sem thread (`RoomFinder.update`, linha 207).
- Um datagrama que não seja um anúncio, ou um anúncio de outra versão, deita-se fora (`unpack_announcement`, linha 32), e essa sala não aparece na lista.
- O ecrã de «Procurar sala» mostra todas as salas que ouve, com o minijogo e o IP de cada uma. O ecrã de «Criar sala» mostra os IPs do anfitrião.

<a id="p8-lobby"></a>
## 3. O lobby e a versão

**Abrir:** `party/net/lobby.py` (Ctrl+P, `net/lobby`), linhas 34 a 50; depois a linha 24.

```python
class MessageType(IntEnum):
    """The first byte of every message: it says what the message is, and so how long it is."""

    JOIN = 1  # guest to host: who is connecting, and where it takes the host's datagrams
    WELCOME = 2  # host to guest: the guest is in; what the room plays, and where to send datagrams
    READY = 3  # both ways: this player said yes ("Começar", or "Revanche")
    START = 4  # host to guest: both said yes; the number and the seed of the match that begins
    LEAVE = 5  # both ways: this player left the room
    THROW = 6  # guest to host: the petanque's guest let go of a throw, with the aim and charge it saw


# One fixed layout per type, in network byte order, the type byte included (P8 p.20: binary).
JOIN: struct.Struct = struct.Struct("!B4sBH")  # type, magic, version, guest's UDP port: 8 bytes
WELCOME: struct.Struct = struct.Struct("!BBH")  # type, minigame, host's UDP port: 4 bytes
START: struct.Struct = struct.Struct("!BBI")  # type, match number, seed: 6 bytes
THROW: struct.Struct = struct.Struct("!BBff")  # type, match number, aim, charge: 10 bytes
ONLY_TYPE: struct.Struct = struct.Struct("!B")  # READY and LEAVE: the type says it all, 1 byte
```

**Dizer:** «Escolhida a sala, o convidado liga-se por TCP à porta 50001 do anfitrião. A conversa tem seis mensagens, e o primeiro byte de cada uma diz qual é e, por isso, quantos bytes tem. O convidado apresenta-se com o `JOIN`: a marca, a versão e a porta UDP onde quer receber. O anfitrião responde com o `WELCOME`: o minijogo e a sua porta UDP. Cada jogador carrega no Enter, e vai um `READY`. Quando os dois disseram que sim, o anfitrião, que é o árbitro, escolhe o número da partida, sorteia a semente e manda o `START`. Vai por TCP porque cada mensagem tem de chegar, uma vez e pela ordem. Quando muda o formato de uma mensagem ou de uma fotografia, sobe-se a `VERSION`, na linha 24: um jogo de outra versão não vê as salas deste nem consegue entrar.»

**Perceber:**

- `IntEnum` é uma lista de nomes com números (`JOIN = 1`); o número é o primeiro byte da mensagem ([bases.md, Enum, IntEnum e IntFlag](../../bases.md#enum-intenum-e-intflag)).
- No `!B4sBH`, o `H` são 2 bytes sem sinal, de 0 a 65535: o tamanho de uma porta. O `I` do `START` são 4 bytes, a semente; os `f` do `THROW` são números com vírgula de 4 bytes.
- O TCP entrega bytes, não mensagens: uma leitura pode trazer meia mensagem, ou duas e um bocado. O `MessageReader` (linha 192) guarda os bytes e só entrega mensagens inteiras, pelo tamanho que o primeiro byte diz (P8 Expanded p.25).
- Ler do TCP espera até chegar alguma coisa. Para o jogo não parar, quem espera é uma thread (`TcpLink`, `net/link.py`, linha 29), que põe o que chega numa fila; o ciclo de jogo esvazia a fila uma vez por frame. É a Event Queue da P4 (pp.34–35; [bases.md, Filas e threads](../../bases.md#filas-e-threads-deque-simplequeue-e-thread)).
- O lobby é uma pequena máquina de estados: a ligar, dentro da sala, numa partida. Uma ligação TCP também tem estados (P8 p.15). Cada mensagem confere-se com o estado; uma fora de sítio quer dizer que o outro lado não é este jogo, e o lobby fecha (`case _:`, linha 489).
- O anfitrião é o árbitro: só ele começa partidas, por isso os dois nunca discordam do número (`HostLobby`, linha 457).
- Depois da ligação, o outro lado tem 5 s para se apresentar (`JOIN_TIMEOUT_NS`, linha 31). Um programa de outro tipo que se ligue e fique calado é posto fora.
- A história da versão está no comentário por cima dela (linhas 21 a 23): a 3 trouxe a semente no `START`, a 4 os lançamentos da petanca, a 6 cortou bits de eventos. As salas usam a mesma versão: o `rooms.py` importa-a daqui (linha 13).

<a id="p8-partida"></a>
## 4. A partida: teclas e fotografias por UDP

**Abrir:** `party/net/remote_match.py` (Ctrl+P, `remote_match`), linhas 104 a 115.

```python
    def advance(self, frame_ns: int) -> int:
        """Read the guest's datagrams, run the frame's ticks and send their states; returns how
        many ticks ran. The match goes on after its end, so the end reaches the guest even if some
        states are lost (ADR 0031)."""
        received = self._port.receive()
        for datagram in received:
            self._guest.receive(datagram)
        self._silence.update(bool(received), frame_ns)
        ticks = self._loop.advance(frame_ns)
        for state in self._loop.frame_states:
            self._port.send(self._sender.datagram(state))
        return ticks
```

**Dizer:** «Na partida, o anfitrião é a autoridade: corre o minijogo como contra a IA. O jogador do outro PC é só mais um controlador, o `NetworkController`, no lugar onde estaria a IA. Em cada frame, o anfitrião lê os datagramas do convidado, corre os ticks que o frame vale e manda a fotografia de cada tick num datagrama. O convidado não corre o minijogo: manda as suas teclas, um datagrama por tick, e desenha as fotografias que recebe. Vai tudo por UDP porque, em tempo real, uma fotografia atrasada já não interessa: a seguinte substitui-a. Os valores a mudar estão no topo de cada ficheiro: o atraso do desenho do convidado, o silêncio que conta como ligação caída e a janela de repetição das teclas.»

**Perceber:**

- **Autoridade** (P8 Expanded p.30): o cliente propõe, o servidor decide e publica. Há uma só versão da verdade, a do anfitrião (ADR 0026).
- As teclas do convidado vão repetidas: cada datagrama leva os comandos do último segundo (`RESEND_TICKS`, `remote_commands.py`, linha 13). Perder um datagrama custa um tick, porque o seguinte traz o mesmo. Cada comando leva o seu tick, por isso o anfitrião aplica cada um uma vez só (`_take`, linha 112).
- O convidado desenha 3 ticks atrás da fotografia mais nova, 50 ms (`PLAYOUT_DELAY_TICKS`, `remote_state.py`, linha 12). Assim, duas fotografias perdidas seguidas não se notam.
- O UDP não tem ligação que caia. Se o outro PC não manda nada durante 3 s, conta como queda (`PEER_SILENCE_NS`, `remote_match.py`, linha 18). Quanto tempo conta é uma decisão nossa, como diz a P8 Expanded p.43.
- Cada datagrama começa com o número da partida, num byte (`net/match.py`, linha 5). Na revanche, os ticks voltam a 0; sem o número, um datagrama atrasado da partida anterior baralhava a nova.
- Em rede não há pausa, porque o relógio do outro PC não para (ADR 0031). O Esc abre o menu da sala, e a partida continua por baixo.
- Tamanhos das fotografias: 51 bytes no hóquei, 110 na petanca e 1467 na Pinta, quase um datagrama Ethernet inteiro (MTU de 1500 bytes, P8 p.7). Por isso a Pinta manda só as casas do chão que mudaram, e o chão inteiro uma vez por segundo (`paint/codec.py`): 300 bytes em média, contra 1468 (medido a 1 dez, em `docs/defesa/p08_rede.md`).
- No convidado, o F3 mostra no canto de cima, à esquerda, duas linhas com seis números do desenho. A primeira, da partida toda: quantas vezes a imagem parou, esperou e saltou à frente, e quantas fotografias chegaram tarde. A segunda, do primeiro segundo: quantas paragens começaram nele e quantos ticks a imagem esteve parada nelas.

<a id="p8-semente-lancamento"></a>
## 5. A semente da Pinta e o lançamento da petanca

**Abrir:** `party/net/lobby.py`, linhas 495 a 500; depois `party/minigames/petanque/room.py` (Ctrl+P, `petanque/room`), linhas 28 a 36.

```python
    def _start_if_both(self) -> None:
        if self.local_ready and self.remote_ready:
            number, seed = self._numbers.next(), self._draw_seed()
            if self._send(Start(number, seed)):
                self.throws.clear()  # nothing of the match before carries into this one
                self._begin(number, seed)
```

```python
    def poll(self, tick: int, state: PetanqueState) -> list[Command]:
        """The keyboard's commands for `tick`, unchanged; and the throw, if one of them lets go."""
        commands = self._keyboard.poll(tick, state)
        if state.phase is not Phase.AIMING or state.thrower != self._seat:
            self._sent = False
        elif not self._sent and any(isinstance(command, Release) for command in commands):
            self._send(state.aim, state.charge)
            self._sent = True
        return commands
```

**Dizer:** «Dois minijogos usam o TCP também na partida. Na Pinta, a arena sai de uma semente. Quando os dois dizem que sim, o anfitrião sorteia-a e manda-a no `START`; os dois PCs geram a mesma arena a partir dela, e os blocos nunca viajam. Para mudar a forma de sortear, é o `draw_seed`, na linha 466. Na petanca, o lançamento do convidado vai por TCP, com a mira e a carga que o ecrã dele mostrava quando largou o Espaço. Pelo UDP, o anfitrião lançaria com a carga que tivesse quando o `Release` chegasse, e a carga sobe a cada tick, por isso um atraso dava outra força. Pelo TCP, o lançamento chega uma vez e inteiro, e o que o convidado vê é o que lança.»

**Perceber:**

- A semente são 4 bytes. Mandar a arena custava cerca de 1200 bytes a mais por fotografia, que deixava de caber num datagrama (ADR 0046). A paragem 6 explica como a arena sai da semente.
- O convidado precisa da semente antes da primeira fotografia, para montar a fotografia do tick 0 (`paint_in_room`, `matches.py`, linha 246). Depois, cada fotografia leva a semente também, e o desenho gera os blocos a partir dela.
- Contra a IA, a semente sorteia-se noutro sítio: `matches.py`, linha 50.
- O `ThrowSender` embrulha o teclado do convidado. As teclas continuam a ir por UDP, para o anfitrião ver a mira a rodar e a carga a subir; ao largar, vai também o `THROW` pelo lobby, um por vez.
- No anfitrião, o lançamento entra numa fila, a `ThrowInbox` (`lobby.py`, linha 221), e a simulação tira um por tick. Lá, o `Release` do convidado não lança nada (`petanque/simulation.py`, linha 313).
- Um `THROW` de uma partida anterior ignora-se, porque leva o número da partida (`lobby.py`, linha 487).
- Em rede, a petanca não tem desfazer: os dois PCs teriam de concordar (`matches.py`, linha 260; ADR 0054).

## Experimenta

Como ver a rede num só PC: dois terminais, duas janelas. Em cada terminal, na raiz do repositório e com o `.venv` ativo, corre-se `python -m party`. Numa janela escolhe-se o minijogo e «Criar sala»; na outra, «Procurar sala». A sala aparece na lista, com o IP deste PC, e joga-se uma janela contra a outra. Para pôr frente a frente duas versões do jogo, abre-se a 1.ª janela antes de mudar o código e a 2.ª depois: cada janela corre o código que havia quando arrancou. No fim, desfaz-se a mudança, como na paragem 1.

1. **Uma sala que sai mais depressa da lista.** Em `net/rooms.py`, linha 24: `ROOM_TIMEOUT_NS: int = 2 * NANOSECONDS_PER_SECOND`. Cria-se a sala numa janela, procura-se na outra e fecha-se a do anfitrião: a sala sai da lista ao fim de 2 s, em vez de 5. Falha 1 teste, o que confirma que o prazo é maior do que os 3 s que um anúncio levou a chegar no hotspot do telemóvel (ADR 0007). O teste não confere código: guarda essa medição. Num só PC os anúncios chegam logo, por isso aqui nada pisca; no hotspot, a sala aparecia e desaparecia da lista.
2. **A mesma arena em todas as partidas em rede.** Em `lobby.py`, linha 466: `draw_seed: Callable[[], int] = lambda: 7,`. Numa sala da Pinta, cada partida e cada revanche têm a mesma arena. Contra a IA nada muda, porque essa semente sorteia-se no `matches.py`, linha 50 (a paragem 6 tem essa receita). Todos os testes passam.
3. **Duas versões que não se veem.** Abre-se a 1.ª janela e cria-se a sala. Depois, em `lobby.py`, linha 24: `VERSION: int = 7`, e abre-se a 2.ª janela, que procura salas. A sala nunca aparece: o anúncio leva a versão 6, e a janela nova deita-o fora. Falha 1 teste, de propósito. Guarda o par formado pelos tamanhos das três fotografias e pela versão. Quem muda o formato de uma fotografia é obrigado a subir a versão, e quem sobe a versão é obrigado a confirmar o formato. Aqui subiu a versão sem mudar o formato.
4. **Duas portas do lobby diferentes.** Abre-se a 1.ª janela e cria-se a sala. Depois, em `link.py`, linha 13: `LOBBY_PORT: int = 50002`, e abre-se a 2.ª janela, que procura salas. A sala aparece, porque o anúncio não leva a porta do lobby, mas, ao entrar, o ecrã diz «Não deu para entrar.»: a janela nova liga-se à 50002, e a antiga está à escuta na 50001. É por isso que os dois PCs têm de ter o mesmo código (ADR 0029). Com as duas janelas abertas depois da mudança, tudo funciona. Todos os testes passam.

## Perguntas

<a id="p8-tcp-udp"></a>
**★ 1. O que vai por TCP e o que vai por UDP? Porquê?**

<details><summary>Resposta</summary>

Por TCP vai o lobby (`JOIN`, `WELCOME`, `READY`, `START`, `LEAVE`), com a semente da Pinta dentro do `START`, e o lançamento do convidado na petanca (`THROW`). São mensagens raras que têm de chegar todas, uma vez e pela ordem, e o TCP garante isso. Por UDP vão os anúncios das salas, as teclas do convidado e as fotografias do anfitrião, 60 por segundo. Em tempo real, um datagrama perdido é logo substituído pelo seguinte; pelo TCP, um pedaço perdido segurava todos os que vêm atrás até ser reenviado, e a imagem parava. É a regra da P8 p.20: UDP sempre que se possa, TCP quando a fiabilidade é exigida (ADR 0026).

</details>

<a id="p8-salas-pergunta"></a>
**★ 2. Como é que o convidado encontra a sala sem escrever o IP?**

<details><summary>Resposta</summary>

O anfitrião manda, duas vezes por segundo, um anúncio de 6 bytes para o grupo multicast `239.255.42.99`, porta 50000 (`net/rooms.py`, linhas 15 e 16). O convidado junta-se ao grupo e recebe os anúncios. O IP não vai no anúncio: cada datagrama recebido diz de onde veio, e é esse o IP do anfitrião. O anúncio tem `TTL = 1`, por isso fica na rede local (P8 p.10). Multicast e não broadcast porque o broadcast obrigava todos os PCs da rede a ler cada anúncio para o deitar fora (ADR 0028).

</details>

<a id="p8-autoridade"></a>
**★ 3. Em rede, quem corre o jogo? O convidado também simula?**

<details><summary>Resposta</summary>

Só o anfitrião corre o minijogo: é a autoridade (P8 Expanded p.30; ADR 0026). O convidado manda as suas teclas e desenha as fotografias que recebe. No anfitrião, o jogador do outro PC é um controlador como o teclado e a IA, o `NetworkController` (`remote_commands.py`, linha 75), por isso nenhum minijogo sabe que há rede. A alternativa era o lockstep, em que os dois PCs simulam e só trocam teclas: exigia que a física desse o mesmo resultado nos dois, bit a bit, e parava os dois sempre que as teclas do outro se atrasassem.

</details>

<a id="p8-perda"></a>
**★ 4. O que acontece quando se perde um datagrama?**

<details><summary>Resposta</summary>

Quase nada. Nas teclas, cada datagrama do convidado repete os comandos do último segundo, por isso o seguinte traz o que se perdeu (`RESEND_TICKS`, `remote_commands.py`, linha 13). Nas fotografias, o convidado desenha 3 ticks atrás da mais nova (`PLAYOUT_DELAY_TICKS`, `remote_state.py`, linha 12), e duas perdidas seguidas não se notam. Na Pinta, cada casa que muda vai em 8 datagramas seguidos, e o chão inteiro vai uma vez por segundo. Se nada chega durante 3 s, conta como ligação caída.

</details>

<a id="p8-petanca"></a>
**★ 5. Porque é que o lançamento da petanca vai por TCP, se o resto da partida vai por UDP?**

<details><summary>Resposta</summary>

Porque um lançamento é um acontecimento único e a força depende do tempo. A carga sobe a cada tick em que o Espaço está carregado. Pelo UDP, o anfitrião lançava com a carga que tivesse quando o `Release` lhe chegasse, e com atraso saía outra força. Por isso, ao largar, o convidado manda por TCP a mira e a carga que o seu ecrã mostrava (`ThrowSender.poll`, `petanque/room.py`, linha 28), e o anfitrião lança exatamente isso. A mira a rodar e a carga a subir continuam por UDP, para o anfitrião as ver (ADR 0054). A petanca não é de tempo real, por isso a meia ida e volta do TCP não se sente.

</details>

**6. Como é que os dois PCs têm a mesma arena na Pinta?**

<details><summary>Resposta</summary>

A arena sai de uma semente: o mesmo número dá sempre a mesma arena. Quando os dois dizem que sim, o anfitrião sorteia a semente (`draw_seed`, `lobby.py`, linha 466) e manda-a no `START`, por TCP. Os dois montam a simulação com ela. Viajam 4 bytes, e nunca os blocos. Ver também a [paragem 6](06_pinta.md#p6-semente).

</details>

**7. Para que serve a versão do protocolo, e quando se sobe?**

<details><summary>Resposta</summary>

Para dois jogos que não se entendem não jogarem juntos. A `VERSION` (`lobby.py`, linha 24) vai no anúncio das salas e no `JOIN`. Um anúncio de outra versão deita-se fora, e um `JOIN` de outra versão fecha a ligação. Sobe-se sempre que muda o formato de uma mensagem ou de uma fotografia. Sem isso, um PC com o jogo antigo entrava na sala e lia os bytes de outra maneira: o ecrã ficava parado ou mostrava lixo.

</details>

**8. Onde se mudam as portas?**

<details><summary>Resposta</summary>

A das salas é o `PORT` de `net/rooms.py` (linha 16), 50000; a do lobby é o `LOBBY_PORT` de `net/link.py` (linha 13), 50001. A porta UDP da partida não é fixa: o sistema escolhe uma livre, e o lobby diz ao outro PC qual é (`JOIN` e `WELCOME`). Os dois PCs têm de ter o mesmo código, porque o anúncio não leva a porta do lobby (ADR 0029).

</details>

**9. Porque é que o lobby usa uma thread e as salas não?**

<details><summary>Resposta</summary>

Porque ler do TCP espera, e o `connect` do convidado pode levar até 5 s a falhar. Se o ciclo de jogo esperasse, o jogo parava. Por isso o `TcpLink` (`net/link.py`, linha 29) tem uma thread que espera por ele e põe o que chega numa fila, que o ciclo de jogo esvazia uma vez por frame (Event Queue, P4 pp.34–35). Os sockets UDP das salas e da partida não esperam: lê-se o que já chegou, até um máximo por frame, e segue-se (P8 Expanded p.28). Sem thread, não há nada partilhado entre threads.

</details>

**10. Como é que o jogo sabe que o outro PC saiu?**

<details><summary>Resposta</summary>

De três maneiras. Quem sai, pelo menu ou fechando a janela, manda um `LEAVE` pelo lobby, e o outro mostra «O outro jogador saiu.». Fechar a janela também conta como sair: o `run` acaba sempre no `session.leave()` (`app.py`, linha 308). Se o programa morre sem passar por aí (fechado no Gestor de Tarefas, por exemplo), o sistema fecha a ligação TCP, e o outro lê o fim da ligação: «A ligação caiu.» (`net/link.py`, linha 108). Se a rede cai, nenhum dos dois sabe nada pelo TCP, mas a partida deixa de receber datagramas: ao fim de 3 s de silêncio, conta como queda, e a mensagem é a mesma (`PEER_SILENCE_NS`, `remote_match.py`, linha 18).

</details>

**11. Para que serve o número da partida?**

<details><summary>Resposta</summary>

Para separar os datagramas de duas partidas seguidas. Na revanche, os ticks voltam a 0. Um datagrama atrasado da partida anterior, com ticks altos, parecia mais novo do que os da partida nova e calava o convidado. Por isso cada datagrama começa com o número da partida, num byte (`net/match.py`, linha 5), e o anfitrião, que é quem o escolhe, nunca repete o da partida anterior.

</details>

**12. Porque é que o convidado desenha com 50 ms de atraso? Dá para tirar?**

<details><summary>Resposta</summary>

O atraso é uma reserva: com 3 ticks de folga, a próxima fotografia quase sempre já chegou quando é precisa, e duas perdidas seguidas não se notam. Muda-se no `PLAYOUT_DELAY_TICKS` (`remote_state.py`, linha 12). Com 1, o taco do convidado aparece mais cedo, mas cada fotografia perdida ou atrasada dá um solavanco. Foi a escolha do ADR 0027.

</details>

**13. O convidado prevê o seu próprio movimento?**

<details><summary>Resposta</summary>

Não. Desenha só o que o anfitrião manda, por isso vê o seu taco com algum atraso: a ida e volta da rede, mais a espera dos ticks e a reserva de 50 ms. Nas contas com as medianas medidas no hotspot (ADR 0007), dá 84 a 117 ms entre a tecla e o ecrã. A previsão no cliente ficou de fora e não está nos slides: a P8 p.21 só a lista entre os temas de investigação (ADR 0026).

</details>

**14. Porque é que a Pinta manda só o que mudou, e o hóquei manda tudo?**

<details><summary>Resposta</summary>

Pelo tamanho. A fotografia inteira da Pinta tem 1467 bytes, quase o máximo de um datagrama Ethernet (1472 de conteúdo, MTU de 1500, P8 p.7): qualquer campo novo passava o limite, e um datagrama maior parte-se em bocados, e perder um bocado é perder tudo. Mandar só as casas que mudaram é a outra regra da P8 p.20, e dá 300 bytes em média. A do hóquei tem 51 bytes: as diferenças poupavam quase nada e complicavam. A rede deixa cada minijogo escolher o seu codec (`StateCodec`, `remote_state.py`, linha 43).

</details>

**15. Isto funciona pela Internet?**

<details><summary>Resposta</summary>

Não. Os anúncios têm `TTL = 1` e não passam do primeiro router, e o jogo não tem onde escrever um IP. Foi o objetivo do M2: jogar entre dois PCs da mesma rede sem escrever IPs. Para a Internet faltava, pelo menos, uma forma de dar o endereço e de passar os routers de casa (NAT), que não está na matéria.

</details>

**16. Como se testa a rede sem dois PCs?**

<details><summary>Resposta</summary>

De duas formas. Os testes montam dois jogos inteiros, cada um com uma rede de mentira, e passam os datagramas de um para o outro em cada frame: jogam do lobby à revanche, saem a meio e cortam a rede durante 3 s, sem nenhum socket (`tests/test_app.py`). E dá para abrir o jogo duas vezes no mesmo PC: uma janela cria a sala, a outra procura-a, como na secção «Experimenta». Num só PC, os datagramas não se perdem nem se atrasam. Por isso jogámos também em dois PCs reais, a 7 dez, no hotspot de um telemóvel (issue #23): a sala apareceu sem escrever IPs, e os três minijogos jogaram-se com partida inteira, revanche e saída. É esse ensaio que mede o que um só PC não mostra: a ida e volta e as perdas do Wi-Fi.

</details>

**17. O que se faz quando os eventos chegam em rajada?**

<details><summary>Resposta</summary>

Os eventos podem chegar mais depressa do que o jogo os trata. A P7 Expanded p.23 pede uma decisão conforme o que querem dizer: das posições do rato basta a última; os resultados do jogo nunca se perdem; e o trabalho por frame tem limite. No jogo não há rato nem rajadas: um frame publica no máximo um golo por lugar e um fim. Na rede há limites: a partida lê até 30 datagramas por frame (`MAX_READ_PER_FRAME`, `net/datagrams.py`, linha 15), a procura de salas até 32 anúncios (`net/rooms.py`, linha 22), e se a fila do lobby passar de 16 mensagens a ligação acaba (`MAX_QUEUED`, `net/link.py`, linha 22).

</details>
