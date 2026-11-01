# `party/physics/world.py`

O mundo da física: guarda os corpos e avança-os um passo de cada vez. Por agora, o passo só move cada corpo pela sua velocidade. As colisões (narrow phase, SAT, deteção contínua) e o atrito entram nas tarefas seguintes do roadmap, e o `Contact` já tem a forma que vão preencher.

## O código, bloco a bloco

### Importações

```python
import math
from collections.abc import Sequence
from dataclasses import dataclass

from party.physics.body import Body
```

- `math`, para o `isfinite` do `dt`.
- `Sequence` é "algo que se lê por índice e se percorre", sem prometer que se pode alterar. É o tipo que o mundo devolve para quem está de fora não mexer na lista por dentro.

### `Contact`: dois corpos a tocar

```python
@dataclass(frozen=True, slots=True)
class Contact:
    """Two bodies touching. The normal is a unit vector from `a` to `b`; `depth` is the overlap."""

    a: Body
    b: Body
    normal_x: float
    normal_y: float
    depth: float
```

- É o que a narrow phase vai devolver (P6 p.9): que par se toca, em que direção e quanto se sobrepõe. A normal aponta de `a` para `b` e tem comprimento 1; a profundidade diz quanto empurrar para os separar. Com a normal, calcula-se o impulso do choque; com a profundidade, desfaz-se a sobreposição.
- A convenção (de `a` para `b`) fica fixada aqui para todos os testes de colisão a seguirem.
- Por agora nenhum código cria contactos: o `step` devolve sempre a lista vazia. É o único bocado deste passo que ainda não faz nada, e enche-se na tarefa das colisões.

### `PhysicsWorld`: os corpos

```python
class PhysicsWorld:
    """The game loop calls `step` with a fixed dt (Game Loop, P4), so the result does not
    depend on the frame rate."""

    __slots__ = ("_bodies", "_contacts")

    def __init__(self) -> None:
        self._bodies: list[Body] = []
        self._contacts: list[Contact] = []

    @property
    def bodies(self) -> Sequence[Body]:
        return self._bodies
```

- O mundo é dono da lista de corpos. Quem está de fora lê-a por `bodies`, que devolve a mesma lista sem copiar (ler a cada tick não cria objetos), mas com o tipo `Sequence`: o verificador de tipos não deixa chamar `append` nela. Para pôr e tirar corpos há o `add` e o `remove`.
- `__slots__` escrito à mão, porque esta classe não é uma dataclass: só pode ter estes dois atributos.
- `_contacts` é criada uma vez e reutilizada em todos os passos, para não fazer uma lista nova a cada passo.

### `add` e `remove`

```python
    def add(self, body: Body) -> None:
        if body in self._bodies:
            raise ValueError("body is already in the world")
        self._bodies.append(body)

    def remove(self, body: Body) -> None:
        if body not in self._bodies:
            raise ValueError("body is not in the world")
        self._bodies.remove(body)
```

- Um corpo adicionado duas vezes andava a dobrar; é erro, e diz-se.
- O `in` e o `remove` comparam com `==`, e como o `Body` tem `eq=False` (ver `body.md`), comparam a identidade: tira-se o corpo que se pediu, mesmo que outro tenha os mesmos valores.
- São O(n), percorrem a lista. Com dez corpos não conta, e acontecem fora do passo (ao montar a arena, ao apanhar um power-up).

### `step`: um passo

```python
    def step(self, dt: float) -> Sequence[Contact]:
        """Advance every moving body by its velocity. Returns this step's contacts in a list that
        is reused on the next step: copy it to keep it."""
        if not (math.isfinite(dt) and dt > 0):
            raise ValueError(f"dt must be positive and finite, got {dt}")
        for body in self._bodies:
            if not body.is_static:
                body.x += body.vx * dt
                body.y += body.vy * dt
        self._contacts.clear()
        return self._contacts
```

- `dt` é a duração do passo, em segundos. O ciclo de jogo chama sempre com o mesmo valor (1/60 s), com um acumulador: é o Game Loop (P4 p.24) em passo fixo, técnica que o slide não traz e que o `loop.md` explica. Assim, o jogo dá o mesmo resultado a 30 ou a 144 FPS, e a deteção contínua (P6 pp.17–18) trabalha sempre com o mesmo intervalo. O mundo não impõe o valor; quem o impõe é o ciclo de jogo.
- `dt` 0, negativo, infinito ou NaN é erro. Andar para trás no tempo é sempre engano, e com `dt` infinito um corpo parado ficava com 0 × ∞ = NaN na posição.
- Cada corpo que não é estático anda velocidade × tempo. É a primeira lei de Newton (P6 p.2): sem forças, a velocidade mantém-se. Esta forma de avançar chama-se método de Euler e está fora dos slides; quando entrar o atrito, muda-se primeiro a velocidade e depois a posição (Euler semi-implícito), que é mais estável.
- A lista de contactos esvazia-se e devolve-se. Por ser a mesma lista em todos os passos, quem a quiser guardar para lá do passo tem de a copiar, e a docstring diz isso.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop (o passo fixo é fora dos slides, ver `loop.md`) | P4 p.24 | `step(dt)` com `dt` fixo |
| Primeira lei de Newton | P6 p.2 | posição += velocidade × dt |
| Narrow phase: o que se devolve | P6 p.9 | `Contact` (preenche-se na tarefa das colisões) |
| Deteção contínua precisa de dt fixo | P6 pp.17–18 | razão do passo fixo |

Fora dos slides: o método de Euler e o semi-implícito, `Sequence`, `__slots__`.

## Perguntas que o docente pode fazer

1. **Porque passo fixo?** Para a física não depender dos FPS. O Game Loop é da P4 p.24; o passo fixo vem do livro que a P4 segue e de Fiedler (ver `loop.md`). Com passo variável, um PC lento dava passos maiores, o disco atravessava paredes mais vezes e os dois PCs simulavam coisas diferentes.
2. **Quem garante que o dt é fixo?** O ciclo de jogo, com um acumulador. O mundo aceita qualquer dt positivo, e os testes usam 1/60.
3. **Porque é que o `step` devolve a mesma lista sempre?** Para não criar uma lista nova a cada passo. O preço é quem a quiser guardar ter de a copiar.
4. **Porque é que um corpo estático não se move, mesmo com velocidade?** Porque é parede: o `is_static` manda mais do que a velocidade. O teste `test_static_body_stays` verifica isso.
5. **O que é a normal do `Contact`, e para que serve?** A direção em que os corpos se separam, de `a` para `b`, com comprimento 1. O impulso do choque aplica-se nessa direção.
