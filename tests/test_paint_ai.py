import unittest

from party.core.commands import Aim, Charge, Command, Move, Release
from party.core.loop import TICK_NS, TICK_RATE, FixedStep, GameLoop
from party.core.minigame import PLAYERS
from party.core.state import Outcome
from party.minigames.paint.ai import PaintAI, nearest_to_paint
from party.minigames.paint.arena import OPEN_SEED, generate_arena
from party.minigames.paint.simulation import MIN_RANGE, START, PaintSimulation, cell_at
from party.minigames.paint.state import CELLS, PaintState, paint_of

SECONDS_TO_FIRST_PAINT: int = 5  # time enough to turn, walk a little and land a first ball


class Idle:
    """A player who never touches the keys."""

    def poll(self, tick: int, state: PaintState) -> list[Command]:
        return []


BLOCKED_SEED: int = 5  # a block in front of seat 0, where its nearest cell would be


def _match(seat: int, seed: int = OPEN_SEED) -> GameLoop[PaintState]:
    """The AI on `seat`, and an idle player on the other, in the arena of `seed`."""
    controllers = [PaintAI(seat) if place == seat else Idle() for place in range(PLAYERS)]
    return GameLoop(PaintSimulation(seed), controllers, FixedStep())


def _run(loop: GameLoop[PaintState], seconds: int) -> PaintState:
    for _ in range(seconds * TICK_RATE):
        loop.advance(TICK_NS)
    return loop.current


class PaintAITest(unittest.TestCase):
    def test_the_ai_paints_soon_from_either_seat(self) -> None:
        for seat in range(PLAYERS):
            with self.subTest(seat=seat):
                state = _run(_match(seat), SECONDS_TO_FIRST_PAINT)
                self.assertGreater(state.floor.count(paint_of(seat)), 0)

    def test_the_ai_beats_a_player_who_does_nothing(self) -> None:
        for seed in (OPEN_SEED, BLOCKED_SEED):
            with self.subTest(seed=seed):
                self.assertIs(_run(_match(1, seed), 60).outcome, Outcome.SEAT_1_WON)

    def test_a_block_is_never_a_target(self) -> None:
        """Two cells left to paint: one under the block, nearer, and one free, farther."""
        blocked = generate_arena(BLOCKED_SEED).blocked
        x, y = START[0][0], START[0][1]
        under, free = cell_at(x + MIN_RANGE + 10.0, y), cell_at(x, y - 3 * MIN_RANGE)
        self.assertEqual((blocked[under], blocked[free]), (1, 0))
        floor = bytearray([paint_of(0)]) * CELLS
        floor[under] = floor[free] = 0
        open_target = nearest_to_paint(bytes(floor), bytes(CELLS), paint_of(0), x, y)
        target = nearest_to_paint(bytes(floor), blocked, paint_of(0), x, y)
        assert open_target is not None and target is not None
        self.assertEqual(cell_at(*open_target), under)  # with no block there, the nearer one
        self.assertEqual(cell_at(*target), free)

    def test_the_ai_gives_the_same_commands_as_the_keyboard(self) -> None:
        loop = _match(0)
        ai = PaintAI(0)
        kinds: set[type] = set()
        for _ in range(SECONDS_TO_FIRST_PAINT * TICK_RATE):
            kinds.update(type(command) for command in ai.poll(loop.current.tick + 1, loop.current))
            loop.advance(TICK_NS)
        self.assertLessEqual(kinds, {Move, Aim, Charge, Release})
        self.assertTrue({Charge, Release} <= kinds)

    def test_the_nearest_cell_to_paint_is_not_its_own_and_not_under_its_feet(self) -> None:
        floor = bytearray(CELLS)
        x, y = START[0][0], START[0][1]
        floor[cell_at(x + MIN_RANGE, y)] = paint_of(0)  # already its own: not worth a shot
        target = nearest_to_paint(bytes(floor), bytes(CELLS), paint_of(0), x, y)
        assert target is not None
        tx, ty = target
        distance = ((tx - x) ** 2 + (ty - y) ** 2) ** 0.5
        self.assertGreaterEqual(distance, MIN_RANGE)
        self.assertNotEqual(floor[cell_at(tx, ty)], paint_of(0))

    def test_a_floor_all_of_its_own_paint_has_nothing_left_to_paint(self) -> None:
        self.assertIsNone(nearest_to_paint(bytes([paint_of(1)]) * CELLS, bytes(CELLS), paint_of(1), 0.0, 0.0))

    def test_a_seat_that_does_not_exist_is_refused(self) -> None:
        for seat in (-1, PLAYERS):
            with self.subTest(seat=seat), self.assertRaises(ValueError):
                PaintAI(seat)


if __name__ == "__main__":
    unittest.main()
