# `party/physics/broadphase.py`

**Em resumo:** antes de perguntar se duas peças se tocam, convém deitar fora depressa os pares que estão longe um do outro. Este ficheiro põe uma caixa à volta de cada peça e arruma as caixas numa grelha, como as casas de um tabuleiro de xadrez. Só se comparam peças que caem na mesma casa. Com mil bolas espalhadas, isto troca meio milhão de comparações por umas poucas centenas.

## A ideia, sem código

Pensa em procurar, numa cidade, quem está a menos de um metro de quem. Comparar cada pessoa com todas as outras demora uma eternidade. É mais rápido dividir a cidade em quarteirões e comparar só quem está no mesmo quarteirão. Quem está em quarteirões diferentes não pode estar a um metro.

A física faz o mesmo, em dois passos:

1. **A caixa (AABB).** À volta de cada peça desenha-se o retângulo mais pequeno, com os lados na horizontal e na vertical, que a cobre toda. Comparar duas caixas é barato: quatro comparações de números. Se as caixas não se tocam, as peças também não.
2. **A grelha.** O chão divide-se em quadrados iguais, as **células**. Cada caixa entra em todas as células que cobre. Só se comparam caixas que partilham uma célula.

Os pares que sobram vão para a **narrow phase** (`collision.md`), que diz se as peças se tocam mesmo. Esta divisão em duas fases é a da P6 pp.4–5: a **broad phase** (fase larga) deita fora o que não pode tocar-se, e a narrow phase (fase fina) confirma o resto.

Há um cuidado: duas caixas grandes podem partilhar várias células. Esse par tem de aparecer uma vez só. A solução é escolher uma célula "dona" do par, sem guardar uma lista dos pares já vistos (está em `find_pairs`, abaixo).

## O código, bloco a bloco

### Importações e constantes

**Problema:** a grelha precisa das formas, para calcular as caixas, e de duas constantes com nome.

```python
import math
from collections.abc import Iterator, Sequence

from party.physics.body import Circle, Compound, Shape

BOX_MARGIN: float = 1e-6  # world units round every shape's box: rounding must never drop a pair that touches
CELL_STRIDE: int = 1 << 32  # one cell row in a cell's number: rows never mix while |column| < 2**31
```

- `Circle`, `Compound` e `Shape` são as formas de `body.md`. A caixa de cada uma calcula-se de maneira diferente (`add_shape`, abaixo).
- `Iterator` é "algo que se percorre uma vez com `for`"; `Sequence`, "algo que se lê por índice" ([bases: Variáveis e type hints](../../../bases.md#variáveis-e-type-hints)).
- `BOX_MARGIN`: cada caixa cresce um milionésimo de unidade para cada lado. As contas com vírgula arredondam. Sem margem, duas peças que mal se tocam podiam ficar com caixas a um arredondamento de distância, e o par perdia-se. Um par a mais não faz mal, porque a narrow phase confirma. Um par a menos era um choque que não acontecia.
- `CELL_STRIDE`: cada célula tem um número, `linha × CELL_STRIDE + coluna`. É como numerar as casas de uma rua com o andar à frente: a casa 3 do andar 2 é a 2003, se nenhum andar tiver mais de 1000 casas. Com 2³², as linhas nunca se misturam, a não ser que uma coluna passe dos 2 mil milhões. `1 << 32` é 2 elevado a 32.

### `UniformGrid`: a grelha e as suas listas

**Problema:** guardar as caixas e as células sem criar listas novas em cada passo da física.

```python
class UniformGrid:
    """Uniform grid (P6 pp.4-8). The space is cut into square cells of the same size. Each box
    (AABB, P6 pp.6-8) goes into every cell it covers, and only boxes that share a cell are tested
    against each other. With small things spread out, that is about O(n) instead of O(n²).

    It knows boxes, not bodies: the world adds its bodies' shapes with `add_shape`, and arrays of
    drops can add plain boxes with `add`. The boxes and the cells' lists are reused from one
    `find_pairs` to the next, so a step makes no new lists. The cells it has ever used are kept,
    which is fine in an arena."""

    __slots__ = (
        "_cell_size", "_count", "_min_x", "_min_y", "_max_x", "_max_y",
        "_cells", "_used", "_used_x", "_used_y", "_keys", "_first", "_second",
    )

    def __init__(self, cell_size: float) -> None:
        if not (math.isfinite(cell_size) and cell_size > 0):
            raise ValueError(f"cell size must be positive and finite, got {cell_size}")
        self._cell_size: float = cell_size
        self._count: int = 0
        self._min_x: list[float] = []
        self._min_y: list[float] = []
        self._max_x: list[float] = []
        self._max_y: list[float] = []
        self._cells: dict[int, list[int]] = {}  # cell number -> the boxes in it, by index
        self._used: list[int] = []  # the cells with boxes in them now, and their columns and rows
        self._used_x: list[int] = []
        self._used_y: list[int] = []
        self._keys: list[int] = []  # each pair as first × count + second, to sort them
        self._first: list[int] = []
        self._second: list[int] = []
```

- **Uniforme** quer dizer que as células são todas do mesmo tamanho. A alternativa são árvores (quadtree), com células que se dividem onde há muita coisa; ficaram de lado (abaixo, "Porquê assim").
- O tamanho da célula tem de ser positivo e finito. Com 0, cada caixa caía em infinitas células.
- As caixas guardam-se em **quatro listas paralelas**, uma por número (mínimo x, mínimo y, máximo x, máximo y), e não num objeto por caixa. A caixa 7 é `_min_x[7]`, `_min_y[7]`, e assim por diante. É o mesmo arranjo das gotas da Pinta (P9, ECS e data oriented design), e assim as gotas, que vivem em arrays, podiam entrar na grelha sem virar objetos. Acabaram por não a usar (nota do ADR 0044).
- `_cells` é um dicionário do número da célula para a lista das caixas que lá estão ([bases: Variáveis e type hints](../../../bases.md#variáveis-e-type-hints)). Só existem as células que alguma vez tiveram caixas. Numa arena isso é um número fixo. Num mundo infinito crescia sempre; não é o nosso caso.
- `_used`, `_used_x` e `_used_y` dizem que células têm caixas agora, com a coluna e a linha de cada uma. Servem para esvaziar só essas no passo seguinte, e para o modo de debug as desenhar.
- `_keys`, `_first` e `_second` são para os pares (abaixo).
- Todas as listas se criam uma vez e reutilizam-se. É a regra do `CLAUDE.md`: nos caminhos quentes não se criam objetos a cada frame.

### As propriedades: ler sem mexer

**Problema:** o mundo e o modo de debug precisam de ler as caixas e os pares, mas não de os alterar.

```python
    @property
    def count(self) -> int:
        """How many boxes there are; `min_x` and the others may hold old ones past this."""
        return self._count

    @property
    def min_x(self) -> Sequence[float]:
        return self._min_x

    @property
    def min_y(self) -> Sequence[float]:
        return self._min_y

    @property
    def max_x(self) -> Sequence[float]:
        return self._max_x

    @property
    def max_y(self) -> Sequence[float]:
        return self._max_y

    @property
    def first(self) -> Sequence[int]:
        """The first box of each pair the last `find_pairs` found; `second` has the other."""
        return self._first
```

- Devolvem as listas internas sem as copiar, com o tipo `Sequence`, que não deixa chamar `append` ([bases: Classes e objetos](../../../bases.md#classes-e-objetos)).
- O par número k é `first[k]` com `second[k]`.
- `count` diz quantas caixas valem. As listas podem ter caixas antigas depois disso, porque o `clear` não as apaga (abaixo).

### `clear` e `add`: pôr caixas

**Problema:** voltar a encher a grelha a cada passo sem criar listas novas.

```python
    def clear(self) -> None:
        """Forget the boxes; the next one added is box 0 again."""
        self._count = 0

    def add(self, min_x: float, min_y: float, max_x: float, max_y: float) -> int:
        """Adds a box and returns its index: 0 for the first after `clear`, then 1, 2, ..."""
        if not (min_x <= max_x and min_y <= max_y):  # also false for a NaN
            raise ValueError(f"box must have min <= max, got ({min_x}, {min_y}, {max_x}, {max_y})")
        index = self._count
        if index == len(self._min_x):
            self._min_x.append(min_x)
            self._min_y.append(min_y)
            self._max_x.append(max_x)
            self._max_y.append(max_y)
        else:
            self._min_x[index] = min_x
            self._min_y[index] = min_y
            self._max_x[index] = max_x
            self._max_y[index] = max_y
        self._count = index + 1
        return index
```

- O `clear` não esvazia as listas: só põe o contador a 0. As caixas seguintes escrevem por cima das antigas. As listas só crescem quando há mais caixas do que alguma vez houve.
- Uma caixa ao contrário (mínimo maior do que o máximo) é erro. O NaN ("não é um número") também: qualquer comparação com NaN dá falso, por isso o mesmo `if` apanha-o.
- Devolve o índice da caixa. É por ele que os pares se dizem: o par (2, 5) é a caixa 2 com a caixa 5.

### `add_shape`: a caixa de uma forma

**Problema:** calcular a AABB de um círculo, de um polígono rodado ou de uma peça côncava, e alargá-la para a deteção contínua.

```python
    def add_shape(self, shape: Shape, x: float, y: float, angle: float, reach: float) -> int:
        margin = reach + BOX_MARGIN
        if isinstance(shape, Circle):
            half = shape.radius + margin
            return self.add(x - half, y - half, x + half, y + half)
        points = shape.hull.points if isinstance(shape, Compound) else shape.points
        cos, sin = math.cos(angle), math.sin(angle)
        low_x = low_y = math.inf
        high_x = high_y = -math.inf
        for local_x, local_y in points:
            corner_x = local_x * cos - local_y * sin  # the same turn as outline.place
            corner_y = local_x * sin + local_y * cos
            low_x = min(low_x, corner_x)
            high_x = max(high_x, corner_x)
            low_y = min(low_y, corner_y)
            high_y = max(high_y, corner_y)
        return self.add(x + low_x - margin, y + low_y - margin, x + high_x + margin, y + high_y + margin)
```

- **AABB** quer dizer *axis-aligned bounding box*: a caixa mais pequena com os lados alinhados com os eixos x e y que contém a forma (P6 pp.6–8). "Alinhada com os eixos" é o que a torna barata: duas caixas tocam-se se se tocam em x e em y, quatro comparações.
- **Círculo:** o centro mais e menos o raio, nos dois eixos.
- **Polígono:** roda-se cada canto pelo ângulo do corpo (a rotação 2D de `outline.md`) e guarda-se o menor e o maior x e y. O seno e o cosseno calculam-se uma vez.
- **Peça côncava** (o L): usa-se o fecho convexo, o *hull* (`body.md`). Contém todas as partes, por isso a caixa dele contém a peça toda.
- `reach` alarga a caixa para todos os lados. O mundo dá aqui quanto o corpo pode andar neste passo (velocidade × dt), para a deteção contínua: a caixa cobre todos os sítios onde o corpo pode estar durante o passo (`world.md`, `_find_impacts`). Para procurar contactos, dá 0.
- A caixa de um polígono rodado é maior do que o polígono: um quadrado rodado 45° tem uma caixa com o dobro da área. Não faz mal, porque a narrow phase confirma.

### `find_pairs`: os pares que se tocam, cada um uma vez

**Problema:** encontrar todos os pares de caixas que se sobrepõem, só comparando caixas da mesma célula, sem repetir pares e pela ordem de um ciclo duplo.

```python
    def find_pairs(self) -> int:
        self._fill_cells()
        size = self._cell_size
        min_x, min_y, max_x, max_y = self._min_x, self._min_y, self._max_x, self._max_y
        count = self._count
        keys = self._keys
        keys.clear()
        cells = self._cells
        for key, column, row in zip(self._used, self._used_x, self._used_y):
            members = cells[key]
            size_here = len(members)
            for p in range(size_here - 1):
                i = members[p]
                i_min_x, i_min_y, i_max_x, i_max_y = min_x[i], min_y[i], max_x[i], max_y[i]
                for q in range(p + 1, size_here):
                    j = members[q]
                    if not (i_min_x <= max_x[j] and min_x[j] <= i_max_x
                            and i_min_y <= max_y[j] and min_y[j] <= i_max_y):
                        continue
                    if (math.floor(max(i_min_x, min_x[j]) / size) != column
                            or math.floor(max(i_min_y, min_y[j]) / size) != row):
                        continue  # this pair is kept in another cell
                    keys.append(i * count + j)  # members go in by index, so i < j
        keys.sort()
        first, second = self._first, self._second
        first.clear()
        second.clear()
        for key in keys:
            first.append(key // count)
            second.append(key % count)
        return len(keys)
```

Linha a linha:

- Primeiro enche as células (`_fill_cells`, abaixo).
- Depois, em cada célula ocupada, compara todos os pares de caixas que lá estão, como o ciclo duplo do mundo, mas só dentro da célula. Uma célula com uma caixa só não dá nenhum par.
- **O teste das caixas:** sobrepõem-se se, em x, cada uma começa antes de a outra acabar, e o mesmo em y. Com `<=`, caixas que só se encostam também contam. A narrow phase decide depois.
- **Um par, uma célula.** Duas caixas que se sobrepõem partilham todas as células da zona onde se sobrepõem. O canto de cima à esquerda dessa zona é (o maior dos dois mínimos x, o maior dos dois mínimos y). Esse canto cai numa célula só, e é nessa que o par fica. Nas outras células, o `continue` salta-o. Assim, cada par aparece uma vez, sem guardar um conjunto dos pares já vistos. A ideia não vem dos slides.
- **A ordem.** Cada par guarda-se como um número só, `i × count + j`. Com 10 caixas, o par (2, 5) é 25 e o (3, 1)... nunca aparece, porque as caixas entram nas células por ordem de índice e `i` é sempre menor do que `j`. Ordenar estes números dá os pares pela ordem de um ciclo duplo: primeiro todos os do 0, depois os do 1, e assim por diante. Depois separa-se cada número outra vez em `i` (divisão inteira, `//`) e `j` (resto, `%`).
- **Porque é que a ordem importa?** O mundo resolve os choques um a um, e cada impulso muda as velocidades para o seguinte. Com outra ordem, os resultados mudavam um pouco. Com esta, o mundo com grelha dá exatamente os mesmos números que o mundo que testava todos os pares (teste `test_the_world_finds_every_contact_in_the_order_of_a_double_loop`). Também é o que mantém a rede determinista: o anfitrião simula sempre da mesma maneira.
- Ordenar custa k × log k para k pares, que são poucos. Comparado com os pares que a grelha poupa, não se nota (ver Números).

### `occupied_cells`: para o modo de debug

**Problema:** o modo de debug quer desenhar as células onde há caixas.

```python
    def occupied_cells(self) -> Iterator[tuple[int, int]]:
        return zip(self._used_x, self._used_y)
```

- Devolve a coluna e a linha de cada célula ocupada. A célula (c, r) vai de c × tamanho a (c + 1) × tamanho em x, e o mesmo em y com r. O `zip` percorre as duas listas lado a lado sem criar uma lista nova.

### `_fill_cells`: pôr cada caixa nas suas células

**Problema:** saber que células cada caixa cobre e pô-la em todas, reaproveitando as listas do passo anterior.

```python
    def _fill_cells(self) -> None:
        cells = self._cells
        for key in self._used:
            cells[key].clear()
        used, used_x, used_y = self._used, self._used_x, self._used_y
        used.clear()
        used_x.clear()
        used_y.clear()
        size = self._cell_size
        min_x, min_y, max_x, max_y = self._min_x, self._min_y, self._max_x, self._max_y
        for index in range(self._count):
            first_column = math.floor(min_x[index] / size)
            last_column = math.floor(max_x[index] / size)
            for row in range(math.floor(min_y[index] / size), math.floor(max_y[index] / size) + 1):
                for column in range(first_column, last_column + 1):
                    key = row * CELL_STRIDE + column
                    members = cells.get(key)
                    if members is None:
                        members = cells[key] = []
                    if not members:
                        used.append(key)
                        used_x.append(column)
                        used_y.append(row)
                    members.append(index)
```

- Primeiro esvazia só as células usadas no passo anterior, não o dicionário todo.
- A coluna de um ponto é `floor(x / tamanho)`: com células de 64, x = 100 está na coluna 1, x = −10 na coluna −1. O `floor` arredonda para baixo, também nos negativos; o `int()` arredondava −0,2 para 0 e juntava duas colunas.
- A caixa cobre as colunas da do mínimo x à do máximo x, e o mesmo nas linhas. Entra em cada uma dessas células.
- Uma célula que nunca foi usada ganha uma lista nova, uma vez. Daí em diante reutiliza-se.
- Uma célula que estava vazia e recebe a primeira caixa entra na lista das usadas.
- As caixas entram por ordem de índice, por isso cada célula tem os índices por ordem. É isso que garante `i < j` em `find_pairs`.

## Porquê assim, e o que ficou de fora

- **Grelha uniforme, e não quadtree nem sweep and prune.** A quadtree divide as células onde há muita coisa; o sweep and prune ordena as caixas por x e percorre-as. As duas são boas quando as peças têm tamanhos muito diferentes ou se juntam num canto. A escolha pensou nas gotas da Pinta, todas do mesmo tamanho e espalhadas pela arena, que é o caso ideal da grelha. As gotas acabaram por ficar fora do mundo da física, em arrays, sem passar pela grelha (nota do ADR 0044): a grelha serve os corpos do mundo nos três minijogos e o debug do hóquei. E a grelha é a da P6.
- **Caixas em arrays, e não um objeto por caixa.** Para não criar objetos em cada passo (P9, data oriented design). Pensou-se também nas gotas da Pinta, que vivem em arrays, mas não chegaram a entrar na grelha (nota do ADR 0044).
- **Uma célula dona por par, e não um conjunto de pares vistos.** O conjunto criava um tuplo por par e por célula em cada passo; a célula dona não cria nada.
- **Pares ordenados.** Para o resultado ser igual ao de testar todos os pares, choque a choque (ADR 0044).
- **O tamanho da célula** está no `world.py` (`CELL_SIZE`, 64) e mediu-se com `tools/measure_broadphase.py` (números em [`p06_fisica.md`](../../../p06_fisica.md#números-1)).

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Broad phase e narrow phase | P6 pp.4–5 | `UniformGrid.find_pairs` dá os pares; `collide` (em `collision.py`) confirma |
| AABB | P6 pp.6–8 | `add_shape`, o teste das caixas em `find_pairs` |
| Grelha uniforme | P6 pp.4–8 | `_fill_cells`, `find_pairs` |
| Dados em arrays (data oriented design) | P9 pp.7–8 | as quatro listas paralelas das caixas |

Fora dos slides: a célula dona de cada par, a ordenação dos pares pelo número `i × count + j`, a margem de arredondamento, numerar as células com `CELL_STRIDE`, alargar a caixa pelo caminho do passo para a deteção contínua.

## O que dizer na defesa

- "A broad phase põe uma AABB à volta de cada corpo e arruma-as numa grelha uniforme. Só os corpos que partilham uma célula chegam à narrow phase, por isso com corpos pequenos e espalhados o custo passa de O(n²) para perto de O(n)."
- "Um par que partilha várias células conta só na célula do canto onde as caixas começam a sobrepor-se. Assim não há pares repetidos e não se cria nenhum objeto para os lembrar."
- "Os pares saem pela ordem de um ciclo duplo, e por isso a física com grelha dá exatamente os mesmos resultados que a física que testava todos os pares. Há um teste que o verifica."

## Perguntas que o docente pode fazer

1. **O que é uma AABB?** A caixa mais pequena, com os lados paralelos aos eixos, que contém a forma. Duas AABB tocam-se se se sobrepõem em x e em y: quatro comparações.
2. **Porque é que a broad phase pode dar pares que não se tocam?** Porque as caixas são maiores do que as formas: os cantos da caixa de um círculo estão vazios. Não faz mal, a narrow phase confirma. O contrário, perder um par, era um erro, e por isso há a margem de arredondamento.
3. **Como evitam testar o mesmo par em duas células?** Cada par só conta na célula onde está o canto de cima à esquerda da zona em que as caixas se sobrepõem.
4. **Qual é a complexidade?** Encher a grelha é O(n) se cada caixa cobrir poucas células. Os pares dependem de quantas caixas há por célula: com peças pequenas e espalhadas, são poucas, e o total fica perto de O(n). No pior caso, tudo na mesma célula, volta a O(n²).
5. **Como escolheram o tamanho da célula?** Medindo. Células muito pequenas põem cada caixa em muitas células; muito grandes juntam caixas que estão longe. Os números estão em [`p06_fisica.md`](../../../p06_fisica.md#números-1).
6. **Porque é que a grelha não conhece corpos?** Foi pensada para servir também as gotas da Pinta, que vivem em arrays e não são `Body`: quem tem corpos usa o `add_shape`, quem tem arrays usa o `add`. As gotas acabaram por não passar pela grelha (nota do ADR 0044). Hoje, no jogo, só se chama o `add_shape`, no mundo da física e no debug do hóquei, e ele acaba no `add`.
7. **O que acontece a uma peça fora da arena?** Entra na célula dela como as outras. As células são contadas a partir de (0, 0) para os dois lados, também com números negativos.
