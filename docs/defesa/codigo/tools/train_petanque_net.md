# `tools/train_petanque_net.py`

**Em resumo:** este script ensina a rede neuronal da petanca. Simula 3000 lançamentos ao calhas num campo vazio e regista onde cada bola parou. Treina a rede a ir do ponto para o lançamento e grava os pesos no `net.json`. No fim, mede quão perto do ponto pedido a bola para, com a rede e com a fórmula, em 500 lançamentos que a rede nunca viu.

Corre-se na raiz do repositório, com o `.venv` ativo: `python -m tools.train_petanque_net`. Leva uns 2,5 minutos. **Reescreve o `net.json`**: com as mesmas constantes, sai sempre o mesmo ficheiro.

## O código, bloco a bloco

### Constantes

**Problema:** o treino tem de se poder repetir, e a rede tem de ser medida em lançamentos que nunca viu.

```python
SEED: int = 37
TRAIN_THROWS: int = 3000  # throws simulated to learn from
TEST_THROWS: int = 500  # others, never learnt from, to measure on
TEST_SEED: int = SEED + 1
HIDDEN: tuple[int, ...] = (12, 12)  # neurons in each hidden layer
EPOCHS: int = 600  # passes over the training throws
RATE: float = 0.03  # how far each step of gradient descent moves the weights
REPORT_EVERY: int = 100  # epochs between two lines of the training's error
FORWARD_RUNS: int = 10_000
NS_PER_US: int = 1_000
PERCENTILE: float = 0.9
# The jack in a corner no throw reaches, and no stones: each ball stops where its throw alone takes it.
EMPTY: Table = Table(JackState(1.0, 1.0), (), 0, STRAIGHT, (BALLS_PER_SEAT, BALLS_PER_SEAT), 0)
```

- **Dois conjuntos, com sementes diferentes:** 3000 lançamentos para aprender e 500 para testar. Medir com os mesmos com que se aprendeu escondia uma rede que decorou os exemplos em vez de aprender.
- **`HIDDEN`, `EPOCHS`, `RATE`:** duas camadas de 12, 600 passagens pelos exemplos, passos de 0,03. Saíram de três tentativas medidas (ver [`net.md`](../party/minigames/petanque/net.md)).
- **`EMPTY`:** um campo sem pedras, com o bolim num canto aonde nenhum lançamento chega. Cada bola para onde o seu lançamento a leva, sem bater em nada.
- **`REPORT_EVERY`, `FORWARD_RUNS`, `NS_PER_US`, `PERCENTILE`:** o erro escreve-se de 100 em 100 épocas; a passagem para a frente cronometra-se em 10 000 repetições, e o `NS_PER_US` passa o tempo de nanossegundos a microssegundos; o «90th percentile» das linhas finais é a distância abaixo da qual ficam 90% das bolas.

### `_samples`: os exemplos

**Problema:** a rede precisa de exemplos: lançamentos e o sítio onde cada bola parou.

```python
        throw = (chance.uniform(STRAIGHT - AIM_LIMIT, STRAIGHT + AIM_LIMIT), chance.randint(1, CHARGE_TICKS))
        stop = _stop(look, throw)
        if stop is not None:
            samples.append((stop, throw))
```

- Uma mira ao calhas dentro do limite, e uma carga ao calhas em ticks inteiros, como as teclas a dão. O lançamento corre na simulação verdadeira (`LookAhead`, [`search.md`](../party/minigames/petanque/search.md)), e guarda-se onde a bola parou.
- Uma bola que sai do campo não dá exemplo.

### `_train`: o treino

**Problema:** ensinar a rede a ir do sítio onde a bola parou para o lançamento que a pôs lá.

```python
    order = [(encode(*stop), encode_throw(aim, ticks / CHARGE_TICKS)) for stop, (aim, ticks) in samples]
    for epoch in range(1, EPOCHS + 1):
        chance.shuffle(order)
        loss = sum(net.learn(inputs, targets, RATE) for inputs, targets in order) / len(order)
```

- **A entrada é onde a bola parou, e o alvo é o lançamento:** a rede aprende o caminho inverso da simulação.
- **Uma época** é uma passagem por todos os exemplos, numa ordem nova ao calhas. Sem baralhar, a rede aprendia de mais com os últimos exemplos de cada passagem.
- Escreve o erro médio de 100 em 100 épocas: desce de 0,00025 para 0,000035.

### `_misses`: o erro que interessa

**Problema:** medir o erro em unidades do jogo, pela distância entre o sítio onde a bola para e o ponto pedido, e não nos números da rede.

```python
        stop = _stop(look, throw_toward(STRAIGHT, x, y, inverse))
```

- O erro da rede nos seus números diz pouco. O que interessa é onde a bola para: pede-se a mira e a força (à rede ou à fórmula), arredonda-se aos ticks como a IA faz (`throw_toward`), simula-se, e mede-se a distância ao ponto pedido.

## Números

Medido a 2026-12-01, no PC do António:

```text
3000 throws to learn from and 500 to test, simulated in 4 s
epoch 100: mean error 0.000250
epoch 200: mean error 0.000098
epoch 300: mean error 0.000062
epoch 400: mean error 0.000050
epoch 500: mean error 0.000042
epoch 600: mean error 0.000035
trained in 146 s
formula: misses by 1.17 on average, 2.49 at the 90th percentile, 4.11 at most; 0 of 500 balls left the field
network: misses by 1.61 on average, 3.26 at the 90th percentile, 9.20 at most; 0 of 500 balls left the field
one forward pass: 28.5 us
```

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Redes neuronais: camadas e pesos | P10 p.14 | `HIDDEN`, `NeuralNet.at_random`, os pesos gravados no `net.json` |
| Retropropagação e descida do gradiente | P10 p.14 | `_train`: o `net.learn` com o passo `RATE`, época a época |

Fora dos slides: o conjunto de teste à parte, as sementes fixas, o percentil 90.

## O que dizer na defesa

- "Treinámos a rede com 3000 lançamentos simulados e medimos noutros 500: a bola para a 1,6 unidades do ponto pedido em média, contra 1,2 com a fórmula. A ferramenta grava os pesos no `net.json`, e o jogo só os lê."

## Perguntas que o docente pode fazer

1. **Porque é que testam com lançamentos diferentes dos do treino?** Para medir o que a rede aprendeu, e não o que decorou.
2. **O treino é sempre igual?** Sim: as sementes são fixas, por isso as mesmas constantes dão o mesmo `net.json`.
