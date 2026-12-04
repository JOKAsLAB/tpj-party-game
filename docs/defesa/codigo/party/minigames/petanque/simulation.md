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
                raise ValueError(f"a stone must keep {STONE_CLEARANCE} from the circle and the jack spots, got {stone}")
            self._add_body(body)
```

- Cada pedra vira um **corpo parado** (`is_static`): massa infinita, nunca se mexe. No choque, só a bola muda de velocidade (P6 p.2).
- **Todos os cantos dentro do campo:** uma pedra meio fora não faz sentido num campo sem paredes.
- **48 de folga** (`STONE_CLEARANCE`, dois diâmetros de bola) até ao círculo e a cada sítio do bolim: a bola sai sempre do círculo, e o bolim nunca nasce dentro de uma pedra.
- A folga mede-se com o **GJK** (`gjk_point`, P6 p.16; [`gjk.md`](../../physics/gjk.md)): a distância de cada ponto à pedra, e não ao centro dela. É o mesmo teste que a física usa quando a bola lhe bate.
- `*self._spots` espalha a lista de sítios dentro do tuplo ([`bases.md`](../../../../bases.md#funções)).
- O estado não leva as pedras: nunca mudam, e os dois PCs leem o mesmo ficheiro.

### `Table`, `table`, `set_table`, `start_throw` e `roll`: o jogo para a procura

**Problema:** a IA que procura (MINIMAX, [`search.md`](search.md)) tem de experimentar lançamentos com as regras verdadeiras, a partir de uma mesa qualquer, sem as escrever outra vez.

```python
@dataclass(frozen=True, slots=True)
class Table:
    jack: JackState
    balls: tuple[BallState, ...]
    thrower: int | None
    aim: float
    balls_left: tuple[int, int]
    starter: int
```

- **A mesa** é um momento da ronda com tudo parado: o bolim, as bolas, quem lança e com que mira, as bolas que faltam e quem começou a ronda. `thrower` a `None` quer dizer que a ronda acabou. É o «estado» do agente da P10 p.9.
- **`starter`** importa porque, com o bolim fora, a ronda recomeça com o mesmo a começar, e isso muda quanto vale a mesa ([`search.md`](search.md)).

**Problema:** a procura tem de pôr no jogo uma mesa qualquer, sem a jogar desde o início; este bloco recusa mesas impossíveis, tira o que está no campo e põe o bolim, as bolas e quem lança, como a mesa diz.

```python
    def set_table(self, table: Table) -> None:
        if table.thrower is None:
            raise ValueError("the round is over: there is no throw to play from this table")
        if not (0 <= table.thrower < PLAYERS and 0 <= table.starter < PLAYERS):
            raise ValueError(f"seats are 0 to {PLAYERS - 1}, got {table.thrower} and {table.starter}")
        if any(not 0 <= left <= BALLS_PER_SEAT for left in table.balls_left):
            raise ValueError(f"each seat has 0 to {BALLS_PER_SEAT} balls left, got {table.balls_left}")
        for _, body in self._balls:
            self._remove_body(body)
        self._balls.clear()
        if self._jack_in:
            self._remove_body(self._jack)
        self._jack = self._new_jack(table.jack.x, table.jack.y)
        self._jack_in = table.jack.in_play
        if self._jack_in:
            self._add_body(self._jack)
        for ball in table.balls:
            body = self._new_ball(ball.x, ball.y)
            self._balls.append((ball.seat, body))
            self._add_body(body)
        self._thrown = [BALLS_PER_SEAT - left for left in table.balls_left]
        self._thrower = table.thrower
        self._starter = table.starter
```

- **`set_table`** tira tudo do mundo e põe a mesa: o bolim, as bolas paradas, quem lança com a sua mira, o outro a apontar em frente. O placar não se toca, porque a procura só lê mesas.
- Recusa uma mesa com a ronda acabada, com mais bolas do que as que há, ou com um lugar que não existe.
- **`_new_ball` e `_new_jack`** fazem os corpos. O `_throw` e o `_make_jack` usam-nos também, por isso as bolas da procura são iguais às do jogo.

**Problema:** a procura tem de correr um lançamento um tick de cada vez, para poder pausar a meio; o `roll` avança um tick com as regras do jogo e diz se ainda há alguma coisa a mexer.

```python
    def roll(self) -> bool:
        if self._phase is Phase.MOVING:
            self._play(_NO_INTENTS, TICK_SECONDS)
        return self._phase is Phase.MOVING
```

- **`start_throw`** lança já, com a mira (dentro do limite, como ao rodar) e a carga dadas.
- **`roll`** corre um tick com o mesmo `_play` da partida, com intenções neutras, e diz se ainda há alguma coisa a mexer. Quando já nada se mexe, **`table`** dá a mesa seguinte.
- **O mesmo `_play`:** a procura vê exatamente o que a partida faria, com o voo, a queda, os choques, as pedras e quem lança a seguir. Um teste confirma que um lançamento pela procura acaba igual ao mesmo lançamento jogado tick a tick.
- Um tick de cada vez, e não o lançamento inteiro: a procura pausa a meio de um lançamento longo, e o frame não para.

### `_play`: um tick

**Problema:** o game loop chama isto 60 vezes por segundo, com as intenções dos dois jogadores.

```python
        remote = self._remote_throw()
        if self._phase is Phase.AIMING:
            undo_seat = self._undo_seat
            if undo_seat is not None and intents[undo_seat].undo:
                self._undo(undo_seat)
            elif remote is not None:
                self.start_throw(*remote)
            else:
                self._aim(intents[self._thrower], dt)
        contacts = self._step_physics(dt)
        if contacts:  # most ticks have none: a flag made and merged each tick slows the AI's search
            self._emit(self._hits(contacts))
        for ball in self._landings():
            ball.vx *= LANDING_KEEP
            ball.vy *= LANDING_KEEP
            self._emit(PetanqueEvent.LAND)
        self._take_out()
```

- **Só quem lança joga**, e só na AIMING. A intenção do outro lugar não se lê. Antes de mirar, o desfazer (`_undo`) e o lançamento que chega pela rede (`_remote_throw`), explicados abaixo.
- **A física avança** (`_step_physics`, da base): voo, atrito, choques com impulsos (P6 p.2). Devolve os contactos que resolveu neste passo ([`world.md`](../../physics/world.md)).
- **Os choques passam a eventos** (`_hits`, abaixo), para o som (#44). Só se olha para eles quando há contactos: na maior parte dos ticks não há nenhum, e fazer e juntar um `PetanqueEvent` vazio em cada tick deixava a procura da IA 3,6% mais lenta (secção Números).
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
        if intent.released and seat != self._remote_seat:  # the remote seat's throws come by TCP
            if self._undo_seat is not None:
                self._history.append(self.table())
            self._throw(seat, self._charged / CHARGE_SECONDS)
            self._charged = 0.0
        elif not intent.charging:
            self._charged = 0.0
```

- A mira roda à velocidade do `turn` (−1 a 1) e fica entre os dois limites.
- A carga soma o tempo premido, até 1,2 s. Ao largar, lança com a fração carregada (um toque lança com 0). Antes de lançar, se o desfazer está ligado, guarda a mesa para o `_undo`; e o `Release` do lugar remoto não lança, porque esse lançamento vem pelo TCP (`_remote_throw`). Os dois explicam-se abaixo.
- **Um tick sem carregar nem largar perde a carga** (o `elif`). A pausa e a perda de foco mandam a intenção neutra (o `Neutral`, P4 Command): sem esta linha, a carga ficava guardada e o toque seguinte lançava com ela. Um teste reproduz o bug, e falhou antes da correção.

**Problema:** pôr a bola no mundo da física com a velocidade que a faz cair à distância da carga, na direção da mira.

```python
        speed = throw_range(charge) / FLIGHT_SECONDS
        aim = self._aims[seat]
        ball = self._new_ball(CIRCLE_X, CIRCLE_Y)
        ball.vx, ball.vy, ball.vz = speed * math.cos(aim), speed * math.sin(aim), LAUNCH_SPEED
```

- **Balística ao contrário:** todas as bolas voam o mesmo tempo, por isso a velocidade ao longo do chão é o alcance a dividir por esse tempo. `cos` e `sin` partem-na em x e y.
- A bola nasce no círculo, parada (`_new_ball`), e recebe as velocidades: ao longo do chão e para cima (`vz`). Só depois entra no mundo da física. A fase passa a MOVING e sai o evento THROW.

### `_undo`: desfazer o último lançamento (#38)

**Problema:** contra a IA, o jogador carrega em U para desfazer o seu último lançamento. O lançamento mexeu em tudo: bolas, bolim, bolas fora, quem lança. Não há conta ao contrário que o desfaça.

```python
        if self._phase is Phase.AIMING:
            undo_seat = self._undo_seat
            if undo_seat is not None and intents[undo_seat].undo:
                self._undo(undo_seat)
            else:
                self._aim(intents[self._thrower], dt)
```

- **No `_play`:** enquanto se aponta, o `undo` do lugar que pode desfazer passa à frente de tudo. Lê-se a intenção desse lugar, seja qual for o que lança: o jogador pode desfazer enquanto a IA pensa.
- **No `_aim`:** antes de cada lançamento, guarda-se a mesa (`self.table()`) no `_history`. Só quando há quem possa desfazer.

**Problema:** o desfazer tem de voltar à mesa de antes do último lançamento do jogador, e levar com ela as respostas da IA; este bloco tira as mesas guardadas de cima até à do jogador e repõe-na.

```python
        history = self._history
        if not any(table.thrower == seat for table in history):
            return
        while history[-1].thrower != seat:
            history.pop()
        self.set_table(history.pop())
        self._emit(PetanqueEvent.UNDO)
```

- **O desfazer da P4 p.7, guardando o estado:** em vez de cada comando saber desfazer-se, guarda-se a mesa de antes e repõe-se (o padrão Memento, fora dos slides; ADR 0053).
- **Tira as mesas de cima até à do jogador:** as que ficam por cima são as respostas da IA, e vão também. Sem nenhum lançamento do jogador nesta ronda, não faz nada.
- **`set_table`** repõe a mesa, como na procura: as bolas, o bolim, as bolas que faltam, quem lança e a mira dele. O outro lugar volta a apontar em frente.
- **O evento `UNDO`** fica no estado do tick, para o ecrã e o som saberem que o campo voltou atrás.
- **Só na ronda:** o `_new_round` esvazia o `_history`. Uma ronda acabada já deu pontos, e desfazê-la mexia no placar.
- **`undo_seat`** vem do construtor: o teclado (0), contra a IA. Por omissão é `None`, e o `Undo` não faz nada; é o que um jogo em rede terá.

### `_remote_throw`: o lançamento que chega pela rede (#39)

**Problema:** na petanca em rede, o anfitrião corre a simulação, e o lançamento do convidado chega por TCP, com a mira e a força que o convidado viu (ADR 0054). O `Release` do convidado, que vem por UDP com atraso, não pode lançar.

```python
class ThrowSource(Protocol):
    def take(self) -> tuple[float, float] | None: ...
```

- **`ThrowSource`** é o que a simulação precisa de saber de onde vêm os lançamentos: algo com `take`. No jogo é a `ThrowInbox` do lobby do anfitrião ([`lobby.md`](../../net/lobby.md)); a simulação não conhece a rede ([bases: Protocol](../../../../bases.md#protocol-contrato-sem-herança)).
- **`remote_seat`** e **`throws`** vêm juntos pelo construtor; sozinhos dão `ValueError`. Contra a IA não se passam.

**Problema:** o lançamento do convidado chega por TCP, e a simulação tem de o lançar no tick em que chega, e não à espera da tecla; este bloco tira o lançamento remoto no início do tick e, se for a vez do convidado, lança-o.

```python
        remote = self._remote_throw()
        if self._phase is Phase.AIMING:
            undo_seat = self._undo_seat
            if undo_seat is not None and intents[undo_seat].undo:
                self._undo(undo_seat)
            elif remote is not None:
                self.start_throw(*remote)
            else:
                self._aim(intents[self._thrower], dt)
```

- **Um lançamento por tick:** o `_remote_throw` tira um da caixa. Se é a vez do lugar remoto, lança-o com o `start_throw`, o mesmo que a procura usa, que prende a mira ao limite.
- **Fora de vez, deita-o fora:** tirar sempre um por tick mantém a caixa vazia entre as vezes. Um lançamento atrasado não fica à espera para sair sozinho na vez seguinte.
- **No `_aim`**, o `Release` do lugar remoto só larga a carga (`intent.released and seat != self._remote_seat`). A carga do convidado sobe na mesma, por UDP, e os dois PCs veem-na a subir.

### `_hits`: o que bateu em quê

**Problema:** o som precisa de saber se uma bola bateu noutra, no bolim ou numa pedra neste tick. A física só dá uma lista de pares de corpos que se tocaram, e duas bolas encostadas também se tocam, sem bater.

```python
HIT_SPEED: float = 20.0  # world units per second two bodies part at, at least, for a touch to be a hit
```

**Problema:** a física só diz que pares de corpos se tocaram; este bloco escolhe os que bateram a sério (depois do choque, afastam-se depressa) e diz se foi numa pedra, no bolim ou entre bolas, para o som.

```python
    def _hits(self, contacts: Sequence[Contact]) -> PetanqueEvent:
        events = PetanqueEvent(0)
        jack = self._jack
        for contact in contacts:
            a, b = contact.a, contact.b
            if (b.vx - a.vx) * contact.normal_x + (b.vy - a.vy) * contact.normal_y < HIT_SPEED:
                continue
            if a.is_static or b.is_static:
                events |= PetanqueEvent.STONE_HIT
            elif a is jack or b is jack:
                events |= PetanqueEvent.JACK_HIT
            else:
                events |= PetanqueEvent.BALL_HIT
        return events
```

- É o irmão do `_puck_hits` do hóquei ([`hockey/simulation.md`](../hockey/simulation.md)): percorre os contactos do passo e liga um bit por tipo de choque.
- **A velocidade a que se afastam.** A normal do contacto é uma seta de `a` para `b`, de comprimento 1 ([`world.md`](../../physics/world.md), `Contact`). `(b.vx - a.vx) * normal_x + (b.vy - a.vy) * normal_y` é a velocidade de `b` vista por `a`, ao longo dessa seta: o produto escalar, a mesma conta do `closing_speed` do `_resolve`. Lá, antes do impulso, é negativa quando se aproximam. Aqui, o `step` já resolveu o choque, por isso é a velocidade a que se afastam depois dele.
- **Encostar não é bater.** Duas bolas paradas, uma contra a outra, tocam-se em cada tick, e o `_resolve` não lhes dá impulso nenhum: afastam-se a 0. Num choque, afastam-se a 60% da velocidade com que chegaram (restituição 0,6): uma bola que chega a 100 u/s afasta-se a 60. O limite, `HIT_SPEED`, fica entre os dois: 20 u/s de afastamento.
- **O limite à chegada.** 20 u/s de afastamento são ~33 u/s à chegada a outra bola ou ao bolim (20 / 0,6). Contra uma pedra, a restituição do par é a menor das duas, 0,4, e o limite passa a 50 u/s à chegada. Para comparar: a meia carga, a bola cai a ~112 u/s. A 33 u/s, o atrito do chão (300 u/s²) para-a em 0,11 s e menos de 2 unidades, por isso só fica sem som o toque de uma bola que já estava a parar. É um valor escolhido por nós, sem medição de escuta; um teste mostra que um encontro a metade do limite não conta e um a 1,5 vezes conta.
- **Uma bola que cai em cima de outra** também conta: a física separa-as no passo em que cai, e a de baixo sai empurrada (num teste, ~110 unidades). Ouve-se o «clac» e vê-se a bola sair; é o tiro da petanca, como no `_step_physics`, acima.
- **Que tipo de choque.** No campo só há três tipos de corpo: as pedras, que são estáticas (`is_static`), o bolim e as bolas. Um contacto com um corpo estático é com uma pedra; senão, se um dos dois é o bolim, é um choque com o bolim; senão, são duas bolas. O bolim contra uma pedra conta como pedra: o som é o de bater em algo parado.
- **O `a is jack or b is jack`** olha para os dois lados, embora hoje o bolim seja sempre o `a`. A grelha dá os pares pela ordem de um ciclo duplo, com o corpo que entrou primeiro no mundo como `a` (o `_find_contacts` do `world.py` documenta-o), e o bolim entra antes de qualquer bola. Mas a ordem de entrada é um pormenor de como a simulação monta a ronda, e nada obriga a mantê-la. Por isso nenhum teste obriga o `or b is jack` a existir: é defensivo.
- Os bits juntam-se com `|=` (`PetanqueEvent` é um `IntFlag`, [`state.md`](state.md)): três bolas a bater no mesmo tick dão um bit e um som. É a saída na transição, de Mealy (P5), como no hóquei.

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
- O `_new_round` tira as bolas do mundo, põe o bolim no sítio seguinte, zera as bolas lançadas, volta as miras para a frente, dá a vez a quem começa e esquece as mesas guardadas para desfazer.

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

- 46 testes (38 no `test_petanque_simulation.py` e 8 no `test_petanque_state.py`). Os mutantes da regra B, da bola fora e da travagem morrem (passo 2, 30 nov), e os do limite `HIT_SPEED` também (#44).
- Com as pedras (#34), medido a 2026-12-01 com um script à parte, o mais rápido de 5 em três corridas: num jogo IA contra IA, o tick passou de 42–45 para 86–91 µs (0,5% do frame). A grelha da física volta a pôr as 4 pedras em cada passo, e as bolas perto delas fazem mais testes.
- Dois jogos IA contra IA acabam aos 105 s de jogo, 5–1, sempre iguais (`test_petanque_ai.py`; medido outra vez a 3 dez, igual na `main` e no ramo da #44).
- Os choques (#44), medidos a 2026-12-03 com um script à parte, a correr à vez a `main` e o ramo: a procura da IA gasta 1719 a 1832 µs por lançamento que prevê, antes. Com o `_hits` chamado em todos os ticks, subiu 3,6% (+66 µs), porque fazia e juntava um `PetanqueEvent` vazio em cada tick. Chamado só com contactos, a diferença fica no ruído (main 1780 a 1896 µs, ramo 1767 a 1895 µs).

## Porquê assim, e o que ficou de fora

- **Regra B** (ADR 0045): lança quem não tem o ponto, como na petanca a sério. A alternância simples (A) era mais fácil, mas tirava a decisão de jogo.
- **Bolim parado num sítio,** e não lançado: menos um lançamento a sincronizar, e os sítios testam-se.
- **Sem paredes:** uma bola que sai do campo está morta. Com paredes, a petanca seria um bilhar.
- **35% ao cair:** com mais, a bola rolava muito e a carga deixava de decidir onde fica.
- **As pedras fixas num JSON,** e não geradas por semente: o tópico aqui é o GJK (ADR 0049). A procura com MINIMAX (#35) simula-as, porque corre esta mesma simulação.
- **A procura usa esta classe, e não uma cópia das regras** (ADR 0050): o `set_table` e o `roll` deixam a IA correr o `_play` verdadeiro. Uma regra que mude aqui muda também na IA. O reverso: o que se junta ao `_play` também pesa na procura, e o `_hits` teve de ser medido por isso.
- **Os choques pela velocidade a que se afastam, e não por cada contacto** (ADR 0058): com cada contacto, duas bolas encostadas ligavam o bit em todos os ticks. Ler a velocidade antes do impulso obrigava a mudar o `world.py`, que é um contrato; depois do impulso, o contacto já traz tudo.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Subclass Sandbox | P4 pp.28–29 | as regras no `_play`; o resto na base `Minigame` |
| Update Method | P4 pp.25–26 | o loop chama `update` a cada tick |
| Leis de Newton: atrito e impulsos | P6 p.2 | a travagem constante e os choques entre bolas e bolim |
| Balística e gravidade | ficha da UC | o voo de 0,78 s; a velocidade pelo alcance |
| Máquina de estados (DFA) | P5 p.8 | AIMING, MOVING e ROUND_OVER |
| GJK | P6 p.16 | a folga das pedras no `_place_stones`; a bola contra as pedras, na física |
| Agente: estado e sucessor | P10 p.9 | a `Table`; o `set_table`, o `start_throw` e o `roll` |
| Mealy: o evento sai na transição | P5 | o `_hits` liga os bits dos choques; o `_take_out` o da bola fora |
| Narrow phase: o contacto e a normal | P6 p.9 | o `_hits` lê a normal de cada contacto que a física devolve |

Fora dos slides: a velocidade ao longo da normal como produto escalar, e o limite que separa um choque de um encosto.

## O que dizer na defesa

- "A petanca é uma simulação pura: recebe intenções, avança um tick e publica um estado. Só quem tem a vez joga, e só quando tudo parou; lança quem não tem o ponto."
- "Todos os lançamentos voam o mesmo tempo, por isso a velocidade é o alcance a dividir por esse tempo. Ao cair, a bola fica com 35% e rola v²/2f, com o atrito constante."
- "Os choques saem dos contactos que a física já resolveu: conta como choque o que se afasta a 20 u/s ou mais, e duas bolas encostadas não contam."

## Perguntas que o docente pode fazer

1. **Como sabem que as bolas param?** O atrito é uma travagem constante que leva a velocidade a 0, e os choques nunca acrescentam energia (restituição até 1).
2. **Porque é que o mesmo jogador pode lançar duas vezes seguidas?** É a regra da petanca: lança quem não tem o ponto, até o tomar ou ficar sem bolas.
3. **E se as duas melhores bolas estiverem à mesma distância?** Ninguém tem o ponto: lança outra vez quem lançou por último; no fim, a ronda não dá pontos.
4. **Porque é que uma bola no ar não sai logo que passa a borda?** Julga-se onde cai, como na Pinta (ADR 0036): o que conta é o chão, e vê-se a bola cair fora antes de sair. Não há bolas que passem a borda no ar e voltem a cair dentro: vista de cima, o voo é uma reta que parte de dentro de um retângulo.
5. **O que impede uma pedra de tapar o bolim?** O `_place_stones` recusa-a ao arrancar: cada pedra fica a 48 do círculo e de cada sítio do bolim, medido com o GJK.
6. **Como é que a IA usa as regras sem as copiar?** Tem uma `PetanqueSimulation` só sua. Põe-lhe a mesa com o `set_table`, lança com o `start_throw` e corre o `_play` verdadeiro com o `roll`, até tudo parar.
7. **Em rede, quem lança a bola do convidado?** O anfitrião, com a mira e a força que chegam por TCP. O `Release` do convidado só larga a carga; o lançamento vem da caixa do lobby, e só na vez dele.
8. **Como distinguem um choque de duas bolas encostadas?** Pela velocidade a que os dois corpos se afastam ao longo da normal, depois de a física resolver o contacto. Encostadas, afastam-se a 0; um choque a sério afasta-as a 60% da velocidade com que chegaram. Conta a partir de 20 u/s de afastamento, ~33 u/s à chegada. Há um teste com duas bolas encostadas e outro com uma bola que chega a outra a metade e a 1,5 vezes desse limite.
9. **Porque é que o `_hits` não corre em todos os ticks?** Porque a IA corre este `_play` em cada tick de cada lançamento que prevê, e a maior parte desses ticks não tem contactos. Chamado sempre, deixava-a 3,6% mais lenta; medimos antes e depois, à vez com a `main`.

Testes: [`tests/test_petanque_simulation.py`](../../../tests/test_petanque_simulation.md).
