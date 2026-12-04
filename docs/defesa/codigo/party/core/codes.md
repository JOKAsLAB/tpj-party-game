# `party/core/codes.py`

**Em resumo:** no menu principal há códigos secretos: palavras como «coral» que, escritas no teclado, trocam as cores da Pinta. Este ficheiro percebe quando uma dessas palavras acabou de ser escrita, no meio de todas as outras teclas. Faz isso com uma máquina de estados que pode estar em vários estados ao mesmo tempo, e testa-se sem abrir janela.

## A ideia, sem código

Imagina que alguém te soletra uma palavra, letra a letra, e tu queres saber se é «CORAL», «COBRE» ou «CIANO». Ouves «C»: pode ser qualquer das três. Ouves «O»: já não é CIANO, mas pode ser CORAL ou COBRE. Ouves «B»: é COBRE, se continuar. Em cada letra tens uma lista das hipóteses ainda vivas, e cada letra nova risca algumas. Ao mesmo tempo, estás sempre pronto a ouvir um C novo, que abre as três hipóteses outra vez.

Essa lista de hipóteses é o **conjunto dos estados ativos**. A máquina que funciona assim é um **NDFA**, um autómato finito não determinístico (P5 pp.11–13): para o mesmo estado e a mesma letra, pode haver vários próximos estados. A matéria toda está em [`p05_fsm.md`](../../../p05_fsm.md), na secção dos códigos. A decisão está no [ADR 0061](../../../../decisoes/adr_0061_codigos_do_menu.md).

Quem usa este ficheiro é o ecrã do menu principal ([`screens.md`](../screens.md), `MainMenuScreen`), que lhe passa cada tecla. O que cada código faz decide-o a `app.py` ([`app.md`](../app.md), `paint_codes`).

## O código, bloco a bloco

### Importações e o alfabeto

**Problema:** a máquina precisa de uma lista fechada dos símbolos que pode ler, e não pode depender do pygame.

```python
import string
from collections.abc import Iterable
from typing import NamedTuple

OTHER_KEY: str = "?"  # the symbol of every key that is not a letter: Esc, the arrows, Enter
ALPHABET: frozenset[str] = frozenset(string.ascii_lowercase) | {OTHER_KEY}  # Σ (P5 p.7)
```

- Não há `import pygame`. As teclas chegam já traduzidas para letras pelo ecrã, por isso a máquina testa-se sem janela ([`test_codes.md`](../../tests/test_codes.md)).
- `string.ascii_lowercase` é o texto `"abcdefghijklmnopqrstuvwxyz"`. O `frozenset` dele é o conjunto das 26 letras ([bases: variáveis e type hints, os conjuntos](../../../bases.md#variáveis-e-type-hints)).
- **Σ, o alfabeto de entrada** (P5 p.7): as 26 letras e mais um símbolo, `?`, que vale por **qualquer outra tecla** (Enter, setas, Esc, números). São 27 símbolos.
- Porquê um símbolo só para o resto: a máquina só quer saber se a tecla é a letra certa. Uma seta a meio de «coral» tem de partir o código, e para isso basta um símbolo que nenhum código usa.

### Os estados

**Problema:** cada estado tem de dizer de que código se trata e quantas letras dele já se escreveram.

```python
class CodeState(NamedTuple):
    """A state of the NDFA: `matched` letters of `code` typed in a row. Each code has a branch of
    its own, so two codes with a prefix in common have two states for it, one in each branch."""

    code: str
    matched: int


START: CodeState = CodeState("", 0)  # q0: no letter of any code typed yet
```

- Um `NamedTuple` é um tuplo com nomes nos campos ([bases: dataclasses, o NamedTuple](../../../bases.md#dataclasses)). Serve aqui porque é imutável e pode ir dentro de um conjunto e ser chave de um dicionário.
- `CodeState("coral", 2)` quer dizer «escreveram-se as 2 primeiras letras de coral, CO».
- **Um ramo por código.** «CO» é prefixo de coral e de cobre, mas há dois estados para ele: `("coral", 2)` e `("cobre", 2)`. É isto que faz a máquina não determinística: depois de «co», está nos dois ao mesmo tempo.
- **q₀**, o estado inicial (P5 p.7), é `START`: nenhum código, 0 letras.
- Com os três códigos do jogo, Q tem 1 + 3 × 5 = 16 estados.
- **O F**, os estados de aceitação, são os de um código todo escrito, como `("coral", 5)`. Ao contrário do fluxo do jogo ([`flow.md`](flow.md)), aqui o F aplica-se: esta máquina é mesmo um *reconhecedor* de palavras.

### δ: a tabela, com conjuntos nas células

**Problema:** dizer, para cada estado e cada símbolo, para que estados se pode ir.

```python
def build_transitions(codes: Iterable[str]) -> dict[tuple[CodeState, str], frozenset[CodeState]]:
    """δ as a table whose cells are sets of states (P5 p.12). q0 goes back to itself on every
    symbol, so a code can start on any key; on a code's first letter it also starts that code's
    branch, so the cell of a first letter holds q0 and one state per code that starts with it:
    zero, one or several next states for the same pair is what makes the automaton
    nondeterministic (P5 p.11). Inside a branch only the code's next letter goes on; the pairs not
    in the table lead to no state, and that path dies."""
    words = tuple(codes)
    table: dict[tuple[CodeState, str], frozenset[CodeState]] = {
        (START, symbol): frozenset({START} | {CodeState(code, 1) for code in words if code[0] == symbol})
        for symbol in ALPHABET
    }
    for code in words:
        for matched in range(1, len(code)):
            table[(CodeState(code, matched), code[matched])] = frozenset({CodeState(code, matched + 1)})
    return table
```

- A chave da tabela é o par (estado, símbolo), como no fluxo do jogo. A diferença está no valor: aqui é um **conjunto de estados**, como na tabela do NDFA da P5 p.12.
- **A linha de q₀** é um dicionário por compreensão, uma entrada por símbolo de Σ ([bases: funções](../../../bases.md#funções)). Em cada uma está o próprio q₀, mais o primeiro estado de cada código que começa por esse símbolo.
  - `(START, "x")` dá `{START}`: nenhum código começa por X, e a máquina fica onde estava.
  - `(START, "c")` dá `{START, ("coral", 1), ("cobre", 1), ("ciano", 1)}`: **quatro próximos estados para o mesmo par**. É aqui que o não determinismo se vê.
- **O laço de q₀ em todos os símbolos** é a peça mais importante. Como q₀ nunca sai do conjunto, um código pode começar em qualquer tecla, a qualquer momento, sem ninguém ter de «recomeçar» a máquina.
- **Os ramos:** o segundo ciclo põe uma regra por letra depois da primeira. De `("coral", 2)` com «r» vai-se a `("coral", 3)`, e mais nada.
- **Os pares que faltam:** `("coral", 2)` com «b» não está na tabela. Num NDFA, um par sem regra leva a **nenhum** estado (zero próximos estados, P5 p.11), e esse caminho morre. Num DFA completo isso não pode acontecer (P5 p.8).
- Com os três códigos, a tabela tem 39 entradas: 27 de q₀ e 4 por código.

### Os códigos válidos

**Problema:** um código com maiúsculas, espaços ou o `?` nunca seria reconhecido, e um repetido apareceria duas vezes.

```python
def check_codes(codes: Iterable[str]) -> tuple[str, ...]:
    """The codes, if each is a word of small letters and none repeats; raises ValueError if not."""
    words = tuple(codes)
    for code in words:
        if not code or not set(code) <= set(string.ascii_lowercase):
            raise ValueError(f"a code is a word of small letters a to z; got {code!r}")
    if len(set(words)) != len(words):
        raise ValueError(f"every code once; got {words}")
    return words
```

- `set(code) <= set(string.ascii_lowercase)` pergunta se todas as letras do código estão entre a e z ([bases: os conjuntos](../../../bases.md#variáveis-e-type-hints)).
- Um código vazio também se recusa: não teria primeira letra, e `code[0]` falhava na tabela.
- `len(set(words)) != len(words)`: um conjunto guarda cada valor uma vez, por isso, se tiver menos elementos do que a lista, havia repetidos.
- Erra-se logo ao criar a máquina, com `ValueError` ([bases: erros](../../../bases.md#erros-raise-try-e-with)), e não mais tarde, em silêncio.

### O simulador

**Problema:** correr a máquina tecla a tecla, guardando todas as hipóteses vivas, e dizer quando um código acabou.

```python
class CodeRecogniser:
    """NDFA (P5 pp.11-13), simulated with the set of states it can be in, as the worked trace of
    p.13 does: each symbol takes every active state through δ, and the union of where they go is
    the new set. A code is recognised when its accepting state, all its letters typed, is in the
    set (F, P5 p.7). The set always holds q0, so a wrong letter never needs a reset: the codes
    still possible stay, and a new one may start on the same key."""

    __slots__ = ("_codes", "_table", "_active")

    def __init__(self, codes: Iterable[str]) -> None:
        self._codes: tuple[str, ...] = check_codes(codes)
        self._table: dict[tuple[CodeState, str], frozenset[CodeState]] = build_transitions(self._codes)
        self._active: frozenset[CodeState] = frozenset({START})
```

- A docstring diz o algoritmo e a aula, como pede o `CLAUDE.md`: uma pesquisa por «NDFA» chega aqui.
- `__slots__` fixa os atributos do objeto ([bases: classes e objetos](../../../bases.md#classes-e-objetos)).
- O objeto guarda três coisas: os códigos, a tabela feita uma vez, e o **conjunto dos estados ativos**, que começa em {q₀}, como o traço da P5 p.13 começa em {A}.

**Problema:** quem está de fora tem de ler os códigos e os estados ativos sem os poder trocar; cada um sai por uma `property`, sem setter.

```python
    @property
    def codes(self) -> tuple[str, ...]:
        return self._codes

    @property
    def active(self) -> frozenset[CodeState]:
        """The states the NDFA can be in after the symbols read so far."""
        return self._active

    def reset(self) -> None:
        """Back to {q0}, as if no key had been typed."""
        self._active = frozenset({START})
```

- `codes` e `active` só se leem de fora ([bases: property](../../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)). Os testes usam o `active` para seguir o traço.
- `reset` volta a {q₀}. O menu chama-o no `enter`, para cada visita começar sem letras escritas (o ciclo de vida da P5 p.19). Não é preciso depois de uma letra errada: o laço de q₀ trata disso.

**Problema:** cada tecla tem de avançar todas as hipóteses ao mesmo tempo e dizer que código acabou; o `read` junta os próximos estados de cada estado ativo e procura entre eles o fim de um código.

```python
    def read(self, symbol: str) -> tuple[str, ...]:
        """Read one symbol of Σ and return the codes it completed, usually none and at most one
        unless a code ends another. A complete code's state has no way on, so it leaves the set on
        the next symbol, and the code is recognised once per time it is typed."""
        if symbol not in ALPHABET:
            raise ValueError(f"{symbol!r} is not in the alphabet: a small letter, or {OTHER_KEY!r} for any other key")
        self._active = frozenset().union(*(self._table.get((state, symbol), frozenset()) for state in self._active))
        return tuple(code for code in self._codes if CodeState(code, len(code)) in self._active)
```

- **Um símbolo fora de Σ recusa-se.** Um «C» maiúsculo ou um «1» seriam erro de quem chama: o ecrã traduz sempre as teclas para uma letra minúscula ou para `?`.
- **A linha do meio é o passo do NDFA** (P5 pp.11 e 13):
  - para cada estado ativo, `self._table.get((state, symbol), frozenset())` dá o conjunto para onde ele vai; um par sem regra dá o conjunto vazio, e esse caminho morre;
  - `frozenset().union(*...)` junta todos esses conjuntos num só. O `*` espalha os conjuntos como argumentos da `union`.
  - O resultado é o conjunto novo. Como q₀ tem regra para todos os símbolos, e essa regra o inclui, q₀ fica sempre.
- **A aceitação:** o código acabou se o estado com o código todo, `CodeState(code, len(code))`, está no conjunto. Basta um caminho chegar ao F (P5 p.11).
- Percorre `self._codes` e não o conjunto, para a ordem da resposta ser sempre a mesma: um conjunto não tem ordem.
- **Uma vez por vez que se escreve:** o estado de um código completo não tem regras na tabela. Na tecla seguinte, sai do conjunto, e o código não se reconhece duas vezes seguidas por engano. Escrito outra vez, reconhece-se outra vez.
- **Dois códigos de uma vez** só se um acabasse outro (como «bre» e «cobre»). Os nossos três não se acabam uns aos outros, mas o código trata disso na mesma, e há um teste.

Um traço, com os códigos do jogo, ao escrever «cocoral»:

| Símbolo | Estados ativos | Reconhece |
|---|---|---|
| (início) | {q₀} | |
| c | {q₀, coral:1, cobre:1, ciano:1} | |
| o | {q₀, coral:2, cobre:2} | |
| c | {q₀, coral:1, cobre:1, ciano:1} | |
| o | {q₀, coral:2, cobre:2} | |
| r | {q₀, coral:3} | |
| a | {q₀, coral:4} | |
| l | {q₀, coral:5} | coral |

- No terceiro símbolo, o C mata os ramos que esperavam R ou B, e o laço de q₀ começa-os outra vez. Com uma máquina de um estado só, esse C perdia-se.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Q, Σ, q₀ e F | P5 p.7 | `CodeState`, `ALPHABET`, `START`, os estados com o código todo |
| DFA: um resultado por par | P5 p.8 | o contraste: aqui há pares com vários e com nenhum |
| NDFA: zero, um ou vários próximos estados; aceita se um caminho acaba em F | P5 p.11 | `build_transitions`, `read` |
| A tabela do NDFA, com conjuntos nas células | P5 p.12 | o dicionário de `frozenset` |
| A simulação com o conjunto dos estados alcançáveis | P5 pp.11 e 13 | `CodeRecogniser.read` |
| O ciclo de vida: o `enter` põe a zero | P5 p.19 | `reset`, chamado pelo `enter` do menu |

Fora dos slides: o `NamedTuple`, o `frozenset` e a `union` com `*`, o `string.ascii_lowercase` e a construção dos subconjuntos, que se refere nas perguntas.

## Perguntas que o docente pode fazer

1. **Onde está o não determinismo?** Na célula (q₀, «c»): tem quatro estados, q₀ e o primeiro de cada código. E nos pares que não estão na tabela, que levam a nenhum estado.
2. **Como sabem em que estado está a máquina?** Não está num só: está num conjunto. O `_active` guarda-o, e cada tecla calcula o conjunto novo como a união de para onde vai cada estado (P5 p.13).
3. **O que acontece a um código a meio, se carregar numa seta?** A seta é o símbolo `?`. Nenhum ramo tem regra para ele, por isso todos morrem, e o conjunto volta a {q₀}.
4. **Porque é que q₀ nunca sai do conjunto?** Porque tem um laço em todos os 27 símbolos. É isso que deixa começar um código em qualquer tecla, sem recomeçar a máquina à mão.
5. **Isto não se podia fazer com um DFA?** Podia. Qualquer NDFA tem um DFA equivalente, em que cada estado é um conjunto de estados do NDFA: a construção dos subconjuntos, que não está nos slides. A simulação faz o mesmo à medida, só com os conjuntos que aparecem. Uma árvore de prefixos também dava um DFA, mas, quando uma letra falha, tinha de recomeçar à mão, e «cocoral» perdia-se (ADR 0061).
6. **Porque é que o estado de um código completo não tem regras?** Para sair do conjunto na tecla seguinte. Assim o código reconhece-se uma vez de cada vez que se escreve, e não em todas as teclas depois.
7. **Porquê `frozenset` e não `set`?** Os conjuntos da tabela e o conjunto ativo nunca se mudam: troca-se o conjunto inteiro por um novo. Um `frozenset` garante isso, e pode ir dentro de outros conjuntos ou ser chave.
