# `party/core/state.py`

**Em resumo:** no fim de cada tick, o jogo tira uma **fotografia** de si próprio: onde está cada coisa, o resultado, o que aconteceu. Essa fotografia chama-se `State` e, depois de tirada, nunca muda. O desenho desenha-a, a IA lê-a para decidir e, em rede, o anfitrião manda-a ao outro PC em bytes. Este ficheiro tem a parte da fotografia que é igual nos três minijogos; cada minijogo acrescenta a sua (o hóquei em `party/minigames/hockey/state.py`).

## A ideia, sem código

Pensa num jornal. A redação passa o dia a mudar artigos, mas os leitores só recebem o jornal impresso, já fechado. Ninguém lê um artigo a meio de ser escrito, e o jornal impresso não muda nas mãos de quem o lê.

Aqui, a redação é a simulação do minijogo, que mexe no mundo durante o tick. O jornal impresso é o `State`, feito no fim do tick e **imutável** (não se pode mudar). O desenho, a IA e a rede são os leitores.

Na matéria, é a ideia do **Double Buffer** (P4 p.23): quem lê nunca vê o mundo a meio de uma atualização. A decisão de ter um formato comum está no ADR 0008.

## O código, bloco a bloco

### Importações

**Problema:** a fotografia tem de se validar, de se transformar em bytes e de deixar cada minijogo acrescentar os seus campos.

```python
import math
import struct
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import IntEnum, IntFlag
from typing import ClassVar, Self
```

- `math`, para o `isfinite`, que apanha números estragados (NaN e infinitos) ([bases: NaN](../../../bases.md#números-especiais-nan-infinito-e-float32)).
- `struct`, para passar a fotografia a bytes (P8 p.20) ([bases: Bytes e struct](../../../bases.md#bytes-e-struct)).
- `ABC` e `abstractmethod`: o `State` é um molde incompleto; só os estados dos minijogos se criam ([bases: Herança e classes abstratas](../../../bases.md#herança-e-classes-abstratas)).
- `IntEnum`: uma lista fechada de valores com nome, que são inteiros. Serve para o id do minijogo caber num byte ([bases: Enum](../../../bases.md#enum-intenum-e-intflag)).
- `IntFlag`: uma lista de interruptores (bits) que se juntam com `|`. Aqui só serve de limite ao tipo dos eventos; cada minijogo define os seus.
- `Self` quer dizer "a classe em que o método está a ser chamado": `HockeyState.unpack` devolve um `HockeyState`, e não um `State` qualquer ([bases: Self](../../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)). Não vem dos slides.

### O tick, o cabeçalho e o id do minijogo

**Problema:** todas as fotografias, de qualquer minijogo, têm de começar da mesma maneira, para quem as recebe saber o que está a ler.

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

- **O tick** conta os passos da simulação desde o início do minijogo. Viaja em 4 bytes sem sinal, por isso vai de 0 a 2³² − 1 (cerca de 4,3 mil milhões). A 60 ticks por segundo, dá para mais de dois anos de jogo seguido.
- **`check_tick`** confirma que o tick cabe nesses 4 bytes. Serve os estados e os comandos (o `commands.py` importa-a daqui). Sem ela, um tick negativo só dava erro mais tarde, no `pack`, com um `struct.error` em vez de um `ValueError` claro.
- **O cabeçalho** (`_HEADER`) é o mesmo em todos os estados, como o cabeçalho de um jornal (nome, data, número):
  - `B`, 1 byte: o minijogo;
  - `I`, 4 bytes: o tick;
  - `H`, 2 bytes (16 bits): os eventos, ou seja, até 16 coisas diferentes que podem acontecer num tick;
  - total: 7 bytes, na ordem da rede (`!`), como nos comandos e no protótipo.
- **O id do minijogo** apanha enganos: se o PC espera uma fotografia do hóquei e chega outra, dá erro em vez de ler lixo. A Pinta e a petanca ganham o seu id quando entrarem.

### `State`: a fotografia de um tick

**Problema:** o desenho, a IA e a rede leem o jogo ao mesmo tempo. Se algum pudesse mudar o que lê, ou se lesse o mundo a meio de uma atualização, veria valores que o jogo nunca teve.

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

- **Double Buffer (P4 p.23):** no slide há dois buffers (duas "folhas"): desenha-se na de trás e, quando está pronta, troca-se com a da frente. Aqui, o minijogo atualiza o seu mundo (a folha de trás) e, no fim do tick, faz um `State` novo e imutável (a folha da frente). **É uma cópia, não uma troca.** Se perguntarem, é isto que se diz: a intenção do padrão mantém-se, a mecânica é outra.
- **`frozen=True`:** ninguém altera uma fotografia depois de feita ([bases: Dataclasses](../../../bases.md#dataclasses)). O desenho, a IA e a rede podem lê-la ao mesmo tempo sem se estragarem uns aos outros.
- **`tick` e `events`** são os campos de todos os minijogos.
  - `events` é um conjunto de interruptores: cada bit ligado é uma coisa que aconteceu neste tick (golo, choque). Cada minijogo define os seus.
- **`[E: IntFlag]` torna a classe genérica** ([bases: Genéricos](../../../bases.md#genéricos)). Em palavras simples: cada minijogo diz qual é a sua lista de eventos. O hóquei declara-se `HockeyState(State[HockeyEvent])`.
  - Vantagem: `HockeyEvent.GOAL in state.events` é verificado pelo Pyright no som e no desenho, e um evento de outro minijogo dá erro antes de o programa correr.
  - Limite: quando o programa corre, o `E` desaparece (o Python não verifica tipos). Por isso o `_from_body` continua a converter o número que chega num `HockeyEvent`.
  - É a sintaxe do Python 3.12 (PEP 695), fora dos slides; a decisão está no ADR 0009.
- **As três `ClassVar`** são o que cada minijogo tem de preencher: o seu id (`MINIGAME`), os bits de evento que existem (`EVENT_BITS`) e o formato dos seus campos em bytes (`BODY`).

### `__post_init__` e `_validate`: validar a fotografia

**Problema:** uma fotografia pode ser feita aqui ou chegar pela rede, e pela rede pode chegar lixo. Uma fotografia inválida não pode sequer existir.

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

- **Quando corre:** sempre que se cria um estado. No anfitrião, no fim de cada tick; no outro PC, quando chega um pacote.
- **Quatro verificações:**
  1. **O tick** cabe nos 4 bytes.
  2. **Os eventos** são só os que existem. `~EVENT_BITS` são todos os bits que nenhum evento usa; o `&` com `events` deixa só os que estão ligados sem deverem. Se sobrar algum, o estado é rejeitado: veio de uma versão diferente do jogo ou de um pacote estragado.
  3. **Os números** são todos finitos. Um `float32` pode trazer NaN ou infinito, e o `struct` lê-os sem reclamar; o desenho rebentava depois com `int(nan)`, longe da causa. O `math.isfinite` apanha os dois logo à entrada. A verificação usa o `_body_values`, que o `pack` já usa, por isso serve qualquer minijogo sem código novo.
  4. **As regras do minijogo**, no `_validate` (no hóquei, o marcador tem de caber num byte).
- **O erro que os testes apanharam:** o `int()` antes do `~` não estava lá ao início. No hóquei, `EVENT_BITS` é um `IntFlag`, e desde o Python 3.11 o `~` de um `IntFlag` inverte só os bits que a lista define: `~HockeyEvent(7)` dá 0, e não "todos os outros bits". Sem o `int()`, a verificação nunca disparava. O teste `test_unknown_event_bit_is_rejected` falhou e mostrou-o. Não vem dos slides.
- `{unknown:#x}` mostra o número em hexadecimal, com `0x` à frente.
- **`_validate`** na base não faz nada. As subclasses redefinem-no, em vez de redefinirem o `__post_init__`; assim, nenhuma pode esquecer as verificações comuns.

### `_body_values` e `_from_body`: o que cada minijogo escreve

**Problema:** a base sabe empacotar o cabeçalho, mas não sabe o que é um disco ou um taco. Cada minijogo tem de explicar os seus campos.

```python
    @abstractmethod
    def _body_values(self) -> tuple[float | int, ...]:
        """The fields after the header, in `BODY` order."""

    @classmethod
    @abstractmethod
    def _from_body(cls, tick: int, events: int, values: tuple[float | int, ...]) -> Self:
        """Rebuild the state from the header fields and the unpacked `BODY`."""
```

- `_body_values`: cada minijogo diz como os seus campos viram uma fila de números.
- `_from_body`: e como uma fila de números volta a ser um estado.
- **O arranjo:** o `pack` e o `unpack` da base (a seguir) chamam estes dois. A base tem o algoritmo; as subclasses preenchem os passos. Chama-se **Template Method** (do livro Gang of Four) e não vem dos slides. Parece-se com o **Subclass Sandbox** da P4 pp.28–29, mas ao contrário: no Sandbox é a subclasse que chama ferramentas da base; aqui é a base que chama a subclasse.

### `packed_size`, `pack` e `unpack`: para a rede e de volta

**Problema:** a fotografia tem de viajar pela rede em bytes e voltar a ser fotografia do outro lado, recusando tudo o que estiver estragado.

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

- **Tamanho fixo por minijogo:** o cabeçalho mais o corpo (49 bytes no hóquei). Não é preciso um campo com o tamanho, e um pacote com o tamanho errado rejeita-se logo, antes de ler um byte.
- **Binário e não texto:** a P8 p.20 recomenda protocolos binários, por serem menores e se fragmentarem menos. Em JSON, o mesmo estado do hóquei tem 169 bytes, contra 49 (medido; `../../../p08_rede.md`), e teria de ser interpretado a cada pacote.
- **`unpack` é um `classmethod`:** chama-se na classe (`HockeyState.unpack(dados)`), porque ainda não há objeto: é ele que o vai criar ([bases: classmethod](../../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)). Quem chama já sabe que minijogo se está a jogar (escolheu-se no lobby), e o id no cabeçalho confirma-o.
- `unpack_from(data, _HEADER.size)` lê o corpo a partir do byte 7, sem copiar os bytes.
- O `_from_body` cria o estado, e o `__post_init__` valida-o. **Um estado que chega pela rede passa pela mesma validação que um feito no anfitrião.**

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Double Buffer: ninguém lê um estado a meio | P4 p.23 | `State` imutável, um por tick |
| Subclass Sandbox (comparado) | P4 pp.28–29 | `_body_values` e `_from_body` |
| Protocolo binário | P8 p.20 | `_HEADER`, `pack`, `unpack` |
| MTU | P8 p.7 | tamanho fixo e pequeno (ver o `HockeyState`) |

Fora dos slides: Template Method, `Self`, `IntEnum`, o `~` dos `IntFlag` no Python 3.11+, a ordem dos bytes (`!`), os genéricos (`State[E]`, PEP 695). O Python está em `bases.md`.

## O que dizer na defesa

- **Double Buffer:** "No fim de cada tick, o minijogo faz uma fotografia imutável do jogo, o `State`. O desenho, a IA e a rede só leem fotografias, por isso nunca veem o mundo a meio de uma atualização. É a ideia do Double Buffer da P4; a mecânica é uma cópia por tick em vez de uma troca de buffers."
- **Formato comum:** "Todos os estados começam por um cabeçalho de 7 bytes: o minijogo, o tick e os eventos em bits. Cada minijogo acrescenta o seu corpo com tamanho fixo. A base faz o `pack` e o `unpack`, e cada minijogo só diz como os seus campos viram números: é um Template Method."
- **Validação:** "Um estado inválido nem chega a existir: tick fora do intervalo, bits de evento desconhecidos, NaN ou um minijogo errado dão erro. Um estado que chega pela rede passa pela mesma validação que um feito no anfitrião."

## Perguntas que o docente pode fazer

1. **Porque é que o desenho lê um `State` e não as entidades do jogo?** Porque, em rede, o PC que não é anfitrião não tem entidades: só recebe o estado. Se o desenho lesse as entidades, teria de haver um segundo desenho para esse PC (ADR 0008).
2. **Onde está o Double Buffer?** Na ideia: o minijogo atualiza o seu mundo e só no fim do tick faz o `State` que os outros leem, por isso ninguém vê o mundo a meio (P4 p.23). No slide os dois buffers trocam-se; aqui faz-se uma cópia nova por tick.
3. **Uma cópia por tick não custa memória?** Custa um objeto pequeno por tick: no hóquei, doze números (o disco, os dois tacos e o marcador). Na Pinta, com centenas de gotas, mede-se antes de decidir.
4. **Porque é que o estado é imutável?** Porque o desenho, a IA e a rede o leem. Se um deles o pudesse mudar, os outros veriam valores que o jogo nunca teve.
5. **Porque tamanho fixo?** Valida-se só pelo tamanho, não precisa de campo de comprimento e lê-se sempre da mesma maneira. O preço é mandar sempre tudo, mesmo o que não mudou. Serve o hóquei e a petanca; a Pinta manda só as diferenças (P8 p.20), que têm tamanho variável, e o contrato muda nessa altura (limitação escrita no ADR 0008).
6. **Para que serve o id do minijogo no cabeçalho?** Para rejeitar um pacote de outro minijogo em vez de o ler como se fosse deste.
7. **E se chegar um bit de evento que não existe, ou um NaN?** `ValueError` nos dois casos. Quer dizer versões diferentes do jogo nos dois PCs ou um pacote estragado.
8. **Que erro apanharam os testes aqui?** O `~` de um `IntFlag` só inverte os bits definidos, por isso a verificação de eventos desconhecidos dava sempre 0. O teste falhou, e a correção foi passar para `int` antes de inverter.
9. **Porque é que o `State` é genérico nos eventos?** Para o som e o desenho escreverem `HockeyEvent.GOAL in state.events` com o tipo verificado antes de correr. Com `events: int`, cada leitor teria de converter à mão, e um evento de outro minijogo só dava erro (ou silêncio) quando o programa corresse. O genérico não muda nada em execução: a conversão no `_from_body` continua a ser precisa (ADR 0009).
