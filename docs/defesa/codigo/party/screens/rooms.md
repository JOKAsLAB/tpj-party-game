# `party/screens/rooms.py`

**Em resumo:** os ecrãs de uma sala antes da partida: criar sala, procurar sala, entrar numa sala e o lobby, onde os dois dizem «sim». Nenhum tem menu: cada um mostra um título e umas linhas no painel dos menus. Os ecrãs de criar e de procurar sala abrem a rede quando se entra neles e fecham-na quando se sai, e todos partilham a mesma sala, que recebem no construtor.

## O código, bloco a bloco

### Importações e constantes

**Problema:** a lista das salas e a dos IPs deste PC têm de caber na janela, e os ecrãs leem a rede sem tocar num socket.

```python
MAX_ROOMS_SHOWN: int = 6  # rooms listed at most; with more, a line says how many are left out
MAX_ADDRESSES_SHOWN: int = 3  # this PC's IPs on the host's screen, one per line: Wi-Fi and a few virtual
```

- Do pacote da rede, o ficheiro importa só o que os ecrãs leem: o `LobbyEvent` ([`lobby.md`](../net/lobby.md)), a `Room` e as duas redes das salas ([`rooms.md`](../net/rooms.md)), e o `Listener` e a `RoomSession` ([`session.md`](../net/session.md)). Nenhum ecrã toca num socket.
- **Os dois limites** (6 salas e 3 IPs) guardam o painel dentro da janela, com a letra de 48 px. Um teste confirma que cabe (`tests/test_screens_rooms.py`).
- Os textos destes ecrãs (títulos, esperas, falhas e dicas) estão em [`texts.md`](texts.md).

### O painel sem menu: `PanelScreen`

**Problema:** quatro ecrãs não são menus: mostram um título, umas linhas e a dica de como sair, e só redesenham quando o texto muda. Sem uma base comum, cada um repetia o desenho e a tecla Esc.

```python
class PanelScreen(Screen, ABC):
    """A screen with no menu: a title, a few lines, and a last one that says how to leave, on the
    menus' panel. Esc goes back. Each subclass says what the lines are (`_text`) and when they
    changed (`_version`); the panel is made again only then. A subclass whose first lines can be
    chosen says how many (`_choices`) and which one is (`_chosen_line`); the panel has those lines
    in both colours, so moving the choice renders nothing."""

    __slots__ = ("_title", "_hint", "_panel", "_shown")

    def __init__(self, title: str, hint: str = BACK_HINT) -> None:
        self._title: str = title
        self._hint: str = hint
        self._panel: MenuPanel | None = None  # made on the first draw, and on each change
        self._shown: int = 0  # the `_version` the panel shows

    def enter(self) -> None:
        self._panel = None

    def key_down(self, key: int) -> FlowEvent | None:
        if key == BACK_KEY:
            interface_sound(Sound.MENU_BACK)
            return FlowEvent.BACK
        return None

    def draw(self, surface: pygame.Surface) -> None:
        draw_menu_background(surface)
        version = self._version()
        if self._panel is None or version != self._shown:
            self._panel = MenuPanel(self._title, (*self._text(), self._hint), self._choices())
            self._shown = version
        self._panel.choose(self._chosen_line())
        draw_panel(surface, self._panel, centred(surface.get_height(), self._panel.node.size[1]))
```

- Entrou com a #19. Até aí, este desenho vivia no `RoomScreen`, a base dos dois ecrãs das salas. Os dois ecrãs novos (a entrar e o lobby) mostram o mesmo painel sem abrirem rede nenhuma. O desenho subiu para uma base própria, e o `RoomScreen` ficou só com a rede.
- Herda do `Screen` e do `ABC`: é uma classe abstrata, um molde incompleto de que não se cria nenhum objeto, só das filhas ([bases: Herança e classes abstratas](../../../bases.md#herança-e-classes-abstratas)).
- `hint` é a última linha, a que diz como sair. Por omissão é «Esc: voltar»; o lobby passa a sua.
- O `enter` apaga o painel, e cada visita monta-o de novo.
- Sem opções, só o Esc faz alguma coisa: soa a `MENU_BACK`, devolve `BACK`, e a tabela diz para onde se volta.
- **O painel só se refaz quando o texto muda:** na primeira vez (`_panel` a `None`) ou quando a `_version` deixa de ser a que o painel mostra (`_shown`). Escrever texto cria imagens novas, como nos menus.
- O `(*self._text(), self._hint)` faz um tuplo com as linhas e a dica no fim: o `*` espalha as linhas lá dentro, como espalha os argumentos de uma função ([bases: Funções](../../../bases.md#funções)).
- O `_choices()` diz ao painel quantas das primeiras linhas se escolhem. O `choose(self._chosen_line())`, em cada frame, passa-lhe a escolhida; sem linhas para escolher, não faz nada.
- O painel fica centrado na janela: o `centred` dá a altura, e o `draw_panel` centra na horizontal.
- Por baixo do painel fica o fundo dos menus, como no `MenuScreen` ([`draw_menu_background`](screen.md#o-fundo-dos-menus-draw_menu_background)). Os dois desenham o fundo cada um à sua maneira (o menu no `_draw_under`, o painel no `draw`), e por isso um teste confirma o fundo nos dois.

**Problema:** o `draw` precisa de saber, de cada ecrã, o texto, se mudou, quantas linhas se escolhem e qual está escolhida, e a maior parte dos ecrãs só tem texto.

```python
    @abstractmethod
    def _text(self) -> Sequence[str]:
        """The lines, above the one that says how to leave."""

    def _version(self) -> int:
        """A number that changes when `_text` or `_choices` would; they never change, unless a
        subclass says otherwise."""
        return 0

    def _choices(self) -> int:
        """How many of the first lines can be chosen: none, unless a subclass says otherwise."""
        return 0

    def _chosen_line(self) -> int:
        """Which of the lines that can be chosen is; always below `_choices`, or 0 with none."""
        return 0
```

- São os quatro ganchos que as filhas preenchem. O `_text` é obrigatório (`@abstractmethod`). Os outros três têm resposta por omissão: o texto nunca muda, e nenhuma linha se escolhe.
- É o *Template Method* do menu outra vez (fora dos slides): o `draw` tem os passos fixos, e cada filha diz só o que é seu. O ecrã «A entrar» e o lobby preenchem o `_text` e o `_version`. Na lista de salas, o `_text` vem do `RoomScreen`, e a lista preenche os outros três.

### A base das salas: `RoomNetwork` e `RoomScreen`

**Problema:** os dois ecrãs das salas abrem a rede ao entrar, fecham-na ao sair e dizem «Sem rede» quando ela falha. Só diferem no que mostram.

```python
class RoomNetwork(Protocol):
    """What a room's screen needs from its part of the network: the frame's time, and the end."""

    def update(self, frame_ns: int) -> None: ...

    def close(self) -> None: ...

...

class RoomScreen[N: RoomNetwork](PanelScreen):
    """A screen with the network on only while it is on: `enter` opens it and `exit` closes it (P5
    p.19), so leaving by Esc or by closing the window never leaves a socket open. If the network
    does not open, or fails later, the screen says there is none. Each subclass says what the
    network shows (`_lines`)."""

    __slots__ = ("_open", "_network")

    def __init__(self, title: str, open_network: Callable[[], N]) -> None:
        super().__init__(title)
        self._open: Callable[[], N] = open_network
        self._network: N | None = None  # None off this screen, or with no network

    @property
    def network(self) -> N | None:
        """The open part of the network, or None off this screen or with no network."""
        return self._network

    def enter(self) -> None:
        super().enter()
        try:
            self._network = self._open()
        except OSError:
            self._network = None

    def exit(self) -> None:
        if self._network is not None:
            self._network.close()
            self._network = None
```

- No ficheiro, o `PanelScreen` fica entre o `RoomNetwork` e o `RoomScreen`; o `...` marca o corte.
- O `RoomNetwork` é um contrato (`Protocol`): o ecrã só precisa de dar o tempo do frame à rede (`update`) e de a fechar (`close`). O `RoomAnnouncer` e o `RoomFinder` de [`rooms.md`](../net/rooms.md) cumprem-no sem herdar dele ([bases: Protocol](../../../bases.md#protocol-contrato-sem-herança)). O ecrã depende do contrato, e não das classes da rede.
- `RoomScreen[N: RoomNetwork]` é genérica ([bases: Genéricos](../../../bases.md#genéricos)). O `N` é o tipo da rede de cada ecrã: no anfitrião é o `RoomAnnouncer`, em quem procura é o `RoomFinder`. Assim, cada filha lê os atributos da sua rede (os IPs, as salas) sem perguntar que rede é.
- Herda do `PanelScreen`, que lhe dá o painel, a dica e o Esc. Continua abstrata: falta-lhe o `_lines`, que cada filha escreve. O `super().__init__(title)` e o `super().enter()` correm primeiro a parte da base.
- **Recebe a função que abre a rede, e não a rede aberta.** Um socket só se abre quando o jogador entra no ecrã. Na `app.py`, a função cria um socket verdadeiro; nos testes, cria um com o `FakeSocket` (`tests/doubles.py`).
- **O `enter` abre e o `exit` fecha**, as ações de entrada e de saída da P5 p.19. O fluxo corre o `exit` em qualquer saída: no Esc e também ao fechar a janela, que é o `QUIT` para o EXIT ([`flow.md`](../core/flow.md)). Assim nunca fica um socket aberto, nem um anfitrião a anunciar uma sala que já não existe. Cada visita abre um socket novo, e as placas de rede leem-se outra vez.
- Um `OSError` ao abrir (por exemplo, nenhuma placa de rede ligada) deixa a rede a `None`, e o painel diz «Sem rede». O jogo não rebenta.
- O `network` deixa os testes ver a rede aberta. É só de leitura.

**Problema:** a rede pode falhar a meio, com o ecrã aberto (o Wi-Fi desliga-se), e o ecrã tem de o dizer sem rebentar.

```python
    def update(self, frame_ns: int) -> FlowEvent | None:
        if self._network is not None:
            try:
                self._network.update(frame_ns)
            except OSError:
                self._fail()
        return None

    def _fail(self) -> None:
        """The network failed: all this screen opened is closed, and the panel says so."""
        self.exit()
        self._panel = None

    def _text(self) -> Sequence[str]:
        return NO_NETWORK if self._network is None else self._lines(self._network)

    @abstractmethod
    def _lines(self, network: N) -> Sequence[str]:
        """What the open network shows, above the line that says how to leave."""
```

- O `update` passa o tempo do frame à rede, que anuncia ou lê. Um `OSError` aqui quer dizer que a rede caiu a meio, e o ecrã chama o `_fail`.
- **`_fail` fecha tudo o que o ecrã abriu**, com o seu próprio `exit`, e apaga o painel, que se volta a fazer com «Sem rede». Chama o `exit` da filha, e não só o desta classe: no anfitrião, isso fecha também quem escuta e a sala. Para tentar outra vez, sai-se e volta-se a entrar. Quando o fluxo sair do ecrã, o `exit` corre outra vez e não faz nada, porque já está tudo fechado.
- `_text` é o gancho que o `PanelScreen` pede. Sem rede, as duas linhas do «Sem rede». Com rede, o que a filha disser em `_lines`.
- O `@abstractmethod` obriga cada filha a dizer o que mostra. Uma filha sem `_lines` não se deixa criar: o Python dá `TypeError`.
- O `_lines` recebe a rede já aberta, com o tipo certo (`N`). Assim, nenhuma filha tem de perguntar se a rede é `None`.

### Criar sala: `HostRoomScreen`

**Problema:** enquanto o anfitrião espera, o ecrã tem de dizer que a sala existe, receber o convidado que ligar e só passar ao lobby quando ele disser quem é. Um programa qualquer que ligue e fique calado não pode prender a sala.

```python
class HostRoomScreen(RoomScreen[RoomAnnouncer]):
    """The "Criar sala" screen: this PC announces its room while the screen is on (ADR 0028), and
    listens for the guest (ADR 0029). It shows the minigame and this PC's IP, which the other
    player sees next to the room in their list. The accept is read once per frame. The guest that
    connects has the lobby's deadline to say who it is: if it does, the flow moves to the lobby,
    and one that stays silent, or is not this game, is dropped, and the room listens again. Leaving
    the screen closes the listener, and a room that is full is no longer announced."""

    __slots__ = ("_listen", "_listener", "_session", "_taken")

    def __init__(
        self, open_announcer: Callable[[], RoomAnnouncer], listen: Callable[[], Listener], session: RoomSession
    ) -> None:
        super().__init__(HOST_TITLE, open_announcer)
        self._listen: Callable[[], Listener] = listen
        self._listener: Listener | None = None  # None off this screen, and while a guest is joining
        self._session: RoomSession = session
        self._taken: bool = False  # the lobby's port is in use: another game on this PC has a room

    def enter(self) -> None:
        super().enter()
        self._taken = False
        if self.network is not None:
            self._start_listening()

    def exit(self) -> None:
        super().exit()
        if self._listener is not None:
            self._listener.close()
            self._listener = None
        if not self._session.joined:
            self._session.leave()  # a guest that never said who it is; a joined one goes on to the lobby
```

- A rede deste ecrã é o `RoomAnnouncer`, que manda o anúncio a cada meio segundo enquanto o ecrã está aberto ([ADR 0028](../../../../decisoes/adr_0028_salas_por_multicast.md)).
- Com a #19, o ecrã recebe mais duas coisas. `listen` é a função que abre quem espera pelo convidado: no jogo, o socket TCP que escuta na porta 50001 ([`link.md`](../net/link.md)); nos testes, um de mentira. `session` é a sala deste PC, a mesma que os outros ecrãs recebem ([`session.md`](../net/session.md)).
- `_listener` é quem escuta agora. Fica a `None` fora do ecrã e enquanto um convidado está a entrar, porque quem escuta fecha-se depois do primeiro `accept`: uma sala tem um convidado.
- **O `enter`** abre o anúncio (a parte da base) e, se a rede abriu, começa a escutar. Sem rede, não escuta: ninguém encontrava a sala.
- **O `exit` fecha três coisas:** o anúncio, quem escuta e, se o convidado ainda não disse quem é, a sala. Um convidado que já entrou segue para o lobby com a sala aberta, e por isso o `exit` não a fecha nesse caso.
- O `exit` corre em todas as saídas, o Esc e o fecho da janela. É o contrato do lobby: toda a saída de uma sala chama o `leave` ([`lobby.md`](../net/lobby.md), limites).
- Ao passar para o lobby, o anúncio também fecha. Uma sala cheia deixa de aparecer na lista dos outros PCs, ao fim dos 5 s em que uma sala calada sai da lista.

**Problema:** em cada frame, o anfitrião tem de ver se chegou alguém e, se já há alguém ligado, dar-lhe o tempo para dizer quem é, sem deixar o frame do `accept` comer esse tempo.

```python
    def update(self, frame_ns: int) -> FlowEvent | None:
        super().update(frame_ns)
        if self._session.lobby is not None:
            return self._greet(frame_ns)
        if self._listener is not None:
            link = self._listener.accept()
            if link is not None:
                self._listener = None  # it closed on the accept: one guest per room
                try:
                    # The lobby's first update is the next frame's: most of this frame went by
                    # before the connection was there, and must not count for the guest's deadline.
                    self._session.host(link)
                except OSError:  # no UDP port to give the guest: this PC's network is gone
                    self._fail()
        return None

    def _greet(self, frame_ns: int) -> FlowEvent | None:
        """A guest is connected: one frame of its deadline to say who it is. One that is gone by the
        end of the frame, even if it said who it was, never opens the lobby."""
        self._session.update(frame_ns)
        if self._session.joined:
            return FlowEvent.JOINED
        if self._session.ended is not None:  # silent, gone, or not this game: the room takes another guest
            self._session.leave()
            self._start_listening()
        return None
```

- **Cada frame faz uma de duas coisas.** Se já há um convidado ligado (`session.lobby` existe), o ecrã recebe-o (`_greet`). Se não, vê se chegou alguém (`accept`).
- O `accept` lê-se uma vez por frame e não espera: devolve a ligação que chegou, ou `None`. É a forma da P8 Expanded p.28, sockets que não bloqueiam lidos uma vez por tick ([`link.md`](../net/link.md)).
- `session.host(link)` cria o lado do anfitrião do lobby, com a porta UDP deste PC. A partir daqui, o convidado tem 5 s para mandar o `Join`.
- **No frame do `accept`, o lobby não recebe `update`.** Esse frame passou quase todo antes de a ligação existir, e o tempo dele não pode contar para o prazo do convidado. O primeiro `update` é o do frame seguinte, pelo `_greet`. É um dos pontos do contrato que o passo 1 deixou aos ecrãs ([`lobby.md`](../net/lobby.md), «O contrato, e onde os ecrãs o cumprem»).
- Se este PC não tiver porta UDP para dar, o `host` dá `OSError`, e o ecrã mostra «Sem rede».
- **`_greet`** dá um frame ao lobby e olha para o resultado. Se os dois já se conhecem (`joined`), devolve `JOINED`, e a tabela leva ao lobby. Se a sala acabou (`ended`), o convidado ficou calado 5 s, saiu, ou não era este jogo: o ecrã larga-o e volta a escutar. A sala continua anunciada, à espera de outro.
- **Um convidado que entra e sai no mesmo frame não abre o lobby.** O `joined` da sala só é verdadeiro se o lobby ainda estiver aberto no fim do frame ([`session.md`](../net/session.md)). Nesse caso, o `ended` está posto, e o ecrã volta a escutar.
- Enquanto um convidado está a entrar, ninguém escuta. Um segundo convidado que ligue nesse intervalo é recusado, e o ecrã dele diz «Não deu para entrar».

**Problema:** a porta do lobby pode já estar ocupada por outro jogo neste PC, e o ecrã tem de o dizer em vez de anunciar uma sala onde ninguém entra.

```python
    def _start_listening(self) -> None:
        try:
            self._listener = self._listen()
        except OSError:  # the lobby's port is taken (ADR 0029: one host per PC)
            self._fail()  # nobody could join, so the room is not announced either
            self._taken = True

    def _text(self) -> Sequence[str]:
        return ROOM_TAKEN if self._taken else super()._text()

    def _lines(self, network: RoomAnnouncer) -> Sequence[str]:
        addresses = network.addresses[:MAX_ADDRESSES_SHOWN]
        return [MINIGAME_NAMES[network.minigame], WAITING, *(f"Este PC: {ip}" for ip in addresses)]
```

- **A porta ocupada.** A porta do lobby é fixa, a 50001, e só um programa de cada vez a pode ter (ADR 0029: um anfitrião por PC). Se outro jogo neste PC já tem uma sala, abrir quem escuta dá `OSError`. O ecrã fecha o anúncio, porque ninguém conseguia entrar numa sala assim, e diz «Este PC já tem uma sala. Fecha o outro jogo e volta.»
- O `_taken` põe-se depois do `_fail`, e o `enter` volta a pô-lo a falso: cada visita tenta outra vez.
- `_text` escolhe: a mensagem da porta ocupada, ou o texto da base, que é o «Sem rede» ou as linhas de baixo.
- `_lines` mostra o minijogo, a espera e os IPs deste PC, um por linha e no máximo três. Quem procura vê o mesmo IP ao lado da sala, e assim sabe qual é a vossa se houver outras na rede. Um PC com placas virtuais (WSL, Hyper-V) tem mais de um IP.
- O `*(... for ip in addresses)` espalha uma linha por IP dentro da lista. O `[:MAX_ADDRESSES_SHOWN]` fica com os três primeiros.

### Procurar sala: `FindRoomScreen`

**Problema:** quem procura tem de ver as salas que ouve, escolher uma com as setas e entrar com o Enter. A lista muda sozinha, e a escolha não pode saltar para outra sala quando isso acontece.

```python
class FindRoomScreen(RoomScreen[RoomFinder]):
    """The "Procurar sala" screen: the rooms heard, each with its minigame and its host's IP, in
    the order they were first heard. Up and down move the choice among the rooms shown, and Enter
    joins the chosen one: the connection starts, and the flow moves on to wait for it (ADR 0029).
    The choice is kept as the room's IP, so it stays on its room when another leaves the list."""

    __slots__ = ("_session", "_chosen_ip")

    def __init__(self, open_finder: Callable[[], RoomFinder], session: RoomSession) -> None:
        super().__init__(FIND_TITLE, open_finder)
        self._session: RoomSession = session
        self._chosen_ip: str | None = None  # None, or a room no longer shown: the first room is chosen

    def key_down(self, key: int) -> FlowEvent | None:
        if self._choices():
            if key in UP_KEYS or key in DOWN_KEYS:
                if self._choices() > 1:  # with one room the choice stays, so it says nothing
                    self._choose(self._chosen_line() + (-1 if key in UP_KEYS else 1))
                    interface_sound(Sound.MENU_MOVE)
            elif key in CONFIRM_KEYS:
                interface_sound(Sound.MENU_CONFIRM)
                return self._join()
        return super().key_down(key)

    def _choose(self, line: int) -> None:
        self._chosen_ip = self._rooms()[line % self._choices()].ip

    def _join(self) -> FlowEvent | None:
        try:
            self._session.join(self._rooms()[self._chosen_line()].ip)
        except OSError:  # no UDP port, or no socket to connect with: this PC's network is gone
            self._fail()
            return None
        return FlowEvent.JOIN
```

- **A escolha guarda-se como o IP da sala, e não como o número da linha.** A lista muda sozinha: se a sala de cima fechar, as outras sobem uma linha. Um número de linha passava a apontar para outra sala, e um Enter nesse instante entrava na sala errada. Um IP aponta sempre para a mesma sala.
- `_chosen_ip` a `None`, ou com o IP de uma sala que já saiu da lista, quer dizer «a primeira sala».
- **`key_down`** só olha para as setas e para o Enter se houver salas para escolher. As setas mexem a escolha (`MENU_MOVE`); o Enter entra na sala escolhida (`MENU_CONFIRM`). Tudo o resto vai para a base, onde o Esc volta atrás. Sem salas, as setas e o Enter não fazem nada e não soam; com uma só sala, as setas também não, porque a escolha fica onde estava.
- `_choose` guarda o IP da sala da linha pedida. O `% self._choices()` dá a volta: acima da primeira está a última.
- **`_join`** pede à sala para começar a ligação ao IP escolhido e devolve `JOIN`; a tabela leva ao ecrã «A entrar». O `session.join` volta logo, sem esperar pela rede ([`session.md`](../net/session.md)).
- Se este PC não tiver porta UDP ou socket para ligar, o `join` dá `OSError`: o ecrã mostra «Sem rede» e fica onde está.
- Ao passar para «A entrar», o fluxo corre o `exit` deste ecrã, e o socket da procura fecha. Quem desistir volta com um socket novo e a lista vazia, que se enche de novo com os anúncios seguintes. A escolha fica guardada entre visitas.

**Problema:** o painel tem de mostrar as salas ouvidas, marcar a escolhida e redesenhar só quando a lista muda, com a escolha guardada pelo IP e não pela linha.

```python
    def _rooms(self) -> tuple[Room, ...]:
        return () if self._network is None else self._network.rooms

    def _choices(self) -> int:
        return min(len(self._rooms()), MAX_ROOMS_SHOWN)

    def _chosen_line(self) -> int:
        rooms = self._rooms()
        for line in range(self._choices()):
            if rooms[line].ip == self._chosen_ip:
                return line
        return 0

    def _lines(self, network: RoomFinder) -> Sequence[str]:
        rooms = network.rooms
        if not rooms:
            return (SEARCHING,)
        lines = [f"{MINIGAME_NAMES[room.minigame]} · {room.ip}" for room in rooms[:MAX_ROOMS_SHOWN]]
        if len(rooms) > MAX_ROOMS_SHOWN:
            lines.append(f"e mais {len(rooms) - MAX_ROOMS_SHOWN}")
        return lines

    def _version(self) -> int:
        return 0 if self._network is None else self._network.version
```

- Sem salas, diz que está à procura. Com salas, uma linha por sala, com o minijogo e o IP do anfitrião, pela ordem em que se ouviram: uma sala não salta de lugar quando chega um anúncio.
- No máximo seis linhas de salas; as outras contam-se numa linha «e mais N».
- **O `_version` é a versão da lista de salas**, que só sobe quando uma sala entra ou sai ([`rooms.md`](../net/rooms.md)). Cada sala anuncia-se duas vezes por segundo; sem a versão, o painel refazia-se a cada anúncio. Sem rede, é 0.
- `_rooms` são as salas que a procura ouviu, ou nenhuma sem rede.
- `_choices` diz ao painel quantas linhas se podem escolher: as salas mostradas, no máximo seis. A linha «e mais N» e a dica do Esc não se escolhem.
- `_chosen_line` procura, entre as salas mostradas, a que tem o IP guardado. Se não a encontrar, é a linha 0, a primeira sala.
- **Mexer a escolha não escreve texto.** Quando a lista muda, o painel refaz-se uma vez, com duas imagens por sala, a normal e a da escolha. As setas só trocam essas imagens e passam o marcador para a linha nova.
- A sala escolhida tem outra cor e o `>` à esquerda, como nos menus.

### A entrar numa sala: `JoiningScreen`

**Problema:** entre escolher a sala e estar nela, a ligação faz-se e os dois PCs dizem quem são. Pode levar segundos e pode falhar. O jogador tem de ver o que se passa e de poder desistir.

```python
class JoiningScreen(PanelScreen):
    """Guest side, between picking a room and its lobby: the link connects and the two PCs say who
    they are, each step with its deadline (ADR 0029). If the room cannot be joined, the screen says
    so. Esc gives up and goes back to the list; leaving before the two know each other ends the
    connection under way."""

    __slots__ = ("_session",)

    def __init__(self, session: RoomSession) -> None:
        super().__init__(JOIN_TITLE)
        self._session: RoomSession = session

    def exit(self) -> None:
        if not self._session.joined:
            self._session.leave()

    def update(self, frame_ns: int) -> FlowEvent | None:
        self._session.update(frame_ns)
        return FlowEvent.JOINED if self._session.joined else None

    def _text(self) -> Sequence[str]:
        return (JOINING,) if self._session.ended is None else JOIN_FAILED

    def _version(self) -> int:
        return 0 if self._session.ended is None else 1
```

- É o ecrã do estado `JOINING` do fluxo ([`flow.md`](../core/flow.md) explica porque é um estado).
- **Não abre rede nenhuma**, por isso herda do `PanelScreen` e não do `RoomScreen`. A ligação começou no ecrã anterior e vive na sala.
- **`update`** dá o frame à sala, que o passa ao lobby. Há dois prazos, contados em sítios diferentes. A ligação tem 5 s para se fazer, e quem os conta é o socket, na thread do `connect` ([`link.md`](../net/link.md)). Depois, o anfitrião tem 5 s para responder, e esses conta-os o lobby, com o tempo dos frames que este `update` lhe dá ([`lobby.md`](../net/lobby.md)). Quando os dois se conhecem, o ecrã devolve `JOINED`, e a tabela leva ao lobby.
- **`_text`** mostra «A ligar à sala…» enquanto nada acabou. Se a sala acabou (`ended`), mostra «Não deu para entrar.» e as duas causas mais prováveis: a sala fechou ou está cheia.
- O ecrã não volta sozinho à lista depois de falhar. O jogador lê a mensagem e sai com o Esc.
- `_version` passa de 0 a 1 quando a sala acaba, e o painel refaz-se uma vez.
- **`exit` sai da sala se os dois ainda não se conhecem:** desistir com o Esc, ou fechar a janela, acaba a ligação que estava a meio. Se já se conhecem, a sala segue aberta para o lobby. O `leave` também limpa o motivo da falha, e a tentativa seguinte começa limpa.
- `("_session",)` tem uma vírgula porque um tuplo de um só elemento se escreve assim.

### O lobby: `LobbyScreen`

**Problema:** na sala, cada jogador tem de ver se o outro já disse «sim», dar o seu, ir para a partida quando o anfitrião a começa, e saber porque é que a sala acabou, se acabar. Um Enter a mais no instante em que a partida começa não pode contar.

```python
class LobbyScreen(PanelScreen):
    """The room, once the two PCs know each other (ADR 0029): the minigame, and whether each player
    said yes. Enter is this player's yes, and it is not taken back; the host starts the match once
    it has both, and the flow goes to it. Esc leaves the room, and the other side is told. If the
    other player leaves, or the connection falls, here or later in a match, the screen says which:
    a room that ends lands here, wherever it ends (ADR 0032). Once a match starts, no more keys of
    the lobby are read: a second yes in the same frame would already be the yes to the rematch."""

    __slots__ = ("_session", "_match", "_changes")

    def __init__(self, session: RoomSession, match: RoomMatchScreen[Any]) -> None:
        super().__init__(LOBBY_TITLE, LOBBY_HINT)
        self._session: RoomSession = session
        self._match: RoomMatchScreen[Any] = match  # makes the match the lobby starts
        self._changes: int = 0  # goes up when the lines may have changed

    def key_down(self, key: int) -> FlowEvent | None:
        if key == BACK_KEY:
            interface_sound(Sound.MENU_BACK)
            self._session.leave()  # every way out of a room leaves it, or the link stays open
            return FlowEvent.BACK
        if key in CONFIRM_KEYS and not self._match.start_pending():
            lobby = self._session.lobby
            if self._session.joined and lobby is not None and not lobby.local_ready:
                interface_sound(Sound.MENU_CONFIRM)  # a new yes; a second one, or one to a room that ended, says nothing
            self._session.ready()
            self._changes += 1
        return None

    def update(self, frame_ns: int) -> FlowEvent | None:
        """The host's own yes may start the match inside `ready`, the guest's start comes here, and
        either way the match is made before the flow moves to it (ADR 0024)."""
        if self._session.update(frame_ns):
            self._changes += 1
        return FlowEvent.STARTED if self._match.follow_lobby() else None
```

- O anfitrião e o convidado veem o mesmo ecrã. A diferença entre os dois está no lobby de cada um ([`lobby.md`](../net/lobby.md)), e o ecrã só lê a sala.
- **O som do «sim» toca uma vez.** O «sim» não se desdiz, e um segundo Enter não muda nada; por isso só soa se este jogador ainda não tinha dito «sim». Numa sala que já acabou (o outro saiu, ou a ligação caiu), o Enter também não faz nada, e o `joined` da sala, falso, cala-o. Pergunta-se antes do `ready`, e não depois, porque o «sim» do anfitrião que começa a partida põe os dois «sim» a zero dentro do `ready`, para a revanche: depois dele, o ecrã já não saberia que houve um «sim» novo.
- **O lobby recebe o ecrã da partida em rede** (`match`). Não o desenha: pede-lhe que veja se a partida começou e que a crie. Assim, a partida é criada antes de o fluxo mudar de ecrã, como contra a IA, onde a opção cria a partida antes de entrar (ADR 0024).
- `_changes` é um contador que sobe sempre que as linhas podem ter mudado: uma tecla que conta, ou um frame em que o lobby disse alguma coisa. É a `_version` deste ecrã.
- **O Esc sai da sala e volta atrás.** O `leave` avisa o outro PC e fecha a ligação e a porta. A tabela leva à escolha do modo.
- **O `leave` está no Esc, e não no `exit`.** O fluxo sai deste ecrã para a partida com a sala aberta, e um `leave` no `exit` fechava-a nesse momento. O fecho da janela também não fica esquecido: o `run` da `app.py` chama o `leave` à saída ([`app.md`](../app.md)).
- **O Enter é o «sim» deste jogador.** Não se retira: um segundo Enter não muda nada, e quem se arrepende sai da sala (ADR 0029). No anfitrião, o `ready` que junta os dois «sim» começa a partida.
- **Com a partida começada, o Enter deixa de contar** (`start_pending`). O anfitrião começa a partida dentro do seu `ready`, a meio do tratamento das teclas, e o fluxo só muda de ecrã no `update` desse frame. Se o jogador carregar duas vezes no mesmo frame, o segundo Enter ainda chega ao lobby. Para o lobby, esse «sim» já era o da revanche seguinte, e por isso não conta.
- `if self._session.update(frame_ns):` é verdadeiro quando a lista de acontecimentos não vem vazia. Uma lista vazia conta como falso.
- **O `update` devolve `STARTED` quando a partida começou** e o ecrã da partida já a criou (`follow_lobby`). A tabela leva a `ROOM_MATCH` ([`flow.md`](../core/flow.md)). O começo vê-se no estado do lobby, e não nos acontecimentos: o do anfitrião acontece no `ready`, cujos acontecimentos o ecrã não lê, e o do convidado chega num `update`. Ver o estado apanha os dois da mesma maneira.
- **Uma sala que acaba noutro ecrã volta aqui** (`ROOM_ENDED`, ADR 0032). O lobby já sabe dizer «O outro jogador saiu.» ou «A ligação caiu.» e sair com o Esc, por isso não foi preciso outro ecrã.

**Problema:** o painel do lobby tem de dizer, numa só leitura, se a sala acabou e porquê, ou quem já disse que sim.

```python
    def _text(self) -> Sequence[str]:
        lobby = self._session.lobby
        if self._session.ended is LobbyEvent.OTHER_LEFT:
            return (OTHER_LEFT,)
        if lobby is None or lobby.minigame is None or self._session.ended is not None:
            return (CONNECTION_LOST,)  # no room that is open and joined: there is nobody on the other side
        name = MINIGAME_NAMES[lobby.minigame]
        return (
            name,
            YOU_READY if lobby.local_ready else YOU_WAITING,
            OTHER_READY if lobby.remote_ready else OTHER_WAITING,
        )

    def _version(self) -> int:
        return self._changes
```

- As perguntas fazem-se por ordem, e a primeira que acerta decide o texto.
- **O outro saiu:** «O outro jogador saiu.» Chegou um `Leave`, por isso foi uma saída a sério.
- **Qualquer outro fim, ou nenhuma sala:** «A ligação caiu.» A ligação acabou sem aviso, ou o outro lado partiu as regras. As duas frases são diferentes porque o jogador faz coisas diferentes com cada uma: numa, o amigo saiu; na outra, vale a pena ver o Wi-Fi.
- `lobby.minigame is None` só acontece num convidado antes do `Welcome`, e a este ecrã só se chega depois. A pergunta fica para o verificador de tipos e para um caso que não devia acontecer não rebentar o jogo.
- **À espera:** o minijogo, o estado deste jogador e o do outro. «Tu: Enter para começar» diz também a tecla. O estado lê-se nas palavras, e não numa cor.
- Depois de a sala acabar, o ecrã fica com a mensagem e a dica «Esc: sair da sala». Só sair do ecrã limpa a sala: o Esc, aqui, ou o fechar da janela, no `finally` do `run` ([`app.md`](../app.md)).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Ciclo de vida: o enter abre a rede e o exit fecha-a | P5 p.19 | `RoomScreen`; o `exit` de criar sala e de «A entrar» também sai da sala |
| Sockets UDP e multicast | P8 pp.14 e 18–19 | os ecrãs das salas abrem-nos e fecham-nos ([`rooms.md`](../net/rooms.md)) |
| Sockets que não bloqueiam, lidos uma vez por tick | P8 Expanded p.28 | o `accept` do ecrã de criar sala, uma vez por frame |
| Um timeout é uma decisão de política | P8 Expanded p.43 | o frame do `accept` não conta para o prazo do convidado |
| Singleton: não se usa | P4 pp.18–19 | os ecrãs de uma sala recebem a mesma `RoomSession` no construtor ([`session.md`](../net/session.md)) |

Fora dos slides: o *Template Method* (o `_text`, o `_version`, o `_choices` e o `_chosen_line` do `PanelScreen`; o `_lines` do `RoomScreen`), o `Protocol` (`RoomNetwork`), a classe abstrata genérica `RoomScreen` e o painel refeito só quando a versão muda.

## O que dizer na defesa

- **Ciclo de vida:** "Os ecrãs de criar e de procurar sala abrem o socket no `enter` e fecham-no no `exit` (P5 p.19), e o fluxo corre o `exit` em qualquer saída, até ao fechar da janela."
- **Sem Singleton:** "Os sete ecrãs de uma sala recebem a mesma `RoomSession` no construtor, sem Singleton (P4 pp.18–19)."

## Perguntas que o docente pode fazer

1. **Porque abrem o socket ao entrar no ecrã e não no arranque do jogo?** Porque só esse ecrã precisa dele. O `enter` abre e o `exit` fecha (P5 p.19), e o fluxo corre o `exit` em qualquer saída, até ao fechar a janela. Um anfitrião que saiu nunca fica a anunciar uma sala vazia, e cada visita lê outra vez as placas de rede.
2. **O que acontece se a rede cair a meio?** O `update` da rede dá `OSError`. O ecrã fecha o socket e mostra «Sem rede», com o que fazer. O jogo continua, e o Esc volta ao modo.
3. **A lista de salas muda sozinha. Como é que a escolha não salta para outra sala?** A escolha guarda-se como o IP da sala, e não como o número da linha. Se a sala de cima fechar, as outras sobem, e a escolha continua na mesma sala. Se a sala escolhida sair da lista, a escolha passa para a primeira.
4. **Porque é que o `RoomScreen` é abstrato e o `MenuScreen` não?** Os menus que só mudam nos dados são objetos do `MenuScreen`. Os dois ecrãs das salas mudam no código: cada um diz o que mostra (`_lines`), e o `@abstractmethod` obriga-os a isso.
5. **Como sabe o ecrã de procura quando redesenhar?** Pela versão da lista de salas, que só sobe quando uma sala entra ou sai. Os anúncios que repetem uma sala conhecida não mudam a versão, e o painel fica.
6. **Como é que sete ecrãs partilham a mesma sala sem uma variável global?** A `app.py` cria uma `RoomSession` e entrega-a aos sete no construtor. O fluxo é um DFA e só se lembra do estado (P5 p.7), por isso o que dura de um ecrã para o seguinte vive fora dele. Não é um Singleton (P4 pp.18–19): não há acesso global, e cada teste cria a sua.
7. **O que acontece se um programa que não é o jogo ligar à sala?** O anfitrião aceita a ligação e dá-lhe 5 s para dizer quem é. Se ficar calado ou mandar outra coisa, o ecrã larga-o e volta a escutar. A sala continua anunciada, e o jogador nem dá por isso.
8. **Porque é que o lobby do anfitrião não recebe `update` no frame em que aceita a ligação?** Porque esse frame passou quase todo antes de a ligação existir. Se contasse, o convidado perdia esse tempo do prazo sem ter culpa. O primeiro `update` é o do frame seguinte, e há um teste.
9. **Porque é que o `LobbyScreen` sai da sala no Esc, e não no `exit`, como os outros?** Porque o fluxo sai do lobby para a partida com a sala aberta. Um `leave` no `exit` fechava-a nesse momento. O fecho da janela está coberto pelo `run` da `app.py`, que chama o `leave` à saída.
10. **Porque é que o Enter deixa de contar depois de a partida começar?** Para o lobby, cada partida precisa dos dois «sim», e a seguir à primeira o «sim» seguinte é o da revanche. O anfitrião começa a partida a meio das teclas, e o fluxo só muda de ecrã no `update`: um segundo Enter no mesmo frame dizia «sim» à revanche sem o jogador querer. Há um teste para isso.
11. **E se dois jogos no mesmo PC criarem sala?** A porta do lobby é fixa, e só um a pode ter. O segundo não anuncia a sala, porque ninguém conseguia entrar, e diz «Este PC já tem uma sala. Fecha o outro jogo e volta.»
12. **Como distingue o jogador «o outro saiu» de «a ligação caiu»?** Pelo texto. Se chegou um `Leave`, o outro saiu por vontade. Se a ligação acabou sem `Leave`, caiu. O lobby dá dois acontecimentos diferentes, e o ecrã mostra uma frase para cada um.
