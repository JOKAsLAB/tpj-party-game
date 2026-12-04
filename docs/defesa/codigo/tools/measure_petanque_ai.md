# `tools/measure_petanque_ai.py`

**Em resumo:** este script põe as IAs da petanca a jogar umas contra as outras e mede tudo. Mede quanto custa simular um lançamento, quantos lançamentos cada nível experimenta por jogada, quanto tempo pensa, quanto demora um tick enquanto pensa, e quem ganha. Os números entram no README e na defesa do MINIMAX (#35) e do MCTS (#36).

Corre-se na raiz do repositório, com o `.venv` ativo: `python -m tools.measure_petanque_ai`. Leva 5 a 10 minutos, conforme o PC: 5,4 minutos a 2026-12-04, num PC onde um lançamento custa 1,8 ms; no do António, onde custa o dobro, perto de 10.

## O código, bloco a bloco

### Os níveis e os confrontos

**Problema:** comparar os níveis entre si e com o NPC simples, com os dois lados do campo.

```python
NPC: Level = ("NPC simples", None)
EASY: Level = ("fácil", partial(MinimaxPlanner, EASY_DEPTH, inverse=NET_INVERSE))
MEDIUM: Level = ("médio", partial(MinimaxPlanner, MEDIUM_DEPTH, inverse=NET_INVERSE))
HARD: Level = ("difícil", partial(MctsPlanner, inverse=NET_INVERSE))
PAIRINGS: tuple[tuple[Level, Level], ...] = (
    (EASY, NPC), (MEDIUM, NPC), (MEDIUM, EASY), (HARD, NPC), (HARD, EASY), (HARD, MEDIUM),
)
```

- Cada nível é um nome e a função que cria o seu planeador; o NPC simples não tem (`None`), e a IA usa o de omissão. O `inverse=NET_INVERSE` diz aos três planeadores que escolham a mira e a força com a rede neuronal, como no menu; sem ele usariam a fórmula (`formula_inverse`).
- Seis confrontos: os três níveis contra o NPC simples e uns contra os outros.
- **10 partidas por confronto:** os 5 sítios do bolim, cada um a começar a lista, e cada nível em cada lado. O jogo não tem nada ao calhas: a mesma partida dá sempre o mesmo. É a ordem dos sítios do bolim que faz as partidas diferentes.
- **Os dois lados** contam, porque quem lança em segundo numa ronda tem a última bola.

### `CountingPlanner`: contar o trabalho

**Problema:** saber quantos passos e quantos lançamentos cada planeador gasta por jogada, sem mexer no planeador.

```python
    def plan(self, state: PetanqueState) -> Thinking:
        cost = self._planner.cost
        thinking = self._planner.plan(state)
        steps = 0
        while True:
            try:
                next(thinking)
            except StopIteration as done:
                self.steps.append(steps)
                self.throws.append(self._planner.cost - cost)
                return done.value
            steps += 1
            yield
```

- É um planeador que embrulha o verdadeiro, MINIMAX ou MCTS: passa-lhe cada passo, conta os passos (ticks a pensar) e, no fim, lê no `cost` quantos lançamentos ele simulou. A IA não dá pela diferença ([bases: Geradores](../../bases.md#geradores-yield-e-yield-from)).

### `_throw_us` e `_match`

- **`_throw_us`:** os 9 lançamentos do início de uma ronda, o mais rápido de 5 repetições, em microssegundos por lançamento.
- **`_match`:** uma partida inteira, com o tempo de cada tick (`loop.advance`) em nanossegundos.
- **O percentil 99** é o tempo abaixo do qual ficam 99 ticks em cada 100. Diz mais do que o máximo, que apanha uma pausa do Windows ou do coletor de lixo do Python.

## Números

Medido a 2026-12-01, no PC do António, com o MCTS (#36):

```text
one throw looked ahead: 3827 us (fastest of 5)
fácil against NPC simples: 10-0 in 10 matches; tick 6.1 ms at the 99th percentile, 19.2 ms at most
médio against NPC simples: 10-0 in 10 matches; tick 12.7 ms at the 99th percentile, 34.4 ms at most
médio against fácil: 10-0 in 10 matches; tick 11.5 ms at the 99th percentile, 69.3 ms at most
difícil against NPC simples: 10-0 in 10 matches; tick 8.2 ms at the 99th percentile, 22.6 ms at most
difícil against fácil: 0-10 in 10 matches; tick 9.3 ms at the 99th percentile, 31.8 ms at most
difícil against médio: 1-9 in 10 matches; tick 12.2 ms at the 99th percentile, 62.1 ms at most
fácil: 10 throws looked ahead a plan (10 at most), thinking 0.21 s on average and 0.25 s at most, over 329 plans
médio: 79 throws looked ahead a plan (110 at most), thinking 1.73 s on average and 2.57 s at most, over 344 plans
difícil: 153 throws looked ahead a plan (307 at most), thinking 3.24 s on average and 6.67 s at most, over 338 plans
```

Com a rede neuronal nos três níveis (#37, ADR 0052), a mesma ferramenta deu:

```text
one throw looked ahead: 3878 us (fastest of 5)
fácil against NPC simples: 10-0 in 10 matches; tick 4.7 ms at the 99th percentile, 15.7 ms at most
médio against NPC simples: 10-0 in 10 matches; tick 6.4 ms at the 99th percentile, 21.9 ms at most
médio against fácil: 8-2 in 10 matches; tick 6.0 ms at the 99th percentile, 28.6 ms at most
difícil against NPC simples: 10-0 in 10 matches; tick 6.4 ms at the 99th percentile, 18.8 ms at most
difícil against fácil: 0-10 in 10 matches; tick 5.8 ms at the 99th percentile, 12.9 ms at most
difícil against médio: 0-10 in 10 matches; tick 6.9 ms at the 99th percentile, 38.0 ms at most
fácil: 10 throws looked ahead a plan (10 at most), thinking 0.21 s on average and 0.25 s at most, over 412 plans
médio: 81 throws looked ahead a plan (110 at most), thinking 1.76 s on average and 2.53 s at most, over 391 plans
difícil: 153 throws looked ahead a plan (307 at most), thinking 3.26 s on average and 6.52 s at most, over 389 plans
```

Os níveis da ferramenta são os do menu: desde a #37, com a rede. A rede erra um pouco mais do que a fórmula, e o médio passa a perder duas partidas em dez com o fácil.

Na corrida da #35, com o PC menos carregado, um lançamento custava 3,4 ms e o tick do médio ficava nos 5,4 ms no percentil 99. Os confrontos e as contagens de lançamentos deram o mesmo nas duas corridas: o jogo não tem nada ao calhas, e o MCTS tem semente fixa. A corrida com a rede repetiu-se a 2026-12-04 noutro PC, com os mesmos confrontos e as mesmas contagens.

- **Os três níveis ganham sempre ao NPC simples**, e o médio ganha ao fácil em 8 partidas de 10 com a rede (10 de 10 com a fórmula).
- **O difícil (MCTS) perde ao fácil e ao médio**, 0–10 e 0–10 com a rede (0–10 e 1–9 com a fórmula): os rollouts ao calhas avaliam as mesas como se os jogadores falhassem muito (ADR 0051).
- **O difícil pensa mais:** 153 lançamentos por jogada, 3,3 s em média e até 6,5 s.
- **O fácil** pensa 0,21 s, menos do que a espera de meio segundo: o jogador não nota a procura.
- **O médio** pensa 1,8 s em média, até 2,5 s.
- **O tick** fica nos 4,7 a 6,9 ms no percentil 99 com a rede (5,4 ms na corrida da #35 e até 12,7 ms com a fórmula), conforme a carga do PC. O máximo apanha pausas do sistema, e varia de corrida para corrida.
- **Antes, com a avaliação «os pontos se a ronda acabasse agora»** e um lançamento inteiro por passo, a mesma ferramenta deu: médio contra fácil 0–10, e o tick até 38 ms. Essas duas medições mudaram a avaliação e o tamanho do passo (ADR 0050).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| NPC simples | P10 pp.4–5 | `NPC`: o adversário de referência dos três níveis |
| MINIMAX | P10 pp.9–11 | `EASY` e `MEDIUM`, com profundidades diferentes |
| MCTS | P10 p.12 e p.15 | `HARD` |
| Redes neuronais | P10 p.14 | `inverse=NET_INVERSE` nos três níveis |
| Game Loop: um tick de cada vez | P4 p.24 | `loop.advance(TICK_NS)` no `_match` |

Fora dos slides: o percentil 99, o mais rápido de várias repetições.

## O que dizer na defesa

- "Medimos os níveis em 10 partidas por confronto, com os lados trocados: o médio ganha 8–2 ao fácil, e os três ganham 10–0 ao NPC simples. O MCTS do difícil perde 0–10 ao médio, e sabemos porquê: os rollouts ao calhas não jogam como as IAs."

## Perguntas que o docente pode fazer

1. **Porque é que 10 partidas chegam?** O jogo não tem nada ao calhas: repetir a mesma partida dá o mesmo resultado. As 10 são diferentes porque o bolim começa noutro sítio e os lados trocam.
2. **Porque o percentil 99, e não a média?** A média esconde os ticks maus. O que o jogador sente é o tick mais lento; o percentil 99 diz esse tempo sem contar uma pausa rara do sistema.
