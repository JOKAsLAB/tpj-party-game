# `party/screens/room_match.py`

**Em resumo:** a partida entre dois PCs: o ecrã onde se joga, o menu por cima dela, que não a para, e o fim, com revanche. É uma classe à parte da partida contra a IA ([`match.md`](match.md)), porque em rede o relógio não pode parar. O modo de debug mostra por cima dela os contadores do convidado.

## O código, bloco a bloco

### Importações e constantes

**Problema:** o fim em rede precisa de saber em que linha está a revanche, e o ecrã precisa dos lugares do anfitrião e do convidado.

```python
REMATCH_OPTION: int = 0  # "Revanche" is first, the choice most often wanted
```

- **A revanche é a primeira opção**, como contra a IA: é a escolha que se quer mais vezes. As palavras das opções estão em [`texts.md`](texts.md) (`ROOM_END_OPTIONS`).
- As outras constantes do ficheiro (`COUNTS_*`, `COUNTS_LINE` e `OPENING_LINE`) são do painel dos contadores, no `RoomMatchScreen`.
- Do pacote da rede, o ficheiro importa os lugares do anfitrião e do convidado, `HOST_SEAT` e `GUEST_SEAT` ([`remote_match.md`](../net/remote_match.md)), o `Lobby` e a `RoomSession` ([`session.md`](../net/session.md)), e os contadores do convidado (`PlayoutCounts`). Nenhum ecrã toca num socket.
- Da partida contra a IA, importa o contrato do desenho e dos sons, o `SILENT`, a pergunta pelas teclas e os dois valores do fim ([`match.md`](match.md)).

### O que o ecrã usa de uma partida em rede: `RoomMatch`

**Problema:** o mesmo ecrã tem de desenhar a partida do anfitrião e a do convidado, que são objetos diferentes.

```python
class RoomMatch[S](Protocol):
    """What a screen uses of a match between two PCs, the host's or the guest's (ADR 0031):
    the two read the same, so the screen does not know which one it has."""

    @property
    def previous(self) -> S: ...

    @property
    def current(self) -> S: ...

    @property
    def alpha(self) -> float: ...

    @property
    def peer_silent(self) -> bool: ...

    @property
    def frame_states(self) -> Sequence[S]: ...

    def advance(self, frame_ns: int) -> int: ...
```

- É um contrato, como o `MatchRenderer`: qualquer objeto com estas leituras e este `advance` serve. O `HostMatch` e o `GuestMatch` cumprem-no ([`remote_match.md`](../net/remote_match.md)), sem herdarem desta classe ([bases: Protocol](../../../bases.md#protocol-contrato-sem-herança)).
- `previous`, `current` e `alpha` são o que o desenho precisa para interpolar entre os dois últimos estados, como no `GameLoop` ([`loop.md`](../core/loop.md)).
- `peer_silent` diz se o outro PC deixou de mandar datagramas durante 3 s. Só a rede tem esta pergunta, e por isso o contrato é outro, e não o do `PlayingScreen`.
- **`frame_states` entrou com a #42**: os estados do último frame, para os sons. As duas partidas já os tinham: o anfitrião dá os do seu game loop, e o convidado os estados do anfitrião por que o momento desenhado passou nesse frame, cada um uma vez ([`remote_match.md`](../net/remote_match.md)). O contrato só passou a pedi-los.

### A partida em rede: `RoomMatchScreen`

**Problema:** em rede, a partida tem de se jogar com as mesmas teclas de contra a IA, mas sem parar nunca, porque o relógio do outro PC não para. E tem de saber quando a sala acaba, a meio.

```python
class RoomMatchScreen[S: State[Any]](Screen):
    """A match between two PCs (ADR 0032). The keys are those of a match against the AI, Esc
    included, but the match never stops, since the other PC's clock does not (ADR 0031): leaving
    the screen lets go of the keys, so this player's paddle stands still, and the match goes on.
    It is a class of its own, not a subclass of `PlayingScreen`: a subclass would not stop the
    clock that the parent's `exit` promises (Liskov, the L of SOLID). Each frame reads the room,
    then runs the match; the menu over it and the end call the same `update`, so the room and the
    match go on there too. The match is made where the lobby says it started, before the flow
    moves here (ADR 0024), and the HUD says which player is this PC's. As against the AI, the goals
    and the end go out as game events (ADR 0033), and the HUD hears the goals from `enter` to
    `exit`; the minigame's `sounds` hear the states of each frame, the menu over it included.
    `make_hud` makes the HUD of each side; a test gives one that notes what it hears. While
    `debug_on` says F3 is on, the guest's screen shows its playout counters over the HUD; the menu
    and the end draw this screen under them, so the counters read there too."""

    __slots__ = (
        "_session", "_keyboard", "_make_match", "_renderer", "_events", "_match_events", "_huds", "_is_down",
        "_sounds", "_debug_on", "_counts", "_match", "_lobby", "_number", "_hud",
    )

    def __init__(
        self,
        session: RoomSession,
        keyboard: KeyboardController,
        make_match: Callable[[RoomSession, int, KeyboardController], RoomMatch[S]],
        renderer: MatchRenderer[S],
        events: GameEvents,
        is_down: Callable[[int], bool] = is_key_down,
        make_hud: Callable[[int], Hud] = Hud,
        sounds: MatchSounds[S] = SILENT,
        debug_on: Callable[[], bool] = debug_off,
    ) -> None:
        self._session: RoomSession = session
        self._keyboard: KeyboardController = keyboard
        self._make_match: Callable[[RoomSession, int, KeyboardController], RoomMatch[S]] = make_match
        self._renderer: MatchRenderer[S] = renderer
        self._events: GameEvents = events
        self._match_events: MatchEvents = MatchEvents(events)  # the producer: what changed in each frame
        self._huds: tuple[Hud, Hud] = (make_hud(HOST_SEAT), make_hud(GUEST_SEAT))  # one per side this PC may play
        self._is_down: Callable[[int], bool] = is_down
        self._sounds: MatchSounds[S] = sounds
        self._debug_on: Callable[[], bool] = debug_on
        self._counts: PlayoutCountsPanel = PlayoutCountsPanel()
        self._match: RoomMatch[S] | None = None
        self._lobby: Lobby | None = None  # the lobby that started the match above: one per room
        self._number: int | None = None  # the number of the match above
        self._hud: Hud = self._huds[HOST_SEAT]
```

- **Uma classe própria, e não uma subclasse do `PlayingScreen`.** O `PlayingScreen` promete que sair do ecrã para o relógio da partida (o `exit`). Uma subclasse que não o parasse partia essa promessa: quem usasse um `PlayingScreen` sem saber qual tinha podia contar com a pausa e não a ter. É o princípio de substituição de Liskov, o L de SOLID: uma subclasse tem de poder entrar onde entra a mãe, sem surpresas.
- **O que recebe:** a sala, o teclado deste PC, a função que cria a partida (`make_match`), o desenho do minijogo, os eventos de jogo e a pergunta pelas teclas em baixo. Na `app.py`, o teclado, o desenho e os eventos são os mesmos do jogo contra a IA ([`app.md`](../app.md)).
- **Os eventos e o produtor**, como no `PlayingScreen`: o mesmo `GameEvents` do jogo e um `MatchEvents` próprio. O produtor olha para os estados que este PC mostra. No anfitrião, são os da simulação; no convidado, os que chegam por UDP. Por isso o golo e o fim publicam-se nos dois PCs, com o mesmo código ([`events.md`](../core/events.md)).
- **Os sons (#42)**, como no `PlayingScreen`: por defeito o `SILENT`, e na `app.py` os mesmos do jogo contra a IA. Também ouvem os estados que este PC mostra. O convidado pode perder um estado por UDP, e o serviço do hóquei lê-se do disco parado, e não de um bit desse estado, para se ouvir na mesma (ADR 0056).
- **`make_hud` faz cada HUD.** Por defeito é a própria classe `Hud`: chamar `Hud(HOST_SEAT)` faz um HUD. Os testes dão uma função que faz um HUD que também anota os golos que ouve, para verem qual dos dois os ouviu (`tests/test_screens_room_match.py`).
- **A função que cria a partida** recebe a sala, o número da partida e o teclado, e devolve um `HostMatch` ou um `GuestMatch`, conforme este PC seja o anfitrião. O ecrã não sabe qual recebe. Os testes dão-lhe uma função que cria uma partida de mentira.
- **Dois HUD feitos uma vez**, um para cada lugar. O anfitrião joga no lugar 0, à esquerda; o convidado no lugar 1, à direita. O ecrã escolhe um quando a partida começa, e o «TU» fica por baixo do número certo ([`hud.md`](../core/hud.md)).
- `_match`, `_lobby` e `_number` são a partida que este ecrã tem, o lobby que a começou e o número dela. Comparar o lobby e o número com os da sala diz se começou outra.
- **`debug_on` e `_counts`** (#146): a pergunta pelo F3, que a `app.py` liga ao `debug` do desenho ([`app.md`](../app.md)), e o painel dos contadores do convidado (`PlayoutCountsPanel`). O painel sai com a #152 (ADR 0062), e por isso não se explica aqui. Por defeito, `debug_off`, que diz sempre que não: os testes que não olham para o painel não precisam de o dar.

**Problema:** o ecrã tem de ver se o lobby começou uma partida que ele ainda não tem, seja a primeira, seja a revanche, e de a criar.

```python
    @property
    def match(self) -> RoomMatch[S] | None:
        """The match being played, or the last one, or None before the first."""
        return self._match

    def start_pending(self) -> bool:
        """Whether the lobby started a match that this screen does not hold yet: the first of a
        room, or a rematch. Read from the lobby's state, not its events, so a start is seen
        whichever call made it: the host's own yes starts the match inside `ready`, and the
        guest's start comes in an `update`."""
        return self._pending_number() is not None

    def follow_lobby(self) -> bool:
        """Make the match the lobby started, if there is one this screen does not hold yet; the old
        one is dropped. Returns whether it made one."""
        number = self._pending_number()
        if number is None:
            return False
        self._lobby = self._session.lobby
        self._number = number
        match = self._make_match(self._session, number, self._keyboard)
        self._match = match
        self._match_events.start(match.current)
        self._sounds.start(match.current)
        self._hud = self._huds[HOST_SEAT if self._session.hosting else GUEST_SEAT]
        return True

    def _pending_number(self) -> int | None:
        """The number of the match the lobby started and this screen does not hold, if any. A
        number counts as held only in the lobby that started it: each PC draws its first number at
        random, so the next room may start a match with the number of the last one."""
        lobby = self._session.lobby
        if lobby is None or lobby.closed or (lobby is self._lobby and lobby.match_number == self._number):
            return None
        return lobby.match_number
```

- **Cada partida tem um número**, que o anfitrião dá e o `Start` leva ao convidado ([`lobby.md`](../net/lobby.md)). Cada PC sorteia o primeiro número quando o jogo arranca, e depois sobe de um em um.
- **O número só vale dentro do lobby que o deu.** Cada sala tem um lobby novo, e o `is` compara objetos, não valores: diz se é o mesmo lobby. Na mesma sala, um número diferente quer dizer revanche. Numa sala nova, qualquer partida é nova, mesmo com o número da última: o anfitrião da sala nova pode ter sorteado o mesmo número, ou ter outro contador que calhou nele. Sem esta regra, o convidado não via o início, ficava no lobby, e ao fim de 3 s de silêncio os dois liam «A ligação caiu.», o que era falso. A revisão independente encontrou o caso com três PCs, e o teste `test_a_match_in_another_room_with_the_same_number_is_a_new_one` falhou antes da correção.
- **Lê-se o estado, e não os acontecimentos.** O anfitrião começa a partida dentro do `ready`, quando junta o segundo «sim», e esse `ready` corre a meio do tratamento das teclas. O convidado só sabe pelo `Start`, que chega num `update`. Perguntar ao lobby «que número tens?» apanha os dois casos com o mesmo código.
- `start_pending` só pergunta; `follow_lobby` pergunta e cria. O lobby e o ecrã de fim usam o primeiro para ignorar um Enter a mais, e o segundo para mudar de ecrã.
- **A partida velha cai** quando se cria a nova: na revanche, o `_match` passa a apontar para a nova, e a velha deixa de ser usada.
- **O produtor e os sons recomeçam com a partida nova** (`start`), pela mesma razão do `new_match` contra a IA: a revanche compara-se com o seu 0-0, e não com o fim da anterior.
- Numa sala fechada (`lobby.closed`) não há partida nova, mesmo que o número tenha mudado antes do fecho.

**Problema:** as teclas da partida têm de ir para o teclado, o Esc tem de abrir o menu, e nada pode parar a partida.

```python
    def enter(self) -> None:
        """Take the movement keys that are already down, as after the pause (ADR 0024), and hear
        the goals for the HUD until `exit` (P7 p.25)."""
        self._keyboard.hold_pressed(self._is_down)
        self._events.subscribe(GOAL_SCORED, self._goal)

    def exit(self) -> None:
        """Let go of every key and stop hearing goals, to the menu, to the end or out; the match is
        not stopped."""
        self._keyboard.let_go()
        self._events.unsubscribe(GOAL_SCORED, self._goal)

    def _goal(self, event: pygame.event.Event) -> None:
        """Handler of GOAL_SCORED (Observer, P4 p.14): the HUD of this PC's side hears it. The
        screen subscribes this method and not that HUD's own: `follow_lobby` picks the HUD, and
        what `exit` unsubscribes must be what `enter` subscribed, whichever HUD is on by then."""
        self._hud.goal(event)

    def key_down(self, key: int) -> FlowEvent | None:
        if key == BACK_KEY:
            interface_sound(Sound.MENU_BACK)
            return FlowEvent.BACK
        self._keyboard.press(key)
        return None

    def key_up(self, key: int) -> None:
        self._keyboard.release(key)
```

- **O `enter` apanha as teclas que já estão em baixo**, como ao voltar da pausa contra a IA: quem volta do menu com o D premido anda logo.
- **O `exit` larga as teclas, e não para o relógio.** É a diferença para o `PlayingScreen`. Com o menu aberto, a raquete deste jogador fica parada, porque o teclado manda um `Neutral`, e a partida continua para os dois.
- O Esc devolve `BACK`, e a tabela leva ao menu por cima da partida. Perder o foco da janela dá `FOCUS_LOST`, que leva ao mesmo menu ([`flow.md`](../core/flow.md)).
- **O HUD ouve os golos do `enter` ao `exit`** (P7 p.25), como contra a IA.
- **Porque um `_goal` e não o `hud.goal` direto.** Aqui há dois HUD, e o `follow_lobby` escolhe um quando a partida começa. Se o `enter` inscrevesse o `goal` do HUD que estava ativo, e o HUD mudasse antes do `exit` (uma revanche com o fim aberto, por exemplo), o `exit` tentava tirar outro handler e dava erro. O ecrã inscreve sempre o seu próprio `_goal`, que passa o evento ao HUD ativo nesse momento. O que o `enter` inscreve é sempre o que o `exit` tira.
- **Com o menu aberto, o HUD não ouve golos.** A partida continua por baixo e o marcador muda, mas o número não pulsa. É a dívida aceite no ADR 0033: o menu cobre a partida, e o handler segue a regra da P7 p.25.

**Problema:** em cada frame, o ecrã tem de ver primeiro a sala (acabou? começou outra partida?) e só depois correr a partida, ver se o outro PC ficou calado e publicar o que mudou.

```python
    def update(self, frame_ns: int) -> FlowEvent | None:
        """The room first: its end, then a match it started; then the match's frame, its silence
        and what changed in it, as game events (P7 p.3), the end among them, and its states to the
        sounds. Silence ends the room as a fall, on both PCs (ADR 0031), so a fallen room publishes
        nothing more."""
        session = self._session
        session.update(frame_ns)
        if session.ended is not None:
            return FlowEvent.ROOM_ENDED
        if self.follow_lobby():
            return FlowEvent.STARTED
        match = self._room_match()
        match.advance(frame_ns)
        if match.peer_silent:
            session.lose()
            return FlowEvent.ROOM_ENDED
        self._match_events.watch(match.current)
        self._sounds.hear(match.frame_states)
        return None

    def draw(self, surface: pygame.Surface) -> None:
        match = self._room_match()
        self._renderer.draw(surface, match.previous, match.current, match.alpha)
        self._hud.draw(surface, match.current)
        counters = match.counters
        if counters is not None and self._debug_on():
            self._counts.draw(surface, counters)

    def _room_match(self) -> RoomMatch[S]:
        if self._match is None:
            raise RuntimeError("no match: the lobby must start one first")
        return self._match
```

- **A sala primeiro.** O `session.update` lê o TCP do lobby. Se a sala acabou (o outro saiu, ou a ligação caiu), devolve `ROOM_ENDED`, e a tabela leva ao lobby, que diz porquê.
- **Depois, uma partida nova.** No ecrã de fim, este mesmo `update` corre por baixo; quando o anfitrião começa a revanche, devolve `STARTED`, e a tabela volta à partida.
- **Depois, o frame da partida.** O `advance` lê a porta UDP, corre os ticks e manda o que tem a mandar ([`remote_match.md`](../net/remote_match.md)).
- **O silêncio acaba a sala como uma queda.** 3 s sem datagramas do outro PC e a partida diz `peer_silent`. O `lose` fecha a ligação sem `Leave`, e o outro PC, se ainda lá estiver, lê o fim da ligação e diz «A ligação caiu.», e não «O outro jogador saiu.» ([`session.md`](../net/session.md)).
- **O golo e o fim são eventos**, como contra a IA: o produtor olha para o estado novo e publica-os. O fim chega ao fluxo no início do frame seguinte, e a tabela leva ao ecrã de fim em rede.
- **Uma sala que caiu não publica mais nada.** O silêncio e o fim da sala saem antes do `watch`. Se a sala acabou, o fluxo vai para o lobby, e um fim da partida que chegasse nesse frame não tinha para onde ir.
- **Os sons ouvem depois do produtor**, com todos os estados do frame, como contra a IA. Com o menu da sala aberto, este `update` continua a correr, e os toques continuam a ouvir-se: a partida não parou.
- **O menu e o fim chamam este `update`.** Assim, com o menu aberto ou no fim, a sala continua a ser lida e a partida continua a correr, sem código repetido.
- O `draw` desenha o minijogo e, por cima, o HUD do lado deste PC. No convidado, com o F3 ligado, junta os contadores do desenho por cima de tudo; o anfitrião não os tem (`counters` é `None`). Saem com a #152. O `_room_match` existe para o verificador de tipos: sem partida, o fluxo nunca chega aqui, e se chegasse o erro dizia porquê.

### O menu por cima da partida em rede: `RoomMenuScreen`

**Problema:** o Esc e perder o foco têm de dar ao jogador uma forma de sair, sem parar a partida do outro, e o ecrã tem de deixar claro que a partida continua.

```python
class RoomMenuScreen(MenuScreen):
    """The menu over a room's match, which goes on under it (ADR 0032). Its title says so, because
    against the AI the same Esc pauses, and the match is not darkened: the panel is opaque, so the
    text keeps its contrast, and the puck moving behind says the match goes on. "Continuar" is
    first, the safe choice for an Enter after coming back to the window, and Esc goes back to the
    match too. "Sair da sala" leaves the room, and the other side is told. The match's frame goes on
    here: its end opens the end screen, and the room's end the lobby."""

    __slots__ = ("_under",)

    def __init__(self, under: RoomMatchScreen[Any], session: RoomSession) -> None:
        super().__init__(ROOM_MENU_TITLE, (
            MenuItem("Continuar", FlowEvent.RESUME),
            MenuItem(LEAVE_ROOM, FlowEvent.LEAVE, session.leave),
        ))
        self._under: RoomMatchScreen[Any] = under

    def update(self, frame_ns: int) -> FlowEvent | None:
        return self._under.update(frame_ns)

    def _draw_under(self, surface: pygame.Surface) -> None:
        self._under.draw(surface)
```

- **É um menu como os outros**, com duas opções: «Continuar» volta à partida, «Sair da sala» sai (o `leave` avisa o outro PC) e a tabela leva à escolha do modo. O Esc também volta à partida.
- **O título é «A PARTIDA CONTINUA».** Contra a IA, o mesmo Esc pausa. Sem o título, quem joga das duas maneiras podia pensar que estava em pausa e largar o teclado à espera.
- **A partida não escurece.** A pausa contra a IA escurece o jogo parado (`DIM_ALPHA`). Aqui, o painel já é opaco e o texto tem o mesmo contraste, e ver o disco a mexer por trás confirma que a partida continua.
- **«Continuar» vem primeiro.** Quem volta à janela e carrega em Enter, sem ler, volta ao jogo, e não sai da sala.
- **O `update` passa ao ecrã da partida.** É por isso que a partida continua com o menu aberto. Se a partida acabar, ou a sala acabar, o `update` devolve esse acontecimento, e a tabela fecha o menu e leva ao fim ou ao lobby.
- O `_draw_under` desenha a partida por baixo do painel, sem escurecer (Template Method, como na pausa).

### O fim da partida em rede: `RoomMatchOverScreen`

**Problema:** no fim em rede, a revanche precisa do «sim» dos dois, e cada um tem de saber se o outro já disse que sim. Um segundo Enter não pode sair da sala por engano, e sair tem de avisar o outro.

```python
class RoomMatchOverScreen(Screen):
    """The end of a room's match, over its last frame, where the HUD says who won (ADR 0032).
    "Revanche" is this player's yes, as Enter in the lobby, and is not taken back (ADR 0029). Then
    the screen waits as the lobby does, with no deadline and no options, only Esc to leave, so a
    second Enter cannot leave the room by mistake; the host starts the rematch once it has both
    yeses. A line says whether the other player said yes, before this one does too, so neither
    waits without knowing why. "Sair da sala" and Esc leave the room, as the lobby's Esc does. As at
    the end against the AI, it ignores the keys for a moment and shows no options until then. The
    match's frame goes on under it, through the match's screen: the host keeps sending the last
    state, so the end reaches the guest even if some states were lost (ADR 0031)."""

    __slots__ = ("_under", "_session", "_shown_ns", "_chosen", "_panel", "_shown")

    def __init__(self, under: RoomMatchScreen[Any], session: RoomSession) -> None:
        self._under: RoomMatchScreen[Any] = under
        self._session: RoomSession = session
        self._shown_ns: int = 0
        self._chosen: int = REMATCH_OPTION
        self._panel: MenuPanel | None = None  # made on the first draw, and on each change
        self._shown: int = 0  # the `_version` the panel shows

    def enter(self) -> None:
        self._shown_ns = 0
        self._chosen = REMATCH_OPTION
        self._panel = None
```

- **Não é um `MenuScreen`.** Depois do «sim», as opções desaparecem e o ecrã espera como o lobby. Um menu tem sempre opções, e por isso este ecrã faz a escolha ele próprio, com as mesmas teclas e o mesmo painel (`MenuPanel`).
- `_shown_ns` conta o tempo desde que o fim apareceu, como no fim contra a IA. `_chosen` é a opção escolhida, a começar na revanche. `_panel` e `_shown` são a cache do painel e a versão que ele mostra.
- O `enter` repõe tudo: cada fim começa do zero.

**Problema:** cada tecla tem de fazer a coisa certa conforme o momento: cedo demais, depois do «sim», ou com a revanche já começada.

```python
    def key_down(self, key: int) -> FlowEvent | None:
        if not self._ready() or self._under.start_pending():
            return None  # too soon, or the rematch already started: a second yes would be for the next one
        if key == BACK_KEY:
            interface_sound(Sound.MENU_BACK)
            self._session.leave()
            return FlowEvent.BACK
        if self._said_yes():
            return None  # waiting for the other player: only Esc
        if key in UP_KEYS:
            self._chosen = (self._chosen - 1) % len(ROOM_END_OPTIONS)
            interface_sound(Sound.MENU_MOVE)
        elif key in DOWN_KEYS:
            self._chosen = (self._chosen + 1) % len(ROOM_END_OPTIONS)
            interface_sound(Sound.MENU_MOVE)
        elif key in CONFIRM_KEYS:
            interface_sound(Sound.MENU_CONFIRM)
            if self._chosen == REMATCH_OPTION:
                self._session.ready()
                return FlowEvent.REMATCH  # the lobby changes, not the screen: the host's start moves the flow
            self._session.leave()
            return FlowEvent.LEAVE
        return None

    def update(self, frame_ns: int) -> FlowEvent | None:
        self._shown_ns += frame_ns
        return self._under.update(frame_ns)
```

- **Meio segundo sem teclas**, como no fim contra a IA: uma tecla carregada para o jogo no último instante não escolhe por ninguém.
- **Com a revanche já começada, nada conta.** No anfitrião, o segundo «sim» começa a revanche dentro do `ready`, e o fluxo só muda no `update`. Um segundo Enter nesse frame seria o «sim» à partida a seguir.
- **O Esc sai sempre**, mesmo depois do «sim»: avisa o outro PC, e a tabela leva à escolha do modo.
- **Depois do «sim», só o Esc.** As setas e o Enter já não fazem nada, e o painel deixa de mostrar opções. Sem isto, um segundo Enter com a escolha em «Sair da sala» acabava a sala.
- **Os sons** são os dos menus: mexer, confirmar e o Esc. Como as teclas cedo demais e as depois do «sim» saem antes de chegar aos sons, nenhuma tecla que não faz nada soa.
- **A revanche é o «sim» deste jogador**, como o Enter do lobby. Devolve `REMATCH`, que na tabela não tem regra a partir deste estado: o ecrã fica. Quem muda o ecrã é o `STARTED`, quando o anfitrião junta os dois «sim».
- **«Sair da sala»** sai e devolve `LEAVE`; a tabela leva à escolha do modo.
- O `update` conta o tempo e passa ao ecrã da partida: a sala continua a ser lida, e é dali que vêm o `STARTED` da revanche e o `ROOM_ENDED` se o outro sair.

**Problema:** o painel tem de dizer o que este jogador pode fazer e o que o outro já decidiu, por baixo do resultado e dentro da janela, sem refazer o texto em cada frame.

```python
    def draw(self, surface: pygame.Surface) -> None:
        self._under.draw(surface)
        if not self._ready():
            return  # the result alone, until the options take keys
        version = self._version()
        if self._panel is None or version != self._shown:
            self._panel = self._render()
            self._shown = version
        self._panel.choose(self._chosen)  # nothing to choose once this player said yes
        height = surface.get_height()
        draw_panel(surface, self._panel, min(height // 2 + END_MENU_OFFSET, height - self._panel.node.size[1]))

    def _render(self) -> MenuPanel:
        lobby = self._session.lobby
        other = OTHER_READY if lobby is not None and lobby.remote_ready else OTHER_WAITING
        if self._said_yes():
            return MenuPanel(None, (YOU_READY, other, LOBBY_HINT), choices=0)
        return MenuPanel(None, (*ROOM_END_OPTIONS, other), choices=len(ROOM_END_OPTIONS))

    def _said_yes(self) -> bool:
        lobby = self._session.lobby
        return lobby is not None and lobby.local_ready

    def _version(self) -> int:
        """Which of the four sets of lines is on: whether each player said yes."""
        lobby = self._session.lobby
        return 0 if lobby is None else 2 * lobby.local_ready + lobby.remote_ready

    def _ready(self) -> bool:
        """Whether the moment that ignores the keys is over."""
        return self._shown_ns >= END_INPUT_DELAY_NS
```

- **Antes do «sim»:** «Revanche», «Sair da sala» e uma linha com o estado do outro («Outro jogador: a decidir» ou «a postos»). Só as duas primeiras se escolhem (`choices=2`). Assim, quem ainda não decidiu sabe se o outro já está à espera.
- **Depois do «sim»:** «Tu: a postos», o estado do outro e «Esc: sair da sala», as mesmas linhas do lobby, sem marcador (`choices=0`). O `choose` desse painel não faz nada, por isso o `draw` pode chamá-lo sempre, sem perguntar se o jogador já disse que sim.
- **A cache:** o painel faz-se uma vez e refaz-se só quando a versão muda. Há quatro conjuntos de linhas, um por cada combinação dos dois «sim»: `2 * local_ready + remote_ready` dá 0, 1, 2 ou 3. Em Python, numa conta, `True` vale 1 e `False` vale 0, porque o `bool` é um tipo especial de `int`.
- **O sítio do painel:** abaixo do resultado do HUD, como contra a IA, mas nunca a sair da janela. O painel em rede tem uma linha a mais, e o `min` sobe-o o que for preciso. Há um teste que confirma as duas coisas.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Cliente e servidor: o anfitrião decide, o convidado propõe e desenha | P8 Expanded p.30 | o `RoomMatchScreen` desenha um `HostMatch` ou um `GuestMatch` sem saber qual |
| Um timeout é uma decisão de política | P8 Expanded p.43 | 3 s de silêncio acabam a sala como uma queda (`peer_silent`, `lose`) |
| O DFA só se lembra do estado | P5 p.7 | a partida em rede vive no `RoomMatchScreen`, fora de Q, e o menu e o fim leem-na por ele |
| Produtor de eventos | P7 p.3 | o `MatchEvents` de cada ecrã da partida, com `start` na partida nova e `watch` em cada frame |
| Vida de um listener: inscrever ao ativar, tirar ao desativar | P7 p.25 | o `enter` e o `exit` do `RoomMatchScreen` inscrevem e tiram o handler do HUD |
| Observer, na forma funcional | P4 p.14 | o `_goal` como handler do `GOAL_SCORED` |
| O fim chega ao fluxo como evento, no frame seguinte | P7 pp.12–13 | o `update` dos ecrãs da partida devolve `None`; o `MATCH_ENDED` vem do handler da `app.py` |
| Estado imutável lido por quem precisa | P4 p.24 (Game Loop), ADR 0008 | os sons do minijogo ouvem os `frame_states` dos dois ecrãs da partida, como o desenho lê o `previous` e o `current` |

Fora dos slides: o `Protocol` genérico (`RoomMatch`), o *Template Method* (o `_draw_under` do menu por cima da partida), o princípio de substituição de Liskov (o L de SOLID) no `RoomMatchScreen` e o começo da partida lido do estado do lobby e não dos acontecimentos.

## O que dizer na defesa

- **Rede:** "A partida em rede não é uma subclasse do jogo: o `PlayingScreen` promete parar o relógio, e em rede o relógio não pode parar, por isso uma subclasse partia o princípio de substituição de Liskov. Os ecrãs da partida recebem a mesma `RoomSession` dos ecrãs da sala, no construtor, sem Singleton (P4 pp.18–19)."

## Perguntas que o docente pode fazer

1. **Porque é que a partida em rede não é uma subclasse do `PlayingScreen`?** Porque o `PlayingScreen` promete parar o relógio quando se sai dele, e em rede o relógio não pode parar. Uma subclasse que não cumprisse a promessa da mãe partia o princípio de substituição de Liskov, o L de SOLID: quem tivesse um `PlayingScreen` contava com a pausa e não a tinha. Duas classes pequenas, cada uma com a sua promessa, ficam mais claras.
2. **Porque não há pausa em rede?** Porque o relógio do outro PC não para. Uma pausa só de um lado deixava o outro jogador a jogar sozinho, ou à espera sem saber porquê. O Esc abre um menu com «Continuar» e «Sair da sala», e o título «A PARTIDA CONTINUA» diz que não é uma pausa. A raquete deste jogador fica parada enquanto o menu está aberto (ADR 0032).
3. **Como sabe o ecrã que a partida começou?** Compara o número de partida do lobby com o da partida que tem. Lê o estado, e não os acontecimentos, porque o anfitrião começa a partida dentro do seu `ready`, cujos acontecimentos nenhum ecrã lê, e o convidado sabe-o num `update`. Assim, o mesmo código serve aos dois e à revanche.
4. **O que acontece se o outro sair com o menu aberto, ou no fim?** O menu e o fim chamam o `update` da partida, que lê a sala primeiro. A sala acabou, e o `update` devolve `ROOM_ENDED`. A tabela leva ao lobby, que diz «O outro jogador saiu.» ou «A ligação caiu.».
5. **Porque é que, no fim em rede, depois da revanche só o Esc funciona?** Porque o «sim» não se retira, como no lobby. Se as opções ficassem, um segundo Enter com a escolha em «Sair da sala» acabava a sala para os dois. Sem opções, o painel mostra o mesmo que o lobby: «Tu: a postos», o estado do outro e «Esc: sair da sala».
6. **Em rede, porque inscrevem um `_goal` e não o `goal` do HUD?** Porque há dois HUD e o ecrã escolhe um quando a partida começa. O `exit` tem de tirar exatamente o que o `enter` inscreveu. O `_goal` é sempre o mesmo método do mesmo ecrã, e passa o golo ao HUD que estiver ativo.
7. **Um golo com o menu da sala aberto não pulsa. É um bug?** É uma escolha registada no ADR 0033. Com o menu aberto, o ecrã da partida saiu (`exit`), e o HUD deixou de ouvir. O marcador muda na mesma, porque o menu chama o mesmo `update`. Pulsar por baixo de um painel opaco quase não se via.
