# `tests/test_app.py`

**Em resumo:** testa o jogo montado como na `app.py`, com o fluxo e os ecrãs todos, mas sem janela. Dá-lhe eventos feitos à mão (teclas, fechar a janela, perder o foco), corre frames pelo mesmo passo do `run` e vê para que ecrã o jogo vai e o que acontece aos tacos. Joga também uma partida até ao fim e à revanche, entra nos ecrãs das salas com um socket de mentira, junta dois jogos, um anfitrião e um convidado, do lobby à partida em rede, ao fim e à revanche, e confirma que o F3 liga o modo de debug sem chegar ao fluxo. Nos dois jogos, os datagramas passam de um para o outro em cada frame, e um teste corta-os para ver a ligação cair. Cada frame entrega primeiro os avisos da partida (o fim, um golo), pela mesma função do jogo, e só depois corre o ecrã; um teste fá-lo com a fila verdadeira do pygame, e outro confirma que essa entrega dá o F3 ao desenho e as outras teclas ao fluxo. Cinco testes confirmam que o golo e o fim pedem o seu som ao serviço de áudio, um deles com uma partida jogada até ao fim, dois que o arranque dá o som verdadeiro quando há placa de som e o silêncio quando não há, e um que o jogo dá esse som antes de abrir a janela e o tira ao fechar. Outro confirma que as imagens chegam depois de a janela abrir e saem ao fechar. Quatro testes jogam o Espaço largado num alt-tab, contra a IA e em rede, cada um com o seu controlo. Outros quatro escrevem os códigos do menu principal e veem a paleta da Pinta mudar. São 76 testes. A janela, o relógio e o ecrã a sério ficam para o smoke test.

## O código, bloco a bloco

### Os auxiliares

**Problema:** os testes precisam dos eventos da janela sem janela, e de uma maneira curta de carregar numa tecla.

```python
FIRST_NUMBER: int = 41  # a PC's first match number; the game draws it at random
OTHER_FIRST_NUMBER: int = 200  # the other PC's own

LOCAL_IP: str = "192.168.1.98"  # this PC's card, as the room screens see it
HOST_IP: str = "192.168.1.50"  # the other PC, which made a room
HOST_PORT: int = 61000  # whatever port the host's announcements leave from
FOCUS_LOST: pygame.event.Event = pygame.event.Event(pygame.WINDOWFOCUSLOST)
FOCUS_GAINED: pygame.event.Event = pygame.event.Event(pygame.WINDOWFOCUSGAINED)
WINDOW_CLOSED: pygame.event.Event = pygame.event.Event(pygame.QUIT)
WATCHED_TICKS: int = 10  # the AI sees each state a tick late; ten ticks leave it time to answer
SOUND_TICK: int = 300  # any tick of a match: the sounds do not read it


def _key(event_type: int, key: int) -> pygame.event.Event:
    return pygame.event.Event(event_type, key=key)


def _tap(flow: Flow[Screen], key: int) -> None:
    handle_event(_key(pygame.KEYDOWN, key), flow)
    handle_event(_key(pygame.KEYUP, key), flow)
```

- `pygame.event.Event(tipo, campos…)` cria um evento igual aos que o SDL entrega. Não precisa de janela nem de `pygame.init()`.
- O `_tap` é um toque: a tecla desce e sobe, e os dois eventos passam pelo `handle_event`, como no jogo.
- O `FIRST_NUMBER` e o `OTHER_FIRST_NUMBER` são os primeiros números de partida de cada PC. No jogo, saem ao calhas ([`app.md`](../party/app.md)); aqui são fixos, para o teste saber que número a partida deve ter. São diferentes, para se ver de que PC veio o número.
- O `LOCAL_IP` é a placa deste PC nos testes das salas; o `HOST_IP` e o `HOST_PORT` são de onde vem o anúncio do outro PC. A porta não conta para nada, mas o socket entrega sempre um endereço com porta.
- O `WATCHED_TICKS` é quanto tempo o teste da IA observa. A IA vê cada estado com um tick de atraso, e dez ticks chegam e sobram para ela reagir, se fosse reagir.
- O `SOUND_TICK` é o tick dos eventos de golo e de fim que os testes dos sons publicam à mão. Os handlers dos sons não o leem; está lá porque os eventos do jogo trazem sempre o tick.

**Problema:** o fim de uma partida chega ao fluxo como evento de jogo, um frame depois de ser publicado (#15). Os testes de dois PCs precisam também de uma partida em rede que acabe logo, e de saber quantos frames leva esse fim a chegar ao convidado.

```python
# A game event reaches its handlers at the start of the frame after the one that published it (P7 p.13).
EVENT_DELAY_FRAMES: int = 1
# Frames for a match won on its first tick to end on the guest too: in one the host plays that tick
# and sends the state; in the next the guest reads it and draws it at once, still, as it draws any
# first state until its drawn moment gets there, and publishes the end, which its flow hears next.
END_TO_GUEST_FRAMES: int = 2 + EVENT_DELAY_FRAMES

RoomFactory = Callable[[RoomSession, int, KeyboardController], RoomMatch[Any]]


def won_in_room(session: RoomSession, number: int, keyboard: KeyboardController) -> RoomMatch[HockeyState]:
    """A room's match, made as `party.app` makes one, that the host's seat wins on its first tick."""
    return match_in_room(WonAtOnce, session, number, keyboard)
```

- **O `EVENT_DELAY_FRAMES` é o frame que um evento de jogo espera.** O ecrã publica o fim no `update` de um frame; o `run` entrega-o no início do frame seguinte (P7 p.13), e só aí o fluxo muda de ecrã. Com nome, os testes dizem porque esperam esse frame, em vez de um `+ 1` sem explicação.
- O `END_TO_GUEST_FRAMES` conta o caminho do estado final. No primeiro frame, o anfitrião joga o tick que a partida ganha e manda o estado; no segundo, o convidado lê-o e publica o fim; no terceiro, o fluxo do convidado ouve-o. O convidado não espera os 3 ticks de atraso (`PLAYOUT_DELAY_TICKS`): até o momento desenhado chegar ao primeiro estado, desenha-o parado ([`remote_state.md`](../party/net/remote_state.md), o `frame`). Aqui, esse primeiro estado já é o fim. Num hóquei a sério, o fim nunca é o primeiro estado, e chega com o atraso de sempre.
- O `RoomFactory` é um nome para o tipo da função que faz a partida de uma sala: recebe a sala, o número da partida e o teclado. É a mesma forma do `hockey_in_room` de [`app.md`](../party/app.md). Um nome para um tipo comprido chama-se *alias* de tipo ([`bases.md`](../../bases.md#genéricos)).
- O `won_in_room` faz uma partida de sala como o jogo a faz, pelo mesmo `match_in_room`, mas com o `WonAtOnce` ([`doubles.md`](doubles.md)): o lugar do anfitrião ganha no primeiro tick. Assim, o fim e a revanche em rede testam-se sem jogar um hóquei inteiro. O `HostMatch` e o `GuestMatch` são os verdadeiros; só o minijogo é de mentira.

**Problema:** um frame dos testes tem de ser igual a um frame do `run`: primeiro os eventos de jogo à espera, depois o passo do ecrã.

```python
def _renderers() -> MinigameRenderers:
    return MinigameRenderers({MinigameId.HOCKEY: HockeyRenderer(), MinigameId.PAINT: PaintRenderer()})


def _frame(flow: Flow[Screen], queue: EventQueue, renderer: MinigameRenderers, frame_ns: int) -> None:
    """One frame as `run` makes it, with no keys: first the game events the last frame published,
    through the same `deliver_events` (P7 p.13), then the screen's own step."""
    deliver_events(queue.take(), queue.events, flow, renderer)
    update_screen(flow, frame_ns)
```

- O `queue.take()` faz à lista de teste o que o `pygame.event.get()` faz à fila do pygame: devolve o que estava à espera e esvazia-a ([`doubles.md`](doubles.md#eventqueue-a-fila-do-pygame-numa-lista)).
- Essa lista vai para o `deliver_events`, a mesma função que o `run` chama ([`app.md`](../party/app.md#deliver_events)). Entrega cada evento de jogo aos seus handlers; entre eles está o handler do fim, que o `build_flow` inscreveu e que muda o ecrã. Por isso o `_frame` recebe o desenho: o `deliver_events` precisa dele para o F3. Com a mesma função, um erro na entrega do jogo também faz falhar estes testes; com uma cópia nos testes, passavam.
- Depois, o `update_screen` corre o passo do ecrã aberto, como no `run`.
- O `_renderers` monta os desenhos dos dois minijogos como o `run` os monta: um `MinigameRenderers` que escolhe o desenho pelo id de cada estado ([`app.md`](../party/app.md)).
- As teclas não passam por aqui: os testes dão-nas com o `_tap`, entre frames, como chegariam pelo `event.get()`.

**Problema:** cada teste precisa do jogo montado como na `app.py`, e muitos precisam de começar já numa partida.

```python
class AppTest(unittest.TestCase):
    def setUp(self) -> None:
        self.down: set[int] = set()  # the keys SDL would say are down
        self.sockets: list[FakeSocket] = []  # every socket the room screens opened, in order
        self._assemble(hockey_against_ai)

    def _assemble(
        self, make_match: Callable[[KeyboardController], GameLoop[HockeyState]], events: GameEvents | None = None
    ) -> None:
        """The game put together as `run` does it, with the matches `make_match` makes. Its game
        events wait in `self.queue`, a list, unless a test gives `events` of its own."""
        keyboard = KeyboardController()
        self.renderer: MinigameRenderers = _renderers()
        self.queue: EventQueue = EventQueue()
        self.events: GameEvents = self.queue.events if events is None else events
        self.choice: MinigameChoice = MinigameChoice({
            MinigameId.HOCKEY: (AIOption(AGAINST_AI_LABEL, make_match),),
            MinigameId.PAINT: (AIOption(AGAINST_AI_LABEL, paint_against_ai),),
            MinigameId.PETANQUE: AGAINST_AI[MinigameId.PETANQUE],
        }, NETWORKED)
        self.playing: PlayingScreen[Any] = PlayingScreen(
            keyboard, self.choice.against_ai, self.renderer, Hud(), self.events, self.down.__contains__
        )
        self.net: FakeRoomNetwork = FakeRoomNetwork()
        self.session: RoomSession = RoomSession(
            MinigameId.HOCKEY, MatchNumbers(FIRST_NUMBER), self.net.open_port, self.net.connect
        )
        room = RoomMatchScreen(
            self.session, keyboard, hockey_in_room, self.renderer, self.events, self.down.__contains__
        )
        self.flow: Flow[Screen] = build_flow(
            self.playing, room, self._announcer, self._finder, self.net.listen, self.session, self.events, self.choice
        )

    def _announcer(self) -> RoomAnnouncer:
        """The host's network, on a socket that never touches the real one."""
        self.sockets.append(FakeSocket())
        return RoomAnnouncer(MinigameId.HOCKEY, self.sockets[-1], (LOCAL_IP,))

    def _finder(self) -> RoomFinder:
        self.sockets.append(FakeSocket())
        return RoomFinder(self.sockets[-1], (LOCAL_IP,))

    def _choose_mode(self, option: int) -> None:
        """From the main menu to the mode, then the option that many lines down."""
        _tap(self.flow, pygame.K_RETURN)  # Jogar
        _tap(self.flow, pygame.K_RETURN)  # Hóquei
        for _ in range(option):
            _tap(self.flow, pygame.K_DOWN)
        _tap(self.flow, pygame.K_RETURN)

    def _match(self) -> GameLoop[Any]:
        loop = self.playing.match
        if loop is None:
            raise AssertionError("no match")
        return loop

    def _start_match(self) -> GameLoop[HockeyState]:
        for _ in range(3):  # Jogar, Hóquei, Contra a IA
            _tap(self.flow, pygame.K_RETURN)
        return self._match()

    def _tick(self, ticks: int = 1) -> None:
        """Frames of one tick each, as the window loop makes them."""
        for _ in range(ticks):
            _frame(self.flow, self.queue, self.renderer, TICK_NS)
```

- O `_assemble` monta o jogo com as mesmas peças do `run`: o ecrã do jogo, o da partida em rede e o `build_flow` à volta deles. Os dois ecrãs partilham o teclado, o desenho e os eventos de jogo, como no `run` ([`app.md`](../party/app.md)), porque há um só teclado, uma só janela e uma só fila. Há três diferenças: a pergunta das teclas premidas, que aqui é um conjunto que o teste controla (`self.down`, vazio), a rede das salas e a fila de eventos, que é uma lista de teste (`self.queue`) em vez da do pygame.
- **O `events` é opcional.** Sem ele, os eventos de jogo vão para a lista do `self.queue`. Um teste pode dar um `GameEvents` seu: o da fila verdadeira do pygame usa-o (bloco da revanche). O desenho fica em `self.renderer`, porque cada frame o passa ao `deliver_events`.
- O `a if condição else b` escolhe entre dois valores numa linha: dá `a` se a condição for verdadeira e `b` se não. Chama-se expressão condicional. Aqui dá a fila de teste quando o teste não trouxe a sua.
- **A rede das salas:** o `_announcer` e o `_finder` são as funções que os ecrãs das salas chamam ao entrar. Fazem o anúncio e a procura verdadeiros, mas sobre um `FakeSocket` ([`doubles.md`](doubles.md)), e guardam cada socket em `self.sockets`, pela ordem em que abriu. Assim, o teste vê o que saiu, põe anúncios para ler e confirma que o socket fechou.
- **A sala:** o `RoomSession` é o mesmo do jogo, montado como no `run`, mas sobre um `FakeRoomNetwork` ([`doubles.md`](doubles.md)): as portas UDP, as esperas pelo convidado e as ligações são de mentira, e o duplo guarda cada uma, para o teste ver se fechou.
- O `_choose_mode` leva do menu principal ao modo e escolhe a opção que está tantas linhas abaixo: 1 é «Criar sala», 2 é «Procurar sala».
- O `setUp` monta-o com a partida a sério, o hóquei contra a IA (`hockey_against_ai`). O teste do fim monta-o outra vez com uma partida que acaba logo (bloco da revanche).
- **O minijogo escolhido:** como no `run`, o ecrã do jogo recebe o `choice.against_ai`, que monta a partida do minijogo escolhido no menu. O `make_match` do teste fica no lugar do hóquei, que tem uma só opção, a «Contra a IA»; a Pinta é a verdadeira (`paint_against_ai`), também com uma só opção, e a petanca é a do jogo (`AGAINST_AI[MinigameId.PETANQUE]`), com os seus três níveis. O `NETWORKED` é o do jogo: só o hóquei tem salas. A partida pode ser de qualquer minijogo, por isso o tipo é `GameLoop[Any]` (`Any` aceita qualquer tipo).
- O `_start_match` faz o que o jogador faz: três Enter, Jogar, Hóquei e Contra a IA. Devolve a partida criada.
- O `_tick` corre frames de um tick pelo `_frame`, igual ao frame do `run` ([`app.md`](../party/app.md)). Assim, a partida só anda se o jogo estiver mesmo no ecrã do jogo, e o fim da partida chega ao fluxo como no jogo: publicado num frame, ouvido no início do seguinte.

### Abrir, começar e fechar

**Problema:** o jogo tem de abrir no menu, chegar ao hóquei com três escolhas e fechar a janela de qualquer ecrã.

```python
    def test_the_game_opens_on_the_main_menu_with_no_match(self) -> None:
        self.assertIs(self.flow.current, ScreenId.MAIN_MENU)
        self.assertIsNone(self.playing.match)

    def test_three_enters_start_the_hockey_against_the_ai(self) -> None:
        loop = self._start_match()
        self.assertIs(self.flow.current, ScreenId.PLAYING)
        self.assertEqual(loop.current.tick, 0)

    def test_closing_the_window_quits_from_the_menu(self) -> None:
        handle_event(WINDOW_CLOSED, self.flow)
        self.assertTrue(self.flow.finished)

    def test_closing_the_window_quits_from_a_match(self) -> None:
        self._start_match()
        handle_event(WINDOW_CLOSED, self.flow)
        self.assertTrue(self.flow.finished)
```

- O jogo abre no menu principal, sem partida: só a escolha a cria.
- Três Enter levam ao jogo, com uma partida nova no tick 0. É o critério do M1: escolhe-se o hóquei no menu.
- Fechar a janela acaba o jogo, do menu e do meio de uma partida.

### Do teclado ao taco

**Problema:** no jogo, uma tecla tem de chegar ao taco pelo caminho todo.

```python
    def test_keys_reach_the_left_paddle_through_the_keyboard(self) -> None:
        loop = self._start_match()
        start = loop.current.paddles[0].x
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), self.flow)
        self._tick()
        self.assertGreater(loop.current.paddles[0].x, start)
```

- Um `KEYDOWN` do D e um tick depois, o taco da esquerda está mais à direita. Prova o caminho inteiro: o `handle_event` passa a tecla ao ecrã do jogo, que a passa ao teclado; o loop pede-lhe comandos, o `Move` escreve a intenção e a simulação move o taco.

**Problema:** largar uma tecla tem de parar o taco, e a IA tem de jogar sozinha no taco da direita sem o que o jogador faz no da esquerda a mexer.

```python
    def test_letting_go_of_a_key_stops_the_paddle(self) -> None:
        loop = self._start_match()
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), self.flow)
        self._tick()
        moved_to = loop.current.paddles[0].x
        handle_event(_key(pygame.KEYUP, pygame.K_d), self.flow)
        self._tick()
        self.assertEqual(loop.current.paddles[0].x, moved_to)

    def test_the_ai_plays_the_right_paddle_whatever_the_left_one_does(self) -> None:
        loop = self._start_match()
        left_start, right_start = loop.current.paddles[0].x, loop.current.paddles[1]
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), self.flow)
        self._tick(WATCHED_TICKS)
        self.assertGreater(loop.current.paddles[0].x, left_start)  # the left paddle did move
        self.assertEqual(loop.current.paddles[1], right_start)  # on its spot, level with the puck
```

- Largar o D para o taco no tick seguinte. Sem este teste, um `handle_event` que esquecesse os `KEYUP` passava em todos os outros, e no jogo o taco nunca mais parava.
- A IA joga no taco da direita. Com o D premido durante dez ticks, o taco da esquerda anda e o da direita não sai do sítio, porque já está na sua linha, à altura do disco parado. Se a IA fosse montada com o lugar errado (`HockeyAI(seat=0)` na posição 1 do tuplo), leria o taco da esquerda a afastar-se da baliza "dela" e mexeria o da direita, e o teste falhava.
- Os dois nasceram de um teste de mutação: trocar o `release` da tecla por `pass`, ou `seat=1` por `seat=0`, deixava os testes todos a passar. Agora cada uma dessas mudanças faz falhar um teste.

### A pausa: o Esc e o foco

**Problema:** o Esc tem de abrir e fechar a pausa, e perder o foco tem de abrir a pausa no jogo e não fazer nada nos menus.

```python
    def test_esc_pauses_a_match_and_esc_again_resumes_it(self) -> None:
        loop = self._start_match()
        _tap(self.flow, BACK_KEY)
        self.assertIs(self.flow.current, ScreenId.PAUSED)
        self.assertEqual(loop.advance(NANOSECONDS_PER_SECOND), 0)  # the clock stopped
        _tap(self.flow, BACK_KEY)
        self.assertIs(self.flow.current, ScreenId.PLAYING)
        self.assertFalse(loop.paused)

    def test_losing_focus_in_a_match_opens_the_pause_and_coming_back_keeps_it(self) -> None:
        loop = self._start_match()
        handle_event(FOCUS_LOST, self.flow)
        self.assertIs(self.flow.current, ScreenId.PAUSED)
        handle_event(FOCUS_GAINED, self.flow)
        self.assertIs(self.flow.current, ScreenId.PAUSED)  # the player chooses when to go on
        self.assertTrue(loop.paused)

    def test_losing_focus_on_a_menu_changes_nothing(self) -> None:
        handle_event(FOCUS_LOST, self.flow)
        self.assertIs(self.flow.current, ScreenId.MAIN_MENU)
```

- O Esc no jogo abre a pausa, e com ela aberta um segundo inteiro não corre nenhum tick. Outro Esc volta ao jogo, com o relógio a andar.
- Perder o foco no jogo abre a pausa. **Voltar à janela deixa a pausa aberta**: é o jogador que escolhe quando continuar (ADR 0024). Antes do fluxo, voltar à janela retomava sozinho.
- Perder o foco no menu principal não faz nada: é um laço do DFA.

### O alt-tab com uma tecla premida

**Problema:** se o jogador largar uma tecla noutra janela e o `KEYUP` se perder, o taco não pode ficar a andar quando o jogo continuar.

```python
    def test_a_key_held_through_an_alt_tab_stops_on_the_first_tick_back(self) -> None:
        """If the key's release is lost with the focus, the Neutral stops it on the first tick back."""
        loop = self._start_match()
        handle_event(_key(pygame.KEYDOWN, pygame.K_d), self.flow)
        self._tick()
        moved_to = loop.current.paddles[0].x
        handle_event(FOCUS_LOST, self.flow)
        handle_event(FOCUS_GAINED, self.flow)
        _tap(self.flow, pygame.K_RETURN)  # Continuar
        self._tick()
        self.assertEqual(loop.current.paddles[0].x, moved_to)
```

- O caso que motivou o `Neutral` (ADR 0009): o jogador tem o D premido, faz alt-tab e larga a tecla noutra janela. O `KEYUP` da mão nunca chega ao jogo. Ao voltar, escolhe Continuar, e o primeiro tick já não move o taco.
- A medição da #48 mostrou que o SDL 2.32, no Windows, manda ele próprio um `KEYUP` de cada tecla premida, logo antes da perda de foco ([`measure_focus_keys.md`](../tools/measure_focus_keys.md)). O teste não o manda: cobre o pior caso, o de um sistema que não o mande, e aí só o `Neutral` para o taco.
- O `self.down` está vazio: o SDL diria que nenhuma tecla está em baixo, por isso o `hold_pressed` não junta nada.

### O Espaço largado no frame do alt-tab (#48)

**Problema:** num alt-tab com o Espaço premido, o SDL manda o `KEYUP` do Espaço e a perda de foco no mesmo frame, por esta ordem, e esse `KEYUP` não pode lançar.

```python
    def _hold_the_space_in_the_pinta(self) -> GameLoop[Any]:
        """Into the Pinta against the AI, with the space held long enough to be charging."""
        _tap(self.flow, pygame.K_RETURN)  # Jogar
        _tap(self.flow, pygame.K_DOWN)
        _tap(self.flow, pygame.K_RETURN)  # Pinta a arena
        _tap(self.flow, pygame.K_RETURN)  # Contra a IA
        handle_event(_key(pygame.KEYDOWN, pygame.K_SPACE), self.flow)
        self._tick(ALT_TAB_CHARGE_FRAMES)
        return self._match()

    def test_a_charge_let_go_in_the_frame_of_an_alt_tab_does_not_shoot(self) -> None:
        """What SDL sent at an alt-tab with the space held (#48): its KEYUP, then the focus loss, in
        one frame's events. The release waits in the keyboard's queue, the focus loss opens the
        pause, and the match screen's exit lets go of it before any tick."""
        loop = self._hold_the_space_in_the_pinta()
        deliver_events([_key(pygame.KEYUP, pygame.K_SPACE), FOCUS_LOST], self.events, self.flow, self.renderer)
        _tap(self.flow, pygame.K_RETURN)  # Continuar
        self._tick()
        self.assertEqual(_balls_of(loop.current, KEYBOARD_SEAT), 0)

    def test_a_charge_let_go_a_frame_before_the_alt_tab_shoots(self) -> None:
        """The control of the test above: with the KEYUP one frame earlier, that frame's tick reads
        the release before the focus loss comes, and the ball goes."""
        loop = self._hold_the_space_in_the_pinta()
        deliver_events([_key(pygame.KEYUP, pygame.K_SPACE)], self.events, self.flow, self.renderer)
        self._tick()
        deliver_events([FOCUS_LOST], self.events, self.flow, self.renderer)
        _tap(self.flow, pygame.K_RETURN)  # Continuar
        self._tick()
        self.assertEqual(_balls_of(loop.current, KEYBOARD_SEAT), 1)
```

- **Porquê a Pinta:** o hóquei não usa o Espaço. Na Pinta, largar o Espaço lança uma bola, que fica no ar 49 ticks e aparece no estado (`balls`), com o lugar de quem a lançou. O `_balls_of` conta as bolas de um lugar, e o `KEYBOARD_SEAT` (0) é o lugar do teclado contra a IA. As bolas da IA, no lugar 1, não contam.
- O `_hold_the_space_in_the_pinta` entra na Pinta pelo menu e segura o Espaço durante `ALT_TAB_CHARGE_FRAMES` (10) frames de um tick: a carga está a meio quando vem o alt-tab.
- **O lote:** o `deliver_events` recebe os dois eventos numa lista, como o `run` recebe a lista do `pygame.event.get()` no início de um frame. O `KEYUP` põe um `Release` na fila do teclado. A perda de foco abre a pausa, e o `exit` do `PlayingScreen` chama o `let_go`, que esvazia a fila. Depois de Continuar, o tick seguinte não lança nada.
- **O controlo:** o mesmo, com um frame pelo meio. O `KEYUP` chega num frame, o `update` desse frame corre um tick, que lê o `Release` e lança, e só depois vem a perda de foco. A bola está no ar. Sem o controlo, um teste que nunca lançasse por outra razão (o Espaço mal escolhido, a Pinta sem bolas no estado) passava no primeiro sem provar nada.
- Com o `let_go` desligado, o primeiro teste falha e o controlo continua a passar. Assim se vê que é o `let_go` que trava o lançamento.

### Sair da pausa, o fim e a revanche

**Problema:** a pausa tem de levar ao menu principal, uma partida que acaba tem de levar ao fim, e a revanche tem de começar uma partida nova.

```python
    def test_the_pause_leads_back_to_the_main_menu(self) -> None:
        self._start_match()
        _tap(self.flow, BACK_KEY)
        _tap(self.flow, pygame.K_DOWN)  # Menu principal
        _tap(self.flow, pygame.K_RETURN)
        self.assertIs(self.flow.current, ScreenId.MAIN_MENU)

    def test_a_match_played_to_the_end_offers_a_rematch_that_starts_another(self) -> None:
        self._assemble(won_at_once)  # the left seat wins on the first tick
        old = self._start_match()
        self._tick(1 + EVENT_DELAY_FRAMES)  # the tick that ends it, then the frame that hears the end
        self.assertIs(self.flow.current, ScreenId.MATCH_OVER)
        update_screen(self.flow, END_INPUT_DELAY_NS)  # the moment the end ignores keys goes by
        _tap(self.flow, pygame.K_RETURN)  # Revanche
        self.assertIs(self.flow.current, ScreenId.PLAYING)
        self.assertIsNot(self._match(), old)
        self.assertEqual(self._match().current.tick, 0)

    def test_an_end_heard_after_the_focus_went_still_shows_and_not_the_pause(self) -> None:
        """Should the focus come out of the queue before the end, the pause opens, and the end, which
        is published once, must still land: "Continuar" would go back to a match already over."""
        self._assemble(won_at_once)
        self._start_match()
        self._tick()  # the tick that ends it publishes the end
        handle_event(FOCUS_LOST, self.flow)  # the focus goes first
        self.assertIs(self.flow.current, ScreenId.PAUSED)
        self._tick()  # the frame that hears the end
        self.assertIs(self.flow.current, ScreenId.MATCH_OVER)

    def test_on_pygames_queue_the_end_comes_out_before_the_next_frames_keys(self) -> None:
        """`deliver_events`, as `run` calls it, on pygame's own queue with no window (SDL's dummy
        driver): the frame of P7 p.28, publication, delivery and reaction, with the real queue."""
        self.enterContext(mock.patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}))
        pygame.display.init()
        self.addCleanup(pygame.display.quit)
        pygame.event.clear()
        events = GameEvents()  # pygame's own post, as in `run`
        heard_on: list[ScreenId] = []  # the screen on when the end came out of the queue
        events.subscribe(MATCH_OVER, lambda _event: heard_on.append(self.flow.current))  # before the flow's
        self._assemble(won_at_once, events)
        self._start_match()
        update_screen(self.flow, TICK_NS)  # the tick that ends the match publishes the end
        pygame.event.post(_key(pygame.KEYDOWN, BACK_KEY))  # then the player presses Esc
        deliver_events(pygame.event.get(), events, self.flow, self.renderer)
        self.assertEqual(heard_on, [ScreenId.PLAYING])  # the end came out first, with the match still on
        self.assertIs(self.flow.current, ScreenId.MATCH_OVER)  # and the Esc found the end, which ignores it
```

- Na pausa, a segunda opção é o menu principal.
- **O fim e a revanche:** jogar cinco golos num teste levava minutos de jogo. Em vez disso, o teste monta o jogo com o `won_at_once`, uma partida que a esquerda ganha no primeiro tick ([`doubles.md`](doubles.md)). O resto é o caminho do jogo: três Enter até à partida e dois frames. No primeiro, a esquerda ganha e o ecrã do jogo publica o fim. No segundo, a entrega dos eventos leva o fim ao handler do `build_flow`, e o fluxo vai para o fim (`EVENT_DELAY_FRAMES`, P7 p.13).
- Passado o meio segundo em que o fim ignora as teclas, o Enter escolhe a Revanche. O jogo volta ao ecrã do jogo com outra partida, no tick 0. Prova que a opção «Revanche» está ligada ao `new_match` do mesmo ecrã do jogo.
- É o caminho inteiro que o M1 pede (menu, partida até ao fim, revanche), sem janela. Sem o handler do fim inscrito no `build_flow`, ou sem a entrega no início do frame, o jogo ficava no ecrã do jogo depois de alguém ganhar, e este teste falha.
- **O fim ouvido depois do foco.** O fim publica-se num frame e ouve-se no início do seguinte. Se o foco sair entre os dois, e o SDL o puser na fila antes do fim, o fluxo abre a pausa primeiro. O fim só se publica uma vez, por isso a pausa tem de o ouvir: sem a regra (pausa, fim) do fluxo ([`flow.md`](../party/core/flow.md)), o fim perdia-se e o «Continuar» voltava a uma partida já acabada. O teste põe o foco entre o tick que acaba a partida e o frame que ouve o fim, e confirma que o jogo vai para o fim e não fica na pausa (ADR 0033).
- **A fila verdadeira do pygame.** Os outros testes usam a lista do `EventQueue`; este usa a fila do pygame, sem janela, com o driver de vídeo `dummy` do SDL (o mesmo do smoke test). O `mock.patch.dict` muda a variável de ambiente só durante o teste, e o `enterContext` desfá-la no fim; o `addCleanup` fecha o vídeo do pygame, para não ficar ligado nos testes seguintes. O `event.clear()` esvazia a fila antes de começar.
- O `GameEvents()` sem argumentos publica com o `pygame.event.post`, como no `run`. Um ouvinte inscrito antes do do `build_flow` guarda o ecrã que estava aberto quando o fim saiu da fila.
- Depois, faz um frame como o `run`: o tick que acaba a partida publica o fim, o jogador carrega no Esc, e o `deliver_events` recebe a lista do `pygame.event.get()`. O fim sai da fila primeiro, ainda com a partida no ecrã (`heard_on == [PLAYING]`), e o Esc chega ao ecrã do fim, que o ignora no primeiro meio segundo. Prova a ordem do frame da P7 p.28 (publicar, entregar, reagir) com a fila a sério, e não com a nossa imitação dela. Sem a entrega dos eventos de jogo, ou com as teclas entregues antes deles, falha.

### As salas: criar, procurar e fechar

**Problema:** as opções novas do modo têm de levar aos ecrãs das salas sem estragar o caminho para a partida, e cada ecrã tem de abrir a rede ao entrar e fechá-la em qualquer saída.

```python
    def test_against_the_ai_stays_the_first_mode_so_three_enters_still_play(self) -> None:
        """The smoke test goes into a match with three Enters (README, how to run)."""
        mode = self.flow.screens[ScreenId.CHOOSE_MODE]
        if not isinstance(mode, MenuScreen):
            raise AssertionError("the mode screen is not a menu")
        self.assertEqual([item.label for item in mode.items], ["Contra a IA", "Criar sala", "Procurar sala"])

    def test_making_a_room_announces_it_until_esc_goes_back_to_the_mode(self) -> None:
        self._choose_mode(1)  # Criar sala
        self.assertIs(self.flow.current, ScreenId.HOST_ROOM)
        update_screen(self.flow, TICK_NS)
        self.assertEqual(len(self.sockets[0].sent), 1)  # announced on the first frame
        _tap(self.flow, BACK_KEY)
        self.assertIs(self.flow.current, ScreenId.CHOOSE_MODE)
        self.assertTrue(self.sockets[0].closed)

    def test_finding_rooms_lists_the_one_announced(self) -> None:
        self._choose_mode(2)  # Procurar sala
        self.assertIs(self.flow.current, ScreenId.FIND_ROOM)
        self.sockets[0].inbox.append((pack_announcement(MinigameId.HOCKEY), (HOST_IP, HOST_PORT)))
        update_screen(self.flow, TICK_NS)
        screen = self.flow.screens[ScreenId.FIND_ROOM]
        if not isinstance(screen, FindRoomScreen) or screen.network is None:
            raise AssertionError("no room finder open")
        self.assertEqual(screen.network.rooms, (Room(HOST_IP, MinigameId.HOCKEY),))

    def test_closing_the_window_on_a_room_screen_closes_its_socket(self) -> None:
        self._choose_mode(2)
        handle_event(WINDOW_CLOSED, self.flow)
        self.assertTrue(self.flow.finished)
        self.assertTrue(self.sockets[0].closed)

    def test_each_visit_to_a_room_screen_opens_a_new_socket(self) -> None:
        self._choose_mode(1)
        _tap(self.flow, BACK_KEY)
        _tap(self.flow, pygame.K_DOWN)
        _tap(self.flow, pygame.K_RETURN)  # Criar sala again
        self.assertEqual(len(self.sockets), 2)
        self.assertEqual([sock.closed for sock in self.sockets], [True, False])

    def test_making_a_room_listens_for_the_guest_until_esc(self) -> None:
        self._choose_mode(1)  # Criar sala
        self.assertEqual([listener.closed for listener in self.net.listeners], [False])
        _tap(self.flow, BACK_KEY)
        self.assertEqual([listener.closed for listener in self.net.listeners], [True])

    def test_closing_the_window_while_joining_ends_the_connection(self) -> None:
        self._choose_mode(2)  # Procurar sala
        self.sockets[0].inbox.append((pack_announcement(MinigameId.HOCKEY), (HOST_IP, HOST_PORT)))
        update_screen(self.flow, TICK_NS)
        _tap(self.flow, pygame.K_RETURN)  # the room
        self.assertIs(self.flow.current, ScreenId.JOINING)
        handle_event(WINDOW_CLOSED, self.flow)
        self.assertTrue(self.flow.finished)
        self.assertTrue(self.net.links[0].closed)
        self.assertTrue(self.net.ports[0].closed)
```

- **«Contra a IA» continua em primeiro.** O smoke test entra numa partida com três Enter, e uma opção nova à frente levava-o a uma sala. O teste fixa a ordem das três opções. O `isinstance` confirma que o ecrã do modo é um menu antes de ler as opções, e o Pyright fica a saber o tipo.
- **Criar sala:** no primeiro frame sai um anúncio pelo socket. O Esc volta ao modo, e o socket fica fechado: o `exit` do ecrã correu.
- **Procurar sala:** o teste põe um anúncio do hóquei na caixa do socket, como se viesse do outro PC, e corre um frame. A lista da procura passa a ter a sala, com o IP de onde veio. O anúncio é feito pelo `pack_announcement` do jogo, o mesmo que o anfitrião manda ([`rooms.md`](../party/net/rooms.md)).
- **Fechar a janela num ecrã de sala** leva ao EXIT e fecha o socket: para o fluxo, fechar a janela é uma saída como as outras, e o `exit` do ecrã corre na mesma.
- **Cada visita abre um socket novo:** entrar, sair e voltar a entrar dá dois sockets, o primeiro fechado e o segundo aberto. Assim, as placas de rede leem-se outra vez, e quem ligou o Wi-Fi entretanto passa a anunciar por ele.
- **Criar sala também espera pelo convidado:** ao entrar, abre-se uma espera TCP (`listeners`, aberta); o Esc fecha-a. Sem isto, a porta do lobby ficava ocupada e a sala seguinte não a conseguia abrir.
- **Fechar a janela enquanto se liga** acaba a ligação: o convidado escolheu a sala e está no `JOINING`; fechar a janela leva ao EXIT, o `exit` do ecrã de espera vê que os dois ainda não se conhecem e sai da sala. A ligação TCP e a porta UDP ficam fechadas. No lobby, o mesmo caminho passa pelo `finally` do `run`, que não tem teste ([`app.md`](../party/app.md)).
- Estes testes passam pela `app.py` inteira: o menu, a tabela, o `enter` e o `exit` dos ecrãs, e a rede das salas. O formato do anúncio e a lista testam-se à parte, no [`test_rooms.md`](test_rooms.md); o que os ecrãs mostram, no [`test_screens.md`](test_screens.md).

### Nenhuma opção é um beco sem saída

**Problema:** uma opção sem regra na tabela corria a sua ação (por exemplo, criar uma partida) e deixava o jogador no mesmo ecrã, sem resposta.

```python
    def test_no_option_of_any_menu_is_a_dead_end(self) -> None:
        """An option with no rule would run its action and leave the player where they were."""
        for screen_id, screen in self.flow.screens.items():
            if isinstance(screen, MenuScreen):
                for item in screen.items:
                    self.assertIsNot(next_screen(screen_id, item.event), screen_id, (screen_id, item.label))
```

- Percorre os ecrãs do jogo montado (`flow.screens`) e, nos menus, cada opção (`items`).
- Para cada uma, pergunta à tabela para onde leva o símbolo dela a partir daquele ecrã. Se a resposta for o próprio ecrã, é um laço: a opção não leva a lado nenhum, e o teste diz qual (o terceiro argumento do `assertIsNot` é a mensagem de erro).
- O `isinstance` deixa de fora os ecrãs que não são menus: o jogo e a saída.
- As opções «Criar sala» e «Procurar sala» da #18 passaram por aqui: sem as regras delas na tabela, este teste falhava. O mesmo vale para as opções que vierem.

### A Pinta no menu, e um desenho por minijogo

**Problema:** a Pinta tem de se escolher no menu e jogar-se contra a IA; o menu dos modos não pode oferecer salas a um minijogo que ainda não se joga em rede; e cada estado tem de ser desenhado pelo desenho do seu minijogo.

```python
    def test_the_pinta_is_the_second_minigame_and_plays_against_the_ai(self) -> None:
        _tap(self.flow, pygame.K_RETURN)  # Jogar
        _tap(self.flow, pygame.K_DOWN)
        _tap(self.flow, pygame.K_RETURN)  # Pinta a arena
        mode = self.flow.screens[ScreenId.CHOOSE_MODE]
        if not isinstance(mode, MenuScreen):
            raise AssertionError("the mode screen is not a menu")
        self.assertEqual([item.label for item in mode.items], ["Contra a IA", "Criar sala", "Procurar sala"])
        _tap(self.flow, pygame.K_RETURN)
        self.assertIs(self.flow.current, ScreenId.PLAYING)
        self.assertIsInstance(self._match().current, PaintState)
        self.assertNotEqual(self._match().current.seed, OPEN_SEED)  # an arena with blocks, drawn at random
        self._tick(2)
        self.assertEqual(self._match().current.tick, 2)

    def test_going_back_from_the_pinta_to_the_hockey_brings_the_rooms_back(self) -> None:
        _tap(self.flow, pygame.K_RETURN)  # Jogar
        _tap(self.flow, pygame.K_DOWN)
        _tap(self.flow, pygame.K_RETURN)  # Pinta a arena
        _tap(self.flow, BACK_KEY)
        _tap(self.flow, pygame.K_RETURN)  # Hóquei: each visit to a menu starts on its first option
        mode = self.flow.screens[ScreenId.CHOOSE_MODE]
        if not isinstance(mode, MenuScreen):
            raise AssertionError("the mode screen is not a menu")
        self.assertEqual([item.label for item in mode.items], ["Contra a IA", "Criar sala", "Procurar sala"])
        _tap(self.flow, pygame.K_RETURN)
        self.assertIsInstance(self._match().current, HockeyState)
```

- **A Pinta é a segunda opção:** uma seta para baixo e um Enter escolhem-na. Desde a #32, o menu dos modos da Pinta também tem as salas; o Enter em «Contra a IA» abre uma partida cujo estado é um `PaintState`, numa arena com blocos: a semente sorteada nunca é a 0 (#30). Dois ticks depois, o estado está no tick 2: a partida anda.
- **Voltar ao hóquei devolve as salas:** o menu dos modos lê as opções em cada visita ([`screens.md`](../party/screens.md), o `ChangingMenuScreen`). Sem isso, as opções da Pinta ficavam presas e o hóquei perdia as salas. O mesmo teste confirma que a partida aberta a seguir é do hóquei: a escolha guardada mudou.

### Os níveis da petanca: `test_the_petanque_offers_its_three_levels_and_plays_the_one_picked` e `MinigameChoiceTest`

**Problema:** a petanca tem três níveis contra a IA (#35 e #36). O menu dos modos tem de os mostrar, o escolhido tem de ser o que joga, e a escolha não pode ficar presa de um minijogo para outro.

```python
        self.assertEqual([item.label for item in mode.items], [
            "Contra a IA: fácil", "Contra a IA: médio", "Contra a IA: difícil", "Criar sala", "Procurar sala",
        ])  # the levels first, then the rooms (#39)
        _tap(self.flow, pygame.K_DOWN)
        _tap(self.flow, pygame.K_RETURN)  # médio
        self.assertIs(self.flow.current, ScreenId.PLAYING)
        self.assertIsInstance(self._match().current, PetanqueState)
        self.assertEqual(self.choice.level, 1)
```

- O jogo montado nos testes passou a ter a petanca, com as opções verdadeiras dela (`AGAINST_AI[MinigameId.PETANQUE]`). O hóquei e a Pinta continuam com uma opção cada (`AIOption`).
- **Os três níveis, e depois as salas (#39):** desde a #39, a petanca também se joga em rede. O fácil vem primeiro, para o smoke test continuar a entrar com as mesmas teclas.
- **O escolhido joga:** depois de uma seta e um Enter, a partida é da petanca e a escolha guardada é o nível 1, o médio.
- **O `MinigameChoiceTest`** testa a escolha sozinha, com as opções do jogo: a petanca tem «fácil», «médio» e «difícil», os outros uma opção; escolher um minijogo volta ao primeiro nível; um nível que não existe e um minijogo sem opções são recusados.

**Problema:** cada minijogo tem o seu desenho, e um estado da Pinta desenhado pelo desenho do hóquei dava erro ou lixo; o F3 tem de ligar os dois, e na janela tem de caber a arena da Pinta.

```python
    def test_each_minigame_is_drawn_by_its_own_renderer_and_f3_switches_both(self) -> None:
        hockey, paint = HockeyRenderer(), PaintRenderer()
        renderers = MinigameRenderers({MinigameId.HOCKEY: hockey, MinigameId.PAINT: paint})
        renderers.debug = True
        self.assertTrue(hockey.debug and paint.debug and renderers.debug)
        surface = pygame.Surface(WINDOW_SIZE)
        with mock.patch.object(PaintRenderer, "draw") as draw:
            state = paint_against_ai(KeyboardController()).current
            renderers.draw(surface, state, state, 0.0)
        draw.assert_called_once_with(surface, state, state, 0.0)

    def test_the_window_fits_the_pinta_too(self) -> None:
        self.assertEqual(WINDOW_SIZE, (int(PAINT_WIDTH), int(PAINT_HEIGHT)))
```

- **O F3 liga os dois:** pôr o `debug` dos `MinigameRenderers` a `True` põe-no nos dois desenhos.
- **Cada estado vai ao seu desenho:** o `mock.patch.object` troca, só dentro do `with`, o `draw` do `PaintRenderer` por um objeto que regista as chamadas. Um estado da Pinta tem de chegar lá, com os mesmos argumentos, uma vez.
- **A janela serve às duas arenas:** a janela tem o tamanho da arena do hóquei, uma unidade por píxel. A da Pinta tem de ter o mesmo, ou ficava cortada.

**Problema:** o `MinigameSounds` tem de dar cada partida aos sons do seu minijogo, e nada aos de outro; um minijogo sem sons próprios e um frame sem ticks não podem rebentar (#42).

```python
    def test_each_minigame_is_heard_by_its_own_sounds_and_one_without_any_by_none(self) -> None:
        hockey: RecordingSounds[Any] = RecordingSounds()
        sounds = MinigameSounds({MinigameId.HOCKEY: hockey})
        hockey_state = hockey_against_ai(KeyboardController()).current
        paint_state = paint_against_ai(KeyboardController()).current
        sounds.start(hockey_state)
        sounds.hear([hockey_state])
        sounds.start(paint_state)  # the Pinta has no sounds of its own yet: nothing to follow
        sounds.hear([paint_state])
        sounds.hear([])  # a frame with no ticks
        self.assertEqual((hockey.started, hockey.heard), ([hockey_state], [[hockey_state]]))
```

- Só o hóquei tem sons, um `RecordingSounds` ([`doubles.md`](doubles.md)), como no jogo até à #43.
- O estado do hóquei chega aos sons do hóquei, no `start` e no `hear`.
- O estado da Pinta não chega a nenhum, e não rebenta: a Pinta não está no dicionário.
- A lista vazia de um frame sem ticks também não rebenta, e não chega a ninguém.
- No fim, os sons do hóquei só têm os estados do hóquei.

### A Pinta em dois PCs: `PintaOnTwoPcsTest` (#32)

**Problema:** a Pinta em rede tem de passar pelo mesmo caminho do hóquei, mas a sala tem de dizer que é da Pinta, os dois PCs têm de jogar na mesma arena, e a tinta tem de chegar ao convidado pelo codec.

```python
    def setUp(self) -> None:
        self.lan_up = True
        self.host = _Pc(FIRST_NUMBER, self._make_room())
        self.guest = _Pc(OTHER_FIRST_NUMBER, self._make_room())
        self.host.choose_mode(1, minigame=1)  # Pinta a arena, Criar sala
        self.guest.choose_mode(2)  # Procurar sala: the guest's menu choice does not matter, the room's does
        announced = self.host.sockets[0]
        self._frames(1)
        _card, datagram, _address = announced.sent[-1]
        self.assertIs(unpack_announcement(datagram), MinigameId.PAINT)  # the room says what it plays
        self.guest.sockets[0].inbox.append((datagram, (HOST_IP, HOST_PORT)))
        self._frames(1)
        _tap(self.guest.flow, pygame.K_RETURN)  # the room heard
        self.host.net.listeners[0].arrived.append(self.guest.net.far_ends[0])
```

- **A preparação** é a do hóquei (`_TwoPcsInARoom`, mais abaixo), com três diferenças: o anfitrião escolhe a Pinta antes de criar a sala; o convidado ouve o anúncio que o anfitrião mandou de verdade, e não um feito à mão, e o teste confirma que diz «Pinta»; e a partida monta-se com o `room_match`, que escolhe pelo minijogo do lobby.
- O `choose_mode` do `_Pc` ganhou um `minigame`: quantas setas para baixo antes de escolher o minijogo. O `_announcer` anuncia o minijogo escolhido, como o `run`.

- **A sala é da Pinta para os dois:** o lobby do anfitrião e o do convidado dizem `PAINT`. O convidado tinha ficado no hóquei no seu menu: o que conta é a sala.
- **A mesma arena:** com a partida a começar, o estado do anfitrião e o do convidado têm a semente que o anfitrião sorteou no `Start`. O do convidado ainda é o seu estado do tick 0, feito com a mesma semente.
- **O tiro do convidado pinta nos dois:** um toque no Espaço do convidado e 70 frames depois (a bola voa 49 ticks, e o convidado desenha uns ticks atrás), o chão dos dois PCs tem casas do lugar 1. No convidado, essas casas chegaram pelo `PaintCodec`, só como as casas que mudaram.
- Escritos antes do código, falhavam: o `room_match` ainda não existia.

**Problema:** em rede não há pausa, e o mesmo lote também não pode lançar, com a partida a continuar debaixo do menu da sala.

```python
    def _hold_the_space_on_the_host(self) -> None:
        """Into the match on both PCs, with the space held on the host long enough to be charging."""
        self._start()
        handle_event(_key(pygame.KEYDOWN, pygame.K_SPACE), self.host.flow)
        self._frames(ALT_TAB_CHARGE_FRAMES)

    def _deliver_to_the_host(self, *pending: pygame.event.Event) -> None:
        """Window events at the start of the host's next frame, in this order."""
        deliver_events(pending, self.host.queue.events, self.host.flow, self.host.renderer)

    def test_a_charge_let_go_in_the_frame_of_an_alt_tab_does_not_shoot(self) -> None:
        """As against the AI (#48), but with no pause: the focus loss opens the menu over the match,
        which goes on, and the room screen's exit lets go of the release before the next tick."""
        self._hold_the_space_on_the_host()
        self._deliver_to_the_host(_key(pygame.KEYUP, pygame.K_SPACE), FOCUS_LOST)
        self.assertIs(self.host.flow.current, ScreenId.ROOM_MENU)
        self._frames(1)
        self.assertEqual(_balls_of(self.host.match().current, HOST_SEAT), 0)

    def test_a_charge_let_go_a_frame_before_the_alt_tab_shoots(self) -> None:
        """The control: with the KEYUP one frame earlier, the host's tick reads the release first."""
        self._hold_the_space_on_the_host()
        self._deliver_to_the_host(_key(pygame.KEYUP, pygame.K_SPACE))
        self._frames(1)
        self._deliver_to_the_host(FOCUS_LOST)
        self._frames(1)
        self.assertEqual(_balls_of(self.host.match().current, HOST_SEAT), 1)
```

- **O alt-tab em rede (#48):** o mesmo par de testes, no anfitrião. A perda de foco leva ao menu da sala (`ROOM_MENU`), e a partida continua por baixo: o frame seguinte corre um tick. O `exit` do `RoomMatchScreen` chama o `let_go` como o do `PlayingScreen`, e esse tick já não encontra o `Release`.
- O anfitrião é o lugar 0 (`HOST_SEAT`, da `remote_match.py`), e corre a simulação, por isso a bola aparece logo no seu estado. O `*pending` recebe os eventos soltos e passa-os ao `deliver_events` como um tuplo, pela ordem dada.
- São os primeiros testes da perda de foco numa partida em rede, com o jogo inteiro montado.

### A petanca em dois PCs: `PetanqueOnTwoPcsTest` (#39)

**Problema:** a petanca em rede tem de passar pelo caminho das outras salas, e o lançamento do convidado tem de ir por TCP e aparecer nos dois PCs.

```python
        _tap(self.host.flow, pygame.K_SPACE)  # the host's seat throws first: a tap
        self._frames_until(self._guests_turn_on_both)
        handle_event(_key(pygame.KEYDOWN, pygame.K_SPACE), self.guest.flow)
        self._frames(PETANQUE_CHARGE_FRAMES)
        handle_event(_key(pygame.KEYUP, pygame.K_SPACE), self.guest.flow)
        self._frames(1)
        throws = [message for message in self.guest.net.links[0].sent if isinstance(message, Throw)]
        self.assertEqual(len(throws), 1)
```

- **A preparação** é a da Pinta: o anfitrião escolhe a petanca e «Criar sala», que vem depois dos três níveis (`PETANQUE_HOST_OPTION`), e o anúncio diz «petanca». O `_Pc` ganhou a petanca no menu.
- **O anfitrião lança primeiro**, com um toque, e os frames correm até os dois PCs mostrarem a vez do convidado.
- **O convidado carrega 20 frames e larga:** saiu um `Throw`, e só um, pela ligação TCP do convidado, com uma carga maior do que 0, a que o seu ecrã mostrava.
- **A bola aparece nos dois:** os frames correm até os dois PCs terem duas bolas, e a última, no anfitrião, é do lugar 1.

### Dois PCs, do anúncio ao fim: `RoomOnTwoPcsTest` e `RoomMatchToTheEndTest`

**Problema:** cada ecrã testa-se sozinho no [`test_screens.md`](test_screens.md), mas o caminho completo só se vê com dois jogos a falar um com o outro: o anfitrião cria a sala, o convidado ouve-a, escolhe-a, liga-se, os dois chegam ao lobby, jogam a partida e chegam ao fim.

```python
class _Pc:
    """One PC's game, put together as `run` does it, with a network of its own."""

    def __init__(self, first_number: int, make_room: RoomFactory) -> None:
        self.sockets: list[FakeSocket] = []  # the announcer's and the finder's, in the order they opened
        self.down: set[int] = set()  # the keys SDL would say are down
        self.net: FakeRoomNetwork = FakeRoomNetwork()
        self.session: RoomSession = RoomSession(
            MinigameId.HOCKEY, MatchNumbers(first_number), self.net.open_port, self.net.connect
        )
        keyboard = KeyboardController()
        self.renderer: MinigameRenderers = _renderers()
        self.queue: EventQueue = EventQueue()  # this PC's game events
        self.choice: MinigameChoice = MinigameChoice({
            MinigameId.HOCKEY: (AIOption(AGAINST_AI_LABEL, hockey_against_ai),),
            MinigameId.PAINT: (AIOption(AGAINST_AI_LABEL, paint_against_ai),),
            MinigameId.PETANQUE: AGAINST_AI[MinigameId.PETANQUE],
        }, NETWORKED)
        choice = self.choice
        playing: PlayingScreen[Any] = PlayingScreen(
            keyboard, choice.against_ai, self.renderer, Hud(), self.queue.events, self.down.__contains__
        )
        self.room: RoomMatchScreen[Any] = RoomMatchScreen(
            self.session, keyboard, make_room, self.renderer, self.queue.events, self.down.__contains__
        )
        self.flow: Flow[Screen] = build_flow(
            playing, self.room, self._announcer, self._finder, self.net.listen, self.session, self.queue.events,
            choice,
        )
```

- O `_Pc` é um jogo inteiro, montado como no `run`, com a sua rede de mentira e a sua fila de eventos de jogo: os eventos de um PC nunca chegam ao outro, como no jogo, em que cada um tem a sua fila do pygame. O desenho fica em `self.renderer`, porque o `_frame` de cada PC o passa ao `deliver_events`. O teste cria dois: o anfitrião e o convidado. O `_announcer`, o `_finder` e o `choose_mode` são os do `AppTest`, repetidos para cada PC.
- O `make_room` é a função que faz a partida da sala: o `hockey_in_room` do jogo, ou o `won_in_room`, que acaba no primeiro tick. Cada PC tem o seu `down`, o conjunto das teclas premidas, vazio, para o alt-tab não depender do teclado de quem corre os testes.
- O `match_number` diz o número da partida que o lobby deste PC começou, ou `None`. O `match` devolve a partida em rede que o ecrã deste PC está a correr, e falha o teste se não houver nenhuma, em vez de devolver `None` e deixar o erro aparecer mais à frente.

**Problema:** cada teste precisa de dois PCs já ligados pela mesma rede de mentira, um na sala e outro na lista, de os fazer avançar frame a frame e de levar os datagramas da partida de um para o outro.

```python
class _TwoPcsInARoom(unittest.TestCase):
    def _make_room(self) -> RoomFactory:
        return hockey_in_room

    def setUp(self) -> None:
        self.lan_up: bool = True
        self.host: _Pc = _Pc(FIRST_NUMBER, self._make_room())
        self.guest: _Pc = _Pc(OTHER_FIRST_NUMBER, self._make_room())
        self.host.choose_mode(1)  # Criar sala
        self.guest.choose_mode(2)  # Procurar sala
        self.guest.sockets[0].inbox.append((pack_announcement(MinigameId.HOCKEY), (HOST_IP, HOST_PORT)))
        self._frames(1)
        _tap(self.guest.flow, pygame.K_RETURN)  # the room heard
        self.host.net.listeners[0].arrived.append(self.guest.net.far_ends[0])

    def _frames(self, count: int, frame_ns: int = TICK_NS) -> None:
        for _ in range(count):
            _frame(self.guest.flow, self.guest.queue, self.guest.renderer, frame_ns)
            self._carry(self.guest, self.host)
            _frame(self.host.flow, self.host.queue, self.host.renderer, frame_ns)
            self._carry(self.host, self.guest)

    def _carry(self, sender: _Pc, receiver: _Pc) -> None:
        """The datagrams `sender` sent this frame go to `receiver`'s room port, for its next read."""
        if not self.lan_up or not sender.net.ports or not receiver.net.ports:
            return
        sent = sender.net.ports[-1].sent
        receiver.net.ports[-1].inbox.extend(sent)
        sent.clear()

    def _start(self) -> None:
        """Into the lobby, a yes from each, and the host starts the match."""
        self._frames(3)
        _tap(self.guest.flow, pygame.K_RETURN)
        self._frames(1)
        _tap(self.host.flow, pygame.K_RETURN)
        self._frames(1)
```

- O `_TwoPcsInARoom` é a base das duas classes de teste: monta os dois PCs e não tem testes seus. O `_` no nome diz que é interno ao ficheiro; o `unittest` não lhe encontra testes, porque não tem métodos `test_`.
- O `_make_room` é o que cada classe muda: a base dá o hóquei verdadeiro, e o `RoomMatchToTheEndTest` dá a partida que acaba logo. É o mesmo truque do Template Method, com o método da subclasse a decidir uma peça do `setUp` (fora dos slides).
- O `setUp` leva os dois até ao momento em que o convidado escolheu a sala. O anúncio do anfitrião chega à procura do convidado, como no `AppTest`, e o Enter escolhe-o.
- **A ligação sem socket:** o `FakeRoomNetwork` do convidado criou as duas pontas da ligação ao chamar o `connect`. A última linha do `setUp` entrega a ponta do anfitrião à espera dele (`arrived`), como se o TCP a tivesse aceitado. Daqui em diante, o que um lado manda pelo lobby chega ao outro ([`doubles.md`](doubles.md)).
- **Os datagramas, levados à mão:** cada PC tem a sua porta UDP de mentira, e o que uma manda fica na lista `sent` dela. O `_carry` passa essa lista para a `inbox` da porta do outro PC, que a lê no frame seguinte, e esvazia-a. Assim, cada datagrama demora um frame a atravessar, e nenhum se perde. A última porta (`ports[-1]`) é a da sala aberta agora: cada sala abre uma.
- **A rede em baixo:** com o `lan_up` falso, o `_carry` não leva nada, como um cabo arrancado. O lobby TCP não é cortado, e assim o teste mostra que a queda se vê pelo silêncio do UDP, e não por o TCP fechar.
- O `_frames` corre frames nos dois PCs, primeiro o convidado e depois o anfitrião, cada um pelo `_frame` (os eventos de jogo à espera, depois o passo do ecrã), e leva os datagramas depois de cada um. O `frame_ns` deixa um teste dar um frame comprido, para o fim passar o tempo em que ignora as teclas.
- O `_start` faz o que os dois jogadores fazem no lobby: três frames até lá, o sim do convidado, o sim do anfitrião, que começa a partida, e um frame para os dois ecrãs passarem à partida. O `_screens` devolve o ecrã de cada PC, anfitrião primeiro, para um `assertEqual` ver os dois de uma vez.

**Problema:** o caminho inteiro, do anúncio ao lobby e aos dois «sim», tem de funcionar com os ecrãs e a tabela verdadeiros, e não só com cada peça à parte.

```python
    def test_picking_the_room_takes_both_pcs_to_the_lobby(self) -> None:
        self.assertIs(self.guest.flow.current, ScreenId.JOINING)
        self.assertEqual(self.guest.net.dialled, [HOST_IP])
        self._frames(3)  # connected, and the Join; accepted, and the Welcome; the guest reads it
        self.assertIs(self.host.flow.current, ScreenId.LOBBY)
        self.assertIs(self.guest.flow.current, ScreenId.LOBBY)
        self.assertTrue(self.host.sockets[0].closed)  # a full room is no longer announced
        self.assertTrue(self.guest.sockets[0].closed)  # and the guest stopped looking for rooms

    def test_both_yeses_start_the_same_match_on_both_pcs(self) -> None:
        self._frames(3)
        _tap(self.guest.flow, pygame.K_RETURN)
        self._frames(1)
        self.assertIsNone(self.host.match_number())  # one yes is not enough
        _tap(self.host.flow, pygame.K_RETURN)
        self._frames(1)
        self.assertEqual([self.host.match_number(), self.guest.match_number()], [FIRST_NUMBER, FIRST_NUMBER])
```

- **Escolher a sala leva os dois ao lobby.** O convidado ligou para o IP de onde veio o anúncio (`dialled`). Três frames chegam: no primeiro, o convidado liga-se e diz quem é, e o anfitrião aceita a ligação; no segundo, o anfitrião lê quem é e responde; no terceiro, o convidado lê a resposta. Os dois estão no `LOBBY`, o anúncio do anfitrião parou (a sala está cheia) e a procura do convidado fechou.
- **Os dois «sim» começam a mesma partida nos dois PCs.** Um «sim» só não chega: o anfitrião ainda não começou nada. Com os dois, os dois lobbies têm o mesmo número de partida, e é o do anfitrião (`FIRST_NUMBER`), não o do convidado: quem arbitra é o anfitrião (ADR 0029).

**Problema:** cada lado tem de poder desistir, e o outro tem de ficar num ecrã que faça sentido: o anfitrião sabe que o outro saiu, e a sala volta a aceitar convidados.

```python
    def test_the_guest_leaving_goes_back_to_the_mode_and_the_host_is_told(self) -> None:
        self._frames(3)
        _tap(self.guest.flow, BACK_KEY)
        self.assertIs(self.guest.flow.current, ScreenId.CHOOSE_MODE)
        self.assertIsNone(self.guest.session.lobby)
        self._frames(1)
        self.assertIs(self.host.flow.current, ScreenId.LOBBY)  # it stays, to say why
        self.assertIs(self.host.session.ended, LobbyEvent.OTHER_LEFT)
        _tap(self.host.flow, BACK_KEY)
        self.assertIs(self.host.flow.current, ScreenId.CHOOSE_MODE)
        self.assertIsNone(self.host.session.lobby)
        self.assertTrue(self.host.net.ports[0].closed)

    def test_giving_up_the_join_goes_back_to_the_list_and_the_room_takes_another_guest(self) -> None:
        self._frames(1)  # connected, and accepted
        _tap(self.guest.flow, BACK_KEY)
        self.assertIs(self.guest.flow.current, ScreenId.FIND_ROOM)
        self.assertTrue(self.guest.net.ports[0].closed)
        self._frames(1)
        self.assertIs(self.host.flow.current, ScreenId.HOST_ROOM)
        self.assertEqual([listener.closed for listener in self.host.net.listeners], [True, False])
```

- **O convidado sai do lobby com o Esc:** volta ao modo e já não está em sala nenhuma. O anfitrião fica no lobby, para mostrar porquê: o outro jogador saiu (`OTHER_LEFT`). Só o Esc dele o leva ao modo, e aí a porta UDP fecha.
- **O convidado desiste a meio da ligação:** volta à lista, e a porta UDP dele fecha. O anfitrião, que já tinha aceitado a ligação, vê-a cair antes de o convidado dizer quem é, e continua na sala à espera de outro. Por isso há duas esperas TCP: a primeira fechou ao aceitar a ligação, porque cada sala tem um convidado só, e a segunda abriu quando essa ligação caiu ([`screens.md`](../party/screens.md)).
**Problema:** com os dois sins, a partida tem de correr no anfitrião, as teclas do convidado têm de mexer o taco dele nos dois PCs, e o Esc em rede não pode parar a partida.

```python
    def test_the_host_runs_the_match_and_the_guests_keys_move_the_right_paddle_on_both_pcs(self) -> None:
        self._start()
        self.assertEqual(self._screens(), [ScreenId.ROOM_MATCH, ScreenId.ROOM_MATCH])
        self.assertIsInstance(self.host.match(), HostMatch)
        self.assertIsInstance(self.guest.match(), GuestMatch)
        start = self.host.match().current.paddles
        handle_event(_key(pygame.KEYDOWN, pygame.K_s), self.guest.flow)  # down, on the guest's keyboard
        self._frames(WATCHED_TICKS)
        on_host, on_guest = self.host.match().current.paddles, self.guest.match().current.paddles
        self.assertGreater(on_host[1].y, start[1].y)
        self.assertGreater(on_guest[1].y, start[1].y)  # the host's state, drawn a few ticks behind
        self.assertEqual(on_host[0].y, start[0].y)  # the host's paddle never heard that key

    def test_esc_in_a_room_match_opens_the_menu_and_the_match_goes_on(self) -> None:
        self._start()
        _tap(self.host.flow, BACK_KEY)
        self.assertIs(self.host.flow.current, ScreenId.ROOM_MENU)
        before = self.host.match().current.tick
        self._frames(1)
        self.assertGreater(self.host.match().current.tick, before)  # no pause: the other PC plays on
        _tap(self.host.flow, BACK_KEY)
        self.assertIs(self.host.flow.current, ScreenId.ROOM_MATCH)
```

- **Quem corre o quê.** Depois dos dois sins, os dois PCs estão na partida em rede. O anfitrião tem um `HostMatch`, que corre o minijogo, e o convidado um `GuestMatch`, que só manda comandos e desenha ([`remote_match.md`](../party/net/remote_match.md)). O `match_in_room` escolheu pela sala, e o teste confirma-o com o `assertIsInstance`.
- **A tecla do convidado chega aos dois PCs.** O S desce no teclado do convidado. Dez frames depois, o taco da direita (lugar 1) desceu no anfitrião, que corre a partida, e também no convidado, que desenha o estado do anfitrião uns ticks atrás. O taco da esquerda não se mexeu: a tecla foi para o lugar do convidado, e não para o do anfitrião. É a autoridade do anfitrião (P8 Expanded p.30) testada de ponta a ponta: comando por UDP, simulação no anfitrião, estado por UDP de volta.
- **O Esc em rede abre o menu e a partida continua.** O tick do anfitrião sobe com o menu aberto: não há pausa (ADR 0032). Outro Esc volta à partida, como na pausa contra a IA.

**Problema:** sair a meio, ou a rede cair, tem de levar cada PC a um ecrã que diga o que aconteceu.

```python
    def test_leaving_mid_match_takes_this_pc_to_the_mode_and_the_other_to_the_lobby_told_why(self) -> None:
        self._start()
        _tap(self.guest.flow, BACK_KEY)
        _tap(self.guest.flow, pygame.K_DOWN)  # Sair da sala
        _tap(self.guest.flow, pygame.K_RETURN)
        self.assertIs(self.guest.flow.current, ScreenId.CHOOSE_MODE)
        self.assertTrue(self.guest.net.ports[0].closed)
        self._frames(1)
        self.assertIs(self.host.flow.current, ScreenId.LOBBY)
        self.assertIs(self.host.session.ended, LobbyEvent.OTHER_LEFT)

    def test_a_network_silent_for_three_seconds_ends_the_match_on_both_pcs_as_a_fall(self) -> None:
        self._start()
        self.lan_up = False
        self._frames(PEER_SILENCE_NS // TICK_NS)
        self.assertEqual(self._screens(), [ScreenId.ROOM_MATCH, ScreenId.ROOM_MATCH])  # not yet 3 s
        self._frames(2)  # the host falls first, as the guest still had a frame's states to read
        self.assertEqual(self._screens(), [ScreenId.LOBBY, ScreenId.LOBBY])
        self.assertEqual([self.host.session.ended, self.guest.session.ended], [LobbyEvent.CONNECTION_LOST] * 2)
```

- **Sair a meio.** O convidado abre o menu com o Esc, desce a «Sair da sala» e confirma. Vai para a escolha do modo, e a porta UDP dele fecha. No frame seguinte, o anfitrião lê o `Leave` pelo lobby e passa ao lobby, que diz «O outro jogador saiu.» (`OTHER_LEFT`).
- **A rede cala-se.** Com o `lan_up` falso, nenhum datagrama passa. `PEER_SILENCE_NS // TICK_NS` são os frames de 3 s: 180. Ao fim deles, os dois ainda estão na partida, porque 2,99 s não é queda. Mais dois frames, e os dois estão no lobby com «A ligação caiu.» (`CONNECTION_LOST`). O anfitrião cai um frame antes: o convidado ainda tinha para ler os estados que chegaram no último frame com rede.
- A queda nos dois PCs é o `lose` da sala ([`session.md`](../party/net/session.md)): fecha a ligação sem `Leave`, e por isso o outro lado também a vê como queda, e não como saída.

**Problema:** o fim de uma partida em rede tem de chegar aos dois PCs, e a revanche só pode começar com os dois sins.

```python
class RoomMatchToTheEndTest(_TwoPcsInARoom):
    def _make_room(self) -> RoomFactory:
        return won_in_room

    def _to_the_end(self) -> None:
        self._start()
        self._frames(END_TO_GUEST_FRAMES)
        self._frames(1, END_INPUT_DELAY_NS)  # the moment the end ignores keys goes by

    def test_the_end_reaches_both_pcs(self) -> None:
        self._start()
        self._frames(1 + EVENT_DELAY_FRAMES)  # the host's tick, then the frame its flow hears the end
        self.assertEqual(self._screens(), [ScreenId.ROOM_MATCH_OVER, ScreenId.ROOM_MATCH])  # the state is on its way
        self._frames(END_TO_GUEST_FRAMES - 1 - EVENT_DELAY_FRAMES)
        self.assertEqual(self._screens(), [ScreenId.ROOM_MATCH_OVER, ScreenId.ROOM_MATCH_OVER])

    def test_two_yeses_on_the_end_start_the_rematch_on_both_pcs(self) -> None:
        self._to_the_end()
        old = self.host.match()
        _tap(self.guest.flow, pygame.K_RETURN)  # Revanche
        self._frames(1)
        self.assertEqual(self._screens(), [ScreenId.ROOM_MATCH_OVER, ScreenId.ROOM_MATCH_OVER])  # one yes waits
        _tap(self.host.flow, pygame.K_RETURN)
        self._frames(1)
        self.assertEqual(self._screens(), [ScreenId.ROOM_MATCH, ScreenId.ROOM_MATCH])
        self.assertIsNot(self.host.match(), old)
        self.assertNotEqual(self.host.match_number(), FIRST_NUMBER)
        self.assertEqual(self.guest.match_number(), self.host.match_number())
```

- **O fim chega aos dois.** O anfitrião joga o tick do fim no primeiro frame, porque corre a partida, e publica-o; o fluxo dele ouve-o no segundo. O convidado lê o estado final no segundo frame e publica o fim; o fluxo dele ouve-o no terceiro. Cada PC acaba um frame depois de ver o fim, pelo `EVENT_DELAY_FRAMES`, e o convidado um frame depois do anfitrião, pela rede.
- As contas usam as constantes, e não números: se a entrega dos eventos ou o caminho do estado mudarem, muda a constante e o teste diz porquê.
- O `_to_the_end` leva os dois ao fim e dá um frame do tamanho do `END_INPUT_DELAY_NS`, o meio segundo em que o fim ignora as teclas ([`screens.md`](../party/screens.md)). Sem ele, o Enter seguinte não contava.
- **A revanche precisa dos dois sins.** O sim do convidado não muda nenhum ecrã: «Revanche» em rede é um laço até o anfitrião começar (ADR 0032). Com o sim do anfitrião, os dois passam à partida. É uma partida nova (`assertIsNot`), com um número novo, igual nos dois PCs, o do anfitrião. O número novo é o que impede um datagrama atrasado da partida velha de entrar na nova (ADR 0031).
- O terceiro teste, `test_leaving_from_the_end_tells_the_other_pc_which_waits_on_the_lobby`, é o «sair a meio» feito no fim: «Sair da sala» leva o anfitrião ao modo, e o convidado ao lobby com `OTHER_LEFT`.
- Estes doze testes são o único sítio onde dois fluxos falam um com o outro. O protocolo do lobby testa-se sozinho no [`test_lobby.md`](test_lobby.md), e com sockets verdadeiros no [`test_link.md`](test_link.md); a partida, sem ecrãs, no [`test_remote_match.md`](test_remote_match.md).

### Os códigos do menu, montados como no `run`: `PaintCodesTest` (#40)

**Problema:** o `test_screens.py` prova que o menu reconhece os códigos, com funções de mentira. Falta provar o jogo montado: que um código escrito no menu principal muda mesmo as cores da Pinta, e só lá.

```python
        self.paint: PaintRenderer = PaintRenderer()
        self.flow: Flow[Screen] = build_flow(
            ...
            net.listen, session, events, choice, paint_codes(self.paint),
        )

    def _type(self, word: str) -> None:
        for letter in word:
            _tap(self.flow, getattr(pygame, f"K_{letter}"))
```

- O `setUp` monta o fluxo como o `AgainstAi` dos outros testes, mas com um `PaintRenderer` seu e os códigos que o `run` lhe dá: `paint_codes(self.paint)` ([`app.md`](../party/app.md)). É uma classe à parte, e não uma subclasse do `AppTest`, para não correr outra vez todos os testes dele.
- O `_type` carrega em cada letra pelo `_tap`, o mesmo caminho de uma tecla verdadeira até ao ecrã do fluxo.

Os testes:

- **Um código por paleta, e dois com prefixo comum:** os nomes dos códigos são os das paletas (`PALETTES`), e pelo menos dois começam pelas mesmas duas letras. Sem prefixo comum, um NDFA não era preciso, e o tópico da P5 pp.11–13 ficava sem razão.
- **Nenhum código tem uma letra que mexe no menu:** junta os símbolos das teclas de subir, descer e confirmar (W, S, e as outras, que são `OTHER_KEY`) e confirma que nenhum código os tem. Assim escrever um código nunca muda a opção escolhida. Lê as teclas verdadeiras do `screens.py`: se alguém juntar uma letra às teclas do menu, este teste avisa.
- **Um código no menu principal muda a paleta, e mais nada:** antes, a paleta de sempre; depois de «cobre», a do cobre, e o jogo continua no menu principal; depois de «coral», a do coral. A última escrita é a que fica.
- **Num outro ecrã, um código não faz nada:** o Enter leva ao menu dos minijogos, e «ciano» escrito lá deixa a paleta de sempre. Só o menu principal tem o NDFA.

### O F3, fora do fluxo

**Problema:** o F3 tem de ligar e desligar o modo de debug sem nunca chegar ao fluxo, e todos os outros eventos têm de seguir para ele.

```python
class SwitchDebugTest(unittest.TestCase):
    def test_f3_switches_the_debug_drawing_as_it_goes_down(self) -> None:
        renderer = HockeyRenderer()
        self.assertFalse(renderer.debug)
        self.assertTrue(switch_debug(_key(pygame.KEYDOWN, DEBUG_KEY), renderer))
        self.assertTrue(renderer.debug)
        self.assertTrue(switch_debug(_key(pygame.KEYUP, DEBUG_KEY), renderer))  # taken, so it never reaches the flow
        self.assertTrue(renderer.debug)  # but going up switches nothing
        switch_debug(_key(pygame.KEYDOWN, DEBUG_KEY), renderer)
        self.assertFalse(renderer.debug)

    def test_every_other_event_goes_on_to_the_flow(self) -> None:
        renderer = HockeyRenderer()
        events = {
            "enter": _key(pygame.KEYDOWN, pygame.K_RETURN),
            "esc going up": _key(pygame.KEYUP, BACK_KEY),
            "window closed": WINDOW_CLOSED,
            "focus lost": FOCUS_LOST,
        }
        for name, event in events.items():
            with self.subTest(name):
                self.assertFalse(switch_debug(event, renderer))
        self.assertFalse(renderer.debug)
```

- Uma classe à parte, porque o `switch_debug` não precisa do jogo montado: só do desenho, que se cria sem janela.
- **O F3 a descer** liga o debug, e outra descida desliga-o. As duas devolvem `True`: o `run` não passa o evento ao `handle_event`.
- **O F3 a subir** também devolve `True`, para nunca chegar ao ecrã aberto, mas não troca nada: só a descida conta.
- **Os outros eventos** devolvem `False` e não mexem no debug: uma tecla a descer, o Esc a subir, fechar a janela e perder o foco. Fechar a janela e perder o foco não têm o campo `key`, e o teste prova que a primeira linha do `switch_debug` não o lê nesses eventos. O `subTest` dá um nome a cada caso.
- Que o F3 funciona em qualquer ecrã não precisa de teste à parte: o `switch_debug` não recebe o fluxo, por isso não sabe que ecrã está aberto.

**Problema:** estes dois testes chamam o `switch_debug` diretamente. Falta provar que a entrega do frame, o `deliver_events`, o chama mesmo.

```python
    def test_the_frames_delivery_gives_f3_to_the_debug_drawing_and_the_other_keys_to_the_flow(self) -> None:
        self._start_match()
        keys = [_key(pygame.KEYDOWN, DEBUG_KEY), _key(pygame.KEYUP, DEBUG_KEY), _key(pygame.KEYDOWN, BACK_KEY)]
        deliver_events(keys, self.events, self.flow, self.renderer)
        self.assertTrue(self.renderer.debug)
        self.assertIs(self.flow.current, ScreenId.PAUSED)
```

- Está no `AppTest`, porque precisa do jogo montado: o F3 tem de chegar ao desenho, e o Esc ao fluxo.
- A lista faz de fila de um frame: o F3 a descer e a subir, e depois o Esc. O `deliver_events` dá o F3 ao desenho (o debug liga-se) e o Esc ao fluxo (a partida pausa).
- Sem o `switch_debug` no `deliver_events`, o debug ficava desligado e o teste falha. Confirmou-se numa cópia: antes deste teste, tirar essa chamada deixava os outros testes todos a passar.

### Os sons do golo e do fim: `SubscribeSoundsTest`

**Problema:** provar que o golo e o fim pedem o seu som ao locator, quando são entregues, e que o pedem ao provider que lá estiver nessa altura. O som não se ouve num teste, por isso o provider anota os pedidos.

```python
class SubscribeSoundsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.queue: EventQueue = EventQueue()
        self.audio: RecordingAudio = RecordingAudio()
        services.provide_audio(self.audio)  # the game's locator, as the handlers ask that one
        self.addCleanup(services.provide_audio, None)  # the null service back, for the tests after
        subscribe_sounds(self.queue.events)

    def test_a_goal_plays_the_goal_sound(self) -> None:
        self.queue.events.publish(pygame.event.Event(GOAL_SCORED, seat=1, score=(0, 1), tick=SOUND_TICK))
        self.assertEqual(self.audio.played, [])  # published, still waiting in the queue
        self.queue.deliver()
        self.assertEqual(self.audio.played, [Sound.GOAL])

    def test_the_winning_goal_plays_before_the_end(self) -> None:
        self.queue.events.publish(pygame.event.Event(GOAL_SCORED, seat=0, score=(5, 3), tick=SOUND_TICK))
        self.queue.events.publish(
            pygame.event.Event(MATCH_OVER, outcome=Outcome.SEAT_0_WON, score=(5, 3), tick=SOUND_TICK)
        )
        self.queue.deliver()
        self.assertEqual(self.audio.played, [Sound.GOAL, Sound.MATCH_OVER])

    def test_the_provider_is_asked_for_as_each_sound_plays(self) -> None:
        later = RecordingAudio()
        services.provide_audio(later)  # after the handlers subscribed, as a sound option would
        self.queue.events.publish(pygame.event.Event(GOAL_SCORED, seat=0, score=(1, 0), tick=SOUND_TICK))
        self.queue.deliver()
        self.assertEqual(self.audio.played, [])
        self.assertEqual(later.played, [Sound.GOAL])

    def test_subscribing_the_sounds_twice_raises(self) -> None:
        with self.assertRaises(ValueError):  # each sound would play twice (P7 p.25)
            subscribe_sounds(self.queue.events)
```

- **O `setUp` dá ao locator do jogo um provider que anota** (o `RecordingAudio`, [`doubles.md`](doubles.md#o-áudio-que-regista-recordingaudio)). Tem de ser o locator do jogo, o `services`, porque é a ele que os handlers pedem o áudio ([`services.md`](../party/core/services.md)).
- **O `addCleanup` repõe o nulo** à saída de cada teste, mesmo que o teste falhe. Sem ele, os testes seguintes corriam com este provider, e o `test_the_tests_run_with_the_null_service` falhava ([`test_services.md`](test_services.md)).
- Os eventos publicam-se numa `EventQueue`, a fila de mentira, e só chegam aos handlers no `deliver`, como no jogo, onde chegam no início do frame seguinte (P7 p.13).
- **O golo:** publicado, ainda não pediu nada, porque está na fila. Entregue, pediu o som do golo.
- **O golo da vitória e o fim:** os dois sons saem pela ordem em que aconteceram. A ordem vem da fila, que entrega os eventos pela ordem em que foram publicados; o teste também apanha um fim sem som.
- **O provider pede-se a cada som:** um provider dado depois de os handlers se inscreverem é o que ouve o golo, e o primeiro não ouve nada. Com o provider guardado ao inscrever, este teste falha. Confirmou-se trocando o `subscribe_sounds` por essa versão, em memória.
- **Inscrever os sons duas vezes dá erro.** O `setUp` já inscreveu; a segunda inscrição esbarra na guarda do `GameEvents` (P7 p.25), porque os handlers são as mesmas funções. Com os handlers definidos dentro do `subscribe_sounds`, a segunda passava e cada som tocava duas vezes.

Um teste do `AppTest` faz o mesmo caminho no jogo montado: o fim sai do ecrã da partida, passa pela fila e pelo `deliver_events`, e pede o som.

**Problema:** o som do fim só pode tocar no frame que ouve o evento, um depois de a partida acabar, e não no frame em que ela acaba.

```python
    def test_the_end_of_a_match_asks_for_its_sound_on_the_frame_that_hears_it(self) -> None:
        self._assemble(won_at_once)
        audio = RecordingAudio()
        services.provide_audio(audio)
        self.addCleanup(services.provide_audio, None)  # the null service back, for the tests after
        subscribe_sounds(self.events)  # as `run` does, on the game events the screens publish to
        self._start_match()
        audio.played.clear()  # the menus' own sounds, on the way to the match
        self._tick(1)  # the tick that ends it publishes the end
        self.assertEqual(audio.played, [])
        self._tick(EVENT_DELAY_FRAMES)  # the frame that hears it
        self.assertEqual(audio.played, [Sound.MATCH_OVER])
```

- A partida é a que a esquerda ganha no primeiro tick ([`doubles.md`](doubles.md)). No tick que a acaba, o ecrã publica o fim, e ainda nenhum som foi pedido; no frame seguinte, a entrega dá o fim ao handler, que pede o som do fim.
- **O `clear` depois do `_start_match`** (#41): o caminho até à partida são três Enter nos menus, e cada um pede o seu `MENU_CONFIRM`. O teste é sobre o som do fim, por isso esquece esses antes de contar. Os sons dos menus testam-se nos ecrãs ([`test_screens.md`](test_screens.md)).
- O `_assemble` monta o jogo como o `run`, mas sem os sons, e por isso o teste inscreve-os à mão no mesmo `GameEvents`.
- Os testes chamam o `subscribe_sounds` diretamente, e não o `run`. Tirar a chamada do `run` deixa estes testes a passar ([`app.md`](../party/app.md)).
- Os testes de dois PCs correm os dois jogos no mesmo processo, com um só `services`. Um teste aí não conseguia dizer que PC pediu cada som: é o custo do estado global.

### O som verdadeiro ou o silêncio: `StartAudioTest`

**Problema:** o serviço nulo cala um esquecimento sem aviso. É preciso provar que o arranque dá o provider verdadeiro quando há mixer, e que só fica em silêncio quando não há.

```python
class StartAudioTest(unittest.TestCase):
    def test_with_a_mixer_open_the_real_provider_starts(self) -> None:
        self.enterContext(mock.patch.dict(os.environ, {"SDL_AUDIODRIVER": "dummy"}))
        ask_for_mixer()
        pygame.mixer.init()
        self.addCleanup(pygame.mixer.quit)
        self.assertIsInstance(start_audio(), MixerAudio)

    def test_with_no_mixer_the_game_stays_silent_instead_of_stopping(self) -> None:
        pygame.mixer.quit()  # as on a PC with no sound card: pygame.init could not open it
        self.assertIsNone(start_audio())
```

- **Com mixer:** abre-se como o `run` o abre (`ask_for_mixer` e depois o mixer), com o driver falso do SDL, sem placa de som. O `start_audio` dá um `MixerAudio`.
- **Sem mixer:** é o que um PC sem placa de som dá. O `start_audio` devolve `None`, e o `provide_audio(None)` do `run` deixa o nulo.
- O `addCleanup` fecha o mixer à saída, e o `enterContext` tira a variável de ambiente: os testes seguintes começam como os outros esperam.

### O `run` dá o som e tira-o: `RunAudioTest`

**Problema:** o `start_audio` dar o `MixerAudio` não chega; o `run` tem de o dar ao locator antes do primeiro som, e de repor o nulo ao fechar. Tirar qualquer das duas linhas do `run` deixava a suite verde, e o jogo mudo ou com um som de um mixer fechado. O `run` abre uma janela, e um teste não a pode abrir.

```python
class _AtTheWindow(Exception):
    """Stops `run` where it opens the window, before any frame."""


class RunAudioTest(unittest.TestCase):
    def test_the_game_gets_the_real_sound_before_the_window_and_the_null_one_back_at_the_end(self) -> None:
        heard: list[type[Audio]] = []

        def open_window(_size: tuple[int, int], vsync: int = 0) -> pygame.Surface:
            heard.append(type(services.get_audio()))
            raise _AtTheWindow

        self.enterContext(mock.patch.dict(os.environ, {"SDL_AUDIODRIVER": "dummy", "SDL_VIDEODRIVER": "dummy"}))
        self.enterContext(mock.patch("pygame.display.set_mode", open_window))
        self.enterContext(mock.patch("pygame.quit"))  # the tests after this one keep their pygame
        self.addCleanup(pygame.mixer.quit)
        self.addCleanup(services.provide_audio, None)
        with self.assertRaises(_AtTheWindow):
            run()
        self.assertEqual(heard, [MixerAudio])
        self.assertIsInstance(services.get_audio(), NullAudio)
```

- **O truque:** o `mock.patch` troca o `pygame.display.set_mode` por uma função do teste. O `run` chama-a para abrir a janela; ela aponta que provider o locator tem nesse momento e lança uma exceção nossa, que para o `run` ali. Nenhuma janela abre.
- **O que prova:** no momento da janela, o locator já tem o `MixerAudio` (o `run` deu-o logo ao arrancar). A exceção faz correr o `finally` do `run`, como fechar a janela faria; depois dele, o locator voltou ao `NullAudio`.
- O `pygame.quit` do `finally` também se troca, por um que não faz nada: o verdadeiro fechava o pygame aos testes que correm a seguir.
- Confirmado com duas mutações: sem o `provide_audio(start_audio())` ou sem o `provide_audio(None)` do `finally`, o teste falha.
- A função do teste aceita o `vsync`, porque o `run` pede a janela com `vsync=1` desde o ADR 0059. O teste não o usa: só para o `run` na janela.

### A janela e o ritmo: `OpenWindowTest`

**Problema:** o `open_window` tem três caminhos (vsync, PC que o recusa, SDL sem placa gráfica), e nos testes não há ecrã. Cada caminho tem de se provar sem abrir uma janela a sério.

```python
FASTEST_SCREEN_HZ: int = 360  # the fastest refresh rate of common laptop and desktop screens
RUN_CAP: int = 77  # a cap no constant of the game has, to see that `run` uses the one it was given
```

- `FASTEST_SCREEN_HZ`: os ecrãs mais rápidos à venda em portáteis e monitores comuns. A guarda tem de ficar acima.
- `RUN_CAP = 77`: um número que nenhuma constante do jogo tem. Se o `run` usasse o 120 ou o 500 em vez do que recebeu, o teste via-o.

**Problema:** num sistema sem renderer rápido, o pedido de vsync só dá um aviso e não trava nada, e o jogo correria à velocidade que o PC deixasse.

```python
    def test_with_no_fast_renderer_the_window_opens_without_vsync_and_capped(self) -> None:
        with warnings.catch_warnings(record=True) as heard:
            warnings.simplefilter("always")  # every warning that comes out is recorded, none raised
            window, cap = open_window()
        self.assertEqual(heard, [])
        self.assertEqual(window.get_size(), WINDOW_SIZE)
        self.assertFalse(pygame.display.is_vsync())
        self.assertEqual(cap, MAX_FPS)
```

- O driver `dummy` do SDL não tem placa gráfica: aceita o vsync, avisa «no fast renderer available» e não espera por nada. O teste prova que o `open_window` trata esse aviso como uma recusa: a janela fica sem vsync e com o limite de 120.
- `catch_warnings(record=True)` com `simplefilter("always")` guarda numa lista (`heard`) todos os avisos que saem, sem os transformar em exceções. Só o filtro do próprio `open_window` pode apanhar o aviso. Se ele faltar, o aviso chega à lista, e o `assertEqual(heard, [])` falha.
- Porque não `simplefilter("error")`: transformava o aviso em exceção dentro do teste, e o `except (pygame.error, Warning)` do `open_window` apanhava-a. O teste passava mesmo sem o filtro do `open_window`, e foi isso que a revisão independente mostrou com uma mutação: sem o filtro, a janela abria com a guarda de 500, a suite passava, e só este teste novo falha.

**Problema:** um PC que recusa o vsync não se encontra à mão para testar; tem de se imitar.

```python
        def refuse_vsync(size: tuple[int, int], vsync: int = 0) -> pygame.Surface:
            if vsync:
                raise pygame.error("vsync not available")  # what pygame-ce raises (its docs)
            return real_set_mode(size)
```

- Um PC que recusa o vsync, imitado: com `vsync=1` lança o `pygame.error` que a documentação do pygame-ce descreve, e sem ele abre a janela verdadeira. O `open_window` tem de voltar ao limite de 120.

**Problema:** no driver `dummy` o vsync nunca liga, por isso o caminho do vsync aceite também tem de se imitar.

```python
    def test_with_vsync_the_screen_sets_the_pace_and_the_cap_only_guards(self) -> None:
        set_mode = self.enterContext(mock.patch("pygame.display.set_mode", return_value=pygame.Surface(WINDOW_SIZE)))
        _window, cap = open_window()
        set_mode.assert_called_once_with(WINDOW_SIZE, vsync=1)
        self.assertEqual(cap, VSYNC_GUARD_FPS)
```

- Um PC que dá o vsync, imitado com um `mock` que devolve uma superfície. Prova que se pede o vsync uma vez e que o limite passa a ser a guarda.

**Problema:** se alguém baixar a guarda, o `Clock.tick` volta a esperar por cima do vsync e salta frames, e nada no ecrã dos testes o mostra.

```python
    def test_the_guard_never_adds_a_wait_on_a_fast_screen(self) -> None:
        self.assertGreater(VSYNC_GUARD_FPS, FASTEST_SCREEN_HZ)
```

- A regra da guarda escrita como teste: o `Clock.tick` só espera num frame mais curto do que 1/limite, e um frame marcado pelo vsync dura um refresh. Com a guarda acima dos 360 Hz, as duas esperas nunca se cruzam. Se alguém baixar a guarda para 120, como estava, este teste falha.
- O que o teste não prova: compara duas constantes. Que as esperas não se cruzam num ecrã a sério mostra-o a medição ([`measure_vsync`](../tools/measure_vsync.md)). Num ecrã de 500 Hz ou mais, que já existem mas não são comuns, a guarda pode cruzar-se com o vsync (ADR 0059).

**Problema:** o `open_window` dá o limite certo, mas é o `run` que o usa; falta provar que o recebe.

```python
        run(max_seconds=0)  # one frame
        clock.tick.assert_called_once_with(RUN_CAP)
```

- O `run` com o `open_window` trocado por um que devolve uma janela `dummy` e o limite 77, e o `Clock` trocado por um `mock`. Um frame chega: o `run` tem de chamar o `tick` com o 77 que recebeu. Prova a ligação entre o `open_window` e o loop.

### O `run` dá as imagens depois da janela: `RunImagesTest` (#49)

**Problema:** o `load_images` converte cada imagem para o formato de píxeis da janela (`convert`, PyGame 101 p.7), por isso só pode correr depois de a janela abrir ([`images.md`](../party/core/images.md)). O `run` tem de dar as imagens ao locator nesse momento, antes do primeiro frame, e de repor o serviço nulo ao fechar. O teste prova as duas coisas sem um ecrã.

```python
class RunImagesTest(unittest.TestCase):
    def test_the_game_gets_the_pictures_after_the_window_opens_and_the_null_service_back_at_the_end(self) -> None:
        seen: list[type[Images]] = []
        self.enterContext(mock.patch.dict(os.environ, {"SDL_AUDIODRIVER": "dummy", "SDL_VIDEODRIVER": "dummy"}))
        pygame.display.init()
        self.addCleanup(pygame.display.quit)  # no window left for the tests after
        window = pygame.display.set_mode(WINDOW_SIZE)

        def open_window() -> tuple[pygame.Surface, int]:
            seen.append(type(services.get_images()))
            return window, RUN_CAP

        self.enterContext(mock.patch("party.app.open_window", open_window))
        self.enterContext(mock.patch("pygame.display.flip", lambda: seen.append(type(services.get_images()))))
        self.enterContext(mock.patch("pygame.quit"))  # the tests after this one keep their pygame
        self.addCleanup(pygame.mixer.quit)
        self.addCleanup(services.provide_audio, None)
        self.addCleanup(services.provide_images, None)
        run(max_seconds=0)  # one frame
        self.assertEqual(seen, [NullImages, LoadedImages])
        self.assertIsInstance(services.get_images(), NullImages)
```

- **Uma janela de verdade, mas no driver `dummy`:** o `load_images` precisa de uma janela aberta para o `convert`. O driver `dummy` do SDL dá uma janela sem ecrã, e o `addCleanup` fecha-a no fim, para os testes seguintes não a herdarem.
- **Dois espiões, duas perguntas:** o `open_window` do teste aponta que serviço de imagens o locator tem quando a janela abre; o `flip` trocado aponta o que tem no fim do primeiro frame. A lista tem de ser `[NullImages, LoadedImages]`: na janela ainda não há imagens, e no primeiro frame já há as verdadeiras.
- **A ordem prova o sítio da linha:** no jogo, um `provide_images` antes do `open_window` rebentava no `convert`, sem janela. No teste a janela já existe, por isso não rebenta, mas a primeira entrada da lista seria `LoadedImages` e o teste falhava. Um `provide_images` depois do primeiro frame deixava esse frame sem fundo, e a segunda entrada seria `NullImages`.
- **O fim:** depois do `run`, o locator voltou ao `NullImages`. O `finally` do `run` repõe-no, para nenhuma imagem de uma janela fechada ficar por desenhar (Service Locator, P4 pp.36–37).
- **Um frame chega** (`max_seconds=0`): o `run` sai do loop no fim do primeiro frame. O `pygame.quit` do `finally` troca-se por um que não faz nada, como no `RunAudioTest`, e o som também se repõe no fim.

### Um PNG em falta ou estragado: `StartImagesTest` (#49)

**Problema:** sem um PNG, o jogo deve desenhar por código e avisar, em vez de fechar ([`app.md`](../party/app.md), bloco do `start_images`). Para o provar é preciso apagar e estragar ficheiros, sem tocar nas imagens do jogo.

```python
class StartImagesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(mock.patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}))
        pygame.display.init()
        self.addCleanup(pygame.display.quit)
        pygame.display.set_mode(WINDOW_SIZE)  # convert needs the window's pixel format
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for picture in IMAGES_DIR.glob("*.png"):
            shutil.copy(picture, self.folder)

    def _start(self) -> tuple[Images | None, str]:
        terminal = io.StringIO()
        with contextlib.redirect_stderr(terminal):
            images = start_images(self.folder)
        return images, terminal.getvalue()

    def test_with_every_picture_the_real_provider_starts_in_silence(self) -> None:
        images, terminal = self._start()
        self.assertIsInstance(images, LoadedImages)
        self.assertEqual(terminal, "")

    def test_with_a_picture_missing_the_game_draws_without_them_and_says_which(self) -> None:
        (self.folder / AVATAR_FILES[1]).unlink()
        images, terminal = self._start()
        self.assertIsNone(images)
        self.assertIn(AVATAR_FILES[1], terminal)
        self.assertIn("tools.make_images", terminal)

    def test_with_a_broken_picture_the_game_draws_without_them(self) -> None:
        (self.folder / SPARK_SHEET_FILE).write_bytes(b"not a png")
        images, terminal = self._start()
        self.assertIsNone(images)
        self.assertIn("tools.make_images", terminal)
```

- **O `setUp` corre antes de cada teste.** Abre uma janela no driver `dummy`, porque o `convert` precisa dela, e copia os PNG do jogo para uma pasta temporária. O `TemporaryDirectory` apaga a pasta no fim; o `enterContext` garante-o mesmo que o teste falhe. Cada teste estraga só a sua cópia.
- **O `_start` apanha o terminal.** O `redirect_stderr` manda para um `StringIO`, um texto em memória, o que o `start_images` escreveria no `stderr`. Assim o teste lê o aviso.
- **Com tudo:** o provider verdadeiro, e nenhum aviso. Prova que o aviso não sai sempre.
- **Sem o segundo avatar:** `None`, e o aviso diz o nome do ficheiro que faltou e o comando que refaz as imagens. O `unlink` apaga o ficheiro da cópia.
- **Com a folha estragada:** o ficheiro existe mas tem bytes que não são um PNG. O pygame dá `pygame.error`, e o resultado é o mesmo: `None` e o aviso. O avatar e a folha são ficheiros diferentes de propósito: o avatar falha à 3.ª das quatro leituras, a folha à última, e os dois dão o mesmo tudo-ou-nada.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop: o input é a primeira fase do ciclo | P4 p.24 | `handle_event` |
| Command: a tecla chega ao taco como comando | P4 pp.3–4 | `test_keys_reach_the_left_paddle_through_the_keyboard` |
| DFA: os caminhos do jogador e os laços | P5 pp.7–8 | os testes do menu, da pausa e do foco |
| State: o Esc pausa no jogo e retoma na pausa | P4 pp.20–22 | `test_esc_pauses_a_match_and_esc_again_resumes_it` |
| Um tick: as transições e depois o trabalho do estado | P5 p.23 | o `_tick`, pelo `_frame`; o fim da partida |
| Ciclo de vida: o exit corre em qualquer saída | P5 p.19 | o socket fecha no Esc e ao fechar a janela; o `exit` do ecrã da partida chama o `let_go` na pausa e no menu da sala (#48) |
| Recetor e emissor de multicast | P8 pp.18–19 | criar sala manda um anúncio; procurar sala ouve-o |
| Cliente e servidor TCP: o servidor espera, o cliente liga-se | P8 pp.14–17 | `RoomOnTwoPcsTest`: o anfitrião espera, o convidado liga para o IP do anúncio |
| Servidor com autoridade: o cliente propõe, o servidor decide | P8 Expanded p.30 | a tecla do convidado mexe o taco dele pelo anfitrião, nos dois PCs |
| DFA: a partida em rede, o menu sem pausa, o fim e a revanche | P5 pp.7–8, 20–24 | `RoomOnTwoPcsTest` e `RoomMatchToTheEndTest` |
| Esvaziar a fila de eventos uma vez, no início do frame | P7 p.13 | o `_frame`: `deliver_events` e depois `update_screen`; o `EVENT_DELAY_FRAMES`; o `KEYUP` e a perda de foco num só lote, antes do tick (#48) |
| Event Queue: a fila do teclado guarda o lançamento até ao tick | P4 pp.34–35 | os testes do Espaço largado no alt-tab: o `let_go` esvazia-a antes de o tick a ler |
| Testar eventos com a fila injetada | P7 p.28 | cada jogo montado com a sua `EventQueue`; um teste com a fila verdadeira do pygame |
| DFA completo: o fim tem regra na pausa | P5 p.8 | `test_an_end_heard_after_the_focus_went_still_shows_and_not_the_pause` |
| Limitar o ritmo dos frames: o limite que vai com a janela | P7 p.6 | `OpenWindowTest`: 120 sem vsync, a guarda de 500 com ele, e o `run` usa o que recebeu (o vsync em si fica fora dos slides) |
| Service Locator: o provider troca-se sem mexer em quem pede | P4 pp.36–37 | `SubscribeSoundsTest`: o provider que anota, dado ao `services`; `RunAudioTest`: o `run` dá o verdadeiro e repõe o nulo; `RunImagesTest`: as imagens chegam depois da janela e saem no fim; `StartImagesTest`: sem um PNG, o nulo, com aviso |
| `convert` depois do `set_mode` | PyGame 101 p.7 | `RunImagesTest`: a janela abre antes de o `run` carregar as imagens |
| Níveis da IA: a profundidade da procura | P10 pp.10–11 | os níveis da petanca no menu e no `MinigameChoiceTest` |
| Estado imutável lido por quem precisa | P4 p.24, ADR 0008 | o `MinigameSounds` dá os estados de cada minijogo só aos sons dele |
| NDFA: prefixos comuns | P5 pp.11–13 | `PaintCodesTest`: os códigos das paletas, dois com o mesmo começo, escritos no menu principal |

Fora dos slides: eventos sintéticos do pygame para testar sem janela; o driver de vídeo `dummy` do SDL e o `mock.patch.dict` para a fila verdadeira; os duplos de teste (`won_at_once`, `WonAtOnce`, `FakeSocket`, `FakeRoomNetwork` e `RecordingAudio`); dois jogos inteiros ligados sem socket, com os datagramas levados à mão entre as portas de mentira; a classe base com o `_make_room` que cada subclasse muda; a pasta temporária e o `redirect_stderr` do `StartImagesTest`.

## Perguntas que o docente pode fazer

1. **Como testam a pausa sem fazer alt-tab?** Criam o evento de foco à mão, com `pygame.event.Event(pygame.WINDOWFOCUSLOST)`, e dão-no ao `handle_event`, que é o que o `run` chama para cada evento.
2. **Porque é que o `handle_event` está fora do `run`?** Para se testar. Dentro do ciclo do `run`, só se testava com uma janela real e alt-tabs à mão.
3. **Como sabem que uma tecla presa no alt-tab não deixa o taco a andar?** Pelo `test_a_key_held_through_an_alt_tab_stops_on_the_first_tick_back`: o D é premido, o foco perde-se e volta sem `KEYUP`, o jogador escolhe Continuar e o taco não anda no tick seguinte.
4. **Como sabem que a IA está no taco certo?** Pelo `test_the_ai_plays_the_right_paddle_whatever_the_left_one_does`: com o lugar trocado, o taco da direita mexia-se quando o da esquerda anda, e o teste falha.
5. **Como testam a revanche sem jogar uma partida até ao fim?** Com uma partida que a esquerda ganha no primeiro tick. O resto é o caminho do jogo, pelo mesmo `handle_event`, a mesma entrega dos eventos e o mesmo `update_screen` do `run`: o fim aparece, e o Enter, meio segundo depois, começa outra partida.
6. **Como sabem que nenhuma opção dos menus fica sem efeito?** Um teste percorre todas as opções de todos os menus e pergunta à tabela para onde leva cada uma. Nenhuma pode dar o próprio ecrã.
7. **Como sabem que o F3 nunca chega ao fluxo?** O `switch_debug` devolve `True` para o F3, a descer e a subir, e o `deliver_events` só chama o `handle_event` quando ele devolve `False`. Os testes do `SwitchDebugTest` provam os dois lados: o F3 fica, e os outros eventos seguem. Um teste do `AppTest` passa o F3 e o Esc pelo `deliver_events`: o debug liga-se e a partida pausa.
8. **Como testam as salas sem rede?** O `build_flow` recebe as funções que abrem a rede, e os testes dão-lhe umas que usam o `FakeSocket`. O anúncio e a procura são os do jogo; só o socket é de mentira. Num PC, também correram com sockets verdadeiros: a procura encontrou o anfitrião no primeiro frame.
9. **Porque é que «Contra a IA» tem de ser a primeira opção?** Porque o smoke test entra numa partida com três Enter. Um teste fixa a ordem, e uma opção nova à frente fazia-o falhar antes de estragar o smoke test.
10. **Como testam dois PCs sem dois PCs?** Montam dois jogos inteiros no mesmo teste, cada um com a sua rede de mentira, e entregam a ponta da ligação de um à espera do outro. Os frames correm nos dois, e o teste leva os datagramas UDP de uma porta de mentira para a outra, em cada frame. Os fluxos chegam ao lobby, jogam a partida e chegam ao fim e à revanche. Com sockets verdadeiros, o lobby testa-se no `test_link`; entre dois PCs a sério, falta o ensaio da #23.
11. **Quem escolhe o número da partida?** O anfitrião, que arbitra. Um teste dá números diferentes aos dois PCs e confirma que a partida fica com o do anfitrião nos dois, e o da revanche também.
12. **Como testam uma queda de rede sem esperar 3 s?** Os frames são de mentira: o teste dá 180 frames de um tick sem levar datagramas, e o relógio do silêncio soma-os como 3 s. Corre em milissegundos. O teste prova as duas pontas: aos 180 frames ainda não caiu, e dois frames depois caiu nos dois PCs.
13. **Porque é que o convidado cai um frame depois do anfitrião?** Porque, no último frame com rede, o anfitrião mandou estados que o convidado só lê no frame seguinte. Esse frame ainda conta como «chegou alguma coisa» e põe o relógio do convidado a zero.
14. **Como sabem que o Esc em rede não pausa?** O teste abre o menu no anfitrião, corre um frame e vê o tick da partida subir. Uma pausa deixava o tick igual.
15. **Porque é que o fim passou a demorar mais um frame nos testes?** Porque o fim é um evento de jogo desde a #15: publica-se no `update` de um frame e é entregue no início do seguinte (P7 p.13). Os testes dizem isso com a constante `EVENT_DELAY_FRAMES`, e o `END_TO_GUEST_FRAMES` subiu de 2 para 3. Nenhum teste ficou mais fraco: as mesmas asserções, um frame mais tarde.
16. **Como é que os testes entregam os eventos, se não há fila do pygame?** Cada jogo montado recebe uma `EventQueue`, uma lista que faz de fila. O `_frame` tira-a com o `take` e dá-a ao `deliver_events`, a mesma função do `run`, antes do `update_screen`.
17. **E como sabem que a fila verdadeira do pygame se porta como a vossa lista?** Um teste usa-a: sem janela, com o driver `dummy` do SDL, publica o fim com o `pygame.event.post`, põe um Esc na fila a seguir e entrega a lista do `pygame.event.get()` ao `deliver_events`. O fim sai primeiro, ainda com a partida no ecrã, e o Esc chega já ao ecrã do fim.
18. **O que acontece se o foco sair entre o fim e o frame que o ouve?** A pausa abre primeiro, e depois chega o fim. A tabela tem a regra (pausa, fim) → fim, por isso o jogo vai para o fim. Sem ela, o fim, que só se publica uma vez, perdia-se, e «Continuar» voltava a uma partida acabada. Um teste joga exatamente esse caso.
19. **Como testam um som que não se ouve?** Dão ao locator do jogo um provider que anota os sons que lhe pedem, em vez de os tocar. O handler não sabe a diferença, porque só conhece a interface `Audio`. No fim de cada teste, o `addCleanup` repõe o `NullAudio`, e os outros testes correm em silêncio.
20. **Como sabem que a Pinta não abre uma sala?** Um teste escolhe a Pinta no menu e confirma que o menu dos modos só tem «Contra a IA». Outro volta ao hóquei e confirma que as três opções voltam: o menu lê as opções do minijogo escolhido em cada visita.
21. **Como testam a Pinta em rede sem dois PCs?** Como o hóquei: dois jogos inteiros no mesmo teste, com uma rede de mentira que passa os datagramas de um para o outro. O teste confirma que a sala diz «Pinta», que os dois jogam na mesma arena e que o tiro do convidado pinta o chão nos dois, com o chão a chegar aos bocados pelo codec.
21. **Como sabem que a revanche da petanca joga no mesmo nível?** O nível fica no `MinigameChoice`, e a revanche chama o mesmo `against_ai`. Só escolher outro minijogo o volta ao primeiro, e um teste confirma-o.
22. **Há algum teste de que o `run` liga os sons do hóquei?** Não. Os testes montam o jogo pelo `_assemble`, sem sons, e o `MinigameSounds` testa-se sozinho. A linha do `run` que o cria fica sem teste; é dívida registada no PR da #42. O smoke test corre-a, mas sem placa de som não ouve nada.
23. **Num alt-tab com o Espaço premido, a bola sai?** Não, e há quatro testes que o mostram. O SDL manda o `KEYUP` do Espaço e a perda de foco no mesmo frame. Os testes dão os dois ao `deliver_events` num só lote: o `KEYUP` põe o lançamento na fila, a perda de foco tira o jogo do ecrã da partida, e o `exit` desse ecrã chama o `let_go`, que esvazia a fila antes do tick. Contra a IA vai para a pausa; em rede vai para o menu da sala, e a partida continua, mas o tick seguinte já não encontra o lançamento.
24. **Para que serve o teste que lança?** É o controlo. Com o `KEYUP` um frame antes, um tick lê o lançamento e a bola sai. Prova que o teste consegue ver uma bola; sem ele, o teste que não lança passava mesmo que o Espaço nunca lançasse por outra razão. Com o `let_go` desligado, o teste do lote falha e o controlo passa.
25. **Porque é que o `RunImagesTest` abre uma janela, se os outros testes não abrem?** Porque as imagens verdadeiras precisam dela: o `convert` lê o formato de píxeis da janela. Abre-a no driver `dummy` do SDL, que não mostra nada no ecrã, e fecha-a no fim do teste.
26. **Como sabem que as imagens chegam depois da janela e antes do primeiro frame?** Dois espiões apontam o serviço de imagens em dois momentos: quando a janela abre, ainda é o nulo; no fim do primeiro frame, já são as verdadeiras. Uma linha fora do sítio muda a lista, e o teste falha.
27. **Como sabem que escrever um código não muda a opção do menu?** Por dois testes. O `PaintCodesTest` confirma que nenhum código tem uma letra das teclas do menu, lidas do `screens.py`; o `MainMenuCodesTest`, em [`test_screens.md`](test_screens.md), confirma que cada letra devolve `None` e a escolha fica em Jogar.
28. **E se escreverem um código no menu dos minijogos?** Não faz nada: o NDFA só existe no menu principal. Um teste escreve «ciano» nesse menu e confirma que a paleta é a de sempre.
