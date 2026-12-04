# `tests/test_physics_broadphase.py`

**Em resumo:** a broad phase só serve se nunca deixar escapar um par que se toca. Estes testes comparam a grelha com a maneira lenta e segura, testar todos os pares, em centenas de cenas ao acaso, e confirmam que o mundo da física dá os mesmos choques, pela mesma ordem, que dava antes da grelha. Se alguém estragar a grelha, um destes testes falha.

Os testes de `party/physics/broadphase.py` e da parte do `party/physics/world.py` que a usa (ADR 0044). Comando: `python -m unittest tests.test_physics_broadphase`, na raiz e com o `.venv` ativo ([bases: Testes com unittest](../../bases.md#testes-com-unittest)). São 20 testes, em três classes.

## O código, bloco a bloco

### Constantes e ajudantes

**Problema:** para provar que a grelha está certa, é preciso uma resposta de referência que se saiba certa, e cenas variadas onde a comparar.

```python
def _brute_force(boxes: list[tuple[float, float, float, float]]) -> list[tuple[int, int]]:
    """Every pair whose boxes overlap, edges touching included, in the order of a double loop."""
    pairs = []
    for i, (a_min_x, a_min_y, a_max_x, a_max_y) in enumerate(boxes):
        for j in range(i + 1, len(boxes)):
            b_min_x, b_min_y, b_max_x, b_max_y = boxes[j]
            if a_min_x <= b_max_x and b_min_x <= a_max_x and a_min_y <= b_max_y and b_min_y <= a_max_y:
                pairs.append((i, j))
    return pairs
```

- `_brute_force` é a resposta de referência: o ciclo duplo, O(n²) (P6 p.4). Compara cada caixa com todas as que vêm depois. É lento, mas tão simples que se vê que está certo.
- Duas caixas tocam-se se se tocam em x **e** em y: o mínimo de uma não passa do máximo da outra, nos dois eixos. Com `<=`, as caixas que só encostam pelas arestas também contam.
- `_random_boxes(seed)` faz 60 caixas ao acaso num quadrado de 200, cada uma com até 60 de lado. O `random.Random(seed)` é um gerador de números ao acaso com semente: com a mesma semente, saem as mesmas caixas, e um teste que falha falha sempre igual.
- `_pairs` enche a grelha com as caixas e devolve os pares como lista de `(primeira, segunda)`.
- `_box` lê a primeira caixa da grelha, para os testes das formas.
- `CELL_SIZES` vai de 1 a 1000: células muito mais pequenas do que as caixas (cada caixa em muitas células) até muito maiores (tudo na mesma célula). A grelha tem de acertar em todas.

### `UniformGridTest`: a grelha sozinha

**Problema:** confirmar cada regra da grelha num caso pequeno, que se percebe a olhar, e depois no caso geral, contra a referência.

- `test_the_cell_size_must_be_positive_and_finite`: 0, −1, infinito e NaN dão `ValueError`. Com uma célula de 0, a divisão rebentava; com NaN, as contas davam disparates sem aviso.
- `test_a_box_inside_out_or_not_a_number_is_rejected`: uma caixa com o mínimo maior do que o máximo, ou com NaN, é recusada.
- `test_add_numbers_the_boxes_from_zero`: as caixas numeram-se 0, 1, 2…, e o `clear` volta a contar do 0.
- Quatro casos pequenos: duas caixas sobrepostas são um par; longe uma da outra, não; na mesma célula mas sem se tocarem, também não (a grelha só junta candidatos, o teste das caixas decide); a encostar pela aresta, sim.
- `test_a_pair_that_shares_many_cells_is_found_once`: duas caixas grandes, uma dentro da outra, partilham cerca de 80 células, e o par sai uma vez só. É a regra do canto onde as caixas começam a sobrepor-se ([`broadphase.md`](../party/physics/broadphase.md)).
- `test_negative_coordinates_have_their_own_cells`: a −15 e a +15 as caixas ficam em células diferentes. Com `int()` em vez de `math.floor`, −1,5 virava −1 e não −2, e células de lados opostos do zero misturavam-se.
- `test_the_pairs_come_in_the_order_of_a_double_loop`: os pares saem ordenados como no ciclo duplo: `(0, 1), (0, 2), (0, 3), (1, 3)`.

O teste principal compara com a referência:

**Problema:** a grelha tem de dar os mesmos pares que testar todos com todos, com qualquer tamanho de célula; compara-se com a força bruta em várias sementes, sempre com a mesma grelha.

```python
    def test_it_finds_the_same_pairs_as_testing_every_pair(self) -> None:
        for size in CELL_SIZES:
            grid = UniformGrid(size)  # one grid for all the seeds: what it kept must not leak
            for seed in SEEDS:
                boxes = _random_boxes(seed)
                with self.subTest(cell_size=size, seed=seed):
                    self.assertEqual(_pairs(grid, boxes), _brute_force(boxes))
```

- 5 tamanhos de célula × 20 sementes = 100 cenas, cada uma com 60 caixas. Em todas, a lista de pares tem de ser **igual** à do ciclo duplo: os mesmos pares, sem nenhum a mais nem a menos, e pela mesma ordem.
- A mesma grelha serve as 20 sementes de cada tamanho. A grelha guarda as listas das células de uma vez para a outra; se se esquecesse de as esvaziar, sobravam caixas da cena anterior, e o teste apanhava-o.
- `subTest` diz qual cena falhou, sem parar nas outras ([bases: Testes com unittest](../../bases.md#testes-com-unittest)).
- `test_clear_forgets_the_boxes`: depois do `clear`, uma caixa sozinha não forma par com as que lá estavam.
- `test_the_occupied_cells_are_those_the_boxes_cover`: uma caixa de x −5 a 12 cobre as colunas −1, 0 e 1 da linha 0; outra, pequena, a célula (3, 3). É o que o modo de debug desenha.

### `ShapeBoxTest`: a caixa de cada forma

**Problema:** a AABB (P6 pp.6–8) tem de conter a forma toda, senão a grelha perde pares que se tocam.

- `test_a_circle_is_boxed_by_its_radius`: um círculo de raio 3 em (10, 20) tem a caixa de 7 a 13 e de 17 a 23, mais a margem.
- `test_a_turned_polygon_is_boxed_by_its_turned_corners`: um quadrado de lado 2 rodado 45° vira um losango, e a caixa cresce para √2 de cada lado. Prova que a caixa usa os cantos já rodados.
- `test_a_compound_is_boxed_by_its_hull`: o L usa a caixa do seu convex hull, de 0 a 6 nos dois eixos.
- `test_the_reach_grows_the_box_on_every_side`: com `reach` 5, a caixa de um círculo de raio 1 vai de −6 a 6. É a caixa alargada da deteção contínua.
- `BOX_MARGIN` é a margem de arredondamento: um milionésimo de unidade à volta de cada caixa, para dois corpos encostados nunca ficarem de fora por um erro de arredondamento.

### `WorldBroadPhaseTest`: o mundo com a grelha

**Problema:** o mais importante: provar que a física dá os mesmos choques de antes da grelha.

```python
    def test_the_world_finds_every_contact_in_the_order_of_a_double_loop(self) -> None:
        for seed in SEEDS:
            world = _random_world(seed)
            bodies = list(world.bodies)
            expected = []
            for i, a in enumerate(bodies):
                for b in bodies[i + 1:]:
                    hit = None if a.is_static and b.is_static else collide(a, b)
                    if hit is not None:
                        expected.append((a, b, hit))
            with self.subTest(seed=seed):
                self.assertGreater(len(expected), 0)
                contacts = world.step(STEP)
                self.assertEqual([(c.a, c.b) for c in contacts], [(a, b) for a, b, _ in expected])
                for contact, (_, _, hit) in zip(contacts, expected):
                    self.assertEqual((contact.normal_x, contact.normal_y, contact.depth), hit)
```

- `_random_world` espalha 40 corpos parados num quadrado de 300: círculos e retângulos rodados, alguns paredes. Ficam sobrepostos uns aos outros, por isso há contactos.
- O `expected` é o que o mundo antigo fazia: o ciclo duplo com o `collide` (a narrow phase) a cada par que não seja de duas paredes.
- O `assertGreater` garante que a cena tem contactos; um teste que compara duas listas vazias não provava nada.
- Compara-se a lista de contactos do `step`: os mesmos pares, pela mesma ordem, com a mesma normal e a mesma profundidade, número a número. A ordem conta porque os impulsos se aplicam um a um, e cada um muda as velocidades para o seguinte.
- `test_a_bullet_does_not_pass_through_a_wall_ten_cells_away`: uma bala anda 100 por passo, e a parede está a 90, a mais de uma célula de distância. A caixa da bala cresce o que ela anda no passo, por isso a grelha junta-as, e a deteção contínua (P6 pp.17–18) para a bala antes da parede.
- `test_two_bullets_meeting_head_on_stop_at_their_impact`: duas balas de frente, a 150 uma da outra, não se atravessam. As duas caixas crescem, e cada bala para no seu time of impact.

## Matéria usada

| Tópico | Slides | Nos testes |
|---|---|---|
| Broad phase, O(n²) contra a grelha | P6 pp.4–5 | `_brute_force` contra a `UniformGrid`, em 100 cenas |
| AABB | P6 pp.6–8 | `ShapeBoxTest`; os casos pequenos de sobreposição |
| Grelha uniforme | P6 pp.4–8 | o par em muitas células, as coordenadas negativas, as células ocupadas |
| Narrow phase | P6 p.9 | o `collide` da referência, em `WorldBroadPhaseTest` |
| Deteção contínua | P6 pp.17–18 | as duas balas |

Fora dos slides: o teste por referência (comparar o rápido com o lento e seguro), `subTest`, sementes fixas, a margem de arredondamento.

## O que dizer na defesa

- "Testamos a grelha contra o ciclo duplo, que é lento mas obviamente certo: em 100 cenas ao acaso, com células de 1 a 1000, os pares são os mesmos e pela mesma ordem."
- "No mundo, os contactos com a grelha são iguais aos do ciclo duplo número a número, e as balas rápidas continuam a não atravessar paredes, porque a caixa cresce o que o corpo anda no passo."

## Perguntas que o docente pode fazer

1. **Como sabem que a grelha não perde pares?** Comparamos com o ciclo duplo em 100 cenas ao acaso, com tamanhos de célula muito diferentes. Tem de dar exatamente a mesma lista.
2. **Porque testam células de 1 e de 1000, se o jogo usa 64?** São os extremos: com 1, cada caixa cai em muitas células e um par aparece em muitas; com 1000, está tudo na mesma célula. Se as regras estão certas nos extremos, estão no meio.
3. **Porque é que a ordem dos pares importa?** Os choques resolvem-se um a um, e cada impulso muda as velocidades para o seguinte. Com a mesma ordem, a física dá os mesmos números de antes.
4. **E a deteção contínua?** A caixa de cada corpo cresce o que ele anda no passo. Uma bala a 100 por passo tem uma caixa que chega à parede a 90, e é parada a tempo.
