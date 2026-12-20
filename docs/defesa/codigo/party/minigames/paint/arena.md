# `party/minigames/paint/arena.py`

**Em resumo:** desenha a arena da Pinta a partir de um número, a semente. A arena tem blocos retangulares onde os jogadores não passam e que não se pintam. O mesmo número dá sempre a mesma arena, em qualquer computador, por isso, para os dois PCs jogarem na mesma arena, basta mandar esse número.

## A ideia, sem código

Pensa numa receita de bolo com um código no topo: «receita 5». Quem tiver o mesmo livro faz exatamente o mesmo bolo, sem precisar de ver o bolo. Aqui, o livro é o gerador de números ao calhas do Python, o código é a semente, e o bolo é a arena. Dois PCs com o mesmo código e a mesma semente fazem a mesma arena.

Isto chama-se **geração procedural** (PCG, *procedural content generation*, P10): o conteúdo do jogo sai de um programa e de uma semente, e não é desenhado à mão.

## O código, bloco a bloco

### O lado das casas, as medidas da arena e as partidas

**Problema:** o chão tem de encher a janela, mas é uma grelha com um número fixo de casas, 40 × 30 (`state.py`). O que se ajusta é o lado de cada casa, e há janelas em que a conta não dá certo.

```python
def cell_size(width: int, height: int) -> float:
    ...
    size, left_over = divmod(width, COLUMNS)
    if size < 1 or left_over or size * ROWS != height:
        raise ValueError(f"a {COLUMNS} x {ROWS} grid has no square cells of whole pixels in a {width} x {height} window")
    return float(size)


CELL_SIZE: float = cell_size(WINDOW_WIDTH, WINDOW_HEIGHT)  # world units per cell of the floor's grid: 20
```

- **Porque é a casa que muda, e não o número de casas.** O número de casas é o formato do estado: um byte por casa, 1200 bytes, que vão pela rede ([`state.md`](state.md)). Se a janela mudasse o número de casas, mudava a mensagem; com 80 × 60 casas, o chão inteiro tinha 4800 bytes e já não cabia num datagrama de 1472 ([`codec.md`](codec.md)). Por isso a janela muda só o lado da casa, e os bytes ficam.
- **`divmod(width, COLUMNS)`** dá duas respostas de uma vez: quantas vezes o 40 cabe na largura e quanto sobra. `divmod(800, 40)` dá `(20, 0)`: casas de 20, e não sobra nada.
- **As três condições do `if`.** O jogo para se as casas tiverem 0 de lado (`size < 1`), se sobrarem píxeis à direita (`left_over`), ou se as 30 filas não derem a altura (`size * ROWS != height`), porque aí as casas não seriam quadradas. Passo a passo:

| Janela | `divmod(largura, 40)` | 30 filas × lado | Resultado |
|---|---|---|---|
| 800 × 600 | (20, 0) | 30 × 20 = 600 | casas de 20 |
| 1000 × 750 | (25, 0) | 30 × 25 = 750 | casas de 25 |
| 1000 × 600 | (25, 0) | 30 × 25 = 750, não 600 | `ValueError`: as casas não saíam quadradas |
| 810 × 600 | (20, 10) | — | `ValueError`: sobravam 10 píxeis, uma faixa sem casas |
| 0 × 0 | (0, 0) | — | `ValueError`: casas sem lado |

- **Parar ao carregar** (`raise ValueError`): a função corre quando o ficheiro se importa, ao abrir o jogo. Uma janela errada aparece logo, com a mensagem a dizer porquê, e não a meio de uma partida, com o chão cortado. É o mesmo que o `check_spots` faz a um pick-up fora do chão ([`simulation.md`](simulation.md)). Os píxeis têm de ser inteiros porque o desenho faz um quadrado de imagem por casa, com `int(CELL_SIZE)` píxeis de lado ([`renderer.md`](renderer.md)).
- **A alternativa que ficou de lado:** deixar a casa com 20 e verificar só que 40 × 20 dá a janela. Também parava o jogo numa janela errada, mas parava em todas as janelas diferentes de 800 × 600, até alguém mudar o 20 à mão. Assim, a Pinta acompanha a janela sempre que a conta dá.

**Problema:** o gerador precisa de saber o tamanho da arena e onde os jogadores começam, e o `simulation.py`, que importa o gerador, também.

```python
ARENA_WIDTH: float = COLUMNS * CELL_SIZE  # the window's: the floor fills it
ARENA_HEIGHT: float = ROWS * CELL_SIZE
START: tuple[tuple[float, float, float], tuple[float, float, float]] = (
    (ARENA_WIDTH / 4, ARENA_HEIGHT / 2, 0.0),
    (ARENA_WIDTH * 3 / 4, ARENA_HEIGHT / 2, math.pi),
)
```

- **A arena sai da grelha:** 40 casas de 20 dão 800, e 30 dão 600. Com a verificação do `cell_size`, isto é sempre o tamanho da janela ([`core/window.md`](../../core/window.md)), a mesma dos três minijogos.
- **`START`:** o lugar 0 começa a um quarto da largura, a apontar para a direita; o 1 a três quartos, a apontar para a esquerda (π radianos).
- Estavam no `simulation.py` até à #30. Passaram para aqui porque o `simulation.py` importa este ficheiro; se este importasse o `simulation.py`, os dois ficavam à espera um do outro (importação circular). O `simulation.py` importa-os daqui, e quem os lia de lá continua a lê-los.

### As regras do gerador

**Problema:** os blocos têm de deixar o jogo justo e jogável: os dois lados iguais, nenhum canto fechado e nada em cima de quem começa ou das marcas.

```python
BLOCKS_PER_SIDE: int = 3  # each one has its mirror on the other side
MIN_BLOCK_CELLS: int = 2  # a block's width or height, in cells
MAX_BLOCK_CELLS: int = 4
MIN_GAP: int = 2  # cells between two blocks, and between a block and an edge: 40 units, wider than a player
CLEARANCE: float = 60.0  # world units from a block to a start or a pick-up spot: room for a player to stand
MAX_TRIES: int = 200  # blocks tried for one side; a seed that places fewer has fewer blocks, the same every time
HALF_COLUMNS: int = COLUMNS // 2  # the mirror runs between columns HALF_COLUMNS - 1 and HALF_COLUMNS
```

- **Seis blocos**, três de cada lado, cada um de 2 a 4 casas de largura e de altura.
- **`MIN_GAP`, 2 casas (40 unidades):** entre dois blocos e entre um bloco e a borda. O jogador tem 36 de diâmetro, por isso passa sempre. Com folgas destas entre retângulos, nenhum conjunto de blocos fecha uma parte do chão: não é preciso procurar caminhos para o confirmar (um teste confirma-o na mesma).
- **`CLEARANCE`, 60 unidades:** a distância mínima de um bloco a uma partida ou a uma marca. Um jogador (raio 18) cabe lá sem tocar no bloco.
- **`MAX_TRIES`:** um limite de tentativas, para o ciclo acabar sempre. Como as tentativas vêm da semente, uma semente que não consiga pôr os três blocos dá sempre a mesma arena com menos. Nas 200 sementes dos testes, todas põem os três.
- A semente vai de `OPEN_SEED` (0) a `MAX_SEED` (2³²−1), os números que cabem nos 4 bytes do estado. Estão no `state.py`, que é quem a leva pela rede ([`state.md`](state.md)).

### `Block`: um retângulo de casas

**Problema:** o gerador tem de guardar cada retângulo e de saber se está longe de outro, onde fica o seu espelho e a que distância está um ponto; um `Block` guarda os quatro números e responde a isto.

```python
@dataclass(frozen=True, slots=True)
class Block:
    column: int
    row: int
    width: int
    height: int

    def mirrored(self) -> "Block":
        return Block(COLUMNS - self.column - self.width, self.row, self.width, self.height)

    def apart_from(self, other: "Block") -> bool:
        return (
            self.column + self.width + MIN_GAP <= other.column
            or other.column + other.width + MIN_GAP <= self.column
            or self.row + self.height + MIN_GAP <= other.row
            or other.row + other.height + MIN_GAP <= self.row
        )

    def distance_to(self, x: float, y: float) -> float:
        left, top = self.column * CELL_SIZE, self.row * CELL_SIZE
        dx = max(left - x, 0.0, x - (left + self.width * CELL_SIZE))
        dy = max(top - y, 0.0, y - (top + self.height * CELL_SIZE))
        return math.hypot(dx, dy)
```

- Um bloco é a casa do canto de cima à esquerda e o tamanho, em casas. `frozen=True`: não se muda depois de feito ([bases: Dataclasses](../../../../bases.md#dataclasses)).
- **`mirrored`:** o mesmo bloco do outro lado da linha do meio. A coluna nova é 40 − coluna − largura: um bloco que começa na coluna 13 com 4 de largura (colunas 13 a 16) fica nas colunas 23 a 26.
- **`apart_from`:** dois retângulos estão afastados se um acaba, mais a folga, antes de o outro começar, na horizontal ou na vertical. Basta um dos quatro casos.
- **`distance_to`:** a distância de um ponto ao retângulo. Em cada eixo, o `max` dá 0 se o ponto está entre as bordas, e senão a distância à borda mais perto. Dentro do bloco, dá 0.
- `"Block"` entre aspas: dentro da própria classe, o nome ainda não existe quando o Python lê a anotação.

### `Arena`: o que a semente dá

**Problema:** depois de gerada, a arena tem de guardar o que os outros precisam: os blocos, que casas estão tapadas e quantas se podem pintar; assim ninguém refaz estas contas.

```python
@dataclass(frozen=True, slots=True)
class Arena:
    seed: int
    blocks: tuple[Block, ...]
    blocked: bytes
    paintable: int
```

- **`blocked`:** um byte por casa, 1 debaixo de um bloco e 0 livre, na mesma ordem do chão do estado. A simulação e a IA perguntam-lhe uma casa com `blocked[cell]`, sem contas.
- **`paintable`:** quantas casas se podem pintar. A percentagem do marcador conta sobre estas ([`simulation.md`](simulation.md)).

### `generate_arena`: da semente à arena

**Problema:** a mesma semente tem de dar a mesma arena, sempre, e cumprir as regras de cima.

```python
def generate_arena(seed: int) -> Arena:
    if not 0 <= seed <= MAX_SEED:
        raise ValueError(f"a seed must be in [0, {MAX_SEED}], got {seed}")
    left: list[Block] = []
    if seed != OPEN_SEED:
        chance = random.Random(seed)
        for _ in range(MAX_TRIES):
            if len(left) == BLOCKS_PER_SIDE:
                break
            width = chance.randint(MIN_BLOCK_CELLS, MAX_BLOCK_CELLS)
            height = chance.randint(MIN_BLOCK_CELLS, MAX_BLOCK_CELLS)
            column = chance.randint(MIN_GAP, HALF_COLUMNS - MIN_GAP // 2 - width)
            row = chance.randint(MIN_GAP, ROWS - MIN_GAP - height)
            block = Block(column, row, width, height)
            if _clear(block) and all(block.apart_from(kept) for kept in left):
                left.append(block)
    blocks = tuple(left) + tuple(block.mirrored() for block in left)
    blocked = bytearray(CELLS)
    for block in blocks:
        for row in range(block.row, block.row + block.height):
            start = row * COLUMNS + block.column
            blocked[start:start + block.width] = b"\x01" * block.width
    return Arena(seed, blocks, bytes(blocked), CELLS - sum(blocked))
```

- **`random.Random(seed)`** é um gerador de números ao calhas só desta arena, começado pela semente. «Ao calhas» é uma sequência fixa: a mesma semente dá sempre os mesmos números, em qualquer PC com o mesmo Python. Não usa o gerador global do módulo `random`, que outras partes do programa também gastam: aí, a arena dependia do que mais se tivesse sorteado antes.
- **Tenta blocos para a metade da esquerda:** o tamanho e o sítio saem do gerador. A coluna mais à direita deixa meia folga até à linha do meio, para o bloco e o seu espelho ficarem a 2 casas um do outro.
- **Fica com os que cumprem as regras:** longe das partidas e das marcas (`_clear`) e afastados dos que já ficaram. Os outros deitam-se fora, e tenta-se outro.
- **Depois, o espelho:** cada bloco da esquerda ganha o seu par na direita. A arena fica igual para os dois lugares.
- **A semente 0 não tem blocos:** é o chão dos testes que já existiam, e um chão simples.
- No fim, o `blocked` faz-se pondo 1 nas casas de cada bloco, linha a linha, e a `Arena` leva o `paintable`, as casas que ficam sem bloco (`CELLS - sum(blocked)`). `b"\x01" * width` são `width` bytes com 1, e a fatia `blocked[start:start + width]` troca essas casas de uma vez.

## Números

Gerar uma arena custa cerca de 50 µs (o mais rápido de 5 corridas de 1000 sementes, a 2026-12-01). Faz-se uma vez por partida na simulação, e uma vez por semente no desenho e na IA.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| PCG: conteúdo gerado a partir de uma semente | P10 | `generate_arena`, com `random.Random(seed)` |
| Protocolo binário: só a semente viaja | P8 p.20 | a semente em 4 bytes, no estado ([`state.md`](state.md)) |

Fora dos slides: o gerador com semente do Python (`random.Random`), o espelho para a arena ser justa, a folga que dispensa procurar caminhos, a distância de um ponto a um retângulo, o lado das casas tirado da janela e verificado ao carregar.

## O que dizer na defesa

- "A arena da Pinta é gerada por semente, PCG da P10: um gerador de números ao calhas começado pela semente põe blocos retangulares, com regras (espelho, folgas, longe das partidas). A mesma semente dá a mesma arena em qualquer PC."
- "Por isso o estado só leva a semente, 4 bytes. O desenho e a IA geram a arena a partir dela, e os dois PCs veem a mesma sem nunca mandarem os blocos."

## Perguntas que o docente pode fazer

1. **Como é que dois PCs têm a mesma arena?** Os dois correm o mesmo código com a mesma semente. O `random.Random(seed)` dá a mesma sequência de números, e as regras são as mesmas, por isso os blocos são os mesmos.
2. **Porque não usam `random.randint` diretamente, do módulo?** Porque esse gerador é partilhado pelo programa todo. A arena dependia de quantos números se tinham sorteado antes, e deixava de ser fixa para cada semente.
3. **Como sabem que nenhum bloco fecha uma parte do chão?** Por construção: entre dois blocos, e entre um bloco e a borda, há sempre 2 casas, mais do que o jogador. Os testes confirmam-no em 200 sementes com um flood fill, que conta as casas a que se chega a partir de uma.
4. **Porque em espelho?** Para os dois lugares terem a mesma arena; senão, uma semente podia ajudar um dos dois.
5. **E se o gerador não conseguir pôr os blocos?** Ao fim de 200 tentativas para, e a arena fica com menos blocos. Como as tentativas vêm da semente, essa arena é sempre igual: continua fixa.
6. **E se eu mudar o tamanho da janela?** As casas mudam de lado: com 1000 × 750, ficam com 25. Se a janela não der casas quadradas de píxeis inteiros, como 1000 × 600, o jogo não arranca e o `ValueError` diz porquê. O número de casas não muda, porque é o formato do estado e da rede. Os sítios dos pick-ups (`shots.json`) estão em unidades fixas e não acompanham.

Testes: `tests/test_paint_arena.py`.
