# Paragem 7: petanca

**Em resumo:** a petanca é o minijogo com mais matéria de IA. A IA procura o melhor lançamento correndo a física à frente: no fácil com MCTS, no médio e no difícil com MINIMAX. Uma rede neuronal pequena, escrita à mão, passa cada ponto escolhido para a mira e a força. Esta paragem mostra o campo e as pedras, as duas procuras, a rede e o desfazer, e responde à pergunta que o júri vai fazer: porque é que o MCTS é o fácil.

## 1. O campo e as pedras

**Abrir:** `party/minigames/petanque/stones.json` (Ctrl+P, `stones.json`); depois `simulation.py`, linhas 49 a 53.

```json
{
  "stones": [
    {"x": 240, "y": 360, "points": [[-28, -10], [-8, -30], [22, -22], [30, 8], [6, 28], [-22, 20]]},
    {"x": 660, "y": 380, "points": [[-24, -18], [10, -26], [28, -4], [18, 22], [-16, 24]]},
    {"x": 330, "y": 110, "points": [[-30, 0], [-12, -22], [20, -18], [26, 12], [-6, 20]]},
    {"x": 620, "y": 140, "points": [[-20, -24], [16, -20], [26, 10], [-4, 26], [-26, 6]]}
  ]
}
```

```python
STONE_CLEARANCE: float = 4 * BALL_RADIUS  # room a stone leaves round the circle and the jack's spots: two balls
# Where the jack waits, a spot a round, in turn: all of them reachable, at different distances and sides.
JACK_SPOTS: tuple[tuple[float, float], ...] = (
    (400.0, 260.0), (300.0, 200.0), (520.0, 170.0), (400.0, 320.0), (470.0, 230.0),
)
```

**Dizer:** «O mapa da petanca são estes dois sítios. As pedras estão no `stones.json`: cada uma tem o sítio, `x` e `y`, e o contorno, os cantos à volta desse ponto. Para mover uma pedra, muda-se o `x` ou o `y`; para juntar uma, junta-se uma linha. Os sítios onde o bolim espera, um por ronda e à vez, estão no `JACK_SPOTS`, no topo do `simulation.py`. As pedras são polígonos convexos, e a física testa a bola contra elas com o GJK, da P6. O ficheiro verifica-se ao carregar: uma pedra que não é convexa ou que fica perto de mais do círculo ou de um sítio do bolim para o jogo com a explicação, em vez de dar um choque estranho a meio de uma partida. Está em JSON pela mesma razão do hóquei: o campo muda sem mexer no código.»

**Perceber:**

- **As regras** (ADR 0045): o campo tem 800 × 600, o tamanho da janela (`party/core/window.py`), e todos lançam do círculo, em baixo ao meio (`CIRCLE_X` e `CIRCLE_Y`, linhas 27 e 28). Cada jogador tem 3 bolas por ronda (`BALLS_PER_SEAT`, `state.py`, linha 11). Lança quem não tem o ponto, até o ganhar ou ficar sem bolas (`next_thrower`, linha 102): a vez não alterna. Quando acabam as bolas, quem tem a bola mais perto do bolim marca um ponto por cada bola sua mais perto do que a melhor do outro (`score_round`, linha 80). Ganha quem chega a 5 (`POINTS_TO_WIN`, linha 45). Um bolim atirado para fora do campo anula a ronda.
- **A física:** a bola voa em arco, como na Pinta, sempre 0,78 s; quando cai, fica com 35% da velocidade (`LANDING_KEEP`, linha 40) e rola, travada pelo chão (`GROUND_FRICTION`, linha 35). Os choques entre bolas e com o bolim resolvem-se com impulsos, uma fórmula que não vem nos slides; a P6 p.2 dá as leis de Newton, de onde ela sai. O bolim é mais leve do que uma bola, por isso uma bola que lhe bate manda-o para longe.
- No ar, a bola passa por cima das pedras; só bate nelas a rolar. Uma pedra devolve 40% da velocidade (`STONE_RESTITUTION`, `stones.py`, linha 11).
- **GJK** (P6 p.16; ADR 0049): um teste que diz se duas formas convexas se tocam e a que distância estão. Só precisa de uma coisa de cada forma, o ponto mais afastado numa direção. A física usa-o para a bola contra a pedra, e o `_place_stones` (linha 264) usa-o também para medir a folga de cada pedra ao círculo e aos sítios do bolim: 48 unidades, o lugar de duas bolas.
- **Convexa** quer dizer sem cantos para dentro. O `Polygon` (`physics/body.py`, linha 52) recusa um contorno que não o seja (linha 61). O L do hóquei é côncavo e parte-se em duas peças; as pedras não precisam.
- A ronda passa por três fases, `AIMING`, `MOVING` e `ROUND_OVER` (`state.py`, linhas 23 a 30): uma pequena máquina de estados determinista, um DFA (P5 p.8).

<a id="p7-minimax"></a>
## 2. A procura: MINIMAX, no médio e no difícil

**Abrir:** `party/matches.py`, linhas 75 a 77; depois `party/minigames/petanque/search.py` (Ctrl+P, `petanque/search`), linhas 168 a 185.

```python
def minimax(look: LookAhead, table: Table, seat: int, depth: int) -> Generator[None, None, float]:
    """MINIMAX (P10 p.11): the value of `table` for `seat`, looking `depth` throws ahead. A leaf,
    at depth 0 or with the round over, is worth `evaluate`; otherwise the best of the throws for
    `seat` (the MAX nodes) and the worst for the other seat (the MIN nodes). Who throws comes from
    the rules (`next_thrower`, inside the simulation), not by turns: the seat without the point
    throws again. A throw that knocks the jack off the field is left out (`voids`), unless they all
    do. A generator, as `LookAhead.throw`."""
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

**Dizer:** «Os três níveis da petanca estão no `matches.py`, linhas 75 a 77: o fácil é MCTS, o médio e o difícil são MINIMAX. A ordem é a da força medida em partidas IA contra IA (ADR 0066). O MINIMAX está aqui, em `search.py`. Numa mesa, a IA experimenta dez lançamentos: nove à volta do bolim, mais perto, em cima e mais longe, à esquerda, ao meio e à direita; e, se o outro tem uma bola em jogo, um tiro contra a melhor dele. Cada lançamento corre na física verdadeira, numa simulação à parte, e dá a mesa seguinte. A profundidade diz quantos lançamentos olha à frente: o médio vê só os seus, o difícil vê também o lançamento seguinte a cada um, que é do outro se a IA ficou com o ponto. Nas folhas da árvore, uma função de avaliação dá o valor da mesa. Depois sobe-se: nos lançamentos da IA fica o maior valor, MAX; nos do outro, o menor, MIN, porque o outro escolhe o que é pior para ela. Para mudar a força, muda-se a profundidade, `HARD_DEPTH`, linha 28, ou os pontos que experimenta, `DRAW_ALONG` e `DRAW_ACROSS`, linhas 36 e 37. É a procura da P10, pp.9 a 11.»

**Perceber:**

- **Agente que resolve problemas** (P10 p.9): o estado é a `Table`, a mesa parada (`simulation.py`, linha 115); os operadores são os `throws` (`search.py`, linha 65); a função sucessora é o `LookAhead.throw` (linha 153), que joga o lançamento com as regras e a física do jogo; o custo são os lançamentos simulados.
- **A vez não alterna:** lança quem não tem o ponto. Por isso o MINIMAX não troca MAX e MIN a cada nível: vê quem lança em cada mesa (linha 185).
- **A avaliação** (`evaluate`, linha 113; P10 p.10): os pontos que a mesa daria agora não chegam, porque quem não tem o ponto lança a seguir e tira-o. A avaliação é a «última palavra» (`last_word`, linha 92): o resultado da ronda se todas as bolas que faltam forem bem lançadas, com as regras de quem lança. Com a avaliação simples, a profundidade 2 perdia 0–10 à 1 (ADR 0050).
- **Bolim fora:** um lançamento que atira o bolim para fora anula a ronda, e a procura deixa-o de fora (`voids`, linha 131). Senão, uma IA que ia a ganhar anulava a ronda vezes sem fim, e a partida não acabava.
- **O jogo não para enquanto a IA pensa:** a procura é um gerador. Cada `yield` é uma pausa, e a IA dá-lhe um passo por tick, 60 ticks de lançamento simulado, entre 3,5 e 7 ms (`ROLL_TICKS`, linha 26; `THINK_STEPS`, `ai.py`, linha 29). Um gerador é uma função que pode parar a meio e continuar onde ficou ([bases.md, Geradores](../../bases.md#geradores-yield-e-yield-from)).
- **Custo** (medido a 20 dez com `tools/measure_petanque_ai`): o médio simula 10 lançamentos por jogada, 0,21 s; o difícil 81 em média e até 110, 1,76 s em média.
- **A IA joga o que simulou:** os lançamentos são números inteiros de ticks a rodar e a carregar (`throw_toward`, linha 54), como as teclas os fazem.
- Sem alpha-beta: não vem nos slides. Dava o mesmo lançamento simulando menos.

<a id="p7-mcts"></a>
## 3. O fácil: MCTS

**Abrir:** `party/minigames/petanque/mcts.py` (Ctrl+P, `mcts`), linhas 128 a 149.

```python
    for _ in range(iterations):
        leaf, path = root, [root]
        while not leaf.untried and leaf.children:
            parent, for_seat = leaf, leaf.table.thrower == seat
            leaf = max((child for _, child in parent.children), key=lambda child: child.ucb(parent.visits, for_seat))
            path.append(leaf)
        if leaf.untried:
            throw = leaf.untried.pop(0)
            after = yield from look.throw(leaf.table, throw)
            if voids(after) and (leaf.untried or leaf.children):
                continue
            child = node(after)
            leaf.children.append((throw, child))
            leaf = child
            path.append(leaf)
        end = leaf.table
        while end.thrower is not None:
            end = yield from look.throw(end, random_throw(end, chance, look.inverse))
        value = reward(end, seat)
        for visited in path:
            visited.visits += 1
            visited.total += value
```

**Dizer:** «O fácil usa outra procura, o MCTS, da P10 p.12, com os mesmos lançamentos e a mesma física do MINIMAX. Em vez de ver tudo até uma profundidade, repete 60 vezes quatro passos, que não vêm nos slides: a p.12 só define a árvore. Seleção: desce pela árvore pelo ramo com o melhor UCB1, que soma a média dos resultados a um bónus para os ramos pouco experimentados. Expansão: experimenta um lançamento novo. Simulação: joga a ronda até ao fim com lançamentos ao acaso à volta do bolim, que é o Monte Carlo da p.15. Retropropagação: soma o resultado a todos os nós por onde passou. No fim joga o lançamento que experimentou mais vezes. Com o F3, os pontos verdes são esses lançamentos, maiores quanto mais vezes foram experimentados, e o anel marca o escolhido. Para mudar, `ITERATIONS`, linha 24, e `EXPLORATION`, linha 27.»

**Perceber:**

- **O prémio** (linhas 30 a 32): 1 se a ronda é ganha, 0 se é perdida, 0,5 se ninguém marca.
- **UCB1** (`ucb`, linha 71), que não vem nos slides: a média dos prémios mais C·√(ln N / n), em que N são as visitas do pai e n as do filho. O bónus é grande para um filho pouco visitado. Usamos C = 0,7, abaixo do √2 habitual: com 60 iterações para 10 lançamentos, explorar mais punha a experimentar todos quase por igual (ADR 0051).
- **Lançamentos ao acaso** (`random_throw`, linha 47): para um ponto ao acaso num disco de 60 unidades à volta do bolim (`ROLLOUT_SPREAD`, linha 28). Uma mira e uma força ao acaso a sério quase nunca chegavam perto do bolim, e a simulação não dizia nada da mesa.
- **Escolhe o mais visitado** (linha 166), e não o de melhor média: uma média alta pode vir de um ou dois rollouts com sorte.
- **Semente fixa** (`SEED`, linha 29): o acaso do MCTS começa sempre no mesmo número, por isso a mesma partida joga-se da mesma maneira, e um teste pode repeti-la.
- **Custo** (medido a 20 dez com `tools/measure_petanque_ai`): 153 lançamentos simulados por jogada em média, até 307, e 3,26 s a pensar em média, até 6,52 s. É o nível que pensa mais, e o mais fraco.
- **O F3** desenha o `MctsTargets` (linha 79): os pontos que a última procura experimentou a partir da raiz, as visitas de cada um e o escolhido. Como o caminho da Pinta, vai num objeto à parte, e não na fotografia (`app.py`, linha 269; `renderer.py`, linha 123).

<a id="p7-rede"></a>
## 4. A rede neuronal

**Abrir:** `party/minigames/petanque/net.py` (Ctrl+P, `petanque/net`), linhas 78 a 86.

```python
    def _activations(self, inputs: Sequence[float]) -> list[list[float]]:
        """What every layer gives, the inputs first: backpropagation needs them all."""
        values = [list(inputs)]
        last = len(self._weights) - 1
        for index, (weights, biases) in enumerate(zip(self._weights, self._biases)):
            before = values[-1]
            sums = [sum(w * x for w, x in zip(row, before)) + bias for row, bias in zip(weights, biases)]
            values.append(sums if index == last else [math.tanh(total) for total in sums])
        return values
```

**Dizer:** «A procura escolhe pontos onde quer a bola. Falta passar cada ponto para uma mira e uma força. Quem faz isso é esta rede neuronal pequena, escrita à mão, em `net.py`. Recebe dois números, onde a bola deve parar, e dá dois, a mira e a força. Tem duas camadas escondidas de 12 neurónios. Cada neurónio soma as entradas vezes os seus pesos, mais um valor só seu, o viés, e passa a soma pela tangente hiperbólica, que a dobra. Os pesos estão no `net.json`: 218 números, aprendidos uma vez a partir de 3000 lançamentos simulados na física do jogo, com a ferramenta `tools/train_petanque_net`. O jogo só corre as contas para a frente. Os três níveis usam a rede: é o `inverse=NET_INVERSE` do `app.py`. Para a trocar pela fórmula exata, tira-se esse argumento. Na matéria, é a rede neuronal da P10 p.14.»

**Perceber:**

- **O que vem dos slides:** a P10 p.14 só define o que é uma rede neuronal. As camadas, a `tanh`, a retropropagação e a descida do gradiente, nos pontos de baixo, não vêm nos slides; diz-se isso se o docente perguntar.
- **Perceptrão multicamada:** os neurónios estão em camadas, e cada camada recebe tudo o que a anterior dá. Aqui: 2 entradas, 12 escondidos, 12 escondidos, 2 saídas.
- **As contas:** em cada camada, cada neurónio faz a soma das entradas vezes os pesos, mais o viés (linha 84). Nas camadas escondidas, a soma passa pela `tanh`, que a mete entre −1 e 1 e a dobra; sem isto, várias camadas eram o mesmo que uma só conta linear. A última camada dá as somas como estão.
- **Entradas e saídas entre −1 e 1** (`encode`, linha 130; `encode_throw`, linha 135): o ponto conta-se a partir do círculo, a dividir pelo alcance máximo, e a mira e a força também se põem nessa escala. É onde a `tanh` trabalha melhor.
- **O treino** (`learn`, linha 88), que só a ferramenta corre: mostra-se à rede um lançamento simulado, mede-se o erro, E = ½·Σ(saída − alvo)², e cada peso anda um passo pequeno, 0,03, no sentido que baixa o erro. **Retropropagação** é a forma de saber quanto cada peso contribuiu para o erro: o erro da última camada passa para trás pelos pesos. Isto, um exemplo de cada vez, é a descida do gradiente estocástica (SGD). 600 voltas aos 3000 lançamentos, cerca de 2,5 minutos, uma vez (ADR 0052).
- **Aprende da física do jogo, não da fórmula:** os exemplos são lançamentos jogados na simulação. Aprender a fórmula era aprender uma conta que já tínhamos.
- **Precisão** (ADR 0052): em 500 lançamentos que nunca viu, a bola para a 1,61 unidades do ponto pedido em média com a rede, contra 1,17 com a fórmula. A fórmula ficou como referência para medir a rede.
- Sem NumPy, porque a issue o pedia: 218 números não precisam dele. Uma passagem leva 28 µs.
- Mudar a física, o atrito ou a gravidade, obriga a treinar outra vez. Um teste compara a rede com a fórmula e falha se ela se afastar.

<a id="p7-desfazer"></a>
## 5. Desfazer

**Abrir:** `party/minigames/petanque/simulation.py`, linhas 347 a 359.

```python
    def _undo(self, seat: int) -> None:
        """The undo of the Command pattern (P4 p.7), done by keeping the state, not by reversing
        each command: every throw of the round left the table before it in `_history`, and this
        puts back the last one that `seat` threw from, with the throws after it (the AI's answer)
        gone too. The balls, the jack, the balls left, who throws and its aim come back as they
        were; the other seat aims straight ahead. Only while waiting for a throw, and only within
        the round: a round over has given its points. With no throw of `seat` this round, nothing."""
        history = self._history
        if not any(table.thrower == seat for table in history):
            return
        while history[-1].thrower != seat:
            history.pop()
        self.set_table(history.pop())
```

**Dizer:** «Contra a IA, o U desfaz o último lançamento do jogador. Antes de cada lançamento, a simulação guarda a mesa como estava, numa lista (linha 316). O U pede-lhe para repor a do último lançamento desse jogador, e a resposta da IA vai com ele. É o desfazer do padrão Command, da P4 p.7. No slide, cada comando tem um `undo` que desfaz o seu `execute`. Aqui isso não chegava, porque o que se desfaz não é uma tecla: é tudo o que a física fez depois do lançamento, os choques e as bolas que saíram. Por isso guarda-se a mesa inteira, que é o padrão Memento e não vem nos slides. Para o desligar, tira-se o `undo_seat=0` do `matches.py`, linha 59.»

**Perceber:**

- A mesa guardada é a mesma `Table` que a procura usa, e repõe-se com o mesmo `set_table` (linha 214).
- O pedido de desfazer vai pelo caminho dos outros comandos: o teclado dá um `Undo`, que liga o `undo` da intenção nesse tick. Por isso podia vir também da rede ou da IA (ADR 0053).
- Só dentro da ronda: uma ronda acabada já deu os pontos. Em rede não se passa o `undo_seat`, e o `Undo` é ignorado, porque o outro jogador não pode ver o seu lançamento desaparecer.
- Se o jogador desfaz enquanto a IA carrega, a IA perde a vez a meio e manda um `Neutral` para largar a tecla (`ai.py`, linha 121).

## Experimenta

Cada mudança faz-se, corre-se o jogo, joga-se a petanca contra a IA e desfaz-se, como na paragem 1.

1. **Partidas até 3.** Em `simulation.py`, linha 45: `POINTS_TO_WIN: int = 3`. A partida acaba quando alguém chega aos 3 pontos. Falham 2 testes, que jogam rondas a contar com os 5.
2. **O bolim mais longe na primeira ronda.** Na linha 52, troca `(400.0, 260.0)` por `(400.0, 180.0)`. Na primeira ronda, o bolim aparece mais acima, mais longe do círculo. Todos os testes passam. Um sítio novo tem de ficar a 48 unidades de todas as pedras; senão, a petanca não arranca (receita 6).
3. **Mover uma pedra.** Em `stones.json`, linha 3, troca `"x": 240, "y": 360` por `"x": 400, "y": 420`. A pedra fica entre o círculo e o bolim. As bolas voam por cima dela e só lhe batem se rolarem até lá. A IA conta com ela sem mudar nada, porque a sua simulação usa as mesmas pedras. Falham 2 testes, que contam com a pedra no sítio antigo.
4. **Uma pedra nova.** Põe uma vírgula no fim da linha 6 e junta por baixo:

   ```json
       {"x": 130, "y": 220, "points": [[-20, -20], [20, -20], [20, 20], [-20, 20]]}
   ```

   Aparece uma pedra quadrada à esquerda. Falha 1 teste, que conta as quatro pedras.
5. **Uma pedra côncava (o jogo não arranca, de propósito).** Na linha 4, troca `[28, -4]` por `[0, 0]`. O contorno fica com um canto para dentro. O jogo para logo ao arrancar com `ValueError: polygon must be strictly convex, with no repeated or collinear points`, porque o GJK só funciona com formas convexas e as pedras leem-se quando o jogo carrega.
6. **Uma pedra em cima do círculo (a petanca não arranca, de propósito).** Na linha 4, troca `"x": 660, "y": 380` por `"x": 400, "y": 480`. O jogo abre, e o hóquei e a Pinta jogam-se. Ao entrar na petanca, para com `ValueError: a stone must keep 48.0 from the circle and the jack spots`. Esta verificação é do `_place_stones` (`simulation.py`, linha 264), que precisa do círculo e dos sítios do bolim, por isso só corre quando a partida se cria.
7. **Duas bolas por jogador.** Em `state.py`, linha 11: `BALLS_PER_SEAT: int = 2`. As rondas ficam mais curtas. O jogo corre, mas falham 5 testes. Um deles lembra uma regra da rede: mudar o tamanho da fotografia obriga a mudar a versão do protocolo. Com a mesma versão, um jogo antigo entrava na sala e deitava fora todas as fotografias do tamanho novo (paragem 8).
8. **O médio com a fórmula em vez da rede.** Em `matches.py`, linha 76, tira `, inverse=NET_INVERSE`. O médio passa a usar a conta exata, um pouco mais certeira: 1,17 unidades de erro em média, contra 1,61 da rede (ADR 0052). Todos os testes passam.

## Perguntas

<a id="p7-mapa"></a>
**★ 1. Onde está o campo da petanca, e se eu quiser mudar, como faço?**

<details><summary>Resposta</summary>

As pedras estão em `party/minigames/petanque/stones.json`: cada uma tem o sítio e o contorno. Para mover uma, muda-se o `x` ou o `y`; para juntar uma, junta-se uma linha. Os sítios do bolim estão no `JACK_SPOTS`, em `simulation.py`, linha 51, e as medidas e as regras nas constantes do topo do mesmo ficheiro. Uma pedra tem de ser convexa, estar toda dentro do campo e deixar 48 unidades livres à volta do círculo e de cada sítio do bolim; senão, o jogo para com a explicação.

</details>

<a id="p7-minimax-pergunta"></a>
**★ 2. Como funciona o MINIMAX na petanca?**

<details><summary>Resposta</summary>

Está em `search.py`, no `minimax` (linha 168). Para a mesa de agora, experimenta dez lançamentos, cada um jogado na física do jogo numa simulação à parte, e vê a mesa a que cada um leva. No médio fica por aí; no difícil, para cada mesa experimenta também as respostas do outro. Nas folhas, a avaliação dá o valor da mesa: o resultado da ronda se todas as bolas que faltam forem bem lançadas. Depois sobe: nas mesas em que a IA lança fica o maior valor, nas do outro o menor. Joga o lançamento com o maior valor. Quem lança em cada mesa vem das regras, porque na petanca lança quem não tem o ponto (P10 pp.9–11; ADR 0050).

</details>

<a id="p7-facil"></a>
**★ 3. Porque é que o MCTS é o fácil?**

<details><summary>Resposta</summary>

Porque é o mais fraco, e os níveis do menu seguem a força medida (ADR 0066). O nome de um nível é uma promessa ao jogador, e cumpre-se pelo resultado, não pelo método mais sofisticado; o critério é nosso, os slides não falam de níveis de dificuldade. Medimos a 20 dez, com a rede, 10 partidas por confronto: o MCTS perde 0–10 ao médio e ao difícil, os dois MINIMAX, e o difícil ganha 8–2 ao médio. Até ao ADR 0066, o MCTS era o difícil. A razão está nos lançamentos ao acaso do MCTS. Avaliam cada mesa como se os jogadores falhassem muito, e as nossas IAs quase não falham. O MINIMAX avalia com a «última palavra», que supõe que as bolas que faltam são bem lançadas, e é isso que acontece entre as IAs. Experimentámos um prémio pela fração dos pontos e o C = √2: perderam os ensaios contra a profundidade 2 e não melhoraram com 150 iterações. Uma variante com um só lançamento ao acaso e depois a avaliação do MINIMAX ficava ao nível da profundidade 2, mas já não era o MCTS dos slides. Ficou o dos slides, com os mesmos lançamentos e a mesma física do MINIMAX, para que a comparação meça só o método. Contra o NPC simples, o MCTS ganha 10–0. Medimos só IA contra IA: contra uma pessoa, que falha mais, o MCTS pode sair-se melhor, e isso só um playtest diria.

</details>

<a id="p7-mcts-pergunta"></a>
**★ 4. O que é o MCTS, e em que é diferente do MINIMAX?**

<details><summary>Resposta</summary>

É a procura em árvore de Monte Carlo (P10 p.12), em `mcts.py`. O MINIMAX vê todos os lançamentos até uma profundidade e precisa de uma avaliação para as folhas. O MCTS não tem profundidade fixa nem avaliação: repete quatro passos, 60 vezes. Desce pela árvore pelo ramo com melhor UCB1, experimenta um lançamento novo, joga a ronda até ao fim com lançamentos ao acaso (Monte Carlo, p.15) e soma o resultado a todos os nós por onde passou. Gasta o tempo nos ramos que parecem melhores, em vez de olhar para todos por igual. No fim joga o lançamento mais visitado.

</details>

<a id="p7-rede-pergunta"></a>
**★ 5. Como funciona a rede neuronal, e como aprendeu?**

<details><summary>Resposta</summary>

Está em `net.py`. Recebe onde a bola deve parar e dá a mira e a força. Tem 2 entradas, duas camadas escondidas de 12 neurónios e 2 saídas. Cada neurónio soma as entradas vezes os seus pesos, mais o viés, e nas camadas escondidas passa a soma pela `tanh`. Aprendeu uma vez, com 3000 lançamentos simulados na física do jogo: para cada um, mede-se o erro entre o que a rede diz e o lançamento verdadeiro, e a retropropagação acerta cada peso um passo pequeno no sentido que baixa o erro. Os 218 pesos ficaram no `net.json`, e o jogo só faz as contas para a frente (P10 p.14; ADR 0052).

</details>

**6. O que é o GJK, e porque é que as pedras têm de ser convexas?**

<details><summary>Resposta</summary>

O GJK (P6 p.16) diz se duas formas convexas se tocam e a que distância estão, usando só o ponto mais afastado de cada uma numa direção. Funciona apenas com formas convexas, sem cantos para dentro. Por isso o `Polygon` recusa um contorno côncavo ao carregar (`physics/body.py`, linha 61). Uma pedra côncava teria de se partir em peças convexas, como o L do hóquei (ADR 0049).

</details>

**7. Porque é que a vez não alterna?**

<details><summary>Resposta</summary>

Porque é a regra da petanca: lança quem não tem o ponto, até o ganhar ou ficar sem bolas (`next_thrower`, `simulation.py`, linha 102). Um jogador pode lançar duas ou três vezes seguidas. Por isso o MINIMAX não troca MAX e MIN a cada nível da árvore, como num jogo de tabuleiro: vê quem lança em cada mesa (ADR 0045).

</details>

**8. Porque é que a avaliação não é só os pontos que a mesa daria agora?**

<details><summary>Resposta</summary>

Porque quem não tem o ponto lança a seguir e tira-o. Uma avaliação pelos pontos de agora gostava de mesas que duram um lançamento. Na profundidade 2, o horizonte acabava na resposta do outro, e a IA anulava a ronda ou desperdiçava bolas: perdia 0–10 à profundidade 1. A «última palavra» (`last_word`, `search.py`, linha 92) conta as bolas que faltam e quem as lança, e resolveu isto (ADR 0050).

</details>

**9. Como é que o jogo não congela enquanto a IA pensa 3 segundos?**

<details><summary>Resposta</summary>

A procura é um gerador: uma função que pode parar a meio, com `yield`, e continuar mais tarde onde ficou. A IA pede-lhe um passo por tick, 60 ticks de lançamento simulado, entre 3,5 e 7 ms, e o resto do tick fica para o jogo e o desenho (`THINK_STEPS`, `ai.py`, linha 29). O pensamento espalha-se por muitos ticks, e o jogo continua a 60 ticks por segundo, com o ecrã ao seu ritmo.

</details>

**10. E se o difícil olhasse três lançamentos à frente?**

<details><summary>Resposta</summary>

Mudava-se o `HARD_DEPTH` para 3 (`search.py`, linha 28). O custo cresce depressa: cada nível multiplica por cerca de 10 lançamentos, por isso eram perto de 10 + 100 + 1000 lançamentos simulados por jogada, em vez dos até 110 de agora. A conta diz que a IA pensaria perto de 10 vezes mais, uns 15 a 25 segundos por lançamento; isto não foi medido. É o crescimento exponencial da árvore de jogo.

</details>

**11. Porque é que o MCTS escolhe o lançamento mais visitado, e não o de melhor média?**

<details><summary>Resposta</summary>

Porque uma média alta pode vir de um ou dois rollouts com sorte. Um ramo muito visitado foi experimentado muitas vezes e continuou a parecer bom, por isso é o resultado em que a procura mais confia (`mcts.py`, linha 166).

</details>

**12. Porque usar uma rede, se há uma fórmula exata?**

<details><summary>Resposta</summary>

Porque a rede neuronal é matéria da P10 e a issue pedia que uma rede aprendesse esta passagem com lançamentos simulados. A fórmula é um pouco mais certeira, 1,17 unidades de erro em média contra 1,61 da rede, e ficou como referência para a medir. Num jogo em que a física não tivesse fórmula fechada, a rede era a única maneira; aqui serve para mostrar o método com o erro medido (ADR 0052).

</details>

**13. O que é a retropropagação?**

<details><summary>Resposta</summary>

É a forma de saber quanto cada peso contribuiu para o erro da rede. Calcula-se o erro na saída e passa-se para trás, camada a camada, pelos mesmos pesos, multiplicado pela inclinação da `tanh` em cada neurónio. Com isso, cada peso anda um passo pequeno no sentido que baixa o erro (`learn`, `net.py`, linha 88). Repetir isto exemplo a exemplo é a descida do gradiente estocástica.

</details>

**14. Como funciona o desfazer, e porque não um `undo()` em cada comando, como no slide?**

<details><summary>Resposta</summary>

Antes de cada lançamento, a simulação guarda a mesa; o U repõe a do último lançamento do jogador, com a resposta da IA desfeita também (`_undo`, `simulation.py`, linha 347). Um `undo()` em cada comando desfazia a tecla, mas não a física: os choques e as bolas que saíram. Guardar o estado inteiro é o padrão Memento, que não vem nos slides; o pedido continua a ir como um comando, `Undo`, pelo mesmo caminho dos outros (P4 p.7; ADR 0053).

</details>

**15. Como se contam os pontos de uma ronda?**

<details><summary>Resposta</summary>

No `score_round` (`simulation.py`, linha 80). Quem tem a bola mais perto do bolim tem o ponto e marca um por cada bola sua mais perto do que a melhor bola do outro. Se as duas melhores estão à mesma distância, ou o bolim saiu do campo, ninguém marca. Os pontos entram um a um, e a partida acaba no que chega aos 5 (ADR 0045).

</details>

**16. O que é um handler lento, e o que se faz com ele?**

<details><summary>Resposta</summary>

Um handler é o código que reage a um evento. A 60 frames por segundo, um frame dura 16,7 ms; um handler que demore mais faz o jogo engasgar. A P7 Expanded p.22 dá três saídas: fazer menos, fazer aos bocados, ou dar o trabalho a um worker, outra thread. Nenhum handler nosso é lento, mas o trabalho lento usa duas dessas saídas: a procura da petanca pensa aos bocados, um passo por tick (pergunta 9), e a espera do TCP do lobby fica numa thread própria (`net/link.py`, linha 54).

</details>
