# `tests/test_hockey_ai.py`

**Em resumo:** estes testes confirmam que o adversário do computador decide bem: que as regras da sua máquina de estados levam ao modo certo, que defende onde o disco vai mesmo passar (ressaltos incluídos), que ataca pelo lado certo do disco e remata para o lado livre da baliza, que volta ao sítio depois de bater e que não repete a previsão sem precisar. Os últimos jogam jogadas a sério e verificam que a IA não marca na própria baliza, nos casos que antes falhavam e em 120 jogadas contra um jogador ao acaso.

Testa a IA do hóquei (`party/minigames/hockey/ai.py`) de quatro maneiras. Os testes da tabela verificam a função de transição sozinha. Os seguintes dão à IA um estado feito à mão e comparam o modo, o alvo ou o comando que sai. O de malha fechada põe a IA a comandar o taco verdadeiro, com a física verdadeira, durante um segundo, e vê onde o taco para. Os das jogadas correm o jogo inteiro, com o disco posto à mão, e contam os golos.

## O código, bloco a bloco

### Constantes e auxiliares

**Problema:** os testes usam as medidas do jogo (a arena, os tacos, as distâncias) em muitos sítios, e números escritos à mão escondiam o porquê e deixavam os testes fora de passo com o jogo.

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
NO_EVENTS: HockeyEvent = HockeyEvent(0)
RIVAL_OFF_CENTRE: float = 40.0  # world units the rival stands above or below the middle of its goal
# Where a stopped puck waits in front of the AI's goal, from the goal line: deeper than the
# paddle's centre reaches (PADDLE_REACH), within reach but with no room behind it, and just enough.
MOUTH_DEPTHS: tuple[float, ...] = (20.0, 50.0, 80.0)
RALLY_SECONDS: float = 3.0  # long enough to clear the puck, or to put it in
RALLY_TICKS: int = round(RALLY_SECONDS * TICK_RATE)
RALLIES: int = 60  # per seat: 60 rallies of RALLY_TICKS are 10 800 ticks, the issue's 10 000 and more
RALLY_SEED: int = 2026  # any fixed seed: the same rallies on every run
RANDOM_HOLD_TICKS: tuple[int, int] = (5, 30)  # the random player keeps each stick this many ticks
GOAL_SIDE: tuple[float, float] = (-1.0, 1.0)  # per seat, the sign of x towards its own goal
# Rallies that ended in an own goal against a rival standing still, found by searching random
# starts. By a side wall: the puck near it and the paddle in front, on the wall side, where the
# shorter way round passes between the puck and the wall and the paddle does not fit.
BY_A_WALL: tuple[tuple[int, float, float, float, float], ...] = (  # seat, puck x and y, paddle x and y
    (0, 136.1, 65.5, 237.7, 58.7),
    (0, 136.1, 534.5, 237.7, 541.3),
    (1, 628.2, 540.5, 572.5, 526.3),
    (1, 628.2, 59.5, 572.5, 73.7),
)
# Sliding at the AI's goal slower than a shot, so it attacks the puck instead of waiting for it.
SLIDING_IN: tuple[tuple[int, float, float, float, float], ...] = (  # seat, puck x, y, vx and vy
    (0, 186.0, 233.0, -113.0, -48.0),
    (0, 113.0, 547.0, -115.0, 40.0),
    (1, 687.0, 547.0, 115.0, 40.0),
    (1, 458.0, 114.0, 109.0, 84.0),
    (0, 74.0, 451.0, -138.0, -95.0),
    (0, 75.0, 420.0, -130.0, -18.0),
    (1, 746.0, 314.0, 72.0, 81.0),
    (1, 721.0, 51.0, 129.0, 93.0),
    (0, 98.0, 496.0, -122.0, 24.0),  # these two only without looking ahead (LEAD_SECONDS at 0)
    (1, 739.0, 338.0, 139.0, -35.0),
)
# Also sliding at the goal, but on into the strip deeper than the paddle reaches, right beside it:
# a paddle that waited there, because the way home passed near the puck, was in the puck's way.
SLIDING_OUT_OF_REACH: tuple[tuple[int, float, float, float, float], ...] = (  # as in SLIDING_IN
    (0, 45.0, 212.0, -45.0, 35.0),
    (0, 51.0, 385.0, -71.0, -57.0),
    (1, 742.0, 245.0, 105.0, 87.0),
    (1, 757.0, 269.0, 51.0, 77.0),
)
# The paddle between the puck and the centre line, where it ends up after a strike: the way round
# looked blocked on both sides there, and the paddle went home straight through the puck.
BY_THE_CENTRE_LINE: tuple[tuple[int, float, float, float, float], ...] = (  # as in BY_A_WALL
    (1, 488.0, 288.0, 438.0, 286.0),
    (0, 312.0, 288.0, 362.0, 286.0),
)
# By a side wall and the centre line at once: the shorter way round passes between the puck and the
# wall, the longer one beyond the centre line, where the paddle cannot go.
CORNERED: tuple[tuple[int, float, float, float, float], ...] = (  # as in BY_A_WALL
    (0, 332.5, 513.4, 366.2, 552.4),
    (1, 466.7, 74.6, 441.7, 34.1),
)
# Stopped against a side wall, so close that the paddle's centre cannot get level with the puck's
# (issue #58): the spot behind it, as seen from either post, is beyond the wall.
AGAINST_A_SIDE_WALL: tuple[tuple[int, float, float], ...] = (  # seat, puck x and y
    (0, 263.0, 584.0),
    (0, 263.0, 16.0),
    (1, 537.0, 584.0),
    (1, 537.0, 16.0),
)
# A shot that has already gone past the AI's paddle, with the paddle behind it (issue #58).
PAST_THE_PADDLE: tuple[tuple[int, PuckState, tuple[float, float]], ...] = (  # seat, puck, paddle
    (1, PuckState(650.0, 300.0, 200.0, 0.0), (600.0, 300.0)),
    (0, PuckState(150.0, 300.0, -200.0, 0.0), (200.0, 300.0)),
)
# A shot coming down at the goal at an angle, with the paddle still in front of it and a touch to
# one side: the paddle stepped aside, as if the shot had gone past it, and let it in (issue #58,
# found in a whole match, seed 17).
IN_FRONT_OF_AN_ANGLED_SHOT: tuple[tuple[int, PuckState, tuple[float, float]], ...] = (  # as below
    (1, PuckState(673.0, 145.0, 196.0, 199.0), (699.0, 187.0)),
    (0, PuckState(127.0, 145.0, -196.0, 199.0), (101.0, 187.0)),
)
# The line from the puck to the free post crosses the foot of the L, and the shot came back into
# the AI's own goal (issue #58).
OBSTACLE_IN_THE_WAY: tuple[tuple[int, PuckState, tuple[float, float]], ...] = (  # as in PAST_THE_PADDLE
    (1, PuckState(419.2, 92.9, -6.7, -226.8), (701.9, 443.2)),
)


def _state(puck_y: float, paddle: PaddleState, seat: int = 1) -> HockeyState:
    """The puck on the centre line at `puck_y`, the AI's paddle as given, the other one at its start."""
    other = PaddleState(LEFT_GUARD_X if seat == 1 else RIGHT_GUARD_X, CENTRE_Y)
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
- `RIVAL_OFF_CENTRE` põe o taco rival 40 acima ou abaixo do meio da baliza, para o lado livre ser claro.
- `MOUTH_DEPTHS` são três distâncias à linha de golo para um disco parado à frente da baliza da IA. A 20, o centro do disco está mais fundo do que o centro do taco chega (31). A 50, o taco chega lá, mas não tem espaço para se pôr atrás do disco. A 80, tem o espaço à justa.
- `RALLY_TICKS`, `RALLIES` e `RALLY_SEED`: cada jogada dura 3 s (180 ticks), e há 60 por lado, que dão 10 800 ticks, mais do que os 10 000 que a issue pede. A semente fixa faz as mesmas jogadas em todas as corridas: um teste ao acaso que mudasse de corrida para corrida não se podia repetir.
- `RANDOM_HOLD_TICKS`: o jogador ao acaso mantém cada stick entre 5 e 30 ticks. Mudar em todos os ticks deixava-o a tremer no sítio.
- `GOAL_SIDE` é, para cada lugar, o sinal do x na direção da sua baliza: −1 para o 0, que defende a esquerda, e +1 para o 1. Serve para escrever um teste uma vez, para o lugar 1, e espelhá-lo para o 0 (`_for_seat`, abaixo).
- `BY_A_WALL` e `SLIDING_IN` são jogadas que acabavam em autogolo, com o rival parado. Encontraram-se procurando entre milhares de começos ao acaso, e ficam escritas com os números exatos, para o teste as repetir sempre iguais. As de `BY_A_WALL` têm o disco perto de uma parede de lado e o taco à frente dele, do lado da parede. As de `SLIDING_IN` têm o disco a deslizar para a baliza da IA, mais devagar do que um remate, por isso a IA ataca-o em vez de esperar por ele na linha. Ficaram só as que davam autogolo na versão em que foram encontradas, que não é a de antes da issue: das seis primeiras encontradas, duas já não davam com os números arredondados e saíram. As outras seis vieram de tentativas de correção que falharam, e cada comentário ou a secção do teste diz qual.
- `SLIDING_OUT_OF_REACH` também tem o disco a deslizar para a baliza, mas este segue até à faixa mais funda do que o taco alcança, mesmo ao lado dele. Aí, qualquer toque empurra o disco para a baliza.
- `BY_THE_CENTRE_LINE` tem o taco entre o disco e a linha do meio, onde fica depois de um remate. Os dois foram encontrados pelo `qa`.
- `CORNERED` tem o disco perto de uma parede de lado e da linha do meio ao mesmo tempo, sem espaço para a volta por nenhum dos lados. Os dois casos saíram de uma procura entre começos ao acaso, a comparar o código com uma cópia sem a verificação da linha do meio.
- Os três seguintes são os casos que a revisão independente encontrou depois da issue #12, e que a issue #58 corrigiu. O primeiro de cada um é o da issue, com os mesmos números; os outros são o mesmo caso noutra parede ou no outro lado.
  - `AGAINST_A_SIDE_WALL`: o disco parado encostado a uma parede de lado (a 16 dela, com raio 12, sobram 4). O ponto atrás dele, visto de qualquer poste, fica para lá da parede.
  - `PAST_THE_PADDLE`: um remate a 200 por segundo para a baliza da IA, com o taco 50 atrás do disco, na mesma faixa.
  - `IN_FRONT_OF_AN_ANGLED_SHOT`: um remate na diagonal, a descer para a baliza, com o taco ainda à frente dele e 42 ao lado. Não veio da revisão: veio da primeira versão da correção, que o deixava entrar (`ai.md`, `_guard`). Encontrou-se numa partida inteira da ferramenta, na semente 17. O segundo é o espelho do primeiro.
  - `OBSTACLE_IN_THE_WAY`: o disco a subir, encostado ao L, e o taco longe. É o caso do canto de dentro do L (`ai.md`, `_post`). Não tem espelho: o L só está de um lado.

### Os auxiliares da FSM

**Problema:** para provocar cada evento da FSM, os testes precisam de pôr o disco em qualquer sítio com qualquer velocidade, e de contar quantas vezes a previsão da trajetória corre.

```python
def _moving(x: float, y: float, vx: float, vy: float, paddle: PaddleState | None = None) -> HockeyState:
    """The puck anywhere, moving; the right seat's paddle as given, or on its spot."""
    paddles = (PaddleState(LEFT_GUARD_X, CENTRE_Y), paddle or _right_paddle())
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
- `_facing_rival` faz o mesmo para qualquer dos lados, e põe também o taco rival a uma altura escolhida, com eventos à escolha. Serve os testes do ataque:

**Problema:** a IA joga nos dois lugares, e escrever cada teste duas vezes, uma ao contrário da outra, era repetir tudo; os testes escrevem as posições para o lugar da direita e um espelho trata do da esquerda.

```python
def _for_seat(seat: int, x: float) -> float:
    """An x written for the right seat, mirrored onto the left half for seat 0. The same mirror
    takes it back."""
    return ARENA_WIDTH / 2 + GOAL_SIDE[seat] * (x - ARENA_WIDTH / 2)


def _facing_rival(
    x: float, y: float, vx: float, vy: float, rival_y: float, events: HockeyEvent = NO_EVENTS,
    seat: int = 1,
) -> HockeyState:
    """The puck anywhere, moving; the AI's paddle on its spot, and the rival's on its own guard
    line at `rival_y`. The puck's x and vx are written for the right seat, and mirrored for seat 0."""
    ai_paddle = PaddleState(_for_seat(seat, RIGHT_GUARD_X), CENTRE_Y)
    rival = PaddleState(_for_seat(seat, LEFT_GUARD_X), rival_y)
    paddles = (rival, ai_paddle) if seat == 1 else (ai_paddle, rival)
    puck = PuckState(_for_seat(seat, x), y, GOAL_SIDE[seat] * vx, vy)
    return HockeyState(0, events, (0, 0), Outcome.PLAYING, puck, paddles)
```

- **O espelho.** Os testes escrevem as posições para o lugar 1, o da direita. `_for_seat` vira um x para o lado esquerdo quando o lugar é o 0: reflete-o na linha do meio (400). Por exemplo, 550 passa a 250. Aplicado duas vezes, volta ao início, por isso serve também para comparar o alvo da IA do lugar 0 com os números escritos para o 1. A velocidade em x espelha-se trocando o sinal, com `GOAL_SIDE`.
- O valor por omissão de `events` é a constante `NO_EVENTS`, um tick sem choques. Um teste passa `HockeyEvent.PUCK_HIT_WALL` para fingir um ressalto.

Para os testes que precisam do taco da IA fora do seu sítio, há um terceiro:

**Problema:** alguns testes precisam do taco da IA fora do seu sítio de guarda, com os números já escritos para o lado certo.

```python
def _placed(seat: int, puck: PuckState, paddle: tuple[float, float]) -> HockeyState:
    """The puck as given, the AI's paddle at `paddle`, and the rival's on its spot."""
    ai_paddle = PaddleState(paddle[0], paddle[1])
    rival = PaddleState(LEFT_GUARD_X if seat == 1 else RIGHT_GUARD_X, CENTRE_Y)
    paddles = (rival, ai_paddle) if seat == 1 else (ai_paddle, rival)
    return HockeyState(0, NO_EVENTS, (0, 0), Outcome.PLAYING, puck, paddles)
```

- `_placed` põe o disco e o taco da IA onde o teste quiser, sem espelho: os números já vêm escritos para o lado certo. Serve os casos encontrados nas jogadas, como o disco junto à parede do fundo ou a caminho de casa do taco.

Dois auxiliares de geometria verificam o que o ataque faz, sem depender das contas da própria IA:

**Problema:** o ataque da IA não pode empurrar o disco para a própria baliza, e para o verificar sem repetir as contas da IA os auxiliares dizem para onde o primeiro toque empurra o disco e quão perto passa o caminho do taco.

```python
def _first_push(
    state: HockeyState, seat: int, target: tuple[float, float]
) -> tuple[float, float] | None:
    """Which way the AI's paddle, going straight from where it is to `target`, pushes the puck on
    the first touch: along the line between the two centres, from the paddle's to the puck's. None
    if that way never touches the puck."""
    paddle, puck = state.paddles[seat], state.puck
    dx, dy = target[0] - paddle.x, target[1] - paddle.y
    fx, fy = paddle.x - puck.x, paddle.y - puck.y
    a, b = dx * dx + dy * dy, 2 * (fx * dx + fy * dy)
    discriminant = b * b - 4 * a * (fx * fx + fy * fy - (PUCK_RADIUS + PADDLE_RADIUS) ** 2)
    if discriminant < 0:
        return None
    along = (-b - math.sqrt(discriminant)) / (2 * a)  # the first of the two touches on the line
    if not 0.0 <= along <= 1.0:
        return None
    return puck.x - (paddle.x + along * dx), puck.y - (paddle.y + along * dy)


def _closest_approach(
    point: tuple[float, float], start: tuple[float, float], end: tuple[float, float]
) -> float:
    """How near a straight way from `start` to `end` comes to `point`; a way of no length is just
    its start."""
    (px, py), (ax, ay), (bx, by) = point, start, end
    dx, dy = bx - ax, by - ay
    squared = dx * dx + dy * dy
    along = 0.0 if squared == 0.0 else min(max(((px - ax) * dx + (py - ay) * dy) / squared, 0.0), 1.0)
    return math.hypot(ax + along * dx - px, ay + along * dy - py)
```

- `_first_push` responde a "para onde vai o disco no primeiro toque". O taco anda em linha reta do sítio onde está até ao alvo: num momento `along` entre 0 e 1, o centro dele está em `paddle + along × (dx, dy)`. Toca no disco quando a distância entre os centros é 42, o raio do disco mais o do taco. Isso dá uma equação do segundo grau em `along`, resolvida pela fórmula resolvente: com o discriminante negativo, a reta nunca chega a 42 do disco. Das duas soluções, a menor é a do primeiro toque.
- No choque de dois círculos, o empurrão vai ao longo da linha que une os centros, do taco para o disco (`p06_fisica.md`). Com o disco quase parado, como nestes testes, é para aí que ele sai. É esse o vetor devolvido. O teste só olha para os sinais: para que lado em x e para que lado em y.
- `_closest_approach` é a distância de um ponto a um segmento, a mesma conta do `_segment_distance` da IA (`ai.md`), escrita outra vez aqui de propósito: um teste que usasse a função da IA para verificar a IA não apanhava um erro nela.
- Um caminho sem comprimento, com o alvo no sítio onde o taco já está, dava uma divisão por zero. Quando a IA fica parada à espera, é isso que acontece, por isso o auxiliar trata esse caso: a distância é a do próprio taco.
- `CountingLookAhead` é a previsão verdadeira, com um contador: herda dela e conta cada chamada antes de passar à verdadeira (`super()`). A IA recebe-a no construtor, e o teste vê quantas vezes a física correu.

### A tabela de transições

**Problema:** a IA muda de modo segundo uma tabela, e um engano nela, ou na prioridade entre sinais, mudava o comportamento sem ninguém dar por isso.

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

### As saídas da FSM: Mealy (`MealyOutputTest`, #42)

**Problema:** a IA toca um som em algumas transições, e o som depende do modo de onde parte e do evento que a faz mudar, como numa máquina de Mealy (P5 pp.14–15). Os testes têm de provar a tabela de saídas, que ela só soa em transições, e que o mesmo modo de chegada soa ou não conforme o evento.

```python
class MealyOutputTest(unittest.TestCase):
    """The FSM's sounds (#42): an output on some transitions, which depends on the mode and on the
    cue, as in a Mealy machine (P5 pp.14-15)."""

    def setUp(self) -> None:
        self.audio: RecordingAudio = RecordingAudio()
        services.provide_audio(self.audio)
        self.addCleanup(services.provide_audio, None)  # the null service back, for the tests after

    def test_each_output_of_the_table_sits_on_a_transition(self) -> None:
        outputs = {
            (Mode.DEFEND, Cue.PUCK_IN_REACH): Sound.AI_ATTACK,
            (Mode.RECOVER, Cue.PUCK_IN_REACH): Sound.AI_ATTACK,
            (Mode.ATTACK, Cue.PUCK_COMING): Sound.AI_ALARM,
            (Mode.RECOVER, Cue.PUCK_COMING): Sound.AI_ALARM,
        }
        self.assertEqual(OUTPUTS, outputs)
        for (mode, cue), sound in outputs.items():
            with self.subTest(mode=mode, cue=cue):
                self.assertNotEqual(next_mode(mode, [cue]), mode)  # never on a self-loop
                self.assertEqual(step(mode, [cue]), (TRANSITIONS[(mode, cue)], sound))

    def test_without_a_rule_the_mode_stays_and_says_nothing(self) -> None:
        self.assertEqual(step(Mode.ATTACK, [Cue.AT_HOME]), (Mode.ATTACK, None))
        self.assertEqual(step(Mode.DEFEND, [Cue.PUCK_COMING]), (Mode.DEFEND, None))  # the self-loop
```

- **O `setUp` troca o áudio** pelo `RecordingAudio`, que anota cada som pedido ([`doubles.md`](doubles.md)). O `addCleanup` repõe o serviço nulo no fim de cada teste, passe ou falhe, para o provider não ficar para os testes seguintes (Service Locator, P4 pp.36–37).
- **A tabela inteira, escrita à mão.** O teste compara o `OUTPUTS` (a função de saída λ) com o que esperamos, entrada a entrada. Uma saída a mais ou a menos falha.
- **Cada saída está numa transição que muda de modo.** O `next_mode` de cada par dá outro modo, nunca o mesmo. Um som num laço (Defender → Defender a cada remate) soaria muitas vezes seguidas.
- **O `step` devolve o par:** o modo seguinte da tabela δ (`TRANSITIONS`) e o som da tabela λ. É a forma do slide: (estado, evento) → (estado seguinte, saída).
- **Sem regra, nada muda e nada soa:** Atacar com «em casa» não tem regra, e o laço Defender com remate muda nada e não soa.

**Problema:** dentro do jogo, a IA tem de tocar o som uma vez por transição, e o mesmo modo de chegada tem de soar ou não conforme o evento. É isto que faz dela Mealy e não Moore.

```python
    def test_going_for_the_puck_sounds_once(self) -> None:
        ai = HockeyAI(1)
        ai.poll(1, _moving(550.0, CENTRE_Y, SLOW, 0.0))
        ai.poll(2, _moving(550.0, CENTRE_Y, SLOW, 0.0))
        self.assertIs(ai.mode, Mode.ATTACK)
        self.assertEqual(self.audio.played, [Sound.AI_ATTACK])

    def test_defend_entered_from_recover_sounds_only_when_a_shot_sends_it(self) -> None:
        """The same mode, entered by two cues: at home it is silent, from a shot it is the alarm. A
        Moore machine, whose output depends on the mode alone, could not tell the two apart."""
        home = _moving(300.0, CENTRE_Y, -500.0, 0.0)  # the paddle back on its spot, the puck far away
        shot = _moving(450.0, CENTRE_Y, 500.0, 0.0, _right_paddle(x=560.0))  # a shot, the paddle not yet home
        for last, alarm in ((home, False), (shot, True)):
            with self.subTest(alarm=alarm):
                ai = HockeyAI(1)
                ai.poll(1, _moving(550.0, CENTRE_Y, SLOW, 0.0))  # attack
                ai.poll(2, _moving(520.0, CENTRE_Y, -500.0, 0.0, _right_paddle(x=560.0)))  # recover
                self.audio.played.clear()
                ai.poll(3, last)
                self.assertIs(ai.mode, Mode.DEFEND)
                self.assertEqual(self.audio.played, [Sound.AI_ALARM] if alarm else [])
```

- **Uma vez só:** o disco lento ao alcance põe a IA a atacar no primeiro tick. No segundo, o mesmo estado não muda o modo, e o som não se repete. A lista tem um `AI_ATTACK`.
- **O teste que prova Mealy.** As duas jogadas levam a IA a Atacar e depois a Recuperar (o disco vai-se embora). No terceiro tick, as duas acabam em Defender, mas por eventos diferentes. Em `home`, o disco está longe e o taco já está no seu sítio: o evento é «em casa», e não soa. Em `shot`, o disco vem para a baliza da IA com o taco ainda fora do sítio: o evento é «remate», e soa o alarme.
- Numa máquina de Moore, a saída depende só do estado. As duas jogadas chegam ao mesmo estado, e por isso Moore daria o mesmo som nas duas. O teste falha numa versão que toque o som pelo modo de chegada.
- **Cuidado:** as saídas de Atacar sozinhas parecem Moore, porque as duas transições que chegam a Atacar soam igual. A prova está nas que chegam a Defender ([`p05_fsm.md`](../../p05_fsm.md)).
- O `clear` apaga o `AI_ATTACK` dos dois primeiros ticks, para o teste ler só o terceiro.

### Os modos com estados do jogo

**Problema:** a IA tem de esperar o disco onde ele vai cruzar a linha de guarda e não onde está agora, mesmo depois de um ressalto na parede.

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

**Problema:** a previsão da trajetória corre até 90 passos de física (1,5 s de jogo), e sem guardar o resultado repetia-se em todos os ticks do mesmo remate.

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

**Problema:** no ataque, a IA tem de rematar ao poste livre sem nunca empurrar o disco para a própria baliza, e de ficar a recuperar depois de bater, sem oscilar entre modos.

```python
    def test_a_puck_drifting_in_its_half_is_shot_at_the_free_post(self) -> None:
        """The free post is the one away from the rival's paddle: with the rival above the middle
        of its goal, the paddle's way first touches the puck where the hit pushes it towards the
        rival's goal and down, and the other way round. The stick points straight at the target."""
        cases = ((CENTRE_Y - RIVAL_OFF_CENTRE, True), (CENTRE_Y + RIVAL_OFF_CENTRE, False))
        for seat in range(PLAYERS):
            for rival_y, shoots_low in cases:
                with self.subTest(seat=seat, rival_y=rival_y):
                    ai = HockeyAI(seat)
                    state = _facing_rival(550.0, CENTRE_Y, SLOW, 0.0, rival_y, seat=seat)
                    commands = list(ai.poll(1, state))
                    self.assertIs(ai.mode, Mode.ATTACK)
                    push = _first_push(state, seat, ai.target)
                    assert push is not None
                    self.assertLess(push[0] * GOAL_SIDE[seat], 0.0)  # at the rival's goal
                    self.assertEqual(push[1] > 0.0, shoots_low)  # y grows downwards
                    self.assertEqual(len(commands), 1)
                    move, paddle = commands[0], state.paddles[seat]
                    assert isinstance(move, Move)
                    aim = math.atan2(ai.target[1] - paddle.y, ai.target[0] - paddle.x)
                    self.assertAlmostEqual(math.atan2(move.y, move.x), aim)

    def test_from_the_wrong_side_it_goes_round_the_puck_first(self) -> None:
        """Between the puck and the rival's goal, the straight line to behind the puck runs through
        it and pushes it at its own goal: the paddle aims beside the puck instead, on a way that
        does not touch it."""
        ai = HockeyAI(1)
        paddle = _right_paddle(x=600.0)
        ai.poll(1, _moving(650.0, CENTRE_Y, SLOW, 0.0, paddle))
        self.assertIs(ai.mode, Mode.ATTACK)
        clear_of_the_puck = PUCK_RADIUS + PADDLE_RADIUS
        self.assertGreaterEqual(abs(ai.target[1] - CENTRE_Y), clear_of_the_puck)
        way = _closest_approach((650.0, CENTRE_Y), (paddle.x, paddle.y), ai.target)
        self.assertGreaterEqual(way, clear_of_the_puck)

    def test_while_the_puck_goes_away_in_its_half_it_keeps_recovering(self) -> None:
        """Just after a hit the puck is still in this half. An attack started again would end on
        the next tick, as the puck goes away, and the stick would flip on every tick."""
        ai = HockeyAI(1)
        ai.poll(1, _moving(550.0, CENTRE_Y, SLOW, 0.0))
        for tick, x in enumerate((520.0, 512.0, 504.0), start=2):
            ai.poll(tick, _moving(x, CENTRE_Y, -500.0, 0.0, _right_paddle(x=560.0)))
            self.assertIs(ai.mode, Mode.RECOVER)
```

- **Remate ao poste livre**, nos dois lados: o disco desliza devagar na metade da IA, e o taco está atrás dele, alinhado. Com o rival 40 acima do meio da sua baliza, o primeiro toque do taco tem de empurrar o disco para a baliza do rival e para baixo, a caminho do poste de baixo; com o rival abaixo, para cima. Em y, o ecrã cresce para baixo. Sai um só `Move`, e aponta direito ao alvo: o ângulo do stick é o ângulo do taco ao alvo (`math.atan2`).
- **Porque o teste olha para o toque, e não para o alvo.** O alvo do remate fica 40 para lá do ponto de toque, na reta que vem do taco (`_strike`, em `ai.md`). Essa reta pode ir um pouco para cima mesmo quando o remate vai para baixo, por isso a altura do alvo não diz o poste. O que decide o remate é o sítio onde o taco toca no disco. Com o remate da primeira versão desta issue, que apontava através do centro do disco, os quatro casos falham: o toque empurrava o disco para o lado contrário ao do poste.
- **Ataque pelo lado errado:** o taco está à frente do disco (mais à esquerda). A reta até ao ponto atrás do disco atravessava-o, e era assim que a IA marcava na própria baliza. Agora o alvo fica ao lado do disco, a pelo menos 42 da sua altura (a soma dos raios), e o caminho reto do taco até lá passa sempre a 42 ou mais do centro do disco (`_closest_approach`). A primeira condição sozinha deixava passar um alvo ao lado do disco com um caminho que lhe toca.
- **Os dois primeiros mudaram com a issue #12.** O primeiro exigia o comando `Move(1, -1.0, 0.0)`, um remate ao meio da baliza, e o segundo um alvo atrás do disco logo no primeiro tick. Os dois descreviam o comportamento antigo. Com o código antigo, as versões novas falham.
- **Depois de um remate, sem oscilar:** logo a seguir a um remate, o disco ainda está na metade da IA, já à frente do taco e a fugir a 500. A IA passa a Recuperar e fica a Recuperar nos ticks seguintes. Com os eventos antigos, voltava a Atacar no tick 3: "disco ao alcance" valia ao mesmo tempo que "disco a ir-se" (`ai.md`, `_cues`). Este teste falhou primeiro.

**Problema:** a FSM tem de fazer o percurso completo, de atacar a recuperar e a defender, e um remate contra a baliza tem de interromper um ataque.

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

**Problema:** dado um estado, a IA tem de dar o stick certo: todo longe do alvo, menos perto dele, nada quando lá está, e só quando muda.

```python
    def test_far_from_the_puck_height_it_pushes_the_stick_all_the_way(self) -> None:
        self.assertEqual(
            self.poll(HockeyAI(1), 1, _state(CENTRE_Y - FAR, _right_paddle())), [Move(1, 0.0, -1.0)]
        )
        self.assertEqual(
            self.poll(HockeyAI(1), 1, _state(CENTRE_Y + FAR, _right_paddle())), [Move(1, 0.0, 1.0)]
        )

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

**Problema:** um controlador que se testa só um comando de cada vez pode oscilar sem ninguém notar; com o taco verdadeiro a mexer-se vê-se se chega à altura do disco sem a passar.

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

### O ataque: o poste fica, o disco fundo não se toca

**Problema:** a IA não pode mudar de poste a meio de um ataque sem motivo, nem tentar tocar num disco tão fundo que qualquer toque o empurra para dentro da sua baliza.

```python
class HockeyAIAttackTest(unittest.TestCase):
    def test_the_post_holds_until_a_hit_or_a_bounce(self) -> None:
        """Chosen again on every tick, the post would flip while the two are about even, and the
        paddle would shake in front of the puck."""
        above, below = CENTRE_Y - RIVAL_OFF_CENTRE, CENTRE_Y + RIVAL_OFF_CENTRE
        for seat in range(PLAYERS):
            with self.subTest(seat=seat):
                ai = HockeyAI(seat)
                ai.poll(1, _facing_rival(550.0, CENTRE_Y, SLOW, 0.0, above, seat=seat))
                aimed = ai.target
                ai.poll(2, _facing_rival(550.0, CENTRE_Y, SLOW, 0.0, below, seat=seat))
                self.assertEqual(ai.target, aimed)
                bounced = _facing_rival(550.0, CENTRE_Y, SLOW, 0.0, below, HockeyEvent.PUCK_HIT_WALL, seat)
                ai.poll(3, bounced)
                push = _first_push(bounced, seat, ai.target)
                assert push is not None
                self.assertLess(push[1], 0.0)  # chosen again: now the high post

    def test_a_puck_deeper_than_its_paddle_reaches_is_left_alone(self) -> None:
        """Past the deepest spot the paddle's centre reaches, a touch can only come from in front
        and push the puck into its own goal: the paddle goes back to its spot instead."""
        for seat in range(PLAYERS):
            with self.subTest(seat=seat):
                ai = HockeyAI(seat)
                deep_x = ARENA_WIDTH - PADDLE_REACH / 2
                ai.poll(1, _facing_rival(deep_x, CENTRE_Y, SLOW, 0.0, CENTRE_Y, seat=seat))
                self.assertIs(ai.mode, Mode.ATTACK)
                self.assertEqual(ai.target, (_for_seat(seat, RIGHT_GUARD_X), CENTRE_Y))
```

- **O poste fica até a um choque**, nos dois lados. No tick 1, com o rival acima, a IA escolhe o poste de baixo. No tick 2 o rival passou para baixo, mas não houve choque: o alvo não muda. No tick 3 há um ressalto na parede (`PUCK_HIT_WALL`), a escolha refaz-se, e agora o primeiro toque empurra o disco para cima, para o poste de cima. É o mesmo comportamento da previsão da defesa, testado pelo contador.
- **O disco fundo não se toca**, nos dois lados. O disco está a meio caminho entre o ponto mais fundo a que o centro do taco chega e a linha de golo. Qualquer toque vinha da frente e empurrava-o para dentro: a IA está a Atacar, mas o alvo é o sítio de guarda. No lugar 0, o disco e o sítio de guarda espelham-se com `_for_seat`.

Entre os dois está um teste da issue #58:

**Problema:** depois de um serviço o rival pode estar noutro sítio, e a IA tem de escolher o poste outra vez.

```python
    def test_a_serve_chooses_the_post_again(self) -> None:
        """A serve puts the puck somewhere else in one jump, as a hit or a bounce sends it another
        way: the post chosen before it no longer says where the free side is."""
        above, below = CENTRE_Y - RIVAL_OFF_CENTRE, CENTRE_Y + RIVAL_OFF_CENTRE
        for seat in range(PLAYERS):
            with self.subTest(seat=seat):
                ai = HockeyAI(seat)
                ai.poll(1, _facing_rival(550.0, CENTRE_Y, SLOW, 0.0, above, seat=seat))
                served = _facing_rival(550.0, CENTRE_Y, SLOW, 0.0, below, HockeyEvent.SERVE, seat)
                ai.poll(2, served)
                self.assertIs(ai.mode, Mode.ATTACK)  # the same mode: only the event says to look again
                push = _first_push(served, seat, ai.target)
                assert push is not None
                self.assertLess(push[1], 0.0)  # the high post, away from the rival now below
```

- **O serviço refaz o poste**, nos dois lados. É o teste anterior com `SERVE` no lugar do ressalto, e sem o tick do meio. No tick 1, com o rival acima, a IA escolhe o poste de baixo. No tick 2 há um serviço e o rival está abaixo. O modo não muda, por isso só o evento pode dizer à IA que escolha outra vez. O primeiro toque tem de empurrar o disco para cima.
- **Falhou antes da correção**, nos dois lados: o `SERVE` não estava em `TRAJECTORY_EVENTS`, e o poste de baixo sobrevivia ao serviço.
- O `assertIs(ai.mode, Mode.ATTACK)` garante que o teste prova o que diz. Se o modo mudasse, a escolha refazia-se pela mudança de modo, e o teste passava mesmo sem a correção.

Os quatro seguintes nasceram de casos que a primeira versão desta issue errava:

**Problema:** nos casos que a primeira versão errava, o caminho do taco passava pelo disco e empurrava-o para a própria baliza, ou a IA nem jogava um disco junto a uma parede.

```python
    def test_with_the_puck_on_its_way_home_it_waits_where_it_is(self) -> None:
        """A puck too deep to play, and the straight way home brushing past it: that touch would
        push it in, so the paddle stays put. Stopped there, the puck is served again in 3 s."""
        state = _placed(1, PuckState(775.0, 290.0, 0.0, 0.0), (769.0, 245.0))
        ai = HockeyAI(1)
        ai.poll(1, state)
        paddle = state.paddles[1]
        way = _closest_approach((775.0, 290.0), (paddle.x, paddle.y), ai.target)
        self.assertGreaterEqual(way, PUCK_RADIUS + PADDLE_RADIUS)
```

- **A caminho de casa:** o disco está parado mais fundo do que o taco alcança, e o taco está acima dele, junto à parede do fundo. A reta para casa passava a 39 do centro do disco, menos do que os 42 de um toque. O teste não diz para onde a IA tem de ir: verifica só que o caminho até ao alvo nunca toca no disco. A IA cumpre-o ficando onde está.
- **Junto a uma parede** (`test_by_a_side_wall_it_aims_round_the_side_with_room`): com os casos de `BY_A_WALL`, o alvo não é o sítio de guarda e fica do lado do disco virado para o meio da arena. Desistir e ir para casa também evitava o autogolo, mas deixava o disco ali.
- **Junto à parede do fundo** (`test_a_puck_by_its_back_wall_is_played`): com o taco no sítio de guarda e o disco entre ele e a parede do fundo, a volta pode encostar a essa parede. Se a IA a contasse como falta de espaço, nunca jogava um disco ali.
- **Atrás do disco, mas fora da linha de tiro** (`test_behind_the_puck_but_off_the_shot_line_it_lines_up_first`): a 45 graus da linha, uma pancada mandava o disco bem ao lado do poste. O alvo tem de ser o ponto de alinhamento, a 52 do disco (`GET_BEHIND`) e atrás dele, e o caminho até lá não pode tocar no disco (`_first_push` dá `None`): primeiro alinha, depois remata. A primeira versão do teste só verificava o caminho. A revisão independente mostrou que passava com o cone a 60°: aí a IA rematava logo, falhava o disco, e o `_first_push` também dava `None`. Agora falha com o cone a 60° e com uma IA que desse sempre a volta ao disco.
- **Entre o disco e a linha do meio** (`test_between_the_puck_and_the_centre_line_it_goes_round`): com os casos de `BY_THE_CENTRE_LINE`, o alvo não é a posição do próprio taco nem o sítio de guarda. A IA dá a volta em vez de esperar pelo serviço.

### As jogadas no jogo verdadeiro

**Problema:** os testes de cima veem uma decisão de cada vez. O autogolo só aparece numa jogada inteira, com a física, os dois tacos e as paredes.

```python
class RallySimulation(HockeySimulation):
    """The real match with openings for the tests: put the puck and a paddle where a rally starts,
    and say whose paddle touched the puck last, to tell an own goal from the rival's goal."""

    def place_puck(self, puck: PuckState) -> None:
        body = self._puck
        body.x, body.y, body.vx, body.vy = puck.x, puck.y, puck.vx, puck.vy

    def place_paddle(self, seat: int, x: float, y: float) -> None:
        body = self._paddles[seat].body
        body.x, body.y = x, y

    @property
    def last_hitter(self) -> int | None:
        return self._hitter
```

- É o hóquei verdadeiro, com o `_play` inteiro (paredes, obstáculos, golos, power-ups), e com aberturas só para os testes. `place_puck` põe o disco onde a jogada começa, parado ou já a deslizar: recebe um `PuckState`, com posição e velocidade. `place_paddle` põe o taco de um lugar noutro sítio que não o de partida, para os casos junto às paredes. `last_hitter` diz que taco tocou no disco por último: é assim que se distingue um autogolo de um golo do adversário.
- É uma subclasse de teste, e não uma mudança no jogo: o `HockeySimulation` continua sem maneira de pôr o disco à mão. A ferramenta `tools/measure_own_goals.py` usa esta mesma classe e o mesmo jogador ao acaso, para os números e os testes falarem da mesma coisa.

**Problema:** para testar a IA em jogadas inteiras, faltam um rival que mexa ao acaso, um que fique parado, e o jogo verdadeiro com o disco e o taco postos onde o teste quiser.

```python
type Rival = Callable[[int, PlayerIntent], None]  # moves the other stick, once a tick


class RandomPlayer:
    """A player at random: a random stick, kept for a random few ticks, then another, given with
    the same Move commands as the keyboard."""

    __slots__ = ("_rng", "_hold")

    def __init__(self, rng: random.Random) -> None:
        self._rng: random.Random = rng
        self._hold: int = 0  # ticks left on the current stick

    def __call__(self, tick: int, intent: PlayerIntent) -> None:
        if self._hold <= 0:
            rng = self._rng
            Move(tick, rng.uniform(AXIS_MIN, AXIS_MAX), rng.uniform(AXIS_MIN, AXIS_MAX)).execute(intent)
            self._hold = rng.randint(*RANDOM_HOLD_TICKS)
        self._hold -= 1


def _stands_still(_tick: int, _intent: PlayerIntent) -> None:
    """A rival that never touches its stick: it waits on its spot, in the middle of its goal."""
```

- `Rival` é o tipo de quem joga do outro lado: uma função que recebe o tick e a intenção desse lugar. A instrução `type` dá-lhe um nome (PEP 695).
- `RandomPlayer` é um jogador ao acaso. Escolhe um stick ao acaso, mantém-no uns ticks e depois escolhe outro, sempre com `Move`, como o teclado (Command, P4 pp.3–7). O `__call__` faz com que o objeto se chame como uma função, por isso serve de `Rival`. O gerador de números ao acaso vem de fora, com semente, para as jogadas se repetirem.
- `_stands_still` é um rival que não mexe no stick: fica no seu sítio, no meio da baliza. Os parâmetros começam por `_` porque não se usam.

**Problema:** uma jogada tem de correr o jogo sem janela e dizer quem marcou e quem tocou por último, e o disco não pode nascer em cima do taco.

```python
def _at_rest(x: float, y: float) -> PuckState:
    return PuckState(x, y, 0.0, 0.0)


def _rally(
    seat: int, puck: PuckState, rival: Rival, paddle: tuple[float, float] | None = None
) -> tuple[int | None, int | None]:
    """One rally on the real match: the AI in `seat`, `rival` on the other stick, the puck as given
    and the AI's paddle at `paddle`, or on its spot, until a goal or RALLY_TICKS. Returns the seat
    that scored, or None, and the seat whose paddle touched the puck last, or None."""
    game = RallySimulation()
    game.place_puck(puck)
    if paddle is not None:
        game.place_paddle(seat, *paddle)
    ai, intents = HockeyAI(seat), (PlayerIntent(), PlayerIntent())
    state = game.initial_state()
    for tick in range(1, RALLY_TICKS + 1):
        for command in ai.poll(tick, state):
            command.execute(intents[seat])
        rival(tick, intents[1 - seat])
        score_before = state.score
        state = game.update(tick, intents, DT)
        if state.events & HockeyEvent.GOAL:
            return (0 if state.score[0] > score_before[0] else 1), game.last_hitter
    return None, game.last_hitter


def _own_goal(seat: int, scored: int | None, last_hitter: int | None) -> bool:
    """A goal in `seat`'s own goal, off its own paddle."""
    return scored == 1 - seat and last_hitter == seat


def _spot_clear_of(
    paddle: PaddleState, low_x: float, high_x: float, rng: random.Random
) -> tuple[float, float]:
    """A random spot for the puck between low_x and high_x, at any height, not touching `paddle`."""
    while True:
        x, y = rng.uniform(low_x, high_x), rng.uniform(PUCK_RADIUS, ARENA_HEIGHT - PUCK_RADIUS)
        if math.hypot(x - paddle.x, y - paddle.y) > PUCK_RADIUS + PADDLE_RADIUS:
            return x, y
```

- `_rally` é uma jogada: o game loop do jogo, sem janela. Em cada tick, a IA decide e os comandos dela vão para a intenção do seu lugar; o rival mexe no outro stick; o jogo avança um tick. Acaba no primeiro golo ou ao fim de 3 s. Devolve quem marcou e quem tocou por último. O taco da IA começa no seu sítio, salvo se o teste der outro (`paddle`). `_at_rest` é o disco parado num ponto.
- `_own_goal` diz se o resultado de uma jogada é um autogolo: golo na baliza da IA, com o último toque dela.
- O `initial_state()` depois de `place_puck` já vê o disco no sítio novo, porque a fotografia do tick 0 lê os corpos nesse momento (`minigame.md`).
- `_spot_clear_of` escolhe um sítio ao acaso para o disco que não fique em cima do taco. Um disco a nascer sobreposto ao taco era empurrado pela física no primeiro passo, e isso contava como um toque da IA que ela não fez.

### As jogadas: nenhum autogolo, e golos contra quem não se mexe

**Problema:** um autogolo é o erro mais visível que a IA pode fazer, por isso os casos em que acontecia ficam guardados, ao lado da prova de que marca contra um rival parado.

```python
class HockeyAIRallyTest(unittest.TestCase):
    """The AI on the real match, physics and all, from a puck put down at rest."""

    def test_a_puck_stopped_in_front_of_its_goal_is_never_pushed_in(self) -> None:
        """Between the guard line and the goal the paddle has to get round the puck to play it."""
        for seat in range(PLAYERS):
            for depth in MOUTH_DEPTHS:
                with self.subTest(seat=seat, depth=depth):
                    x = depth if seat == 0 else ARENA_WIDTH - depth
                    scored, _ = _rally(seat, _at_rest(x, CENTRE_Y), _stands_still)
                    self.assertNotEqual(scored, 1 - seat)

    def test_by_a_side_wall_it_goes_round_the_side_with_room(self) -> None:
        for seat, puck_x, puck_y, paddle_x, paddle_y in BY_A_WALL:
            with self.subTest(seat=seat, puck=(puck_x, puck_y)):
                puck = _at_rest(puck_x, puck_y)
                scored, last_hitter = _rally(seat, puck, _stands_still, (paddle_x, paddle_y))
                self.assertFalse(_own_goal(seat, scored, last_hitter))

    def test_between_the_puck_and_the_centre_line_it_does_not_push_the_puck_back(self) -> None:
        for seat, puck_x, puck_y, paddle_x, paddle_y in BY_THE_CENTRE_LINE:
            with self.subTest(seat=seat, puck=(puck_x, puck_y)):
                puck = _at_rest(puck_x, puck_y)
                scored, last_hitter = _rally(seat, puck, _stands_still, (paddle_x, paddle_y))
                self.assertFalse(_own_goal(seat, scored, last_hitter))

    def test_with_no_way_round_it_leaves_the_puck_alone(self) -> None:
        """Neither way round has room: going round past the centre line, the paddle stuck on the
        line would push the puck into its own goal."""
        for seat, puck_x, puck_y, paddle_x, paddle_y in CORNERED:
            with self.subTest(seat=seat, puck=(puck_x, puck_y)):
                puck = _at_rest(puck_x, puck_y)
                scored, last_hitter = _rally(seat, puck, _stands_still, (paddle_x, paddle_y))
                self.assertFalse(_own_goal(seat, scored, last_hitter))

    def test_a_puck_sliding_at_its_goal_is_not_pushed_in(self) -> None:
        """The puck moves while the paddle goes round it, so the way round is planned around
        where the puck is about to be."""
        for seat, x, y, vx, vy in SLIDING_IN:
            with self.subTest(seat=seat, puck=(x, y, vx, vy)):
                scored, last_hitter = _rally(seat, PuckState(x, y, vx, vy), _stands_still)
                self.assertFalse(_own_goal(seat, scored, last_hitter))

    def test_it_gets_out_of_the_way_of_a_puck_sliding_out_of_its_reach(self) -> None:
        """Deeper than the paddle reaches, any touch pushes the puck towards the goal, so the
        paddle has to keep off it, and a sliding puck can run into a paddle that stands still."""
        for seat, x, y, vx, vy in SLIDING_OUT_OF_REACH:
            with self.subTest(seat=seat, puck=(x, y, vx, vy)):
                scored, last_hitter = _rally(seat, PuckState(x, y, vx, vy), _stands_still)
                self.assertFalse(_own_goal(seat, scored, last_hitter))

    def test_from_its_serve_spot_it_scores_past_a_rival_standing_still(self) -> None:
        """A rival that does not move waits in the middle of its goal, where a shot at the middle
        always hits it."""
        for seat in range(PLAYERS):
            with self.subTest(seat=seat):
                x = SERVE_INSET if seat == 0 else ARENA_WIDTH - SERVE_INSET
                scored, _ = _rally(seat, _at_rest(x, CENTRE_Y), _stands_still)
                self.assertEqual(scored, seat)

    def test_against_a_random_player_it_scores_no_own_goal_in_10_800_ticks(self) -> None:
        """RALLIES rallies per seat, each from a puck at rest between the guard line and the goal
        line. Whole matches against a random player would not do: there the puck hardly ever stops
        behind the AI, and in 20 of them, 200 000 ticks, the AI that went through the puck scored
        one own goal."""
        rng = random.Random(RALLY_SEED)
        for seat in range(PLAYERS):
            with self.subTest(seat=seat):
                guard_x = LEFT_GUARD_X if seat == 0 else RIGHT_GUARD_X
                low_x, high_x = (PUCK_RADIUS, guard_x) if seat == 0 else (guard_x, ARENA_WIDTH - PUCK_RADIUS)
                own_goals = 0
                for _ in range(RALLIES):
                    x, y = _spot_clear_of(PaddleState(guard_x, CENTRE_Y), low_x, high_x, rng)
                    if _own_goal(seat, *_rally(seat, _at_rest(x, y), RandomPlayer(rng))):
                        own_goals += 1
                self.assertEqual(own_goals, 0)
```

- **Disco parado à frente da própria baliza.** Para os dois lados e as três distâncias de `MOUTH_DEPTHS`, o disco parado no meio da boca e um rival parado. A jogada não pode acabar em golo do rival. Como o rival não toca no disco, um golo dele só podia ser um autogolo. **Com o código antigo, falhou nos 6 casos.**
- **Junto a uma parede** (`BY_A_WALL`): o disco parado perto de uma parede de lado e o taco posto à frente dele, do lado da parede, nos dois lugares e nas duas paredes. Na primeira versão desta issue, a volta ia sempre pelo caminho mais curto, que aqui passava entre o disco e a parede, onde o taco não cabe: **os quatro davam autogolo**. Agora a IA vai pelo lado com espaço.
- **Entre o disco e a linha do meio** (`BY_THE_CENTRE_LINE`): o taco onde fica depois de um remate, com o disco parado à frente dele, do lado da baliza da IA. A primeira verificação de espaço via a volta tapada pela linha do meio dos dois lados, e o taco ia para casa através do disco: **os dois davam autogolo**. Agora a volta tem espaço (`ai.md`, `_has_room`).
- **Sem volta possível** (`CORNERED`): o caminho curto passa entre o disco e a parede, e o longo para lá da linha do meio. A IA deixa o disco, e a jogada não pode acabar em autogolo. Com uma cópia do código sem a verificação da linha do meio, **os dois davam autogolo**: o taco ia pelo longo, ficava preso na linha e empurrava o disco para trás.
- **A deslizar** (`SLIDING_IN`): o disco a deslizar para a baliza da IA, mais devagar do que um remate. Os quatro primeiros casos davam autogolo na primeira versão desta issue. Os quatro seguintes, na primeira tentativa de acabar com a troca de modos, em que o taco ficava na linha de guarda, no caminho de um disco que fugia de trás dele (`ai.md`, `_cues`). Os dois últimos, só sem a previsão de 0,1 s (`_lead`). Agora passam todos.
- **A sair do alcance** (`SLIDING_OUT_OF_REACH`): o disco a deslizar para a baliza segue até à faixa mais funda do que o taco alcança, ao lado do taco. Na primeira versão do `_retreat`, o taco ficava parado sempre que o caminho para casa passava perto do disco, e o disco batia-lhe e entrava: **os quatro davam autogolo**. Agora o taco só espera com o disco parado (`ai.md`, `_retreat`).
- **Os quatro testes da issue #58**, depois de `test_it_gets_out_of_the_way_of_a_puck_sliding_out_of_its_reach`:

**Problema:** a revisão da #58 encontrou mais quatro casos em que a IA falhava: o disco encostado a uma parede, o remate que já passou o taco, o remate que ainda está à frente dele e o obstáculo na linha de tiro.

```python
    def test_a_puck_against_a_side_wall_is_played_along_it(self) -> None:
        """The paddle cannot get behind the puck as seen from a post, so it plays the puck from as
        far behind as it reaches, along the wall, instead of waiting beside it until the serve."""
        for seat, x, y in AGAINST_A_SIDE_WALL:
            with self.subTest(seat=seat, puck=(x, y)):
                scored, last_hitter = _rally(seat, _at_rest(x, y), _stands_still)
                self.assertEqual(last_hitter, seat)
                self.assertFalse(_own_goal(seat, scored, last_hitter))

    def test_a_shot_past_its_paddle_is_not_pushed_in(self) -> None:
        """Chasing the shot to the guard line from behind, the paddle caught it up and pushed it in."""
        for seat, puck, paddle in PAST_THE_PADDLE:
            with self.subTest(seat=seat, puck=puck):
                scored, last_hitter = _rally(seat, puck, _stands_still, paddle)
                self.assertFalse(_own_goal(seat, scored, last_hitter))

    def test_a_shot_it_is_still_in_front_of_is_met(self) -> None:
        """Not yet past the paddle, the shot is met where it crosses the guard line, as before."""
        for seat, puck, paddle in IN_FRONT_OF_AN_ANGLED_SHOT:
            with self.subTest(seat=seat, puck=puck):
                scored, _ = _rally(seat, puck, _stands_still, paddle)
                self.assertNotEqual(scored, 1 - seat)

    def test_it_does_not_shoot_into_an_obstacle(self) -> None:
        for seat, puck, paddle in OBSTACLE_IN_THE_WAY:
            with self.subTest(seat=seat, puck=puck):
                scored, last_hitter = _rally(seat, puck, _stands_still, paddle)
                self.assertFalse(_own_goal(seat, scored, last_hitter))
```

- **Encostado a uma parede de lado** (`AGAINST_A_SIDE_WALL`): a IA tem de tocar no disco (`last_hitter == seat`), sem autogolo. Antes, a jogada acabava `(None, None)`: ninguém tocava no disco, e a IA ficava ao lado dele até ao fim. **Os quatro falharam antes da correção** (`ai.md`, `_within_reach`).
- **Um remate que já passou o taco** (`PAST_THE_PADDLE`): a jogada não pode acabar em autogolo. Pode acabar em golo do rival, que rematou: um remate a 200 por segundo, 50 à frente do taco, é difícil de apanhar. **Os dois falharam antes da correção**, com `(0, 1)` e `(1, 0)`: o taco perseguia o disco até à linha de guarda e empurrava-o (`ai.md`, `_guard`).
- **Um remate que ainda não passou o taco** (`IN_FRONT_OF_AN_ANGLED_SHOT`): o remate não pode entrar. É o contrário do teste anterior: este impede que a correção dele vá longe demais. **Falhou com a primeira versão da correção**, nos dois lados: o taco desviava-se e o disco entrava. Com a IA de antes da issue passa: o taco esperava o disco onde ele cruzava a linha, e defendia-o.
- **Um obstáculo na linha de tiro** (`OBSTACLE_IN_THE_WAY`): **falhou antes da correção**, com `(0, 1)`. Seguido tick a tick, o disco subia e descia entre a parede de cima e o pé do L, à direita da haste. O taco batia-lhe de cima e da direita, o disco ia contra a haste do L e voltava a 580 por segundo para a baliza da IA. A primeira correção, "escolher o outro poste", não chegava: as linhas para os dois postes batiam no L. Agora, sem linha livre, a IA não remata (`ai.md`, `_post`).
- Para os encontrar, a revisão usou o `_rally`, por isso os testes também o usam, com os números exatos da issue.
- **Do ponto de serviço, contra um rival parado.** O disco onde o jogo o põe num serviço, à frente do taco da IA. O rival espera no meio da baliza, onde um remate ao meio lhe bate sempre. A IA tem de marcar. **Com o código antigo, não marcava em nenhum dos lados.** A primeira versão desta issue marcava, mas pelo poste contrário ao que escolhia; é o teste do poste livre, acima, que apanha isso.
- **60 jogadas por lado contra um jogador ao acaso**, cada uma com o disco parado num sítio ao acaso entre a linha de guarda e a linha de golo. Conta os autogolos com `_own_goal`. Têm de ser zero. **Com o código antigo, deu 6 e 7.** Cada jogada dura até 3 s e acaba no primeiro golo, por isso 60 jogadas são até 10 800 ticks. Com a semente fixa, jogam-se 10 774 ticks no lugar 0 e 10 389 no 1, acima dos 10 000 da issue.
- **Porque não partidas inteiras.** Numa partida contra um jogador ao acaso, o disco quase nunca para atrás da IA: com o código antigo, 20 × 10 000 ticks de jogo deram um só autogolo, contra 374 em 2400 jogadas a começar atrás da linha de guarda (`tools/measure_own_goals.py`). Com partidas inteiras, o teste à letra da issue passava quase sempre sem corrigir nada. As jogadas começam onde o erro aparece.
- **A semente e o que fica de fora.** A semente fixa dá zero. Com 20 sementes, na ferramenta, o disco parado dá 0 autogolos em 2400 jogadas, e o disco a deslizar dá 3 (7 nas sementes 20 a 39); o `ai.md` (Números) diz o que se viu em cada um. Este teste só começa com o disco parado. Com outra semente, ainda pode aparecer um caso que nenhuma medição apanhou. Se falhar, vê-se a jogada tick a tick antes de mexer.
- O ficheiro de testes inteiro demora cerca de 2,5 s, quase tudo nas jogadas.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| FSM: estados, eventos e a tabela de transições | P5 pp.2–3, 17 | `TransitionTableTest` |
| Tabela completa, com laços | P5 p.8 | (Defender, remate) → Defender |
| Prioridade dos eventos | P5 p.26 | `test_the_first_cue_with_a_rule_wins` |
| Máquina de Mealy: a saída depende do estado e do evento | P5 pp.14–15 | `MealyOutputTest`: a tabela `OUTPUTS`, o `step`, e Defender com som ou sem ele |
| Service Locator: trocar o provider num teste | P4 pp.36–37 | o `setUp` do `MealyOutputTest` dá o `RecordingAudio` e o `addCleanup` repõe o nulo |
| Traço de uma jornada | P5 pp.4, 31 | `test_after_the_hit_it_recovers_then_defends_at_home` |
| Command: a IA dá os mesmos comandos que o teclado | P4 pp.3–7 | os testes comparam `Move`s |
| Update Method: o taco transforma a intenção em movimento | P4 pp.25–26 | `paddle.update` na malha fechada |
| NPC que reage ao jogador | P10 pp.4–5 | o poste livre, escolhido pelo taco do rival |
| Subclass Sandbox: o hóquei é uma subclasse de `Minigame` | P4 pp.28–29 | `RallySimulation` herda dele e só acrescenta as aberturas de teste |
| Choque de círculos: o empurrão vai na linha entre os centros | `p06_fisica.md` | `_first_push` |

Fora dos slides: o teste em malha fechada, o teste de mutação, o controlador proporcional, as jogadas com semente fixa, o jogador ao acaso, o espelho dos testes para o lugar 0 e a fórmula resolvente do primeiro toque.

## O que dizer na defesa

- "A FSM testa-se em duas camadas: a tabela de transições sozinha, regra a regra e com a prioridade, e os modos com estados feitos à mão que provocam cada evento."
- "Que a IA é Mealy prova-se com um teste: a IA chega a Defender duas vezes, uma porque o taco chegou a casa e outra por um remate. Só a segunda soa. Uma máquina de Moore, com o som pelo estado, não as distinguia."
- "A previsão testa-se com um remate que ressalta na parede, com a resposta feita à mão; e um contador prova que corre uma vez por remate."
- "Os autogolos provaram-se primeiro com testes que falhavam: jogadas no jogo verdadeiro, com o disco parado atrás da linha de guarda, davam 6 e 7 autogolos em 60 por lado. Depois da correção, zero. As jogadas que ainda falhavam a meio do trabalho, junto às paredes e com o disco a deslizar, ficaram nos testes com os números exatos."
- "O remate ao poste livre testa-se pelo primeiro toque: a reta do taco ao alvo diz onde toca no disco, e a linha entre os centros diz para onde o empurra."

## Perguntas que o docente pode fazer

1. **Como sabem que a IA não fica a tremer à volta do disco?** Pelo teste de malha fechada: com o taco e a física verdadeiros, de quatro distâncias, em cada tick o taco nunca passa da altura do disco, e no fim está parado a menos de uma unidade.
2. **Como sabem que esse teste apanha mesmo o erro?** Estragaram o código de propósito (`EASE_DISTANCE` a 5) e viram o teste falhar. Na primeira versão não falhava, porque partia de uma distância que dava certo por coincidência. Daí as quatro distâncias.
3. **Testam a IA dentro do jogo inteiro?** Os modos testam-se com estados feitos à mão, que provocam cada evento sem esperar que o jogo chegue lá. Os autogolos testam-se no jogo inteiro, com jogadas que começam com o disco posto à mão onde o erro aparecia. Partidas inteiras não serviam: com o código antigo, 20 partidas deram um só autogolo.
4. **Os testes dependem dos números afinados?** Não: usam `EASE_DISTANCE`, `ARRIVED_DISTANCE` e as constantes da arena pelo nome. Se `EASE_DISTANCE` descer abaixo do que o taco anda num tick, o teste de malha fechada falha, e é para isso que existe.
5. **Como sabem que a IA do lugar 0 não está a ler o taco do lugar 1?** O teste do lugar 0 põe os dois tacos em sítios que dão comandos diferentes: lendo o seu, sai meio stick; lendo o outro, saía o stick todo.
6. **Como provam que a previsão corre a física e não uma reta?** Com o remate à parede: a resposta certa é a altura depois do ressalto, perto de 233. Uma reta apontaria para fora da pista.
7. **Que erros apanharam estes testes?** A IA saía a atacar com um remate a chegar (faltava o laço Defender → Defender); a previsão repetia-se em todos os ticks quando o disco não chegava à linha (faltava guardar o "não chega"); a IA marcava na própria baliza ao pôr-se atrás do disco (issue #12). Na mesma issue, mais quatro: a volta presa entre o disco e uma parede, o remate que tocava o disco do lado errado, a troca de modos em todos os ticks depois de um remate, e o taco à espera no caminho de um disco que fugia de trás dele.
8. **Um teste com números ao acaso não é instável?** Não, porque a semente é fixa: as 120 jogadas são sempre as mesmas. O que pode acontecer é uma mudança noutro sítio mudar as jogadas e fazer aparecer um caso que nenhuma medição apanhou: com 20 sementes, a ferramenta mede 0 autogolos com o disco parado e 3 em 2400 com o disco a deslizar. Por isso, se falhar, olha-se para a jogada antes de mexer no código.
9. **Como sabem que o rival ao acaso não marca por ele?** Só conta como autogolo o golo em que o último toque foi da IA. Para isso a subclasse de teste lê quem tocou por último.
10. **Porque é que o teste do poste livre não olha para o alvo?** Porque o alvo do remate está 40 para lá do ponto de toque, na reta que vem do taco, e a altura dele não diz o poste. O teste calcula onde a reta do taco toca primeiro no disco e para onde esse toque o empurra. Com o remate da primeira versão, os quatro casos falham.
11. **Os casos com números exatos não são batota?** São jogadas que falharam de verdade, guardadas para não voltarem a falhar, como se guarda o caso de um bug. A medição larga, com 7200 jogadas, está na ferramenta e não no teste, que tem de correr em segundos.
12. **Como sabem que o som da IA é Mealy e não Moore?** Pelo teste em que a IA chega a Defender por dois caminhos: de Recuperar com «em casa», em silêncio, e de Recuperar com um remate, com o alarme. O estado de chegada é o mesmo, e o som não. Moore dava o mesmo som aos dois.
13. **Porque é que nenhum som está num laço?** Porque o laço Defender → Defender corre a cada tick em que um remate vem a caminho. Um som aí repetia-se sem parar. O teste confirma que cada saída da tabela muda de modo.
14. **Como é que o teste ouve o som sem placa de som?** Pelo Service Locator: o `setUp` dá ao `services` um provider que anota os sons numa lista, e o `addCleanup` repõe o nulo, para não ficar nos testes seguintes.

