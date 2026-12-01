# `tools/measure_petanque_ai.py`

**Em resumo:** este script põe as IAs da petanca a jogar umas contra as outras e mede tudo. Mede quanto custa simular um lançamento, quantos lançamentos cada nível experimenta por jogada, quanto tempo pensa, quanto demora um tick enquanto pensa, e quem ganha. Os números entram no README e na defesa do MINIMAX (#35).

Corre-se na raiz do repositório, com o `.venv` ativo: `python -m tools.measure_petanque_ai`. Leva uns 4 a 5 minutos.

## O código, bloco a bloco

### Os níveis e os confrontos

**Problema:** comparar os níveis entre si e com o NPC simples, com os dois lados do campo.

```python
type Level = tuple[str, int | None]  # a name, and the depth of its search (None: the simple NPC)
NPC: Level = ("NPC simples", None)
EASY: Level = ("fácil", EASY_DEPTH)
MEDIUM: Level = ("médio", MEDIUM_DEPTH)
PAIRINGS: tuple[tuple[Level, Level], ...] = ((EASY, NPC), (MEDIUM, NPC), (MEDIUM, EASY))
```

- Três confrontos: o fácil e o médio contra o NPC simples, e o médio contra o fácil.
- **10 partidas por confronto:** os 5 sítios do bolim, cada um a começar a lista, e cada nível em cada lado. O jogo não tem nada ao calhas: a mesma partida dá sempre o mesmo. É a ordem dos sítios do bolim que faz as partidas diferentes.
- **Os dois lados** contam, porque quem lança em segundo numa ronda tem a última bola.

### `CountingPlanner`: contar o trabalho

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

- É um planeador que embrulha o verdadeiro: passa-lhe cada passo, conta os passos (ticks a pensar) e, no fim, lê no `cost` quantos lançamentos ele simulou. A IA não dá pela diferença ([bases: Geradores](../../bases.md#geradores-yield-e-yield-from)).

### `_throw_us` e `_match`

- **`_throw_us`:** os 9 lançamentos do início de uma ronda, o mais rápido de 5 repetições, em microssegundos por lançamento.
- **`_match`:** uma partida inteira, com o tempo de cada tick (`loop.advance`) em nanossegundos.
- **O percentil 99** é o tempo abaixo do qual ficam 99 ticks em cada 100. Diz mais do que o máximo, que apanha uma pausa do Windows ou do coletor de lixo do Python.

## Números

Medido a 2026-12-01, no PC do António:

```text
one throw looked ahead: 3359 us (fastest of 5)
fácil against NPC simples: 10-0 in 10 matches; tick 4.6 ms at the 99th percentile, 11.0 ms at most
médio against NPC simples: 10-0 in 10 matches; tick 5.4 ms at the 99th percentile, 18.4 ms at most
médio against fácil: 10-0 in 10 matches; tick 5.4 ms at the 99th percentile, 16.4 ms at most
fácil: 10 throws looked ahead a plan (10 at most), thinking 0.21 s on average and 0.25 s at most, over 221 plans
médio: 79 throws looked ahead a plan (110 at most), thinking 1.73 s on average and 2.57 s at most, over 233 plans
```

- **Os dois níveis ganham sempre ao NPC simples**, e o médio ganha sempre ao fácil.
- **O fácil** pensa 0,21 s, menos do que a espera de meio segundo: o jogador não nota a procura.
- **O médio** pensa 1,7 s em média, até 2,6 s.
- **O tick** fica nos 5,4 ms no percentil 99, um terço do frame. O máximo, 18 ms, é raro, e entre partidas varia.
- **Antes, com a avaliação «os pontos se a ronda acabasse agora»** e um lançamento inteiro por passo, a mesma ferramenta deu: médio contra fácil 0–10, e o tick até 38 ms. Essas duas medições mudaram a avaliação e o tamanho do passo (ADR 0050).

## O que dizer na defesa

- "Medimos os níveis em 10 partidas por confronto, com os lados trocados: o médio ganha 10–0 ao fácil, e os dois ganham 10–0 ao NPC simples. O médio pensa 1,7 s, e o tick fica nos 5,4 ms no percentil 99."

## Perguntas que o docente pode fazer

1. **Porque é que 10 partidas chegam?** O jogo não tem nada ao calhas: repetir a mesma partida dá o mesmo resultado. As 10 são diferentes porque o bolim começa noutro sítio e os lados trocam.
2. **Porque o percentil 99, e não a média?** A média esconde os ticks maus. O que o jogador sente é o tick mais lento; o percentil 99 diz esse tempo sem contar uma pausa rara do sistema.
