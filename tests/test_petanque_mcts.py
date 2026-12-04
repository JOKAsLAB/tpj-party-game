import math
import random
import unittest
from collections.abc import Generator
from dataclasses import replace

from party.core.loop import TICK_NS, FixedStep, GameLoop
from party.core.state import Outcome
from party.minigames.petanque.ai import PetanqueAI
from party.minigames.petanque.mcts import (
    DRAW,
    EXPLORATION,
    LOSS,
    NO_CHOICE,
    ROLLOUT_SPREAD,
    WIN,
    MctsPlanner,
    MctsTargets,
    Node,
    grow,
    mcts,
    random_throw,
    reward,
)
from party.minigames.petanque.search import (
    CHARGE_TICKS,
    LookAhead,
    formula_inverse,
    release_plan,
    target_points,
    throws,
    voids,
)
from party.minigames.petanque.simulation import (
    AIM_LIMIT,
    CIRCLE_X,
    CIRCLE_Y,
    STRAIGHT,
    PetanqueSimulation,
    Table,
    score_round,
)
from party.minigames.petanque.state import BALLS_PER_SEAT, BallState, JackState

JACK: JackState = JackState(CIRCLE_X + 120.0, CIRCLE_Y - 310.0)  # ahead and to the right: a stone-free spot
START: Table = Table(JACK, (), 0, STRAIGHT, (BALLS_PER_SEAT, BALLS_PER_SEAT), 0)
NEAR_THEIRS: BallState = BallState(1, JACK.x + 15.0, JACK.y + 15.0)  # the other seat's ball, holding the point
FAR_MINE: BallState = BallState(0, JACK.x - 90.0, JACK.y + 60.0)
# Seat 0's last ball, and the other seat has none: the round ends with this throw, and only the
# throws that take the point win it.
LAST_BALL: Table = Table(JACK, (FAR_MINE, NEAR_THEIRS), 0, STRAIGHT, (1, 0), 1)
SEED: int = 7


def _finish[T](thinking: Generator[None, None, T]) -> T:
    while True:
        try:
            next(thinking)
        except StopIteration as done:
            return done.value


class RewardTest(unittest.TestCase):
    def test_a_round_won_lost_or_with_no_points(self) -> None:
        over = Table(JACK, (NEAR_THEIRS, FAR_MINE), None, STRAIGHT, (0, 0), 0)
        self.assertEqual((reward(over, 1), reward(over, 0)), (WIN, LOSS))
        void = replace(over, jack=replace(JACK, in_play=False))
        self.assertEqual((reward(void, 0), reward(void, 1)), (DRAW, DRAW))
        tie = replace(over, balls=(NEAR_THEIRS, BallState(0, JACK.x - 15.0, JACK.y + 15.0)))
        self.assertEqual(reward(tie, 0), DRAW)


class RandomThrowTest(unittest.TestCase):
    def test_it_is_a_throw_the_controls_can_give_aimed_near_the_jack(self) -> None:
        chance = random.Random(SEED)
        toward_jack = math.atan2(JACK.y - CIRCLE_Y, JACK.x - CIRCLE_X)
        spread = math.atan2(ROLLOUT_SPREAD, math.hypot(JACK.x - CIRCLE_X, JACK.y - CIRCLE_Y))
        for _ in range(200):
            aim, ticks = random_throw(START, chance)
            self.assertLessEqual(abs(aim - STRAIGHT), AIM_LIMIT)
            self.assertTrue(1 <= ticks <= CHARGE_TICKS)
            self.assertLessEqual(abs(aim - toward_jack), spread + 0.02)

    def test_the_same_seed_gives_the_same_throws_and_they_differ(self) -> None:
        first = [random_throw(START, random.Random(SEED)) for _ in range(3)]
        again = [random_throw(START, random.Random(SEED)) for _ in range(3)]
        self.assertEqual(first, again)
        chance = random.Random(SEED)
        self.assertGreater(len({random_throw(START, chance) for _ in range(20)}), 1)


class NodeTest(unittest.TestCase):
    def test_the_root_waits_to_try_every_operator_and_a_round_over_has_none(self) -> None:
        root = _finish(grow(LookAhead(), START, 0, random.Random(SEED)))
        self.assertEqual(root.untried, list(throws(START)))
        self.assertEqual(Node(START, ()).untried, [])

    def test_ucb1_is_the_mean_for_whoever_throws_plus_the_exploration(self) -> None:
        node = Node(START, ())
        node.visits, node.total = 4, 3.0
        bonus = EXPLORATION * math.sqrt(math.log(10) / 4)
        self.assertAlmostEqual(node.ucb(10, True), 0.75 + bonus)
        self.assertAlmostEqual(node.ucb(10, False), 0.25 + bonus)

    def test_a_child_tried_less_gets_a_larger_bonus(self) -> None:
        seldom, often = Node(START, ()), Node(START, ())
        seldom.visits, seldom.total = 1, 0.5
        often.visits, often.total = 9, 4.5
        self.assertGreater(seldom.ucb(10, True), often.ucb(10, True))


class GrowTest(unittest.TestCase):
    def test_each_iteration_first_tries_a_throw_not_yet_tried_in_the_operators_order(self) -> None:
        look = LookAhead()
        kept = [throw for throw in throws(START) if not voids(_finish(look.throw(START, throw)))]
        self.assertLess(len(kept), len(throws(START)))  # one throw here knocks the jack off: it is left out
        root = _finish(grow(LookAhead(), START, len(throws(START)), random.Random(SEED)))
        self.assertEqual([throw for throw, _ in root.children], kept)
        self.assertEqual([child.visits for _, child in root.children], [1] * len(kept))

    def test_every_rollout_adds_its_reward_to_each_node_on_its_way(self) -> None:
        iterations = 25
        root = _finish(grow(LookAhead(), START, iterations, random.Random(SEED)))
        self.assertTrue(0 < root.visits <= iterations)  # an iteration that tried a void adds nothing
        self.assertEqual(sum(child.visits for _, child in root.children), root.visits)
        self.assertAlmostEqual(sum(child.total for _, child in root.children), root.total)
        self.assertTrue(0.0 <= root.total <= iterations)

    def test_each_rollout_plays_the_round_to_its_end(self) -> None:
        look = LookAhead()
        _finish(grow(look, START, 1, random.Random(SEED)))
        self.assertEqual(look.throws, 2 * BALLS_PER_SEAT)  # the expansion's throw and five at random

    def test_a_table_with_the_round_over_has_no_throw_to_choose(self) -> None:
        with self.assertRaises(ValueError):
            _finish(grow(LookAhead(), replace(START, thrower=None), 1, random.Random(SEED)))


class MctsTest(unittest.TestCase):
    def test_with_its_last_ball_it_takes_the_point(self) -> None:
        look = LookAhead()
        throw = _finish(mcts(look, LAST_BALL, 30, random.Random(SEED)))
        after = _finish(look.throw(LAST_BALL, throw))
        self.assertEqual(score_round(after.jack, after.balls)[0], 0)

    def test_the_same_seed_picks_the_same_throw(self) -> None:
        first = _finish(mcts(LookAhead(), START, 20, random.Random(SEED)))
        second = _finish(mcts(LookAhead(), START, 20, random.Random(SEED)))
        self.assertEqual(first, second)


class MctsTargetsTest(unittest.TestCase):
    def test_a_search_shows_where_each_root_throw_aims_its_visits_and_the_one_it_played(self) -> None:
        shown = MctsTargets()
        throw = _finish(mcts(LookAhead(), START, 20, random.Random(SEED), shown))
        root = _finish(grow(LookAhead(), START, 20, random.Random(SEED)))  # the same search, with the same seed
        aimed = dict(zip(throws(START), target_points(START)))
        self.assertEqual(shown.points, [aimed[tried] for tried, _ in root.children])
        self.assertEqual(shown.visits, [child.visits for _, child in root.children])
        self.assertEqual(root.children[shown.chosen][0], throw)
        self.assertEqual(shown.visits[shown.chosen], max(shown.visits))

    def test_it_is_empty_while_the_search_thinks(self) -> None:
        shown = MctsTargets()
        _finish(mcts(LookAhead(), START, 5, random.Random(SEED), shown))
        thinking = mcts(LookAhead(), START, 5, random.Random(SEED), shown)
        next(thinking)  # the first step of the next search
        self.assertEqual((shown.points, shown.visits, shown.chosen), ([], [], NO_CHOICE))

    def test_of_two_children_with_the_same_throw_the_one_played_is_the_node_picked(self) -> None:
        throw = throws(START)[0]
        first, second = Node(START, ()), Node(START, ())
        first.visits, second.visits = 5, 3
        root = Node(START, ())
        root.children = [(throw, first), (throw, second)]
        shown = MctsTargets()
        shown.show(root, first, formula_inverse)  # matching by throw would mark the second too, the last to match
        self.assertEqual(shown.chosen, 0)
        self.assertEqual(shown.visits, [5, 3])
        self.assertEqual(shown.points, [target_points(START)[0]] * 2)

    def test_the_planner_writes_its_search_into_the_targets_it_is_given(self) -> None:
        state = PetanqueSimulation(jack_spots=((JACK.x, JACK.y),)).initial_state()
        shown = MctsTargets()
        _finish(MctsPlanner(12, seed=SEED, targets=shown).plan(state))
        expected = MctsTargets()
        _finish(mcts(LookAhead(), START, 12, random.Random(SEED), expected))
        self.assertEqual((shown.points, shown.visits, shown.chosen), (expected.points, expected.visits, expected.chosen))
        self.assertNotEqual(shown.chosen, NO_CHOICE)


class MctsPlannerTest(unittest.TestCase):
    def test_a_search_with_no_iteration_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            MctsPlanner(0)

    def test_its_plan_is_the_throw_mcts_picks_with_its_seed(self) -> None:
        state = PetanqueSimulation(jack_spots=((JACK.x, JACK.y),)).initial_state()
        planner = MctsPlanner(12, seed=SEED)
        plan = _finish(planner.plan(state))
        throw = _finish(mcts(LookAhead(), START, 12, random.Random(SEED)))
        self.assertEqual(plan, release_plan(throw))
        self.assertGreaterEqual(planner.cost, 12)

    def test_a_match_against_the_simple_npc_ends_and_plays_the_same_way_every_time(self) -> None:
        def play() -> tuple[tuple[int, int], Outcome, int]:
            loop = GameLoop(
                PetanqueSimulation(), (PetanqueAI(0), PetanqueAI(1, MctsPlanner(10))), FixedStep()
            )
            while loop.current.outcome is Outcome.PLAYING:
                loop.advance(TICK_NS)
            return loop.current.score, loop.current.outcome, loop.current.tick

        first = play()
        self.assertIn(first[1], (Outcome.SEAT_0_WON, Outcome.SEAT_1_WON))
        self.assertEqual(play(), first)


if __name__ == "__main__":
    unittest.main()
