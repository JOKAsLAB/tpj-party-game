import math
import unittest
from unittest import mock

from party.core.commands import Command, PlayerIntent
from party.core.loop import NANOSECONDS_PER_SECOND, TICK_RATE, FixedStep, GameLoop
from party.core.state import WON_BY
from party.minigames.hockey.simulation import (
    ARENA_HEIGHT,
    ARENA_WIDTH,
    DEAD_PUCK_SECONDS,
    GOALS_TO_WIN,
    GOAL_PAUSE,
    GOAL_TOP,
    PADDLE_REACH,
    PADDLE_SPEED,
    PADDLE_START_INSET,
    PUCK_RADIUS,
    SERVE_INSET,
    SERVE_SPOT_TOLERANCE,
    HockeySimulation,
    Paddle,
    goal_holding_puck,
    serve_spot,
    waiting_server,
)
from party.minigames.hockey.powerups import POWERUPS, PowerUpSchedule
from party.minigames.hockey.state import NO_POWERUP, HockeyEvent, HockeyState, PuckState

DT: float = 1 / TICK_RATE
QUARTER_SECOND_TICKS: int = TICK_RATE // 4
LONG_PUSH_TICKS: int = TICK_RATE * 2  # longer than crossing a half takes, shorter than DEAD_PUCK_SECONDS
PUSH_TICKS: int = TICK_RATE  # a second: the paddle reaches the middle in well under that
EDGE_TOLERANCE: float = 1e-6  # world units; rounding after the overlap is undone
BOOST: float = 1.5
BOOST_SECONDS: float = 0.5
ON_THE_PUCK_PATH: tuple[float, float] = (560.0, ARENA_HEIGHT / 2)  # right of the centre, where a hit sends it
SOON: float = 0.5  # seconds before a power-up appears in these tests
SHOT_SPEED: float = 600.0  # world units per second: a hard shot
SHOT_START_INSET: float = 50.0  # how far in front of the goal line a test shot starts
SHOT_Y: float = GOAL_TOP + 30.0  # in the mouth: 30 from the post, 70 from a paddle waiting in the middle
BESIDE_GOAL_Y: float = GOAL_TOP / 2  # on the wall above a goal's mouth
SHOT_TICKS: int = TICK_RATE  # a second: a shot from SHOT_START_INSET goes in far sooner
LOOP_DT: float = FixedStep().dt  # the game loop's own dt: 1/60 s in whole nanoseconds, a hair short
PAUSE_TICKS: int = round(GOAL_PAUSE * TICK_RATE)
STOP_TICKS: int = round(DEAD_PUCK_SECONDS * TICK_RATE)
STOPPED_OFF_CENTRE: float = 100.0  # how far from the centre line a test puck stops
NUDGE_SPEED: float = 30.0  # world units per second: ice friction stops it again in about a second
PADDLE_STARTS: tuple[tuple[float, float], ...] = (  # where the paddles begin a match, and go back to at a serve
    (PADDLE_START_INSET, ARENA_HEIGHT / 2), (ARENA_WIDTH - PADDLE_START_INSET, ARENA_HEIGHT / 2),
)
IDLE: tuple[PlayerIntent, PlayerIntent] = (PlayerIntent(), PlayerIntent())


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


def _place_puck(simulation: HockeySimulation, x: float, y: float, vx: float, vy: float = 0.0) -> None:
    """Put the puck at (x, y), moving at (`vx`, `vy`), as a hit would leave it."""
    puck = simulation._puck
    puck.x, puck.y, puck.vx, puck.vy = x, y, vx, vy


def _on_the_ice(puck: PuckState) -> bool:
    """Whether the whole puck is inside the arena, give or take rounding."""
    return (
        PUCK_RADIUS - EDGE_TOLERANCE <= puck.x <= ARENA_WIDTH - PUCK_RADIUS + EDGE_TOLERANCE
        and PUCK_RADIUS - EDGE_TOLERANCE <= puck.y <= ARENA_HEIGHT - PUCK_RADIUS + EDGE_TOLERANCE
    )


def _shoot(
    test: unittest.TestCase, simulation: HockeySimulation, into: int, first_tick: int = 1
) -> tuple[int, HockeyState]:
    """Shoot the puck straight into the goal of seat `into`, from SHOT_START_INSET in front of
    its line, stepping as the game loop does. Returns the tick of the goal and the state it made."""
    if into == 0:
        _place_puck(simulation, SHOT_START_INSET, SHOT_Y, -SHOT_SPEED)
    else:
        _place_puck(simulation, ARENA_WIDTH - SHOT_START_INSET, SHOT_Y, SHOT_SPEED)
    for tick in range(first_tick, first_tick + SHOT_TICKS):
        state = simulation.update(tick, IDLE, LOOP_DT)
        if HockeyEvent.GOAL in state.events:
            return tick, state
    test.fail("the puck never went in")


def _own_goal(test: unittest.TestCase, simulation: HockeySimulation) -> tuple[int, HockeyState]:
    """The left paddle knocks a puck that waits in front of its goal back into it. Returns the
    tick of the goal and the state it made."""
    _place_puck(simulation, SHOT_START_INSET, ARENA_HEIGHT / 2, 0.0)
    backwards = (PlayerIntent(move_x=-1.0), PlayerIntent())
    for tick in range(1, SHOT_TICKS + 1):
        state = simulation.update(tick, backwards, LOOP_DT)
        if HockeyEvent.GOAL in state.events:
            return tick, state
    test.fail("the puck never went in")


def _wait(simulation: HockeySimulation, first_tick: int, last_tick: int) -> HockeyState:
    """Run the ticks from `first_tick` to `last_tick` with nobody on the sticks, stepping as the
    game loop does. Returns the last state."""
    state = simulation.update(first_tick, IDLE, LOOP_DT)
    for tick in range(first_tick + 1, last_tick + 1):
        state = simulation.update(tick, IDLE, LOOP_DT)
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

    def test_a_round_paddle_ignores_turning(self) -> None:
        simulation = HockeySimulation()
        start = simulation.initial_state().paddles[0]
        state = _run(simulation, QUARTER_SECOND_TICKS, PlayerIntent(turn=1.0))
        self.assertEqual(state.paddles[0], start)

    def test_a_paddle_pushed_at_the_puck_hits_it_away(self) -> None:
        _, state = _hit_the_puck(self, HockeySimulation())
        self.assertGreater(state.puck.vx, 0.0)

    def test_the_puck_bounces_off_the_walls_and_stays_in_the_arena(self) -> None:
        near, far = SHOT_START_INSET, ARENA_WIDTH - SHOT_START_INSET
        shots = (  # the six pieces of wall, then the four posts, where half the puck meets a piece's end
            ("top", ARENA_WIDTH / 4, near, 0.0, -SHOT_SPEED),
            ("bottom", ARENA_WIDTH / 4, ARENA_HEIGHT - near, 0.0, SHOT_SPEED),
            ("left, above the mouth", near, BESIDE_GOAL_Y, -SHOT_SPEED, 0.0),
            ("left, below the mouth", near, ARENA_HEIGHT - BESIDE_GOAL_Y, -SHOT_SPEED, 0.0),
            ("right, above the mouth", far, BESIDE_GOAL_Y, SHOT_SPEED, 0.0),
            ("right, below the mouth", far, ARENA_HEIGHT - BESIDE_GOAL_Y, SHOT_SPEED, 0.0),
            ("left, top post", near, GOAL_TOP, -SHOT_SPEED, 0.0),
            ("left, bottom post", near, ARENA_HEIGHT - GOAL_TOP, -SHOT_SPEED, 0.0),
            ("right, top post", far, GOAL_TOP, SHOT_SPEED, 0.0),
            ("right, bottom post", far, ARENA_HEIGHT - GOAL_TOP, SHOT_SPEED, 0.0),
        )
        for wall, x, y, vx, vy in shots:
            with self.subTest(wall=wall):
                simulation = HockeySimulation()
                _place_puck(simulation, x, y, vx, vy)
                state = simulation.initial_state()
                events = HockeyEvent(0)
                for tick in range(1, QUARTER_SECOND_TICKS + 1):
                    state = simulation.update(tick, IDLE, DT)
                    events |= state.events
                    self.assertTrue(_on_the_ice(state.puck))
                self.assertIn(HockeyEvent.PUCK_HIT_WALL, events)
                self.assertNotIn(HockeyEvent.GOAL, events)
                self.assertLess(state.puck.vx * vx + state.puck.vy * vy, 0.0)  # it came back off the wall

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


class GoalTest(unittest.TestCase):
    def test_a_puck_wholly_in_a_goal_is_a_point_to_the_other_seat(self) -> None:
        for into, score in ((0, (0, 1)), (1, (1, 0))):
            with self.subTest(into=into):
                _, state = _shoot(self, HockeySimulation(), into)
                self.assertEqual(state.score, score)
                self.assertEqual(goal_holding_puck(state.puck.x), into)
                self.assertEqual((state.puck.vx, state.puck.vy), (0.0, 0.0))  # the net stops it

    def test_a_puck_on_the_goal_line_is_not_yet_in(self) -> None:
        self.assertIsNone(goal_holding_puck(-PUCK_RADIUS))
        self.assertIsNone(goal_holding_puck(ARENA_WIDTH + PUCK_RADIUS))
        self.assertEqual(goal_holding_puck(-PUCK_RADIUS - EDGE_TOLERANCE), 0)
        self.assertEqual(goal_holding_puck(ARENA_WIDTH + PUCK_RADIUS + EDGE_TOLERANCE), 1)

    def test_a_puck_knocked_into_its_own_goal_is_a_point_to_the_other_seat(self) -> None:
        _, state = _own_goal(self, HockeySimulation())
        self.assertEqual(state.score, (0, 1))  # the left paddle hit it last, and the right seat scores

    def test_after_a_goal_the_world_stands_still_then_the_seat_that_conceded_serves(self) -> None:
        pushing = (PlayerIntent(move_x=1.0, move_y=1.0), PlayerIntent(move_x=-1.0, move_y=-1.0))
        for into, served_x in ((0, SERVE_INSET), (1, ARENA_WIDTH - SERVE_INSET)):
            with self.subTest(into=into):
                simulation = HockeySimulation()
                goal_tick, goal = _shoot(self, simulation, into)
                for tick in range(goal_tick + 1, goal_tick + PAUSE_TICKS):
                    state = simulation.update(tick, pushing, LOOP_DT)
                    self.assertEqual((state.puck, state.paddles), (goal.puck, goal.paddles))
                served = simulation.update(goal_tick + PAUSE_TICKS, pushing, LOOP_DT)
                self.assertIn(HockeyEvent.SERVE, served.events)
                puck = served.puck
                self.assertEqual((puck.x, puck.y, puck.vx, puck.vy), (served_x, ARENA_HEIGHT / 2, 0.0, 0.0))
                self.assertEqual(tuple((paddle.x, paddle.y) for paddle in served.paddles), PADDLE_STARTS)
                after = simulation.update(goal_tick + PAUSE_TICKS + 1, pushing, LOOP_DT)
                self.assertGreater(after.paddles[0].x, PADDLE_START_INSET)  # the sticks work again

    def test_a_pause_of_zero_still_serves_on_the_next_tick(self) -> None:
        with mock.patch("party.minigames.hockey.simulation.GOAL_PAUSE", 0.0):
            simulation = HockeySimulation()
            goal_tick, _ = _shoot(self, simulation, into=0)
            served = simulation.update(goal_tick + 1, IDLE, LOOP_DT)
        self.assertIn(HockeyEvent.SERVE, served.events)
        self.assertEqual(served.score, (0, 1))  # one goal, not one a tick

    def test_the_winning_goal_ends_the_match_with_the_puck_left_in_the_goal(self) -> None:
        simulation = HockeySimulation()
        tick = 0
        for _ in range(GOALS_TO_WIN - 1):
            goal_tick, _ = _shoot(self, simulation, into=1, first_tick=tick + 1)
            tick = goal_tick + PAUSE_TICKS
            self.assertIn(HockeyEvent.SERVE, _wait(simulation, goal_tick + 1, tick).events)
        tick, won = _shoot(self, simulation, into=1, first_tick=tick + 1)
        self.assertEqual((won.score, won.outcome), ((GOALS_TO_WIN, 0), WON_BY[0]))
        later = _wait(simulation, tick + 1, tick + 2 * PAUSE_TICKS)
        self.assertEqual(later.puck, won.puck)  # no serve: the puck stays in the goal
        self.assertEqual(goal_holding_puck(later.puck.x), 1)

    def test_a_stopped_puck_is_served_again_to_the_seat_whose_half_it_is_in(self) -> None:
        for seat, stopped_x, served_x in (
            (0, ARENA_WIDTH / 2 - STOPPED_OFF_CENTRE, SERVE_INSET),
            (1, ARENA_WIDTH / 2 + STOPPED_OFF_CENTRE, ARENA_WIDTH - SERVE_INSET),
        ):
            with self.subTest(seat=seat):
                simulation = HockeySimulation()
                _place_puck(simulation, stopped_x, ARENA_HEIGHT / 2, 0.0)
                waiting = _wait(simulation, 1, STOP_TICKS - 1)
                self.assertEqual(waiting.puck.x, stopped_x)  # it waits for a paddle first
                served = simulation.update(STOP_TICKS, IDLE, LOOP_DT)
                self.assertIn(HockeyEvent.SERVE, served.events)
                self.assertEqual((served.puck.x, served.puck.y), (served_x, ARENA_HEIGHT / 2))

    def test_a_puck_that_moves_again_waits_the_whole_time_once_more(self) -> None:
        simulation = HockeySimulation()
        stopped_x = ARENA_WIDTH / 2 - STOPPED_OFF_CENTRE
        _place_puck(simulation, stopped_x, ARENA_HEIGHT / 2, 0.0)
        _wait(simulation, 1, STOP_TICKS - 1)  # one tick short of a serve
        _place_puck(simulation, stopped_x, ARENA_HEIGHT / 2, -NUDGE_SPEED)  # a nudge towards its own goal
        for tick in range(STOP_TICKS, 2 * STOP_TICKS):
            self.assertNotIn(HockeyEvent.SERVE, simulation.update(tick, IDLE, LOOP_DT).events)

    def test_the_opening_puck_left_alone_counts_as_the_right_seats(self) -> None:
        state = _wait(HockeySimulation(), 1, STOP_TICKS)
        self.assertIn(HockeyEvent.SERVE, state.events)
        self.assertEqual((state.puck.x, state.puck.y), (ARENA_WIDTH - SERVE_INSET, ARENA_HEIGHT / 2))

    def test_after_a_serve_nobody_takes_a_power_up_before_the_next_hit(self) -> None:
        serve_spot = (SERVE_INSET, ARENA_HEIGHT / 2)  # where the left seat serves from
        simulation = HockeySimulation(PowerUpSchedule(POWERUPS.kinds, (serve_spot,), SOON))
        goal_tick, _ = _own_goal(self, simulation)  # the left paddle hit the puck last, and its seat serves
        served_tick = goal_tick + PAUSE_TICKS
        state = _wait(simulation, goal_tick + 1, served_tick)
        taken = HockeyEvent(0)
        for tick in range(served_tick + 1, served_tick + STOP_TICKS):
            state = simulation.update(tick, IDLE, LOOP_DT)
            taken |= state.events
        self.assertNotEqual(state.powerup.kind, NO_POWERUP)  # it appeared under the served puck
        self.assertNotIn(HockeyEvent.POWERUP_TAKEN, taken)

    def test_a_serve_puts_the_paddles_back_at_their_normal_speed(self) -> None:
        simulation = HockeySimulation()
        simulation._paddles[0].boost(BOOST, BOOST_SECONDS)  # as a power-up's program does
        goal_tick, _ = _shoot(self, simulation, into=0)
        served_tick = goal_tick + PAUSE_TICKS
        _wait(simulation, goal_tick + 1, served_tick)  # the boost would still have time left
        down = (PlayerIntent(move_y=1.0), PlayerIntent())
        moved = simulation.update(served_tick + 1, down, LOOP_DT).paddles[0]
        self.assertAlmostEqual(moved.y - ARENA_HEIGHT / 2, PADDLE_SPEED * LOOP_DT)


class WaitingServerTest(unittest.TestCase):
    """`waiting_server`: the serve read from a state alone, for the renderer's ring and the sound."""

    def test_after_a_goal_the_puck_waits_for_the_seat_that_conceded_until_a_hit(self) -> None:
        for into in (0, 1):
            with self.subTest(into=into):
                simulation = HockeySimulation()
                goal_tick, goal = _shoot(self, simulation, into)
                self.assertIsNone(waiting_server(goal.puck))  # in the goal, during the pause
                served_tick = goal_tick + PAUSE_TICKS
                served = _wait(simulation, goal_tick + 1, served_tick)
                self.assertEqual(waiting_server(served.puck), into)
                still = _wait(simulation, served_tick + 1, served_tick + QUARTER_SECOND_TICKS)
                self.assertEqual(waiting_server(still.puck), into)  # nothing moves it but a hit
                spot_x, _ = serve_spot(into)
                _place_puck(simulation, spot_x, ARENA_HEIGHT / 2, NUDGE_SPEED)  # as a hit leaves it
                hit = simulation.update(served_tick + QUARTER_SECOND_TICKS + 1, IDLE, LOOP_DT)
                self.assertIsNone(waiting_server(hit.puck))

    def test_each_seat_serves_from_in_front_of_its_own_paddle(self) -> None:
        self.assertEqual(serve_spot(0), (SERVE_INSET, ARENA_HEIGHT / 2))
        self.assertEqual(serve_spot(1), (ARENA_WIDTH - SERVE_INSET, ARENA_HEIGHT / 2))

    def test_the_opening_puck_and_a_puck_stopped_elsewhere_wait_for_no_serve(self) -> None:
        self.assertIsNone(waiting_server(HockeySimulation().initial_state().puck))  # on the centre line
        x, y = serve_spot(0)
        self.assertIsNone(waiting_server(PuckState(x + STOPPED_OFF_CENTRE, y, 0.0, 0.0)))

    def test_a_puck_sliding_through_a_serve_spot_does_not_wait(self) -> None:
        x, y = serve_spot(1)
        self.assertIsNone(waiting_server(PuckState(x, y, NUDGE_SPEED, 0.0)))
        self.assertIsNone(waiting_server(PuckState(x, y, 0.0, -NUDGE_SPEED)))

    def test_the_guest_sees_the_wait_in_a_state_that_crossed_the_network(self) -> None:
        simulation = HockeySimulation()
        goal_tick, _ = _shoot(self, simulation, into=1)
        served = _wait(simulation, goal_tick + 1, goal_tick + PAUSE_TICKS)
        received = HockeyState.unpack(served.pack())  # 32-bit floats on the wire
        self.assertEqual(waiting_server(received.puck), 1)

    def test_a_serve_spot_rounded_on_the_way_still_waits_and_a_puck_past_the_tolerance_does_not(self) -> None:
        x, y = serve_spot(0)
        rounded = SERVE_SPOT_TOLERANCE / 2  # a spot not exact in 32 bits would come back this close
        self.assertEqual(waiting_server(PuckState(x + rounded, y - rounded, 0.0, 0.0)), 0)
        self.assertIsNone(waiting_server(PuckState(x + 2 * SERVE_SPOT_TOLERANCE, y, 0.0, 0.0)))


if __name__ == "__main__":
    unittest.main()
