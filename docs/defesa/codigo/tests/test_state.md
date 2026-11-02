# `tests/test_state.py`

Os testes do formato do estado, com o hóquei como exemplo (`party/core/state.py` e `party/minigames/hockey/state.py`). Comando: `python -m unittest tests.test_state`, na raiz e com o `.venv` ativo. São 11 testes.

## O código, bloco a bloco

### Importações, constantes e o estado de exemplo

```python
import math
import struct
import unittest

from party.minigames.hockey.state import (
    POWERUP_KIND_MAX,
    SCORE_MAX,
    HockeyEvent,
    HockeyState,
    PaddleState,
    PowerUpState,
    PuckState,
)

MAX_UDP_PAYLOAD: int = 1472  # Ethernet MTU 1500 (P8 p.7) minus the IPv4 and UDP headers
HOCKEY_STATE_BYTES: int = 58  # 7 of header and 51 of body; changing the format changes this
PUCK_X_OFFSET: int = 7  # first float after the header


def _state(
    events: HockeyEvent = HockeyEvent(0), puck_x: float = 400.0, score: tuple[int, int] = (3, 4),
    powerup_kind: int = 2,
) -> HockeyState:
    """Every number different, so that two swapped fields give a different state."""
    return HockeyState(
        tick=1234,
        events=events,
        puck=PuckState(puck_x, 300.25, -12.5, 6.0),
        paddles=(PaddleState(100.0, 250.5, 0.5), PaddleState(700.0, 350.75, -1.5)),
        score=score,
        powerup=PowerUpState(powerup_kind, 200.5, 150.25),
    )
```

- `MAX_UDP_PAYLOAD`: o maior datagrama UDP que não se fragmenta numa rede Ethernet. Os 1500 bytes do MTU (P8 p.7), menos 20 do cabeçalho IP (p.6) e 8 do UDP (p.12). Fica no teste porque só o teste o usa; a rede (M2) terá a sua.
- O estado de exemplo tem também um power-up (tipo 2, em (200,5; 150,25)), para o teste de ida e volta apanhar um engano na ordem dos seus campos.
- `HOCKEY_STATE_BYTES` fixa o tamanho do formato. Se alguém mudar o `BODY`, o teste falha e obriga a decidir de propósito (e a atualizar os números da defesa).
- `PUCK_X_OFFSET`: o `x` do disco começa no byte 7, logo a seguir ao cabeçalho. Serve para estragar esse número de propósito.
- `_state` faz um estado de exemplo com todos os números diferentes, para uma troca de campos se notar. Na primeira versão os dois tacos tinham `y = 300`, e trocar o `left.y` com o `right.y` passava despercebido. Os valores são exatos em `float32` (250.5, -12.5…), para a comparação poder ser exata. Os parâmetros deixam cada teste mudar só o que lhe interessa.

### Ida e volta e precisão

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

```python
    def test_decoded_events_work_like_the_hosts(self) -> None:
        decoded = HockeyState.unpack(_state(HockeyEvent.GOAL).pack())
        assert isinstance(decoded.events, HockeyEvent)
        self.assertIn(HockeyEvent.GOAL, decoded.events)
        self.assertNotIn(HockeyEvent.PUCK_HIT_WALL, decoded.events)
```

- O estado que chega tem de se usar como o do anfitrião. Antes de o `_from_body` converter para `HockeyEvent`, o `in` dava `TypeError` no estado que chegava e funcionava no do anfitrião.
- O `assert isinstance` prova em runtime que chega mesmo um `HockeyEvent`. O pyright já sabe o tipo, porque o `HockeyState` é um `State[HockeyEvent]`, mas os genéricos desaparecem quando o programa corre. Quem garante o tipo no outro PC é a conversão no `_from_body`, e este teste verifica-a.

### Tamanho

```python
    def test_size_is_known_and_fits_one_datagram(self) -> None:
        packed = _state().pack()
        self.assertEqual(len(packed), HOCKEY_STATE_BYTES)
        self.assertEqual(HockeyState.packed_size(), HOCKEY_STATE_BYTES)
        self.assertLess(len(packed), MAX_UDP_PAYLOAD)
```

- O tamanho tem de ser o conhecido (58 bytes), tanto o real como o anunciado, e caber num datagrama sem fragmentar. **Este teste falhou quando os power-ups entraram no estado** (58 em vez de 49), como devia: obrigou a atualizar o número, e com ele os da defesa (ADR 0018).

### Erros

```python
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
- **Marcador fora de um byte**: -1 e 256, criados no anfitrião. Dão `ValueError` logo, e não só no `pack`.
- **Bit desconhecido**: `EVENT_BITS` é 7 (os bits 1, 2 e 4), e 7 + 1 = 8 é o primeiro bit que nenhum evento usa. `HockeyEvent(8)` não dá erro, porque um `IntFlag` guarda os bits que não conhece (o comportamento `KEEP`, por omissão desde o Python 3.11); é o `State` que o rejeita, e é isso que se testa. **Este teste apanhou um erro**: o `~` de um `IntFlag` só inverte os bits definidos, por isso a verificação nunca disparava (ver `party/core/state.md`).
- **Todos os eventos conhecidos**: se alguém acrescentar um `HockeyEvent` e se esquecer do `EVENT_BITS`, este teste falha.

## Perguntas que o docente pode fazer

1. **Como sabem que o estado cabe num pacote?** Um teste compara o tamanho com 1472 bytes: o MTU de 1500 (P8 p.7) menos os cabeçalhos IP e UDP.
2. **Os testes já apanharam algum erro?** Sim, o do `~` no `IntFlag`: a validação de eventos não fazia nada, e o teste do bit desconhecido falhou na primeira vez que correu.
3. **Porque é que o estado de exemplo tem valores tão diferentes?** Para uma troca de campos dar um estado diferente. Com tudo a zero, trocar dois campos passava despercebido.
