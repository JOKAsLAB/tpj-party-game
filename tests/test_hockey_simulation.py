import math
import unittest

from party.core.commands import Command, PlayerIntent
from party.core.loop import NANOSECONDS_PER_SECOND, TICK_RATE, FixedStep, GameLoop
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    PADDLE_REACH,
    PADDLE_SPEED,
    PADDLE_START_INSET,
    PADDLE_TURN_SPEED,
    HockeySimulation,
)
from party.minigames.hockey.state import HockeyState

DT: float = 1 / TICK_RATE
QUARTER_SECOND_TICKS: int = TICK_RATE // 4
LONG_PUSH_TICKS: int = TICK_RATE * 5  # far longer than crossing the arena takes


def _run(
    simulation: HockeySimulation, ticks: int, left: PlayerIntent, right: PlayerIntent | None = None
) -> HockeyState:
    intents = (left, right or PlayerIntent())
    state = simulation.initial_state()
    for tick in range(1, ticks + 1):
        state = simulation.update(tick, intents, DT)
    return state


class IdleController:
    def poll(self, tick: int, state: HockeyState) -> list[Command]:
        return []


class HockeySimulationTest(unittest.TestCase):
    def test_starts_with_paddles_apart_and_the_puck_in_the_centre(self) -> None:
        state = HockeySimulation().initial_state()
        left, right = state.paddles
        self.assertEqual(state.tick, 0)
        self.assertEqual((left.x, right.x), (PADDLE_START_INSET, ARENA_WIDTH - PADDLE_START_INSET))
        self.assertEqual((state.puck.x, state.puck.y), (ARENA_WIDTH / 2, ARENA_HEIGHT / 2))
        self.assertEqual(state.score, (0, 0))

    def test_full_stick_moves_at_paddle_speed(self) -> None:
        state = _run(HockeySimulation(), QUARTER_SECOND_TICKS, PlayerIntent(move_y=1.0))
        self.assertAlmostEqual(state.paddles[0].y, ARENA_HEIGHT / 2 + PADDLE_SPEED / 4, places=3)

    def test_diagonal_is_no_faster_than_straight(self) -> None:
        state = _run(HockeySimulation(), QUARTER_SECOND_TICKS, PlayerIntent(move_x=1.0, move_y=1.0))
        paddle = state.paddles[0]
        distance = math.hypot(paddle.x - PADDLE_START_INSET, paddle.y - ARENA_HEIGHT / 2)
        self.assertAlmostEqual(distance, PADDLE_SPEED / 4, places=3)

    def test_half_stick_keeps_half_speed(self) -> None:
        state = _run(HockeySimulation(), QUARTER_SECOND_TICKS, PlayerIntent(move_y=0.5))
        self.assertAlmostEqual(state.paddles[0].y, ARENA_HEIGHT / 2 + PADDLE_SPEED / 8, places=3)

    def test_paddles_never_leave_their_half(self) -> None:
        simulation = HockeySimulation()
        state = _run(
            simulation, LONG_PUSH_TICKS,
            PlayerIntent(move_x=1.0, move_y=1.0), PlayerIntent(move_x=-1.0, move_y=-1.0),
        )
        left, right = state.paddles
        self.assertEqual(left.x, ARENA_WIDTH / 2 - PADDLE_REACH)
        self.assertEqual(left.y, ARENA_HEIGHT - PADDLE_REACH)
        self.assertEqual(right.x, ARENA_WIDTH / 2 + PADDLE_REACH)
        self.assertEqual(right.y, PADDLE_REACH)

    def test_paddle_against_an_edge_stops(self) -> None:
        simulation = HockeySimulation()
        intent = PlayerIntent(move_x=-1.0)
        before = _run(simulation, LONG_PUSH_TICKS, intent).paddles[0]
        after = simulation.update(LONG_PUSH_TICKS + 1, (intent, PlayerIntent()), DT).paddles[0]
        self.assertEqual(before.x, PADDLE_REACH)
        self.assertEqual(after, before)

    def test_full_turn_spins_at_turn_speed_and_the_angle_stays_bounded(self) -> None:
        state = _run(HockeySimulation(), QUARTER_SECOND_TICKS, PlayerIntent(turn=1.0))
        self.assertAlmostEqual(state.paddles[0].angle, PADDLE_TURN_SPEED / 4, places=6)
        state = _run(HockeySimulation(), LONG_PUSH_TICKS, PlayerIntent(turn=1.0))
        self.assertLessEqual(abs(state.paddles[0].angle), math.pi)

    def test_wrong_number_of_intents_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            HockeySimulation().update(1, (PlayerIntent(),), DT)

    def test_runs_in_the_game_loop(self) -> None:
        loop = GameLoop(HockeySimulation(), (IdleController(), IdleController()), FixedStep())
        for _ in range(TICK_RATE):
            loop.advance(NANOSECONDS_PER_SECOND // TICK_RATE)
        self.assertEqual(loop.current.tick, TICK_RATE)


if __name__ == "__main__":
    unittest.main()
