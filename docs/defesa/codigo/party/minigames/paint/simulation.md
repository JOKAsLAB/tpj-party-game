# `party/minigames/paint/simulation.py`

**Em resumo:** as regras da Pinta a arena. Cada jogador anda, aponta e carrega um disparo; quanto mais carrega, mais longe vai a bola de tinta. A bola voa em arco e pinta o chão à volta do sítio onde cai, por cima de qualquer tinta que lá esteja, e rebenta em gotas que pintam um pouco mais longe. Aos 60 segundos ganha quem tem mais chão pintado, ou é empate.

## A ideia, sem código

Pensa num jogo de balões de água num pátio de azulejos. Atiras um balão: ele sobe, desce e rebenta, e os azulejos à volta ficam com a tua cor. Os salpicos saltam um pouco mais e mancham mais uns azulejos. Se o outro acertar no mesmo sítio, os azulejos passam a ser dele. No fim do intervalo, conta-se quem tem mais azulejos.

No código, o pátio é a grelha de 40 × 30 casas, cada balão é um corpo da física que voa em arco, os salpicos são as gotas, guardadas em arrays ([`drops.md`](drops.md)), e o recreio acaba ao fim de 3600 ticks.

## O código, bloco a bloco

### Importações e constantes

**Problema:** as regras precisam de números com nome: o tamanho da arena, as velocidades, o alcance, o tempo da partida.

```python
SHOTS.check_spots(ARENA_WIDTH, ARENA_HEIGHT)  # a pick-up spot off the floor stops the game while it loads
MATCH_SECONDS: int = 60  # design.md: after 60 s the larger area wins
MATCH_TICKS: int = MATCH_SECONDS * TICK_RATE  # the time counts ticks, which the loop keeps at TICK_RATE
MIN_RANGE: float = 80.0  # world units a tap reaches: past the player's own feet
MAX_RANGE: float = 400.0  # a full charge: half the arena's width
BALL_MASS: float = 0.1  # a ball that lands on a player barely nudges it, in the step it lands
PICKUP_RADIUS: float = 14.0  # world units: a pick-up on the floor, as the renderer draws it
PICKUP_REACH: float = PLAYER_RADIUS + PICKUP_RADIUS  # a player whose centre is this close takes it
PICKUP_TICKS: int = round(SHOTS.every_seconds * TICK_RATE)  # from the start, or the last taken, to the next
DROP_REACH: float = 70.0  # world units from the splat's centre where a drop lands: past the splat's edge
DROP_LAUNCH_SPEED: float = 160.0  # world units per second upwards: a short hop, under a ball's height
DROP_FLIGHT_SECONDS: float = time_to_land(0.0, DROP_LAUNCH_SPEED, GRAVITY)  # 0.33 s
DROP_SPEED: float = DROP_REACH / DROP_FLIGHT_SECONDS  # along the floor, to land DROP_REACH away
DROP_SPLAT_RADIUS: float = 15.0  # a drop paints the 1 to 4 cells whose centre is this close
```

- **O tamanho da arena e as partidas** (`CELL_SIZE`, `ARENA_WIDTH`, `ARENA_HEIGHT`, `START`) estão desde a #30 no [`arena.py`](arena.md), que os usa para pôr os blocos longe das partidas. O `simulation.py` importa-os de lá; quem já os lia daqui (o desenho, a IA, os testes) continua a lê-los daqui. Ficaram lá para não haver importação circular: este ficheiro importa o `arena.py`, e o `arena.py` não pode importar este.
- **O tempo conta-se em ticks:** 60 s × 60 ticks por segundo = 3600. Contar ticks e não somar `dt` evita o erro de arredondamento que o hóquei já tinha encontrado (60 somas de 1/60 não dão bem 1).
- **O disparo:** os números de cada tipo (a velocidade para cima, o raio da bola, o da mancha e as gotas) vêm dos protótipos do [`shots.py`](shots.md), lidos do `shots.json` (#29). O normal sobe a 400 por segundo; com g = 980, fica no ar `time_to_land(0, 400, 980)` = 2 × 400 / 980 ≈ 0,82 s (balística, ficha; [`world.md`](../../physics/world.md)). As bolas do mesmo tipo voam todas o mesmo tempo, por isso o alcance só depende da velocidade de lado.
- **As apanhas (#29):** uma marca no chão tem raio 14, e quem tiver o centro a menos de 18 + 14 = 32 apanha-a. Aparecem 8 s depois de a anterior ser apanhada, contados em ticks (480).
- **Os sítios das marcas, conferidos ao carregar:** o `shots.json` diz onde as marcas aparecem, mas não sabe o tamanho da arena; a simulação sabe, porque o importa do `arena.py`. Por isso, logo a seguir às importações, pede ao `SHOTS` que confira os sítios (`check_spots`, no [`shots.py`](shots.md)). Um sítio fora do chão dá `ValueError` ao arrancar o jogo, em vez de uma marca que ninguém apanha, e que trava as seguintes, ou de um erro no `pack` do estado a meio da partida, com um sítio negativo. É uma linha solta no módulo, e não código dentro de uma função: corre uma vez, quando o Python importa o ficheiro ([bases: Módulos e imports](../../../../bases.md#módulos-e-imports)).
- **O alcance:** de 80 (um toque) a 400 (carga cheia, 1 s). 80 é mais do que o raio do jogador, por isso a bola nunca cai em cima de quem a atirou.
- **O intervalo entre disparos** (`SHOT_COOLDOWN`, no [`player.py`](player.md)): 0,25 s. Em 0,82 s de voo cabem no máximo 4 disparos, o número de lugares de cada jogador no estado.
- **A mancha:** a do normal tem raio 40, que apanha cerca de 13 casas (π × 2² ≈ 12,6 casas de 20 × 20). É 1% do chão.
- **As gotas (ADR 0040):** cada bola que cai atira 6, uma a cada 60°. Sobem a 160 por segundo e ficam no ar 2 × 160 / 980 ≈ 0,33 s; de lado andam 70 ÷ 0,33 ≈ 214 por segundo, para caírem a 70 do centro, fora da mancha de 40. Cada uma pinta as casas cujo centro está a menos de 15: 1 casa se cair no meio de uma, até 4 se cair num canto.
- **As direções das gotas** vêm de cada protótipo, já feitas em `cos` e `sin` ao ler o ficheiro: 4, 6 ou 8, conforme o tipo. Assim cada salpico não volta a calcular senos.

### `_block_body`: um bloco como corpo da física

**Problema:** a física só conhece corpos; um bloco da arena, que está em casas, tem de virar um retângulo no mundo.

```python
def _block_body(block: Block) -> Body:
    half_width, half_height = block.width * CELL_SIZE / 2, block.height * CELL_SIZE / 2
    corners = (
        (-half_width, -half_height), (half_width, -half_height), (half_width, half_height), (-half_width, half_height),
    )
    x, y = block.column * CELL_SIZE + half_width, block.row * CELL_SIZE + half_height
    return Body(Polygon(corners), x, y, is_static=True)
```

- O `Polygon` guarda os cantos em volta do centro do corpo, por isso o retângulo é de −metade a +metade em cada eixo, e o corpo fica no centro do bloco.
- **`is_static=True`:** o corpo nunca se mexe; num choque, só o jogador recua (massa infinita, P6 p.2; [`body.md`](../../physics/body.md)).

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
- **`landing_point`:** o alcance na direção da pontaria. O `cos` e o `sin` dão o passo em x e em y de uma direção com esse ângulo: é a mesma conta da rotação 2D do `outline.py`. O desenho marca este ponto enquanto o jogador carrega. A IA não o chama: faz a conta ao contrário, da distância ao alvo para a carga ([`ai.md`](ai.md)).

### O jogador, noutro ficheiro

O jogador (`Painter`) e as suas constantes (o tamanho, a velocidade, a rotação, a carga e o intervalo entre disparos) estão no [`player.py`](player.md), feito de três componentes: o movimento, a pontaria e o disparo (Component, P4 pp.32–33; ADR 0041). A simulação só lhe pede três coisas: o `update` em cada tick, que devolve a carga do disparo a fazer ou `None`; o `confine`, depois do passo da física; e o `snapshot`, para o estado.

### `PaintSimulation`: a classe e o que guarda

**Problema:** a partida tem de guardar os jogadores, as bolas no ar, o chão e quanto tempo falta, e chegar à física só pela base.

```python
class PaintSimulation(Minigame[PaintState, PaintEvent]):
    __slots__ = (
        "_painters", "_flying", "_drops", "_drip", "_floor", "_painted", "_floor_bytes", "_ticks_left",
        "_pickup", "_pickup_wait", "_pickups_made", "_arena",
    )

    def __init__(self, seed: int = OPEN_SEED) -> None:
        super().__init__(PaintEvent(0))
        self._arena: Arena = generate_arena(seed)
        self._painters: tuple[Painter, Painter] = (
            Painter(*START[0], ARENA_WIDTH, ARENA_HEIGHT, SHOTS.prototypes[USUAL_SHOT]),
            Painter(*START[1], ARENA_WIDTH, ARENA_HEIGHT, SHOTS.prototypes[USUAL_SHOT]),
        )
        self._flying: dict[Body, Shot] = {}  # each ball in the air and its shot, a clone, oldest first
        self._drops: Drops = Drops(MAX_DROPS)  # the state has a slot for each
        self._drip: Paint = self._drop_paints  # made once: `land` calls it for every drop that lands
        self._floor: bytearray = bytearray(CELLS)  # who painted each cell last; NO_PAINT if nobody
        self._painted: list[int] = [0] * PLAYERS  # cells of each seat's paint, kept as they change
        self._floor_bytes: bytes = bytes(self._floor)  # the floor the last state showed
        self._ticks_left: int = MATCH_TICKS
        self._pickup: PickupState | None = None  # the pick-up on the floor, if any
        self._pickup_wait: int = PICKUP_TICKS  # ticks until the next pick-up shows, while there is none
        self._pickups_made: int = 0  # the next one's spot and kind follow, in turn
        for painter in self._painters:
            self._add_body(painter.body)
        for block in self._arena.blocks:
            self._add_body(_block_body(block))
```

- É a segunda subclasse do `Minigame` (Subclass Sandbox, P4 pp.28–29; [`minigame.md`](../../core/minigame.md)), depois do hóquei.
- **Os dois começam com o tiro de sempre** (#137): `SHOTS.prototypes[USUAL_SHOT]`, o mesmo nome que o estado usa para o tiro de quem não apanhou nada ([`state.md`](state.md)). Antes estava escrito `[0]`, um número mágico que dizia o mesmo sem o nome.
- **A semente (`seed`) dá a arena** (#30, PCG, P10; [`arena.md`](arena.md)). Cada bloco entra no mundo da física como um corpo parado (`_block_body`, a seguir): os jogadores param contra ele, como contra as barras do hóquei, e as bolas e as gotas, que estão no ar, passam por cima. Por omissão a semente é `OPEN_SEED` (0), o chão sem blocos, que é o dos testes; o jogo sorteia outra.
- **`super().__init__(PaintEvent(0))`:** sem `points_to_win`. Nenhum marcador acaba a partida; acaba o relógio, com o `_end_match` (ADR 0037).
- **`_flying`:** um dicionário (`dict`, uma tabela de chave para valor, como uma lista telefónica) de cada bola no ar para o seu disparo, o clone do protótipo que a fez (#29), que diz de quem é e como pinta. O `Body` compara-se por identidade (`eq=False`), por isso pode ser chave. Um dicionário guarda a ordem de entrada, por isso as bolas saem no estado da mais velha para a mais nova.
- **`_floor`:** um `bytearray`, a versão que se pode mudar de uma fila de bytes. Uma casa muda com `floor[cell] = paint`, sem criar nada.
- **`_painted`:** quantas casas tem cada lugar. Atualiza-se em cada mancha, para o marcador não ter de contar as 1200 casas em cada tick.
- **`_floor_bytes`:** a cópia imutável que vai no estado (explicada no `_snapshot`).
- **`_drops`:** as gotas no ar, em arrays com lugar para `MAX_DROPS` = 16, as vagas do estado ([`drops.md`](drops.md)).
- **`_pickup`, `_pickup_wait` e `_pickups_made`:** a marca no chão (ou `None`), os ticks até à próxima, e quantas já apareceram, para a próxima ter o sítio e o tipo seguintes (#29).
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
            shot = self._flying.pop(ball)
            self._splat(ball.x, ball.y, shot.seat, shot.splat_radius)
            self._splash(ball.x, ball.y, shot)
            self._remove_body(ball)
            self._emit(PaintEvent.SPLAT)
        for painter in self._painters:
            painter.confine()
        self._offer_pickup()
        first, second = self._painted
        paintable = self._arena.paintable
        self._set_score(first * PERCENT_MAX // paintable, second * PERCENT_MAX // paintable)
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
- **5. Dentro da arena:** se um empurrou o outro para fora, volta. Depois, a marca no chão aparece ou é apanhada (`_offer_pickup`, mais abaixo): com os jogadores já onde acabam o tick.
- **6. Marcador:** a percentagem inteira de casas de cada um. `//` arredonda para baixo, por isso os dois somam no máximo 100.
- **7. Relógio:** menos um tick. No último, `_end_match`: ganha a maior percentagem, ou é empate. A partir daí a base já não chama o `_play`, e tudo fica parado.

### `_shoot`: uma bola sai

**Problema:** a bola tem de cair a `shot_range(charge)` do jogador, na direção da pontaria.

```python
    def _shoot(self, seat: int, painter: Painter, charge: float) -> None:
        body = painter.body
        shot = painter.launcher.shoot(seat)
        speed = shot_range(charge) / shot.flight_seconds
        angle = painter.aim.angle
        ball = Body(
            Circle(shot.ball_radius), body.x, body.y,
            vx=speed * math.cos(angle), vy=speed * math.sin(angle), mass=BALL_MASS, vz=shot.launch_speed,
        )
        self._flying[ball] = shot
        self._add_body(ball)
```

- **A conta da balística (ficha):** no ar, nada trava a bola de lado (1.ª lei de Newton, P6 p.2), por isso anda a velocidade constante. Distância = velocidade × tempo, logo velocidade = alcance ÷ tempo de voo.
- A bola nasce no centro do jogador, com `vz = 400`, por isso está no ar desde o primeiro passo (`is_airborne`), e não choca com o próprio jogador.
- **Um objeto por bola:** cada disparo cria um `Body`. É um objeto por disparo, não por frame, por isso não fere a regra dos caminhos quentes. As bolas ficam na física porque são poucas e chocam com os jogadores; as gotas, muitas e todas iguais, são o ECS (ADR 0040).

- **O disparo é um clone (Prototype, P4 pp.15–17):** o `Launcher` do jogador devolve uma cópia do protótipo que o jogador tem, com o lugar dele ([`player.md`](player.md)). A simulação nunca pergunta o tipo: lê do clone a velocidade, o raio e o tempo de voo.

### `_splash` e `_drop_paints`: a bola rebenta em gotas

**Problema:** quando uma bola cai, as gotas têm de sair do ponto de queda em direções certas, sem cair fora do chão nem passar o lugar que o estado tem para elas.

```python
    def _splash(self, x: float, y: float, shot: Shot) -> None:
        if not _inside(x, y):
            return
        for cos, sin in shot.directions:
            if not _inside(x + DROP_REACH * cos, y + DROP_REACH * sin):
                continue
            if not self._drops.add(shot.seat, x, y, DROP_SPEED * cos, DROP_SPEED * sin, DROP_LAUNCH_SPEED):
                return

    def _drop_paints(self, x: float, y: float, seat: int) -> None:
        self._splat(x, y, seat, DROP_SPLAT_RADIUS)
```

- **Uma gota por direção:** sai do ponto de queda, com a velocidade de lado que a leva a 70, e sobe a 160. O `add` escreve-a nos arrays ([`drops.md`](drops.md)).
- **Fora do chão, não nasce:** uma bola que caiu fora da arena (um disparo cheio virado para a borda) não tem gotas. Uma gota que cairia fora também não. O `_inside` confere o ponto. Como a gota vai em linha reta de um ponto dentro para outro dentro, e a arena é um retângulo, passa sempre por dentro. Por isso a posição dela cabe sempre num inteiro sem sinal, no estado.
- **As gotas de cada tipo:** as direções vêm do disparo: 4 no rápido, 6 no normal, 8 no largo.
- **Sem lugar, fica por ali:** se os arrays estão cheios (16 gotas), o `add` devolve `False`, e o salpico acaba com as gotas que já pôs. Só acontece com os dois a disparar o mais depressa possível. Há um teste para isso.
- **`_drop_paints`:** uma gota pinta como uma bola, com o raio pequeno. O `_splat` recebe o raio, e serve as duas.

### `_offer_pickup`: as marcas no chão

**Problema:** de tempos a tempos, uma marca tem de aparecer num sítio e com um tipo à vez, e quem passa por cima fica com esse tipo de disparo.

```python
    def _offer_pickup(self) -> None:
        pickup = self._pickup
        if pickup is None:
            self._pickup_wait -= 1
            if self._pickup_wait == 0:
                made = self._pickups_made
                x, y = SHOTS.spots[made % len(SHOTS.spots)]
                kind = 1 + made % (len(SHOTS.prototypes) - 1)
                self._pickup = PickupState(kind, round(x), round(y))
                self._pickups_made = made + 1
            return
        for painter in self._painters:
            body = painter.body
            if math.hypot(body.x - pickup.x, body.y - pickup.y) <= PICKUP_REACH:
                painter.launcher.load(SHOTS.prototypes[pickup.kind], SHOTS.lasts_seconds)
                self._pickup = None
                self._pickup_wait = PICKUP_TICKS
                return
```

- **Sem marca, conta:** a espera desce um tick de cada vez. Quando chega a 0, a marca aparece no sítio seguinte, com o tipo seguinte. O `%` (resto da divisão) dá a volta às listas. O tipo 0, o normal, nunca aparece: `1 + made % 2` dá 1, 2, 1, 2…
- **Com marca, vê quem a apanha:** o primeiro jogador cujo centro está a menos de `PICKUP_REACH` fica com o protótipo desse tipo durante 6 s (`load`, no [`player.md`](player.md)). A marca sai, e a espera recomeça.
- **A marca vai no estado** como um `PickupState`, para o desenho a mostrar e o outro PC a ver ([`state.md`](state.md)).

### `_splat`: a tinta no chão

**Problema:** pintar as casas cujo centro está dentro do círculo da mancha, sem percorrer as 1200, e manter a contagem de cada lugar certa. A mancha de uma bola tem raio 40; a de uma gota, 15.

```python
    def _splat(self, x: float, y: float, seat: int, radius: float) -> None:
        paint = paint_of(seat)
        floor, painted, blocked = self._floor, self._painted, self._arena.blocked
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
                if before == paint or blocked[cell]:
                    continue
                owner = INKS[before].owner
                if owner is not None:
                    painted[owner] -= 1
                painted[seat] += 1
                floor[cell] = paint
```

- **Só o quadrado à volta do círculo:** as colunas e linhas que o círculo pode tocar, cortadas aos limites da arena. Uma mancha perto da borda pinta só a parte de dentro. São no máximo 5 × 5 = 25 casas a ver numa bola, e 2 × 2 numa gota, e não 1200.
- **Dentro do círculo:** compara o quadrado da distância ao centro da casa com o quadrado do raio. Evita a raiz quadrada, que não é precisa para comparar.
- **A contagem:** uma casa que já era desta cor não conta. Uma que era do outro tira uma ao dono dela. Quem é o dono, diz a tinta de antes: `INKS[before].owner`, o objeto partilhado de cada tinta (Flyweight, P4 pp.8–11; [`state.md`](state.md)). O chão limpo não tem dono (`None`). Assim o marcador desce para quem perde casas.

### `_snapshot`: a fotografia do tick

**Problema:** o estado leva o chão em bytes imutáveis, e copiar 1200 bytes em cada tick seria trabalho perdido na maior parte dos ticks. As gotas têm de sair dos arrays para o estado.

```python
    def _snapshot(self, tick: int, events: PaintEvent) -> PaintState:
        if events & (PaintEvent.SPLAT | PaintEvent.DRIP):
            self._floor_bytes = bytes(self._floor)
        left, right = self._painters
        balls = tuple(BallState(shot.seat, ball.x, ball.y, ball.z, shot.kind) for ball, shot in self._flying.items())
        d = self._drops
        drops = tuple(DropState(d.seat[i], round(d.x[i]), round(d.y[i]), round(d.z[i])) for i in range(d.count))
        return PaintState(
            tick, events, self._score, self._outcome,
            (left.snapshot(), right.snapshot()), self._ticks_left, balls, drops, self._floor_bytes, self._pickup,
            self._arena.seed,
        )
```

- **O chão só se copia quando muda:** num tick sem `SPLAT` nem `DRIP`, o estado leva a mesma cópia do tick anterior. O `&` junta os bits dos dois eventos e vê se algum está no tick. Pode partilhá-la, porque `bytes` não se muda (imutável). É a ideia do Double Buffer (P4 p.23): quem lê nunca vê o chão a meio de uma mancha.
- **As gotas saem dos arrays arredondadas:** o estado leva-as em inteiros, para caberem no datagrama ([`state.md`](state.md)). O `round` dá o inteiro mais próximo. É o único sítio onde cada gota vira um objeto: o estado é imutável, e é ele que vai pela rede e para o desenho. São no máximo 16 por tick.
- **O estado leva a semente**, e não os blocos: o desenho e a IA voltam a gerar a arena a partir dela (ADR 0046).
- **As bolas levam o tipo** do seu disparo, para o desenho as fazer do tamanho certo, e o estado leva a marca no chão.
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

- O tick fica em 0,6% do frame. Do aumento, 6–7 µs são o estado maior: o `State` confere todos os números do corpo, e as 18 vagas das gotas são mais 72. Até 9 µs são os dois sistemas com 18 gotas no ar (`tools/measure_drops.py`). O resto é passar as gotas para o estado e pintar onde caem.

Com os tipos de disparo (#29), lado a lado com a versão da #28, em três corridas: a partida IA contra IA passou de 95–98 para 97–104 µs, e a simulação com os dois a disparar de 66–69 para 72–76 µs. O estado tem mais 3 bytes por tick para conferir e cada disparo faz um clone.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Subclass Sandbox | P4 pp.28–29 | `PaintSimulation._play`, só com as operações da base |
| Update Method | P4 pp.25–26 | `Painter.update`, chamado em cada tick ([`player.md`](player.md)) |
| Flyweight | P4 pp.8–11 | o dono de cada tinta, lido do `Ink` partilhado no `_splat` |
| Component | P4 pp.32–33 | o `Painter`, feito de componentes ([`player.md`](player.md)) |
| Double Buffer | P4 p.23 | o chão em `bytes` imutáveis no estado, copiado só quando muda |
| Leis de Newton | P6 p.2 | a bola anda a direito de lado; os jogadores chocam |
| Balística e gravidade | ficha da UC | o tempo de voo de cada tipo, `_shoot`, as aterragens; `DROP_FLIGHT_SECONDS` e `DROP_SPEED` |
| Prototype | P4 pp.15–17 | o `_shoot` pede um clone ao `Launcher`; o `_offer_pickup` troca o protótipo do jogador |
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
5. **Porque é que a bola sai do mundo depois de cair?** Já pintou, e não serve para mais nada. No mundo, chocava com os jogadores e pesava em cada passo da física, na grelha da broad phase e nos testes de contacto (P6 pp.4–8).
6. **Como é que o marcador desce?** Quando uma mancha pinta uma casa do outro, a contagem dele perde uma e a do atirador ganha uma. O `_set_score` substitui o marcador inteiro em cada tick (ADR 0037).
7. **Porque contam o tempo em ticks?** Porque o loop corre sempre a 60 ticks por segundo, e somar 3600 vezes o `dt` não dá exatamente 60 s. Com ticks, a partida acaba sempre no tick 3600.
8. **Porque é que o chão vai em `bytes` e não no `bytearray`?** O estado é imutável. O `bytearray` muda a cada mancha; o estado leva uma cópia fixa, feita só quando o chão mudou.
9. **Quantas bolas podem estar no ar?** Quatro por jogador: o voo dura 0,82 s e o intervalo entre disparos é 0,25 s. Um teste prende essa relação, para ninguém mudar uma constante sem dar por isso.
10. **A Pinta tem rede, arena por semente e IA?** Tem as três, cada uma no seu ficheiro, fora da simulação. A rede manda só as casas do chão que mudaram (#32, `paint/codec.py`); a arena sai de uma semente (#30, `paint/arena.py`); a IA (`paint/ai.py`) planeia o caminho com o A* (#31, `paint/pathfinding.py`). A broad phase (#26) serve os corpos do mundo, as bolas e os jogadores; as gotas ficaram fora dela, em arrays (nota do ADR 0044).
11. **Porque é que as gotas não são corpos da física, como as bolas?** Porque não chocam com nada e são todas iguais. Na física, cada uma era um `Body`, um objeto, e entrava na broad phase e nos testes de contacto de cada passo, sem nada com que chocar (P6 pp.4–8). Como ECS, um sistema faz o voo de todas de seguida, sem objetos novos.
12. **E se uma bola cair perto da borda?** As gotas que cairiam fora do chão não nascem. Um teste dispara do topo da arena e conta 4 gotas em vez de 6.
13. **Como é que o jogador muda de tipo de disparo?** Passa por cima de uma marca no chão. O `_offer_pickup` dá ao `Launcher` dele o protótipo desse tipo durante 6 s; daí em diante, cada disparo é um clone desse protótipo.
14. **Porque é que a percentagem conta só o chão livre?** Para 100% continuar a querer dizer «o chão todo»: as casas debaixo dos blocos nunca se pintam. O `_set_score` divide pelas casas livres da arena (`paintable`).
15. **As bolas batem nos blocos?** Não: estão no ar, e o mundo não procura choques de corpos no ar (ADR 0036). Só os jogadores, que andam no chão, param contra eles. Uma mancha que cai em cima de um bloco não pinta as casas dele.

Testes: `tests/test_paint_simulation.py`.
