# `tests/test_petanque_search.py`

**Em resumo:** confirma que a IA que procura (MINIMAX) faz o que diz. Os lançamentos que experimenta são lançamentos que as teclas conseguem dar. A avaliação dá os valores certos em mesas feitas à mão. A cópia do jogo acaba igual ao jogo verdadeiro. O MINIMAX dá o mesmo que as contas feitas à mão. E a IA, a jogar, põe a bola onde a procura disse.

Os testes do `party/minigames/petanque/search.py` ([explicação](../party/minigames/petanque/search.md)) e da parte da simulação que a procura usa (`Table`, `set_table`, `start_throw`, `roll`; [explicação](../party/minigames/petanque/simulation.md)). Comando: `python -m unittest tests.test_petanque_search`, na raiz e com o `.venv` ativo. São 33 testes, em cerca de 3,5 s.

## O código, bloco a bloco

### As mesas e os auxiliares

**Problema:** os testes precisam de mesas conhecidas, para saber de antemão o que a procura deve responder.

```python
JACK: JackState = JackState(CIRCLE_X + 120.0, CIRCLE_Y - 310.0)  # ahead and to the right: a stone-free spot
START: Table = Table(JACK, (), 0, STRAIGHT, FULL, 0)  # the round's first throw
NEAR_THEIRS: BallState = BallState(1, JACK.x + 15.0, JACK.y + 15.0)  # the other seat's ball, holding the point
FAR_MINE: BallState = BallState(0, JACK.x - 90.0, JACK.y + 60.0)
BEHIND: Table = Table(JACK, (FAR_MINE, NEAR_THEIRS), 0, STRAIGHT, (2, 2), 1)
```

- **`START`:** o primeiro lançamento de uma ronda, sem bolas no campo.
- **`BEHIND`:** o lugar 0 tem uma bola longe e o lugar 1 uma colada ao bolim. Lança o 0, porque não tem o ponto.
- **`EDGE_TABLE`:** o bolim perto da borda de cima, com uma bola do lugar 0 encostada. Alguns lançamentos atiram-no para fora.
- **`_finish`** corre um gerador até ao fim e conta as pausas ([bases: Geradores](../../bases.md#geradores-yield-e-yield-from)). **`_after`** dá a mesa depois de um lançamento.

### `ThrowTowardTest` e `ThrowsTest`: os operadores

**Problema:** o lançamento que a procura experimenta tem de ser um que as teclas conseguem dar, ou seja, um número inteiro de ticks a rodar e a carregar, senão a IA planeava jogadas impossíveis.

```python
        aim, _ = throw_toward(aim_now, JACK.x, JACK.y)
        turns = (aim - aim_now) / AIM_STEP
        self.assertAlmostEqual(turns, round(turns), places=9)
```

- **A mira é um número inteiro de ticks a rodar**, a partir da que se tem, e fica a menos de meio passo da direção certa.
- **A mira e a carga vêm do `inverse` dado:** com um `inverse` que dá sempre o mesmo, o `throw_toward` e todos os operadores dão esse lançamento. É assim que a rede neuronal entra na procura ([`net.md`](../party/minigames/petanque/net.md)).
- Um alvo para lá do limite da mira dá o limite; um alvo longe demais dá a carga cheia; um alvo colado ao círculo dá pelo menos 1 tick de carga.
- **9 ou 10 operadores:** sem bolas do adversário há só os 9 lançamentos à volta do bolim; com uma, há também o tiro, apontado à bola dele. Todos ficam dentro do que as teclas dão.

### `LastWordTest` e `EvaluateTest`: a avaliação

**Problema:** a avaliação decide o que a IA prefere. Tem de dar os valores que a regra «lança quem não tem o ponto» manda.

```python
    def test_a_round_that_starts_with_three_balls_each_goes_to_the_seat_that_throws_second(self) -> None:
        self.assertEqual((last_word(START, 0), last_word(START, 1)), (-1, 1))
```

- **A ronda do início** vai para quem lança em segundo: A, B, A, B, A, B, e B tem a última bola.
- **`BEHIND`** vai para o lugar 1, pela mesma troca de pontos.
- **Quem fica sozinho** a lançar ganha mais um ponto por cada bola: 1 + 2 = 3.
- **Sem bolas por lançar**, é o resultado verdadeiro (`score_round`).
- **A avaliação** é a última palavra mais um desempate de menos de meio ponto, e é de soma zero: o valor para um lugar é o simétrico do valor para o outro. Uma bola mais perto vale mais.
- **O bolim fora** vale a ronda recomeçada pelo mesmo: −1 para quem começou, +1 para o outro.

### `SetTableTest` e `LookAheadTest`: a cópia do jogo

**Problema:** a procura só presta se a cópia do jogo der o mesmo que o jogo.

```python
        turns, ticks = 3, 30
        after = _after(LookAhead(), START, (STRAIGHT + turns * AIM_STEP, ticks))
        simulation = PetanqueSimulation(jack_spots=((JACK.x, JACK.y),))
        idle = PlayerIntent()
        tick = 0
        for intent in [PlayerIntent(turn=1.0)] * turns + [PlayerIntent(charging=True)] * ticks:
            tick += 1
            simulation.update(tick, (intent, idle), TICK_SECONDS)
        tick += 1
        state = simulation.update(tick, (PlayerIntent(released=True), idle), TICK_SECONDS)
        while state.phase is Phase.MOVING:
            tick += 1
            state = simulation.update(tick, (idle, idle), TICK_SECONDS)
        self.assertEqual((state.jack, state.balls, state.thrower), (after.jack, after.balls, after.thrower))
```

- **O mesmo lançamento, de duas maneiras:** pela procura, e tick a tick com intenções, como o teclado o daria (3 ticks a rodar, 30 a carregar, largar). O bolim, as bolas e quem lança a seguir têm de ser iguais.
- **`set_table` e `table`** dão a mesma mesa de volta. Uma mesa com a ronda acabada, com bolas a mais ou com um lugar que não existe é recusada. Depois da última bola, já não há lançamento para jogar.
- **Uma bola que rola até ao bolim empurra-o:** a cópia tem os choques.
- **As pausas:** o número de pausas é o número de ticks simulados a dividir por 60, e o `throws` conta os lançamentos. É o custo da procura.

### `MinimaxTest`: a árvore de jogo

**Problema:** confirmar que o MINIMAX escolhe o máximo nos nós da IA e o mínimo nos do adversário, com a vez dada pelas regras.

```python
        for throw in throws(BEHIND):
            after = _after(look, BEHIND, throw)
            if voids(after):
                continue
            if after.thrower is None:
                values.append(evaluate(after, 0))
                continue
            answers = [_after(look, after, answer) for answer in throws(after)]
            kept = [evaluate(answer, 0) for answer in answers if not voids(answer)]
            if not kept:
                values.append(evaluate(answers[-1], 0))
            else:
                values.append(max(kept) if after.thrower == 0 else min(kept))
        value, _ = _finish(minimax(LookAhead(), BEHIND, 0, MEDIUM_DEPTH))
        self.assertEqual(value, max(values))
```

- **As contas à mão:** para cada lançamento, as respostas; o mínimo se responde o adversário, o máximo se as regras dão outra vez a vez à IA. A procura tem de dar exatamente o mesmo número.
- **Os casos à parte, como no `minimax`:** um lançamento que tira o bolim do campo (`voids`) não conta; um que acaba a ronda vale logo a avaliação, sem respostas; e se todas as respostas anulassem a ronda, valia a última.
- **A profundidade 1** simula cada lançamento uma vez e retoma o ponto ao adversário. **Uma folha** vale a avaliação, sem simular nada.
- **O bolim fora não se escolhe:** no `EDGE_TABLE`, para o lugar 1, anular valia mais do que qualquer outro lançamento. O teste confirma isso primeiro, e depois que a procura escolhe outro.
- **A mesma mesa dá o mesmo lançamento**, e uma mesa com a ronda acabada é recusada.

### `MinimaxPlannerTest`: a procura dentro da IA

**Problema:** a IA tem de lançar mesmo o que a procura simulou, e se a bola parasse noutro sítio, a procura tinha sido feita sobre uma jogada que não acontece.

```python
        (ball,) = loop.current.balls
        self.assertAlmostEqual(ball.x, looked.x, places=3)
        self.assertAlmostEqual(ball.y, looked.y, places=3)
```

- **A IA joga o que simulou:** num jogo verdadeiro, com a IA no lugar 0, a bola para a menos de 0,001 do sítio onde a procura a pôs.
- **Larga meio tick abaixo** do número inteiro de ticks que simulou.
- **Quem começou a ronda:** se ninguém lançou, foi ela; se o outro já lançou, foi o outro. Num lançamento seguinte da mesma ronda, guarda-o.
- **O custo** é o número de lançamentos simulados.
- **O fácil ganha ao NPC simples** numa partida inteira (0,5 s de teste). O médio contra os outros mede-se na ferramenta, porque cada partida dura vários segundos ([`measure_petanque_ai.md`](../tools/measure_petanque_ai.md)).

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Agente: estado, operadores, sucessor, custo | P10 p.9 | `ThrowsTest`, `LookAheadTest`, o custo |
| Função de avaliação | P10 p.10 | `LastWordTest`, `EvaluateTest` |
| MINIMAX | P10 p.11 | `MinimaxTest`, as contas à mão |
| Command | P4 pp.3–7 | a IA joga com os comandos do teclado e acerta no que simulou |

## O que dizer na defesa

- "Testamos o MINIMAX contra as contas feitas à mão na mesma mesa, e a cópia do jogo contra o jogo verdadeiro tick a tick. A IA, a jogar, põe a bola a menos de 0,001 do sítio que a procura previu."

## Perguntas que o docente pode fazer

1. **Como sabem que o MINIMAX escolhe bem?** Um teste faz as contas à mão, com o máximo e o mínimo em cada nó, e compara com a procura: dão o mesmo número.
2. **E que a física da procura é a do jogo?** Um teste joga o mesmo lançamento pelos dois caminhos e compara o bolim, as bolas e quem lança a seguir.
3. **Porque não testam o médio contra o fácil aqui?** Cada partida leva segundos. Mede-se na ferramenta, em 10 partidas; aqui fica a partida do fácil contra o NPC simples, que é rápida.
