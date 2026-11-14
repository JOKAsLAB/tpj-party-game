# `tests/test_hockey_simulation.py`

**Em resumo:** estes testes jogam o hóquei sem janela: dão ordens aos tacos e verificam onde as peças vão parar. Confirmam que os tacos andam à velocidade certa e não saem da sua metade, que um taco bate no disco, que o disco ressalta nas paredes sem sair da pista, e que os power-ups aparecem, são apanhados e fazem efeito.

Os testes de `party/minigames/hockey/simulation.py`: posição inicial, velocidade, regra da metade, o taco que não roda, choques do disco, power-ups, o marcador e o fim da partida no estado, número de intenções e um segundo de jogo dentro do `GameLoop`. Correm sem pygame.

## O código, bloco a bloco

### Constantes e auxiliares

```python
DT: float = 1 / TICK_RATE
QUARTER_SECOND_TICKS: int = TICK_RATE // 4
LONG_PUSH_TICKS: int = TICK_RATE * 5  # far longer than crossing the arena takes
PUSH_TICKS: int = TICK_RATE  # a second: the paddle reaches the middle in well under that
EDGE_TOLERANCE: float = 1e-6  # world units; rounding after the overlap is undone
BOOST: float = 1.5
BOOST_SECONDS: float = 0.5
ON_THE_PUCK_PATH: tuple[float, float] = (560.0, ARENA_HEIGHT / 2)  # right of the centre, where a hit sends it
SOON: float = 0.5  # seconds before a power-up appears in these tests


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


class IdleController:
    def poll(self, tick: int, state: HockeyState) -> list[Command]:
        return []
```

- `_run` faz o papel do loop, sem acumulador: corre N ticks com as mesmas intenções e devolve o último estado. Os testes da simulação não dependem do loop.
- 15 ticks são um quarto de segundo; 300 ticks (5 s) chegam para qualquer taco atravessar a arena e ficar encostado.
- `PUSH_TICKS` é um segundo, bem mais do que o taco leva até ao meio. `EDGE_TOLERANCE` é a folga para os arredondamentos quando se verifica que o disco está dentro da pista.
- `_hit_the_puck` empurra o taco esquerdo para a direita até bater no disco, que espera ao centro. O taco redondo alcança-o: bate ao tick 39, a 0,65 s (`simulation.md`). Antes, com o taco retangular, tinha de o rodar um quarto de volta primeiro, porque de pé não chegava ao disco. Devolve o tick do primeiro choque e o estado desse tick; se o choque nunca acontecer, o teste falha com uma mensagem clara (`test.fail`).
- O `IdleController` serve para o último teste, que corre a simulação dentro do `GameLoop` verdadeiro.

### Arranque e velocidade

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

```python
    def test_a_round_paddle_ignores_turning(self) -> None:
        simulation = HockeySimulation()
        start = simulation.initial_state().paddles[0]
        state = _run(simulation, QUARTER_SECOND_TICKS, PlayerIntent(turn=1.0))
        self.assertEqual(state.paddles[0], start)
```

- Um quarto de segundo a carregar no E (rodar no máximo) não muda nada no taco: nem a posição nem o ângulo.
- **Este teste falhou primeiro**: antes da correção, o taco rodava 45° (π/4) nesse tempo. Só depois o `Paddle.update` deixou de ler o `turn`.
- Substitui o teste antigo da rotação, que confirmava a velocidade de rotação e o ângulo em [-π, π]. Com o taco redondo, rodar deixou de fazer parte do hóquei.

### Os choques do disco

**Problema:** confirmar, no jogo inteiro e não só na física, que o taco bate no disco e que as paredes o seguram, com os eventos certos.

```python
    def test_a_paddle_pushed_at_the_puck_hits_it_away(self) -> None:
        _, state = _hit_the_puck(self, HockeySimulation())
        self.assertGreater(state.puck.vx, 0.0)

    def test_the_puck_bounces_off_the_walls_and_stays_in_the_arena(self) -> None:
        simulation = HockeySimulation()
        hit_tick, _ = _hit_the_puck(self, simulation)
        intents = (PlayerIntent(), PlayerIntent(move_y=1.0))  # the right paddle steps out of the way
        events = HockeyEvent(0)
        for tick in range(hit_tick + 1, hit_tick + LONG_PUSH_TICKS):
            state = simulation.update(tick, intents, DT)
            events |= state.events
            puck = state.puck
            self.assertTrue(PUCK_RADIUS - EDGE_TOLERANCE <= puck.x <= ARENA_WIDTH - PUCK_RADIUS + EDGE_TOLERANCE)
            self.assertTrue(PUCK_RADIUS - EDGE_TOLERANCE <= puck.y <= ARENA_HEIGHT - PUCK_RADIUS + EDGE_TOLERANCE)
        self.assertIn(HockeyEvent.PUCK_HIT_WALL, events)
```

- **O taco bate:** no tick do choque há o evento `PUCK_HIT_PADDLE`, e o disco já vai para a direita. Medido à parte: sai a 690,9 por segundo, o valor da fórmula do impulso.
- **As paredes seguram:** depois do choque, joga-se 5 s. Em todos os ticks, o centro do disco fica a pelo menos um raio das bordas, e algures há o evento `PUCK_HIT_WALL`.
- O taco da direita sai do caminho (`move_y=1.0`). **A primeira versão do teste não fazia isto e falhava**: o disco andava em linha reta entre os dois tacos, ambos à altura do centro, e nunca chegava a uma parede. A física estava certa; o teste é que não provocava o que queria verificar.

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

- O hóquei ainda não tem balizas, por isso o teste dá os pontos com a operação da base, `_award_point`, como as balizas vão fazer.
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

## O que dizer na defesa

- "A simulação do hóquei testa-se sem janela: dão-se intenções e lê-se o estado. Os choques testam-se jogando: empurra-se o taco contra o disco e verifica-se o evento e a velocidade."
- "Durante 5 s de jogo, em todos os ticks, o disco fica dentro da pista: as paredes funcionam com o mesmo impulso dos tacos."

## Perguntas que o docente pode fazer

1. **Como é que testam a física do taco sem janela?** A simulação é Python puro: dá-se-lhe intenções e lê-se o estado. Não há pygame em nenhum destes testes.
2. **Porque é que umas comparações são exatas e outras aproximadas?** As posições no limite são exatas porque o `confine` escreve o valor do limite. As que resultam de somar velocidades em vários ticks acumulam arredondamento, e comparam-se com tolerância.
3. **Que erro tiveram nestes testes?** Um teste dependia de um efeito secundário do `initial_state()` e passava por acaso. Foi reescrito para comparar dois ticks seguidos. Outro, o das paredes, nunca chegava a uma parede, porque o disco fazia pingue-pongue entre os tacos; passou a tirar um taco do caminho. Com o taco redondo, o teste do taco encostado à parede apanhou um tremor de arredondamento, e a correção foi no código, não no teste.
4. **Como testam os choques no jogo, se o disco começa parado?** Joga-se como um jogador: empurra-se o taco contra o disco e espera-se pelo evento do choque.
5. **Como testam os power-ups sem esperar pelo calendário do jogo?** A simulação aceita um calendário próprio: os testes põem um power-up no caminho do disco ao fim de meio segundo.
6. **Como sabem que o fim da partida chega ao outro PC?** O teste `test_the_state_shows_the_score_and_the_end_of_the_match` dá os pontos da vitória a um lugar e confirma que o estado do hóquei traz o marcador e o resultado. É o estado que vai pela rede.
