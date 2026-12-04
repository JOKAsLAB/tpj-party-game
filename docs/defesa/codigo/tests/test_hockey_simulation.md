# `tests/test_hockey_simulation.py`

**Em resumo:** estes testes jogam o hóquei sem janela: dão ordens aos tacos e verificam onde as peças vão parar. Confirmam que os tacos andam à velocidade certa e não saem da sua metade, que um taco bate no disco, que o disco ressalta em todas as paredes e nos postes, que os power-ups aparecem, são apanhados e fazem efeito, e que os golos, a pausa, o serviço e o disco parado seguem as regras.

Os testes de `party/minigames/hockey/simulation.py`: posição inicial, velocidade, regra da metade, o taco que não roda, choques do disco, power-ups, o marcador e o fim da partida no estado, número de intenções, um segundo de jogo dentro do `GameLoop`, e os golos (classe `GoalTest`). Correm sem pygame.

## O código, bloco a bloco

### Constantes e auxiliares

**Problema:** os testes da simulação precisam de correr ticks com intenções, de pôr o disco onde querem e de provocar golos, sem depender do loop nem de controladores a sério.

```python
DT: float = 1 / TICK_RATE
QUARTER_SECOND_TICKS: int = TICK_RATE // 4
LONG_PUSH_TICKS: int = TICK_RATE * 2  # longer than crossing a half takes, shorter than DEAD_PUCK_SECONDS
PUSH_TICKS: int = TICK_RATE  # a second: the paddle reaches the middle in well under that
EDGE_TOLERANCE: float = 1e-6  # world units; rounding after the overlap is undone
BOOST: float = 1.5
BOOST_SECONDS: float = 0.5
ON_THE_PUCK_PATH: tuple[float, float] = (560.0, ARENA_HEIGHT / 2)  # right of the centre, where a hit sends it
SOON: float = 0.5  # seconds before a power-up appears in these tests
SHOT_SPEED: float = 600.0  # world units per second: a hard shot
SHOT_START_INSET: float = 50.0  # how far in front of the goal line a test shot starts
SHOT_Y: float = GOAL_TOP + 30.0  # in the mouth: 30 from the post, 70 from a paddle waiting in the middle
BESIDE_GOAL_Y: float = GOAL_TOP / 2  # on the wall above a goal's mouth
SHOT_TICKS: int = TICK_RATE  # a second: a shot from SHOT_START_INSET goes in far sooner
LOOP_DT: float = FixedStep().dt  # the game loop's own dt: 1/60 s in whole nanoseconds, a hair short
PAUSE_TICKS: int = round(GOAL_PAUSE * TICK_RATE)
STOP_TICKS: int = round(DEAD_PUCK_SECONDS * TICK_RATE)
STOPPED_OFF_CENTRE: float = 100.0  # how far from the centre line a test puck stops
NUDGE_SPEED: float = 30.0  # world units per second: ice friction stops it again in about a second
PADDLE_STARTS: tuple[tuple[float, float], ...] = (  # where the paddles begin a match, and go back to at a serve
    (PADDLE_START_INSET, ARENA_HEIGHT / 2), (ARENA_WIDTH - PADDLE_START_INSET, ARENA_HEIGHT / 2),
)
IDLE: tuple[PlayerIntent, PlayerIntent] = (PlayerIntent(), PlayerIntent())


def _run(
    simulation: HockeySimulation, ticks: int, left: PlayerIntent, right: PlayerIntent | None = None
) -> HockeyState:
    intents = (left, right or PlayerIntent())
    state = simulation.initial_state()
    for tick in range(1, ticks + 1):
        state = simulation.update(tick, intents, DT)
    return state


def _hit_the_puck(test: unittest.TestCase, simulation: HockeySimulation) -> tuple[int, HockeyState]:
    """Push the left paddle straight at the puck, which waits in the centre. Returns the tick of
    the first hit and the state it made."""
    intents = (PlayerIntent(move_x=1.0), PlayerIntent())
    for tick in range(1, PUSH_TICKS + 1):
        state = simulation.update(tick, intents, DT)
        if HockeyEvent.PUCK_HIT_PADDLE in state.events:
            return tick, state
    test.fail("the paddle never reached the puck")


def _place_puck(simulation: HockeySimulation, x: float, y: float, vx: float, vy: float = 0.0) -> None:
    """Put the puck at (x, y), moving at (`vx`, `vy`), as a hit would leave it."""
    puck = simulation._puck
    puck.x, puck.y, puck.vx, puck.vy = x, y, vx, vy


def _on_the_ice(puck: PuckState) -> bool:
    """Whether the whole puck is inside the arena, give or take rounding."""
    return (
        PUCK_RADIUS - EDGE_TOLERANCE <= puck.x <= ARENA_WIDTH - PUCK_RADIUS + EDGE_TOLERANCE
        and PUCK_RADIUS - EDGE_TOLERANCE <= puck.y <= ARENA_HEIGHT - PUCK_RADIUS + EDGE_TOLERANCE
    )


def _shoot(
    test: unittest.TestCase, simulation: HockeySimulation, into: int, first_tick: int = 1
) -> tuple[int, HockeyState]:
    """Shoot the puck straight into the goal of seat `into`, from SHOT_START_INSET in front of
    its line, stepping as the game loop does. Returns the tick of the goal and the state it made."""
    if into == 0:
        _place_puck(simulation, SHOT_START_INSET, SHOT_Y, -SHOT_SPEED)
    else:
        _place_puck(simulation, ARENA_WIDTH - SHOT_START_INSET, SHOT_Y, SHOT_SPEED)
    for tick in range(first_tick, first_tick + SHOT_TICKS):
        state = simulation.update(tick, IDLE, LOOP_DT)
        if HockeyEvent.GOAL in state.events:
            return tick, state
    test.fail("the puck never went in")


def _own_goal(test: unittest.TestCase, simulation: HockeySimulation) -> tuple[int, HockeyState]:
    """The left paddle knocks a puck that waits in front of its goal back into it. Returns the
    tick of the goal and the state it made."""
    _place_puck(simulation, SHOT_START_INSET, ARENA_HEIGHT / 2, 0.0)
    backwards = (PlayerIntent(move_x=-1.0), PlayerIntent())
    for tick in range(1, SHOT_TICKS + 1):
        state = simulation.update(tick, backwards, LOOP_DT)
        if HockeyEvent.GOAL in state.events:
            return tick, state
    test.fail("the puck never went in")


def _wait(simulation: HockeySimulation, first_tick: int, last_tick: int) -> HockeyState:
    """Run the ticks from `first_tick` to `last_tick` with nobody on the sticks, stepping as the
    game loop does. Returns the last state."""
    state = simulation.update(first_tick, IDLE, LOOP_DT)
    for tick in range(first_tick + 1, last_tick + 1):
        state = simulation.update(tick, IDLE, LOOP_DT)
    return state


class IdleController:
    def poll(self, tick: int, state: HockeyState) -> list[Command]:
        return []
```

- `_run` faz o papel do loop, sem acumulador: corre N ticks com as mesmas intenções e devolve o último estado. Os testes da simulação não dependem do loop.
- 15 ticks são um quarto de segundo. 120 ticks (2 s) chegam para qualquer taco atravessar a sua metade e ficar encostado: na diagonal, o pior caso, leva 0,95 s. E acabam antes dos 3 s do disco parado. Com 5 s, como antes das balizas, o disco do centro era servido a meio do empurrão, os tacos voltavam ao início, e os testes só passavam porque os 2 s que sobravam chegavam para voltar ao limite.
- `PUSH_TICKS` é um segundo, bem mais do que o taco leva até ao meio. `EDGE_TOLERANCE` é a folga para os arredondamentos quando se verifica que o disco está dentro da pista.
- `_hit_the_puck` empurra o taco esquerdo para a direita até bater no disco, que espera ao centro. O taco redondo alcança-o: bate ao tick 39, a 0,65 s (`simulation.md`). Antes, com o taco retangular, tinha de o rodar um quarto de volta primeiro, porque de pé não chegava ao disco. Devolve o tick do primeiro choque e o estado desse tick; se o choque nunca acontecer, o teste falha com uma mensagem clara (`test.fail`).
- O `IdleController` serve para o último teste, que corre a simulação dentro do `GameLoop` verdadeiro.
- **Os auxiliares dos golos.** `_place_puck` põe o disco num sítio, a andar com a velocidade dada (por omissão, só ao longo do x), como um remate o deixaria. Mexe no `_puck` da simulação, que é privado: é um teste a preparar o cenário, e não código do jogo. `_on_the_ice` diz se o disco inteiro está dentro da pista, com a folga do arredondamento.
- `_shoot` remata o disco a direito para a baliza de um lugar, de 50 à frente da linha, e devolve o tick do golo e o estado dele. `_own_goal` faz um autogolo: o disco espera parado à frente da baliza da esquerda, e o taco da esquerda anda para trás e empurra-o lá para dentro. `_wait` corre uma série de ticks sem ninguém nos sticks e devolve o último estado.
- **O `dt` do loop.** Os auxiliares dos golos avançam com `LOOP_DT`, o `dt` do próprio `FixedStep`: 1/60 s em nanossegundos inteiros, 0,016666666 s. A pausa e o disco parado contam ticks, e é com este `dt` que o jogo corre. Um teste com 1/60 certo escondia a diferença: quando a pausa somava segundos, durava 60 ticks nos testes e 61 no jogo (`simulation.md`).
- **Onde passa o remate de teste.** A `SHOT_Y` = 230: dentro da boca (200 a 400), a 30 do poste, por isso não bate nele (o raio é 12), e a 70 do centro de um taco à espera no meio (300), por isso também não bate no taco (30 + 12 = 42).
- `PAUSE_TICKS` (60) e `STOP_TICKS` (180) são a pausa e o tempo do disco parado em ticks. `NUDGE_SPEED` é um toque fraco, de 30 por segundo: com o atrito do gelo, o disco para outra vez em pouco mais de um segundo. `PADDLE_STARTS` são os sítios onde os tacos começam e voltam no serviço. `IDLE` são duas intenções paradas, e `BESIDE_GOAL_Y` = 100 é a parede acima da boca.

### Arranque e velocidade

**Problema:** o estado inicial tem de estar certo, e o taco tem de andar à sua velocidade, sem ser mais rápido na diagonal.

```python
    def test_starts_with_paddles_apart_and_the_puck_in_the_centre(self) -> None:
        state = HockeySimulation().initial_state()
        left, right = state.paddles
        self.assertEqual(state.tick, 0)
        self.assertEqual((left.x, right.x), (PADDLE_START_INSET, ARENA_WIDTH - PADDLE_START_INSET))
        self.assertEqual((state.puck.x, state.puck.y), (ARENA_WIDTH / 2, ARENA_HEIGHT / 2))
        self.assertEqual(state.score, (0, 0))

    def test_full_stick_moves_at_paddle_speed(self) -> None:
        state = _run(HockeySimulation(), QUARTER_SECOND_TICKS, PlayerIntent(move_y=1.0))
        self.assertAlmostEqual(state.paddles[0].y, ARENA_HEIGHT / 2 + PADDLE_SPEED / 4, places=3)

    def test_diagonal_is_no_faster_than_straight(self) -> None:
        state = _run(HockeySimulation(), QUARTER_SECOND_TICKS, PlayerIntent(move_x=1.0, move_y=1.0))
        paddle = state.paddles[0]
        distance = math.hypot(paddle.x - PADDLE_START_INSET, paddle.y - ARENA_HEIGHT / 2)
        self.assertAlmostEqual(distance, PADDLE_SPEED / 4, places=3)

    def test_half_stick_keeps_half_speed(self) -> None:
        state = _run(HockeySimulation(), QUARTER_SECOND_TICKS, PlayerIntent(move_y=0.5))
        self.assertAlmostEqual(state.paddles[0].y, ARENA_HEIGHT / 2 + PADDLE_SPEED / 8, places=3)
```

- O estado inicial é o tick 0, com os tacos nas suas metades, o disco ao centro e o marcador a zero.
- Com o eixo no máximo durante um quarto de segundo, o taco anda um quarto da velocidade: 100 unidades. A comparação é aproximada (3 casas) porque são 15 somas de `float`.
- Na diagonal, a distância percorrida (`hypot` do deslocamento) também tem de ser 100. **Este teste falhou primeiro**, com 141: o taco andava √2 mais depressa na diagonal. Só depois entrou a correção no `Paddle.update`.
- Meio eixo dá meia velocidade (50 unidades num quarto de segundo): a correção da diagonal só atua quando o vetor passa de comprimento 1, e não estraga um stick analógico a meio.

### A regra da metade

**Problema:** o taco nunca pode sair da sua metade nem entrar na parede, e encostado a ela não pode tremer.

```python
    def test_paddles_never_leave_their_half(self) -> None:
        simulation = HockeySimulation()
        state = _run(
            simulation, LONG_PUSH_TICKS,
            PlayerIntent(move_x=1.0, move_y=1.0), PlayerIntent(move_x=-1.0, move_y=-1.0),
        )
        left, right = state.paddles
        self.assertEqual(left.x, ARENA_WIDTH / 2 - PADDLE_REACH)
        self.assertEqual(left.y, ARENA_HEIGHT - PADDLE_REACH)
        self.assertEqual(right.x, ARENA_WIDTH / 2 + PADDLE_REACH)
        self.assertEqual(right.y, PADDLE_REACH)

    def test_paddle_against_an_edge_stops(self) -> None:
        simulation = HockeySimulation()
        intent = PlayerIntent(move_x=-1.0)
        before = _run(simulation, LONG_PUSH_TICKS, intent).paddles[0]
        after = simulation.update(LONG_PUSH_TICKS + 1, (intent, PlayerIntent()), DT).paddles[0]
        self.assertEqual(before.x, PADDLE_REACH)
        self.assertEqual(after, before)
```

- Os dois tacos empurram 5 s em diagonal contra o meio da arena, cada um para o seu canto. No fim estão exatamente no limite: a linha do meio menos (ou mais) a margem (`PADDLE_REACH`, o raio mais 1), e a borda de cima ou de baixo. A comparação é exata porque o `confine` põe o valor do limite, sem arredondamento.
- O segundo teste encosta o primeiro taco à parede esquerda e corre mais um tick a empurrar: o taco não se mexe. **A primeira versão deste teste estava mal escrita**: usava o `initial_state()` como "fotografia de agora", o que só funcionava por acaso (o método fotografa os corpos no momento em que é chamado). Foi reescrita para comparar dois ticks seguidos.
- **Este teste falhou com o taco redondo**, sem nenhuma mudança no teste. O taco encostado tremia: 30,000000000000004 num tick, 30,0 no seguinte. A física fazia-o entrar na parede e empurrava-o para fora (`simulation.md`, `_stop_at_edge`). O teste ficou igual, e a correção foi no código.

### O taco não roda

**Problema:** o taco é redondo, por isso rodar não pode mudar nada nele.

```python
    def test_a_round_paddle_ignores_turning(self) -> None:
        simulation = HockeySimulation()
        start = simulation.initial_state().paddles[0]
        state = _run(simulation, QUARTER_SECOND_TICKS, PlayerIntent(turn=1.0))
        self.assertEqual(state.paddles[0], start)
```

- Um quarto de segundo a carregar no E (rodar no máximo) não muda nada no estado do taco. Até à #14 o estado levava o ângulo, e o teste via as duas coisas; agora só leva o centro, por isso vê a posição. Um ângulo que mudasse dentro da simulação não se veria em lado nenhum: o taco é um círculo, desenha-se igual e choca igual.
- **Este teste falhou primeiro**: antes da correção, o taco rodava 45° (π/4) nesse tempo. Só depois o `Paddle.update` deixou de ler o `turn`.
- Substitui o teste antigo da rotação, que confirmava a velocidade de rotação e o ângulo em [-π, π]. Com o taco redondo, rodar deixou de fazer parte do hóquei.

### Os choques do disco

**Problema:** confirmar, no jogo inteiro e não só na física, que o taco bate no disco e que as paredes o seguram, com os eventos certos.

```python
    def test_a_paddle_pushed_at_the_puck_hits_it_away(self) -> None:
        _, state = _hit_the_puck(self, HockeySimulation())
        self.assertGreater(state.puck.vx, 0.0)

    def test_the_puck_bounces_off_the_walls_and_stays_in_the_arena(self) -> None:
        near, far = SHOT_START_INSET, ARENA_WIDTH - SHOT_START_INSET
        shots = (  # the six pieces of wall, then the four posts, where half the puck meets a piece's end
            ("top", ARENA_WIDTH / 4, near, 0.0, -SHOT_SPEED),
            ("bottom", ARENA_WIDTH / 4, ARENA_HEIGHT - near, 0.0, SHOT_SPEED),
            ("left, above the mouth", near, BESIDE_GOAL_Y, -SHOT_SPEED, 0.0),
            ("left, below the mouth", near, ARENA_HEIGHT - BESIDE_GOAL_Y, -SHOT_SPEED, 0.0),
            ("right, above the mouth", far, BESIDE_GOAL_Y, SHOT_SPEED, 0.0),
            ("right, below the mouth", far, ARENA_HEIGHT - BESIDE_GOAL_Y, SHOT_SPEED, 0.0),
            ("left, top post", near, GOAL_TOP, -SHOT_SPEED, 0.0),
            ("left, bottom post", near, ARENA_HEIGHT - GOAL_TOP, -SHOT_SPEED, 0.0),
            ("right, top post", far, GOAL_TOP, SHOT_SPEED, 0.0),
            ("right, bottom post", far, ARENA_HEIGHT - GOAL_TOP, SHOT_SPEED, 0.0),
        )
        for wall, x, y, vx, vy in shots:
            with self.subTest(wall=wall):
                simulation = HockeySimulation()
                _place_puck(simulation, x, y, vx, vy)
                state = simulation.initial_state()
                events = HockeyEvent(0)
                for tick in range(1, QUARTER_SECOND_TICKS + 1):
                    state = simulation.update(tick, IDLE, DT)
                    events |= state.events
                    self.assertTrue(_on_the_ice(state.puck))
                self.assertIn(HockeyEvent.PUCK_HIT_WALL, events)
                self.assertNotIn(HockeyEvent.GOAL, events)
                self.assertLess(state.puck.vx * vx + state.puck.vy * vy, 0.0)  # it came back off the wall
```

- **O taco bate:** no tick do choque há o evento `PUCK_HIT_PADDLE`, e o disco já vai para a direita. Medido à parte: sai a 690,9 por segundo, o valor da fórmula do impulso.
- **As paredes seguram, todas:** a pista tem seis pedaços de parede (em cima, em baixo, e dois de cada lado, acima e abaixo da boca) e quatro postes, as pontas dos pedaços junto às bocas. O teste remata o disco a 600 por segundo contra cada um, de 50 de distância, cada remate numa partida nova. Nos postes, o disco vai à altura da ponta, com metade dele a bater na parede.
- Em cada remate, durante um quarto de segundo e em todos os ticks, o disco fica dentro da pista (`_on_the_ice`). Há o evento `PUCK_HIT_WALL`, não há golo, e no fim o disco vem para trás.
- **"Vem para trás" para qualquer direção.** O produto escalar da velocidade final com a do remate (`vx` × `vx` final + `vy` × `vy` final) é negativo quando as duas apontam para lados opostos. Assim, a mesma linha serve os remates na horizontal e na vertical.
- **A versão antiga deste teste falhou com as balizas, e devia.** Batia no disco ao centro e deixava-o seguir a direito durante 5 s. Com a pista fechada, o disco ressaltava na parede da direita; com a boca aberta, entra na baliza, que é o que deve acontecer. A primeira versão nova só rematava contra um dos pedaços, e cobria menos do que a antiga, que passava 5 s a ressaltar pela pista toda. A versão de agora remata contra cada pedaço e cada poste, um a um. O nome e a intenção ficaram iguais.
- Já antes, a primeira versão deste teste falhava por outra razão: o disco andava em linha reta entre os dois tacos e nunca chegava a uma parede. Nos dois casos, a física estava certa, e era o teste que não provocava o que queria verificar.

### Os power-ups

**Problema:** confirmar que o taco acelerado volta ao normal, que o power-up aparece a tempo, que o disco o apanha e o programa corre, que todos os programas do jogo funcionam numa partida, e que ninguém apanha um power-up antes de bater no disco.

```python
    def test_a_boost_speeds_the_paddle_up_until_it_runs_out(self) -> None:
        paddle = Paddle(PADDLE_START_INSET, 0.0, ARENA_WIDTH / 2)
        paddle.boost(BOOST, BOOST_SECONDS)
        down = PlayerIntent(move_y=1.0)
        paddle.update(down, DT)
        self.assertAlmostEqual(paddle.body.vy, PADDLE_SPEED * BOOST)
        for _ in range(round(BOOST_SECONDS * TICK_RATE) + 2):
            paddle.update(down, DT)
        self.assertAlmostEqual(paddle.body.vy, PADDLE_SPEED)
```

- O taco a 1,5 vezes durante meio segundo anda a 600 em vez de 400. Ao fim de meio segundo (mais dois ticks de folga, porque somar 1/60 trinta vezes não dá exatamente 0,5), volta aos 400.

**Problema:** um power-up tem de aparecer quando o período passa, e quando o disco o apanha tem de acontecer o que o programa dele diz.

```python
    def test_a_power_up_appears_once_its_period_has_passed(self) -> None:
        simulation = HockeySimulation(PowerUpSchedule(POWERUPS.kinds, (ON_THE_PUCK_PATH,), SOON))
        idle = (PlayerIntent(), PlayerIntent())
        before = simulation.update(1, idle, DT)
        state = before
        for tick in range(2, round(SOON * TICK_RATE) + 2):
            state = simulation.update(tick, idle, DT)
        self.assertEqual(before.powerup.kind, NO_POWERUP)
        self.assertEqual((state.powerup.kind, state.powerup.x, state.powerup.y), (1, *ON_THE_PUCK_PATH))

    def test_the_puck_takes_the_power_up_and_its_program_runs(self) -> None:
        boost = next(kind for kind in POWERUPS.kinds if kind.name == "boost")
        simulation = HockeySimulation(PowerUpSchedule((boost,), (ON_THE_PUCK_PATH,), SOON))
        hit_tick, hit = _hit_the_puck(self, simulation)
        speed_after_hit = math.hypot(hit.puck.vx, hit.puck.vy)
        idle = (PlayerIntent(), PlayerIntent())
        for tick in range(hit_tick + 1, hit_tick + TICK_RATE):
            state = simulation.update(tick, idle, DT)
            if HockeyEvent.POWERUP_TAKEN in state.events:
                break
        else:
            self.fail("the puck never took the power-up")
        self.assertEqual(state.powerup.kind, NO_POWERUP)
        self.assertGreater(math.hypot(state.puck.vx, state.puck.vy), speed_after_hit * BOOST * 0.95)
```

- Os testes passam à simulação um calendário próprio (`PowerUpSchedule`): um só sítio, à direita do centro, no caminho por onde o taco manda o disco, e meio segundo de espera. Não dependem do ficheiro do jogo.
- **Aparecer:** no primeiro tick o gelo está vazio; ao fim de meio segundo há um power-up do tipo 1 no sítio pedido.
- **Apanhar:** bate-se no disco como nos testes dos choques, e o disco, a caminho da direita, passa pelo power-up. Nesse tick há o evento `POWERUP_TAKEN`, o gelo fica vazio, e o disco vai 1,5 vezes mais depressa do que saiu do taco (com 5% de folga para o atrito do gelo). O `for ... else` corre o `else` só se o ciclo acabar sem `break`: aqui, se o disco nunca apanhar o power-up.

**Problema:** todos os power-ups do ficheiro do jogo têm de correr sem erro, e ninguém pode apanhar um antes de o disco ser tocado.

```python
    def test_every_power_up_in_the_game_file_runs_in_a_match(self) -> None:
        idle = (PlayerIntent(), PlayerIntent())
        for kind in POWERUPS.kinds:
            with self.subTest(kind.name):
                simulation = HockeySimulation(PowerUpSchedule((kind,), (ON_THE_PUCK_PATH,), SOON))
                hit_tick, _ = _hit_the_puck(self, simulation)
                taken = HockeyEvent(0)
                for tick in range(hit_tick + 1, hit_tick + TICK_RATE):
                    taken |= simulation.update(tick, idle, DT).events
                self.assertIn(HockeyEvent.POWERUP_TAKEN, taken)

    def test_nobody_takes_a_power_up_before_the_puck_is_hit(self) -> None:
        on_the_puck = (ARENA_WIDTH / 2, ARENA_HEIGHT / 2)
        simulation = HockeySimulation(PowerUpSchedule(POWERUPS.kinds, (on_the_puck,), SOON))
        state = _run(simulation, round(SOON * TICK_RATE) * 2, PlayerIntent())
        self.assertNotEqual(state.powerup.kind, NO_POWERUP)
```

- **Todos os programas do jogo:** cada um dos quatro tipos do `powerups.json` é apanhado numa partida e o seu programa corre sem erro. É aqui que um programa com valores errados (um jogador que não existe, uma escala negativa) seria apanhado.
- **Sem dono, não se apanha:** o power-up aparece em cima do disco parado, e como ninguém lhe bateu, continua lá.

### O marcador e o fim da partida

**Problema:** o marcador e o resultado são da base, mas é o `_snapshot` do hóquei que os põe no estado. Se o hóquei pusesse lá zeros, o outro PC nunca saberia que a partida acabou.

```python
    def test_the_state_shows_the_score_and_the_end_of_the_match(self) -> None:
        simulation = HockeySimulation()
        simulation._award_point(1)
        self.assertEqual(simulation.update(1, (PlayerIntent(), PlayerIntent()), DT).score, (0, 1))
        for _ in range(GOALS_TO_WIN - 1):
            simulation._award_point(1)
        state = simulation.update(2, (PlayerIntent(move_x=1.0), PlayerIntent()), DT)
        self.assertEqual((state.score, state.outcome), ((0, GOALS_TO_WIN), WON_BY[1]))
        self.assertEqual(state.paddles[0].x, PADDLE_START_INSET)  # the match is over: nothing moves
```

- O teste dá os pontos com a operação da base, `_award_point`, sem rematar, para verificar só o caminho do marcador até ao estado. Os golos a sério testam-se na classe `GoalTest`, abaixo.
- Um ponto do lugar 1 tem de aparecer no estado seguinte como 0–1.
- Com `GOALS_TO_WIN` pontos (5), o estado tem de dizer que o lugar 1 ganhou. No mesmo tick, o jogador da esquerda empurra o stick, e o taco não se mexe: a partida acabou e o `_play` já não corre.
- É o teste que apanha um `_snapshot` que se esqueça do marcador ou do resultado. Os testes da base (`test_minigame.md`) não o apanham, porque usam um minijogo de teste.

### Erros e integração

**Problema:** o hóquei tem de recusar intenções a mais ou a menos e de funcionar dentro do game loop verdadeiro.

```python
    def test_wrong_number_of_intents_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            HockeySimulation().update(1, (PlayerIntent(),), DT)

    def test_runs_in_the_game_loop(self) -> None:
        loop = GameLoop(HockeySimulation(), (IdleController(), IdleController()), FixedStep())
        for _ in range(TICK_RATE):
            loop.advance(NANOSECONDS_PER_SECOND // TICK_RATE)
        self.assertEqual(loop.current.tick, TICK_RATE)
```

- Uma só intenção para um jogo de dois dá `ValueError`, em vez de um taco ficar sem jogador. Quem verifica é a base, e a base já tem o seu teste (`test_one_intent_per_seat`). Este fica para provar que o hóquei passa mesmo pelo `update` da base.
- O último teste junta as peças: a simulação verdadeira dentro do `GameLoop` verdadeiro. Um segundo de frames a 60 Hz dá 60 ticks. É também aqui que o pyright verifica que o `HockeySimulation` cumpre o contrato `Simulation[HockeyState]`.

### Os golos, a pausa e o serviço (`GoalTest`)

**Problema:** confirmar as regras do ADR 0022: o golo só com o disco inteiro na baliza e para o outro lugar, mesmo num autogolo, a pausa em que nada se mexe, o serviço de quem sofreu no tick certo, o golo da vitória sem serviço, e o disco parado servido outra vez. Estes testes avançam com o `dt` do loop (`LOOP_DT`, acima), para os ticks contados serem os do jogo.

```python
class GoalTest(unittest.TestCase):
    def test_a_puck_wholly_in_a_goal_is_a_point_to_the_other_seat(self) -> None:
        for into, score in ((0, (0, 1)), (1, (1, 0))):
            with self.subTest(into=into):
                _, state = _shoot(self, HockeySimulation(), into)
                self.assertEqual(state.score, score)
                self.assertEqual(goal_holding_puck(state.puck.x), into)
                self.assertEqual((state.puck.vx, state.puck.vy), (0.0, 0.0))  # the net stops it

    def test_a_puck_on_the_goal_line_is_not_yet_in(self) -> None:
        self.assertIsNone(goal_holding_puck(-PUCK_RADIUS))
        self.assertIsNone(goal_holding_puck(ARENA_WIDTH + PUCK_RADIUS))
        self.assertEqual(goal_holding_puck(-PUCK_RADIUS - EDGE_TOLERANCE), 0)
        self.assertEqual(goal_holding_puck(ARENA_WIDTH + PUCK_RADIUS + EDGE_TOLERANCE), 1)
```

- **Golo para o outro lugar, nas duas balizas:** um remate na baliza do lugar 0 dá 0–1, e na do lugar 1 dá 1–0. No tick do golo, o disco está todo dentro da baliza e parado: a rede parou-o. O `subTest` corre as duas balizas como dois casos, e um falhanço diz qual foi.
- **O disco na linha ainda não é golo:** com o centro exatamente a um raio para lá da linha, metade do disco ainda toca a linha, e não conta. Um milionésimo mais à frente, conta. São os dois lados da fronteira, nas duas balizas.

**Problema:** um golo conta sempre para quem não defende aquela baliza, mesmo sendo autogolo; depois dele o mundo para, serve quem sofreu, e uma pausa de zero também serve no tick seguinte.

```python
    def test_a_puck_knocked_into_its_own_goal_is_a_point_to_the_other_seat(self) -> None:
        _, state = _own_goal(self, HockeySimulation())
        self.assertEqual(state.score, (0, 1))  # the left paddle hit it last, and the right seat scores

    def test_after_a_goal_the_world_stands_still_then_the_seat_that_conceded_serves(self) -> None:
        pushing = (PlayerIntent(move_x=1.0, move_y=1.0), PlayerIntent(move_x=-1.0, move_y=-1.0))
        for into, served_x in ((0, SERVE_INSET), (1, ARENA_WIDTH - SERVE_INSET)):
            with self.subTest(into=into):
                simulation = HockeySimulation()
                goal_tick, goal = _shoot(self, simulation, into)
                for tick in range(goal_tick + 1, goal_tick + PAUSE_TICKS):
                    state = simulation.update(tick, pushing, LOOP_DT)
                    self.assertEqual((state.puck, state.paddles), (goal.puck, goal.paddles))
                served = simulation.update(goal_tick + PAUSE_TICKS, pushing, LOOP_DT)
                self.assertIn(HockeyEvent.SERVE, served.events)
                puck = served.puck
                self.assertEqual((puck.x, puck.y, puck.vx, puck.vy), (served_x, ARENA_HEIGHT / 2, 0.0, 0.0))
                self.assertEqual(tuple((paddle.x, paddle.y) for paddle in served.paddles), PADDLE_STARTS)
                after = simulation.update(goal_tick + PAUSE_TICKS + 1, pushing, LOOP_DT)
                self.assertGreater(after.paddles[0].x, PADDLE_START_INSET)  # the sticks work again

    def test_a_pause_of_zero_still_serves_on_the_next_tick(self) -> None:
        with mock.patch("party.minigames.hockey.simulation.GOAL_PAUSE", 0.0):
            simulation = HockeySimulation()
            goal_tick, _ = _shoot(self, simulation, into=0)
            served = simulation.update(goal_tick + 1, IDLE, LOOP_DT)
        self.assertIn(HockeyEvent.SERVE, served.events)
        self.assertEqual(served.score, (0, 1))  # one goal, not one a tick
```

- **Autogolo:** o taco da esquerda empurra para trás um disco parado à frente da sua própria baliza. O último a tocar-lhe foi o lugar 0, e o ponto vai na mesma para o lugar 1: quem decide é a baliza, e não o último toque.
- **A pausa, nas duas balizas:** depois de um golo, os dois jogadores empurram os sticks com força. Durante a pausa, em cada tick, o disco e os tacos estão exatamente como no tick do golo: as intenções não chegam a nada.
- **O serviço, no tick certo:** no tick do golo mais 60, nem antes nem depois, o estado traz o evento `SERVE`. Serve quem sofreu: num golo na baliza da esquerda, o disco fica parado a 200 da linha da esquerda; na da direita, a 200 da linha da direita (x = 600). Os dois tacos voltam ao sítio onde a partida começou (`PADDLE_STARTS`).
- **E o jogo continua:** no tick a seguir, o taco da esquerda já obedece ao stick.
- **Uma pausa de 0 s.** O `mock.patch` troca o valor de `GOAL_PAUSE` por 0 dentro do `with` e repõe-no à saída. É assim que um teste experimenta uma afinação sem mexer no ficheiro do jogo. O serviço vem logo no tick a seguir ao golo, e o marcador fica em 0–1. Sem o mínimo de um tick do `_ticks`, o disco ficava parado na baliza e dava um golo por tick.

**Problema:** o golo da vitória tem de acabar a partida com o disco deixado na baliza, sem serviço depois.

```python
    def test_the_winning_goal_ends_the_match_with_the_puck_left_in_the_goal(self) -> None:
        simulation = HockeySimulation()
        tick = 0
        for _ in range(GOALS_TO_WIN - 1):
            goal_tick, _ = _shoot(self, simulation, into=1, first_tick=tick + 1)
            tick = goal_tick + PAUSE_TICKS
            self.assertIn(HockeyEvent.SERVE, _wait(simulation, goal_tick + 1, tick).events)
        tick, won = _shoot(self, simulation, into=1, first_tick=tick + 1)
        self.assertEqual((won.score, won.outcome), ((GOALS_TO_WIN, 0), WON_BY[0]))
        later = _wait(simulation, tick + 1, tick + 2 * PAUSE_TICKS)
        self.assertEqual(later.puck, won.puck)  # no serve: the puck stays in the goal
        self.assertEqual(goal_holding_puck(later.puck.x), 1)
```

- Joga-se uma partida inteira de golos: quatro remates na baliza do lugar 1, cada um seguido da pausa, e o quinto, o da vitória.
- Depois de cada um dos quatro primeiros, o serviço chega exatamente 60 ticks depois do golo, com o evento `SERVE`, e o remate seguinte parte do tick a seguir.
- No tick do quinto golo, o estado diz 5–0 e que o lugar 0 ganhou.
- **Sem serviço:** durante o dobro da pausa a seguir, o disco fica exatamente onde estava, dentro da baliza. A base deixou de chamar o `_play`, e o golo da vitória não marcou pausa.

**Problema:** um disco parado, ou que ninguém toca, tem de ser servido de novo ao fim de 3 s ao jogador do lado onde está, e um serviço não pode deixar power-ups apanhados nem tacos acelerados.

```python
    def test_a_stopped_puck_is_served_again_to_the_seat_whose_half_it_is_in(self) -> None:
        for seat, stopped_x, served_x in (
            (0, ARENA_WIDTH / 2 - STOPPED_OFF_CENTRE, SERVE_INSET),
            (1, ARENA_WIDTH / 2 + STOPPED_OFF_CENTRE, ARENA_WIDTH - SERVE_INSET),
        ):
            with self.subTest(seat=seat):
                simulation = HockeySimulation()
                _place_puck(simulation, stopped_x, ARENA_HEIGHT / 2, 0.0)
                waiting = _wait(simulation, 1, STOP_TICKS - 1)
                self.assertEqual(waiting.puck.x, stopped_x)  # it waits for a paddle first
                served = simulation.update(STOP_TICKS, IDLE, LOOP_DT)
                self.assertIn(HockeyEvent.SERVE, served.events)
                self.assertEqual((served.puck.x, served.puck.y), (served_x, ARENA_HEIGHT / 2))

    def test_a_puck_that_moves_again_waits_the_whole_time_once_more(self) -> None:
        simulation = HockeySimulation()
        stopped_x = ARENA_WIDTH / 2 - STOPPED_OFF_CENTRE
        _place_puck(simulation, stopped_x, ARENA_HEIGHT / 2, 0.0)
        _wait(simulation, 1, STOP_TICKS - 1)  # one tick short of a serve
        _place_puck(simulation, stopped_x, ARENA_HEIGHT / 2, -NUDGE_SPEED)  # a nudge towards its own goal
        for tick in range(STOP_TICKS, 2 * STOP_TICKS):
            self.assertNotIn(HockeyEvent.SERVE, simulation.update(tick, IDLE, LOOP_DT).events)

    def test_the_opening_puck_left_alone_counts_as_the_right_seats(self) -> None:
        state = _wait(HockeySimulation(), 1, STOP_TICKS)
        self.assertIn(HockeyEvent.SERVE, state.events)
        self.assertEqual((state.puck.x, state.puck.y), (ARENA_WIDTH - SERVE_INSET, ARENA_HEIGHT / 2))

    def test_after_a_serve_nobody_takes_a_power_up_before_the_next_hit(self) -> None:
        serve_spot = (SERVE_INSET, ARENA_HEIGHT / 2)  # where the left seat serves from
        simulation = HockeySimulation(PowerUpSchedule(POWERUPS.kinds, (serve_spot,), SOON))
        goal_tick, _ = _own_goal(self, simulation)  # the left paddle hit the puck last, and its seat serves
        served_tick = goal_tick + PAUSE_TICKS
        state = _wait(simulation, goal_tick + 1, served_tick)
        taken = HockeyEvent(0)
        for tick in range(served_tick + 1, served_tick + STOP_TICKS):
            state = simulation.update(tick, IDLE, LOOP_DT)
            taken |= state.events
        self.assertNotEqual(state.powerup.kind, NO_POWERUP)  # it appeared under the served puck
        self.assertNotIn(HockeyEvent.POWERUP_TAKEN, taken)

    def test_a_serve_puts_the_paddles_back_at_their_normal_speed(self) -> None:
        simulation = HockeySimulation()
        simulation._paddles[0].boost(BOOST, BOOST_SECONDS)  # as a power-up's program does
        goal_tick, _ = _shoot(self, simulation, into=0)
        served_tick = goal_tick + PAUSE_TICKS
        _wait(simulation, goal_tick + 1, served_tick)  # the boost would still have time left
        down = (PlayerIntent(move_y=1.0), PlayerIntent())
        moved = simulation.update(served_tick + 1, down, LOOP_DT).paddles[0]
        self.assertAlmostEqual(moved.y - ARENA_HEIGHT / 2, PADDLE_SPEED * LOOP_DT)
```

- **O disco parado espera, e depois é servido:** o disco fica parado a 100 da linha do meio, de cada lado, sem ninguém lhe tocar. Até ao tick 179 continua no mesmo sítio; no tick 180 (3 s certos), o estado traz o evento `SERVE`, e o disco está no ponto de serviço do lado onde estava.
- **Um disco que volta a mexer-se espera tudo outra vez.** O disco fica parado 179 ticks, um antes do serviço, e leva então um toque de 30 por segundo para o lado da sua baliza. Desliza pouco mais de um segundo e para outra vez. Nos 180 ticks a seguir ao toque não há serviço, porque o contador voltou a zero quando o disco se mexeu. Sem esse zero, o serviço vinha no primeiro tick em que o disco voltasse a estar parado.
- **A abertura:** sem ninguém tocar no disco do centro, ao tick 180 ele é servido ao lugar 1. É o caso da linha do meio, que conta como do lado direito.
- **Depois do serviço, ninguém apanha um power-up sem tocar no disco.** O calendário do teste põe o power-up no ponto de serviço do lugar 0. Num autogolo, o lugar 0 foi o último a tocar no disco e é ele que serve. O power-up aparece debaixo do disco servido e fica lá até ao fim do teste, sem o evento `POWERUP_TAKEN`: o `_serve` apagou o último toque (`_hitter`). O teste acaba antes dos 3 s, para o disco parado não ser servido outra vez.
- **O serviço acaba os power-ups dos tacos.** O taco da esquerda recebe um boost de 1,5 vezes por 0,5 s, como o programa de um power-up faria, e logo a seguir há um golo. O remate leva pouco mais de um décimo de segundo, e o relógio do boost para durante a pausa, por isso ainda sobrava efeito. No primeiro tick depois do serviço, o taco anda à velocidade normal: em um tick, desce `PADDLE_SPEED` vezes o `dt`, e não 1,5 vezes isso.

### Quem espera pelo serviço (`WaitingServerTest`, #42)

**Problema:** o anel do serviço e o som do serviço precisam de saber, a partir de um estado só, se o disco está à espera de um serviço e de quem. Tem de funcionar no convidado, que recebe os estados pela rede e pode perder o do serviço.

```python
class WaitingServerTest(unittest.TestCase):
    """`waiting_server`: the serve read from a state alone, for the renderer's ring and the sound."""

    def test_after_a_goal_the_puck_waits_for_the_seat_that_conceded_until_a_hit(self) -> None:
        for into in (0, 1):
            with self.subTest(into=into):
                simulation = HockeySimulation()
                goal_tick, goal = _shoot(self, simulation, into)
                self.assertIsNone(waiting_server(goal.puck))  # in the goal, during the pause
                served_tick = goal_tick + PAUSE_TICKS
                served = _wait(simulation, goal_tick + 1, served_tick)
                self.assertEqual(waiting_server(served.puck), into)
                still = _wait(simulation, served_tick + 1, served_tick + QUARTER_SECOND_TICKS)
                self.assertEqual(waiting_server(still.puck), into)  # nothing moves it but a hit
                spot_x, _ = serve_spot(into)
                _place_puck(simulation, spot_x, ARENA_HEIGHT / 2, NUDGE_SPEED)  # as a hit leaves it
                hit = simulation.update(served_tick + QUARTER_SECOND_TICKS + 1, IDLE, LOOP_DT)
                self.assertIsNone(waiting_server(hit.puck))

    def test_each_seat_serves_from_in_front_of_its_own_paddle(self) -> None:
        self.assertEqual(serve_spot(0), (SERVE_INSET, ARENA_HEIGHT / 2))
        self.assertEqual(serve_spot(1), (ARENA_WIDTH - SERVE_INSET, ARENA_HEIGHT / 2))
```

- **Um golo em cada baliza.** Durante a pausa, o disco está na baliza e ninguém espera. No tick do serviço, espera quem sofreu o golo (`into`), e continua a esperar um quarto de segundo depois, porque só um toque o tira dali.
- **O toque acaba a espera.** O teste põe o disco a andar devagar a partir do ponto de serviço, como um toque o deixaria, e no tick seguinte já ninguém espera.
- **O ponto de cada lado:** a `SERVE_INSET` da linha de golo de quem serve, à altura do meio. É o `serve_spot`, que o `_serve` da simulação e o `waiting_server` partilham. Um ponto escrito em dois sítios podia divergir.

**Problema:** só um disco parado num ponto de serviço espera. Um disco parado noutro sítio, ou a passar por um ponto de serviço, não pode acender o anel nem soar.

```python
    def test_the_opening_puck_and_a_puck_stopped_elsewhere_wait_for_no_serve(self) -> None:
        self.assertIsNone(waiting_server(HockeySimulation().initial_state().puck))  # on the centre line
        x, y = serve_spot(0)
        self.assertIsNone(waiting_server(PuckState(x + STOPPED_OFF_CENTRE, y, 0.0, 0.0)))

    def test_a_puck_sliding_through_a_serve_spot_does_not_wait(self) -> None:
        x, y = serve_spot(1)
        self.assertIsNone(waiting_server(PuckState(x, y, NUDGE_SPEED, 0.0)))
        self.assertIsNone(waiting_server(PuckState(x, y, 0.0, -NUDGE_SPEED)))
```

- O disco do arranque está parado, mas no centro: não é um serviço.
- Um disco parado a 100 do ponto de serviço também não.
- Um disco exatamente no ponto, mas a andar (em x ou em y), também não: está só a passar.

**Problema:** o convidado recebe os estados com números de 32 bits (ADR 0027), e o ponto de serviço tem de continuar a reconhecer-se depois da viagem. Um ponto que não seja exato em 32 bits volta ligeiramente ao lado.

```python
    def test_the_guest_sees_the_wait_in_a_state_that_crossed_the_network(self) -> None:
        simulation = HockeySimulation()
        goal_tick, _ = _shoot(self, simulation, into=1)
        served = _wait(simulation, goal_tick + 1, goal_tick + PAUSE_TICKS)
        received = HockeyState.unpack(served.pack())  # 32-bit floats on the wire
        self.assertEqual(waiting_server(received.puck), 1)

    def test_a_serve_spot_rounded_on_the_way_still_waits_and_a_puck_past_the_tolerance_does_not(self) -> None:
        x, y = serve_spot(0)
        rounded = SERVE_SPOT_TOLERANCE / 2  # a spot not exact in 32 bits would come back this close
        self.assertEqual(waiting_server(PuckState(x + rounded, y - rounded, 0.0, 0.0)), 0)
        self.assertIsNone(waiting_server(PuckState(x + 2 * SERVE_SPOT_TOLERANCE, y, 0.0, 0.0)))
```

- **O estado que atravessou a rede:** o `pack` e o `unpack` são os do codec do hóquei ([`state.md`](../party/minigames/hockey/state.md)). O estado do serviço, depois de ida e volta, ainda espera pelo lugar 1.
- **A tolerância.** Hoje os dois pontos são exatos em 32 bits, e o primeiro teste passava mesmo sem tolerância. O segundo prova o caso que a justifica: um ponto a metade da tolerância ainda espera; um a duas vezes a tolerância já não. A tolerância (0,01 unidades) é defensiva, para outro ponto de serviço que um dia não seja exato.
- A velocidade não tem tolerância: o `_serve` põe-na a 0,0, e 0,0 é exato em 32 bits.

## O que dizer na defesa

- "A simulação do hóquei testa-se sem janela: dão-se intenções e lê-se o estado. Os choques testam-se jogando: empurra-se o taco contra o disco e verifica-se o evento e a velocidade."
- "O disco ressalta em cada pedaço de parede e em cada poste, e fica dentro da pista: as paredes funcionam com o mesmo impulso dos tacos."
- "Os golos testam-se rematando: põe-se o disco a andar para uma baliza e espera-se pelo evento. Depois verifica-se o marcador, mesmo num autogolo, a pausa em que nada se mexe, o serviço de quem sofreu no tick exato, e que o golo da vitória deixa o mundo parado."
- "A espera pelo serviço lê-se do disco, parado num ponto de serviço, e não do evento do tick do serviço. Os testes provam-na depois de um golo, até ao toque, e num estado que passou pela rede, onde o evento se pode perder."

## Perguntas que o docente pode fazer

1. **Como é que testam a física do taco sem janela?** A simulação é Python puro: dá-se-lhe intenções e lê-se o estado. Não há pygame em nenhum destes testes.
2. **Porque é que umas comparações são exatas e outras aproximadas?** As posições no limite são exatas porque o `confine` escreve o valor do limite. As que resultam de somar velocidades em vários ticks acumulam arredondamento, e comparam-se com tolerância.
3. **Que erro tiveram nestes testes?** Um teste dependia de um efeito secundário do `initial_state()` e passava por acaso. Foi reescrito para comparar dois ticks seguidos. Outro, o das paredes, nunca chegava a uma parede, porque o disco fazia pingue-pongue entre os tacos; passou a tirar um taco do caminho. Com o taco redondo, o teste do taco encostado à parede apanhou um tremor de arredondamento, e a correção foi no código, não no teste.
4. **Como testam os choques no jogo, se o disco começa parado?** Joga-se como um jogador: empurra-se o taco contra o disco e espera-se pelo evento do choque.
5. **Como testam os power-ups sem esperar pelo calendário do jogo?** A simulação aceita um calendário próprio: os testes põem um power-up no caminho do disco ao fim de meio segundo.
6. **Como sabem que o fim da partida chega ao outro PC?** O teste `test_the_state_shows_the_score_and_the_end_of_the_match` dá os pontos da vitória a um lugar e confirma que o estado do hóquei traz o marcador e o resultado. É o estado que vai pela rede.
7. **Porque é que um teste antigo mudou com as balizas?** O teste das paredes deixava o disco seguir a direito para a parede da direita, e com a boca aberta o disco entra na baliza, como deve. Agora remata contra cada um dos seis pedaços de parede e dos quatro postes, um a um, e cobre mais do que o antigo. O nome e a intenção ficaram iguais.
8. **Como testam a pausa sem esperar um segundo de verdade?** A simulação não tem relógio: cada `update` é um tick de 1/60 s. 60 chamadas são um segundo de jogo, e correm em milissegundos.
9. **Porque é que os testes dos golos usam o `dt` do loop e não 1/60?** Porque o `dt` do loop é 1/60 s arredondado a nanossegundos, e é com ele que o jogo corre. Quando a pausa somava segundos, durava 61 ticks no jogo e 60 com 1/60 certo, e um teste com 1/60 escondia isso. Com o `dt` do loop, os testes verificam o tick exato que o jogador vê.
10. **Como sabem que os testes apanham erros?** Estragámos o código de propósito, um erro de cada vez: o ponto para quem tocou por último, o serviço sempre do mesmo lado, o contador do disco parado sem voltar a zero, o serviço sem apagar o último toque, a pausa com um tick a mais, o serviço sem o evento. Em cada caso, pelo menos um teste falhou. A isto chama-se teste de mutação; não vem dos slides.
11. **Porque é que o anel e o som do serviço não leem o evento `SERVE`?** Porque o evento só existe no tick do serviço, e o convidado recebe os estados por UDP, que perde alguns. O disco parado no ponto de serviço está em todos os estados da espera. Um teste prova-o com um estado que passou pelo codec da rede.
12. **Para que serve a tolerância, se os pontos de hoje são exatos?** É defensiva. Um ponto de serviço que não fosse exato em 32 bits voltava da rede um pouco ao lado, e o convidado deixava de ver a espera. O teste mostra o caso: a meia tolerância ainda espera, a duas tolerâncias já não.
13. **Um disco a passar pelo ponto de serviço acende o anel?** Não: o `waiting_server` pede o disco parado. O teste põe-no no ponto com velocidade em x e depois em y, e nos dois casos ninguém espera.
