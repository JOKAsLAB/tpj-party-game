# `tests/test_petanque_net.py`

**Em resumo:** confirma que a rede neuronal da petanca faz as contas certas. A passagem para a frente dá o que se calcula à mão, e a retropropagação dá o que se mede empurrando cada peso. O treino repete-se igual, e o ficheiro dos pesos lê-se e recusa erros. A rede que vai no jogo aponta e carrega perto da fórmula, em pontos que nunca viu.

Os testes do `party/minigames/petanque/net.py` ([explicação](../party/minigames/petanque/net.md)). Comando: `python -m unittest tests.test_petanque_net`, na raiz e com o `.venv` ativo. São 12 testes, em menos de 0,1 s.

## O código, bloco a bloco

### `ForwardTest`: a passagem para a frente, à mão

**Problema:** uma passagem para a frente errada faz a rede decidir mal sem nenhum erro à vista, e por isso confere-se com uma rede pequena cujas contas se fazem à mão.

```python
        first = math.tanh(0.5 * x - 1.0 * y + 0.1)
        second = math.tanh(2.0 * x - 0.2)
        expected = [first + second, -first + 0.5 * second + 0.3]
```

- Uma rede pequena, com pesos escolhidos: dois neurónios escondidos com `tanh`, e duas saídas sem ele. As contas à mão têm de dar o mesmo que o `forward`.
- Camadas que não encaixam são recusadas: nenhuma camada, três entradas, um neurónio sem viés, uma saída só.

### `LearnTest`: a retropropagação contra as diferenças finitas

**Problema:** a retropropagação é onde mais facilmente há um sinal ou uma conta errados e a rede ainda assim parece aprender, por isso compara-se o passo de cada peso com a inclinação medida ao empurrá-lo.

```python
                slope = (self._nudged(net, layer, neuron, weight, STEP, inputs, targets)
                         - self._nudged(net, layer, neuron, weight, -STEP, inputs, targets)) / (2 * STEP)
                learner = load_net(net.to_json())
                learner.learn(inputs, targets, RATE)
                moved = learner.layers[layer].weights[neuron][weight] - net.layers[layer].weights[neuron][weight]
                self.assertAlmostEqual(moved, -RATE * slope, places=7)
```

- **A inclinação medida:** empurra-se um peso um milionésimo para cima e para baixo, e mede-se quanto o erro muda. É a definição de derivada, sem fórmulas.
- **O passo do `learn`** tem de ser −`RATE` vezes essa inclinação. Testa-se um peso em cada camada: a última, a do meio e a primeira, onde a retropropagação passa por mais contas.
- **A cópia:** o `load_net(net.to_json())` faz uma rede igual, que aprende sem mexer na original.
- Aprender o mesmo exemplo 200 vezes baixa o erro para menos de um centésimo. Com a mesma semente e os mesmos exemplos, o treino dá os mesmos pesos.

### `FileTest` e `CodingTest`

- Uma rede escrita e lida de volta é igual. Um ficheiro sem `layers`, ou com uma camada sem `biases`, dá `ValueError`. A rede do jogo recebe 2 valores e dá 2.
- Um lançamento codificado e descodificado volta igual; uma carga fora de 0..1 fica no limite; o ponto mais longe a que uma bola chega fica a distância 1.

### `ShippedNetworkTest`: a rede do jogo

- Em 15 pontos do campo, de perto a longe e de −0,8 a +0,8 rad, a rede do `net.json` dá uma mira a menos de 0,015 rad e uma carga a menos de 0,01 das da fórmula. São o dobro do maior desvio medido ao treinar esta rede (0,0076 rad e 0,0047).
- Se alguém treinar outra rede pior, este teste falha antes de ela chegar ao jogo.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Rede neuronal: camadas, pesos, ativação | P10 p.14 | `ForwardTest` |
| Retropropagação | P10 p.14 | `LearnTest`, contra as diferenças finitas |

## O que dizer na defesa

- "A retropropagação está testada contra a definição de derivada: empurramos cada peso um milionésimo e medimos o erro. O passo que a rede dá tem de ser −taxa vezes essa inclinação, até à 7.ª casa."

## Perguntas que o docente pode fazer

1. **Porque não testam só que o erro desce?** Um erro que desce não prova que as contas estão certas: uma retropropagação com um sinal errado numa camada pode descer na mesma, mais devagar. As diferenças finitas apanham-no.
2. **Porque os limites 0,015 e 0,01?** São o dobro do que a rede deu quando foi treinada: deixam folga para outra rede igualmente boa e apanham uma pior.
