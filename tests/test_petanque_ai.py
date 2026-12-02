import math
import unittest
from collections.abc import Callable
from dataclasses import replace

from party.core.commands import Aim, Charge, Command, Release
from party.core.loop import TICK_NS, TICK_RATE, FixedStep, GameLoop
from party.core.minigame import PLAYERS
from party.core.state import Outcome
from party.minigames.petanque.ai import MISTAKES, SHORT_OF_JACK, THINK_TICKS, PetanqueAI, charge_for, plan_throw
from party.minigames.petanque.simulation import (
    AIM_LIMIT,
    BALL_RADIUS,
    CHARGE_SECONDS,
    CIRCLE_X,
    CIRCLE_Y,
    JACK_RADIUS,
    STRAIGHT,
    PetanqueSimulation,
    stop_distance,
)
from party.minigames.petanque.state import BALLS_PER_SEAT, PetanqueState, Phase

SIDE: tuple[float, float] = (CIRCLE_X + 150.0, CIRCLE_Y - 250.0)  # a jack ahead and to the right: the AI must turn
BEYOND_AIM: tuple[float, float] = (10.0, CIRCLE_Y - 10.0)  # a jack to the left of the circle, past the aim's limit
AHEAD: tuple[float, float] = (CIRCLE_X, CIRCLE_Y - 300.0)  # a jack straight ahead: the AI need not turn
CHARGE_STEP: float = 1 / (CHARGE_SECONDS * TICK_RATE)  # the charge a tick of holding adds
SETTLE_SECONDS: int = 10  # far longer than a turn and a throw take; past it a test fails
MATCH_SECONDS: int = 600  # far longer than a match between two AIs takes


class Idle:
    """A player who never touches the keys."""

    def poll(self, tick: int, state: PetanqueState) -> list[Command]:
        return []


def _match(seat: int, spot: tuple[float, float] = SIDE) -> GameLoop[PetanqueState]:
    """The AI on `seat`, and an idle player on the other, with the jack always at `spot`."""
    controllers = [PetanqueAI(seat) if place == seat else Idle() for place in range(PLAYERS)]
    return GameLoop(PetanqueSimulation(jack_spots=(spot,)), controllers, FixedStep())


def _run_until(
    loop: GameLoop[PetanqueState], done: Callable[[PetanqueState], bool], seconds: int
) -> PetanqueState:
    """Advance `loop` a tick at a time until `done(state)` holds; fails the test after `seconds`."""
    for _ in range(seconds * TICK_RATE):
        loop.advance(TICK_NS)
        if done(loop.current):
            return loop.current
    raise AssertionError(f"not done after {seconds} s")


def _ai_match() -> PetanqueState:
    """Two AIs play a whole match; the state of its last tick."""
    loop = GameLoop(PetanqueSimulation(), (PetanqueAI(0), PetanqueAI(1)), FixedStep())
    return _run_until(loop, lambda state: state.outcome is not Outcome.PLAYING, MATCH_SECONDS)


class ChargeForTest(unittest.TestCase):
    def test_it_is_the_inverse_of_the_stop_distance(self) -> None:
        for charge in (0.0, 0.25, 0.5, 0.75, 1.0):
            with self.subTest(charge=charge):
                self.assertAlmostEqual(charge_for(stop_distance(charge)), charge, places=9)

    def test_a_distance_out_of_reach_gets_the_nearest_charge_there_is(self) -> None:
        self.assertEqual(charge_for(stop_distance(0.0) / 2), 0.0)
        self.assertEqual(charge_for(-1.0), 0.0)
        self.assertEqual(charge_for(stop_distance(1.0) + 100.0), 1.0)


class PlanThrowTest(unittest.TestCase):
    def test_it_aims_along_the_line_from_the_circle_to_the_jack(self) -> None:
        aim, charge = plan_throw(CIRCLE_X, CIRCLE_Y - 300.0, (0.0, 0.0))
        self.assertAlmostEqual(aim, STRAIGHT)
        self.assertAlmostEqual(charge, charge_for(300.0 - SHORT_OF_JACK))

    def test_a_mistake_moves_the_aim_and_the_distance(self) -> None:
        aim, charge = plan_throw(CIRCLE_X, CIRCLE_Y - 300.0, (0.03, -15.0))
        self.assertAlmostEqual(aim, STRAIGHT + 0.03)
        self.assertAlmostEqual(charge, charge_for(300.0 - SHORT_OF_JACK - 15.0))

    def test_a_jack_past_the_aims_limit_gets_the_nearest_aim_there_is(self) -> None:
        self.assertAlmostEqual(plan_throw(*BEYOND_AIM, (0.0, 0.0))[0], STRAIGHT - AIM_LIMIT)

    def test_the_first_throw_is_without_a_mistake_and_the_others_have_one(self) -> None:
        self.assertEqual(MISTAKES[0], (0.0, 0.0))
        self.assertTrue(all(mistake != (0.0, 0.0) for mistake in MISTAKES[1:]))


class PetanqueAITest(unittest.TestCase):
    def test_its_first_ball_stops_just_short_of_the_jack_without_touching_it(self) -> None:
        state = _run_until(_match(0), lambda state: state.thrower == 1, SETTLE_SECONDS)
        (ball,) = state.balls
        gap = math.hypot(ball.x - SIDE[0], ball.y - SIDE[1])
        self.assertEqual((state.jack.x, state.jack.y), SIDE)  # the jack has not moved
        self.assertGreater(gap, BALL_RADIUS + JACK_RADIUS)
        # It plans SHORT_OF_JACK; a tick more of charge rolls it at most ~7 units further.
        self.assertLessEqual(gap, SHORT_OF_JACK + 1.0)

    def test_it_waits_a_little_when_its_turn_comes(self) -> None:
        start = PetanqueSimulation(jack_spots=(SIDE,)).initial_state()
        ai = PetanqueAI(0)
        for tick in range(1, THINK_TICKS + 1):
            self.assertEqual(ai.poll(tick, start), [], f"tick {tick}")
        self.assertNotEqual(ai.poll(THINK_TICKS + 1, start), [])

    def test_its_next_throw_carries_the_next_mistake(self) -> None:
        start = PetanqueSimulation(jack_spots=(AHEAD,)).initial_state()
        ai = PetanqueAI(0)
        ai.poll(1, start)
        self.assertEqual(ai.poll(1 + THINK_TICKS, start), [Charge(1 + THINK_TICKS)])  # aimed already: no mistake
        ai.poll(2 + THINK_TICKS, replace(start, charge=1.0))
        ai.poll(3 + THINK_TICKS, replace(start, phase=Phase.MOVING))
        ai.poll(4 + THINK_TICKS, start)
        tick = 4 + 2 * THINK_TICKS
        self.assertEqual(ai.poll(tick, start), [Aim(tick, math.copysign(1.0, MISTAKES[1][0]))])

    def test_it_does_nothing_while_the_other_seat_aims(self) -> None:
        start = PetanqueSimulation(jack_spots=(SIDE,)).initial_state()
        ai = PetanqueAI(1)
        self.assertTrue(all(ai.poll(tick, start) == [] for tick in range(1, 3 * THINK_TICKS)))

    def test_it_throws_even_at_a_jack_past_the_aims_limit(self) -> None:
        state = _run_until(_match(0, BEYOND_AIM), lambda state: state.phase is Phase.MOVING, SETTLE_SECONDS)
        self.assertEqual(state.balls_left[0], BALLS_PER_SEAT - 1)

    def test_it_gives_the_same_commands_as_the_keyboard(self) -> None:
        loop = _match(0)
        ai = PetanqueAI(0)
        kinds: set[type] = set()
        for _ in range(SETTLE_SECONDS * TICK_RATE):
            kinds.update(type(command) for command in ai.poll(loop.current.tick + 1, loop.current))
            loop.advance(TICK_NS)
        self.assertLessEqual(kinds, {Aim, Charge, Release})
        self.assertTrue({Aim, Charge, Release} <= kinds)

    def test_two_ais_play_a_match_to_its_end_and_the_same_way_every_time(self) -> None:
        first, second = _ai_match(), _ai_match()
        self.assertIn(first.outcome, (Outcome.SEAT_0_WON, Outcome.SEAT_1_WON))
        self.assertEqual(first, second)

    def test_a_seat_that_does_not_exist_is_refused(self) -> None:
        for seat in (-1, PLAYERS):
            with self.subTest(seat=seat), self.assertRaises(ValueError):
                PetanqueAI(seat)


if __name__ == "__main__":
    unittest.main()
