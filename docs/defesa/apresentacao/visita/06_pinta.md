# Paragem 6: Pinta a arena

**Em resumo:** na Pinta, ganha quem pintar mais chão em 60 segundos. Esta paragem mostra quatro coisas: a arena, que não está desenhada em lado nenhum e sai de um número (a semente); o caminho da IA à volta dos blocos (A\*); as bolas de tinta, que voam em arco; e as gotas, que vivem em listas de números em vez de objetos. A pergunta do docente, «onde está o mapa e como se muda», aqui tem uma resposta diferente da do hóquei.

## 1. A arena gerada pela semente

**Abrir:** `party/minigames/paint/arena.py` (Ctrl+P, `paint/arena`), linhas 31 a 36; depois as linhas 97 a 111.

```python
BLOCKS_PER_SIDE: int = 3  # each one has its mirror on the other side
MIN_BLOCK_CELLS: int = 2  # a block's width or height, in cells
MAX_BLOCK_CELLS: int = 4
MIN_GAP: int = 2  # cells between two blocks, and between a block and an edge: 40 units, wider than a player
CLEARANCE: float = 60.0  # world units from a block to a start or a pick-up spot: room for a player to stand
MAX_TRIES: int = 200  # blocks tried for one side; a seed that places fewer has fewer blocks, the same every time
```

```python
    left: list[Block] = []
    if seed != OPEN_SEED:
        chance = random.Random(seed)
        for _ in range(MAX_TRIES):
            if len(left) == BLOCKS_PER_SIDE:
                break
            width = chance.randint(MIN_BLOCK_CELLS, MAX_BLOCK_CELLS)
            height = chance.randint(MIN_BLOCK_CELLS, MAX_BLOCK_CELLS)
            # the right edge stays MIN_GAP / 2 from the middle line, so a block and its mirror keep MIN_GAP
            column = chance.randint(MIN_GAP, HALF_COLUMNS - MIN_GAP // 2 - width)
            row = chance.randint(MIN_GAP, ROWS - MIN_GAP - height)
            block = Block(column, row, width, height)
            if _clear(block) and all(block.apart_from(kept) for kept in left):
                left.append(block)
    blocks = tuple(left) + tuple(block.mirrored() for block in left)
```

**Dizer:** «A Pinta não tem um ficheiro de mapa: a arena é gerada por código a partir de um número, a semente. Está aqui, no `generate_arena`. Um gerador de números ao acaso começa na semente e sorteia blocos para a metade esquerda: a largura, a altura e o sítio. Fica com os que guardam distância às bordas, à linha do meio, aos blocos que já ficaram e aos sítios onde os jogadores começam e onde aparecem as marcas. Cada bloco que fica ganha um espelho na metade direita, para a arena ser igual para os dois. A mesma semente dá sempre a mesma arena, em qualquer PC. Para mudar a arena, mudam-se estas constantes: `BLOCKS_PER_SIDE = 5` põe cinco blocos de cada lado, e o `MAX_BLOCK_CELLS` deixa-os maiores. Contra a IA, a semente é sorteada em cada partida, no `matches.py`, linha 50; para jogar sempre na mesma arena, põe-se lá um número fixo. Na matéria, é geração procedural, PCG, da P10. Está feito assim por causa da rede: em vez de mandar os blocos, manda-se a semente, que são 4 bytes, e cada PC gera a mesma arena.»

**Perceber:**

- O chão é uma grelha de 40 × 30 casas (`state.py`, linhas 12 e 13), cada uma com 20 unidades de lado (`CELL_SIZE`, `arena.py`, linha 23). O lado sai da janela, que está em `party/core/window.py`: 800 ÷ 40 = 20. Por isso a arena tem 800 × 600, como o hóquei. Os blocos são retângulos de casas inteiras.
- `random.Random(seed)` é um gerador de números «ao acaso» só da arena. Não é acaso a sério: é uma conta que, a partir do mesmo número inicial, dá sempre a mesma sequência. Chama-se pseudoaleatório, e é isso que deixa a semente repetir a arena.
- A folga entre blocos e às bordas é de 2 casas, 40 unidades (`MIN_GAP`), e um jogador tem 36 de largura (`PLAYER_RADIUS = 18`, `player.py`, linha 10). Por isso nenhum bloco fecha uma parte do chão. A arena é jogável **por construção**: não é preciso confirmar depois com uma procura (ADR 0046).
- O sorteio tenta 200 vezes no máximo (`MAX_TRIES`). Uma semente com azar pode ficar com menos blocos, mas sempre os mesmos.
- A semente 0 (`OPEN_SEED`, `state.py`, linha 20) é o chão sem blocos. É o dos testes.
- Na simulação, cada bloco é um corpo parado da física (`_block_body`, `simulation.py`, linha 67): os jogadores param nele. As bolas voam por cima, porque a física não testa choques com o que está no ar (`physics/world.py`, linha 171). As casas debaixo de um bloco não se pintam e não contam para a percentagem.
- Em rede, quem cria a sala sorteia a semente e manda-a quando a partida começa (`matches.py`, linha 252). A fotografia de cada tick leva-a também, e o desenho e a IA geram a arena a partir dela. Mandar os blocos em cada fotografia custava mais 1200 bytes, e a fotografia deixava de caber num datagrama (ADR 0046; a rede é a paragem 8).

<a id="p6-astar"></a>
## 2. O caminho da IA: A\*

**Abrir:** `party/minigames/paint/pathfinding.py` (Ctrl+P, `pathfinding`), linhas 41 a 70.

```python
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
```

**Dizer:** «A IA da Pinta anda à volta dos blocos com o A\*, da P10. Está em `pathfinding.py`. O chão é a grelha de casas, e cada casa liga às oito à volta. O A\* olha sempre primeiro para a casa com o menor f, que é o custo desde a partida, g, mais uma estimativa do que falta até ao destino, h. As casas por ver ficam num heap, uma fila que dá sempre a menor primeiro. Quando tira o destino, refaz o caminho para trás pelo `came_from`. A estimativa é a distância octil: quanto custava se não houvesse blocos. Como nunca diz mais do que o custo real, o caminho que o A\* dá é o mais barato. Para mudar como a IA anda: só com passos direitos, tiram-se as diagonais de `STEPS`, na linha 12; sem estimativa, com a `octile` a devolver 0, é o algoritmo de Dijkstra, que dá um caminho igualmente barato mas olha para muitas mais casas. Com o F3 vê-se o caminho que a IA planeou.»

**Perceber:**

- Um passo para o lado, para cima ou para baixo custa 1; um passo na diagonal custa √2, cerca de 1,41, porque a diagonal é mais comprida (linhas 9 e 10).
- **Heurística** é uma estimativa rápida do que falta. É **admissível** se nunca disser mais do que o custo real; com uma admissível, o A\* dá sempre o caminho mais barato. A octil (linha 15) é a conta exata para uma grelha de oito vizinhas sem obstáculos, por isso nunca exagera. A admissibilidade não vem nos slides.
- Não corta cantos (linha 64): um passo na diagonal só vale se as duas casas do lado estiverem livres. Senão o jogador, que é redondo e tem quase duas casas de largura, raspava no canto do bloco.
- `heapq` é a fila de prioridade da biblioteca do Python: o `heappop` tira sempre o menor elemento, aqui o menor f.
- Uma casa pode entrar na fila mais do que uma vez, com custos diferentes. Quando sai uma entrada velha, mais cara do que o melhor custo já conhecido, salta-se (linha 53). É mais simples do que mudar o que já está na fila.
- **Como a IA o usa** (`ai.py`): duas vezes por segundo (`RETARGET_TICKS`, linha 15) escolhe um objetivo. Se há uma marca no chão e o seu caminho até lá não custa mais do que o do outro jogador, vai à marca (`_pickup_path`, linha 152). Senão, procura a casa por pintar mais próxima em linha reta (`nearest_to_paint`, linha 21). Se essa casa está ao alcance de um disparo, não anda, porque a bola voa por cima dos blocos; só anda pelo A\* se estiver longe (linha 148). Depois roda até apontar e segura a carga até a força chegar para a bola cair lá.
- A IA lê só a fotografia, como o ecrã. Os blocos tira-os da semente que vem na fotografia (linhas 137 e 138).
- O caminho que o F3 desenha vai num objeto à parte, o `AIPaths` (linha 44), que a IA escreve e o desenho lê (`renderer.py`, linha 224). Não vai na fotografia: é um plano da IA, não uma regra do jogo.
- Medido (ADR 0047): um caminho custa 0,26 ms a meio da distribuição e 3,5 ms no pior caso. Contra um jogador parado, a IA passou de 25% para 37% do chão quando deixou de andar a direito contra os blocos.

<a id="p6-bolas"></a>
## 3. As bolas de tinta

**Abrir:** `party/minigames/paint/shots.json` (Ctrl+P, `shots.json`); depois `simulation.py`, linhas 153 a 167.

```json
{
  "every_seconds": 8,
  "lasts_seconds": 6,
  "spots": [[400, 300], [400, 120], [400, 480]],
  "types": {
    "normal": {"colour": [245, 245, 245], "launch_speed": 400, "ball_radius": 6, "splat_radius": 40, "drops": 6},
    "fast": {"colour": [255, 210, 60], "launch_speed": 260, "ball_radius": 5, "splat_radius": 30, "drops": 4},
    "wide": {"colour": [120, 230, 140], "launch_speed": 400, "ball_radius": 9, "splat_radius": 56, "drops": 8}
  }
}
```

```python
    def _shoot(self, seat: int, painter: Painter, charge: float) -> None:
        """A ball leaves the player's centre, with the shot its launcher makes, a clone of the kind it
        holds (Prototype, P4 pp.15-17): up at the shot's launch speed, and along the aim at the speed
        that lands it `shot_range(charge)` away. Every ball of a kind flies as long, so the range is
        the speed along the ground times that time (ballistics, ficha)."""
        body = painter.body
        shot = painter.launcher.shoot(seat)
        speed = shot_range(charge) / shot.flight_seconds
        angle = painter.aim.angle
        ball = Body(
            Circle(shot.ball_radius), body.x, body.y,
            vx=speed * math.cos(angle), vy=speed * math.sin(angle), mass=BALL_MASS, vz=shot.launch_speed,
        )
        self._flying[ball] = shot
        self._add_body(ball)
```

**Dizer:** «Os tipos de disparo estão neste ficheiro: o normal, o rápido e o largo. Cada um tem a cor, a velocidade com que sobe, o tamanho da bola, o raio da mancha e quantas gotas atira. O normal é o de sempre. Os outros dois aparecem como marcas no chão, uma de cada vez, 8 segundos depois de a última ser apanhada, à vez nos três sítios de `spots`, e quem passa por cima fica com esse disparo durante 6 segundos. Para mudar um disparo, muda-se o ficheiro; para juntar um tipo, junta-se uma linha. Quando um jogador dispara, o `_shoot` cria uma bola, um corpo da física com velocidade para cima, o `vz`. A gravidade puxa-a para baixo e ela cai onde a carga diz. Como todas as bolas de um tipo voam o mesmo tempo, a velocidade ao longo do chão é só a distância a dividir por esse tempo. Na matéria, o voo é balística, que está na ficha da cadeira e não nos slides. Cada tipo de disparo é um Prototype, da P4: faz-se uma vez a partir do ficheiro, com as contas feitas, e cada bola leva uma cópia.»

**Perceber:**

- O jogo é visto de cima, mas a física tem altura: cada corpo tem um `z`, a altura acima do chão, e um `vz`, a velocidade para cima. No ar, a gravidade tira-lhe 980 unidades por segundo de velocidade para cima em cada segundo (`GRAVITY`, `physics/world.py`, linha 12).
- **Tempo de voo:** uma bola que sai do chão a subir a `vz` volta ao chão ao fim de 2·vz/g. O normal voa 2 × 400 / 980 ≈ 0,82 s; o rápido, 2 × 260 / 980 ≈ 0,53 s. A conta é o `time_to_land` (`physics/world.py`, linha 178).
- **Alcance:** um toque cai a 80 unidades e a carga cheia a 400, com tudo o que fica entre os dois em linha reta (`shot_range`, `simulation.py`, linha 54). A carga enche num segundo (`CHARGE_SECONDS`, `player.py`, linha 15).
- **O desenho:** a sombra fica no sítio da bola no chão, e a bola é desenhada acima dela, meio píxel por cada unidade de altura (`renderer.py`, linhas 157 a 160). É isso que faz parecer um arco num jogo 2D.
- No ar, a bola não choca com nada, porque a física só procura choques entre o que está no chão (`physics/world.py`, linha 171). Por isso voa por cima dos blocos e dos jogadores.
- **Prototype** (P4 pp.15–17): a classe `Shot` (`shots.py`, linha 22) faz-se uma vez por tipo, com o tempo de voo e as direções das gotas já calculados. O `clone` (linha 38) copia-a e muda só o dono. O `Launcher` de cada jogador guarda o protótipo que tem na mão e volta ao normal quando a marca acaba (`player.py`, linha 74).
- **Ao cair**, o `_splat` (`simulation.py`, linha 207) pinta as casas cujo centro fica dentro do raio da mancha, por cima de qualquer tinta. Cada casa do chão é um byte: 0 sem tinta, 1 do jogador da esquerda, 2 do da direita.
- **Flyweight** (P4 pp.8–11): o que é igual em toda a tinta de um jogador, de quem é, guarda-se uma vez num `Ink` (`state.py`, linhas 37 a 48), e cada casa guarda só o byte que aponta para ele.
- **O marcador:** a simulação conta as casas de cada jogador à medida que muda cada uma; quando uma casa passa de um para o outro, tira-se um a um e soma-se um ao outro. A percentagem não precisa de contar o chão todo em cada tick. Conta só as casas livres de blocos. Ao fim de 60 s (`MATCH_SECONDS`, linha 34), ganha a maior percentagem, e pode haver empate (ADR 0037).

<a id="p6-gotas"></a>
## 4. As gotas em arrays

**Abrir:** `party/minigames/paint/drops.py` (Ctrl+P, `drops`), linhas 23 a 33.

```python
    def __init__(self, capacity: int) -> None:
        if capacity < 1:
            raise ValueError(f"the drops need room for one at least, got {capacity}")
        self.count: int = 0  # the live drops are 0 .. count - 1
        self.seat: array[int] = array("B", bytes(capacity))  # whose paint the drop is
        self.x: array[float] = array("d", [0.0]) * capacity  # over the floor, world units
        self.y: array[float] = array("d", [0.0]) * capacity
        self.z: array[float] = array("d", [0.0]) * capacity  # height above the floor
        self.vx: array[float] = array("d", [0.0]) * capacity  # world units per second
        self.vy: array[float] = array("d", [0.0]) * capacity
        self.vz: array[float] = array("d", [0.0]) * capacity  # upwards
```

**Dizer:** «Quando uma bola cai, atira gotas: seis no disparo normal. Cada gota voa um arco curto e pinta onde cai. As gotas não são objetos: estão em arrays, aqui em `drops.py`. Há um array para cada campo, o `x`, o `y`, a altura, as velocidades e o dono, e a gota número 3 é o que está na posição 3 de cada array. Os arrays fazem-se uma vez, com lugar para 16 gotas, e nunca mais se criam: uma gota que cai troca de lugar com a última. Duas funções correm sobre as gotas todas: `fly` move-as, e `land` pinta e tira as que caíram. Na matéria, é o ECS e o data oriented design da P9: cada gota é só um número, os componentes são os arrays e os sistemas são as funções. Para mudar, o número de gotas de cada disparo está no `shots.json`; o máximo no ar é o `MAX_DROPS`, em `state.py`, linha 18, e está limitado pelo tamanho da fotografia que vai pela rede.»

**Perceber:**

- **ECS** (Entity Component System, P9 pp.7–8): a entidade é só um número; os componentes são os dados, um array por campo; os sistemas são as funções que correm sobre todos os componentes de uma vez. Aqui, a entidade é a posição nos arrays e os sistemas são `fly` (linha 65) e `land` (linha 88).
- **Data oriented design:** arrumar os dados pela forma como se usam. Os `x` de todas as gotas ficam juntos na memória, porque o `fly` lê-os todos de seguida.
- `array("d", ...)` é uma lista da biblioteca do Python que guarda números em bruto, 8 bytes cada, lado a lado. Um objeto Python por gota gasta mais, porque cada objeto tem o seu cabeçalho.
- **Porquê arrays:** a regra do projeto é não criar objetos no que corre em cada tick. Com os arrays feitos uma vez, nenhum tick cria nem apaga nada.
- **Tirar uma gota** (`remove`, linha 55): a última gota viva passa para o lugar da que saiu. Assim as vivas são sempre as primeiras `count`, sem buracos, e nada se desloca. O `land` anda do fim para o princípio para não saltar a gota que veio ocupar um lugar.
- **Medido** (ADR 0040, `tools/measure_drops`): a 10 000 gotas, os arrays gastam 49 bytes por gota, contra 97 de um objeto simples e 414 de um `Sprite` do pygame. São 8 vezes mais rápidos do que os `Sprite`, mas 2 vezes mais lentos do que objetos simples, porque cada leitura de um array cria um número Python novo. Diz-se isto na defesa: em Python, o ECS poupa memória e não poupa tempo.
- O `fly` usa as mesmas contas exatas do voo que a física usa, por isso uma gota cai no mesmo sítio seja qual for a duração do passo.
- As gotas saem do sítio onde a bola caiu e caem a 70 unidades (`DROP_REACH`, `simulation.py`, linha 42), fora da mancha. Uma gota que cairia fora do chão não se faz. Se os arrays estão cheios, o salpico fica com menos gotas (linha 178).
- Na fotografia, cada gota vai em números inteiros, 6 bytes. A fotografia toda da Pinta tem 1467 bytes, e um datagrama UDP leva 1472 sem se partir (P8 p.7). É por isso que o máximo é 16.

## Experimenta

Cada mudança faz-se, corre-se o jogo, joga-se a Pinta contra a IA e desfaz-se, como na paragem 1.

1. **Partidas de 30 s.** Em `simulation.py`, linha 34: `MATCH_SECONDS: int = 30`. O relógio começa nos 30. O tempo conta-se em ticks, e o `MATCH_TICKS` da linha 35 acompanha sozinho. Falha 1 teste, o que confirma os 60 s.
2. **Sempre a mesma arena.** Em `matches.py`, linha 50: `seed = 7`. Todas as partidas contra a IA têm os mesmos seis blocos: volta ao menu, entra outra vez, e a arena repete-se. Todos os testes passam.
3. **Mais blocos.** Em `arena.py`, linha 31: `BLOCKS_PER_SIDE: int = 5`. A arena passa a ter dez blocos, cinco de cada lado, em espelho. Com o F3, vê-se a IA a contorná-los. Falha 1 teste da IA, que conta com o sítio dos blocos de uma semente.
4. **Um disparo novo.** Em `shots.json`, põe uma vírgula no fim da linha 8 e junta por baixo:

   ```json
       "slow": {"colour": [200, 120, 255], "launch_speed": 470, "ball_radius": 7, "splat_radius": 40, "drops": 6}
   ```

   As marcas passam a alternar entre três tipos: o rápido, o largo e este, roxo. A bola sobe mais alto e voa 0,96 s, em vez dos 0,82 do normal. Não se toca em código: o protótipo faz-se a partir do ficheiro. Falham 5 testes, que contam com três tipos; o jogo corre. Há um limite: um jogador dispara no máximo de 0,25 em 0,25 s, e a fotografia tem lugar para 4 bolas de cada um. Uma bola que voe mais de 1 s, um `launch_speed` acima de 490, deixava pôr uma quinta no ar; um teste apanha isso.
5. **Marcas mais frequentes.** Linha 2: `"every_seconds": 3`. Aparece uma marca nova 3 s depois de a anterior ser apanhada. Todos os testes passam.
6. **Mais gotas.** Na linha 6, troca `"drops": 6` por `"drops": 12`. Cada bola normal atira doze gotas. Com duas bolas a cair quase ao mesmo tempo, a segunda atira menos, porque só cabem 16 gotas no ar. Falham 2 testes, que contam com seis gotas.
7. **Um A\* sem diagonais.** Em `pathfinding.py`, linha 12, deixa só os quatro primeiros passos: `STEPS: tuple[tuple[int, int], ...] = ((-1, 0), (1, 0), (0, -1), (0, 1))`. Com o F3, o caminho da IA passa a ser em escada. Falham 39 testes do A\* e da IA, que contam com as diagonais; o jogo corre.
8. **A\* sem heurística (Dijkstra).** Na linha 22, troca a conta por `return 0.0`. O jogo parece igual e todos os testes passam, porque os caminhos custam o mesmo. A diferença está no trabalho: o algoritmo olha para as casas em todas as direções por igual, em vez de ir para o destino. Medido na arena da semente 7, de um lado ao outro, a meio da altura: o A\* tira 36 casas da fila, o Dijkstra 1091, para um caminho com o mesmo custo.

## Perguntas

<a id="p6-mapa"></a>
**★ 1. Onde está o mapa da Pinta, e se eu quiser mudar, como faço?**

<details><summary>Resposta</summary>

A Pinta não tem um ficheiro de mapa: a arena é gerada a partir de uma semente, em `party/minigames/paint/arena.py`, no `generate_arena` (linha 87). Muda-se de duas maneiras. Para mudar o tipo de arena, mudam-se as constantes do topo (linhas 31 a 36): quantos blocos de cada lado, de que tamanho e com que folgas. Para jogar sempre na mesma arena, fixa-se a semente em `matches.py`, linha 50, que hoje sorteia uma em cada partida. A semente 0 dá o chão sem blocos. As marcas e os disparos estão no `shots.json`.

</details>

<a id="p6-semente"></a>
**★ 2. O que é a semente, e porque é que só ela vai pela rede?**

<details><summary>Resposta</summary>

É o número com que começa o gerador de números ao acaso da arena (`random.Random(seed)`, linha 99). O gerador não é acaso a sério: o mesmo número inicial dá sempre a mesma sequência, por isso a mesma semente dá sempre os mesmos blocos. Em rede, o anfitrião sorteia a semente e manda-a quando a partida começa; cada PC gera a arena sozinho. A fotografia de cada tick leva a semente em 4 bytes. Mandar os blocos custava mais 1200 bytes por fotografia, e ela deixava de caber num datagrama UDP (ADR 0046).

</details>

<a id="p6-astar-pergunta"></a>
**★ 3. Como funciona o A\*?**

<details><summary>Resposta</summary>

Está em `party/minigames/paint/pathfinding.py`, no `find_path` (linha 33). Procura o caminho mais barato numa grelha de casas, em que cada casa liga às oito vizinhas. Para cada casa guarda g, o custo mais barato conhecido desde a partida, e escolhe sempre a casa com o menor f = g + h, em que h é uma estimativa do que falta (a distância octil, como se não houvesse blocos). As casas por ver ficam num heap, que dá sempre a menor. Quando sai o destino, refaz-se o caminho para trás pelo `came_from`. Como a estimativa nunca exagera (é admissível), o caminho é o mais barato (P10 p.13).

</details>

<a id="p6-arco"></a>
**★ 4. Como é que a bola voa em arco, se o jogo é 2D?**

<details><summary>Resposta</summary>

A física tem altura: cada corpo tem `z` e `vz`. A bola sai do chão com uma velocidade para cima (`launch_speed`, no `shots.json`), e a gravidade, 980 unidades/s², tira-lha até ela voltar ao chão, ao fim de 2·vz/g segundos. No ar não choca com nada, por isso passa por cima dos blocos. O ecrã desenha a sombra no chão e a bola acima dela, meio píxel por unidade de altura. É balística, que vem na ficha da cadeira e não nos slides (ADR 0036).

</details>

<a id="p6-gotas-pergunta"></a>
**★ 5. Porque é que as gotas estão em arrays e não em objetos?**

<details><summary>Resposta</summary>

É o ECS com data oriented design da P9 (pp.7–8). Cada gota é só uma posição nos arrays, um array por campo, e duas funções, `fly` e `land`, correm sobre todas. Os arrays fazem-se uma vez, por isso nenhum tick cria nem apaga objetos, e as gotas gastam menos memória: 49 bytes cada, contra 97 de um objeto simples e 414 de um `Sprite`. Em Python, não é o mais rápido: um objeto simples por gota foi duas vezes mais rápido, porque cada leitura de um array cria um número novo. Ficou pela matéria e pela memória, e isso está medido no ADR 0040.

</details>

**6. Porque é que a arena é em espelho?**

<details><summary>Resposta</summary>

Para ser justa. Os dois jogadores começam em sítios simétricos (`START`, `arena.py`, linha 27), e com os blocos em espelho cada um tem à frente a mesma arena que o outro. O sorteio só faz a metade esquerda; o `mirrored` (linha 49) faz a direita.

</details>

**7. Uma semente pode dar uma arena em que não se chega a uma parte do chão?**

<details><summary>Resposta</summary>

Não. Os blocos ficam a pelo menos 2 casas, 40 unidades, uns dos outros e das bordas, e um jogador tem 36 de largura, por isso passa sempre entre eles. E ficam a 60 unidades dos sítios de partida e das marcas, para haver lugar para estar lá. A arena é jogável por construção, sem precisar de uma procura para o confirmar (ADR 0046).

</details>

**8. O que é uma heurística admissível? E se não fosse?**

<details><summary>Resposta</summary>

É uma estimativa que nunca diz mais do que o custo real até ao destino. Com uma admissível, o A\* dá sempre o caminho mais barato. Se exagerasse, o A\* podia dar um caminho mais caro, porque desistia cedo de casas que pareciam más e não eram. A octil é a conta exata sem obstáculos, e um bloco só pode tornar o caminho mais caro, por isso nunca exagera. Com h = 0 é o algoritmo de Dijkstra: dá o mesmo custo, mas olha para mais casas. Isto não vem nos slides.

</details>

**9. Porque é que o caminho não corta os cantos dos blocos?**

<details><summary>Resposta</summary>

Porque o jogador é um círculo com quase duas casas de largura. Na grelha, uma diagonal entre duas casas livres pode passar mesmo no canto de um bloco, e o corpo raspava nele e ficava preso. Por isso um passo na diagonal só vale se as duas casas do lado estiverem livres (`pathfinding.py`, linha 64).

</details>

**10. Porque é que a IA nem sempre usa o A\*?**

<details><summary>Resposta</summary>

Porque para pintar não precisa de andar: a bola voa por cima dos blocos. Se a casa a pintar está ao alcance de um disparo, até 400 unidades, a IA fica onde está, roda e dispara. Só anda pelo A\* se a casa estiver longe, ou para ir a uma marca (`ai.py`, linhas 143 a 149). Andar sem razão era tempo perdido (ADR 0047).

</details>

**11. Como decide a IA se vai buscar uma marca?**

<details><summary>Resposta</summary>

Calcula dois caminhos com o A\*: o seu até à marca e o do outro jogador até à marca. Se o seu não custar mais, vai; se o outro chega primeiro, não vale a viagem (`_pickup_path`, `ai.py`, linha 152). Volta a decidir duas vezes por segundo, ou logo que a marca desaparece.

</details>

**12. Onde está o Prototype, e o que se ganha com ele?**

<details><summary>Resposta</summary>

Na classe `Shot`, em `shots.py` (linha 22). Cada tipo de disparo lê-se uma vez do `shots.json` e faz-se um protótipo com as contas já feitas: o tempo de voo e as direções das gotas. Cada bola leva um `clone` do protótipo que o jogador tem na mão, em que só muda o dono. Ganha-se não ler o ficheiro nem refazer as contas em cada disparo, e um tipo novo ser só uma linha de dados (P4 pp.15–17; ADR 0043).

</details>

**13. Onde está o Flyweight na Pinta?**

<details><summary>Resposta</summary>

No chão. São 1200 casas, e cada uma guarda só um byte: 0, 1 ou 2. O que é comum a toda a tinta de um jogador está uma vez só, num `Ink` (`state.py`, linhas 37 a 48), e o byte de cada casa aponta para ele. É como o mapa do slide, em que cada casa aponta para um de três terrenos partilhados (P4 pp.8–11; ADR 0042).

</details>

**14. Como se calcula a percentagem do marcador?**

<details><summary>Resposta</summary>

A simulação guarda quantas casas tem cada jogador e atualiza-as no `_splat` (`simulation.py`, linha 207), casa a casa: quando uma casa passa de um jogador para o outro, tira um a um e soma um ao outro. A percentagem é esse número sobre as casas que se podem pintar, sem as que estão debaixo de blocos. Assim não é preciso contar o chão todo em cada tick.

</details>

**15. E se eu quiser a grelha do chão mais fina?**

<details><summary>Resposta</summary>

Mudava-se o `COLUMNS` e o `ROWS` em `state.py` (linhas 12 e 13). O `CELL_SIZE` acompanha sozinho, porque sai da janela (`arena.py`, linha 23, com a função `cell_size` da linha 12): com 80 × 60 casas, cada uma fica com 10 de lado, e a arena continua com 800 × 600. O `MIN_GAP` conta em casas, por isso 2 casas passavam a ser 20 unidades, menos do que a largura de um jogador (36): tinha de subir para 4. A rede já manda só as casas que mudaram (P8 p.20; `codec.py`, ADR 0048), mas uma vez por segundo vai o chão inteiro, um byte por casa, para emendar o que se perdeu. Com 80 × 60 casas eram 4800 bytes, mais do que os 1472 de um datagrama: era preciso partir essa fotografia completa em vários datagramas.

</details>

**16. O que acontece a uma gota que cairia fora da arena, ou quando já há 16 no ar?**

<details><summary>Resposta</summary>

Não se faz. O `_splash` (`simulation.py`, linha 169) salta as direções em que a gota cairia fora do chão, e para quando o `add` diz que os arrays estão cheios: esse salpico fica com menos gotas. Uma gota nunca se perde a meio do voo.

</details>

**17. Como acaba a partida, e pode haver empate?**

<details><summary>Resposta</summary>

Acaba ao fim de 60 s, contados em ticks (`MATCH_TICKS`, `simulation.py`, linha 35), e ganha quem tem a maior percentagem. Pode haver empate, se as duas percentagens forem iguais (ADR 0037). É diferente do hóquei e da petanca, que acabam quando alguém chega a um número de pontos.

</details>

<a id="p6-component"></a>
**★ 18. O que é o Component, e onde está?**

<details><summary>Resposta</summary>

É dividir uma entidade em partes, uma por domínio, sem prender os domínios uns aos outros (P4 pp.32–33). O jogador da Pinta tem o corpo da física e três componentes, em `party/minigames/paint/player.py`: o `Movement` (linha 30) passa a intenção a velocidade, o `Aim` (linha 61) roda a mira e o `Launcher` (linha 74) carrega e dispara. O `update` do jogador (linha 144) passa a intenção a cada um, por ordem. Os três não se conhecem, e cada um tem os seus testes. Para mudar como o jogador anda, mexe-se só no `Movement` (ADR 0041).

</details>

**19. A Pinta tem Component e ECS. Qual é a diferença?**

<details><summary>Resposta</summary>

No Component, cada componente é um objeto com dados e código, e a entidade continua a ser um objeto: o jogador. No ECS, a entidade é só um número, os componentes são só dados, e o código está nos sistemas (P9 pp.7–8). Nas gotas, cada gota é um índice, cada campo é um array, e dois sistemas, o `fly` e o `land` (`drops.py`, linhas 65 e 88), correm sobre todas. O Component serve uma entidade feita de partes diferentes; o ECS serve muitas coisas iguais.

</details>

**20. O Type Object, o Prototype e o Flyweight parecem o mesmo. Qual é a diferença?**

<details><summary>Resposta</summary>

Os três partilham dados entre muitos objetos, mas para fins diferentes. O Type Object (P4 pp.30–31) põe os tipos em dados, sem classes novas: cada obstáculo do hóquei aponta para o seu tipo, lido do `obstacles.json`. O Prototype (P4 pp.15–17) faz objetos novos copiando um exemplar: cada tipo de disparo da Pinta faz-se uma vez, e cada bola leva uma cópia (`clone`, `shots.py`, linha 38), que é sua e muda o lugar de quem atirou. O Flyweight (P4 pp.8–11) poupa memória com milhares de objetos iguais: cada casa do chão guarda só um byte, o índice da sua tinta, e a tinta (`Ink`, `state.py`, linha 38: o byte e o dono) existe uma só vez. A cor nem está na tinta: vem da paleta do renderer, e é por isso que os códigos do menu a mudam sem tocar no estado.

</details>

**21. Porque é que o arco usa uma fórmula exata, e não o Euler do resto da física?**

<details><summary>Resposta</summary>

A gravidade é uma aceleração constante para baixo, por isso a altura desenha uma parábola. O x e o y andam com o Euler semi-implícito, como o resto da física. Na altura, o Euler perde g·dt²/2 em cada passo: medido, uma bola lançada a 300 para cima e 300 de lado caía um tick antes, 5 unidades antes do sítio previsto. Com a fórmula exata, z + vz·t − g·t²/2 (`_fly`, `physics/world.py`, linha 91), a bola cai no sítio previsto (ADR 0036).

</details>

**22. Porque a distância octil no A\*, e não a de Manhattan?**

<details><summary>Resposta</summary>

A grelha da Pinta tem 8 direções, e a diagonal custa √2. A distância octil anda em diagonal até ficar alinhada e a direito o resto (`octile`, `pathfinding.py`, linha 15). Num chão vazio é o custo exato, e nunca diz mais do que o custo real, que é o que o A\* precisa para dar o caminho mais barato: é uma heurística admissível. A de Manhattan só conta passos a direito: com diagonais, diz mais do que o custo real (2 em vez de √2 para uma diagonal), e o caminho deixava de ser garantidamente o mais barato. Um caminho leva 0,26 ms de mediana (`docs/defesa/p10_ia.md`).

</details>
