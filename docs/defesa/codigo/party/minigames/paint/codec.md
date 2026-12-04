# `party/minigames/paint/codec.py`

**Em resumo:** decide o que o anfitrião manda ao convidado em cada tick da Pinta. Em vez das 1200 casas do chão sempre, manda só as que mudaram nos últimos 8 ticks e, uma vez por segundo, o chão inteiro. Assim, cada pacote é cerca de 5 vezes mais pequeno, e um pacote perdido não estraga o chão de quem o recebe.

## A ideia, sem código

Pensa em ditar por telefone, a alguém, um quadro que vais pintando, numa linha que às vezes corta. Não repetes o quadro todo a cada minuto: dizes «a casa 37 ficou vermelha». Como a linha corta, repetes cada novidade durante algum tempo. E, de vez em quando, ditas o quadro todo de uma vez, para quem perdeu um bocado se pôr em dia.

No código, o quadro é o chão, as novidades são as casas que mudaram (com a cor que têm agora, e não «mudou»), e o quadro todo é o *keyframe*.

## O código, bloco a bloco

### Constantes e formatos

**Problema:** o datagrama tem de caber num pacote de Ethernet sem se partir, e cada parte do conteúdo tem um formato fixo.

```python
MAX_UDP_PAYLOAD: int = 1472  # Ethernet MTU 1500 (P8 p.7) minus the IPv4 and UDP headers
MAX_PAYLOAD: int = MAX_UDP_PAYLOAD - MATCH_HEADER.size  # what a state may take after the match number
REPEAT_TICKS: int = 8  # a cell that changed goes in this many datagrams in a row: 7 lost in a row cost nothing
KEYFRAME_TICKS: int = 60  # the whole floor once a second, which mends whatever a longer loss left wrong
KEYFRAME: int = 0  # the first byte of a payload: the whole floor follows the rest of the state
CHANGES: int = 1  # or only the cells that changed in the last REPEAT_TICKS ticks
NO_TICK: int = -1  # a cell the guest has heard nothing about yet

_KIND: struct.Struct = struct.Struct("!B")
_COUNT: struct.Struct = struct.Struct("!H")  # how many changed cells follow
_CHANGE: struct.Struct = struct.Struct("!HB")  # a cell's index and its paint, as it is on the payload's tick
_TICK: struct.Struct = struct.Struct("!xI")  # the state's header: the minigame's byte, then the tick (core/state.py)
HEAD_SIZE: int = PaintState.packed_size() - CELLS  # the state as `pack` writes it, but the floor, which comes last
MAX_CHANGES: int = (MAX_PAYLOAD - _KIND.size - HEAD_SIZE - _COUNT.size) // _CHANGE.size
TOP_PAINT: int = paint_of(PLAYERS - 1)  # no cell holds a higher byte
```

- **O MTU** (*maximum transmission unit*, P8 p.7) é o maior pacote que uma rede leva sem o partir: 1500 bytes em Ethernet. Tirando os cabeçalhos IP (20) e UDP (8), sobram 1472 para o conteúdo, e um deles é o número da partida.
- **`REPEAT_TICKS`, 8:** uma casa que mudou vai em 8 datagramas seguidos. Podem perder-se 7 seguidos sem o convidado perder a casa.
- **`KEYFRAME_TICKS`, 60:** o chão inteiro uma vez por segundo. Se se perderem mais de 7 seguidos, o chão fica certo no keyframe seguinte, no máximo um segundo depois.
- **Um datagrama começa com um byte do tipo:** `KEYFRAME` (o chão inteiro) ou `CHANGES` (só as casas).
- **`_CHANGE`:** 3 bytes por casa: o índice (`H`, 0 a 1199) e a tinta (`B`).
- **`_TICK`:** o tick está no cabeçalho do estado, logo a seguir ao byte do minijogo (`x` salta um byte). O codec lê-o sem descodificar o estado todo.
- **`HEAD_SIZE`, 267 bytes:** o estado sem o chão. O chão é o último campo do `pack`, por isso o estado sem ele são os primeiros 267 bytes.
- **`MAX_CHANGES`, 400:** quantas casas cabem num datagrama. Com mais, vai o chão inteiro.

### `PaintCodec`: a classe

**Problema:** o anfitrião tem de saber o que já mandou e o convidado o que já recebeu, porque cada pacote só traz as casas que mudaram; a classe guarda essa memória, e cada lado usa a sua.

```python
class PaintCodec:
    __slots__ = ("_sent_floor", "_recent", "_last_keyframe", "_floor", "_cell_ticks")

    def __init__(self) -> None:
        self._sent_floor: bytes | None = None  # host: the floor of the last state encoded
        self._recent: deque[tuple[int, int]] = deque()  # host: (tick, cell) of the changes not yet REPEAT_TICKS old
        self._last_keyframe: int | None = None  # host: the tick of the last whole floor sent
        self._floor: bytearray = bytearray(CELLS)  # guest: the floor as the datagrams read so far say
        self._cell_ticks: array[int] = array("l", [NO_TICK]) * CELLS  # guest: the tick of each cell's value
```

- É um **codec** ([`remote_state.md`](../../net/remote_state.md)): `encode` do lado do anfitrião, `decode` do do convidado. Cada lado tem o seu, porque cada um se lembra de coisas diferentes.
- **O anfitrião lembra-se** do último chão que mandou, das mudanças recentes (numa `deque`, uma fila onde se tira depressa pela frente) e do tick do último keyframe.
- **O convidado lembra-se** do chão que já sabe e, para cada casa, do tick do valor que ela tem (`_cell_ticks`, um `array` de inteiros).

### `encode`: o anfitrião escreve

**Problema:** em cada tick, mandar o estado com o mínimo de chão que o convidado precisa.

```python
        tick, floor = state.tick, state.floor
        recent = self._recent
        before = self._sent_floor
        if before is not None and floor is not before and floor != before:
            recent.extend((tick, cell) for cell, (old, new) in enumerate(zip(before, floor)) if old != new)
        self._sent_floor = floor
        while recent and recent[0][0] <= tick - REPEAT_TICKS:
            recent.popleft()
        cells = dict.fromkeys(cell for _, cell in recent)  # each cell once, in the order it changed
        head = state.pack()[:HEAD_SIZE]
        if self._last_keyframe is None or tick - self._last_keyframe >= KEYFRAME_TICKS or len(cells) > MAX_CHANGES:
            self._last_keyframe = tick
            return _KIND.pack(KEYFRAME) + head + floor
        changes = b"".join(_CHANGE.pack(cell, floor[cell]) for cell in cells)
        return _KIND.pack(CHANGES) + head + _COUNT.pack(len(cells)) + changes
```

- **As casas que mudaram:** compara o chão deste estado com o do anterior. Se for o mesmo objeto (`is`), nem compara: a simulação só faz um chão novo quando alguma coisa pinta ([`simulation.md`](simulation.md)), por isso na maior parte dos ticks o chão é o mesmo.
- **As recentes:** guarda (tick, casa) de cada mudança e tira as que já têm 8 ticks. As que ficam vão neste datagrama. O `dict.fromkeys` tira as repetidas, mantendo a ordem.
- **A tinta de agora, não a diferença:** cada casa vai com o valor que tem neste tick. Se chegar duas vezes, não faz mal. Uma diferença («passou de vermelha a azul») estragava o chão se chegasse fora de ordem.
- **O keyframe:** no primeiro estado, de 60 em 60 ticks, ou quando há casas a mais para caberem. Leva o chão inteiro.
- **O resto do estado vai sempre:** os jogadores, as bolas, as gotas, a marca, a semente e o marcador mudam em cada tick, e são só 267 bytes.

### `decode`: o convidado lê

**Problema:** juntar as casas que chegam ao chão que já se sabia, sem que um datagrama atrasado desfaça tinta mais nova, e sem estragar nada com um datagrama errado.

```python
        if len(payload) < _KIND.size + HEAD_SIZE:
            raise ValueError(f"a Pinta payload takes {_KIND.size + HEAD_SIZE} bytes at least, got {len(payload)}")
        kind = payload[0]
        head = payload[_KIND.size:_KIND.size + HEAD_SIZE]
        rest = payload[_KIND.size + HEAD_SIZE:]
        (tick,) = _TICK.unpack_from(head)
        if kind == KEYFRAME:
            self._apply_floor(tick, rest)
        elif kind == CHANGES:
            self._apply_changes(tick, rest)
        else:
            raise ValueError(f"unknown kind of Pinta payload {kind}")
        return PaintState.unpack(head + bytes(self._floor))
```

- Lê o tipo, o estado sem o chão e o tick. Aplica o chão inteiro ou as casas, e devolve o estado com o chão que sabe agora, pelo mesmo `unpack` de sempre, que confere tudo.
- **Um datagrama que não é um** dá `ValueError`, e o `RemoteStates` deita-o fora ([`remote_state.md`](../../net/remote_state.md)).

**Problema:** um pacote com as casas que mudaram pode vir estragado ou atrasado; antes de mudar o chão confere-se tudo, e cada casa só aceita um valor mais novo do que o que já tem.

```python
    def _apply_changes(self, tick: int, rest: bytes) -> None:
        if len(rest) < _COUNT.size:
            raise ValueError("the changed cells need their count")
        (count,) = _COUNT.unpack_from(rest)
        if len(rest) != _COUNT.size + count * _CHANGE.size:
            raise ValueError(f"{count} changed cells take {count * _CHANGE.size} bytes, got {len(rest) - _COUNT.size}")
        changes = [_CHANGE.unpack_from(rest, _COUNT.size + i * _CHANGE.size) for i in range(count)]
        if any(cell >= CELLS or paint > TOP_PAINT for cell, paint in changes):
            raise ValueError("a changed cell off the floor, or of unknown paint")
        mine, ticks = self._floor, self._cell_ticks
        for cell, paint in changes:
            if ticks[cell] < tick:
                mine[cell] = paint
                ticks[cell] = tick
```

- **Confere antes de mudar:** um datagrama sem a contagem, com um tamanho que não bate com ela, com uma casa fora do chão ou com uma tinta que não existe recusa-se todo, antes de mexer no chão. Se conferisse a meio, um datagrama estragado deixava o chão meio mudado.
- **Só escreve se o valor for mais novo:** cada casa guarda o tick do valor que tem. Um datagrama atrasado (o UDP troca a ordem, P8 p.11) traz valores de um tick mais velho e não muda as casas que já têm um mais novo.
- O `_apply_floor` faz o mesmo com as 1200 casas de um keyframe.

## Números

Medido a 2026-12-01 com `python -m tools.measure_paint_network` ([`measure_paint_network.md`](../../../tools/measure_paint_network.md)), uma partida de 60 s, IA contra IA, na semente 5:

| | Estado inteiro em cada tick | Só as casas que mudaram |
|---|---|---|
| Datagrama médio | 1468 bytes | 300 bytes |
| Datagrama maior | 1468 bytes | 1469 bytes (um keyframe) |
| Por segundo | 88 kB/s | 18 kB/s |
| Escrever um (anfitrião) | 7 µs | 14 µs |

- O convidado lê um em 62 µs.
- Com 10%, 30% e até 50% dos datagramas perdidos ao calhas, o chão do convidado ficou sempre igual ao do anfitrião em todos os que chegaram: cada casa vai em 8 seguidos.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Mandar só as diferenças | P8 p.20 | `encode`: as casas que mudaram |
| MTU | P8 p.7 | `MAX_PAYLOAD`, 1472 menos o número da partida; nenhum datagrama passa |
| UDP perde e troca a ordem | P8 p.11 | a repetição de 8 ticks, o keyframe e o tick de cada casa |
| Protocolo binário | P8 p.20 | `struct` em cada parte do datagrama |

Fora dos slides: o keyframe (vem do vídeo, onde cada imagem inteira se repete de tempos a tempos), o valor em vez da diferença, o tick por casa para ignorar o que chega atrasado.

## O que dizer na defesa

- "Na Pinta em rede, o anfitrião não manda o chão todo em cada tick: manda as casas que mudaram nos últimos 8 ticks, e o chão inteiro uma vez por segundo. São as diferenças da P8 p.20, e cada datagrama fica abaixo do MTU da p.7: 300 bytes em média, em vez de 1468."
- "Como o UDP perde pacotes, cada casa vai em 8 datagramas seguidos e com a cor que tem, não com o que mudou. Medimos com metade dos pacotes perdidos, e o chão do convidado ficou sempre certo."

## Perguntas que o docente pode fazer

1. **Porque não mandar só o que mudou desde o tick anterior?** Porque o UDP perde pacotes: se o do tick com a mudança se perdesse, o convidado nunca a sabia. Por isso cada mudança vai 8 vezes, e o chão inteiro uma vez por segundo.
2. **Porque a cor que a casa tem, e não a diferença?** Porque assim chegar duas vezes, ou fora de ordem, não estraga nada. Uma diferença aplicada duas vezes, ou na ordem errada, deixava a casa com a cor errada.
3. **E se um datagrama atrasado chegar depois de um mais novo?** Cada casa guarda o tick do valor que tem; o atrasado traz valores mais velhos e não muda essas casas.
4. **Porque é que cabe tudo num datagrama?** O estado sem o chão são 267 bytes, e o chão 1200: o keyframe tem 1469 com o número da partida, abaixo dos 1472. As casas soltas têm 3 bytes cada, e com mais de 400 vai o chão inteiro.
5. **Quanto se poupa?** Cerca de 5 vezes: de 88 kB/s para 18 kB/s numa partida IA contra IA.

Testes: [`tests/test_paint_codec.py`](../../../tests/test_paint_codec.md).
