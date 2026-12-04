# `tests/test_screens.py`

**Em resumo:** testa cada ecrã sozinho, sem janela: dá-lhe teclas e tempo e vê o que ele diz ao fluxo. Testa também o que se vê: a opção escolhida, com a cor e com o marcador, a pausa a escurecer o jogo e as opções do fim, que só aparecem quando aceitam teclas e ficam por baixo do resultado. Nos ecrãs das salas, testa que a rede só está aberta com o ecrã, que a falta de rede não rebenta nada, o que cada linha diz e que a lista cabe na janela. Testa também o caminho até ao lobby: o anfitrião aceita um convidado, o convidado escolhe uma sala e espera pela ligação, e no lobby cada jogador diz que sim, ou sai. Na partida em rede, testa que cada início faz uma só partida, que nada a para, nem o menu por cima, que o silêncio do outro PC acaba a sala como uma queda nos dois, e que a revanche espera pelo sim dos dois. Nos dois ecrãs da partida, testa que o fim sai uma vez como aviso, também na revanche, que o marcador só ouve os golos com a partida no ecrã, do lado de cada PC, e que uma sala que cai não avisa nada do último frame. Testa ainda que cada tecla que muda alguma coisa num menu soa, e que as que não fazem nada não soam. Por fim, testa que os menus fora da partida ficam por cima da imagem de fundo, e da cor lisa quando não há imagens, e que as palavras secretas do menu principal desbloqueiam o que devem, mesmo com um recomeço a meio. São 143 testes.

## O código, bloco a bloco

### Os auxiliares

**Problema:** os testes precisam de um teclado que diga que teclas recebeu, de alguma coisa que faça de jogo por baixo dos menus e de uma maneira de contar píxeis de uma cor. A partida que acaba logo vem de [`doubles.md`](doubles.md).

```python
SIZE: tuple[int, int] = (int(ARENA_WIDTH), int(ARENA_HEIGHT))
LOCAL_IP: str = "192.168.1.98"  # this PC's card, as the room screens see it
HOST_IP: str = "192.168.1.50"  # the other PC, when it is the one with the room
HOST_PORT: int = 61000  # whatever port a host's announcements leave from
HOST_UDP_PORT: int = 50300  # where a host played by the test takes datagrams; any will do
FIRST_NUMBER: int = 41  # this PC's first match number; the game draws it at random
OTHER_FIRST_NUMBER: int = 200  # the other PC's own
HOCKEY: str = MINIGAME_NAMES[MinigameId.HOCKEY]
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

- O `SIZE` é o tamanho da janela do jogo, que é o da arena. O `LOCAL_IP` é a placa deste PC nos testes das salas; o `HOST_IP` e o `HOST_PORT` são o outro PC, quando é ele que tem a sala, e a porta de onde saem os anúncios dele.
- O `HOST_UDP_PORT` é a porta UDP que um anfitrião feito pelo teste diz ter. Qualquer uma serve: neste passo a porta só se combina, e nenhum datagrama passa por ela.
- O `FIRST_NUMBER` e o `OTHER_FIRST_NUMBER` são os primeiros números de partida de cada PC. No jogo saem ao calhas; aqui são fixos e diferentes, para o teste saber de que PC veio o número de uma partida.
- O `HOCKEY` é o nome que o ecrã mostra para o hóquei, «Hóquei».
- **`_SpyKeyboard`** é o controlador de teclado verdadeiro, com uma lista onde aponta cada tecla que recebe antes de fazer o que faz sempre (o `super().press`). Em testes, chama-se *espião* a um objeto assim: funciona como o verdadeiro e deixa ver o que lhe pediram. Serve para provar que o Esc nunca chega ao teclado.
- **`_Painted`** faz de jogo por baixo da pausa e do fim: pinta tudo de uma cor. Assim, o teste sabe exatamente que cor devia estar por baixo.
- O `EXACT` é a tolerância das máscaras de cor: só conta a cor exata. É o mesmo truque dos testes do HUD.

**Problema:** os testes precisam de criar a partida do hóquei com um teclado dado, de tirar a partida de dentro do ecrã do jogo e de contar píxeis de uma cor, e escrever isso em cada teste escondia o que ele verifica.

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

**Problema:** os ecrãs da partida publicam o golo e o fim como eventos de jogo, e o HUD ouve os golos (#15, ADR 0033). Os testes precisam de ver o que foi publicado e que HUD ouviu cada golo.

```python
class _SpyHud(Hud):
    """The HUD, noting every goal it hears."""

    def __init__(self, local_seat: int | None = None) -> None:
        super().__init__(local_seat)
        self.seat: int | None = local_seat
        self.goals: list[pygame.event.Event] = []

    def goal(self, event: pygame.event.Event) -> None:
        self.goals.append(event)
        super().goal(event)


class _SpyHuds:
    """Makes a room screen's HUDs, one per side, and keeps each one."""

    def __init__(self) -> None:
        self.made: list[_SpyHud] = []

    def __call__(self, seat: int) -> _SpyHud:
        self.made.append(_SpyHud(seat))
        return self.made[-1]

    def heard(self) -> dict[int | None, int]:
        """How many goals the HUD of each side heard."""
        return {hud.seat: len(hud.goals) for hud in self.made}


def _goal(seat: int) -> pygame.event.Event:
    return pygame.event.Event(GOAL_SCORED, seat=seat, score=(1, 0) if seat == 0 else (0, 1), tick=1)


def _types(queue: EventQueue) -> list[int]:
    return [event.type for event in queue.posted]
```

- **`_SpyHud`** é o HUD verdadeiro com uma lista dos golos que ouviu, outro espião, como o `_SpyKeyboard`. Faz o pulso como o verdadeiro (`super().goal`).
- **`_SpyHuds`** faz os dois HUD do ecrã da partida em rede. O ecrã recebe-o no lugar do `make_hud` ([`screens.md`](../party/screens.md)): como tem `__call__`, um objeto destes chama-se como uma função, `huds(0)`, e devolve um `_SpyHud` desse lado. Guarda os que fez, e o `heard` diz quantos golos ouviu o HUD de cada lado, num dicionário `{lado: golos}`.
- `_goal` faz um evento de golo do lado pedido, com os campos que o produtor põe.
- `_types` diz os tipos dos eventos publicados na fila de teste, pela ordem. A fila (`EventQueue`) vem de [`doubles.md`](doubles.md#eventqueue-a-fila-do-pygame-numa-lista): guarda o que se publica numa lista, e o teste entrega quando quer.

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

**Problema:** no menu, a escolha tem de andar com as setas e com o W e o S, dar a volta nas pontas, só confirmar com Enter, Espaço ou Enter do teclado numérico, correr a ação só ao confirmar e voltar à primeira opção em cada visita.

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

**Problema:** o jogador tem de ver qual é a opção escolhida, e a cor da escolha tem de descer com a escolha, senão o menu mostrava uma opção e confirmava outra.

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

- Desenha o menu, procura a cor da escolha e guarda onde está. Desce uma opção, desenha de novo e confirma que a cor desceu. Prova que a cor marca a opção escolhida e que o painel feito uma vez muda bem de escolha.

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

### O menu que muda: `ChangingMenuScreenTest`

**Problema:** o menu dos modos tem de mostrar as opções do minijogo escolhido, e nunca uma escolha que deixou de existir.

```python
class ChangingMenuScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.wide: bool = True
        self.menu: ChangingMenuScreen = ChangingMenuScreen("TITLE", self._options)

    def _options(self) -> tuple[MenuItem, ...]:
        first = MenuItem("first", FlowEvent.PLAY)
        return (first, MenuItem("second", FlowEvent.QUIT)) if self.wide else (first,)

    def test_the_options_are_read_again_on_each_visit(self) -> None:
        self.menu.enter()
        self.assertEqual([item.label for item in self.menu.items], ["first", "second"])
        self.wide = False
        self.assertEqual(len(self.menu.items), 2)  # nothing changes until the next visit
        self.menu.enter()
        self.assertEqual([item.label for item in self.menu.items], ["first"])

    def test_the_panel_shows_the_options_of_this_visit(self) -> None:
        surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
        self.menu.enter()
        self.menu.draw(surface)
        wide = pygame.image.tobytes(surface, "RGB")
        self.wide = False
        self.menu.enter()
        self.menu.draw(surface)
        self.assertNotEqual(pygame.image.tobytes(surface, "RGB"), wide)

    def test_the_choice_stays_on_an_option_that_exists(self) -> None:
        self.menu.enter()
        self.menu.key_down(pygame.K_DOWN)
        self.wide = False
        self.menu.enter()
        self.assertEqual(self.menu.chosen.label, "first")
```

- **O `_options` faz de minijogo escolhido:** com `self.wide` verdadeiro dá duas opções (como o hóquei, que tem salas), com falso dá uma (como a Pinta). O teste muda o `wide` como o jogador mudaria de minijogo.
- **Só muda na visita seguinte:** depois de mudar o `wide`, o menu ainda tem duas opções; só o `enter` seguinte as lê. Um menu não muda debaixo dos olhos do jogador.
- **O painel acompanha:** o desenho com uma opção é diferente do desenho com duas. O `pygame.image.tobytes` dá os píxeis da superfície em bytes, para os comparar. Sem pôr o painel a `None` no `enter`, o menu desenhava o painel antigo, e este teste falhava.
- **A escolha volta à primeira opção:** a segunda opção estava escolhida e deixou de existir. Depois do `enter`, a escolhida é a primeira, e o `chosen` não rebenta com um índice fora da lista.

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

### Os códigos do menu principal: `MainMenuCodesTest` (#40)

**Problema:** no menu principal, escrever uma palavra secreta desbloqueia uma paleta da Pinta. O teste tem de escrever palavras como um teclado as escreve, tecla a tecla, e ver o que o menu faz com cada uma. Um código é reconhecido por um NDFA (P5 pp.11–13), explicado em [`codes.md`](../party/core/codes.md); aqui testa-se o menu à volta dele.

```python
def _keys(word: str) -> list[int]:
    """The keys of a word's letters, as a keyboard sends them: pygame's K_a to K_z."""
    return [getattr(pygame, f"K_{letter}") for letter in word]


class MainMenuCodesTest(unittest.TestCase):
    """The codes typed on the main menu, read by the NDFA (P5 pp.11-13; #40)."""

    def setUp(self) -> None:
        self.unlocked: list[str] = []
        self.menu: MainMenuScreen = MainMenuScreen({
            "coral": lambda: self.unlocked.append("coral"), "cobre": lambda: self.unlocked.append("cobre"),
        })
        self.menu.enter()
```

- O `_keys` troca uma palavra pelas teclas do pygame: `"cor"` dá `[K_c, K_o, K_r]`. O `getattr(pygame, "K_c")` é uma função do Python que lê um atributo pelo nome escrito numa string: dá o mesmo que `pygame.K_c`, mas o nome pode ser montado na hora.
- O menu recebe dois códigos. O que cada um faz é uma função que aponta o nome numa lista, `unlocked`: o teste vê o que se desbloqueou e por que ordem, sem montar a Pinta. Os dois começam por «co», o prefixo comum que obriga a um NDFA.

**Problema:** provar, no menu, que dois códigos com o mesmo início funcionam os dois, mesmo depois de um engano; escrevem-se as teclas e vê-se o que se desbloqueou, e por que ordem.

```python
    def test_two_codes_with_a_prefix_in_common_both_work(self) -> None:
        self._type(_keys("cocoral") + _keys("cobre"))
        self.assertEqual(self.unlocked, ["coral", "cobre"])
```

- «cocoral»: o jogador começa um código, engana-se e recomeça. O NDFA segue os dois caminhos ao mesmo tempo, porque o estado de partida tem sempre um laço para si. Uma árvore de prefixos que só seguisse um caminho perdia o «coral» do meio.

Os testes:

- **Que símbolo é cada tecla:** uma letra é a sua letra; o Enter, uma seta, o Esc, o 1 e o F3 são todos o mesmo símbolo, `OTHER_KEY`. Assim o alfabeto do NDFA tem 27 símbolos, e não um por tecla do teclado.
- **Um código faz o que desbloqueia, uma vez:** «cobre» desbloqueia o cobre, só ele, só uma vez.
- **Dois códigos com prefixo comum funcionam os dois** (o excerto).
- **Outra tecla no meio quebra o código:** «cor», seta para baixo, «al» não desbloqueia nada. A seta é `OTHER_KEY`, que só o estado de partida aceita.
- **As letras de um código não mexem no menu:** escrever «coral» devolve `None` a cada tecla, e a escolha continua em Jogar. É por isso que nenhum código tem as letras W e S, que mexem no menu (o `test_app.py` confirma-o com as teclas verdadeiras).
- **As teclas do menu continuam a funcionar a meio de um código:** depois de «cor», o Enter ainda é Jogar.
- **Um código soa e avisa:** com o serviço de áudio que aponta os sons (`_listen`, Service Locator, P4 pp.36–37), «coral» toca `CODE_ACCEPTED`, e o menu passa a ter um aviso.
- **O aviso desenha-se por baixo do menu:** o aviso cabe na janela, e o canto de cima à esquerda da sua caixa tem a cor do painel (`BACKDROP_COLOUR`): foi mesmo desenhado ali.
- **Cada visita começa do zero:** «coral», depois «cob», e o menu volta a entrar (`enter`). O aviso desaparece, e «re» não acaba o «cobre» começado antes. A ação de entrada (P5 p.19) limpa o NDFA.
- **Sem códigos, as letras não fazem nada:** o menu sem argumento, como nos outros testes, não rebenta nem avisa.

### O jogo

**Problema:** o ecrã do jogo tem de passar as teclas ao teclado, guardar a partida durante a pausa, deixar contar as teclas já premidas ao voltar, publicar o fim da partida uma vez e deixar o HUD ouvir os golos só com a partida no ecrã.

```python
class PlayingScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.down: set[int] = set()  # the keys SDL would say are down
        self.keyboard: _SpyKeyboard = _SpyKeyboard()
        self.queue: EventQueue = EventQueue()
        self.playing: PlayingScreen[HockeyState] = PlayingScreen(
            self.keyboard, _hockey, HockeyRenderer(), Hud(), self.queue.events, self.down.__contains__
        )
        self.playing.new_match()
        self.playing.enter()

    def _left_x(self) -> float:
        return _loop(self.playing).current.paddles[0].x
```

- O `self.down` faz de SDL: é o conjunto das teclas que estão em baixo. O ecrã recebe o `__contains__` dele, a função que diz se uma tecla está no conjunto. Assim, o teste decide que teclas estão premidas, sem teclado de verdade.
- O teclado é o espião dos auxiliares, para os testes verem que teclas lhe chegaram.
- A fila de teste (`self.queue`) dá ao ecrã o `GameEvents` onde ele publica; o teste vê o que foi publicado.
- Cada teste começa com uma partida nova, já dentro do jogo, como depois de «Contra a IA».
- O `_left_x` é a posição x do taco da esquerda, o do teclado.

**Problema:** o Esc tem de voltar atrás sem chegar ao teclado do jogador, senão fechar o menu também mexia o taco, e as outras teclas têm de chegar ao teclado.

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

**Problema:** quem sai do jogo com uma tecla premida deixava o taco a andar sozinho ao voltar, e uma tecla de movimento premida durante a pausa tem de contar logo ao voltar.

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

**Problema:** uma partida a decorrer não diz nada ao fluxo, uma ganha tem de publicar o seu fim uma só vez, e a revanche tem de acabar também, senão o jogo ficava preso no ecrã do fim.

```python
    def test_a_match_being_played_goes_on(self) -> None:
        self.assertIsNone(self.playing.update(TICK_NS))

    def _won_at_once(self) -> PlayingScreen[HockeyState]:
        return PlayingScreen(
            KeyboardController(), won_at_once, HockeyRenderer(), Hud(), self.queue.events, self.down.__contains__
        )

    def test_a_match_that_is_won_ends(self) -> None:
        playing = self._won_at_once()
        playing.new_match()
        playing.enter()
        self.assertIsNone(playing.update(TICK_NS))  # the screen says nothing: the end goes out as an event
        playing.update(TICK_NS)  # the minigame goes on ticking after its end
        self.assertEqual(_types(self.queue), [MATCH_OVER])  # once

    def test_a_rematch_is_watched_from_its_own_first_state(self) -> None:
        playing = self._won_at_once()
        for _ in range(2):  # the match, then the rematch: each one ends
            playing.new_match()
            playing.enter()
            playing.update(TICK_NS)
            playing.exit()
        self.assertEqual(_types(self.queue), [MATCH_OVER, MATCH_OVER])
```

- Uma partida a decorrer não diz nada ao fluxo.
- **Uma partida ganha não diz nada ao fluxo, e publica o fim.** O `update` devolve `None`; o fim vai para a fila como `MATCH_OVER`, e no jogo é o handler da `app.py` que o leva ao fluxo ([`app.md`](../party/app.md)). O segundo `update` mostra que sai uma vez só, embora o minijogo continue a correr ticks depois do fim.
- **A revanche também acaba.** A mesma partida ganha logo, jogada duas vezes, publica dois fins. Sem o `start` no `new_match`, o produtor comparava a revanche com o fim da primeira, que já estava «acabou», e o segundo fim nunca saía.
- `_won_at_once` monta o ecrã com a partida que acaba no primeiro tick, para os dois testes.

**Problema:** o HUD só pode ouvir os golos enquanto a partida está no ecrã, e ao voltar da pausa tem de os ouvir uma vez e não duas.

```python
    def test_the_hud_hears_the_goals_only_while_the_match_is_on_screen(self) -> None:
        hud = _SpyHud()
        playing = PlayingScreen(KeyboardController(), _hockey, HockeyRenderer(), hud, self.queue.events, _never_down)
        playing.new_match()
        playing.enter()
        self.queue.events.publish(_goal(0))
        self.queue.deliver()
        playing.exit()  # to the pause
        self.queue.events.publish(_goal(1))
        self.queue.deliver()
        playing.enter()  # back: one subscription again, not two (P7 p.25)
        self.queue.events.publish(_goal(1))
        self.queue.deliver()
        self.assertEqual([event.seat for event in hud.goals], [0, 1])
```

- **A vida do handler (P7 p.25).** Com a partida no ecrã, o HUD ouve o golo do lado 0. Na pausa (`exit`), o golo do lado 1 não chega. De volta (`enter`), o HUD ouve outra vez, e uma vez só: a lista fica `[0, 1]`, e não `[0, 1, 1]`.
- O teste publica os golos à mão, em vez de jogar até um golo: o que se testa é quem ouve, não o produtor, que tem os seus testes ([`test_events.md`](test_events.md)).
- Se o `enter` inscrevesse sem o `exit` ter tirado, o `GameEvents` dava erro no segundo `enter`; se o `exit` não tirasse, o golo da pausa chegava ao HUD.

**Problema:** uma partida nova, como a da revanche, tem de começar no primeiro tick e sem pausa, e entrar no jogo sem partida tem de falhar alto e não ficar a meio.

```python
    def test_a_new_match_starts_from_the_first_tick(self) -> None:
        self.playing.update(TICK_NS)
        self.playing.exit()
        self.playing.new_match()
        self.playing.enter()
        self.assertEqual(_loop(self.playing).current.tick, 0)
        self.assertFalse(_loop(self.playing).paused)

    def test_there_is_no_playing_without_a_match(self) -> None:
        playing = PlayingScreen(
            KeyboardController(), _hockey, HockeyRenderer(), Hud(), self.queue.events, self.down.__contains__
        )
        with self.assertRaises(RuntimeError):
            playing.enter()
```

- Depois de uma partida, o `new_match` cria outra, que começa no tick 0 e não está parada. É o que a revanche faz.
- Entrar no jogo sem partida é um erro de montagem, e rebenta com `RuntimeError`.

**Problema:** os sons do minijogo têm de receber o primeiro estado de cada partida e todos os estados de cada frame, também num frame que correu vários ticks ou nenhum (#42).

```python
    def test_the_sounds_follow_each_match_and_hear_every_state_of_each_frame(self) -> None:
        sounds: RecordingSounds[HockeyState] = RecordingSounds()
        playing = PlayingScreen(
            KeyboardController(), _hockey, HockeyRenderer(), Hud(), self.queue.events, self.down.__contains__,
            sounds,
        )
        playing.new_match()
        self.assertEqual(sounds.started, [_loop(playing).current])
        playing.enter()
        playing.update(3 * TICK_NS)  # a frame that runs three ticks
        playing.update(0)  # and one that runs none
        self.assertEqual([[state.tick for state in states] for states in sounds.heard], [[1, 2, 3], []])
        playing.new_match()
        self.assertEqual(len(sounds.started), 2)
```

- O ecrã recebe o `RecordingSounds` ([`doubles.md`](doubles.md)) no lugar dos sons do hóquei.
- O `new_match` dá aos sons o estado do tick 0 da partida.
- Um frame com o tempo de três ticks dá os três estados, pela ordem. Um frame sem tempo não dá nenhum, e os sons recebem uma lista vazia: o teste lê `[[1, 2, 3], []]`.
- A revanche (`new_match` outra vez) recomeça os sons: o `started` passa a ter dois estados.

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

**Problema:** o fim tem de ignorar as teclas durante meio segundo, mais do que dura o pulso do golo, oferecer a revanche e o menu, e mostrar as opções só quando as aceita, por baixo do resultado.

```python
class MatchOverScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rematches: list[bool] = []
        self.end: MatchOverScreen = MatchOverScreen(_Painted(), lambda: self.rematches.append(True))
        self.end.enter()

    def test_the_winning_goals_pulse_is_over_before_a_rematch_can_start(self) -> None:
        """The HUD stays from one match to the next, so a pulse still on would grow the last
        match's number over the new 0-0. The end ignores keys for longer than the pulse lasts."""
        self.assertGreater(END_INPUT_DELAY_NS, PULSE_NS)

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
- **O pulso do golo da vitória acaba antes da revanche.** O HUD do jogo é o mesmo de uma partida para a outra, e o pulso conta tempo real. Se a revanche pudesse começar com o pulso ainda a correr, o número do golo da vitória crescia por cima do 0–0 novo. O fim ignora as teclas durante 500 ms (`END_INPUT_DELAY_NS`) e o pulso dura 400 ms (`PULSE_NS`), por isso não acontece. O teste compara as duas constantes: quem afinar uma delas e as trocar de ordem fica a saber logo ([`hud.md`](../party/core/hud.md)).
- **Um nanossegundo antes do meio segundo**, nem o Enter nem o Esc fazem nada, e a revanche não corre. **No meio segundo exato**, o Enter pede a revanche e a ação corre uma vez. É o limite dos dois lados.
- A outra opção é o menu principal, e o Esc devolve `BACK`.
- Cada fim volta a esperar: o `enter` põe o contador a zero.
- **As opções só aparecem quando aceitam teclas.** Um nanossegundo antes do meio segundo, não há nenhum píxel da cor da escolha, e o canto mostra o jogo tal como estava, sem escurecer. Um nanossegundo depois, as opções estão lá. Usa o mesmo limite dos dois lados do teste das teclas.
- **O desenho:** a cor da escolha aparece só abaixo do meio do ecrã, onde não tapa o resultado do HUD.

### Os ecrãs das salas: os auxiliares

**Problema:** os testes das salas precisam de uma rede que não abre, de uma maneira de ver se o painel cabe na janela, da janela que um ecrã devia mostrar e de uma sala com a rede de mentira.

```python
def _no_network() -> RoomAnnouncer:
    raise OSError("no network")


def _fits(surface: pygame.Surface) -> bool:
    """Whether the panel, which is centred, left the edges of the window alone."""
    width, height = surface.get_size()
    edges = ((0, height // 2), (width - 1, height // 2), (width // 2, 0), (width // 2, height - 1))
    return all(surface.get_at(point)[:3] == MENU_BACKGROUND for point in edges)


def _window_with(title: str, lines: Sequence[str], hint: str = BACK_HINT, choices: int = 0, chosen: int = 0) -> bytes:
    """The pixels of a window where a panel screen shows these lines, above the way out. With
    `choices`, the first that many lines can be chosen, and the one at `chosen` is."""
    surface = pygame.Surface(SIZE)
    surface.fill(MENU_BACKGROUND)
    panel = MenuPanel(title, (*lines, hint), choices)
    panel.choose(chosen)
    _draw_at(surface, panel, (SIZE[1] - panel.node.size[1]) // 2)
    return pygame.image.tobytes(surface, "RGB")


def _draw_at(surface: pygame.Surface, panel: MenuPanel, top: int) -> None:
    """Draws `panel` centred across `surface`, `top` pixels down, placed by the test's own sums."""
    panel.node.offset = ((surface.get_width() - panel.node.size[0]) // 2, top)
    panel.node.draw(surface)


def _drawn(screen: Screen) -> bytes:
    surface = pygame.Surface(SIZE)
    screen.draw(surface)
    return pygame.image.tobytes(surface, "RGB")


def _session(net: FakeRoomNetwork, first_number: int = FIRST_NUMBER) -> RoomSession:
    """The room of a PC whose ports and connections are `net`'s."""
    return RoomSession(MinigameId.HOCKEY, MatchNumbers(first_number), net.open_port, net.connect)


def _lobby(session: RoomSession) -> Lobby:
    lobby = session.lobby
    if lobby is None:
        raise AssertionError("in no room")
    return lobby
```

- O `_no_network` faz o que o `open_announcer` faz num PC sem nenhuma placa de rede: dá `OSError` em vez de abrir.
- O `_fits` olha para quatro píxeis, a meio de cada borda da janela. O painel está centrado, por isso, se for largo ou alto demais, tapa pelo menos um deles. Se os quatro ainda têm a cor do fundo, o painel coube. O `[:3]` deixa de fora o canal alfa da cor que o `get_at` devolve.
- O `_window_with` desenha a janela que um ecrã de painel devia mostrar com aquelas linhas, com o painel dos menus, e devolve os píxeis. Os testes do conteúdo comparam-na, píxel a píxel, com o que o ecrã desenhou. As linhas esperadas estão escritas à mão («Hóquei», «e mais 3»), para o teste não concordar com uma constante errada.
- O `hint` é a última linha, a da saída: por omissão a das salas («Esc: voltar»), e no lobby a dele («Esc: sair da sala»). O `choices` diz quantas das primeiras linhas se podem escolher, e o `chosen` qual está escolhida. Com `choices` a 0, nenhuma fica escolhida, e o `choose` não faz nada. É assim que a lista de salas se compara com a escolha num sítio certo.
- **O `_draw_at` põe o painel no sítio com contas do próprio teste**, e não com o `draw_panel` nem com o `centred` do jogo: a esperada não pode usar o código que se testa para a posição, senão um erro de centragem dava razão a si próprio. O painel, esse, vem do `MenuPanel` do jogo, porque o que estes testes comparam é o conteúdo; o painel sozinho testa-se no `MenuPanelTest`. Os auxiliares do fim em rede e do menu por cima usam-no também.
- O `_drawn` desenha um ecrã numa imagem e devolve os bytes dos píxeis. É o do `FindRoomScreenTest`, agora para qualquer ecrã.
- O `_session` faz a sala de um PC com a rede de mentira de `net` ([`doubles.md`](doubles.md)). Cada teste com dois PCs faz duas, cada uma com a sua rede.
- O `_lobby` devolve o lobby de uma sala, ou falha o teste se não houver nenhum. Serve para o Pyright saber que o resultado não é `None`, sem um `assert`.
- O `MinigameNamesTest` confirma que cada `MinigameId` tem nome. Quando o M3 juntar a Pinta ao `core/state.py`, um anúncio dela sem nome rebentava a lista de quem procura; assim, falha um teste antes.

### O painel dos menus: `MenuPanelTest`

**Problema:** o painel é um ramo da árvore da interface (P9 p.16). Na lista de salas, só as salas se escolhem; a linha «e mais 3» e a da saída não. A linha escolhida tem de ser a única na cor da escolha, o marcador tem de ficar à esquerda dela e segui-la, e mudar a escolha não pode mexer em mais nada.

```python
class MenuPanelTest(unittest.TestCase):
    def test_only_the_first_lines_can_be_chosen_when_a_count_is_given(self) -> None:
        panel = MenuPanel("T", ("a", "b", "c"), choices=2)
        panel.choose(1)
        self.assertIs(panel.marker.parent, panel.lines[1])
        with self.assertRaises(ValueError):
            panel.choose(2)

    def test_with_no_line_to_choose_none_is_chosen(self) -> None:
        panel = MenuPanel("T", ("a", "b"), choices=0)
        panel.choose(0)  # nothing to choose: does nothing
        self.assertIsNone(panel.marker.parent)
        surface = pygame.Surface(SIZE)
        panel.node.draw(surface)
        self.assertEqual(_pixels(surface, CHOSEN_COLOUR).count(), 0)

    def test_the_chosen_line_alone_is_in_the_chosen_colour(self) -> None:
        panel = MenuPanel(None, ("a", "b"))
        panel.choose(1)
        surface = pygame.Surface(SIZE)
        panel.node.draw(surface)
        top = panel.lines[1].global_position[1]
        bottom = top + panel.lines[1].size[1]
        rects = _pixels(surface, CHOSEN_COLOUR).get_bounding_rects()
        self.assertTrue(rects)
        self.assertTrue(all(top <= rect.top and rect.bottom <= bottom for rect in rects))
        line = pygame.Rect(panel.lines[1].global_position, panel.lines[1].size)
        self.assertGreater(_pixels(surface.subsurface(line), CHOSEN_COLOUR).count(), 0)  # the line, not only its marker

    def test_the_marker_sits_left_of_the_chosen_line_and_follows_the_choice(self) -> None:
        panel = MenuPanel("T", ("a", "bbbbbbbb", "c"))
        panel.node.offset = (100, 50)  # wherever a screen puts the panel
        for index, line in enumerate(panel.lines):
            panel.choose(index)
            x, y = line.global_position
            self.assertEqual(panel.marker.global_position, (x - MARKER_GAP - panel.marker.size[0], y))

    def test_the_backdrop_leaves_room_for_the_marker_on_both_sides_of_the_widest_line(self) -> None:
        panel = MenuPanel("T", ("a", "bbbbbbbb", "c"))
        margin = panel.marker.size[0] + MARKER_GAP
        self.assertEqual(panel.node.size[0], panel.lines[1].size[0] + 2 * margin + 2 * PANEL_PADDING)

    def test_moving_the_choice_moves_nothing_else(self) -> None:
        panel = MenuPanel("T", ("a", "bbbbbbbb", "c"), choices=2)
        before = (panel.node.size, [line.offset for line in panel.lines])
        panel.choose(1)
        self.assertEqual((panel.node.size, [line.offset for line in panel.lines]), before)
```

- **Só as primeiras linhas se escolhem.** Com `choices=2`, a segunda linha escolhe-se, e o marcador passa a ser filho dela. A terceira não se escolhe: pedi-la dá `ValueError`, em vez de deixar o marcador numa linha que não devia ter ([`screens.md`](../party/screens.md)).
- **Sem linhas para escolher**, o `choose` não faz nada: o marcador fica sem pai, fora da árvore, e o painel desenhado não tem nenhum píxel da cor da escolha. É o caso da lista sem salas e do fim em rede depois do «sim».
- **Só a linha escolhida tem a cor da escolha.** O teste desenha o painel e pede os retângulos que juntam os píxeis dessa cor (`get_bounding_rects`). Todos têm de caber na faixa da linha escolhida, e tem de haver pelo menos um. O marcador também é dessa cor e fica na mesma faixa, por isso a última linha olha só para o retângulo da própria linha (`subsurface`), onde o marcador não entra: sem ela, uma linha que não mudasse de cor passava, com a cor só no marcador.
- **O marcador segue a escolha.** Com o painel posto num sítio qualquer, o marcador fica sempre à esquerda da linha escolhida, à mesma altura, para as três linhas. Não se lê só o pai: confirma-se a posição no ecrã, que a árvore calcula (P9 p.16).
- **O fundo deixa espaço ao marcador dos dois lados** da linha mais larga, mais a margem do painel. As linhas têm comprimentos diferentes de propósito, com a mais larga no meio.
- **Mudar a escolha não mexe no resto:** o tamanho do painel e o sítio de cada linha ficam iguais. Se mudassem, o texto saltava ao carregar nas setas. Antes da árvore, o mesmo teste comparava os tamanhos dos vários painéis prontos.

### Criar sala: `HostRoomScreenTest`

**Problema:** o ecrã do anfitrião tem de abrir a rede só enquanto está aberto, anunciar a cada frame que toca, aguentar a falta de rede e não prometer opções que não tem. E tem de esperar pelo convidado, aceitá-lo só se ele disser quem é, e passar ao lobby com a sala.

```python
class HostRoomScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sockets: list[FakeSocket] = []
        self.addresses: tuple[str, ...] = (LOCAL_IP,)
        self.net: FakeRoomNetwork = FakeRoomNetwork()
        self.session: RoomSession = _session(self.net)
        self.host: HostRoomScreen = HostRoomScreen(self._announcer, self.net.listen, self.session)
        self.guest_net: FakeRoomNetwork = FakeRoomNetwork()  # the other PC's

    def _announcer(self) -> RoomAnnouncer:
        self.sockets.append(FakeSocket())
        return RoomAnnouncer(MinigameId.HOCKEY, self.sockets[-1], self.addresses)

    def _guest_connects(self) -> RoomSession:
        """Another PC picks this room: its connection waits at the listener for the next accept."""
        guest = _session(self.guest_net, OTHER_FIRST_NUMBER)
        guest.join(LOCAL_IP)
        self.net.listeners[-1].arrived.append(self.guest_net.far_ends[-1])
        return guest
```

- O ecrã recebe o `_announcer`, que faz o anúncio verdadeiro sobre um `FakeSocket` ([`doubles.md`](doubles.md)) e guarda o socket em `self.sockets`. As placas são as de `self.addresses`, que um teste muda antes de entrar.
- Recebe também a espera pelo convidado (`self.net.listen`) e a sala deste PC (`self.session`), as duas sobre a rede de mentira `self.net`. O `guest_net` é a rede do outro PC.
- O `_guest_connects` faz de outro PC que escolheu esta sala: cria a sala dele, começa a ligar-se a este PC, e entrega a ponta deste lado à última espera aberta, para o próximo `accept` a apanhar. Devolve a sala do convidado, para o teste a fazer avançar.

**Problema:** a sala só pode escutar enquanto o ecrã está aberto, e só passa ao lobby com um convidado que disse quem é, sem o frame do `accept` lhe gastar o prazo.

```python
    def test_it_listens_for_the_guest_only_while_the_screen_is_on(self) -> None:
        self.host.enter()
        self.assertEqual([listener.closed for listener in self.net.listeners], [False])
        self.host.exit()
        self.assertEqual([listener.closed for listener in self.net.listeners], [True])

    def test_a_guest_that_says_who_it_is_opens_the_lobby(self) -> None:
        self.host.enter()
        guest = self._guest_connects()
        self.assertIsNone(self.host.update(TICK_NS))  # accepted
        guest.update(TICK_NS)  # connected: its Join goes out
        self.assertIs(self.host.update(TICK_NS), FlowEvent.JOINED)
        self.host.exit()  # the flow moves on to the lobby
        self.assertTrue(_lobby(self.session).joined)  # the room goes with it
        self.assertFalse(self.net.ports[0].closed)
        self.assertTrue(self.sockets[0].closed)  # a full room is no longer announced

    def test_the_frame_of_the_accept_does_not_count_for_the_guests_deadline(self) -> None:
        """Most of that frame went by before the connection was there (the lobby's contract)."""
        self.host.enter()
        guest = self._guest_connects()
        self.host.update(JOIN_TIMEOUT_NS)  # a frame as long as the whole deadline
        guest.update(TICK_NS)
        self.assertIs(self.host.update(TICK_NS), FlowEvent.JOINED)
```

- **A espera pelo convidado** segue o ecrã, como o anúncio: abre no `enter` e fecha no `exit`.
- **Um convidado que diz quem é abre o lobby.** No primeiro frame, o anfitrião aceita a ligação e não diz nada ao fluxo. O convidado liga-se e manda quem é. No frame seguinte, o anfitrião lê-o e devolve `JOINED`, e o fluxo passa ao lobby. O `exit` do ecrã não fecha a sala, porque os dois já se conhecem: o lobby continua com ela, e a porta UDP fica aberta. O anúncio fecha, porque uma sala cheia já não se anuncia.
- **O frame do `accept` não conta para o prazo do convidado.** O teste dá a esse frame um tempo igual ao prazo inteiro (`JOIN_TIMEOUT_NS`, 5 s). Se contasse, o convidado caía antes de ter tempo de dizer quem é. Quase todo esse frame passou antes de a ligação existir, por isso o primeiro `update` do lobby é só no frame seguinte.

**Problema:** um convidado calado, um que sai no frame em que entrou, ou um anfitrião que sai a meio da entrada não podem prender a sala nem deixar ligações abertas.

```python
    def test_a_guest_that_stays_silent_is_dropped_and_the_room_takes_another(self) -> None:
        self.host.enter()
        self._guest_connects()  # its Join never goes out
        self.host.update(TICK_NS)
        self.assertIsNone(self.host.update(JOIN_TIMEOUT_NS))
        self.assertIsNone(self.session.lobby)
        self.assertTrue(self.guest_net.far_ends[0].closed)
        self.assertTrue(self.net.ports[0].closed)
        self.assertEqual([listener.closed for listener in self.net.listeners], [True, False])
        guest = self._guest_connects()
        self.host.update(TICK_NS)
        guest.update(TICK_NS)
        self.assertIs(self.host.update(TICK_NS), FlowEvent.JOINED)

    def test_a_guest_gone_in_the_frame_it_joined_does_not_open_an_empty_lobby(self) -> None:
        self.host.enter()
        guest = self._guest_connects()
        self.host.update(TICK_NS)
        guest.update(TICK_NS)  # its Join goes out
        guest.leave()  # and it gives up before the welcome reaches it
        self.assertIsNone(self.host.update(TICK_NS))
        self.assertIsNone(self.session.lobby)
        self.assertEqual([listener.closed for listener in self.net.listeners], [True, False])

    def test_leaving_with_a_guest_half_way_in_drops_it(self) -> None:
        self.host.enter()
        self._guest_connects()
        self.host.update(TICK_NS)
        self.host.exit()
        self.assertIsNone(self.session.lobby)
        self.assertTrue(self.guest_net.far_ends[0].closed)
        self.assertTrue(self.net.ports[0].closed)
```

- **Um convidado calado cai, e a sala aceita outro.** A ligação chega, mas o convidado nunca diz quem é. Ao fim do prazo, a sala do anfitrião fecha a ligação e a porta UDP, e abre uma espera nova: a primeira fechou ao aceitar, porque cada sala tem um convidado só. Um segundo convidado entra normalmente.
- **Um convidado que sai no frame em que disse quem é não abre um lobby vazio.** O convidado manda quem é e sai logo, antes de receber a resposta. No mesmo frame, o anfitrião lê as duas coisas. Só conta como entrada se a sala ainda estiver aberta no fim do frame, por isso o fluxo não passa ao lobby, e a sala volta a esperar (ADR 0030). Sem esta regra, o anfitrião entrava num lobby que já tinha acabado.
- **Sair com um convidado a meio da entrada** fecha a ligação dele e a porta UDP: os dois ainda não se conheciam, por isso não há lobby para onde levar a sala.

**Problema:** sem a porta do lobby, ou sem a porta UDP, a sala não serve a ninguém, e o ecrã tem de o dizer em vez de a anunciar.

```python
    def test_a_second_room_on_the_same_pc_says_so_and_is_not_announced(self) -> None:
        self.net.port_taken = True
        surface = pygame.Surface(SIZE)
        self.host.enter()
        self.host.update(TICK_NS)
        self.host.draw(surface)
        self.assertEqual(pygame.image.tobytes(surface, "RGB"), _window_with(HOST_TITLE, ROOM_TAKEN))
        self.assertTrue(_fits(surface))
        self.assertTrue(self.sockets[0].closed)
        self.assertEqual(self.sockets[0].sent, [])
        self.assertIs(self.host.key_down(BACK_KEY), FlowEvent.BACK)

    def test_once_the_other_room_closes_this_pc_can_host_again(self) -> None:
        self.net.port_taken = True
        self.host.enter()
        self.host.exit()
        self.net.port_taken = False
        self.host.enter()
        self.assertEqual(_drawn(self.host), _window_with(HOST_TITLE, (HOCKEY, WAITING, f"Este PC: {LOCAL_IP}")))

    def test_with_no_udp_port_for_the_guest_it_says_there_is_no_network(self) -> None:
        self.host.enter()
        self._guest_connects()
        self.net.no_ports = True
        self.host.update(TICK_NS)
        self.assertIsNone(self.host.network)
        self.assertTrue(self.guest_net.far_ends[0].closed)
        self.assertEqual(_drawn(self.host), _window_with(HOST_TITLE, NO_NETWORK))
```

- **Uma segunda sala no mesmo PC:** a porta do lobby já está ocupada por outro jogo neste PC (`port_taken`). O ecrã diz «Este PC já tem uma sala.», o painel cabe, e o anúncio fecha sem ter mandado nada: ninguém conseguia entrar, por isso a sala não se anuncia. O Esc volta. A regra de um anfitrião por PC é do ADR 0029.
- **Quando a outra sala fecha, este PC volta a poder criar uma.** Ao entrar outra vez no ecrã, o aviso desaparece e o ecrã mostra o normal: o minijogo, a espera e o IP.
- **Sem porta UDP para dar ao convidado:** a ligação chegou, mas o sistema recusa a porta UDP (`no_ports`). Sem ela, o lobby não tinha o que dizer ao convidado. O ecrã fecha a ligação dele, fica sem rede e diz «Sem rede.».

**Problema:** a rede da sala só pode existir enquanto o ecrã está aberto: abre-se ao entrar e fecha-se ao sair, com o socket do anúncio fechado.

```python
    def test_the_network_is_open_only_while_the_screen_is_on(self) -> None:
        self.assertIsNone(self.host.network)
        self.host.enter()
        self.assertIsNotNone(self.host.network)
        self.host.exit()
        self.assertIsNone(self.host.network)
        self.assertTrue(self.sockets[0].closed)
```

- Antes do `enter` não há rede; depois há; depois do `exit` já não há, e o socket está fechado. É o ciclo de vida da P5 p.19 aplicado à rede.

**Problema:** sem placa de rede ao entrar, ou com a rede a falhar depois, o ecrã tem de desenhar, deixar voltar e não ficar com o socket aberto.

```python
    def test_with_no_network_it_still_draws_and_goes_back(self) -> None:
        host = HostRoomScreen(_no_network, self.net.listen, self.session)
        host.enter()
        self.assertIsNone(host.network)
        self.assertEqual(self.net.listeners, [])  # nobody could find the room, so nobody is waited for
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

- **Sem rede ao entrar**, o ecrã fica sem rede, corre um frame, desenha e deixa voltar com o Esc. Nada rebenta. Também não abre a espera pelo convidado: sem anúncio, ninguém encontrava a sala.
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
- **O conteúdo:** com nove salas, o ecrã mostra seis linhas «Hóquei · IP», pela ordem em que se ouviram, e a linha «e mais 3». Só as seis salas se escolhem (`choices=MAX_ROOMS_SHOWN`), e a primeira está escolhida.
- **O teste do tamanho** põe dezasseis salas, dez a mais do que o `MAX_ROOMS_SHOWN`, com os IPs mais largos. O painel cabe. Sem o limite, o painel saía da janela e o teste falhava (confirmado como no anfitrião).

**Problema:** o jogador escolhe uma sala com as setas e entra com o Enter. A escolha tem de ficar na sala certa quando a lista muda, e só as salas que se veem se escolhem.

```python
    def _hear(self, *ips: str) -> None:
        for ip in ips:
            self._announce(ip)
        self.find.update(TICK_NS)

    def _rooms(self, *last_numbers: int) -> list[str]:
        return [f"Hóquei · 10.0.0.{n}" for n in last_numbers]

    def test_with_no_room_nothing_looks_chosen_and_enter_and_the_arrows_do_nothing(self) -> None:
        surface = pygame.Surface(SIZE)
        self.find.draw(surface)
        self.assertEqual(_pixels(surface, CHOSEN_COLOUR).count(), 0)
        for key in (pygame.K_RETURN, pygame.K_DOWN, pygame.K_UP):
            self.assertIsNone(self.find.key_down(key))
        self.assertEqual(self.net.dialled, [])

    def test_the_first_room_heard_is_the_chosen_one(self) -> None:
        self._hear("10.0.0.1", "10.0.0.2")
        self.assertEqual(self._drawn(), _window_with(FIND_TITLE, self._rooms(1, 2), choices=2, chosen=0))

    def test_down_and_up_move_the_choice_and_go_round(self) -> None:
        self._hear("10.0.0.1", "10.0.0.2")
        for key, chosen in ((pygame.K_DOWN, 1), (pygame.K_DOWN, 0), (pygame.K_UP, 1), (pygame.K_UP, 0)):
            self.assertIsNone(self.find.key_down(key))
            self.assertEqual(self._drawn(), _window_with(FIND_TITLE, self._rooms(1, 2), choices=2, chosen=chosen))

    def test_enter_joins_the_chosen_room(self) -> None:
        self._hear("10.0.0.1", "10.0.0.2")
        self.find.key_down(pygame.K_DOWN)
        self.assertIs(self.find.key_down(pygame.K_RETURN), FlowEvent.JOIN)
        self.assertEqual(self.net.dialled, ["10.0.0.2"])
        self.assertIsNotNone(self.session.lobby)
```

- O `_hear` põe um anúncio por cada IP na caixa do socket e corre um frame, para a lista os ler. O `_rooms` escreve as linhas que a lista deve mostrar para esses IPs.
- **Sem salas**, nada parece escolhido, e o Enter e as setas não fazem nada: ninguém ligou para lado nenhum (`dialled` vazio).
- **A primeira sala ouvida é a escolhida.** O teste compara a janela inteira com a que tem duas salas escolhíveis e a primeira escolhida.
- **As setas mudam a escolha e dão a volta:** a seta para baixo na última sala volta à primeira, e a seta para cima na primeira vai à última. O `%` (resto da divisão) faz a volta no código ([`screens.md`](../party/screens.md)).
- **O Enter entra na sala escolhida:** devolve `JOIN`, liga para o IP dessa sala, e a sala deste PC já tem um lobby, a começar.

**Problema:** a lista muda sozinha, e a escolha tem de ficar na sua sala, nunca numa linha que não se vê, e um Enter sem porta UDP não pode deixar o jogo a meio de entrar.

```python
    def test_only_the_rooms_shown_can_be_chosen(self) -> None:
        self._hear(*(f"10.0.0.{n}" for n in range(1, MAX_ROOMS_SHOWN + 4)))
        self.find.key_down(pygame.K_UP)  # round from the first to the last one shown
        self.find.key_down(pygame.K_RETURN)
        self.assertEqual(self.net.dialled, [f"10.0.0.{MAX_ROOMS_SHOWN}"])

    def test_the_choice_stays_on_its_room_when_an_earlier_one_leaves_the_list(self) -> None:
        self._hear("10.0.0.1")
        self._announce("10.0.0.2")
        self._announce("10.0.0.3")
        self.find.update(ROOM_TIMEOUT_NS - TICK_NS)  # the first room is about to be dropped
        self.find.key_down(pygame.K_DOWN)
        self.find.key_down(pygame.K_DOWN)  # the third room
        self.find.update(TICK_NS)  # the first one leaves the list
        self.assertEqual(self._drawn(), _window_with(FIND_TITLE, self._rooms(2, 3), choices=2, chosen=1))
        self.find.key_down(pygame.K_RETURN)
        self.assertEqual(self.net.dialled, ["10.0.0.3"])

    def test_when_the_chosen_room_leaves_the_first_one_is_chosen(self) -> None:
        self._hear("10.0.0.1", "10.0.0.2", "10.0.0.3")
        self.find.key_down(pygame.K_DOWN)  # the second room
        self._announce("10.0.0.1")
        self._announce("10.0.0.3")  # the other two go on announcing
        self.find.update(ROOM_TIMEOUT_NS - TICK_NS)
        self.find.update(TICK_NS)  # the second room has been silent too long
        self.assertEqual(self._drawn(), _window_with(FIND_TITLE, self._rooms(1, 3), choices=2, chosen=0))

    def test_a_join_with_no_udp_port_says_there_is_no_network(self) -> None:
        self._hear("10.0.0.1")
        self.net.no_ports = True
        self.assertIsNone(self.find.key_down(pygame.K_RETURN))
        self.assertIsNone(self.find.network)
        self.assertTrue(self.sockets[0].closed)
        self.assertEqual(self._drawn(), _window_with(FIND_TITLE, NO_NETWORK))
```

- **Só as salas que se veem se escolhem.** Com nove salas, a seta para cima na primeira vai à sexta, a última que se vê, e não à nona, que está escondida no «e mais 3».
- **A escolha fica na sua sala quando uma de cima sai da lista.** A primeira sala está quase a sair (o prazo menos um tick); o jogador escolhe a terceira; a primeira sai. A escolha continua na terceira sala, que agora é a segunda linha, e o Enter liga para ela. Se a escolha fosse guardada como número de linha, passava a apontar para outra sala, e o jogador entrava na errada. Por isso o ecrã guarda o IP da sala escolhida.
- **Quando a sala escolhida sai, a escolha volta à primeira.** As outras duas continuam a anunciar-se; a escolhida cala-se e sai. A escolha não fica numa sala que já não existe.
- **Entrar sem porta UDP** diz «Sem rede.»: o sistema recusa a porta, o Enter não leva a lado nenhum, e a procura fecha.

### A entrar na sala: `JoiningScreenTest`

**Problema:** entre escolher a sala e o lobby, o convidado espera pela ligação e pela resposta do anfitrião. O ecrã tem de passar ao lobby quando ela chega, dizer quando não deu, e deixar desistir sem deixar a ligação aberta.

```python
class JoiningScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.net: FakeRoomNetwork = FakeRoomNetwork()
        self.session: RoomSession = _session(self.net)
        self.joining: JoiningScreen = JoiningScreen(self.session)

    def _pick_a_room(self) -> None:
        """What the list of rooms does on Enter, just before the flow moves here."""
        self.session.join(HOST_IP)
        self.joining.enter()

    def test_it_says_it_is_connecting_and_enter_does_nothing(self) -> None:
        self._pick_a_room()
        self.assertEqual(_drawn(self.joining), _window_with(JOIN_TITLE, (JOINING,)))
        self.assertIsNone(self.joining.key_down(pygame.K_RETURN))

    def test_the_hosts_welcome_opens_the_lobby(self) -> None:
        self._pick_a_room()
        self.assertIsNone(self.joining.update(TICK_NS))  # connected: the Join goes out
        self.net.far_ends[0].send(Welcome(MinigameId.HOCKEY, HOST_UDP_PORT))
        self.assertIs(self.joining.update(TICK_NS), FlowEvent.JOINED)
        self.joining.exit()  # the flow moves on to the lobby
        self.assertTrue(_lobby(self.session).joined)  # and the room goes with it
        self.assertFalse(self.net.ports[0].closed)
```

- O `_pick_a_room` faz o que a lista faz no Enter: começa a ligação ao anfitrião e o fluxo entra neste ecrã.
- **O ecrã diz «A ligar à sala…»**, e o Enter não faz nada: não há nada para escolher.
- **A resposta do anfitrião abre o lobby.** No primeiro frame, a ligação fica pronta e o convidado diz quem é. O teste faz de anfitrião: manda o `Welcome` pela outra ponta da ligação, com o minijogo e a porta UDP dele. No frame seguinte, o ecrã devolve `JOINED`. O `exit` não fecha a sala, porque os dois já se conhecem: o lobby continua com ela.

**Problema:** a entrada pode falhar de duas maneiras, a sala já não estar lá ou o anfitrião nunca responder, e o jogador tem de saber e de poder voltar.

```python
    def test_a_room_that_is_gone_says_so_and_esc_goes_back(self) -> None:
        self.net.refused = True
        self._pick_a_room()
        self.assertIsNone(self.joining.update(TICK_NS))
        surface = pygame.Surface(SIZE)
        self.joining.draw(surface)
        self.assertEqual(pygame.image.tobytes(surface, "RGB"), _window_with(JOIN_TITLE, JOIN_FAILED))
        self.assertTrue(_fits(surface))
        self.assertIs(self.joining.key_down(BACK_KEY), FlowEvent.BACK)

    def test_a_host_that_never_answers_fails_the_join(self) -> None:
        self._pick_a_room()
        self.joining.update(TICK_NS)  # connected, and the Join goes out
        self.assertIsNone(self.joining.update(JOIN_TIMEOUT_NS))
        self.assertEqual(_drawn(self.joining), _window_with(JOIN_TITLE, JOIN_FAILED))
```

- **Uma sala que já fechou:** ninguém atende a ligação (`refused`). O ecrã diz «Não deu para entrar.» e porquê, o painel cabe, e o Esc volta à lista.
- **Um anfitrião que nunca responde:** a ligação abre, mas o `Welcome` não chega. Ao fim do prazo, o ecrã diz o mesmo. Sem prazo, o convidado ficava preso neste ecrã.

**Problema:** quem desiste a meio da ligação não pode deixar uma ligação a fazer-se por trás.

```python
    def test_giving_up_ends_the_connection_under_way(self) -> None:
        self._pick_a_room()
        self.joining.update(TICK_NS)
        self.assertIs(self.joining.key_down(BACK_KEY), FlowEvent.BACK)
        self.joining.exit()
        self.assertIsNone(self.session.lobby)
        self.assertTrue(self.net.links[0].closed)
        self.assertTrue(self.net.ports[0].closed)
```

- **Desistir acaba a ligação a meio:** o Esc volta à lista, e o `exit` fecha a ligação e a porta UDP, porque os dois ainda não se conheciam.
- Os outros dois testes: voltar depois de uma entrada falhada também liberta a porta UDP; e uma nova tentativa, depois de uma falhada, volta a mostrar «A ligar à sala…», sem o aviso da tentativa anterior.

### O lobby: `LobbyScreenTest`

**Problema:** no lobby, cada jogador diz que sim com o Enter, e o outro tem de o ver. Com os dois, o anfitrião começa a partida nos dois PCs. O Esc sai da sala, e o outro lado tem de saber porquê.

```python
class LobbyScreenTest(unittest.TestCase):
    def setUp(self) -> None:
        """Two PCs in the same room, each on its lobby screen: `here` is the guest's, `there` the
        host's."""
        self.here_net: FakeRoomNetwork = FakeRoomNetwork()
        self.there_net: FakeRoomNetwork = FakeRoomNetwork()
        self.guest: RoomSession = _session(self.here_net, OTHER_FIRST_NUMBER)
        self.host: RoomSession = _session(self.there_net)
        self.guest.join(HOST_IP)
        self.host.host(self.here_net.far_ends[0])
        self.guest.update(TICK_NS)
        self.host.update(TICK_NS)
        self.guest.update(TICK_NS)
        self.here_matches: _Matches = _Matches()
        self.there_matches: _Matches = _Matches()
        self.here: LobbyScreen = LobbyScreen(self.guest, _room_screen(self.guest, self.here_matches))
        self.there: LobbyScreen = LobbyScreen(self.host, _room_screen(self.host, self.there_matches))
        self.here.enter()
        self.there.enter()

    def _lines(self, *lines: str) -> bytes:
        return _window_with(LOBBY_TITLE, lines, LOBBY_HINT)
```

- O `setUp` põe dois PCs na mesma sala, sem os ecrãs de antes: o convidado liga-se, o anfitrião recebe a outra ponta da ligação, e três `update` chegam para os dois se conhecerem (o convidado diz quem é, o anfitrião responde, o convidado lê). Depois, cada um tem o seu ecrã de lobby: `here` é o do convidado e `there` o do anfitrião.
- Cada lobby recebe o ecrã da partida em rede do seu PC, porque é o lobby que lhe pede para fazer a partida quando ela começa ([`screens.md`](../party/screens.md)). O `_room_screen` e o `_Matches` explicam-se no fim, nos ecrãs da partida em rede: as partidas que o `_Matches` faz não usam rede, e ficam guardadas para o teste ver o número e o lado de cada uma.
- O `_lines` é a janela que o lobby devia mostrar com aquelas linhas, com a dica dele por baixo («Esc: sair da sala»).

**Problema:** cada jogador tem de ver o seu «sim» e o do outro, os dois «sim» têm de começar a mesma partida nos dois PCs, e um Enter depois do início não pode contar.

```python
    def test_it_shows_the_minigame_and_that_nobody_said_yes_yet(self) -> None:
        for screen in (self.here, self.there):
            self.assertEqual(_drawn(screen), self._lines(HOCKEY, YOU_WAITING, OTHER_WAITING))

    def test_enter_is_this_players_yes_and_the_other_side_sees_it(self) -> None:
        self.assertIsNone(self.here.key_down(pygame.K_RETURN))
        self.assertEqual(_drawn(self.here), self._lines(HOCKEY, YOU_READY, OTHER_WAITING))
        self.assertIsNone(self.there.update(TICK_NS))
        self.assertEqual(_drawn(self.there), self._lines(HOCKEY, YOU_WAITING, OTHER_READY))

    def test_the_yes_and_leaving_each_sound_and_a_second_yes_does_not(self) -> None:
        audio = _listen(self)
        self.here.key_down(pygame.K_RETURN)
        self.here.key_down(pygame.K_RETURN)  # the yes is not taken back nor said again
        self.here.key_down(BACK_KEY)
        self.assertEqual(audio.played, [Sound.MENU_CONFIRM, Sound.MENU_BACK])

    def test_a_frame_with_nothing_new_draws_the_same(self) -> None:
        before = _drawn(self.here)
        self.here.update(TICK_NS)
        self.assertEqual(_drawn(self.here), before)

    def test_with_both_yeses_the_host_starts_the_match_and_both_go_to_it(self) -> None:
        self.here.key_down(pygame.K_RETURN)
        self.assertIsNone(self.there.update(TICK_NS))
        self.there.key_down(pygame.K_RETURN)  # the host's yes starts the match inside the lobby's `ready`
        self.assertIs(self.there.update(TICK_NS), FlowEvent.STARTED)
        self.assertIs(self.here.update(TICK_NS), FlowEvent.STARTED)  # the host's start came
        self.assertEqual([(match.number, match.hosting) for match in self.there_matches.made], [(FIRST_NUMBER, True)])
        self.assertEqual([(match.number, match.hosting) for match in self.here_matches.made], [(FIRST_NUMBER, False)])

    def test_after_the_start_another_enter_is_not_a_yes_to_the_rematch(self) -> None:
        """The lobby would take it for one (its contract): in the frame of the host's own yes,
        before the update moves the flow, the screen reads no more of its keys."""
        self.here.key_down(pygame.K_RETURN)
        self.there.update(TICK_NS)
        self.there.key_down(pygame.K_RETURN)  # starts the match
        self.assertIsNone(self.there.key_down(pygame.K_RETURN))  # a second press in the same frame
        self.assertIsNone(self.here.key_down(pygame.K_RETURN))  # the guest's: its yes is given, so the lobby sends nothing
        self.assertFalse(_lobby(self.host).local_ready)
        self.assertEqual(self.here_net.far_ends[0].sent.count(Ready()), 1)
        self.assertEqual(self.here_net.links[0].sent.count(Ready()), 1)
```

- **Ao entrar**, os dois ecrãs mostram o minijogo e que ninguém disse que sim ainda.
- **O Enter é o «sim» deste jogador**, e o outro lado vê-o no frame seguinte: o convidado vê «Tu: a postos», e o anfitrião vê «Outro jogador: a postos».
- **O «sim» e a saída soam uma vez cada**, e o segundo Enter fica calado. Explica-se nos sons da interface (#41), mais abaixo.
- **Um frame sem nada novo desenha o mesmo**, como na lista de salas.
- **Com os dois «sim», os dois PCs vão para a partida.** O sim do anfitrião começa a partida dentro do `ready` do lobby, sem mensagem a chegar. Por isso o ecrã não espera por um evento: no `update`, pergunta ao lobby se começou uma partida nova e devolve `STARTED` (ADR 0032). O convidado devolve-o quando lê o `Start` do anfitrião. Cada ecrã fez uma partida, com o número do anfitrião (`FIRST_NUMBER`), e o lado certo: o anfitrião corre-a (`hosting` verdadeiro), o convidado não.
- **Depois do início, outro Enter não é um «sim» à revanche.** O lobby aceitava-o como um «sim» à partida seguinte, porque é assim o contrato dele ([`lobby.md`](../party/net/lobby.md)). O perigo está no frame do sim do anfitrião: a partida já começou, mas o fluxo só muda de ecrã no `update`. Um segundo Enter do anfitrião nesse frame não conta, e é aí que a guarda do ecrã trabalha. O teste confirma que o anfitrião não ficou «a postos» outra vez e que cada lado mandou um só `Ready`. A linha do convidado passa com ou sem guarda: ele já disse que sim, e o lobby dele não manda mais nada. Fica para mostrar que o Enter do convidado também não faz mal.

**Problema:** cada jogador tem de poder sair da sala com o Esc, e o outro tem de saber se ele saiu ou se a ligação caiu.

```python
    def test_esc_leaves_the_room_and_the_other_side_is_told(self) -> None:
        self.assertIs(self.here.key_down(BACK_KEY), FlowEvent.BACK)
        self.assertIsNone(self.guest.lobby)
        self.assertTrue(self.here_net.ports[0].closed)
        self.there.update(TICK_NS)
        self.assertEqual(_drawn(self.there), self._lines(OTHER_LEFT))

    def test_a_connection_that_falls_is_said_and_esc_still_leaves(self) -> None:
        self.here_net.links[0].close()  # the guest's Wi-Fi fell: the stream ends with no Leave
        self.there.update(TICK_NS)
        self.assertEqual(_drawn(self.there), self._lines(CONNECTION_LOST))
        self.assertIsNone(self.there.key_down(pygame.K_RETURN))
        self.assertFalse(_lobby(self.host).local_ready)
        self.assertIs(self.there.key_down(BACK_KEY), FlowEvent.BACK)
        self.assertIsNone(self.host.lobby)
        self.assertTrue(self.there_net.ports[0].closed)

    def test_a_yes_to_a_room_that_ended_says_nothing(self) -> None:
        self.here.key_down(BACK_KEY)  # the guest leaves
        self.there.update(TICK_NS)
        audio = _listen(self)
        self.there.key_down(pygame.K_RETURN)  # the room is over: nobody to say yes to
        self.assertEqual(audio.played, [])

    def test_every_text_of_the_lobby_fits_the_window(self) -> None:
        surface = pygame.Surface(SIZE)
        self.here.draw(surface)
        self.assertTrue(_fits(surface))
        self.here.key_down(pygame.K_RETURN)
        self.there.update(TICK_NS)
        for screen in (self.here, self.there):
            screen.draw(surface)
            self.assertTrue(_fits(surface))
        self.there.key_down(pygame.K_RETURN)
        self.there.draw(surface)
        self.assertTrue(_fits(surface))
        self.there.key_down(BACK_KEY)
        self.here.update(TICK_NS)
        self.here.draw(surface)
        self.assertTrue(_fits(surface))

    def test_with_no_room_it_says_the_connection_fell(self) -> None:
        self.guest.leave()
        self.here.enter()
        self.assertEqual(_drawn(self.here), self._lines(CONNECTION_LOST))
```

- **O Esc sai da sala, e o outro lado sabe:** o convidado volta, sem sala e com a porta UDP fechada. O anfitrião, no frame seguinte, mostra «O outro jogador saiu.».
- **Uma ligação que cai:** o Wi-Fi do convidado foi abaixo, e a ligação acaba sem aviso de saída. O anfitrião mostra «A ligação caiu.», o Enter já não é um «sim», e o Esc continua a sair e a fechar a porta UDP. Sem ninguém do outro lado, um «sim» não serviria para nada.
- **Um «sim» a uma sala que acabou não soa:** o convidado saiu, e o Enter do anfitrião já não tem a quem dizer que sim. Explica-se nos sons da interface (#41), mais abaixo.
- **Todos os textos cabem:** o teste desenha cada texto do lobby, do início à saída do outro, e confirma que o painel cabe sempre na janela.
- **Sem sala**, o ecrã diz que a ligação caiu, em vez de rebentar. Não acontece no jogo, porque o fluxo só entra no lobby com uma sala, mas o ecrã não depende disso.

### Os ecrãs da partida em rede: os auxiliares

**Problema:** os ecrãs da partida em rede testam-se sem rede UDP, mas com dois PCs na mesma sala, para o início, a revanche e a saída passarem pelo lobby verdadeiro.

```python
class _StubMatch:
    """A room's match with no network: it notes each frame, and a test sets its state and whether
    the other PC fell silent."""

    def __init__(self, number: int, hosting: bool) -> None:
        self.number: int = number
        self.hosting: bool = hosting
        self.previous: HockeyState = INITIAL
        self.current: HockeyState = INITIAL
        self.alpha: float = 0.0
        self.peer_silent: bool = False
        self.frames: list[int] = []
        self.frame_states: list[HockeyState] = []  # the states of the last frame, for the sounds

    def advance(self, frame_ns: int) -> int:
        self.frames.append(frame_ns)
        return 0


class _Matches:
    """Makes a room's matches as the game does, the host's or the guest's, and keeps each one."""

    def __init__(self) -> None:
        self.made: list[_StubMatch] = []

    def __call__(self, session: RoomSession, number: int, keyboard: KeyboardController) -> _StubMatch:
        self.made.append(_StubMatch(number, session.hosting))
        return self.made[-1]
```

- O `_StubMatch` é uma partida de mentira com a forma do `RoomMatch` ([`screens.md`](../party/screens.md)): tem o `previous`, o `current`, o `alpha`, o `peer_silent`, o `frame_states` e o `advance`. O `frame_states` entrou com a #42, quando o contrato passou a pedi-lo; começa vazio, e o teste dos sons enche-o. Não herda de nada. O `Protocol` só pede a forma, e o Pyright confirma-a ([`bases.md`](../../bases.md#protocol-contrato-sem-herança)). O teste muda-lhe o estado (para a partida acabar) e o silêncio (para a ligação cair), e lê os frames que recebeu.
- O `INITIAL` é o estado do tick 0 do hóquei, calculado uma vez para o ficheiro todo.
- O `_Matches` faz o papel do `hockey_in_room` do jogo: recebe a sala, o número e o teclado, e faz uma partida. O `__call__` deixa chamar o objeto como uma função. Guarda cada partida em `made`, para o teste ver quantas houve, com que número e de que lado.
- O `_LifeKeyboard` é o teclado espião com mais uma lista: escreve quando larga as teclas (`let_go`) e quando lê as premidas (`hold_pressed`), para o teste ver a ordem.
- O `_room_screen` monta o `RoomMatchScreen` com o desenho verdadeiro, um teclado e as partidas do `_Matches`. Recebe também, se o teste quiser, os eventos de jogo (`events`) e a função que faz os HUD (`make_hud`). Sem `events`, o ecrã publica numa fila de teste que ninguém lê, para os testes que não olham para eventos não terem de a criar. O `_never_down` diz que nenhuma tecla está em baixo. O `_over_match` desenha, à mão, o fim que o ecrã devia mostrar: o último frame da partida e o painel abaixo do centro, preso dentro da janela, como no fim contra a IA.

**Problema:** os ecrãs da partida em rede precisam de duas salas já ligadas, de um teclado e de HUD que registam o que lhes chega, e de uma maneira de fazer os dois sins sem passar pelo ecrã do lobby.

```python
class _TwoPCsInARoom(unittest.TestCase):
    def setUp(self) -> None:
        self.guest_net: FakeRoomNetwork = FakeRoomNetwork()
        self.host_net: FakeRoomNetwork = FakeRoomNetwork()
        self.guest: RoomSession = _session(self.guest_net, OTHER_FIRST_NUMBER)
        self.host: RoomSession = _session(self.host_net)
        self.guest.join(HOST_IP)
        self.host.host(self.guest_net.far_ends[0])
        self.guest.update(TICK_NS)
        self.host.update(TICK_NS)
        self.guest.update(TICK_NS)
        self.guest_keyboard: _LifeKeyboard = _LifeKeyboard()
        self.host_matches: _Matches = _Matches()
        self.guest_matches: _Matches = _Matches()
        self.host_queue: EventQueue = EventQueue()
        self.guest_queue: EventQueue = EventQueue()
        self.guest_huds: _SpyHuds = _SpyHuds()
        self.host_room: RoomMatchScreen[HockeyState] = _room_screen(
            self.host, self.host_matches, events=self.host_queue.events
        )
        self.guest_room: RoomMatchScreen[HockeyState] = _room_screen(
            self.guest, self.guest_matches, self.guest_keyboard, self.guest_queue.events, self.guest_huds
        )

    def _both_say_yes(self) -> None:
        """The guest first, then the host, whose yes starts the match in both lobbies."""
        self.guest.ready()
        self.host.update(TICK_NS)
        self.host.ready()
        self.guest.update(TICK_NS)

    def _start(self) -> tuple[_StubMatch, _StubMatch]:
        self._both_say_yes()
        for room in (self.host_room, self.guest_room):
            room.follow_lobby()
            room.enter()
        return self.host_matches.made[-1], self.guest_matches.made[-1]
```

- O `setUp` junta as duas salas como o teste do lobby, e dá a cada PC o seu ecrã da partida. Cada PC tem a sua fila de eventos, como cada jogo tem o seu `GameEvents`. Os HUD do convidado são espiões (`_SpyHuds`), para o teste ver qual dos dois ouviu um golo. O `_both_say_yes` faz os dois sins direto nas salas, sem o ecrã do lobby. O `_start` faz o que o fluxo faz quando o lobby diz `STARTED`: o ecrã segue o lobby (`follow_lobby`, que faz a partida) e entra. Devolve as duas partidas.

### A partida em rede: `RoomMatchScreenTest`

**Problema:** o ecrã tem de fazer a partida que o lobby começou, uma vez, do lado certo, correr-lhe um frame de cada vez sem nunca parar, e acabar a sala quando o outro sai ou a rede se cala.

```python
    def test_it_makes_the_match_the_lobby_started_once_with_this_pcs_side(self) -> None:
        self.assertFalse(self.host_room.start_pending())
        self.assertFalse(self.host_room.follow_lobby())
        self._both_say_yes()
        self.assertTrue(self.host_room.start_pending())
        self.assertTrue(self.host_room.follow_lobby())
        self.assertFalse(self.host_room.start_pending())
        self.assertFalse(self.host_room.follow_lobby())
        self.assertTrue(self.guest_room.follow_lobby())
        self.assertEqual([(match.number, match.hosting) for match in self.host_matches.made], [(FIRST_NUMBER, True)])
        self.assertEqual([(match.number, match.hosting) for match in self.guest_matches.made], [(FIRST_NUMBER, False)])

    def test_there_is_no_match_before_the_lobby_starts_one(self) -> None:
        with self.assertRaises(RuntimeError):
            self.host_room.update(TICK_NS)

    def test_esc_goes_back_and_the_other_keys_go_to_the_keyboard(self) -> None:
        self._start()
        self.assertIs(self.guest_room.key_down(BACK_KEY), FlowEvent.BACK)
        self.assertIsNone(self.guest_room.key_down(pygame.K_d))
        self.assertEqual(self.guest_keyboard.pressed, [pygame.K_d])

    def test_only_esc_makes_an_interface_sound(self) -> None:
        self._start()
        audio = _listen(self)
        self.guest_room.key_down(pygame.K_d)
        self.guest_room.key_down(BACK_KEY)
        self.assertEqual(audio.played, [Sound.MENU_BACK])

    def test_leaving_lets_go_of_the_keys_and_coming_back_takes_those_held_down(self) -> None:
        self._start()
        self.guest_room.exit()
        self.guest_room.enter()
        self.assertEqual(self.guest_keyboard.calls, ["hold_pressed", "let_go", "hold_pressed"])

    def test_each_frame_runs_the_match_which_never_stops(self) -> None:
        host_match, _ = self._start()
        self.assertIsNone(self.host_room.update(TICK_NS))
        self.host_room.exit()  # to the menu over it: nothing stops
        self.host_room.update(TICK_NS)
        self.assertEqual(host_match.frames, [TICK_NS, TICK_NS])

    def test_silence_ends_the_room_as_a_fall_on_both_pcs(self) -> None:
        host_match, _ = self._start()
        host_match.peer_silent = True
        self.assertIs(self.host_room.update(TICK_NS), FlowEvent.ROOM_ENDED)
        self.assertIs(self.host.ended, LobbyEvent.CONNECTION_LOST)
        self.assertIs(self.guest_room.update(TICK_NS), FlowEvent.ROOM_ENDED)
        self.assertIs(self.guest.ended, LobbyEvent.CONNECTION_LOST)  # not that the host's player left
```

- **Uma partida por início.** Antes dos sins, não há início pendente. Depois, há um, e o `follow_lobby` faz a partida e diz que fez. Uma segunda chamada não faz outra: o ecrã guarda o número da partida que fez e compara-o com o do lobby. O resto do teste confirma o número do anfitrião nos dois PCs e o lado de cada um.
- **Sem pausa.** O `exit` do ecrã (o fluxo vai para o menu por cima) não para nada: o frame seguinte ainda chega à partida. Contra a IA, o `exit` para o relógio; aqui não, e é por isso que o ecrã não é uma subclasse do da partida contra a IA (ADR 0032).
- **O silêncio é queda nos dois PCs.** Quando a partida diz que o outro se calou, o ecrã chama o `lose` da sala e devolve `ROOM_ENDED`. O `lose` fecha a ligação sem `Leave`, e por isso o outro PC também vê «A ligação caiu.», e não «O outro jogador saiu.».
- Os outros testes da classe: sem partida, o `update` rebenta com `RuntimeError` (um erro do programa, não do jogador); o Esc devolve `BACK` e as outras teclas vão para o teclado; o `exit` larga as teclas e o `enter` lê as premidas; o outro sair devolve `ROOM_ENDED` com `OTHER_LEFT`; a revanche faz uma partida nova com o número seguinte nos dois PCs; e um início numa sala que acabou antes de o ecrã fazer a partida não se segue (`lobby.closed`).
- **O «TU» do lado de cada PC.** O teste do HUD desenha os dois ecrãs com o mesmo estado e compara cada um com o desenho do hóquei mais um `Hud(HOST_SEAT)` no anfitrião e um `Hud(GUEST_SEAT)` no convidado. Assim prova que o anfitrião fica com o lugar 0 e o convidado com o 1. Antes, o teste só via que os dois desenhos eram diferentes, e passava com os lados trocados.

**Problema:** em rede, o fim e o golo também são eventos de jogo (#15). O fim tem de sair uma vez por partida, também na revanche, e o golo tem de chegar ao HUD do lado deste PC só com a partida no ecrã.

```python
    def test_the_end_of_the_match_ends_the_screen(self) -> None:
        _, guest_match = self._start()
        guest_match.current = replace(INITIAL, outcome=Outcome.SEAT_0_WON)
        self.assertIsNone(self.guest_room.update(TICK_NS))  # the screen says nothing: the end goes out as an event
        self.guest_room.update(TICK_NS)  # the host keeps sending the last state
        self.assertEqual(_types(self.guest_queue), [MATCH_OVER])  # once

    def test_a_rematch_is_watched_from_its_own_first_state(self) -> None:
        _, guest_match = self._start()
        guest_match.current = replace(INITIAL, outcome=Outcome.SEAT_0_WON)
        self.guest_room.update(TICK_NS)
        self._both_say_yes()
        self.assertIs(self.guest_room.update(TICK_NS), FlowEvent.STARTED)
        self.guest_matches.made[-1].current = replace(INITIAL, outcome=Outcome.SEAT_1_WON)
        self.guest_room.update(TICK_NS)
        self.assertEqual(_types(self.guest_queue), [MATCH_OVER, MATCH_OVER])

    def test_a_goal_reaches_the_hud_of_this_pcs_side_while_the_match_is_on_screen(self) -> None:
        self._start()
        self.guest_queue.events.publish(_goal(GUEST_SEAT))
        self.guest_queue.deliver()
        self.guest_room.exit()  # to the menu over it: the match goes on, and its HUD stops hearing
        self.guest_queue.events.publish(_goal(HOST_SEAT))
        self.guest_queue.deliver()
        self.assertEqual(self.guest_huds.heard(), {HOST_SEAT: 0, GUEST_SEAT: 1})

    def test_on_the_host_a_goal_reaches_the_hud_of_the_hosts_side(self) -> None:
        huds = _SpyHuds()
        room = _room_screen(self.host, _Matches(), events=self.host_queue.events, make_hud=huds)
        self._both_say_yes()
        room.follow_lobby()
        room.enter()
        self.host_queue.events.publish(_goal(GUEST_SEAT))
        self.host_queue.deliver()
        self.assertEqual(huds.heard(), {HOST_SEAT: 1, GUEST_SEAT: 0})

    def test_a_room_that_falls_publishes_nothing_of_its_last_frame(self) -> None:
        """Silence is looked at before what changed: no goal nor end of a match that will not show."""
        host_match, _ = self._start()
        host_match.current = replace(INITIAL, score=(1, 0), outcome=Outcome.SEAT_0_WON)
        host_match.peer_silent = True
        self.assertIs(self.host_room.update(TICK_NS), FlowEvent.ROOM_ENDED)
        self.assertEqual(_types(self.host_queue), [])
```

- **O fim, no convidado.** O teste põe na partida de mentira um estado «a esquerda ganhou», como se tivesse chegado do anfitrião. O ecrã não diz nada ao fluxo e publica um `MATCH_OVER`. O segundo frame repete o estado, como o anfitrião, que continua a mandar o último, e não sai outro fim. Testa-se o convidado porque é o caso novo: o produtor olha para os estados que chegam pela rede, e não para uma simulação.
- **A revanche.** A primeira partida acaba, os dois dizem que sim, o ecrã segue o lobby e faz a partida nova (`STARTED`). Quando esta acaba, sai o segundo fim. Sem o `start` no `follow_lobby`, o produtor comparava com o fim da primeira e o segundo fim nunca saía.
- **O golo e o HUD.** Os dois HUD do convidado são espiões. Com a partida no ecrã, o golo chega ao HUD do lado do convidado (`GUEST_SEAT`), e não ao outro. Depois do `exit` (o menu por cima), o golo seguinte não chega a nenhum. O resultado `{HOST_SEAT: 0, GUEST_SEAT: 1}` prova as duas coisas: o HUD certo e a vida do handler (P7 p.25).
- **O golo no anfitrião.** O mesmo, do outro lado: um ecrã do anfitrião com HUD espiões ouve um golo, e é o HUD do lado do anfitrião (`HOST_SEAT`) que o recebe. O teste monta o seu próprio ecrã, porque o do `setUp` não tem espiões no anfitrião. Sem ele, um ecrã que desse sempre o golo ao HUD do convidado passava, porque o teste anterior só olha para o convidado.
- **Uma sala que cai não avisa nada.** No mesmo frame, o estado do anfitrião traz um golo e um fim, e o outro PC cala-se. O ecrã devolve `ROOM_ENDED` e a fila fica vazia: nem golo, nem fim. O ecrã vê o silêncio antes de comparar estados: o fluxo volta ao lobby, que diz «A ligação caiu.», e um golo ou um fim dessa partida já não se mostram em lado nenhum ([`screens.md`](../party/screens.md)). Com a ordem trocada, a fila tinha os dois avisos e o teste falhava.

**Problema:** cada PC sorteia o primeiro número de partida quando o jogo arranca, por isso duas salas seguidas podem começar uma partida com o mesmo número. O ecrã tem de ver a partida da sala nova como nova.

```python
    def test_a_match_in_another_room_with_the_same_number_is_a_new_one(self) -> None:
        self._start()  # the match numbered FIRST_NUMBER, in the host's room
        self.guest.leave()
        other_host = _session(FakeRoomNetwork())  # its first number is FIRST_NUMBER too
        self.guest.join(HOST_IP)
        other_host.host(self.guest_net.far_ends[-1])
        self.guest.update(TICK_NS)
        other_host.update(TICK_NS)
        self.guest.update(TICK_NS)
        self.guest.ready()
        other_host.update(TICK_NS)
        other_host.ready()
        self.assertIs(self.guest_room.update(TICK_NS), FlowEvent.STARTED)
        self.assertEqual([match.number for match in self.guest_matches.made], [FIRST_NUMBER, FIRST_NUMBER])
```

- O convidado joga a partida `FIRST_NUMBER` na primeira sala, sai e entra na sala de um terceiro PC, cujo primeiro número também é `FIRST_NUMBER`. O `far_ends[-1]` é a ponta da ligação nova, a última que o convidado abriu.
- Com os dois sins, o ecrã do convidado tem de devolver `STARTED` e fazer a segunda partida, com o mesmo número. Antes da correção, devolvia `None`: o ecrã comparava só o número, via o mesmo e achava que já tinha a partida. O convidado ficava no lobby, o anfitrião jogava sozinho, e 3 s depois os dois liam «A ligação caiu.». Agora o ecrã guarda também o lobby da partida, e um número só conta como já tido no mesmo lobby ([`screens.md`](../party/screens.md)).
- O teste falhou antes da correção e passa depois. A revisão independente encontrou o caso com três PCs; com dois, acontece quando o anfitrião reinicia o jogo e volta a sortear o mesmo número.

**Problema:** em rede, os sons também têm de seguir cada partida e ouvir os estados de cada frame, e com o menu da sala aberto a partida continua, por isso os sons também (#42).

```python
    def test_the_sounds_follow_each_match_and_hear_every_state_of_each_frame_menu_or_not(self) -> None:
        sounds: RecordingSounds[HockeyState] = RecordingSounds()
        room = RoomMatchScreen(
            self.guest, KeyboardController(), self.guest_matches, HockeyRenderer(), EventQueue().events,
            _never_down, Hud, sounds,
        )
        self._both_say_yes()
        room.follow_lobby()
        room.enter()
        self.assertEqual(sounds.started, [INITIAL])
        match = self.guest_matches.made[-1]
        match.frame_states = [replace(INITIAL, tick=1), replace(INITIAL, tick=2)]
        room.update(TICK_NS)
        room.exit()  # to the menu over it: the match goes on, and so do its sounds
        match.frame_states = [replace(INITIAL, tick=3)]
        room.update(TICK_NS)
        self.assertEqual([[state.tick for state in states] for states in sounds.heard], [[1, 2], [3]])
```

- O ecrã do convidado recebe o `RecordingSounds`. Os dois dizem que sim, e o `follow_lobby` faz a partida: os sons recebem o estado inicial.
- O teste põe na partida de mentira os estados de um frame (`frame_states`) e corre o `update`: os sons recebem os dois.
- Depois, o `exit` que o fluxo faz ao abrir o menu. O `update` do menu é o mesmo, e os sons continuam a ouvir: o tick 3 chega.
- O teste escreve os estados à mão, porque o que se testa é o ecrã, e não a partida em rede, que tem os seus testes ([`test_remote_match.md`](test_remote_match.md)).

### O menu por cima: `RoomMenuScreenTest`

**Problema:** o menu da partida em rede tem de ter «Continuar» primeiro, sair da sala avisando o outro, e deixar a partida correr por baixo até ao fim.

```python
    def test_continue_comes_first_and_esc_goes_back_to_the_match(self) -> None:
        self.assertEqual([item.label for item in self.menu.items], ["Continuar", LEAVE_ROOM])
        self.assertIs(self.menu.key_down(BACK_KEY), FlowEvent.BACK)
        self.assertIs(self.menu.key_down(pygame.K_RETURN), FlowEvent.RESUME)

    def test_the_match_goes_on_under_it_to_its_end(self) -> None:
        self.assertIsNone(self.menu.update(TICK_NS))
        self.assertEqual(self.host_match.frames, [TICK_NS])
        self.host_match.current = replace(INITIAL, outcome=Outcome.SEAT_1_WON)
        self.assertIsNone(self.menu.update(TICK_NS))  # the end goes out as an event: the flow hears it
        self.assertEqual(_types(self.host_queue), [MATCH_OVER])
```

- «Continuar» vem primeiro, e um Enter sem pensar volta ao jogo, como na pausa. O Esc também volta.
- O `update` do menu corre a partida de baixo: o frame chega a ela. Quando a partida acaba com o menu aberto, o menu não diz nada, e o ecrã da partida, por baixo, publica o fim. No jogo, o handler da `app.py` ouve-o e o fluxo vai do menu para o fim, pela regra `(ROOM_MENU, MATCH_ENDED)` ([`flow.md`](../party/core/flow.md)).
- «Sair da sala» devolve `LEAVE`, sai da sala, e o ecrã do outro PC devolve `ROOM_ENDED` com `OTHER_LEFT`.
- O desenho: a partida tal como está, sem escurecer, e o painel com o título «A PARTIDA CONTINUA». Contra a IA, a pausa escurece o jogo parado; aqui, escurecer escondia uma partida que continua, e o título diz porquê o jogo se mexe.

### O fim em rede: `RoomMatchOverScreenTest`

**Problema:** o fim em rede tem de ignorar as teclas um momento, oferecer a revanche primeiro, dizer se o outro já disse que sim, esperar pelo sim do outro sem deixar um segundo Enter sair da sala, e começar a revanche nos dois PCs.

```python
    def test_the_yes_waits_for_the_other_player_with_only_esc_to_leave(self) -> None:
        self.guest_end.update(END_INPUT_DELAY_NS)
        self.assertIs(self.guest_end.key_down(pygame.K_RETURN), FlowEvent.REMATCH)
        self.assertTrue(_lobby(self.guest).local_ready)
        self.assertIsNone(self.guest_end.key_down(pygame.K_DOWN))
        self.assertIsNone(self.guest_end.key_down(pygame.K_RETURN))  # a second Enter does not leave the room
        self.assertIsNotNone(self.guest.lobby)
        lines = (YOU_READY, OTHER_WAITING, LOBBY_HINT)
        self.assertEqual(_drawn(self.guest_end), _over_match(self.guest_room, lines))
        self.assertIs(self.guest_end.key_down(BACK_KEY), FlowEvent.BACK)
        self.assertIsNone(self.guest.lobby)

    def test_with_both_yeses_the_rematch_starts_on_both_and_a_second_enter_is_no_yes(self) -> None:
        self.guest_end.update(END_INPUT_DELAY_NS)
        self.guest_end.key_down(pygame.K_RETURN)
        self.host_end.update(END_INPUT_DELAY_NS)
        self.assertIs(self.host_end.key_down(pygame.K_RETURN), FlowEvent.REMATCH)  # starts it inside `ready`
        self.assertIsNone(self.host_end.key_down(pygame.K_RETURN))  # same frame: it would be a yes to the next
        self.assertFalse(_lobby(self.host).local_ready)
        self.assertIs(self.host_end.update(TICK_NS), FlowEvent.STARTED)
        self.assertIs(self.guest_end.update(TICK_NS), FlowEvent.STARTED)
        self.assertEqual([match.number for match in self.host_matches.made], [FIRST_NUMBER, FIRST_NUMBER + 1])
        self.assertEqual([match.number for match in self.guest_matches.made], [FIRST_NUMBER, FIRST_NUMBER + 1])
```

- **O sim espera, só com o Esc.** Depois de «Revanche», o convidado está «a postos» no lobby. As setas e outro Enter já não fazem nada: sem isto, o Enter seguinte podia cair em «Sair da sala». O painel passa a dizer «Tu: a postos», «Outro jogador: a decidir» e a dica do Esc, como o lobby. O Esc sai da sala.
- **Com os dois sins, a revanche começa nos dois.** O sim do anfitrião começa a partida dentro do `ready`, e um segundo Enter no mesmo frame não conta, pela mesma razão do lobby. No `update` seguinte, os dois ecrãs devolvem `STARTED`, e cada PC fez uma partida nova com o número seguinte.
- Os outros testes da classe: no primeiro meio segundo, as teclas não contam (nem o Esc) e só se vê o resultado; depois, «Revanche» vem primeiro, e a linha de baixo diz se o outro já disse que sim, antes de este o dizer; «Sair da sala» avisa o outro PC; a partida continua por baixo (o anfitrião continua a mandar o estado final); cada visita ao fim volta a ignorar as teclas e põe a escolha na revanche; as linhas cabem na janela sem tapar o resultado; e o mesmo ecrã, já desenhado, volta a fazer o painel quando chega um sim (o anfitrião passa a ver «Outro jogador: a postos», e o convidado «Tu: a postos»). Este último prova a cache do painel: os outros testes desenhavam só depois da mudança, num ecrã que ainda não tinha painel.

### Os sons da interface (#41)

**Problema:** cada tecla que muda alguma coisa num menu tem de soar, e só essas. Um som numa tecla que não faz nada diz ao jogador que aconteceu alguma coisa, e é mentira. Os testes têm de ouvir os sons sem placa de som.

```python
def _listen(test: unittest.TestCase) -> RecordingAudio:
    """Give the game's locator a provider that writes down the sounds, until the test ends."""
    audio = RecordingAudio()
    services.provide_audio(audio)
    test.addCleanup(services.provide_audio, None)  # the null service back, for the tests after
    return audio
```

- **`_listen`** troca o som do jogo por um que só aponta. O `RecordingAudio` ([`doubles.md`](doubles.md)) cumpre a mesma interface `Audio` e guarda numa lista o que lhe pediram. É o Service Locator (P4 pp.36–37) a servir os testes: os ecrãs pedem ao `services` e não sabem quem responde.
- O `addCleanup` volta a pôr o serviço nulo no fim do teste, mesmo que falhe. Sem isso, o teste seguinte ouvia os sons deste.

**Problema:** o menu só pode tocar nas teclas que mudam alguma coisa, e uma tecla que não faz nada, como o X, tem de ficar calada.

```python
    def test_moving_confirming_and_going_back_each_sound_and_other_keys_do_not(self) -> None:
        audio = _listen(self)
        for key in (pygame.K_DOWN, pygame.K_w, pygame.K_x, pygame.K_RETURN, BACK_KEY):
            self.menu.key_down(key)
        self.assertEqual(audio.played, [Sound.MENU_MOVE, Sound.MENU_MOVE, Sound.MENU_CONFIRM, Sound.MENU_BACK])
```

- Cinco teclas, quatro sons: a seta e o W mexem a escolha, o X não faz nada e não soa, o Enter confirma, o Esc volta. A lista compara-se inteira, por isso um som a mais ou fora de ordem também falha.

**Problema:** no lobby, o «sim» e a saída da sala soam uma vez cada, e um segundo Enter, que já não muda nada, tem de ficar calado.

```python
    def test_the_yes_and_leaving_each_sound_and_a_second_yes_does_not(self) -> None:
        audio = _listen(self)
        self.here.key_down(pygame.K_RETURN)
        self.here.key_down(pygame.K_RETURN)  # the yes is not taken back nor said again
        self.here.key_down(BACK_KEY)
        self.assertEqual(audio.played, [Sound.MENU_CONFIRM, Sound.MENU_BACK])
```

- **O segundo sim não soa.** No lobby, o segundo Enter não muda nada, porque o sim já foi dado. O ecrã só toca o `MENU_CONFIRM` se o jogador ainda não estava a postos.
- **O sim a uma sala que acabou também não soa** (`test_a_yes_to_a_room_that_ended_says_nothing`): o convidado sai, e o Enter do anfitrião já não tem a quem dizer que sim.
- Os outros testes seguem a mesma regra, ecrã a ecrã:
  - Num menu de uma só opção, as setas não mexem nada e não soam.
  - No menu principal, o Esc soa como a escolha a mexer (`MENU_MOVE`), porque só leva a escolha para Sair; com Sair já escolhido, não mexe nada e fica calado.
  - No jogo, as teclas dos jogadores não fazem som de interface; o Esc faz o `MENU_BACK`.
  - No fim, o Enter do primeiro meio segundo é ignorado e não soa; depois soa.
  - Na procura de salas sem salas, só o Esc soa; com uma sala, o Enter também, mas as setas não, porque a escolha fica onde estava; com duas, as setas soam.
  - Na partida em rede, só o Esc.
  - No fim em rede, depois do sim só o Esc soa, porque só ele faz alguma coisa.
- Os casos calados das setas com uma só opção, do segundo Esc no menu principal e do sim a uma sala acabada vieram da revisão: escrevemos primeiro os testes, que falharam com o código de então, e só depois a correção.

### O fundo dos menus: `MenuBackgroundTest` (#49)

**Problema:** os menus fora da partida desenham-se por cima de uma imagem de fundo, quando o serviço de imagens a tem (ADR 0060). Há duas famílias de ecrãs que desenham o fundo, cada uma à sua maneira: os menus, no `_draw_under`, e os painéis sem menu, no `draw`. É preciso provar que as duas usam a imagem, e que sem ela voltam à cor lisa.

```python
class _Notice(PanelScreen):
    """The smallest panel screen: one line."""

    def _text(self) -> Sequence[str]:
        return ("Uma linha",)
```

- **O painel mais pequeno possível:** o `PanelScreen` é abstrato, e cada painel a sério (as salas, a entrada na sala, o lobby) precisa de uma rede ou de uma sessão para existir. O `_Notice` cumpre o único método que falta, o `_text`, e fica um painel com uma linha, sem rede nenhuma ([bases: Herança e classes abstratas](../../bases.md#herança-e-classes-abstratas)).

**Problema:** para ler o fundo de um ecrã basta um píxel do canto, e por isso é preciso um auxiliar que o desenhe e devolva a cor desse canto.

```python
class MenuBackgroundTest(unittest.TestCase):
    """What the menus outside a match go over (ADR 0060): a menu and a panel screen, which draw
    their backgrounds each in its own way."""

    def _corner(self, screen: Screen) -> tuple[int, ...]:
        surface = pygame.Surface(SIZE)
        screen.enter()
        screen.draw(surface)
        return tuple(surface.get_at((0, 0)))[:3]
```

- **O `_corner` desenha o ecrã e lê o píxel do canto de cima à esquerda.** O painel fica ao centro, por isso o canto mostra só o fundo.

**Problema:** os menus têm de se desenhar por cima da imagem de fundo quando o serviço de imagens a tem, e por cima da cor lisa quando não tem.

```python
    def test_the_menus_go_over_the_picture_when_the_images_service_has_one(self) -> None:
        services.provide_images(StubImages(SIZE))
        self.addCleanup(services.provide_images, None)  # the null service back, for the tests after
        for screen in (MainMenuScreen(), _Notice("Aviso")):
            with self.subTest(screen=type(screen).__name__):
                self.assertEqual(self._corner(screen), STUB_BACKGROUND)

    def test_with_no_picture_they_go_over_the_plain_colour(self) -> None:
        for screen in (MainMenuScreen(), _Notice("Aviso")):
            with self.subTest(screen=type(screen).__name__):
                self.assertEqual(self._corner(screen), MENU_BACKGROUND)
```

- **Com imagens**, o canto tem a cor do fundo de mentira (`STUB_BACKGROUND`, roxo escuro, [`doubles.md`](doubles.md#as-imagens-de-mentira-stubimages)), nos dois ecrãs. É uma cor que o jogo não usa, por isso só pode ter vindo da imagem.
- **Sem imagens** (o serviço nulo, que os testes têm por defeito), o canto tem a cor lisa `MENU_BACKGROUND`, como antes da #49.
- **Um ecrã de cada família:** o menu principal representa os menus, e o `_Notice` os painéis. Os dois chamam a mesma função, `draw_menu_background` ([`screens.md`](../party/screens.md)), mas de sítios diferentes, e o teste cobre os dois sítios.
- **Os ecrãs por cima de uma partida** (a pausa, o fim, o menu da sala) não entram aqui: desenham por baixo a partida, e não o fundo, e os seus testes continuam a provar isso.
- O `addCleanup` devolve o serviço nulo no fim, passe ou falhe, para os testes seguintes desenharem com a cor lisa.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| State: a mesma tecla, coisas diferentes em cada ecrã | P4 pp.20–22 | o Esc no menu, no menu principal, no jogo, na pausa e no fim |
| Ciclo de vida: enter e exit | P5 p.19 | a escolha volta à primeira opção; o jogo para e retoma; o fim espera de novo; a sala abre e fecha a rede |
| O DFA só se lembra do estado | P5 p.7 | a partida continua no ecrã do jogo depois do `exit` |
| Ação de entrada: o que muda entre visitas lê-se no `enter` | P5 p.19 | `ChangingMenuScreenTest`: as opções do minijogo escolhido |
| Command: as teclas viram comandos | P4 pp.3–7 | o D chega ao taco pelo teclado; o Esc não |
| Cliente e servidor TCP: o servidor espera e aceita, o cliente liga-se | P8 pp.14–17 | `HostRoomScreenTest` aceita o convidado; `JoiningScreenTest` liga-se e espera a resposta |
| Ciclo de vida: o exit corre em qualquer saída | P5 p.19 | a espera pelo convidado fecha no `exit`; a ligação a meio fecha ao desistir |
| Cliente e servidor: o anfitrião decide, o convidado propõe e desenha | P8 Expanded p.30 | `RoomMatchScreenTest`: cada PC faz a partida do seu lado, com o número do anfitrião nos dois |
| Um timeout é uma decisão de política | P8 Expanded p.43 | o silêncio do outro PC acaba a sala como uma queda nos dois (`peer_silent`, `lose`) |
| O DFA só se lembra do estado | P5 p.7 | a partida em rede vive no `RoomMatchScreen`; o `RoomMenuScreenTest` e o `RoomMatchOverScreenTest` veem-na correr por baixo |
| Ciclo de vida: enter e exit | P5 p.19 | em rede, o `exit` larga as teclas e o `enter` lê as premidas, mas nenhum para a partida |
| Produtor de eventos; o evento sai uma vez | P7 pp.3 e 11 | o fim sai uma vez como `MATCH_OVER`, contra a IA, em rede e com o menu aberto, e outra vez na revanche |
| Vida de um listener | P7 p.25 | o HUD ouve os golos do `enter` ao `exit`, e voltar da pausa não o inscreve duas vezes |
| Testar eventos: fila injetada, handler focado | P7 p.28 | a `EventQueue` e os HUD espiões |
| Scene graph | P9 p.16 | `MenuPanelTest`: o marcador é filho da linha escolhida e fica à esquerda dela, onde quer que o painel esteja |
| Service Locator: trocar o provider sem os clientes saberem | P4 pp.36–37 | `_listen` dá aos ecrãs o `RecordingAudio`, e os sons da interface ficam numa lista |
| Game Loop: vários ticks num frame, ou nenhum | P4 p.24 | os sons dos dois ecrãs da partida recebem os estados de cada frame, `[1, 2, 3]` e `[]` |
| Service Locator: o serviço nulo e um provider | P4 pp.36–37 | `MenuBackgroundTest`: com o `StubImages`, o fundo é a imagem; com o nulo, a cor lisa |
| Surface e blit | PyGame 101 p.5 | o fundo dos menus é uma imagem copiada para o canto da janela |
| NDFA: o conjunto de estados ativos | P5 pp.11–13 | `MainMenuCodesTest`: «cocoral» desbloqueia o coral, e outra tecla no meio quebra o código |
| Ação de entrada | P5 p.19 | `MainMenuCodesTest`: cada visita ao menu começa sem código escrito e sem aviso |

Fora dos slides: os objetos de mentira (o espião `_SpyKeyboard`, o `_LifeKeyboard`, o `_Painted`, o `_StubMatch`, o `_Matches`, e o `won_at_once`, o `FakeSocket` e o `FakeRoomNetwork` de [`doubles.md`](doubles.md)), a classe base de testes `_TwoPCsInARoom`, o `__call__`, os prazos do lobby (ADR 0029), a regra de a sala só contar como entrada se ainda estiver aberta no fim do frame (ADR 0030), o princípio de substituição de Liskov (o ecrã em rede não é uma subclasse do da partida contra a IA, ADR 0032), as máscaras de cor do pygame, a comparação de imagens pelos bytes, o `lambda` e a regra de acessibilidade de não dar informação só pela cor.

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
10. **Porque é que a escolha da lista guarda o IP e não o número da linha?** Porque as salas entram e saem da lista. Se uma sala de cima sai, a linha escolhida passava a ser outra sala, e o Enter entrava na errada. Um teste prova-o: a primeira sala sai e o Enter ainda liga para a que o jogador escolheu.
11. **E se o convidado se ligar e nunca disser quem é?** Tem um prazo de 5 s (`JOIN_TIMEOUT_NS`). Ao fim dele, o anfitrião fecha a ligação e volta a esperar por outro convidado. O frame em que a ligação chegou não conta, porque quase todo ele passou antes de a ligação existir.
12. **O que impede um segundo Enter no lobby de contar como «sim» à revanche?** O ecrã deixa de ler as teclas do lobby assim que a partida começa. O lobby, sozinho, aceitava-o, porque o «sim» seguinte é o da partida seguinte. Um teste carrega no Enter depois do início e confirma que cada lado só mandou um `Ready`.
13. **Como testam o lobby dos dois lados?** Com duas salas, uma de cada PC, ligadas por uma ligação de mentira: o que um lado manda chega ao outro. O teste carrega nas teclas de um ecrã e vê o que o outro desenha no frame seguinte.
14. **Como sabem que o Esc em rede não pausa?** O `RoomMatchScreenTest` corre um frame, faz o `exit` que o fluxo faz ao abrir o menu, e corre outro: a partida de mentira recebeu os dois frames. No `RoomMenuScreenTest`, o `update` do menu também chega à partida, e uma partida que acaba com o menu aberto publica o fim (`MATCH_OVER`), que no jogo leva ao fim.
15. **Como testam a queda por silêncio sem esperar 3 s?** A partida de mentira tem um `peer_silent` que o teste põe a verdadeiro. O ecrã chama o `lose` da sala, e os dois PCs ficam com `CONNECTION_LOST`, e não com `OTHER_LEFT`. Os 3 s contados ao frame testam-se na partida verdadeira ([`test_remote_match.md`](test_remote_match.md)) e nos dois jogos inteiros ([`test_app.md`](test_app.md)).
16. **Como testam a revanche em rede?** Com os dois ecrãs de fim, um por PC, sobre as duas salas ligadas. O convidado diz que sim, o anfitrião diz que sim, e os dois ecrãs devolvem `STARTED` no `update` seguinte. Cada PC fez uma partida nova com o número seguinte. Um segundo Enter do anfitrião no mesmo frame não conta, pela mesma razão do lobby (pergunta 12).
17. **Porque é que, depois da revanche, o fim em rede só aceita o Esc?** Porque o sim não se retira. Se as opções ficassem, um segundo Enter com a escolha em «Sair da sala» acabava a sala para os dois. O teste carrega nas setas e no Enter, confirma que a sala continua, compara o desenho com as linhas do lobby («Tu: a postos», o estado do outro e a dica do Esc) e só depois sai com o Esc.
18. **Porque é que o menu em rede não escurece o jogo, como a pausa?** Porque a partida continua por baixo. Escurecer escondia uma partida que ainda se mexe, e o título «A PARTIDA CONTINUA» diz porquê. O teste do desenho compara o ecrã com a partida tal como está e o painel por cima.
19. **Se o ecrã já não devolve `MATCH_ENDED`, como testam que a partida acaba?** Olhando para a fila de eventos: uma partida ganha publica um `MATCH_OVER`, e só um, mesmo com mais frames depois do fim. Que esse evento muda de ecrã testa-se nos jogos inteiros, em [`test_app.md`](test_app.md), onde os eventos são entregues no início de cada frame, como no `run`.
20. **Como sabem que voltar da pausa não inscreve o HUD duas vezes?** O teste publica um golo antes da pausa, um durante e um depois, e o HUD espião tem de ter ouvido dois. Se o `exit` não tirasse o handler, o `enter` seguinte dava erro, porque o `GameEvents` recusa a mesma inscrição duas vezes.
21. **Como testam o menu dos modos sem montar o jogo?** Dão ao `ChangingMenuScreen` uma função de opções que depende de uma variável do teste. Mudar a variável faz de mudar de minijogo; o teste vê que as opções e o desenho só mudam no `enter` seguinte e que a escolha volta à primeira.
22. **Como testam os sons dos menus sem os ouvir?** Pelo Service Locator: o teste dá ao `services` um provider que aponta os sons numa lista, carrega nas teclas e compara a lista inteira. Uma tecla que não faz nada não pode aparecer nela.
23. **E os sons do hóquei, como chegam ao ecrã nos testes?** Os ecrãs recebem um `RecordingSounds`, que anota o primeiro estado de cada partida e os estados de cada frame. Os testes daqui só provam que o ecrã os passa; o que soa com cada estado testa-se em [`test_hockey_sounds.md`](test_hockey_sounds.md).
24. **Como sabem que o fundo é a imagem e não a cor lisa?** Pela cor do canto. A imagem de mentira é de um roxo escuro que o jogo não usa, por isso, se o canto tem essa cor, veio da imagem.
25. **Porque testam um menu e um painel, se chamam a mesma função?** Porque a chamam de sítios diferentes: o menu no `_draw_under`, que a pausa e o fim trocam pela partida, e o painel no seu `draw`. Um teste só ao menu deixava passar um painel que se esquecesse da imagem.
26. **Como testam os códigos sem montar a Pinta?** O menu recebe, por cada código, uma função. No teste, essa função só aponta o nome numa lista. Que o código muda mesmo a paleta testa-se em [`test_app.md`](test_app.md), com o fluxo montado como no `run`.
27. **Porque é que «cocoral» é o teste mais importante dos códigos?** Porque é o caso que separa um NDFA de um reconhecedor ingénuo. Depois de «coco», um reconhecedor com um só caminho estava a meio do «co…» errado e perdia o recomeço. O NDFA tem os dois caminhos ativos ao mesmo tempo.
