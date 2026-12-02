# `party/minigames/petanque/simulation.py`

**Em resumo:** as regras da petanca. Um jogador de cada vez roda a mira e carrega a força; a bola voa em arco, cai, rola com atrito e choca com as outras. Quando tudo para, lança quem não tem o ponto. Depois da última bola, a ronda dá os pontos a quem tem bolas mais perto do bolim, e ganha quem chega a 5. No campo há pedras, onde as bolas batem e ressaltam.

## A ideia, sem código

Numa petanca a sério, ninguém lança enquanto há bolas a rolar. Quando param, mede-se: quem está mais perto do bolim "tem o ponto", e quem não o tem é que lança a seguir, até o roubar ou ficar sem bolas. No fim, conta-se quantas bolas do vencedor ficaram mais perto do que a melhor do adversário. A simulação faz exatamente isto, tick a tick.

## O código, bloco a bloco

### Constantes: o campo e as bolas

**Problema:** a física e as regras precisam de números com nome: o tamanho do campo, das bolas, o atrito, a força do lançamento.

```python
FIELD_WIDTH: float = 800.0  # world units, as the hockey's rink: the same window
FIELD_HEIGHT: float = 600.0
CIRCLE_X: float = FIELD_WIDTH / 2  # the throwing circle, where every ball leaves from
CIRCLE_Y: float = 540.0  # near the bottom edge, with the field ahead of it
```

- O campo tem o tamanho da janela, como a pista do hóquei. O círculo de lançamento fica ao centro, em baixo.

**Problema:** a física precisa das massas, do ressalto e do atrito, e o voo de um tempo igual em todos os lançamentos.

```python
JACK_MASS: float = 0.3  # lighter than a ball: a ball that hits the jack sends it further than itself
RESTITUTION: float = 0.6  # metal balls part at a little over half the speed they met (ADR 0012)
GROUND_FRICTION: float = 300.0  # world units per second per second: soft ground, a short roll
LAUNCH_SPEED: float = 380.0  # world units per second upwards, the same for every throw
FLIGHT_SECONDS: float = time_to_land(0.0, LAUNCH_SPEED, GRAVITY)  # 0.78 s, for every throw
```

- **Massa do bolim:** 0,3 contra 1 de uma bola. No choque, o impulso empurra mais o mais leve (P6 p.2, ação-reação): uma bola que bate no bolim manda-o para longe.
- **Restituição 0,6:** depois do choque, as bolas afastam-se a 60% da velocidade com que se aproximaram (ADR 0012).
- **Atrito 300:** uma travagem constante, em unidades por segundo por segundo. Tira sempre a mesma velocidade por segundo, por isso a bola para mesmo (ADR 0012).
- **Voo sempre igual:** todas as bolas sobem a 380 e a gravidade é 980, por isso todas voam 0,78 s (`time_to_land`, a fórmula da balística da ficha).

**Problema:** os controlos precisam de limites: até onde a bola vai, a que velocidade a mira roda e quanto tempo dura a carga.

```python
MIN_RANGE: float = 60.0  # world units from the circle where a tap lands: past the thrower's feet
MAX_RANGE: float = 440.0  # where a full charge lands
LANDING_KEEP: float = 0.35  # share of its speed a ball keeps when it lands: the flight decides where it ends up
AIM_SPEED: float = 1.0  # radians per second at full turn: slow, for a precise throw
STRAIGHT: float = -math.pi / 2  # straight ahead, up the screen (radians, clockwise on screen from the right)
AIM_LIMIT: float = 1.2  # radians either side of STRAIGHT: the aim never points back at the thrower
CHARGE_SECONDS: float = 1.2  # holding the charge this long reaches the full range
```

- **Alcance:** de 60 (um toque) a 440 (carga cheia).
- **35% ao cair:** a bola perde quase toda a velocidade no chão. É o voo que decide onde ela fica; o rolar só acerta o fim (ADR 0045).
- **A mira** roda devagar (1 rad/s), para a pontaria ser fina, e nunca aponta para trás: fica a 1,2 rad de cada lado de "em frente".
- **No ecrã, o y cresce para baixo**, por isso "em frente" (para cima) é −π/2.

**Problema:** a partida tem de saber quando acaba, quanto dura a pausa, quem começa e onde fica o bolim em cada ronda.

```python
POINTS_TO_WIN: int = 5  # design.md
ROUND_PAUSE_TICKS: int = 3 * TICK_RATE  # how long the end of a round shows its points
FIRST_STARTER: int = 0  # the seat that throws first in the first round
# Where the jack waits, a spot a round, in turn: all of them reachable, at different distances and sides.
JACK_SPOTS: tuple[tuple[float, float], ...] = (
    (400.0, 260.0), (300.0, 200.0), (520.0, 170.0), (400.0, 320.0), (470.0, 230.0),
)
```

- Ganha quem chega a 5 pontos. O fim de ronda mostra os pontos durante 3 s.
- **O bolim não se lança:** fica à espera num destes sítios, um por ronda, à vez. Estão todos ao alcance (entre 220 e 389 do círculo) e a lados diferentes. Lançar o bolim era mais um lançamento a explicar e a sincronizar, sem matéria nova.

### `throw_range`, `stop_distance` e `landing_point`: as contas do lançamento

**Problema:** a carga tem de dizer onde a bola cai e onde para, e o desenho e a IA precisam das mesmas contas.

```python
def throw_range(charge: float) -> float:
    return MIN_RANGE + (MAX_RANGE - MIN_RANGE) * charge
```

- Uma reta: carga 0 cai a 60, carga 1 a 440, carga 0,5 a 250.

**Problema:** a IA e os testes precisam de saber onde a bola para, e não só onde cai.

```python
def stop_distance(charge: float) -> float:
    reach = throw_range(charge)
    speed = LANDING_KEEP * reach / FLIGHT_SECONDS
    return reach + speed * speed / (2.0 * GROUND_FRICTION)
```

- **A velocidade ao longo do chão** é o alcance a dividir pelo tempo de voo: no ar nada a trava. Ao cair, fica 35% dela.
- **Quanto rola:** com uma travagem constante f, quem vai a v para ao fim de v²/2f. Vem de v² = v₀² − 2·f·d com v = 0 (P6 p.2, leis de Newton; a fórmula não está nos slides, é a cinemática do secundário).
- Números: carga 0 para a 61,2; carga 0,5 a 271,2; carga 1 a 505,7. A física anda em ticks, por isso a bola para cerca de meio tick antes desta conta.

**Problema:** enquanto se carrega, o desenho tem de marcar onde a bola vai cair.

```python
def landing_point(aim: float, charge: float) -> tuple[float, float]:
    reach = throw_range(charge)
    return CIRCLE_X + reach * math.cos(aim), CIRCLE_Y + reach * math.sin(aim)
```

- O ponto onde a bola cairia: o alcance ao longo da mira, a partir do círculo. O desenho marca-o com um anel enquanto se carrega.

### `score_round`: quem tem o ponto, e quanto vale

**Problema:** a meio da ronda, para saber quem lança; no fim, para dar os pontos.

```python
    if not jack.in_play:
        return None, 0
    nearest = [math.inf] * PLAYERS
    for ball in balls:
        nearest[ball.seat] = min(nearest[ball.seat], math.hypot(ball.x - jack.x, ball.y - jack.y))
    first, second = nearest
    if first == second:
        return None, 0
```

- Com o bolim fora, ninguém tem o ponto. Senão, guarda a distância da melhor bola de cada lugar; quem não tem bolas fica com infinito (`math.inf`).
- **Empate exato** (ou nenhuma bola dos dois): ninguém tem o ponto.

**Problema:** com as duas distâncias mais curtas, dar o ponto a quem está mais perto e contar as bolas dele que batem a melhor do outro.

```python
    holder = 0 if first < second else 1
    beaten = nearest[1 - holder]
    points = sum(
        1 for ball in balls if ball.seat == holder and math.hypot(ball.x - jack.x, ball.y - jack.y) < beaten
    )
    return holder, points
```

- Quem tem a bola mais perto tem o ponto, e marca uma por cada bola sua mais perto do que a melhor do outro. Se o outro não tem bolas em jogo (`beaten` infinito), contam todas.

### `next_thrower`: de quem é a vez

**Problema:** a regra B do ADR 0045: lança quem não tem o ponto.

```python
    seat = last if holder is None else 1 - holder
    if balls_left[seat] > 0:
        return seat
    if balls_left[1 - seat] > 0:
        return 1 - seat
    return None
```

- Sem ponto (bolim fora, ou empate), lança outra vez quem lançou por último.
- Se esse já não tem bolas, lança o outro. Sem bolas nenhumas, a ronda acabou (`None`).
- Pode lançar o mesmo duas ou três vezes seguidas: é assim na petanca, e é por isso que o `design.md` deixou de dizer "à vez".

### `PetanqueSimulation`: a classe e o seu estado

**Problema:** guardar tudo o que a ronda precisa entre ticks.

```python
class PetanqueSimulation(Minigame[PetanqueState, PetanqueEvent]):
```

- Herda de `Minigame` (`core/minigame.py`): a base trata do tick, do placar e do fim da partida; a petanca só escreve as regras no `_play`, o método sandbox (Subclass Sandbox, P4 pp.28–29).
- Guarda os sítios do bolim, o número da ronda, o corpo do bolim e se está em jogo, as bolas com o lugar de cada uma, quantas cada lugar lançou, a fase, quem lança, quem começou, a mira de cada lugar, a carga e a pausa.
- **`__init__`** recusa uma lista de sítios vazia ou com um sítio fora do campo: o erro aparece logo, e não a meio de uma ronda. Recebe também as pedras (`stones`, por omissão as do `stones.json`; [`stones.md`](stones.md)), e põe-nas no mundo com o `_place_stones`.

### `_place_stones`: as pedras no campo

**Problema:** as pedras têm de entrar na física como obstáculos parados, e uma pedra mal posta (em cima do bolim, a tapar o círculo) tem de ser recusada logo.

```python
STONE_CLEARANCE: float = 4 * BALL_RADIUS  # room a stone leaves round the circle and the jack's spots: two balls

    def _place_stones(self, stones: Sequence[Stone]) -> None:
        keep_clear = ((CIRCLE_X, CIRCLE_Y), *self._spots)
        for stone in stones:
            body = Body(stone.polygon, stone.x, stone.y, restitution=STONE_RESTITUTION, is_static=True)
            if not all(_inside(stone.x + x, stone.y + y) for x, y in stone.polygon.points):
                raise ValueError(f"a stone must lie on the field, got {stone}")
            if any(gjk_point(body, stone.polygon, x, y)[0] < STONE_CLEARANCE for x, y in keep_clear):
                raise ValueError(...)
            self._add_body(body)
```

- Cada pedra vira um **corpo parado** (`is_static`): massa infinita, nunca se mexe. No choque, só a bola muda de velocidade (P6 p.2).
- **Todos os cantos dentro do campo:** uma pedra meio fora não faz sentido num campo sem paredes.
- **48 de folga** (`STONE_CLEARANCE`, dois diâmetros de bola) até ao círculo e a cada sítio do bolim: a bola sai sempre do círculo, e o bolim nunca nasce dentro de uma pedra.
- A folga mede-se com o **GJK** (`gjk_point`, P6 p.16; [`gjk.md`](../../physics/gjk.md)): a distância de cada ponto à pedra, e não ao centro dela. É o mesmo teste que a física usa quando a bola lhe bate.
- `*self._spots` espalha a lista de sítios dentro do tuplo ([`bases.md`](../../../../bases.md#funções)).
- O estado não leva as pedras: nunca mudam, e os dois PCs leem o mesmo ficheiro.

### `_play`: um tick

**Problema:** o game loop chama isto 60 vezes por segundo, com as intenções dos dois jogadores.

```python
        if self._phase is Phase.AIMING:
            self._aim(intents[self._thrower], dt)
        self._step_physics(dt)
        for ball in self._landings():
            ball.vx *= LANDING_KEEP
            ball.vy *= LANDING_KEEP
            self._emit(PetanqueEvent.LAND)
        self._take_out()
```

- **Só quem lança joga**, e só na AIMING. A intenção do outro lugar não se lê.
- **A física avança** (`_step_physics`, da base): voo, atrito, choques com impulsos (P6 p.2).
- **Cada bola que caiu neste tick** fica com 35% da velocidade, e sai o evento LAND.
- **O corte vem depois da física.** Uma bola que cai mesmo em cima de outra ou do bolim já bateu, no `_step_physics`, à velocidade do voo. É o tiro da petanca: com meia carga, o bolim sai a ~397 u/s e vai parar a ~266 (ADR 0045). Pô-lo antes obrigava a mudar a ordem dentro do `world.py`, que é um contrato.
- **O que saiu do campo** sai do jogo (`_take_out`).

**Problema:** o fim do tick depende da fase: com tudo parado, passa a vez; no fim da ronda, conta a pausa.

```python
        if self._phase is Phase.MOVING and self._at_rest():
            self._pass_turn()
        elif self._phase is Phase.ROUND_OVER:
            self._pause -= 1
            if self._pause == 0:
                self._new_round()
```

- Quando tudo parou, passa a vez. No fim da ronda, conta a pausa e começa a seguinte. Estas três fases são a máquina de estados do `Phase` (o DFA da P5 p.8), descrita em [`p05_fsm.md`](../../../../p05_fsm.md).

### `_aim` e `_throw`: rodar, carregar, lançar

**Problema:** transformar "rodar", "carregar" e "largar" numa bola a voar.

```python
        turned = self._aims[seat] + intent.turn * AIM_SPEED * dt
        self._aims[seat] = min(max(turned, STRAIGHT - AIM_LIMIT), STRAIGHT + AIM_LIMIT)
        if intent.charging:
            self._charged = min(self._charged + dt, CHARGE_SECONDS)
        if intent.released:
            self._throw(seat, self._charged / CHARGE_SECONDS)
            self._charged = 0.0
        elif not intent.charging:
            self._charged = 0.0
```

- A mira roda à velocidade do `turn` (−1 a 1) e fica entre os dois limites.
- A carga soma o tempo premido, até 1,2 s. Ao largar, lança com a fração carregada (um toque lança com 0).
- **Um tick sem carregar nem largar perde a carga** (o `elif`). A pausa e a perda de foco mandam a intenção neutra (o `Neutral`, P4 Command): sem esta linha, a carga ficava guardada e o toque seguinte lançava com ela. Um teste reproduz o bug, e falhou antes da correção.

**Problema:** pôr a bola no mundo da física com a velocidade que a faz cair à distância da carga, na direção da mira.

```python
        speed = throw_range(charge) / FLIGHT_SECONDS
        aim = self._aims[seat]
        ball = Body(
            Circle(BALL_RADIUS), CIRCLE_X, CIRCLE_Y, vx=speed * math.cos(aim), vy=speed * math.sin(aim),
            mass=BALL_MASS, restitution=RESTITUTION, friction=GROUND_FRICTION, vz=LAUNCH_SPEED,
        )
```

- **Balística ao contrário:** todas as bolas voam o mesmo tempo, por isso a velocidade ao longo do chão é o alcance a dividir por esse tempo. `cos` e `sin` partem-na em x e y.
- A bola nasce no círculo, com velocidade para cima (`vz`), e entra no mundo da física. A fase passa a MOVING e sai o evento THROW.

### `_take_out`: bolas e bolim fora

**Problema:** o campo não tem paredes; o que sai fica fora.

```python
        for index in range(len(balls) - 1, -1, -1):
            body = balls[index][1]
            if not body.is_airborne and not _inside(body.x, body.y):
                self._remove_body(body)
                del balls[index]
                self._emit(PetanqueEvent.OUT)
```

- Percorre a lista de trás para a frente, para apagar sem saltar nenhuma.
- **Só no chão:** uma bola no ar pode voar por cima da borda; julga-se onde cai (ADR 0036). Vista de cima, voa em linha reta a partir do círculo, que está dentro do campo, e o campo é um retângulo: se passa a borda no ar, cai fora. Esperar que caia só faz com que se veja a bola cair antes de sair.
- O centro fora conta como fora, e a bola conta como lançada. O bolim fora sai também, e anula a ronda (ADR 0045).

### `_at_rest` e `_pass_turn`: tudo parou, e agora?

**Problema:** saber quando a jogada acabou, e quem lança a seguir.

```python
        for _, body in self._balls:
            if body.is_airborne or body.vx != 0.0 or body.vy != 0.0:
                return False
```

- Tudo parado quer dizer velocidade exatamente 0. Chega sempre: o atrito tira velocidade a cada tick até 0, e um choque nunca acrescenta energia. Não é preciso um tempo máximo por jogada.

**Problema:** com tudo parado, decidir se a ronda acaba ou quem lança a seguir.

```python
        if not self._jack_in:
            self._end_round(None, 0)
            return
        holder, points = score_round(self._jack_state(), self._ball_states())
        seat = next_thrower(holder, self._thrower, self._balls_left())
        if seat is None:
            self._end_round(holder, points)
            return
        self._thrower = seat
        self._phase = Phase.AIMING
```

- Bolim fora: ronda nula. Senão, vê quem tem o ponto e de quem é a vez; sem vez para ninguém, a ronda acaba com os pontos.

### `_end_round` e `_new_round`: pontos e ronda nova

**Problema:** dar os pontos, parar 3 s e recomeçar.

```python
        if holder is not None:
            for _ in range(points):
                self._award_point(holder)
            self._starter = holder
```

- Os pontos dão-se um a um: a base acaba a partida no que chega a 5 e não conta o resto. Quem pontuou começa a ronda seguinte; numa ronda sem pontos, começa o mesmo.
- O `_new_round` tira as bolas do mundo, põe o bolim no sítio seguinte, zera as bolas lançadas, volta as miras para a frente e dá a vez a quem começa.

### `_snapshot`: o estado do tick

**Problema:** publicar o que o desenho, a IA e a rede precisam.

```python
        return PetanqueState(
            tick, events, self._score, self._outcome, self._phase, thrower, self._aims[thrower],
            self._charged / CHARGE_SECONDS, self._balls_left(), self._jack_state(), self._ball_states(),
        )
```

- Um estado imutável, novo em cada tick (ADR 0008). A mira e a carga são as de quem lança.

## Números

- 38 testes (`test_petanque_simulation.py` e `test_petanque_state.py`). Os mutantes da regra B, da bola fora e da travagem morrem (passo 2, 30 nov).
- Com as pedras (#34), medido a 2026-12-01 com um script à parte, o mais rápido de 5 em três corridas: num jogo IA contra IA, o tick passou de 42–45 para 86–91 µs (0,5% do frame). A grelha da física volta a pôr as 4 pedras em cada passo, e as bolas perto delas fazem mais testes.
- Dois jogos IA contra IA acabam aos 105 s de jogo, 5–2, sempre iguais (30 nov, `test_petanque_ai.py`).

## Porquê assim, e o que ficou de fora

- **Regra B** (ADR 0045): lança quem não tem o ponto, como na petanca a sério. A alternância simples (A) era mais fácil, mas tirava a decisão de jogo.
- **Bolim parado num sítio,** e não lançado: menos um lançamento a sincronizar, e os sítios testam-se.
- **Sem paredes:** uma bola que sai do campo está morta. Com paredes, a petanca seria um bilhar.
- **35% ao cair:** com mais, a bola rolava muito e a carga deixava de decidir onde fica.
- **As pedras fixas num JSON,** e não geradas por semente: o tópico aqui é o GJK (ADR 0049). A IA ainda não as vê; a procura com MINIMAX (#35) simula-as.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Subclass Sandbox | P4 pp.28–29 | as regras no `_play`; o resto na base `Minigame` |
| Update Method | P4 pp.25–26 | o loop chama `update` a cada tick |
| Leis de Newton: atrito e impulsos | P6 p.2 | a travagem constante e os choques entre bolas e bolim |
| Balística e gravidade | ficha da UC | o voo de 0,78 s; a velocidade pelo alcance |
| Máquina de estados (DFA) | P5 p.8 | AIMING, MOVING e ROUND_OVER |
| GJK | P6 p.16 | a folga das pedras no `_place_stones`; a bola contra as pedras, na física |

## O que dizer na defesa

- "A petanca é uma simulação pura: recebe intenções, avança um tick e publica um estado. Só quem tem a vez joga, e só quando tudo parou; lança quem não tem o ponto."
- "Todos os lançamentos voam o mesmo tempo, por isso a velocidade é o alcance a dividir por esse tempo. Ao cair, a bola fica com 35% e rola v²/2f, com o atrito constante."

## Perguntas que o docente pode fazer

1. **Como sabem que as bolas param?** O atrito é uma travagem constante que leva a velocidade a 0, e os choques nunca acrescentam energia (restituição até 1).
2. **Porque é que o mesmo jogador pode lançar duas vezes seguidas?** É a regra da petanca: lança quem não tem o ponto, até o tomar ou ficar sem bolas.
3. **E se as duas melhores bolas estiverem à mesma distância?** Ninguém tem o ponto: lança outra vez quem lançou por último; no fim, a ronda não dá pontos.
4. **Porque é que uma bola no ar não sai logo que passa a borda?** Julga-se onde cai, como na Pinta (ADR 0036): o que conta é o chão, e vê-se a bola cair fora antes de sair. Não há bolas que passem a borda no ar e voltem a cair dentro: vista de cima, o voo é uma reta que parte de dentro de um retângulo.
5. **O que impede uma pedra de tapar o bolim?** O `_place_stones` recusa-a ao arrancar: cada pedra fica a 48 do círculo e de cada sítio do bolim, medido com o GJK.

Testes: [`tests/test_petanque_simulation.py`](../../../tests/test_petanque_simulation.md).
