# `tests/test_app.py`

**Em resumo:** testa o jogo montado como na `app.py`, com o fluxo e os ecrãs todos, mas sem janela. Dá-lhe eventos feitos à mão (teclas, fechar a janela, perder o foco), corre frames pelo mesmo passo do `run` e vê para que ecrã o jogo vai e o que acontece aos tacos. Joga também uma partida até ao fim e à revanche, e confirma que o F3 liga o modo de debug sem chegar ao fluxo. São 16 testes. A janela, o relógio e o ecrã a sério ficam para o smoke test.

## O código, bloco a bloco

### Os auxiliares

**Problema:** os testes precisam dos eventos da janela sem janela, e de uma maneira curta de carregar numa tecla.

```python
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
- O `WATCHED_TICKS` é quanto tempo o teste da IA observa. A IA vê cada estado com um tick de atraso, e dez ticks chegam e sobram para ela reagir, se fosse reagir.

**Problema:** cada teste precisa do jogo montado como na `app.py`, e muitos precisam de começar já numa partida.

```python
class AppTest(unittest.TestCase):
    def setUp(self) -> None:
        self.down: set[int] = set()  # the keys SDL would say are down
        self._assemble(hockey_against_ai)

    def _assemble(self, make_match: Callable[[KeyboardController], GameLoop[HockeyState]]) -> None:
        """The game put together as `run` does it, with the matches `make_match` makes."""
        self.playing: PlayingScreen[HockeyState] = PlayingScreen(
            KeyboardController(), make_match, HockeyRenderer(), Hud(), self.down.__contains__
        )
        self.flow: Flow[Screen] = build_flow(self.playing)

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

- O `_assemble` monta o jogo com as mesmas peças do `run`: o ecrã do jogo e o `build_flow` à volta dele. A única diferença é a pergunta das teclas premidas, que aqui é um conjunto que o teste controla (`self.down`, vazio).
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
- Quando entrar o modo «Em rede» (#18 e #19), uma opção nova sem a regra dela falha aqui.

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

Fora dos slides: eventos sintéticos do pygame para testar sem janela; o duplo de teste (`won_at_once`).

## Perguntas que o docente pode fazer

1. **Como testam a pausa sem fazer alt-tab?** Criam o evento de foco à mão, com `pygame.event.Event(pygame.WINDOWFOCUSLOST)`, e dão-no ao `handle_event`, que é o que o `run` chama para cada evento.
2. **Porque é que o `handle_event` está fora do `run`?** Para se testar. Dentro do ciclo do `run`, só se testava com uma janela real e alt-tabs à mão.
3. **Como sabem que uma tecla presa no alt-tab não deixa o taco a andar?** Pelo `test_a_key_held_through_an_alt_tab_stops_on_the_first_tick_back`: o D é premido, o foco perde-se e volta sem `KEYUP`, o jogador escolhe Continuar e o taco não anda no tick seguinte.
4. **Como sabem que a IA está no taco certo?** Pelo `test_the_ai_plays_the_right_paddle_whatever_the_left_one_does`: com o lugar trocado, o taco da direita mexia-se quando o da esquerda anda, e o teste falha.
5. **Como testam a revanche sem jogar uma partida até ao fim?** Com uma partida que a esquerda ganha no primeiro tick. O resto é o caminho do jogo, pelo mesmo `handle_event` e o mesmo `update_screen` do `run`: o fim aparece, e o Enter, meio segundo depois, começa outra partida.
6. **Como sabem que nenhuma opção dos menus fica sem efeito?** Um teste percorre todas as opções de todos os menus e pergunta à tabela para onde leva cada uma. Nenhuma pode dar o próprio ecrã.
7. **Como sabem que o F3 nunca chega ao fluxo?** O `switch_debug` devolve `True` para o F3, a descer e a subir, e o `run` só chama o `handle_event` quando ele devolve `False`. Os testes do `SwitchDebugTest` provam os dois lados: o F3 fica, e os outros eventos seguem.
