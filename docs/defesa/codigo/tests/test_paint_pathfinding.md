# `tests/test_paint_pathfinding.py`

**Em resumo:** confirma que o A\* da Pinta encontra o caminho mais curto: a direito num chão livre, na diagonal com o custo certo, à volta de uma parede, nenhum caminho quando não há, sem cortar cantos, e com o mesmo custo de uma procura exaustiva em 40 grelhas ao calhas.

Os testes do A\* (`party/minigames/paint/pathfinding.py`, [explicação](../party/minigames/paint/pathfinding.md)). Comando: `python -m unittest tests.test_paint_pathfinding`, na raiz e com o `.venv` ativo. São 9 testes. Foram escritos antes do módulo, e falhavam no import.

## O código, bloco a bloco

### Auxiliares

- **`_cell(column, row)`** dá o número de uma casa; **`_with_walls(cells)`** faz um chão com essas casas bloqueadas.
- **`_dijkstra`** é a procura sem heurística, a mais lenta: alarga-se a partir da partida, casa a casa, sempre pela mais barata, com as mesmas regras do A\* (os 8 passos, √2 na diagonal, sem cortar cantos). Dá o custo verdadeiro do caminho mais curto. É o que o A\* tem de igualar.

### Os testes

- **A direito:** num chão livre, de (2, 5) a (8, 5), o caminho são as 7 casas da linha.
- **Na diagonal:** de (0, 0) a (3, 3) são 4 casas, e o custo é 3 × √2.
- **Partida = destino:** o caminho é só essa casa.
- **À volta de uma parede:** uma parede na coluna 5, da linha 0 à 7; o caminho não toca na parede, desce abaixo da linha 7 e custa o mesmo que o do Dijkstra.
- **Sem caminho:** uma parede de cima a baixo dá `None`. Uma partida ou um destino bloqueados também.
- **Sem cortar cantos:** duas casas bloqueadas que só se tocam num canto; nenhum passo na diagonal passa entre elas.
- **Passos de vizinha em vizinha:** cada passo muda a linha e a coluna no máximo 1.
- **Tão barato como o exaustivo:** 40 grelhas ao calhas (com semente fixa), um quarto das casas bloqueadas, partida e destino ao calhas. Quando o Dijkstra não encontra caminho, o A\* também não; quando encontra, o A\* começa e acaba nas casas certas, com o mesmo custo.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| A\* e o caminho de menor custo | P10 p.13 | o custo igual ao de uma procura exaustiva |

Fora dos slides: o Dijkstra como referência, as grelhas ao calhas com semente.

## O que dizer na defesa

- "Os testes do A\* comparam-no com uma procura sem heurística em 40 grelhas ao calhas: o custo é sempre o mesmo. É a prova de que a nossa heurística é admissível e que o caminho é o mais curto."

## Perguntas que o docente pode fazer

1. **Porque comparam com o Dijkstra?** Porque o Dijkstra, sem heurística, dá sempre o caminho mais barato, só que mais devagar. Se o A\* dá o mesmo custo, a heurística não está a enganá-lo.
2. **Porque usam grelhas ao calhas?** Para apanhar casos que ninguém se lembraria de escrever à mão. Com a semente fixa, são sempre as mesmas, e um erro repete-se.
