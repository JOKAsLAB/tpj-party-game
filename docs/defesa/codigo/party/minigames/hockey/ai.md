# `party/minigames/hockey/ai.py`

**Em resumo:** este é o adversário controlado pelo computador no hóquei. Em cada momento está num de três "modos": a **defender** a baliza, a **atacar** o disco ou a **recuperar**, a voltar ao seu sítio. Muda de modo conforme o que vê no jogo (um remate a chegar, o disco na sua metade, o disco a ir-se embora). Para defender, imagina para onde o disco vai, correndo a física do jogo uns segundos para a frente, ressaltos incluídos. Joga com os mesmos comandos que o teclado.

## A ideia, sem código

Pensa num guarda-redes. Tem três maneiras de estar em campo:

| Modo | O que faz | Quando muda |
|---|---|---|
| Defender | fica na linha da baliza, onde o disco vai passar | se o disco ficar na sua metade sem perigo, vai atacá-lo |
| Atacar | põe-se atrás do disco e bate-lhe na direção da baliza adversária | se o disco se for embora, recupera; se vier um remate, defende |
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

from party.core.commands import AXIS_MAX, AXIS_MIN, Command, Move
from party.core.loop import TICK_RATE
from party.core.minigame import PLAYERS
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    PADDLE_RADIUS,
    PADDLE_REACH,
    PADDLE_START_INSET,
    PUCK_RADIUS,
    add_arena,
    new_puck,
)
from party.minigames.hockey.state import HockeyEvent, HockeyState, PuckState
from party.physics.body import Body
from party.physics.world import PhysicsWorld
```

- A IA não importa o pygame: é Python puro, e testa-se sem janela.
- `TICK_RATE` vem do game loop: a previsão anda ao mesmo passo que o jogo, para o disco previsto se mover como o verdadeiro.
- `add_arena` e `new_puck` vêm da simulação: a previsão usa exatamente a mesma pista e o mesmo disco da partida (`simulation.md`), sem copiar código.
- `PLAYERS` vem da base dos minijogos (`minigame.md`), porque o número de jogadores vale para os três.
- `Iterator` é o tipo de uma função que dá valores um a um com `yield` (os eventos, abaixo).

### Constantes

**Problema:** os limiares de cada decisão e as medidas da previsão dizem-se com nome, num só sítio para afinar.

```python
EASE_DISTANCE: float = 40.0  # world units; above PADDLE_SPEED * dt (6.7), or the paddle overshoots
ARRIVED_DISTANCE: float = 1.0  # world units; closer than this on an axis, the AI lets go of it
COMING_SPEED: float = 150.0  # world units per second towards the AI's goal: a shot to defend against
AWAY_SPEED: float = 100.0  # world units per second away from it: the puck has gone, back to the spot
HOME_RADIUS: float = 20.0  # world units from the guard spot that count as being home
STRIKE_THROUGH: float = 40.0  # how far past the puck an attack aims, so the paddle arrives at speed
LINE_UP_GAP: float = 10.0  # world units left between paddle and puck while lining up, so it does not touch
GET_BEHIND: float = PUCK_RADIUS + PADDLE_RADIUS + LINE_UP_GAP  # centre to centre, behind the puck
LOOK_AHEAD_SECONDS: float = 1.5  # how far ahead the AI runs the physics to see where a shot goes
LOOK_AHEAD_STEPS: int = round(LOOK_AHEAD_SECONDS * TICK_RATE)
STEP: float = 1 / TICK_RATE  # the match's own step, so the look ahead moves like the real puck
TRAJECTORY_EVENTS: HockeyEvent = (  # after any of these the puck goes another way: look again
    HockeyEvent.PUCK_HIT_PADDLE | HockeyEvent.PUCK_HIT_WALL | HockeyEvent.POWERUP_TAKEN
)
```

- `EASE_DISTANCE` e `ARRIVED_DISTANCE` são do controlador proporcional (`_stick`, no fim).
- `COMING_SPEED`: um disco a vir para a baliza a mais de 150 por segundo é um remate. `AWAY_SPEED`: a afastar-se a mais de 100, foi-se embora.
- `HOME_RADIUS`: a menos de 20 do sítio de guarda, o taco "está em casa".
- `STRIKE_THROUGH` e `GET_BEHIND` são do ataque: o ponto para onde o taco vai quando bate (40 para lá do disco, para chegar com velocidade) e quando se põe atrás dele. Este último conta de centro a centro: o raio do disco (12), mais o raio do taco (30), mais uma folga de 10 (`LINE_UP_GAP`), num total de 52. Sem a folga, o taco tocava no disco enquanto se alinhava e empurrava-o para o lado errado. Com o taco retangular, esta distância era o raio do disco mais a espessura do taco (12 + 16 = 28).
- A previsão vê 1,5 s para a frente: 90 passos de física.
- `TRAJECTORY_EVENTS`: um choque com um taco ou uma parede, ou um power-up apanhado, mudam o caminho do disco, e a previsão tem de se refazer.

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


def next_mode(mode: Mode, cues: Iterable[Cue]) -> Mode:
    """The transition function δ (P5 pp.7, 17): the first cue, in priority order, that has a rule
    for this mode picks the next one; with none, the mode stays. One decision per tick (P5 p.26)."""
    for cue in cues:
        target = TRANSITIONS.get((mode, cue))
        if target is not None:
            return target
    return mode
```

- É o **dicionário de transições** da P5 p.17 (`transitions = {("Idle", "move"): "Walk", ...}`), e é a **função de transição δ** do modelo formal (P5 p.7): de (estado, evento) para o próximo estado. Ler a tabela é ler o comportamento da IA inteiro.
- `next_mode` recebe os eventos que valem neste tick, por ordem de prioridade (P5 p.26: "uma decisão por tick", com uma política explícita quando há vários eventos ao mesmo tempo). Fica o primeiro que tem regra no estado atual. Sem nenhum, o estado mantém-se, como o `transitions.get((state, event), state)` do slide.
- **O laço (DEFEND, remate) → DEFEND** é uma regra que fica no mesmo estado. A P5 p.8 diz que uma tabela completa inclui laços destes. Aqui faz falta: sem ele, um remate não tinha regra a Defender, a escolha descia para o evento seguinte ("disco na minha metade") e a IA saía a atacar com um remate a chegar. **Foi um erro da primeira versão**, apanhado pelos testes da previsão.
- `.get` devolve `None` quando a chave não existe, em vez de dar erro.

### `LookAhead`: prever o disco correndo a física

**Problema:** para defender, a IA tem de saber onde o disco vai passar na sua linha, contando com os ressaltos nas paredes e nos obstáculos e com o atrito.

```python
class LookAhead:
    """The AI's look ahead (an NPC that predicts, P10): the puck alone in the arena, run forward
    with the match's own physics and step, until it crosses the guard line. Built once; each look
    ahead only puts the one puck where the snapshot says."""

    __slots__ = ("_world", "_puck")

    def __init__(self) -> None:
        self._world: PhysicsWorld = PhysicsWorld()
        self._puck: Body = new_puck(0.0, 0.0)
        self._world.add(self._puck)
        add_arena(self._world.add)
```

- É um **mundo da física à parte**, só da IA: um disco igual ao da partida, as mesmas paredes, com as bocas das balizas abertas, e os obstáculos. Cria-se uma vez; cada previsão só põe o disco onde o estado diz.
- O `add_arena` recebe a função que põe um corpo num mundo: aqui, o `add` do mundo da IA; na partida, o `_add_body` da base dos minijogos (`simulation.md`).
- Usa a física de verdade, e não contas de geometria: assim os ressaltos nas barras rodadas, o L, a restituição e o atrito entram sem código à parte. É o que o `design.md` pede: "prevê a trajetória do disco simulando a física para a frente".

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
    (ADR 0008), and gives the same commands as the keyboard. Each mode has its own aim, its Moore
    output (P5 p.14): Defend waits where the puck will cross the guard line, Attack drives through
    the puck towards the rival's goal, Recover goes back to the guard spot. The commands are Mealy
    outputs: they depend on the mode and on where the paddle is, and go out only when they change."""
```

```python
    def __init__(self, seat: int, look_ahead: LookAhead | None = None) -> None:
        if not 0 <= seat < PLAYERS:
            raise ValueError(f"seat must be in [0, {PLAYERS - 1}], got {seat}")
        guard_x = PADDLE_START_INSET if seat == 0 else ARENA_WIDTH - PADDLE_START_INSET
        self._seat: int = seat
        self._home: tuple[float, float] = (guard_x, ARENA_HEIGHT / 2)
        self._toward_goal: float = -1.0 if seat == 0 else 1.0  # the sign of x towards this seat's goal
        self._rival_goal: tuple[float, float] = (ARENA_WIDTH if seat == 0 else 0.0, ARENA_HEIGHT / 2)
        self._mode: Mode = Mode.DEFEND
        self._target: tuple[float, float] = self._home
        self._look_ahead: LookAhead = look_ahead or LookAhead()  # a test may pass one that counts
        self._crossing: float | None = None  # where the current shot crosses the guard line, if it does
        self._looked: bool = False  # whether _crossing already answers for this shot, even with None
        self._commands: list[Command] = []  # reused by every poll
        self._move_x: float = 0.0  # the stick last sent, which the intent still holds
        self._move_y: float = 0.0
```

- **O lado:** o sítio de guarda é onde o taco começa (`_home`). `_toward_goal` é o sinal do x na direção da sua baliza: o lugar 1 defende a direita (+1), o 0 a esquerda (−1). Com isto, o mesmo código serve os dois lados, e um jogo IA contra IA é `(HockeyAI(0), HockeyAI(1))`.
- `_rival_goal` é o centro da baliza do outro, para onde o ataque aponta.
- Começa a Defender, que é o estado inicial da FSM.
- `look_ahead` pode vir de fora, para um teste passar uma previsão que conta quantas vezes corre; por omissão, a IA cria a sua.
- `_crossing` e `_looked` guardam a previsão do remate atual. `_looked` diz se a previsão já foi feita para este remate, mesmo que a resposta tenha sido `None`, "não chega". **A primeira versão só guardava a altura**, e um `None` voltava a ser calculado em todos os ticks: enquanto o disco se arrastava para a baliza, a IA corria 90 passos de física por tick (4,8 ms). As partidas de teste passaram de 183 para 24 segundos com a correção, e um teste prova agora que a previsão corre uma vez por remate.
- `_move_x` e `_move_y` lembram o último stick enviado, para não repetir comandos.

```python
    @property
    def mode(self) -> Mode:
        return self._mode

    @property
    def target(self) -> tuple[float, float]:
        """Where the current mode wants the paddle: the Moore output of the last poll."""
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
        mode = next_mode(self._mode, self._cues(state))
        if mode is not self._mode or state.events & TRAJECTORY_EVENTS:
            self._looked = False
        self._mode = mode
        self._target = self._aim(state)
        paddle = state.paddles[self._seat]
        move_x = _stick(self._target[0] - paddle.x)
        move_y = _stick(self._target[1] - paddle.y)
        if move_x != self._move_x or move_y != self._move_y:
            self._move_x, self._move_y = move_x, move_y
            commands.append(Move(tick, move_x, move_y))
        return commands
```

- É o "um tick da simulação" da P5 p.23: primeiro o evento escolhe a transição, depois o estado resultante faz o seu trabalho.
- Se o modo mudou, ou se o disco bateu em algo ou apanhou um power-up neste tick, a previsão tem de se refazer.
- O alvo é a **saída de Moore** (P5 p.14): pertence ao modo. O comando é a **saída de Mealy**: depende do modo (pelo alvo) e da entrada (onde o taco está), e só sai quando muda, como o som da porta trancada da P5 p.15, que sai na transição e não enquanto se está num estado.
- O `Move` só sai quando o stick muda, porque a intenção do jogador guarda o último (ADR 0010).

### `_cues`: os eventos deste tick, por prioridade

**Problema:** transformar o estado do jogo nos eventos da FSM, e dizer qual é o mais importante.

```python
    def _cues(self, state: HockeyState) -> Iterator[Cue]:
        """The events that hold this tick, in priority order (P5 p.26): a shot at the goal first,
        then the puck going away, then the puck within reach, then being home."""
        puck, paddle = state.puck, state.paddles[self._seat]
        approach = puck.vx * self._toward_goal  # above 0 when the puck comes at this seat's goal
        in_my_half = (puck.x - ARENA_WIDTH / 2) * self._toward_goal > 0
        if approach > COMING_SPEED:
            yield Cue.PUCK_COMING
        if not in_my_half or approach < -AWAY_SPEED:
            yield Cue.PUCK_AWAY
        if in_my_half:
            yield Cue.PUCK_IN_REACH
        if math.hypot(paddle.x - self._home[0], paddle.y - self._home[1]) < HOME_RADIUS:
            yield Cue.AT_HOME
```

- É um **gerador**: cada `yield` entrega um evento, por ordem, e a função continua dali quando se pede o próximo. O `next_mode` para no primeiro que tiver regra, por isso os outros nem se chegam a calcular.
- `approach` é a velocidade do disco na direção da baliza da IA: positiva, vem para ela. Multiplicar pelo sinal da baliza serve os dois lados.
- `in_my_half`: o disco está do lado da IA da linha do meio.
- A ordem é a política de prioridade (P5 p.26): um remate primeiro (defender ganha a tudo), depois o disco a ir-se, depois o disco ao alcance, e por fim estar em casa.

### `_aim`: a saída de Moore

**Problema:** cada modo quer o taco num sítio diferente.

```python
    def _aim(self, state: HockeyState) -> tuple[float, float]:
        """The Moore output (P5 p.14): each mode's own aim, worked out from the snapshot."""
        match self._mode:
            case Mode.DEFEND:
                return self._home[0], self._guard_y(state.puck)
            case Mode.ATTACK:
                return self._strike_point(state)
            case Mode.RECOVER:
                return self._home
```

- Moore: a saída pertence ao estado. Defender aponta à linha de guarda, Atacar a um ponto junto ao disco, Recuperar a casa ([bases: match](../../../../bases.md#match-escolher-pelo-valor)).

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

**Problema:** para mandar o disco para a baliza adversária, o taco tem de lhe bater pelo lado certo.

```python
    def _strike_point(self, state: HockeyState) -> tuple[float, float]:
        """Line up behind the puck, as seen from the rival's goal, then drive through it, so the hit
        sends it towards that goal."""
        puck, paddle = state.puck, state.paddles[self._seat]
        dx, dy = puck.x - self._rival_goal[0], puck.y - self._rival_goal[1]
        length = math.hypot(dx, dy)  # never 0: a puck in this half is far from the rival's goal
        ux, uy = dx / length, dy / length  # from the rival's goal through the puck, towards this side
        behind = (paddle.x - puck.x) * ux + (paddle.y - puck.y) * uy > 0
        reach = -STRIKE_THROUGH if behind else GET_BEHIND
        return puck.x + ux * reach, puck.y + uy * reach
```

- Imagina uma reta da baliza adversária até ao disco, e a continuar para o lado da IA. Para mandar o disco para a baliza, o taco tem de lhe bater vindo de trás, ao longo dessa reta, como no bilhar se alinha o taco atrás da bola.
- `(ux, uy)` é a direção dessa reta, com comprimento 1. O produto escalar diz se o taco já está atrás do disco (do lado da IA).
- **Já atrás:** o alvo é um ponto 40 para lá do disco, do lado da baliza adversária. O taco atravessa o disco a toda a velocidade e bate-lhe.
- **Ainda à frente:** primeiro vai para um ponto atrás do disco. Se fosse direto, empurrava o disco para a sua própria baliza.

### `_stick`: quanto empurrar

**Problema:** transformar a distância ao alvo num stick entre −1 e 1, sem o taco passar do alvo nem tremer à volta dele.

```python
def _stick(distance: float) -> float:
    """How far to push the stick to cover `distance` on one axis, a proportional controller (not
    in the slides): all the way when far, less and less on the way in, so the paddle slows down
    and stops on its spot instead of shaking around it."""
    if abs(distance) < ARRIVED_DISTANCE:
        return 0.0
    return min(max(distance / EASE_DISTANCE, AXIS_MIN), AXIS_MAX)
```

- Um **controlador proporcional** (fora dos slides): a força da correção é proporcional ao erro, aqui a distância ao alvo. Longe, o resultado passa de 1 e fica cortado em 1, o stick todo. Perto, é uma fração, e o taco trava.
- A alternativa ingénua era o stick todo até chegar e depois zero. Com o taco a andar 6,7 unidades por tick, isso passava do alvo, voltava atrás e ficava a tremer.
- O sinal da distância dá o sentido.

## Números

- **Contra um jogador ao acaso**, 8 partidas de 3 minutos (script à parte, não guardado): o disco bateu na parede atrás do jogador **193** vezes (com a IA antiga, que só guardava a baliza, eram 22) e atrás da IA **8** (eram 9). A IA nova ataca muito mais e defende igual. Estes números são do taco retangular. Com o taco redondo, mediu-se só IA contra IA, 60 s com o disco lançado ao início (script à parte, não guardado): 70 ticks com toque num taco, contra 77 com o retângulo. A IA continua a chegar ao disco.
- **A previsão** custa 3,7 ms para um remate (~38 passos) e 4,8 ms no pior caso (90 passos), o melhor de 5 × 200 chamadas. Corre uma vez por remate, por isso é um pico ocasional, dentro dos 16,6 ms de um frame.
- **Sem previsão**, a IA nova custa ~5 a 9 µs por tick a mais do que a antiga, medido lado a lado com o `measure_tick`.
- **O controlador proporcional**, num teste com o taco e a física verdadeiros, a 200 unidades do alvo: 25 ticks com o stick todo, 20 a travar e o largar no tick 46 (0,77 s), a 0,87 unidades do alvo e sem passar dele.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Estado, evento, transição | P5 pp.2–3 | `Mode`, `Cue`, `TRANSITIONS` |
| Modelo formal: Q, Σ, δ, q₀ | P5 p.7 | `Mode`, `Cue`, `next_mode`, `DEFEND` |
| Tabela completa, laços no mesmo estado | P5 p.8 | (DEFEND, remate) → DEFEND |
| Moore e Mealy | P5 pp.14–15 | o alvo de cada modo (Moore); o comando, do modo e da posição do taco (Mealy) |
| Dicionário de transições | P5 p.17 | `TRANSITIONS` e `.get` |
| Um tick: o evento escolhe, o estado atualiza | P5 p.23 | `poll` |
| Prioridade dos eventos, uma decisão por tick | P5 p.26 | `_cues`, `next_mode` |
| NPC adversário que reage ao jogador | P10 pp.4–5 | `HockeyAI` |
| Command: a IA dá os mesmos comandos que o teclado | P4 pp.3–4 | `poll` devolve `Move` |

Fora dos slides: o controlador proporcional, a previsão correndo a física (o `design.md` pede-a, os slides não a descrevem), os geradores (`yield`).

## O que dizer na defesa

- "A IA do hóquei é uma FSM (P5) com três estados, Defender, Atacar e Recuperar, e a função de transição é uma tabela (estado, evento) → próximo estado, como o dicionário da P5 p.17. Os eventos leem-se do estado do jogo por prioridade, uma decisão por tick."
- "Moore e Mealy (P5 p.14): o alvo do taco pertence ao estado, é Moore; o comando que a IA manda depende do estado e de onde o taco está, é Mealy."
- "Para defender, a IA prevê onde o disco vai cruzar a sua linha correndo a física do próprio jogo para a frente, com ressaltos e atrito, uma vez por remate. Contra um jogador ao acaso, o disco bate atrás do jogador 193 vezes contra 8 atrás da IA."

## Perguntas que o docente pode fazer

1. **Quais são os estados e os eventos da FSM?** Estados: Defender, Atacar, Recuperar. Eventos: remate à baliza, disco a ir-se embora, disco na minha metade, em casa.
2. **E se acontecerem dois eventos ao mesmo tempo?** Há uma prioridade (P5 p.26): o remate ganha a tudo. Usa-se o primeiro evento, por prioridade, que tem regra no estado atual.
3. **Porquê o laço (Defender, remate) → Defender?** Para o remate ganhar ao "disco na minha metade". Sem ele, a escolha descia para o evento seguinte e a IA atacava com um remate a chegar. A P5 p.8 diz que uma tabela completa tem laços destes.
4. **Onde está Moore e onde está Mealy?** Moore: o alvo de cada modo, que só depende do modo (e do que esse modo lê do jogo). Mealy: o comando, que depende do modo e da entrada (a posição do taco) e só sai quando muda.
5. **Como prevê o disco?** Corre a física do jogo num mundo à parte, com o disco sozinho na mesma pista, até ele cruzar a linha de guarda. Os ressaltos nas barras e no L e o atrito entram sem contas à parte.
6. **Isso não é caro?** 3,7 a 4,8 ms por previsão, mas só uma por remate, porque entre choques o caminho não muda. Tivemos um erro que a repetia em todos os ticks, apanhado pela medição e agora coberto por um teste.
7. **A IA faz batota?** Só lê o `HockeyState`, o mesmo que o ecrã mostra. Mas lê números exatos e prevê na perfeição; um nível mais fácil teria tempo de reação e erro na previsão.
8. **Porque é que a IA não roda o taco?** Porque o taco é redondo, e rodar um círculo não muda nada: o hóquei nem lê o `turn` (`simulation.md`). A IA só manda `Move`, como antes.
9. **E o "sprite pelo estado" e o "som na transição" do `design.md`?** Esperam pela arte e pelo som, no M4. A distinção Moore/Mealy já está no código, no alvo e no comando (ADR 0019).
