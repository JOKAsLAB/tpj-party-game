# `tools/measure_gjk.py`

**Em resumo:** este script compara o GJK com os testes que a física tinha antes: o teste aresta a aresta (a distância de um ponto a um polígono) e o SAT (dois polígonos tocam-se?). Para cada um, mede o tempo por teste e conta em quantos casos dão a mesma resposta. Serviu para a #34: o `design.md` pede o GJK comparado com o SAT, com números.

Corre-se na raiz do repositório, com o `.venv` ativo: `python -m tools.measure_gjk` (uns 10 s). A regra do `CLAUDE.md` é medir antes e depois; o tick do hóquei antes e depois mede-se com o `measure_tick` ([`measure_tick.md`](measure_tick.md)), no commit anterior e neste.

## O código, bloco a bloco

### Constantes

**Problema:** a comparação tem de ser justa e repetível: os mesmos casos para os dois testes, e várias repetições.

```python
PAIRS: int = 20_000
REPEATS: int = 5  # the fastest repeat is the one least disturbed by the rest of the PC
SEED: int = 34
AGREE_PLACES: float = 1e-6  # world units: two distances closer than this agree
```

- **20 000 casos** de cada tipo, gerados antes de medir, com a semente 34: o sorteio não entra no tempo.
- **O mais rápido de 5:** o que o resto do PC menos atrapalhou, como no `measure_tick`.
- **`AGREE_PLACES`:** duas distâncias com menos de um milionésimo de diferença contam como iguais. Os `float` arredondam de maneira diferente nos dois caminhos.
- `MIN_CORNERS` a `SPREAD` dizem como são as formas ao calhas: 3 a 7 cantos, a 8–30 do centro, espalhadas até 70.

### `_polygon` e `_body`: formas ao calhas

**Problema:** os casos têm de ser polígonos convexos variados, rodados e em sítios diferentes.

```python
        angles = sorted(chance.uniform(0.0, math.tau) for _ in range(chance.randint(MIN_CORNERS, MAX_CORNERS)))
```

- Os cantos à volta de um círculo, por ordem de ângulo, cada um a uma distância ao calhas. Se sair côncavo, o `Polygon` recusa-o e tenta-se outro. É a mesma receita dos testes ([`test_physics_gjk.md`](../tests/test_physics_gjk.md)).

### `_fastest_us`: o tempo

**Problema:** medir o tempo de cada teste sem o sorteio dos casos entrar na conta, e sem um momento lento do PC estragar o número.

```python
    for _ in range(REPEATS):
        started = time.perf_counter_ns()
        run()
        best = min(best, (time.perf_counter_ns() - started) / count / NS_PER_US)
```

- Corre a lista inteira de casos, mede em nanossegundos ([`bases.md`](../../bases.md#tempo-em-nanossegundos)) e divide pelo número de casos: microssegundos por teste.

### `main`: concordância e tempos

**Problema:** saber se o GJK e os testes antigos dão a mesma resposta nos mesmos casos, antes de comparar os tempos.

```python
    agree_point = sum(
        1 for body, polygon, x, y in points
        if abs(gjk_point(body, polygon, x, y)[0] - max(_polygon_point(body, polygon, x, y)[2], 0.0)) < AGREE_PLACES
    )
    agree_pair = sum(1 for a, ap, b, bp in pairs if (gjk_polygons(a, ap, b, bp) > 0.0) == (collide(a, b) is None))
```

- **Ponto contra polígono:** a mesma distância, com o 0 do GJK lá dentro contra a distância negativa do teste antigo (por isso o `max(…, 0)`).
- **Polígono contra polígono:** o GJK diz "afastados" (distância maior do que 0) exatamente quando o SAT não encontra contacto.
- Depois mede o tempo dos quatro, e escreve uma linha por comparação.

## Números

Medido a 2026-12-01, no PC do António:

```text
20000 random pairs, seed 34, fastest of 5
point to polygon:   edges 3.80 us, GJK 4.86 us; agree 20000/20000
polygon to polygon: SAT 4.55 us, GJK 9.46 us; agree 20000/20000
```

- Concordam em todos os casos.
- O GJK é mais lento: 1,3 vezes no ponto contra polígono, 2,1 vezes nos pares de polígonos. Em Python, cada pedido à função de suporte é uma chamada de função, e com 3 a 7 cantos percorrer as arestas sai mais barato.
- O SAT faz mais trabalho do que o GJK nesta medição (calcula a normal e a profundidade) e mesmo assim é mais rápido.
- O tick do hóquei, com o `measure_tick` lado a lado: 274,6 µs antes (commit 8e1aa31), 271,4 µs depois. A troca não se nota no jogo.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| GJK: a distância entre dois convexos | P6 p.16 | `gjk_point` e `gjk_polygons`, os dois lados medidos |
| SAT: o teorema do eixo separador | P6 pp.13–15 | `collide`, o teste antigo dos pares de polígonos |

Fora dos slides: o EPA (que daria ao GJK a normal e a profundidade), o mais rápido de várias repetições, a semente fixa.

## O que dizer na defesa

- "Medimos o GJK contra o SAT e contra o teste antigo em 20 000 casos ao calhas: dão sempre a mesma resposta. Em Python, com polígonos pequenos, o GJK é mais lento, mas no jogo não se nota: o tick do hóquei ficou igual."

## Perguntas que o docente pode fazer

1. **Se é mais lento, porque o usam?** É a matéria pedida, e serve formas que o teste antigo não serve (curvas, muitos cantos). Medimos o custo, e no tick não se nota.
2. **A comparação com o SAT é justa?** O SAT faz mais (normal e profundidade) e ganha na mesma. Para o GJK dar isso, precisava do EPA, que não está nos slides.
