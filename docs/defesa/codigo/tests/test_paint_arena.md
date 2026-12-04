# `tests/test_paint_arena.py`

**Em resumo:** confirma que a arena da Pinta sai igual da mesma semente e diferente de outras, que os dois lados são espelho um do outro, que os blocos guardam as folgas e ficam longe das partidas e das marcas, e que nenhum bloco fecha um pedaço do chão.

Os testes do gerador da arena (`party/minigames/paint/arena.py`, [explicação](../party/minigames/paint/arena.md)). Comando: `python -m unittest tests.test_paint_arena`, na raiz e com o `.venv` ativo. São 9 testes. Foram escritos antes do módulo (falhavam no import), e só corridos depois de ele existir.

## O código, bloco a bloco

### Auxiliares

**Problema:** os testes de uma arena gerada por semente só apanham os casos raros se correrem muitas sementes, e têm de ser sempre as mesmas para o resultado não mudar de uma corrida para a outra.

```python
SEEDS: range = range(1, 201)  # enough arenas to meet the rare cases, the same every run
```

- Muitos testes correm 200 sementes, sempre as mesmas: o suficiente para apanhar um caso raro, e o resultado não muda de uma corrida para a outra.
- **`_distance_to_block`** calcula a distância de um ponto a um bloco à parte, sem usar o `Block.distance_to` do código: assim, um erro nessa conta não se esconde no teste.
- **`_free_cells_reached`** é um *flood fill*: começa numa casa livre e vai às vizinhas livres (as quatro de lado), até não haver mais, com uma fila (`deque`). Devolve quantas alcançou. Se forem todas as livres, o chão está ligado.

### Os testes

- **A mesma semente, a mesma arena:** com as sementes 1, 7 e a maior (2³²−1).
- **Sementes diferentes, arenas diferentes:** mais de 90% das 200 arenas são diferentes umas das outras.
- **A semente 0 é o chão sem blocos:** nenhum bloco, nenhuma casa bloqueada, as 1200 pintáveis.
- **Uma semente que não cabe em 4 bytes** (−1 ou 2³²) é recusada.
- **O espelho:** o conjunto dos blocos é igual ao conjunto dos seus espelhos, e há 6 em todas as 200 sementes.
- **As folgas:** cada bloco fica a pelo menos 2 casas das bordas e de cada outro bloco.
- **Longe das partidas e das marcas:** cada bloco fica a pelo menos 60 unidades de cada partida e de cada sítio de marca.
- **O chão ligado:** o flood fill chega a todas as casas livres, nas 200 sementes.
- **As casas bloqueadas são as dos blocos:** as casas com 1 no `blocked` são exatamente as dos retângulos, e as pintáveis são as restantes.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| PCG: a mesma semente dá o mesmo conteúdo | P10 | as arenas iguais e diferentes |

Fora dos slides: o flood fill com uma fila, como prova de que o chão está ligado.

## O que dizer na defesa

- "Os testes provam o que a geração por semente promete: a mesma semente dá a mesma arena, e todas as arenas cumprem as regras (espelho, folgas, partidas livres, chão ligado), em 200 sementes."

## Perguntas que o docente pode fazer

1. **Porque é que o teste calcula a distância ao bloco por si, e não com o método do código?** Para um erro nessa conta não aparecer dos dois lados e passar despercebido.
2. **Como provam que nenhum bloco fecha um canto?** Com um flood fill: a partir de uma casa livre, conta-se a quantas se chega andando de vizinha em vizinha. Se forem todas as livres, não há canto fechado.
