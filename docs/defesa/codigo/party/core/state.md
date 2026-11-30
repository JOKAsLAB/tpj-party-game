# `party/core/state.py`

**Em resumo:** no fim de cada tick, o jogo tira uma **fotografia** de si próprio: onde está cada coisa, o que aconteceu, o marcador e se a partida já acabou. Essa fotografia chama-se `State` e, depois de tirada, nunca muda. O desenho desenha-a, a IA lê-a para decidir e, em rede, o anfitrião manda-a ao outro PC em bytes. Este ficheiro tem a parte da fotografia que é igual nos três minijogos; cada minijogo acrescenta a sua (o hóquei em `party/minigames/hockey/state.py`).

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
from enum import Enum, IntEnum, IntFlag
from typing import ClassVar, Self
```

- `math`, para o `isfinite`, que apanha números estragados (NaN e infinitos) ([bases: NaN](../../../bases.md#números-especiais-nan-infinito-e-float32)).
- `struct`, para passar a fotografia a bytes (P8 p.20) ([bases: Bytes e struct](../../../bases.md#bytes-e-struct)).
- `ABC` e `abstractmethod`: o `State` é um molde incompleto; só os estados dos minijogos se criam ([bases: Herança e classes abstratas](../../../bases.md#herança-e-classes-abstratas)).
- `IntEnum`: uma lista fechada de valores com nome, que são inteiros. Serve para o id do minijogo caber num byte ([bases: Enum](../../../bases.md#enum-intenum-e-intflag)).
- `Enum`: a mesma lista fechada, mas sem ser número. Serve para o tipo de marcador (`ScoreKind`), que nunca viaja.
- `IntFlag`: uma lista de interruptores (bits) que se juntam com `|`. Aqui só serve de limite ao tipo dos eventos; cada minijogo define os seus.
- `Self` quer dizer "a classe em que o método está a ser chamado": `HockeyState.unpack` devolve um `HockeyState`, e não um `State` qualquer ([bases: Self](../../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)). Não vem dos slides.

### O tick, o cabeçalho e o id do minijogo

**Problema:** todas as fotografias, de qualquer minijogo, têm de começar da mesma maneira, para quem as recebe saber o que está a ler.

```python
MAX_TICK: int = 2**32 - 1  # the tick travels as an unsigned 32-bit integer
NO_TICK: int = -1  # "none yet": before the first tick, since every real tick is 0 or more
SCORE_MAX: int = 255  # each player's score travels as one unsigned byte
PERCENT_MAX: int = 100  # a score that is a share of something goes up to all of it

BodyValue = float | int | bytes  # one field of a state's body: a number, or bytes of a fixed length (`Ns`)

# minigame id, tick, event bits, the two scores and the outcome; network byte order
_HEADER: struct.Struct = struct.Struct("!BIHBBB")


def check_tick(tick: int) -> None:
    """Ticks count from 0 and must fit the 4 bytes they travel in."""
    if not 0 <= tick <= MAX_TICK:
        raise ValueError(f"tick must be in [0, {MAX_TICK}], got {tick}")


class MinigameId(IntEnum):
    HOCKEY = 1
    PAINT = 2
    PETANQUE = 3
```

- **O tick** conta os passos da simulação desde o início do minijogo. Viaja em 4 bytes sem sinal, por isso vai de 0 a 2³² − 1 (cerca de 4,3 mil milhões). A 60 ticks por segundo, dá para mais de dois anos de jogo seguido.
- **`NO_TICK`** quer dizer "ainda nenhum": é o valor de quem guarda o último tick que viu e ainda não viu nenhum. Os ticks verdadeiros começam no 0, por isso o -1 fica antes de todos, e a comparação `tick > visto` aceita logo o primeiro. Nunca viaja, e o `check_tick` recusa-o. Vive aqui, ao lado do `MAX_TICK`, porque é sobre o tick, e porque o usam dois módulos da rede: o `remote_commands.py` e o `remote_state.py` ([explicação](../net/remote_state.md)). Estava no `remote_commands.py` e mudou-se para aqui na #14, quando apareceu o segundo uso. Ficou de lado o `party/net/match.py`, que os dois módulos da rede já importam: trata do número da partida, e não do tick. Um valor especial que fica no lugar de "nada" chama-se **sentinela**; não vem dos slides.
  - **Porque -1 e não `None`?** Com `None`, o atributo passava a `int | None`, e cada comparação tinha de perguntar primeiro se já há tick. Com -1 fica sempre um `int`, e a comparação de sempre serve.
- **`check_tick`** confirma que o tick cabe nesses 4 bytes. Serve os estados e os comandos (o `commands.py` importa-a daqui). Sem ela, um tick negativo só dava erro mais tarde, no `pack`, com um `struct.error` em vez de um `ValueError` claro.
- **O cabeçalho** (`_HEADER`) é o mesmo em todos os estados, como o cabeçalho de um jornal (nome, data, número):
  - `B`, 1 byte: o minijogo;
  - `I`, 4 bytes: o tick;
  - `H`, 2 bytes (16 bits): os eventos, ou seja, até 16 coisas diferentes que podem acontecer num tick;
  - `B` e `B`, 1 byte cada: o marcador de cada jogador, de 0 a 255 (`SCORE_MAX`);
  - `B`, 1 byte: o resultado (`Outcome`, a seguir);
  - total: 10 bytes, na ordem da rede (`!`), como nos comandos e no protótipo.
- **O marcador e o resultado estão no cabeçalho** porque os três minijogos os têm (ADR 0021). Assim, o fluxo de ecrãs e o marcador no ecrã leem-nos da mesma maneira em qualquer minijogo, e o outro PC sabe que a partida acabou só pelo estado que recebe.
- **O id do minijogo** apanha enganos: se o PC espera uma fotografia do hóquei e chega outra, dá erro em vez de ler lixo. A Pinta tem o 2 desde o PR de contrato da #24, e a petanca o 3 desde o da #33. Um número novo no fim não muda os que já existem, por isso os estados do hóquei e da Pinta continuam a viajar iguais.
- **`BodyValue`** é o tipo de um campo do corpo de um estado: um número, ou uma fila de bytes de tamanho fixo. A fila de bytes entrou com a Pinta, cuja grelha do chão são 1200 casas de 1 byte cada; no `struct` escreve-se `1200s` ([bases: Bytes e struct](../../../bases.md#bytes-e-struct)). Um nome para um tipo (`X = A | B`) chama-se *alias*, e só serve para não repetir a união (ADR 0038).
- **`PERCENT_MAX`** é o teto de um marcador que é uma parte de alguma coisa: 100%. Cabe no mesmo byte do marcador (explicado no `ScoreKind`, a seguir).

### `Outcome`, `WON_BY` e `Header`: como está a partida, e o que se lê primeiro

**Problema:** o outro PC tem de saber quando a partida acaba e quem ganhou, e o `unpack` tem de passar ao minijogo o cabeçalho já lido.

```python
class Outcome(IntEnum):
    """Whether the match is still being played, which seat won it, or that it ended level. It
    travels in the header, so the other PC learns that the match is over from the state alone."""

    PLAYING = 0
    SEAT_0_WON = 1
    SEAT_1_WON = 2
    DRAW = 3  # a match that ends on time with the scores level (ADR 0037)


class ScoreKind(Enum):
    """What a minigame's score counts. It never travels: each side knows it from the state's class."""

    POINTS = 1  # points scored one at a time, never taken back: the hockey's goals
    PERCENT = 2  # a share that goes up and down, from 0 to PERCENT_MAX: the Pinta's area painted


WON_BY: tuple[Outcome, Outcome] = (Outcome.SEAT_0_WON, Outcome.SEAT_1_WON)  # each seat's win


@dataclass(frozen=True, slots=True)
class Header:
    """What every state starts with, as `unpack` reads it before the minigame's own fields."""

    tick: int
    events: int
    score: tuple[int, int]
    outcome: Outcome
```

- **`Outcome`** é uma lista fechada de quatro valores com nome ([bases: Enum](../../../bases.md#enum-intenum-e-intflag)): a partida está a decorrer, ganhou o lugar 0, ganhou o lugar 1, ou acabou empatada. Como é um `IntEnum`, cada valor é um número e cabe num byte.
- **Porquê uma lista e não um "vencedor" que pode ser nada?** Porque o empate é só mais um valor da lista, no mesmo byte. Com "vencedor ou nada", o empate não tinha onde caber. Foi o que aconteceu: o `DRAW` entrou com a Pinta, que acaba por tempo e pode acabar com o marcador igual (ADR 0037). O cabeçalho ficou com o mesmo tamanho.
- **`ScoreKind`** diz o que o marcador conta. Pensa num marcador de futebol e num de "percentagem de posse de bola": os dois são números, mas só no primeiro um número que sobe é um golo.
  - `POINTS`: pontos marcados um a um, que nunca se tiram. É o hóquei: um ponto a mais é um golo.
  - `PERCENT`: uma parte de alguma coisa, de 0 a 100, que sobe e desce. É a Pinta: a percentagem da arena pintada por cada um, que desce quando o outro pinta por cima.
  - Quem precisa de saber: os eventos de jogo (só há golo onde o marcador conta pontos, [`events.md`](events.md)) e o HUD (a percentagem mostra-se com "%", [`hud.md`](hud.md)).
  - **Nunca viaja.** Cada lado sabe-o pela classe do estado (`HockeyState`, `PaintState`), que os dois PCs têm. Por isso é um `Enum` simples, e não um `IntEnum` que caiba num byte.
- **`WON_BY`** liga cada lugar à sua vitória: `WON_BY[1]` é `SEAT_1_WON`. Quem marca o ponto da vitória só tem de saber o lugar (é o que o `Minigame._award_point` faz).
- **`Header`** junta os quatro campos que o `unpack` lê antes do corpo. Assim, o `_from_body` de cada minijogo recebe um só objeto, em vez de quatro números soltos, e o cabeçalho pode crescer sem mudar a assinatura de todos.

### `State`: a fotografia de um tick

**Problema:** o desenho, a IA e a rede leem o jogo ao mesmo tempo. Se algum pudesse mudar o que lê, ou se lesse o mundo a meio de uma atualização, veria valores que o jogo nunca teve.

```python
@dataclass(frozen=True, slots=True)
class State[E: IntFlag](ABC):
    """One finished tick, never changed after it is made (the idea of Double Buffer, P4):
    the renderer, the AI and the network never see a world halfway through an update.
    `E` is the minigame's event flags, so `GOAL in state.events` is checked by the type checker.
    `score` and `outcome` are the same in every minigame; `SCORE_KIND` says what the score
    counts, so the events and the HUD know whether a score that goes up is a goal. The fields come
    in the order they travel: the header's first, then the minigame's own."""

    tick: int
    events: E
    score: tuple[int, int]
    outcome: Outcome

    MINIGAME: ClassVar[MinigameId]
    EVENT_BITS: ClassVar[int]
    BODY: ClassVar[struct.Struct]
    SCORE_KIND: ClassVar[ScoreKind] = ScoreKind.POINTS
```

- **Double Buffer (P4 p.23):** no slide há dois buffers (duas "folhas"): desenha-se na de trás e, quando está pronta, troca-se com a da frente. Aqui, o minijogo atualiza o seu mundo (a folha de trás) e, no fim do tick, faz um `State` novo e imutável (a folha da frente). **É uma cópia, não uma troca.** Se perguntarem, é isto que se diz: a intenção do padrão mantém-se, a mecânica é outra.
- **`frozen=True`:** ninguém altera uma fotografia depois de feita ([bases: Dataclasses](../../../bases.md#dataclasses)). O desenho, a IA e a rede podem lê-la ao mesmo tempo sem se estragarem uns aos outros.
- **`tick`, `events`, `score` e `outcome`** são os campos de todos os minijogos, pela ordem em que viajam. Os de cada minijogo vêm a seguir: o hóquei faz-se com `HockeyState(tick, events, score, outcome, puck, paddles, powerup)`.
  - `events` é um conjunto de interruptores: cada bit ligado é uma coisa que aconteceu neste tick (golo, choque). Cada minijogo define os seus.
  - `score` é o marcador, um número por jogador; `outcome` diz se a partida acabou.
  - **Porque é que o simulador os passa por posição e não por nome?** Porque é a ordem em que viajam na rede, e porque foi o que custou menos. Numa primeira versão, o marcador e o resultado eram campos só por nome (`kw_only`, passados como `score=...`), e cada tick constrói um estado: a memória temporária por tick subiu para 736 bytes, contra os 680 por posição. Não vem dos slides.
- **`[E: IntFlag]` torna a classe genérica** ([bases: Genéricos](../../../bases.md#genéricos)). Em palavras simples: cada minijogo diz qual é a sua lista de eventos. O hóquei declara-se `HockeyState(State[HockeyEvent])`.
  - Vantagem: `HockeyEvent.GOAL in state.events` é verificado pelo Pyright no som e no desenho, e um evento de outro minijogo dá erro antes de o programa correr.
  - Limite: quando o programa corre, o `E` desaparece (o Python não verifica tipos). Por isso o `_from_body` continua a converter o número que chega num `HockeyEvent`.
  - É a sintaxe do Python 3.12 (PEP 695), fora dos slides; a decisão está no ADR 0009.
- **As três primeiras `ClassVar`** são o que cada minijogo tem de preencher: o seu id (`MINIGAME`), os bits de evento que existem (`EVENT_BITS`) e o formato dos seus campos em bytes (`BODY`).
- **A quarta, `SCORE_KIND`, já vem preenchida** com `POINTS`, o caso do hóquei, que assim não muda. A Pinta escreve `SCORE_KIND = ScoreKind.PERCENT`.

### `__post_init__` e `_validate`: validar a fotografia

**Problema:** uma fotografia pode ser feita aqui ou chegar pela rede, e pela rede pode chegar lixo. Uma fotografia inválida não pode sequer existir.

```python
    def __post_init__(self) -> None:
        check_tick(self.tick)
        # int() first: ~ on an IntFlag only flips the bits the flag defines, so it would give 0.
        unknown = int(self.events) & ~int(self.EVENT_BITS)
        if unknown:
            raise ValueError(f"unknown event bits {unknown:#x}")
        top = PERCENT_MAX if self.SCORE_KIND is ScoreKind.PERCENT else SCORE_MAX
        if not all(0 <= points <= top for points in self.score):
            raise ValueError(f"scores must be in [0, {top}], got {self.score}")
        if not all(math.isfinite(value) for value in self._body_values() if isinstance(value, float)):
            raise ValueError(f"{type(self).__name__} holds a NaN or an infinite number")
        self._validate()

    def _validate(self) -> None:
        """Checks of one minigame; the tick, the events, the score and the numbers are already checked."""
```

- **Quando corre:** sempre que se cria um estado. No anfitrião, no fim de cada tick; no outro PC, quando chega um pacote.
- **Cinco verificações:**
  1. **O tick** cabe nos 4 bytes.
  2. **Os eventos** são só os que existem. `~EVENT_BITS` são todos os bits que nenhum evento usa; o `&` com `events` deixa só os que estão ligados sem deverem. Se sobrar algum, o estado é rejeitado: veio de uma versão diferente do jogo ou de um pacote estragado.
  3. **O marcador** cabe num byte por jogador, de 0 a 255. Antes estava no `_validate` do hóquei; passou para aqui com o marcador (ADR 0021). Se o marcador é uma percentagem, o teto é 100 (`top`): 120% não existe, e chegar pela rede quer dizer um pacote estragado.
  4. **Os números** são todos finitos. Um `float32` pode trazer NaN ou infinito, e o `struct` lê-os sem reclamar; o desenho rebentava depois com `int(nan)`, longe da causa. O `math.isfinite` apanha os dois logo à entrada. A verificação usa o `_body_values`, que o `pack` já usa, por isso serve qualquer minijogo sem código novo. Só olha para os `float`: um inteiro nunca é NaN, e uma fila de bytes nem é número (o `isfinite` dava erro com ela).
  5. **As regras do minijogo**, no `_validate` (no hóquei, o tipo do power-up tem de caber num byte).
- O resultado não precisa de verificação aqui: no anfitrião é sempre um `Outcome`, e do outro lado o `unpack` converte o byte com `Outcome(...)`, que recusa um valor que não existe.
- **O erro que os testes apanharam:** o `int()` antes do `~` não estava lá ao início. No hóquei, `EVENT_BITS` é um `IntFlag`, e desde o Python 3.11 o `~` de um `IntFlag` inverte só os bits que a lista define: `~HockeyEvent(7)` dá 0, e não "todos os outros bits". Sem o `int()`, a verificação nunca disparava. O teste `test_unknown_event_bit_is_rejected` falhou e mostrou-o. Não vem dos slides.
- `{unknown:#x}` mostra o número em hexadecimal, com `0x` à frente.
- **`_validate`** na base não faz nada. As subclasses redefinem-no, em vez de redefinirem o `__post_init__`; assim, nenhuma pode esquecer as verificações comuns.

### `_body_values` e `_from_body`: o que cada minijogo escreve

**Problema:** a base sabe empacotar o cabeçalho, mas não sabe o que é um disco ou um taco. Cada minijogo tem de explicar os seus campos.

```python
    @abstractmethod
    def _body_values(self) -> tuple[BodyValue, ...]:
        """The fields after the header, in `BODY` order."""

    @classmethod
    @abstractmethod
    def _from_body(cls, header: Header, values: tuple[BodyValue, ...]) -> Self:
        """Rebuild the state from its header and the unpacked `BODY`."""
```

- `_body_values`: cada minijogo diz como os seus campos viram uma fila de valores: números e, na Pinta, a grelha em bytes.
- `_from_body`: e como o cabeçalho já lido (`Header`) e essa fila voltam a ser um estado.
- **O arranjo:** o `pack` e o `unpack` da base (a seguir) chamam estes dois. A base tem o algoritmo; as subclasses preenchem os passos. Chama-se **Template Method** (do livro Gang of Four) e não vem dos slides. Parece-se com o **Subclass Sandbox** da P4 pp.28–29, que está no `Minigame` ([`minigame.md`](minigame.md)), mas ao contrário: no Sandbox é a subclasse que chama ferramentas da base; aqui é a base que chama a subclasse.

### `packed_size`, `pack` e `unpack`: para a rede e de volta

**Problema:** a fotografia tem de viajar pela rede em bytes e voltar a ser fotografia do outro lado, recusando tudo o que estiver estragado.

```python
    @classmethod
    def packed_size(cls) -> int:
        return _HEADER.size + cls.BODY.size

    def pack(self) -> bytes:
        """Binary form for the network (P8 p.20), the same size every tick."""
        header = _HEADER.pack(self.MINIGAME, self.tick, self.events, *self.score, self.outcome)
        return header + self.BODY.pack(*self._body_values())

    @classmethod
    def unpack(cls, data: bytes) -> Self:
        """The state back from the bytes of `pack`. A wrong size, another minigame's id or an
        unknown outcome raises ValueError."""
        if len(data) != cls.packed_size():
            raise ValueError(f"{cls.__name__} takes {cls.packed_size()} bytes, got {len(data)}")
        minigame, tick, events, first_score, second_score, outcome = _HEADER.unpack_from(data)
        if minigame != cls.MINIGAME:
            raise ValueError(f"expected minigame {cls.MINIGAME}, got {minigame}")
        header = Header(tick, events, (first_score, second_score), Outcome(outcome))
        return cls._from_body(header, cls.BODY.unpack_from(data, _HEADER.size))
```

- **Tamanho fixo por minijogo:** o cabeçalho mais o corpo (51 bytes no hóquei). Não é preciso um campo com o tamanho, e um pacote com o tamanho errado rejeita-se logo, antes de ler um byte.
- **`*self.score`** espalha os dois números do marcador pelos dois `B` do cabeçalho ([bases: Funções](../../../bases.md#funções)).
- **Binário e não texto:** a P8 p.20 recomenda protocolos binários, por serem menores e se fragmentarem menos. Em JSON, o mesmo estado do hóquei tem 199 bytes, contra 51 (medido a 2026-11-27 com o estado de exemplo dos testes; `../../../p08_rede.md`), e teria de ser interpretado a cada pacote.
- **`Outcome(outcome)`** converte o byte no valor com nome. Um byte que não corresponde a nenhum (4, por exemplo) dá `ValueError`, como um bit de evento desconhecido.
- **`unpack` é um `classmethod`:** chama-se na classe (`HockeyState.unpack(dados)`), porque ainda não há objeto: é ele que o vai criar ([bases: classmethod](../../../bases.md#da-classe-e-não-do-objeto-classvar-classmethod-property-self)). Quem chama já sabe que minijogo se está a jogar (escolheu-se no lobby), e o id no cabeçalho confirma-o.
- `unpack_from(data, _HEADER.size)` lê o corpo a partir do byte 10, sem copiar os bytes.
- O `_from_body` cria o estado, e o `__post_init__` valida-o. **Um estado que chega pela rede passa pela mesma validação que um feito no anfitrião.**

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Double Buffer: ninguém lê um estado a meio | P4 p.23 | `State` imutável, um por tick |
| Subclass Sandbox (comparado; o do projeto está no `Minigame`) | P4 pp.28–29 | `_body_values` e `_from_body` |
| Protocolo binário | P8 p.20 | `_HEADER`, `pack`, `unpack` |
| MTU | P8 p.7 | tamanho fixo e pequeno (ver o `HockeyState`) |

Fora dos slides: Template Method, `Self`, `Enum` e `IntEnum`, o `~` dos `IntFlag` no Python 3.11+, a ordem dos bytes (`!`), os genéricos (`State[E]`, PEP 695). O Python está em `bases.md`.

## O que dizer na defesa

- **Double Buffer:** "No fim de cada tick, o minijogo faz uma fotografia imutável do jogo, o `State`. O desenho, a IA e a rede só leem fotografias, por isso nunca veem o mundo a meio de uma atualização. É a ideia do Double Buffer da P4; a mecânica é uma cópia por tick em vez de uma troca de buffers."
- **Formato comum:** "Todos os estados começam por um cabeçalho de 10 bytes: o minijogo, o tick, os eventos em bits, o marcador e o resultado. Cada minijogo acrescenta o seu corpo com tamanho fixo. A base faz o `pack` e o `unpack`, e cada minijogo só diz como os seus campos viram números: é um Template Method."
- **Validação:** "Um estado inválido nem chega a existir: tick fora do intervalo, bits de evento desconhecidos, NaN ou um minijogo errado dão erro. Um estado que chega pela rede passa pela mesma validação que um feito no anfitrião."

## Perguntas que o docente pode fazer

1. **Porque é que o desenho lê um `State` e não as entidades do jogo?** Porque, em rede, o PC que não é anfitrião não tem entidades: só recebe o estado. Se o desenho lesse as entidades, teria de haver um segundo desenho para esse PC (ADR 0008).
2. **Onde está o Double Buffer?** Na ideia: o minijogo atualiza o seu mundo e só no fim do tick faz o `State` que os outros leem, por isso ninguém vê o mundo a meio (P4 p.23). No slide os dois buffers trocam-se; aqui faz-se uma cópia nova por tick.
3. **Uma cópia por tick não custa memória?** Custa um objeto pequeno por tick: no hóquei, o disco, os dois tacos e o power-up, mais o marcador e o resultado. Medido com o `measure_tick` a 2026-11-27: 664 bytes de memória temporária por tick, libertados no tick seguinte (680 antes de o ângulo dos tacos sair, na #14). Na Pinta, com centenas de gotas, mede-se antes de decidir.
4. **Porque é que o estado é imutável?** Porque o desenho, a IA e a rede o leem. Se um deles o pudesse mudar, os outros veriam valores que o jogo nunca teve.
5. **Porque tamanho fixo?** Valida-se só pelo tamanho, não precisa de campo de comprimento e lê-se sempre da mesma maneira. O preço é mandar sempre tudo, mesmo o que não mudou. Serve o hóquei e a petanca; a Pinta manda só as diferenças (P8 p.20), que têm tamanho variável, e o contrato muda nessa altura (limitação escrita no ADR 0008).
6. **Para que serve o id do minijogo no cabeçalho?** Para rejeitar um pacote de outro minijogo em vez de o ler como se fosse deste.
7. **E se chegar um bit de evento que não existe, ou um NaN?** `ValueError` nos dois casos. Quer dizer versões diferentes do jogo nos dois PCs ou um pacote estragado.
8. **Que erro apanharam os testes aqui?** O `~` de um `IntFlag` só inverte os bits definidos, por isso a verificação de eventos desconhecidos dava sempre 0. O teste falhou, e a correção foi passar para `int` antes de inverter.
9. **Porque é que o `State` é genérico nos eventos?** Para o som e o desenho escreverem `HockeyEvent.GOAL in state.events` com o tipo verificado antes de correr. Com `events: int`, cada leitor teria de converter à mão, e um evento de outro minijogo só dava erro (ou silêncio) quando o programa corresse. O genérico não muda nada em execução: a conversão no `_from_body` continua a ser precisa (ADR 0009).
10. **Porque é que o marcador e o resultado estão no cabeçalho, e não no corpo de cada minijogo?** Porque os três minijogos os têm, e o outro PC tem de saber que a partida acabou só pelo estado que recebe. Assim, o fluxo de ecrãs e o marcador leem-nos da mesma maneira em qualquer minijogo (ADR 0021). O cabeçalho cresceu 3 bytes, de 7 para 10, mas o estado do hóquei só cresceu 1, de 58 para 59, porque os 2 bytes do marcador saíram do corpo.
11. **Porque é que os campos comuns se passam por posição?** Porque seguem a ordem do formato na rede, e porque custou menos: medimos a 2026-11-11 680 bytes de memória temporária por tick por posição, contra 736 na primeira versão, com o marcador e o resultado só por nome (`kw_only`).
12. **Porque é que o `NO_TICK` está neste ficheiro, se nunca vai pela rede?** Porque é uma regra do tick, como o `MAX_TICK`: os ticks verdadeiros vão de 0 a `MAX_TICK`, e o `NO_TICK` fica antes de todos. Os dois módulos da rede que guardam "o último tick visto" importam-no daqui, e assim o "ainda nenhum" está escrito num sítio só.
13. **Como é que o mesmo cabeçalho serve golos e percentagens?** O byte é o mesmo; o que muda é o que o número quer dizer, e isso está na classe do estado (`SCORE_KIND`), que os dois PCs conhecem. No hóquei, um número a subir é um golo; na Pinta é só tinta, e não toca o som do golo (ADR 0037).
14. **Porque é que o empate não precisou de mais um byte?** Porque o resultado já era uma lista de valores num byte, e não "vencedor ou nada". O empate é o valor 3. Foi a razão de o ADR 0021 escolher uma lista.
