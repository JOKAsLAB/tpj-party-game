# `tests/test_hockey_ai.py`

Testa a IA do hóquei (`party/minigames/hockey/ai.py`) de duas maneiras. Nove testes dão-lhe um estado feito à mão e comparam o comando que sai. O último fecha a malha: a IA comanda o taco verdadeiro, com a física verdadeira, durante um segundo, e o teste vê onde o taco para.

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


def _state(puck_y: float, paddle: PaddleState, seat: int = 1) -> HockeyState:
    """The puck on the centre line at `puck_y`, the AI's paddle as given, the other one at its start."""
    other = PaddleState(LEFT_GUARD_X if seat == 1 else RIGHT_GUARD_X, CENTRE_Y, 0.0)
    paddles = (other, paddle) if seat == 1 else (paddle, other)
    return HockeyState(
        0, HockeyEvent(0), PuckState(ARENA_WIDTH / 2, puck_y, 0.0, 0.0), paddles, (0, 0)
    )
```

- As linhas de guarda calculam-se com as constantes do jogo, e não com números escritos à mão. Se a arena mudar de tamanho, os testes acompanham.
- `FAR` é bem maior do que a distância a que a IA começa a travar (40), para o stick ir até ao fim.
- `START_DISTANCES` são as quatro distâncias de partida do teste de malha fechada, com a razão de cada uma no comentário (ver "Porque quatro distâncias", abaixo).
- `_state` monta um `HockeyState` com o disco à altura pedida e o taco da IA onde o teste quiser. O outro taco fica no seu sítio de partida: a IA não olha para ele.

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
        """The same steps as HockeySimulation.update, on one paddle that starts away from its spot.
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
- Usa o `Paddle` e o `PhysicsWorld` verdadeiros, pelos mesmos passos do `HockeySimulation.update`: o taco lê a intenção, a física move-o e o taco prende-se à sua metade. Não usa o `HockeySimulation` inteiro porque, no jogo, o taco começa já no sítio de guarda e o disco não se mexe: a IA não tinha nada para fazer.
- Em cada tick verifica que o taco nunca passa da altura do disco. No fim, a menos de uma unidade, ainda na sua linha e com o stick largado.
- **Porque quatro distâncias.** A primeira versão partia só de 200 unidades. Para ver se o teste apanhava mesmo um controlador mal afinado, mudou-se `EASE_DISTANCE` para 5, abaixo dos 6,7 que o taco anda num tick, e o teste passou na mesma. A razão: 200 são exatamente 30 ticks à velocidade máxima (30 × 6,67), e o taco caía em cima do alvo por coincidência, sem chegar a passar dele. Com 203, 15 e 4 unidades isso já não acontece: com `EASE_DISTANCE` a 5 ou a 6 o teste falha em três das quatro, e com 7 passa. Esta técnica de estragar o código de propósito para ver se o teste falha chama-se teste de mutação (fora dos slides).
- O mesmo método, aplicado depois ao resto da IA, encontrou três mudanças que os testes deixavam passar: o limite de baixo encostado à parede, a linha do lugar 0 desviada 5 unidades, e ler sempre o taco do lugar 1. Os dois testes de cima foram reforçados, e as três passaram a falhar (verificado numa cópia do código).
- Medido a correr, a partir de 200 unidades: o taco larga o stick no tick 46 (0,77 s), a 0,87 unidades do alvo.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Command: a IA dá os mesmos comandos que o teclado | P4 pp.3–4 | os testes comparam `Move`s |
| Update Method: o taco transforma a intenção em movimento | P4 pp.25–26 | `paddle.update` na malha fechada |

Fora dos slides: o teste em malha fechada, o teste de mutação e o controlador proporcional.

## Perguntas que o docente pode fazer

1. **Como sabem que a IA não fica a tremer à volta do disco?** Pelo teste de malha fechada: com o taco e a física verdadeiros, de quatro distâncias, em cada tick o taco nunca passa da altura do disco, e no fim está parado a menos de uma unidade.
2. **Como sabem que esse teste apanha mesmo o erro?** Estragaram o código de propósito (`EASE_DISTANCE` a 5) e viram o teste falhar. Na primeira versão não falhava, porque partia de uma distância que dava certo por coincidência. Daí as quatro distâncias.
3. **Porque não testam a IA dentro do jogo inteiro?** Porque no jogo, por agora, o taco da IA começa no sítio de guarda e o disco não se mexe. O teste põe o taco longe e corre os mesmos passos da simulação.
4. **Os testes dependem dos números afinados?** Não: usam `EASE_DISTANCE`, `ARRIVED_DISTANCE` e as constantes da arena pelo nome. Se `EASE_DISTANCE` descer abaixo do que o taco anda num tick, o teste de malha fechada falha, e é para isso que existe.
5. **Como sabem que a IA do lugar 0 não está a ler o taco do lugar 1?** O teste do lugar 0 põe os dois tacos em sítios que dão comandos diferentes: lendo o seu, sai meio stick; lendo o outro, saía o stick todo.
