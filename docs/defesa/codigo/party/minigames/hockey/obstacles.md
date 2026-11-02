# `party/minigames/hockey/obstacles.py` (e `obstacles.json`)

**Em resumo:** os obstáculos da pista do hóquei (o L e as barras rodadas) já não estão escritos no código: estão num ficheiro de texto, `obstacles.json`. O ficheiro diz que tipos de obstáculo existem (a forma, quanto saltam, a cor) e onde fica cada um. Este módulo lê o ficheiro quando o jogo arranca e recusa logo um ficheiro com erros. Para pôr um obstáculo novo, basta escrever umas linhas no ficheiro.

## A ideia, sem código

Pensa num catálogo de móveis e na planta de uma casa. O catálogo descreve cada modelo uma vez ("cadeira modelo A: 4 pernas, madeira, castanha"). A planta só diz "cadeira modelo A aqui, outra ali, rodada". Duas cadeiras do mesmo modelo não repetem a descrição: apontam para o mesmo modelo do catálogo.

É o padrão **Type Object** (P4 pp.30–31): uma classe de **tipo** (o modelo do catálogo, aqui `ObstacleType`) e uma classe de **objeto com tipo** (a cadeira na planta, aqui `Obstacle`), que guarda uma referência para o seu tipo. Cada instância do tipo é um tipo lógico diferente ("L", "barra"), sem precisar de uma classe Python para cada um.

## O ficheiro `obstacles.json`

**Problema:** descrever os tipos e a pista em dados, num formato que se lê e escreve à mão.

```json
{
  "types": {
    "l_piece": {
      "outline": [[0, 0], [20, 0], [20, 100], [80, 100], [80, 120], [0, 120]],
      "restitution": 1.0,
      "colour": [120, 130, 150]
    },
    "bar": {
      "outline": [[-50, -8], [50, -8], [50, 8], [-50, 8]],
      "restitution": 0.6,
      "colour": [150, 120, 100]
    }
  },
  "arena": [
    {"type": "l_piece", "x": 360, "y": 60, "angle": 0},
    {"type": "bar", "x": 330, "y": 470, "angle": 0.5},
    {"type": "bar", "x": 470, "y": 470, "angle": -0.5}
  ]
}
```

- **JSON** é um formato de texto para dados: dicionários entre `{}`, listas entre `[]`, números e texto entre aspas. O Python lê-o com o módulo `json`, da biblioteca padrão.
- `types` é o catálogo. O L é o contorno de um L com uma barra de 20 × 120 e um pé de 60 × 20, com a origem no canto de cima à esquerda (o y cresce para baixo, como no ecrã). A barra é um retângulo de 100 × 16, centrado.
- A restituição diz quanto o choque devolve (`body.md`): o L devolve tudo (1,0), as barras só 60%, por isso o disco perde velocidade a bater nelas.
- `arena` é a planta: o L a meio, por cima da linha do meio e acima do sítio onde o disco começa; e duas barras em baixo, uma em cada metade, rodadas meio radiano (~29°) em sentidos opostos, em V.
- Os ângulos estão em radianos, como em todo o código.

## O código, bloco a bloco

### Importações e constantes

**Problema:** o módulo precisa de ler JSON e ficheiros, das formas da física e dos limites para validar.

```python
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from party.physics.body import MAX_RESTITUTION, MIN_RESTITUTION, Compound, Point, Polygon
from party.physics.concave import convex_parts, make_compound

OBSTACLES_FILE: Path = Path(__file__).with_name("obstacles.json")
COLOUR_CHANNELS: int = 3  # red, green, blue
COLOUR_MAX: int = 255

Colour = tuple[int, int, int]
```

- `Path(__file__).with_name("obstacles.json")` é o ficheiro com esse nome na mesma pasta deste módulo. Assim encontra-se o ficheiro seja qual for a pasta de onde se corre o jogo.
- `Any` é o tipo "qualquer coisa": o que vem do JSON só se sabe o que é depois de verificado ([bases: Variáveis e type hints](../../../../bases.md#variáveis-e-type-hints)).
- Os limites da restituição vêm do `body.py`, para a validação ser a mesma.
- `Colour` passa a estar aqui, e o desenho e o debug importam-no daqui.

### `ObstacleType`: o tipo

**Problema:** guardar uma vez o que todos os obstáculos de um tipo partilham.

```python
@dataclass(frozen=True, slots=True)
class ObstacleType:
    """Type Object (P4 pp.30-31): one kind of obstacle, with what every obstacle of that kind
    shares: its outline, the shape the physics tests, how bouncy it is and its colour. Adding a
    kind is a few lines of JSON, not a new class."""

    name: str
    outline: tuple[Point, ...]
    shape: Polygon | Compound
    restitution: float
    colour: Colour
```

- É o **objeto tipo** do Type Object. Cada instância é um tipo: há uma para o L e uma para a barra.
- Guarda o contorno (para o desenho), a forma (para a física, já calculada), a restituição e a cor.
- `frozen=True`: um tipo não muda a meio do jogo, e por isso pode ser partilhado por vários obstáculos sem perigo ([bases: Dataclasses](../../../../bases.md#dataclasses)).

### `Obstacle`: o objeto com tipo

**Problema:** cada obstáculo na pista só precisa de dizer qual é o seu tipo e onde está.

```python
@dataclass(frozen=True, slots=True)
class Obstacle:
    """The typed object of Type Object (P4 pp.30-31): one obstacle in the arena. It points to its
    kind for everything shared and keeps only where it stands."""

    kind: ObstacleType
    x: float
    y: float
    angle: float
```

- É o **objeto com tipo**: guarda uma referência para o tipo (`kind`) e a posição e o ângulo. As duas barras apontam para o mesmo `ObstacleType`; o teste `test_obstacles_of_one_type_share_the_type_object` confirma-o com `assertIs`.
- O campo chama-se `kind`, e não `type`, porque `type` é um nome do próprio Python.

### `load_obstacles`: ler o ficheiro

**Problema:** transformar o texto do ficheiro em tipos e obstáculos, recusando já um ficheiro com erros.

```python
def load_obstacles(text: str) -> tuple[Obstacle, ...]:
    """Read the kinds and the arena from JSON text. A mistake in the file (an unknown kind, a
    missing field, a colour out of range, an outline that crosses itself) raises ValueError while
    loading, not a strange hit in the middle of a match."""
    data = json.loads(text)
    kinds = {name: _kind(name, fields) for name, fields in _field(data, "types").items()}
    obstacles: list[Obstacle] = []
    for placed in _field(data, "arena"):
        name = _field(placed, "type")
        if name not in kinds:
            raise ValueError(f"unknown obstacle type {name!r}")
        x, y, angle = (float(_field(placed, key)) for key in ("x", "y", "angle"))
        obstacles.append(Obstacle(kinds[name], x, y, angle))
    return tuple(obstacles)
```

- Recebe o texto, e não o caminho do ficheiro, para os testes lhe poderem dar JSON escrito no próprio teste.
- `json.loads` transforma o texto em dicionários e listas do Python. Texto mal escrito dá `JSONDecodeError`, que é um tipo de `ValueError`.
- Primeiro os tipos, num dicionário do nome para o `ObstacleType` (uma **compreensão de dicionário**, a forma curta de construir um dicionário com um ciclo). Depois cada obstáculo da pista, que vai buscar o seu tipo a esse dicionário: é aqui que dois obstáculos do mesmo tipo ficam a partilhar o mesmo objeto.
- Um tipo que não está no catálogo é erro, e diz qual.
- Devolve um tuplo, imutável: a pista não muda durante o jogo.

### `_kind`: um tipo

**Problema:** de um contorno escrito à mão, fazer a forma certa para a física e validar o resto.

```python
def _kind(name: str, fields: dict[str, Any]) -> ObstacleType:
    """One kind: a convex outline is a Polygon, a concave one a Compound of hull and parts."""
    outline = tuple((float(x), float(y)) for x, y in _field(fields, "outline"))
    parts = convex_parts(outline)
    shape: Polygon | Compound = Polygon(parts[0]) if len(parts) == 1 else make_compound(outline)
```

- O contorno passa a pares de floats.
- A decomposição convexa (`concave.md`) diz se o contorno é convexo: se der uma só parte, é um `Polygon`; se der mais, é um `Compound`, com o hull e as partes. Quem escreve o ficheiro não tem de dizer qual é: o código descobre.
- O `convex_parts` também recusa um contorno que se cruza a si próprio ou sem área.

```python
    restitution = float(_field(fields, "restitution"))
    if not MIN_RESTITUTION <= restitution <= MAX_RESTITUTION:
        raise ValueError(
            f"{name}: restitution must be in [{MIN_RESTITUTION}, {MAX_RESTITUTION}], got {restitution}"
        )
    colour = tuple(int(channel) for channel in _field(fields, "colour"))
    if len(colour) != COLOUR_CHANNELS or not all(0 <= channel <= COLOUR_MAX for channel in colour):
        raise ValueError(
            f"{name}: colour must be {COLOUR_CHANNELS} numbers in [0, {COLOUR_MAX}], got {colour}"
        )
    return ObstacleType(name, outline, shape, restitution, (colour[0], colour[1], colour[2]))
```

- A restituição tem de estar entre 0 e 1, como no `Body`. Verifica-se aqui para o erro dizer qual é o tipo errado.
- A cor tem de ser três números de 0 a 255 (vermelho, verde, azul).
- No fim, o tuplo da cor escreve-se com os três elementos à mão, para o verificador de tipos saber que são exatamente três.

### `_field` e `ARENA_OBSTACLES`

**Problema:** um campo em falta no ficheiro deve dar uma mensagem clara; e a pista lê-se uma vez.

```python
def _field(fields: dict[str, Any], key: str) -> Any:
    if key not in fields:
        raise ValueError(f"missing field {key!r}")
    return fields[key]


ARENA_OBSTACLES: tuple[Obstacle, ...] = load_obstacles(OBSTACLES_FILE.read_text(encoding="utf-8"))
```

- Sem o `_field`, um campo em falta dava `KeyError`, com uma mensagem menos clara e um tipo de erro diferente dos outros.
- `ARENA_OBSTACLES` lê o ficheiro quando o módulo é carregado, uma vez por execução. A simulação, o desenho e o debug leem todos esta mesma pista. Em rede, os dois PCs leem o mesmo ficheiro, por isso os obstáculos não precisam de viajar no `State`.

## Números

Medido com `python -m tools.measure_tick` a 2026-11-02, lado a lado com o ramo anterior: o tick do hóquei passou de ~91 para ~111 µs (0,66% do frame). As duas barras são dois corpos a mais, e o disco e os dois tacos testam-se contra cada uma: 6 pares a mais por tick. A memória temporária ficou nos 648 bytes.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Type Object: o objeto tipo | P4 p.30 | `ObstacleType`, um por tipo lógico |
| Type Object: o objeto com tipo, com uma referência para o tipo | P4 p.30 | `Obstacle.kind` |
| Convexo e côncavo, decomposição | P6 pp.10–12 | `convex_parts` decide entre `Polygon` e `Compound` |

Fora dos slides: o formato JSON e o módulo `json`, o `pathlib`, as compreensões de dicionário.

## O que dizer na defesa

- "Os obstáculos usam Type Object (P4 pp.30–31): o `ObstacleType` guarda o que um tipo partilha (forma, restituição, cor) e cada `Obstacle` aponta para o seu tipo e só guarda onde está. As duas barras partilham o mesmo objeto tipo."
- "Os tipos e a pista estão num JSON, lido quando o jogo arranca. Pôr um obstáculo novo é escrever dados, não código. Um erro no ficheiro dá erro ao carregar, não um choque estranho a meio do jogo."

## Perguntas que o docente pode fazer

1. **O que é o Type Object?** Uma classe de tipo e uma classe de objeto com tipo. Cada instância do tipo é um tipo lógico, e cada objeto guarda uma referência para o seu tipo (P4 p.30). Assim, um tipo novo é uma instância nova, não uma subclasse.
2. **Porque não uma subclasse por obstáculo?** Porque cada obstáculo novo obrigava a escrever código. Com o Type Object, é uma entrada no JSON.
3. **Como sabe o código se um obstáculo é côncavo?** Faz a decomposição convexa do contorno: uma parte quer dizer convexo (`Polygon`); mais do que uma, côncavo (`Compound`).
4. **E se o ficheiro tiver um erro?** Dá `ValueError` ao carregar, com a mensagem a dizer o quê e em que tipo. Há um teste para cada erro: tipo desconhecido, campo em falta, cor fora de 0–255, contorno que se cruza e restituição acima de 1.
5. **Em rede, como é que o outro PC sabe dos obstáculos?** Lê o mesmo ficheiro. Os obstáculos não mudam, por isso não precisam de ir no estado de cada tick.
