import math
import unittest
from collections.abc import Generator
from dataclasses import replace

from party.core.commands import Command, PlayerIntent
from party.core.loop import TICK_NS, TICK_RATE, FixedStep, GameLoop
from party.core.state import Outcome
from party.minigames.petanque.ai import PetanqueAI, charge_for
from party.minigames.petanque.search import (
    AIM_STEP,
    CHARGE_TICKS,
    DRAW_ACROSS,
    DRAW_ALONG,
    HARD_DEPTH,
    MEDIUM_DEPTH,
    RELEASE_EARLY,
    ROLL_TICKS,
    LookAhead,
    MinimaxPlanner,
    Throw,
    best_throw,
    evaluate,
    last_word,
    minimax,
    target_points,
    throw_toward,
    throws,
    voids,
)
from party.minigames.petanque.simulation import (
    AIM_LIMIT,
    CIRCLE_X,
    CIRCLE_Y,
    STRAIGHT,
    TICK_SECONDS,
    PetanqueSimulation,
    Table,
    score_round,
)
from party.minigames.petanque.state import BALLS_PER_SEAT, BallState, JackState, PetanqueState, Phase

JACK: JackState = JackState(CIRCLE_X + 120.0, CIRCLE_Y - 310.0)  # ahead and to the right: a stone-free spot
FULL: tuple[int, int] = (BALLS_PER_SEAT, BALLS_PER_SEAT)
START: Table = Table(JACK, (), 0, STRAIGHT, FULL, 0)  # the round's first throw
NEAR_THEIRS: BallState = BallState(1, JACK.x + 15.0, JACK.y + 15.0)  # the other seat's ball, holding the point
FAR_MINE: BallState = BallState(0, JACK.x - 90.0, JACK.y + 60.0)
# Seat 0 throws, as it does not hold the point; each seat has two balls left.
BEHIND: Table = Table(JACK, (FAR_MINE, NEAR_THEIRS), 0, STRAIGHT, (2, 2), 1)
# The jack near the top edge, where some throws knock it off the field, with a ball of seat 0 against
# it; seat 1, which did not start the round, throws.
EDGE_JACK: JackState = JackState(CIRCLE_X, 60.0)
EDGE_TABLE: Table = Table(EDGE_JACK, (BallState(0, EDGE_JACK.x, EDGE_JACK.y + 18.0),), 1, STRAIGHT, (2, 3), 0)
SETTLE_SECONDS: int = 10  # far longer than a search, a turn and a throw take; past it a test fails


def _finish[T](thinking: Generator[None, None, T]) -> tuple[T, int]:
    """Run a search to its end: what it returns, and how many times it yielded."""
    steps = 0
    while True:
        try:
            next(thinking)
        except StopIteration as done:
            return done.value, steps
        steps += 1


def _after(look: LookAhead, table: Table, throw: Throw) -> Table:
    return _finish(look.throw(table, throw))[0]


class Idle:
    """A player who never touches the keys."""

    def poll(self, tick: int, state: PetanqueState) -> list[Command]:
        return []


class ThrowTowardTest(unittest.TestCase):
    def test_a_spot_straight_ahead_needs_no_turn_and_the_charge_that_stops_there(self) -> None:
        aim, ticks = throw_toward(STRAIGHT, CIRCLE_X, CIRCLE_Y - 300.0)
        self.assertEqual(aim, STRAIGHT)
        self.assertEqual(ticks, round(charge_for(300.0) * CHARGE_TICKS))

    def test_the_aim_is_a_whole_number_of_turning_ticks_away(self) -> None:
        aim_now = STRAIGHT + 0.1
        aim, _ = throw_toward(aim_now, JACK.x, JACK.y)
        turns = (aim - aim_now) / AIM_STEP
        self.assertAlmostEqual(turns, round(turns), places=9)
        self.assertLessEqual(abs(aim - math.atan2(JACK.y - CIRCLE_Y, JACK.x - CIRCLE_X)), AIM_STEP / 2 + 1e-12)

    def test_a_spot_past_the_aims_limit_or_out_of_reach_gets_the_nearest_throw_there_is(self) -> None:
        self.assertEqual(throw_toward(STRAIGHT, CIRCLE_X - 300.0, CIRCLE_Y + 40.0)[0], STRAIGHT - AIM_LIMIT)
        self.assertEqual(throw_toward(STRAIGHT, CIRCLE_X, CIRCLE_Y - 2000.0)[1], CHARGE_TICKS)
        self.assertEqual(throw_toward(STRAIGHT, CIRCLE_X, CIRCLE_Y - 1.0)[1], 1)  # never a throw with no charge


    def test_the_aim_and_charge_come_from_the_inverse_it_is_given(self) -> None:
        def fixed(x: float, y: float) -> tuple[float, float]:
            return STRAIGHT + 10 * AIM_STEP, 0.5

        self.assertEqual(throw_toward(STRAIGHT, JACK.x, JACK.y, fixed), (STRAIGHT + 10 * AIM_STEP, CHARGE_TICKS // 2))
        self.assertEqual(set(throws(BEHIND, fixed)), {(STRAIGHT + 10 * AIM_STEP, CHARGE_TICKS // 2)})


class ThrowsTest(unittest.TestCase):
    def test_with_no_ball_of_the_other_seat_there_are_only_the_draws(self) -> None:
        self.assertEqual(len(throws(START)), len(DRAW_ALONG) * len(DRAW_ACROSS))

    def test_with_a_ball_of_the_other_seat_there_is_also_a_shot_at_it(self) -> None:
        options = throws(BEHIND)
        self.assertEqual(len(options), len(DRAW_ALONG) * len(DRAW_ACROSS) + 1)
        aim, _ = options[-1]
        toward = math.atan2(NEAR_THEIRS.y - CIRCLE_Y, NEAR_THEIRS.x - CIRCLE_X)
        self.assertLessEqual(abs(aim - toward), AIM_STEP)

    def test_each_throw_stops_at_its_target_point(self) -> None:
        for table in (START, BEHIND):
            with self.subTest(balls=len(table.balls)):
                aimed = tuple(throw_toward(table.aim, x, y) for x, y in target_points(table))
                self.assertEqual(throws(table), aimed)

    def test_every_throw_is_one_the_controls_can_give(self) -> None:
        for aim, ticks in throws(BEHIND):
            with self.subTest(aim=aim, ticks=ticks):
                self.assertLessEqual(abs(aim - STRAIGHT), AIM_LIMIT)
                self.assertTrue(1 <= ticks <= CHARGE_TICKS)


class LastWordTest(unittest.TestCase):
    def test_a_round_that_starts_with_three_balls_each_goes_to_the_seat_that_throws_second(self) -> None:
        self.assertEqual((last_word(START, 0), last_word(START, 1)), (-1, 1))

    def test_the_seat_with_the_last_ball_keeps_the_point(self) -> None:
        self.assertEqual(last_word(BEHIND, 1), 1)  # 0 retakes it, 1 retakes it, 0, then 1 with the last ball

    def test_a_holder_left_alone_scores_a_point_more_for_each_ball_it_throws(self) -> None:
        alone = Table(JACK, (NEAR_THEIRS, FAR_MINE), 1, STRAIGHT, (0, 2), 1)
        self.assertEqual(last_word(alone, 1), 1 + 2)

    def test_with_no_ball_left_it_is_the_rounds_own_result(self) -> None:
        second = BallState(1, JACK.x - 20.0, JACK.y)
        over = Table(JACK, (NEAR_THEIRS, second, FAR_MINE), None, STRAIGHT, (0, 0), 0)
        self.assertEqual(last_word(over, 1), score_round(JACK, over.balls)[1])
        self.assertEqual(last_word(over, 0), -2)


class EvaluateTest(unittest.TestCase):
    def test_it_is_the_last_word_for_one_seat_and_minus_that_for_the_other(self) -> None:
        self.assertAlmostEqual(evaluate(BEHIND, 1), last_word(BEHIND, 1), delta=0.5)
        self.assertAlmostEqual(evaluate(BEHIND, 0), -evaluate(BEHIND, 1))

    def test_a_ball_nearer_is_better_by_less_than_half_a_point(self) -> None:
        nearer = BallState(0, JACK.x - 40.0, JACK.y + 30.0)
        near = replace(BEHIND, balls=(nearer, NEAR_THEIRS))
        self.assertGreater(evaluate(near, 0), evaluate(BEHIND, 0))
        self.assertLess(evaluate(near, 0) - evaluate(BEHIND, 0), 0.5)

    def test_a_jack_off_the_field_is_worth_the_round_started_again_by_the_same_seat(self) -> None:
        void = Table(replace(JACK, in_play=False), (NEAR_THEIRS, FAR_MINE), None, STRAIGHT, (2, 2), 0)
        self.assertEqual((evaluate(void, 0), evaluate(void, 1)), (-1.0, 1.0))
        self.assertTrue(voids(void))
        self.assertFalse(voids(BEHIND))


class SetTableTest(unittest.TestCase):
    def test_a_table_put_on_the_field_reads_back_the_same(self) -> None:
        simulation = PetanqueSimulation()
        simulation.set_table(BEHIND)
        self.assertEqual(simulation.table(), BEHIND)

    def test_a_table_with_the_round_over_too_many_balls_or_no_such_seat_is_refused(self) -> None:
        simulation = PetanqueSimulation()
        refused = (replace(START, thrower=None), replace(START, balls_left=(BALLS_PER_SEAT + 1, 0)),
                   replace(START, starter=2))
        for table in refused:
            with self.subTest(table=table), self.assertRaises(ValueError):
                simulation.set_table(table)

    def test_once_the_round_is_over_there_is_no_throw_to_play(self) -> None:
        simulation = PetanqueSimulation()
        simulation.set_table(replace(BEHIND, balls_left=(1, 0)))  # the last ball
        simulation.start_throw(STRAIGHT, 0.5)
        while simulation.roll():
            pass
        self.assertIsNone(simulation.table().thrower)
        with self.assertRaises(ValueError):
            simulation.start_throw(STRAIGHT, 0.5)


class LookAheadTest(unittest.TestCase):
    def test_a_throw_looked_ahead_ends_as_the_same_throw_played_tick_by_tick(self) -> None:
        turns, ticks = 3, 30
        after = _after(LookAhead(), START, (STRAIGHT + turns * AIM_STEP, ticks))
        simulation = PetanqueSimulation(jack_spots=((JACK.x, JACK.y),))
        idle = PlayerIntent()
        tick = 0
        for intent in [PlayerIntent(turn=1.0)] * turns + [PlayerIntent(charging=True)] * ticks:
            tick += 1
            simulation.update(tick, (intent, idle), TICK_SECONDS)
        tick += 1
        state = simulation.update(tick, (PlayerIntent(released=True), idle), TICK_SECONDS)
        while state.phase is Phase.MOVING:
            tick += 1
            state = simulation.update(tick, (idle, idle), TICK_SECONDS)
        self.assertEqual((state.jack, state.balls, state.thrower), (after.jack, after.balls, after.thrower))

    def test_a_ball_that_rolls_into_the_jack_moves_it(self) -> None:
        self.assertNotEqual(_after(LookAhead(), START, throw_toward(STRAIGHT, JACK.x, JACK.y)).jack, JACK)

    def test_it_yields_every_roll_ticks_it_plays_and_counts_the_throws(self) -> None:
        look = LookAhead()
        steps = 0
        for throw in throws(START):
            steps += _finish(look.throw(START, throw))[1]
        self.assertEqual(steps, look.ticks // ROLL_TICKS)
        self.assertEqual(look.throws, len(throws(START)))


class MinimaxTest(unittest.TestCase):
    def test_looking_one_throw_ahead_it_simulates_each_throw_once(self) -> None:
        look = LookAhead()
        _finish(best_throw(look, BEHIND, MEDIUM_DEPTH))
        self.assertEqual(look.throws, len(throws(BEHIND)))

    def test_one_throw_ahead_it_takes_the_point_back(self) -> None:
        look = LookAhead()
        throw, _ = _finish(best_throw(look, BEHIND, MEDIUM_DEPTH))
        after = _after(look, BEHIND, throw)
        self.assertEqual(score_round(after.jack, after.balls)[0], 0)  # the point was the other seat's

    def test_two_throws_ahead_is_the_best_for_it_of_the_worst_the_other_seat_can_answer(self) -> None:
        """MINIMAX (P10 p.11) worked out by hand with the same look ahead: the max over its throws
        of the min over the answers, or of the max when the rules give it the next throw too, with
        the throws that void the round left out."""
        look = LookAhead()
        values = []
        for throw in throws(BEHIND):
            after = _after(look, BEHIND, throw)
            if voids(after):
                continue
            if after.thrower is None:
                values.append(evaluate(after, 0))
                continue
            answers = [_after(look, after, answer) for answer in throws(after)]
            kept = [evaluate(answer, 0) for answer in answers if not voids(answer)]
            if not kept:
                values.append(evaluate(answers[-1], 0))
            else:
                values.append(max(kept) if after.thrower == 0 else min(kept))
        value, _ = _finish(minimax(LookAhead(), BEHIND, 0, HARD_DEPTH))
        self.assertEqual(value, max(values))

    def test_a_leaf_is_worth_its_evaluation(self) -> None:
        self.assertEqual(_finish(minimax(LookAhead(), BEHIND, 0, 0)), (evaluate(BEHIND, 0), 0))

    def test_it_never_chooses_a_throw_that_voids_the_round_when_another_does_not(self) -> None:
        """Seat 1 does not start the round, so a void is worth +1 to it, and no throw of its beats
        the ball touching the jack: without the rule, it would knock the jack off the field."""
        look = LookAhead()
        results = [_after(look, EDGE_TABLE, throw) for throw in throws(EDGE_TABLE)]
        kept = [evaluate(after, 1) for after in results if not voids(after)]
        best_void = max(evaluate(after, 1) for after in results if voids(after))
        self.assertTrue(kept)
        self.assertGreater(best_void, max(kept))  # the void would be its best throw
        throw, _ = _finish(best_throw(look, EDGE_TABLE, MEDIUM_DEPTH))
        self.assertFalse(voids(_after(look, EDGE_TABLE, throw)))

    def test_the_same_table_gives_the_same_throw(self) -> None:
        first, _ = _finish(best_throw(LookAhead(), BEHIND, HARD_DEPTH))
        second, _ = _finish(best_throw(LookAhead(), BEHIND, HARD_DEPTH))
        self.assertEqual(first, second)

    def test_a_table_with_the_round_over_has_no_throw_to_choose(self) -> None:
        with self.assertRaises(ValueError):
            _finish(best_throw(LookAhead(), replace(START, thrower=None), MEDIUM_DEPTH))


class MinimaxPlannerTest(unittest.TestCase):
    def test_a_search_that_looks_no_throw_ahead_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            MinimaxPlanner(0)

    def test_it_lets_go_half_a_tick_under_the_charge_it_planned(self) -> None:
        simulation = PetanqueSimulation(jack_spots=((JACK.x, JACK.y),))
        plan, _ = _finish(MinimaxPlanner(MEDIUM_DEPTH).plan(simulation.initial_state()))
        throw, _ = _finish(best_throw(LookAhead(), START, MEDIUM_DEPTH))
        self.assertEqual(plan, (throw[0], (throw[1] - RELEASE_EARLY) / CHARGE_TICKS))

    def test_it_works_out_who_started_the_round_on_its_first_throw_of_it(self) -> None:
        start = PetanqueSimulation(jack_spots=((JACK.x, JACK.y),)).initial_state()
        for state, starter in (
            (start, 0),  # nobody has thrown: it starts
            (replace(start, balls_left=(BALLS_PER_SEAT, 2), balls=(NEAR_THEIRS,)), 1),  # the other seat has
        ):
            with self.subTest(starter=starter):
                planner = MinimaxPlanner(MEDIUM_DEPTH)
                _finish(planner.plan(state))
                self.assertEqual(planner.starter, starter)
                _finish(planner.plan(replace(state, balls_left=(2, 2))))  # a later throw keeps it
                self.assertEqual(planner.starter, starter)

    def test_its_cost_is_the_throws_it_looked_ahead(self) -> None:
        planner = MinimaxPlanner(MEDIUM_DEPTH)
        _finish(planner.plan(PetanqueSimulation(jack_spots=((JACK.x, JACK.y),)).initial_state()))
        self.assertEqual(planner.cost, len(throws(START)))

    def test_the_ai_plays_the_throw_it_looked_ahead(self) -> None:
        look = LookAhead()
        throw, _ = _finish(best_throw(look, START, MEDIUM_DEPTH))
        (looked,) = _after(look, START, throw).balls
        ai = PetanqueAI(0, MinimaxPlanner(MEDIUM_DEPTH))
        loop = GameLoop(PetanqueSimulation(jack_spots=((JACK.x, JACK.y),)), (ai, Idle()), FixedStep())
        for _ in range(SETTLE_SECONDS * TICK_RATE):
            loop.advance(TICK_NS)
            if loop.current.thrower == 1:
                break
        (ball,) = loop.current.balls
        self.assertAlmostEqual(ball.x, looked.x, places=3)
        self.assertAlmostEqual(ball.y, looked.y, places=3)

    def test_the_medium_level_beats_the_simple_npc(self) -> None:
        loop = GameLoop(
            PetanqueSimulation(), (PetanqueAI(0), PetanqueAI(1, MinimaxPlanner(MEDIUM_DEPTH))), FixedStep()
        )
        while loop.current.outcome is Outcome.PLAYING:
            loop.advance(TICK_NS)
        self.assertEqual(loop.current.outcome, Outcome.SEAT_1_WON)


if __name__ == "__main__":
    unittest.main()
