# `tests/test_app.py`

**Em resumo:** testa o jogo montado como na `app.py`, com o fluxo e os ecrãs todos, mas sem janela. Dá-lhe eventos feitos à mão (teclas, fechar a janela, perder o foco), corre frames pelo mesmo passo do `run` e vê para que ecrã o jogo vai e o que acontece aos tacos. Joga também uma partida até ao fim e à revanche, entra nos ecrãs das salas com um socket de mentira, junta dois jogos, um anfitrião e um convidado, até ao lobby, e confirma que o F3 liga o modo de debug sem chegar ao fluxo. São 27 testes. A janela, o relógio e o ecrã a sério ficam para o smoke test.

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

**Problema:** cada teste precisa do jogo montado como na `app.py`, e muitos precisam de começar já numa partida.

```python
class AppTest(unittest.TestCase):
    def setUp(self) -> None:
        self.down: set[int] = set()  # the keys SDL would say are down
        self.sockets: list[FakeSocket] = []  # every socket the room screens opened, in order
        self._assemble(hockey_against_ai)

    def _assemble(self, make_match: Callable[[KeyboardController], GameLoop[HockeyState]]) -> None:
        """The game put together as `run` does it, with the matches `make_match` makes."""
        self.playing: PlayingScreen[HockeyState] = PlayingScreen(
            KeyboardController(), make_match, HockeyRenderer(), Hud(), self.down.__contains__
        )
        self.net: FakeRoomNetwork = FakeRoomNetwork()
        self.session: RoomSession = RoomSession(
            MinigameId.HOCKEY, MatchNumbers(FIRST_NUMBER), self.net.open_port, self.net.connect
        )
        self.flow: Flow[Screen] = build_flow(
            self.playing, self._announcer, self._finder, self.net.listen, self.session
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

    def _match(self) -> GameLoop[HockeyState]:
        loop = self.playing.match
        if loop is None:
            raise AssertionError("no match")
        return loop

    def _start_match(self) -> GameLoop[HockeyState]:
        for _ in range(3):  # Jogar, Hóquei, Contra a IA
            _tap(self.flow, pygame.K_RETURN)
        return self._match()

    def _tick(self, ticks: int = 1) -> None:
        """Frames of one tick each, through the window loop's own step."""
        for _ in range(ticks):
            update_screen(self.flow, TICK_NS)
```

- O `_assemble` monta o jogo com as mesmas peças do `run`: o ecrã do jogo e o `build_flow` à volta dele. Há duas diferenças: a pergunta das teclas premidas, que aqui é um conjunto que o teste controla (`self.down`, vazio), e a rede das salas.
- **A rede das salas:** o `_announcer` e o `_finder` são as funções que os ecrãs das salas chamam ao entrar. Fazem o anúncio e a procura verdadeiros, mas sobre um `FakeSocket` ([`doubles.md`](doubles.md)), e guardam cada socket em `self.sockets`, pela ordem em que abriu. Assim, o teste vê o que saiu, põe anúncios para ler e confirma que o socket fechou.
- **A sala:** o `RoomSession` é o mesmo do jogo, montado como no `run`, mas sobre um `FakeRoomNetwork` ([`doubles.md`](doubles.md)): as portas UDP, as esperas pelo convidado e as ligações são de mentira, e o duplo guarda cada uma, para o teste ver se fechou.
- O `_choose_mode` leva do menu principal ao modo e escolhe a opção que está tantas linhas abaixo: 1 é «Criar sala», 2 é «Procurar sala».
- O `setUp` monta-o com a partida a sério, o hóquei contra a IA (`hockey_against_ai`). O teste do fim monta-o outra vez com uma partida que acaba logo (bloco da revanche).
- O `_start_match` faz o que o jogador faz: três Enter, Jogar, Hóquei e Contra a IA. Devolve a partida criada.
- O `_tick` corre frames de um tick pelo `update_screen`, o passo de cada frame do `run` ([`app.md`](../party/app.md)). Assim, a partida só anda se o jogo estiver mesmo no ecrã do jogo, e o que o ecrã disser (a partida acabou) chega ao fluxo como no jogo.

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

**Problema:** se o jogador largar uma tecla noutra janela, o `KEYUP` nunca chega, e o taco não pode ficar a andar quando o jogo continuar.

```python
    def test_a_key_held_through_an_alt_tab_stops_on_the_first_tick_back(self) -> None:
        """The key goes up in another window, so its release never arrives; the Neutral stops it."""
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

- O caso que motivou o `Neutral` (ADR 0009): o jogador tem o D premido, faz alt-tab e larga a tecla noutra janela. O `KEYUP` nunca chega ao jogo. Ao voltar, escolhe Continuar, e o primeiro tick já não move o taco.
- O `self.down` está vazio: o SDL diria que nenhuma tecla está em baixo, por isso o `hold_pressed` não junta nada.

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
        self._tick()
        self.assertIs(self.flow.current, ScreenId.MATCH_OVER)
        update_screen(self.flow, END_INPUT_DELAY_NS)  # the moment the end ignores keys goes by
        _tap(self.flow, pygame.K_RETURN)  # Revanche
        self.assertIs(self.flow.current, ScreenId.PLAYING)
        self.assertIsNot(self._match(), old)
        self.assertEqual(self._match().current.tick, 0)
```

- Na pausa, a segunda opção é o menu principal.
- **O fim e a revanche:** jogar cinco golos num teste levava minutos de jogo. Em vez disso, o teste monta o jogo com o `won_at_once`, uma partida que a esquerda ganha no primeiro tick ([`doubles.md`](doubles.md)). O resto é o caminho do jogo: três Enter até à partida, um frame pelo `update_screen`, e o ecrã do jogo diz que a partida acabou. O fluxo vai para o fim.
- Passado o meio segundo em que o fim ignora as teclas, o Enter escolhe a Revanche. O jogo volta ao ecrã do jogo com outra partida, no tick 0. Prova que a opção «Revanche» está ligada ao `new_match` do mesmo ecrã do jogo.
- É o caminho inteiro que o M1 pede (menu, partida até ao fim, revanche), sem janela. Sem o `fire` do `update_screen`, o jogo ficava no ecrã do jogo depois de alguém ganhar, e este teste falha.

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

### Dois PCs, do anúncio ao lobby: `RoomOnTwoPcsTest`

**Problema:** cada ecrã testa-se sozinho no [`test_screens.md`](test_screens.md), mas o caminho completo só se vê com dois jogos a falar um com o outro: o anfitrião cria a sala, o convidado ouve-a, escolhe-a, liga-se, e os dois chegam ao lobby.

```python
class _Pc:
    """One PC's game, put together as `run` does it, with a network of its own."""

    def __init__(self, first_number: int) -> None:
        self.sockets: list[FakeSocket] = []  # the announcer's and the finder's, in the order they opened
        self.net: FakeRoomNetwork = FakeRoomNetwork()
        self.session: RoomSession = RoomSession(
            MinigameId.HOCKEY, MatchNumbers(first_number), self.net.open_port, self.net.connect
        )
        playing: PlayingScreen[HockeyState] = PlayingScreen(
            KeyboardController(), hockey_against_ai, HockeyRenderer(), Hud()
        )
        self.flow: Flow[Screen] = build_flow(playing, self._announcer, self._finder, self.net.listen, self.session)
```

- O `_Pc` é um jogo inteiro, montado como no `run`, com a sua rede de mentira. O teste cria dois: o anfitrião e o convidado. O `_announcer`, o `_finder` e o `choose_mode` são os do `AppTest`, repetidos para cada PC. O `match_number` diz o número da partida que o lobby deste PC começou, ou `None`.

**Problema:** cada teste precisa de dois PCs já ligados pela mesma rede de mentira, um na sala e outro na lista, e de os fazer avançar frame a frame.

```python
    def setUp(self) -> None:
        self.host: _Pc = _Pc(FIRST_NUMBER)
        self.guest: _Pc = _Pc(OTHER_FIRST_NUMBER)
        self.host.choose_mode(1)  # Criar sala
        self.guest.choose_mode(2)  # Procurar sala
        self.guest.sockets[0].inbox.append((pack_announcement(MinigameId.HOCKEY), (HOST_IP, HOST_PORT)))
        self._frames(1)
        _tap(self.guest.flow, pygame.K_RETURN)  # the room heard
        self.host.net.listeners[0].arrived.append(self.guest.net.far_ends[0])

    def _frames(self, count: int) -> None:
        for _ in range(count):
            update_screen(self.guest.flow, TICK_NS)
            update_screen(self.host.flow, TICK_NS)
```

- O `setUp` leva os dois até ao momento em que o convidado escolheu a sala. O anúncio do anfitrião chega à procura do convidado, como no `AppTest`, e o Enter escolhe-o.
- **A ligação sem socket:** o `FakeRoomNetwork` do convidado criou as duas pontas da ligação ao chamar o `connect`. A última linha entrega a ponta do anfitrião à espera dele (`arrived`), como se o TCP a tivesse aceitado. Daqui em diante, o que um lado manda chega ao outro ([`doubles.md`](doubles.md)).
- O `_frames` corre frames nos dois PCs, primeiro o convidado e depois o anfitrião.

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
- Estes quatro testes são o único sítio onde dois fluxos falam um com o outro. O protocolo do lobby testa-se sozinho no [`test_lobby.md`](test_lobby.md), e com sockets verdadeiros no [`test_link.md`](test_link.md).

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

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop: o input é a primeira fase do ciclo | P4 p.24 | `handle_event` |
| Command: a tecla chega ao taco como comando | P4 pp.3–4 | `test_keys_reach_the_left_paddle_through_the_keyboard` |
| DFA: os caminhos do jogador e os laços | P5 pp.7–8 | os testes do menu, da pausa e do foco |
| State: o Esc pausa no jogo e retoma na pausa | P4 pp.20–22 | `test_esc_pauses_a_match_and_esc_again_resumes_it` |
| Um tick: as transições e depois o trabalho do estado | P5 p.23 | o `_tick`, pelo `update_screen`; o fim da partida |
| Ciclo de vida: o exit corre em qualquer saída | P5 p.19 | o socket fecha no Esc e ao fechar a janela |
| Recetor e emissor de multicast | P8 pp.18–19 | criar sala manda um anúncio; procurar sala ouve-o |
| Cliente e servidor TCP: o servidor espera, o cliente liga-se | P8 pp.14–17 | `RoomOnTwoPcsTest`: o anfitrião espera, o convidado liga para o IP do anúncio |

Fora dos slides: eventos sintéticos do pygame para testar sem janela; os duplos de teste (`won_at_once`, `FakeSocket` e `FakeRoomNetwork`); dois jogos inteiros ligados sem socket.

## Perguntas que o docente pode fazer

1. **Como testam a pausa sem fazer alt-tab?** Criam o evento de foco à mão, com `pygame.event.Event(pygame.WINDOWFOCUSLOST)`, e dão-no ao `handle_event`, que é o que o `run` chama para cada evento.
2. **Porque é que o `handle_event` está fora do `run`?** Para se testar. Dentro do ciclo do `run`, só se testava com uma janela real e alt-tabs à mão.
3. **Como sabem que uma tecla presa no alt-tab não deixa o taco a andar?** Pelo `test_a_key_held_through_an_alt_tab_stops_on_the_first_tick_back`: o D é premido, o foco perde-se e volta sem `KEYUP`, o jogador escolhe Continuar e o taco não anda no tick seguinte.
4. **Como sabem que a IA está no taco certo?** Pelo `test_the_ai_plays_the_right_paddle_whatever_the_left_one_does`: com o lugar trocado, o taco da direita mexia-se quando o da esquerda anda, e o teste falha.
5. **Como testam a revanche sem jogar uma partida até ao fim?** Com uma partida que a esquerda ganha no primeiro tick. O resto é o caminho do jogo, pelo mesmo `handle_event` e o mesmo `update_screen` do `run`: o fim aparece, e o Enter, meio segundo depois, começa outra partida.
6. **Como sabem que nenhuma opção dos menus fica sem efeito?** Um teste percorre todas as opções de todos os menus e pergunta à tabela para onde leva cada uma. Nenhuma pode dar o próprio ecrã.
7. **Como sabem que o F3 nunca chega ao fluxo?** O `switch_debug` devolve `True` para o F3, a descer e a subir, e o `run` só chama o `handle_event` quando ele devolve `False`. Os testes do `SwitchDebugTest` provam os dois lados: o F3 fica, e os outros eventos seguem.
8. **Como testam as salas sem rede?** O `build_flow` recebe as funções que abrem a rede, e os testes dão-lhe umas que usam o `FakeSocket`. O anúncio e a procura são os do jogo; só o socket é de mentira. Num PC, também correram com sockets verdadeiros: a procura encontrou o anfitrião no primeiro frame.
9. **Porque é que «Contra a IA» tem de ser a primeira opção?** Porque o smoke test entra numa partida com três Enter. Um teste fixa a ordem, e uma opção nova à frente fazia-o falhar antes de estragar o smoke test.
10. **Como testam dois PCs sem dois PCs?** Montam dois jogos inteiros no mesmo teste, cada um com a sua rede de mentira, e entregam a ponta da ligação de um à espera do outro. Os frames correm nos dois, e os fluxos chegam os dois ao lobby. Com sockets verdadeiros, o lobby testa-se no `test_link`; entre dois PCs a sério, falta o ensaio da #23.
11. **Quem escolhe o número da partida?** O anfitrião, que arbitra. Um teste dá números diferentes aos dois PCs e confirma que a partida fica com o do anfitrião nos dois.
