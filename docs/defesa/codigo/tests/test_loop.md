# `tests/test_loop.py`

**Em resumo:** estes testes verificam o ciclo do jogo, a parte que decide quantos passos de simulação correm em cada imagem desenhada. O tempo é dado à mão, sem relógio, e a simulação e os controladores são falsos, por isso cada teste dá sempre o mesmo resultado.

Os testes de `party/core/loop.py`: 8 do `FixedStep` (o acumulador) e 8 do `GameLoop`. Correm sem pygame e sem relógio real. O tempo é dado à mão, em nanossegundos, por isso cada teste dá sempre o mesmo resultado.

## O código, bloco a bloco

### Os auxiliares

**Problema:** o loop depende de uma simulação e de um controlador, e testá-lo com o hóquei a sério misturava os erros de uns com os do outro; faltam peças falsas que registem o que o loop lhes fez.

```python
GOAL_TICK: int = 2
DISPLAY_HZ: int = 144  # a common laptop refresh rate, faster than the tick rate


def _hockey_state(tick: int, events: HockeyEvent, puck_x: float) -> HockeyState:
    return HockeyState(
        tick, events, (0, 0), Outcome.PLAYING, PuckState(puck_x, 0.0, 0.0, 0.0),
        (PaddleState(0.0, 0.0), PaddleState(0.0, 0.0)),
    )


class FakeSimulation:
    """Records what each update saw; scores a goal on GOAL_TICK; the puck x is the tick."""

    def __init__(self, wrong_tick: bool = False) -> None:
        self.seen: list[tuple[int, float, bool]] = []  # tick, first player's move_x, released
        self._wrong_tick: bool = wrong_tick

    def initial_state(self) -> HockeyState:
        return _hockey_state(0, HockeyEvent(0), 0.0)

    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> HockeyState:
        self.seen.append((tick, intents[0].move_x, intents[0].released))
        events = HockeyEvent.GOAL if tick == GOAL_TICK else HockeyEvent(0)
        return _hockey_state(tick + 1 if self._wrong_tick else tick, events, float(tick))


class ScriptedController:
    """Gives the commands scripted for each tick and records the state tick it was shown."""

    def __init__(self, script: dict[int, list[Command]] | None = None) -> None:
        self.polls: list[tuple[int, int]] = []  # tick asked, tick of the state shown
        self._script: dict[int, list[Command]] = script or {}

    def poll(self, tick: int, state: HockeyState) -> list[Command]:
        self.polls.append((tick, state.tick))
        return self._script.get(tick, [])
```

- O loop é testado sozinho, com uma simulação e controladores falsos (test doubles, fora dos slides). Como o `Simulation` e o `Controller` são `Protocol`s, os falsos não herdam de nada: basta terem os métodos certos, e o pyright confirma que encaixam.
- A `FakeSimulation` regista, em cada `update`, o tick, o `move_x` do primeiro jogador e o `released`. Marca um golo no tick 2. Com `wrong_tick=True`, devolve o tick errado de propósito.
- O `ScriptedController` dá os comandos escritos para cada tick e regista que estado lhe mostraram.
- Usa-se o `HockeyState` verdadeiro, em vez de inventar um estado só para os testes: assim os tipos genéricos são os que o jogo usa.
- O marcador a zeros e o resultado `Outcome.PLAYING` vêm logo a seguir ao tick e aos eventos, pela ordem em que viajam na rede (`../party/core/state.md`). O loop não os lê.

### O acumulador

**Problema:** o jogo corre em ecrãs de ritmos diferentes, e em todos o número de ticks por frame tem de somar o tempo certo, sem perder nem inventar tempo.

```python
    def test_one_tick_per_frame_at_the_tick_rate(self) -> None:
        step = FixedStep()
        self.assertEqual([step.advance(TICK_NS) for _ in range(600)], [1] * 600)

    def test_fast_display_runs_zero_or_one_tick_and_loses_no_time(self) -> None:
        step = FixedStep()
        frame_ns = NANOSECONDS_PER_SECOND // DISPLAY_HZ
        frames = DISPLAY_HZ * 10
        ticks = [step.advance(frame_ns) for _ in range(frames)]
        self.assertEqual(set(ticks), {0, 1})
        self.assertEqual(sum(ticks), frames * frame_ns // TICK_NS)

    def test_slow_frame_runs_several_ticks(self) -> None:
        self.assertEqual(FixedStep().advance(3 * TICK_NS), 3)

    def test_long_frame_is_cut_short(self) -> None:
        self.assertEqual(FixedStep().advance(5 * NANOSECONDS_PER_SECOND), MAX_FRAME_NS // TICK_NS)

    def test_long_frame_on_top_of_a_remainder_runs_one_tick_more(self) -> None:
        step = FixedStep()
        step.advance(TICK_NS - 1)
        self.assertEqual(step.advance(5 * NANOSECONDS_PER_SECOND), MAX_FRAME_NS // TICK_NS + 1)
```

- **60 Hz:** 600 frames de um tick cada, sem nenhum frame com 0 ou 2. Com `float`, o arredondamento podia fazer um frame dar 0 e o seguinte 2.
- **144 Hz:** 10 s de frames de 1/144 s. Cada frame dá 0 ou 1 tick, nunca 2, e o total é exatamente o tempo dividido pelo tick. Não se perde nem se inventa tempo.
- **30 Hz ou PC lento:** um frame de 3 ticks dá 3 ticks.
- **Janela parada:** um frame de 5 s dá só 15 ticks (0,25 s), e não 300. É o limite que impede o jogo de saltar segundos num só frame e que trava a espiral da morte num PC lento demais.
- **O máximo real:** se já havia quase um tick no acumulador, o mesmo frame de 5 s dá 16 ticks, e não 15. O limite corta o frame, não o acumulador, por isso o máximo por frame é 15 ou 16.

### `alpha`, pausa e `dt`

**Problema:** quem desenha precisa de saber quanto falta para o tick seguinte, e uma pausa não pode deixar acumular tempo que depois corria de uma vez.

```python
    def test_alpha_is_the_fraction_of_a_tick_left(self) -> None:
        step = FixedStep()
        step.advance(TICK_NS + TICK_NS // 4)
        self.assertAlmostEqual(step.alpha, 0.25, places=6)
        step.advance(TICK_NS - 1)
        self.assertTrue(0.0 <= step.alpha < 1.0)

    def test_pause_runs_nothing_and_resume_drops_the_remainder(self) -> None:
        step = FixedStep()
        step.advance(TICK_NS // 2)
        step.pause()
        self.assertEqual(step.advance(10 * NANOSECONDS_PER_SECOND), 0)
        step.resume()
        self.assertEqual(step.alpha, 0.0)
        self.assertEqual(step.advance(TICK_NS - 1), 0)

    def test_resume_without_a_pause_keeps_the_remainder(self) -> None:
        step = FixedStep()
        step.advance(TICK_NS // 2)
        step.resume()
        self.assertAlmostEqual(step.alpha, 0.5, places=6)

    def test_dt_is_the_tick_in_seconds(self) -> None:
        self.assertAlmostEqual(FixedStep().dt, 1 / 60, places=8)  # TICK_NS is cut to a whole ns
```

- Um tick e um quarto dão 1 tick e sobra um quarto: `alpha` 0,25. Depois de mais quase um tick, o `alpha` continua em [0, 1).
- Na pausa, 10 s não dão nenhum tick. No regresso, o meio tick que sobrava antes da pausa foi deitado fora: o `alpha` é 0, e um frame de quase um tick ainda não chega para correr um.
- Um `resume` sem pausa antes não mexe no acumulador: o meio tick continua lá. Este teste falhou antes da guarda no `resume`, que apagava o resto.
- O `dt` é o tick em segundos. **Este teste falhou na primeira versão**, que pedia 9 casas decimais iguais a 1/60. O tick inteiro tem 16 666 666 ns, 0,67 ns abaixo de 1/60 s, e a nona casa nota isso. O erro estava na expectativa, não no código: a física e o relógio usam o mesmo tick, e o tempo de jogo não se afasta do real. Ficaram 8 casas, com o porquê comentado. Havia também uma linha que comparava o `dt` com `TICK_NS / NANOSECONDS_PER_SECOND`, a mesma conta do código, que passava sempre, e saiu.

### Valores errados

**Problema:** um frame negativo ou um tick de zero não fazem sentido, e têm de falhar logo em vez de estragar o ritmo do jogo.

```python
    def test_bad_values_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            FixedStep().advance(-1)
        with self.assertRaises(ValueError):
            FixedStep(tick_ns=0)
        with self.assertRaises(ValueError):
            FixedStep(tick_ns=TICK_NS, max_frame_ns=TICK_NS - 1)
```

- Um frame negativo, um tick de 0 ns e um limite menor do que um tick dão `ValueError`.

### O loop: input, update e intenções

**Problema:** o controlador tem de ver o último estado acabado, os comandos têm de chegar à simulação no tick certo, e um evento de um tick não pode repetir-se nos ticks seguintes.

```python
    def test_controller_is_asked_with_the_last_state(self) -> None:
        controller = ScriptedController()
        _loop(FakeSimulation(), controller).advance(3 * TICK_NS)
        self.assertEqual(controller.polls, [(1, 0), (2, 1), (3, 2)])

    def test_commands_reach_the_simulation_on_their_tick(self) -> None:
        simulation = FakeSimulation()
        controller = ScriptedController({2: [Move(2, 0.5, 0.0)]})
        _loop(simulation, controller).advance(3 * TICK_NS)
        self.assertEqual([move_x for _, move_x, _ in simulation.seen], [0.0, 0.5, 0.5])

    def test_one_tick_events_last_one_tick(self) -> None:
        simulation = FakeSimulation()
        _loop(simulation, ScriptedController({1: [Release(1)]})).advance(2 * TICK_NS)
        self.assertEqual([released for _, _, released in simulation.seen], [True, False])
```

- Para o tick N, o controlador vê o estado do tick N−1, o último acabado. Para o tick 1, vê o estado inicial (tick 0), como promete o `Controller`.
- Um `Move` dado no tick 2 chega à simulação nesse mesmo tick, e continua no tick 3: o movimento é um estado da intenção, vale até outro comando o mudar.
- Um `Release` no tick 1 chega à simulação no tick 1 e já não está no tick 2: o loop limpou-o com o `clear_edges`. Sem isso, o disparo repetia-se em todos os ticks.

### Double Buffer e eventos

**Problema:** o desenho precisa dos dois últimos ticks para suavizar o movimento, e um golo a meio de um frame com vários ticks não pode perder-se.

```python
    def test_previous_and_current_are_the_last_two_ticks(self) -> None:
        loop = _loop(FakeSimulation())
        loop.advance(2 * TICK_NS)
        self.assertEqual((loop.previous.tick, loop.current.tick), (1, 2))
        loop.advance(TICK_NS // 2)
        self.assertEqual((loop.previous.tick, loop.current.tick), (1, 2))

    def test_an_event_in_a_middle_tick_is_not_lost(self) -> None:
        loop = _loop(FakeSimulation())
        loop.advance(3 * TICK_NS)
        self.assertEqual([state.tick for state in loop.frame_states], [1, 2, 3])
        self.assertTrue(any(HockeyEvent.GOAL in state.events for state in loop.frame_states))
        self.assertNotIn(HockeyEvent.GOAL, loop.current.events)
        loop.advance(0)
        self.assertEqual(len(loop.frame_states), 0)
```

- Depois de 2 ticks, os dois buffers são o tick 1 e o tick 2. Um frame de meio tick não corre nenhum tick, e os buffers não mudam: o desenho só muda o `alpha`.
- O golo do tick 2 está nos `frame_states` de um frame que correu 3 ticks, mas não no `current` (tick 3). É o caso que justifica os `frame_states`: só com o `current`, o som perdia o golo. Um frame sem ticks deixa a lista vazia, e o mesmo golo não se ouve duas vezes.

### Pausa, jogadores e tick errado

**Problema:** voltar de uma pausa não pode desenhar um salto para trás, em pausa não pode haver estados novos, cada jogador tem de ter a sua intenção, e uma simulação que se engana no tick tem de ser apanhada logo.

```python
    def test_resume_draws_from_the_current_state(self) -> None:
        loop = _loop(FakeSimulation())
        loop.advance(TICK_NS + TICK_NS // 2)
        loop.pause()
        self.assertEqual(loop.advance(NANOSECONDS_PER_SECOND), 0)
        loop.resume()
        self.assertIs(loop.previous, loop.current)
        self.assertEqual(loop.alpha, 0.0)

    def test_resume_without_a_pause_changes_nothing(self) -> None:
        loop = _loop(FakeSimulation())
        loop.advance(2 * TICK_NS + TICK_NS // 2)
        loop.resume()
        self.assertEqual((loop.previous.tick, loop.current.tick), (1, 2))
        self.assertAlmostEqual(loop.alpha, 0.5, places=6)

    def test_paused_frames_make_no_states(self) -> None:
        loop = _loop(FakeSimulation())
        loop.advance(2 * TICK_NS)
        loop.pause()
        loop.advance(NANOSECONDS_PER_SECOND)
        self.assertEqual(len(loop.frame_states), 0)

    def test_every_player_gets_its_own_intent(self) -> None:
        simulation = FakeSimulation()
        first = ScriptedController()
        second = ScriptedController({1: [Move(1, -1.0, 0.0)]})
        _loop(simulation, first, second).advance(TICK_NS)
        self.assertEqual(simulation.seen, [(1, 0.0, False)])
        self.assertEqual(len(second.polls), 1)

    def test_simulation_with_the_wrong_tick_is_caught(self) -> None:
        with self.assertRaises(RuntimeError):
            _loop(FakeSimulation(wrong_tick=True)).advance(TICK_NS)
```

- Depois da pausa, o desenho recomeça no estado atual (`previous is current`, `alpha` 0), sem recuar um tick.
- Um `resume` sem pausa antes não mexe nos buffers nem no `alpha` (o ecrã do jogo chama-o também ao entrar numa partida nova, que nunca esteve em pausa).
- Em pausa, um frame não faz estados: os `frame_states` ficam vazios, e o som não repete o último golo.
- O `Move` do segundo jogador não aparece na intenção do primeiro: cada jogador tem a sua.
- Uma simulação que devolva o tick errado é apanhada logo, com `RuntimeError`.

## Perguntas que o docente pode fazer

1. **Como é que testam um game loop sem esperar tempo real?** O loop recebe a duração de cada frame como argumento, em vez de ler o relógio. Os testes dão-lhe os tempos que querem: 1/144 s, 5 s, meio tick. Quem lê o relógio é a `app.py`.
2. **Como sabem que a 144 Hz não se perde tempo?** Ao fim de 10 s de frames, o total de ticks é exatamente o tempo dividido pelo tick (`test_fast_display_runs_zero_or_one_tick_and_loses_no_time`).
3. **Que erro é que o teste do `dt` apanhou?** Um erro do próprio teste: pedia 1/60 exato com 9 casas, e o tick inteiro tem 0,67 ns a menos. Corrigiu-se a expectativa, com a razão comentada; o código estava certo.
4. **Porque é que precisam de `frame_states`, se já têm o `current`?** Porque num frame com vários ticks, o evento de um tick do meio não está no último estado (`test_an_event_in_a_middle_tick_is_not_lost`).
