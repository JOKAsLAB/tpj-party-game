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


class TagEvent(IntFlag):
    NOTHING = 0


@dataclass(frozen=True, slots=True)
class TagState(State[TagEvent]):
    """A state with a field of bytes next to a number, as the Pinta's grid of paint."""

    tag: bytes
    weight: float

    MINIGAME = MinigameId.PAINT  # any id will do: the tests send it only to themselves
    EVENT_BITS = 0
    BODY = struct.Struct("!4sf")

    def _body_values(self) -> tuple[BodyValue, ...]:
        return self.tag, self.weight

    @classmethod
    def _from_body(cls, header: Header, values: tuple[BodyValue, ...]) -> Self:
        tag, weight = values
        assert isinstance(tag, bytes)
        return cls(header.tick, TagEvent(header.events), header.score, header.outcome, tag, float(weight))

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


class HockeyStateTest(unittest.TestCase):
    def test_survives_pack_and_unpack(self) -> None:
        state = _state(HockeyEvent.GOAL | HockeyEvent.PUCK_HIT_WALL | HockeyEvent.POWERUP_TAKEN)
        self.assertEqual(HockeyState.unpack(state.pack()), state)

    def test_floats_keep_float32_precision(self) -> None:
        decoded = HockeyState.unpack(_state(puck_x=123.456).pack())
        self.assertTrue(math.isclose(decoded.puck.x, 123.456, rel_tol=1e-6))

    def test_decoded_events_work_like_the_hosts(self) -> None:
        decoded = HockeyState.unpack(_state(HockeyEvent.GOAL).pack())
        assert isinstance(decoded.events, HockeyEvent)
        self.assertIn(HockeyEvent.GOAL, decoded.events)
        self.assertNotIn(HockeyEvent.PUCK_HIT_WALL, decoded.events)

    def test_decoded_outcome_is_an_outcome_not_a_bare_number(self) -> None:
        decoded = HockeyState.unpack(_state().pack())
        self.assertIs(decoded.outcome, Outcome.SEAT_0_WON)

    def test_unknown_outcome_from_the_network_is_rejected(self) -> None:
        packed = bytearray(_state().pack())
        packed[OUTCOME_OFFSET] = max(Outcome) + 1
        with self.assertRaisesRegex(ValueError, "Outcome"):
            HockeyState.unpack(bytes(packed))

    def test_size_is_known_and_fits_one_datagram(self) -> None:
        packed = _state().pack()
        self.assertEqual(len(packed), HOCKEY_STATE_BYTES)
        self.assertEqual(HockeyState.packed_size(), HOCKEY_STATE_BYTES)
        self.assertLess(len(packed), MAX_UDP_PAYLOAD)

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


class BytesFieldTest(unittest.TestCase):
    def test_a_field_of_bytes_survives_pack_and_unpack(self) -> None:
        state = TagState(5, TagEvent(0), (0, 0), Outcome.PLAYING, b"\x00\x01\x02\x01", 2.5)
        self.assertEqual(TagState.unpack(state.pack()), state)

    def test_the_numbers_next_to_the_bytes_are_still_checked(self) -> None:
        with self.assertRaises(ValueError):
            TagState(5, TagEvent(0), (0, 0), Outcome.PLAYING, b"\x00\x00\x00\x00", math.nan)


class NoTickTest(unittest.TestCase):
    def test_no_tick_is_below_every_real_tick(self) -> None:
        self.assertLess(NO_TICK, 0)  # real ticks count from 0
        with self.assertRaises(ValueError):
            check_tick(NO_TICK)


if __name__ == "__main__":
    unittest.main()
