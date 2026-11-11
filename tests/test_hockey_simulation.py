import math
import unittest

from party.core.commands import Command, PlayerIntent
from party.core.loop import NANOSECONDS_PER_SECOND, TICK_RATE, FixedStep, GameLoop
from party.core.state import WON_BY
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    GOALS_TO_WIN,
    PADDLE_REACH,
    PADDLE_SPEED,
    PADDLE_START_INSET,
    PUCK_RADIUS,
    HockeySimulation,
    Paddle,
)
from party.minigames.hockey.powerups import POWERUPS, PowerUpSchedule
from party.minigames.hockey.state import NO_POWERUP, HockeyEvent, HockeyState

DT: float = 1 / TICK_RATE
QUARTER_SECOND_TICKS: int = TICK_RATE // 4
LONG_PUSH_TICKS: int = TICK_RATE * 5  # far longer than crossing the arena takes
PUSH_TICKS: int = TICK_RATE  # a second: the paddle reaches the middle in well under that
EDGE_TOLERANCE: float = 1e-6  # world units; rounding after the overlap is undone
BOOST: float = 1.5
BOOST_SECONDS: float = 0.5
ON_THE_PUCK_PATH: tuple[float, float] = (560.0, ARENA_HEIGHT / 2)  # right of the centre, where a hit sends it
SOON: float = 0.5  # seconds before a power-up appears in these tests


def _run(
    simulation: HockeySimulation, ticks: int, left: PlayerIntent, right: PlayerIntent | None = None
) -> HockeyState:
    intents = (left, right or PlayerIntent())
    state = simulation.initial_state()
    for tick in range(1, ticks + 1):
        state = simulation.update(tick, intents, DT)
    return state


def _hit_the_puck(test: unittest.TestCase, simulation: HockeySimulation) -> tuple[int, HockeyState]:
    """Push the left paddle straight at the puck, which waits in the centre. Returns the tick of
    the first hit and the state it made."""
    intents = (PlayerIntent(move_x=1.0), PlayerIntent())
    for tick in range(1, PUSH_TICKS + 1):
        state = simulation.update(tick, intents, DT)
        if HockeyEvent.PUCK_HIT_PADDLE in state.events:
            return tick, state
    test.fail("the paddle never reached the puck")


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

    def test_a_round_paddle_ignores_turning(self) -> None:
        simulation = HockeySimulation()
        start = simulation.initial_state().paddles[0]
        state = _run(simulation, QUARTER_SECOND_TICKS, PlayerIntent(turn=1.0))
        self.assertEqual(state.paddles[0], start)

    def test_a_paddle_pushed_at_the_puck_hits_it_away(self) -> None:
        _, state = _hit_the_puck(self, HockeySimulation())
        self.assertGreater(state.puck.vx, 0.0)

    def test_the_puck_bounces_off_the_walls_and_stays_in_the_arena(self) -> None:
        simulation = HockeySimulation()
        hit_tick, _ = _hit_the_puck(self, simulation)
        intents = (PlayerIntent(), PlayerIntent(move_y=1.0))  # the right paddle steps out of the way
        events = HockeyEvent(0)
        for tick in range(hit_tick + 1, hit_tick + LONG_PUSH_TICKS):
            state = simulation.update(tick, intents, DT)
            events |= state.events
            puck = state.puck
            self.assertTrue(PUCK_RADIUS - EDGE_TOLERANCE <= puck.x <= ARENA_WIDTH - PUCK_RADIUS + EDGE_TOLERANCE)
            self.assertTrue(PUCK_RADIUS - EDGE_TOLERANCE <= puck.y <= ARENA_HEIGHT - PUCK_RADIUS + EDGE_TOLERANCE)
        self.assertIn(HockeyEvent.PUCK_HIT_WALL, events)

    def test_a_boost_speeds_the_paddle_up_until_it_runs_out(self) -> None:
        paddle = Paddle(PADDLE_START_INSET, 0.0, ARENA_WIDTH / 2)
        paddle.boost(BOOST, BOOST_SECONDS)
        down = PlayerIntent(move_y=1.0)
        paddle.update(down, DT)
        self.assertAlmostEqual(paddle.body.vy, PADDLE_SPEED * BOOST)
        for _ in range(round(BOOST_SECONDS * TICK_RATE) + 2):
            paddle.update(down, DT)
        self.assertAlmostEqual(paddle.body.vy, PADDLE_SPEED)

    def test_a_power_up_appears_once_its_period_has_passed(self) -> None:
        simulation = HockeySimulation(PowerUpSchedule(POWERUPS.kinds, (ON_THE_PUCK_PATH,), SOON))
        idle = (PlayerIntent(), PlayerIntent())
        before = simulation.update(1, idle, DT)
        state = before
        for tick in range(2, round(SOON * TICK_RATE) + 2):
            state = simulation.update(tick, idle, DT)
        self.assertEqual(before.powerup.kind, NO_POWERUP)
        self.assertEqual((state.powerup.kind, state.powerup.x, state.powerup.y), (1, *ON_THE_PUCK_PATH))

    def test_the_puck_takes_the_power_up_and_its_program_runs(self) -> None:
        boost = next(kind for kind in POWERUPS.kinds if kind.name == "boost")
        simulation = HockeySimulation(PowerUpSchedule((boost,), (ON_THE_PUCK_PATH,), SOON))
        hit_tick, hit = _hit_the_puck(self, simulation)
        speed_after_hit = math.hypot(hit.puck.vx, hit.puck.vy)
        idle = (PlayerIntent(), PlayerIntent())
        for tick in range(hit_tick + 1, hit_tick + TICK_RATE):
            state = simulation.update(tick, idle, DT)
            if HockeyEvent.POWERUP_TAKEN in state.events:
                break
        else:
            self.fail("the puck never took the power-up")
        self.assertEqual(state.powerup.kind, NO_POWERUP)
        self.assertGreater(math.hypot(state.puck.vx, state.puck.vy), speed_after_hit * BOOST * 0.95)

    def test_every_power_up_in_the_game_file_runs_in_a_match(self) -> None:
        idle = (PlayerIntent(), PlayerIntent())
        for kind in POWERUPS.kinds:
            with self.subTest(kind.name):
                simulation = HockeySimulation(PowerUpSchedule((kind,), (ON_THE_PUCK_PATH,), SOON))
                hit_tick, _ = _hit_the_puck(self, simulation)
                taken = HockeyEvent(0)
                for tick in range(hit_tick + 1, hit_tick + TICK_RATE):
                    taken |= simulation.update(tick, idle, DT).events
                self.assertIn(HockeyEvent.POWERUP_TAKEN, taken)

    def test_nobody_takes_a_power_up_before_the_puck_is_hit(self) -> None:
        on_the_puck = (ARENA_WIDTH / 2, ARENA_HEIGHT / 2)
        simulation = HockeySimulation(PowerUpSchedule(POWERUPS.kinds, (on_the_puck,), SOON))
        state = _run(simulation, round(SOON * TICK_RATE) * 2, PlayerIntent())
        self.assertNotEqual(state.powerup.kind, NO_POWERUP)

    def test_the_state_shows_the_score_and_the_end_of_the_match(self) -> None:
        simulation = HockeySimulation()
        simulation._award_point(1)
        self.assertEqual(simulation.update(1, (PlayerIntent(), PlayerIntent()), DT).score, (0, 1))
        for _ in range(GOALS_TO_WIN - 1):
            simulation._award_point(1)
        state = simulation.update(2, (PlayerIntent(move_x=1.0), PlayerIntent()), DT)
        self.assertEqual((state.score, state.outcome), ((0, GOALS_TO_WIN), WON_BY[1]))
        self.assertEqual(state.paddles[0].x, PADDLE_START_INSET)  # the match is over: nothing moves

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
