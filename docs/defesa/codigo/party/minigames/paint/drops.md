# `party/minigames/paint/drops.py`

**Em resumo:** guarda as gotas de tinta que saltam quando uma bola rebenta, e fá-las voar e cair. Em vez de uma ficha por gota, há uma lista por característica: todas as posições numa, todas as velocidades noutra. Duas funções percorrem essas listas: uma faz voar todas as gotas, a outra faz pintar e tira as que chegaram ao chão.

## A ideia, sem código

Pensa numa pauta de turma. Podes ter uma ficha por aluno, com todas as notas dele; ou uma folha por disciplina, com a nota de cada aluno na mesma linha. O aluno 7 é a linha 7 de todas as folhas. Para lançar a nota de Matemática de toda a gente, pegas só numa folha e desces por ela.

Aqui, as folhas são os arrays (`x`, `y`, `z`, as velocidades, de quem é a gota), a gota 7 é a posição 7 de todos, e quem desce pelas folhas são os sistemas `fly` e `land`. É o **Entity Component System** da P9 pp.7–8.

## O código, bloco a bloco

### Importações e o tipo `Paint`

**Problema:** quando uma gota cai, alguém tem de pintar o chão, mas as gotas não sabem nada do chão.

```python
from array import array
from collections.abc import Callable

from party.physics.world import time_to_land

Paint = Callable[[float, float, int], None]  # what a landing does, given where it lands and the drop's seat
```

- O `array` é um módulo da biblioteca padrão: uma fila de números todos do mesmo tipo, guardados seguidos e sem objeto à volta de cada um. `array("d")` guarda `double` (8 bytes), `array("B")` guarda bytes (0 a 255).
- O `time_to_land` é a conta do tempo até ao chão, da física (balística, ficha; [`world.md`](../../physics/world.md)). As gotas usam a mesma, para caírem no mesmo sítio que um corpo da física cairia.
- **`Paint`** é o nome do tipo "função que recebe x, y e o lugar, e não devolve nada" ([bases: Funções](../../../../bases.md#funções)). As gotas recebem essa função e chamam-na quando caem: quem sabe pintar é a simulação.

### `Drops`: os componentes

**Problema:** as gotas são muitas e todas iguais, e nascem e morrem a toda a hora. Criar um objeto por gota em cada salpico, e largá-lo quando cai, é o que as regras do projeto não querem nos caminhos quentes.

```python
class Drops:
    __slots__ = ("count", "seat", "x", "y", "z", "vx", "vy", "vz")

    def __init__(self, capacity: int) -> None:
        if capacity < 1:
            raise ValueError(f"the drops need room for one at least, got {capacity}")
        self.count: int = 0  # the live drops are 0 .. count - 1
        self.seat: array[int] = array("B", bytes(capacity))  # whose paint the drop is
        self.x: array[float] = array("d", [0.0]) * capacity  # over the floor, world units
        self.y: array[float] = array("d", [0.0]) * capacity
        self.z: array[float] = array("d", [0.0]) * capacity  # height above the floor
        self.vx: array[float] = array("d", [0.0]) * capacity  # world units per second
        self.vy: array[float] = array("d", [0.0]) * capacity
        self.vz: array[float] = array("d", [0.0]) * capacity  # upwards

    @property
    def capacity(self) -> int:
        return len(self.seat)
```

- **A entidade é um número.** Não há classe `Drop`: a gota 3 é o que está na posição 3 de cada array. É a ideia da P9 p.8: a entidade "tem" componentes, e os componentes "só têm dados".
- **Um array por componente.** `seat` diz de quem é a tinta; `x` e `y` onde a gota está por cima do chão; `z` a que altura; `vx`, `vy` e `vz` as velocidades. Os valores do mesmo campo ficam seguidos na memória: é o **data oriented design** da P9 p.8, que junta os dados parecidos para o processador os ler de enfiada.
- **Feitos uma vez, com o tamanho todo.** `array("d", [0.0]) * capacity` faz um array de `capacity` zeros; `bytes(capacity)` são `capacity` bytes a zero. Na Pinta, `capacity` é 16, as vagas do estado. Depois disto, nenhum tick cria nem larga arrays.
- **`count`:** as gotas vivas são as primeiras `count`. O resto dos arrays é espaço livre, com lixo de gotas antigas, que ninguém lê.
- **`capacity`** é uma propriedade ([bases: property](../../../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)): o tamanho de qualquer dos arrays.
- `array[float]` e `array[int]` são os type hints de um array de números com vírgula e de inteiros.

### `add`: uma gota nova

**Problema:** um salpico põe gotas novas, e o estado tem lugar para um número fixo.

```python
    def add(self, seat: int, x: float, y: float, vx: float, vy: float, vz: float) -> bool:
        if vz <= 0.0:
            raise ValueError(f"a drop leaves the floor upwards, got vz={vz}")
        index = self.count
        if index == self.capacity:
            return False
        self.seat[index] = seat
        self.x[index], self.y[index], self.z[index] = x, y, 0.0
        self.vx[index], self.vy[index], self.vz[index] = vx, vy, vz
        self.count = index + 1
        return True
```

- **Escreve na primeira posição livre** de cada array, a `count`, e passa a haver mais uma gota viva. Não cria nada: só escreve números.
- **Cheio, devolve `False`** e não acrescenta. Quem chamou decide: a simulação deixa o salpico com menos gotas ([`simulation.md`](simulation.md)).
- **Tem de subir.** Uma gota no chão e sem velocidade para cima é, para o `land`, uma gota que já caiu. Uma gota que nascesse assim era tirada logo, sem voar. O `ValueError` apanha esse erro de quem chama.

### `remove`: a gota sai e a última fica no lugar dela

**Problema:** quando uma gota sai do meio, as vivas têm de continuar seguidas, sem buracos, e sem empurrar as outras todas uma posição para trás.

```python
    def remove(self, index: int) -> None:
        last = self.count - 1
        self.seat[index] = self.seat[last]
        self.x[index], self.y[index], self.z[index] = self.x[last], self.y[last], self.z[last]
        self.vx[index], self.vy[index], self.vz[index] = self.vx[last], self.vy[last], self.vz[last]
        self.count = last
```

- **Troca com a última:** copia a última gota viva para o lugar da que sai, em todos os componentes, e há menos uma. É uma conta fixa, seja qual for o número de gotas. Tirar do meio e empurrar o resto custava tanto mais quanto mais gotas houvesse.
- **A ordem muda**, e não faz mal: as gotas não têm ordem no jogo.
- **Todos os componentes, sempre.** Esquecer um deles misturava duas gotas (a posição de uma com a velocidade de outra). Um teste confirma que todos se movem juntos.

### `fly`: o sistema do voo

**Problema:** todas as gotas no ar sobem e descem em arco, e cada uma tem de cair exatamente onde a sua velocidade a leva, mesmo que o chão chegue a meio de um tick.

```python
def fly(drops: Drops, gravity: float, dt: float) -> None:
    x, y, z, vx, vy, vz = drops.x, drops.y, drops.z, drops.vx, drops.vy, drops.vz
    fall = gravity * dt
    for index in range(drops.count):
        height = z[index] + (vz[index] - fall / 2.0) * dt
        if height > 0.0:
            x[index] += vx[index] * dt
            y[index] += vy[index] * dt
            z[index] = height
            vz[index] -= fall
        else:
            time = time_to_land(z[index], vz[index], gravity)
            x[index] += vx[index] * time
            y[index] += vy[index] * time
            z[index] = 0.0
            vz[index] = 0.0
```

- **É um sistema da P9 p.8:** uma função que corre sobre os componentes de todas as entidades. Não sabe o que é uma gota; só desce pelos arrays.
- **A primeira linha** guarda os arrays em nomes curtos. Ler `drops.x` dentro do ciclo era procurar o atributo em cada volta.
- **A altura no fim do passo** vem da fórmula exata da gravidade constante: z + (vz − g·dt/2)·dt (balística, ficha). É a do voo em arco da física (ADR 0036); por isso, depois de muitos passos, a gota está na parábola certa, seja qual for o `dt`.
- **Ainda no ar:** anda de lado a velocidade constante (nada a trava no ar, 1.ª lei de Newton, P6 p.2), fica com a altura nova, e a gravidade tira-lhe `g·dt` à velocidade para cima.
- **Chega ao chão neste passo:** o `time_to_land` diz quanto tempo falta até ao chão, e a gota só anda esse tempo de lado. Fica com altura 0 e sem velocidade para cima: é o sinal para o `land`. Sem isto, a gota passava o chão e caía até meio tick mais longe.

### `land`: o sistema da aterragem

**Problema:** cada gota que chegou ao chão tem de pintar e sair, e tirá-las a meio do percurso não pode fazer saltar nenhuma.

```python
def land(drops: Drops, paint: Paint) -> int:
    z, vz = drops.z, drops.vz
    landed = 0
    for index in range(drops.count - 1, -1, -1):
        if z[index] == 0.0 and vz[index] == 0.0:
            paint(drops.x[index], drops.y[index], drops.seat[index])
            drops.remove(index)
            landed += 1
    return landed
```

- **Do fim para o princípio:** `range(count - 1, -1, -1)` conta para trás, até 0. Quando a gota `index` sai, a última vem para o lugar dela. Essa já foi vista, porque está mais à frente, e não tinha caído (se tivesse, já tinha saído). Para a frente, a gota que vinha para o lugar ficava por ver.
- **Caiu se** tem altura 0 e velocidade 0 para cima, como o `fly` a deixou. Uma gota acabada de nascer também tem altura 0, mas sobe: por isso conta a velocidade também.
- **Pinta e sai:** chama o `paint` que recebeu, com o sítio e o lugar, e tira-a com o `remove`.
- **Devolve quantas caíram**, para a simulação saber se houve tinta nova (o evento `DRIP`). Zero, em Python, conta como falso num `if`.

## Números

Medido com `python -m tools.measure_drops` a 2026-11-30 ([`measure_drops.md`](../../../tools/measure_drops.md)): as mesmas gotas como este ECS, como um `Sprite` do pygame cada, e como um objeto Python simples cada.

| Gotas no ar | ECS, arrays | `Sprite` + `Group` | objetos, lista |
|---|---|---|---|
| 18 (o máximo do jogo na #25; 16 desde a #29) | 9,2–9,6 µs | 8,2–13,4 µs | 5,0–8,6 µs |
| 10 000 | 5,2 ms | 41 ms | 2,8 ms |
| Memória por gota | 49 bytes | 414 bytes | 97 bytes |

- Contra os sprites, o ECS é 8 vezes mais rápido e gasta 8 vezes menos memória, a 10 000 gotas.
- Contra objetos simples, é cerca de 2 vezes mais lento, e gasta metade da memória. Cada `x[index]` cria um `float` novo a partir dos 8 bytes do array; num objeto, o `float` já está feito.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Entity Component System: entidades, componentes e sistemas | P9 pp.7–8 | a gota é um índice; um array por componente; `fly` e `land` |
| Data oriented design: os dados parecidos juntos | P9 p.8 | os arrays de `double` seguidos, feitos uma vez |
| Balística e gravidade | ficha da UC | as fórmulas exatas do `fly` e o `time_to_land` |
| 1.ª lei de Newton: no ar, nada trava a gota de lado | P6 p.2 | `x += vx * dt` |

Fora dos slides: o módulo `array`, a troca com a última para tirar sem buracos, percorrer de trás para a frente enquanto se tira, e o custo de ler um `array` em CPython (um `float` novo por leitura).

## O que dizer na defesa

- "As gotas são um ECS, da P9 pp.7–8. Uma gota é só um índice; os componentes são arrays, um por campo, com os valores seguidos na memória, que é o data oriented design; e os sistemas `fly` e `land` correm sobre todos."
- "Os arrays fazem-se uma vez, com lugar para 16. Uma gota que sai troca com a última, por isso as vivas são sempre as primeiras, e nenhum tick cria objetos."
- "O `fly` usa as fórmulas exatas da gravidade, como a física, e uma gota que chega ao chão a meio do tick só anda até lá. Medimos: o ECS ganha aos sprites e gasta menos memória, mas em Python perde em tempo para um objeto simples por gota."

## Perguntas que o docente pode fazer

1. **Onde está a entidade?** Não há objeto. A gota 3 é a posição 3 de todos os arrays (P9 p.8: as entidades têm componentes, e os componentes só têm dados).
2. **Porque é que o `land` anda para trás?** Porque tirar uma gota põe a última no lugar dela. Para trás, essa já foi vista. Para a frente, ficava por ver, e uma gota caída ficava no ar um tick.
3. **Porque trocam com a última em vez de tirar do meio?** Tirar do meio obriga a mover todas as que vêm depois. Trocar com a última é sempre o mesmo trabalho, e a ordem das gotas não interessa.
4. **Porque não cresce o array quando está cheio?** Porque o estado tem 16 lugares para gotas e tem de caber num datagrama (P8). Mais gotas na simulação não se viam no outro PC. E crescer era criar arrays novos a meio do jogo.
5. **O ECS é mais rápido?** Do que sprites, sim, 8 vezes a 10 000 gotas. Do que um objeto simples por gota, não: em Python, ler um número de um array cria um objeto `float`, e isso pesa mais do que o ganho na cache. Em memória ganha sempre: 49 bytes por gota contra 97.
6. **Como é que a gota não cai mais longe do que devia?** No passo em que chega ao chão, o `time_to_land` diz quanto falta, e a gota só anda esse tempo. Um teste confirma que cai em x + vx × tempo de voo.
7. **Porque é que uma gota tem de nascer a subir?** Porque altura 0 e velocidade 0 é o sinal de que caiu. Uma gota nascida sem velocidade para cima era tirada no mesmo tick, sem voar. O `add` recusa-a com um erro.

Testes: [`tests/test_paint_drops.py`](../../../tests/test_paint_drops.md).
