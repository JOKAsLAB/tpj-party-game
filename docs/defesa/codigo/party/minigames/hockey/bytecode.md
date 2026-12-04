# `party/minigames/hockey/bytecode.py`

**Em resumo:** cada power-up do hóquei tem um efeito (acelerar o disco, travá-lo, pôr um taco mais rápido ou mais lento). Em vez de escrever esse efeito em Python, escreve-se como uma lista de instruções simples num ficheiro de dados, e este módulo é uma pequena máquina que lê essas instruções e as executa. Para inventar um power-up novo não é preciso mexer no código.

## A ideia, sem código

Pensa numa calculadora de bolso com uma pilha de números, como as antigas da HP. Carregas "100", depois "1,5", depois "×": a calculadora tira os dois números de cima da pilha, multiplica-os e põe lá 150. Um programa é a lista de teclas que se carregam.

O efeito do `boost` é exatamente isso:

| Instrução | O que faz | Pilha depois |
|---|---|---|
| `PUCK_VX` | põe a velocidade x do disco | 100 |
| `PUSH 1.5` | põe 1,5 | 100, 1,5 |
| `MUL` | tira dois, põe o produto | 150 |
| `PUCK_VY` | põe a velocidade y do disco | 150, −40 |
| `PUSH 1.5` | põe 1,5 | 150, −40, 1,5 |
| `MUL` | tira dois, põe o produto | 150, −60 |
| `SET_PUCK_VELOCITY` | tira dois e muda a velocidade do disco | (vazia) |

Na matéria, é o padrão **Bytecode** (P4 p.27): "Data > Code", transformar comportamentos em dados e criar uma máquina virtual (**VM**) que interpreta e executa esse bytecode. Fora dos slides: o pormenor vem do capítulo "Bytecode" do livro que a P4 segue (Nystrom, *Game Programming Patterns*), em que a VM também é de pilha.

## O código, bloco a bloco

### Importações e as instruções

**Problema:** a VM precisa de uma lista fechada de instruções, cada uma com um número, que é o que fica no bytecode.

```python
from collections.abc import Sequence
from enum import IntEnum
from typing import Any, Protocol


class Op(IntEnum):
    """The instructions. PUSH is followed in the code by the number it pushes."""

    PUSH = 1
    MUL = 2
    PUCK_VX = 3
    PUCK_VY = 4
    SET_PUCK_VELOCITY = 5
    HITTER = 6
    RIVAL = 7
    SET_PADDLE_SPEED = 8
```

- Um `IntEnum` dá um nome a cada número ([bases: Enum, IntEnum e IntFlag](../../../../bases.md#enum-intenum-e-intflag)). No bytecode guarda-se o número (`Op.MUL` é 2); no código lê-se o nome.
- São só 8, as que os quatro power-ups usam:
  - `PUSH`, que põe um número;
  - `MUL`, que multiplica;
  - quatro **perguntas**, que põem na pilha algo do jogo: a velocidade x e y do disco, quem bateu por último (`HITTER`) e o outro jogador (`RIVAL`);
  - duas **ordens**, que tiram da pilha e mudam o jogo: a velocidade do disco e a do taco.

### `STACK_EFFECTS`: quanto cada instrução tira e põe

**Problema:** para recusar um programa que vai correr mal, é preciso saber, para cada instrução, quantos valores tira da pilha e quantos põe.

```python
STACK_EFFECTS: dict[Op, tuple[int, int]] = {  # how many values each instruction takes, and gives
    Op.PUSH: (0, 1),
    Op.MUL: (2, 1),
    Op.PUCK_VX: (0, 1),
    Op.PUCK_VY: (0, 1),
    Op.SET_PUCK_VELOCITY: (2, 0),
    Op.HITTER: (0, 1),
    Op.RIVAL: (0, 1),
    Op.SET_PADDLE_SPEED: (3, 0),
}
```

- `MUL` tira 2 e põe 1; `SET_PADDLE_SPEED` tira 3 (o jogador, a escala e os segundos) e não põe nada.

### `PowerUpTarget`: a única porta para o jogo

**Problema:** um programa vindo de um ficheiro não pode mexer no jogo à vontade; tem de passar por um conjunto pequeno de operações conhecidas.

```python
class PowerUpTarget(Protocol):
    """What a program may read and change in the match: the only door from the VM to the game."""

    def puck_vx(self) -> float: ...

    def puck_vy(self) -> float: ...

    def set_puck_velocity(self, vx: float, vy: float) -> None: ...

    def hitter(self) -> int: ...

    def rival(self) -> int: ...

    def set_paddle_speed(self, player: int, scale: float, seconds: float) -> None: ...
```

- Um `Protocol` é um contrato sem herança ([bases: Protocol](../../../../bases.md#protocol-contrato-sem-herança)): qualquer objeto com estes seis métodos serve. No jogo é o `_Effects` da simulação (`simulation.md`); nos testes é um objeto que regista o que lhe pedem.
- É a ideia de "operações dadas" (provided operations) do Bytecode e do Subclass Sandbox da P4: o programa só faz o que estas operações deixam. Um power-up nunca pode, por exemplo, mudar o marcador, porque não há instrução para isso.
- A VM não importa nada do hóquei: só conhece este contrato. Por isso testa-se sozinha.

### `assemble`: dos nomes ao bytecode, verificando a pilha

**Problema:** no JSON, o programa escreve-se com nomes, para se ler; a VM quer números. E um programa errado tem de ser apanhado ao carregar, não a meio de um jogo.

```python
def assemble(source: Sequence[Any]) -> tuple[float, ...]:
    """Turn a program written with names, as in the JSON file, into bytecode: each instruction's
    number, with PUSH followed by its literal. It also counts the stack, so a program that would
    take from an empty stack, or leave values behind, is refused now and not in the middle of a
    match."""
    code: list[float] = []
    depth = 0
    for item in source:
        name, literal = (item[0], item[1:]) if isinstance(item, list) else (item, [])
        if name not in Op.__members__:
            raise ValueError(f"unknown instruction {name!r}")
        op = Op[name]
        if (op is Op.PUSH) != (len(literal) == 1):
            raise ValueError(f"{name} takes {'one number' if op is Op.PUSH else 'no number'}, got {literal}")
        code.append(op)
        code.extend(float(value) for value in literal)
```

- É um **montador** (assembler): traduz a escrita com nomes para números. `["PUSH", 1.5]` dá `1, 1.5`; `"MUL"` dá `2`.
- Cada elemento é um nome (`"MUL"`) ou uma lista com o nome e um número (`["PUSH", 1.5]`).
- Um nome que não é instrução é recusado. O `PUSH` tem de levar exatamente um número, e as outras instruções nenhum: o `!=` entre os dois `bool` diz "uma coisa sem a outra".
- O bytecode é um tuplo de números: as instruções e, logo a seguir a cada `PUSH`, o seu valor. Fica imutável.

**Problema:** um programa que tirasse valores de uma pilha vazia só falharia a meio de um jogo, por isso conta-se a pilha, instrução a instrução, antes de correr o que quer que seja.

```python
        takes, gives = STACK_EFFECTS[op]
        if depth < takes:
            raise ValueError(f"{name} takes {takes} values from a stack of {depth}")
        depth += gives - takes
    if depth != 0:
        raise ValueError(f"the program leaves {depth} values on the stack")
    return tuple(code)
```

- Enquanto monta, conta quantos valores a pilha terá depois de cada instrução, sem correr nada. Se uma instrução quiser tirar mais do que há, o programa é recusado. No fim, a pilha tem de ficar vazia: valores a mais são sinal de um programa mal escrito.
- Isto é uma **verificação estática**, fora dos slides: prova-se, antes de correr, que o programa nunca tira de uma pilha vazia. A VM pode então correr sem verificar a pilha em cada passo.

### `run`: a máquina virtual

**Problema:** executar o bytecode, uma instrução de cada vez, sobre uma pilha de números.

```python
def run(code: Sequence[float], target: PowerUpTarget) -> None:
    """Bytecode (P4 p.27): a virtual machine reads the instructions one by one and works on a
    stack of numbers. Queries push what they read from the match; changes pop what they need."""
    stack: list[float] = []
    position = 0
    while position < len(code):
        op = Op(int(code[position]))
        position += 1
```

- A **pilha** é uma lista: `append` põe no topo, `pop` tira do topo. O último a entrar é o primeiro a sair.
- `position` é a posição da próxima instrução (nas VMs reais chama-se program counter). Lê o número e transforma-o de volta em `Op`.

**Problema:** ler o número de cada instrução não chega, porque cada uma faz uma coisa diferente: a máquina tem de escolher o que fazer à pilha ou ao jogo.

```python
        match op:
            case Op.PUSH:
                stack.append(code[position])
                position += 1
            case Op.MUL:
                right, left = stack.pop(), stack.pop()
                stack.append(left * right)
            case Op.PUCK_VX:
                stack.append(target.puck_vx())
            case Op.PUCK_VY:
                stack.append(target.puck_vy())
            case Op.SET_PUCK_VELOCITY:
                vy, vx = stack.pop(), stack.pop()
                target.set_puck_velocity(vx, vy)
            case Op.HITTER:
                stack.append(target.hitter())
            case Op.RIVAL:
                stack.append(target.rival())
            case Op.SET_PADDLE_SPEED:
                seconds, scale, player = stack.pop(), stack.pop(), stack.pop()
                target.set_paddle_speed(int(player), scale, seconds)
```

- O `match` escolhe o que fazer conforme a instrução, como um `if`/`elif` para cada caso ([bases: match](../../../../bases.md#match-escolher-pelo-valor)).
- `PUSH` lê o número seguinte do bytecode e põe-no na pilha; por isso avança a posição mais uma vez.
- As instruções que tiram vários valores tiram-nos pela ordem inversa à que entraram: o último posto (o de cima) sai primeiro. Em `SET_PADDLE_SPEED`, o programa pôs o jogador, a escala e os segundos, por isso saem os segundos, a escala e o jogador.
- O jogador chega como número da pilha (os valores são `float`) e passa a `int`.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Bytecode: comportamento em dados | P4 p.27 | os programas no `powerups.json` |
| Bytecode: uma VM que interpreta e executa | P4 p.27 | `run` |
| Operações dadas (como no Subclass Sandbox) | P4 p.28 | `PowerUpTarget`, a única porta para o jogo |

Fora dos slides: a VM de pilha e o montador (do livro de Nystrom), a verificação estática da pilha, o `match`.

## O que dizer na defesa

- "Os efeitos dos power-ups são Bytecode (P4 p.27): programas em dados, corridos por uma VM de pilha com 8 instruções. Um power-up novo é uma entrada no JSON, sem código."
- "O programa escreve-se com nomes e monta-se ao carregar. O montador conta a pilha e recusa um programa que tire de uma pilha vazia ou deixe valores, por isso a VM nunca falha a meio do jogo."
- "A VM só chega ao jogo pelas operações do `PowerUpTarget`: um power-up não pode fazer nada que essas operações não deixem."

## Perguntas que o docente pode fazer

1. **O que é o padrão Bytecode?** Transformar comportamento em dados e ter uma máquina virtual que os interpreta (P4 p.27). Aqui, cada efeito de power-up é uma lista de instruções num JSON.
2. **Porque uma pilha?** Porque as instruções ficam simples: cada uma tira os valores de que precisa do topo e põe o resultado. Não há variáveis nem registos para gerir.
3. **E se alguém escrever um programa errado no JSON?** O montador recusa-o ao carregar: instrução desconhecida, `PUSH` sem número, pilha que fica vazia, ou valores a mais no fim.
4. **Porque não uma função Python por power-up?** Funcionava, mas era código, não dados: cada power-up novo obrigava a mexer no programa. O Bytecode põe o comportamento nos dados.
5. **O que impede um power-up de fazer batota, como mudar o marcador?** Só há as instruções do `PowerUpTarget`. Não existe instrução para o marcador, por isso nenhum programa lhe pode mexer.
