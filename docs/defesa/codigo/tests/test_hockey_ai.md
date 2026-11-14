# `tests/test_hockey_ai.py`

**Em resumo:** estes testes confirmam que o adversário do computador decide bem: que as regras da sua máquina de estados levam ao modo certo, que defende onde o disco vai mesmo passar (ressaltos incluídos), que ataca pelo lado certo do disco, que volta ao sítio depois de bater, e que não repete a previsão sem precisar.

Testa a IA do hóquei (`party/minigames/hockey/ai.py`) de três maneiras. Os testes da tabela verificam a função de transição sozinha. Os outros dão à IA um estado feito à mão e comparam o modo, o alvo ou o comando que sai. O último fecha a malha: a IA comanda o taco verdadeiro, com a física verdadeira, durante um segundo, e o teste vê onde o taco para.

## O código, bloco a bloco

### Constantes e auxiliares

```python
DT: float = 1 / TICK_RATE
LEFT_GUARD_X: float = PADDLE_START_INSET
RIGHT_GUARD_X: float = ARENA_WIDTH - PADDLE_START_INSET
CENTRE_Y: float = ARENA_HEIGHT / 2
FAR: float = 200.0  # well beyond EASE_DISTANCE
# Where the closed-loop test starts the paddle, above the puck: a whole number of full-speed ticks
# (FAR), a broken one, inside the ease zone, and closer than one tick at full speed.
START_DISTANCES: tuple[float, ...] = (FAR, FAR + 3.0, 15.0, 4.0)
CROSSING_TOLERANCE: float = 10.0  # world units: the look ahead stops on the first step past the line
SLOW: float = 20.0  # world units per second: a puck drifting, neither a shot nor gone


def _state(puck_y: float, paddle: PaddleState, seat: int = 1) -> HockeyState:
    """The puck on the centre line at `puck_y`, the AI's paddle as given, the other one at its start."""
    other = PaddleState(LEFT_GUARD_X if seat == 1 else RIGHT_GUARD_X, CENTRE_Y, 0.0)
    paddles = (other, paddle) if seat == 1 else (paddle, other)
    return HockeyState(
        0, HockeyEvent(0), (0, 0), Outcome.PLAYING, PuckState(ARENA_WIDTH / 2, puck_y, 0.0, 0.0), paddles
    )
```

- As linhas de guarda calculam-se com as constantes do jogo, e não com números escritos à mão. Se a arena mudar de tamanho, os testes acompanham.
- `FAR` é bem maior do que a distância a que a IA começa a travar (40), para o stick ir até ao fim.
- `START_DISTANCES` são as quatro distâncias de partida do teste de malha fechada, com a razão de cada uma no comentário (ver "Porque quatro distâncias", abaixo).
- `_state` monta um `HockeyState` com o disco à altura pedida, parado na linha do meio, e o taco da IA onde o teste quiser. O outro taco fica no seu sítio de partida: a IA não olha para ele. Com o disco parado fora da sua metade, a IA está a Defender e segue a altura do disco: é a guarda da versão anterior, e os testes dela continuam a valer.
- O marcador a zeros e o resultado `Outcome.PLAYING` vêm logo a seguir ao tick e aos eventos, pela ordem em que viajam na rede (`../party/core/state.md`). A IA não os lê.
- `CROSSING_TOLERANCE`: a previsão para no primeiro passo depois da linha, e num passo o disco anda uns 8; 10 de folga chegam. `SLOW` é um disco a deslizar devagar, que não é remate nem se está a ir embora.

### Os auxiliares da FSM

```python
def _moving(x: float, y: float, vx: float, vy: float, paddle: PaddleState | None = None) -> HockeyState:
    """The puck anywhere, moving; the right seat's paddle as given, or on its spot."""
    paddles = (PaddleState(LEFT_GUARD_X, CENTRE_Y, 0.0), paddle or _right_paddle())
    return HockeyState(0, HockeyEvent(0), (0, 0), Outcome.PLAYING, PuckState(x, y, vx, vy), paddles)


class CountingLookAhead(LookAhead):
    """The real look ahead, counting how often it runs."""

    __slots__ = ("looks",)

    def __init__(self) -> None:
        super().__init__()
        self.looks: int = 0

    def crossing_y(self, puck: PuckState, line_x: float, toward: float) -> float | None:
        self.looks += 1
        return super().crossing_y(puck, line_x, toward)
```

- `_moving` põe o disco em qualquer sítio e com qualquer velocidade, para provocar cada evento da FSM.
- `CountingLookAhead` é a previsão verdadeira, com um contador: herda dela e conta cada chamada antes de passar à verdadeira (`super()`). A IA recebe-a no construtor, e o teste vê quantas vezes a física correu.

### A tabela de transições

```python
    def test_each_rule_of_the_table(self) -> None:
        rules = {
            (Mode.DEFEND, Cue.PUCK_COMING): Mode.DEFEND,
            (Mode.DEFEND, Cue.PUCK_IN_REACH): Mode.ATTACK,
            (Mode.ATTACK, Cue.PUCK_AWAY): Mode.RECOVER,
            (Mode.ATTACK, Cue.PUCK_COMING): Mode.DEFEND,
            (Mode.RECOVER, Cue.PUCK_COMING): Mode.DEFEND,
            (Mode.RECOVER, Cue.PUCK_IN_REACH): Mode.ATTACK,
            (Mode.RECOVER, Cue.AT_HOME): Mode.DEFEND,
        }
        for (mode, cue), expected in rules.items():
            with self.subTest(mode=mode, cue=cue):
                self.assertIs(next_mode(mode, [cue]), expected)

    def test_without_a_rule_the_mode_stays(self) -> None:
        self.assertIs(next_mode(Mode.DEFEND, [Cue.PUCK_AWAY, Cue.AT_HOME]), Mode.DEFEND)
        self.assertIs(next_mode(Mode.ATTACK, []), Mode.ATTACK)

    def test_the_first_cue_with_a_rule_wins(self) -> None:
        self.assertIs(next_mode(Mode.ATTACK, [Cue.PUCK_COMING, Cue.PUCK_AWAY]), Mode.DEFEND)
        self.assertIs(next_mode(Mode.RECOVER, [Cue.PUCK_AWAY, Cue.AT_HOME]), Mode.DEFEND)
        self.assertIs(next_mode(Mode.DEFEND, [Cue.PUCK_COMING, Cue.PUCK_IN_REACH]), Mode.DEFEND)
```

- Cada regra da tabela, uma a uma: é o traço à mão da P5 p.4, feito pelo teste.
- Sem regra, o modo fica (P5 p.17: `transitions.get((state, event), state)`).
- A prioridade: a atacar, um remate ganha ao disco a ir-se embora; a recuperar, o disco a ir-se não tem regra, por isso conta o "em casa"; e a defender, o remate ganha ao "disco na minha metade" graças ao laço. **Este último caso falhou na primeira versão**, que não tinha o laço.

### Os modos com estados do jogo

```python
    def test_a_shot_is_met_where_it_will_cross_the_guard_line(self) -> None:
        ai = HockeyAI(1)
        ai.poll(1, _moving(450.0, 300.0, 400.0, -300.0))  # a straight line: friction only slows it
        crossing = 300.0 - (RIGHT_GUARD_X - 450.0) * 300.0 / 400.0
        self.assertIs(ai.mode, Mode.DEFEND)
        self.assertEqual(ai.target[0], RIGHT_GUARD_X)
        self.assertAlmostEqual(ai.target[1], crossing, delta=CROSSING_TOLERANCE)

    def test_a_shot_off_the_wall_is_met_after_the_bounce(self) -> None:
        """The look ahead runs the physics, so it sees the bounce off the top wall; a straight line
        from the puck would aim above the arena."""
        ai = HockeyAI(1)
        ai.poll(1, _moving(450.0, 100.0, 300.0, -400.0))
        wall_x = 450.0 + (100.0 - PUCK_RADIUS) * 300.0 / 400.0  # where it reaches the top wall
        after_bounce = PUCK_RADIUS + (RIGHT_GUARD_X - wall_x) * 400.0 * PUCK_RESTITUTION / 300.0
        self.assertAlmostEqual(ai.target[1], after_bounce, delta=CROSSING_TOLERANCE)
```

- **Remate em linha reta:** o disco vai na direção (400, −300). O atrito só o trava, não o desvia, por isso cruza a linha de guarda (x = 700) onde a reta diz: 300 − 250 × 300/400 = 112,5. A IA espera lá, a Defender. **Estes dois testes apanharam o erro do laço**: sem ele, a IA estava a Atacar.
- **Remate à parede:** o disco sobe, bate na parede de cima (quando o centro chega a um raio dela) e desce. No ressalto, a velocidade vertical inverte-se e perde 10% (restituição 0,9); a horizontal fica. O teste faz essas contas à mão e espera a altura depois do ressalto, perto de 233. Uma reta a partir do disco apontaria para fora da pista: é o teste que mostra que a previsão corre a física.

```python
    def test_it_looks_ahead_once_per_shot_even_when_the_shot_falls_short(self) -> None:
        """A puck crawling towards the goal does not reach the line within the look ahead; that answer
        is kept too, instead of running the physics again on every tick."""
        look_ahead = CountingLookAhead()
        ai = HockeyAI(1, look_ahead)
        crawling = _moving(200.0, CENTRE_Y, SLOW, 0.0)  # in the rival's half: defend, not attack
        for tick in range(1, 4):
            ai.poll(tick, crawling)
        self.assertEqual(look_ahead.looks, 1)
```

- Um disco a arrastar-se para a baliza, a 20 por segundo, não chega à linha em 1,5 s: a previsão diz "não chega". Em três ticks seguidos, a previsão só pode correr uma vez. **Este teste falhou primeiro (3 em vez de 1)**: a versão anterior não guardava o "não chega" e repetia 90 passos de física em todos os ticks. Foi a medição que mostrou o erro, e o teste ficou para não voltar.

```python
    def test_a_puck_drifting_in_its_half_is_attacked_through_its_middle(self) -> None:
        ai = HockeyAI(1)
        commands = list(ai.poll(1, _moving(550.0, CENTRE_Y, SLOW, 0.0)))
        self.assertIs(ai.mode, Mode.ATTACK)
        self.assertLess(ai.target[0], 550.0)  # past the puck, on the rival's side
        self.assertEqual(commands, [Move(1, -1.0, 0.0)])

    def test_from_the_wrong_side_it_first_gets_behind_the_puck(self) -> None:
        ai = HockeyAI(1)
        ai.poll(1, _moving(650.0, CENTRE_Y, SLOW, 0.0, _right_paddle(x=600.0)))
        self.assertIs(ai.mode, Mode.ATTACK)
        self.assertGreater(ai.target[0], 650.0)  # behind the puck, on its own side
```

- **Ataque por trás:** o disco a deslizar devagar na metade da IA. O taco está atrás dele (mais à direita), por isso o alvo fica para lá do disco, do lado do adversário, e o stick vai todo para a esquerda.
- **Ataque pelo lado errado:** o taco está à frente do disco (mais à esquerda). Primeiro vai para trás dele, senão empurrava-o para a sua própria baliza.

```python
    def test_after_the_hit_it_recovers_then_defends_at_home(self) -> None:
        ai = HockeyAI(1)
        ai.poll(1, _moving(550.0, CENTRE_Y, SLOW, 0.0))
        ai.poll(2, _moving(520.0, CENTRE_Y, -500.0, 0.0, _right_paddle(x=560.0)))
        self.assertIs(ai.mode, Mode.RECOVER)
        self.assertEqual(ai.target, (RIGHT_GUARD_X, CENTRE_Y))
        ai.poll(3, _moving(300.0, CENTRE_Y, -500.0, 0.0))
        self.assertIs(ai.mode, Mode.DEFEND)

    def test_a_shot_at_its_goal_stops_an_attack(self) -> None:
        ai = HockeyAI(1)
        ai.poll(1, _moving(550.0, CENTRE_Y, SLOW, 0.0))
        ai.poll(2, _moving(560.0, CENTRE_Y, 500.0, 0.0))
        self.assertIs(ai.mode, Mode.DEFEND)
```

- **Depois de bater:** a IA ataca; no tick seguinte, o disco vai-se a 500 para a esquerda e ela passa a Recuperar, com o alvo em casa. No terceiro, com o taco em casa e o disco já do outro lado, volta a Defender. É um percurso completo pela FSM, como o traço da P5 p.31.
- **Um remate interrompe o ataque:** a meio de um ataque, o disco vem a 500 para a baliza, e a IA passa a Defender.

### O que a IA decide

### O que a IA decide

```python
    def test_far_from_the_puck_height_it_pushes_the_stick_all_the_way(self) -> None:
        self.assertEqual(
            self.poll(HockeyAI(1), 1, _state(CENTRE_Y - FAR, _right_paddle())), [Move(1, 0.0, -1.0)]
        )
        ...

    def test_near_its_target_it_eases_off(self) -> None:
        state = _state(CENTRE_Y + EASE_DISTANCE / 2, _right_paddle())
        self.assertEqual(self.poll(HockeyAI(1), 1, state), [Move(1, 0.0, 0.5)])
```

- Longe, o stick vai todo (-1 para cima, 1 para baixo). A meio da distância de travagem, vai a meio (0,5). É o controlador proporcional, visto de fora.
- `test_on_its_spot_level_with_the_puck_it_gives_no_commands`: no sítio e à altura do disco, não sai nada.
- `test_it_sends_the_stick_only_when_it_changes`: o mesmo estado duas vezes dá um `Move` e depois nada, como no teclado.
- `test_on_arrival_it_lets_go_of_the_stick`: a menos de uma unidade do alvo, sai um `Move(0, 0)`.
- `test_pushed_off_its_line_it_goes_back`: com o taco fora da linha, o stick do x leva-o de volta.
- `test_the_left_seat_guards_the_left_goal`: o lugar 0 guarda a baliza da esquerda. O taco está a meia distância de travagem à direita da sua linha, e o comando tem de ser `Move(-0.5, 0)`: o meio stick prova que a IA leu o seu taco e a sua linha. A primeira versão punha o taco longe, e o stick todo (-1) saía igual mesmo que a IA lesse o taco da direita.
- `test_it_does_not_push_into_the_wall_after_a_puck_in_a_corner`: com o disco encostado à parede de cima ou à de baixo e o taco já no limite, a IA não empurra contra a parede. A primeira versão só via a de cima, e um limite de baixo errado passava.
- `test_a_seat_that_does_not_exist_is_refused`: os lugares -1 e 2 dão erro ao criar a IA.

### A malha fechada, com o taco verdadeiro

```python
    def test_with_the_real_paddle_it_reaches_the_puck_height_within_a_second_without_overshooting(
        self,
    ) -> None:
        """The same steps as HockeySimulation._play, on one paddle that starts away from its spot.
        FAR alone is not enough: it is a whole number of full-speed ticks, and a stick too strong
        for the paddle's speed would land on the target by chance instead of overshooting."""
        for distance in START_DISTANCES:
            with self.subTest(distance=distance):
                paddle = Paddle(RIGHT_GUARD_X, ARENA_WIDTH / 2, ARENA_WIDTH)
                paddle.body.y = CENTRE_Y - distance
                world = PhysicsWorld()
                world.add(paddle.body)
                ai, intent = HockeyAI(1), PlayerIntent()
                for tick in range(1, TICK_RATE + 1):
                    for command in ai.poll(tick, _state(CENTRE_Y, paddle.snapshot())):
                        command.execute(intent)
                    paddle.update(intent, DT)
                    world.step(DT)
                    paddle.confine()
                    self.assertLessEqual(paddle.body.y, CENTRE_Y)  # never past the puck's height
                self.assertLess(abs(paddle.body.y - CENTRE_Y), ARRIVED_DISTANCE)
                self.assertEqual(paddle.body.x, RIGHT_GUARD_X)
                self.assertEqual(intent, PlayerIntent())  # arrived: the stick is let go
```

- Os testes de cima veem um comando de cada vez. Este vê o comportamento: a IA decide, o taco anda, a IA volta a decidir a partir de onde o taco ficou. É assim que se apanha um controlador que oscila, o que nenhum comando isolado mostra.
- Usa o `Paddle` e o `PhysicsWorld` verdadeiros, pelos mesmos passos do `_play` do `HockeySimulation`: o taco lê a intenção, a física move-o e o taco prende-se à sua metade. Não usa o `HockeySimulation` inteiro porque, no jogo, o taco começa já no sítio de guarda e o disco não se mexe: a IA não tinha nada para fazer.
- Em cada tick verifica que o taco nunca passa da altura do disco. No fim, a menos de uma unidade, ainda na sua linha e com o stick largado.
- **Porque quatro distâncias.** A primeira versão partia só de 200 unidades. Para ver se o teste apanhava mesmo um controlador mal afinado, mudou-se `EASE_DISTANCE` para 5, abaixo dos 6,7 que o taco anda num tick, e o teste passou na mesma. A razão: 200 são exatamente 30 ticks à velocidade máxima (30 × 6,67), e o taco caía em cima do alvo por coincidência, sem chegar a passar dele. Com 203, 15 e 4 unidades isso já não acontece: com `EASE_DISTANCE` a 5 ou a 6 o teste falha em três das quatro, e com 7 passa. Esta técnica de estragar o código de propósito para ver se o teste falha chama-se teste de mutação (fora dos slides).
- O mesmo método, aplicado depois ao resto da IA, encontrou três mudanças que os testes deixavam passar: o limite de baixo encostado à parede, a linha do lugar 0 desviada 5 unidades, e ler sempre o taco do lugar 1. Os dois testes de cima foram reforçados, e as três passaram a falhar (verificado numa cópia do código).
- Medido a correr, a partir de 200 unidades: o taco larga o stick no tick 46 (0,77 s), a 0,87 unidades do alvo.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| FSM: estados, eventos e a tabela de transições | P5 pp.2–3, 17 | `TransitionTableTest` |
| Tabela completa, com laços | P5 p.8 | (Defender, remate) → Defender |
| Prioridade dos eventos | P5 p.26 | `test_the_first_cue_with_a_rule_wins` |
| Traço de uma jornada | P5 pp.4, 31 | `test_after_the_hit_it_recovers_then_defends_at_home` |
| Command: a IA dá os mesmos comandos que o teclado | P4 pp.3–4 | os testes comparam `Move`s |
| Update Method: o taco transforma a intenção em movimento | P4 pp.25–26 | `paddle.update` na malha fechada |

Fora dos slides: o teste em malha fechada, o teste de mutação e o controlador proporcional.

## O que dizer na defesa

- "A FSM testa-se em duas camadas: a tabela de transições sozinha, regra a regra e com a prioridade, e os modos com estados feitos à mão que provocam cada evento."
- "A previsão testa-se com um remate que ressalta na parede, com a resposta feita à mão; e um contador prova que corre uma vez por remate."

## Perguntas que o docente pode fazer

1. **Como sabem que a IA não fica a tremer à volta do disco?** Pelo teste de malha fechada: com o taco e a física verdadeiros, de quatro distâncias, em cada tick o taco nunca passa da altura do disco, e no fim está parado a menos de uma unidade.
2. **Como sabem que esse teste apanha mesmo o erro?** Estragaram o código de propósito (`EASE_DISTANCE` a 5) e viram o teste falhar. Na primeira versão não falhava, porque partia de uma distância que dava certo por coincidência. Daí as quatro distâncias.
3. **Porque não testam a IA dentro do jogo inteiro?** Os modos testam-se com estados feitos à mão, que provocam cada evento sem esperar que o jogo chegue lá. O comportamento em jogo mediu-se à parte, em 8 partidas contra um jogador ao acaso (`ai.md`).
4. **Os testes dependem dos números afinados?** Não: usam `EASE_DISTANCE`, `ARRIVED_DISTANCE` e as constantes da arena pelo nome. Se `EASE_DISTANCE` descer abaixo do que o taco anda num tick, o teste de malha fechada falha, e é para isso que existe.
5. **Como sabem que a IA do lugar 0 não está a ler o taco do lugar 1?** O teste do lugar 0 põe os dois tacos em sítios que dão comandos diferentes: lendo o seu, sai meio stick; lendo o outro, saía o stick todo.
6. **Como provam que a previsão corre a física e não uma reta?** Com o remate à parede: a resposta certa é a altura depois do ressalto, perto de 233. Uma reta apontaria para fora da pista.
7. **Que erros apanharam estes testes?** Dois. A IA saía a atacar com um remate a chegar (faltava o laço Defender → Defender); e a previsão repetia-se em todos os ticks quando o disco não chegava à linha (faltava guardar o "não chega").

