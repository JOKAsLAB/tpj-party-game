import math
import struct
import unittest
from dataclasses import replace

from party.core.state import PERCENT_MAX, Outcome, ScoreKind
from party.minigames.paint.arena import MAX_SEED, OPEN_SEED
from party.minigames.paint.shots import SHOTS
from party.minigames.paint.state import (
    CELLS,
    MAX_BALLS,
    MAX_DROPS,
    NO_PAINT,
    BallState,
    DropState,
    INKS,
    PaintEvent,
    PaintState,
    PickupState,
    PlayerState,
    paint_of,
)

MAX_UDP_PAYLOAD: int = 1472  # Ethernet MTU 1500 (P8 p.7) minus the IPv4 and UDP headers
PAINT_STATE_BYTES: int = 1467  # 10 of header and 1457 of body; changing the format changes this
FIRST_FLOAT_OFFSET: int = 10  # the first player's x, right after the header


def _floor() -> bytes:
    """Some cells of each seat's paint, the rest bare."""
    cells = bytearray(CELLS)
    cells[0] = paint_of(0)
    cells[CELLS - 1] = paint_of(1)
    return bytes(cells)


def _state(
    balls: tuple[BallState, ...] = (BallState(1, 300.5, 200.25, 40.0, 2),),
    floor: bytes | None = None,
    drops: tuple[DropState, ...] = (DropState(0, 412, 98, 7),),
    pickup: PickupState | None = PickupState(1, 400, 120),
    seed: int = 4_000_000_000,
) -> PaintState:
    """Every number different, so that two swapped fields give a different state."""
    return PaintState(
        1234, PaintEvent.SHOT | PaintEvent.SPLAT | PaintEvent.DRIP, (12, 7), Outcome.PLAYING,
        (PlayerState(100.0, 250.5, 0.5, 0.25, 1), PlayerState(700.0, 350.75, -2.0, 0.0, 2)),
        3456, balls, drops, _floor() if floor is None else floor, pickup, seed,
    )


class PaintStateTest(unittest.TestCase):
    def test_survives_pack_and_unpack(self) -> None:
        state = _state()
        self.assertEqual(PaintState.unpack(state.pack()), state)

    def test_survives_with_no_ball_and_with_every_ball(self) -> None:
        full = tuple(BallState(slot % 2, float(slot), 2.0 * slot, 3.0 * slot) for slot in range(MAX_BALLS))
        for balls in ((), full):
            with self.subTest(balls=len(balls)):
                state = _state(balls)
                self.assertEqual(PaintState.unpack(state.pack()), state)

    def test_survives_with_no_drop_and_with_every_drop(self) -> None:
        full = tuple(DropState(slot % 2, 800 - slot, 600 - slot, slot) for slot in range(MAX_DROPS))
        for drops in ((), full):
            with self.subTest(drops=len(drops)):
                state = _state(drops=drops)
                self.assertEqual(PaintState.unpack(state.pack()), state)

    def test_survives_with_no_pick_up_on_the_floor(self) -> None:
        state = _state(pickup=None)
        self.assertEqual(PaintState.unpack(state.pack()), state)

    def test_survives_with_the_smallest_and_the_largest_seed(self) -> None:
        for seed in (OPEN_SEED, MAX_SEED):
            with self.subTest(seed=seed):
                state = _state(seed=seed)
                self.assertEqual(PaintState.unpack(state.pack()), state)

    def test_a_seed_out_of_32_bits_is_rejected(self) -> None:
        for seed in (-1, MAX_SEED + 1):
            with self.subTest(seed=seed), self.assertRaises(ValueError):
                _state(seed=seed)

    def test_a_kind_of_shot_that_does_not_exist_is_rejected(self) -> None:
        unknown = len(SHOTS.prototypes)
        players = (PlayerState(0.0, 0.0, 0.0, 0.0, unknown), PlayerState(0.0, 0.0, 0.0, 0.0))
        for name, make in (
            ("ball", lambda: _state(balls=(BallState(0, 0.0, 0.0, 0.0, unknown),))),
            ("pick-up", lambda: _state(pickup=PickupState(unknown, 0, 0))),
            ("player", lambda: replace(_state(), players=players)),
        ):
            with self.subTest(name), self.assertRaises(ValueError):
                make()

    def test_size_is_known_and_fits_one_datagram(self) -> None:
        packed = _state().pack()
        self.assertEqual(len(packed), PAINT_STATE_BYTES)
        self.assertEqual(PaintState.packed_size(), PAINT_STATE_BYTES)
        self.assertLess(len(packed), MAX_UDP_PAYLOAD)

    def test_the_score_is_a_share_of_the_floor(self) -> None:
        self.assertIs(PaintState.SCORE_KIND, ScoreKind.PERCENT)
        with self.assertRaises(ValueError):
            PaintState(
                0, PaintEvent(0), (PERCENT_MAX + 1, 0), Outcome.PLAYING,
                (PlayerState(0.0, 0.0, 0.0, 0.0), PlayerState(0.0, 0.0, 0.0, 0.0)), 0, (), (), bytes(CELLS),
            )

    def test_there_is_one_shared_ink_per_byte_of_the_floor(self) -> None:
        self.assertEqual([ink.byte for ink in INKS], [NO_PAINT, paint_of(0), paint_of(1)])
        self.assertEqual([ink.owner for ink in INKS], [None, 0, 1])
        for seat in range(2):
            with self.subTest(seat=seat):
                self.assertIs(INKS[paint_of(seat)], INKS[paint_of(seat)])
                self.assertEqual(INKS[paint_of(seat)].owner, seat)

    def test_each_seat_has_its_own_paint(self) -> None:
        self.assertEqual(len({NO_PAINT, paint_of(0), paint_of(1)}), 3)

    def test_too_many_balls_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            _state(tuple(BallState(0, 0.0, 0.0, 0.0) for _ in range(MAX_BALLS + 1)))

    def test_a_ball_of_a_seat_that_does_not_exist_is_rejected(self) -> None:
        for seat in (-1, 2):
            with self.subTest(seat=seat), self.assertRaises(ValueError):
                _state((BallState(seat, 0.0, 0.0, 0.0),))

    def test_too_many_drops_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            _state(drops=tuple(DropState(0, 0, 0, 0) for _ in range(MAX_DROPS + 1)))

    def test_a_drop_of_a_seat_that_does_not_exist_is_rejected(self) -> None:
        for seat in (-1, 2):
            with self.subTest(seat=seat), self.assertRaises(ValueError):
                _state(drops=(DropState(seat, 0, 0, 0),))

    def test_a_floor_of_the_wrong_size_or_with_unknown_paint_is_rejected(self) -> None:
        unknown = bytearray(CELLS)
        unknown[5] = paint_of(1) + 1
        for floor in (bytes(CELLS - 1), bytes(unknown)):
            with self.subTest(size=len(floor)), self.assertRaises(ValueError):
                _state(floor=floor)

    def test_unknown_paint_from_the_network_is_rejected(self) -> None:
        packed = bytearray(_state().pack())
        packed[-1] = paint_of(1) + 1  # the last cell of the floor, which ends the datagram
        with self.assertRaises(ValueError):
            PaintState.unpack(bytes(packed))

    def test_nan_from_the_network_is_rejected(self) -> None:
        packed = bytearray(_state().pack())
        struct.pack_into("!f", packed, FIRST_FLOAT_OFFSET, math.nan)
        with self.assertRaises(ValueError):
            PaintState.unpack(bytes(packed))

    def test_every_event_has_a_known_bit(self) -> None:
        for event in PaintEvent:
            with self.subTest(event=event):
                self.assertTrue(PaintState.EVENT_BITS & event)


if __name__ == "__main__":
    unittest.main()
