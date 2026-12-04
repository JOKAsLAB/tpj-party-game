# `party/minigames/paint/player.py`

**Em resumo:** o jogador da Pinta, feito de três peças. Uma mexe o corpo, outra roda a pontaria, e a terceira carrega e dispara, com o tipo de disparo que o jogador tiver. Cada peça trata da sua parte e não sabe das outras; o jogador só lhes passa, em cada tick, o que o jogador quer fazer.

## A ideia, sem código

Pensa num carro telecomandado com três módulos encaixados: as rodas, a torre que roda e o canhão. O comando manda o mesmo sinal para os três, e cada um lê a parte que lhe interessa. Trocar o canhão por outro não mexe nas rodas.

No código, o carro é o `Painter`, os módulos são o `Movement`, o `Aim` e o `Launcher`, e o sinal é a intenção do jogador (`PlayerIntent`). É o padrão **Component** da P4 pp.32–33 ([`p04_padroes.md`](../../../../p04_padroes.md#component-pp3233)).

## O código, bloco a bloco

### Constantes

**Problema:** o jogador precisa de números com nome: o tamanho, a velocidade, quanto roda e quanto tempo leva a carregar.

```python
PLAYER_RADIUS: float = 18.0  # world units
PLAYER_MASS: float = 1.0
PLAYER_SPEED: float = 220.0  # world units per second at full stick
PLAYER_RESTITUTION: float = 0.0  # two players that meet stop against each other instead of bouncing
AIM_SPEED: float = 3.0  # radians per second at full turn: half a turn in about a second
CHARGE_SECONDS: float = 1.0  # holding the charge this long reaches the full range
SHOT_COOLDOWN: float = 0.25  # seconds between two shots: so at most MAX_BALLS_PER_SEAT balls of a seat fly at once
```

- Vieram do `simulation.py` com o jogador. Ficam aqui porque são do jogador, e porque o `simulation.py` importa este ficheiro: se este importasse o `simulation.py`, os dois ficavam à espera um do outro (uma importação circular).
- A IA lê o `SHOT_COOLDOWN` daqui, e o desenho lê o `PLAYER_RADIUS`.

### `_wrap` e `_stop_at_edge`

**Problema:** o ângulo da pontaria não pode crescer sem fim com as voltas; e a arena não tem paredes, mas o jogador não pode passar da borda. Uma função resolve cada caso.

```python
def _wrap(angle: float) -> float:
    return math.remainder(angle, math.tau)


def _stop_at_edge(velocity: float, position: float, low: float, high: float, dt: float) -> float:
    return min(max(velocity, (low - position) / dt), (high - position) / dt)
```

- **`_wrap`:** o mesmo ângulo, entre −π e π. `math.remainder` é o resto da divisão por uma volta inteira (`math.tau`, 2π), escolhido o mais perto de zero. Assim o ângulo não cresce sem fim depois de muitas voltas.
- **`_stop_at_edge`:** a velocidade num eixo, cortada para o passo acabar, no máximo, na borda. `(high - position) / dt` é a velocidade que leva exatamente à borda num passo.

### `Movement`: o componente da física

**Problema:** o stick tem de virar velocidade do corpo, sem passar a borda da arena, e o jogador empurrado pelo outro tem de voltar para dentro.

```python
class Movement:
    __slots__ = ("body", "_width", "_height")

    def __init__(self, body: Body, width: float, height: float) -> None:
        self.body: Body = body
        self._width: float = width  # the arena the body stays in
        self._height: float = height

    def update(self, intent: PlayerIntent, dt: float) -> None:
        body = self.body
        stick = math.hypot(intent.move_x, intent.move_y)
        speed = PLAYER_SPEED / stick if stick > 1.0 else PLAYER_SPEED  # a diagonal is no faster
        reach = PLAYER_RADIUS
        body.vx = _stop_at_edge(intent.move_x * speed, body.x, reach, self._width - reach, dt)
        body.vy = _stop_at_edge(intent.move_y * speed, body.y, reach, self._height - reach, dt)
```

- **É o componente do domínio da física** (P4 p.33, o `Physics` do slide). É o único que mexe no corpo.
- **Recebe a arena** (largura e altura), em vez de a ir buscar ao `simulation.py`: assim não há importação circular, e o teste dá-lhe a arena que quiser.
- **Muda a velocidade, não a posição:** quem move o corpo é o mundo da física, no passo seguinte (Update Method, P4 pp.25–26).
- **Na diagonal não anda mais depressa:** com o stick a (1, 1), o comprimento é √2, e a velocidade divide-se por ele.
- O `confine`, a seguir ao passo da física, traz para dentro o jogador que o outro empurrou para fora, e para-o nesse eixo.

### `Aim`: o componente da pontaria

**Problema:** a pontaria roda quando o jogador pede, e só isso; uma peça com um ângulo e uma função trata disto sem mexer no movimento nem no disparo.

```python
class Aim:
    __slots__ = ("angle",)

    def update(self, intent: PlayerIntent, dt: float) -> None:
        self.angle = _wrap(self.angle + intent.turn * AIM_SPEED * dt)
```

- Roda o ângulo 3 radianos por segundo com Q ou E (`turn` a −1 ou 1). O ângulo cresce no sentido dos ponteiros do relógio, porque no ecrã o y cresce para baixo.

### `Launcher`: o componente do disparo

**Problema:** carregar enquanto a tecla está premida, disparar quando se larga, não disparar outra vez antes do intervalo, e fazer o disparo do tipo que o jogador tem.

```python
    def __init__(self, usual: Shot) -> None:
        self._charged: float = 0.0  # seconds the charge has been held, up to CHARGE_SECONDS
        self._cooldown: float = 0.0  # seconds before this player may shoot again
        self._usual: Shot = usual
        self.prototype: Shot = usual  # what the next shot is a clone of
        self._holding: float = 0.0  # seconds left of a picked-up prototype

    def load(self, prototype: Shot, seconds: float) -> None:
        self.prototype = prototype
        self._holding = seconds

    def shoot(self, seat: int) -> Shot:
        return self.prototype.clone(seat)
```

- **O protótipo** (Prototype, P4 pp.15–17; [`shots.md`](shots.md)): o `Launcher` guarda o tipo de disparo que o jogador tem. Começa no de sempre, o `usual`.
- **`shoot`** é o `Spawner` da P4 p.17: cada disparo é um clone do protótipo, com o lugar de quem atira. A simulação chama-o quando faz a bola.
- **`load`** troca de protótipo durante uns segundos: é o que acontece quando o jogador apanha uma marca no chão.

**Problema:** em cada tick, o disparo tem de contar a carga enquanto a tecla está premida, largar o tiro quando ela sobe, recusar um tiro dentro do intervalo e acabar o tipo apanhado quando o tempo passa; este bloco faz tudo isso e diz se há tiro.

```python
    def update(self, intent: PlayerIntent, dt: float) -> float | None:
        self._cooldown = max(self._cooldown - dt, 0.0)
        if self._holding > 0.0:
            self._holding -= dt
            if self._holding <= 0.0:
                self.prototype = self._usual
        if intent.charging:
            self._charged = min(self._charged + dt, CHARGE_SECONDS)
        elif not intent.released:
            self._charged = 0.0
        if not intent.released:
            return None
        charge = self.charge
        self._charged = 0.0
        if self._cooldown > 0.0:
            return None
        self._cooldown = SHOT_COOLDOWN
        return charge
```

- **O tipo apanhado acaba:** os segundos que faltam descem em cada tick, e no fim volta o de sempre.
- **Carregar:** enquanto `charging`, a carga sobe até 1 s. A propriedade `charge` dá-a de 0 a 1.
- **Um tick sem carregar nem largar perde a carga** (o `elif`). A pausa e a perda de foco mandam a intenção neutra (o `Neutral` do teclado, P4 Command): sem esta linha, a carga ficava guardada e o toque seguinte disparava com ela. Um teste reproduz o bug, e falhou antes da correção.
- **Largar:** no tick do `released`, devolve a carga e volta a zero. Um toque (premir e largar no mesmo tick) dispara com carga 0, o alcance mínimo.
- **O intervalo:** um disparo durante o intervalo perde-se, e a carga com ele: o jogador largou a tecla e não saiu nada.
- **Não cria a bola.** Devolve a carga, e a simulação faz a bola, porque a bola vai para o mundo da física, a que só a simulação chega (Subclass Sandbox).
- `float | None` quer dizer "um número, ou nada": `None` é "neste tick não se dispara".

### `Painter`: a entidade

**Problema:** juntar as três peças num jogador, com uma só chamada por tick, e tirar a fotografia dele para o estado.

```python
class Painter:
    __slots__ = ("body", "movement", "aim", "launcher")

    def __init__(self, x: float, y: float, aim: float, width: float, height: float, usual: Shot) -> None:
        self.body: Body = Body(Circle(PLAYER_RADIUS), x, y, mass=PLAYER_MASS, restitution=PLAYER_RESTITUTION)
        self.movement: Movement = Movement(self.body, width, height)
        self.aim: Aim = Aim(aim)
        self.launcher: Launcher = Launcher(usual)

    def update(self, intent: PlayerIntent, dt: float) -> float | None:
        self.movement.update(intent, dt)
        self.aim.update(intent, dt)
        return self.launcher.update(intent, dt)

    def confine(self) -> None:
        self.movement.confine()

    def snapshot(self) -> PlayerState:
        body = self.body
        launcher = self.launcher
        return PlayerState(body.x, body.y, self.aim.angle, launcher.charge, launcher.prototype.kind)
```

- É o `GameObject` da P4 p.33: guarda os componentes e, no `update`, chama o de cada um por ordem.
- **O corpo** é um círculo da física, com massa 1 e restituição 0: dois jogadores que se encontram param um contra o outro, sem ressaltar. O `Movement` recebe o mesmo corpo.
- **O `snapshot`** junta o que cada componente sabe numa fotografia, incluindo o tipo de disparo que o jogador tem, o `PlayerState` do estado ([`state.md`](state.md)).
- **Sem `Graphics` e sem `Input`**, ao contrário do slide: a simulação nunca desenha (ADR 0008), e a intenção já é o input, escrito pelos comandos (ADR 0041).

## Números

O tick da Pinta, IA contra IA, lado a lado antes e depois da divisão, em três corridas alternadas: 92–93 µs antes e 93–95 µs depois, dentro do ruído.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Component: uma entidade em vários domínios, sem os prender | P4 pp.32–33 | `Painter` com `Movement`, `Aim` e `Launcher` |
| Actor feito de componentes | P9 p.7 | o `Painter` |
| Update Method | P4 pp.25–26 | o `update` do `Painter` chama o de cada componente |
| Command: a intenção que os comandos escrevem | P4 pp.3–7 | o `PlayerIntent` que os três recebem |
| Prototype: o spawner que clona | P4 pp.15–17 | `Launcher.shoot` e `load` |

Fora dos slides: `math.remainder`, a velocidade cortada à borda, a importação circular que fez as constantes mudarem para aqui.

## O que dizer na defesa

- "O jogador da Pinta é o `GameObject` da P4 p.33: tem três componentes, o `Movement`, o `Aim` e o `Launcher`, e o `update` dele chama o de cada um. Os componentes não se conhecem."
- "Não há `Graphics` porque a simulação não desenha, e não há `Input` porque a intenção já chega pelos comandos."

## Perguntas que o docente pode fazer

1. **O que ganharam com os componentes?** Cada parte testa-se sozinha, e o disparo pode mudar (os tipos de disparo da #29) sem tocar no movimento nem na pontaria.
2. **Porque é que o `Launcher` não cria a bola?** Porque a bola vai para o mundo da física, e só a simulação lhe chega, pelas operações da base (Subclass Sandbox). O componente só diz com que carga se dispara.
3. **Porque é que o `Movement` recebe a arena?** Para não importar o `simulation.py`, que já o importa a ele, e para os testes lhe darem a arena que quiserem.
4. **Ficou mais lento?** Não se nota: medido lado a lado, o tick ficou dentro do ruído.
5. **Onde está o Prototype no jogador?** No `Launcher`: guarda o protótipo do disparo e, em cada disparo, devolve um clone dele, como o `Spawner` da P4 p.17. Apanhar uma marca troca o protótipo durante 6 s.

Testes: [`tests/test_paint_player.py`](../../../tests/test_paint_player.md).
