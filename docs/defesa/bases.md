# Bases: o Python que o nosso código usa

**Em resumo:** antes de perceber os padrões e os algoritmos da matéria, é preciso ler o Python em que estão escritos. Este ficheiro explica, do zero e com exemplos pequenos, cada peça de Python que aparece no projeto. As explicações dos outros ficheiros apontam para aqui em vez de repetirem.

Não é matéria dos slides: é a língua em que a matéria está escrita. Na defesa, o docente pergunta pelos padrões e pelas decisões, mas pode perguntar "o que faz esta linha?", e a resposta está aqui. Cada exemplo corre tal como está, com o Python do `.venv`.

## Índice

1. [Palavras do jogo](#palavras-do-jogo): tick, frame, estado, controlador
2. [Módulos e imports](#módulos-e-imports)
3. [Variáveis e type hints](#variáveis-e-type-hints)
4. [Funções](#funções)
5. [match: escolher pelo valor](#match-escolher-pelo-valor), e pela classe
6. [Erros: raise, try e with](#erros-raise-try-e-with)
7. [Classes e objetos](#classes-e-objetos)
8. [Herança e classes abstratas](#herança-e-classes-abstratas)
9. [isinstance: de que tipo é um valor](#isinstance-de-que-tipo-é-um-valor)
10. [Protocol: contrato sem herança](#protocol-contrato-sem-herança)
11. [Dataclasses](#dataclasses)
12. [Da classe e não do objeto: ClassVar, classmethod, property, Self](#da-classe-e-não-do-objeto-classvar-classmethod-property-self)
13. [Genéricos](#genéricos)
14. [Geradores: yield e yield from](#geradores-yield-e-yield-from)
15. [Enum, IntEnum e IntFlag](#enum-intenum-e-intflag)
16. [Bytes e struct](#bytes-e-struct)
17. [Números especiais: NaN, infinito e float32](#números-especiais-nan-infinito-e-float32)
18. [Tempo em nanossegundos](#tempo-em-nanossegundos)
19. [Filas e threads: deque, SimpleQueue e Thread](#filas-e-threads-deque-simplequeue-e-thread)
20. [Testes com unittest](#testes-com-unittest)
21. [Medir: tracemalloc e cProfile](#medir-tracemalloc-e-cprofile)
22. [Linha de comandos e variáveis de ambiente](#linha-de-comandos-e-variáveis-de-ambiente)

## Palavras do jogo

Quatro palavras aparecem em todos os ficheiros. A matéria completa de cada uma está em `p04_padroes.md`.

- **Tick:** um passo da simulação. O jogo avança como um relógio que faz "tic" 60 vezes por segundo, e em cada tic as regras correm uma vez: o taco anda, o disco anda, vê-se se houve golo. O tick é o número desse passo (0, 1, 2…).
- **Frame:** uma imagem desenhada no ecrã. O desenho pode ir mais depressa ou mais devagar do que os ticks; por isso são coisas separadas (Game Loop, P4).
- **Estado (`State`):** a fotografia do jogo no fim de um tick: onde está cada coisa, o resultado, o que aconteceu. Depois de tirada, a fotografia não muda.
- **Controlador:** quem decide o que um jogador quer fazer: o teclado, a IA ou a rede. Entrega **comandos**, como "andar para a esquerda" (Command, P4).

## Módulos e imports

Um ficheiro `.py` é um **módulo**. Uma pasta com módulos é um **pacote**. `party/core/commands.py` é o módulo `party.core.commands`.

**Problema:** usar código que está noutro ficheiro; o `import` traz o módulo inteiro, ou só um nome dele.

```python
import math                          # traz o módulo inteiro: usa-se math.sqrt(2)
from dataclasses import dataclass    # traz só um nome: usa-se dataclass diretamente
```

- O `__init__.py` dentro de uma pasta diz ao Python que a pasta é um pacote. Os nossos estão vazios.
- Um nome que começa por `_` (como `_HEADER`) quer dizer "interno a este ficheiro". O Python não o esconde, mas é uma convenção: quem está de fora não lhe deve tocar.
- `python -m party` corre o pacote `party`, a partir do ficheiro `party/__main__.py`.

## Variáveis e type hints

Uma variável é um nome para um valor. Um **type hint** (anotação de tipo) diz que tipo de valor se espera ali. O Python não o obriga quando o programa corre; quem o verifica é o editor (o Pyright), antes de correr, e apanha erros como somar um texto a um número.

**Problema:** dizer que tipo de valor cabe em cada nome, para o editor apanhar enganos antes de correr; o type hint vem depois dos dois pontos.

```python
lives: int = 3                 # número inteiro
speed: float = 2.5             # número com vírgula
paused: bool = False           # verdadeiro ou falso
name: str = "hockey"           # texto
data: bytes = b"\x01\x02"      # bytes, como chegam da rede
best: float | None = None      # um float ou nada: o | quer dizer "ou"
```

Os tipos que juntam vários valores:

**Problema:** guardar vários valores juntos, cada coleção com a forma que serve; o type hint diz também o tipo do que ela leva.

```python
point: tuple[float, float] = (1.0, 2.0)   # tuplo: tamanho fixo, não muda
scores: list[int] = [0, 0]                # lista: pode crescer e mudar
by_id: dict[int, str] = {1: "Move"}       # dicionário: chave → valor
keys: frozenset[int] = frozenset({119, 115})  # conjunto que não muda; "x in keys" é muito rápido
values: tuple[float, ...] = (1.0, 2.0, 3.0)   # tuplo de qualquer tamanho, tudo float
```

- Um **conjunto** (`set`, ou `frozenset` se não muda) guarda cada valor uma vez, sem ordem. Juntam-se e comparam-se com operadores:

**Problema:** juntar valores sem repetidos e perguntar o que dois grupos têm em comum; o conjunto faz a união, a interseção e a inclusão com um operador cada.

```python
a, b = frozenset({1, 2}), frozenset({2, 3})
print(a | b, a & b, {1} <= a)        # frozenset({1, 2, 3}) frozenset({2}) True
print(frozenset().union(a, b, {9}))  # frozenset({1, 2, 3, 9}): a união de vários de uma vez
print(frozenset().union(*[a, b]))    # frozenset({1, 2, 3}): a | b, com os conjuntos numa lista; o * espalha-a
```

  `|` é a união (o que está num ou no outro), `&` a interseção (o que está nos dois) e `<=` pergunta se um está todo dentro do outro. Os estados ativos do NDFA dos códigos são um `frozenset` (`p05_fsm.md`).
- `Sequence[X]` (de `collections.abc`) quer dizer "qualquer coisa que se percorre por ordem e se lê por índice": uma lista ou um tuplo. Usa-se quando uma função só precisa de ler, para aceitar os dois.
- `Callable[[int], Command]` quer dizer "uma função que recebe um `int` e devolve um `Command`".
- `Any` quer dizer "qualquer tipo"; usa-se quando o tipo exato não interessa.
- Uma constante escreve-se em maiúsculas (`TICK_RATE`). O Python deixa mudá-la, mas a convenção diz que não se muda. É a regra "sem números mágicos": em vez de `60` solto no código, um nome que diz o que o número é.

## Funções

**Problema:** dar um nome a um bloco de código e usá-lo com valores diferentes; a função recebe argumentos, alguns com valor por omissão, e devolve um resultado.

```python
def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    """Keep value between low and high."""
    return max(low, min(high, value))

print(clamp(1.5))            # 1.0: low e high ficam com o valor por omissão
print(clamp(-3.0, -1.0))     # -1.0
```

- `def` cria a função; `-> float` diz o que ela devolve; `-> None` quer dizer que não devolve nada.
- O texto entre `"""` logo a seguir é a **docstring**: a explicação da função, que o editor mostra. As nossas dizem que padrão da matéria implementam (ex.: `Command (P4 pp.3-7)`).
- O `*` antes de uma lista ou tuplo **espalha-o** em argumentos separados:

**Problema:** dar os valores de um tuplo a uma função que os quer separados; o `*` espalha-o em argumentos.

```python
def area(width: float, height: float) -> float:
    return width * height

size = (3.0, 4.0)
print(area(*size))           # o mesmo que area(3.0, 4.0): dá 12.0
```

- Uma **list comprehension** cria uma lista ou um dicionário numa linha: `{c.TYPE_ID: c for c in types}` lê-se "para cada `c` em `types`, a chave `c.TYPE_ID` com o valor `c`".
- Um **`lambda`** é uma função pequena, sem nome, numa linha: `lambda dx, dy: dx + dy` é o mesmo que um `def` que recebe `dx` e `dy` e devolve a soma. Usa-se para passar uma função a outra, como a função de suporte ao GJK (`party/physics/gjk.py`). Uma função definida dentro de outra (um `def` dentro de um `def`) faz o mesmo com mais linhas, e vê as variáveis da de fora.

## match: escolher pelo valor

O `match` escolhe um bloco de código conforme um valor, como uma série de `if`/`elif` sobre a mesma coisa, mas mais fácil de ler quando há muitos casos.

**Problema:** escolher entre muitos casos conforme um valor, sem uma escada de `if`; cada `case` compara um padrão, e o `_` apanha o resto.

```python
def describe(op: str) -> str:
    match op:
        case "PUSH":
            return "põe um número"
        case "MUL":
            return "multiplica"
        case _:
            return "não conheço"

print(describe("MUL"), "|", describe("JUMP"))   # multiplica | não conheço
```

- Cada `case` compara o valor com um padrão; corre o primeiro que bate certo. O `_` bate com tudo: é o "senão".
- Funciona com números, textos e enums (`case Op.PUSH:`). A VM dos power-ups usa-o para escolher o que faz cada instrução (`codigo/party/minigames/hockey/bytecode.md`).
- Existe desde o Python 3.10 (PEP 634).

Também escolhe pela **classe** do valor, e tira-lhe os campos ao mesmo tempo:

**Problema:** saber que mensagem chegou e ler-lhe os campos, de uma vez; o `case` pergunta pela classe e tira os campos.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Join:
    udp_port: int


@dataclass(frozen=True)
class Ready:
    pass


def describe(message: Join | Ready) -> str:
    match message:
        case Join(port):
            return f"quer entrar, UDP na porta {port}"
        case Ready():
            return "está pronto"


print(describe(Join(50001)))   # quer entrar, UDP na porta 50001
print(describe(Ready()))       # está pronto
```

- `case Join(port):` bate se a mensagem for um `Join`, e põe o primeiro campo dele em `port`. É um `isinstance` e uma leitura dos campos numa só linha.
- A ordem dos campos vem do `__match_args__`, que a `@dataclass` escreve sozinha pela ordem em que os campos estão declarados ([Dataclasses](#dataclasses)).
- `case Ready():`, com os parênteses vazios, só pergunta pela classe. Sem eles, `case Ready:` seria um nome novo, que bate com tudo e guarda lá a mensagem; com outro `case` a seguir, o Python nem aceita o código (`SyntaxError`).
- O lobby usa-o para pôr cada mensagem em bytes: um `case` por tipo de mensagem, com os campos que cada uma leva ([`lobby.md`](codigo/party/net/lobby.md)).

## Erros: raise, try e with

Quando algo está errado, o código **lança um erro** com `raise`. O programa para ali, a não ser que alguém o apanhe.

**Problema:** um valor errado tem de parar o programa ali, a não ser que alguém saiba tratá-lo; o `raise` lança o erro, e o `try` apanha-o.

```python
def check_axis(value: float) -> None:
    if not -1.0 <= value <= 1.0:
        raise ValueError(f"axis must be in [-1, 1], got {value}")

try:
    check_axis(50.0)
except ValueError as error:
    print("rejeitado:", error)
```

- `ValueError` é o erro de "o tipo está certo mas o valor não". É o que o nosso código lança quando chega lixo pela rede.
- O `f"...{value}"` é uma **f-string**: o que está entre `{}` é substituído pelo valor.
- Regra do projeto: nunca se apanha um erro para o esconder. Ou se trata, ou deixa-se rebentar.
- `try ... finally` garante que um bloco corre mesmo que haja erro. O `app.py` usa-o para fechar a janela do pygame aconteça o que acontecer.
- `with` faz o mesmo de forma automática: `with open("f.txt") as f:` fecha o ficheiro no fim, mesmo com erro. Nos testes, `with self.assertRaises(ValueError):` quer dizer "o código aqui dentro tem de lançar este erro".

## Classes e objetos

Uma **classe** é um molde; um **objeto** é uma coisa feita com esse molde. A classe `Paddle` descreve o que é um taco; cada taco em jogo é um objeto.

**Problema:** ter vários tacos, cada um com os seus dados e todos com as mesmas ações; a classe é o molde, e cada objeto guarda os seus atributos.

```python
class Paddle:
    def __init__(self, x: float) -> None:
        self.x = x                       # atributo: um dado de cada objeto

    def move(self, dx: float) -> None:   # método: uma ação do objeto
        self.x += dx

left = Paddle(100.0)
right = Paddle(700.0)
left.move(5.0)
print(left.x, right.x)                   # 105.0 700.0: cada objeto tem os seus dados
```

- `__init__` corre quando o objeto é criado e prepara os atributos.
- `self` é o próprio objeto. Em `left.move(5.0)`, dentro de `move` o `self` é o `left`.
- Juntar dados e as ações sobre eles numa classe é a ideia de OOP da P3 (estado + comportamento). Um atributo com `_` à frente (`self._keys`) é **encapsulamento**: só a própria classe lhe mexe. Numa classe feita para ser herdada, o `_` quer dizer "só esta classe e as filhas": é o *protegido* das linguagens como C++ e Java. O Python não o impõe; é um aviso a quem lê.

## Herança e classes abstratas

**Herança:** uma classe nova aproveita outra e acrescenta ou muda partes. `class Move(Command)` lê-se "um `Move` é um `Command`".

Uma **classe abstrata** é um molde incompleto: diz que métodos as filhas têm de ter, mas não se pode criar um objeto dela. Em Python faz-se com `ABC` e `@abstractmethod`.

**Problema:** obrigar todas as formas a ter um método e partilhar o código comum; a classe abstrata marca o que falta e dá o resto às filhas.

```python
from abc import ABC, abstractmethod

class Shape(ABC):
    @abstractmethod
    def area(self) -> float:
        """Each shape says how to compute it."""

    def describe(self) -> str:            # código partilhado por todas as filhas
        return f"area {self.area():.1f}"

class Square(Shape):
    def __init__(self, side: float) -> None:
        self.side = side

    def area(self) -> float:
        return self.side * self.side

print(Square(2.0).describe())             # area 4.0
try:
    Shape()                               # TypeError: não se cria uma forma "genérica"
except TypeError:
    print("Shape é abstrata")
```

- `@` antes de uma linha é um **decorador**: muda a função ou a classe logo abaixo. `@abstractmethod` marca o método como obrigatório nas filhas.
- `super()` chama o método da classe mãe. O código do jogo usa-o num só sítio (os testes também o usam): o `__init__` de cada minijogo começa por `super().__init__(...)`, para a base preparar a física e o marcador ([`minigame.md`](codigo/party/core/minigame.md)). No resto, a mãe chama um método "gancho" (`_validate`) que as filhas substituem, e assim ninguém se esquece de chamar a mãe.
- A regra do projeto é composição em vez de herança: herança curta, para dar a mesma interface e o mesmo código a várias classes (`Command` → `Move`; `State` → `HockeyState`; `Minigame` → `HockeySimulation`). A cadeia mais funda é a dos ecrãs das salas, com três níveis: `Screen` → `PanelScreen` → `RoomScreen` → `HostRoomScreen` (README, Arquitetura).

## isinstance: de que tipo é um valor

O `isinstance(valor, Classe)` pergunta se um valor é daquela classe, ou de uma filha dela.

**Problema:** separar valores de tipos diferentes que vêm misturados; o `isinstance` pergunta pela classe, e conta a herança.

```python
print(isinstance(3.0, float), isinstance(3, float))      # True False
print(isinstance(True, int))                              # True: um bool também é um int
values = [1.5, b"\x00\x01", 2.0]
print([value for value in values if not isinstance(value, bytes)])  # [1.5, 2.0]
```

- Conta a herança: um `bool` é filho de `int`, por isso também é um `int`. O mesmo vale para as nossas classes: um `HostLobby` é um `Lobby`.
- Serve para separar valores de tipos diferentes que vêm misturados. A base `State`, ao nascer, confere que nenhum número do corpo é NaN ou infinito, e só olha para os `float`, porque só eles o podem ser ([`state.md`](codigo/party/core/state.md)); o estado da Pinta separa o chão, em bytes, dos números.
- E para saber de que lado da sala se está: a partida da petanca em rede pergunta se o lobby é o do anfitrião (`HostLobby`) ou o do convidado (`GuestLobby`), porque cada lado monta a partida à sua maneira ([`matches.md`](codigo/party/matches.md)).
- Em vez de perguntar pelo tipo, o mais comum é deixar cada classe responder ao mesmo método (polimorfismo). O `isinstance` fica para dados que vêm de fora ou misturados, e para estes poucos casos.

## Protocol: contrato sem herança

Um `Protocol` diz "quem quiser servir aqui tem de ter estes métodos", sem obrigar a herdar de nada. É como uma tomada: qualquer aparelho com a ficha certa encaixa, seja um secador ou um carregador. Chama-se **duck typing**: "se anda como um pato e faz quack, é um pato".

**Problema:** aceitar qualquer objeto que tenha os métodos certos, sem o obrigar a herdar de nada; o `Protocol` descreve a forma, e o Pyright confere-a.

```python
from typing import Protocol

class Speaker(Protocol):
    def speak(self) -> str: ...

class Duck:                               # não herda de Speaker
    def speak(self) -> str:
        return "quack"

def greet(who: Speaker) -> str:
    return who.speak()

print(greet(Duck()))                      # quack: o Pyright aceita, porque Duck tem speak
```

- O `...` é um corpo vazio: o `Protocol` só descreve o método.
- Diferença para a classe abstrata: a abstrata pode partilhar código com as filhas (o `describe` acima); o `Protocol` não partilha nada, só verifica a forma. Usamos `Protocol` quando não há código a partilhar (`Controller`, `Simulation`), e uma classe abstrata quando há (`Command`, `State`).
- Vantagem nos testes: um controlador falso de três linhas cumpre o contrato sem herdar de nada do motor.

## Dataclasses

Uma **dataclass** é uma classe feita sobretudo para guardar dados. O `@dataclass` escreve sozinho o `__init__` (criar), o `__eq__` (comparar com `==`) e o `__repr__` (o texto que aparece no `print`), a partir da lista de campos.

**Problema:** numa classe só de dados, o `__init__`, a comparação e o texto escrevem-se à mão, e nada impede um objeto inválido ou mudado; o `@dataclass` escreve-os, o `frozen` impede mudanças e o `__post_init__` valida.

```python
from dataclasses import astuple, dataclass

@dataclass(frozen=True, slots=True)
class Point:
    x: float
    y: float = 0.0                        # valor por omissão

    def __post_init__(self) -> None:      # corre logo a seguir ao __init__
        if self.x < 0:
            raise ValueError("x must not be negative")

p = Point(3.0)
print(p)                                  # Point(x=3.0, y=0.0)
print(p == Point(3.0, 0.0))               # True: compara os campos
print(astuple(p))                         # (3.0, 0.0): os campos, por ordem
try:
    p.x = 5.0                             # frozen: não se pode mudar
except AttributeError:
    print("congelado")
```

- `frozen=True` (**imutável**): depois de criado, o objeto não muda. Usamos nos comandos e nos estados, que são factos sobre um tick: podem passar por filas, pela rede e por várias partes do código sem ninguém os alterar pelo caminho.
- `slots=True`: os campos ficam numa estrutura fixa em vez de num dicionário por objeto. Gasta menos memória, lê mais depressa e dá erro se alguém escrever um campo com o nome errado (`p.xx = 1`).
- `__post_init__`: onde se valida. Um objeto inválido nem chega a existir.
- `eq=False` (no `Body` da física) desliga a comparação por campos: dois corpos com os mesmos valores continuam a ser dois corpos diferentes.
- `astuple(obj)` dá os valores dos campos por ordem; `replace(obj, x=5.0)` dá uma cópia com um campo trocado (o original não muda).
- Um **`NamedTuple`** (de `typing`) é a forma mais leve do mesmo: um tuplo com nomes nos campos. É imutável, compara-se pelos valores e pode ser chave de um dicionário ou valor de um conjunto, como um tuplo.

**Problema:** dar nomes aos campos de um tuplo sem perder o que o tuplo tem de bom; o `NamedTuple` lê-se pelo nome ou pela posição e compara-se pelos valores.

```python
from typing import NamedTuple

class CodeState(NamedTuple):
    code: str
    matched: int

state = CodeState("coral", 2)
print(state.code, state[1])                  # coral 2: pelo nome ou pela posição
print(state == CodeState("coral", 2))        # True
print({state: "ativo"}[CodeState("coral", 2)])  # ativo: serve de chave
```

## Da classe e não do objeto: ClassVar, classmethod, property, Self

Alguns dados e métodos pertencem à classe inteira, não a cada objeto.

**Problema:** um dado comum a todos os objetos, uma forma de os criar além do `__init__` e um valor calculado que se lê como um campo; o `ClassVar`, o `@classmethod` e o `@property`, por esta ordem.

```python
from dataclasses import dataclass
from typing import ClassVar, Self

@dataclass(frozen=True, slots=True)
class Move:
    x: float
    TYPE_ID: ClassVar[int] = 1            # da classe: todos os Move têm o tipo 1

    @classmethod
    def stopped(cls) -> Self:             # chama-se na classe: Move.stopped()
        return cls(0.0)

    @property
    def is_stopped(self) -> bool:         # lê-se como um campo: m.is_stopped, sem ()
        return self.x == 0.0

m = Move.stopped()
print(m, m.TYPE_ID, m.is_stopped)         # Move(x=0.0) 1 True
```

- `ClassVar`: um atributo da classe. Não é campo da dataclass: não entra no `__init__` nem no `astuple`.
- `@classmethod`: o método recebe a classe (`cls`) em vez de um objeto (`self`). Serve para "fábricas", métodos que criam objetos (`State.unpack(dados)` cria um estado a partir de bytes).
- `@property`: um método que se lê como um campo. Serve para mostrar um valor sem deixar que o mudem de fora (o `GameLoop` mostra `tick` assim).
- `Self` quer dizer "o tipo da classe em que estou". Em `HockeyState.unpack(...)`, o Pyright sabe que sai um `HockeyState`, e não só um `State`.

## Genéricos

Um **genérico** é uma classe com um tipo "por preencher", como uma caixa com uma etiqueta que se escreve depois. `list[int]` é uma lista com a etiqueta "int".

**Problema:** uma classe que serve para vários tipos, sem o editor perder o tipo de cada uso; o `[T]` deixa o tipo por preencher.

```python
class Box[T]:                             # T: o tipo fica por preencher
    def __init__(self, item: T) -> None:
        self.item = item

    def get(self) -> T:
        return self.item

numbers = Box(3)                          # o Pyright sabe que é Box[int]
print(numbers.get() + 1)                  # 4: e sabe que get() dá um int
```

- No nosso código: `class GameLoop[S: State[Any]]` lê-se "um game loop para um tipo de estado `S`, que tem de ser um `State`". Com isso, o loop do hóquei sabe que os seus estados são `HockeyState`, e a IA lê `state.puck` sem conversões.
- `[S: State[Any]]` põe um limite à etiqueta: só serve um tipo que seja um `State`.
- Esta forma de escrever (`class X[T]:`) é do Python 3.12 (PEP 695). Em código mais antigo vê-se `TypeVar` e `Generic[T]`, que fazem o mesmo.

## Geradores: yield e yield from

Um **gerador** é uma função que pode parar a meio e continuar depois, do sítio onde parou. É como ler um livro com um marcador: fecha-se, e na próxima vez abre-se na mesma página. Serve para partir um trabalho longo em pedaços, e fazer um pedaço de cada vez.

**Problema:** partir um trabalho longo em pedaços e fazer um de cada vez, sem perder onde se ia; o `yield` pausa a função, e o `yield from` passa para fora as pausas de outra.

```python
from collections.abc import Generator

def count_to(limit: int) -> Generator[None, None, int]:
    total = 0
    for number in range(1, limit + 1):
        total += number
        yield                             # pausa aqui: um passo feito
    return total                          # o resultado, no fim

def twice(limit: int) -> Generator[None, None, int]:
    first = yield from count_to(limit)    # corre o outro até ao fim, com as pausas dele
    second = yield from count_to(limit)
    return first + second

work = twice(3)
steps = 0
while True:
    try:
        next(work)                        # um passo
        steps += 1
    except StopIteration as done:         # acabou: o return vem em done.value
        print(steps, done.value)          # 6 12
        break
```

- **`yield`:** uma função com `yield` no corpo, ao ser chamada, não corre: dá um gerador parado no início. Cada `next(work)` corre-a até ao `yield` seguinte e para aí.
- **`return`:** quando a função acaba, o `next` lança `StopIteration`, e o valor do `return` vem em `done.value`.
- **`yield from`:** corre outro gerador até ao fim, passando para fora cada pausa dele, e dá o `return` dele. É assim que um gerador chama outro sem perder as pausas: por isso `twice(3)` pausa 6 vezes.
- **`Generator[None, None, int]`:** o tipo diz o que cada `yield` dá (aqui nada), o que se pode mandar para dentro (nada) e o que o `return` dá (um `int`).
- **`yield from ()`:** corre um gerador vazio. Não pausa nenhuma vez, mas faz da função um gerador, que acaba logo no primeiro `next`.
- No nosso código: a procura da petanca (`search.py`) é um gerador. A IA dá-lhe um passo por tick, e o jogo nunca para enquanto ela pensa.

## Enum, IntEnum e IntFlag

Um **Enum** é uma lista fechada de valores com nome, em vez de números soltos.

**Problema:** trocar números soltos por nomes, e juntar vários acontecimentos num só número; o `IntEnum` dá um nome a cada valor, e o `IntFlag` dá um bit a cada um.

```python
from enum import IntEnum, IntFlag

class MinigameId(IntEnum):
    HOCKEY = 1
    PAINT = 2

print(MinigameId.HOCKEY == 1)             # True: um IntEnum também é um int

class Event(IntFlag):
    GOAL_LEFT = 1                         # bit 0: 0b01
    GOAL_RIGHT = 2                        # bit 1: 0b10

happened = Event.GOAL_LEFT | Event.GOAL_RIGHT   # | junta: 0b11
print(Event.GOAL_LEFT in happened)        # True
print(int(happened))                      # 3
```

- `IntEnum`: cada valor é um inteiro com nome. Viaja na rede como número e lê-se no código como nome.
- `IntFlag`: cada valor é um **bit**, um interruptor ligado ou desligado. Vários eventos do mesmo tick cabem num só número: 16 eventos em 2 bytes. `|` liga bits; `in` pergunta se um bit está ligado; `&` (e) e `~` (não) servem para filtrar bits.

## Bytes e struct

Pela rede só passam **bytes**. Um byte são 8 bits e guarda um número de 0 a 255. Para mandar um número maior ou com vírgula, parte-se em vários bytes num formato combinado. O módulo `struct` faz isso.

**Problema:** mandar números pela rede, onde só passam bytes, num formato que os dois PCs leem igual; o `struct` parte-os em bytes e volta a juntá-los.

```python
import struct

header = struct.Struct("!BI")             # ! ordem da rede, B 1 byte, I 4 bytes
data = header.pack(1, 812)                # tipo 1, tick 812
print(len(data), data.hex())              # 5 010000032c
print(header.unpack(data))                # (1, 812)
```

O texto do formato diz o que vem e por que ordem:

| Código | O que é | Bytes |
|---|---|---|
| `!` | ordem da rede (big-endian: o byte mais importante primeiro) e sem bytes de enchimento | — |
| `B` | inteiro sem sinal, 0 a 255 | 1 |
| `H` | inteiro sem sinal, 0 a 65 535 | 2 |
| `I` | inteiro sem sinal, 0 a 4 294 967 295 (2³² − 1) | 4 |
| `f` | número com vírgula em `float32` | 4 |
| `4f` | quatro `f` seguidos | 16 |

- Os dois PCs têm de combinar a ordem dos bytes; o `!` fixa a da rede, a mesma do protótipo e dos protocolos da internet.
- `pack` transforma valores em bytes; `unpack` faz o contrário. `unpack_from(data, offset)` lê a partir de uma posição, sem copiar o resto: serve para ler vários comandos seguidos no mesmo pacote.
- `.size` diz quantos bytes o formato ocupa: é assim que o código sabe quanto ler.
- É o protocolo binário da P8 p.20. A alternativa, mandar texto (JSON), é mais legível mas maior: o estado do hóquei tem 51 bytes em binário e 199 em JSON (medido; `p08_rede.md`).

## Números especiais: NaN, infinito e float32

- **NaN** ("not a number") é o resultado de contas sem sentido, como `0 * infinito`. Tem uma propriedade traiçoeira: qualquer comparação com NaN dá `False`.
- **Infinito** (`math.inf`) aparece quando um número cresce para lá do que cabe.
- `math.isfinite(x)` diz se `x` é um número normal (nem NaN nem infinito). Os nossos estados recusam NaN e infinitos, porque um só NaN espalha-se por todas as contas da física.

**Problema:** o NaN escapa às comparações, e uma validação mal escrita deixa-o passar; o exemplo mostra que forma o apanha.

```python
import math

nan = float("nan")
print(nan == nan)                         # False: NaN nem é igual a si próprio
print(-1.0 <= nan <= 1.0)                 # False
print(not -1.0 <= nan <= 1.0)             # True: por isso o nosso "not a <= v <= b" apanha o NaN
print(nan < -1.0 or nan > 1.0)            # False: escrito assim, o NaN passava
print(math.isfinite(nan), math.isfinite(math.inf), math.isfinite(2.0))  # False False True
```

- **float32:** o Python guarda os números com vírgula em 8 bytes (`float64`, cerca de 16 algarismos certos). Na rede mandamo-los em 4 bytes (`f`, cerca de 7 algarismos). Ao voltar, 0.1 já não é exatamente 0.1:

**Problema:** ver quanto se perde ao mandar um número em 4 bytes; o 0.1 vai e volta pelo `struct`, e regressa com outros algarismos.

```python
import struct

print(struct.unpack("!f", struct.pack("!f", 0.1))[0])   # 0.10000000149011612
```

  Para um taco no ecrã, a diferença não se vê. Para um replay, sim: por isso um replay gravaria os comandos já descodificados.
- `//` é a divisão inteira (`7 // 2` dá `3`); `%` é o resto (`7 % 2` dá `1`).

## Tempo em nanossegundos

**Problema:** medir quanto tempo um bloco demora, sem erros de arredondamento nem saltos do relógio; o `perf_counter_ns` dá inteiros que só andam para a frente.

```python
import time

started = time.perf_counter_ns()          # relógio de alta precisão, em nanossegundos
total = sum(range(1000))
elapsed_ns = time.perf_counter_ns() - started
print(elapsed_ns >= 0)                    # True
```

- Um nanossegundo é um milésimo de milionésimo de segundo (1 s = 1 000 000 000 ns).
- `perf_counter_ns` nunca anda para trás (ao contrário da hora do relógio, que muda no acerto da hora) e dá um inteiro. Com inteiros, somar tempo a cada frame não acumula erros de arredondamento, o que interessa ao acumulador do game loop (`loop.md`).
- O valor sozinho não quer dizer nada; só a diferença entre duas leituras é útil.

## Filas e threads: deque, SimpleQueue e Thread

Uma **fila** guarda coisas pela ordem em que chegam: entra-se no fim e sai-se do princípio, como na fila do supermercado. Uma **thread** é um segundo fio de execução dentro do mesmo programa: corre ao mesmo tempo que o game loop, e pode ficar parada à espera sem o parar a ele.

**Problema:** guardar só os valores mais recentes, e passar o que chega de uma thread que espera para o game loop, que nunca pode esperar; o `deque` tira do princípio, e a `SimpleQueue` passa as coisas entre as threads.

```python
import queue
import threading
from collections import deque

recent: deque[int] = deque()
for tick in range(6):
    recent.append(tick)                   # entra no fim
    while recent[0] <= tick - 3:          # sai do princípio o que tem mais de 3 ticks
        recent.popleft()
print(list(recent))   # [3, 4, 5]

inbox: queue.SimpleQueue[str] = queue.SimpleQueue()


def listen() -> None:
    for word in ("ligou", "olá", "fechou"):
        inbox.put(word)


thread = threading.Thread(target=listen, daemon=True)
thread.start()
thread.join()   # só neste exemplo: o jogo nunca espera pela thread
print([inbox.get_nowait() for _ in range(inbox.qsize())])   # ['ligou', 'olá', 'fechou']
```

- **`deque`** (de *double-ended queue*, fila com duas pontas) junta no fim e tira do princípio sem mexer no resto. Numa `list`, o `pop(0)` empurra todos os outros elementos uma casa. O `CommandSender` guarda assim os comandos do último segundo, e o `RemoteStates` os estados que chegaram, por ordem de tick, à volta do momento que se desenha ([`remote_commands.md`](codigo/party/net/remote_commands.md), [`remote_state.md`](codigo/party/net/remote_state.md)).
- **`threading.Thread(target=...)`** prepara a thread; o `start()` põe-na a correr a função. A ligação TCP do lobby tem uma: o `connect` e cada `recv` ficam parados à espera do outro PC, e assim é a thread que espera, não o jogo ([`link.md`](codigo/party/net/link.md)).
- **`daemon=True`**: uma thread daemon não impede o programa de fechar. Se ainda estiver à espera de bytes quando a janela fecha, o Python não fica à espera dela.
- **`queue.SimpleQueue`** é uma fila feita para passar coisas entre threads sem as estragar: a thread da ligação faz `put` do que chega, e o game loop, uma vez por frame, tira tudo com `get_nowait`, que nunca espera. É o único sítio que as duas threads partilham, além do socket, por isso não é preciso um cadeado (*lock*).
- O `join()` espera que a thread acabe. Está no exemplo para o resultado sair sempre igual; o jogo nunca o chama no loop, porque parava à espera.
- A ideia vem da P7 Expanded p.27: uma tarefa de fundo (*worker*) devolve um resultado, e o loop aplica-o numa fase definida do frame. A thread e a fila são a maneira de o fazer em Python, e não estão nos slides.

## Testes com unittest

Um **teste** é código que verifica outro código: chama-o e confirma o resultado. Corre-se sempre que se muda alguma coisa, para saber logo se algo partiu.

**Problema:** saber logo, depois de cada mudança, se algo partiu; cada teste chama o código e confirma o resultado.

```python
import unittest

def double(x: int) -> int:
    return x * 2

class DoubleTest(unittest.TestCase):
    def test_doubles(self) -> None:
        self.assertEqual(double(3), 6)        # tem de ser igual

    def test_rejects_text(self) -> None:
        with self.assertRaises(TypeError):    # tem de lançar este erro
            double("a") + 1

if __name__ == "__main__":
    unittest.main()
```

- Cada classe herda de `unittest.TestCase`; cada método que começa por `test_` é um teste.
- `assertEqual`, `assertTrue`, `assertAlmostEqual` (para números com vírgula) e `assertRaises` são as verificações.
- `with self.subTest(...)`: repete a mesma verificação para vários casos; se um falhar, o relatório diz qual.
- `python -m unittest discover -s tests -t .` procura e corre todos os testes da pasta `tests/`.
- Regra do projeto: as regras, a física e a IA não usam pygame, para se testarem sem janela. Quando há um bug, primeiro escreve-se um teste que falha, depois corrige-se.
- `if __name__ == "__main__":` quer dizer "só se este ficheiro for corrido diretamente, e não importado".

## Medir: tracemalloc e cProfile

Regra do projeto: só se otimiza com números de antes e de depois. As duas ferramentas da biblioteca padrão que usamos (`tools/measure_tick.py`):

- `tracemalloc` conta a memória que o programa reserva. Serve para ver quantos bytes um tick cria e se a memória cresce sem parar (uma **fuga**).
- `cProfile` mede quanto tempo se passa em cada função. Diz onde o tempo vai antes de se mexer em alguma coisa.

## Linha de comandos e variáveis de ambiente

- `argparse` lê as opções escritas a seguir ao comando: em `python -m party --smoke 5`, o `--smoke 5` chega ao programa como o número 5.
- `os.environ` são as **variáveis de ambiente**, definições que o sistema passa ao programa. `SDL_VIDEODRIVER=dummy` diz ao pygame (que usa a biblioteca SDL) para não abrir uma janela de verdade. É assim que o smoke test corre sem ecrã.
