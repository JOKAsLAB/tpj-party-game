# `party/minigames/paint/pathfinding.py`

**Em resumo:** encontra o caminho mais curto entre duas casas do chão da Pinta, à volta dos blocos. Experimenta primeiro as casas que parecem mais perto do destino, e por isso chega lá sem ver o chão todo. É o A\* da P10 p.13.

## A ideia, sem código

Pensa em atravessar uma cidade a pé sem mapa, mas sabendo para que lado fica o destino. Em cada esquina, escolhes a rua que, somando o que já andaste com o que ainda falta em linha reta, parece dar o caminho mais curto. Se essa rua der num beco, voltas à melhor alternativa que deixaste para trás. Chegas pelo caminho mais curto, e quase nunca entras em ruas que vão para o lado errado.

## O código, bloco a bloco

### Os custos e os vizinhos

**Problema:** cada passo tem um custo, e um passo na diagonal é mais comprido do que um passo de lado.

```python
STRAIGHT: float = 1.0  # the cost of a step to a cell beside, above or below
DIAGONAL: float = math.sqrt(2.0)  # the cost of a step to a corner cell: as far as it really is
STEPS: tuple[tuple[int, int], ...] = ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1))
```

- Uma casa tem 8 vizinhas: 4 de lado e 4 nos cantos. Um passo de lado custa 1; um passo para o canto custa √2 ≈ 1,41, a distância verdadeira entre os centros. Se a diagonal custasse 1, o caminho fazia ziguezagues que parecem mais curtos e não são.
- `STEPS` são as 8 mudanças de (linha, coluna).

### `octile`: a heurística

**Problema:** o A\* precisa de uma estimativa do que falta, que nunca diga mais do que o custo verdadeiro.

```python
def octile(cell: int, goal: int) -> float:
    row, column = divmod(cell, COLUMNS)
    goal_row, goal_column = divmod(goal, COLUMNS)
    across, down = abs(column - goal_column), abs(row - goal_row)
    return STRAIGHT * (across + down) + (DIAGONAL - 2.0 * STRAIGHT) * min(across, down)
```

- **A heurística** é o custo do caminho se não houvesse blocos: tantos passos na diagonal quantos o menor dos dois lados, e o resto a direito. A conta faz isso: começa com tudo a direito e troca cada par (um de lado, um para cima) por uma diagonal, que custa √2 em vez de 2.
- **É admissível:** nunca diz mais do que o custo real, porque os blocos só podem tornar o caminho mais comprido. É isso que garante que o A\* dá o caminho mais curto (P10 p.13: «custo desde a origem mais a heurística até ao destino»).
- O nome vem de «octil»: os 8 sentidos de um octógono.

### `path_cost`: o custo de um caminho

**Problema:** a IA tem de comparar o seu caminho com o do outro jogador, por isso precisa de um número que diga quanto custa percorrer uma lista de casas.

```python
def path_cost(path: Sequence[int]) -> float:
    return sum(
        DIAGONAL if here // COLUMNS != there // COLUMNS and here % COLUMNS != there % COLUMNS else STRAIGHT
        for here, there in zip(path, path[1:])
    )
```

- Soma os passos: diagonal se mudam a linha e a coluna, a direito se só muda uma. `zip(path, path[1:])` dá cada par de casas seguidas. A IA usa-o para saber quem chega primeiro a uma marca.

### `find_path`: o A\*

**Problema:** de todas as maneiras de ir de uma casa a outra, encontrar a mais barata, sem cortar cantos de blocos e sem ver o chão todo.

```python
    if blocked[start] or blocked[goal]:
        return None
    best: dict[int, float] = {start: 0.0}  # g: the cheapest known cost from the start
    came_from: dict[int, int] = {}
    frontier: list[tuple[float, float, int]] = [(octile(start, goal), 0.0, start)]  # (f, g, cell)
    while frontier:
        _f, cost, cell = heapq.heappop(frontier)
        if cell == goal:
            path = [cell]
            while cell in came_from:
                cell = came_from[cell]
                path.append(cell)
            path.reverse()
            return path
        if cost > best[cell]:
            continue  # a cheaper way to this cell was found after this entry was pushed
```

- **`best` (g):** o custo mais barato conhecido desde a partida até cada casa. **`came_from`:** de que casa se chegou a cada uma por esse caminho.
- **A fronteira** são as casas por ver, num *heap* (`heapq`): uma lista arrumada de modo que tirar a mais pequena é rápido. Cada entrada é (f, g, casa), e o heap ordena pelo primeiro, **f = g + h**: o custo até aqui mais a estimativa do que falta.
- **Tira sempre a casa com o f mais pequeno.** Quando tira o destino, o caminho é o mais barato, porque a heurística nunca exagera.
- **O caminho** reconstrói-se de trás para a frente, seguindo o `came_from` desde o destino até à partida, e vira-se ao contrário.
- **`cost > best[cell]`:** uma casa pode entrar no heap mais do que uma vez, se depois se achar um caminho mais barato para ela. A entrada antiga, mais cara, salta-se. É mais simples do que tirar entradas do meio do heap.

**Problema:** de cada casa tirada da fronteira, olham-se as vizinhas: quais se podem pisar, sem bloco e sem cortar cantos, e guarda-se o caminho mais barato até cada uma.

```python
        row, column = divmod(cell, COLUMNS)
        for d_row, d_column in STEPS:
            next_row, next_column = row + d_row, column + d_column
            if not (0 <= next_row < ROWS and 0 <= next_column < COLUMNS):
                continue
            nxt = next_row * COLUMNS + next_column
            if blocked[nxt]:
                continue
            diagonal = d_row != 0 and d_column != 0
            if diagonal and (blocked[row * COLUMNS + next_column] or blocked[next_row * COLUMNS + column]):
                continue
            step_cost = cost + (DIAGONAL if diagonal else STRAIGHT)
            if step_cost < best.get(nxt, math.inf):
                best[nxt] = step_cost
                came_from[nxt] = cell
                heapq.heappush(frontier, (step_cost + octile(nxt, goal), step_cost, nxt))
    return None
```

- **Cada vizinha** dentro do chão e sem bloco é uma candidata.
- **Não corta cantos:** um passo na diagonal só vale se as duas casas de lado também estiverem livres. Entre dois blocos que só se tocam num canto não há espaço para um corpo, e a física não deixava passar.
- **Se o caminho por esta casa é mais barato** do que o melhor conhecido para a vizinha, guarda-o e põe a vizinha no heap com o seu f.
- **Sem caminho:** o heap esvazia-se sem chegar ao destino, e devolve `None`. Também devolve `None` se a partida ou o destino estiverem debaixo de um bloco.

## Números

Medido a 2026-12-01, 1000 caminhos entre casas ao calhas em 50 arenas: 0,26 ms (mediana), 0,41 ms em média e 3,5 ms no pior. A IA calcula-os só quando escolhe, duas vezes por segundo; numa partida IA contra IA, 48 caminhos ([`ai.md`](ai.md)).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| A\*: f = g + h, o custo desde a origem mais a heurística | P10 p.13 | `find_path`, com a fronteira ordenada por f |
| Heurística admissível | P10 p.13 | `octile` |
| Estado, operadores, custo do caminho | P10 p.9 | as casas, os 8 passos, `STRAIGHT` e `DIAGONAL` |

Fora dos slides: o `heapq`, a distância octil, não cortar cantos, saltar as entradas antigas do heap.

## O que dizer na defesa

- "O A\* da P10 p.13 procura o caminho mais barato na grelha: tira sempre da fronteira a casa com menor f, que é o custo desde a partida, g, mais a heurística até ao destino, h."
- "A nossa heurística é a distância octil, o custo sem blocos com passos na diagonal. Nunca diz mais do que o custo real, por isso o caminho que sai é o mais curto. E um passo na diagonal não corta o canto de um bloco."

## Perguntas que o docente pode fazer

1. **Qual é a diferença para o Dijkstra?** O Dijkstra é o A\* com h = 0: alarga-se para todos os lados por igual. A heurística faz o A\* ir primeiro na direção do destino, e ver menos casas. Os testes comparam os dois: o custo dos caminhos é o mesmo.
2. **Porque é que a heurística tem de ser admissível?** Se exagerasse, o A\* podia tirar o destino do heap antes de ver um caminho mais barato, e o caminho deixava de ser o mais curto.
3. **Porque é que a diagonal custa √2?** Porque é essa a distância entre os centros de duas casas em canto. Com custo 1, os caminhos fariam ziguezagues que não são mais curtos de verdade.
4. **O que é o «não cortar cantos»?** Um passo na diagonal só se as duas casas ao lado estiverem livres. Senão, o caminho passava entre dois blocos que se tocam num canto, onde o jogador não cabe.
5. **Como sabem que o caminho é o mais curto?** Um teste compara, em 40 grelhas ao calhas com um quarto das casas bloqueadas, o custo de cada caminho com o de uma procura sem heurística (Dijkstra). São iguais.

Testes: [`tests/test_paint_pathfinding.py`](../../../tests/test_paint_pathfinding.md).
