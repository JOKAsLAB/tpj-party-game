# `party/minigames/hockey/simulation.py`

**Em resumo:** este ficheiro é o hóquei propriamente dito. Monta a pista (o disco, os dois tacos, as quatro paredes e os obstáculos do ficheiro `obstacles.json`), põe power-ups no gelo de tempos a tempos e, em cada tick, faz os tacos obedecer aos jogadores, deixa a física mover tudo e anota se o disco bateu num taco ou numa parede. Os golos ainda não existem: são a tarefa seguinte. O marcador e o fim da partida já estão na base dos minijogos, de que o hóquei herda ([`minigame.md`](../../core/minigame.md)).

As regras do hóquei por cima da física: é o que o game loop corre em cada tick. Os tacos são redondos, como os do hóquei de mesa; andam conforme as intenções, não rodam e não saem da sua metade; o disco desliza no gelo e ressalta nos tacos, nas paredes e nos obstáculos (narrow phase e SAT, ADR 0013; peça em L, ADR 0014; obstáculos em JSON, ADR 0017). Um disco muito rápido não atravessa nada, graças à deteção contínua da física (ADR 0015). Os golos entram na tarefa seguinte. O `HockeySimulation` é uma subclasse do `Minigame` (Subclass Sandbox, P4 pp.28–29; ADR 0021): as regras estão no `_play`, e a física, os eventos e o marcador chegam-lhe pelas operações da base.

## O código, bloco a bloco

### Importações e constantes

```python
ARENA_WIDTH: float = 800.0  # world units; the left half is the first player's, the right the second's
ARENA_HEIGHT: float = 600.0
PUCK_RADIUS: float = 12.0
PADDLE_RADIUS: float = 30.0  # world units: two and a half pucks, a tenth of the arena's height across
PADDLE_WALL_GAP: float = 1.0  # world units the paddle keeps off the walls, so the physics never pushes it
PADDLE_REACH: float = PADDLE_RADIUS + PADDLE_WALL_GAP  # how close the paddle's centre comes to an edge
PADDLE_SPEED: float = 400.0  # world units per second at full stick
PADDLE_START_INSET: float = 100.0  # distance from each paddle's back wall at the start
GOALS_TO_WIN: int = 5  # design.md: the first to score five goals wins the match
PUCK_MASS: float = 1.0
PADDLE_MASS: float = 10.0  # much heavier than the puck: the puck bounces off it as off a moving wall
PUCK_RESTITUTION: float = 0.9  # a hit keeps 90% of the closing speed; walls and paddles keep it all
PUCK_FRICTION: float = 20.0  # world units per second per second: ice, so a hard hit slides for long
WALL_THICKNESS: float = 100.0  # far more than the puck moves in a tick, so it cannot pass through
POWERUP_RADIUS: float = 14.0  # world units; the puck takes a power-up when their circles overlap
```

- Sem números mágicos (regra do `CLAUDE.md`): todas as medidas e velocidades têm nome e estão no topo, num só sítio para afinar. As velocidades estão aqui e não nos comandos, como decidiu o ADR 0008: o comando diz "tudo para a direita" (eixo 1) e o minijogo decide quanto isso vale.
- As unidades são do mundo, não píxeis. Por agora, uma unidade é um píxel (ver `app.md`), mas a física não sabe disso.
- A arena divide-se ao meio: a metade esquerda é do primeiro jogador e a direita do segundo, como no hóquei de mesa.
- **`GOALS_TO_WIN`**: ganha quem marcar primeiro 5 golos (`design.md`). O hóquei passa-o à base no `super().__init__`, e é a base que guarda o marcador e decide o fim. O número de jogadores (`PLAYERS`) estava aqui e passou para a base, porque vale para os três minijogos.
- **O tamanho do taco.** O raio é 30: o taco tem 60 de diâmetro, um décimo da altura da pista, e o raio é duas vezes e meia o do disco (12). No hóquei de mesa a sério, o taco é só uma vez e meia o disco. Aqui é maior porque se joga com teclas, que dão menos precisão do que a mão. O retângulo antigo (16 × 80), de pé, tapava uma altura parecida (80 contra 60).
- `PADDLE_REACH` é o mais perto que o centro do taco chega de uma borda: o raio mais uma folga de 1 (`PADDLE_WALL_GAP`). Com a folga, o taco nunca chega a tocar numa parede, e a física nunca o empurra (ver `_stop_at_edge`, abaixo).
- **Massas.** O taco pesa 10 vezes o disco. No impulso (`world.md`), o mais leve muda mais de velocidade, por isso o disco ressalta no taco quase como numa parede que se mexe, e o taco quase não se desvia. Um taco a 400 manda o disco a (1 + 0,9) × 400 × 10/11 = 690,9 por segundo (medido).
- **Restituição** 0,9: cada choque do disco guarda 90% da velocidade de aproximação. As paredes e os tacos ficam com o valor por omissão, 1, e num choque vale a menor das duas (ADR 0012), por isso manda a do disco.
- **Atrito** 20: o disco perde 20 de velocidade por segundo. A 690, desliza mais de meio minuto antes de parar: é gelo.
- **Paredes com 100 de espessura**: o disco anda no máximo 11,5 por tick, por isso não há tick em que salte uma parede. Para coisas finas, como as barras do `obstacles.json`, há a deteção contínua da física (P6 pp.17–18, `world.md`), que para o disco no instante do choque.
- `POWERUP_RADIUS` é o raio de um power-up no gelo. O disco apanha-o quando os dois círculos se sobrepõem: centros a menos de 12 + 14 = 26.
- Os obstáculos (o L e as barras) já não estão aqui: vêm do `obstacles.json`, pelo `obstacles.py` (Type Object, P4 pp.30–31; `obstacles.md`).

### `_rectangle` e `PADDLE_SHAPE`: as formas da pista e do taco

**Problema:** as paredes são retângulos, e escrever os quatro cantos à mão em cada uma repetia código; o taco precisa de uma forma para a física e para o desenho.

```python
def _rectangle(width: float, height: float) -> Polygon:
    """A rectangle centred on its body."""
    half_width, half_height = width / 2, height / 2
    return Polygon((
        (-half_width, -half_height), (half_width, -half_height),
        (half_width, half_height), (-half_width, half_height),
    ))


PADDLE_SHAPE: Circle = Circle(PADDLE_RADIUS)  # round, like an air hockey mallet; shared by both
```

- `_rectangle` faz um retângulo com o centro no centro do corpo. Os pontos estão em coordenadas do corpo: a rotação e a posição aplicam-se depois. Hoje só as paredes o usam.
- O taco é um círculo de raio 30, como o do hóquei de mesa.
- **Porque redondo.** Antes, o taco era um retângulo (16 × 80) que rodava com Q e E. Rodar era mais uma coisa a controlar, e o retângulo de pé quase não alcançava o disco ao centro. Um círculo é igual em todas as direções: não há ângulo para controlar, o disco sai sempre na direção que vai do centro do taco ao centro do disco, e a física faz o choque círculo contra círculo, o caso mais simples da narrow phase (`collision.md`).
- Há uma só forma, partilhada pelos dois tacos e pelo desenho. Como o `Circle` é imutável, partilhá-la é seguro. É a ideia do Flyweight (P4 pp.8–11): o que é igual em vários objetos guarda-se uma vez. O Flyweight "a sério" do projeto é a grelha da Pinta (M3); aqui é só uma forma partilhada.

### `_walls`: as paredes

**Problema:** o disco tem de ressaltar nas bordas da pista, também nos cantos, com a mesma física dos tacos; e o modo de debug tem de as poder desenhar.

```python
Wall = tuple[Polygon, float, float]  # a wall's shape, and where its body sits


def _walls() -> tuple[Wall, ...]:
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


WALLS: tuple[Wall, ...] = _walls()  # for the physics and the debug view


def new_puck(x: float, y: float) -> Body:
    """A puck with the match's mass, bounce and ice friction. The AI's look ahead makes one too."""
    return Body(
        Circle(PUCK_RADIUS), x, y, mass=PUCK_MASS, restitution=PUCK_RESTITUTION, friction=PUCK_FRICTION,
    )


def add_arena(add: Callable[[Body], None]) -> None:
    """The walls and the obstacles, as static bodies, each handed to `add`: the match's
    `_add_body`, or the `add` of the world the AI's look ahead runs."""
    for shape, x, y in WALLS:
        add(Body(shape, x, y, is_static=True))
    for obstacle in ARENA_OBSTACLES:
        kind = obstacle.kind
        add(Body(
            kind.shape, obstacle.x, obstacle.y, angle=obstacle.angle,
            is_static=True, restitution=kind.restitution,
        ))
```

- `new_puck` e `add_arena` fazem o disco e a pista. A partida usa-as, e a IA também, para prever o disco num mundo da física só dela, com exatamente a mesma pista e o mesmo disco (`ai.md`, ADR 0019). Antes, o disco e a pista faziam-se dentro do `HockeySimulation`; passaram para funções quando a IA precisou deles.
- **O `add_arena` recebe uma função, e não um mundo.** `Callable[[Body], None]` quer dizer "uma função que recebe um `Body` e não devolve nada" ([bases: Funções](../../../../bases.md#funções)). A partida passa o `_add_body` da base, e a IA o `add` do seu próprio mundo. Assim, a partida nunca precisa de ver o `PhysicsWorld`, que é da base (Subclass Sandbox, `minigame.md`).

- Uma parede (`Wall`) é uma forma e o sítio onde fica o seu corpo. A função devolve as paredes, e não corpos: os corpos fazem-se em cada partida (abaixo), e o modo de debug lê as mesmas paredes para as desenhar (`debug.md`). `WALLS` calcula-as uma vez, quando o módulo carrega.
- Quatro retângulos estáticos, colados por fora às bordas da pista: em cima, em baixo, à esquerda e à direita. A face de dentro de cada um coincide com a borda (o centro está a meia espessura para fora).
- São mais compridos do que a pista e sobrepõem-se nos cantos, para não haver frestas. Duas paredes sobrepostas não chocam, porque são estáticas (`world.md`).
- Os corpos são estáticos (`is_static=True`): não se mexem e têm massa inversa 0. O disco ressalta nelas com o mesmo impulso com que ressalta nos tacos, sem código à parte.
- Duas formas partilhadas (`across` para cima e baixo, `along` para os lados), como a do taco.
- Por agora a pista está fechada. As balizas serão aberturas nas paredes da esquerda e da direita, na tarefa das regras do hóquei.
- As paredes ficam no código, e não no JSON, porque são a pista em si, e não obstáculos: mudam com as medidas da pista e não com o desenho de um nível.
- A alternativa era prender o disco à pista com um `min(max(...))`, como o `confine` do taco. Ficou de lado porque o disco não teria um choque a sério (sem normal, sem restituição, sem evento) e os cantos ficavam mal tratados (ADR 0013).

### `Paddle`: o Update Method ao nível dos objetos

```python
class Paddle:
    """Update Method (P4 pp.25-26): every tick the simulation calls `update` on each paddle, which
    turns its player's intent into motion; the physics then moves the body. The paddle is round,
    so turning would change nothing: it reads only the stick and leaves the intent's turn alone."""

    __slots__ = ("body", "_min_x", "_max_x", "_min_y", "_max_y", "_speed_scale", "_boost_left")

    def __init__(self, x: float, min_x: float, max_x: float) -> None:
        self.body: Body = Body(PADDLE_SHAPE, x, ARENA_HEIGHT / 2, mass=PADDLE_MASS)
        self._min_x: float = min_x + PADDLE_REACH
        self._max_x: float = max_x - PADDLE_REACH
        self._min_y: float = PADDLE_REACH
        self._max_y: float = ARENA_HEIGHT - PADDLE_REACH
        self._speed_scale: float = 1.0  # a power-up may change it for a while
        self._boost_left: float = 0.0  # seconds
```

- Cada taco tem um corpo da física e os limites onde o seu centro pode estar. Quem o cria diz em que metade está (`min_x`, `max_x`). Os limites já descontam a margem `PADDLE_REACH`, por isso não se recalculam a cada tick.
- O taco tem um corpo, não é um corpo: composição, não herança. A física continua a mexer em `Body`s e não sabe o que é um taco.
- `_speed_scale` multiplica a velocidade do taco; `_boost_left` é quanto tempo isso ainda dura. Normalmente, 1 e 0: velocidade normal.
- O corpo do taco não é estático: tem massa (`PADDLE_MASS`) e velocidade, porque o impulso do choque precisa da velocidade do taco para saber com que força bate no disco. Um choque desvia-o um pouco, mas o `update` do tick seguinte volta a pôr a velocidade que o jogador pede.

### `boost`: mais rápido ou mais lento, por um tempo

**Problema:** os power-ups `quick` e `freeze` mudam a velocidade de um taco durante uns segundos, e o taco tem de voltar sozinho ao normal.

```python
    def boost(self, scale: float, seconds: float) -> None:
        """Multiply the paddle's speed by `scale` for `seconds`; a power-up's program asks for it."""
        if not (math.isfinite(scale) and scale >= 0 and math.isfinite(seconds) and seconds >= 0):
            raise ValueError(f"a boost needs finite, non-negative scale and seconds, got {scale}, {seconds}")
        self._speed_scale, self._boost_left = scale, seconds
```

- Guarda a escala e o tempo. Um segundo `boost` substitui o primeiro, em vez de se somar.
- Uma escala negativa trocava as direções do taco, e infinito ou NaN estragavam a física; os valores vêm de um programa do JSON, por isso verificam-se.

### `update`: da intenção ao movimento

```python
    def update(self, intent: PlayerIntent, dt: float) -> None:
        body = self.body
        stick = math.hypot(intent.move_x, intent.move_y)
        top_speed = PADDLE_SPEED * self._speed_scale
        speed = top_speed / stick if stick > 1.0 else top_speed  # a diagonal is no faster
        body.vx = _stop_at_edge(intent.move_x * speed, body.x, self._min_x, self._max_x, dt)
        body.vy = _stop_at_edge(intent.move_y * speed, body.y, self._min_y, self._max_y, dt)
        if self._boost_left > 0.0:
            self._boost_left -= dt
            if self._boost_left <= 0.0:
                self._speed_scale = 1.0
```

- É o Update Method da P4 p.25: cada objeto simula um tick do seu comportamento. O taco lê a intenção do seu jogador e muda a velocidade do corpo. Quem muda a posição é a física, no `PhysicsWorld.step`, que corre a seguir.
- A velocidade é o eixo vezes a velocidade máxima: com o eixo a 0,5, o taco anda a metade.
- **A diagonal.** Cada eixo vai de -1 a 1, por isso `Move(1, 1)` é um vetor de comprimento √2: sem correção, o taco andava 41% mais depressa na diagonal (566 em vez de 400 unidades por segundo). É o erro clássico do movimento com WASD. Quando o comprimento do vetor (`hypot`) passa de 1, divide-se a velocidade por ele, e a diagonal fica a 400. Abaixo de 1 não se mexe, para um stick analógico a meio continuar a dar meia velocidade. Primeiro escreveu-se o teste que falhava (141 em vez de 100 unidades num quarto de segundo), depois a correção.
- O `Move` aceita os dois eixos em [-1, 1] e deixa ao minijogo decidir a velocidade, por isso a correção é do `Paddle`, não do comando.
- Cada eixo passa pelo `_stop_at_edge` (abaixo), que corta a velocidade para o taco não passar do limite neste passo.
- **O taco não roda.** A intenção traz um `turn`, porque o teclado manda `Aim` com Q e E: são as teclas de apontar dos outros minijogos (`keyboard.md`, frente A). O taco redondo simplesmente não o lê. Rodar um círculo não muda nada, por isso o ângulo do corpo fica sempre 0. Um teste confirma que rodar não mexe no taco (`test_a_round_paddle_ignores_turning`).
- A velocidade máxima é a de sempre vezes a escala do `boost`. No fim, o tempo do `boost` desce `dt`; quando acaba, a escala volta a 1.
- O `body = self.body` guarda o atributo numa variável local: em Python, ler uma variável local é mais barato do que ler um atributo, e o `update` corre 120 vezes por segundo (2 tacos × 60). O ganho é pequeno, e não foi medido à parte.

### `confine`: a regra da metade

```python
    def confine(self) -> None:
        """Keep the paddle in its own half after the puck has pushed it; against an edge it stops."""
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
- Prender a posição é exato: o taco fica mesmo no limite, sem erro de arredondamento. O `_stop_at_edge` (abaixo) põe o taco no limite, mas com um erro de arredondamento que pode ir até 0,0000001. O `confine` acerta esse resto, e também apanha o taco quando é o disco a empurrá-lo.
- É uma regra do jogo, não uma colisão: a linha do meio não é uma parede física, e o disco atravessa-a. As paredes da pista também não seguram o taco: o `PADDLE_REACH` e o `_stop_at_edge` mantêm-no longe delas.

### `_stop_at_edge`: não entrar na parede

**Problema:** o taco redondo, encostado à parede, tremia. A física move o corpo (`x += vx * dt`) e só depois desfaz as sobreposições (`world.md`). Por isso, um taco a andar contra a parede entrava nela durante o passo e era empurrado para fora. Ficava a 30,000000000000004 num tick e a 30,0 no seguinte. O retângulo antigo nunca chegava às paredes, porque a margem dele (a meia diagonal, 40,8) era muito maior do que a meia largura (8).

```python
def _stop_at_edge(velocity: float, position: float, low: float, high: float, dt: float) -> float:
    """The velocity on one axis, cut so that this step ends at the edge at most. The physics moves
    a body before it undoes overlaps, so a paddle let past the edge would sink into the wall, be
    pushed back out, and shake against it."""
    return min(max(velocity, (low - position) / dt), (high - position) / dt)
```

- `(low - position) / dt` é a velocidade que leva o taco exatamente ao limite de baixo num passo. Num taco dentro dos limites, é 0 ou negativa. O `max` não deixa o taco ir mais depressa do que isso nessa direção.
- `(high - position) / dt` faz o mesmo para o limite de cima, com o `min`.
- Longe das bordas, os dois cortes ficam muito acima da velocidade do taco, e não mudam nada. Perto de uma borda, o taco abranda para lá chegar no fim do passo, e nunca entra na parede.
- O arredondamento pode deixar o taco uma fração de unidade para lá do limite. Por isso há a folga de 1 (`PADDLE_WALL_GAP`): mesmo assim, o círculo fica longe da parede, e o `confine` acerta o resto.
- Primeiro, o teste que já existia (`test_paddle_against_an_edge_stops`) falhou com o taco redondo; só depois veio esta correção. O teste ficou igual.
- A alternativa era tirar as paredes do mundo da física para o taco (filtrar colisões). Ficou de lado porque a física não tem filtros, e acrescentá-los mudava a API do `world.py`, que é contrato (ADR 0008).

### `snapshot`

```python
    def snapshot(self) -> PaddleState:
        body = self.body
        return PaddleState(body.x, body.y, body.angle)
```

- A fotografia imutável do taco, para o `State` do tick (ADR 0008). Cria um objeto por taco por tick; o custo está medido em `loop.md`.
- O ângulo continua no `PaddleState`, agora sempre 0. Tirá-lo mudava o formato do estado que vai pela rede, que é um contrato com a frente A (ADR 0008, `state.md`). Isso fica para um PR à parte, lido pelos dois.

### `HockeySimulation`: montar a arena

**Problema:** cada partida precisa dos seus corpos (o disco, os tacos, as paredes e os obstáculos) dentro do mundo da física, e do seu calendário de power-ups.

```python
class HockeySimulation(Minigame[HockeyState, HockeyEvent]):
    """The hockey minigame. Its rules are in `_play`, the sandbox method of `Minigame` (Subclass
    Sandbox, P4 pp.28-29), and reach the physics world, the events and the score only through the
    base's operations; the bodies are the hockey's own. The paddles move, and the puck slides and
    bounces off them, the walls and the obstacles from obstacles.json; goals come with the hockey
    rules."""

    __slots__ = (
        "_puck", "_paddles", "_powerups", "_powerup", "_powerup_wait", "_next_spot", "_next_kind", "_hitter",
    )

    def __init__(self, powerups: PowerUpSchedule = POWERUPS) -> None:
        super().__init__(HockeyEvent(0), GOALS_TO_WIN)
        half = ARENA_WIDTH / 2
        self._puck: Body = new_puck(half, ARENA_HEIGHT / 2)
        self._paddles: tuple[Paddle, Paddle] = (
            Paddle(PADDLE_START_INSET, 0.0, half),
            Paddle(ARENA_WIDTH - PADDLE_START_INSET, half, ARENA_WIDTH),
        )
        self._powerups: PowerUpSchedule = powerups
        self._powerup: PowerUpState = NO_POWERUP_STATE
        self._powerup_wait: float = powerups.every_seconds
        self._next_spot: int = 0
        self._next_kind: int = 0
        self._hitter: int | None = None  # the seat whose paddle last hit the puck
        self._add_body(self._puck)
        for paddle in self._paddles:
            self._add_body(paddle.body)
        add_arena(self._add_body)
```

- **É uma subclasse do `Minigame`** ([`minigame.md`](../../core/minigame.md)): `Minigame[HockeyState, HockeyEvent]` diz que estado publica e que eventos tem. Para o game loop continua a ser um `Simulation[HockeyState]`, porque o `initial_state` e o `update` vêm da base.
- **O `super().__init__` vem primeiro:** prepara o mundo da física, o marcador a zero e os 5 golos da vitória, antes de o hóquei pôr lá os corpos.
- O disco começa parado ao centro, com a sua massa, restituição e atrito. O primeiro taco começa a 100 da parede esquerda, na metade esquerda; o segundo a 100 da direita, na metade direita.
- Os corpos são do hóquei, mas entram no mundo pelo `_add_body` da base, e o hóquei nunca vê o `PhysicsWorld`. Mexer nos seus corpos (a velocidade de um taco, a posição depois do `confine`) é uma regra do hóquei e faz-se pela API dos corpos (ADR 0008); juntá-los e fazê-los andar é da física, pela base. As paredes e os obstáculos entram como qualquer outro corpo, um corpo estático por peça. A simulação não os guarda: só a física precisa deles.
- Cada obstáculo dá um corpo com a forma e a restituição do seu tipo e com a posição e o ângulo que tem na pista: é aqui que o Type Object (`obstacles.md`) chega à física. As barras, com restituição 0,6, tiram velocidade ao disco; o L devolve-a toda.
- A forma e o tipo partilham-se; o corpo faz-se em cada partida. Um `Body` é mutável, e um corpo partilhado entre partidas seria estado global, como um Singleton, que a regra do `CLAUDE.md` proíbe.
- O marcador já não está aqui: é da base, que o guarda e o muda com o `_award_point`.
- `powerups` é o calendário dos power-ups (`powerups.md`). Por omissão, o do `powerups.json`; os testes passam um feito à mão, por exemplo com um só sítio no caminho do disco. O gelo começa vazio, e o primeiro power-up aparece ao fim de `every_seconds`. `_next_spot` e `_next_kind` dizem qual é o próximo sítio e o próximo tipo.
- `_hitter` é o lugar (0 ou 1) do último taco que bateu no disco. Começa em `None`: ninguém bateu ainda.
- O taco redondo alcança o disco ao centro: o centro do taco chega a 400 − 31 = 369, e o disco toca-o a partir de 400 − 12 − 30 = 358. Com o retângulo antigo, de pé, ficava a 21 do disco.

### `_play`: um tick do hóquei

**Problema:** um tick de hóquei tem de mexer os tacos, avançar a física, aplicar a regra da metade e tratar do power-up, sempre pela mesma ordem.

```python
    def _play(self, intents: Sequence[PlayerIntent], dt: float) -> None:
        """One tick of hockey: the paddles follow their intents, the physics moves everything, the
        paddles go back inside their halves, and the power-up appears or is taken."""
        for paddle, intent in zip(self._paddles, intents):
            paddle.update(intent, dt)
        self._emit(self._puck_hits(self._step_physics(dt)))
        for paddle in self._paddles:
            paddle.confine()
        self._emit(self._update_powerup(dt))
```

- **É o método sandbox do hóquei:** chega ao mundo da física (`_step_physics`) e aos eventos (`_emit`) só pelas operações da base. Os tacos, o disco e o power-up são objetos seus.
- A ordem de um tick: (1) cada taco transforma a intenção em velocidade (Update Method); (2) a física move tudo com o `dt` fixo e resolve os choques; (3) lê-se o que o disco tocou, e os choques viram eventos; (4) aplica-se a regra da metade; (5) os power-ups aparecem ou são apanhados. A fotografia (6) é a base que a pede, a seguir, ao `_snapshot`.
- O hóquei é para dois. Com outro número de intenções, o `zip` cortava em silêncio a mais curta e um taco ficava sem jogador. A base verifica-o antes de chamar o `_play`, para todos os minijogos.
- Depois de alguém ganhar, a base deixa de chamar o `_play`, e o hóquei fica parado no último tick.

### `_puck_hits`: o que o disco tocou

**Problema:** o som e, mais tarde, a IA precisam de saber se o disco bateu num taco ou numa parede neste tick; a física só dá uma lista de pares de corpos.

```python
    def _puck_hits(self, contacts: Sequence[Contact]) -> HockeyEvent:
        """What the puck hit this tick, from the physics contacts: the static bodies are the walls
        and the obstacles, which count as walls, and the only other moving bodies are paddles."""
        events = HockeyEvent(0)
        puck = self._puck
        for contact in contacts:
            if contact.a is puck or contact.b is puck:
                other = contact.b if contact.a is puck else contact.a
                if other.is_static:
                    events |= HockeyEvent.PUCK_HIT_WALL
                    continue
                events |= HockeyEvent.PUCK_HIT_PADDLE
                for seat, paddle in enumerate(self._paddles):
                    if other is paddle.body:
                        self._hitter = seat
        return events
```

- Percorre os contactos do passo (`world.md`). Os que não envolvem o disco ignoram-se. Com o `_stop_at_edge`, um taco já não toca nas paredes. Mesmo assim, o ciclo não conta com isso: um contacto sem o disco salta-se.
- O `is` compara a identidade: é mesmo este corpo, e não outro com os mesmos valores (`body.md`, `eq=False`).
- Na pista só há três tipos de corpo: o disco, os tacos (que se mexem) e os corpos estáticos (as paredes e os obstáculos). Por isso o outro corpo de um contacto com o disco é uma parede se for estático, e um taco se não for. Bater num obstáculo conta como bater numa parede: o som é o mesmo.
- Os eventos são bits (`HockeyEvent` é um `IntFlag`, `state.md`): o `|=` liga o bit sem apagar os outros, e dois choques no mesmo tick dão um só som de cada tipo ([bases: Enum, IntEnum e IntFlag](../../../../bases.md#enum-intenum-e-intflag)). É o evento que sai na transição, a ideia de Mealy (P5), que o som e a rede vão usar.
- Num choque com um taco, guarda-se de que lugar é esse taco (`_hitter`): é o dono do próximo power-up. O `enumerate` dá o lugar (0, 1) e o taco ao mesmo tempo.
- O `GOAL` continua por ligar: chega com as balizas.

### `_update_powerup`: aparecer e apanhar

**Problema:** pôr um power-up no gelo de tempos a tempos, sempre da mesma maneira nos dois PCs, e correr o seu efeito quando o disco o apanha.

```python
    def _update_powerup(self, dt: float) -> HockeyEvent:
        """One power-up at a time. It appears `every_seconds` after the last one was taken, at the
        next spot and with the next kind, in turn, so both PCs and the tests see the same. The
        puck takes it when they overlap, once somebody has hit the puck, and its program runs on
        the stack VM (Bytecode, P4 p.27)."""
        powerup = self._powerup
        if powerup.kind == NO_POWERUP:
            self._powerup_wait -= dt
            if self._powerup_wait <= 0.0:
                schedule = self._powerups
                x, y = schedule.spots[self._next_spot]
                self._powerup = PowerUpState(self._next_kind + 1, x, y)
                self._next_spot = (self._next_spot + 1) % len(schedule.spots)
                self._next_kind = (self._next_kind + 1) % len(schedule.kinds)
            return HockeyEvent(0)
```

- **Gelo vazio:** desconta-se o tempo. Quando chega a zero, aparece o power-up do próximo tipo no próximo sítio. O tipo no estado é o índice mais 1, porque o 0 quer dizer "nenhum".
- Os sítios e os tipos andam em roda, pela ordem do ficheiro: o `%` (resto da divisão) volta ao primeiro depois do último. Não há acaso, por isso o jogo é igual em todas as execuções e nos testes, e o outro PC não precisa de saber de nenhum acaso do anfitrião (ADR 0018).

```python
        puck, hitter = self._puck, self._hitter
        reach = PUCK_RADIUS + POWERUP_RADIUS
        if hitter is None or math.hypot(puck.x - powerup.x, puck.y - powerup.y) >= reach:
            return HockeyEvent(0)
        run(self._powerups.kinds[powerup.kind - 1].code, _Effects(puck, self._paddles, hitter))
        self._powerup = NO_POWERUP_STATE
        self._powerup_wait = self._powerups.every_seconds
        return HockeyEvent.POWERUP_TAKEN
```

- **Há um power-up:** o disco apanha-o se os dois círculos se sobrepõem (centros a menos da soma dos raios) e se alguém já bateu no disco. Sem ninguém ter batido, o efeito não teria dono, e o disco passa por cima.
- O power-up não é um corpo da física: o disco atravessa-o sem ressaltar. Por isso basta comparar distâncias, em vez de o pôr no mundo.
- O efeito é o programa do tipo, corrido pela VM (`bytecode.md`) sobre um `_Effects` (abaixo). Depois, o gelo fica vazio e a espera recomeça. O evento `POWERUP_TAKEN` vai no estado, para o som.


### `_snapshot`

```python
    def _snapshot(self, tick: int, events: HockeyEvent) -> HockeyState:
        puck = self._puck
        left, right = self._paddles
        return HockeyState(
            tick,
            events,
            self._score,
            self._outcome,
            PuckState(puck.x, puck.y, puck.vx, puck.vy),
            (left.snapshot(), right.snapshot()),
            self._powerup,
        )
```

- O `_snapshot` copia os corpos vivos para um `HockeyState` imutável. É o "buffer da frente" do Double Buffer: o mundo da física é o de trás, que muda durante o tick.
- O marcador e o resultado vêm da base (`self._score`, `self._outcome`) e vão primeiro, pela ordem em que viajam na rede. Passam-se por posição, e não por nome: é a ordem do formato na rede, e foi o que custou menos memória por tick (medido; `state.md`).
- O power-up vai na fotografia tal como está: já é imutável (`PowerUpState`), e o mesmo objeto serve vários estados.
- O `initial_state` é da base: fotografa o mundo no tick 0 com o mesmo `_snapshot`. Fotografa-o no momento em que é chamado, por isso só serve antes do primeiro tick, como diz o contrato do loop. A revanche faz um minijogo novo, por isso a fotografia do tick 0 é sempre a do arranque.

### `_Effects`: o que um power-up pode mudar

**Problema:** a VM só fala com o jogo pelas operações do `PowerUpTarget` (`bytecode.md`); alguém tem de as fazer, com o disco, os tacos e quem bateu por último.

```python
class _Effects:
    """The game side of a power-up's program (`PowerUpTarget` in bytecode.py): the puck's velocity
    and the paddles' speed, and who hit the puck last. Made only when a power-up is taken."""

    __slots__ = ("_puck", "_paddles", "_hitter")

    def __init__(self, puck: Body, paddles: tuple[Paddle, Paddle], hitter: int) -> None:
        self._puck: Body = puck
        self._paddles: tuple[Paddle, Paddle] = paddles
        self._hitter: int = hitter

    def puck_vx(self) -> float:
        return self._puck.vx

    def puck_vy(self) -> float:
        return self._puck.vy

    def set_puck_velocity(self, vx: float, vy: float) -> None:
        self._puck.vx, self._puck.vy = vx, vy

    def hitter(self) -> int:
        return self._hitter

    def rival(self) -> int:
        return PLAYERS - 1 - self._hitter

    def set_paddle_speed(self, player: int, scale: float, seconds: float) -> None:
        if not 0 <= player < PLAYERS:
            raise ValueError(f"player must be in [0, {PLAYERS - 1}], got {player}")
        self._paddles[player].boost(scale, seconds)
```

- Cumpre o `PowerUpTarget` sem herdar dele (é um `Protocol`). É uma classe à parte, e não métodos da `HockeySimulation`, para a simulação não mostrar ao game loop operações que só os power-ups usam.
- O adversário é o outro lugar: com dois jogadores, 1 − quem bateu.
- Um programa poderia pedir um jogador que não existe (por exemplo `PUSH 5` antes de `SET_PADDLE_SPEED`), e isso é erro. Os programas do jogo correm todos num teste (`test_every_power_up_in_the_game_file_runs_in_a_match`), por isso um erro destes aparece nos testes.
- Cria-se um `_Effects` por power-up apanhado, que é raro, e não em cada tick.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Subclass Sandbox (em `minigame.md`) | P4 pp.28–29 | as regras no `_play`, só com as operações da base |
| Update Method | P4 pp.25–26 | `Paddle.update`, chamado pelo `_play` em cada tick |
| Double Buffer | P4 p.23 | o mundo muda durante o tick; o `_snapshot` é a cópia imutável que se lê |
| Game Loop (o passo fixo é fora dos slides, ver `loop.md`) | P4 p.24 | `_play(intents, dt)`, chamado pelo `update` da base com o `dt` do loop |
| Primeira lei de Newton | P6 p.2 | velocidade constante entre comandos; a física move |
| Formas convexas para o SAT | P6 pp.10, 13 | as paredes são `Polygon` convexos |
| Narrow phase (em `collision.md`) | P6 pp.9, 13–15 | o disco ressalta nos tacos (círculo contra círculo) e nas paredes (círculo contra polígono) |
| Type Object (em `obstacles.md` e `powerups.md`) | P4 pp.30–31 | um corpo por obstáculo; o power-up no gelo aponta para o seu tipo |
| Bytecode (em `bytecode.md`) | P4 p.27 | `_update_powerup` corre o programa do tipo; `_Effects` é a porta para o jogo |
| 2.ª lei de Newton, massas | P6 p.2 | `PADDLE_MASS` 10 vezes `PUCK_MASS` |
| Mealy: o evento sai na transição | P5 | `_puck_hits` liga os bits do choque |
| Flyweight (a ideia) | P4 pp.8–11 | uma só `PADDLE_SHAPE` para os dois tacos e o desenho |

Fora dos slides: o clamp, o corte da velocidade para parar na borda (`_stop_at_edge`), a restituição e o atrito do disco (ADR 0012).

## O que dizer na defesa

- "O hóquei é uma subclasse do `Minigame`: escreve as regras no `_play` e só chega ao mundo da física, aos eventos e ao marcador pelas operações da base. É o Subclass Sandbox da P4."
- "O hóquei monta os corpos e deixa a física trabalhar: os tacos mudam a velocidade (Update Method), a física move e resolve os choques, e o hóquei só lê os contactos para os eventos."
- "As paredes são retângulos estáticos, com massa inversa 0, por isso o disco ressalta nelas com o mesmo impulso dos tacos. O taco pesa 10 vezes o disco, e o disco sai a 691 por segundo de um taco a 400."
- "Os choques viram bits de evento no estado do tick, para o som e a rede; é a saída na transição, de Mealy."

## Perguntas que o docente pode fazer

1. **Onde está o Update Method?** Em dois níveis: o loop chama o `update` do minijogo uma vez por tick (o da base, que chama o `_play`), e o `_play` chama o `update` de cada taco. Nenhum dos dois sabe o que o outro faz por dentro.
2. **Porque é que o taco muda a velocidade e não a posição?** Para a física ser a única a mover corpos, e porque o impulso precisa da velocidade do taco para saber com que força bate no disco.
3. **Como é que o taco não sai da metade?** O centro guarda uma margem igual ao raio mais 1. O `_stop_at_edge` corta a velocidade para o passo acabar no limite, e o `confine` acerta o resto depois da física.
4. **Porque é que o taco é redondo e não roda?** Um círculo é igual em todas as direções, por isso não há ângulo para controlar, e o disco sai na direção de centro a centro. Q e E continuam no teclado para os outros minijogos, e o hóquei ignora-os.
5. **Porque é que o taco não pode entrar na parede, se a física o empurra para fora?** Porque a física move primeiro e corrige depois: o taco tremia entre 30,0 e 30,000000000000004. Cortar a velocidade antes do passo evita o choque.
6. **Porque é que o taco encostado à borda fica com velocidade 0?** Porque não se está a mexer. Com a velocidade do comando, um taco parado contra a parede daria ao disco um impulso que não existe.
7. **Isto já é o hóquei?** Quase: o disco já ressalta nos tacos e nas paredes, e a IA com FSM já joga (`ai.md`). O marcador e o fim da partida já estão na base; faltam as balizas e os golos.
8. **Porque é que as paredes têm 100 de espessura?** Para o disco nunca saltar uma parede de um tick para o outro, mesmo sem deteção contínua. Para coisas finas, como as barras, a deteção contínua da física para o disco no instante do choque.
9. **Como sabe o hóquei se o disco bateu num taco ou numa parede?** Pelos contactos que a física devolve: se o outro corpo é estático, é uma parede (ou um obstáculo); senão, é um taco.
10. **Onde estão os obstáculos?** No `obstacles.json`, lido pelo `obstacles.py` quando o jogo arranca (Type Object). A simulação só faz um corpo por obstáculo, com a forma e a restituição do tipo e a posição e o ângulo da pista.
11. **Como funcionam os power-ups na partida?** Aparece um de cada vez, por ordem fixa de sítios e tipos, 6 s depois do anterior. O disco apanha-o ao passar por cima, se alguém já lhe bateu, e o programa do tipo corre na VM sobre o `_Effects`, que só deixa mudar a velocidade do disco e dos tacos.
12. **Porque é que o power-up não é um corpo da física?** Porque não se ressalta nele: o disco passa por cima. Comparar a distância entre os dois centros chega.
13. **Porque é que o hóquei não cria o seu `PhysicsWorld`?** Porque o mundo é da base (Subclass Sandbox): o hóquei põe corpos com `_add_body` e avança com `_step_physics`. Se a forma de criar ou de avançar o mundo mudar, muda a base, e não os minijogos.
14. **Mas o `confine` escreve a posição do taco, e um power-up muda a velocidade do disco. Isso não é mexer na física por fora da base?** Não no mundo. A base guarda o mundo e é ela que o avança e resolve os choques. Os corpos são dados do hóquei, com a API do ADR 0008 (posição e velocidade): mudar a velocidade de um taco ou prendê-lo à sua metade são regras do hóquei.
