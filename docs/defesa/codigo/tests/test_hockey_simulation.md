# `tests/test_hockey_simulation.py`

Os testes de `party/minigames/hockey/simulation.py`: posição inicial, velocidade, regra da metade, rotação, número de intenções e um segundo de jogo dentro do `GameLoop`. Correm sem pygame.

## O código, bloco a bloco

### Constantes e auxiliares

```python
DT: float = 1 / TICK_RATE
QUARTER_SECOND_TICKS: int = TICK_RATE // 4
LONG_PUSH_TICKS: int = TICK_RATE * 5  # far longer than crossing the arena takes


def _run(
    simulation: HockeySimulation, ticks: int, left: PlayerIntent, right: PlayerIntent | None = None
) -> HockeyState:
    intents = (left, right or PlayerIntent())
    state = simulation.initial_state()
    for tick in range(1, ticks + 1):
        state = simulation.update(tick, intents, DT)
    return state


class IdleController:
    def poll(self, tick: int, state: HockeyState) -> list[Command]:
        return []
```

- `_run` faz o papel do loop, sem acumulador: corre N ticks com as mesmas intenções e devolve o último estado. Os testes da simulação não dependem do loop.
- 15 ticks são um quarto de segundo; 300 ticks (5 s) chegam para qualquer taco atravessar a arena e ficar encostado.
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

- Os dois tacos empurram 5 s em diagonal contra o meio da arena, cada um para o seu canto. No fim estão exatamente no limite: a linha do meio menos (ou mais) a margem, e a borda de cima ou de baixo. A comparação é exata porque o `confine` põe o valor do limite, sem arredondamento.
- O segundo teste encosta o primeiro taco à parede esquerda e corre mais um tick a empurrar: o taco não se mexe. **A primeira versão deste teste estava mal escrita**: usava o `initial_state()` como "fotografia de agora", o que só funcionava por acaso (o método fotografa os corpos no momento em que é chamado). Foi reescrita para comparar dois ticks seguidos.

### A rotação

```python
    def test_full_turn_spins_at_turn_speed_and_the_angle_stays_bounded(self) -> None:
        state = _run(HockeySimulation(), QUARTER_SECOND_TICKS, PlayerIntent(turn=1.0))
        self.assertAlmostEqual(state.paddles[0].angle, PADDLE_TURN_SPEED / 4, places=6)
        state = _run(HockeySimulation(), LONG_PUSH_TICKS, PlayerIntent(turn=1.0))
        self.assertLessEqual(abs(state.paddles[0].angle), math.pi)
```

- Um quarto de segundo a rodar no máximo dá um quarto da velocidade de rotação (π/4, 45°).
- 5 s a rodar dão duas voltas e meia, mas o ângulo continua em [-π, π]: o `math.remainder` não o deixa crescer.

### Erros e integração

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

- Uma só intenção para um jogo de dois dá `ValueError`, em vez de um taco ficar sem jogador.
- O último teste junta as peças: a simulação verdadeira dentro do `GameLoop` verdadeiro. Um segundo de frames a 60 Hz dá 60 ticks. É também aqui que o pyright verifica que o `HockeySimulation` cumpre o contrato `Simulation[HockeyState]`.

## Perguntas que o docente pode fazer

1. **Como é que testam a física do taco sem janela?** A simulação é Python puro: dá-se-lhe intenções e lê-se o estado. Não há pygame em nenhum destes testes.
2. **Porque é que umas comparações são exatas e outras aproximadas?** As posições no limite são exatas porque o `confine` escreve o valor do limite. As que resultam de somar velocidades em vários ticks acumulam arredondamento, e comparam-se com tolerância.
3. **Que erro tiveram nestes testes?** Um teste dependia de um efeito secundário do `initial_state()` e passava por acaso. Foi reescrito para comparar dois ticks seguidos.
