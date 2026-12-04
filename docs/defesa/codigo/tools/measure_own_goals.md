# `tools/measure_own_goals.py`

**Em resumo:** este script põe a IA do hóquei a jogar o jogo verdadeiro contra um jogador que mexe o stick ao acaso, e conta quantas vezes ela marca na própria baliza, quantos golos marca e quanto custa cada decisão. Também mede a IA de um commit antigo, com as mesmas jogadas, para comparar o antes e o depois. Os números das issues #12 e #58 saem daqui.

Corre-se na raiz do repositório, com o `.venv` ativo: `python -m tools.measure_own_goals` mede a IA do código atual, e `python -m tools.measure_own_goals --rev 9241f4b` a desse commit, o último antes da issue #12, com a IA de antes. Com `--first-seed 20`, usa as sementes 20 a 39 em vez das 0 a 19. Cada corrida demora cerca de 3,5 minutos. A regra do `CLAUDE.md` é medir antes e depois de mudar; os testes provam casos, e este script dá a dimensão.

## O código, bloco a bloco

### Importações e constantes

**Problema:** medir com o mesmo jogo e o mesmo jogador ao acaso que os testes, e dizer com nome quantas jogadas, partidas e repetições se fazem.

```python
from tests.test_hockey_ai import RallySimulation, RandomPlayer, Rival

AI_PATH: str = "party/minigames/hockey/ai.py"  # as git names it, from the repository root
SEEDS: int = 20
RALLIES: int = 60  # per seat and seed, as many as the test runs with its one seed
RALLY_TICKS: int = 3 * TICK_RATE  # long enough to clear the puck, or to put it in
SLIDE_SPEED_X: tuple[float, float] = (20.0, 140.0)  # towards the AI's goal, slower than a shot
SLIDE_SPEED_Y: tuple[float, float] = (-100.0, 100.0)
FAST_SPEED: tuple[float, float] = (300.0, 700.0)  # a hard hit, well above the AI's shot speed
SIDEWAYS_SPEED_X: tuple[float, float] = (-50.0, 50.0)  # along x, for a puck going up or down the arena
SHOT_SPEED: tuple[float, float] = (160.0, 400.0)  # towards the AI's goal, above COMING_SPEED: a shot
FAR_BEHIND: float = 150.0  # world units the paddle may be behind a shot that has gone past it
MATCHES: int = 20
MATCH_TICKS: int = 10_000  # of play: a new match starts whenever one ends
COST_TICKS: int = 7_200  # the states recorded for the cost, two minutes of a match
REPEATS: int = 5  # the fastest repeat is the one least disturbed by the rest of the PC
DT: float = 1 / TICK_RATE
NS_PER_US: int = 1_000
```

- O `RallySimulation`, o `RandomPlayer` e o tipo `Rival` vêm do ficheiro de testes da IA (`test_hockey_ai.md`). Assim, o "jogo com o disco posto à mão" e o "jogador ao acaso" dos números são os mesmos dos testes. Um script que tivesse os seus correria o risco de medir outra coisa.
- O preço: a ferramenta depende do ficheiro de testes, ao contrário do habitual, e mudar o `RandomPlayer` muda os números das duas. A alternativa era um módulo de apoio só com essas classes, de onde os testes e a ferramenta importassem. Com uma ferramenta só, era mais um ficheiro para o mesmo resultado; passa a valer a pena se outra ferramenta precisar delas.
- 20 sementes × 60 jogadas × 2 lados dão 2400 jogadas por cenário. O teste corre uma só semente, a 2026, para ser rápido. Aqui as sementes são 0 a 19, as mesmas com que a IA foi afinada. As 20 a 39 (`--first-seed 20`) a afinação nunca as viu: se os números aí forem muito piores, a afinação só serviu para as sementes de afinação.
- `SLIDE_SPEED_X`: o disco a deslizar vai para a baliza da IA a 20 a 140 por segundo, abaixo dos 150 que contam como remate (`COMING_SPEED`). Assim, a IA ataca-o, e é o ataque que se mede.
- `FAST_SPEED`, `SIDEWAYS_SPEED_X`, `SHOT_SPEED` e `FAR_BEHIND` são dos cinco cenários da issue #58 (abaixo): um disco rápido, de 300 a 700 por segundo; um disco a subir ou a descer, com pouca velocidade em x; um remate de 160 a 400 por segundo, acima dos 150 que contam como remate; e o taco até 150 atrás de um remate que já o passou.
- `MATCHES` e `MATCH_TICKS`: 20 corridas de 10 000 ticks de jogo, ou seja, 200 000 ticks, cerca de 55 minutos de jogo.
- `COST_TICKS`: o custo mede-se sobre os primeiros 7200 estados da primeira partida, dois minutos de jogo. `REPEATS`: repete-se 5 vezes e fica a mais rápida, como no `measure_tick.md`.

### `AI` e `_ai_class`: a IA de agora ou a de um commit antigo

**Problema:** comparar a IA nova com a antiga nas mesmas jogadas, sem mudar de ramo nem mexer nos ficheiros do repositório.

```python
class AI(Protocol):
    """What the tool needs from a HockeyAI, of this tree or of an older commit."""

    @property
    def mode(self) -> Mode: ...

    def poll(self, tick: int, state: HockeyState) -> list[Command]: ...


type MakeAI = Callable[[int], AI]  # builds the AI for a seat
type Paddle = tuple[float, float] | None  # where a rally puts the AI's paddle; None: on its spot
type Start = Callable[[int, random.Random], tuple[PuckState, Paddle]]  # how a rally starts, for a seat


def _ai_class(rev: str | None) -> MakeAI:
    """The HockeyAI of the working tree, or of commit `rev`: its ai.py read with git show and run as
    a module of its own, beside this one. Nothing in the repository changes."""
    if rev is None:
        return HockeyAI
    source = subprocess.run(
        ["git", "show", f"{rev}:{AI_PATH}"], capture_output=True, text=True, encoding="utf-8", check=True
    ).stdout
    module = types.ModuleType(f"hockey_ai_at_{rev}")
    exec(compile(source, f"{rev}:{AI_PATH}", "exec"), module.__dict__)
    return module.HockeyAI
```

- Um `Protocol` diz a forma que um objeto tem de ter, sem obrigar a herdar de nada: qualquer objeto com `mode` e `poll` serve (tipagem estrutural, PEP 544, fora dos slides). A `HockeyAI` antiga é outra classe, mas tem essa forma, e o resto do script trata as duas da mesma maneira.
- `MakeAI` é "o que constrói uma IA para um lugar": a própria classe serve, porque `HockeyAI(1)` constrói a do lugar 1. `Start` é "o que escolhe como começa uma jogada": onde está o disco, e onde está o taco da IA (`Paddle`), ou `None` para o taco no seu sítio. O taco fora do sítio entrou com a issue #58; antes, todas as jogadas começavam com ele em casa.
- `git show <commit>:<caminho>` dá o conteúdo de um ficheiro tal como estava nesse commit, sem mudar o ramo nem a pasta de trabalho. `subprocess.run` corre o comando e devolve o que ele escreveu; o `check=True` faz o script parar se o git falhar, por exemplo com um commit que não existe. O `encoding="utf-8"` lê o texto na codificação dos ficheiros do repositório: sem ele, o Windows usava a sua (cp1252), e o "δ" de uma docstring virava lixo.
- `types.ModuleType` cria um módulo vazio, e o `exec` corre lá dentro o código antigo, como se fosse importado. Os `import` desse código vão buscar a simulação e a física de agora, por isso a comparação só vale enquanto essas não mudarem entre os dois commits. Na issue #12 não mudaram.
- **Alternativa:** `git stash` ou mudar de ramo para medir a versão antiga. Mexiam na pasta de trabalho e no repositório, que é do dono, e uma medição esquecida a meio deixava o ramo trocado.

### Os começos das jogadas

**Problema:** cada cenário põe o disco num sítio diferente, ao acaso, mas sempre igual para a mesma semente.

```python
def _guard_x(seat: int) -> float:
    return PADDLE_START_INSET if seat == 0 else ARENA_WIDTH - PADDLE_START_INSET


def _clear_of_paddle(seat: int, x: float, y: float) -> bool:
    """Whether a puck at (x, y) is clear of the AI's paddle waiting on its spot."""
    return (x - _guard_x(seat)) ** 2 + (y - ARENA_HEIGHT / 2) ** 2 > (PUCK_RADIUS + PADDLE_RADIUS) ** 2


def _behind_the_guard_line(seat: int, rng: random.Random) -> tuple[float, float]:
    """A spot between the AI's guard line and its goal line, clear of its paddle."""
    low, high = (PUCK_RADIUS, _guard_x(0)) if seat == 0 else (_guard_x(1), ARENA_WIDTH - PUCK_RADIUS)
    while True:
        x, y = rng.uniform(low, high), rng.uniform(PUCK_RADIUS, ARENA_HEIGHT - PUCK_RADIUS)
        if _clear_of_paddle(seat, x, y):
            return x, y


def _at_rest_behind(seat: int, rng: random.Random) -> tuple[PuckState, Paddle]:
    return PuckState(*_behind_the_guard_line(seat, rng), 0.0, 0.0), None


def _in_its_half(seat: int, rng: random.Random) -> tuple[float, float]:
    """A spot anywhere in the AI's half, clear of its paddle waiting on its spot."""
    low, high = (PUCK_RADIUS, ARENA_WIDTH / 2) if seat == 0 else (ARENA_WIDTH / 2, ARENA_WIDTH - PUCK_RADIUS)
    while True:
        x, y = rng.uniform(low, high), rng.uniform(PUCK_RADIUS, ARENA_HEIGHT - PUCK_RADIUS)
        if _clear_of_paddle(seat, x, y):
            return x, y


def _at_rest_in_its_half(seat: int, rng: random.Random) -> tuple[PuckState, Paddle]:
    return PuckState(*_in_its_half(seat, rng), 0.0, 0.0), None


def _towards_goal(seat: int) -> float:
    """The sign of x towards `seat`'s own goal."""
    return -1.0 if seat == 0 else 1.0


def _sliding_behind(seat: int, rng: random.Random) -> tuple[PuckState, Paddle]:
    """Behind the guard line, already sliding at the AI's goal, slower than a shot: the AI attacks
    it instead of waiting for it on the line."""
    x, y = _behind_the_guard_line(seat, rng)
    vx = _towards_goal(seat) * rng.uniform(*SLIDE_SPEED_X)
    return PuckState(x, y, vx, rng.uniform(*SLIDE_SPEED_Y)), None
```

Os cinco cenários seguintes entraram com a issue #58. São os casos que a revisão independente encontrou fora dos três primeiros:

**Problema:** os três primeiros começos não testam o disco rápido a subir ou a descer, o disco a fugir de trás da linha de guarda ou da faixa funda, o remate que já passou o taco e o taco fora do sítio.

```python
def _fast_up_or_down(seat: int, rng: random.Random) -> tuple[PuckState, Paddle]:
    """Anywhere in the AI's half, fast along y and slow along x: the AI tells a shot only by its
    speed along x, so it attacks this one."""
    x, y = _in_its_half(seat, rng)
    vy = rng.choice((-1.0, 1.0)) * rng.uniform(*FAST_SPEED)
    return PuckState(x, y, rng.uniform(*SIDEWAYS_SPEED_X), vy), None


def _fleeing_from_behind(seat: int, rng: random.Random) -> tuple[PuckState, Paddle]:
    """Behind the guard line, going away fast, so it has to come past the AI's paddle."""
    x, y = _behind_the_guard_line(seat, rng)
    vx = -_towards_goal(seat) * rng.uniform(*FAST_SPEED)
    return PuckState(x, y, vx, rng.uniform(*SLIDE_SPEED_Y)), None


def _leaving_the_deep_strip(seat: int, rng: random.Random) -> tuple[PuckState, Paddle]:
    """Deeper than the paddle's centre reaches, going out of that strip fast, at any angle into
    the arena."""
    depth = rng.uniform(PUCK_RADIUS, PADDLE_REACH)
    x = depth if seat == 0 else ARENA_WIDTH - depth
    y = rng.uniform(PUCK_RADIUS, ARENA_HEIGHT - PUCK_RADIUS)
    speed, angle = rng.uniform(*FAST_SPEED), rng.uniform(-math.pi / 3, math.pi / 3)
    vx = -_towards_goal(seat) * speed * math.cos(angle)
    return PuckState(x, y, vx, speed * math.sin(angle)), None


def _shot_past_the_paddle(seat: int, rng: random.Random) -> tuple[PuckState, Paddle]:
    """A shot at the AI's goal that has already gone past its paddle: the puck between the
    paddle and the goal line, the paddle anywhere nearer the centre line, at most FAR_BEHIND back."""
    towards = _towards_goal(seat)
    while True:
        x, y = _in_its_half(seat, rng)
        paddle_x = x - towards * rng.uniform(0.0, FAR_BEHIND)
        paddle_y = rng.uniform(PADDLE_REACH, ARENA_HEIGHT - PADDLE_REACH)
        in_its_half = PADDLE_REACH <= paddle_x <= ARENA_WIDTH - PADDLE_REACH and (
            (paddle_x - ARENA_WIDTH / 2) * towards >= PADDLE_REACH
        )
        if in_its_half and math.hypot(x - paddle_x, y - paddle_y) > PUCK_RADIUS + PADDLE_RADIUS:
            vx = towards * rng.uniform(*SHOT_SPEED)
            return PuckState(x, y, vx, rng.uniform(*SLIDE_SPEED_Y)), (paddle_x, paddle_y)


def _paddle_out_of_place(seat: int, rng: random.Random) -> tuple[PuckState, Paddle]:
    """The puck at rest anywhere in the AI's half, and the paddle anywhere in it too, where a
    strike or a chase may leave it."""
    towards = _towards_goal(seat)
    x, y = _in_its_half(seat, rng)
    while True:
        paddle_x = ARENA_WIDTH / 2 + towards * rng.uniform(PADDLE_REACH, ARENA_WIDTH / 2 - PADDLE_REACH)
        paddle_y = rng.uniform(PADDLE_REACH, ARENA_HEIGHT - PADDLE_REACH)
        if math.hypot(x - paddle_x, y - paddle_y) > PUCK_RADIUS + PADDLE_RADIUS:
            return PuckState(x, y, 0.0, 0.0), (paddle_x, paddle_y)


STARTS: tuple[tuple[str, Start], ...] = (
    ("puck at rest between the guard line and the goal", _at_rest_behind),
    ("puck at rest anywhere in the AI's half", _at_rest_in_its_half),
    ("puck sliding at the goal, from behind the guard line", _sliding_behind),
    ("puck fast up or down the AI's half", _fast_up_or_down),
    ("puck going away fast, from behind the guard line", _fleeing_from_behind),
    ("puck leaving the strip deeper than the paddle reaches, fast", _leaving_the_deep_strip),
    ("shot that has gone past the paddle", _shot_past_the_paddle),
    ("puck at rest, paddle anywhere in the AI's half", _paddle_out_of_place),
)
```

- Os três primeiros cenários, da issue #12: o disco parado entre a linha de guarda e a baliza, onde a IA antiga marcava autogolos; parado em qualquer ponto da metade da IA, o caso mais geral; e já a deslizar para a baliza, a partir de trás da linha de guarda.
- Os cinco da issue #58:
  - **Rápido na vertical:** um disco a subir ou a descer a 300 a 700 por segundo, com pouca velocidade em x. A IA só reconhece um remate pela velocidade em x (`_cues`, em `ai.md`), por isso ataca este disco em vez de o esperar.
  - **A fugir de trás do taco:** o disco entre a linha de guarda e a baliza, a sair depressa para a frente. Tem de passar pelo taco.
  - **A sair da faixa funda:** o disco mais fundo do que o centro do taco chega, a sair depressa, num ângulo até 60° para cada lado (`math.pi / 3`).
  - **Remate que já passou o taco:** o disco a ir para a baliza mais depressa do que um remate, com o taco atrás dele, até 150 para o lado do meio. O `while True` repete até o taco ficar dentro da sua metade e sem tocar no disco.
  - **Taco fora do sítio:** o disco parado em qualquer ponto da metade e o taco também em qualquer ponto dela, onde um remate ou uma perseguição o pode deixar. Até aqui, todas as jogadas começavam com o taco em casa.
- **Os três primeiros sorteiam como antes.** `_in_its_half` saiu de dentro do `_at_rest_in_its_half`, para os cenários novos o usarem, mas tira os mesmos números pela mesma ordem. Assim, os números da issue #12 continuam a ser os mesmos jogos.
- `rng.choice((-1.0, 1.0))` escolhe ao acaso entre subir e descer.
- `_clear_of_paddle` compara as distâncias ao quadrado, sem tirar a raiz: dá a mesma resposta e é uma conta a menos. Um disco a nascer em cima do taco seria empurrado pela física no primeiro passo, e isso contava como um toque da IA.
- O `while True` tira pontos ao acaso até sair um longe do taco. Com a mesma semente, sai sempre a mesma sequência de pontos.
- `STARTS` junta cada cenário ao seu nome, para o `main` os percorrer.
- Cada começo devolve o disco e o taco: `None` quer dizer "o taco no seu sítio", como o jogo o põe no início.

### Uma jogada e a contagem dos autogolos

**Problema:** jogar cada jogada no jogo verdadeiro e contar os autogolos, com as mesmas jogadas para a IA antiga e para a nova.

```python
def _rally(
    make_ai: MakeAI, seat: int, puck: PuckState, rival: Rival, paddle: Paddle = None
) -> tuple[int | None, int | None]:
    """One rally of RALLY_TICKS at most; the seat that scored, or None, and the last hitter."""
    game = RallySimulation()
    game.place_puck(puck)
    if paddle is not None:
        game.place_paddle(seat, *paddle)
    ai, intents = make_ai(seat), (PlayerIntent(), PlayerIntent())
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


def _own_goals(make_ai: MakeAI, start: Start, first_seed: int) -> int:
    """Own goals in SEEDS x RALLIES rallies per seat, from `first_seed` on. The starts come from
    the seed, and each random player from a seed of its own, so any AI plays the same rallies: a
    rally that ends sooner does not shift the ones after it."""
    own_goals = 0
    for seed in range(first_seed, first_seed + SEEDS):
        rng = random.Random(seed)
        for seat in range(PLAYERS):
            for _ in range(RALLIES):
                (puck, paddle), rival = start(seat, rng), RandomPlayer(random.Random(rng.getrandbits(32)))
                scored, last_hitter = _rally(make_ai, seat, puck, rival, paddle)
                if scored == 1 - seat and last_hitter == seat:
                    own_goals += 1
    return own_goals
```

- `_rally` é a mesma jogada do teste (`test_hockey_ai.md`), com uma diferença: a IA vem de `make_ai`, que pode ser a de agora ou a antiga. Como no teste, o taco da IA pode começar noutro sítio (`place_paddle`).
- `(puck, paddle), rival = …` desfaz o par que o começo devolve em dois nomes, na mesma linha ([bases: tuplos](../../bases.md#variáveis-e-type-hints)).
- Um autogolo é um golo na baliza da IA em que o último toque foi dela.
- **As mesmas jogadas para as duas IAs.** O gerador da semente escolhe os começos, e cada jogador ao acaso recebe um gerador seu, com uma semente tirada do primeiro (`getrandbits(32)`, um número ao acaso de 32 bits). Com um gerador só, como no teste, uma jogada que acabasse mais cedo, num golo, gastava menos números ao acaso, e todos os começos seguintes mudavam. A IA antiga e a nova jogariam jogadas diferentes, e a comparação não valia. Assim, cada jogada gasta sempre o mesmo número de sorteios do gerador da semente.

### O serviço e as partidas inteiras

**Problema:** ver se a IA marca a quem não se mexe, e medir em partidas inteiras, que é como se joga.

```python
def _stands_still(_tick: int, _intent: PlayerIntent) -> None:
    """A rival that never touches its stick."""


def _serve_goals(make_ai: MakeAI) -> int:
    """Goals from the serve spot, one rally per seat, against a rival standing still."""
    goals = 0
    for seat in range(PLAYERS):
        x = SERVE_INSET if seat == 0 else ARENA_WIDTH - SERVE_INSET
        scored, _ = _rally(make_ai, seat, PuckState(x, ARENA_HEIGHT / 2, 0.0, 0.0), _stands_still)
        goals += scored == seat
    return goals


def _matches(make_ai: MakeAI, first_seed: int, matches: int) -> tuple[int, int, int, list[HockeyState]]:
    """`matches` runs of MATCH_TICKS ticks of play, the AI in the right seat, as in the game,
    against a random player; a new match whenever one ends. The random player moves the same on
    every run, whatever the AI does. The AI's goals, its own goals, the random player's other
    goals, and the first COST_TICKS states, for the cost."""
    seat, goals, own_goals, conceded = 1, 0, 0, 0
    recorded: list[HockeyState] = []
    for seed in range(first_seed, first_seed + matches):
        game, ai, rival = RallySimulation(), make_ai(seat), RandomPlayer(random.Random(seed))
        intents = (PlayerIntent(), PlayerIntent())
        state = game.initial_state()
        for tick in range(1, MATCH_TICKS + 1):
            if len(recorded) < COST_TICKS:
                recorded.append(state)
            for command in ai.poll(tick, state):
                command.execute(intents[seat])
            rival(tick, intents[1 - seat])
            score_before = state.score
            state = game.update(tick, intents, DT)
            if state.events & HockeyEvent.GOAL:
                if state.score[seat] > score_before[seat]:
                    goals += 1
                elif game.last_hitter == seat:
                    own_goals += 1
                else:
                    conceded += 1
            if state.outcome is not Outcome.PLAYING:
                game, ai = RallySimulation(), make_ai(seat)
                intents = (PlayerIntent(), PlayerIntent())
                state = game.initial_state()
    return goals, own_goals, conceded, recorded
```

- **Do ponto de serviço:** o disco onde o jogo o põe num serviço, à frente do taco da IA, e um rival parado no meio da baliza. É o critério da issue "golos contra um jogador parado". `goals += scored == seat` soma 1 quando a comparação é verdadeira: em Python, `True` vale 1.
- **As partidas:** a IA no lugar 1, como no jogo. A partida acaba aos 5 golos e a base dos minijogos deixa de avançar (`minigame.md`), por isso, quando acaba, começa outra, e contam-se só ticks de jogo.
- O jogador ao acaso só olha para o seu gerador e para os ticks, não para o jogo. Contra qualquer IA, mexe o stick da mesma maneira, e as partidas comparam-se.
- Cada golo conta-se numa de três colunas: da IA, autogolo da IA, ou do jogador ao acaso.
- `matches` diz quantas partidas: `MATCHES` para os números, e 1 só para gravar os estados do custo (abaixo).

### O custo

**Problema:** saber quanto custa cada decisão da IA, em média e a atacar, que é onde a issue #12 mexeu.

```python
def _cost_us(make_ai: MakeAI, states: list[HockeyState]) -> tuple[float, float]:
    """Microseconds per poll over the recorded states, on average and on the ticks spent
    attacking; the fastest of REPEATS runs, each with a new AI, so each sees the same states in
    the same order. The states are always the working tree AI's, from its first match, so an
    older commit is timed on the very same ones. The timer's own cost, well under a microsecond,
    is included."""
    best_all, best_attack = float("inf"), float("inf")
    for _ in range(REPEATS):
        ai = make_ai(1)
        total = attack = 0
        attack_ticks = 0
        for tick, state in enumerate(states, start=1):
            started = time.perf_counter_ns()
            ai.poll(tick, state)
            spent = time.perf_counter_ns() - started
            total += spent
            if ai.mode.value == Mode.ATTACK.value:  # an older commit's ai.py has a Mode of its own
                attack += spent
                attack_ticks += 1
        best_all = min(best_all, total / len(states) / NS_PER_US)
        best_attack = min(best_attack, attack / max(attack_ticks, 1) / NS_PER_US)
    return best_all, best_attack
```

- Os estados gravados na primeira partida voltam a passar por uma IA nova, cinco vezes. Cada decisão mede-se com `time.perf_counter_ns`, o relógio mais fino do Python, e soma-se à média e, se a IA ficou a Atacar, à conta do ataque. Fica a repetição mais rápida, a menos perturbada pelo resto do PC.
- **Os mesmos estados para as duas versões (issue #58).** Até aqui, cada IA media-se nos estados da sua própria partida, e o antes e o depois mediam jogos diferentes: uma IA que ataca mais tem mais ticks a Atacar, e a média mudava sem a IA ficar mais cara. Agora os estados são sempre os da primeira partida da IA de agora (`main`, abaixo). Com `--rev`, a IA antiga decide sobre esses mesmos estados. Não é o jogo que ela jogaria, mas é a mesma pergunta para as duas, e é isso que uma comparação de custo precisa.
- `ai.mode.value == Mode.ATTACK.value` compara os valores e não os objetos: o `ai.py` de outro commit tem o seu próprio `Mode`, e um `is` dava sempre falso.
- O próprio relógio custa uma fração de microssegundo e fica incluído. Os números servem para comparar as duas versões, medidas da mesma maneira.

### `main`

**Problema:** correr a ferramenta com a IA de agora ou com a de um commit antigo, e com as sementes à escolha, sem mudar o código.

```python
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rev", help="measure the AI of this commit instead of the working tree")
    parser.add_argument(
        "--first-seed", type=int, default=0,
        help="seeds from this one on; 0 gives the seeds the AI was tuned on, 20 a set it never saw",
    )
    arguments = parser.parse_args()
    rev, first_seed = arguments.rev, arguments.first_seed
    make_ai = _ai_class(rev)
    ...
    goals, own_goals, conceded, states = _matches(make_ai, first_seed, MATCHES)
    if rev is not None:  # the working tree's states, so that both versions are timed on the same ones
        states = _matches(HockeyAI, first_seed, 1)[3]
    ...
```

- `argparse` lê as opções da linha de comandos. Sem `--rev`, mede-se a IA de agora. Sem `--first-seed`, as sementes começam no 0; o `type=int` converte o texto escrito no terminal num número. O `argparse` troca o hífen por um traço baixo, por isso a opção lê-se como `arguments.first_seed`.
- O resto escreve uma linha por medida, pela ordem das secções acima.
- Com `--rev`, joga-se mais uma partida com a IA de agora, só para gravar os estados do custo. Sem `--rev`, os estados da primeira partida já são esses.

## Números

### Issue #58

Medido a 2026-11-30, noutro portátil, mais lento: primeiro `--rev c1b272a`, a `main` antes da issue, depois o código da issue. Sementes 0 a 19.

| Cenário (2400 jogadas cada, sementes 0 a 19) | Antes | Depois |
|---|---|---|
| Disco parado entre a linha de guarda e a baliza | 0 | 0 |
| Disco parado em qualquer ponto da metade da IA | 0 | 0 |
| Disco a deslizar para a baliza, de trás da linha de guarda | 3 | 3 |
| Disco rápido a subir ou a descer na metade da IA | 43 | 42 |
| Disco a fugir depressa, de trás da linha de guarda | 101 | 96 |
| Disco a sair depressa da faixa mais funda do que o taco alcança | 133 | 132 |
| **Remate que já passou o taco** | **157** | **14** |
| Disco parado, taco em qualquer ponto da metade | 0 | 0 |
| Golos do ponto de serviço, contra um rival parado | 2 em 2 | 2 em 2 |
| Partidas, 20 × 10 000 ticks: golos da IA, autogolos, golos do jogador ao acaso | 156, 0, 0 | 159, 0, 0 |
| Custo por tick, média de todos os modos, nos mesmos estados | 20,0 a 20,3 µs | 20,3 a 20,5 µs |
| Custo por tick a Atacar, nos mesmos estados | 4,7 a 5,0 µs | 6,7 a 6,9 µs |

- Os três primeiros cenários dão o mesmo que na #12: os cenários novos não mudaram as jogadas dos antigos.
- O custo mediu-se à parte, com as funções da ferramenta (`_matches` e `_cost_us`): as duas versões nos mesmos 7200 estados, três vezes cada, alternadas. As corridas inteiras da ferramenta deram 19,9 e 4,8 µs antes, e 20,5 e 6,6 µs depois.
- O que cada número quer dizer está no `ai.md` (Números).

### Issue #12

Medido a 2026-11-13, num portátil, uma corrida a seguir à outra, sem mais nada pesado a correr: primeiro o código da issue #12, depois `--rev 9241f4b`, a IA de antes. Sementes 0 a 19.

| Medida | Antes | Depois |
|---|---|---|
| Autogolos, disco parado entre a linha de guarda e a baliza | 374 | 0 |
| Autogolos, disco parado em qualquer ponto da metade da IA | 85 | 0 |
| Autogolos, disco a deslizar para a baliza, de trás da linha de guarda | 409 | 3 |
| Golos do ponto de serviço, contra um rival parado | 0 em 2 | 2 em 2 |
| 20 × 10 000 ticks de jogo: golos da IA, autogolos, golos do jogador ao acaso | 156, 1, 0 | 156, 0, 0 |
| Custo por tick: média, e a Atacar | 10,6 e 1,7 µs | 10,1 e 2,3 µs |

- Nas sementes 20 a 39 (`--first-seed 20`), que a afinação nunca viu: autogolos de 373, 90 e 415 para 0, 0 e 7; do serviço, 0 e 2 golos em 2; nas partidas, 150 e 161 golos da IA, 1 autogolo em cada versão, e 1 e 0 golos do jogador ao acaso. O custo dessas duas corridas não conta: correram ao mesmo tempo que outras medições.
- O que cada número quer dizer, e de onde vêm os autogolos que sobram, está no `ai.md` (Números).
- As funções da ferramenta afinaram a antecipação do ataque (`LEAD_SECONDS`), nas sementes 0 a 19: com o valor trocado antes de cada corrida, sem antecipação davam-se 25 autogolos com o disco a deslizar; com 0,05 s, 8; com 0,1 s, 3; com 0,15 s, 9, e mais 1 e 2 com o disco parado. Ficou 0,1 s, que nas sementes 20 a 39 dá 7.
- Os números de autogolos e golos não dependem da máquina: com as mesmas sementes, saem sempre iguais. Os custos dependem dela, e só se comparam medidos lado a lado.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| NPC que reage ao jogador | P10 pp.4–5 | o que se mede: a IA contra um jogador |
| Command: o jogador ao acaso dá `Move`, como o teclado | P4 pp.3–7 | `RandomPlayer`, vindo dos testes |
| Subclass Sandbox: o jogo com o disco posto à mão | P4 pp.28–29 | `RallySimulation`, vinda dos testes |
| Game Loop: decidir, mexer, avançar um tick | P4 p.24 | o ciclo do `_rally` e do `_matches` |

Fora dos slides: as sementes e os geradores separados para as jogadas se repetirem, o `Protocol` (PEP 544), o `git show` com o `exec` para medir a versão antiga, e a medição de tempo com o melhor de várias corridas.

## O que dizer na defesa

- "Os números da IA saem de uma ferramenta guardada no repositório, que joga o jogo verdadeiro contra um jogador ao acaso e conta os autogolos. Mede também a IA de um commit antigo nas mesmas jogadas, por isso o antes e o depois comparam-se."
- "Com o disco parado atrás da IA, os autogolos passaram de 374 para 0 em 2400 jogadas; com o disco a deslizar para a baliza, de 409 para 3. Com um remate que já passou o taco, de 157 para 14. Em 200 000 ticks de partidas, a IA não marca autogolos."

## Perguntas que o docente pode fazer

1. **Porque não chega o teste?** O teste corre uma semente e tem de acabar em segundos. A ferramenta corre 20 sementes, oito cenários e partidas inteiras, e compara duas versões. O teste guarda o critério; a ferramenta dá a dimensão.
2. **Como garantem que o antes e o depois jogam as mesmas jogadas?** Os começos vêm do gerador da semente, e cada jogador ao acaso tem o seu gerador. Uma jogada que acaba mais cedo não muda as seguintes.
3. **Como medem a IA antiga sem mudar de ramo?** O `git show` lê o `ai.py` desse commit, e o `exec` corre-o num módulo à parte. O repositório não muda. Só vale porque a simulação e a física não mudaram entre os dois commits.
4. **Porque é que as partidas inteiras não chegam?** Porque o erro só aparece com o disco parado ou lento atrás da IA, e numa partida contra um jogador ao acaso isso quase não acontece: a IA antiga marcou um só autogolo em 200 000 ticks, contra 374 em 2400 jogadas a começar onde o erro está.
5. **O custo subiu?** A Atacar, de 1,7 para 2,3 µs por tick. Na média de todos os ticks, a diferença fica dentro do que varia de uma corrida para outra (10,1 a 11,1 µs). Um frame tem 16 600 µs.
