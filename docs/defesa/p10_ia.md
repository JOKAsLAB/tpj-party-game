# P10 IA, no nosso código

**Em resumo:** a inteligência artificial nos jogos serve, entre outras coisas, para dar vida aos adversários controlados pelo computador. No nosso jogo, o primeiro é o do hóquei: decide o que fazer com uma máquina de estados e, para defender, imagina para onde o disco vai, correndo a física do jogo para a frente. Para atacar, olha para onde está o taco do jogador e remata para o lado da baliza que ele deixa livre. Este ficheiro explica a matéria da P10 tal como está no código. Cada tópico entra quando o código entra; por agora há o NPC do hóquei (ADR 0019), a arena da Pinta gerada por semente (ADR 0046), a IA da Pinta, que anda com o A* (ADR 0047), o NPC simples da petanca, que calcula a força do lançamento invertendo a física, e a procura da petanca: um agente que experimenta lançamentos numa cópia do jogo e escolhe com o MINIMAX (ADR 0050) ou com o MCTS (ADR 0051). A rede neuronal da petanca diz à procura com que mira e força pôr a bola num ponto (ADR 0052).

Os slides são os da P10, "Artificial Intelligence in Games", de Diogo Gomes (15 páginas).

## NPC: a IA do hóquei, que prevê o disco simulando a física (pp.4–5)

### O conceito

- Um **NPC** (non-playable character) é uma personagem que o jogador não controla. A P10 p.4 diz o que se pede à IA de um NPC: não ser pré-programada, ser menos previsível, ficar mais esperta, imitar os melhores jogadores.
- Num **inimigo**, a IA dá credibilidade aos movimentos e reage a qualquer situação que o jogador crie (P10 p.5).
- Para reagir bem, um NPC precisa muitas vezes de **prever**: saber onde as coisas vão estar, e não só onde estão.

Um exemplo pequeno, fora do nosso código (testado): prever onde uma bola cruza uma linha, avançando o tempo aos passos.

**Problema:** saber onde uma bola vai cruzar uma linha, mesmo com um ressalto pelo caminho; avança-se a bola aos passos pequenos até ela lá chegar.

```python
def crossing(x: float, y: float, vx: float, vy: float, line_x: float, step: float) -> float:
    while x < line_x:
        x, y = x + vx * step, y + vy * step
        if y < 0:                  # ressalta no chão
            y, vy = -y, -vy
    return y

print(round(crossing(0, 10, 10, -10, 30, 0.1), 1))   # 20.0: desce 10, ressalta em 0 e sobe 20
```

### Onde está no nosso código

- `party/minigames/hockey/ai.py`: a `HockeyAI` decide com uma FSM (`p05_fsm.md`) e defende onde o disco vai passar, o que o `LookAhead` calcula correndo a física do jogo, com a mesma pista, o mesmo disco e o mesmo passo. Explicação linha a linha em [`codigo/party/minigames/hockey/ai.md`](codigo/party/minigames/hockey/ai.md).

**Problema:** a IA tem de defender onde o disco vai passar, com todos os ressaltos da pista; corre a física do jogo num mundo à parte, passo a passo, até o disco cruzar a linha de guarda.

```python
    def crossing_y(self, puck: PuckState, line_x: float, toward: float) -> float | None:
        body = self._puck
        body.x, body.y, body.vx, body.vy = puck.x, puck.y, puck.vx, puck.vy
        for _ in range(LOOK_AHEAD_STEPS):
            self._world.step(STEP)
            if (body.x - line_x) * toward >= 0:
                return body.y
        return None
```

- É o exemplo de cima, com a física verdadeira: o disco sozinho na pista, avançado passo a passo até cruzar a linha de guarda. Os ressaltos nas paredes, nas barras e no L, a restituição e o atrito entram todos, sem contas à parte.
- Corre uma vez por remate: entre dois choques, o caminho do disco não muda.
- A atacar, a IA também reage ao jogador (issue #12): o `_post` escolhe, das duas alturas junto aos postes, a que tem a linha de tiro mais longe do taco do jogador, e mantém-na durante o ataque. Para chegar atrás do disco sem lhe tocar, o taco dá-lhe a volta (`_round_the_puck`), pelo lado onde cabe junto às paredes, em vez de o atravessar e o meter na própria baliza. Remata a partir do ponto de toque (`_strike`), para o disco sair mesmo na direção do poste. Com o disco a deslizar, faz as contas para onde ele vai estar daqui a 0,1 s (`_lead`), uma previsão curta e em linha reta.
- A IA também prevê se um remate bate num obstáculo logo à frente do disco (issue #58): usa a deteção contínua da física (`time_of_impact`, P6 pp.17–18) e, se os dois postes estiverem tapados, não remata. Um remate que já passou o taco já não se persegue por trás: o taco passa-lhe à frente pelo lado.

### Porquê assim, e o que ficou de fora

- **Correr a física, e não contas de reflexão** (ADR 0019): as contas só viam as paredes retas; a física vê tudo o que a partida vê.
- **Da P10 p.4**, a IA reage a qualquer situação e já não é a guarda pré-programada da versão anterior. Ser menos previsível (tempo de reação, erro na previsão) e aprender com os jogadores não estão no plano do hóquei.
- **A IA só lê o estado do jogo** (ADR 0008): sabe o mesmo que o jogador vê no ecrã, mas lê números exatos e prevê na perfeição. Nisso é mais forte do que uma pessoa.
- **Rematar ao meio da baliza não reagia a nada** (P10 p.5: reagir à situação que o jogador cria). O jogador parado no seu sítio, no meio da baliza, nunca sofria golo. Agora a IA olha para o taco dele e remata para o lado livre. Os níveis de dificuldade não entram no hóquei: são da petanca, com o MINIMAX e o MCTS, para não repetir o tópico.

### Números

- Na primeira versão da FSM (ADR 0019), com o taco retangular e o ataque anterior à issue #12, contra um jogador ao acaso, 8 partidas de 3 minutos: o disco bateu na parede atrás do jogador 193 vezes (22 com a guarda pré-programada) e atrás da IA 8 (9).
- A previsão custa 3,7 a 4,8 ms, uma vez por remate. A primeira versão repetia-a em todos os ticks quando o disco não chegava à linha; as 8 partidas levavam 183 s em vez de 24 s.
- Autogolos, em 2400 jogadas de 3 s contra um jogador ao acaso, medidos com `tools/measure_own_goals.py`: com o disco parado entre a linha de guarda e a baliza, 374 antes da issue #12 e 0 depois; com o disco a deslizar para a baliza, 409 e 3. Do ponto de serviço, contra um jogador parado: 0 golos em 2 antes, 2 em 2 depois. Em 200 000 ticks de partidas, a IA marca os mesmos 156 golos, com 0 autogolos (1 antes). Estas sementes (0 a 19) foram as da afinação; nas 20 a 39, que a afinação não viu, os autogolos com o disco a deslizar passam de 415 para 7, e nas partidas fica 1 autogolo em cada versão. Os pormenores estão no `ai.md`.
- Na issue #58, a ferramenta ganhou cinco cenários. Com um remate que já passou o taco, os autogolos passaram de 157 para 14 em 2400 jogadas. Com o disco rápido na vertical (42), a fugir de trás do taco (96) ou a sair da faixa mais funda do que o taco alcança (132), quase não mudaram: a issue pedia só para os medir, e ficam para uma issue nova. Nas partidas, 159 golos da IA, sem autogolos. A atacar, a IA passou de ~4,8 para ~6,8 µs por tick, por causa da verificação da linha de tiro.

### O que dizer na defesa

- "A IA do hóquei é um NPC adversário (P10 pp.4–5): reage à situação que o jogador cria, com uma FSM, e para defender prevê onde o disco vai cruzar a sua linha correndo a física do próprio jogo para a frente."
- "A previsão corre uma vez por remate e custa 3,7 a 4,8 ms. Em 200 000 ticks contra um jogador ao acaso, a IA marca 156 golos e o jogador nenhum."
- "A atacar, a IA lê onde está o taco do jogador e remata para o lado livre da baliza. Antes rematava ao meio, e um jogador parado nunca sofria golo."

### Perguntas que o júri pode fazer

1. **Como é que a IA sabe onde defender?** Corre a física do jogo num mundo à parte, com o disco sozinho, até ele cruzar a linha de guarda.
2. **Porque não calcular com geometria?** Porque a geometria só via as paredes. A física vê as barras rodadas, o L, a restituição e o atrito, como na partida.
3. **A IA é justa?** Lê o mesmo estado que o jogador vê, mas lê-o com exatidão e prevê na perfeição. Para a tornar mais humana, dava-se-lhe tempo de reação e erro na previsão. Não o fizemos: no hóquei não há níveis de dificuldade (pergunta 6).
4. **Isto é IA a sério?** É IA de jogo, no sentido da P10 p.5: um adversário credível que reage ao jogador. Não aprende; a petanca terá procura (MINIMAX, MCTS) e uma rede neuronal.
5. **A IA marca autogolos?** Marcava: para se pôr atrás do disco, ia em linha reta através dele. Agora dá-lhe a volta, pelo lado onde o taco cabe. Em 2400 jogadas com o disco parado atrás dela, passou de 374 autogolos para 0. Com o disco já a deslizar para a baliza sobram 3 em 2400, e 7 noutras 2400 jogadas, com sementes que a afinação não viu. Na maior parte, o disco começa já a deslizar e quase a tocar no taco. Com o disco rápido junto à baliza ainda há muitos (42 a 132 em 2400 jogadas, conforme o caso); a ferramenta mede-os desde a issue #58, e são o próximo trabalho. Com um remate que já passou o taco, passaram de 157 para 14.
6. **Porque não há níveis de dificuldade no hóquei?** Porque a dificuldade, como matéria, está na petanca (MCTS no nível fácil, MINIMAX no médio e no difícil). Repeti-la no hóquei era mais código sem matéria nova.

## NPC simples: a IA da petanca, que inverte a física (pp.4–5)

### O conceito

- É o mesmo NPC da secção de cima: percebe (o estado), decide e age (os comandos do teclado). A diferença está no que decide. O do hóquei reage a um disco em movimento; o da petanca joga por turnos e tem tempo para calcular o lançamento inteiro antes de começar.
- É a base da petanca, antes da procura: ainda não escolhe entre jogadas, faz sempre a mesma (pôr a bola à frente do bolim).

### Onde está no nosso código

`party/minigames/petanque/ai.py`, explicado em [`codigo/party/minigames/petanque/ai.md`](codigo/party/minigames/petanque/ai.md).

**Problema:** a IA tem de saber com que carga lançar para a bola parar a uma distância dada; resolve a equação da travagem em ordem ao alcance e passa o alcance a carga.

```python
    reach = (math.sqrt(1.0 + 4.0 * a * max(distance, 0.0)) - 1.0) / (2.0 * a)
    charge = (reach - MIN_RANGE) / (MAX_RANGE - MIN_RANGE)
```

- **Decidir é inverter a física:** a bola para a d = r + a·r² (alcance mais o que rola, P6 p.2). A IA resolve em r com a fórmula resolvente e passa o alcance a carga.
- **Erra de propósito:** soma a cada lançamento um erro pequeno de uma lista que roda (`MISTAKES`). É o "tempo de reação e erro" que a pergunta 3 de cima diz que faltava ao hóquei, aqui num NPC por turnos. Não é ao acaso, para os testes e as medições se repetirem.
- **Dá tempo ao jogador:** espera meio segundo quando chega a sua vez, para se perceber que a vez mudou.

### Porquê assim, e o que ficou de fora

- **Uma fórmula, e não uma procura:** para um só lançamento, a física tem solução exata. A procura (secção seguinte) entra quando a IA escolhe entre jogadas, por exemplo entre apontar e tirar uma bola do adversário. O NPC simples ficou como adversário de referência nas medições.
- **A rede neuronal (P10 p.14)** vai aprender a mesma relação entre carga e distância a partir de lançamentos simulados. Esta fórmula serve de referência para a medir.

### Números

Medido a 30 nov (`tests/test_petanque_ai.py`). A 1.ª bola para a 27,5 do bolim, com 28 planeado, e não lhe toca. Dois jogos IA contra IA acabam aos 105 s de jogo, 5–2, e correm iguais nas duas vezes.

### O que dizer na defesa

- "A IA da petanca é um NPC por turnos: quando é a sua vez, calcula a carga pela inversa da travagem, v²/2f, e erra um pouco de cada vez, de uma lista fixa."

### Perguntas que o júri pode fazer

1. **Porque é que o NPC simples não usa o MINIMAX?** Com uma só jogada possível não há nada a escolher. Os níveis do menu usam a procura (secção seguinte); o NPC simples serve de referência.
2. **Os erros são ao acaso?** Não: vêm de uma lista que roda, para o mesmo jogo correr igual nos testes.

## PCG: a arena da Pinta gerada por semente

### O conceito

- **Geração procedural** (PCG, *procedural content generation*) é fazer o conteúdo do jogo com um programa, em vez de o desenhar à mão: níveis, mapas, árvores, armas. A P10 trata-a na p.6, em «AI in Game Level Design»; o `design.md` põe-na aí, junto da IA, porque é o computador a decidir.
- O programa usa números ao calhas. Mas os números «ao calhas» de um computador são uma sequência fixa, que começa num número chamado **semente**. A mesma semente dá sempre a mesma sequência, e por isso o mesmo conteúdo.
- Uma imagem do dia a dia: um baralho baralhado sempre da mesma maneira a partir de um código. Quem souber o código sabe a ordem das cartas sem as ver.
- **O que não vem do slide:** a semente é o que deixa um jogo em rede usar PCG. Em vez de mandar o mapa, manda-se a semente, e cada PC gera o mesmo mapa.

Um exemplo pequeno (testado):

**Problema:** gerar um mapa ao calhas que saia igual sempre que se queira; um gerador começado pela semente dá sempre os mesmos números.

```python
import random


def trees(seed: int) -> list[tuple[int, int]]:
    """Three trees on a 10 x 10 map, from a seed."""
    chance = random.Random(seed)
    return [(chance.randint(0, 9), chance.randint(0, 9)) for _ in range(3)]


print(trees(42) == trees(42))   # True: the same seed, the same map
print(trees(42) == trees(43))   # False: another seed, another map
```

- `random.Random(seed)` é um gerador só deste mapa, começado pela semente. Dois mapas com a mesma semente são iguais; com outra, diferentes.

### Onde está no nosso código

- **`party/minigames/paint/arena.py`:** o `generate_arena(seed)` põe três blocos retangulares na metade esquerda da arena, cada um com o seu espelho na direita, com regras: 2 casas de folga entre blocos e às bordas, e longe das partidas e das marcas. Explicação em [`codigo/party/minigames/paint/arena.md`](codigo/party/minigames/paint/arena.md).

**Problema:** os dois PCs têm de ter a mesma arena sem a mandar pela rede, e ela tem de ser jogável; da semente saem os blocos, só ficam os que cumprem as regras, e cada um ganha um espelho.

```python
        chance = random.Random(seed)
        for _ in range(MAX_TRIES):
            if len(left) == BLOCKS_PER_SIDE:
                break
            width = chance.randint(MIN_BLOCK_CELLS, MAX_BLOCK_CELLS)
            ...
            block = Block(column, row, width, height)
            if _clear(block) and all(block.apart_from(kept) for kept in left):
                left.append(block)
    blocks = tuple(left) + tuple(block.mirrored() for block in left)
```

- O gerador tira o tamanho e o sítio de cada bloco; os que não cumprem as regras deitam-se fora. No fim, cada bloco ganha o seu espelho.
- **A simulação** põe os blocos no mundo da física como corpos parados: os jogadores param contra eles, e as bolas voam por cima. Uma casa debaixo de um bloco não se pinta, e a percentagem conta só as livres ([`simulation.md`](codigo/party/minigames/paint/simulation.md)).
- **O estado leva só a semente**, 4 bytes ([`state.md`](codigo/party/minigames/paint/state.md)). O desenho e a IA geram a arena a partir dela, e guardam-na até a semente mudar.
- **A partida contra a IA** sorteia uma semente nova em cada partida; a semente 0 é o chão sem blocos, dos testes.

### Porquê assim, e o que ficou de fora

- **A semente, e não os blocos:** a #32 (a Pinta em rede) vai mandar a semente uma vez, no começo da partida, e os dois PCs geram a mesma arena. Os blocos como casas bloqueadas eram mais 1200 bytes por estado, e o estado deixava de caber num datagrama (P8 p.7).
- **Em espelho:** para a arena ser igual para os dois lugares. Uma arena ao calhas sem espelho podia dar vantagem a um deles.
- **Folgas em vez de procurar caminhos:** com 2 casas entre blocos, nenhum bloco fecha um canto, por construção. Ficou de lado gerar à vontade e depois confirmar com uma procura e tentar outra vez: era mais lento e menos previsível. Um teste confirma, com um flood fill, que o chão está ligado em 200 sementes.
- **Ficou de fora** gerar formas que não sejam retângulos: os retângulos alinhados à grelha batem certo com as casas do chão.

### Números

- Gerar uma arena: cerca de 50 µs, uma vez por partida.
- O tick da Pinta, IA contra IA, medido a 2026-12-01 lado a lado (o mais rápido de 5, três corridas): 116–123 µs sem blocos e 167–176 µs com os blocos da semente 5. Cerca de 1% do frame.
- O aumento vem da broad phase da física, que volta a pôr os 6 blocos na sua grelha duas vezes em cada passo, embora nunca se mexam. Guardá-los de um passo para o outro poupava esse tempo; não se fez, porque é uma mudança da física e o custo é 1% do frame (ADR 0046).

### O que dizer na defesa

- "A arena da Pinta é geração procedural, da P10: um gerador de números ao calhas, começado por uma semente, põe os blocos com regras (espelho, folgas, partidas livres). A mesma semente dá a mesma arena em qualquer PC."
- "Por isso o estado só leva a semente, 4 bytes, e a rede vai mandá-la uma vez. O desenho e a IA geram a arena a partir dela."

### Perguntas que o júri pode fazer

1. **O que é uma semente?** O número com que começa a sequência de números ao calhas. A mesma semente dá a mesma sequência, e por isso a mesma arena.
2. **Como garantem que a arena é jogável?** Por regras: 2 casas de folga entre blocos e às bordas (o jogador passa sempre), e 60 unidades das partidas e das marcas. Os testes confirmam-no em 200 sementes, com um flood fill a provar que o chão está ligado.
3. **Porque não mandam os blocos pela rede?** Porque 4 bytes de semente chegam: o outro PC gera os mesmos. Os blocos em casas eram mais 1200 bytes.
4. **E se um PC tiver outra versão do código?** Gera outra arena. É uma das razões para o lobby confirmar a versão no `Join` (ADR 0029).

## A\*: a IA da Pinta encontra o caminho à volta dos blocos (p.13)

### O conceito

- **Procurar um caminho** é encontrar uma sequência de passos de um sítio a outro, num mapa com obstáculos. A P10 p.9 dá as peças de um problema de procura: o estado (aqui, uma casa), os operadores (os passos para as vizinhas), o custo do caminho e a solução (o caminho que chega ao destino).
- **A\*** (P10 p.13, «Informed Search») é uma procura informada: escolhe sempre a casa com o menor **f = g + h**, onde **g** é o custo desde a partida e **h** é uma estimativa (a **heurística**) do custo que falta até ao destino. A figura do slide mostra os custos numa grelha, com uma parede no meio, e o caminho vermelho à volta dela.
- Uma imagem do dia a dia: atravessar uma cidade a pé sabendo para que lado fica o destino. Em cada esquina segues pela rua que, somando o que já andaste ao que falta em linha reta, parece melhor; se der num beco, voltas à melhor alternativa.
- **O que não vem do slide:** a heurística tem de ser **admissível**, isto é, nunca dizer mais do que o custo real. Assim, o A\* encontra sempre o caminho mais barato. Com h = 0 é o algoritmo de Dijkstra, que procura para todos os lados por igual.

Um exemplo pequeno (testado), numa grelha de 3 × 8 com uma parede (`#`), a andar só de lado:

**Problema:** encontrar o caminho mais curto à volta de uma parede sem experimentar todos; o A\* tira sempre da fronteira a casa com o menor f = g + h.

```python
import heapq

GRID = ["....#...",
        "....#...",
        "........"]


def a_star(start: tuple[int, int], goal: tuple[int, int]) -> int:
    """Steps of the shortest path on GRID, moving up, down, left or right."""
    def h(cell: tuple[int, int]) -> int:  # Manhattan distance: never more than the real cost
        return abs(cell[0] - goal[0]) + abs(cell[1] - goal[1])
    frontier = [(h(start), 0, start)]  # (f = g + h, g, cell)
    best = {start: 0}
    while frontier:
        _f, g, (row, column) = heapq.heappop(frontier)
        if (row, column) == goal:
            return g
        for r, c in ((row - 1, column), (row + 1, column), (row, column - 1), (row, column + 1)):
            if 0 <= r < len(GRID) and 0 <= c < len(GRID[0]) and GRID[r][c] == "." and g + 1 < best.get((r, c), 99):
                best[(r, c)] = g + 1
                heapq.heappush(frontier, (g + 1 + h((r, c)), g + 1, (r, c)))
    return -1


print(a_star((0, 0), (0, 7)))  # 11: down round the wall, not the 7 of a straight line
```

- O `heapq` guarda a fronteira arrumada pelo f: tirar a casa mais barata é rápido.
- Em linha reta seriam 7 passos, mas a parede obriga a descer até à última linha e voltar a subir: 11.

### Onde está no nosso código

- **`party/minigames/paint/pathfinding.py`:** o `find_path(blocked, start, goal)` faz o A\* na grelha de 40 × 30 casas da Pinta. Usa 8 vizinhas (a diagonal custa √2), a distância octil como heurística (o custo sem blocos, com diagonais) e não corta cantos de blocos. Explicação em [`codigo/party/minigames/paint/pathfinding.md`](codigo/party/minigames/paint/pathfinding.md).

**Problema:** a IA da Pinta tem de chegar a uma casa sem atravessar os blocos, pelo caminho mais curto e depressa; o A\* corre na grelha de casas, com diagonais e a distância octil.

```python
    while frontier:
        _f, cost, cell = heapq.heappop(frontier)
        if cell == goal:
            ...  # walk came_from back from the goal
        ...
            step_cost = cost + (DIAGONAL if diagonal else STRAIGHT)
            if step_cost < best.get(nxt, math.inf):
                best[nxt] = step_cost
                came_from[nxt] = cell
                heapq.heappush(frontier, (step_cost + octile(nxt, goal), step_cost, nxt))
```

- **`party/minigames/paint/ai.py`:** a IA usa o A\* para andar ([`ai.md`](codigo/party/minigames/paint/ai.md)):
  - **as marcas de disparo:** calcula o seu caminho e o do adversário até à marca, e só vai se o seu não custar mais;
  - **as zonas longe:** se a casa a pintar está para lá do alcance, anda pelo caminho até lhe chegar. Para pintar não precisa de caminho: o disparo voa por cima dos blocos.
- **O F3** desenha o caminho de cada IA, na cor do lugar. A IA escreve-o num `AIPaths` que a `app.py` entrega à IA e ao desenho; o caminho não vai no estado.

### Porquê assim, e o que ficou de fora

- **A distância octil** é a heurística certa para 8 vizinhas com a diagonal a √2: é exata num chão sem blocos e nunca exagera. A de Manhattan exagerava com diagonais, e o A\* deixava de dar o caminho mais curto.
- **Ficou de lado engordar os blocos** com o raio do jogador: as folgas da arena têm exatamente 2 casas, e engordar fechava-as. O caminho não corta cantos, e a IA dá uma casa por passada a menos de uma casa do centro; a física afasta o jogador dos blocos.
- **Ficou de lado calcular em cada tick:** a IA só recalcula quando volta a escolher, duas vezes por segundo.

### Números

Medido a 2026-12-01:
- 1000 caminhos entre casas ao calhas, em 50 arenas: 0,26 ms (mediana), 0,41 ms em média e 3,5 ms no pior.
- Numa partida de 60 s, IA contra IA: 48 caminhos. O tick médio subiu 4 a 6 µs.
- Contra um jogador parado, a IA acaba com 37% do chão (35% numa arena com blocos), contra 25% da IA anterior, porque vai buscar as marcas.

### O que dizer na defesa

- "A IA da Pinta usa o A\* da P10 p.13 para andar: na grelha de casas, tira sempre da fronteira a casa com menor f = g + h. A heurística é a distância octil, que nunca exagera, por isso o caminho é o mais curto."
- "Vai buscar uma marca só se o seu caminho custar menos do que o do adversário, e anda até uma zona longe pelo caminho. Para pintar não precisa: o disparo voa por cima dos blocos. O caminho vê-se no F3."

### Perguntas que o júri pode fazer

1. **O que são o g, o h e o f?** g é o custo desde a partida até à casa; h é a estimativa do que falta até ao destino; f = g + h. O A\* vê primeiro a casa com o menor f.
2. **Porque é que o caminho é o mais curto?** Porque a heurística é admissível: nunca diz mais do que o custo real. Os testes comparam o custo com o de uma procura sem heurística (Dijkstra) em 40 grelhas ao calhas, e é sempre igual.
3. **Porque é que a diagonal custa √2?** Porque é a distância verdadeira entre os centros de duas casas em canto. Com custo 1, os caminhos fariam ziguezagues que não são mais curtos.
4. **O A\* corre em cada tick?** Não: só quando a IA volta a escolher, duas vezes por segundo. Um caminho custa em média 0,4 ms.
5. **Como é que o caminho aparece no ecrã, se a IA não está no estado?** A IA escreve-o num objeto à parte, o `AIPaths`, que a `app.py` dá pelo construtor à IA e ao desenho. O desenho só o lê com o F3 ligado.

## Agente que resolve problemas, árvore de jogo e MINIMAX: a petanca nos níveis médio e difícil (pp.9–11)

### O conceito

- **Um agente que resolve problemas** (P10 p.9) descreve-se em quatro peças: o **estado** (como está o mundo), os **operadores** (o que pode fazer), a **função sucessora** (em que estado fica depois de cada operador) e o **custo** (quanto lhe custa). Procurar é experimentar operadores a partir do estado e ver onde se chega.
- **Num jogo a dois** (P10 p.11), o outro também joga, e joga contra nós. A **árvore de jogo** tem, em cada nível, as jogadas de quem joga. O **MINIMAX** sobe a árvore das folhas para a raiz: num nó nosso fica com o maior valor (MAX), num nó do adversário com o menor (MIN), porque ele escolhe o que é pior para nós.
- **A função de avaliação** (P10 p.10, «board evaluation») dá um valor a uma folha sem jogar até ao fim. É uma estimativa: quanto melhor, mais forte a IA.
- **O horizonte:** a árvore para numa profundidade. Uma avaliação que ignora o que vem depois da última jogada vista engana a procura. Isto não está nos slides.

Um exemplo pequeno, fora do nosso código (testado): duas jogadas para nós (MAX), e para cada uma duas respostas do adversário (MIN).

**Problema:** escolher uma jogada sabendo que o adversário responde com a pior para nós; o MINIMAX sobe a árvore com o máximo nos nós nossos e o mínimo nos dele.

```python
def minimax(node, maximising: bool) -> int:
    if isinstance(node, int):              # uma folha: já tem valor
        return node
    values = [minimax(child, not maximising) for child in node]
    return max(values) if maximising else min(values)

tree = [[3, 12], [8, 2]]                   # a nossa jogada A dá 3 ou 12; a B dá 8 ou 2
print(minimax(tree, True))                 # 3: em A ele responde 3, em B responde 2; A é melhor
```

- A jogada A tem a folha mais alta (12), mas o adversário nunca a deixa: responde 3. O MINIMAX escolhe a jogada cuja pior resposta é a menos má.

### Onde está no nosso código

`party/minigames/petanque/search.py`, explicado em [`codigo/party/minigames/petanque/search.md`](codigo/party/minigames/petanque/search.md), com a mesa da `simulation.py` e o planeador da `ai.py`.

| Peça (P10 p.9) | Na petanca |
|---|---|
| Estado | a `Table`: bolim, bolas, quem lança e a mira, bolas que faltam, quem começou a ronda |
| Operadores | `throws`: 9 lançamentos para parar à volta do bolim e 1 tiro à bola do adversário mais perto |
| Sucessor | `LookAhead.throw`: o lançamento numa `PetanqueSimulation` só da IA, com a física, as pedras e as regras verdadeiras |
| Custo | os lançamentos simulados: 10 por jogada no médio, 81 em média no difícil |

**Problema:** a IA da petanca tem de escolher o lançamento a contar com a resposta do adversário; o MINIMAX experimenta cada lançamento numa cópia do jogo e sobe os valores, o máximo na vez dela e o mínimo na do adversário.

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

- É o exemplo de cima, com lançamentos no lugar dos números. O médio olha 1 lançamento à frente; o difícil 2: o seu e o seguinte, que é do adversário se a IA ficou com o ponto, e outra vez dela se não ficou.
- **O `look.inverse`** diz com que mira e força se chega a cada ponto. Nos níveis do menu é a rede neuronal ([Redes neuronais](#redes-neuronais-a-mira-e-a-força-da-petanca-p14)); sem ela, a fórmula do NPC simples.
- **A vez vem das regras:** na petanca lança quem não tem o ponto (ADR 0045). O nó é MAX ou MIN conforme quem lança nessa mesa, e pode haver dois MAX seguidos.
- **A avaliação é a «última palavra»** (`last_word`): o resultado da ronda se todas as bolas que faltam forem bem lançadas. O ponto troca de lado a cada bola, e fica com quem tem a última. Desempata pela bola mais perto do bolim.
- **A procura é um gerador** ([bases: Geradores](bases.md#geradores-yield-e-yield-from)): pausa a cada 60 ticks simulados, e a IA dá-lhe um passo por tick do jogo. O jogo não para enquanto ela pensa.

### Porquê assim, e o que ficou de fora

- **Simular, e não calcular:** os choques, o bolim que foge e as pedras não têm fórmula simples. O sucessor é o próprio jogo.
- **A avaliação da issue não chegava** (ADR 0050). Com «os pontos que a ronda daria se acabasse agora», a profundidade 2 perdeu 0–10 à 1: a sua árvore acaba na resposta do adversário, e essa resposta parece sempre um desastre. Preferia anular a ronda ou gastar bolas para lançar outra vez. É o efeito de horizonte. A «última palavra» vê para lá da folha sem custar mais simulações.
- **Sem anular a ronda:** com a nova avaliação, quem não começou achava que recomeçar valia tanto como jogar, e anulava a ronda sem fim (18 rondas em 19). A procura salta os lançamentos que atiram o bolim para fora.
- **Sem alpha-beta:** não está nos slides. Dava o mesmo lançamento com menos nós.
- **Operadores fixos e poucos:** 10 por mesa. O difícil corre o quadrado, até 110 lançamentos por jogada.

### Números

Medido a 2026-12-01 com `python -m tools.measure_petanque_ai`, 10 partidas por confronto, com os lados trocados (`tools/measure_petanque_ai.py`):

- As profundidades 1 e 2 ganham 10–0 ao NPC simples, e a 2 ganha 10–0 à 1. Com a rede neuronal, que os níveis usam desde a #37, a 2 ganha 8–2 à 1 ([Redes neuronais](#redes-neuronais-a-mira-e-a-força-da-petanca-p14)).
- A profundidade 1 simula 10 lançamentos por jogada e pensa 0,21 s. A 2 simula 79 em média (110 no máximo) e pensa 1,73 s (2,57 s no máximo).
- Um lançamento simulado custa 3,4 ms. O tick do jogo, com a IA a pensar, fica nos 5,4 ms no percentil 99.
- Com os níveis de hoje (ADR 0066), medido outra vez a 2026-12-20: a tabela está na secção seguinte. A profundidade 2 continua a ganhar 8–2 à 1.

### O que dizer na defesa

- "A IA da petanca é um agente da P10 p.9: o estado é a mesa, os operadores são dez lançamentos, o sucessor é a física do jogo e o custo são os lançamentos simulados."
- "O difícil faz MINIMAX com profundidade 2: para cada lançamento seu, simula também o seguinte, e escolhe o que deixa a melhor mesa no pior caso. A vez vem das regras: o seguinte é do adversário se ficámos com o ponto, e nosso se não ficámos, por isso os nós MAX e MIN não alternam sempre."
- "A avaliação dos pontos de agora deu efeito de horizonte, e a profundidade 2 perdia 0–10 à 1. Com a última palavra ganhava 10–0."

### Perguntas que o júri pode fazer

1. **O que é o estado, aqui?** A mesa parada: bolim, bolas, quem lança e com que mira, bolas que faltam e quem começou a ronda.
2. **Porque é que o sucessor é uma simulação?** Porque é a única forma exata de saber onde a bola para depois de bater noutras e nas pedras.
3. **O que é o efeito de horizonte?** A procura para numa profundidade, e a avaliação não vê o que vem depois. Aqui, a profundidade 2 acabava sempre na resposta do adversário.
4. **Como é que a IA não congela o jogo?** A procura é um gerador: 60 ticks simulados por tick do jogo, cerca de 3,5 a 7 ms.
5. **Porque não alpha-beta?** Não está nos slides. Era a melhoria seguinte: o mesmo lançamento, com menos lançamentos simulados.
6. **Porque é que o difícil ganha ao médio, e só 8–2?** Os dois usam a mesma avaliação, a última palavra, que supõe que o lançamento seguinte sai bem sem o simular. O difícil simula-o na física, com as pedras e os tiros, e só escolhe diferente do médio nas mesas em que isso muda a conta. Custa cerca de 8 vezes mais: 81 lançamentos e 1,76 s por jogada, contra 10 e 0,21 s. O jogo não tem acaso: as 10 partidas são os 5 sítios do bolim com os lugares trocados, e repeti-las dá o mesmo. Por isso o 8–2 quer dizer «8 destas 10 partidas», e não uma taxa geral. Mesmo quando abre a partida, o lado pior, o difícil ganha 3–2.

## MCTS e Monte Carlo: a petanca no nível fácil, comparada com o MINIMAX (p.12, p.15)

### O conceito

- **Monte Carlo** (P10 p.15) é estimar um valor pela média de muitas tentativas ao acaso. Para saber quanto vale uma posição, joga-se até ao fim ao calhas muitas vezes e conta-se quantas se ganham.
- **O MCTS** (P10 p.12) junta isto a uma árvore. A p.12 define a procura numa árvore de estados e transições; as quatro fases, repetidas muitas vezes, são as do método e não vêm nos slides:
  1. **Seleção:** desce a árvore pelos ramos que prometem.
  2. **Expansão:** junta um nó novo.
  3. **Simulação (rollout):** joga dali até ao fim, ao calhas.
  4. **Retropropagação:** soma o resultado a cada nó do caminho.
- **Ao contrário do MINIMAX, não precisa de uma função de avaliação:** o fim do jogo diz quem ganhou. Em troca, as estimativas são ruidosas, e só ficam boas com muitas tentativas e rollouts parecidos com o jogo a sério.
- **A seleção** usa normalmente o UCB1, que não está nos slides: a média dos prémios mais um bónus `C·√(ln N / n)`, maior para um ramo pouco experimentado.

Um exemplo pequeno, fora do nosso código (testado): estimar a probabilidade de tirar mais de 4 num dado, por Monte Carlo.

**Problema:** saber uma probabilidade sem fazer a conta; tenta-se muitas vezes ao acaso e conta-se a fração que dá certo.

```python
import random

chance = random.Random(1)
wins = sum(chance.randint(1, 6) > 4 for _ in range(10_000))
print(wins / 10_000)                       # 0.3342: perto de 2/6 = 0.333, sem fazer a conta
```

### Onde está no nosso código

`party/minigames/petanque/mcts.py`, explicado em [`codigo/party/minigames/petanque/mcts.md`](codigo/party/minigames/petanque/mcts.md).

**Problema:** dar um valor a um nó sem função de avaliação; joga-se a ronda até ao fim, com lançamentos ao acaso, e o resultado soma-se a cada nó do caminho.

```python
        end = leaf.table
        while end.thrower is not None:
            end = yield from look.throw(end, random_throw(end, chance, look.inverse))
        value = reward(end, seat)
        for visited in path:
            visited.visits += 1
            visited.total += value
```

- **O rollout** parte da folha (`leaf`), o nó a que a seleção e a expansão chegaram, e joga a ronda até acabarem as bolas, com lançamentos a pontos ao acaso perto do bolim, cada um pela física verdadeira. **A retropropagação** soma 1, 0 ou 0,5 (ronda ganha, perdida ou sem pontos) a cada nó do caminho.
- **Os mesmos operadores, o mesmo sucessor e a mesma mesa do MINIMAX** (secção anterior): a comparação mede o método, e não a lista de lançamentos.
- 60 iterações por jogada, com semente fixa; escolhe o lançamento da raiz mais experimentado.

### Porquê assim, e o que ficou de fora

- **O MCTS dos slides** (ADR 0051, escolha do António): rollouts ao calhas até ao fim. Uma variante com rollouts de um lançamento e depois a avaliação do MINIMAX ficava ao nível da profundidade 2, mas sai dos slides.
- **Lançamentos ao acaso perto do bolim**, e não ao acaso a sério: uma mira e uma força quaisquer quase nunca chegam perto do bolim, e o rollout não diria nada.
- **Prémio por vitória, e C = 0,7:** com o prémio pela fração de pontos e o C habitual (√2), a exploração abafava as diferenças, e 60 iterações espalhavam-se quase por igual pelos 10 lançamentos.

### Números

Medido a 2026-12-20 com `python -m tools.measure_petanque_ai`, com a rede neuronal, que os três níveis usam desde a #37: 10 partidas por confronto, nos cinco sítios do bolim e com os lados trocados (`tools/measure_petanque_ai.py`). Cada linha contra cada coluna:

| | NPC simples | Fácil (MCTS) | Médio (MINIMAX 1) |
|---|---|---|---|
| Fácil (MCTS) | 10–0 | | |
| Médio (MINIMAX 1) | 10–0 | 10–0 | |
| Difícil (MINIMAX 2) | 10–0 | 10–0 | 8–2 |

- Por isso o menu vai do MCTS à profundidade 2 (ADR 0066). Os 8–2 dividem-se em 5–0 quando o médio abre a partida (lança primeiro na 1.ª ronda) e 3–2 quando a abre o difícil; a ferramenta imprime a divisão.
- A 2026-12-01, com a fórmula em vez da rede, o MCTS perdia 0–10 à profundidade 1 e 1–9 à 2 (ADR 0051).
- O fácil simula 153 lançamentos por jogada (até 307) e pensa 3,3 s (até 6,5 s); o médio, 10 e 0,21 s; o difícil, 81 (até 110) e 1,8 s (até 2,5 s). O mais fraco é o que pensa mais.
- **Porque perde:** os rollouts ao calhas estimam cada mesa para jogadores que falham muito. As IAs quase não falham, e o MINIMAX avalia como se ninguém falhasse (a última palavra). Entre jogadores assim, ganha quem tem a última bola, e o MCTS não o vê.

### O que dizer na defesa

- "O fácil é MCTS, a procura em árvore da P10 p.12: 60 iterações das quatro fases do método, que os slides não detalham, com rollouts de Monte Carlo (p.15) até acabarem as bolas. Usa os mesmos operadores e a mesma física do MINIMAX, por isso comparamos só o método."
- "Medimos: ganha 10–0 ao NPC simples, mas perde 0–10 aos dois MINIMAX, e por isso é o fácil. Os rollouts ao calhas simulam jogadores que falham; o MINIMAX, com uma avaliação feita para o nosso jogo, sabe que ganha quem tem a última bola."

### Perguntas que o júri pode fazer

1. **Quais são as quatro fases do MCTS?** Seleção pelo UCB1, expansão de um lançamento novo, rollout ao calhas até ao fim da ronda e retropropagação do resultado.
2. **Onde está o Monte Carlo?** Nos rollouts: cada nó vale a média dos resultados de rondas jogadas ao acaso a partir dele.
3. **Porque é que o MCTS é o fácil?** Porque perde aos dois MINIMAX, e os níveis do menu seguem a força medida (ADR 0066). O nome de um nível é uma promessa ao jogador, e cumpre-se pelo resultado, não pelo método mais sofisticado; é um critério nosso, porque os slides não falam de níveis de dificuldade. A qualidade do MCTS depende dos rollouts. Rollouts ao calhas são jogadores maus, e o MINIMAX tem uma avaliação que conhece o jogo.
4. **Como se tornava o MCTS mais forte?** Com rollouts mais parecidos com o jogo (por exemplo, o lançamento que a profundidade 1 escolhe, em vez de um ao calhas), ou cortando o rollout e avaliando a mesa com a avaliação do MINIMAX. Medimos a segunda: fica ao nível da profundidade 2.
5. **A IA é ao acaso?** Os sorteios vêm de um gerador com semente: a mesma partida repete-se.
6. **Contra uma pessoa, que falha, o MCTS não fica mais forte?** Pode ficar: os rollouts supõem jogadores que falham, e uma pessoa falha mais do que as IAs. Não o medimos, porque não fizemos playtests com pessoas contra cada nível. A ordem do menu assenta nas partidas IA contra IA.

## Redes neuronais: a mira e a força da petanca (p.14)

### O conceito

- **Um neurónio artificial** soma as entradas, cada uma multiplicada por um **peso**, mais um número fixo, o **viés**, e passa a soma por uma **função de ativação**. Aqui é o `tanh`, uma curva em S entre −1 e 1. A ativação é o que deixa a rede aprender curvas; sem ela, a rede inteira seria uma reta.
- **Uma rede** (P10 p.14) põe neurónios em **camadas**: a de entrada, uma ou mais escondidas, e a de saída. Cada camada recebe tudo o que a anterior dá. Chama-se perceptrão multicamada (MLP).
- **Treinar** é ajustar os pesos com exemplos. Para cada exemplo, mede-se o erro entre a saída e o alvo, e cada peso anda um passo pequeno no sentido que baixa o erro: a **descida do gradiente**. A **retropropagação** é a forma de saber esse sentido para todos os pesos de uma vez, levando o erro da saída para trás, camada a camada.

Um exemplo pequeno, fora do nosso código (testado): um neurónio só, sem ativação, aprende y = 2x + 1 pela descida do gradiente.

**Problema:** achar os pesos que fazem a saída bater com os exemplos; cada passo mexe os pesos um pouco no sentido que baixa o erro.

```python
weight, bias, rate = 0.0, 0.0, 0.1
for _ in range(200):
    for x in (0.0, 0.5, 1.0):
        error = (weight * x + bias) - (2 * x + 1)   # a saída menos o alvo
        weight -= rate * error * x                  # a inclinação do erro em relação ao peso
        bias -= rate * error
print(round(weight, 3), round(bias, 3))             # 2.0 1.0
```

### Onde está no nosso código

`party/minigames/petanque/net.py`, explicado em [`codigo/party/minigames/petanque/net.md`](codigo/party/minigames/petanque/net.md); o treino em `tools/train_petanque_net.py` (`tools/train_petanque_net.py`).

**Problema:** passar o ponto onde se quer a bola a uma mira e uma força; cada camada soma as entradas, cada uma vezes o seu peso, mais o viés, e todas menos a última passam a soma pelo tanh.

```python
            sums = [sum(w * x for w, x in zip(row, before)) + bias for row, bias in zip(weights, biases)]
            values.append(sums if index == last else [math.tanh(total) for total in sums])
```

- **A rede:** 2 entradas (o ponto onde se quer a bola), duas camadas escondidas de 12 com `tanh`, e 2 saídas (a mira e a força). 218 pesos e vieses, escritos à mão em Python, sem NumPy.
- **Os exemplos:** 3000 lançamentos ao calhas, simulados na física do jogo; para cada um, onde a bola parou. A rede aprende o caminho inverso: do ponto para o lançamento.
- **O treino:** 600 épocas de SGD com retropropagação, na ferramenta. Os pesos ficam no `net.json`, e o jogo só corre a passagem para a frente.
- **Na IA:** a procura (MINIMAX e MCTS) escolhe onde pôr a bola, e pergunta à rede com que mira e força (`NET_INVERSE`, que toma o lugar da fórmula).

### Porquê assim, e o que ficou de fora

- **À mão, sem NumPy** (a issue pedia): 218 números, uma passagem de 28 µs, e o treino corre uma vez, em 2,5 minutos.
- **A rede contra a fórmula:** para um só lançamento num campo vazio, a física tem solução exata (`charge_for` e `atan2`). A rede aproxima-a com exemplos, e é por isso que se compara com ela. Seria a escolha certa se não houvesse fórmula: com vento, ou com um chão irregular.
- **A forma da rede** saiu de quatro treinos medidos (`net.md`). A primeira errava 10 unidades no percentil 90; a final, 3,3.

### Números

Medido a 2026-12-01 com `python -m tools.train_petanque_net`, em 500 lançamentos que a rede nunca viu: a bola para a 1,61 unidades do ponto pedido em média com a rede (3,26 no percentil 90, 9,2 no máximo), e a 1,17 com a fórmula (2,49; 4,11). Nenhuma bola sai do campo. Uma passagem custa 28,5 µs.

Com a rede nos três níveis (#37), medido com `python -m tools.measure_petanque_ai` no mesmo dia: os três ganham 10–0 ao NPC simples, a profundidade 2 do MINIMAX ganha 8–2 à 1 (10–0 com a fórmula) e o MCTS perde 0–10 à profundidade 2 (1–9). A rede erra um pouco mais, e os lançamentos da procura ficam um pouco menos certos.

### O que dizer na defesa

- "A rede é um perceptrão multicamada da P10 p.14, escrito à mão: 2 entradas, duas camadas de 12 com tanh, 2 saídas. Treinámo-la com retropropagação e descida do gradiente, em 3000 lançamentos simulados."
- "A procura escolhe onde pôr a bola, e a rede diz como lá chegar. Em 500 lançamentos novos, erra 1,6 unidades em média, contra 1,2 da fórmula exata."

### Perguntas que o júri pode fazer

1. **O que é a retropropagação?** É levar o erro da saída para trás, camada a camada, para saber quanto cada peso contribuiu para ele. Cada peso anda então um passo contra essa contribuição.
2. **Porque é que a rede precisa do tanh?** Sem uma função de ativação, várias camadas somadas são uma só soma, uma reta. O tanh dobra-a, e a rede aprende a curva da travagem.
3. **Porque é que a rede é pior do que a fórmula?** Porque a fórmula é a física exata. A rede aprende-a a partir de exemplos, e só a aproxima.
4. **Como sabem que a rede aprendeu e não decorou?** Medimos com 500 lançamentos que ela nunca viu no treino.
