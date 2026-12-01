# `party/minigames/paint/ai.py`

**Em resumo:** o jogador do computador na Pinta. Procura a casa mais próxima que ainda não é da sua cor, anda até a ter ao alcance, vira-se para ela e carrega exatamente o que é preciso para a bola lá cair. Não aponta a casas debaixo dos blocos da arena. É uma IA simples, de propósito: a procura de caminho com A* é a #31.

## A ideia, sem código

Pensa em alguém a regar um relvado com uma mangueira: olha para o pedaço seco mais perto, aponta, abre a água o tempo suficiente para chegar lá, e passa ao seguinte. Não planeia o relvado todo; vai ao mais perto.

## O código, bloco a bloco

### Constantes

**Problema:** a IA precisa de saber de quanto em quanto tempo escolhe um alvo novo, quão certa tem de estar a pontaria e quanto espera entre disparos.

```python
RETARGET_TICKS: int = TICK_RATE // 2  # how often the AI looks for a new target: the floor changes slowly
AIM_TOLERANCE: float = 0.08  # radians off the target that still count as aimed; a tick turns 0.05
WAIT_TICKS: int = math.ceil(SHOT_COOLDOWN * TICK_RATE)  # after a shot, the AI waits as the simulation does
```

- **`RETARGET_TICKS`:** meio segundo. Escolher um alvo percorre as 1200 casas; fazê-lo duas vezes por segundo chega, porque o chão muda devagar.
- **`AIM_TOLERANCE`:** 0,08 radianos (cerca de 4,6°). Num tick, a pontaria roda 3 × 1/60 = 0,05; com uma tolerância maior do que meio passo, a pontaria acerta sem ficar a oscilar de um lado para o outro.
- **`WAIT_TICKS`:** os ticks do intervalo entre disparos. Se a IA carregasse logo outra vez, o disparo perdia-se no intervalo.

### `nearest_to_paint`: escolher o alvo

**Problema:** de todas as casas que não são da IA, qual é a mais próxima a que um disparo chega?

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
- Salta as que já são da IA, as que estão debaixo de um bloco (`blocked`, um byte por casa, da arena da semente; #30), e as que estão a menos de 80 (`MIN_RANGE`): debaixo dos pés, onde nenhum disparo cai.
- Compara quadrados das distâncias, sem raiz, como o `_splat`.
- Devolve `None` quando não há nada a pintar ao alcance: o chão todo da sua cor, por exemplo.
- **É uma procura em linha reta.** Desde a #30 a arena tem blocos, e a IA já não aponta a eles; mas, para andar, ainda vai a direito e pode encostar-se a um bloco. O caminho à volta deles é o A* da #31 (P10 p.13).

### `PaintAI`: a classe

**Problema:** a IA tem de jogar com as mesmas regras do teclado: ler só o estado e dar comandos.

```python
class PaintAI:
    """Controller (Command, P4 pp.3-7) for a Pinta seat the computer plays, a simple NPC (P10
    pp.4-5). It reads only the PaintState, the same the screen shows (ADR 0008), and gives the same
    commands as the keyboard. ..."""
```

- É um **controlador** (Command, P4 pp.3–7): o game loop pergunta-lhe os comandos de cada tick, como ao teclado. O minijogo não sabe se quem joga é uma pessoa ou a IA.
- É um **NPC** (P10 pp.4–5): uma personagem que o computador controla, que percebe o mundo (o estado), decide (o alvo) e age (os comandos).
- Guarda o alvo, o tick do próximo alvo, se está a carregar, quando pode voltar a carregar, e os últimos `Move` e `Aim` que mandou: o comando só sai quando muda, como no teclado e na IA do hóquei.

### `poll`: os comandos de um tick

**Problema:** em cada tick, a IA decide se anda, para onde roda e se começa ou acaba de carregar.

```python
        if target is None or tick >= self._next_look or state.floor[cell_at(*target)] == self._own:
            if state.seed != self._arena.seed:
                self._arena = generate_arena(state.seed)
            target = self._target = nearest_to_paint(state.floor, self._arena.blocked, self._own, me.x, me.y)
            self._next_look = tick + RETARGET_TICKS
```

- **Alvo novo:** quando não tem, quando passou meio segundo, ou quando o alvo já é da sua cor (uma mancha sua, ou de outra bola, já o pintou).

```python
        if target is not None:
            dx, dy = target[0] - me.x, target[1] - me.y
            distance = math.hypot(dx, dy)
            if distance > MAX_RANGE:
                move = (dx / distance, dy / distance)
            error = math.remainder(math.atan2(dy, dx) - me.aim, math.tau)
            aimed = abs(error) <= AIM_TOLERANCE
            turn = 0.0 if aimed else math.copysign(1.0, error)
            ready = aimed and MIN_RANGE <= distance <= MAX_RANGE
            needed = (distance - MIN_RANGE) / (MAX_RANGE - MIN_RANGE)
```

- **Andar:** só se o alvo está para lá do alcance máximo; vai direito a ele, com o stick inteiro.
- **Rodar:** `atan2` dá o ângulo da direção do alvo; a diferença para a pontaria, com `remainder`, fica entre −π e π, para rodar pelo lado mais curto. `copysign` dá +1 ou −1 conforme o lado.
- **Pronto:** apontado e ao alcance.
- **A carga precisa:** a conta do `shot_range` ao contrário. Se o alcance é 80 + 320 × carga, a carga é (distância − 80) ÷ 320.

```python
        if self._charging and (me.charge >= needed or not ready):
            commands.append(Release(tick))
            self._charging = False
            self._next_charge = tick + WAIT_TICKS
        elif not self._charging and ready and tick >= self._next_charge:
            commands.append(Charge(tick))
            self._charging = True
```

- **Largar:** quando o estado mostra a carga que chega (`me.charge`), ou quando deixou de estar pronta (o alvo mudou, ou rodou). O `Release` corre no tick seguinte, em que a carga já não sobe, por isso dispara com a carga que a IA viu.
- **Carregar:** pronta, e passado o intervalo.
- No fim, o `Move` e o `Aim` saem só se mudaram.

## Números

Medido a 2026-11-30 (`tests/test_paint_ai.py` e uma corrida à parte): contra um jogador parado, a IA no lugar 1 acaba os 60 s com 25% do chão contra 0%, em 112 disparos. Não chega a andar: o chão está todo ao alcance de onde começa. IA contra IA acaba perto do empate (24% contra 25% numa corrida).

## Porquê assim, e o que ficou de fora

- **A casa mais próxima, em linha reta,** é o mínimo para a Pinta se jogar contra a IA no M3. Sobrepõe muitas manchas, porque a casa livre mais próxima fica quase sempre ao lado de uma mancha sua. A #31 traz a procura de caminho (A*, P10 p.13) e pode escolher melhor a zona.
- **Ler a carga no estado,** em vez de contar ticks: a IA usa só o que o ecrã mostra, como pede o ADR 0008.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Command e controladores | P4 pp.3–7 | `PaintAI.poll` dá os mesmos comandos do teclado |
| NPC | P10 pp.4–5 | perceber (estado), decidir (alvo), agir (comandos) |
| Balística | ficha da UC | a carga precisa, o `shot_range` ao contrário |

## O que dizer na defesa

- "A IA da Pinta é um controlador, como o teclado: lê o estado e dá comandos. Vai à casa mais próxima que não é sua, roda até a ter na mira e carrega até o estado mostrar a carga que lá chega."
- "É simples de propósito: escolhe em linha reta. O A* entra na #31, quando a arena tiver obstáculos."

## Perguntas que o docente pode fazer

1. **Como sabe quanto carregar?** Inverte o `shot_range`: carga = (distância − 80) ÷ 320. Carrega até o estado mostrar essa carga, e larga.
2. **Porque não escolhe o alvo em cada tick?** Percorre 1200 casas; duas vezes por segundo chega. Escolhe também quando o alvo fica pintado da sua cor.
3. **A IA faz batota?** Não: só lê o `PaintState`, o mesmo que o ecrã desenha, e só dá os comandos que o teclado também dá.
4. **Porque é que roda sempre à velocidade máxima?** Os comandos do teclado são −1, 0 ou 1. Com a tolerância maior do que meio passo de rotação, para sem oscilar.
6. **Como sabe a IA onde estão os blocos, se só lê o estado?** O estado leva a semente da arena. A IA gera a arena a partir dela, como o desenho, e guarda-a até a semente mudar (ADR 0046). Com os blocos, salta as casas que não se podem pintar.

Testes: [`tests/test_paint_ai.py`](../../../tests/test_paint_ai.md).
