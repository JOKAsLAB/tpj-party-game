# `tests/test_petanque_mcts.py`

**Em resumo:** confirma que o MCTS da petanca faz as quatro fases como deve. O prémio de uma ronda está certo, os lançamentos ao calhas são lançamentos que as teclas dão, perto do bolim, e o UCB1 dá os números da fórmula. Cada jogada joga a ronda até ao fim, e o prémio sobe pelo caminho todo. Com a última bola, escolhe um lançamento que ganha. E a mesma semente dá sempre o mesmo jogo.

Os testes do `party/minigames/petanque/mcts.py` ([explicação](../party/minigames/petanque/mcts.md)). Comando: `python -m unittest tests.test_petanque_mcts`, na raiz e com o `.venv` ativo. São 15 testes, em cerca de 9 s.

## O código, bloco a bloco

### As mesas

**Problema:** para saber se o MCTS acerta, os testes precisam de duas mesas onde a resposta se sabe de antemão: o início de uma ronda e uma ronda a acabar.

```python
START: Table = Table(JACK, (), 0, STRAIGHT, (BALLS_PER_SEAT, BALLS_PER_SEAT), 0)
LAST_BALL: Table = Table(JACK, (FAR_MINE, NEAR_THEIRS), 0, STRAIGHT, (1, 0), 1)
```

- **`START`:** o início de uma ronda. Neste campo, um dos 9 lançamentos atira o bolim para fora, e os testes contam com isso.
- **`LAST_BALL`:** o lugar 0 tem a última bola e o outro não tem nenhuma. A ronda acaba com este lançamento, por isso só os lançamentos que tomam o ponto ganham.

### `RewardTest` e `RandomThrowTest`

- **O prémio:** a ronda ganha vale 1, perdida 0, e com o bolim fora ou duas bolas à mesma distância 0,5.
- **O lançamento ao calhas** fica dentro do que as teclas dão, e aponta para menos de 60 unidades do bolim (o ângulo que esse disco ocupa, visto do círculo). A mesma semente dá os mesmos lançamentos, e sorteios seguidos dão lançamentos diferentes.

### `NodeTest`: o nó e o UCB1

**Problema:** o UCB1 escolhe qual lançamento experimentar a seguir, e uma conta errada deixava a procura agarrada a um só ou sem nunca explorar os outros.

```python
        node.visits, node.total = 4, 3.0
        bonus = EXPLORATION * math.sqrt(math.log(10) / 4)
        self.assertAlmostEqual(node.ucb(10, True), 0.75 + bonus)
        self.assertAlmostEqual(node.ucb(10, False), 0.25 + bonus)
```

- Contas à mão: 3 em 4 dá média 0,75 para a IA, e 0,25 do ponto de vista do adversário. O bónus é o mesmo.
- Um filho experimentado uma vez tem mais bónus do que um experimentado nove, com a mesma média.
- Um nó começa com todos os operadores por experimentar; uma mesa com a ronda acabada não tem nenhum.

### `GrowTest`: as quatro fases

- **Expansão pela ordem dos operadores:** com tantas iterações como lançamentos, a raiz fica com um filho por lançamento, cada um visitado uma vez, menos o que anula a ronda.
- **Retropropagação:** as visitas da raiz são a soma das dos filhos, e o prémio da raiz a soma dos prémios deles. Uma iteração que experimentou o lançamento que anula a ronda não soma nada.
- **O rollout vai até ao fim:** uma iteração no início da ronda simula 6 lançamentos: o da expansão e os 5 que faltam, ao calhas.
- Uma mesa com a ronda acabada é recusada.

### `MctsTest` e `MctsPlannerTest`

- **Com a última bola, toma o ponto:** os rollouts acabam logo, e o prémio diz exatamente que lançamentos ganham.
- **A mesma semente escolhe o mesmo lançamento.**
- **O planeador** dá o plano do `mcts` com a sua semente, conta os lançamentos simulados e recusa 0 iterações.
- **Uma partida contra o NPC simples acaba, e repete-se igual:** o placar, o vencedor e o último tick são os mesmos nas duas vezes.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| MCTS, as quatro fases | P10 p.12 | `GrowTest`, `MctsTest` |
| Monte Carlo | P10 p.15 | os rollouts ao calhas, com semente |
| UCB1 | fora dos slides | `NodeTest` |

## O que dizer na defesa

- "Testamos cada fase do MCTS: o UCB1 com contas à mão, a expansão pela ordem dos operadores, o rollout até ao fim da ronda e a retropropagação, que soma o prémio em todo o caminho. Com semente fixa, a mesma partida repete-se."

## Perguntas que o docente pode fazer

1. **Como testam uma coisa ao calhas?** Com um gerador com semente: os sorteios são sempre os mesmos, e o resultado também.
2. **Como sabem que o MCTS escolhe bem?** Numa mesa onde a resposta é certa (a última bola), escolhe um lançamento que ganha. A força contra os outros níveis mede-se na ferramenta.
