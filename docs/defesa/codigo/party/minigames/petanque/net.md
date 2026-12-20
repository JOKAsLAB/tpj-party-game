# `party/minigames/petanque/net.py`

**Em resumo:** uma rede neuronal pequena, escrita à mão, que aprendeu a lançar na petanca. Recebe o ponto do campo onde se quer a bola e responde com a mira e a força. Aprendeu com 3000 lançamentos simulados: viu onde cada bola parou e ajustou-se até dar a mira e a força que lá a levaram. A procura (MINIMAX e MCTS) escolhe onde pôr a bola, e a rede diz como lá chegar.

## A ideia, sem código

Uma criança aprende a atirar uma bola sem saber física: atira, vê onde caiu, corrige um pouco, e atira outra vez. Uma rede neuronal faz o mesmo com números. Cada "neurónio" soma o que recebe, cada entrada multiplicada por um peso, e passa o resultado aos seguintes. Treinar é corrigir os pesos aos bocadinhos, sempre no sentido que diminui o erro.

Aqui a rede aprende o caminho inverso do lançamento. A simulação sabe ir de «mira e força» para «onde a bola para». A rede aprende a ir de «onde quero a bola» para «mira e força».

## O código, bloco a bloco

### Constantes

**Problema:** a rede precisa de saber onde está o ficheiro dos pesos, o alcance máximo (para pôr as entradas à escala) e quantos números entram e saem; este bloco dá-lhes nome.

```python
NET_FILE: Path = Path(__file__).with_name("net.json")
REACH: float = stop_distance(1.0)  # world units: the farthest a throw stops, which scales the inputs to [-1, 1]
INPUTS: int = 2  # where the ball should stop, from the circle: x and y over REACH
OUTPUTS: int = 2  # the aim, off STRAIGHT over AIM_LIMIT, and the charge, from 0..1 to -1..1
```

- **`net.json`** guarda os pesos treinados. O jogo só os lê; quem os escreve é a ferramenta de treino (`tools/train_petanque_net.py`).
- **`REACH`:** o mais longe que uma bola para, 505 unidades. As entradas dividem-se por isto, para ficarem entre −1 e 1.
- **Duas entradas e duas saídas:** o ponto (x e y, a partir do círculo) e o lançamento (a mira e a força).

### `Layer`: uma camada

**Problema:** uma camada da rede são uma tabela de pesos e uma lista de vieses; este tipo guarda as duas coisas juntas e não se pode alterar depois de criado.

```python
@dataclass(frozen=True, slots=True)
class Layer:
    weights: tuple[tuple[float, ...], ...]  # one row a neuron, one weight an input
    biases: tuple[float, ...]  # one a neuron
```

- **Uma camada** é uma lista de neurónios, cada um ligado a todos os valores da camada de antes (P10 p.14). O neurónio *i* tem uma linha de pesos, um por entrada, e um **viés** (`bias`), um número que se soma sempre.

### `NeuralNet`: a rede

**Problema:** um ficheiro de pesos com a forma errada só daria erro a meio de uma partida; o construtor confere as formas logo ao criar a rede.

```python
        width = INPUTS
        for layer in layers:
            if not layer.weights or len(layer.biases) != len(layer.weights):
                raise ValueError("a layer needs neurons, and a bias for each")
            if any(len(row) != width for row in layer.weights):
                raise ValueError(f"each neuron of this layer takes {width} inputs")
            width = len(layer.weights)
```

- **O construtor confere as formas:** cada camada recebe tantos valores quantos neurónios tem a de antes, a primeira recebe 2 e a última dá 2. Uma rede mal formada é recusada logo, e não dá números estranhos a meio de uma partida.
- A rede do jogo tem duas camadas escondidas de 12 neurónios: 2 → 12 → 12 → 2, com 218 pesos e vieses.

**Problema:** para treinar, a rede tem de começar com pesos, e se forem grandes o treino não avança; este método cria pesos pequenos ao acaso.

```python
    @classmethod
    def at_random(cls, hidden: Sequence[int], chance: random.Random) -> NeuralNet:
        sizes = [INPUTS, *hidden, OUTPUTS]
        layers = []
        for inputs, neurons in zip(sizes, sizes[1:]):
            bound = 1.0 / math.sqrt(inputs)
            weights = tuple(tuple(chance.uniform(-bound, bound) for _ in range(inputs)) for _ in range(neurons))
```

- **O ponto de partida do treino:** pesos pequenos ao calhas, entre ±1/√(entradas), e vieses a 0. O `sizes` junta as entradas, as camadas escondidas e as saídas, e o ciclo faz uma camada por cada par de tamanhos vizinhos; `inputs` é o tamanho da camada de antes. Com pesos grandes, o `tanh` ficava logo no seu limite (±1), onde quase não muda e o treino não avança. Esta regra não está nos slides.

### `forward`: a passagem para a frente

**Problema:** dar a resposta da rede a um ponto. É a única coisa que o jogo corre.

```python
        for index, (weights, biases) in enumerate(zip(self._weights, self._biases)):
            before = values[-1]
            sums = [sum(w * x for w, x in zip(row, before)) + bias for row, bias in zip(weights, biases)]
            values.append(sums if index == last else [math.tanh(total) for total in sums])
```

- **Cada neurónio:** a soma das entradas vezes os seus pesos, mais o viés.
- **Nas camadas escondidas**, a soma passa pelo **`tanh`**, a função de ativação: uma curva em S que vai de −1 a 1. Sem ela, a rede inteira era só uma soma de somas, uma reta, e não podia aprender a curva da travagem nem o ângulo.
- **Na última camada**, as somas saem como estão: a mira e a força podem ser qualquer número.
- Custa 28 µs por ponto, medido. A procura pede 10 pontos por mesa.

### `learn`: a retropropagação

**Problema:** corrigir os pesos para a rede errar menos num exemplo.

```python
        values = self._activations(inputs)
        errors = [out - target for out, target in zip(values[-1], targets)]
        loss = 0.5 * sum(error * error for error in errors)
        for index in range(len(self._weights) - 1, -1, -1):
            weights, biases, before = self._weights[index], self._biases[index], values[index]
            if index > 0:  # the errors of the layer before, worked out before these weights move
                back = [
                    sum(errors[n] * weights[n][i] for n in range(len(weights))) * (1.0 - before[i] * before[i])
                    for i in range(len(before))
                ]
            for neuron, error in enumerate(errors):
                row = weights[neuron]
                for i, value in enumerate(before):
                    row[i] -= rate * error * value
                biases[neuron] -= rate * error
            if index > 0:
                errors = back
```

- **O erro** é E = ½·Σ(saída − alvo)². Na última camada, a «culpa» de cada neurónio é a sua saída menos o alvo.
- **Descida do gradiente:** cada peso anda um passo pequeno (`rate`) no sentido que baixa o erro. A inclinação do erro em relação a um peso é a culpa do neurónio vezes o valor que entra por esse peso.
- **Retropropagação** (P10 p.14): a culpa de um neurónio escondido é a soma das culpas da camada seguinte, de volta pelos pesos que os ligam, vezes a inclinação do `tanh`, que é 1 − a². Calcula-se antes de os pesos mudarem, e vai-se da última camada para a primeira.
- **Estocástica:** corrige depois de cada exemplo, e não depois de os ver todos. É o SGD (stochastic gradient descent).
- Um teste confere a conta com diferenças finitas: empurra um peso um milionésimo para cada lado, mede o erro, e compara a inclinação com o passo que o `learn` deu.

### `load_net` e `to_json`: o ficheiro

- O `to_json` escreve as camadas como listas; o `load_net` lê-as e passa-as pelo construtor. Um campo em falta dá `ValueError` com o nome dele ([`core/data.py`](../../core/data.md)).

### `encode`, `encode_throw`, `decode_throw` e `NetInverse`

**Problema:** a rede trabalha com números entre −1 e 1; o jogo, com unidades do campo, radianos e cargas de 0 a 1.

```python
def encode(x: float, y: float) -> tuple[float, float]:
    return (x - CIRCLE_X) / REACH, (y - CIRCLE_Y) / REACH


def encode_throw(aim: float, charge: float) -> tuple[float, float]:
    return (aim - STRAIGHT) / AIM_LIMIT, 2.0 * charge - 1.0
```

- **O ponto:** a partir do círculo, dividido pelo alcance máximo.
- **O lançamento:** a mira em relação a «em frente», dividida pelo limite da mira; a carga passada de 0..1 para −1..1. Assim todas as saídas têm o mesmo peso no erro.
- **`decode_throw`** faz o contrário, e prende a carga entre 0 e 1.
- **`NetInverse`** junta tudo: um ponto entra, a mira e a carga saem. Tem a mesma forma da `formula_inverse` da procura ([`search.md`](search.md)), por isso a procura usa uma ou outra sem saber qual.
- **`NET_INVERSE`** é a rede do `net.json`, a que os três níveis do menu usam ([`matches.md`](../../matches.md)).

## Números

Medido a 2026-12-01 com `python -m tools.train_petanque_net`, em 500 lançamentos que a rede nunca viu, contados em unidades do campo entre o ponto pedido e onde a bola parou:

| | Média | Percentil 90 | Máximo | Bolas fora |
|---|---|---|---|---|
| A fórmula (`charge_for` e `atan2`) | 1,17 | 2,49 | 4,11 | 0 |
| A rede | 1,61 | 3,26 | 9,20 | 0 |

- A rede erra um pouco mais do que a fórmula, que é exata menos o arredondamento aos ticks. Uma bola tem 24 de diâmetro: os dois erros são menos de um sétimo dela.
- Uma passagem pela rede custa 28,5 µs. O treino leva 146 s.

Com a rede nos três níveis (#37), medido com `python -m tools.measure_petanque_ai` no mesmo dia: os três ganham 10–0 ao NPC simples, a profundidade 2 do MINIMAX ganha 8–2 à 1 (10–0 com a fórmula) e o MCTS perde 0–10 à profundidade 2 (1–9). Os nomes dos níveis seguem esta ordem desde o ADR 0066. A rede erra um pouco mais, e os lançamentos da procura ficam um pouco menos certos.

## Porquê assim, e o que ficou de fora

- **À mão, sem NumPy:** a issue pedia, e a rede tem 218 números. O treino de 600 épocas leva 2,5 minutos em Python puro, uma vez; o jogo só corre a passagem para a frente.
- **A rede aprende da simulação, não da fórmula:** os exemplos são lançamentos jogados na física do jogo, com os ticks e tudo. A fórmula fica como termo de comparação.
- **Porque é que a fórmula ganha:** para um só lançamento, num campo sem nada, a física tem solução exata. A rede aproxima essa solução com 218 números. Seria a escolha certa se não houvesse fórmula (por exemplo, com vento ou com um chão irregular).
- **A configuração da rede** saiu de três tentativas, medidas com a ferramenta: 12×12 com 150 épocas errava 10 no percentil 90; 16×16 com o passo a descer, 11,7; 12×12 com 600 épocas e passo fixo de 0,03, 3,3.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Redes neuronais: neurónio, camadas, pesos | P10 p.14 | `Layer`, `NeuralNet`, `forward` |
| Função de ativação | P10 p.14 | o `tanh` das camadas escondidas |
| Retropropagação e descida do gradiente | P10 p.14 | `learn` |
| Dados fora do código | — | os pesos no `net.json` |

## O que dizer na defesa

- "A rede é um perceptrão multicamada escrito à mão: 2 entradas, duas camadas escondidas de 12 com `tanh`, 2 saídas. Treinámo-la com retropropagação e SGD em 3000 lançamentos simulados, e ela devolve a mira e a força para um ponto."
- "Medimos em 500 lançamentos novos: a bola para a 1,6 unidades do ponto em média, contra 1,2 com a fórmula exata. A rede aproxima a física; a fórmula é a física."

## Perguntas que o docente pode fazer

1. **O que faz o `tanh`?** Dobra a soma de cada neurónio numa curva entre −1 e 1. Sem ela, a rede era uma função linear e não aprendia a curva da travagem nem o ângulo.
2. **Como sabem que a retropropagação está certa?** Um teste compara o passo de cada peso com a inclinação medida por diferenças finitas: dão o mesmo até à 7.ª casa decimal.
3. **Se há uma fórmula, para que serve a rede?** É a matéria da P10 p.14, e mostra o que uma rede aprende com exemplos. Medimos o custo: erra 0,4 unidades a mais, em média.
4. **Porque normalizam as entradas e as saídas?** Para ficarem entre −1 e 1, onde o `tanh` muda e o treino anda. Com unidades do campo, as somas ficavam enormes, e o `tanh` ficava preso em ±1.
5. **Onde estão os pesos?** No `net.json`, gerado pela ferramenta de treino. O jogo lê-os ao arrancar e só corre a passagem para a frente.
