# `party/minigames/petanque/search.py`

**Em resumo:** é aqui que a IA da petanca pensa. Antes de lançar, experimenta dez lançamentos numa cópia do jogo e vê onde cada bola para. No nível difícil, para cada um deles, experimenta também as respostas do adversário, e fica com o lançamento cuja pior resposta é a menos má. Chama-se MINIMAX. A IA pensa um bocadinho em cada tick, para o jogo nunca parar.

## A ideia, sem código

Um jogador de xadrez pensa: «se eu jogar isto, ele responde aquilo, e fico assim». Faz o mesmo para cada jogada que tem, e escolhe a que o deixa melhor depois da melhor resposta do outro. Na petanca é igual. As jogadas são lançamentos: pôr a bola à frente do bolim, ao lado, atrás, ou tirar a bola do adversário. Para saber onde a bola para, a IA não adivinha: lança-a numa cópia do jogo, com a física verdadeira e as pedras.

No médio, a IA só olha para os seus lançamentos. No difícil, olha também para o lançamento seguinte a cada um: o do adversário, se a IA ficou com o ponto, ou outro dela, se não ficou, porque na petanca lança quem não tem o ponto. O fácil não usa esta procura: é o MCTS ([`mcts.md`](mcts.md)).

## O agente da P10 p.9

A P10 p.9 diz como se descreve um agente que resolve um problema. Na petanca:

| Peça (P10 p.9) | Na petanca | No código |
|---|---|---|
| Estado | a mesa parada à espera de um lançamento: bolim, bolas, quem lança e com que mira, bolas que faltam, quem começou a ronda | `Table` ([`simulation.md`](simulation.md)) |
| Operadores | 9 lançamentos para parar à volta do bolim, e 1 tiro à bola do adversário mais perto dele | `throws` |
| Sucessor | a mesa depois do lançamento, pela física e pelas regras do jogo | `LookAhead.throw` |
| Custo | os lançamentos simulados | `LookAhead.throws`, `MinimaxPlanner.cost` |
| Objetivo | a ronda acabar com os pontos do nosso lado | `evaluate`, no fim da procura |

## O código, bloco a bloco

### Constantes

**Problema:** a procura precisa de saber o tamanho de cada passo, a profundidade de cada nível e como passar de um alvo a teclas.

```python
ROLL_TICKS: int = 60
MEDIUM_DEPTH: int = 1  # the AI's throws only
HARD_DEPTH: int = 2  # its throws, and the throw after each, by whichever seat the rules say throws next
CHARGE_TICKS: int = round(CHARGE_SECONDS * TICK_RATE)  # ticks of holding that make a full charge: 72
AIM_STEP: float = AIM_SPEED / TICK_RATE  # radians a tick of turning moves the aim
RELEASE_EARLY: float = 0.5
```

- **`ROLL_TICKS`:** um passo da procura são 60 ticks de um lançamento simulado, 3,5 a 7 ms medidos. Um lançamento leva 56 a 150 ticks. A IA dá um passo por tick do jogo (`THINK_STEPS`, [`ai.md`](ai.md)), e o frame tem 16,7 ms.
- **`MEDIUM_DEPTH` e `HARD_DEPTH`:** a profundidade de cada nível, em lançamentos. É a única diferença entre os dois, como diz a issue #35. Os nomes seguem o menu: o médio olha 1 lançamento à frente, o difícil 2, e o fácil é o MCTS ([`mcts.md`](mcts.md); ADR 0066).
- **`CHARGE_TICKS` e `AIM_STEP`:** a carga cheia leva 72 ticks a carregar, e cada tick a rodar move a mira 1/60 rad. A IA só consegue dar cargas e miras que são números inteiros destes passos.
- **`RELEASE_EARLY`:** a IA larga meio tick antes da carga planeada. A carga soma-se tick a tick em `float`, e uma soma um nada abaixo não pode custar um tick a mais.

**Problema:** a procura precisa de saber onde pôr os nove lançamentos à volta do bolim, quanto apontar para lá da bola do adversário e qual é a maior distância possível; este bloco dá nome a esses números.

```python
# Where a draw may stop, round the jack: world units along the line from the circle to the jack
# (short of it, on it, past it) and across it (left, on it, right). Nine draws.
DRAW_ALONG: tuple[float, ...] = (-25.0, 0.0, 25.0)
DRAW_ACROSS: tuple[float, ...] = (-20.0, 0.0, 20.0)
SHOOT_PAST: float = 60.0  # world units past the ball it shoots at, so it rolls into it with speed to spare
FAR: float = math.hypot(FIELD_WIDTH, FIELD_HEIGHT)  # no ball is farther than this from the jack
```

- **Os 9 alvos à volta do bolim** são 3 × 3: antes, em cima e depois dele, na linha do círculo ao bolim; à esquerda, no meio e à direita. Um alvo em cima do bolim quer dizer que a bola bate nele e o empurra.
- **`SHOOT_PAST`:** o tiro aponta 60 unidades para lá da bola do adversário. Se apontasse à bola, chegava sem força e só lhe encostava. Assim chega a rolar depressa e tira-a.
- **`FAR`:** a diagonal do campo. Nenhuma bola está mais longe do bolim do que isto.

### `Inverse`, `formula_inverse` e `throw_toward`: de um alvo às teclas

**Problema:** a procura pensa em sítios do campo, mas a IA só carrega em teclas. Primeiro é preciso saber que mira e que força levam a bola a um ponto (o «inverso» do lançamento); depois, o lançamento simulado tem de ser exatamente o que a IA consegue dar.

```python
type Inverse = Callable[[float, float], tuple[float, float]]  # a point → the aim and charge that stop a ball there


def formula_inverse(x: float, y: float) -> tuple[float, float]:
    dx, dy = x - CIRCLE_X, y - CIRCLE_Y
    aim = STRAIGHT + (math.atan2(dy, dx) - STRAIGHT + math.pi) % math.tau - math.pi
    return aim, charge_for(math.hypot(dx, dy))
```

- **`Inverse`** é o tipo de uma função que recebe um ponto e dá a mira e a carga. Há duas: a fórmula, aqui, e a rede neuronal ([`net.md`](net.md), #37). A procura recebe uma delas e não sabe qual é.
- **A direção:** o `atan2` dá o ângulo do círculo ao alvo. O `% math.tau` leva-o para o lado mais perto de «a direito». Sem isso, um alvo à esquerda e um pouco abaixo do círculo dava +3 rad em vez de −3, e a mira ia para o lado errado.
- **A carga:** o `charge_for` ([`ai.md`](ai.md)) dá a carga que faz a bola parar naquela distância.

**Problema:** a fórmula dá uma mira e uma carga com decimais, mas a IA só roda e carrega em passos inteiros de tick; este bloco arredonda-as ao que a IA consegue dar.

```python
    wanted, charge = inverse(x, y)
    aim = aim_now + round((wanted - aim_now) / AIM_STEP) * AIM_STEP
    ticks = round(charge * CHARGE_TICKS)
    return min(max(aim, STRAIGHT - AIM_LIMIT), STRAIGHT + AIM_LIMIT), min(max(ticks, 1), CHARGE_TICKS)
```

- **A mira em passos inteiros:** a IA roda 1/60 rad por tick. A mira arredonda-se para um número inteiro de ticks a partir da que tem agora, e fica dentro do limite.
- **A carga em ticks inteiros:** arredonda-se a ticks, pelo menos 1.
- **Porquê:** com mira e carga em passos inteiros, a bola do jogo para onde a bola simulada parou, a menos de 0,001 unidades (teste).

### `throws` e `target_points`: os operadores

**Problema:** a procura precisa de uma lista pequena de lançamentos que valha a pena experimentar, e o modo de debug precisa de saber para onde aponta cada um.

```python
def throws(table: Table, inverse: Inverse = formula_inverse) -> tuple[Throw, ...]:
    return tuple(throw_toward(table.aim, x, y, inverse) for x, y in target_points(table))


def target_points(table: Table) -> tuple[tuple[float, float], ...]:
```

- **Duas funções** (#141): o `target_points` diz os pontos onde cada lançamento quer parar; o `throws` passa cada ponto pelo `throw_toward`, que dá a mira e a força. Antes eram uma só. Separaram-se para o F3 da petanca desenhar os pontos que o MCTS experimentou ([`mcts.md`](mcts.md), `MctsTargets`), sem copiar a conta dos alvos.

**Problema:** os alvos à volta do bolim.

```python
    along_x, along_y = dx / length, dy / length
    targets = [
        (jack.x + along * along_x - across * along_y, jack.y + along * along_y + across * along_x)
        for along in DRAW_ALONG for across in DRAW_ACROSS
    ]
```

- **`along_x, along_y`** é a direção do círculo para o bolim, com comprimento 1. **`(-along_y, along_x)`** é a perpendicular, a direção «para o lado».
- Cada alvo é o bolim mais `along` na direção dele e `across` para o lado. Duas listas de 3 dão 9 alvos.

**Problema:** pôr a bola ao pé do bolim não tira as bolas do adversário; este bloco acha a bola do adversário mais perto do bolim, para a procura também poder atirar contra ela.

```python
    theirs = [ball for ball in table.balls if ball.seat != table.thrower]
    if theirs:
        ball = min(theirs, key=lambda ball: math.hypot(ball.x - jack.x, ball.y - jack.y))
```

- **O tiro:** se o adversário tem bolas em jogo, junta-se um alvo para lá da dele mais perto do bolim. O `key=lambda …` diz ao `min` que compare as bolas pela distância ao bolim ([bases: Funções](../../../../bases.md#funções)).
- São 9 ou 10 operadores. Mais alvos davam uma IA mais fina, mas o difícil corre o quadrado: 10 × 10 = 100 lançamentos por jogada.

### `last_word` e `evaluate`: quanto vale uma mesa

**Problema:** a procura acaba numa mesa a meio da ronda, e tem de dizer se ela é boa ou má (a função de avaliação, «board evaluation», P10 p.10). A issue pedia «os pontos que a ronda daria se acabasse agora». Não chega, e as medições mostraram porquê.

```python
    holder, points = score_round(table.jack, table.balls)
    left = list(table.balls_left)
    if holder is None:
        if table.thrower is None:
            return 0
        holder, points = table.thrower, 1  # its ball takes the point nobody holds
        left[holder] -= 1
    while left[1 - holder] > 0:
        left[1 - holder] -= 1
        holder, points = 1 - holder, 1
    value = points + left[holder]
    return value if holder == seat else -value
```

- **A ideia:** na petanca lança quem não tem o ponto (ADR 0045). Se toda a gente acertar, cada bola nova tira o ponto ao outro. O ponto vai trocando de lado, e fica com quem lança a última bola.
- **Linha a linha:** começa em quem tem o ponto agora. Enquanto o outro tiver bolas, o outro lança uma e passa a ter o ponto, com 1 ponto. Quando o outro fica sem bolas, quem tem o ponto lança as que lhe restam, e cada uma é mais um ponto.
- **Uma ronda do início**, com três bolas cada, vai para quem lança em segundo: A, B, A, B, A, B, e B tem a última.
- **Sem bolas por lançar**, o ciclo não corre, e o valor é o resultado verdadeiro da ronda (`score_round`).

**Problema:** para duas mesas com o mesmo resultado a IA tem de preferir a melhor; este bloco trata o bolim fora e junta um desempate pela distância das bolas mais perto do bolim.

```python
    if not table.jack.in_play:
        again = Table(table.jack, (), table.starter, table.aim, (BALLS_PER_SEAT, BALLS_PER_SEAT), table.starter)
        return float(last_word(again, seat))
    value = float(last_word(table, seat))
    nearest = [FAR, FAR]
    for ball in table.balls:
        mine = 0 if ball.seat == seat else 1
        nearest[mine] = min(nearest[mine], math.hypot(ball.x - table.jack.x, ball.y - table.jack.y))
    return value + (nearest[1] - nearest[0]) / (2 * FAR)
```

- **O bolim fora** anula a ronda, e a mesma pessoa começa outra. Por isso vale o que vale uma ronda nova começada por ela: −1 para quem começa, +1 para o outro.
- **O desempate:** o `nearest` guarda a distância da bola mais perto do bolim de cada lado (a nossa no 0, a do outro no 1), com `FAR` se um lado não tem bolas. A diferença entre as duas, dividida por duas diagonais do campo, vale sempre menos de meio ponto. Entre duas mesas com o mesmo `last_word`, ganha a que tem a nossa bola mais perto, ou a do adversário mais longe.
- **É de soma zero:** o valor para um lugar é o simétrico do valor para o outro. O MINIMAX precisa disto: o MIN do adversário é o MAX dele.

### `voids`: o bolim fora não se joga

**Problema:** com a avaliação de cima, quem não começa a ronda acha que anular vale +1, tanto como jogar. Anulava, a ronda recomeçava igual, e anulava outra vez.

```python
def voids(table: Table) -> bool:
    return not table.jack.in_play
```

- A procura salta os lançamentos que atiram o bolim para fora, a não ser que todos o façam. Numa partida de ensaio sem isto, a profundidade 2 anulou 18 rondas em 19, e a partida ficou parada em 0–1.
- As duas IAs seguem a mesma regra, por isso o MINIMAX continua a prever bem o adversário.

### `LookAhead`: o sucessor

**Problema:** para saber onde a bola para, a IA tem de correr o jogo verdadeiro, sem tocar na partida e sem parar o frame.

```python
    def throw(self, table: Table, throw: Throw) -> Generator[None, None, Table]:
        aim, ticks = throw
        self.throws += 1
        simulation = self._simulation
        simulation.set_table(table)
        simulation.start_throw(aim, ticks / CHARGE_TICKS)
        while simulation.roll():
            self.ticks += 1
            if self.ticks % ROLL_TICKS == 0:
                yield
        return simulation.table()
```

- **Uma simulação só sua**, criada uma vez, com as mesmas regras, a mesma física e as mesmas pedras. É a ideia do `LookAhead` do hóquei ([`hockey/ai.md`](../hockey/ai.md)), aqui com a petanca inteira.
- **`set_table`** põe a mesa, **`start_throw`** lança, **`roll`** corre um tick com o `_play` da partida, e **`table`** lê a mesa no fim ([`simulation.md`](simulation.md)).
- **É um gerador** ([bases: Geradores](../../../../bases.md#geradores-yield-e-yield-from)): pausa a cada 60 ticks simulados, contados de lançamento em lançamento. Um passo nunca é maior do que isso, mesmo com um lançamento longo.
- **`throws` e `ticks`** contam o trabalho: são o custo da procura.
- **`inverse`** é como esta procura passa um ponto a lançamento: a fórmula, ou a rede nos níveis do jogo. O `minimax`, o `best_throw` e o MCTS pedem os operadores com ele (`throws(table, look.inverse)`).

### `minimax`: a árvore de jogo

**Problema:** escolher o lançamento sabendo que o adversário vai responder o melhor que puder (P10 p.11).

```python
    if depth == 0 or table.thrower is None:
        return evaluate(table, seat)
    values: list[float] = []
    after = table
    for throw in throws(table, look.inverse):
        after = yield from look.throw(table, throw)
        if not voids(after):
            values.append((yield from minimax(look, after, seat, depth - 1)))
    if not values:  # every throw voids the round
        return evaluate(after, seat)
    return max(values) if table.thrower == seat else min(values)
```

- **Uma folha** é uma mesa à profundidade 0, ou com a ronda acabada. Vale a avaliação.
- **Um nó** experimenta cada lançamento, vê a mesa seguinte (`yield from look.throw`) e pergunta o valor dela com menos um de profundidade.
- **MAX ou MIN:** se quem lança é a IA, fica com o maior valor. Se é o adversário, com o menor, porque ele escolhe o que é pior para a IA.
- **A vez vem das regras, não por turnos:** é a simulação que diz quem lança a seguir. Quem não tem o ponto lança outra vez, por isso pode haver dois MAX seguidos. O MINIMAX dos slides alterna sempre MAX e MIN; aqui alterna quando as regras alternam.
- **`yield from`** passa para fora as pausas do sucessor e das chamadas mais fundas. A procura inteira pausa a cada 60 ticks simulados, por mais funda que esteja.

### `best_throw`: a raiz

**Problema:** o MINIMAX dá o valor de uma mesa, mas a IA precisa do lançamento; a raiz experimenta cada um, pede o valor da mesa a seguir e guarda o de valor maior.

```python
    options = throws(table, look.inverse)
    best, best_value = options[0], -math.inf
    for throw in options:
        after = yield from look.throw(table, throw)
        if voids(after):
            continue
        value = yield from minimax(look, after, seat, depth - 1)
        if value > best_value:
            best, best_value = throw, value
    return best
```

- A raiz é um nó MAX que guarda o lançamento, e não só o valor. Num empate, fica o primeiro: a procura não tem nada ao calhas, e a mesma mesa dá sempre o mesmo lançamento.
- O médio (profundidade 1) avalia a mesa logo depois do seu lançamento: 10 lançamentos. O difícil (profundidade 2) avalia depois do lançamento seguinte, seja de quem for: até 10 + 10 × 10 = 110.
- Em média são 81, e não 110, por três razões que se veem no código: a árvore para quando a ronda acaba (`table.thrower is None`), não desce pelos lançamentos que anulam a ronda (`voids`), e uma mesa só tem 9 operadores quando o outro lado não tem bola em jogo para tirar (`target_points`).

### `release_plan`, `SearchPlanner` e `MinimaxPlanner`: a procura como planeador da IA

**Problema:** a IA da petanca recebe um planeador pelo construtor ([`ai.md`](ai.md)). Os dois que procuram, o MINIMAX e o MCTS ([`mcts.md`](mcts.md)), precisam das mesmas coisas: a mesa a partir do estado, a cópia do jogo e o plano no fim.

```python
    def _table(self, state: PetanqueState) -> Table:
        seat = state.thrower
        if state.balls_left[seat] == BALLS_PER_SEAT:
            self._starter = seat if state.balls_left[1 - seat] == BALLS_PER_SEAT else 1 - seat
        return Table(state.jack, state.balls, seat, state.aim, state.balls_left, self._starter)
```

- **`SearchPlanner`** é a base dos dois: guarda o `LookAhead`, dá o `cost` (os lançamentos simulados, que a ferramenta de medição lê) e faz a mesa.
- **Quem começou a ronda** não vem no estado. A IA descobre-o no seu primeiro lançamento de cada ronda: se o outro ainda não lançou, começou ela; se já lançou, começou ele. Nos lançamentos seguintes da ronda, guarda o que descobriu.
- **Do estado à mesa:** a IA só lê o estado, como o jogador vê o ecrã (ADR 0008).

**Problema:** a IA espera do planeador um plano (mira e carga) que se pensa aos poucos; este bloco liga a procura a isso: pede o melhor lançamento ao `best_throw` e devolve-o como plano.

```python
    def plan(self, state: PetanqueState) -> Thinking:
        throw = yield from best_throw(self._look, self._table(state), self._depth)
        return release_plan(throw)
```

- **`MinimaxPlanner`** só junta a profundidade e chama o `best_throw`.
- **`release_plan`** passa o lançamento ao plano da IA: a mira, e a carga a que largar, meio tick abaixo da planeada (`RELEASE_EARLY`).

## Números

Medido a 2026-12-20 com `python -m tools.measure_petanque_ai` (`tools/measure_petanque_ai.py`), com a rede neuronal, 10 partidas por confronto, com os lados trocados (ADR 0066):

| | Médio (profundidade 1) | Difícil (profundidade 2) |
|---|---|---|
| Lançamentos simulados por jogada | 10 | 81 em média, 110 no máximo |
| Tempo a pensar | 0,21 s (0,25 s no máximo) | 1,76 s (2,53 s no máximo) |
| Contra o NPC simples | 10–0 | 10–0 |
| Contra o fácil (MCTS) | 10–0 | 10–0 |
| Difícil contra médio | | 8–2 |

- Os 8–2 dividem-se em 5–0 quando o médio abre a partida (lança primeiro na 1.ª ronda) e 3–2 quando a abre o difícil; a ferramenta imprime a divisão.
- A 2026-12-01, antes da rede, um lançamento simulado custava 3,4 ms, num campo só com o bolim, e o tick do jogo, com a IA a pensar, ficava nos 5,4 ms no percentil 99 (99 ticks em 100 ficam abaixo). A profundidade 2 ganhava 10–0 à 1.
- **A avaliação mudou por causa das medições.** Com «os pontos se a ronda acabasse agora», a profundidade 2 perdeu 0–10 à 1: anulava a ronda ou desperdiçava bolas para ser ela a lançar outra vez. Com um valor por cada bola que falta, o resultado dependia do lugar, e não do nível. Com a «última palavra» e sem o bolim fora, a profundidade 2 ganhou 10–0.

## Porquê assim, e o que ficou de fora

- **Simular, e não fazer contas à mão:** os choques entre bolas, o bolim que foge e as pedras não têm fórmula simples. Correr o jogo verdadeiro dá a resposta exata.
- **Sem alpha-beta:** cortava ramos que não podem mudar a escolha, e o difícil ficaria mais rápido. Não está nos slides. Sem ele, o difícil pensa 1,8 s, o que se aguenta.
- **Um gerador, e não uma thread:** a procura corre no mesmo fio do jogo, um passo por tick. Uma thread obrigava a proteger a simulação partilhada, e o Python só corre uma thread de cada vez (o GIL).
- **Operadores fixos:** 10 jogadas por mesa. Uma grelha mais fina, ou tiros a todas as bolas, multiplicavam o custo do difícil pelo quadrado.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Agente que resolve problemas: estado, operadores, sucessor, custo | P10 p.9 | `Table`, `throws`, `LookAhead`, `cost` |
| Árvore de jogo e MINIMAX | P10 p.11 | `minimax`, `best_throw` |
| Função de avaliação | P10 p.10 | `evaluate`, `last_word` |
| Leis de Newton, GJK | P6 p.2, p.16 | a física do sucessor, com as pedras |
| Update Method | P4 pp.25–26 | um passo de procura por tick |

## O que dizer na defesa

- "A IA da petanca é um agente da P10 p.9: o estado é a mesa, os operadores são dez lançamentos, o sucessor é a física do próprio jogo e o custo são os lançamentos simulados. O médio olha um lançamento à frente; o difícil faz MINIMAX com mais um, o de quem lança a seguir, que é o adversário se ficámos com o ponto."
- "A avaliação não podia ser só os pontos de agora: quem não tem o ponto lança a seguir. Avaliamos pela última palavra, e medimos: com os pontos de agora a profundidade 2 perdia 0–10 à 1, com a última palavra ganhava 10–0."
- "A procura é um gerador: a IA dá-lhe 60 ticks simulados por tick do jogo, e o frame nunca para."

## Perguntas que o docente pode fazer

1. **Porque é que o MINIMAX não alterna MAX e MIN?** Porque na petanca a vez não alterna: lança quem não tem o ponto. A simulação diz quem lança, e o nó é MAX ou MIN conforme quem é.
2. **O que é a função de avaliação, aqui?** É a `evaluate`. Estima o resultado da ronda se todas as bolas que faltam forem bem lançadas, mais um desempate pela bola mais perto.
3. **Porque não os pontos de agora, como dizia a issue?** Medimos. A profundidade 2 acaba sempre na resposta do adversário, e com os pontos de agora essa resposta parece sempre um desastre. A profundidade 2 preferia anular a ronda ou gastar bolas, e perdeu 0–10 à 1. Chama-se efeito de horizonte.
4. **Quanto custa o difícil?** 81 lançamentos por jogada em média, até 110, cerca de 1,8 s a pensar (medido a 20 dez). A 1 dez, o tick ficava nos 5,4 ms no percentil 99.
5. **Porque não usaram alpha-beta?** Não está nos slides. Dava o mesmo lançamento com menos nós, e é a melhoria seguinte se o difícil for lento.
6. **A IA faz batota?** Lê só o estado, o mesmo que o ecrã mostra. Mas simula a física com exatidão, e nisso é mais certeira do que uma pessoa.
7. **Porque é que a IA nunca atira o bolim para fora?** Porque recomeçar a ronda valia tanto como jogá-la, e a IA anulava rondas sem fim. A procura salta esses lançamentos.
8. **Porque é que o difícil ganha ao médio, e só 8–2?** Os dois avaliam com a última palavra, que supõe que o lançamento seguinte sai bem sem o simular. O difícil simula-o na física, com as pedras e os tiros, e só escolhe diferente nas mesas em que isso muda a conta; custa cerca de 8 vezes mais (81 lançamentos contra 10). O jogo não tem acaso: as 10 partidas são os 5 sítios do bolim com os lugares trocados, por isso o 8–2 quer dizer «8 destas 10», e não uma taxa geral. Mesmo quando abre a partida, o lado pior, ganha 3–2.
