# `party/minigames/hockey/powerups.py` (e `powerups.json`)

**Em resumo:** os power-ups do hóquei (as bolinhas coloridas que aparecem no gelo e que o disco apanha) estão descritos num ficheiro de texto, `powerups.json`: que tipos há, de que cor, o que cada um faz, onde aparecem e de quanto em quanto tempo. Este módulo lê o ficheiro quando o jogo arranca, transforma o efeito de cada um num programa para a VM (`bytecode.md`) e recusa logo um ficheiro com erros.

## A ideia, sem código

É o mesmo catálogo dos obstáculos (`obstacles.md`), agora para power-ups: cada tipo é descrito uma vez, com a sua cor e a sua "receita" de efeito, e cada power-up que aparece no gelo só diz de que tipo é e onde está. É o **Type Object** (P4 pp.30–31). O que a receita faz é o **Bytecode** (P4 p.27): uma lista de instruções que a VM corre.

| Tipo | Cor | Efeito |
|---|---|---|
| `boost` | laranja | o disco fica 1,5 vezes mais rápido |
| `brake` | azul-claro | o disco fica com metade da velocidade |
| `quick` | verde | o taco de quem bateu por último fica 1,5 vezes mais rápido, durante 5 s ou até ao próximo serviço |
| `freeze` | roxo | o taco do adversário fica a um quarto da velocidade, durante 3 s ou até ao próximo serviço |

## O ficheiro `powerups.json`

**Problema:** descrever os tipos, os seus efeitos e o calendário em dados, que se leem e mudam sem mexer no código.

```json
{
  "every_seconds": 6,
  "spots": [[400, 300], [200, 150], [600, 450], [200, 450], [600, 150]],
  "types": {
    "boost": {
      "colour": [255, 140, 40],
      "program": ["PUCK_VX", ["PUSH", 1.5], "MUL", "PUCK_VY", ["PUSH", 1.5], "MUL", "SET_PUCK_VELOCITY"]
    },
    "brake": {
      "colour": [120, 200, 255],
      "program": ["PUCK_VX", ["PUSH", 0.5], "MUL", "PUCK_VY", ["PUSH", 0.5], "MUL", "SET_PUCK_VELOCITY"]
    },
    "quick": {
      "colour": [120, 255, 120],
      "program": ["HITTER", ["PUSH", 1.5], ["PUSH", 5], "SET_PADDLE_SPEED"]
    },
    "freeze": {
      "colour": [200, 120, 255],
      "program": ["RIVAL", ["PUSH", 0.25], ["PUSH", 3], "SET_PADDLE_SPEED"]
    }
  }
}
```

- `every_seconds`: um power-up aparece 6 s depois de o anterior ser apanhado.
- `spots`: os sítios onde aparecem, por ordem: o centro, e depois os quatro cantos de um retângulo à volta dele. Nenhum fica em cima de um obstáculo.
- `types`: os quatro tipos, pela ordem em que aparecem. O `boost` lê a velocidade do disco, multiplica-a por 1,5 e volta a escrevê-la (a tabela do `bytecode.md` segue-o passo a passo). O `quick` põe na pilha quem bateu por último, a escala 1,5 e 5 segundos, e pede ao jogo para acelerar esse taco.

## O código, bloco a bloco

### Importações e constante

**Problema:** o leitor precisa do montador da VM, das funções partilhadas de leitura e do limite de tipos que cabe na rede.

```python
import json
import math
from dataclasses import dataclass
from pathlib import Path

from party.minigames.hockey.bytecode import assemble
from party.core.data import Colour, colour, field
from party.minigames.hockey.state import POWERUP_KIND_MAX
from party.physics.body import Point

POWERUPS_FILE: Path = Path(__file__).with_name("powerups.json")
```

- `assemble` transforma o programa escrito com nomes em bytecode (`bytecode.md`).
- `field` e `colour` são as mesmas funções que o leitor dos obstáculos usa ([`data.md`](../../core/data.md)).
- `POWERUP_KIND_MAX` vem do estado: o tipo do power-up viaja num byte (`state.md`), por isso não pode haver mais de 255 tipos.

### `PowerUpType`: o tipo

**Problema:** guardar uma vez o que é de cada tipo: o nome, a cor e o programa já montado.

```python
@dataclass(frozen=True, slots=True)
class PowerUpType:
    """Type Object (P4 pp.30-31): one kind of power-up, with its colour and its effect, a small
    program run by the stack VM (Bytecode, P4 p.27). The power-up on the ice points to its kind
    by number, which travels in one byte of the state."""

    name: str
    colour: Colour
    code: tuple[float, ...]
```

- É o objeto tipo do Type Object. O power-up no gelo (`PowerUpState`, em `state.md`) é o objeto com tipo: guarda o número do seu tipo e a posição.
- Nos obstáculos, a referência para o tipo é o próprio objeto (`Obstacle.kind`). Aqui é um número: o tipo 1 é o primeiro da lista. A razão é a rede: o power-up vai no estado de cada tick para o outro PC, e um número cabe num byte, enquanto o objeto não se pode mandar. Os dois PCs leem o mesmo ficheiro, por isso o número quer dizer o mesmo nos dois.
- `code` é o programa já em bytecode: monta-se uma vez, ao carregar, e não sempre que o power-up é apanhado.

### `PowerUpSchedule`: os tipos e o calendário

**Problema:** juntar tudo o que vem do ficheiro num só objeto, que a simulação recebe (e que os testes podem trocar por um feito à mão).

```python
@dataclass(frozen=True, slots=True)
class PowerUpSchedule:
    """The kinds, in the file's order, and when and where they appear: one at a time, every
    `every_seconds` after the last was taken, at the spots in turn."""

    kinds: tuple[PowerUpType, ...]
    spots: tuple[Point, ...]
    every_seconds: float
```

- Os testes da simulação criam um `PowerUpSchedule` próprio (por exemplo, um só sítio no caminho do disco e meio segundo de espera), sem depender do ficheiro do jogo (`tests/test_hockey_simulation.py`).

### `load_powerups`: ler e verificar

**Problema:** transformar o texto em tipos e calendário, recusando já um ficheiro com erros.

```python
def load_powerups(text: str) -> PowerUpSchedule:
    """Read the schedule from JSON text. Each program is assembled and checked now, so a mistake
    in the file (a program that would break the stack, a bad colour, no spots, no kinds, a
    period that is not positive) raises ValueError while loading."""
    data = json.loads(text)
    kinds = tuple(
        PowerUpType(name, colour(name, field(fields, "colour")), assemble(field(fields, "program")))
        for name, fields in field(data, "types").items()
    )
    if not 0 < len(kinds) <= POWERUP_KIND_MAX:
        raise ValueError(f"there must be 1 to {POWERUP_KIND_MAX} power-up types, got {len(kinds)}")
    spots = tuple((float(x), float(y)) for x, y in field(data, "spots"))
    if not spots:
        raise ValueError("power-ups need at least one spot")
    every_seconds = float(field(data, "every_seconds"))
    if not (math.isfinite(every_seconds) and every_seconds > 0):
        raise ValueError(f"every_seconds must be positive and finite, got {every_seconds}")
    return PowerUpSchedule(kinds, spots, every_seconds)


POWERUPS: PowerUpSchedule = load_powerups(POWERUPS_FILE.read_text(encoding="utf-8"))
```

- Os tipos ficam pela ordem do ficheiro: os dicionários do Python guardam a ordem em que as chaves entraram, e o `json` também. É essa ordem que dá o número de cada tipo.
- Cada programa passa pelo `assemble`, que o recusa se for partir a pilha: um erro no programa aparece ao carregar o jogo.
- Sem tipos, sem sítios, ou com um período de 0, infinito ou NaN, não haveria power-ups que fizessem sentido, e é erro.
- `POWERUPS` lê o ficheiro uma vez, quando o módulo é carregado. É o calendário que a simulação usa por omissão.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Type Object | P4 pp.30–31 | `PowerUpType`; o power-up no gelo aponta para o tipo pelo número |
| Bytecode: comportamento em dados | P4 p.27 | o `program` de cada tipo, montado pelo `assemble` |

Fora dos slides: a ordem dos dicionários do Python, a referência ao tipo por número para caber na rede.

## O que dizer na defesa

- "Os power-ups usam os dois padrões: Type Object para os tipos, com cor e programa no JSON, e Bytecode para o efeito, que é um programa da VM de pilha."
- "O power-up no gelo aponta para o seu tipo por um número, e não pelo objeto, porque vai no estado para o outro PC, num byte. Os dois PCs leem o mesmo ficheiro."
- "Os programas montam-se e verificam-se ao carregar: um power-up mal escrito dá erro ao arrancar, não a meio do jogo."

## Perguntas que o docente pode fazer

1. **Onde estão o Type Object e o Bytecode nos power-ups?** O `PowerUpType` é o objeto tipo (cor e programa); o programa de cada tipo é bytecode, corrido pela VM do `bytecode.py`.
2. **Porque é que o power-up aponta para o tipo por número, e os obstáculos pelo objeto?** Porque o power-up vai pela rede em cada tick, e um número cabe num byte. Os obstáculos não mudam e não vão pela rede.
3. **Como se faz um power-up novo?** Escreve-se uma entrada no `types` do JSON, com a cor e o programa. Se o programa partir a pilha, o jogo recusa-o ao arrancar.
4. **Porque é que aparecem sempre pela mesma ordem, e não ao acaso?** Para os testes darem sempre o mesmo resultado e para o outro PC não precisar de saber o acaso do anfitrião (ADR 0018).
