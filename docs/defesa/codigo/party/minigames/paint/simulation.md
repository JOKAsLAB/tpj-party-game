# `party/minigames/paint/simulation.py`

**Em resumo:** as regras da Pinta a arena. Cada jogador anda, aponta e carrega um disparo; quanto mais carrega, mais longe vai a bola de tinta. A bola voa em arco e pinta o chão à volta do sítio onde cai, por cima de qualquer tinta que lá esteja, e rebenta em gotas que pintam um pouco mais longe. Aos 60 segundos ganha quem tem mais chão pintado, ou é empate.

## A ideia, sem código

Pensa num jogo de balões de água num pátio de azulejos. Atiras um balão: ele sobe, desce e rebenta, e os azulejos à volta ficam com a tua cor. Os salpicos saltam um pouco mais e mancham mais uns azulejos. Se o outro acertar no mesmo sítio, os azulejos passam a ser dele. No fim do intervalo, conta-se quem tem mais azulejos.

No código, o pátio é a grelha de 40 × 30 casas, cada balão é um corpo da física que voa em arco, os salpicos são as gotas, guardadas em arrays ([`drops.md`](drops.md)), e o recreio acaba ao fim de 3600 ticks.

## O código, bloco a bloco

### Importações e constantes

**Problema:** as regras precisam de números com nome: o tamanho da arena, as velocidades, o alcance, o tempo da partida.

```python
CELL_SIZE: float = 20.0  # world units per cell of the floor's grid
ARENA_WIDTH: float = COLUMNS * CELL_SIZE  # 800, as the hockey's: the same window
ARENA_HEIGHT: float = ROWS * CELL_SIZE  # 600
MATCH_SECONDS: int = 60  # design.md: after 60 s the larger area wins
MATCH_TICKS: int = MATCH_SECONDS * TICK_RATE  # the time counts ticks, which the loop keeps at TICK_RATE
PLAYER_RADIUS: float = 18.0  # world units
PLAYER_MASS: float = 1.0
PLAYER_SPEED: float = 220.0  # world units per second at full stick
PLAYER_RESTITUTION: float = 0.0  # two players that meet stop against each other instead of bouncing
AIM_SPEED: float = 3.0  # radians per second at full turn: half a turn in about a second
CHARGE_SECONDS: float = 1.0  # holding the charge this long reaches the full range
MIN_RANGE: float = 80.0  # world units a tap reaches: past the player's own feet
MAX_RANGE: float = 400.0  # a full charge: half the arena's width
LAUNCH_SPEED: float = 400.0  # world units per second upwards, the same for every shot
FLIGHT_SECONDS: float = time_to_land(0.0, LAUNCH_SPEED, GRAVITY)  # 0.82 s: every ball flies as long
SHOT_COOLDOWN: float = 0.25  # seconds between two shots: so at most MAX_BALLS_PER_SEAT balls of a seat fly at once
BALL_RADIUS: float = 6.0
BALL_MASS: float = 0.1  # a ball that lands on a player barely nudges it, in the step it lands
SPLAT_RADIUS: float = 40.0  # world units round the landing point that the paint covers: about 13 cells
DROPS_PER_SPLASH: int = 6  # drops a landing ball throws, evenly round it
DROP_REACH: float = 70.0  # world units from the splat's centre where a drop lands: past the splat's edge
DROP_LAUNCH_SPEED: float = 160.0  # world units per second upwards: a short hop, under a ball's height
DROP_FLIGHT_SECONDS: float = time_to_land(0.0, DROP_LAUNCH_SPEED, GRAVITY)  # 0.33 s
DROP_SPEED: float = DROP_REACH / DROP_FLIGHT_SECONDS  # along the floor, to land DROP_REACH away
DROP_SPLAT_RADIUS: float = 15.0  # a drop paints the 1 to 4 cells whose centre is this close
DROP_DIRECTIONS: tuple[tuple[float, float], ...] = tuple(
    (math.cos(math.tau * k / DROPS_PER_SPLASH), math.sin(math.tau * k / DROPS_PER_SPLASH))
    for k in range(DROPS_PER_SPLASH)
)
START: tuple[tuple[float, float, float], tuple[float, float, float]] = (
    (ARENA_WIDTH / 4, ARENA_HEIGHT / 2, 0.0),
    (ARENA_WIDTH * 3 / 4, ARENA_HEIGHT / 2, math.pi),
)
```

- **A arena sai da grelha:** 40 casas de 20 dão 800, e 30 dão 600, o tamanho da janela do hóquei. Assim a mesma janela serve os dois, e um teste da `app.py` confirma-o.
- **O tempo conta-se em ticks:** 60 s × 60 ticks por segundo = 3600. Contar ticks e não somar `dt` evita o erro de arredondamento que o hóquei já tinha encontrado (60 somas de 1/60 não dão bem 1).
- **O disparo:** todas as bolas saem a 400 por segundo para cima. Com g = 980, ficam no ar `time_to_land(0, 400, 980)` = 2 × 400 / 980 ≈ 0,82 s (balística, ficha; [`world.md`](../../physics/world.md)). Como todas voam o mesmo tempo, o alcance só depende da velocidade de lado.
- **O alcance:** de 80 (um toque) a 400 (carga cheia, 1 s). 80 é mais do que o raio do jogador, por isso a bola nunca cai em cima de quem a atirou.
- **O intervalo entre disparos:** 0,25 s. Em 0,82 s de voo cabem no máximo 4 disparos, o número de lugares de cada jogador no estado.
- **A mancha:** raio de 40, que apanha cerca de 13 casas (π × 2² ≈ 12,6 casas de 20 × 20). É 1% do chão.
- **As gotas (ADR 0040):** cada bola que cai atira 6, uma a cada 60°. Sobem a 160 por segundo e ficam no ar 2 × 160 / 980 ≈ 0,33 s; de lado andam 70 ÷ 0,33 ≈ 214 por segundo, para caírem a 70 do centro, fora da mancha de 40. Cada uma pinta as casas cujo centro está a menos de 15: 1 casa se cair no meio de uma, até 4 se cair num canto.
- **`DROP_DIRECTIONS`:** as 6 direções, já feitas em `cos` e `sin`, uma vez, quando o módulo carrega. `math.tau` é 2π, uma volta inteira. Assim cada salpico não volta a calcular senos.
- **`START`:** o lugar 0 começa a um quarto da largura, a apontar para a direita; o 1 a três quartos, a apontar para a esquerda (π radianos).

### `cell_at`, `shot_range` e `landing_point`: contas que outros também usam

**Problema:** a simulação, o desenho e a IA precisam de saber em que casa fica um ponto e onde cai um disparo. A conta tem de estar num só sítio.

```python
def cell_at(x: float, y: float) -> int:
    """The index in the floor of the cell under (x, y), row by row from the top left."""
    return int(y // CELL_SIZE) * COLUMNS + int(x // CELL_SIZE)


def shot_range(charge: float) -> float:
    return MIN_RANGE + (MAX_RANGE - MIN_RANGE) * charge


def landing_point(player: PlayerState) -> tuple[float, float]:
    reach = shot_range(player.charge)
    return player.x + reach * math.cos(player.aim), player.y + reach * math.sin(player.aim)
```

- **`cell_at`:** `//` é a divisão inteira ([bases: Variáveis e type hints](../../../../bases.md#variáveis-e-type-hints)). A linha vezes 40, mais a coluna, dá o lugar da casa na fila de 1200 bytes.
- **`shot_range`:** uma reta entre o alcance mínimo e o máximo. Com metade da carga, 240.
- **`landing_point`:** o alcance na direção da pontaria. O `cos` e o `sin` dão o passo em x e em y de uma direção com esse ângulo: é a mesma conta da rotação 2D do `outline.py`. O desenho marca este ponto enquanto o jogador carrega, e a IA usa-o para apontar.

### `Painter`: o jogador

**Problema:** cada jogador transforma a sua intenção (as teclas, ou os comandos da IA) em movimento, pontaria e carga. A simulação só tem de lhe pedir isso uma vez por tick.

```python
class Painter:
    """A player of the Pinta. Update Method (P4 pp.25-26): every tick the simulation calls `update`,
    which turns the player's intent into motion, a new aim and a charge; the physics then moves the
    body. A shot is the simulation's to make, because the ball goes into the world: `update` only
    says how charged the shot it wants is."""
```

- É o **Update Method** (P4 pp.25–26): a simulação chama o `update` de cada jogador, e cada um sabe atualizar-se. É o mesmo arranjo dos tacos do hóquei.
- O corpo é um círculo da física, com massa 1 e restituição 0: dois jogadores que se encontram param um contra o outro, em vez de ressaltarem.

```python
    def update(self, intent: PlayerIntent, dt: float) -> float | None:
        body = self.body
        stick = math.hypot(intent.move_x, intent.move_y)
        speed = PLAYER_SPEED / stick if stick > 1.0 else PLAYER_SPEED  # a diagonal is no faster
        reach = PLAYER_RADIUS
        body.vx = _stop_at_edge(intent.move_x * speed, body.x, reach, ARENA_WIDTH - reach, dt)
        body.vy = _stop_at_edge(intent.move_y * speed, body.y, reach, ARENA_HEIGHT - reach, dt)
        self.aim = _wrap(self.aim + intent.turn * AIM_SPEED * dt)
        self._cooldown = max(self._cooldown - dt, 0.0)
        if intent.charging:
            self._charged = min(self._charged + dt, CHARGE_SECONDS)
        if not intent.released:
            return None
        charge = self.charge
        self._charged = 0.0
        if self._cooldown > 0.0:
            return None
        self._cooldown = SHOT_COOLDOWN
        return charge
```

- **Mover:** a velocidade vem do stick; na diagonal divide-se pelo comprimento, para não andar mais depressa. `_stop_at_edge` corta a velocidade para o passo acabar no limite da arena, no máximo. Não há paredes: o jogador para no limite.
- **Apontar:** a pontaria roda 3 radianos por segundo com Q ou E. O `_wrap` (com `math.remainder`) mantém o ângulo entre −π e π, para não crescer sem fim depois de muitas voltas.
- **Carregar:** enquanto a tecla está premida (`charging`), a carga sobe até 1 s.
- **Largar:** no tick em que a tecla é largada (`released`), devolve a carga para o disparo e volta a zero. Um toque, premir e largar no mesmo tick, dispara com carga 0: o alcance mínimo.
- **O intervalo:** um disparo durante o intervalo perde-se, e a carga com ele. É o que o jogador vê: largou a tecla e não saiu nada.
- **Quem cria a bola é a simulação**, e não o jogador: a bola vai para o mundo da física, e só a simulação lhe chega, pelas operações da base (Subclass Sandbox).

```python
    def confine(self) -> None:
        """Back inside the arena after the other player has pushed this one; against an edge it stops."""
```

- O `_stop_at_edge` trata do movimento do próprio jogador. O `confine` trata do resto: o outro jogador pode empurrá-lo para fora, no choque. Depois do passo, volta para dentro e para nesse eixo.

### `PaintSimulation`: a classe e o que guarda

**Problema:** a partida tem de guardar os jogadores, as bolas no ar, o chão e quanto tempo falta, e chegar à física só pela base.

```python
class PaintSimulation(Minigame[PaintState, PaintEvent]):
    __slots__ = ("_painters", "_flying", "_drops", "_drip", "_floor", "_painted", "_floor_bytes", "_ticks_left")

    def __init__(self) -> None:
        super().__init__(PaintEvent(0))
        self._painters: tuple[Painter, Painter] = (Painter(*START[0]), Painter(*START[1]))
        self._flying: dict[Body, int] = {}  # each ball in the air and its seat, oldest first
        self._drops: Drops = Drops(MAX_DROPS)  # the state has a slot for each
        self._drip: Paint = self._drop_paints  # made once: `land` calls it for every drop that lands
        self._floor: bytearray = bytearray(CELLS)  # who painted each cell last; NO_PAINT if nobody
        self._painted: list[int] = [0] * PLAYERS  # cells of each seat's paint, kept as they change
        self._floor_bytes: bytes = bytes(self._floor)  # the floor the last state showed
        self._ticks_left: int = MATCH_TICKS
        for painter in self._painters:
            self._add_body(painter.body)
```

- É a segunda subclasse do `Minigame` (Subclass Sandbox, P4 pp.28–29; [`minigame.md`](../../core/minigame.md)), depois do hóquei.
- **`super().__init__(PaintEvent(0))`:** sem `points_to_win`. Nenhum marcador acaba a partida; acaba o relógio, com o `_end_match` (ADR 0037).
- **`_flying`:** um dicionário (`dict`, uma tabela de chave para valor, como uma lista telefónica) de cada bola no ar para o seu lugar. O `Body` compara-se por identidade (`eq=False`), por isso pode ser chave. Um dicionário guarda a ordem de entrada, por isso as bolas saem no estado da mais velha para a mais nova.
- **`_floor`:** um `bytearray`, a versão que se pode mudar de uma fila de bytes. Uma casa muda com `floor[cell] = paint`, sem criar nada.
- **`_painted`:** quantas casas tem cada lugar. Atualiza-se em cada mancha, para o marcador não ter de contar as 1200 casas em cada tick.
- **`_floor_bytes`:** a cópia imutável que vai no estado (explicada no `_snapshot`).
- **`_drops`:** as gotas no ar, em arrays com lugar para `MAX_DROPS` = 18, as vagas do estado ([`drops.md`](drops.md)).
- **`_drip`:** o que o sistema `land` chama por cada gota que cai. É o método `_drop_paints`, guardado uma vez: escrever `self._drop_paints` cria um objeto novo (um *bound method*) de cada vez que se lê, e assim não se cria um em cada tick.

### `_play`: um tick da Pinta

**Problema:** um tick tem de pôr os jogadores a mexer, disparar, avançar a física, voar as gotas, pintar onde as gotas e as bolas caem, atualizar o marcador e contar o tempo, por esta ordem.

```python
    def _play(self, intents: Sequence[PlayerIntent], dt: float) -> None:
        for seat, (painter, intent) in enumerate(zip(self._painters, intents)):
            charge = painter.update(intent, dt)
            if charge is not None:
                self._shoot(seat, painter, charge)
        self._step_physics(dt)
        fly(self._drops, GRAVITY, dt)
        if land(self._drops, self._drip):
            self._emit(PaintEvent.DRIP)
        for ball in self._landings():
            seat = self._flying.pop(ball)
            self._splat(ball.x, ball.y, seat, SPLAT_RADIUS)
            self._splash(ball.x, ball.y, seat)
            self._remove_body(ball)
            self._emit(PaintEvent.SPLAT)
        for painter in self._painters:
            painter.confine()
        first, second = self._painted
        self._set_score(first * PERCENT_MAX // CELLS, second * PERCENT_MAX // CELLS)
        self._ticks_left -= 1
        if self._ticks_left == 0:
            self._end_match()
```

- É o **método sandbox**: só usa as operações da base (`_step_physics`, `_landings`, `_remove_body`, `_emit`, `_set_score`, `_end_match`), e nunca o mundo da física diretamente.
- **1. Jogadores:** cada um atualiza-se; se quiser disparar, a simulação cria a bola.
- **2. Física:** um passo. As bolas no ar sobem e descem pela fórmula exata, e os jogadores andam e chocam um com o outro (P6).
- **3. Gotas:** os dois sistemas do ECS (P9 pp.7–8; [`drops.md`](drops.md)). O `fly` move todas as gotas no ar; o `land` faz pintar as que chegaram ao chão e tira-as. Se alguma caiu, levanta `DRIP`. As gotas não estão no mundo da física: não chocam com nada.
- **4. Aterragens das bolas:** cada bola que chegou ao chão neste passo pinta, rebenta em gotas (`_splash`), sai do dicionário e do mundo, e levanta `SPLAT`. O `pop` tira-a do dicionário e devolve o lugar dela.
- **As gotas de um salpico só começam a voar no tick seguinte:** o `fly` deste tick já correu. Assim, no tick em que a bola cai, o estado mostra as gotas no ponto de queda, ainda no chão.
- **5. Dentro da arena:** se um empurrou o outro para fora, volta.
- **6. Marcador:** a percentagem inteira de casas de cada um. `//` arredonda para baixo, por isso os dois somam no máximo 100.
- **7. Relógio:** menos um tick. No último, `_end_match`: ganha a maior percentagem, ou é empate. A partir daí a base já não chama o `_play`, e tudo fica parado.

### `_shoot`: uma bola sai

**Problema:** a bola tem de cair a `shot_range(charge)` do jogador, na direção da pontaria.

```python
    def _shoot(self, seat: int, painter: Painter, charge: float) -> None:
        body = painter.body
        speed = shot_range(charge) / FLIGHT_SECONDS
        ball = Body(
            Circle(BALL_RADIUS), body.x, body.y,
            vx=speed * math.cos(painter.aim), vy=speed * math.sin(painter.aim), mass=BALL_MASS, vz=LAUNCH_SPEED,
        )
        self._flying[ball] = seat
        self._add_body(ball)
        self._emit(PaintEvent.SHOT)
```

- **A conta da balística (ficha):** no ar, nada trava a bola de lado (1.ª lei de Newton, P6 p.2), por isso anda a velocidade constante. Distância = velocidade × tempo, logo velocidade = alcance ÷ tempo de voo.
- A bola nasce no centro do jogador, com `vz = 400`, por isso está no ar desde o primeiro passo (`is_airborne`), e não choca com o próprio jogador.
- **Um objeto por bola:** cada disparo cria um `Body`. É um objeto por disparo, não por frame, por isso não fere a regra dos caminhos quentes. As bolas ficam na física porque são poucas e chocam com os jogadores; as gotas, muitas e todas iguais, são o ECS (ADR 0040).

### `_splash` e `_drop_paints`: a bola rebenta em gotas

**Problema:** quando uma bola cai, as gotas têm de sair do ponto de queda em direções certas, sem cair fora do chão nem passar o lugar que o estado tem para elas.

```python
    def _splash(self, x: float, y: float, seat: int) -> None:
        if not _inside(x, y):
            return
        for cos, sin in DROP_DIRECTIONS:
            if not _inside(x + DROP_REACH * cos, y + DROP_REACH * sin):
                continue
            if not self._drops.add(seat, x, y, DROP_SPEED * cos, DROP_SPEED * sin, DROP_LAUNCH_SPEED):
                return

    def _drop_paints(self, x: float, y: float, seat: int) -> None:
        self._splat(x, y, seat, DROP_SPLAT_RADIUS)
```

- **Uma gota por direção:** sai do ponto de queda, com a velocidade de lado que a leva a 70, e sobe a 160. O `add` escreve-a nos arrays ([`drops.md`](drops.md)).
- **Fora do chão, não nasce:** uma bola que caiu fora da arena (um disparo cheio virado para a borda) não tem gotas. Uma gota que cairia fora também não. O `_inside` confere o ponto. Como a gota vai em linha reta de um ponto dentro para outro dentro, e a arena é um retângulo, passa sempre por dentro. Por isso a posição dela cabe sempre num inteiro sem sinal, no estado.
- **Sem lugar, fica por ali:** se os arrays estão cheios (18 gotas), o `add` devolve `False`, e o salpico acaba com as gotas que já pôs. Só acontece com os dois a disparar o mais depressa possível. Há um teste para isso.
- **`_drop_paints`:** uma gota pinta como uma bola, com o raio pequeno. O `_splat` recebe o raio, e serve as duas.

### `_splat`: a tinta no chão

**Problema:** pintar as casas cujo centro está dentro do círculo da mancha, sem percorrer as 1200, e manter a contagem de cada lugar certa. A mancha de uma bola tem raio 40; a de uma gota, 15.

```python
    def _splat(self, x: float, y: float, seat: int, radius: float) -> None:
        paint = paint_of(seat)
        floor, painted = self._floor, self._painted
        radius_squared = radius * radius
        first_column = max(0, int((x - radius) // CELL_SIZE))
        last_column = min(COLUMNS - 1, int((x + radius) // CELL_SIZE))
        first_row = max(0, int((y - radius) // CELL_SIZE))
        last_row = min(ROWS - 1, int((y + radius) // CELL_SIZE))
        for row in range(first_row, last_row + 1):
            dy = (row + 0.5) * CELL_SIZE - y
            for column in range(first_column, last_column + 1):
                dx = (column + 0.5) * CELL_SIZE - x
                if dx * dx + dy * dy > radius_squared:
                    continue
                cell = row * COLUMNS + column
                before = floor[cell]
                if before == paint:
                    continue
                if before:
                    painted[before - 1] -= 1
                painted[seat] += 1
                floor[cell] = paint
```

- **Só o quadrado à volta do círculo:** as colunas e linhas que o círculo pode tocar, cortadas aos limites da arena. Uma mancha perto da borda pinta só a parte de dentro. São no máximo 5 × 5 = 25 casas a ver numa bola, e 2 × 2 numa gota, e não 1200.
- **Dentro do círculo:** compara o quadrado da distância ao centro da casa com o quadrado do raio. Evita a raiz quadrada, que não é precisa para comparar.
- **A contagem:** uma casa que já era desta cor não conta. Uma que era do outro tira-lhe uma (`painted[before - 1] -= 1`). Assim o marcador desce para quem perde casas.

### `_snapshot`: a fotografia do tick

**Problema:** o estado leva o chão em bytes imutáveis, e copiar 1200 bytes em cada tick seria trabalho perdido na maior parte dos ticks. As gotas têm de sair dos arrays para o estado.

```python
    def _snapshot(self, tick: int, events: PaintEvent) -> PaintState:
        if events & (PaintEvent.SPLAT | PaintEvent.DRIP):
            self._floor_bytes = bytes(self._floor)
        left, right = self._painters
        balls = tuple(BallState(seat, ball.x, ball.y, ball.z) for ball, seat in self._flying.items())
        d = self._drops
        drops = tuple(DropState(d.seat[i], round(d.x[i]), round(d.y[i]), round(d.z[i])) for i in range(d.count))
        return PaintState(
            tick, events, self._score, self._outcome,
            (left.snapshot(), right.snapshot()), self._ticks_left, balls, drops, self._floor_bytes,
        )
```

- **O chão só se copia quando muda:** num tick sem `SPLAT` nem `DRIP`, o estado leva a mesma cópia do tick anterior. O `&` junta os bits dos dois eventos e vê se algum está no tick. Pode partilhá-la, porque `bytes` não se muda (imutável). É a ideia do Double Buffer (P4 p.23): quem lê nunca vê o chão a meio de uma mancha.
- **As gotas saem dos arrays arredondadas:** o estado leva-as em inteiros, para caberem no datagrama ([`state.md`](state.md)). O `round` dá o inteiro mais próximo. É o único sítio onde cada gota vira um objeto: o estado é imutável, e é ele que vai pela rede e para o desenho. São no máximo 18 por tick.
- O marcador e o resultado vêm da base (`self._score`, `self._outcome`), como no hóquei.

## Números

Medido a 2026-11-30, no PC do António, sem mais nada a correr: o mais rápido de 5 repetições de uma partida inteira (3600 ticks), em três corridas. «Os dois a disparar» dá à simulação, sem loop nem IA, duas intenções fixas que andam, rodam e largam um disparo a cada 20 ticks.

| | Tempo por tick |
|---|---|
| Partida inteira, IA contra IA, com o loop | 68–70 µs |
| Só a simulação, os dois a disparar a cada 20 ticks | 41–42 µs |

- É 0,4% de um frame a 60 FPS, como o hóquei (~65–87 µs).
- Estes números são da #24, antes das gotas.

Com as gotas (#25), medido lado a lado com a versão da #24, no mesmo PC, em três corridas alternadas:

| | Antes (#24) | Depois (#25) |
|---|---|---|
| Partida inteira, IA contra IA, com o loop | 69–73 µs | 94–96 µs |
| Só a simulação, os dois a disparar a cada 20 ticks | 42–43 µs | 65–67 µs |

- O tick fica em 0,6% do frame. Do aumento, 6–7 µs são o estado maior: o `State` confere todos os números do corpo, e as 18 vagas das gotas são mais 72. Até 9 µs são os dois sistemas com 18 gotas no ar ([`measure_drops.md`](../../../tools/measure_drops.md)). O resto é passar as gotas para o estado e pintar onde caem.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Subclass Sandbox | P4 pp.28–29 | `PaintSimulation._play`, só com as operações da base |
| Update Method | P4 pp.25–26 | `Painter.update`, chamado em cada tick |
| Double Buffer | P4 p.23 | o chão em `bytes` imutáveis no estado, copiado só quando muda |
| Leis de Newton | P6 p.2 | a bola anda a direito de lado; os jogadores chocam |
| Balística e gravidade | ficha da UC | `LAUNCH_SPEED`, `FLIGHT_SECONDS`, `_shoot`, as aterragens; `DROP_FLIGHT_SECONDS` e `DROP_SPEED` |
| ECS e data oriented design | P9 pp.7–8 | as gotas em `Drops`, corridas pelo `fly` e pelo `land` no `_play` |

Fora dos slides: a contagem incremental das casas, o corte ao quadrado à volta da mancha, comparar quadrados em vez de distâncias.

## O que dizer na defesa

- "A Pinta é a segunda subclasse do `Minigame`. O `_play` mexe os jogadores, avança a física, pinta onde as bolas caem e conta o tempo, só com as operações da base. Aos 60 s chama o `_end_match`, e a base dá a vitória à maior percentagem, ou empate."
- "Cada bola é um corpo da física que voa em arco. Todas sobem à mesma velocidade, por isso voam o mesmo tempo, e o alcance é a velocidade de lado vezes esse tempo: carregar mais dá mais velocidade de lado."
- "Quando a bola cai, rebenta em 6 gotas. As gotas são um ECS: arrays feitos uma vez e dois sistemas, o voo e a aterragem, que o `_play` chama em cada tick. Não estão na física, porque não chocam com nada."
- "O chão é uma grelha de 1200 casas, um byte cada. Uma mancha pinta as casas cujo centro está a menos de 40 do ponto de queda, e a contagem de cada jogador atualiza-se ali, por isso o marcador não conta as 1200 casas em cada tick."

## Perguntas que o docente pode fazer

1. **Onde está o Subclass Sandbox na Pinta?** No `_play`: usa `_step_physics`, `_landings`, `_remove_body`, `_emit`, `_set_score` e `_end_match`, e nunca o mundo da física diretamente.
2. **Como é que a carga dá o alcance?** A carga vai de 0 a 1 num segundo. O alcance é uma reta de 80 a 400. A bola sobe sempre a 400, por isso voa sempre 0,82 s, e a velocidade de lado é o alcance a dividir por esse tempo.
3. **Porque é que todas as bolas voam o mesmo tempo?** Para o jogador ter um ritmo previsível e para a conta ser simples. A alternativa era mudar o ângulo de lançamento, como no mundo real; o alcance dependia então do seno do dobro do ângulo, e o mesmo alcance tinha dois ângulos.
4. **Como sabem onde a bola caiu?** O mundo da física diz que corpos aterraram no passo (`_landings`, ADR 0036 e 0038). A bola aterra no instante certo, por isso o x e o y são o ponto de queda exato.
5. **Porque é que a bola sai do mundo depois de cair?** Já pintou, e não serve para mais nada. No mundo, chocava com os jogadores e entrava no teste de pares, que é O(n²) (P6 p.4).
6. **Como é que o marcador desce?** Quando uma mancha pinta uma casa do outro, a contagem dele perde uma e a do atirador ganha uma. O `_set_score` substitui o marcador inteiro em cada tick (ADR 0037).
7. **Porque contam o tempo em ticks?** Porque o loop corre sempre a 60 ticks por segundo, e somar 3600 vezes o `dt` não dá exatamente 60 s. Com ticks, a partida acaba sempre no tick 3600.
8. **Porque é que o chão vai em `bytes` e não no `bytearray`?** O estado é imutável. O `bytearray` muda a cada mancha; o estado leva uma cópia fixa, feita só quando o chão mudou.
9. **Quantas bolas podem estar no ar?** Quatro por jogador: o voo dura 0,82 s e o intervalo entre disparos é 0,25 s. Um teste prende essa relação, para ninguém mudar uma constante sem dar por isso.
10. **O que falta à Pinta?** A rede (#32), a broad phase (#26), o jogador feito de componentes (#27), o Flyweight no chão (#28), os tipos de disparo (#29), a arena por semente (#30) e a IA com A* (#31).
11. **Porque é que as gotas não são corpos da física, como as bolas?** Porque não chocam com nada e são todas iguais. Na física, cada uma era um `Body` e entrava no teste de pares (O(n²), P6 p.4). Como ECS, um sistema faz o voo de todas de seguida, sem objetos novos.
12. **E se uma bola cair perto da borda?** As gotas que cairiam fora do chão não nascem. Um teste dispara do topo da arena e conta 4 gotas em vez de 6.

Testes: [`tests/test_paint_simulation.py`](../../../tests/test_paint_simulation.md).
