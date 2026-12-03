import unittest
from dataclasses import replace

from party.core.state import Outcome
from party.minigames.petanque.state import (
    BALLS_PER_SEAT,
    MAX_BALLS,
    BallState,
    JackState,
    PetanqueEvent,
    PetanqueState,
    Phase,
)

MAX_UDP_PAYLOAD: int = 1472  # Ethernet MTU 1500 (P8 p.7) minus the IPv4 and UDP headers
PETANQUE_STATE_BYTES: int = 110  # 10 of header and 100 of body; changing the format changes this
PHASE_OFFSET: int = 10  # the phase's byte, right after the header


def _state(balls: tuple[BallState, ...] = (BallState(1, 300.5, 200.25, 40.0),), in_play: bool = True) -> PetanqueState:
    """Every number different, so that two swapped fields give a different state."""
    return PetanqueState(
        1234, PetanqueEvent.THROW | PetanqueEvent.LAND | PetanqueEvent.OUT, (3, 2), Outcome.PLAYING,
        Phase.MOVING, 1, -1.25, 0.5, (2, 1), JackState(410.5, 250.75, in_play), balls,
    )


class PetanqueStateTest(unittest.TestCase):
    def test_survives_pack_and_unpack(self) -> None:
        state = _state()
        self.assertEqual(PetanqueState.unpack(state.pack()), state)

    def test_survives_with_no_ball_and_with_every_ball(self) -> None:
        full = tuple(BallState(slot % 2, float(slot), 2.0 * slot, 3.0 * slot) for slot in range(MAX_BALLS))
        for balls in ((), full):
            with self.subTest(balls=len(balls)):
                state = _state(balls)
                self.assertEqual(PetanqueState.unpack(state.pack()), state)

    def test_a_jack_off_the_field_survives(self) -> None:
        state = _state(in_play=False)
        self.assertFalse(PetanqueState.unpack(state.pack()).jack.in_play)

    def test_every_phase_survives(self) -> None:
        for phase in Phase:
            with self.subTest(phase=phase.name):
                state = replace(_state(), phase=phase)
                self.assertEqual(PetanqueState.unpack(state.pack()).phase, phase)

    def test_has_the_same_size_every_tick_and_fits_one_datagram(self) -> None:
        self.assertEqual(len(_state(()).pack()), PETANQUE_STATE_BYTES)
        self.assertEqual(len(_state().pack()), PETANQUE_STATE_BYTES)
        self.assertLessEqual(PETANQUE_STATE_BYTES, MAX_UDP_PAYLOAD)

    def test_an_unknown_phase_is_refused(self) -> None:
        data = bytearray(_state().pack())
        data[PHASE_OFFSET] = max(Phase) + 1
        with self.assertRaises(ValueError):
            PetanqueState.unpack(bytes(data))

    def test_refuses_impossible_states(self) -> None:
        cases = {
            "thrower": {"thrower": 2},
            "charge above a full charge": {"charge": 1.5},
            "charge below a tap": {"charge": -0.1},
            "more balls left than a seat has": {"balls_left": (BALLS_PER_SEAT + 1, 0)},
            "balls left below none": {"balls_left": (0, -1)},
            "too many balls": {"balls": tuple(BallState(0, 1.0, 1.0) for _ in range(MAX_BALLS + 1))},
            "a ball of no seat": {"balls": (BallState(2, 1.0, 1.0),)},
            "a ball under the ground": {"balls": (BallState(0, 1.0, 1.0, -1.0),)},
        }
        for name, change in cases.items():
            with self.subTest(name), self.assertRaises(ValueError):
                replace(_state(), **change)

    def test_the_hit_bits_survive(self) -> None:
        hits = PetanqueEvent.BALL_HIT | PetanqueEvent.JACK_HIT | PetanqueEvent.STONE_HIT
        state = replace(_state(), events=hits)
        self.assertEqual(PetanqueState.unpack(state.pack()).events, hits)


if __name__ == "__main__":
    unittest.main()
