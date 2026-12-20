# `party/minigames/petanque/ai.py`

**Em resumo:** o jogador do computador na petanca. Quando chega a sua vez, pergunta a um «planeador» que lançamento fazer, espera pelo menos meio segundo, roda a mira e carrega até à força planeada. Há dois planeadores. O simples só aponta para um pouco antes do bolim, e erra um bocadinho em cada lançamento, sempre pela mesma ordem. Os que procuram (MINIMAX, [`search.md`](search.md), e MCTS, [`mcts.md`](mcts.md)) são os que jogam nos níveis do menu. Os dois dão os mesmos comandos do teclado.

## A ideia, sem código

Um jogador tem duas partes: a cabeça, que decide o lançamento, e as mãos, que rodam e carregam. Aqui as mãos são a `PetanqueAI`, e a cabeça é o planeador que ela recebe.

O planeador simples é um jogador de petanca que só "aponta": olha para o bolim, calcula a força para a bola ficar mesmo à frente dele, e lança. Nunca tenta tirar as bolas do adversário com um tiro. Como ninguém acerta sempre, falha um pouco, umas vezes para a esquerda, outras para longe. O planeador que procura experimenta lançamentos numa cópia do jogo antes de escolher ([`search.md`](search.md)).

## O código, bloco a bloco

### Constantes

**Problema:** a IA precisa de saber quanto espera, quão certa tem de estar a mira, onde quer pôr a bola e quanto erra.

```python
THINK_TICKS: int = TICK_RATE // 2  # it waits this long when its turn comes, so the player sees whose turn it is
THINK_STEPS: int = 1
AIM_TOLERANCE: float = 0.6 * AIM_SPEED / TICK_RATE  # radians: a window 1.2 ticks of turning wide, so a tick never skips it
SHORT_OF_JACK: float = BALL_RADIUS + JACK_RADIUS + 10.0
```

- **`THINK_TICKS`:** 30 ticks, meio segundo. Sem esta espera, a bola da IA saía no mesmo instante em que a anterior parava, e o jogador não percebia de quem era a vez.
- **`THINK_STEPS`:** quantos passos do planeador a IA corre por tick. Um passo da procura são 60 ticks de um lançamento simulado, 3,5 a 7 ms medidos; um por tick deixa o frame com folga para desenhar.
- **`AIM_TOLERANCE`:** 0,01 rad. Num tick, a mira roda 1/60 ≈ 0,017 rad. A janela aceite tem 0,02 de largura, mais do que um passo, por isso a mira nunca a salta e não fica a oscilar.
- **`SHORT_OF_JACK`:** 28 unidades do centro do bolim ao centro da bola. As duas tocam-se a 18 (12 + 6); a IA quer parar 10 antes. A carga sobe aos degraus de um tick, e um degrau a mais rola a bola 6 a 7 unidades mais longe: com 10 de folga, não toca no bolim.

**Problema:** uma IA que acerta sempre no mesmo sítio lê-se depressa e não parece uma pessoa. Tem de errar, mas de maneira que os testes se repitam.

```python
MISTAKES: tuple[tuple[float, float], ...] = ((0.0, 0.0), (0.03, -15.0), (-0.02, 20.0), (0.015, 10.0), (-0.03, -10.0))
```

- **Os erros:** um par por lançamento, à vez: radianos a mais na mira e unidades a mais na distância. 0,03 rad a 300 de distância desvia a bola cerca de 9 unidades para o lado.
- **Um ciclo, e não `random`:** o mesmo jogo corre sempre igual. Os testes contam com isso, e um erro que aparece uma vez repete-se.

### `charge_for`: a força para parar a uma distância

**Problema:** o `stop_distance` diz onde para uma bola com uma dada carga. A IA precisa do contrário: que carga a faz parar onde quer.

```python
    keep = LANDING_KEEP / FLIGHT_SECONDS
    a = keep * keep / (2.0 * GROUND_FRICTION)
    reach = (math.sqrt(1.0 + 4.0 * a * max(distance, 0.0)) - 1.0) / (2.0 * a)
    charge = (reach - MIN_RANGE) / (MAX_RANGE - MIN_RANGE)
    return min(max(charge, CHARGE_MIN), CHARGE_MAX)
```

- **A conta:** uma bola de alcance r cai com velocidade k·r (k = 35% a dividir pelo tempo de voo) e rola (k·r)²/2f. Para a d = r + a·r², com a = k²/2f.
- **A fórmula resolvente:** a·r² + r − d = 0 dá r = (√(1 + 4·a·d) − 1) / 2a. É a única raiz positiva.
- **Do alcance à carga:** o `throw_range` é uma reta de 60 a 440, por isso a carga é (r − 60) ÷ 380.
- **Fora de alcance:** uma distância mais curta do que um toque dá 0; mais longa do que a carga cheia dá 1. O `max(distance, 0.0)` evita a raiz de um número negativo.
- O teste confirma que `charge_for(stop_distance(c))` devolve `c`, por isso as duas contas não se podem desencontrar.

### `plan_throw`: para onde e com que força

**Problema:** juntar a direção do bolim, a distância a que parar e o erro deste lançamento.

```python
    dx, dy = jack_x - CIRCLE_X, jack_y - CIRCLE_Y
    aim_error, distance_error = mistake
    aim = min(max(math.atan2(dy, dx) + aim_error, STRAIGHT - AIM_LIMIT), STRAIGHT + AIM_LIMIT)
    return aim, charge_for(math.hypot(dx, dy) - SHORT_OF_JACK + distance_error)
```

- `atan2` dá o ângulo do círculo até ao bolim; soma-se o erro.
- **O limite da mira:** a simulação nunca deixa a mira passar 1,2 rad de "em frente". Se a IA quisesse um ângulo para lá disso, rodava para sempre sem lá chegar. Por isso o plano fica dentro do limite.
- A distância é a do bolim menos os 28 de folga, mais o erro.

### `Thinking` e `ThrowPlanner`: a cabeça que se troca

**Problema:** a IA tem de jogar com o planeador simples e com a procura, e a procura demora: não pode parar o jogo enquanto pensa.

```python
type Thinking = Generator[None, None, tuple[float, float]]  # a plan being worked out: steps, then (aim, charge)


class ThrowPlanner(Protocol):
    def plan(self, state: PetanqueState) -> Thinking: ...
```

- **`Thinking`** é um plano a ser pensado: um gerador que pausa a cada passo e, no fim, dá a mira e a carga ([bases: Geradores](../../../../bases.md#geradores-yield-e-yield-from)). O `type … = …` dá um nome a um tipo comprido.
- **`ThrowPlanner`** é um `Protocol` ([bases: Protocol](../../../../bases.md#protocol-contrato-sem-herança)): qualquer objeto com um `plan` assim serve. A IA não sabe qual recebeu.

### `PointingPlanner`: o NPC simples

**Problema:** o NPC simples tem de dar um plano com a mesma forma do planeador que procura, mas não precisa de pensar: escolhe o próximo erro da lista e responde logo.

```python
    def plan(self, state: PetanqueState) -> Thinking:
        mistake = MISTAKES[self._throws % len(MISTAKES)]
        self._throws += 1
        yield from ()  # no step: a generator that returns at once
        return plan_throw(state.jack.x, state.jack.y, mistake)
```

- Escolhe o erro seguinte (`%` volta ao início da lista) e faz o plano com o `plan_throw`.
- **`yield from ()`** faz da função um gerador sem nenhuma pausa: acaba no primeiro passo. Assim tem a mesma forma do planeador que procura.
- Já não entra no menu: os níveis da petanca usam a procura. Fica como o adversário de referência nas medições e nos testes (o «NPC simples»), e como planeador por omissão.

### `PetanqueAI`: a classe

**Problema:** a IA tem de jogar com as mesmas regras do teclado: ler só o estado e dar comandos.

```python
    __slots__ = ("_seat", "_planner", "_thinking", "_plan", "_ready_at", "_charging", "_turn", "_commands")

    def __init__(self, seat: int, planner: ThrowPlanner | None = None) -> None:
```

- É um **controlador** (Command, P4 pp.3–7): o game loop pede-lhe os comandos de cada tick, como ao teclado. O minijogo não sabe se joga uma pessoa ou a IA.
- É um **NPC** (P10 pp.4–5): percebe o mundo (o estado), decide (o planeador) e age (os comandos).
- **O planeador entra pelo construtor.** Sem nenhum, é o `PointingPlanner`. O `matches.py` dá-lhe um `MctsPlanner` no fácil, ou um `MinimaxPlanner` com a profundidade do nível no médio e no difícil ([`matches.md`](../../matches.md)).
- Guarda o plano a ser pensado, o plano pronto, o tick a partir do qual joga, se está a carregar e o último `Aim` que mandou.

### `poll`: os comandos de um tick

**Problema:** em cada tick, a IA decide se é a sua vez, se ainda espera, para onde roda e quando carrega ou larga.

```python
        if state.phase is not Phase.AIMING or state.thrower != self._seat:
            self._thinking = self._plan = None
            return commands
        if self._thinking is None and self._plan is None:
            self._thinking = self._planner.plan(state)
            self._ready_at = tick + THINK_TICKS
        if self._thinking is not None:
            self._plan = self._think(self._thinking)
        plan = self._plan
        if plan is None or tick < self._ready_at:
            return commands
```

- **Não é a sua vez:** não faz nada e esquece o plano. Quando a vez voltar, faz um plano novo, porque as bolas podem ter empurrado o bolim.
- **Se a vez lhe foi tirada a meio** (o jogador desfez o seu lançamento enquanto a IA rodava ou carregava, #38), manda um `Neutral`: a intenção dela tinha a carga ou a rotação ligadas, e ficavam ligadas até à vez seguinte. Quando a vez acaba com o seu próprio lançamento, já não está a carregar nem a rodar, e não manda nada.
- **Chegou a sua vez:** pede o plano ao planeador e marca a espera de meio segundo.
- **Enquanto pensa:** o `_think` corre `THINK_STEPS` passos por tick. Só joga quando o plano está pronto e a espera passou. O médio acaba antes da espera; o difícil pensa 1,8 s em média e o fácil, o MCTS, 3,3 s.

**Problema:** a procura pode precisar de muitos ticks, e o jogo não pode parar à espera; este bloco corre só alguns passos do plano por tick e devolve o plano quando ele acaba, ou nada se ainda está a pensar.

```python
    def _think(self, thinking: Thinking) -> tuple[float, float] | None:
        for _ in range(THINK_STEPS):
            try:
                next(thinking)
            except StopIteration as done:
                self._thinking = None
                return done.value
        return None
```

- **`next`** corre o gerador até à pausa seguinte. Quando ele acaba, o Python lança `StopIteration`, e o plano vem no `done.value` ([bases: Geradores](../../../../bases.md#geradores-yield-e-yield-from)).

**Problema:** com o plano feito, rodar a mira até ao ângulo planeado, como um jogador com as teclas.

```python
        aim, charge = plan
        error = aim - state.aim  # both within AIM_LIMIT of STRAIGHT: never the long way round
        aimed = abs(error) <= AIM_TOLERANCE
        turn = 0.0 if aimed else math.copysign(1.0, error)
        if turn != self._turn:
            self._turn = turn
            commands.append(Aim(tick, turn))
```

- **Rodar:** a diferença entre a mira planeada e a do estado. As duas estão a menos de 1,2 rad de "em frente", por isso a diferença nunca passa de π e não é preciso o `remainder` da IA da Pinta. `copysign` dá +1 ou −1 conforme o lado.
- O `Aim` só sai quando muda, como no teclado.

**Problema:** carregar só depois de apontar, e largar quando a carga chega à planeada.

```python
        if self._charging and state.charge >= charge:
            commands.append(Release(tick))
            self._charging = False
        elif not self._charging and aimed:
            commands.append(Charge(tick))
            self._charging = True
```

- **Carregar:** só depois de apontada.
- **Largar:** quando o estado mostra a carga planeada. O `Release` corre no tick seguinte, em que a carga já não sobe, por isso a bola sai com a carga que a IA viu: no máximo um degrau (1/72) acima da planeada. O planeador que procura pede meio degrau abaixo do número inteiro de ticks que simulou, e a bola sai exatamente com ele.

## Números

Medido a 30 nov (`tests/test_petanque_ai.py` e uma corrida à parte):

- Com o bolim a 150 para a direita e 250 à frente, a 1.ª bola, sem erro, para a 27,5 do bolim (planeado 28), sem lhe tocar.
- Um degrau de carga a mais rola a bola 6,0 (a 200 do círculo) a 6,6 unidades (a 400) mais longe.
- IA contra IA: o jogo acaba aos 105 s de jogo, 5–2 para o lugar 0, e corre igual nas duas vezes.

## Porquê assim, e o que ficou de fora

- **A inversa exata, e não tentativa e erro:** a física do lançamento tem uma fórmula fechada, por isso a IA calcula a carga de uma vez. A rede neuronal do `design.md` (P10 p.14) vai aprender esta mesma relação a partir de lançamentos simulados, e esta fórmula serve para a comparar.
- **Erros num ciclo fixo, e não ao acaso:** os testes e as medições repetem-se. Com `random`, a IA contra IA dava um resultado diferente em cada corrida.
- **O NPC simples só aponta:** não escolhe entre apontar e atirar às bolas do outro, nem vê bolas no caminho. Escolher a jogada é a procura ([`search.md`](search.md)).
- **Um planeador pelo construtor, e não uma subclasse por nível:** a parte das mãos (rodar, carregar, largar) é a mesma em todos os níveis, e só a cabeça muda. O MCTS do fácil é outro planeador ([`mcts.md`](mcts.md)).
- **Pensar aos bocados, e não de uma vez:** o difícil simula até 110 lançamentos, perto de 0,5 s de CPU. De uma vez, o jogo parava esse tempo.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Command e controladores | P4 pp.3–7 | `PetanqueAI.poll` dá os mesmos comandos do teclado |
| NPC | P10 pp.4–5 | perceber (estado), decidir (planeador), agir (comandos) |
| Agente e procura | P10 pp.9–11 | o planeador que procura ([`search.md`](search.md)) |
| Leis de Newton: atrito | P6 p.2 | a carga pela inversa da travagem, d = r + (k·r)²/2f |
| Balística | ficha da UC | o voo de 0,78 s, igual em todos os lançamentos |

## O que dizer na defesa

- "A IA da petanca é um controlador, como o teclado. Quando é a sua vez, espera meio segundo, roda para o bolim e carrega até o estado mostrar a carga que faz a bola parar 28 antes dele."
- "A carga sai da inversa do `stop_distance`, pela fórmula resolvente. Os erros vêm de uma lista fixa, para o jogo se repetir nos testes."

## Perguntas que o docente pode fazer

1. **Como sabe quanto carregar?** A bola para a d = r + a·r²; resolve-se em r com a fórmula resolvente e passa-se o alcance a carga.
2. **Porque não acerta sempre?** Soma um erro pequeno a cada lançamento, de uma lista que roda, para não ser perfeita. Quanto erra afina-se na lista `MISTAKES`, sem mexer no resto.
3. **A IA faz batota?** Não: só lê o `PetanqueState`, o mesmo que o ecrã desenha, e só dá `Aim`, `Charge` e `Release`, como o teclado.
4. **Porque espera meio segundo?** Para o jogador ver que a vez mudou. Sem a espera, a bola saía no tick em que a anterior parava.
5. **O que faz se o bolim estiver fora do alcance da mira?** Aponta ao limite e lança na mesma; um teste prova que não fica a rodar para sempre.
6. **Como é que a IA pensa sem parar o jogo?** O planeador é um gerador: em cada tick, a IA dá-lhe um passo e volta. O jogo continua a correr e a desenhar.

Testes: `tests/test_petanque_ai.py`.
