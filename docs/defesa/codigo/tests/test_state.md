# `tests/test_state.py`

**Em resumo:** estes testes verificam que o estado do hóquei, com o cabeçalho que todos os minijogos partilham, vai para bytes e volta igual ao outro PC. Confirmam também que cabe num só pacote e que um estado estragado ou impossível é recusado em vez de ser desenhado.

Os testes do formato do estado, com o hóquei como exemplo (`party/core/state.py` e `party/minigames/hockey/state.py`). Comando: `python -m unittest tests.test_state`, na raiz e com o `.venv` ativo. São 19 testes.

## O código, bloco a bloco

### Importações, constantes e o estado de exemplo

**Problema:** os testes precisam de um estado de exemplo em que todos os números são diferentes, senão dois campos trocados no `pack` davam o mesmo estado e ninguém dava por isso.

```python
import math
import struct
import unittest

from dataclasses import dataclass
from enum import IntFlag
from typing import Self

from party.core.state import (
    NO_TICK, PERCENT_MAX, SCORE_MAX, BodyValue, Header, MinigameId, Outcome, ScoreKind, State, check_tick,
)
from party.minigames.hockey.state import (
    POWERUP_KIND_MAX,
    HockeyEvent,
    HockeyState,
    PaddleState,
    PowerUpState,
    PuckState,
)
from tests.doubles import ShareEvent, ShareState


MAX_UDP_PAYLOAD: int = 1472  # Ethernet MTU 1500 (P8 p.7) minus the IPv4 and UDP headers
HOCKEY_STATE_BYTES: int = 51  # 10 of header and 41 of body; changing the format changes this
OUTCOME_OFFSET: int = 9  # the last byte of the header
PUCK_X_OFFSET: int = 10  # first float after the header


def _state(
    events: HockeyEvent = HockeyEvent(0), puck_x: float = 400.0, score: tuple[int, int] = (3, 4),
    powerup_kind: int = 2,
) -> HockeyState:
    """Every number different, so that two swapped fields give a different state."""
    return HockeyState(
        tick=1234,
        events=events,
        puck=PuckState(puck_x, 300.25, -12.5, 6.0),
        paddles=(PaddleState(100.0, 250.5), PaddleState(700.0, 350.75)),
        powerup=PowerUpState(powerup_kind, 200.5, 150.25),
        score=score,
        outcome=Outcome.SEAT_0_WON,
    )
```

- `SCORE_MAX` e `Outcome` vêm agora do `party/core/state.py`, porque o marcador e o resultado passaram para o cabeçalho comum (ADR 0021). O `NO_TICK` e o `check_tick` também vêm de lá, para o último teste.
- Os outros nomes do `party/core/state.py` (`BodyValue`, `Header`, `MinigameId`, `State`), o `dataclass`, o `IntFlag` e o `Self` servem o `TagEvent` e o `TagState`, um estado pequeno feito no próprio ficheiro. No ficheiro, essas duas classes ficam entre as importações e as constantes; o excerto salta-as, e explicam-se em «Um campo de bytes». O `PERCENT_MAX`, o `ScoreKind` e os duplos `ShareEvent` e `ShareState` ([`doubles.md`](doubles.md)) servem os testes do tipo de marcador.
- `MAX_UDP_PAYLOAD`: o maior datagrama UDP que não se fragmenta numa rede Ethernet. Os 1500 bytes do MTU (P8 p.7), menos 20 do cabeçalho IP (p.6) e 8 do UDP (p.12). Fica no teste porque só o teste o usa; a rede (M2) terá a sua.
- O estado de exemplo tem também um power-up (tipo 2, em (200,5; 150,25)), para o teste de ida e volta apanhar um engano na ordem dos seus campos.
- O resultado de exemplo é `SEAT_0_WON` (o número 1), diferente do tipo do power-up (2) e do marcador (3 e 4). Com `PLAYING` (0), um resultado perdido na ida e volta passava despercebido.
- `HOCKEY_STATE_BYTES` fixa o tamanho do formato. Se alguém mudar o cabeçalho ou o `BODY`, o teste falha e obriga a decidir de propósito (e a atualizar os números da defesa).
- `OUTCOME_OFFSET`: o resultado é o último byte do cabeçalho (o 9, a contar do 0). Serve para o estragar de propósito.
- `PUCK_X_OFFSET`: o `x` do disco começa no byte 10, logo a seguir ao cabeçalho. Serve para estragar esse número de propósito.
- O `_state` passa tudo por nome, por isso a ordem dos campos não importa aqui. No simulador, o estado faz-se por posição, porque é feito a cada tick (ver `party/core/state.md`).
- `_state` faz um estado de exemplo com todos os números diferentes, para uma troca de campos se notar. Na primeira versão os dois tacos tinham `y = 300`, e trocar o `left.y` com o `right.y` passava despercebido. Os valores são exatos em `float32` (250.5, -12.5…), para a comparação poder ser exata. Os parâmetros deixam cada teste mudar só o que lhe interessa.

### Ida e volta e precisão

**Problema:** um estado que vai para bytes tem de voltar igual, e os números com vírgula perdem alguma precisão no caminho, que o teste só pode aceitar até ao que o `float32` garante.

```python
    def test_survives_pack_and_unpack(self) -> None:
        state = _state(HockeyEvent.GOAL | HockeyEvent.PUCK_HIT_WALL | HockeyEvent.POWERUP_TAKEN)
        self.assertEqual(HockeyState.unpack(state.pack()), state)

    def test_floats_keep_float32_precision(self) -> None:
        decoded = HockeyState.unpack(_state(puck_x=123.456).pack())
        self.assertTrue(math.isclose(decoded.puck.x, 123.456, rel_tol=1e-6))
```

- O primeiro compara o estado inteiro, com dois eventos ligados. Se o `_body_values` e o `_from_body` tivessem ordens diferentes, falhava aqui.
- O segundo usa um valor que o `float32` não guarda exato (123.456) e aceita um erro relativo de um milionésimo: o que o `float32` garante, com folga.

### Os eventos no outro PC

**Problema:** o estado que chega pela rede tem de se poder usar como o do anfitrião: perguntar se houve um golo tem de funcionar nos dois PCs.

```python
    def test_decoded_events_work_like_the_hosts(self) -> None:
        decoded = HockeyState.unpack(_state(HockeyEvent.GOAL).pack())
        assert isinstance(decoded.events, HockeyEvent)
        self.assertIn(HockeyEvent.GOAL, decoded.events)
        self.assertNotIn(HockeyEvent.PUCK_HIT_WALL, decoded.events)
```

- O estado que chega tem de se usar como o do anfitrião. Antes de o `_from_body` converter para `HockeyEvent`, o `in` dava `TypeError` no estado que chegava e funcionava no do anfitrião.
- O `assert isinstance` prova em runtime que chega mesmo um `HockeyEvent`. O pyright já sabe o tipo, porque o `HockeyState` é um `State[HockeyEvent]`, mas os genéricos desaparecem quando o programa corre. Quem garante o tipo no outro PC é a conversão no `_from_body`, e este teste verifica-a.

### O resultado no outro PC

**Problema:** o outro PC só sabe que a partida acabou pelo byte do resultado, por isso esse byte tem de chegar como um valor do `Outcome`, e um valor que não existe tem de ser recusado.

```python
    def test_decoded_outcome_is_an_outcome_not_a_bare_number(self) -> None:
        decoded = HockeyState.unpack(_state().pack())
        self.assertIs(decoded.outcome, Outcome.SEAT_0_WON)

    def test_unknown_outcome_from_the_network_is_rejected(self) -> None:
        packed = bytearray(_state().pack())
        packed[OUTCOME_OFFSET] = max(Outcome) + 1
        with self.assertRaisesRegex(ValueError, "Outcome"):
            HockeyState.unpack(bytes(packed))
```

- **O primeiro** pede o próprio valor da lista (`assertIs`), e não só um número igual. Um `IntEnum` é igual ao seu número (`Outcome.SEAT_0_WON == 1` é verdade), por isso o teste de ida e volta não notava um `unpack` que deixasse o byte como número solto. Com `is`, nota.
- **O segundo** escreve no byte do resultado o primeiro valor que não existe (`max(Outcome) + 1`), como faria uma versão mais nova do jogo ou um pacote estragado. Era 3 até o empate (`DRAW`) entrar; hoje é 4, e o teste acompanhou sozinho, porque não tem o número escrito. O `unpack` tem de dar `ValueError`, e a mensagem tem de falar do `Outcome` (`assertRaisesRegex`). Sem isso, o teste também passava se o byte escrito fosse o errado, por exemplo um dos eventos, que dá outro `ValueError`.

### Tamanho

**Problema:** um estado maior do que um datagrama seria partido ou perdido pela rede, e um formato que mudasse de tamanho sem ninguém reparar rebentava no outro PC.

```python
    def test_size_is_known_and_fits_one_datagram(self) -> None:
        packed = _state().pack()
        self.assertEqual(len(packed), HOCKEY_STATE_BYTES)
        self.assertEqual(HockeyState.packed_size(), HOCKEY_STATE_BYTES)
        self.assertLess(len(packed), MAX_UDP_PAYLOAD)
```

- O tamanho tem de ser o conhecido (51 bytes), tanto o real como o anunciado, e caber num datagrama sem fragmentar. **Este teste falhou quando os power-ups entraram no estado** (58 em vez de 49), como devia: obrigou a atualizar o número, e com ele os da defesa (ADR 0018). Voltou a falhar quando o marcador e o resultado passaram para o cabeçalho (59 em vez de 58; ADR 0021), e outra vez quando o ângulo dos tacos saiu do estado (51 em vez de 59; #14). Nessa vez mudou-se o número primeiro, e o teste falhou antes de o código mudar.

### Erros

**Problema:** um pacote estragado, ou um estado impossível, com o tamanho errado, outro minijogo, NaN ou valores que não cabem num byte, tem de ser recusado e não desenhado.

```python
    def test_nan_or_infinity_from_the_network_is_rejected(self) -> None:
        for bad in (math.nan, math.inf, -math.inf):
            packed = bytearray(_state().pack())
            struct.pack_into("!f", packed, PUCK_X_OFFSET, bad)
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                HockeyState.unpack(bytes(packed))

    def test_score_outside_one_byte_is_rejected(self) -> None:
        for score in ((-1, 0), (0, SCORE_MAX + 1)):
            with self.subTest(score=score), self.assertRaises(ValueError):
                _state(score=score)

    def test_wrong_size_is_rejected(self) -> None:
        packed = _state().pack()
        for data in (packed[:-1], packed + b"\x00"):
            with self.subTest(size=len(data)), self.assertRaises(ValueError):
                HockeyState.unpack(data)

    def test_other_minigame_is_rejected(self) -> None:
        packed = bytearray(_state().pack())
        packed[0] = 99
        with self.assertRaises(ValueError):
            HockeyState.unpack(bytes(packed))

    def test_power_up_kind_outside_one_byte_is_rejected(self) -> None:
        for kind in (-1, POWERUP_KIND_MAX + 1):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                _state(powerup_kind=kind)

    def test_unknown_event_bit_is_rejected(self) -> None:
        unknown = HockeyEvent(HockeyState.EVENT_BITS + 1)  # IntFlag keeps bits it does not name
        with self.assertRaises(ValueError):
            _state(events=unknown)

    def test_every_event_has_a_known_bit(self) -> None:
        for event in HockeyEvent:
            with self.subTest(event=event):
                self.assertTrue(HockeyState.EVENT_BITS & event)
```

- **Tipo de power-up fora de um byte**: −1 e 256 dão erro ao criar o estado, no anfitrião, e não só ao empacotar.
- **Tamanho errado**: um byte a menos e um a mais.
- **Outro minijogo**: muda o primeiro byte (o id do minijogo) para 99. O `bytearray` é uma cópia dos bytes que se pode alterar.
- **NaN e infinito**: o `struct.pack_into` escreve um `float32` estragado por cima do `x` do disco, como faria um pacote corrompido. Os três valores têm de dar `ValueError` ao chegar.
- **Marcador fora de um byte**: -1 e 256, criados no anfitrião. Dão `ValueError` logo, e não só no `pack`. A verificação está agora no `State` comum, que vale para todos os minijogos.
- **Bit desconhecido**: `EVENT_BITS` é 31 (os bits 1, 2, 4, 8 e 16), e 31 + 1 = 32 é o primeiro bit que nenhum evento usa. `HockeyEvent(32)` não dá erro, porque um `IntFlag` guarda os bits que não conhece (o comportamento `KEEP`, por omissão desde o Python 3.11); é o `State` que o rejeita, e é isso que se testa. **Este teste apanhou um erro**: o `~` de um `IntFlag` só inverte os bits definidos, por isso a verificação nunca disparava (ver `party/core/state.md`).
- **Todos os eventos conhecidos**: se alguém acrescentar um `HockeyEvent` e se esquecer do `EVENT_BITS`, este teste falha.

### O tipo de marcador e o empate

**Problema:** o marcador da Pinta é uma percentagem e a partida pode acabar empatada. O estado tem de saber que tipo de marcador tem, recusar uma percentagem acima de 100, e levar o empate pela rede.

```python
class ScoreKindTest(unittest.TestCase):
    def test_the_hockey_counts_points(self) -> None:
        self.assertIs(HockeyState.SCORE_KIND, ScoreKind.POINTS)

    def test_a_share_goes_up_to_a_hundred_percent(self) -> None:
        self.assertEqual(ShareState(1, ShareEvent(0), (PERCENT_MAX, 0), Outcome.PLAYING).score, (PERCENT_MAX, 0))
        for score in ((PERCENT_MAX + 1, 0), (0, PERCENT_MAX + 1)):
            with self.subTest(score=score), self.assertRaises(ValueError):
                ShareState(1, ShareEvent(0), score, Outcome.PLAYING)

    def test_a_draw_survives_pack_and_unpack(self) -> None:
        state = ShareState(60, ShareEvent(0), (40, 40), Outcome.DRAW)
        self.assertEqual(ShareState.unpack(state.pack()), state)
```

- **O hóquei conta pontos**, o valor por omissão. O teste garante que o hóquei não mudou com o contrato novo.
- **Uma percentagem vai até 100:** 100 passa, 101 dá erro em cada lugar. O `ShareState` é o estado mais pequeno com percentagem: só o cabeçalho. Está nos duplos de teste partilhados ([`doubles.md`](doubles.md)), porque os testes do HUD e dos eventos também o usam.
- **O empate vai e volta pela rede** igual: o byte 3 do resultado volta a ser `Outcome.DRAW`.

### Um campo de bytes

**Problema:** a grelha da Pinta vai no estado como uma fila de bytes. Tem de ir e voltar pela rede igual, e os números ao lado continuam a ser verificados.

```python
    def test_a_field_of_bytes_survives_pack_and_unpack(self) -> None:
        state = TagState(5, TagEvent(0), (0, 0), Outcome.PLAYING, b"\x00\x01\x02\x01", 2.5)
        self.assertEqual(TagState.unpack(state.pack()), state)

    def test_the_numbers_next_to_the_bytes_are_still_checked(self) -> None:
        with self.assertRaises(ValueError):
            TagState(5, TagEvent(0), (0, 0), Outcome.PLAYING, b"\x00\x00\x00\x00", math.nan)
```

- O `TagState` é um estado pequeno, feito só para isto: 4 bytes (`4s`) e um número (`f`).
- **Ida e volta:** os bytes voltam iguais.
- **O NaN ao lado dos bytes continua a dar erro.** A verificação de números passou a saltar os bytes; o teste prova que não saltou mais do que isso.

### O tick que ainda não existe

**Problema:** a rede guarda "o último tick que vi" e começa com o `NO_TICK`, por isso o `NO_TICK` tem de ficar antes de todos os ticks verdadeiros, e nunca pode passar por um.

```python
class NoTickTest(unittest.TestCase):
    def test_no_tick_is_below_every_real_tick(self) -> None:
        self.assertLess(NO_TICK, 0)  # real ticks count from 0
        with self.assertRaises(ValueError):
            check_tick(NO_TICK)
```

- A primeira linha garante que qualquer tick verdadeiro, que começa no 0, é maior do que o `NO_TICK`. É disso que a rede depende: a comparação `tick > visto` aceita logo o primeiro estado ou comando ([`remote_state.md`](../party/net/remote_state.md)).
- A segunda garante que o `check_tick` o recusa: um estado ou um comando com o tick `NO_TICK` nem chega a existir.
- Fica numa classe à parte porque testa o tick, e não o estado do hóquei. Entrou na #14, quando o `NO_TICK` passou do `remote_commands.py` para o `state.py`, e falhou primeiro com um `ImportError`, antes de o mudar.

## Perguntas que o docente pode fazer

1. **Como sabem que o estado cabe num pacote?** Um teste compara o tamanho com 1472 bytes: o MTU de 1500 (P8 p.7) menos os cabeçalhos IP e UDP.
2. **Os testes já apanharam algum erro?** Sim, o do `~` no `IntFlag`: a validação de eventos não fazia nada, e o teste do bit desconhecido falhou na primeira vez que correu.
3. **Porque é que o estado de exemplo tem valores tão diferentes?** Para uma troca de campos dar um estado diferente. Com tudo a zero, trocar dois campos passava despercebido.
