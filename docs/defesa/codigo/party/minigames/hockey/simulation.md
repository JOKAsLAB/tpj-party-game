# `party/minigames/hockey/simulation.py`

As regras do hóquei por cima da física: é o que o game loop corre em cada tick. Por agora é a versão mínima que o loop precisava para correr: os tacos andam e rodam conforme as intenções e não saem da sua metade, e o disco espera ao centro. Os choques (narrow phase, SAT, deteção contínua), os golos e o marcador entram nas tarefas da física e do hóquei. Quando entrar o `Minigame` com Subclass Sandbox, esta classe passa a ser uma subclasse dele.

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
```

- Sem números mágicos (regra do `CLAUDE.md`): todas as medidas e velocidades têm nome e estão no topo, num só sítio para afinar. As velocidades estão aqui e não nos comandos, como decidiu o ADR 0008: o comando diz "tudo para a direita" (eixo 1) e o minijogo decide quanto isso vale.
- As unidades são do mundo, não píxeis. Por agora, uma unidade é um píxel (ver `app.md`), mas a física não sabe disso.
- A arena divide-se ao meio: a metade esquerda é do primeiro jogador e a direita do segundo, como no hóquei de mesa.
- `PADDLE_REACH` é a distância do centro do taco a um canto: metade da diagonal do retângulo, pelo teorema de Pitágoras (`math.hypot`). Seja qual for o ângulo, nenhum ponto do taco fica mais longe do centro do que isto. É a margem que o taco guarda das bordas.
- `PADDLE_TURN_SPEED` é π radianos por segundo: com o eixo de rodar no máximo, o taco dá meia volta num segundo.

### `PADDLE_SHAPE`: a forma do taco

```python
_HALF_THICKNESS: float = PADDLE_THICKNESS / 2
_HALF_LENGTH: float = PADDLE_LENGTH / 2
PADDLE_SHAPE: Polygon = Polygon((  # a rectangle standing up, centred on the body; shared by both
    (-_HALF_THICKNESS, -_HALF_LENGTH), (_HALF_THICKNESS, -_HALF_LENGTH),
    (_HALF_THICKNESS, _HALF_LENGTH), (-_HALF_THICKNESS, _HALF_LENGTH),
))
```

- O taco é um retângulo em pé (16 de largura, 80 de altura), com o centro no centro do corpo. Os pontos estão em coordenadas do corpo: a rotação e a posição aplicam-se depois.
- O `Polygon` valida que a forma é convexa (ver `body.md`), porque o SAT só funciona com formas convexas (P6 pp.10, 13).
- Há uma só forma, partilhada pelos dois tacos e pelo desenho. Como o `Polygon` é imutável, partilhá-la é seguro. É a ideia do Flyweight (P4 pp.8–11): o que é igual em vários objetos guarda-se uma vez. O Flyweight "a sério" do projeto é a grelha da Pinta (M3); aqui é só uma forma partilhada.

### `Paddle`: o Update Method ao nível dos objetos

```python
class Paddle:
    """Update Method (P4 pp.25-26): every tick the simulation calls `update` on each paddle, which
    turns its player's intent into motion; the physics then moves the body."""

    __slots__ = ("body", "_min_x", "_max_x", "_min_y", "_max_y")

    def __init__(self, x: float, min_x: float, max_x: float) -> None:
        self.body: Body = Body(PADDLE_SHAPE, x, ARENA_HEIGHT / 2)
        self._min_x: float = min_x + PADDLE_REACH
        self._max_x: float = max_x - PADDLE_REACH
        self._min_y: float = PADDLE_REACH
        self._max_y: float = ARENA_HEIGHT - PADDLE_REACH
```

- Cada taco tem um corpo da física e os limites onde o seu centro pode estar. Quem o cria diz em que metade está (`min_x`, `max_x`). Os limites já descontam a margem `PADDLE_REACH`, por isso não se recalculam a cada tick.
- O taco tem um corpo, não é um corpo: composição, não herança. A física continua a mexer em `Body`s e não sabe o que é um taco.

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
- Encostado a uma borda, o taco fica com velocidade 0 nesse eixo. Isto conta para a física dos choques: quando houver impulsos, um taco encostado à parede não pode "empurrar" o disco com uma velocidade que não tem.
- Porque prender depois do passo e não limitar a velocidade antes? Porque prender a posição é exato: o taco fica no limite, sem erro de arredondamento. Limitar a velocidade para "chegar mesmo ao limite" deixava o taco 0,0000001 para lá dele.
- É uma regra do jogo, não uma colisão: a linha do meio não é uma parede física, e o disco atravessa-a.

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
    """The hockey minigame as the game loop sees it (`Simulation[HockeyState]`). For now the
    paddles move and the puck waits in the centre; collisions come with the physics task."""

    __slots__ = ("_world", "_puck", "_paddles", "_score")

    def __init__(self) -> None:
        half = ARENA_WIDTH / 2
        self._world: PhysicsWorld = PhysicsWorld()
        self._puck: Body = Body(Circle(PUCK_RADIUS), half, ARENA_HEIGHT / 2)
        self._paddles: tuple[Paddle, Paddle] = (
            Paddle(PADDLE_START_INSET, 0.0, half),
            Paddle(ARENA_WIDTH - PADDLE_START_INSET, half, ARENA_WIDTH),
        )
        self._score: tuple[int, int] = (0, 0)
        self._world.add(self._puck)
        for paddle in self._paddles:
            self._world.add(paddle.body)
```

- Cumpre o contrato `Simulation[HockeyState]` do `loop.py` sem herdar dele: tem `initial_state` e `update` com os tipos certos, e o pyright confirma-o quando os testes o passam ao `GameLoop`.
- O disco começa ao centro. O primeiro taco começa a 100 da parede esquerda, na metade esquerda; o segundo a 100 da direita, na metade direita.
- O marcador é um tuplo: imutável, e o mesmo objeto vai para todos os estados até alguém marcar.

### `update`: um tick do hóquei

```python
    def update(self, tick: int, intents: Sequence[PlayerIntent], dt: float) -> HockeyState:
        if len(intents) != PLAYERS:
            raise ValueError(f"hockey takes {PLAYERS} intents, got {len(intents)}")
        for paddle, intent in zip(self._paddles, intents):
            paddle.update(intent, dt)
        self._world.step(dt)
        for paddle in self._paddles:
            paddle.confine()
        return self._snapshot(tick, HockeyEvent(0))
```

- A ordem de um tick: (1) cada taco transforma a intenção em velocidade (Update Method); (2) a física move tudo com o `dt` fixo; (3) aplica-se a regra da metade; (4) tira-se a fotografia.
- O hóquei é para dois. Com outro número de intenções, o `zip` cortava em silêncio a mais curta e um taco ficava sem jogador; por isso é erro, e diz-se.
- Ainda não há eventos (`HockeyEvent(0)`): o golo e os choques chegam com a física.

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
| Formas convexas para o SAT | P6 pp.10, 13 | `PADDLE_SHAPE` é um `Polygon` convexo |
| Flyweight (a ideia) | P4 pp.8–11 | uma só `PADDLE_SHAPE` para os dois tacos e o desenho |

Fora dos slides: o clamp, o `math.remainder`, a margem pela metade da diagonal, Euler para o ângulo.

## Perguntas que o docente pode fazer

1. **Onde está o Update Method?** Em dois níveis: o loop chama o `update` do minijogo uma vez por tick, e o minijogo chama o `update` de cada taco. Nenhum dos dois sabe o que o outro faz por dentro.
2. **Porque é que o taco muda a velocidade e não a posição?** Para a física ser a única a mover corpos. Quando entrarem os choques, a física precisa da velocidade do taco para calcular o impulso no disco.
3. **Como é que o taco não sai da metade, se roda?** O centro guarda uma margem igual à distância do centro ao canto, a maior que um ponto do retângulo pode ter em qualquer ângulo.
4. **Porque é que o ângulo fica em [-π, π]?** Para não crescer sem fim. Pela rede o ângulo vai em `float32`, que perde precisão em números grandes.
5. **Porque é que o taco encostado à borda fica com velocidade 0?** Porque não se está a mexer. Com a velocidade do comando, um taco parado contra a parede daria ao disco um impulso que não existe.
6. **Isto já é o hóquei?** Não: é o mínimo para o game loop ter o que correr. Faltam os choques, os golos e a IA, que são tarefas seguintes do M1.
