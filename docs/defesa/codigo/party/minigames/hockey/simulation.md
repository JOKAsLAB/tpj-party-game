# `party/minigames/hockey/simulation.py`

**Em resumo:** este ficheiro é o hóquei propriamente dito. Monta a pista (o disco, os dois tacos, as quatro paredes e a peça em L) e, em cada tick, faz os tacos obedecer aos jogadores, deixa a física mover tudo e anota se o disco bateu num taco ou numa parede. Os golos e o marcador ainda não existem: são a tarefa das regras do hóquei.

As regras do hóquei por cima da física: é o que o game loop corre em cada tick. Os tacos andam e rodam conforme as intenções e não saem da sua metade; o disco desliza no gelo e ressalta nos tacos, nas paredes e no L (narrow phase e SAT, ADR 0013; peça em L, ADR 0014). Um disco muito rápido não atravessa nada, graças à deteção contínua da física (ADR 0015). Os golos e o marcador entram nas tarefas seguintes. Quando entrar o `Minigame` com Subclass Sandbox, esta classe passa a ser uma subclasse dele.

## O código, bloco a bloco

### Importações e constantes

```python
ARENA_WIDTH: float = 800.0  # world units; the left half is the first player's, the right the second's
ARENA_HEIGHT: float = 600.0
PUCK_RADIUS: float = 12.0
PADDLE_LENGTH: float = 80.0
PADDLE_THICKNESS: float = 16.0
PADDLE_REACH: float = math.hypot(PADDLE_LENGTH / 2, PADDLE_THICKNESS / 2)  # farthest corner, at any angle
PADDLE_SPEED: float = 400.0  # world units per second at full stick
PADDLE_TURN_SPEED: float = math.pi  # radians per second at full turn: half a turn
PADDLE_START_INSET: float = 100.0  # distance from each paddle's back wall at the start
PLAYERS: int = 2
PUCK_MASS: float = 1.0
PADDLE_MASS: float = 10.0  # much heavier than the puck: the puck bounces off it as off a moving wall
PUCK_RESTITUTION: float = 0.9  # a hit keeps 90% of the closing speed; walls and paddles keep it all
PUCK_FRICTION: float = 20.0  # world units per second per second: ice, so a hard hit slides for long
WALL_THICKNESS: float = 100.0  # far more than the puck moves in a tick, so it cannot pass through
L_THICKNESS: float = 20.0  # the L piece: an upright bar with a foot to the right, at the bottom
L_HEIGHT: float = 120.0
L_WIDTH: float = 80.0
L_X: float = ARENA_WIDTH / 2 - L_WIDTH / 2  # top left corner, astride the centre line
L_Y: float = 60.0  # well above the puck's start, so a serve does not hit it
L_OUTLINE: tuple[Point, ...] = (  # body coordinates, from the top left corner
    (0.0, 0.0), (L_THICKNESS, 0.0), (L_THICKNESS, L_HEIGHT - L_THICKNESS),
    (L_WIDTH, L_HEIGHT - L_THICKNESS), (L_WIDTH, L_HEIGHT), (0.0, L_HEIGHT),
)
```

- Sem números mágicos (regra do `CLAUDE.md`): todas as medidas e velocidades têm nome e estão no topo, num só sítio para afinar. As velocidades estão aqui e não nos comandos, como decidiu o ADR 0008: o comando diz "tudo para a direita" (eixo 1) e o minijogo decide quanto isso vale.
- As unidades são do mundo, não píxeis. Por agora, uma unidade é um píxel (ver `app.md`), mas a física não sabe disso.
- A arena divide-se ao meio: a metade esquerda é do primeiro jogador e a direita do segundo, como no hóquei de mesa.
- `PADDLE_REACH` é a distância do centro do taco a um canto: metade da diagonal do retângulo, pelo teorema de Pitágoras (`math.hypot`). Seja qual for o ângulo, nenhum ponto do taco fica mais longe do centro do que isto. É a margem que o taco guarda das bordas.
- `PADDLE_TURN_SPEED` é π radianos por segundo: com o eixo de rodar no máximo, o taco dá meia volta num segundo.
- **Massas.** O taco pesa 10 vezes o disco. No impulso (`world.md`), o mais leve muda mais de velocidade, por isso o disco ressalta no taco quase como numa parede que se mexe, e o taco quase não se desvia. Um taco a 400 manda o disco a (1 + 0,9) × 400 × 10/11 = 690,9 por segundo (medido).
- **Restituição** 0,9: cada choque do disco guarda 90% da velocidade de aproximação. As paredes e os tacos ficam com o valor por omissão, 1, e num choque vale a menor das duas (ADR 0012), por isso manda a do disco.
- **Atrito** 20: o disco perde 20 de velocidade por segundo. A 690, desliza mais de meio minuto antes de parar: é gelo.
- **Paredes com 100 de espessura**: o disco anda no máximo 11,5 por tick, por isso não há tick em que salte uma parede. Para coisas finas, como as barras que vêm com os obstáculos em JSON, há a deteção contínua da física (P6 pp.17–18, `world.md`), que para o disco no instante do choque.
- **A peça em L**: uma barra em pé, com 20 de largura e 120 de altura, e um pé de 80 para a direita, em baixo. Fica a meio da pista, por cima da linha do meio (`L_X` é o canto de cima à esquerda) e bem acima do disco (`L_Y` = 60; o disco começa em y = 300). O contorno (`L_OUTLINE`) está em coordenadas do corpo, a partir do canto de cima à esquerda, com o y para baixo, como no ecrã. Por agora está em constantes; a tarefa dos obstáculos em JSON (Type Object, P4) passa-o para dados.

### `_rectangle` e `PADDLE_SHAPE`: a forma do taco

**Problema:** o taco e as paredes são retângulos, e escrever os quatro cantos à mão em cada sítio repetia código.

```python
def _rectangle(width: float, height: float) -> Polygon:
    """A rectangle centred on its body."""
    half_width, half_height = width / 2, height / 2
    return Polygon((
        (-half_width, -half_height), (half_width, -half_height),
        (half_width, half_height), (-half_width, half_height),
    ))


PADDLE_SHAPE: Polygon = _rectangle(PADDLE_THICKNESS, PADDLE_LENGTH)  # standing up; shared by both
```

- `_rectangle` faz um retângulo com o centro no centro do corpo. Os pontos estão em coordenadas do corpo: a rotação e a posição aplicam-se depois.
- O taco é um retângulo em pé (16 de largura, 80 de altura).
- O `Polygon` valida que a forma é convexa (ver `body.md`), porque o SAT só funciona com formas convexas (P6 pp.10, 13).
- Há uma só forma, partilhada pelos dois tacos e pelo desenho. Como o `Polygon` é imutável, partilhá-la é seguro. É a ideia do Flyweight (P4 pp.8–11): o que é igual em vários objetos guarda-se uma vez. O Flyweight "a sério" do projeto é a grelha da Pinta (M3); aqui é só uma forma partilhada.

### `_walls`: as paredes

**Problema:** o disco tem de ressaltar nas bordas da pista, também nos cantos, com a mesma física dos tacos; e o modo de debug tem de as poder desenhar.

```python
StaticPiece = tuple[Polygon | Compound, float, float]  # a shape that never moves, and where its body sits


def _walls() -> tuple[StaticPiece, ...]:
    """Four static rectangles just outside the arena, overlapping at the corners. For now they
    close the arena all round; the goals come with the hockey rules."""
    half = WALL_THICKNESS / 2
    across = _rectangle(ARENA_WIDTH + 2 * WALL_THICKNESS, WALL_THICKNESS)
    along = _rectangle(WALL_THICKNESS, ARENA_HEIGHT + 2 * WALL_THICKNESS)
    return (
        (across, ARENA_WIDTH / 2, -half),
        (across, ARENA_WIDTH / 2, ARENA_HEIGHT + half),
        (along, -half, ARENA_HEIGHT / 2),
        (along, ARENA_WIDTH + half, ARENA_HEIGHT / 2),
    )
```

- Uma **peça fixa** (`StaticPiece`) é uma forma e o sítio onde fica o seu corpo. A função devolve as peças, e não corpos: os corpos fazem-se em cada partida (abaixo), e o modo de debug lê as mesmas peças para as desenhar (`debug.md`).

- Quatro retângulos estáticos, colados por fora às bordas da pista: em cima, em baixo, à esquerda e à direita. A face de dentro de cada um coincide com a borda (o centro está a meia espessura para fora).
- São mais compridos do que a pista e sobrepõem-se nos cantos, para não haver frestas. Duas paredes sobrepostas não chocam, porque são estáticas (`world.md`).
- Os corpos são estáticos (`is_static=True`): não se mexem e têm massa inversa 0. O disco ressalta nelas com o mesmo impulso com que ressalta nos tacos, sem código à parte.
- Duas formas partilhadas (`across` para cima e baixo, `along` para os lados), como a do taco.
- Por agora a pista está fechada. As balizas serão aberturas nas paredes da esquerda e da direita, na tarefa das regras do hóquei.
- A alternativa era prender o disco à pista com um `min(max(...))`, como o `confine` do taco. Ficou de lado porque o disco não teria um choque a sério (sem normal, sem restituição, sem evento) e os cantos ficavam mal tratados (ADR 0013).

### `L_SHAPE` e `STATIC_PIECES`: a forma do L e todas as peças fixas

**Problema:** o L é côncavo, e a física só testa choques com formas convexas; a forma tem de se calcular uma vez, não em cada partida nem em cada tick. E a física e o modo de debug têm de ver as mesmas peças fixas.

```python
L_SHAPE: Compound = make_compound(L_OUTLINE)  # worked out once, when the module loads
STATIC_PIECES: tuple[StaticPiece, ...] = (*_walls(), (L_SHAPE, L_X, L_Y))  # for the physics and the debug view
```

- O `make_compound` (`concave.md`) calcula o hull do L pelo quickhull (P6 p.11) e corta-o em dois retângulos (decomposição convexa, P6 p.12), e junta tudo num `Compound` (`body.md`).
- Corre quando o módulo é carregado, uma vez por execução do jogo. O `Compound` é imutável, por isso pode ser partilhado por todas as partidas.
- Ao nível do módulo fica só a forma, e não o corpo. Um `Body` é mutável: um corpo partilhado seria estado global, como um Singleton, que a regra do `CLAUDE.md` proíbe. O corpo cria-se em cada partida, no `HockeySimulation` (abaixo).
- `STATIC_PIECES` junta as quatro paredes e o L numa só lista, pública. A simulação faz um corpo por peça; o modo de debug desenha-as (`debug.md`). Assim não há duas listas que se possam desencontrar.

### `Paddle`: o Update Method ao nível dos objetos

```python
class Paddle:
    """Update Method (P4 pp.25-26): every tick the simulation calls `update` on each paddle, which
    turns its player's intent into motion; the physics then moves the body."""

    __slots__ = ("body", "_min_x", "_max_x", "_min_y", "_max_y")

    def __init__(self, x: float, min_x: float, max_x: float) -> None:
        self.body: Body = Body(PADDLE_SHAPE, x, ARENA_HEIGHT / 2, mass=PADDLE_MASS)
        self._min_x: float = min_x + PADDLE_REACH
        self._max_x: float = max_x - PADDLE_REACH
        self._min_y: float = PADDLE_REACH
        self._max_y: float = ARENA_HEIGHT - PADDLE_REACH
```

- Cada taco tem um corpo da física e os limites onde o seu centro pode estar. Quem o cria diz em que metade está (`min_x`, `max_x`). Os limites já descontam a margem `PADDLE_REACH`, por isso não se recalculam a cada tick.
- O taco tem um corpo, não é um corpo: composição, não herança. A física continua a mexer em `Body`s e não sabe o que é um taco.
- O corpo do taco não é estático: tem massa (`PADDLE_MASS`) e velocidade, porque o impulso do choque precisa da velocidade do taco para saber com que força bate no disco. Um choque desvia-o um pouco, mas o `update` do tick seguinte volta a pôr a velocidade que o jogador pede.

### `update`: da intenção ao movimento

```python
    def update(self, intent: PlayerIntent, dt: float) -> None:
        body = self.body
        stick = math.hypot(intent.move_x, intent.move_y)
        speed = PADDLE_SPEED / stick if stick > 1.0 else PADDLE_SPEED  # a diagonal is no faster
        body.vx = intent.move_x * speed
        body.vy = intent.move_y * speed
        body.angle = math.remainder(body.angle + intent.turn * PADDLE_TURN_SPEED * dt, math.tau)
```

- É o Update Method da P4 p.25: cada objeto simula um tick do seu comportamento. O taco lê a intenção do seu jogador e muda a velocidade do corpo. Quem muda a posição é a física, no `PhysicsWorld.step`, que corre a seguir.
- A velocidade é o eixo vezes a velocidade máxima: com o eixo a 0,5, o taco anda a metade.
- **A diagonal.** Cada eixo vai de -1 a 1, por isso `Move(1, 1)` é um vetor de comprimento √2: sem correção, o taco andava 41% mais depressa na diagonal (566 em vez de 400 unidades por segundo). É o erro clássico do movimento com WASD. Quando o comprimento do vetor (`hypot`) passa de 1, divide-se a velocidade por ele, e a diagonal fica a 400. Abaixo de 1 não se mexe, para um stick analógico a meio continuar a dar meia velocidade. Primeiro escreveu-se o teste que falhava (141 em vez de 100 unidades num quarto de segundo), depois a correção.
- O `Move` aceita os dois eixos em [-1, 1] e deixa ao minijogo decidir a velocidade, por isso a correção é do `Paddle`, não do comando.
- O `Body` não tem velocidade angular, por isso o ângulo muda aqui: ângulo += rodar × velocidade de rotação × dt. É o mesmo Euler que a física usa para a posição.
- O `math.remainder(…, tau)` mantém o ângulo em [-π, π]. Sem isso, um jogador a rodar sempre para o mesmo lado fazia o ângulo crescer sem fim, e o `float32` em que o ângulo viaja pela rede (ADR 0008) perdia precisão com números grandes.
- O `body = self.body` guarda o atributo numa variável local: em Python, ler uma variável local é mais barato do que ler um atributo, e o `update` corre 120 vezes por segundo (2 tacos × 60). O ganho é pequeno, e não foi medido à parte.

### `confine`: a regra da metade

```python
    def confine(self) -> None:
        """Keep the paddle in its own half, whatever its angle; against an edge it stops."""
        body = self.body
        x = min(max(body.x, self._min_x), self._max_x)
        y = min(max(body.y, self._min_y), self._max_y)
        if x != body.x:
            body.x, body.vx = x, 0.0
        if y != body.y:
            body.y, body.vy = y, 0.0
```

- Corre depois da física: se o passo levou o taco para lá do limite, volta ao limite. O `min(max(…))` prende um valor a um intervalo ("clamp").
- Encostado a uma borda, o taco fica com velocidade 0 nesse eixo. Isto conta para a física dos choques: um taco encostado à parede não pode "empurrar" o disco com uma velocidade que não tem.
- Porque prender depois do passo e não limitar a velocidade antes? Porque prender a posição é exato: o taco fica no limite, sem erro de arredondamento. Limitar a velocidade para "chegar mesmo ao limite" deixava o taco 0,0000001 para lá dele.
- É uma regra do jogo, não uma colisão: a linha do meio não é uma parede física, e o disco atravessa-a. As paredes da pista também não seguram o taco: o `PADDLE_REACH` mantém-no longe delas.

### `snapshot`

```python
    def snapshot(self) -> PaddleState:
        body = self.body
        return PaddleState(body.x, body.y, body.angle)
```

- A fotografia imutável do taco, para o `State` do tick (ADR 0008). Cria um objeto por taco por tick; o custo está medido em `loop.md`.

### `HockeySimulation`: montar a arena

```python
class HockeySimulation:
    """The hockey minigame as the game loop sees it (`Simulation[HockeyState]`). The paddles move,
    and the puck slides and bounces off them, the walls and the L; goals and score come with the
    hockey rules."""

    __slots__ = ("_world", "_puck", "_paddles", "_score")

    def __init__(self) -> None:
        half = ARENA_WIDTH / 2
        self._world: PhysicsWorld = PhysicsWorld()
        self._puck: Body = Body(
            Circle(PUCK_RADIUS), half, ARENA_HEIGHT / 2,
            mass=PUCK_MASS, restitution=PUCK_RESTITUTION, friction=PUCK_FRICTION,
        )
        self._paddles: tuple[Paddle, Paddle] = (
            Paddle(PADDLE_START_INSET, 0.0, half),
            Paddle(ARENA_WIDTH - PADDLE_START_INSET, half, ARENA_WIDTH),
        )
        self._score: tuple[int, int] = (0, 0)
        self._world.add(self._puck)
        for paddle in self._paddles:
            self._world.add(paddle.body)
        for shape, x, y in STATIC_PIECES:
            self._world.add(Body(shape, x, y, is_static=True))
```

- Cumpre o contrato `Simulation[HockeyState]` do `loop.py` sem herdar dele: tem `initial_state` e `update` com os tipos certos, e o pyright confirma-o quando os testes o passam ao `GameLoop`.
- O disco começa parado ao centro, com a sua massa, restituição e atrito. O primeiro taco começa a 100 da parede esquerda, na metade esquerda; o segundo a 100 da direita, na metade direita.
- As paredes e o L entram no mundo como qualquer outro corpo, um corpo estático por peça fixa. A simulação não os guarda: só a física precisa deles. O L é estático, como as paredes, e o disco ressalta nele com o mesmo impulso.
- O marcador é um tuplo: imutável, e o mesmo objeto vai para todos os estados até alguém marcar.
- Com o taco direito, o disco ao centro só se alcança com o taco rodado na horizontal: em pé, a margem da metade (`PADDLE_REACH`) deixa-o a 21 do disco. O saque, quando entrar, resolve isto.

### `update`: um tick do hóquei

```python
    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> HockeyState:
        if len(intents) != PLAYERS:
            raise ValueError(f"hockey takes {PLAYERS} intents, got {len(intents)}")
        for paddle, intent in zip(self._paddles, intents):
            paddle.update(intent, dt)
        events = self._puck_hits(self._world.step(dt))
        for paddle in self._paddles:
            paddle.confine()
        return self._snapshot(tick, events)
```

- A ordem de um tick: (1) cada taco transforma a intenção em velocidade (Update Method); (2) a física move tudo com o `dt` fixo e resolve os choques; (3) lê-se o que o disco tocou; (4) aplica-se a regra da metade; (5) tira-se a fotografia.
- O hóquei é para dois. Com outro número de intenções, o `zip` cortava em silêncio a mais curta e um taco ficava sem jogador; por isso é erro, e diz-se.

### `_puck_hits`: o que o disco tocou

**Problema:** o som e, mais tarde, a IA precisam de saber se o disco bateu num taco ou numa parede neste tick; a física só dá uma lista de pares de corpos.

```python
    def _puck_hits(self, contacts: Sequence[Contact]) -> HockeyEvent:
        """What the puck hit this tick, from the physics contacts: the static bodies are the walls
        and the L, which count as walls, and the only other moving bodies are paddles."""
        events = HockeyEvent(0)
        puck = self._puck
        for contact in contacts:
            if contact.a is puck or contact.b is puck:
                other = contact.b if contact.a is puck else contact.a
                events |= HockeyEvent.PUCK_HIT_WALL if other.is_static else HockeyEvent.PUCK_HIT_PADDLE
        return events
```

- Percorre os contactos do passo (`world.md`). Os que não envolvem o disco (um taco rodado a roçar uma parede) ignoram-se.
- O `is` compara a identidade: é mesmo este corpo, e não outro com os mesmos valores (`body.md`, `eq=False`).
- Na pista só há três tipos de corpo: o disco, os tacos (que se mexem) e os corpos estáticos (as paredes e o L). Por isso o outro corpo de um contacto com o disco é uma parede se for estático, e um taco se não for. Bater no L conta como bater numa parede: o som é o mesmo.
- Os eventos são bits (`HockeyEvent` é um `IntFlag`, `state.md`): o `|=` liga o bit sem apagar os outros, e dois choques no mesmo tick dão um só som de cada tipo ([bases: Enum, IntEnum e IntFlag](../../../../bases.md#enum-intenum-e-intflag)). É o evento que sai na transição, a ideia de Mealy (P5), que o som e a rede vão usar.
- O `GOAL` continua por ligar: chega com as balizas.

### `initial_state` e `_snapshot`

```python
    def initial_state(self) -> HockeyState:
        return self._snapshot(0, HockeyEvent(0))

    def _snapshot(self, tick: int, events: HockeyEvent) -> HockeyState:
        puck = self._puck
        left, right = self._paddles
        return HockeyState(
            tick,
            events,
            PuckState(puck.x, puck.y, puck.vx, puck.vy),
            (left.snapshot(), right.snapshot()),
            self._score,
        )
```

- O `_snapshot` copia os corpos vivos para um `HockeyState` imutável. É o "buffer da frente" do Double Buffer: o mundo da física é o de trás, que muda durante o tick.
- Limitação conhecida: o `initial_state` fotografa o mundo no momento em que é chamado. O loop só o chama uma vez, antes do primeiro tick, como diz o contrato; chamado mais tarde, daria tick 0 com as posições de agora. A reorganização em `Minigame` (Subclass Sandbox) trata disto.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Update Method | P4 pp.25–26 | `Paddle.update`, chamado pelo `HockeySimulation.update` em cada tick |
| Double Buffer | P4 p.23 | o mundo muda durante o tick; o `_snapshot` é a cópia imutável que se lê |
| Game Loop (o passo fixo é fora dos slides, ver `loop.md`) | P4 p.24 | `update(tick, intents, dt)` com o `dt` do loop |
| Primeira lei de Newton | P6 p.2 | velocidade constante entre comandos; a física move |
| Formas convexas para o SAT | P6 pp.10, 13 | `PADDLE_SHAPE` e as paredes são `Polygon` convexos |
| Narrow phase e SAT (em `collision.md`) | P6 pp.9, 13–15 | o disco ressalta nos tacos e nas paredes |
| Convex hull e decomposição (em `concave.md`) | P6 pp.11–12 | `L_SHAPE`, o L como hull e dois retângulos |
| 2.ª lei de Newton, massas | P6 p.2 | `PADDLE_MASS` 10 vezes `PUCK_MASS` |
| Mealy: o evento sai na transição | P5 | `_puck_hits` liga os bits do choque |
| Flyweight (a ideia) | P4 pp.8–11 | uma só `PADDLE_SHAPE` para os dois tacos e o desenho |

Fora dos slides: o clamp, o `math.remainder`, a margem pela metade da diagonal, Euler para o ângulo, a restituição e o atrito do disco (ADR 0012).

## O que dizer na defesa

- "O hóquei monta os corpos e deixa a física trabalhar: os tacos mudam a velocidade (Update Method), a física move e resolve os choques, e o hóquei só lê os contactos para os eventos."
- "As paredes são retângulos estáticos, com massa inversa 0, por isso o disco ressalta nelas com o mesmo impulso dos tacos. O taco pesa 10 vezes o disco, e o disco sai a 691 por segundo de um taco a 400."
- "Os choques viram bits de evento no estado do tick, para o som e a rede; é a saída na transição, de Mealy."

## Perguntas que o docente pode fazer

1. **Onde está o Update Method?** Em dois níveis: o loop chama o `update` do minijogo uma vez por tick, e o minijogo chama o `update` de cada taco. Nenhum dos dois sabe o que o outro faz por dentro.
2. **Porque é que o taco muda a velocidade e não a posição?** Para a física ser a única a mover corpos, e porque o impulso precisa da velocidade do taco para saber com que força bate no disco.
3. **Como é que o taco não sai da metade, se roda?** O centro guarda uma margem igual à distância do centro ao canto, a maior que um ponto do retângulo pode ter em qualquer ângulo.
4. **Porque é que o ângulo fica em [-π, π]?** Para não crescer sem fim. Pela rede o ângulo vai em `float32`, que perde precisão em números grandes.
5. **Porque é que o taco encostado à borda fica com velocidade 0?** Porque não se está a mexer. Com a velocidade do comando, um taco parado contra a parede daria ao disco um impulso que não existe.
6. **Isto já é o hóquei?** Quase: o disco já ressalta nos tacos e nas paredes. Faltam as balizas, os golos, o marcador e a IA com FSM, que são tarefas seguintes do M1.
7. **Porque é que as paredes têm 100 de espessura?** Para o disco nunca saltar uma parede de um tick para o outro, mesmo sem deteção contínua. Para coisas finas, como as barras, a deteção contínua da física para o disco no instante do choque.
8. **Como sabe o hóquei se o disco bateu num taco ou numa parede?** Pelos contactos que a física devolve: se o outro corpo é estático, é uma parede (ou o L); senão, é um taco.
9. **Porque é que a forma do L está ao nível do módulo e o corpo não?** A forma é imutável e calcula-se uma vez. O corpo é mutável, e partilhá-lo entre partidas seria estado global; cria-se em cada partida.
