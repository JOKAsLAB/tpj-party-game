# `tests/test_screens.py`

**Em resumo:** testa cada ecrã sozinho, sem janela: dá-lhe teclas e tempo e vê o que ele diz ao fluxo. Testa também o que se vê: a opção escolhida, com a cor e com o marcador, a pausa a escurecer o jogo e as opções do fim, que só aparecem quando aceitam teclas e ficam por baixo do resultado. Nos ecrãs das salas, testa que a rede só está aberta com o ecrã, que a falta de rede não rebenta nada, o que cada linha diz e que a lista cabe na janela. São 43 testes.

## O código, bloco a bloco

### Os auxiliares

**Problema:** os testes precisam de um teclado que diga que teclas recebeu, de alguma coisa que faça de jogo por baixo dos menus e de uma maneira de contar píxeis de uma cor. A partida que acaba logo vem de [`doubles.md`](doubles.md).

```python
SIZE: tuple[int, int] = (int(ARENA_WIDTH), int(ARENA_HEIGHT))
LOCAL_IP: str = "192.168.1.98"  # this PC's card, as the room screens see it
MATCH_COLOUR: tuple[int, int, int] = (40, 160, 90)  # what the stand-in for the match paints
EXACT: tuple[int, int, int, int] = (1, 1, 1, 255)  # a mask threshold that keeps only the exact colour


class _SpyKeyboard(KeyboardController):
    """The keyboard controller, noting every key it is given."""

    def __init__(self) -> None:
        super().__init__()
        self.pressed: list[int] = []

    def press(self, key: int) -> None:
        self.pressed.append(key)
        super().press(key)


class _Painted(Screen):
    """A stand-in for the match under a menu: it paints the whole surface one colour."""

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(MATCH_COLOUR)
```

- O `SIZE` é o tamanho da janela do jogo, que é o da arena. O `LOCAL_IP` é a placa deste PC nos testes das salas.
- **`_SpyKeyboard`** é o controlador de teclado verdadeiro, com uma lista onde aponta cada tecla que recebe antes de fazer o que faz sempre (o `super().press`). Em testes, chama-se *espião* a um objeto assim: funciona como o verdadeiro e deixa ver o que lhe pediram. Serve para provar que o Esc nunca chega ao teclado.
- **`_Painted`** faz de jogo por baixo da pausa e do fim: pinta tudo de uma cor. Assim, o teste sabe exatamente que cor devia estar por baixo.
- O `EXACT` é a tolerância das máscaras de cor: só conta a cor exata. É o mesmo truque dos testes do HUD.

```python
def _hockey(keyboard: KeyboardController) -> GameLoop[HockeyState]:
    return GameLoop(HockeySimulation(), (keyboard, HockeyAI(seat=1)), FixedStep())


def _loop(playing: PlayingScreen[HockeyState]) -> GameLoop[HockeyState]:
    loop = playing.match
    if loop is None:
        raise AssertionError("no match")
    return loop


def _pixels(surface: pygame.Surface, colour: tuple[int, int, int]) -> pygame.mask.Mask:
    return pygame.mask.from_threshold(surface, colour, EXACT)
```

- `_hockey` e `won_at_once` são as duas funções que criam uma partida: a do jogo e a que acaba logo ([`doubles.md`](doubles.md)). O ecrã do jogo recebe uma delas.
- `_loop` devolve a partida do ecrã do jogo, ou falha o teste se não houver.
- `_pixels` faz uma máscara com os píxeis de uma cor. O `count` diz quantos são, e o `get_bounding_rects` dá os retângulos onde estão.

### O menu

**Problema:** todos os menus têm de mexer a escolha, confirmar, voltar atrás e desenhar a escolhida de outra cor.

```python
class MenuScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.actions: list[str] = []
        self.menu: MenuScreen = MenuScreen("TITLE", (
            MenuItem("first", FlowEvent.PLAY),
            MenuItem("second", FlowEvent.REMATCH, lambda: self.actions.append("second")),
            MenuItem("third", FlowEvent.QUIT),
        ))
        self.menu.enter()
```

- Um menu de três opções, a do meio com uma ação, que escreve numa lista quando corre. O `lambda` é uma função sem nome, numa linha ([bases: Funções](../../bases.md#funções)).

```python
    def test_down_and_up_move_the_choice_and_wrap_around(self) -> None:
        self.menu.key_down(pygame.K_DOWN)
        self.assertEqual(self.menu.chosen.label, "second")
        self.menu.key_down(pygame.K_UP)
        self.menu.key_down(pygame.K_UP)
        self.assertEqual(self.menu.chosen.label, "third")
        self.menu.key_down(pygame.K_DOWN)
        self.assertEqual(self.menu.chosen.label, "first")

    def test_w_and_s_move_the_choice_too(self) -> None:
        self.menu.key_down(pygame.K_s)
        self.assertEqual(self.menu.chosen.label, "second")
        self.menu.key_down(pygame.K_w)
        self.assertEqual(self.menu.chosen.label, "first")

    def test_moving_the_choice_tells_the_flow_nothing(self) -> None:
        for key in (pygame.K_DOWN, pygame.K_UP, pygame.K_x):
            self.assertIsNone(self.menu.key_down(key))

    def test_enter_space_and_the_keypad_enter_confirm(self) -> None:
        for key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
            self.assertIs(self.menu.key_down(key), FlowEvent.PLAY)

    def test_confirming_runs_the_options_action_once(self) -> None:
        self.menu.key_down(pygame.K_DOWN)
        self.assertEqual(self.actions, [])  # choosing is not confirming
        self.assertIs(self.menu.key_down(pygame.K_RETURN), FlowEvent.REMATCH)
        self.assertEqual(self.actions, ["second"])

    def test_esc_goes_back(self) -> None:
        self.assertIs(self.menu.key_down(BACK_KEY), FlowEvent.BACK)

    def test_each_visit_starts_on_the_first_option(self) -> None:
        self.menu.key_down(pygame.K_DOWN)
        self.menu.exit()
        self.menu.enter()
        self.assertEqual(self.menu.chosen.label, "first")

    def test_a_menu_without_options_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            MenuScreen("TITLE", ())
```

- A escolha dá a volta nas duas pontas: da primeira, para cima, vai à última, e da última, para baixo, volta à primeira.
- O W e o S fazem o mesmo que as setas, para a mão esquerda chegar a tudo.
- Mexer a escolha não diz nada ao fluxo (`None`), e uma tecla que o menu não usa (o X) também não.
- O Enter, o Espaço e o Enter do teclado numérico confirmam.
- **A ação corre ao confirmar, e só uma vez.** Escolher a opção não a corre. É o que garante que a partida nova só se cria quando o jogador confirma «Contra a IA» ou «Revanche».
- Cada visita ao menu começa na primeira opção: o `enter` repõe-na.

```python
    def test_only_the_chosen_option_takes_the_chosen_colour(self) -> None:
        surface = pygame.Surface(SIZE)
        self.menu.draw(surface)
        first = _pixels(surface, CHOSEN_COLOUR).get_bounding_rects()
        self.menu.key_down(pygame.K_DOWN)
        self.menu.draw(surface)
        second = _pixels(surface, CHOSEN_COLOUR).get_bounding_rects()
        self.assertTrue(first and second)
        self.assertGreater(second[0].top, first[0].top)  # the colour went down with the choice
```

- Desenha o menu, procura a cor da escolha e guarda onde está. Desce uma opção, desenha de novo e confirma que a cor desceu. Prova que a cor marca a opção escolhida e que os painéis feitos uma vez trocam bem.

**Problema:** quem não distingue bem as cores tem de ver na mesma qual é a opção escolhida.

```python
    def test_the_choice_shows_without_colour_too(self) -> None:
        """The marker goes with the choice, so with the colours taken away the two menus still
        differ. A pixel of text, whatever its colour, is never exactly the backdrop's colour."""
        surface = pygame.Surface(SIZE)
        self.menu.draw(surface)
        first = _pixels(surface, BACKDROP_COLOUR)  # where nothing is written
        self.menu.key_down(pygame.K_DOWN)
        self.menu.draw(surface)
        second = _pixels(surface, BACKDROP_COLOUR)
        self.assertLess(first.overlap_area(second, (0, 0)), first.count())
```

- A ideia: tirar as cores e ver se ainda se nota a escolha. O teste não procura a cor da escolha. Procura os píxeis do fundo do painel (`BACKDROP_COLOUR`), onde não há nada escrito. Essa máscara é a forma do texto, em negativo, seja qual for a cor das letras.
- Desenha com a primeira opção escolhida e depois com a segunda, e compara as duas formas. O `overlap_area` conta os píxeis de fundo que as duas têm em comum. Se as formas fossem iguais, dava o total (`count`).
- Só a cor mudava de uma para a outra se não houvesse marcador, e as formas eram iguais: o teste falha. Com o «>», a forma muda de sítio com a escolha, e o teste passa. Com o marcador trocado por um espaço, o teste falha: verificámo-lo, estragando o código de propósito.
- É a regra de acessibilidade de nunca dar uma informação só pela cor.

### O menu principal

**Problema:** o Esc no menu principal não pode fechar o jogo.

```python
class MainMenuScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.menu: MainMenuScreen = MainMenuScreen()
        self.menu.enter()

    def test_play_comes_first(self) -> None:
        self.assertIs(self.menu.key_down(pygame.K_RETURN), FlowEvent.PLAY)

    def test_esc_chooses_quit_without_quitting(self) -> None:
        self.assertIsNone(self.menu.key_down(BACK_KEY))
        self.assertIs(self.menu.chosen.event, FlowEvent.QUIT)
        self.assertIs(self.menu.key_down(pygame.K_RETURN), FlowEvent.QUIT)
```

- O Enter logo à entrada é Jogar.
- O Esc devolve `None` (o fluxo não muda) e põe a escolha em Sair. Só o Enter a seguir sai.

### O jogo

**Problema:** o ecrã do jogo tem de passar as teclas ao teclado, guardar a partida durante a pausa, deixar contar as teclas já premidas ao voltar e avisar quando a partida acaba.

```python
class PlayingScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.down: set[int] = set()  # the keys SDL would say are down
        self.keyboard: _SpyKeyboard = _SpyKeyboard()
        self.playing: PlayingScreen[HockeyState] = PlayingScreen(
            self.keyboard, _hockey, HockeyRenderer(), Hud(), self.down.__contains__
        )
        self.playing.new_match()
        self.playing.enter()

    def _left_x(self) -> float:
        return _loop(self.playing).current.paddles[0].x
```

- O `self.down` faz de SDL: é o conjunto das teclas que estão em baixo. O ecrã recebe o `__contains__` dele, a função que diz se uma tecla está no conjunto. Assim, o teste decide que teclas estão premidas, sem teclado de verdade.
- O teclado é o espião dos auxiliares, para os testes verem que teclas lhe chegaram.
- Cada teste começa com uma partida nova, já dentro do jogo, como depois de «Contra a IA».
- O `_left_x` é a posição x do taco da esquerda, o do teclado.

```python
    def test_esc_goes_back_and_never_reaches_the_keyboard(self) -> None:
        self.assertIs(self.playing.key_down(BACK_KEY), FlowEvent.BACK)
        self.playing.key_down(pygame.K_d)
        self.assertEqual(self.keyboard.pressed, [pygame.K_d])  # D got there, Esc did not

    def test_the_other_keys_go_to_the_keyboard(self) -> None:
        start = self._left_x()
        self.assertIsNone(self.playing.key_down(pygame.K_d))
        self.playing.update(TICK_NS)
        self.assertGreater(self._left_x(), start)
```

- O Esc devolve `BACK` e o teclado não o vê. O espião só recebeu o D, que veio a seguir. Olhar para os comandos do teclado não chegava: o teclado ignora o Esc de qualquer maneira, porque nenhuma ação o usa, e o teste passava mesmo que o Esc lá chegasse.
- O D vai para o teclado: depois de um tick, o taco andou para a direita.

```python
    def test_leaving_stops_the_clock_and_lets_go_of_the_keys(self) -> None:
        self.playing.key_down(pygame.K_d)
        self.playing.update(TICK_NS)
        moved_to = self._left_x()
        self.playing.exit()
        self.assertTrue(_loop(self.playing).paused)
        self.playing.enter()  # back from the pause, with no key down
        self.playing.update(TICK_NS)
        self.assertEqual(self._left_x(), moved_to)

    def test_a_movement_key_down_on_coming_back_moves_at_once(self) -> None:
        self.playing.exit()
        self.down.add(pygame.K_d)  # pressed while the pause was on
        start = self._left_x()
        self.playing.enter()
        self.playing.update(TICK_NS)
        self.assertGreater(self._left_x(), start)
```

- **Sair do jogo para o relógio e larga as teclas.** Com o D premido, o taco andou. Sai-se (como para a pausa), e o relógio fica parado. Volta-se sem nenhuma tecla em baixo, e no tick seguinte o taco não anda: o `Neutral` do `let_go` parou-o.
- **Uma tecla de movimento premida durante a pausa conta logo.** O D desce enquanto a pausa está aberta (entra no `self.down`). Ao voltar, o `hold_pressed` vê-o, e o taco anda no primeiro tick (ADR 0024).

```python
    def test_a_match_being_played_goes_on(self) -> None:
        self.assertIsNone(self.playing.update(TICK_NS))

    def test_a_match_that_is_won_ends(self) -> None:
        playing = PlayingScreen(KeyboardController(), won_at_once, HockeyRenderer(), Hud(), self.down.__contains__)
        playing.new_match()
        playing.enter()
        self.assertIs(playing.update(TICK_NS), FlowEvent.MATCH_ENDED)

    def test_a_new_match_starts_from_the_first_tick(self) -> None:
        self.playing.update(TICK_NS)
        self.playing.exit()
        self.playing.new_match()
        self.playing.enter()
        self.assertEqual(_loop(self.playing).current.tick, 0)
        self.assertFalse(_loop(self.playing).paused)

    def test_there_is_no_playing_without_a_match(self) -> None:
        playing = PlayingScreen(KeyboardController(), _hockey, HockeyRenderer(), Hud(), self.down.__contains__)
        with self.assertRaises(RuntimeError):
            playing.enter()
```

- Uma partida a decorrer não diz nada ao fluxo. Uma partida ganha diz `MATCH_ENDED` no primeiro tick em que o estado o mostra.
- Depois de uma partida, o `new_match` cria outra, que começa no tick 0 e não está parada. É o que a revanche faz.
- Entrar no jogo sem partida é um erro de montagem, e rebenta com `RuntimeError`.

### A pausa

**Problema:** a pausa tem de ter as opções pela ordem certa, fechar com o Esc e mostrar o jogo por baixo, mais escuro.

```python
class PauseScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.pause: PauseScreen = PauseScreen(_Painted())
        self.pause.enter()

    def test_continue_main_menu_and_quit_in_that_order(self) -> None:
        self.assertIs(self.pause.key_down(pygame.K_RETURN), FlowEvent.RESUME)
        self.pause.key_down(pygame.K_DOWN)
        self.assertIs(self.pause.key_down(pygame.K_RETURN), FlowEvent.TO_MENU)
        self.pause.key_down(pygame.K_DOWN)
        self.assertIs(self.pause.key_down(pygame.K_RETURN), FlowEvent.QUIT)

    def test_esc_goes_back(self) -> None:
        self.assertIs(self.pause.key_down(BACK_KEY), FlowEvent.BACK)

    def test_the_stopped_match_shows_darker_under_it(self) -> None:
        surface = pygame.Surface(SIZE)
        self.pause.draw(surface)
        corner = surface.get_at((0, 0))  # far from the menu's panel
        self.assertLess(sum(corner[:3]), sum(MATCH_COLOUR))
        self.assertGreater(corner.g, 0)  # darkened, not hidden
```

- As opções são Continuar, Menu principal e Sair, por esta ordem.
- O Esc devolve `BACK`; na tabela, isso fecha a pausa.
- **O desenho:** por baixo está o `_Painted`, verde. No canto, longe do painel do menu, a cor ficou mais escura (a soma das três componentes desceu) mas não preta (o verde ainda lá está). A pausa escurece o jogo, não o esconde.

### O fim da partida

**Problema:** o fim tem de ignorar as teclas durante meio segundo, oferecer a revanche e o menu, e mostrar as opções só quando as aceita, por baixo do resultado.

```python
class MatchOverScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rematches: list[bool] = []
        self.end: MatchOverScreen = MatchOverScreen(_Painted(), lambda: self.rematches.append(True))
        self.end.enter()

    def test_the_keys_are_ignored_for_a_moment(self) -> None:
        self.end.update(END_INPUT_DELAY_NS - 1)
        self.assertIsNone(self.end.key_down(pygame.K_RETURN))
        self.assertIsNone(self.end.key_down(BACK_KEY))
        self.assertEqual(self.rematches, [])

    def test_then_enter_asks_for_a_rematch(self) -> None:
        self.end.update(END_INPUT_DELAY_NS)
        self.assertIs(self.end.key_down(pygame.K_RETURN), FlowEvent.REMATCH)
        self.assertEqual(self.rematches, [True])

    def test_the_main_menu_is_the_other_option_and_esc_goes_back(self) -> None:
        self.end.update(END_INPUT_DELAY_NS)
        self.assertIs(self.end.key_down(BACK_KEY), FlowEvent.BACK)
        self.end.key_down(pygame.K_DOWN)
        self.assertIs(self.end.key_down(pygame.K_RETURN), FlowEvent.TO_MENU)

    def test_each_end_waits_again(self) -> None:
        self.end.update(END_INPUT_DELAY_NS)
        self.end.exit()
        self.end.enter()
        self.assertIsNone(self.end.key_down(pygame.K_RETURN))

    def test_the_options_show_only_when_they_take_keys(self) -> None:
        surface = pygame.Surface(SIZE)
        self.end.update(END_INPUT_DELAY_NS - 1)
        self.end.draw(surface)
        self.assertEqual(_pixels(surface, CHOSEN_COLOUR).count(), 0)
        self.assertEqual(surface.get_at((0, 0))[:3], MATCH_COLOUR)  # the match's last frame, as it was
        self.end.update(1)
        self.end.draw(surface)
        self.assertGreater(_pixels(surface, CHOSEN_COLOUR).count(), 0)

    def test_the_options_go_under_the_centre_where_the_result_is(self) -> None:
        surface = pygame.Surface(SIZE)
        self.end.update(END_INPUT_DELAY_NS)
        self.end.draw(surface)
        rects = _pixels(surface, CHOSEN_COLOUR).get_bounding_rects()
        self.assertTrue(rects)
        self.assertGreater(min(rect.top for rect in rects), SIZE[1] / 2)
```

- A revanche de mentira escreve numa lista, para o teste saber se correu.
- **Um nanossegundo antes do meio segundo**, nem o Enter nem o Esc fazem nada, e a revanche não corre. **No meio segundo exato**, o Enter pede a revanche e a ação corre uma vez. É o limite dos dois lados.
- A outra opção é o menu principal, e o Esc devolve `BACK`.
- Cada fim volta a esperar: o `enter` põe o contador a zero.
- **As opções só aparecem quando aceitam teclas.** Um nanossegundo antes do meio segundo, não há nenhum píxel da cor da escolha, e o canto mostra o jogo tal como estava, sem escurecer. Um nanossegundo depois, as opções estão lá. Usa o mesmo limite dos dois lados do teste das teclas.
- **O desenho:** a cor da escolha aparece só abaixo do meio do ecrã, onde não tapa o resultado do HUD.

### Os ecrãs das salas: os auxiliares

**Problema:** os testes das salas precisam de uma rede que não abre e de uma maneira de ver se o painel cabe na janela.

```python
def _no_network() -> RoomAnnouncer:
    raise OSError("no network")


def _fits(surface: pygame.Surface) -> bool:
    """Whether the panel, which is centred, left the edges of the window alone."""
    width, height = surface.get_size()
    edges = ((0, height // 2), (width - 1, height // 2), (width // 2, 0), (width // 2, height - 1))
    return all(surface.get_at(point)[:3] == MENU_BACKGROUND for point in edges)
```

- O `_no_network` faz o que o `open_announcer` faz num PC sem nenhuma placa de rede: dá `OSError` em vez de abrir.
- O `_fits` olha para quatro píxeis, a meio de cada borda da janela. O painel está centrado, por isso, se for largo ou alto demais, tapa pelo menos um deles. Se os quatro ainda têm a cor do fundo, o painel coube. O `[:3]` deixa de fora o canal alfa da cor que o `get_at` devolve.
- O `_window_with` desenha a janela que um ecrã de sala devia mostrar com aquelas linhas, com o painel dos menus, e devolve os píxeis. Os testes do conteúdo comparam-na, píxel a píxel, com o que o ecrã desenhou. As linhas esperadas estão escritas à mão («Hóquei», «e mais 3»), para o teste não concordar com uma constante errada.
- O `MinigameNamesTest` confirma que cada `MinigameId` tem nome. Quando o M3 juntar a Pinta ao `core/state.py`, um anúncio dela sem nome rebentava a lista de quem procura; assim, falha um teste antes.

### Criar sala: `HostRoomScreenTest`

**Problema:** o ecrã do anfitrião tem de abrir a rede só enquanto está aberto, anunciar a cada frame que toca, aguentar a falta de rede e não prometer opções que não tem.

```python
class HostRoomScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sockets: list[FakeSocket] = []
        self.addresses: tuple[str, ...] = (LOCAL_IP,)
        self.host: HostRoomScreen = HostRoomScreen(self._announcer)

    def _announcer(self) -> RoomAnnouncer:
        self.sockets.append(FakeSocket())
        return RoomAnnouncer(MinigameId.HOCKEY, self.sockets[-1], self.addresses)

    def test_the_network_is_open_only_while_the_screen_is_on(self) -> None:
        self.assertIsNone(self.host.network)
        self.host.enter()
        self.assertIsNotNone(self.host.network)
        self.host.exit()
        self.assertIsNone(self.host.network)
        self.assertTrue(self.sockets[0].closed)
```

- O ecrã recebe o `_announcer`, que faz o anúncio verdadeiro sobre um `FakeSocket` ([`doubles.md`](doubles.md)) e guarda o socket em `self.sockets`. As placas são as de `self.addresses`, que um teste muda antes de entrar.
- Antes do `enter` não há rede; depois há; depois do `exit` já não há, e o socket está fechado. É o ciclo de vida da P5 p.19 aplicado à rede.

```python
    def test_with_no_network_it_still_draws_and_goes_back(self) -> None:
        host = HostRoomScreen(_no_network)
        host.enter()
        self.assertIsNone(host.network)
        host.update(TICK_NS)
        host.draw(pygame.Surface(SIZE))
        self.assertIs(host.key_down(BACK_KEY), FlowEvent.BACK)

    def test_a_network_that_fails_later_is_closed(self) -> None:
        self.host.enter()
        self.sockets[0].down.add(LOCAL_IP)
        self.host.update(TICK_NS)
        self.assertIsNone(self.host.network)
        self.assertTrue(self.sockets[0].closed)
```

- **Sem rede ao entrar**, o ecrã fica sem rede, corre um frame, desenha e deixa voltar com o Esc. Nada rebenta.
- **A rede que cai depois:** o teste desliga a única placa a meio, e o anúncio seguinte dá `OSError`. O ecrã fecha o socket e fica sem rede, e o próximo desenho diz «Sem rede».
- Os outros testes: o primeiro frame manda um anúncio; o Esc devolve `BACK` e o Enter, as setas e o D não fazem nada; nenhum píxel tem a cor da escolha, porque o ecrã não tem opções; com cinco IPs, o ecrã mostra o minijogo, a espera e só os três primeiros; e com oito IPs (cinco a mais do que o `MAX_ADDRESSES_SHOWN`), escritos com os números mais largos, o painel ainda cabe. Sem o limite, oito linhas saíam da janela e o teste falhava: confirmámo-lo pondo o limite a 1000, só na memória.

### Procurar sala: `FindRoomScreenTest`

**Problema:** a lista tem de mostrar as salas que chegam e tirar as que se calam, sem refazer o painel quando nada mudou, e tem de caber na janela com muitas salas.

```python
    def _drawn(self) -> bytes:
        surface = pygame.Surface(SIZE)
        self.find.draw(surface)
        return pygame.image.tobytes(surface, "RGB")

    def test_a_frame_with_nothing_new_draws_the_same(self) -> None:
        before = self._drawn()
        self.find.update(TICK_NS)
        self.assertEqual(self._drawn(), before)

    def test_a_room_heard_shows_on_the_next_draw(self) -> None:
        before = self._drawn()
        self._announce("192.168.1.50")
        self.find.update(TICK_NS)
        self.assertNotEqual(self._drawn(), before)

    def test_a_room_that_goes_silent_leaves_the_screen(self) -> None:
        empty = self._drawn()
        self._announce("192.168.1.50")
        self.find.update(TICK_NS)
        self.find.update(ROOM_TIMEOUT_NS)
        self.assertEqual(self._drawn(), empty)
```

- O `_drawn` desenha o ecrã numa imagem e devolve os bytes dos píxeis (`tobytes`). Duas imagens iguais dão os mesmos bytes, e assim o teste compara o que se vê sem saber o texto.
- Um frame sem nada novo desenha o mesmo; um anúncio muda o desenho no frame seguinte; e uma sala calada durante o prazo sai, e o ecrã volta a ser igual ao vazio, com «À procura de salas…».
- **O conteúdo:** com nove salas, o ecrã mostra seis linhas «Hóquei · IP», pela ordem em que se ouviram, e a linha «e mais 3».
- **O último teste** põe dezasseis salas, dez a mais do que o `MAX_ROOMS_SHOWN`, com os IPs mais largos. O painel cabe, e nenhum píxel tem a cor da escolha: entrar numa sala só chega com a #19. Sem o limite, o painel saía da janela e o teste falhava (confirmado como no anfitrião).

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| State: a mesma tecla, coisas diferentes em cada ecrã | P4 pp.20–22 | o Esc no menu, no menu principal, no jogo, na pausa e no fim |
| Ciclo de vida: enter e exit | P5 p.19 | a escolha volta à primeira opção; o jogo para e retoma; o fim espera de novo; a sala abre e fecha a rede |
| O DFA só se lembra do estado | P5 p.7 | a partida continua no ecrã do jogo depois do `exit` |
| Command: as teclas viram comandos | P4 pp.3–7 | o D chega ao taco pelo teclado; o Esc não |

Fora dos slides: os objetos de mentira (o espião `_SpyKeyboard`, o `_Painted`, e o `won_at_once` e o `FakeSocket` de [`doubles.md`](doubles.md)), as máscaras de cor do pygame, a comparação de imagens pelos bytes, o `lambda` e a regra de acessibilidade de não dar informação só pela cor.

## Perguntas que o docente pode fazer

1. **Como testam que o Esc faz coisas diferentes em cada ecrã?** Cada classe de teste dá o Esc a um ecrã e vê o que ele devolve: `BACK` no menu, na pausa, no fim e no jogo, e `None` no menu principal, que leva a escolha para Sair.
2. **Como testam uma partida que acaba, sem jogar cinco golos?** Com um hóquei de mentira, que embrulha o verdadeiro e diz que a esquerda ganhou logo no primeiro tick ([`doubles.md`](doubles.md)).
3. **Como testam a tecla premida durante a pausa, sem teclado?** O ecrã do jogo pergunta a uma função se a tecla está em baixo, e o teste dá-lhe um conjunto que ele controla.
4. **Como testam o que se vê?** Desenham numa imagem do tamanho da janela e procuram cores: a da escolha tem de descer com a escolha e ficar abaixo do meio no fim; o canto da pausa tem de ficar mais escuro, mas não preto.
5. **Porque é que o teste do meio segundo usa `END_INPUT_DELAY_NS - 1`?** Para testar o limite dos dois lados: um nanossegundo antes ainda ignora, no valor exato já aceita.
6. **Como sabem que a escolha não depende só da cor?** O teste tira as cores: compara a forma do texto com a primeira opção escolhida e com a segunda. Só o marcador «>» muda de sítio, e por isso as formas diferem. Sem o marcador, o teste falha.
7. **Como sabem que um teste apanha o erro que diz apanhar?** Estragando o código de propósito, só na memória, e vendo o teste falhar. Fizemo-lo para os testes do marcador, do Esc, das opções do fim, do passo de cada frame e da tabela.
8. **Como sabem que a lista de salas cabe na janela?** O teste põe mais salas do que se mostram, com os IPs mais largos que existem, desenha e confirma que as quatro bordas da janela ficaram com a cor do fundo. O painel está centrado, por isso um painel grande demais tapava uma delas.
9. **O que acontece num PC sem rede?** O ecrã recebe um `OSError` ao abrir, fica sem rede e mostra «Sem rede». O teste corre um frame, desenha e volta com o Esc, sem rebentar.
