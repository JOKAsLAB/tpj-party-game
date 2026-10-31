# `party/core/state.py`

O formato do estado, comum aos três minijogos. Um `State` é a fotografia de um tick acabado: o que o desenho desenha, o que a IA lê para decidir e o que o anfitrião manda pela rede ao outro PC. Este ficheiro tem a parte comum (cabeçalho, validação, `pack` e `unpack`); cada minijogo acrescenta o seu corpo, como o `HockeyState` em `party/minigames/hockey/state.py`. A decisão está no ADR 0008.

## O código, bloco a bloco

### Importações

```python
import math
import struct
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import IntEnum, IntFlag
from typing import ClassVar, Self
```

- `math`, para o `isfinite`, que apanha NaN e infinitos.
- `struct`, para o formato binário (P8 p.20).
- `ABC` e `abstractmethod`: o `State` é abstrato; só os estados dos minijogos se criam.
- `IntEnum`: uma enumeração cujos valores são inteiros, para o id do minijogo caber num byte.
- `IntFlag`: uma enumeração de bits que se juntam com `|`. Aqui só serve de limite ao tipo dos eventos: cada minijogo define o seu.
- `Self` é "a classe em que o método está a ser chamado": `HockeyState.unpack` devolve um `HockeyState`, não um `State` qualquer. Está fora dos slides.

### O tick, o cabeçalho e o id do minijogo

```python
MAX_TICK: int = 2**32 - 1  # the tick travels as an unsigned 32-bit integer

_HEADER: struct.Struct = struct.Struct("!BIH")  # minigame id, tick, event bits; network byte order


def check_tick(tick: int) -> None:
    """Ticks count from 0 and must fit the 4 bytes they travel in."""
    if not 0 <= tick <= MAX_TICK:
        raise ValueError(f"tick must be in [0, {MAX_TICK}], got {tick}")


class MinigameId(IntEnum):
    HOCKEY = 1
```

- O tick conta os passos da simulação desde o início do minijogo e viaja em 4 bytes sem sinal, por isso vai de 0 a 2³² − 1. A 60 ticks por segundo, isso dá mais de dois anos de jogo. `check_tick` serve os estados e os comandos (`commands.py` importa-a daqui); sem ela, um tick negativo só dava erro no `pack`, com um `struct.error` em vez de um `ValueError`.
- Todos os estados começam pelo mesmo cabeçalho: o minijogo (`B`, 1 byte), o tick (`I`, 4 bytes) e os eventos (`H`, 2 bytes, inteiro sem sinal de 16 bits, ou seja, 16 eventos possíveis). São 7 bytes, na ordem de rede (`!`), como nos comandos e no protótipo.
- O id do minijogo serve para apanhar um engano: se o PC espera um estado do hóquei e chega outro, dá erro em vez de ler lixo. A Pinta e a petanca ganham o seu id quando entrarem.

### `State`: a fotografia de um tick

```python
@dataclass(frozen=True, slots=True)
class State[E: IntFlag](ABC):
    """One finished tick, never changed after it is made (the idea of Double Buffer, P4):
    the renderer, the AI and the network never see a world halfway through an update.
    `E` is the minigame's event flags, so `GOAL in state.events` is checked by the type checker."""

    tick: int
    events: E

    MINIGAME: ClassVar[MinigameId]
    EVENT_BITS: ClassVar[int]
    BODY: ClassVar[struct.Struct]
```

- A ideia é a do Double Buffer da P4 p.23: quem lê nunca vê o mundo a meio de uma atualização. No slide há dois buffers que se trocam; aqui, o minijogo atualiza o seu mundo (o buffer de trás) e, no fim do tick, faz um `State` novo e imutável (o da frente). É uma cópia, não uma troca, e é isso que se diz se perguntarem: a intenção do padrão mantém-se, a mecânica é outra.
- `frozen=True`: ninguém altera um estado depois de feito. O desenho, a IA e a rede podem lê-lo ao mesmo tempo sem se estragarem uns aos outros.
- `tick` e `events` são os campos de todos os minijogos. `events` é um campo de bits: cada bit é uma coisa que aconteceu neste tick (golo, choque), definida por cada minijogo.
- `[E: IntFlag]` torna a classe genérica: `E` é o tipo dos eventos de cada minijogo, e o hóquei declara-se `HockeyState(State[HockeyEvent])`. Assim, `HockeyEvent.GOAL in state.events` é verificado pelo pyright no som e no desenho, e um evento de outro minijogo dá erro antes de correr. Em runtime o `E` desaparece (o Python não verifica tipos), por isso o `_from_body` continua a converter o número que chega num `HockeyEvent`. É a sintaxe de genéricos do Python 3.12 (PEP 695), fora dos slides. A decisão está no ADR 0009.
- As três `ClassVar` são o que cada minijogo tem de dizer: o seu id, os bits de evento que existem e o formato do corpo.

### `__post_init__` e `_validate`: validar o estado

```python
    def __post_init__(self) -> None:
        check_tick(self.tick)
        # int() first: ~ on an IntFlag only flips the bits the flag defines, so it would give 0.
        unknown = int(self.events) & ~int(self.EVENT_BITS)
        if unknown:
            raise ValueError(f"unknown event bits {unknown:#x}")
        if not all(math.isfinite(value) for value in self._body_values()):
            raise ValueError(f"{type(self).__name__} holds a NaN or an infinite number")
        self._validate()

    def _validate(self) -> None:
        """Checks of one minigame; the tick, the events and the numbers are already checked."""
```

- Corre sempre que se cria um estado: no anfitrião, no fim de cada tick, e no outro PC, ao chegar um pacote. São quatro verificações: o tick, os eventos, os números e as regras de cada minijogo.
- `~EVENT_BITS` são todos os bits que nenhum evento usa; o `&` com `events` deixa só os que estão ligados sem deverem. Se sobrar algum, o estado é rejeitado: veio de uma versão diferente do jogo ou de um pacote estragado.
- O `int()` antes do `~` corrige um erro que o teste `test_unknown_event_bit_is_rejected` apanhou. No hóquei, `EVENT_BITS` é um `IntFlag`, e desde o Python 3.11 o `~` de um `IntFlag` inverte só os bits que a enumeração define: `~HockeyEvent(7)` dá 0, não "todos os outros bits". Sem o `int()`, a verificação nunca disparava. Está fora dos slides.
- `{unknown:#x}` mostra o número em hexadecimal, com `0x` à frente.
- Os números do corpo têm de ser finitos. Um `float32` pode trazer NaN ou infinito, e o `struct` lê-os sem reclamar; o desenho rebentava depois com `int(nan)`, longe da causa. O `math.isfinite` apanha os dois logo à entrada. A verificação usa o `_body_values` que o `pack` já usa, por isso serve qualquer minijogo sem código novo.
- `_validate` é para as regras de cada minijogo (no hóquei, o marcador cabe num byte). Na base não faz nada. As subclasses redefinem-no, em vez de redefinirem o `__post_init__`, e assim nenhuma pode esquecer as verificações comuns.

### `_body_values` e `_from_body`: o que cada minijogo escreve

```python
    @abstractmethod
    def _body_values(self) -> tuple[float | int, ...]:
        """The fields after the header, in `BODY` order."""

    @classmethod
    @abstractmethod
    def _from_body(cls, tick: int, events: int, values: tuple[float | int, ...]) -> Self:
        """Rebuild the state from the header fields and the unpacked `BODY`."""
```

- A base sabe empacotar o cabeçalho; não sabe o que é um disco ou um taco. Cada minijogo diz como os seus campos viram uma lista de números (`_body_values`) e como uma lista de números volta a ser um estado (`_from_body`).
- O `pack` e o `unpack` da base chamam estes dois. Este arranjo, a base com o algoritmo e as subclasses com os passos, chama-se Template Method (Gang of Four) e está fora dos slides. Parece-se com o Subclass Sandbox da P4 pp.28–29, mas ao contrário: aqui é a base que chama a subclasse.

### `packed_size`, `pack` e `unpack`

```python
    @classmethod
    def packed_size(cls) -> int:
        return _HEADER.size + cls.BODY.size

    def pack(self) -> bytes:
        """Binary form for the network (P8 p.20), the same size every tick."""
        return _HEADER.pack(self.MINIGAME, self.tick, self.events) + self.BODY.pack(*self._body_values())

    @classmethod
    def unpack(cls, data: bytes) -> Self:
        if len(data) != cls.packed_size():
            raise ValueError(f"{cls.__name__} takes {cls.packed_size()} bytes, got {len(data)}")
        minigame, tick, events = _HEADER.unpack_from(data)
        if minigame != cls.MINIGAME:
            raise ValueError(f"expected minigame {cls.MINIGAME}, got {minigame}")
        return cls._from_body(tick, events, cls.BODY.unpack_from(data, _HEADER.size))
```

- O tamanho é fixo por minijogo: o cabeçalho e o corpo. Não é preciso campo de tamanho, e um pacote com o tamanho errado rejeita-se logo, antes de ler um byte.
- A P8 p.20 recomenda protocolos binários, por serem menores e se fragmentarem menos. Em texto (JSON, por exemplo), o mesmo estado do hóquei teria várias vezes o tamanho e precisava de ser interpretado a cada pacote.
- `unpack` é um `classmethod`: chama-se na classe (`HockeyState.unpack(dados)`), porque ainda não há objeto. Quem chama já sabe que minijogo se está a jogar (escolheu-se no lobby), e o id no cabeçalho confirma-o.
- `unpack_from(data, _HEADER.size)` lê o corpo a partir do byte 7, sem copiar os bytes.
- O `_from_body` cria o estado, e o `__post_init__` valida os eventos. Um estado que chega pela rede passa pela mesma validação que um feito no anfitrião.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Double Buffer: ninguém lê um estado a meio | P4 p.23 | `State` imutável, um por tick |
| Subclass Sandbox (comparado) | P4 pp.28–29 | `_body_values` e `_from_body` |
| Protocolo binário | P8 p.20 | `_HEADER`, `pack`, `unpack` |
| MTU | P8 p.7 | tamanho fixo e pequeno (ver o `HockeyState`) |

Fora dos slides: Template Method, `Self`, `IntEnum`, o `~` dos `IntFlag` no Python 3.11+, a ordem dos bytes (`!`), os genéricos (`State[E]`, PEP 695).

## Perguntas que o docente pode fazer

1. **Porque é que o desenho lê um `State` e não as entidades do jogo?** Porque, em rede, o PC que não é anfitrião não tem entidades: só recebe o estado. Se o desenho lesse as entidades, teria de haver um segundo desenho para esse PC (ADR 0008).
2. **Onde está o Double Buffer?** Na ideia: o minijogo atualiza o seu mundo e só no fim do tick faz o `State` que os outros leem, por isso ninguém vê o mundo a meio (P4 p.23). No slide os dois buffers trocam-se; aqui faz-se uma cópia nova por tick.
3. **Uma cópia por tick não custa memória?** Custa um objeto pequeno por tick, com dez corpos no hóquei. Na Pinta, com centenas de gotas, mede-se antes de decidir.
4. **Porque é que o estado é imutável?** Porque o desenho, a IA e a rede o leem. Se um deles o pudesse mudar, os outros veriam valores que o jogo nunca teve.
5. **Porque tamanho fixo?** Valida-se só pelo tamanho, não precisa de campo de comprimento e lê-se sempre da mesma maneira. O preço é mandar sempre tudo, mesmo o que não mudou. Serve o hóquei e a petanca; a Pinta manda só as diferenças (P8 p.20), que têm tamanho variável, e o contrato muda nessa altura (limitação escrita no ADR 0008).
6. **Para que serve o id do minijogo no cabeçalho?** Para rejeitar um pacote de outro minijogo em vez de o ler como se fosse deste.
7. **E se chegar um bit de evento que não existe, ou um NaN?** `ValueError` nos dois casos. Quer dizer versões diferentes do jogo nos dois PCs ou um pacote estragado.
8. **Que erro apanharam os testes aqui?** O `~` de um `IntFlag` só inverte os bits definidos, por isso a verificação de eventos desconhecidos dava sempre 0. O teste falhou, e a correção foi passar para `int` antes de inverter.
9. **Porque é que o `State` é genérico nos eventos?** Para o som e o desenho escreverem `HockeyEvent.GOAL in state.events` com o tipo verificado antes de correr. Com `events: int`, cada leitor teria de converter à mão, e um evento de outro minijogo só dava erro (ou silêncio) em runtime. O genérico não muda nada quando o programa corre: a conversão no `_from_body` continua a ser precisa (ADR 0009).
