# `party/minigames/hockey/ai.py`

**Em resumo:** este é o adversário controlado pelo computador no hóquei. Em cada momento está num de três "modos": a **defender** a baliza, a **atacar** o disco ou a **recuperar**, a voltar ao seu sítio. Muda de modo conforme o que vê no jogo (um remate a chegar, o disco na sua metade, o disco a ir-se embora). Para defender, imagina para onde o disco vai, correndo a física do jogo uns segundos para a frente, ressaltos incluídos. Para atacar, dá a volta ao disco se ele estiver no caminho, pelo lado onde o taco cabe, e remata para o lado da baliza que o taco do adversário deixa livre. Joga com os mesmos comandos que o teclado.

## A ideia, sem código

Pensa num guarda-redes. Tem três maneiras de estar em campo:

| Modo | O que faz | Quando muda |
|---|---|---|
| Defender | fica na linha da baliza, onde o disco vai passar | se o disco ficar na sua metade sem perigo, vai atacá-lo |
| Atacar | põe-se atrás do disco, dando-lhe a volta se ele estiver no caminho, e remata para o lado da baliza mais longe do taco adversário | se o disco se for embora, recupera; se vier um remate, defende |
| Recuperar | volta ao seu sítio | quando chega, defende; se o disco voltar, ataca ou defende |

Isto é uma **máquina de estados finita** (FSM, P5): um conjunto de estados, de eventos e de regras "neste estado, com este evento, passa para aquele" (P5 pp.2–3). Uma porta de um RPG, no slide, está Fechada ou Aberta, e o evento "abrir" leva-a de uma a outra; aqui, o guarda-redes está a Defender e o evento "disco na minha metade" leva-o a Atacar.

Na P10, isto é um **NPC** (personagem não jogável, P10 pp.4–5): um adversário credível, que reage à situação que o jogador cria.

## O código, bloco a bloco

### Importações

**Problema:** a IA precisa dos comandos, do ritmo do jogo, das medidas do hóquei, do estado e da física, para prever o disco.

```python
import math
from collections.abc import Iterable, Iterator
from enum import Enum

from party.core.commands import AXIS_MAX, Command, Move
from party.core.loop import TICK_RATE
from party.core.minigame import PLAYERS
from party.core.services import Sound, services
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    DEAD_PUCK_SPEED,
    GOAL_TOP,
    GOAL_WIDTH,
    PADDLE_RADIUS,
    PADDLE_REACH,
    PADDLE_START_INSET,
    PUCK_RADIUS,
    add_arena,
    new_puck,
)
from party.minigames.hockey.state import HockeyEvent, HockeyState, PuckState
from party.physics.body import Body
from party.physics.collision import time_of_impact
from party.physics.world import PhysicsWorld
```

- A IA não importa o pygame: é Python puro, e testa-se sem janela.
- `DEAD_PUCK_SPEED` é a velocidade abaixo da qual o jogo dá o disco por parado (5). A IA usa a mesma medida para saber se pode esperar ao lado dele (`_retreat`).
- `TICK_RATE` vem do game loop: a previsão anda ao mesmo passo que o jogo, para o disco previsto se mover como o verdadeiro.
- `add_arena` e `new_puck` vêm da simulação: a previsão usa exatamente a mesma pista e o mesmo disco da partida (`simulation.md`), sem copiar código.
- `PLAYERS` vem da base dos minijogos (`minigame.md`), porque o número de jogadores vale para os três.
- `Sound` e `services` são os nomes dos sons e o Service Locator do áudio (`services.md`): a IA toca um som em algumas transições (`OUTPUTS`, abaixo; #42). Não é o pygame: o locator é Python puro, e nos testes dá o serviço nulo, mudo.
- `GOAL_TOP` e `GOAL_WIDTH` dão a boca da baliza: o ataque remata para junto de um dos postes.
- `Iterator` é o tipo de uma função que dá valores um a um com `yield` (os eventos, abaixo).
- `time_of_impact` é a deteção contínua da física (P6 pp.17–18, `collision.md`): o momento em que um círculo em movimento toca noutro corpo. A IA usa-a para ver se a linha de tiro bate num obstáculo (`shot_is_clear`, issue #58).

### Constantes

**Problema:** os limiares de cada decisão e as medidas da previsão dizem-se com nome, num só sítio para afinar.

```python
EASE_DISTANCE: float = 40.0  # world units; above PADDLE_SPEED * dt (6.7), or the paddle overshoots
ARRIVED_DISTANCE: float = 1.0  # world units; closer than this on an axis, the AI lets go of it
COMING_SPEED: float = 150.0  # world units per second towards the AI's goal: a shot to defend against
AWAY_SPEED: float = 100.0  # world units per second away from it: the puck has gone, back to the spot
HOME_RADIUS: float = 20.0  # world units from the guard spot that count as being home
STRIKE_THROUGH: float = 40.0  # how far past the touch spot an attack aims, so the paddle arrives at speed
TOUCH: float = PUCK_RADIUS + PADDLE_RADIUS  # centre to centre when paddle and puck touch
LINE_UP_GAP: float = 10.0  # world units left between paddle and puck while lining up, so it does not touch
GET_BEHIND: float = TOUCH + LINE_UP_GAP  # centre to centre, behind the puck
STRIKE_CONE: float = math.radians(20.0)  # lined up: the paddle within this angle of the shot line
PATH_GAP: float = 6.0  # world units a way to the lined-up spot keeps off the puck; under LINE_UP_GAP
PATH_CLEARANCE: float = TOUCH + PATH_GAP  # centre to centre; nearer, the way hits it
ORBIT_GAP: float = 20.0  # world units left between paddle and puck while going round it
ORBIT_RADIUS: float = TOUCH + ORBIT_GAP  # centre to centre
ORBIT_STEP: float = math.radians(60.0)  # how far round the puck, ahead of the paddle, it aims on each tick
ARC_SAMPLE: float = math.radians(15.0)  # how often a way round the puck is checked for room
LEAD_SECONDS: float = 0.1  # how far ahead an attack sees a sliding puck, so it does not walk into the paddle
POST_MARGIN: float = 10.0  # world units a shot keeps inside a post, so one a little off still goes in
POST_AIMS: tuple[float, float] = (  # the heights a shot aims at on the rival's goal line, one by each post
    GOAL_TOP + PUCK_RADIUS + POST_MARGIN,
    GOAL_TOP + GOAL_WIDTH - PUCK_RADIUS - POST_MARGIN,
)
LOOK_AHEAD_SECONDS: float = 1.5  # how far ahead the AI runs the physics to see where a shot goes
LOOK_AHEAD_STEPS: int = round(LOOK_AHEAD_SECONDS * TICK_RATE)
STEP: float = 1 / TICK_RATE  # the match's own step, so the look ahead moves like the real puck
SHOT_CHECK_STEP: float = 1.0  # seconds; any length will do: the check moves the puck the whole line in one
REBOUND_DISTANCE: float = 100.0  # world units: an obstacle this near on the shot line sends the puck straight back
TRAJECTORY_EVENTS: HockeyEvent = (  # after any of these the puck goes another way, or is elsewhere: look again
    HockeyEvent.PUCK_HIT_PADDLE | HockeyEvent.PUCK_HIT_WALL | HockeyEvent.POWERUP_TAKEN | HockeyEvent.SERVE
)
```

- `EASE_DISTANCE` e `ARRIVED_DISTANCE` são do controlador proporcional (`_stick`, no fim).
- `COMING_SPEED`: um disco a vir para a baliza a mais de 150 por segundo é um remate. `AWAY_SPEED`: a afastar-se a mais de 100, foi-se embora.
- `HOME_RADIUS`: a menos de 20 do sítio de guarda, o taco "está em casa".
- `TOUCH`: a distância entre os centros quando o taco e o disco se tocam, o raio do disco mais o do taco (12 + 30 = 42). As distâncias abaixo contam-se de centro a centro, a partir desta.
- `STRIKE_THROUGH` e `GET_BEHIND` são do ataque: o ponto para onde o taco vai quando bate (40 para lá do ponto de toque, para chegar lá com a velocidade toda) e quando se põe atrás do disco. Este último é o toque mais uma folga de 10 (`LINE_UP_GAP`), 52 ao todo. Sem a folga, o taco tocava no disco enquanto se alinhava e empurrava-o para o lado errado. Com o taco retangular, esta distância era o raio do disco mais a espessura do taco (12 + 16 = 28).
- `STRIKE_CONE`: o taco só remata quando está alinhado atrás do disco, a menos de 20° da linha de tiro, vista do disco. Fora disso, primeiro alinha-se. `math.radians` passa os graus a radianos, a unidade das contas de ângulos do Python.
- `PATH_CLEARANCE`: o caminho do taco até trás do disco tem de passar sempre a 48 ou mais do centro do disco (12 + 30 + 6). Mais perto, o taco tocava-lhe. A folga de 6 é menor do que a do alinhamento (10): assim o próprio ponto de alinhamento, a 52, nunca conta como tapado.
- `ORBIT_RADIUS` e `ORBIT_STEP`: para dar a volta ao disco, o taco aponta a um círculo de raio 62 à volta dele (42 + 20), 60° à frente de onde está.
- `ARC_SAMPLE`: antes de escolher o lado por onde dá a volta, a IA verifica de 15 em 15° se o taco cabe ao longo desse caminho (`_has_room`).
- `LEAD_SECONDS`: o ataque faz as contas para onde o disco vai estar daqui a 0,1 s, e não para onde está. O valor saiu da afinação medida com a ferramenta `tools/measure_own_goals.py` (secção Números).
- `POST_AIMS`: as duas alturas para onde se remata, 22 para dentro de cada poste (o raio do disco, 12, mais a margem de 10). A boca vai de 200 a 400, por isso são 222 e 378.
- A previsão vê 1,5 s para a frente: 90 passos de física.
- `SHOT_CHECK_STEP` e `REBOUND_DISTANCE` são da verificação da linha de tiro (`shot_is_clear`): só contam os obstáculos nos primeiros 100 da linha, onde um ressalto devolve o disco antes de o taco sair do caminho. O valor 100 é pouco mais do que o diâmetro do taco (60) mais o do disco (24).
- `TRAJECTORY_EVENTS`: um choque com um taco ou uma parede, ou um power-up apanhado, mudam o caminho do disco, e um serviço põe-no noutro sítio, de um salto. Depois de qualquer deles, a previsão e o poste têm de se refazer. **O serviço só entrou com a issue #58:** sem ele, o poste escolhido antes de um golo sobrevivia ao serviço quando o modo não mudava, e o remate seguinte ia para o lado que já não era o livre. Um teste (`test_a_serve_chooses_the_post_again`) prova-o.

### `Mode` e `Cue`: os estados e os eventos

**Problema:** a FSM tem um conjunto fechado de estados e de eventos, cada um com nome.

```python
class Mode(Enum):
    """The states of the FSM (P5 p.2): one named mode of behaviour at a time."""

    DEFEND = "defend"
    ATTACK = "attack"
    RECOVER = "recover"


class Cue(Enum):
    """The events of the FSM (P5 p.2), read from each snapshot."""

    PUCK_COMING = "puck coming"
    PUCK_AWAY = "puck away"
    PUCK_IN_REACH = "puck in reach"
    AT_HOME = "at home"
```

- No modelo formal da P5 p.7, `Mode` é o conjunto de estados (Q) e `Cue` o alfabeto de entrada (Σ). O estado inicial (q₀) é `DEFEND`.
- Um `Enum` garante que não há estados nem eventos escritos mal (`"atack"`): só estes existem ([bases: Enum](../../../../bases.md#enum-intenum-e-intflag)).
- Um só estado de cada vez evita combinações impossíveis, como "a defender e a atacar" ao mesmo tempo (P5 p.5).
- Chamam-se `Cue` (sinal), e não `Event`, para não se confundirem com os eventos do jogo (`HockeyEvent`).

### `TRANSITIONS` e `next_mode`: a função de transição

**Problema:** as regras "neste estado, com este evento, passa para aquele" têm de estar num só sítio, legíveis como uma tabela.

```python
TRANSITIONS: dict[tuple[Mode, Cue], Mode] = {  # the transition function, as a table (P5 p.17)
    (Mode.DEFEND, Cue.PUCK_COMING): Mode.DEFEND,  # a self-loop (P5 p.8): a shot outranks the rest
    (Mode.DEFEND, Cue.PUCK_IN_REACH): Mode.ATTACK,
    (Mode.ATTACK, Cue.PUCK_AWAY): Mode.RECOVER,
    (Mode.ATTACK, Cue.PUCK_COMING): Mode.DEFEND,
    (Mode.RECOVER, Cue.PUCK_COMING): Mode.DEFEND,
    (Mode.RECOVER, Cue.PUCK_IN_REACH): Mode.ATTACK,
    (Mode.RECOVER, Cue.AT_HOME): Mode.DEFEND,
}


OUTPUTS: dict[tuple[Mode, Cue], Sound] = {  # the output function λ of a Mealy machine, as a table (P5 pp.14-15)
    (Mode.DEFEND, Cue.PUCK_IN_REACH): Sound.AI_ATTACK,
    (Mode.RECOVER, Cue.PUCK_IN_REACH): Sound.AI_ATTACK,
    (Mode.ATTACK, Cue.PUCK_COMING): Sound.AI_ALARM,
    (Mode.RECOVER, Cue.PUCK_COMING): Sound.AI_ALARM,
    # the other rules say nothing: (RECOVER, AT_HOME) enters DEFEND as (RECOVER, PUCK_COMING) does,
    # in silence, so the sound depends on the cue too, not on the mode alone
}


def step(mode: Mode, cues: Iterable[Cue]) -> tuple[Mode, Sound | None]:
    """One move of the Mealy machine (P5 pp.14-15): the first cue, in priority order, that has a
    rule for this mode gives the next mode, δ (P5 pp.7, 17), and the output of that transition, λ,
    which may be none. With no rule, the mode stays and says nothing. One decision per tick (P5 p.26)."""
    for cue in cues:
        target = TRANSITIONS.get((mode, cue))
        if target is not None:
            return target, OUTPUTS.get((mode, cue))
    return mode, None


def next_mode(mode: Mode, cues: Iterable[Cue]) -> Mode:
    """The transition function δ alone (P5 pp.7, 17), without the output."""
    return step(mode, cues)[0]
```

- É o **dicionário de transições** da P5 p.17 (`transitions = {("Idle", "move"): "Walk", ...}`), e é a **função de transição δ** do modelo formal (P5 p.7): de (estado, evento) para o próximo estado. Ler a tabela é ler o comportamento da IA inteiro.
- `step` recebe os eventos que valem neste tick, por ordem de prioridade (P5 p.26: "uma decisão por tick", com uma política explícita quando há vários eventos ao mesmo tempo). Fica o primeiro que tem regra no estado atual. Sem nenhum, o estado mantém-se, como o `transitions.get((state, event), state)` do slide.
- **O laço (DEFEND, remate) → DEFEND** é uma regra que fica no mesmo estado. A P5 p.8 diz que uma tabela completa inclui laços destes. Aqui faz falta: sem ele, um remate não tinha regra a Defender, a escolha descia para o evento seguinte ("disco na minha metade") e a IA saía a atacar com um remate a chegar. **Foi um erro da primeira versão**, apanhado pelos testes da previsão.
- `.get` devolve `None` quando a chave não existe, em vez de dar erro.
- **`OUTPUTS` é a função de saída λ de uma máquina de Mealy** (P5 pp.14–15), numa tabela, como o δ (#42, ADR 0056). Numa máquina de Mealy, a saída sai na transição e depende do estado e da entrada: λ(estado, evento). Aqui, a chave é a mesma do `TRANSITIONS`, (modo de onde se parte, evento que dispara a regra), e o valor é o som.
- **É o exemplo da porta trancada da P5 p.15:** a porta Fechada, com a entrada «tentar abrir», toca o som de trancada. A IA faz o mesmo: em Defender ou Recuperar, com o disco ao alcance, toca o «vou lá» (`AI_ATTACK`, uma serra grave que sobe); em Atacar ou Recuperar, com um remate a chegar, toca o alarme (`AI_ALARM`, a mesma serra a descer).
- **Quatro das sete regras não tocam nada.** O `.get` dá `None` para elas: o «sem saída» também é uma saída da máquina. O laço Defender → Defender (já está a defender), Atacar → Recuperar (o disco foi-se) e Recuperar → Defender por «em casa» (chegou ao sítio) não têm nada a dizer ao jogador.
- **Porque isto é Mealy e não Moore:** Recuperar → Defender existe por dois eventos. Por «em casa», silêncio; por «remate», alarme. O estado de chegada é o mesmo, e o som muda com a entrada. Uma saída de Moore, g(estado), dava o mesmo som às duas. O comentário no fim da tabela diz isto, e um teste prova-o (`test_hockey_ai.md`, `MealyOutputTest`).
- **`step` é um passo da máquina inteira:** encontra a regra uma vez e devolve as duas coisas, o próximo modo (δ) e o som (λ), ou `None`. Assim o som nunca desacerta da transição, porque vem da mesma regra encontrada.
- **`next_mode` ficou como o δ sozinho**, por cima do `step`. Os testes das transições usam-no, e lê-se como a função do slide.
- **Porque duas tabelas e não uma com pares (próximo, som):** o modelo formal tem δ e λ como duas funções à parte. Com duas tabelas, a das transições lê-se sem o som, e o som pode mudar sem tocar no comportamento.

### `LookAhead`: prever o disco correndo a física

**Problema:** para defender, a IA tem de saber onde o disco vai passar na sua linha, contando com os ressaltos nas paredes e nos obstáculos e com o atrito.

```python
class LookAhead:
    """The AI's look ahead (an NPC that predicts, P10): the puck alone in the arena, run forward
    with the match's own physics and step, until it crosses the guard line. Built once; each look
    ahead only puts the one puck where the snapshot says."""

    __slots__ = ("_world", "_puck", "_arena")

    def __init__(self) -> None:
        self._world: PhysicsWorld = PhysicsWorld()
        self._puck: Body = new_puck(0.0, 0.0)
        self._world.add(self._puck)
        add_arena(self._world.add)
        self._arena: tuple[Body, ...] = tuple(body for body in self._world.bodies if body.is_static)
```

- É um **mundo da física à parte**, só da IA: um disco igual ao da partida, as mesmas paredes, com as bocas das balizas abertas, e os obstáculos. Cria-se uma vez; cada previsão só põe o disco onde o estado diz.
- O `add_arena` recebe a função que põe um corpo num mundo: aqui, o `add` do mundo da IA; na partida, o `_add_body` da base dos minijogos (`simulation.md`).
- Usa a física de verdade, e não contas de geometria: assim os ressaltos nas barras rodadas, o L, a restituição e o atrito entram sem código à parte. É o que o `design.md` pede: "prevê a trajetória do disco simulando a física para a frente".
- `_arena` guarda os corpos estáticos desse mundo (as paredes e os obstáculos), para a verificação da linha de tiro, abaixo.

**Problema (issue #58):** um remate pode bater num obstáculo logo à frente do disco e voltar para a própria baliza, antes de o taco que rematou sair do caminho.

```python
    def shot_is_clear(self, x: float, y: float, to_x: float, to_y: float) -> bool:
        """Whether the puck, sent in a straight line from (x, y) towards (to_x, to_y), covers the
        first REBOUND_DISTANCE of it without touching the walls or the obstacles: the time of
        impact of the physics' continuous collision detection (P6 pp.17-18), with the puck
        covering that stretch in one step of SHOT_CHECK_STEP. A line to a post stays clear of the
        walls, so it is the obstacles that can stop it. One farther away is left out: the puck
        comes back from it as a shot, which Defend meets; from one this near, it comes back
        before the paddle that struck it is out of its way."""
        dx, dy = to_x - x, to_y - y
        scale = min(REBOUND_DISTANCE / math.hypot(dx, dy), 1.0) / SHOT_CHECK_STEP
        body = self._puck
        body.x, body.y, body.vx, body.vy = x, y, dx * scale, dy * scale
        return all(time_of_impact(body, PUCK_RADIUS, other, SHOT_CHECK_STEP) is None for other in self._arena)
```

- **A ideia:** "se eu rematar daqui para ali, o disco bate em alguma coisa logo no início?" É a mesma pergunta que a física faz a um disco rápido para ele não atravessar uma parede num passo: a **deteção contínua** (P6 pp.17–18). A física responde com o **tempo de impacto**, o primeiro momento do passo em que o disco toca no outro corpo.
- O truque é dar ao disco uma velocidade que o leva pelo troço todo num só passo de 1 s (`SHOT_CHECK_STEP`): a velocidade é o próprio troço. Assim, "toca durante o passo" quer dizer "toca algures no troço". O valor de 1 s não importa; qualquer passo servia, com a velocidade a condizer.
- `scale` encurta o troço para os primeiros 100 (`REBOUND_DISTANCE`), ou deixa-o inteiro se for mais curto. O `min(…, 1.0)` é isso.
- `time_of_impact` devolve `None` quando não há toque nesse passo. `all(…)` diz se isso vale para todos os corpos estáticos. Usa o disco do próprio `LookAhead`, que cada previsão volta a pôr no sítio, por isso não se cria nada.
- **Porquê só os primeiros 100.** Na primeira versão, a linha contava inteira. Com o disco no canto de cima do lado esquerdo, o L fica nas linhas para os dois postes, e a IA deixava de jogar um bom pedaço da sua metade (falhou o teste antigo `test_by_a_side_wall_it_aims_round_the_side_with_room`). Um obstáculo longe não é perigoso: o disco volta de lá como um remate, e a Defesa trata dele. O perigoso é o perto, que devolve o disco quando o taco ainda está atrás dele, na linha.
- **Limite:** se o disco já estiver encostado ao obstáculo, o `time_of_impact` não conta esse toque (é o teste discreto que o vê, P6 p.9) e a linha parece livre. Com o disco a ressaltar, é raro ficar encostado.

**Problema:** para defender, a IA tem de saber a que altura o disco vai cruzar a sua linha de guarda, e isso só se descobre a fazer andar o disco, passo a passo, na mesma física da partida.

```python
    def crossing_y(self, puck: PuckState, line_x: float, toward: float) -> float | None:
        """The height at which the puck crosses x = `line_x` going the `toward` way, bounces and
        friction included; None if it does not get there in LOOK_AHEAD_SECONDS. The paddles are
        left out: where they will be is what the AI is deciding."""
        body = self._puck
        body.x, body.y, body.vx, body.vy = puck.x, puck.y, puck.vx, puck.vy
        for _ in range(LOOK_AHEAD_STEPS):
            self._world.step(STEP)
            if (body.x - line_x) * toward >= 0:
                return body.y
        return None
```

- Põe o disco na posição e com a velocidade do estado e avança a física um passo de cada vez, até o disco passar a linha de guarda. A altura nesse momento é a resposta.
- `toward` é o sentido da baliza (+1 para a direita, −1 para a esquerda): `(x − linha) × sentido ≥ 0` quer dizer "já passou a linha", para qualquer dos lados.
- Os tacos ficam de fora: onde vão estar é precisamente o que a IA está a decidir.
- Se em 1,5 s o disco não chegar à linha (vai devagar ou para), devolve `None`.

### `HockeyAI`: o adversário

**Problema:** juntar a FSM, a previsão e o envio de comandos num controlador, para um lugar de qualquer dos lados.

```python
class HockeyAI:
    """Controller (Command, P4 pp.3-7) for a hockey seat the computer plays, an NPC (P10 pp.4-5)
    run by a finite state machine (P5). It reads only the HockeyState, the same the screen shows
    (ADR 0008), and gives the same commands as the keyboard. Each mode stands for one behaviour,
    its Moore output (P5 pp.14-15), which belongs to the mode and lasts while it does: Defend waits
    where the puck will cross the guard line, Attack shoots at the free post, Recover goes back to
    the guard spot. The spot a behaviour aims at, and the commands that take the paddle there, also
    read the snapshot, but not the cue: they are that Moore output, worked out from the world's data.
    The commands go out only when they change. Some transitions also sound (OUTPUTS): the Mealy
    output, a response to a mode and cue pair, played through the Service Locator (P4 pp.36-37;
    #42, ADR 0056)."""
```

**Problema:** o mesmo controlador tem de servir o lugar da esquerda e o da direita, e de guardar o que já calculou, para não repetir em todos os ticks as contas de um remate que não mudou.

```python
    def __init__(self, seat: int, look_ahead: LookAhead | None = None) -> None:
        if not 0 <= seat < PLAYERS:
            raise ValueError(f"seat must be in [0, {PLAYERS - 1}], got {seat}")
        guard_x = PADDLE_START_INSET if seat == 0 else ARENA_WIDTH - PADDLE_START_INSET
        self._seat: int = seat
        self._home: tuple[float, float] = (guard_x, ARENA_HEIGHT / 2)
        self._toward_goal: float = -1.0 if seat == 0 else 1.0  # the sign of x towards this seat's goal
        self._deepest_x: float = PADDLE_REACH if seat == 0 else ARENA_WIDTH - PADDLE_REACH  # paddle centre
        half = ARENA_WIDTH / 2
        self._front_x: float = half - PADDLE_REACH if seat == 0 else half + PADDLE_REACH  # by the centre line
        self._rival_goal_x: float = ARENA_WIDTH if seat == 0 else 0.0  # the goal line its shots aim at
        self._mode: Mode = Mode.DEFEND
        self._target: tuple[float, float] = self._home
        self._look_ahead: LookAhead = look_ahead or LookAhead()  # a test may pass one that counts
        self._crossing: float | None = None  # where the current shot crosses the guard line, if it does
        self._looked: bool = False  # whether _crossing already answers for this shot, even with None
        self._post_y: float | None = None  # the height this attack shoots at; None: no clear line to either
        self._chose_post: bool = False  # whether _post_y already answers for this attack, even with None
        self._commands: list[Command] = []  # reused by every poll
        self._move_x: float = 0.0  # the stick last sent, which the intent still holds
        self._move_y: float = 0.0
```

- **O lado:** o sítio de guarda é onde o taco começa (`_home`). `_toward_goal` é o sinal do x na direção da sua baliza: o lugar 1 defende a direita (+1), o 0 a esquerda (−1). Com isto, o mesmo código serve os dois lados, e um jogo IA contra IA é `(HockeyAI(0), HockeyAI(1))`.
- `_deepest_x` é o x mais fundo, junto à sua baliza, a que o centro do taco chega: 31 da parede de trás, o raio do taco mais 1 de folga (`PADDLE_REACH`). Um disco mais fundo do que isto não se toca (ver `_strike_point`).
- `_front_x` é o outro limite do taco, junto à linha do meio: 369 para o lugar 0 e 431 para o 1. A simulação não deixa o taco passar para a metade do outro, e a volta ao disco tem de caber deste lado (ver `_has_room`).
- `_rival_goal_x` é a linha de golo do outro, para onde os remates apontam. A altura escolhe-se em cada ataque (`_post`).
- Começa a Defender, que é o estado inicial da FSM.
- `look_ahead` pode vir de fora, para um teste passar uma previsão que conta quantas vezes corre; por omissão, a IA cria a sua.
- `_crossing` e `_looked` guardam a previsão do remate atual. `_looked` diz se a previsão já foi feita para este remate, mesmo que a resposta tenha sido `None`, "não chega". **A primeira versão só guardava a altura**, e um `None` voltava a ser calculado em todos os ticks: enquanto o disco se arrastava para a baliza, a IA corria 90 passos de física por tick (4,8 ms). As partidas de teste passaram de 183 para 24 segundos com a correção, e um teste prova agora que a previsão corre uma vez por remate.
- `_post_y` e `_chose_post` fazem o mesmo para o ataque: a altura escolhida para o remate em curso, e se já foi escolhida. Desde a issue #58, `None` quer dizer "nenhuma linha livre" (`_post`), por isso, como no `_looked`, é preciso um booleano à parte para dizer "já escolhi".
- `_move_x` e `_move_y` lembram o último stick enviado, para não repetir comandos.
- `_crossing`, `_looked`, `_post_y`, `_chose_post` e os `_move_*` são memória fora dos estados: a FSM dos slides só tem o estado atual (Q). Uma máquina com variáveis à parte já não é a FSM pura da P5 p.7; o `p05_fsm.md` explica porque não passam a estados.

**Problema:** quem está de fora, como os testes e o modo de debug, precisa de ver em que modo a IA está e para onde quer o taco, sem os poder mudar.

```python
    @property
    def mode(self) -> Mode:
        return self._mode

    @property
    def target(self) -> tuple[float, float]:
        """Where the current mode wants the paddle, as worked out on the last poll."""
        return self._target
```

- Deixam ler o estado e o alvo de fora, sem os poder mudar ([bases: property](../../../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)). Servem os testes e, mais tarde, o modo de debug.

### `poll`: um tick da FSM

**Problema:** em cada tick, escolher o modo, saber para onde ir e mandar o comando, se mudou.

```python
    def poll(self, tick: int, state: HockeyState) -> list[Command]:
        """One tick of the FSM (P5 p.23): the cues pick a transition, then the mode aims the paddle.
        A Move goes out when the stick has to change, else nothing. The list is reused on the next
        poll: copy it to keep it."""
        commands = self._commands
        commands.clear()
        mode, sound = step(self._mode, self._cues(state))
        if sound is not None:  # the Mealy output, on the transition, through the Service Locator (P4 pp.36-37)
            services.get_audio().play(sound)
        if mode is not self._mode or state.events & TRAJECTORY_EVENTS:  # what is worked out once per shot
            self._looked = False
            self._chose_post = False
        self._mode = mode
        self._target = self._aim(state)
        paddle = state.paddles[self._seat]
        move_x, move_y = _stick(self._target[0] - paddle.x, self._target[1] - paddle.y)
        if move_x != self._move_x or move_y != self._move_y:
            self._move_x, self._move_y = move_x, move_y
            commands.append(Move(tick, move_x, move_y))
        return commands
```

- É o "um tick da simulação" da P5 p.23: primeiro o evento escolhe a transição, depois o estado resultante faz o seu trabalho.
- **O som da transição:** o `step` dá o próximo modo e o som dessa transição. Se houver som, a IA pede-o ao Service Locator, como os menus e o golo pedem os seus (`services.md`). A IA não sabe quem toca: no jogo, o `MixerAudio`; nos testes, o serviço nulo, ou um que regista os sons, para os testes do Mealy.
- A IA só joga contra uma pessoa, no mesmo PC, por isso o som da IA não precisa de ir pela rede.
- Se o modo mudou, ou se o disco bateu em algo, apanhou um power-up ou foi servido neste tick, o que se calcula uma vez por remate volta a calcular-se: a previsão da defesa e o poste do ataque.
- A **saída de Moore** (P5 pp.14–15) é o comportamento: só o modo decide qual das regras calcula o alvo (guardar a linha, rematar, voltar a casa), e a saída dura enquanto o modo durar. O alvo e o comando fazem parte dessa saída: leem o disco e os tacos, que são os dados do mundo, mas não o evento (`Cue`), que é a entrada da máquina. Por isso continuam a ser Moore: o mesmo modo dá sempre a mesma regra, seja qual for o evento que lá o levou. O comando sai quando o stick muda de valor, mesmo sem o modo mudar. A única saída de **Mealy** é o som da transição, o `OUTPUTS`, acima: responde ao par (modo, evento), como o som da porta trancada da P5 p.15.
- O `Move` só sai quando o stick muda, porque a intenção do jogador guarda o último (ADR 0010).

### `_cues`: os eventos deste tick, por prioridade

**Problema:** transformar o estado do jogo nos eventos da FSM, e dizer qual é o mais importante.

```python
    def _cues(self, state: HockeyState) -> Iterator[Cue]:
        """The events that hold this tick, in priority order (P5 p.26): a shot at the goal first,
        then the puck going away, then the puck within reach, then being home. Going away and
        within reach never hold together. Were both to hold, Attack would end on going away,
        Recover would start it again on within reach, and the mode would swap on every tick. A
        puck that leaves fast is gone once it is past the paddle, even before it leaves this half.
        Still behind the paddle, it has to come past it: Defend and Recover would wait on the guard
        line, right in its way, while Attack moves the paddle round it. A fast puck can still run
        into the paddle there."""
        puck, paddle = state.puck, state.paddles[self._seat]
        approach = puck.vx * self._toward_goal  # above 0 when the puck comes at this seat's goal
        in_my_half = (puck.x - ARENA_WIDTH / 2) * self._toward_goal > 0
        past_the_paddle = (puck.x - paddle.x) * self._toward_goal < 0  # nearer the rival's goal
        if approach > COMING_SPEED:
            yield Cue.PUCK_COMING
        if not in_my_half or (approach < -AWAY_SPEED and past_the_paddle):
            yield Cue.PUCK_AWAY
        else:
            yield Cue.PUCK_IN_REACH
        if math.hypot(paddle.x - self._home[0], paddle.y - self._home[1]) < HOME_RADIUS:
            yield Cue.AT_HOME
```

- É um **gerador**: cada `yield` entrega um evento, por ordem, e a função continua dali quando se pede o próximo. O `step` para no primeiro que tiver regra, por isso os outros nem se chegam a calcular.
- `approach` é a velocidade do disco na direção da baliza da IA: positiva, vem para ela. Multiplicar pelo sinal da baliza serve os dois lados.
- `in_my_half`: o disco está do lado da IA da linha do meio. `past_the_paddle`: o disco já passou o taco, está mais perto da baliza do rival do que ele.
- A ordem é a política de prioridade (P5 p.26): um remate primeiro (defender ganha a tudo), depois o disco a ir-se, depois o disco ao alcance, e por fim estar em casa.
- **O `else` faz dos dois eventos do meio contrários:** o disco ou se vai embora, ou está ao alcance, nunca os dois. Até à issue #12, o "ao alcance" era só "na minha metade", e logo a seguir a um remate valiam os dois: o disco ainda estava na metade da IA, mas a fugir. Atacar acabava com o "a ir-se" e passava a Recuperar; no tick seguinte, Recuperar não tem regra para "a ir-se" (`TRANSITIONS`), a escolha descia para "ao alcance" e voltava a Atacar. Os modos trocavam em todos os ticks e o stick saltava de um lado para o outro durante cerca de 15 ticks depois de cada remate. Um teste prova agora que, com o disco a fugir na metade da IA, ela fica a Recuperar.
- **Porquê "já passou o taco".** Na primeira tentativa desta correção, o disco contava como "a ir-se" assim que fugia depressa, estivesse onde estivesse. A oscilação acabou, mas os autogolos com o disco a deslizar subiram de 3 para 53 em 2400 jogadas (`tools/measure_own_goals.py`, com cada alteração desligada à vez). Seguida tick a tick, uma dessas jogadas mostrou porquê. O disco estava entre o taco e a baliza, a fugir para a frente. A IA passava a Recuperar e depois a Defender, e o taco punha-se na linha de guarda, à altura do disco: mesmo no caminho dele. O disco batia-lhe por trás e voltava para a baliza. Com a condição nova, um disco atrás do taco continua "ao alcance", e o Atacar trata dele como de qualquer outro: põe-se atrás dele sem lhe tocar, dando-lhe a volta se ele estiver no caminho, em vez de esperar por ele na linha. Os autogolos desse caso voltaram a descer (secção Números).

### `_aim`: o comportamento de cada modo

**Problema:** cada modo quer o taco num sítio diferente.

```python
    def _aim(self, state: HockeyState) -> tuple[float, float]:
        """The spot the paddle goes to. The mode alone picks the behaviour that works it out, the
        Moore output (P5 pp.14-15). The spot also reads the snapshot, but not the cue, the FSM's
        input: it stays the mode's output, not a response to a mode and cue pair (Mealy)."""
        match self._mode:
            case Mode.DEFEND:
                return self._guard(state)
            case Mode.ATTACK:
                return self._strike_point(state)
            case Mode.RECOVER:
                return self._home
```

- O `match` escolhe pelo modo, e só pelo modo, que regra corre ([bases: match](../../../../bases.md#match-escolher-pelo-valor)): Defender guarda a linha, Atacar remata, Recuperar volta a casa. Essa escolha é a saída de **Moore**, saída = g(estado) (P5 pp.14–15).
- O ponto que sai lê também o disco e os tacos, mas continua a ser a saída de **Moore**. A entrada da máquina, a que entra no δ e numa saída de Mealy, saída = λ(estado, entrada), é o evento (`Cue`): «remate», «em casa». O disco e os tacos são os dados com que a regra do modo faz as contas, não uma entrada da máquina. O alvo do Defender muda com o disco sem o modo mudar, mas nunca muda com o evento que fez entrar em Defender: chegar por «remate» ou por «em casa» dá a mesma regra (#159).

### `_guard`: defender, ou ultrapassar um remate que já passou

**Problema (issue #58):** um remate pode já ter passado o taco. Se o taco for direto para a linha de guarda, apanha o disco por trás e empurra-o para dentro: um autogolo.

```python
    def _guard(self, state: HockeyState) -> tuple[float, float]:
        """Defend's aim: on the guard line, where the shot will cross it. A shot that has got past
        the paddle cannot be met there: going straight to the line, the paddle would catch the
        puck up from behind and push it in. So, while the puck is nearer the goal than the paddle,
        the paddle overtakes it instead (not in the slides): first out of its way, ORBIT_RADIUS to
        one side, then on beside it, as deep as it reaches. The paddle is faster than most shots,
        and once in front it meets the puck where it crosses the line, as before. Too late for
        that, it keeps out of the way, and the goal is the rival's, not an own goal. The puck is
        taken where it will be in LEAD_SECONDS: one going sideways too would otherwise stay
        ahead of a paddle that eases off as it nears its spot."""
        puck, paddle = state.puck, state.paddles[self._seat]
        if (paddle.x - puck.x) * self._toward_goal > 0.0:  # still in front of the puck
            return self._home[0], self._guard_y(puck)
        puck_y = _lead(puck)[1]
        beside = abs(paddle.y - puck_y)
        side = 1.0 if paddle.y >= puck_y else -1.0  # stay on the side the paddle is on
        side_y = puck_y + side * ORBIT_RADIUS
        if not PADDLE_REACH <= side_y <= ARENA_HEIGHT - PADDLE_REACH:  # a wall there: the other side
            side_y = puck_y - side * ORBIT_RADIUS
        if beside < PATH_CLEARANCE:  # still in the puck's lane: out of it before going on
            return paddle.x, side_y
        return self._deepest_x, side_y
```

- **A ideia, como no futebol:** um avançado passou pelo defesa. O defesa não corre para a bola por trás, que dava falta; corre ao lado do avançado, passa-lhe à frente e só aí se mete no caminho.
- **Defender como sempre** (`_guard_y`, abaixo) enquanto o taco está mais perto da sua baliza do que o disco, ao longo de x: o disco ainda não o passou, e o taco espera-o no sítio onde ele vai cruzar a linha, como antes.
- **Ultrapassar** quando o disco já está mais perto da baliza do que o taco:
  1. O disco conta-se onde vai estar daqui a 0,1 s (`_lead`, como no ataque). `beside` é a distância de lado entre o taco e esse ponto.
  2. `side_y` é uma altura a 62 do disco (`ORBIT_RADIUS`), do lado onde o taco já está; se aí houver parede, do outro.
  3. Ainda no caminho do disco (a menos de 48 de lado, `PATH_CLEARANCE`), o taco só se desvia de lado, sem avançar: avançar na diagonal ainda roçava o disco.
  4. Fora do caminho, corre ao lado dele até ao fundo que alcança (`_deepest_x`). O taco anda a 400 por segundo e os remates vão quase sempre mais devagar, por isso passa-lhe à frente. Quando fica mais fundo do que o disco, volta a "Defender como sempre".
- Se não der tempo, o disco entra sem o taco lhe tocar. É golo, mas do adversário, que o rematou, e não um autogolo empurrado pela IA.
- **Uma primeira versão errava ao contrário.** Ultrapassava também com o taco ainda à frente do disco, desde que estivesse a menos de um toque (42) à frente e a mais de 42 de lado: queria evitar um toque de lado que desviasse o disco para dentro. Numa partida inteira (semente 17), um remate diagonal, a descer, chegou assim ao taco. O taco desviou-se em vez de o esperar, e não o voltou a apanhar: o alvo, 62 ao lado do disco, andava com ele, e o controlador proporcional abranda perto do alvo, por isso o taco ficava sempre a 43, atrás. A ferramenta mediu 1 autogolo nas partidas, que antes não havia. Corrigiu-se das duas maneiras que se veem no código: só se ultrapassa um disco que já passou, e conta-se o disco 0,1 s à frente. O caso ficou num teste (`test_a_shot_it_is_still_in_front_of_is_met`), que falhava com a primeira versão e passa com a IA de antes da issue.
- **Porque não é um estado novo.** É a mesma decisão da volta ao disco no ataque (issue #12): a FSM decide *o quê* (defender) e a geometria decide *como*. Um estado "Ultrapassar" pedia regras novas e margens para não entrar e sair dele a cada tick.

### `_guard_y`: onde esperar na linha

**Problema:** a Defender, o taco deve esperar onde o disco vai passar, não onde o disco está agora.

```python
    def _guard_y(self, puck: PuckState) -> float:
        """Where to wait on the guard line: where a shot will cross it, seen by running the physics
        ahead once per shot; with no shot coming, level with the puck."""
        y = puck.y
        if puck.vx * self._toward_goal > 0:
            if not self._looked:
                self._crossing = self._look_ahead.crossing_y(puck, self._home[0], self._toward_goal)
                self._looked = True
            if self._crossing is not None:
                y = self._crossing
        return min(max(y, PADDLE_REACH), ARENA_HEIGHT - PADDLE_REACH)
```

- Com o disco a vir para a baliza, a IA pergunta à previsão onde ele cruza a linha, uma vez por remate, e espera lá. Entre dois choques, o caminho do disco não muda (o atrito só o trava, não o desvia), por isso uma previsão chega até ao próximo choque.
- Sem remate, ou se o disco não chegar à linha a tempo, acompanha a altura do disco, como a guarda da versão anterior.
- O `min(max(…))` não deixa o alvo encostar à parede, onde o taco não chega.

### `_strike_point`: o ataque

**Problema:** para mandar o disco para a baliza adversária, o taco tem de lhe bater pelo lado certo, e tem de chegar a esse lado sem tocar no disco pelo caminho.

```python
    def _strike_point(self, state: HockeyState) -> tuple[float, float]:
        """Attack's aim: get behind the puck, as seen from the post it shoots at, without going
        through it, then strike it from the touch spot, so the hit sends it at that post. Checked
        in order: a puck deeper than the paddle's centre reaches can only be touched from in front,
        which pushes it in, so the paddle leaves it alone, and so it does when obstacles stand
        between the puck and both posts; lined up behind the puck, it strikes; with a clear way to
        the lined-up spot, it goes there; with the puck in the way, round it, unless there is no
        room either way, and then it leaves the puck alone too. All of it around where the puck
        will be in LEAD_SECONDS: a puck that slides on while the paddle goes round it would
        otherwise walk into the paddle."""
        paddle = state.paddles[self._seat]
        puck_x, puck_y = _lead(state.puck)
        post_y = self._post(state)
        if (puck_x - self._deepest_x) * self._toward_goal > 0 or post_y is None:
            return self._retreat(paddle.x, paddle.y, state.puck)
        dx, dy = puck_x - self._rival_goal_x, puck_y - post_y
        length = math.hypot(dx, dy)  # never 0: a puck in this half is far from the rival's goal
        ux, uy = self._within_reach(puck_y, dx / length, dy / length)  # from the post through the puck
        px, py = paddle.x - puck_x, paddle.y - puck_y  # from the puck to the paddle
        if px * ux + py * uy > math.hypot(px, py) * math.cos(STRIKE_CONE):
            return _strike(paddle.x, paddle.y, puck_x + ux * TOUCH, puck_y + uy * TOUCH, ux, uy)
        behind_x, behind_y = puck_x + ux * GET_BEHIND, puck_y + uy * GET_BEHIND
        if _segment_distance(puck_x, puck_y, paddle.x, paddle.y, behind_x, behind_y) >= PATH_CLEARANCE:
            return behind_x, behind_y
        way_round = self._round_the_puck(puck_x, puck_y, paddle.x, paddle.y, math.atan2(uy, ux))
        if way_round is None:  # no room either way
            return self._retreat(paddle.x, paddle.y, state.puck)
        return way_round
```

- Imagina uma reta do poste escolhido até ao disco, e a continuar para o lado da IA. Para mandar o disco para esse poste, o taco tem de lhe bater vindo de trás, ao longo dessa reta, como no bilhar se alinha o taco atrás da bola. `(ux, uy)` é a direção dessa reta, com comprimento 1, e `(px, py)` vai do disco até ao taco. Junto a uma parede de lado, o `_within_reach` roda-a um pouco (secção seguinte).
- **O disco conta-se onde vai estar**, daqui a 0,1 s (`_lead`), e não onde está. Um disco a deslizar anda enquanto o taco lhe dá a volta. Com as contas feitas para onde ele estava, o disco vinha ao encontro do taco e o toque podia sair pela frente. Por isso, abaixo, `puck_x` e `puck_y` são a posição prevista.
- O método vê quatro casos, por ordem, e o primeiro que serve decide:
  1. **Disco mais fundo do que o taco chega, ou sem linha livre para nenhum poste.** O centro do taco não passa de `_deepest_x`. Com o centro do disco para lá disso, o taco só lhe pode tocar pela frente, e esse toque empurra-o para dentro da própria baliza. Com obstáculos logo à frente do disco nas duas linhas de tiro (`_post` dá `None`), o remate voltava para trás. Nos dois casos, o taco deixa o disco (`_retreat`): volta ao sítio ou, com o disco parado e o caminho a passar por ele, fica onde está. Um disco parado é servido de novo pelo jogo ao fim de 3 s (`simulation.md`).
  2. **Já alinhado atrás do disco.** O produto escalar `px·ux + py·uy` mede quanto o taco está atrás do disco, ao longo da reta. A dividir pela distância do taco ao disco, dá o cosseno do ângulo entre os dois. Acima do cosseno de 20°, o taco está dentro do cone e remata: o `_strike` leva-o ao ponto de toque, a 42 do centro do disco na reta (`TOUCH`), e 40 para lá dele.
  3. **Caminho livre.** O alvo é o ponto de alinhamento, atrás do disco, a 52 dele na reta. Antes, vê-se se a reta do taco até lá passa pelo disco (`_segment_distance`): se ficar sempre a 48 ou mais do centro do disco, o caminho está livre. O taco anda mesmo nessa reta, porque o `_stick` empurra os dois eixos na mesma proporção, desde que o alvo fique dentro da pista.
     - Com o disco parado junto a uma parede de lado, o ponto de alinhamento ficava fora da pista: o taco encostava à parede, não chegava lá, e ficava parado ao lado do disco até ao serviço. Desde a issue #58, o `_within_reach` traz o ponto para dentro do alcance, e a IA joga o disco ao longo da parede.
  4. **Disco no caminho.** O taco dá a volta ao disco (`_round_the_puck`), em vez de o atravessar. Se não houver espaço por nenhum dos lados, o `_round_the_puck` devolve `None` e o taco deixa o disco (`_retreat`), como no caso 1.
- **Era aqui o autogolo (issue #12).** A versão anterior só tinha dois casos: atrás do disco, rematava; senão, ia direto para o ponto atrás dele. Com o taco à frente do disco, essa reta atravessava o disco e empurrava-o para a própria baliza. Um teste com o disco parado entre a linha de guarda e a baliza dava autogolo nos 6 casos (2 lados × 3 fundos).
- **Porquê o cone, e não só "atrás".** A versão anterior rematava com o taco em qualquer ponto atrás do disco, mesmo muito de lado. Com o cone, o taco primeiro alinha-se, e a corrida até ao ponto de toque vai quase na direção do remate, com força. A direção do remate vem do ponto de toque (`_strike`).

### `_within_reach`: jogar o disco ao longo da parede

**Problema (issue #58):** com o disco encostado a uma parede de lado, o ponto atrás dele, visto de qualquer poste, fica para lá da parede. O taco não chega lá, e ficava parado ao lado do disco até o jogo o servir de novo.

```python
    def _within_reach(self, puck_y: float, ux: float, uy: float) -> tuple[float, float]:
        """The shot line, from the post through the puck, turned if need be so that the lined-up
        spot on it, GET_BEHIND from the puck, is one the paddle's centre reaches (not in the
        slides). Against a side wall that spot is beyond the wall, and the paddle would wait
        beside the puck until the serve. Turned as little as it takes, the line keeps pointing
        at the rival's half, and the shot runs along the wall instead of at the post."""
        behind_y = puck_y + uy * GET_BEHIND
        reach_y = min(max(behind_y, PADDLE_REACH), ARENA_HEIGHT - PADDLE_REACH)
        if reach_y == behind_y:
            return ux, uy
        uy = (reach_y - puck_y) / GET_BEHIND  # under 1: the puck is never that far from the reach
        return self._toward_goal * math.sqrt(1.0 - uy * uy), uy
```

- `behind_y` é a altura do ponto de alinhamento, 52 atrás do disco na linha de tiro. `reach_y` é essa altura presa entre 31 e 569, onde o centro do taco chega (`PADDLE_REACH`).
- Se já estava dentro, a linha fica como estava.
- Senão, roda-se a linha o mínimo para o ponto de alinhamento ficar na altura `reach_y`, à mesma distância de 52: a nova componente em y é a diferença de alturas a dividir por 52, e a de x sai de Pitágoras, para o vetor continuar com comprimento 1 (`ux² + uy² = 1`). O sinal de x é o da baliza da IA, para o ponto ficar atrás do disco.
- O disco está sempre a menos de 19 da altura que o taco alcança (o centro do disco não passa de 588, e o do taco chega a 569), por isso `uy` nunca chega a 1 e a raiz nunca é de um número negativo.
- **O resultado:** o taco bate no disco de trás e um pouco de lado, e o disco sai a deslizar ao longo da parede, para a metade do adversário. Não vai à baliza, mas sai de trás da IA. Um teste (`test_a_puck_against_a_side_wall_is_played_along_it`) põe o disco encostado às duas paredes, dos dois lados, e verifica que a IA lhe toca sem autogolo.
- **Alternativa:** rematar à tabela, contra a parede, para o disco ressaltar para a baliza. Pedia calcular o ressalto e acertar no ângulo; ao longo da parede é mais simples e não põe o disco em frente à própria baliza.

### `_round_the_puck`: dar a volta ao disco

**Problema:** com o disco no caminho, o taco tem de chegar a trás dele sem lhe tocar, e junto a uma parede pode não caber de um dos lados.

```python
    def _round_the_puck(
        self, puck_x: float, puck_y: float, paddle_x: float, paddle_y: float, behind_angle: float
    ) -> tuple[float, float] | None:
        """With the puck in the way, a spot on a circle round it, ORBIT_STEP ahead of the paddle
        (not in the slides). The angles are seen from the puck. It goes the shorter way to the
        lined-up side if the paddle fits along it, else the longer way; with no room either way,
        None. A way once taken stays the one with room, so the paddle does not swap sides from one
        tick to the next."""
        paddle_angle = math.atan2(paddle_y - puck_y, paddle_x - puck_x)
        shorter = (behind_angle - paddle_angle + math.pi) % math.tau - math.pi  # between -pi and pi
        for turn in (shorter, shorter - math.copysign(math.tau, shorter)):
            if self._has_room(puck_x, puck_y, paddle_angle, turn):
                angle = paddle_angle + math.copysign(ORBIT_STEP, turn)
                return puck_x + math.cos(angle) * ORBIT_RADIUS, puck_y + math.sin(angle) * ORBIT_RADIUS
        return None
```

- Os ângulos medem-se a partir do disco: `paddle_angle` diz onde está o taco, `behind_angle` onde está o ponto de alinhamento. Vêm do `math.atan2`, que dá o ângulo de uma direção (x, y).
- `shorter` é quanto falta rodar, do taco até ao ponto de alinhamento, pelo caminho mais curto. A conta com `% math.tau` (τ = 2π, uma volta inteira) põe-no entre −π e π, e o sinal diz o sentido.
- O outro caminho chega ao mesmo sítio pelo outro lado do disco: `shorter - math.copysign(math.tau, shorter)` tira-lhe uma volta inteira no mesmo sentido. Por exemplo, +100° pelo caminho curto é −260° pelo longo.
- O `for` experimenta os dois por ordem: o curto, se o taco couber ao longo dele (`_has_room`), senão o longo. Sem espaço por nenhum, devolve `None`, e o `_strike_point` deixa o disco (`_retreat`), como com um disco fundo demais. O tipo `tuple[float, float] | None` avisa quem chama que pode não haver ponto ([bases: Variáveis e type hints](../../../../bases.md#variáveis-e-type-hints)). Assim, o método só escolhe a volta, e a decisão de deixar o disco fica num sítio só.
- `math.copysign(ORBIT_STEP, turn)` dá 60° com o sinal de `turn`. O alvo fica no círculo de raio 62 à volta do disco, 60° à frente do taco, nesse sentido. O taco anda para lá e, no tick seguinte, o alvo avança outra vez. O taco circula à volta do disco até o caminho para trás dele ficar livre; aí, o caso 3 do `_strike_point` leva-o ao ponto de alinhamento.
- **Porque não troca de lado.** Sem paredes por perto, o caminho mais curto começa do lado onde o taco já está, e cada passo deixa-o desse lado. Com o curto tapado por uma parede, o taco vai pelo longo; à medida que anda, o curto fica ainda mais comprido e continua a passar pela parede, por isso a escolha não volta atrás. No primeiro ensaio, um desempate pelo centro da pista trocava o lado de tick para tick quando o taco estava quase alinhado à frente do disco.
- **Era aqui o resto dos autogolos junto às paredes.** A primeira versão desta issue ia sempre pelo caminho mais curto, mesmo quando ele passava entre o disco e a parede, onde o taco não cabe. O taco ficava preso à parede, o alvo continuava a rodar, e o taco acabava por tocar no disco pela frente. A revisão independente encontrou dois casos assim; com os seus simétricos, são os quatro do teste `test_by_a_side_wall_it_goes_round_the_side_with_room`, que davam autogolo e agora não dão.
- O raio da volta (62) é maior do que o do alinhamento (52) e do que o do caminho livre (48): o taco circula com folga.
- **Porque não um estado novo, "Contornar".** A FSM decide o que fazer: defender, atacar ou voltar. Dar a volta ao disco é a maneira de fazer o ataque, por isso fica dentro do Atacar. Um estado novo pedia regras novas na tabela e margens para não entrar e sair dele a cada tick, na fronteira entre caminho tapado e livre. A FSM hierárquica da P5 p.36 serve para quando a máquina cresce; com três estados, continua a não fazer falta (`p05_fsm.md`).
- Fora dos slides: a volta é geometria nossa, como o controlador proporcional.

### `_has_room`: o taco cabe ao longo da volta?

**Problema:** saber, antes de escolher o lado, se o taco consegue dar a volta por ali sem bater numa parede ou na linha do meio.

```python
    def _has_room(self, puck_x: float, puck_y: float, start: float, turn: float) -> bool:
        """Whether the paddle fits along the circle round the puck, from the first spot it aims
        at, ORBIT_STEP round from angle `start`, to `turn` radians round, checked every
        ARC_SAMPLE. Up to that first spot the paddle cuts across, inside the circle and inside the
        rectangle it keeps to, so the circle there does not count. The side walls and the centre
        line stop the paddle. The back wall does not count: against it, the paddle is still
        behind the puck, and a touch pushes a stopped puck away from the goal."""
        ahead = max(abs(turn), ORBIT_STEP)  # to the lined-up side, or at least to the first spot
        samples = math.ceil((ahead - ORBIT_STEP) / ARC_SAMPLE)
        for sample in range(samples + 1):
            along = ORBIT_STEP + (ahead - ORBIT_STEP) * sample / max(samples, 1)
            angle = start + math.copysign(along, turn)
            x, y = puck_x + math.cos(angle) * ORBIT_RADIUS, puck_y + math.sin(angle) * ORBIT_RADIUS
            between_walls = PADDLE_REACH <= y <= ARENA_HEIGHT - PADDLE_REACH
            if not between_walls or (x - self._front_x) * self._toward_goal < 0:
                return False
        return True
```

- Percorre o arco desde o primeiro ponto para onde o taco vai, 60° à frente dele (`ORBIT_STEP`), até ao lado do alinhamento, aos bocados iguais de 15° no máximo. `samples` é o número de bocados, e o `math.ceil` arredonda para cima para nenhum passar de 15°. Com o lado do alinhamento a menos de 60°, `ahead` fica nos 60° e só se verifica o primeiro ponto. O `max(samples, 1)` evita dividir por zero nesse caso. Em cada ponto, vê se o centro do taco lá cabe.
- **Porque não se verifica o arco antes do primeiro ponto.** O taco não anda no círculo: vai em linha reta para o ponto 60° à frente, por dentro. O taco está sempre dentro do retângulo onde a simulação o deixa andar, e o primeiro ponto é verificado. Um retângulo é convexo: a reta entre dois pontos lá dentro fica lá dentro. Por isso, o pedaço do círculo antes do primeiro ponto não interessa. Na primeira versão desta verificação, contava. Com o taco entre o disco e a linha do meio, a posição normal depois de um remate, o círculo passava a linha do meio logo a seguir ao taco, dos dois lados. A IA achava que não havia espaço e ia para casa em linha reta, através do disco. A revisão independente encontrou o caso. Está nos testes `test_between_the_puck_and_the_centre_line_it_does_not_push_the_puck_back`, a jogada sem autogolo, e `test_between_the_puck_and_the_centre_line_it_goes_round`, que exige que a IA dê a volta em vez de ficar à espera. Só o segundo falha com o arco verificado desde o taco: com o `_retreat`, ficar parado também evita o autogolo.
- **A linha do meio conta.** Só pesa com o disco perto de uma parede de lado e da linha do meio ao mesmo tempo: o caminho curto passa entre o disco e a parede, e o longo para lá da linha, onde o taco não chega. Sem esta verificação, a IA ia pelo longo, ficava presa na linha e empurrava o disco para a própria baliza. O teste `test_with_no_way_round_it_leaves_the_puck_alone` tem dois casos assim, encontrados por procura.
- O taco cabe com o y entre 31 e 569 (as paredes de cima e de baixo, menos o `PADDLE_REACH`), o que `between_walls` guarda, e com o x do seu lado de `_front_x`. `a <= y <= b` é uma comparação encadeada do Python: vale se as duas valerem. `(x - self._front_x) * self._toward_goal < 0` usa o truque do sinal do resto do ficheiro: negativo quer dizer do outro lado da linha do meio.
- **Porque a parede de trás não conta.** Encostado a ela, o taco continua atrás do disco, porque o caso 1 do `_strike_point` já deixou de fora os discos mais fundos do que o taco chega. Um toque aí empurra um disco parado para longe da baliza. Com o disco a deslizar ao longo da parede de trás, não é garantido: a revisão independente encontrou um caso em que o disco bate no taco encostado e entra. Se contasse, a volta ficava tapada para qualquer disco perto da parede de trás, e a IA nunca o tirava de lá.
- Entre dois pontos verificados, o arco afasta-se da corda menos de 1 unidade (62 × (1 − cos 7,5°) ≈ 0,5). Uma parede só pode passar despercebida por menos do que isso.
- **Alternativa: as contas exatas**, onde o círculo corta cada parede. Dá a resposta certa sem amostras, mas tem um caso por parede e por ponto de corte, e lê-se pior. Com 15°, o erro é de meia unidade, e o custo mede-se na secção Números.
- No pior caso, o curto tem 9 pontos e o longo 21. Só corre nos ticks em que o disco está no caminho.

### `_retreat`: deixar o disco sem lhe tocar

**Problema:** quando o taco não pode jogar o disco (fundo demais, ou sem espaço para lhe dar a volta), o caminho para casa pode passar pelo disco e empurrá-lo para a baliza.

```python
    def _retreat(self, paddle_x: float, paddle_y: float, puck: PuckState) -> tuple[float, float]:
        """Where the paddle goes when it cannot play the puck: back to its spot, unless the puck
        has stopped and the straight way there passes it. Brushing past it would push it towards
        the goal, so then the paddle stays where it is, and the match serves a stopped puck again
        after DEAD_PUCK_SECONDS. A sliding puck could run into a paddle that stays: it goes home."""
        home_x, home_y = self._home
        stopped = math.hypot(puck.vx, puck.vy) < DEAD_PUCK_SPEED  # the match's own test
        if stopped and _segment_distance(puck.x, puck.y, paddle_x, paddle_y, home_x, home_y) < PATH_CLEARANCE:
            return paddle_x, paddle_y
        return self._home
```

- `stopped` usa a regra do próprio jogo: um disco mais lento do que `DEAD_PUCK_SPEED` (5 por segundo) está parado. A velocidade é o comprimento do vetor (vx, vy), dado pelo `math.hypot`.
- Com o disco parado, a mesma verificação do caso 3 do `_strike_point`: se a reta do taco até casa passar a menos de 48 do centro do disco, passa perto demais (tocam-se a 42, e os 6 de folga são a margem). Aí o taco fica onde está, e o alvo é a sua própria posição: o `_stick` dá (0, 0).
- Um disco parado e sem ninguém que lhe toque é servido de novo ao fim de 3 s (`simulation.md`), por isso ficar parado não prende o jogo.
- Com o disco a deslizar, o taco vai sempre para casa. Um taco parado ao lado de um disco que desliza pode estar no caminho dele, e o disco bate-lhe e entra na baliza. Para o jogo, quem tocou por último foi a IA: é um autogolo.
- **Como se chegou aqui.** A primeira versão esperava sempre que o caminho para casa passasse perto do disco, a deslizar ou não. Com o disco a deslizar para a baliza, os autogolos subiram de 3 para 19 em 2400 jogadas. Seguidos tick a tick, 17 dos 19 eram um disco fundo demais a bater no taco que esperava. As quatro jogadas do teste `test_it_gets_out_of_the_way_of_a_puck_sliding_out_of_its_reach` saíram daí.
- **As regras experimentadas**, medidas com a ferramenta nas sementes de afinação (0 a 19) e noutras que a afinação nunca viu (20 a 39), com o disco a deslizar. Esperar só se a reta para casa tocasse no disco: 14 e 13 autogolos. Só se a reta levasse o taco para mais perto do disco do que já está: 6 e 7. Só se o disco não viesse na direção do taco: 3 e 6. Só com o disco parado: 3 e 7. As duas últimas empatam. Ficou a do disco parado, que é uma conta só e usa a regra do jogo.
- Era também o terceiro dos autogolos que sobravam na primeira medição: o disco passava a ser fundo demais a meio da volta, e o taco voltava para casa através dele. A revisão independente mostrou o mesmo caminho com o taco junto à linha do meio. Um teste (`test_with_the_puck_on_its_way_home_it_waits_where_it_is`) põe o disco parado e fundo, e o taco num sítio de onde a reta para casa lhe roça, e verifica que o caminho do taco já não passa por ele.
- **Alternativa: afastar o taco do disco**, em vez de o deixar parado. Pedia escolher para onde, perto de paredes e da linha do meio, e o problema de não ter espaço voltava.

### `_post`: para que lado rematar

**Problema:** a versão anterior rematava para o meio da baliza, que é onde está o taco de quem defende. Contra um jogador parado no seu sítio, nunca marcava.

```python
    def _post(self, state: HockeyState) -> float | None:
        """The height the attack shoots at: of the two by the posts, the one whose line from the
        puck passes farther from the rival's paddle; if an obstacle stands on that line, the
        other; if on both, None: a shot would come back off the obstacle. Chosen once per attack,
        and again after a hit, a bounce or a serve, like the look ahead: chosen on every tick, it
        flips while the two are about even, and the paddle shakes in front of the puck instead of
        going round it."""
        if not self._chose_post:
            puck, rival, goal_x = state.puck, state.paddles[1 - self._seat], self._rival_goal_x
            high, low = POST_AIMS
            high_gap = _segment_distance(rival.x, rival.y, puck.x, puck.y, goal_x, high)
            low_gap = _segment_distance(rival.x, rival.y, puck.x, puck.y, goal_x, low)
            self._post_y = None
            for post_y in (high, low) if high_gap >= low_gap else (low, high):
                if self._look_ahead.shot_is_clear(puck.x, puck.y, goal_x, post_y):
                    self._post_y = post_y
                    break
            self._chose_post = True
        return self._post_y
```

- Há duas alturas possíveis, uma junto a cada poste (`POST_AIMS`). Para cada uma, a linha de tiro é o segmento do disco até lá. Mede-se a que distância essa linha passa do centro do taco rival (`_segment_distance`) e fica a que passa mais longe: o lado mais livre da baliza. Com as duas iguais, fica a de cima.
- O taco rival lê-se do mesmo `HockeyState` que o ecrã mostra: a IA sabe o que o jogador vê (ADR 0008).
- **Obstáculos (issue #58).** Os dois postes ficam por ordem de preferência, o mais livre primeiro, e escolhe-se o primeiro cuja linha não bate num obstáculo logo à frente do disco (`shot_is_clear`). Se as duas baterem, `None`: o `_strike_point` não remata. O caso que a revisão encontrou era um disco no canto de dentro do L, à direita da haste e por cima do pé: qualquer remate para a esquerda batia no L e voltava para a baliza da IA.
- O `for … break` para no primeiro poste livre; se nenhum servir, `_post_y` fica com o `None` posto antes do ciclo.
- **Uma vez por ataque.** Escolhe-se quando o ataque começa e outra vez depois de um choque, de um power-up apanhado ou de um serviço, tal como a previsão da defesa. Num primeiro ensaio, a escolha refazia-se em todos os ticks: com os dois lados quase iguais, trocava de tick para tick, o taco ficava encostado ao disco a tremer e acabava por o empurrar para dentro da própria baliza. Com o poste fixo por ataque e a volta sempre pelo lado onde o taco já está (`_round_the_puck`), deixou de acontecer.

### `_stick`: quanto empurrar

**Problema:** transformar a distância ao alvo num stick com cada eixo entre −1 e 1, sem o taco passar do alvo nem tremer à volta dele, e com o taco a andar em linha reta.

```python
def _stick(dx: float, dy: float) -> tuple[float, float]:
    """The stick that takes the paddle `dx`, `dy` further, a proportional controller (not in the
    slides): all the way when far, less and less on the way in, so the paddle slows down and stops
    on its spot instead of shaking around it. The two axes keep their ratio, so the paddle goes
    in a straight line, the way the attack checks for the puck; an axis nearer than
    ARRIVED_DISTANCE is let go."""
    if abs(dx) < ARRIVED_DISTANCE:
        dx = 0.0
    if abs(dy) < ARRIVED_DISTANCE:
        dy = 0.0
    distance = math.hypot(dx, dy)
    if distance == 0.0:
        return 0.0, 0.0
    push = min(distance / EASE_DISTANCE, AXIS_MAX) / distance
    return dx * push, dy * push
```

- Um **controlador proporcional** (fora dos slides): a força da correção é proporcional ao erro, aqui a distância ao alvo. A força é `distance / EASE_DISTANCE`, cortada em 1 (`AXIS_MAX`), o stick todo. Longe, é 1; a menos de 40, é uma fração, e o taco trava.
- `push` é essa força a dividir pela distância. Multiplicar `dx` e `dy` pelo mesmo `push` dá um vetor com a direção do alvo e com o comprimento da força. Por exemplo, a 80 para a direita e 60 para baixo (distância 100), o stick é (0,8, 0,6).
- **Porquê em linha reta (issue #12).** A versão anterior tratava cada eixo à parte: com os dois longe, os dois a 1, e o taco ia a 45° até um eixo chegar, e depois a direito pelo outro, num cotovelo. A simulação já não deixa uma diagonal ir mais depressa (`simulation.md`), por isso a velocidade máxima é a mesma nas duas versões. O que muda é o caminho: o ataque verifica um segmento reto do taco até ao ponto de alinhamento (`_segment_distance`), e o caminho em cotovelo não era esse segmento.
- Um eixo a menos de 1 unidade do alvo larga-se, como antes: o taco para em cima do alvo. Com os dois largados, o stick é (0, 0).
- A alternativa ingénua era o stick todo até chegar e depois zero. Com o taco a andar 6,7 unidades por tick, isso passava do alvo, voltava atrás e ficava a tremer.

### `_segment_distance`: quão perto passa um segmento de um ponto

**Problema:** o ataque precisa de saber se o caminho do taco passa pelo disco, e a que distância uma linha de tiro passa do taco rival.

```python
def _segment_distance(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    """How near the segment from (ax, ay) to (bx, by) comes to the point (px, py) (not in the
    slides): the point is projected on the segment's line, the projection is held between the two
    ends, and the distance is taken to it."""
    dx, dy = bx - ax, by - ay
    squared_length = dx * dx + dy * dy
    along = 0.0 if squared_length == 0.0 else ((px - ax) * dx + (py - ay) * dy) / squared_length
    along = min(max(along, 0.0), 1.0)
    return math.hypot(ax + along * dx - px, ay + along * dy - py)
```

- Um segmento é um bocado de reta, de A a B. Para saber quão perto passa de um ponto P, procura-se o ponto do segmento mais perto de P.
- `along` diz onde cai a projeção de P na reta de A a B: 0 é A, 1 é B, 0,5 é o meio. É o produto escalar de AP com AB, a dividir pelo comprimento de AB ao quadrado. É a mesma projeção por produto escalar que o SAT usa para fazer a sombra de um polígono num eixo (P6 pp.13–15, `p06_fisica.md`).
- O `min(max(...))` prende a projeção ao segmento: se cair antes de A, conta A; se cair depois de B, conta B.
- Um segmento de comprimento 0 é só o ponto A, e a conta não divide por zero.
- A distância final é a de P a esse ponto do segmento. A função recebe números soltos, e não pares, para não criar objetos em cada tick (regras de código do `CLAUDE.md`).
- Fora dos slides: a fórmula é geometria corrente.

### `_strike`: rematar a partir do ponto de toque

**Problema:** o disco sai na direção da linha entre os centros, no sítio onde o taco lhe toca. Para ir para o poste, o taco tem de lhe tocar no ponto certo, venha de onde vier dentro do cone.

```python
def _strike(
    paddle_x: float, paddle_y: float, touch_x: float, touch_y: float, ux: float, uy: float
) -> tuple[float, float]:
    """The strike's aim: STRIKE_THROUGH past the touch spot, on the straight line from the paddle
    through it (not in the slides). Going that way, the paddle first meets the puck on the touch
    spot, where the line between the two centres is the shot line, and a hit pushes the puck
    along the line between the centres: it goes at the post from anywhere in the strike cone, for
    a puck at rest and a paddle 4 or more clear of it. Closer, the paddle meets the puck before
    the touch spot; a sliding puck keeps some of its own speed. Aimed through the puck's centre
    instead, a paddle a little off the line would touch the puck on the wrong side. Already on the
    touch spot, it drives on along the shot line (-ux, -uy)."""
    run_x, run_y = touch_x - paddle_x, touch_y - paddle_y
    run = math.hypot(run_x, run_y)
    if run < ARRIVED_DISTANCE:
        return touch_x - ux * STRIKE_THROUGH, touch_y - uy * STRIKE_THROUGH
    return touch_x + run_x / run * STRIKE_THROUGH, touch_y + run_y / run * STRIKE_THROUGH
```

- **O ponto de toque** fica na reta do remate, atrás do disco, a 42 do centro dele (`TOUCH`, os dois raios). Quando o centro do taco está aí e os dois se tocam, a linha entre os centros é a própria reta do remate.
- Num choque entre dois círculos, o empurrão vai ao longo da linha que une os centros (`p06_fisica.md`). Por isso, o que decide a direção do remate é o sítio onde o taco toca no disco, e não o sítio para onde o taco vai.
- **O alvo** fica 40 para lá do ponto de toque, na reta que vem do taco. Como o `_stick` leva o taco em linha reta, o taco passa pelo ponto de toque. Vindo de dentro do cone, de trás do disco, é aí que lhe toca pela primeira vez. E 40 para lá ainda está fora da zona de travagem (`EASE_DISTANCE`), por isso o taco chega ao toque com a velocidade toda.
- No tick seguinte, o taco está mais à frente na mesma reta, e o alvo calculado é o mesmo ponto: a reta mantém-se até ao toque.
- Com o taco já em cima do ponto de toque (`run` abaixo de 1), a reta não tem direção, e o taco segue pela reta do remate, `(-ux, -uy)`.
- **O erro da primeira versão desta issue.** O alvo era um ponto 40 para lá do centro do disco, na reta do remate. Um taco um pouco fora dessa reta ia direito a esse ponto e tocava no disco do lado errado. Do ponto de serviço, a IA escolhia o poste de baixo (y = 378) e o disco entrava junto ao de cima (y = 236). Marcava por acaso. Com o stick por eixo, o disco saía para cima com ângulo suficiente para passar o rival parado; com o stick em linha reta, saía para cima com menos ângulo e batia nele. Foi assim que o erro apareceu. O teste do poste livre (`test_hockey_ai.md`) verifica agora para onde empurra o primeiro toque, e falha nos quatro casos com o alvo antigo.

### `_lead`: onde o disco vai estar

**Problema:** um disco a deslizar anda enquanto o taco lhe dá a volta ou se põe atrás dele.

```python
def _lead(puck: PuckState) -> tuple[float, float]:
    """Where the puck will be in LEAD_SECONDS at its speed now, kept inside the arena (not in the
    slides). Friction and bounces are left out: they change little in that time."""
    x = min(max(puck.x + puck.vx * LEAD_SECONDS, PUCK_RADIUS), ARENA_WIDTH - PUCK_RADIUS)
    y = min(max(puck.y + puck.vy * LEAD_SECONDS, PUCK_RADIUS), ARENA_HEIGHT - PUCK_RADIUS)
    return x, y
```

- Posição mais velocidade vezes tempo: o disco em linha reta, 0,1 s à frente. Um disco que a IA ataca vem para a baliza a menos de 150 por segundo (senão é um remate, e ela defende), e em 0,1 s anda uns 15 a 20. O atrito só o trava um pouco e um ressalto pode mudá-lo, mas em 0,1 s o erro é pequeno.
- O `min(max(…))` prende o ponto previsto dentro da pista: junto a uma parede, a reta atravessava-a.
- **Porque não a previsão da defesa** (`LookAhead`), que corre a física a sério? Custa milissegundos, e o ataque refaz as contas em todos os ticks. Para 0,1 s, a reta chega e não custa quase nada.
- **Porquê 0,1 s.** Mediu-se com a ferramenta (secção Números): sem antecipação, 25 autogolos em 2400 jogadas com o disco a deslizar; com 0,05 s, 8; com 0,1 s, 3; com 0,15 s, 9, e ainda 3 nos casos com o disco parado. Com antecipação a mais, a volta faz-se à volta de um ponto que fica longe do disco verdadeiro, e o taco toca-lhe pelo caminho. Visto tick a tick num desses casos: o taco contornava o disco por trás e passava a 42 do disco verdadeiro, 25 unidades mais perto do que a volta previa.

## Números

### Issue #58: os casos que a #12 deixou de fora

Medido a 2026-11-30 com `python -m tools.measure_own_goals` (antes: `--rev c1b272a`, a `main` antes desta issue), no mesmo portátil, uma corrida a seguir à outra. A ferramenta tem agora oito cenários: os três da #12 e cinco novos (`codigo/tools/measure_own_goals.md`). Este portátil é mais lento do que o da #12, por isso os custos não se comparam com os de baixo.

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

- **O que a issue pedia corrigir ficou corrigido.** O remate que já passou o taco passou de 157 autogolos para 14 (`_guard`). Os outros três casos não têm cenário na ferramenta, porque acontecem em sítios muito precisos; têm cada um o seu teste: o disco encostado à parede de lado (`_within_reach`), o obstáculo na linha de tiro (`_post`, `shot_is_clear`) e o serviço (`TRAJECTORY_EVENTS`).
- **Os três cenários da #12 dão o mesmo que em 2026-11-13** (0, 0 e 3): a ferramenta joga as mesmas jogadas, mesmo com os cenários novos à frente.
- **Os 14 que sobram no remate que já passou o taco.** A primeira versão do `_guard` deixava só 5, mas também ultrapassava remates que ainda não tinham passado o taco, e nas partidas deixou entrar um que a IA antiga defendia (secção `_guard`). Ficou a regra mais simples, "só se ultrapassa um disco que já passou", que custa estes 9 a mais neste cenário e dá 0 autogolos nas partidas.
- **Ficam por corrigir três cenários, com muitos autogolos:** o disco rápido na vertical (42), a fugir de trás do taco (96) e a sair da faixa funda (132). A issue pedia só para os medir, e os números dizem que são o próximo trabalho na IA. Um caso do primeiro, visto tick a tick: o disco sobe e desce encostado à parede do fundo, a x entre 771 e 788, onde o centro do taco não chega (769). O `_lead` prevê-o 0,1 s à frente e, com −26 de velocidade em x, vê-o a 768, dentro do alcance. A IA ataca, e o disco bate-lhe pela frente e entra. Corrigir isto mexe na regra do disco fundo, que um teste defende (`test_a_puck_by_its_back_wall_is_played`), por isso fica para uma issue nova, com o teste a falhar primeiro.
- **O custo.** A atacar, a IA passou de ~4,8 para ~6,8 µs por tick: a verificação da linha de tiro (`shot_is_clear`) corre uma vez por ataque, contra os nove corpos fixos da pista. Na média de todos os ticks, a diferença fica dentro do que varia entre corridas. O melhor de 5, nos 7200 primeiros estados da primeira partida da versão nova, com as duas versões medidas três vezes, alternadas. É uma fração de microssegundo num frame de 16 600.
- **Nas partidas inteiras**, a IA marca 159 golos (156 antes), sem autogolos nem golos do jogador ao acaso. As sementes 20 a 39, que a afinação não viu, não se mediram nesta issue.

### Issue #12: os autogolos

- **Autogolos e golos (issue #12)**, medidos com `python -m tools.measure_own_goals` (antes: `--rev 9241f4b`), a 2026-11-13, em jogadas de 3 s no jogo verdadeiro contra um jogador ao acaso, as mesmas para as duas versões: 20 sementes × 60 jogadas × 2 lados, 2400 jogadas por linha (`codigo/tools/measure_own_goals.md`). As sementes são as 0 a 19, as mesmas com que a IA foi afinada.

| Medida | Antes | Depois |
|---|---|---|
| Autogolos, com o disco parado entre a linha de guarda e a baliza | 374 | 0 |
| Autogolos, com o disco parado em qualquer ponto da metade da IA | 85 | 0 |
| Autogolos, com o disco já a deslizar para a baliza, de trás da linha de guarda | 409 | 3 |
| Golos do ponto de serviço, contra um rival parado (um por lado) | 0 em 2 | 2 em 2 |
| Partidas, 20 × 10 000 ticks de jogo: golos da IA | 156 | 156 |
| Partidas: autogolos da IA | 1 | 0 |
| Partidas: golos do jogador ao acaso | 0 | 0 |
| Custo por tick, média de todos os modos | 10,6 µs | 10,1 µs |
| Custo por tick a Atacar | 1,7 µs | 2,3 µs |

- **Sementes que a afinação nunca viu** (20 a 39, `--first-seed 20`): autogolos de 373, 90 e 415 para 0, 0 e 7. Do serviço, 2 golos em 2 (antes 0). Nas partidas, 161 golos da IA (150 antes), 1 autogolo nas duas versões, e o jogador ao acaso passa de 1 golo para 0. Com o disco a deslizar, 7 contra os 3 das sementes de afinação: a afinação ajustou-se um pouco às suas sementes, mas a ordem de grandeza mantém-se.
- **Como se chegou aqui.** A ferramenta mediu o código final com cada alteração desligada à vez, nas sementes 0 a 19 (disco parado atrás da linha de guarda, parado na metade, a deslizar): sem o remate do ponto de toque, 0, 10 e 5 autogolos; sem a condição "já passou o taco" nos eventos, 0, 0 e 53; sem a antecipação, 0, 0 e 25; com 0,05 s, 0, 0 e 8; com 0,15 s, 1, 2 e 9; com o taco à espera também ao lado de um disco a deslizar, 0, 0 e 19 (secção `_retreat`). A volta pelo lado com espaço não se mediu assim: os casos dela, com o taco entre o disco e uma parede, estão nos testes.
- **Os que sobram**, vistos tick a tick: 3 nas sementes 0 a 19 e 7 nas 20 a 39. Em 7 dos 10, o disco começa já a deslizar e quase a tocar no taco, com os centros a 42,5 a 50,7 (tocam-se a 42), e a volta roça-o nos primeiros ticks. Em 2, o disco a deslizar passa a ficar fora do alcance, o taco vai para casa e o caminho dele cruza-se com o do disco: é o preço de só esperar com o disco parado. No último, o disco começa longe (187) e só é tocado ao fim de 36 ticks, com o taco a dar a volta encostado ao seu limite do fundo.
- **Partidas inteiras:** contra quem se mexe, a IA marca o mesmo (156 golos nas duas versões) e o jogador ao acaso não lhe marca nenhum. O autogolo que havia em 200 000 ticks desapareceu, mas um só não chega para dizer que foi a correção; o erro só aparece com o disco parado ou lento atrás da IA, e as jogadas começam aí. Nas sementes 20 a 39 houve 1 autogolo em cada versão. O da versão nova é um disco a cerca de 720 por segundo, que ressalta na parede do fundo junto ao canto: a IA ataca-o antes de ele passar o taco, e o toque manda-o para a própria baliza.
- **O que não se mediu na #12:** a ferramenta só começava jogadas com o taco no seu sítio e o disco parado ou a deslizar até 140 por segundo para a baliza. A revisão independente encontrou autogolos fora disso: com o disco rápido na vertical (o remate só se reconhece pela velocidade em x), com o disco a fugir depressa ainda atrás do taco, e com o disco a sair da faixa mais funda do que o taco alcança. O autogolo das partidas nas sementes 20 a 39 é do segundo tipo. A issue #58 juntou estes cenários à ferramenta (acima).
- **Custo:** a Atacar, a IA passou de 1,7 para 2,3 µs por tick, por causa da volta que verifica o espaço (`_has_room`) e da antecipação. A média de todos os ticks ficou dentro do ruído: a versão de antes deu entre 10,4 e 11,1 µs em três corridas, e a de depois 10,1. O que pesa é a previsão da defesa. São microssegundos, num frame de 16 600. Cada versão mede-se nos 7200 primeiros estados da sua primeira partida, o melhor de 5 corridas.
- **Na primeira versão da FSM (ADR 0019), antes da issue #12**, contra um jogador ao acaso, 8 partidas de 3 minutos (script à parte, não guardado): o disco bateu na parede atrás do jogador **193** vezes (com a IA antiga, que só guardava a baliza, eram 22) e atrás da IA **8** (eram 9). A IA nova ataca muito mais e defende igual. Estes números são do taco retangular. Com o taco redondo, mediu-se só IA contra IA, 60 s com o disco lançado ao início (script à parte, não guardado): 70 ticks com toque num taco, contra 77 com o retângulo. A IA continua a chegar ao disco.
- **A previsão** custa 3,7 ms para um remate (~38 passos) e 4,8 ms no pior caso (90 passos), o melhor de 5 × 200 chamadas. Corre uma vez por remate, por isso é um pico ocasional, dentro dos 16,6 ms de um frame.
- **Sem previsão**, a IA nova custa ~5 a 9 µs por tick a mais do que a antiga, medido lado a lado com o `measure_tick`.
- **O controlador proporcional**, num teste com o taco e a física verdadeiros, a 200 unidades do alvo: 25 ticks com o stick todo, 20 a travar e o largar no tick 46 (0,77 s), a 0,87 unidades do alvo e sem passar dele.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Estado, evento, transição | P5 pp.2–3 | `Mode`, `Cue`, `TRANSITIONS` |
| Modelo formal: Q, Σ, δ, q₀ | P5 p.7 | `Mode`, `Cue`, `next_mode`, `DEFEND` |
| Tabela completa, laços no mesmo estado | P5 p.8 | (DEFEND, remate) → DEFEND |
| Moore e Mealy | P5 pp.14–15 | o comportamento de cada modo, com o alvo e o comando que a regra do modo calcula a partir do disco e dos tacos (Moore); o som na transição, a função λ em `OUTPUTS`, a única saída de Mealy (como a porta trancada) |
| Service Locator | P4 pp.36–37 | o `poll` pede o áudio ao `services` para tocar o som da transição |
| Dicionário de transições | P5 p.17 | `TRANSITIONS` e `.get` |
| Um tick: o evento escolhe, o estado atualiza | P5 p.23 | `poll` |
| Prioridade dos eventos, uma decisão por tick | P5 p.26 | `_cues`, `step` |
| NPC adversário que reage ao jogador | P10 pp.4–5 | `HockeyAI`; `_post` remata para o lado que o taco do jogador deixa livre |
| Projeção por produto escalar, como no SAT | P6 pp.13–15 | `_segment_distance` |
| Choque de círculos: o empurrão vai na linha entre os centros | `p06_fisica.md` | `_strike` remata a partir do ponto de toque |
| Deteção contínua: tempo de impacto | P6 pp.17–18 | `shot_is_clear` vê se a linha de tiro bate num obstáculo |
| Command: a IA dá os mesmos comandos que o teclado | P4 pp.3–7 | `poll` devolve `Move` |

Fora dos slides: o controlador proporcional, em linha reta; a previsão correndo a física (o `design.md` pede-a, os slides não a descrevem); a antecipação curta em linha reta; os geradores (`yield`); a volta ao disco e a verificação do espaço ao longo dela; a distância de um ponto a um segmento; e a memória fora dos estados (o poste, a previsão, o último stick), que já sai do modelo de FSM dos slides.

## O que dizer na defesa

- "A IA do hóquei é uma FSM (P5) com três estados, Defender, Atacar e Recuperar, e a função de transição é uma tabela (estado, evento) → próximo estado, como o dicionário da P5 p.17. Os eventos leem-se do estado do jogo por prioridade, uma decisão por tick."
- "Moore e Mealy (P5 pp.14–15): o comportamento de cada modo depende só do estado, é Moore. O alvo e o comando fazem parte dele: leem o disco e os tacos, mas não o evento, que é a entrada da máquina. A única saída de Mealy é o som da transição."
- "O som da IA é a função de saída λ de Mealy, numa tabela com a mesma chave (modo, evento) que a das transições. De Recuperar para Defender, chegar a casa é silêncio e um remate toca o alarme: o mesmo estado de chegada com saídas diferentes."
- "A atacar, a IA remata para o poste cuja linha de tiro passa mais longe do taco do jogador, e dá a volta ao disco quando ele está no caminho, pelo lado onde o taco cabe. Remata a partir do ponto de toque, porque o disco sai na linha entre os centros. Antes ia direta para trás do disco, através dele, e marcava autogolos: 374 em 2400 jogadas com o disco parado atrás da linha de guarda. Agora são 0, medidos com uma ferramenta guardada no repositório."
- "Para defender, a IA prevê onde o disco vai cruzar a sua linha correndo a física do próprio jogo para a frente, com ressaltos e atrito, uma vez por remate. Em 200 000 ticks contra um jogador ao acaso, a IA marca 156 golos e o jogador nenhum."

## Perguntas que o docente pode fazer

1. **Quais são os estados e os eventos da FSM?** Estados: Defender, Atacar, Recuperar. Eventos: remate à baliza, disco a ir-se embora, disco ao alcance, em casa.
2. **E se acontecerem dois eventos ao mesmo tempo?** Há uma prioridade (P5 p.26): o remate ganha a tudo. Usa-se o primeiro evento, por prioridade, que tem regra no estado atual.
3. **Porquê o laço (Defender, remate) → Defender?** Para o remate ganhar ao "disco ao alcance". Sem ele, a escolha descia para o evento seguinte e a IA atacava com um remate a chegar. A P5 p.8 diz que uma tabela completa tem laços destes.
4. **Onde está Moore e onde está Mealy?** Moore: o comportamento que cada modo escolhe (guardar a linha, rematar, voltar a casa), que só depende do modo, com o alvo e o comando que a regra do modo calcula. Mealy: só o som da transição (`OUTPUTS`), que depende do modo de onde se parte e do evento. O alvo muda com o disco, mas isso não o faz Mealy. Numa saída de Mealy, λ(estado, entrada), a entrada é a da máquina: o evento (`Cue`), o mesmo que entra no δ. O disco e os tacos são os dados com que a regra do modo faz as contas. O alvo nunca depende do evento que levou ao modo: entrar em Defender por «remate» ou por «em casa» dá a mesma regra. Chegámos a chamar Mealy ao alvo, e corrigimos (#159).
5. **Como prevê o disco?** Corre a física do jogo num mundo à parte, com o disco sozinho na mesma pista, até ele cruzar a linha de guarda. Os ressaltos nas barras e no L e o atrito entram sem contas à parte.
6. **Isso não é caro?** 3,7 a 4,8 ms por previsão, mas só uma por remate, porque entre choques o caminho não muda. Tivemos um erro que a repetia em todos os ticks, apanhado pela medição e agora coberto por um teste.
7. **A IA faz batota?** Só lê o `HockeyState`, o mesmo que o ecrã mostra. Mas lê números exatos e prevê na perfeição. Para a tornar mais humana, dava-se-lhe tempo de reação e erro na previsão; no hóquei não há níveis de dificuldade, porque a dificuldade, como matéria, está na petanca (ADR 0025).
8. **Porque é que a IA não roda o taco?** Porque o taco é redondo, e rodar um círculo não muda nada: o hóquei nem lê o `turn` (`simulation.md`). A IA só manda `Move`, como antes.
9. **E o "sprite pelo estado" e o "som na transição" do `design.md`?** O som na transição está na tabela `OUTPUTS` (#42, ADR 0056): a função λ de Mealy, com a chave (modo, evento). O sprite pelo estado não entra, porque a arte não é avaliada; o Moore fica no comportamento de cada modo (ADR 0019).
10. **A IA marcava autogolos. Porquê, e como o provaram?** Para se pôr atrás do disco, ia em linha reta para o ponto de alinhamento, mesmo com o disco pelo meio, e empurrava-o para a própria baliza. Primeiro escreveu-se um teste que falhava: o disco parado entre a linha de guarda e a baliza deu autogolo nos 6 casos, e 60 jogadas por lado contra um jogador ao acaso deram 6 e 7. Depois, a correção: se a reta passa pelo disco, o taco dá-lhe a volta. Os testes passam, e a ferramenta `tools/measure_own_goals.py` mede 374 autogolos antes e 0 depois, em 2400 jogadas com o disco parado atrás da linha de guarda.
11. **Porque não um estado novo para dar a volta?** Porque a FSM decide o que fazer e a volta é a maneira de atacar. Um estado novo pedia regras novas e margens para não entrar e sair dele a cada tick. A tabela continua com três estados.
12. **Porque se escolhe o poste uma vez por ataque?** Escolhido em todos os ticks, trocava quando os dois lados estavam quase iguais, e o taco ficava a tremer encostado ao disco. É a mesma ideia da previsão, que se faz uma vez por remate.
13. **E um disco mesmo junto à própria baliza?** Se o centro do disco estiver mais fundo do que o centro do taco chega, qualquer toque vem da frente e empurra-o para dentro. A IA não lhe toca e volta ao sítio. Com o disco parado e o caminho de volta a passar por ele, espera onde está, e o jogo serve o disco ao fim de 3 s. Com o disco a deslizar vai sempre para casa, porque um taco parado podia estar no caminho dele (`_retreat`).
14. **Porque é que o taco aponta ao ponto de toque, e não ao disco?** Porque, num choque de círculos, o disco sai na linha entre os centros. O que decide a direção é o sítio onde se tocam. Apontado através do centro do disco, um taco um pouco fora da reta tocava-lhe do lado errado: na primeira versão, do ponto de serviço, a IA escolhia o poste de baixo e o disco entrava junto ao de cima.
15. **Como é que a IA dá a volta junto a uma parede?** Antes de escolher o lado, verifica de 15 em 15° se o taco cabe ao longo da volta, entre as paredes de lado e a linha do meio. Vai pelo caminho curto se couber, senão pelo longo. A parede de trás não conta: encostado a ela, o taco continua atrás do disco.
16. **Porque é que a IA trocava de modo em todos os ticks depois de um remate?** Porque "disco a ir-se" e "disco na minha metade" valiam ao mesmo tempo, e Atacar e Recuperar tinham regra cada um para um deles. Agora os dois eventos excluem-se. Um disco a fugir só "se vai" depois de passar o taco; antes disso, a IA continua a Atacar e não espera por ele no caminho.
17. **Como é que a IA sabe se um remate vai bater num obstáculo?** Pergunta à física. O `shot_is_clear` dá ao disco uma velocidade que o leva pelos primeiros 100 da linha de tiro num só passo, e usa o tempo de impacto da deteção contínua (P6 pp.17–18) contra cada corpo fixo da pista. Se bater, escolhe o outro poste; se os dois estiverem tapados, não remata. Só contam os primeiros 100, porque um obstáculo longe devolve o disco como um remate, que a Defesa trata (issue #58).
18. **E se um remate já passou o taco?** O taco não o persegue por trás, porque o apanhava e o empurrava para dentro. Primeiro desvia-se para o lado, depois corre ao lado dele e passa-lhe à frente, e só aí defende. Com um remate que já passou o taco, os autogolos passaram de 157 para 14 em 2400 jogadas. A primeira versão também fugia de remates que ainda não tinham passado, e deixou entrar um que a IA antiga defendia; a medição das partidas apanhou-o, e ficou num teste (issue #58).
19. **Como provam que o som é Mealy e não Moore?** Recuperar → Defender acontece por dois eventos: «em casa» não toca nada, «remate» toca o alarme. O estado de chegada é o mesmo e a saída muda com a entrada, o que uma saída de Moore, g(estado), não consegue. As entradas em Atacar, sozinhas, também se faziam com Moore (um som ao entrar), por isso a prova está no alarme. O `MealyOutputTest` verifica os dois casos.
20. **O som da IA não pode virar um zumbido?** Toca só em transições, e a IA não troca de modo em todos os ticks (pergunta 16). Numa partida IA contra IA, as duas IAs tocam cerca de 14 ataques e 2 alarmes por minuto. O `qa` mediu, em 5 partidas de até 5 minutos, no máximo 3 sons da IA por segundo, e nunca dois a menos de 4 ticks um do outro.
21. **Porque é que o `next_mode` ainda existe, se o `poll` usa o `step`?** É o δ sozinho, a função de transição do slide, e os testes das transições usam-no. O `step` é a máquina inteira, δ e λ juntos. Ficou como a forma de ler o δ sem o som.
