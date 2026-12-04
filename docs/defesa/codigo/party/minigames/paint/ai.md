# `party/minigames/paint/ai.py`

**Em resumo:** o jogador do computador na Pinta. Se há uma marca de disparo no chão e chega lá antes do outro, vai buscá-la; senão, procura a casa mais próxima que ainda não é da sua cor, anda até a ter ao alcance, vira-se para ela e carrega exatamente o que é preciso para a bola lá cair. Para andar, encontra o caminho à volta dos blocos com o A\*.

## A ideia, sem código

Pensa em alguém a regar um relvado com uma mangueira, num jardim com canteiros. Olha para o pedaço seco mais perto e, se a mangueira não chega lá, contorna os canteiros pelo caminho mais curto até chegar. Se vê um regador melhor do outro lado do jardim, e mais ninguém vai buscá-lo antes, vai buscá-lo primeiro.

## O código, bloco a bloco

### Constantes

**Problema:** a IA precisa de saber de quanto em quanto tempo volta a escolher, quão certa tem de estar a pontaria, quanto espera entre disparos e quando dá uma casa do caminho por alcançada.

```python
RETARGET_TICKS: int = TICK_RATE // 2  # how often the AI looks for a new target: the floor changes slowly
AIM_TOLERANCE: float = 0.08  # radians off the target that still count as aimed; a tick turns 0.05
WAIT_TICKS: int = math.ceil(SHOT_COOLDOWN * TICK_RATE)  # after a shot, the AI waits as the simulation does
ARRIVE: float = CELL_SIZE  # world units from a cell's centre that count as there: a block may keep the player off it
```

- **`RETARGET_TICKS`:** meio segundo. Escolher percorre as 1200 casas e pode calcular caminhos; fazê-lo duas vezes por segundo chega, porque o chão muda devagar.
- **`AIM_TOLERANCE`:** 0,08 radianos (cerca de 4,6°). Num tick, a pontaria roda 3 × 1/60 = 0,05; com uma tolerância maior do que meio passo, a pontaria acerta sem oscilar.
- **`WAIT_TICKS`:** os ticks do intervalo entre disparos. Se a IA carregasse logo outra vez, o disparo perdia-se no intervalo.
- **`ARRIVE`:** uma casa (20 unidades). Uma casa do caminho junto a um bloco tem o centro a 10 unidades dele, mas o jogador, com raio 18, não chega lá: a física afasta-o. Por isso a IA dá a casa por passada quando está a menos de uma casa do centro.

### `nearest_to_paint`: escolher a casa a pintar

**Problema:** de todas as casas que se podem pintar e não são da IA, qual é a mais próxima a que um disparo chega?

```python
def nearest_to_paint(floor: bytes, blocked: bytes, own: int, x: float, y: float) -> tuple[float, float] | None:
    best: tuple[float, float] | None = None
    best_squared = math.inf
    reach_squared = MIN_RANGE * MIN_RANGE
    for cell, paint in enumerate(floor):
        if paint == own or blocked[cell]:
            continue
        centre_x = (cell % COLUMNS + 0.5) * CELL_SIZE
        centre_y = (cell // COLUMNS + 0.5) * CELL_SIZE
        squared = (centre_x - x) ** 2 + (centre_y - y) ** 2
        if reach_squared <= squared < best_squared:
            best, best_squared = (centre_x, centre_y), squared
    return best
```

- Percorre as casas uma a uma. `%` dá a coluna e `//` a linha; mais meia casa dá o centro.
- Salta as que já são da IA, as que estão debaixo de um bloco (`blocked`, da arena da semente; #30) e as que estão a menos de 80 (`MIN_RANGE`): debaixo dos pés, onde nenhum disparo cai.
- Compara quadrados das distâncias, sem raiz, como o `_splat`.
- **Em linha reta, de propósito:** o disparo voa por cima dos blocos, por isso a distância que conta para pintar é a direta. O caminho só serve para andar.

### `AIPaths`: o caminho para o modo de debug

**Problema:** o F3 tem de desenhar o caminho que a IA planeia, mas a IA não faz parte do estado, e o desenho só lê o estado.

```python
class AIPaths:
    __slots__ = ("cells",)

    def __init__(self) -> None:
        self.cells: list[list[int]] = [[] for _ in range(PLAYERS)]
```

- Um objeto pequeno com uma lista de casas por lugar. A IA escreve a do seu lugar; o desenho só a lê ([`renderer.md`](renderer.md)).
- A `app.py` cria um no `run` e entrega-o pelo construtor aos dois: à IA de cada partida e ao desenho da Pinta ([`app.md`](../../app.md)). Não é global, e cada teste cria o seu.
- **Não vai no estado:** o caminho é um plano da IA, não uma coisa do jogo. O outro PC, em rede, não precisa dele (ADR 0047).

### `PaintAI`: a classe

**Problema:** a IA tem de jogar com as mesmas regras do teclado: ler só o estado e dar comandos.

```python
class PaintAI:
    __slots__ = (
        "_seat", "_own", "_target", "_next_look", "_charging", "_next_charge", "_commands", "_move", "_turn",
        "_arena", "_path", "_pickup_at", "_paths",
    )

    def __init__(self, seat: int, paths: AIPaths | None = None) -> None:
```

- É um **controlador** (Command, P4 pp.3–7): o game loop pergunta-lhe os comandos de cada tick, como ao teclado.
- É um **NPC** (P10 pp.4–5): percebe o mundo (o estado), decide (a marca ou a casa a pintar) e age (os comandos).
- **`_arena`:** gerada a partir da semente do estado, como no desenho, e guardada até a semente mudar.
- **`_path`:** as casas que ainda faltam andar, a primeira à frente. **`_pickup_at`:** o sítio da marca, se o caminho vai para uma.
- **`paths`:** o `AIPaths` onde publica o caminho; sem nenhum, cria um seu, que ninguém lê.

### `poll`: os comandos de um tick

**Problema:** em cada tick, a IA decide se volta a escolher, para onde anda, para onde roda e se começa ou acaba de carregar.

```python
        me = state.players[self._seat]
        if self._goal_gone(tick, state):
            self._choose(tick, state, me)
        move = self._follow(me)
        target = None if self._pickup_at is not None else self._target
        turn, ready, needed = 0.0, False, 0.0
        if target is not None:
            dx, dy = target[0] - me.x, target[1] - me.y
            distance = math.hypot(dx, dy)
            if distance <= MAX_RANGE:
                move = (0.0, 0.0)
                self._path.clear()
            error = math.remainder(math.atan2(dy, dx) - me.aim, math.tau)
            aimed = abs(error) <= AIM_TOLERANCE
            turn = 0.0 if aimed else math.copysign(1.0, error)
            ready = aimed and MIN_RANGE <= distance <= MAX_RANGE
            needed = (distance - MIN_RANGE) / (MAX_RANGE - MIN_RANGE)

        if self._charging and (me.charge >= needed or not ready):
            commands.append(Release(tick))
            self._charging = False
            self._next_charge = tick + WAIT_TICKS
        elif not self._charging and ready and tick >= self._next_charge:
            commands.append(Charge(tick))
            self._charging = True
        if move != self._move:
            self._move = move
            commands.append(Move(tick, *move))
        if turn != self._turn:
            self._turn = turn
            commands.append(Aim(tick, turn))
        return commands
```

- **Escolher outra vez** quando o objetivo acabou (`_goal_gone`, a seguir).
- **Andar** pelo caminho (`_follow`).
- **A casa a pintar já ao alcance:** para de andar e larga o resto do caminho. Daí em diante é como antes: roda até apontar (`atan2` dá o ângulo; `remainder` põe a diferença entre −π e π, para rodar pelo lado mais curto) e carrega até o estado mostrar a carga que lá chega: carga = (distância − 80) ÷ 320, o `shot_range` ao contrário.
- **A caminho de uma marca:** não aponta nem carrega; só anda.
- **Os comandos:** o `Release` sai quando a carga já chega ao `needed` ou o alvo deixou de estar apontado e ao alcance; o `Charge`, quando está apontada, ao alcance e o intervalo acabou; o `Move` e o `Aim`, só quando o valor muda, como no teclado.

### `_goal_gone` e `_choose`: quando e o quê

**Problema:** a IA tem de decidir entre ir buscar uma marca e pintar, e só voltar a decidir quando faz sentido.

```python
    def _goal_gone(self, tick: int, state: PaintState) -> bool:
        if tick >= self._next_look:
            return True
        if self._pickup_at is not None:
            return state.pickup is None
        target = self._target
        return target is None or state.floor[cell_at(*target)] == self._own

    def _choose(self, tick: int, state: PaintState, me: PlayerState) -> None:
        if state.seed != self._arena.seed:
            self._arena = generate_arena(state.seed)
        blocked = self._arena.blocked
        here = cell_at(me.x, me.y)
        self._next_look = tick + RETARGET_TICKS
        pickup = state.pickup
        path = self._pickup_path(pickup, state.players[1 - self._seat], here)
        self._pickup_at = None if path is None or pickup is None else (pickup.x, pickup.y)
        if path is None:
            self._target = target = nearest_to_paint(state.floor, blocked, self._own, me.x, me.y)
            far = target is not None and math.hypot(target[0] - me.x, target[1] - me.y) > MAX_RANGE
            path = find_path(blocked, here, cell_at(*target)) if target is not None and far else None
        self._path[:] = [] if path is None else path
        self._paths.cells[self._seat] = self._path
```

- **Volta a escolher** de meio em meio segundo (cada escolha marca no `_next_look` o tick da seguinte, `RETARGET_TICKS` à frente), quando a marca para onde ia desaparece (alguém a apanhou) ou quando a casa a pintar já é da sua cor.
- **Primeiro a arena:** se a semente do estado mudou, gera-a outra vez, para saber onde estão os blocos. **Depois a marca:** se há uma e a IA lá chega primeiro (`_pickup_path`, a seguir), vai buscá-la.
- **Senão, a casa a pintar:** a mais próxima. Só calcula um caminho se ela estiver para lá do alcance; ao alcance, dispara de onde está.
- **`self._path[:] = ...`** troca o conteúdo da lista sem fazer outra, por isso o `AIPaths` aponta sempre para a mesma lista, e o desenho vê o caminho que vai encurtando.

### `_pickup_path`: vale a pena ir à marca?

**Problema:** a IA só deve ir buscar a marca se lá chegar antes do outro jogador, senão gasta a caminhada à toa; por isso compara o caminho dela com o do outro jogador.

```python
        goal = cell_at(pickup.x, pickup.y)
        mine = find_path(blocked, here, goal)
        if mine is None:
            return None
        theirs = find_path(blocked, cell_at(other.x, other.y), goal)
        if theirs is not None and path_cost(theirs) < path_cost(mine):
            return None
        return mine
```

- Calcula dois caminhos com o A\* ([`pathfinding.md`](pathfinding.md)): o seu e o do outro jogador até à marca. Se o do outro custar menos, ele chega primeiro, e não vale a pena ir.
- O custo é o do caminho à volta dos blocos, e não a distância em linha reta: uma marca atrás de um bloco pode estar «perto» e longe a pé.

### `_follow`: andar pelo caminho

**Problema:** o caminho é uma lista de casas; o teclado só tem um stick. A IA tem de apontar o stick para a casa seguinte e passar à outra quando lá chega.

```python
        path = self._path
        while path:
            x, y = _cell_centre(path[0])
            dx, dy = x - me.x, y - me.y
            distance = math.hypot(dx, dy)
            if distance > ARRIVE:
                return dx / distance, dy / distance
            path.pop(0)
        if self._pickup_at is None:
            return 0.0, 0.0
        dx, dy = self._pickup_at[0] - me.x, self._pickup_at[1] - me.y
        distance = math.hypot(dx, dy)
        return (dx / distance, dy / distance) if distance > 0.0 else (0.0, 0.0)
```

- **O stick aponta para o centro da casa seguinte**, com comprimento 1. As casas a menos de `ARRIVE` contam como passadas e saem da lista.
- **O último troço até à marca** vai direito ao ponto da marca, e não ao centro da casa dela. A marca está em (400, 300), num canto de casa; parar a uma casa do centro (410, 310) deixava o jogador a 33 da marca, fora dos 32 de alcance. Um teste apanhou este caso. Junto da marca nunca há bloco (a arena deixa 60 unidades livres à volta), por isso o troço direito é seguro.
- **A física faz o resto:** o jogador encostado a um bloco escorrega ao longo dele, e o caminho, que não corta cantos, deixa sempre espaço.

## Números

Medido a 2026-12-01, uma partida de 60 s em cada caso:

| | Chão sem blocos | Semente 5 |
|---|---|---|
| Contra um jogador parado (a IA no lugar 1) | 37% contra 0% | 35% contra 0% |
| IA contra IA | 29% contra 27% | 21% contra 28% |

- Contra um jogador parado, a IA antiga (#24) acabava com 25%. A nova vai buscar as marcas, e o disparo largo pinta mais.
- **O A\*:** 0,26 ms por caminho (mediana), 0,41 ms em média e 3,5 ms no pior de 1000 caminhos ao calhas em 50 arenas. Numa partida IA contra IA calculam-se 48 caminhos. O tick médio subiu 4 a 6 µs; um caminho muito longo pode custar, num só tick, cerca de um quinto de um frame.

## Porquê assim, e o que ficou de fora

- **Só anda quando é preciso:** como o disparo voa por cima dos blocos, pintar raramente obriga a andar. O A\* serve para as marcas e para as zonas longe.
- **Ficou de lado engordar os blocos** para o corpo do jogador caber no caminho: as folgas da arena têm exatamente 2 casas, e engordar uma casa fechava-as. Em vez disso, o caminho não corta cantos e o `ARRIVE` é largo.
- **Ficou de lado calcular o caminho em cada tick:** só quando escolhe, duas vezes por segundo, porque um A\* custa centenas de µs.
- **Ler a carga no estado,** em vez de contar ticks: a IA usa só o que o ecrã mostra (ADR 0008).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Command e controladores | P4 pp.3–7 | `PaintAI.poll` dá os mesmos comandos do teclado |
| NPC | P10 pp.4–5 | perceber (estado), decidir (marca ou casa), agir (comandos) |
| A\*: o caminho mais barato à volta dos blocos | P10 p.13 | `_choose`, `_pickup_path` e `_follow`, com o `find_path` |
| Balística | ficha da UC | a carga precisa, o `shot_range` ao contrário |

Fora dos slides: comparar o custo de dois caminhos para decidir quem chega primeiro, o troço final direito à marca, o `AIPaths` para o debug.

## O que dizer na defesa

- "A IA da Pinta é um controlador, como o teclado. Se há uma marca no chão e chega lá primeiro, vai buscá-la; senão, vai à casa mais próxima que não é sua, e dispara de onde está se lhe chega."
- "Para andar usa o A\* da P10 p.13: o caminho mais barato na grelha, à volta dos blocos. Compara o seu caminho até à marca com o do adversário, e só vai se chegar primeiro. O caminho aparece no F3."

## Perguntas que o docente pode fazer

1. **Como sabe quanto carregar?** Inverte o `shot_range`: carga = (distância − 80) ÷ 320. Carrega até o estado mostrar essa carga, e larga.
2. **Porque é que a casa a pintar se escolhe em linha reta e não pelo caminho?** Porque o disparo voa por cima dos blocos: o que conta para pintar é a distância direta. O caminho só serve para andar.
3. **Como decide se vai à marca?** Calcula com o A\* o seu caminho e o do outro jogador até ela. Só vai se o seu custar o mesmo ou menos.
4. **A IA faz batota?** Não: só lê o `PaintState`, o mesmo que o ecrã desenha, e só dá os comandos do teclado. Os blocos, tira-os da semente do estado.
5. **Porque é que o caminho não se calcula em cada tick?** Porque um A\* custa em média 0,4 ms. Duas vezes por segundo chega, porque o chão muda devagar.
6. **O caminho vai no estado?** Não: é um plano da IA. Vai num objeto à parte, que o desenho lê no modo de debug.

Testes: [`tests/test_paint_ai.py`](../../../tests/test_paint_ai.md).
