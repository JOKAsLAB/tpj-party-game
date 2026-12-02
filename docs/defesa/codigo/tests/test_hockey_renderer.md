# `tests/test_hockey_renderer.py`

**Em resumo:** estes testes desenham um frame do hóquei numa imagem fora do ecrã e olham para pixels escolhidos. As bocas das balizas têm de estar pintadas na borda, com a cor de quem as defende, a palavra «GOLO» só pode aparecer enquanto o disco está numa baliza e a partida continua, e no serviço o disco aparece logo no sítio novo, sem deslizar até lá, mesmo que o convidado tenha perdido o estado do serviço. Enquanto o disco espera pelo serviço, tem à volta um anel na cor de quem serve, que nasce no disco, se afasta e recomeça.

Os testes das balizas, do serviço e do anel do serviço em `party/minigames/hockey/renderer.py` ([explicação](../party/minigames/hockey/renderer.md)). Comando: `python -m unittest tests.test_hockey_renderer`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 8 testes. Usam o pygame, mas sem janela: desenham numa `pygame.Surface` na memória. Os testes do desenho de debug estão à parte, em `test_hockey_debug.py`.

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

## O que dizer na defesa

- "O desenho testa-se desenhando numa imagem na memória e lendo pixels. As bocas das balizas estão na borda da janela, com a cor de quem as defende."
- "O «GOLO» sai do estado: aparece enquanto o disco está numa baliza e a partida continua. Não há um campo no estado para isso, por isso o outro PC vê o mesmo sem mais bytes na rede."
- "No tick do serviço, o desenho não interpola: o serviço é um salto, e o teste confirma que, a meio de dois ticks, o disco já está no ponto de serviço. Também o confirma no convidado que perdeu o estado do serviço."
- "O anel do serviço testa-se pela cor de quem serve à volta do disco e por um ponto que tem a cor no início de cada ciclo e não a meio. O tempo do anel conta em ticks, por isso o teste é exato."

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
