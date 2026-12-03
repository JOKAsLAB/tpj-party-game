import math
import unittest

from party.core.commands import PlayerIntent
from party.core.loop import TICK_RATE
from party.core.state import Outcome
from party.minigames.petanque.simulation import (
    AIM_LIMIT,
    BALL_MASS,
    BALL_RADIUS,
    CHARGE_SECONDS,
    CIRCLE_X,
    CIRCLE_Y,
    FIRST_STARTER,
    FLIGHT_SECONDS,
    GROUND_FRICTION,
    HIT_SPEED,
    JACK_MASS,
    JACK_RADIUS,
    JACK_SPOTS,
    LANDING_KEEP,
    MAX_RANGE,
    MIN_RANGE,
    POINTS_TO_WIN,
    RESTITUTION,
    ROUND_PAUSE_TICKS,
    STRAIGHT,
    PetanqueSimulation,
    Table,
    landing_point,
    next_thrower,
    score_round,
    stop_distance,
    throw_range,
)
from party.minigames.petanque.state import BALLS_PER_SEAT, BallState, JackState, PetanqueEvent, PetanqueState, Phase
from party.minigames.petanque.stones import Stone
from party.physics.body import Polygon

DT: float = 1 / TICK_RATE
CHARGE_TICKS: int = round(CHARGE_SECONDS * TICK_RATE)  # holding the charge this long is a full charge
HALF_TICKS: int = CHARGE_TICKS // 2  # a charge of 0.5
SHORT_OF_HALF_TICKS: int = HALF_TICKS - 2  # lands a little short of a half charge's ball and rolls into it
SETTLE_TICKS: int = 10 * TICK_RATE  # far longer than any throw takes to stop; past it a test fails
TURN_TICKS: int = math.ceil(AIM_LIMIT / DT) + TICK_RATE  # turning this long reaches the aim's limit
# A roll falls short of `stop_distance` by about half a tick's travel at the speed it lands with.
ROLL_STEP: float = LANDING_KEEP * MAX_RANGE / FLIGHT_SECONDS * DT / 2 + 1e-9
HALF_ROLL_STEP: float = LANDING_KEEP * throw_range(0.5) / FLIGHT_SECONDS * DT / 2  # the same, for a half charge
AHEAD: tuple[tuple[float, float], ...] = ((CIRCLE_X, CIRCLE_Y - 280.0),)  # a jack straight ahead, 280 away
AWAY: tuple[tuple[float, float], ...] = ((100.0, 100.0),)  # a jack far from the straight line, out of the way
NEUTRAL: PlayerIntent = PlayerIntent()
JACK: JackState = JackState(0.0, 0.0)
HITS: PetanqueEvent = PetanqueEvent.BALL_HIT | PetanqueEvent.JACK_HIT | PetanqueEvent.STONE_HIT
# A stone straight ahead, as test_petanque_stones has it: a throw of STONE_CHARGE_TICKS lands 229
# ahead, just short of its near edge, 250 ahead, and rolls into it.
STONE_AHEAD: Stone = Stone(CIRCLE_X, CIRCLE_Y - 260.0, Polygon(((-30.0, 10.0), (0.0, -25.0), (30.0, 10.0))))
STONE_CHARGE_TICKS: int = 32


def _ahead(distance: float, seat: int = 0) -> BallState:
    """A ball of `seat` `distance` below the jack at (0, 0)."""
    return BallState(seat, 0.0, distance)


def _throw_at_a_resting_ball(ahead: float) -> tuple[PetanqueEvent, float]:
    """A half charge's throw straight ahead, at a ball of the other seat resting `ahead` from the
    circle: every event of the throw and how far the resting ball moved."""
    simulation = PetanqueSimulation(AWAY)
    resting = BallState(1, CIRCLE_X, CIRCLE_Y - ahead)
    simulation.set_table(Table(JackState(*AWAY[0]), (resting,), 0, STRAIGHT, (2, 2), FIRST_STARTER))
    released = [PlayerIntent(charging=True)] * HALF_TICKS + [PlayerIntent(released=True)]
    events = PetanqueEvent(0)
    balls: tuple[BallState, ...] = ()
    for tick, intent in enumerate(released + [NEUTRAL] * SETTLE_TICKS, start=1):
        state = simulation.update(tick, (intent, NEUTRAL), DT)
        events |= state.events
        balls = state.balls
    (after,) = (ball for ball in balls if ball.seat == 1)
    return events, resting.y - after.y


class Match:
    """A petanque and the tick it is at, so a test reads as what the players do."""

    def __init__(self, spots: tuple[tuple[float, float], ...] = AHEAD) -> None:
        self.simulation: PetanqueSimulation = PetanqueSimulation(spots)
        self.state: PetanqueState = self.simulation.initial_state()
        self.events: PetanqueEvent = PetanqueEvent(0)  # every event since the last `throw`
        self.tick: int = 0

    def step(self, first: PlayerIntent = NEUTRAL, second: PlayerIntent = NEUTRAL) -> PetanqueState:
        self.tick += 1
        self.state = self.simulation.update(self.tick, (first, second), DT)
        self.events |= self.state.events
        return self.state

    def play(self, seat: int, intent: PlayerIntent) -> PetanqueState:
        """`seat` plays `intent`, and the other seat nothing."""
        return self.step(intent, NEUTRAL) if seat == 0 else self.step(NEUTRAL, intent)

    def throw(self, charge_ticks: int, turn: float = 0.0, turn_ticks: int = 0) -> PetanqueState:
        """The thrower turns, then holds the charge `charge_ticks` ticks and lets go (0: a tap). Returns
        the last state before the release, which shows the aim and the charge the ball leaves with."""
        seat = self.state.thrower
        self.events = PetanqueEvent(0)
        for _ in range(turn_ticks):
            self.play(seat, PlayerIntent(turn=turn))
        for _ in range(charge_ticks):
            self.play(seat, PlayerIntent(charging=True))
        before = self.state
        self.play(seat, PlayerIntent(released=True))
        return before

    def settle(self) -> PetanqueState:
        """Ticks with nobody playing until everything has stopped."""
        for _ in range(SETTLE_TICKS):
            if self.state.phase is not Phase.MOVING:
                return self.state
            self.step()
        raise AssertionError(f"still moving after {SETTLE_TICKS} ticks")

    def play_round(self, charge_ticks: tuple[int, int]) -> PetanqueState:
        """Each seat throws straight ahead with its charge every time it is its turn, until the round ends."""
        for _ in range(2 * BALLS_PER_SEAT):
            if self.state.phase is not Phase.AIMING:
                break
            self.throw(charge_ticks[self.state.thrower])
            self.settle()
        return self.state

    def wait_round_over(self) -> PetanqueState:
        for _ in range(ROUND_PAUSE_TICKS):
            self.step()
        return self.state


class ScoreRoundTest(unittest.TestCase):
    def test_nobody_scores_with_no_ball_in_play(self) -> None:
        self.assertEqual(score_round(JACK, ()), (None, 0))

    def test_every_ball_of_the_only_seat_in_play_counts(self) -> None:
        self.assertEqual(score_round(JACK, (_ahead(50.0, 1), _ahead(90.0, 1))), (1, 2))

    def test_the_holder_scores_only_its_balls_nearer_than_the_other_seats_nearest(self) -> None:
        balls = (_ahead(10.0), _ahead(30.0), _ahead(50.0), _ahead(40.0, 1), _ahead(60.0, 1))
        self.assertEqual(score_round(JACK, balls), (0, 2))

    def test_the_distance_counts_in_every_direction(self) -> None:
        balls = (BallState(0, 30.0, 40.0), BallState(1, -49.0, 0.0))  # 50 against 49
        self.assertEqual(score_round(JACK, balls), (1, 1))

    def test_a_holders_ball_as_far_as_the_other_seats_nearest_does_not_count(self) -> None:
        self.assertEqual(score_round(JACK, (_ahead(10.0), _ahead(30.0), _ahead(30.0, 1))), (0, 1))

    def test_nearest_balls_at_the_same_distance_give_nothing(self) -> None:
        balls = (_ahead(20.0), _ahead(80.0), BallState(1, 20.0, 0.0))
        self.assertEqual(score_round(JACK, balls), (None, 0))

    def test_a_jack_off_the_field_gives_nothing(self) -> None:
        self.assertEqual(score_round(JackState(0.0, 0.0, in_play=False), (_ahead(10.0),)), (None, 0))


class NextThrowerTest(unittest.TestCase):
    def test_the_seat_without_the_point_throws(self) -> None:
        self.assertEqual(next_thrower(0, 0, (2, 2)), 1)
        self.assertEqual(next_thrower(1, 0, (2, 2)), 0)

    def test_it_keeps_throwing_while_it_does_not_take_the_point(self) -> None:
        self.assertEqual(next_thrower(0, 1, (2, 1)), 1)

    def test_with_nobody_holding_the_point_the_last_thrower_throws_again(self) -> None:
        self.assertEqual(next_thrower(None, 1, (2, 2)), 1)
        self.assertEqual(next_thrower(None, 0, (2, 2)), 0)

    def test_a_seat_with_no_ball_left_passes_to_the_other(self) -> None:
        self.assertEqual(next_thrower(0, 0, (2, 0)), 0)
        self.assertEqual(next_thrower(None, 1, (1, 0)), 0)

    def test_with_no_ball_left_the_round_is_over(self) -> None:
        self.assertIsNone(next_thrower(0, 1, (0, 0)))


class StartTest(unittest.TestCase):
    def test_the_first_round_waits_for_the_starter_with_the_jack_at_the_first_spot(self) -> None:
        state = PetanqueSimulation().initial_state()
        self.assertIs(state.phase, Phase.AIMING)
        self.assertEqual(state.thrower, FIRST_STARTER)
        self.assertEqual(state.balls_left, (BALLS_PER_SEAT, BALLS_PER_SEAT))
        self.assertEqual(state.jack, JackState(*JACK_SPOTS[0]))
        self.assertEqual((state.balls, state.aim, state.charge), ((), STRAIGHT, 0.0))

    def test_refuses_no_spot_and_a_spot_off_the_field(self) -> None:
        for spots in ((), ((-1.0, 100.0),)):
            with self.subTest(spots=spots), self.assertRaises(ValueError):
                PetanqueSimulation(spots)


class ThrowTest(unittest.TestCase):
    def test_the_aim_turns_and_stops_at_its_limit(self) -> None:
        match = Match()
        match.step(PlayerIntent(turn=1.0))
        self.assertAlmostEqual(match.state.aim, STRAIGHT + DT)
        for _ in range(TURN_TICKS):
            match.step(PlayerIntent(turn=-1.0))
        self.assertAlmostEqual(match.state.aim, STRAIGHT - AIM_LIMIT)

    def test_the_charge_grows_while_held_up_to_a_full_charge(self) -> None:
        match = Match()
        for _ in range(HALF_TICKS):
            match.step(PlayerIntent(charging=True))
        self.assertAlmostEqual(match.state.charge, 0.5)
        for _ in range(CHARGE_TICKS):
            match.step(PlayerIntent(charging=True))
        self.assertEqual(match.state.charge, 1.0)

    def test_a_charge_let_go_of_without_a_throw_is_lost(self) -> None:
        match = Match(AWAY)
        for _ in range(HALF_TICKS):
            match.step(PlayerIntent(charging=True))
        self.assertEqual(match.step().charge, 0.0)  # a pause or a lost focus sends the neutral intent
        match.throw(0)
        while PetanqueEvent.LAND not in match.step().events:
            pass
        self.assertAlmostEqual(CIRCLE_Y - match.state.balls[0].y, throw_range(0.0))  # the tap that follows

    def test_the_waiting_seat_plays_nothing(self) -> None:
        match = Match()
        for _ in range(HALF_TICKS):
            match.step(NEUTRAL, PlayerIntent(turn=1.0, charging=True))
        match.step(NEUTRAL, PlayerIntent(released=True))
        self.assertEqual((match.state.phase, match.state.aim, match.state.charge), (Phase.AIMING, STRAIGHT, 0.0))
        self.assertEqual(match.state.balls, ())

    def test_a_release_throws_a_ball_from_the_circle_and_nobody_plays_until_it_stops(self) -> None:
        match = Match()
        match.throw(HALF_TICKS)
        self.assertIn(PetanqueEvent.THROW, match.state.events)
        self.assertIs(match.state.phase, Phase.MOVING)
        self.assertEqual(match.state.balls_left, (BALLS_PER_SEAT - 1, BALLS_PER_SEAT))
        ball = match.state.balls[0]
        self.assertEqual(ball.seat, 0)
        self.assertGreater(ball.z, 0.0)
        match.step(PlayerIntent(released=True), PlayerIntent(released=True))
        self.assertEqual(len(match.state.balls), 1)

    def test_a_ball_lands_where_the_aim_and_the_charge_said(self) -> None:
        match = Match(AWAY)
        before = match.throw(HALF_TICKS, turn=1.0, turn_ticks=TICK_RATE // 2)
        while PetanqueEvent.LAND not in match.step().events:
            pass
        ball = match.state.balls[0]
        expected = landing_point(before.aim, before.charge)
        self.assertAlmostEqual(ball.x, expected[0], places=6)
        self.assertAlmostEqual(ball.y, expected[1], places=6)
        self.assertEqual(ball.z, 0.0)

    def test_a_ball_rolls_on_from_where_it_lands_and_stops_where_stop_distance_says(self) -> None:
        for ticks in (0, HALF_TICKS, CHARGE_TICKS):
            with self.subTest(charge_ticks=ticks):
                match = Match(AWAY)
                charge = match.throw(ticks).charge
                ball = match.settle().balls[0]
                travelled = CIRCLE_Y - ball.y
                self.assertGreater(travelled, throw_range(charge))
                self.assertAlmostEqual(travelled, stop_distance(charge), delta=ROLL_STEP)
                self.assertEqual(ball.x, CIRCLE_X)

    def test_a_ball_that_lands_off_the_field_is_out_and_its_thrower_throws_again(self) -> None:
        match = Match()
        match.throw(CHARGE_TICKS, turn=-1.0, turn_ticks=TURN_TICKS)
        state = match.settle()
        self.assertIn(PetanqueEvent.OUT, match.events)
        self.assertEqual(state.balls, ())
        self.assertEqual(state.balls_left, (BALLS_PER_SEAT - 1, BALLS_PER_SEAT))
        self.assertEqual((state.phase, state.thrower), (Phase.AIMING, 0))

    def test_a_ball_that_rolls_into_another_pushes_it_on_and_slows_down(self) -> None:
        match = Match(AWAY)
        match.throw(HALF_TICKS)
        struck_before = CIRCLE_Y - match.settle().balls[0].y
        match.throw(SHORT_OF_HALF_TICKS)
        struck, striker = match.settle().balls
        self.assertGreater(CIRCLE_Y - struck.y, struck_before + 1.0)
        self.assertLess(CIRCLE_Y - striker.y, CIRCLE_Y - struck.y)
        self.assertLess(CIRCLE_Y - striker.y, stop_distance(match.state.charge) + struck_before)

    def test_a_ball_that_lands_on_the_jack_hits_it_at_the_speed_of_its_flight(self) -> None:
        reach = throw_range(0.5)
        overlap = (BALL_RADIUS + JACK_RADIUS) / 2  # the ball comes down half over the jack, head on
        spot = (CIRCLE_X, CIRCLE_Y - reach - overlap)
        match = Match((spot,))
        match.throw(HALF_TICKS)
        travelled = spot[1] - match.settle().jack.y
        # A head-on impulse gives the jack (1 + e)·m_ball/(m_ball + m_jack) of the ball's speed (P6 p.2),
        # and the ground stops it after v²/2f. The hit comes before LANDING_KEEP: it is the shot (ADR 0045).
        jack_speed = (1 + RESTITUTION) * BALL_MASS / (BALL_MASS + JACK_MASS) * reach / FLIGHT_SECONDS
        expected = jack_speed * jack_speed / (2 * GROUND_FRICTION)
        self.assertAlmostEqual(travelled, expected, delta=jack_speed * DT)  # the physics moves in ticks

    def test_the_turn_waits_for_the_jack_to_stop_too(self) -> None:
        match = Match()
        match.throw(HALF_TICKS)  # lands short of the jack and rolls into it
        previous = match.state
        while match.step().phase is Phase.MOVING:
            previous = match.state
        self.assertNotEqual(match.state.jack, JackState(*AHEAD[0]))  # the ball pushed it
        self.assertEqual(match.state.jack, previous.jack)  # and it had stopped when the turn passed


class TurnTest(unittest.TestCase):
    def test_the_seat_without_the_point_throws_even_twice_in_a_row(self) -> None:
        match = Match()
        match.throw(0)
        self.assertEqual(match.settle().thrower, 1)  # seat 0 holds the point with the only ball
        match.throw(HALF_TICKS)
        self.assertEqual(match.settle().thrower, 0)  # seat 1 took it
        match.throw(0)
        self.assertEqual(match.settle().thrower, 0)  # seat 0 is still without it

    def test_the_round_ends_after_the_last_ball_with_the_holders_points(self) -> None:
        match = Match()
        state = match.play_round((HALF_TICKS, 0))
        self.assertIs(state.phase, Phase.ROUND_OVER)
        self.assertEqual(state.balls_left, (0, 0))
        holder, points = score_round(state.jack, state.balls)
        self.assertEqual(holder, 0)
        self.assertGreater(points, 0)
        self.assertEqual(state.score, (points, 0))
        self.assertEqual(len(state.balls), 2 * BALLS_PER_SEAT)  # they stay for the pause, to show the points

    def test_after_the_pause_the_holder_starts_the_next_round_at_the_next_spot(self) -> None:
        spots = (AHEAD[0], (CIRCLE_X + 50.0, CIRCLE_Y - 300.0))
        match = Match(spots)
        match.play_round((0, HALF_TICKS))
        self.assertEqual(match.state.score[0], 0)
        state = match.wait_round_over()
        self.assertIs(state.phase, Phase.AIMING)
        self.assertEqual(state.thrower, 1)
        self.assertEqual(state.jack, JackState(*spots[1]))
        self.assertEqual((state.balls, state.balls_left), ((), (BALLS_PER_SEAT, BALLS_PER_SEAT)))
        self.assertEqual(state.aim, STRAIGHT)

    def test_the_next_round_starts_with_the_aim_straight_ahead_again(self) -> None:
        match = Match()
        match.throw(0)
        match.settle()
        match.throw(HALF_TICKS, turn=1.0, turn_ticks=TICK_RATE // 10)  # seat 1 turns a little and takes the point
        match.settle()
        match.play_round((0, HALF_TICKS))
        state = match.wait_round_over()
        self.assertEqual(state.thrower, 1)
        self.assertEqual(state.aim, STRAIGHT)

    def test_a_jack_knocked_off_the_field_makes_the_round_void(self) -> None:
        angle = STRAIGHT - AIM_LIMIT
        reach = (CIRCLE_X - 1.0) / -math.cos(angle)  # the jack 1 unit inside the left edge, along the aim's limit
        jack = (CIRCLE_X + reach * math.cos(angle), CIRCLE_Y + reach * math.sin(angle))
        landing = reach - BALL_RADIUS - JACK_RADIUS - 10.0  # lands just short of the jack, and rolls into it
        charge_ticks = round((landing - MIN_RANGE) / (MAX_RANGE - MIN_RANGE) * CHARGE_TICKS)
        match = Match((jack,))
        match.throw(charge_ticks, turn=-1.0, turn_ticks=TURN_TICKS)
        state = match.settle()
        self.assertIn(PetanqueEvent.OUT, match.events)
        self.assertFalse(state.jack.in_play)
        self.assertEqual(len(state.balls), 1)
        self.assertEqual((state.phase, state.score), (Phase.ROUND_OVER, (0, 0)))
        self.assertEqual(match.wait_round_over().thrower, FIRST_STARTER)

    def test_the_first_seat_to_the_points_to_win_wins_the_match(self) -> None:
        match = Match()
        for _ in range(POINTS_TO_WIN):  # every round gives seat 0 at least a point
            match.play_round((HALF_TICKS, 0))
            match.wait_round_over()
            if match.state.outcome is not Outcome.PLAYING:
                break
        self.assertIs(match.state.outcome, Outcome.SEAT_0_WON)
        self.assertEqual(match.state.score, (POINTS_TO_WIN, 0))


class HitTest(unittest.TestCase):
    def test_a_ball_that_rolls_into_another_is_a_ball_hit(self) -> None:
        match = Match(AWAY)
        match.throw(HALF_TICKS)
        match.settle()
        self.assertEqual(match.events & HITS, PetanqueEvent(0))  # nothing in its way
        match.throw(SHORT_OF_HALF_TICKS)
        match.settle()
        self.assertEqual(match.events & HITS, PetanqueEvent.BALL_HIT)

    def test_only_balls_that_part_at_hit_speed_or_more_are_a_hit(self) -> None:
        # they part at RESTITUTION of the speed they meet at: half of HIT_SPEED is a touch, 1.5 times it a hit
        for share, hit in ((0.5, PetanqueEvent(0)), (1.5, PetanqueEvent.BALL_HIT)):
            with self.subTest(share=share):
                speed = share * HIT_SPEED / RESTITUTION  # what the thrown ball meets the resting one at
                # its centre stops HALF_ROLL_STEP short of stop_distance, and v² / 2f before that it moves at v
                met = stop_distance(0.5) - HALF_ROLL_STEP - speed * speed / (2 * GROUND_FRICTION)
                events, moved = _throw_at_a_resting_ball(met + 2 * BALL_RADIUS)
                self.assertGreater(moved, 0.0)  # they did touch
                self.assertEqual(events & HITS, hit)

    def test_a_ball_that_lands_on_another_is_a_ball_hit(self) -> None:
        # it lands half over the resting ball, 10 short of its centre, and pushes it away
        events, _ = _throw_at_a_resting_ball(throw_range(0.5) + 10.0)
        self.assertEqual(events & HITS, PetanqueEvent.BALL_HIT)

    def test_a_ball_that_rolls_into_the_jack_is_a_jack_hit(self) -> None:
        match = Match()
        match.throw(HALF_TICKS)  # lands short of the jack and rolls into it
        match.settle()
        self.assertEqual(match.events & HITS, PetanqueEvent.JACK_HIT)

    def test_a_ball_that_rolls_into_a_stone_is_a_stone_hit(self) -> None:
        simulation = PetanqueSimulation(AWAY, (STONE_AHEAD,))
        released = [PlayerIntent(charging=True)] * STONE_CHARGE_TICKS + [PlayerIntent(released=True)]
        events = PetanqueEvent(0)
        for tick, intent in enumerate(released + [NEUTRAL] * SETTLE_TICKS, start=1):
            events |= simulation.update(tick, (intent, NEUTRAL), DT).events
        self.assertEqual(events & HITS, PetanqueEvent.STONE_HIT)

    def test_the_jack_sent_into_a_stone_is_a_stone_hit_too(self) -> None:
        # the jack 55 below the stone's near edge; a ball lands half over it, head on, and sends it in
        spot = (CIRCLE_X, CIRCLE_Y - 195.0)
        landing = CIRCLE_Y - spot[1] - (BALL_RADIUS + JACK_RADIUS) / 2
        charge_ticks = round((landing - MIN_RANGE) / (MAX_RANGE - MIN_RANGE) * CHARGE_TICKS)
        simulation = PetanqueSimulation((spot,), (STONE_AHEAD,))
        released = [PlayerIntent(charging=True)] * charge_ticks + [PlayerIntent(released=True)]
        events = PetanqueEvent(0)
        for tick, intent in enumerate(released + [NEUTRAL] * SETTLE_TICKS, start=1):
            events |= simulation.update(tick, (intent, NEUTRAL), DT).events
        self.assertEqual(events & HITS, PetanqueEvent.JACK_HIT | PetanqueEvent.STONE_HIT)

    def test_balls_resting_against_each_other_are_no_hit(self) -> None:
        x, y = CIRCLE_X, CIRCLE_Y - 200.0
        touching = (BallState(0, x, y), BallState(1, x, y - 2 * BALL_RADIUS + 0.5))  # half a unit into each other
        simulation = PetanqueSimulation(AWAY)
        simulation.set_table(Table(JackState(*AWAY[0]), touching, 0, STRAIGHT, (2, 2), FIRST_STARTER))
        events = PetanqueEvent(0)
        for tick in range(1, TICK_RATE + 1):
            events |= simulation.update(tick, (NEUTRAL, NEUTRAL), DT).events
        self.assertEqual(events & HITS, PetanqueEvent(0))


if __name__ == "__main__":
    unittest.main()
