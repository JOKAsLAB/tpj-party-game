# `party/minigames/petanque/mcts.py`

**Em resumo:** é o nível fácil da IA da petanca. Em vez de avaliar cada mesa com uma regra, como o MINIMAX, joga a ronda até ao fim muitas vezes, com lançamentos ao calhas, e vê quantas vezes ganha. Os lançamentos que dão mais vitórias são experimentados mais vezes, e no fim escolhe o que foi experimentado mais vezes. Chama-se MCTS (Monte Carlo Tree Search).

## A ideia, sem código

Imagina que não sabes avaliar uma posição de xadrez. Podes, ainda assim, jogar a partida até ao fim cem vezes, com jogadas ao calhas, e contar quantas ganhaste. Se uma jogada dá mais vitórias, é provavelmente melhor. É o método de Monte Carlo: estimar um valor pela média de muitas tentativas ao acaso (P10 p.15).

O MCTS junta isto a uma árvore. As jogadas que parecem boas recebem mais tentativas, mas as pouco experimentadas também recebem algumas, para não se perder uma boa por azar.

## O código, bloco a bloco

### Constantes

**Problema:** a IA precisa de alguns números fixos (quantas vezes pensa, quanto explora, onde aponta ao acaso) e do valor de cada fim de ronda; este bloco dá-lhes nome, em vez de os espalhar pelo código.

```python
ITERATIONS: int = 60  # rounds of the four phases a plan runs: 3.3 s of thinking on average, measured
# UCB1's constant: how much a child seldom tried is worth trying again. Under the usual √2: with 60
# iterations for 10 throws, a search that explores more tries each throw about the same.
EXPLORATION: float = 0.7
ROLLOUT_SPREAD: float = 60.0  # world units round the jack where a rollout's random throw is aimed
SEED: int = 36  # the planner's own random numbers: the same match plays the same way
WIN: float = 1.0  # the rewards of a round: won, lost, or with no points for either seat
LOSS: float = 0.0
DRAW: float = 0.5
```

- **`ITERATIONS`:** quantas vezes por jogada a IA faz as quatro fases. Cada uma simula 1 a 6 lançamentos; 60 dão 3,3 s a pensar em média (3,26 s, medido a 20 dez; ver Números).
- **`EXPLORATION`:** a constante do UCB1 (em baixo). O valor habitual é √2 ≈ 1,4. Com 60 iterações para 10 lançamentos, explorar muito dava a cada lançamento quase o mesmo número de tentativas, e a árvore não se aprofundava.
- **`ROLLOUT_SPREAD`:** os lançamentos ao calhas apontam a um ponto até 60 unidades do bolim.
- **`SEED`:** os números ao calhas vêm de um gerador com esta semente. O mesmo jogo corre sempre igual, e os testes repetem-se.
- **`WIN`, `LOSS`, `DRAW`:** o prémio de uma ronda: ganha, perdida, ou sem pontos para ninguém.

### `reward`: quanto vale uma ronda acabada

**Problema:** a IA tem de transformar uma ronda acabada num só número, para comparar lançamentos: 1 se ficou com os pontos, 0 se os perdeu, meio se ninguém os ganhou.

```python
    if not table.jack.in_play:
        return DRAW
    holder, _ = score_round(table.jack, table.balls)
    if holder is None:
        return DRAW
    return WIN if holder == seat else LOSS
```

- 1 se a ronda acabou com os pontos do lado da IA, 0 se do outro, meio se ninguém pontuou (o bolim fora, ou duas bolas à mesma distância).
- Só conta quem ganha, e não por quanto. Com o prémio pela fração de pontos (0,5 ± 1/6 por ponto), as diferenças eram pequenas e a exploração abafava-as: perdeu as duas partidas de ensaio contra a profundidade 2 do MINIMAX.

### `random_throw`: um lançamento ao calhas

**Problema:** uma jogada até ao fim da ronda (rollout) precisa de lançamentos ao acaso, mas ao calhas a sério (qualquer mira, qualquer força) quase nunca chega perto do bolim, e a ronda simulada não diria nada sobre a mesa.

```python
    reach = ROLLOUT_SPREAD * math.sqrt(chance.random())  # the square root spreads the points evenly over the disc
    angle = chance.uniform(0.0, math.tau)
    x, y = table.jack.x + reach * math.cos(angle), table.jack.y + reach * math.sin(angle)
    return throw_toward(table.aim, x, y, inverse)
```

- Sorteia um ponto num disco de raio 60 à volta do bolim, e o `throw_toward` ([`search.md`](search.md)) passa-o a mira e carga.
- **Porquê a raiz quadrada:** um disco tem mais área longe do centro. Sortear a distância direto punha metade dos pontos a menos de 30, numa área que é um quarto do disco. Com `√u`, os pontos ficam espalhados por igual.
- **`chance`** é um `random.Random` com semente, e não o `random` do módulo: cada IA tem o seu, e o jogo repete-se.

### `Node`: um nó da árvore

**Problema:** a árvore tem de guardar, para cada mesa, os lançamentos ainda por experimentar, os que já deram um filho e como correram até agora; o `Node` junta isso num só objeto.

```python
    def __init__(self, table: Table, untried: Sequence[Throw]) -> None:
        self.table: Table = table
        self.untried: list[Throw] = list(untried)
        self.children: list[tuple[Throw, Node]] = []
        self.visits: int = 0
        self.total: float = 0.0
```

- Cada nó é uma mesa. Guarda os lançamentos ainda por experimentar (os mesmos operadores do MINIMAX, `throws`), os filhos com o lançamento que leva a cada um, quantas jogadas passaram por ele (`visits`) e a soma dos prémios (`total`), sempre do ponto de vista da IA.
- Os lançamentos a experimentar vêm de fora: o `grow` dá-lhos com o `inverse` da procura (a fórmula ou a rede, [`net.md`](net.md)). Uma mesa com a ronda acabada não tem nenhum: é uma folha.

**Problema:** para escolher qual lançamento experimentar a seguir, a IA tem de dar uma nota a cada um, que premeie os que correm bem sem esquecer os pouco experimentados.

```python
        mean = self.total / self.visits
        return (mean if for_seat else 1.0 - mean) + EXPLORATION * math.sqrt(math.log(parent_visits) / self.visits)
```

- **UCB1** (não está nos slides): a média dos prémios, mais um bónus que cresce para um filho pouco experimentado. É o equilíbrio entre aproveitar o que já parece bom e explorar o resto.
- **Do ponto de vista de quem lança:** num nó onde lança o adversário, ele quer o prémio baixo, por isso conta `1 − média`. É o MIN do MINIMAX, dito em médias.

### `grow`: as quatro fases (P10 p.12)

**Problema:** cada volta tem de chegar a uma mesa com um lançamento ainda por experimentar, sem gastar voltas nos ramos fracos; este bloco desce a árvore pelo filho de melhor nota até uma mesa dessas, ou até uma ronda acabada.

```python
    def node(at: Table) -> Node:
        return Node(at, () if at.thrower is None else throws(at, look.inverse))

    root = node(table)
    for _ in range(iterations):
        leaf, path = root, [root]
        while not leaf.untried and leaf.children:
            parent, for_seat = leaf, leaf.table.thrower == seat
            leaf = max((child for _, child in parent.children), key=lambda child: child.ucb(parent.visits, for_seat))
            path.append(leaf)
```

- **`node`** é uma função dentro do `grow`: faz um nó para uma mesa, com os operadores da procura (`throws`, com o `inverse` dela).

1. **Seleção:** desce a árvore pelo filho com maior UCB1, enquanto o nó já experimentou todos os seus lançamentos. O `leaf` acaba no nó onde a descida parou, e o `path` guarda o caminho.

**Problema:** a árvore tem de crescer: este bloco experimenta, na física verdadeira, um lançamento novo da mesa onde a descida parou e junta a mesa que sai como filho; um lançamento que atire o bolim para fora só entra se não houver outro.

```python
        if leaf.untried:
            throw = leaf.untried.pop(0)
            after = yield from look.throw(leaf.table, throw)
            if voids(after) and (leaf.untried or leaf.children):
                continue
            child = node(after)
            leaf.children.append((throw, child))
            leaf = child
            path.append(leaf)
```

2. **Expansão:** experimenta um lançamento novo do nó, pela física verdadeira (`LookAhead`), e junta o filho. Um lançamento que atira o bolim para fora não entra, como no MINIMAX (ADR 0050), a não ser que seja o único que resta.

**Problema:** uma mesa a meio da ronda ainda não diz quem ganha; este bloco joga a ronda até ao fim com lançamentos ao acaso e soma o resultado a todas as mesas do caminho.

```python
        end = leaf.table
        while end.thrower is not None:
            end = yield from look.throw(end, random_throw(end, chance, look.inverse))
        value = reward(end, seat)
        for visited in path:
            visited.visits += 1
            visited.total += value
```

3. **Simulação (rollout):** joga a ronda até ao fim, com lançamentos ao calhas, pelas regras de quem lança. Cada lançamento é simulado pela física.
4. **Retropropagação:** soma o prémio da ronda a cada nó do caminho, da folha à raiz.

- É um gerador, como o MINIMAX ([bases: Geradores](../../../../bases.md#geradores-yield-e-yield-from)): a IA dá-lhe 60 ticks simulados por tick do jogo.

### `mcts`: a escolha

**Problema:** depois de pensar, a IA tem de escolher um só lançamento; este bloco devolve o da raiz que foi mais experimentado, ou o primeiro dos operadores se a raiz não ficou com nenhum filho.

```python
    if targets is not None:
        targets.clear()
    root = yield from grow(look, table, iterations, chance)
    if not root.children:
        return throws(table, look.inverse)[0]
    throw, picked = max(root.children, key=lambda pair: pair[1].visits)
    if targets is not None:
        targets.show(root, picked, look.inverse)
    return throw
```

- Escolhe o filho da raiz **mais experimentado**, e não o de melhor média. Uma média alta com 2 tentativas pode ser sorte; o UCB1 já mandou mais tentativas para onde valia a pena. Se a raiz não ficou com nenhum filho (por exemplo, se todos os lançamentos experimentados deixaram o bolim fora), devolve o primeiro dos operadores, com o `inverse` da procura.
- **`targets`** (#141) é opcional. Se vier, esvazia-se quando a procura começa (enquanto a IA pensa, o F3 não mostra nada velho) e enche-se com os filhos da raiz quando ela escolhe (`MctsTargets.show`, abaixo). Sem ele, a procura faz o mesmo de antes: os testes e o MINIMAX não o passam.

### `MctsTargets`: o que o modo de debug mostra (#141)

**Problema:** no modo de debug (F3), o jogador quer ver onde o MCTS pensou atirar e quanto experimentou cada sítio. Mas a procura é da IA, não da simulação, por isso não pode ir no estado.

```python
class MctsTargets:
    __slots__ = ("points", "visits", "chosen")

    def __init__(self) -> None:
        self.points: list[tuple[float, float]] = []
        self.visits: list[int] = []
        self.chosen: int = NO_CHOICE
```

- Três listas paralelas: para cada filho da raiz, o ponto onde o lançamento quer parar e as visitas que teve; e `chosen`, a posição do que se jogou. `NO_CHOICE` (−1) quer dizer que ainda não há escolha.
- **A procura escreve e o renderer só lê**, como as `AIPaths` da Pinta (ADR 0047). O `app.py` cria um só objeto e dá-o aos dois: ao `MctsPlanner` do fácil e ao `PetanqueRenderer` ([`renderer.md`](renderer.md)).
- Não vai no estado, porque não é do jogo: o outro PC não precisa dele, e o estado tem um tamanho fixo (ADR 0008).

**Problema:** passar a raiz da árvore a pontos que se desenham.

```python
    def show(self, root: Node, picked: Node, inverse: Inverse) -> None:
        aimed = dict(zip(throws(root.table, inverse), target_points(root.table)))
        self.clear()
        for throw, child in root.children:
            if child is picked:
                self.chosen = len(self.points)
            self.points.append(aimed[throw])
            self.visits.append(child.visits)
```

- **`aimed`** liga cada lançamento ao ponto de onde saiu: o `throws` e o `target_points` dão a mesma ordem ([`search.md`](search.md)), e o `zip` emparelha-os.
- **O escolhido pelo nó, não pelo lançamento:** dois filhos podem ter o mesmo lançamento (dois alvos que dão as mesmas teclas). Comparar com `is` diz qual dos dois se jogou.
- Só se percorrem os filhos da raiz: são 9 ou 10, uma vez por jogada. Não pesa na procura.

### `MctsPlanner`: o MCTS dentro da IA

- É um planeador da `PetanqueAI` ([`ai.md`](ai.md)), como o `MinimaxPlanner`. Herda do `SearchPlanner` ([`search.md`](search.md)) o `LookAhead`, o custo e a mesa a partir do estado.
- Tem o seu gerador de números ao calhas, com a semente fixa, criado uma vez por partida.
- Guarda o `targets` que recebe no construtor e passa-o a cada `mcts` (#141).

## Números

Medido a 2026-12-20 com `python -m tools.measure_petanque_ai`, com a rede neuronal, que os três níveis usam desde a #37: 10 partidas por confronto, com os lados trocados (`tools/measure_petanque_ai.py`). Entre parênteses, com a fórmula, a 2026-12-01, quando dá outro resultado:

| O fácil (MCTS) contra | Resultado |
|---|---|
| NPC simples | 10–0 |
| Médio (MINIMAX, 1 lançamento) | 0–10 |
| Difícil (MINIMAX, 2 lançamentos) | 0–10 (1–9) |

- Perde aos dois MINIMAX, e por isso é o fácil (ADR 0066; até lá, era o difícil).
- Simula 153 lançamentos por jogada em média, 307 no máximo, e pensa 3,26 s (6,52 s no máximo). O difícil simula 81 e pensa 1,76 s.
- Nos ensaios do ADR 0051, nenhuma afinação dos rollouts ao calhas chegou à profundidade 2: o prémio pela fração de pontos, C = √2 e 150 iterações perderam todos.
- Entre IAs que quase não falham, ganha o lugar que lança em segundo: nas duas partidas de ensaio da profundidade 2 contra si mesma, ganhou o lugar 1. O MCTS, com os seus rollouts, nem isso aproveita contra o MINIMAX.

## Porquê assim, e o que ficou de fora

- **O MCTS dos slides, com rollouts até acabarem as bolas** (ADR 0051, escolhido pelo António): é o que a issue pede. Perde aos dois MINIMAX, porque os rollouts ao calhas avaliam as mesas como se os jogadores falhassem muito, e as IAs quase não falham; por isso é o nível fácil (ADR 0066). Uma variante que avalia a mesa ao fim de um lançamento ao calhas ficava ao nível da profundidade 2, mas sai dos slides.
- **Os mesmos operadores e o mesmo sucessor do MINIMAX:** a comparação entre os dois mede o método, e não a lista de lançamentos.
- **Semente fixa:** a IA não é previsível para o jogador (os sorteios mudam de jogada para jogada), mas a mesma partida repete-se, e os testes também.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| MCTS: seleção, expansão, simulação, retropropagação | P10 p.12 | `grow` |
| Monte Carlo: estimar pela média de amostras ao acaso | P10 p.15 | os rollouts e a média em cada nó |
| Agente: estado, operadores, sucessor | P10 p.9 | `Table`, `throws`, `LookAhead` |
| UCB1 | fora dos slides | `Node.ucb` |

## O que dizer na defesa

- "O fácil é MCTS: 60 vezes por jogada, desce a árvore pelo UCB1, experimenta um lançamento novo, joga a ronda até ao fim ao calhas e soma o resultado de volta. Escolhe o lançamento mais experimentado."
- "Usa os mesmos operadores e a mesma física do MINIMAX, por isso a comparação mede o método. Os rollouts ao calhas subestimam jogadores que quase não falham, e por isso perde aos dois MINIMAX e é o nível fácil."

## Perguntas que o docente pode fazer

1. **Quais são as quatro fases?** Seleção pelo UCB1, expansão de um lançamento novo, simulação ao calhas até ao fim da ronda, retropropagação do prémio pelo caminho.
2. **O que é o UCB1?** A média dos prémios mais um bónus `C·√(ln N / n)` que cresce para um filho pouco experimentado. Equilibra aproveitar e explorar. Não está nos slides.
3. **Porque escolhe o mais experimentado e não o de melhor média?** Porque uma média com poucas tentativas pode ser sorte. O número de tentativas já resume onde a procura confia.
4. **Porque é que o MCTS é o fácil?** Porque perde aos dois MINIMAX. Os rollouts ao calhas estimam a mesa para jogadores que falham. O MINIMAX avalia como se todos acertassem, que é o que as IAs fazem. Entre IAs que acertam, ganha quem lança a última bola. Os níveis do menu seguem a força medida (ADR 0066).
5. **A IA é ao calhas?** Os sorteios vêm de um gerador com semente: a mesma partida repete-se, e os testes também.
6. **O que mostra o F3 na petanca, e de onde vem?** Os pontos que o MCTS experimentou na raiz, com as visitas de cada um, e o que jogou. Vêm de um `MctsTargets` que a procura enche e o renderer lê; não vão no estado, porque a procura é da IA e o outro PC não precisa dela.
