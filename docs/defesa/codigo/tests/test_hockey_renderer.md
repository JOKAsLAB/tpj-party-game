# `tests/test_hockey_renderer.py`

**Em resumo:** estes testes desenham um frame do hóquei numa imagem fora do ecrã e olham para pixels escolhidos. As bocas das balizas têm de estar pintadas na borda, com a cor de quem as defende, a palavra «GOLO» só pode aparecer enquanto o disco está numa baliza e a partida continua, e no serviço o disco aparece logo no sítio novo, sem deslizar até lá, mesmo que o convidado tenha perdido o estado do serviço. Enquanto o disco espera pelo serviço, tem à volta um anel na cor de quem serve, que nasce no disco, se afasta e recomeça. Por fim, cada toque do disco num taco ou numa parede acende uma faísca debaixo dele, que passa pelas suas imagens ao ritmo do tempo do jogo e desaparece.

Os testes das balizas, do serviço, do anel do serviço e da faísca em `party/minigames/hockey/renderer.py` ([explicação](../party/minigames/hockey/renderer.md)). Comando: `python -m unittest tests.test_hockey_renderer`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 15 testes: 4 das balizas e do serviço (`HockeyRendererTest`), 4 do anel (`ServeRingTest`) e 7 da faísca (`SparkTest`). Usam o pygame, mas sem janela: desenham numa `pygame.Surface` na memória. Os testes do desenho de debug estão à parte, em `test_hockey_debug.py`.

## O código, bloco a bloco

### Constantes: onde olhar

**Problema:** os pontos a verificar e o disco dentro da baliza saem das medidas do hóquei, para o teste continuar certo se as medidas mudarem.

```python
IN_THE_LEFT_GOAL: PuckState = PuckState(-2 * PUCK_RADIUS, ARENA_HEIGHT / 2, 0.0, 0.0)
MOUTH_Y: int = round(ARENA_HEIGHT / 2)  # the middle of a goal's mouth
BESIDE_MOUTH_Y: int = round(GOAL_TOP / 2)  # on the wall above a mouth
EXACT: tuple[int, int, int, int] = (1, 1, 1, 255)  # a mask threshold that keeps only the exact colour
LOW_IN_THE_LEFT_GOAL: PuckState = PuckState(-2 * PUCK_RADIUS, GOAL_TOP + 2 * PUCK_RADIUS, 0.0, 0.0)
SERVED_PUCK: PuckState = PuckState(SERVE_INSET, ARENA_HEIGHT / 2, 0.0, 0.0)  # where the left seat serves from
PAUSED_PADDLES: tuple[PaddleState, PaddleState] = (  # where the paddles stood when the goal went in
    PaddleState(300.0, 100.0), PaddleState(500.0, 500.0),
)
ON_THE_WAY: tuple[int, int] = (  # halfway from the goal to the serve: where sliding would show the puck
    round((LOW_IN_THE_LEFT_GOAL.x + SERVED_PUCK.x) / 2), round((LOW_IN_THE_LEFT_GOAL.y + SERVED_PUCK.y) / 2),
)
HALFWAY: float = 0.5  # alpha: a frame drawn halfway between two ticks
```

- `IN_THE_LEFT_GOAL` é um disco parado dentro da baliza da esquerda. O centro está dois raios para lá da linha, por isso o disco está todo lá dentro. Depois de um golo, a simulação deixa o disco parado dentro da baliza, como este.
- `MOUTH_Y` é a altura do meio da boca de uma baliza: as bocas estão centradas nas paredes curtas.
- `BESIDE_MOUTH_Y` fica a meio da parede acima da boca, onde não há baliza.
- `EXACT` é o limiar da máscara, explicado no bloco seguinte.
- As constantes seguintes servem o teste do serviço. `LOW_IN_THE_LEFT_GOAL` é o disco na baliza da esquerda, mas mais acima, a 24 do poste de cima. `SERVED_PUCK` é o disco no ponto de serviço do lugar 0. `PAUSED_PADDLES` são os tacos onde estavam quando o golo entrou, longe do início.
- `ON_THE_WAY` é o ponto a meio caminho entre o disco na baliza e o disco servido, (88, 262). É aí que uma interpolação a meio desenharia o disco. O disco na baliza está mais acima do que o centro para esse ponto não cair debaixo do taco da esquerda, que no serviço está em (100, 300) e o tapava.
- `HALFWAY` é um `alpha` de 0,5: um frame desenhado a meio de dois ticks.

### Auxiliares: desenhar, procurar o texto e ler um pixel

**Problema:** desenhar um frame sem janela, saber se o texto «GOLO» está lá e ler a cor de um pixel.

```python
def _frame(state: HockeyState) -> pygame.Surface:
    surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
    HockeyRenderer().draw(surface, state, state, 1.0)
    return surface


def _shows_goal_text(surface: pygame.Surface) -> bool:
    """Whether any pixel has the goal text's colour, which nothing else on the ice uses."""
    return pygame.mask.from_threshold(surface, GOAL_TEXT_COLOUR, EXACT).count() > 0


def _colour_at(surface: pygame.Surface, x: int, y: int) -> tuple[int, ...]:
    return tuple(surface.get_at((x, y)))[:3]
```

- `_frame` desenha um estado numa superfície do tamanho da pista. O mesmo estado como anterior e atual, com `alpha` 1, dá um frame sem interpolação.
- `_shows_goal_text` procura a cor do texto em toda a imagem. Uma **máscara** é uma grelha de sim ou não, um por pixel. O `from_threshold` marca os pixels cuja cor está perto da cor pedida, e o `count` conta-os.
- O limiar diz quão perto. O pygame aceita um pixel quando cada canal (vermelho, verde, azul) difere da cor pedida menos do que o limiar. Com 1, só passa a cor exata; com 0, não passava nenhum pixel. Confirmámos isto no pygame-ce 2.5.8.
- Procurar pela cor funciona porque nada mais no gelo usa aquele branco: o disco é um branco um pouco mais escuro, (235, 235, 235).
- `_colour_at` lê um pixel. O `get_at` devolve a cor com transparência; o `[:3]` fica com o vermelho, o verde e o azul.

### Os testes

**Problema:** confirmar que as bocas se veem na borda da janela e que o «GOLO» aparece só quando deve.

```python
class HockeyRendererTest(unittest.TestCase):
    def test_each_goal_mouth_is_painted_on_its_edge_in_its_defenders_colour(self) -> None:
        surface = _frame(HockeySimulation().initial_state())
        self.assertEqual(_colour_at(surface, 0, MOUTH_Y), PLAYER_COLOURS[0])
        self.assertEqual(_colour_at(surface, int(ARENA_WIDTH) - 1, MOUTH_Y), PLAYER_COLOURS[1])
        self.assertEqual(_colour_at(surface, 0, BESIDE_MOUTH_Y), BACKGROUND)

    def test_the_goal_text_shows_while_the_puck_is_in_a_goal_and_the_match_goes_on(self) -> None:
        playing = HockeySimulation().initial_state()
        after_a_goal = replace(playing, puck=IN_THE_LEFT_GOAL, score=(0, 1))
        won = replace(after_a_goal, score=(0, GOALS_TO_WIN), outcome=Outcome.SEAT_1_WON)
        self.assertFalse(_shows_goal_text(_frame(playing)))
        self.assertTrue(_shows_goal_text(_frame(after_a_goal)))
        self.assertFalse(_shows_goal_text(_frame(won)))  # after the winning goal, the HUD says who won

    def test_on_a_serve_tick_the_bodies_are_drawn_where_they_are_not_on_the_way(self) -> None:
        start = HockeySimulation().initial_state()  # its paddles are where a serve puts them
        paused = replace(start, puck=LOW_IN_THE_LEFT_GOAL, paddles=PAUSED_PADDLES, score=(0, 1))
        served = replace(start, tick=1, events=HockeyEvent.SERVE, puck=SERVED_PUCK, score=(0, 1))
        surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
        HockeyRenderer().draw(surface, paused, served, HALFWAY)
        self.assertEqual(_colour_at(surface, round(SERVED_PUCK.x), round(SERVED_PUCK.y)), PUCK_COLOUR)
        self.assertEqual(_colour_at(surface, *ON_THE_WAY), BACKGROUND)
```

- **As bocas:** a janela é a pista, por isso uma baliza ficava fora do ecrã. O desenho pinta a boca na borda. O primeiro pixel da esquerda, a meio da altura, tem a cor do jogador da esquerda, que defende essa baliza; o último da direita tem a do jogador da direita. Acima da boca, a borda tem a cor do fundo: a marca cobre só a boca.
- **O «GOLO»:** os estados de teste fazem-se com `replace`, que copia o estado inicial e troca só os campos indicados ([bases: Dataclasses](../../bases.md#dataclasses)). São três:
  - a partida a começar, com o disco no centro: não há texto;
  - o disco dentro da baliza da esquerda, com 0–1: há texto;
  - o mesmo disco, com a partida ganha pela direita: não há texto, porque é o HUD que diz quem ganhou, no meio do ecrã.
- O estado não tem um campo «houve golo». O desenho vê-o pelo disco e usa a mesma função da simulação, `goal_holding_puck`, por isso os dois nunca discordam sobre o que é golo.
- **O serviço:** desenha-se um frame a meio de dois ticks. O anterior é o último da pausa, com o disco na baliza e os tacos onde estavam. O atual é o do serviço, com o evento `SERVE`, o disco no ponto de serviço e os tacos no início. O disco tem de estar no ponto de serviço, e o ponto a meio caminho tem de ter a cor do fundo. Sem o evento, a interpolação desenhava o disco a meio caminho, por onde ele nunca passou, e o teste falhava nas duas linhas.

**Problema:** o convidado recebe os estados por UDP e pode perder o do tick do serviço, o único com o evento `SERVE`. O estado seguinte já não tem o evento, e o disco não pode deslizar da baliza até ao ponto de serviço na mesma (#42).

```python
    def test_a_serve_whose_tick_the_guest_lost_is_still_drawn_as_a_jump(self) -> None:
        start = HockeySimulation().initial_state()
        paused = replace(start, puck=LOW_IN_THE_LEFT_GOAL, paddles=PAUSED_PADDLES, score=(0, 1))
        after = replace(start, tick=2, puck=SERVED_PUCK, score=(0, 1))  # tick 1, with the SERVE bit, lost by UDP
        surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
        HockeyRenderer().draw(surface, paused, after, HALFWAY)
        self.assertEqual(_colour_at(surface, round(SERVED_PUCK.x), round(SERVED_PUCK.y)), PUCK_COLOUR)
        self.assertEqual(_colour_at(surface, *ON_THE_WAY), BACKGROUND)
```

- É o teste anterior sem o estado do tick 1: o convidado passa do último estado da pausa para o do tick 2, sem o evento.
- O desenho reconhece o salto pelo disco: agora espera por um serviço (`waiting_server`), e no estado anterior não esperava. As duas linhas pedem o mesmo que no teste anterior.
- **Foi a revisão independente que encontrou o caso**, e o teste falhou antes da correção: o disco aparecia a meio caminho.

### O anel do serviço (`ServeRingTest`, #42)

**Problema:** os testes do anel precisam de um estado com o disco à espera de um serviço, e de contar os pixels de uma cor à volta do ponto de serviço, sem contar o taco.

```python
def _waiting(seat: int, tick: int) -> HockeyState:
    """A state of tick `tick` with the puck at rest on `seat`'s serve spot."""
    x, y = serve_spot(seat)
    return replace(HockeySimulation().initial_state(), tick=tick, puck=PuckState(x, y, 0.0, 0.0))


def _ring_pixels(surface: pygame.Surface, seat: int) -> int:
    """How many pixels around `seat`'s serve spot, out to the ring's reach, have that seat's colour.
    Its paddle stands where the match began, farther than that."""
    x, y = serve_spot(seat)
    reach = round(SERVE_RING_REACH) + 1
    around = surface.subsurface(pygame.Rect(round(x) - reach, round(y) - reach, 2 * reach, 2 * reach))
    return pygame.mask.from_threshold(around, PLAYER_COLOURS[seat], EXACT).count()
```

- `_waiting` faz o estado de um tick com o disco parado no ponto de serviço de um lado. O `serve_spot` é o da simulação, o mesmo que o desenho lê.
- `_ring_pixels` recorta um quadrado à volta do ponto de serviço, do tamanho do alcance do anel (36 px de raio), e conta os pixels da cor do lado. O `subsurface` é uma vista de uma parte da imagem, sem a copiar.
- O taco desse lado tem a mesma cor, mas está no sítio do início, a 100 px do ponto de serviço, fora do quadrado. Por isso só o anel conta.

**Problema:** o anel tem de aparecer só enquanto o disco espera por um serviço, na cor de quem serve, e de nascer no disco, afastar-se e recomeçar.

```python
class ServeRingTest(unittest.TestCase):
    def test_a_puck_that_waits_for_a_serve_has_a_ring_in_the_servers_colour(self) -> None:
        for seat in (0, 1):
            with self.subTest(seat=seat):
                surface = _frame(_waiting(seat, 1))
                self.assertGreater(_ring_pixels(surface, seat), 0)
                self.assertEqual(_ring_pixels(surface, 1 - seat), 0)

    def test_a_puck_that_moves_or_waits_for_no_serve_has_no_ring(self) -> None:
        sliding = replace(_waiting(0, 1), puck=PuckState(*serve_spot(0), 30.0, 0.0))
        for state in (HockeySimulation().initial_state(), sliding):
            with self.subTest(puck=state.puck):
                self.assertEqual(_ring_pixels(_frame(state), 0), 0)

    def test_the_ring_starts_at_the_puck_then_spreads_and_starts_again(self) -> None:
        renderer = HockeyRenderer()
        surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
        x, y = (round(value) for value in serve_spot(0))
        near = (x + round(PUCK_RADIUS + SERVE_RING_GAP) - 1, y)  # inside the ring's first, thickest line
        half_period = round(SERVE_RING_SECONDS * TICK_RATE / 2)
        start = 50  # the first tick the puck waits
        for tick, at_the_puck in ((start, True), (start + half_period, False), (start + 2 * half_period, True)):
            with self.subTest(ticks_waiting=tick - start):
                renderer.draw(surface, _waiting(0, tick), _waiting(0, tick), 0.0)
                self.assertEqual(_colour_at(surface, *near) == PLAYER_COLOURS[0], at_the_puck)

    def test_a_new_wait_starts_its_ring_at_the_puck_again(self) -> None:
        renderer = HockeyRenderer()
        surface = pygame.Surface((int(ARENA_WIDTH), int(ARENA_HEIGHT)))
        x, y = (round(value) for value in serve_spot(0))
        near = (x + round(PUCK_RADIUS + SERVE_RING_GAP) - 1, y)
        half_period = round(SERVE_RING_SECONDS * TICK_RATE / 2)
        renderer.draw(surface, _waiting(0, 1), _waiting(0, 1), 0.0)  # a wait that a hit ends
        moving = replace(_waiting(0, 2), puck=PuckState(*serve_spot(0), 30.0, 0.0))
        renderer.draw(surface, moving, moving, 0.0)
        later = _waiting(0, 2 + half_period)  # served again, half a period after the first wait began
        renderer.draw(surface, later, later, 0.0)
        self.assertEqual(_colour_at(surface, *near), PLAYER_COLOURS[0])
```

- **A cor de quem serve, de cada lado:** com o disco à espera do lugar 0, há pixels da cor do lugar 0 à volta e nenhum da cor do lugar 1; e ao contrário. A cor diz quem serve, e a posição do anel, à frente do taco desse lado, também o diz: a informação não fica só na cor.
- **Sem espera, sem anel:** o disco do arranque, no centro, e um disco a passar pelo ponto de serviço a 30 por segundo não têm anel.
- **O anel nasce, afasta-se e recomeça.** O ponto `near` fica dentro da primeira linha do anel, a mais grossa, logo fora do disco. No primeiro tick da espera, tem a cor; meio período depois (24 ticks, 0,4 s), o anel já vai a meio caminho, e o ponto tem a cor do fundo; um período depois, o anel recomeçou e o ponto tem a cor outra vez.
- **O tempo conta-se em ticks desde o início da espera**, e não do relógio do jogo: o mesmo estado desenha sempre o mesmo anel. O teste usa o tick 50, e não o 0, para provar que a fase não vem do número do tick.
- **Uma espera nova recomeça o anel.** O disco espera no tick 1, um toque tira-o (tick 2), e volta a esperar meio período depois. Se o desenho não esquecesse a primeira espera, o anel ia a meio caminho; recomeçou, e o ponto `near` tem a cor.

### A faísca de cada toque (`SparkTest`, #49)

**Problema:** provar que cada toque acende uma faísca no sítio certo, do tamanho certo, que as imagens dela seguem o tempo do jogo, que um contacto comprido acende uma só, que muitos frames no mesmo tick, ou a pausa, não a fazem andar, e que sem imagens o hóquei desenha como antes.

```python
WINDOW: tuple[int, int] = (int(ARENA_WIDTH), int(ARENA_HEIGHT))
SPARK_AT: tuple[float, float] = (400.0, 150.0)  # a puck far from the paddles where the match begins
OTHER_SPARK_AT: tuple[float, float] = (400.0, 450.0)
INSIDE_BOTH: int = round(PUCK_RADIUS) + 6  # pixels right of the puck's centre: past the puck, in either spark
ONLY_PADDLES: int = (STUB_SPARK_SIZES[Spark.WALL] + STUB_SPARK_SIZES[Spark.PADDLE]) // 4
PADDLE_HIT: HockeyEvent = HockeyEvent.PUCK_HIT_PADDLE
WALL_HIT: HockeyEvent = HockeyEvent.PUCK_HIT_WALL
```

- **`SPARK_AT` e `OTHER_SPARK_AT`:** dois sítios do disco longe dos tacos do arranque, para nenhum taco tapar a faísca.
- **Dois pontos à direita do disco**, onde o teste lê a cor. O `INSIDE_BOTH` fica a 18 px do centro: já fora do disco (raio 12) e dentro das duas faíscas (a da parede tem 64 px, metade são 32). O `ONLY_PADDLES` fica a meio caminho entre as duas bordas: a soma dos dois tamanhos a dividir por 4 é a média das duas metades, (32 + 40) / 2 = 36 px. Fica dentro da faísca do taco (80 px, metade 40) e fora da da parede. Com os dois pontos, o teste diz que faísca acendeu sem medir o tamanho.
- **O `ONLY_PADDLES` calcula-se dos tamanhos do duplo** (`STUB_SPARK_SIZES`, [`doubles.md`](doubles.md)), que por sua vez vêm das escalas do jogo. Se uma escala mudar, o ponto acompanha, e fica sempre a 4 px de cada borda.

**Problema:** os testes da faísca precisam de um estado do jogo com o tick, os eventos e o disco que escolherem, sem correr uma partida.

```python
def _at(tick: int, events: HockeyEvent = HockeyEvent(0), where: tuple[float, float] = SPARK_AT) -> HockeyState:
    """A state of tick `tick` with the puck at rest at `where`, which is no serve spot."""
    return replace(HockeySimulation().initial_state(), tick=tick, events=events, puck=PuckState(*where, 0.0, 0.0))
```

- Um estado feito à mão: o tick, os eventos desse tick e o disco parado num sítio que não é ponto de serviço, para o anel do serviço não aparecer ao lado da faísca. O `replace` copia o estado inicial e troca só esses campos ([bases: dataclasses](../../bases.md#dataclasses)).

**Problema:** cada teste da faísca precisa do desenho com imagens de mentira, de desenhar dois estados seguidos e de saber que imagem da faísca está num ponto, para testar uma animação sem a ver.

```python
class SparkTest(unittest.TestCase):
    """The spark of each hit (ADR 0060), with the stub's pictures: each frame in a colour of its own,
    so a pixel says which frame is on."""

    def setUp(self) -> None:
        services.provide_images(StubImages(WINDOW))
        self.addCleanup(services.provide_images, None)  # the null service back, for the tests after
        self.renderer = HockeyRenderer()
        self.surface = pygame.Surface(WINDOW)
        self._draw(_at(1), _at(1))  # the first state drawn, with no hit

    def _draw(self, previous: HockeyState, current: HockeyState, alpha: float = 1.0) -> None:
        self.renderer.draw(self.surface, previous, current, alpha)

    def _frame(self, reach: int, where: tuple[float, float] = SPARK_AT) -> int | None:
        """The spark's frame `reach` pixels right of `where`, or None where no spark is."""
        colour = _colour_at(self.surface, round(where[0]) + reach, round(where[1]))
        return STUB_SPARK_COLOURS.index(colour) if colour in STUB_SPARK_COLOURS else None
```

- **As imagens de mentira** ([`doubles.md`](doubles.md#as-imagens-de-mentira-stubimages)): seis quadrados por faísca, cada um da sua cor. O `addCleanup` devolve o serviço nulo no fim, para os outros testes desenharem sem faíscas.
- **O primeiro desenho, sem toque,** dá ao renderer um estado já visto. Um toque no estado seguinte é então novo, como no jogo.
- **O `_frame` traduz a cor em número:** lê o píxel e diz em que imagem da faísca vai (0 a 5), ou `None` se ali não há faísca. É o que deixa testar uma animação sem a ver.

**Problema:** um toque tem de acender a primeira imagem da faísca à volta do disco, sem tapar o disco nem os tacos.

```python
    def test_a_hit_on_a_paddle_starts_a_spark_on_the_puck_and_under_it(self) -> None:
        self._draw(_at(1), _at(2, PADDLE_HIT), 0.0)
        self.assertEqual(self._frame(INSIDE_BOTH), 0)
        self.assertEqual(_colour_at(self.surface, *(round(value) for value in SPARK_AT)), PUCK_COLOUR)
```

- **Um toque acende a primeira imagem à volta do disco**, e o disco fica por cima: o centro tem a cor do disco. A faísca desenha-se antes do disco e dos tacos, para não os tapar ([`renderer.md`](../party/minigames/hockey/renderer.md)).
- **Com `alpha` 0, o desenho mostra o tick anterior ao do toque**, e a faísca já lá está, na imagem 0. O estado do toque chega um tick antes de o disco ser desenhado lá, como o som; por isso o tempo da faísca conta de 0 até lá chegar.

**Problema:** a faísca da parede é mais pequena do que a do taco, e quando os dois tocam no mesmo tick tem de aparecer a do taco.

```python
    def test_a_hit_on_a_wall_starts_the_smaller_spark_and_both_at_once_the_paddles(self) -> None:
        for events, at_the_paddles_reach in ((WALL_HIT, None), (PADDLE_HIT, 0), (PADDLE_HIT | WALL_HIT, 0)):
            with self.subTest(events=events):
                self.setUp()
                self._draw(_at(1), _at(2, events), 0.0)
                self.assertEqual(self._frame(INSIDE_BOTH), 0)
                self.assertEqual(self._frame(ONLY_PADDLES), at_the_paddles_reach)
```

- **Três casos numa tabela:** parede, taco, e os dois no mesmo tick. Cada caso recomeça com um `setUp` novo, para nenhum herdar a faísca do anterior.
- **A da parede é mais pequena:** acende no ponto de dentro e não no de fora. A do taco acende nos dois.
- **Taco e parede no mesmo tick dão a do taco**, a maior, porque é o toque do jogador (o `if`/`elif` do `_start_sparks`).

**Problema:** a animação tem de seguir o tempo do jogo e não o número de frames, e a faísca tem de sair no fim.

```python
    def test_the_frames_follow_the_games_time_with_alpha_and_the_spark_goes_after_the_last(self) -> None:
        # Hit on tick 2; a frame lasts 25 ms, 1.5 ticks at 60 ticks a second, so the frame drawn is
        # the ticks since the hit, divided by 1.5, rounded down; at 9 ticks the 6 frames are over.
        self._draw(_at(1), _at(2, PADDLE_HIT), 0.0)
        for previous, alpha, frame in ((3, 0.2, 0), (3, 0.8, 1), (5, 0.5, 2), (9, 0.2, 4), (10, 0.0, 5), (11, 0.5, None)):
            with self.subTest(shown_tick=previous + alpha):
                self._draw(_at(previous), _at(previous + 1), alpha)
                self.assertEqual(self._frame(INSIDE_BOTH), frame)
        self._draw(_at(12), _at(13))
        self.assertIsNone(self._frame(INSIDE_BOTH))  # gone, not only hidden
```

- **A animação segue o tempo do jogo, não os frames** (animação, ficha da UC). Cada imagem dura 25 ms, que a 60 ticks por segundo são 1,5 ticks. A imagem certa é o número de ticks desde o toque, a dividir por 1,5, arredondado para baixo.
- **O `alpha` conta:** o momento do desenho é `previous + alpha` em ticks, como na interpolação do disco. No tick 3,2 passaram 1,2 ticks, imagem 0; no 3,8 passaram 1,8, imagem 1. Um ecrã mais rápido desenha mais frames, mas cada um mostra a imagem do seu momento.
- **Depois da última, a faísca vai-se:** aos 9 ticks (0,15 s) as seis imagens acabaram, e no 11,5 já não há cor. O último desenho prova que a faísca saiu do grupo (`kill`), em vez de ficar escondida a gastar tempo a cada frame (Group, PyGame 101 pp.8–9).

**Problema:** um taco encostado ao disco deixa o toque ligado em muitos ticks, e só o primeiro pode acender uma faísca; um contacto novo acende outra.

```python
    def test_a_contact_over_many_ticks_starts_one_spark_and_a_new_contact_another(self) -> None:
        for tick in range(2, 14):  # the bit on for 12 ticks: longer than a spark lasts
            self._draw(_at(tick - 1, PADDLE_HIT if tick > 2 else HockeyEvent(0)), _at(tick, PADDLE_HIT))
        self.assertIsNone(self._frame(INSIDE_BOTH))
        self._draw(_at(13, PADDLE_HIT), _at(14))
        self._draw(_at(14), _at(15, PADDLE_HIT), 0.0)
        self.assertEqual(self._frame(INSIDE_BOTH), 0)
```

- **Um taco a empurrar o disco** deixa o bit do toque ligado em muitos ticks seguidos. A faísca nasce só na subida do bit, no primeiro tick do contacto (`state.events & ~last.events`, como o som). Se nascesse uma por tick, ao fim de 12 ticks ainda havia faísca acesa; não há.
- **Um contacto novo acende outra:** o bit desliga-se no tick 14 e volta a ligar-se no 15, e a imagem 0 aparece.

**Problema:** num ecrã rápido, ou em pausa, o mesmo par de estados desenha-se muitas vezes, e isso não pode acender faíscas a mais nem avançar a animação.

```python
    def test_many_frames_in_one_tick_start_one_spark_and_hold_it_still_in_a_pause(self) -> None:
        # A fast screen draws the same two states several times, with alpha growing; the pause draws
        # them again and again with alpha still. The spark starts once and its time stands still too.
        self._draw(_at(1), _at(2, PADDLE_HIT), 0.0)
        self._draw(_at(2, PADDLE_HIT), _at(3), HALFWAY)
        frame = self._frame(INSIDE_BOTH)
        for _ in range(100):  # longer than a spark lasts, if each frame drawn counted
            self._draw(_at(2, PADDLE_HIT), _at(3), HALFWAY)
            self.assertEqual(self._frame(INSIDE_BOTH), frame)
        for tick in range(3, 12):  # the match goes on: the spark plays out and goes, and none starts again
            self._draw(_at(tick), _at(tick + 1))
        self.assertIsNone(self._frame(INSIDE_BOTH))
```

- **Muitos frames no mesmo tick.** Num ecrã de 240 Hz desenham-se 4 frames por tick, todos com os mesmos dois estados e o `alpha` a subir. Na pausa, desenham-se os mesmos dois estados vezes sem conta, com o `alpha` parado. O teste faz o pior caso: 100 frames iguais.
- **Nasce uma faísca só.** O renderer guarda o último estado que viu (`_last_seen`) e só olha para um estado de um tick mais novo. Os 100 frames repetem o tick 3, por isso nenhum acende outra faísca.
- **O tempo dela fica parado.** A imagem lê-se 100 vezes e é sempre a mesma: a faísca conta o tempo do jogo (`lerp` entre os ticks dos dois estados, com o `alpha`), não os frames desenhados. Se contasse frames, ao fim de 100 já tinha acabado.
- **Depois, a partida continua:** nove ticks mais tarde a faísca acabou e saiu, e nenhuma outra nasceu.
- **Um mutante que não se consegue matar.** No renderer, o `if state.tick <= last.tick: continue` salta os estados já vistos. Trocado por `<`, um estado do mesmo tick que o último passava. Mas não acendia nada: dois estados do mesmo tick têm os mesmos bits, e a subida (`state.events & ~last.events`) é zero. O mutante é equivalente, e nenhum teste o pode distinguir. Fica o `<=`, que diz a intenção.

**Problema:** um frame que correu dois ticks traz dois toques, e nenhum se pode perder.

```python
    def test_a_frame_of_two_ticks_misses_neither_hit(self) -> None:
        self._draw(_at(2, PADDLE_HIT, SPARK_AT), _at(3, WALL_HIT, OTHER_SPARK_AT), HALFWAY)
        self.assertEqual(self._frame(INSIDE_BOTH, SPARK_AT), 0)
        self.assertEqual(self._frame(INSIDE_BOTH, OTHER_SPARK_AT), 0)
```

- **Um frame que correu dois ticks** recebe dois estados novos, cada um com o seu toque, em sítios diferentes. O renderer olha para os dois, e nenhum toque se perde. Com três ticks ou mais num frame, os do meio perdem-se, porque o desenho só recebe os dois últimos estados (Double Buffer, P4 p.23).

**Problema:** numa revanche os ticks recomeçam, e a faísca da partida velha não pode aparecer na nova.

```python
    def test_a_new_match_takes_none_of_the_old_sparks(self) -> None:
        self._draw(_at(100), _at(101, PADDLE_HIT), 0.0)
        self._draw(_at(0), _at(1))
        self.assertIsNone(self._frame(INSIDE_BOTH))
```

- **Uma partida nova**, numa revanche, recomeça os ticks. O renderer vê o tick a andar para trás e esvazia o grupo, para a faísca da partida velha não aparecer na nova.

**Problema:** sem imagens carregadas, um toque não pode mudar o desenho, para o hóquei ficar como era antes das faíscas.

```python
    def test_with_no_pictures_a_hit_draws_what_it_drew_before(self) -> None:
        services.provide_images(None)
        frames: list[bytes] = []
        for events in (HockeyEvent(0), PADDLE_HIT):
            surface = pygame.Surface(WINDOW)
            HockeyRenderer().draw(surface, _at(1), _at(2, events), 0.0)
            frames.append(pygame.image.tobytes(surface, "RGB"))
        self.assertEqual(frames[0], frames[1])
```

- **Sem imagens, um toque não muda nada no ecrã:** o frame com toque e o frame sem toque são iguais byte a byte (`tobytes` dá os píxeis todos numa sequência de bytes). O hóquei desenha como antes da #49, que é o caminho de todos os outros testes deste ficheiro.

## O que dizer na defesa

- "O desenho testa-se desenhando numa imagem na memória e lendo pixels. As bocas das balizas estão na borda da janela, com a cor de quem as defende."
- "O «GOLO» sai do estado: aparece enquanto o disco está numa baliza e a partida continua. Não há um campo no estado para isso, por isso o outro PC vê o mesmo sem mais bytes na rede."
- "No tick do serviço, o desenho não interpola: o serviço é um salto, e o teste confirma que, a meio de dois ticks, o disco já está no ponto de serviço. Também o confirma no convidado que perdeu o estado do serviço."
- "O anel do serviço testa-se pela cor de quem serve à volta do disco e por um ponto que tem a cor no início de cada ciclo e não a meio. O tempo do anel conta em ticks, por isso o teste é exato."
- "A faísca testa-se com imagens de mentira, uma cor por imagem: o píxel diz em que imagem da animação vai. O teste prova que a imagem segue o tempo do jogo, com o `alpha`, que um contacto comprido acende uma só faísca, e que ela sai do grupo depois da última imagem."

## Perguntas que o docente pode fazer

1. **Como é que o jogador vê as balizas, se a janela é a pista?** O desenho pinta cada boca na borda da janela, com 6 pixels de largura e a cor de quem a defende. O teste lê o pixel do meio de cada boca e um pixel da parede acima dela.
2. **Como sabe o desenho que houve golo, se o estado não o diz?** Pelo disco parado dentro de uma baliza, com a mesma função que a simulação usa para marcar o golo. A regra do golo vive num só sítio.
3. **Porque é que o «GOLO» não aparece depois do golo da vitória?** Porque o HUD mostra quem ganhou no meio do ecrã, e dois textos um sobre o outro não se leem.
4. **Porque é que o limiar da máscara é 1 e não 0?** Porque o pygame aceita um pixel quando a diferença de cada canal é menor do que o limiar. Com 0 não passa nenhum; com 1 passa só a cor exata.
5. **E se alguém pintar o disco com o mesmo branco do texto?** O primeiro caso do teste falha, porque encontra a cor sem haver golo. O teste avisa do conflito em vez de passar por engano.
6. **Porque é que o teste do serviço desenha a meio de dois ticks?** Porque é aí que a interpolação mostraria o erro. Com `alpha` 0 ou 1, o desenho cai num dos estados, e um disco a deslizar não se distinguia de um disco no sítio.
7. **Como é que o desenho sabe que houve serviço, se o convidado perdeu o estado com o evento?** Pelo disco: agora espera por um serviço e antes não esperava. É a mesma pergunta que o anel e o som fazem (`waiting_server`). O teste tira o estado do serviço e confirma que o disco não desliza.
8. **Como testam o anel sem o ver a mexer?** Desenham três frames de tempos escolhidos e leem o mesmo pixel: no início do ciclo tem a cor, a meio não, no início do ciclo seguinte outra vez. O tempo do anel vem dos ticks do estado, e não de um relógio, por isso o resultado é sempre o mesmo.
9. **Como sabem que o anel não é o taco?** O quadrado onde contam os pixels vai só até ao alcance do anel, e o taco de quem serve fica a 100 px do ponto de serviço, fora dele.
10. **Como testam uma animação sem a ver?** Cada imagem da faísca de mentira tem a sua cor. O teste desenha em momentos escolhidos e lê um píxel ao lado do disco; a cor diz o número da imagem. As contas do momento estão escritas no comentário do teste.
11. **Porque é que a faísca não acende uma vez por tick enquanto o taco empurra o disco?** Porque nasce na subida do bit do toque, como o som: só no primeiro tick do contacto. O teste deixa o bit ligado 12 ticks, mais do que a faísca dura, e no fim não há faísca acesa.
12. **E se um frame demorar dois ticks?** O desenho recebe os dois últimos estados e olha para os dois, por isso nenhum dos toques se perde. Com três ou mais ticks, os do meio perdem-se, e isso está escrito na docstring do `_start_sparks`.
13. **Como provam que a faísca desaparece, e não fica só invisível?** O último desenho do teste dos tempos já não tem cor nenhuma no sítio dela. Depois da última imagem, o `update` do sprite chama o `kill`, que o tira do grupo, e o grupo deixa de o atualizar e desenhar.
14. **Sem imagens, o hóquei fica igual ao de antes?** Fica. O teste desenha o mesmo frame com e sem toque, com o serviço nulo, e compara os bytes: são iguais.
